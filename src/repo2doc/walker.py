"""Recursive repository walker.

Ordering contract (used everywhere in the output):

1. directories come before files, at every level;
2. directories are sorted by name (case-insensitive);
3. files are grouped by type (language) and then sorted by name.
"""

from __future__ import annotations

import fnmatch
import hashlib
import os
from dataclasses import dataclass, field
from pathlib import Path

from repo2doc.languages import detect_language, extract_symbols
from repo2doc.models import DirNode, FileEntry, Skipped

DEFAULT_IGNORED_DIRS = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        "node_modules",
        "__pycache__",
        ".venv",
        "venv",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        ".tox",
    }
)

MAX_DEPTH = 100
_CHUNK = 1 << 20


@dataclass(slots=True)
class WalkOptions:
    content: str = "outline"  # "none" | "outline" | "full"
    max_file_size: int = 2 * 1024 * 1024
    ignored_dirs: frozenset[str] = DEFAULT_IGNORED_DIRS
    exclude: tuple[str, ...] = ()
    skipped: list[Skipped] = field(default_factory=list)


def _matches(rel: str, name: str, patterns: tuple[str, ...]) -> bool:
    return any(fnmatch.fnmatch(rel, p) or fnmatch.fnmatch(name, p) for p in patterns)


def analyze_file(abs_path: Path, rel: str, opts: WalkOptions) -> FileEntry:
    """Read a file once: hash, line count, binary detection and (optionally) an outline."""
    size = abs_path.stat().st_size
    keep = size <= opts.max_file_size
    digest = hashlib.sha256()
    newlines = 0
    last = b""
    is_binary = False
    buf = bytearray()
    first = True
    with abs_path.open("rb") as fh:
        while chunk := fh.read(_CHUNK):
            if first:
                first = False
                is_binary = b"\0" in chunk[:8192]
            digest.update(chunk)
            if not is_binary:
                newlines += chunk.count(b"\n")
                last = chunk[-1:]
                if keep:
                    buf.extend(chunk)
    lines: int | None = None
    if not is_binary:
        lines = newlines + (1 if size and last != b"\n" else 0)

    name = rel.rsplit("/", 1)[-1]
    ext = os.path.splitext(name)[1].lower()
    language = detect_language(name, ext, is_binary)
    entry = FileEntry(
        path=rel,
        size=size,
        is_binary=is_binary,
        lines=lines,
        ext=ext,
        language=language,
        sha256=digest.hexdigest(),
        too_large=(not is_binary and not keep),
    )
    if not is_binary and keep:
        text = buf.decode("utf-8", errors="replace")
        if opts.content in ("outline", "full"):
            entry.symbols = extract_symbols(language, text)
        if opts.content == "full":
            entry.content = text
    return entry


def build_tree(root: Path, opts: WalkOptions) -> DirNode:
    """Walk ``root`` recursively and return the ordered tree. Nothing is silently dropped:
    everything left out is recorded in ``opts.skipped``."""
    root = root.resolve()
    return _walk(root, "", root.name, opts, 0)


def _walk(abs_dir: Path, rel_dir: str, name: str, opts: WalkOptions, depth: int) -> DirNode:
    node = DirNode(name=name, path=rel_dir)
    if depth >= MAX_DEPTH:
        opts.skipped.append(Skipped(rel_dir or ".", f"maximum depth ({MAX_DEPTH}) reached"))
        return node
    try:
        entries = sorted(os.scandir(abs_dir), key=lambda e: e.name.casefold())
    except OSError as exc:
        opts.skipped.append(Skipped(rel_dir or ".", f"unreadable directory: {exc.strerror}"))
        return node

    for entry in entries:
        rel = f"{rel_dir}/{entry.name}" if rel_dir else entry.name
        try:
            if entry.is_symlink():
                opts.skipped.append(Skipped(rel, "symbolic link (not followed)"))
                continue
            if entry.is_dir(follow_symlinks=False):
                if entry.name in opts.ignored_dirs:
                    opts.skipped.append(Skipped(rel + "/", "ignored directory"))
                elif _matches(rel, entry.name, opts.exclude):
                    opts.skipped.append(Skipped(rel + "/", "excluded by pattern"))
                else:
                    node.dirs.append(_walk(Path(entry.path), rel, entry.name, opts, depth + 1))
            elif entry.is_file(follow_symlinks=False):
                if _matches(rel, entry.name, opts.exclude):
                    opts.skipped.append(Skipped(rel, "excluded by pattern"))
                else:
                    node.files.append(analyze_file(Path(entry.path), rel, opts))
            else:
                opts.skipped.append(Skipped(rel, "special file (socket, device, fifo)"))
        except OSError as exc:
            opts.skipped.append(Skipped(rel, f"unreadable: {exc.strerror or exc}"))

    node.dirs.sort(key=lambda d: d.name.casefold())
    node.files.sort(key=lambda f: (f.language.casefold(), f.name.casefold()))
    return node
