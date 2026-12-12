from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field


@dataclass(slots=True)
class FileEntry:
    """One file of the repository (never the file itself unless content was requested)"""

    path: str  # POSIX-style path relative to the repository root
    size: int
    is_binary: bool
    lines: int | None  # None for binary files
    ext: str  # lower-cased extension including the dot, or ""
    language: str  # human readable type used for grouping and sorting
    sha256: str
    symbols: list[str] = field(default_factory=list)
    content: str | None = None
    too_large: bool = False  # bigger than the analysis limit: no symbols / content

    @property
    def name(self) -> str:
        return self.path.rsplit("/", 1)[-1]


@dataclass(slots=True)
class DirNode:
    name: str
    path: str  # "" for the root
    dirs: list[DirNode] = field(default_factory=list)
    files: list[FileEntry] = field(default_factory=list)

    def iter_files(self) -> Iterator[FileEntry]:
        """Yield every file below this node: sub-directories first, then own files."""
        for sub in self.dirs:
            yield from sub.iter_files()
        yield from self.files

    def iter_dirs(self) -> Iterator[DirNode]:
        for sub in self.dirs:
            yield sub
            yield from sub.iter_dirs()


@dataclass(slots=True)
class Skipped:
    """Something deliberately left out. Reported in the document so nothing is silent."""

    path: str
    reason: str


@dataclass(slots=True)
class LanguageStat:
    language: str
    files: int
    lines: int
    size: int


@dataclass(slots=True)
class RepoInfo:
    name: str
    origin: str
    root: DirNode
    skipped: list[Skipped] = field(default_factory=list)
    generated_at: str | None = None

    @property
    def files(self) -> list[FileEntry]:
        return list(self.root.iter_files())

    @property
    def directory_count(self) -> int:
        return sum(1 for _ in self.root.iter_dirs())

    def language_stats(self) -> list[LanguageStat]:
        acc: dict[str, LanguageStat] = {}
        for f in self.root.iter_files():
            stat = acc.setdefault(f.language, LanguageStat(f.language, 0, 0, 0))
            stat.files += 1
            stat.lines += f.lines or 0
            stat.size += f.size
        return sorted(acc.values(), key=lambda s: (-s.files, s.language.casefold()))

    def files_by_language(self) -> list[tuple[str, list[FileEntry]]]:
        """Group files by type (alphabetical); inside a group keep tree order
        (directories first, then names)."""
        groups: dict[str, list[FileEntry]] = {}
        for f in self.root.iter_files():
            groups.setdefault(f.language, []).append(f)
        return sorted(groups.items(), key=lambda kv: kv[0].casefold())


def human_size(n: int) -> str:
    size = float(n)
    for unit in ("B", "KiB", "MiB", "GiB"):
        if size < 1024 or unit == "GiB":
            return f"{int(size)} B" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{n} B"  # no cover
