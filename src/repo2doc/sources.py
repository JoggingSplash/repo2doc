"""Resolve a *source* (directory, zip file, GitHub URL, zip URL) to a local directory."""

from __future__ import annotations

import os
import re
import shutil
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

from repo2doc import __version__
from repo2doc.models import Skipped

MAX_DOWNLOAD_BYTES = 1024**3  # 1 GiB compressed
MAX_EXTRACT_BYTES = 4 * 1024**3  # 4 GiB uncompressed (zip-bomb guard)
MAX_EXTRACT_FILES = 500_000
TIMEOUT = 60

_GITHUB_RE = re.compile(
    r"^(?:https?://(?:www\.)?github\.com/|git@github\.com:|github\.com/)"
    r"(?P<owner>[\w.-]+)/(?P<repo>[\w.-]+?)(?:\.git)?"
    r"(?:/tree/(?P<ref>.+?))?/?$"
)


class SourceError(Exception):
    """The source could not be resolved or is unsafe to extract."""


@dataclass(slots=True)
class ResolvedSource:
    root: Path
    name: str
    origin: str
    notes: list[Skipped] = field(default_factory=list)


@dataclass(slots=True)
class GitHubRef:
    owner: str
    repo: str
    ref: str | None


def parse_github_url(spec: str) -> GitHubRef | None:
    """Parse ``https://github.com/o/r``, ``.../tree/<ref>``, ``git@github.com:o/r.git``..."""
    clean = spec.strip().split("#", 1)[0].split("?", 1)[0]
    m = _GITHUB_RE.match(clean)
    if not m:
        return None
    return GitHubRef(m["owner"], m["repo"], m["ref"])


# ---------------------------------------------------------------------------- download


class _DropAuthOnCrossHost(urllib.request.HTTPRedirectHandler):
    """Never leak the GitHub token to a different host after a redirect."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None and (
            urllib.parse.urlparse(newurl).netloc != urllib.parse.urlparse(req.full_url).netloc
        ):
            new.headers.pop("Authorization", None)
            new.unredirected_hdrs.pop("Authorization", None)
        return new


def _download(url: str, dest: Path, headers: dict[str, str]) -> None:
    if urllib.parse.urlparse(url).scheme != "https":
        raise SourceError(f"only https URLs are supported: {url}")
    opener = urllib.request.build_opener(_DropAuthOnCrossHost)
    req = urllib.request.Request(url, headers={"User-Agent": f"repo2doc/{__version__}", **headers})
    try:
        with opener.open(req, timeout=TIMEOUT) as resp, dest.open("wb") as out:
            total = 0
            while chunk := resp.read(1 << 20):
                total += len(chunk)
                if total > MAX_DOWNLOAD_BYTES:
                    raise SourceError("download exceeds the 1 GiB limit")
                out.write(chunk)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise SourceError(
                "not found (404): check the URL/ref, or set GITHUB_TOKEN if the repo is private"
            ) from exc
        if exc.code in (401, 403):
            raise SourceError(
                f"access denied ({exc.code}): rate limit or private repo; set GITHUB_TOKEN"
            ) from exc
        raise SourceError(f"download failed: HTTP {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise SourceError(f"download failed: {exc}") from exc


# ---------------------------------------------------------------------------- extraction


def safe_extract(zip_path: Path, dest: Path) -> list[Skipped]:
    """Extract ``zip_path`` into ``dest`` refusing path traversal, symlinks and zip bombs."""
    dest = dest.resolve()
    notes: list[Skipped] = []
    try:
        zf = zipfile.ZipFile(zip_path)
    except (zipfile.BadZipFile, OSError) as exc:
        raise SourceError(f"not a valid zip file: {exc}") from exc
    with zf:
        infos = zf.infolist()
        if len(infos) > MAX_EXTRACT_FILES:
            raise SourceError(f"zip has too many entries ({len(infos)})")
        if sum(i.file_size for i in infos) > MAX_EXTRACT_BYTES:
            raise SourceError("zip would expand beyond the 4 GiB limit")
        written = 0
        for info in infos:
            target = (dest / info.filename).resolve()
            if not target.is_relative_to(dest):
                raise SourceError(f"unsafe path in zip (path traversal): {info.filename!r}")
            mode = (info.external_attr >> 16) & 0o170000
            if mode == 0o120000:
                notes.append(Skipped(info.filename, "symbolic link in zip (not extracted)"))
                continue
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, target.open("wb") as out:
                while chunk := src.read(1 << 20):
                    written += len(chunk)
                    if written > MAX_EXTRACT_BYTES:
                        raise SourceError("zip expanded beyond the 4 GiB limit")
                    out.write(chunk)
    return notes


def _unwrap(root: Path) -> Path:
    """GitHub-style zips contain a single top-level folder: descend into it."""
    children = list(root.iterdir())
    if len(children) == 1 and children[0].is_dir():
        return children[0]
    return root


@contextmanager
def open_source(
    spec: str, *, ref: str | None = None, token: str | None = None
) -> Iterator[ResolvedSource]:
    """Context manager yielding a local directory for ``spec``; temp files are removed on exit."""
    tmp = Path(tempfile.mkdtemp(prefix="repo2doc-"))
    try:
        yield _resolve(spec, tmp, ref, token)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _resolve(spec: str, tmp: Path, ref: str | None, token: str | None) -> ResolvedSource:
    local = Path(spec).expanduser()
    if local.is_dir():
        return ResolvedSource(local.resolve(), local.resolve().name, str(local.resolve()))
    if local.is_file():
        extract_to = tmp / "x"
        extract_to.mkdir()
        notes = safe_extract(local, extract_to)
        root = _unwrap(extract_to)
        name = root.name if root is not extract_to else local.stem
        return ResolvedSource(root, name, local.name, notes)

    gh = parse_github_url(spec)
    if gh is not None:
        chosen = ref or gh.ref
        api = f"https://api.github.com/repos/{gh.owner}/{gh.repo}/zipball"
        if chosen:
            api += "/" + urllib.parse.quote(chosen, safe="/")
        headers = {"Accept": "application/vnd.github+json"}
        token = token or os.environ.get("GITHUB_TOKEN")
        if token:
            headers["Authorization"] = f"Bearer {token}"
        archive = tmp / "repo.zip"
        _download(api, archive, headers)
        extract_to = tmp / "x"
        extract_to.mkdir()
        notes = safe_extract(archive, extract_to)
        origin = f"https://github.com/{gh.owner}/{gh.repo}" + (f" @ {chosen}" if chosen else "")
        return ResolvedSource(_unwrap(extract_to), gh.repo, origin, notes)

    if spec.startswith("https://") and urllib.parse.urlparse(spec).path.endswith(".zip"):
        archive = tmp / "download.zip"
        _download(spec, archive, {})
        extract_to = tmp / "x"
        extract_to.mkdir()
        notes = safe_extract(archive, extract_to)
        root = _unwrap(extract_to)
        stem = Path(urllib.parse.urlparse(spec).path).stem
        return ResolvedSource(root, stem, spec, notes)

    raise SourceError(
        f"cannot resolve source {spec!r}: expected a directory, a .zip file, "
        "a GitHub URL (https://github.com/owner/repo) or an https URL to a .zip"
    )
