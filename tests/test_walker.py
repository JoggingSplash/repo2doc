from __future__ import annotations

import os
from pathlib import Path

import pytest

from repo2doc.models import DirNode
from repo2doc.tree import tree_lines
from repo2doc.walker import WalkOptions, build_tree


def _tree(root: Path, **kw: object) -> tuple[DirNode, WalkOptions]:
    opts = WalkOptions(**kw)  # type: ignore[arg-type]
    return build_tree(root, opts), opts


def test_directories_first_then_files_by_type_then_name(sample_repo: Path) -> None:
    root, _ = _tree(sample_repo)
    assert [d.name for d in root.dirs] == ["docs", "empty_dir", "src"]
    # Files grouped by language (case-insensitive), then name.
    order = [(f.language, f.name) for f in root.files]
    assert order == sorted(order, key=lambda t: (t[0].casefold(), t[1].casefold()))
    assert [f.name for f in root.files if f.language == "Python"] == ["z_last.py"]


def test_tree_lines_lists_directories_before_files(sample_repo: Path) -> None:
    root, _ = _tree(sample_repo)
    lines = tree_lines(root)
    top = [ln for ln in lines if ln.startswith(("├── ", "└── "))]
    assert top[0].endswith("docs/")
    first_file = next(i for i, ln in enumerate(top) if not ln.endswith("/"))
    assert all(ln.endswith("/") for ln in top[:first_file])
    assert "empty_dir/" in "\n".join(lines)


def test_every_file_is_visited_recursively(sample_repo: Path) -> None:
    root, _ = _tree(sample_repo)
    paths = {f.path for f in root.iter_files()}
    assert paths == {
        "src/pkg/mod.py",
        "src/app.js",
        "docs/guide.md",
        "README.md",
        "Makefile",
        "z_last.py",
        "a_first.txt",
        "logo.png",
    }


def test_default_ignores_are_reported_not_silent(sample_repo: Path) -> None:
    _, opts = _tree(sample_repo)
    assert any(s.path == ".git/" and s.reason == "ignored directory" for s in opts.skipped)
    root, _ = _tree(sample_repo, ignored_dirs=frozenset())
    assert ".git" in [d.name for d in root.dirs]


def test_binary_detection_and_metadata(sample_repo: Path) -> None:
    root, _ = _tree(sample_repo)
    by_path = {f.path: f for f in root.iter_files()}
    png = by_path["logo.png"]
    assert png.is_binary and png.lines is None and png.language == "Image"
    assert by_path["a_first.txt"].lines == 1  # no trailing newline still counts a line
    assert by_path["z_last.py"].lines == 1
    assert len(by_path["z_last.py"].sha256) == 64


def test_outline_only_by_default_and_none_mode(sample_repo: Path) -> None:
    root, _ = _tree(sample_repo)
    mod = next(f for f in root.iter_files() if f.path == "src/pkg/mod.py")
    assert mod.symbols == ["class Foo", "method Foo.bar", "def baz"]
    assert mod.content is None
    js = next(f for f in root.iter_files() if f.path == "src/app.js")
    assert js.symbols == ["function run", "class App"]
    md = next(f for f in root.iter_files() if f.path == "docs/guide.md")
    assert md.symbols == ["h1 Guide", "h2 Install"]  # fenced "# not a heading" ignored

    root_none, _ = _tree(sample_repo, content="none")
    assert all(not f.symbols and f.content is None for f in root_none.iter_files())


def test_full_mode_keeps_content(sample_repo: Path) -> None:
    root, _ = _tree(sample_repo, content="full")
    mod = next(f for f in root.iter_files() if f.path == "z_last.py")
    assert mod.content == "print('x')\n"
    png = next(f for f in root.iter_files() if f.path == "logo.png")
    assert png.content is None


def test_large_files_are_flagged_not_read_into_memory(sample_repo: Path) -> None:
    root, _ = _tree(sample_repo, content="full", max_file_size=5)
    mod = next(f for f in root.iter_files() if f.path == "src/pkg/mod.py")
    assert mod.too_large and mod.content is None and mod.symbols == []
    assert mod.lines == 7  # still counted by streaming


def test_exclude_patterns(sample_repo: Path) -> None:
    root, opts = _tree(sample_repo, exclude=("*.png", "docs"))
    paths = {f.path for f in root.iter_files()}
    assert "logo.png" not in paths and "docs/guide.md" not in paths
    assert {s.reason for s in opts.skipped} >= {"excluded by pattern"}


@pytest.mark.skipif(not hasattr(os, "symlink") or os.name == "nt", reason="needs POSIX symlinks")
def test_symlinks_are_not_followed(sample_repo: Path) -> None:
    os.symlink(sample_repo, sample_repo / "loop")
    os.symlink(sample_repo / "README.md", sample_repo / "link.md")
    root, opts = _tree(sample_repo)
    names = {f.name for f in root.iter_files()}
    assert "link.md" not in names and "loop" not in [d.name for d in root.dirs]
    reasons = {s.path: s.reason for s in opts.skipped}
    assert reasons["loop"].startswith("symbolic link")
    assert reasons["link.md"].startswith("symbolic link")
