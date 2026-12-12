from __future__ import annotations

from pathlib import Path

from repo2doc.core import Options, generate
from repo2doc.render_md import md_code
from repo2doc.render_tex import tex_escape, tex_path


def test_markdown_structure_before_files_and_no_code_by_default(sample_repo: Path) -> None:
    text = generate(str(sample_repo), Options(timestamp=False)).text
    assert text.index("## 1. Directory structure") < text.index("## 3. Files by type")
    assert "├── docs/" in text
    assert "`class Foo`" in text and "`method Foo.bar`" in text
    assert "def baz():" not in text  # source code is not included
    assert "return 1" not in text
    assert "Generated:" not in text
    assert "## 4. Omitted entries" in text and "`.git/`" in text


def test_markdown_full_content_is_fenced_safely(sample_repo: Path) -> None:
    (sample_repo / "tricky.md").write_text("```python\nprint(1)\n```\n")
    text = generate(str(sample_repo), Options(content="full", timestamp=False)).text
    assert "````markdown\n```python\nprint(1)\n```\n````" in text
    assert "def baz():" in text


def test_groups_are_alphabetical_and_files_follow_tree_order(sample_repo: Path) -> None:
    text = generate(str(sample_repo), Options(timestamp=False)).text
    headings = [ln for ln in text.splitlines() if ln.startswith("### ")]
    assert headings == sorted(headings, key=str.casefold)
    # Within "Markdown": docs/guide.md (inside a directory) comes before README.md (root file)
    assert text.index("`docs/guide.md`") < text.index("`README.md`")


def test_md_code_handles_backticks() -> None:
    assert md_code("a`b") == "``a`b``"
    assert md_code("`x") == "`` `x ``"


def test_latex_is_escaped_and_complete(sample_repo: Path) -> None:
    (sample_repo / "weird_&_name#1.py").write_text("x = 1\n")
    result = generate(str(sample_repo), Options(fmt="tex", timestamp=False))
    tex = result.text
    assert tex.startswith("\\documentclass")
    assert tex.rstrip().endswith("\\end{document}")
    assert "weird\\_\\allowbreak{}\\&" in tex or "weird\\_" in tex
    assert "\\section{Directory structure}" in tex
    assert tex.index("\\section{Directory structure}") < tex.index("\\section{Files by type}")
    assert "|-- " in tex  # ASCII tree for LaTeX
    assert "return 1" not in tex


def test_latex_full_content_cannot_close_the_environment(sample_repo: Path) -> None:
    (sample_repo / "evil.txt").write_text("a\n\\end{RepoCode}\nb\n")
    tex = generate(str(sample_repo), Options(fmt="tex", content="full", timestamp=False)).text
    assert tex.count("\\end{RepoCode}") == tex.count("\\begin{RepoCode}")


def test_tex_escape() -> None:
    assert tex_escape("a_b & c%") == r"a\_b \& c\%"
    assert tex_escape("\\~^") == r"\textbackslash{}\textasciitilde{}\textasciicircum{}"
    assert tex_path("a/b") == "a/\\allowbreak{}b"


def test_output_is_deterministic(sample_repo: Path) -> None:
    a = generate(str(sample_repo), Options(timestamp=False)).text
    b = generate(str(sample_repo), Options(timestamp=False)).text
    assert a == b
