from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

from repo2doc.cli import main


def test_cli_dir_to_markdown_file(sample_repo: Path, tmp_path: Path) -> None:
    out = tmp_path / "out" / "demo.md"
    assert main([str(sample_repo), "-o", str(out), "--no-timestamp"]) == 0
    assert out.read_text(encoding="utf-8").startswith("# Repository: demo")


def test_cli_format_inferred_from_extension(sample_repo: Path, tmp_path: Path) -> None:
    out = tmp_path / "demo.tex"
    assert main([str(sample_repo), "-o", str(out)]) == 0
    assert out.read_text(encoding="utf-8").startswith("\\documentclass")


def test_cli_zip_input_and_stdout(
    sample_repo: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    z = tmp_path / "demo.zip"
    with zipfile.ZipFile(z, "w") as zf:
        for p in sample_repo.rglob("*"):
            if p.is_file():
                zf.write(p, Path("demo-main") / p.relative_to(sample_repo))
    assert main([str(z), "-o", "-", "--no-timestamp", "-c", "none"]) == 0
    captured = capsys.readouterr().out
    assert "# Repository: demo-main" in captured
    assert "Outline:" not in captured


def test_cli_default_output_name(
    sample_repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    assert main([str(sample_repo), "-f", "md"]) == 0
    assert (tmp_path / "demo.md").exists()


def test_cli_errors_return_code_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["definitely-not-a-source", "-o", str(tmp_path / "x.md")]) == 2
    assert "cannot resolve" in capsys.readouterr().err
