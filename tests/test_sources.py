from __future__ import annotations

import stat
import zipfile
from pathlib import Path

import pytest

from repo2doc.sources import SourceError, open_source, parse_github_url, safe_extract


@pytest.mark.parametrize(
    ("spec", "owner", "repo", "ref"),
    [
        ("https://github.com/octo/cat", "octo", "cat", None),
        ("https://github.com/octo/cat.git", "octo", "cat", None),
        ("https://github.com/octo/cat/", "octo", "cat", None),
        ("github.com/octo/my.repo", "octo", "my.repo", None),
        ("git@github.com:octo/cat.git", "octo", "cat", None),
        ("https://github.com/octo/cat/tree/feature/x", "octo", "cat", "feature/x"),
        ("https://github.com/octo/cat?tab=readme#top", "octo", "cat", None),
    ],
)
def test_parse_github_url(spec: str, owner: str, repo: str, ref: str | None) -> None:
    parsed = parse_github_url(spec)
    assert parsed is not None
    assert (parsed.owner, parsed.repo, parsed.ref) == (owner, repo, ref)


def test_parse_github_url_rejects_other_hosts() -> None:
    assert parse_github_url("https://gitlab.com/a/b") is None
    assert parse_github_url("/some/path") is None


def _make_zip(path: Path, members: dict[str, bytes]) -> None:
    with zipfile.ZipFile(path, "w") as zf:
        for name, data in members.items():
            zf.writestr(name, data)


def test_zip_with_single_root_is_unwrapped(tmp_path: Path) -> None:
    z = tmp_path / "proj.zip"
    _make_zip(z, {"owner-repo-abc123/a.txt": b"hi", "owner-repo-abc123/sub/b.txt": b"yo"})
    with open_source(str(z)) as src:
        assert src.name == "owner-repo-abc123"
        assert (src.root / "a.txt").read_text() == "hi"
        root = src.root
    assert not root.exists()  # temp files cleaned up


def test_zip_with_multiple_roots_uses_zip_name(tmp_path: Path) -> None:
    z = tmp_path / "proj.zip"
    _make_zip(z, {"a.txt": b"1", "dir/b.txt": b"2"})
    with open_source(str(z)) as src:
        assert src.name == "proj"
        assert (src.root / "dir" / "b.txt").exists()


def test_zip_slip_is_rejected(tmp_path: Path) -> None:
    z = tmp_path / "evil.zip"
    _make_zip(z, {"../../evil.txt": b"pwn"})
    dest = tmp_path / "out"
    dest.mkdir()
    with pytest.raises(SourceError, match="path traversal"):
        safe_extract(z, dest)
    assert not (tmp_path / "evil.txt").exists()


def test_zip_absolute_path_is_rejected(tmp_path: Path) -> None:
    z = tmp_path / "abs.zip"
    _make_zip(z, {"/tmp/repo2doc-abs.txt": b"pwn"})
    dest = tmp_path / "out"
    dest.mkdir()
    with pytest.raises(SourceError, match="path traversal"):
        safe_extract(z, dest)


def test_zip_symlinks_are_not_extracted(tmp_path: Path) -> None:
    z = tmp_path / "link.zip"
    with zipfile.ZipFile(z, "w") as zf:
        info = zipfile.ZipInfo("link")
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        zf.writestr(info, "/etc/passwd")
        zf.writestr("ok.txt", b"ok")
    dest = tmp_path / "out"
    dest.mkdir()
    notes = safe_extract(z, dest)
    assert [n.path for n in notes] == ["link"]
    assert not (dest / "link").exists() and (dest / "ok.txt").exists()


def test_invalid_zip_and_unknown_source(tmp_path: Path) -> None:
    bad = tmp_path / "bad.zip"
    bad.write_text("not a zip")
    with pytest.raises(SourceError, match="not a valid zip"), open_source(str(bad)):
        pass
    with pytest.raises(SourceError, match="cannot resolve"), open_source("nonsense"):
        pass
