from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture
def sample_repo(tmp_path: Path) -> Path:
    root = tmp_path / "demo"
    (root / "src" / "pkg").mkdir(parents=True)
    (root / "docs").mkdir()
    (root / "empty_dir").mkdir()
    (root / ".git").mkdir()
    (root / ".git" / "config").write_text("[core]\n")
    (root / "src" / "pkg" / "mod.py").write_text(
        "class Foo:\n    def bar(self):\n        pass\n\n\ndef baz():\n    return 1\n"
    )
    (root / "src" / "app.js").write_text("export function run() {}\nexport class App {}\n")
    (root / "docs" / "guide.md").write_text("# Guide\n\n## Install\n\n```\n# not a heading\n```\n")
    (root / "README.md").write_text("# Demo\n")
    (root / "Makefile").write_text("all:\n\techo hi\n")
    (root / "z_last.py").write_text("print('x')\n")
    (root / "a_first.txt").write_text("hello")
    (root / "logo.png").write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00binary")
    return root
