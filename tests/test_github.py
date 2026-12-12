"""GitHub / URL sources, with the network mocked out."""

from __future__ import annotations

import urllib.request
import zipfile
from pathlib import Path

import pytest

from repo2doc import sources
from repo2doc.sources import SourceError, open_source


def _fake_download(calls: list[tuple[str, dict[str, str]]]):  # type: ignore[no-untyped-def]
    def fake(url: str, dest: Path, headers: dict[str, str]) -> None:
        calls.append((url, headers))
        with zipfile.ZipFile(dest, "w") as zf:
            zf.writestr("octo-cat-abc123/README.md", "# Cat\n")
            zf.writestr("octo-cat-abc123/src/main.py", "def main(): ...\n")

    return fake


def test_github_url_downloads_zipball_and_unwraps(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, dict[str, str]]] = []
    monkeypatch.setattr(sources, "_download", _fake_download(calls))
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    with open_source("https://github.com/octo/cat/tree/feature/x") as src:
        assert src.name == "cat"
        assert src.origin == "https://github.com/octo/cat @ feature/x"
        assert (src.root / "src" / "main.py").exists()
    url, headers = calls[0]
    assert url == "https://api.github.com/repos/octo/cat/zipball/feature/x"
    assert "Authorization" not in headers


def test_ref_option_overrides_and_token_is_sent(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, dict[str, str]]] = []
    monkeypatch.setattr(sources, "_download", _fake_download(calls))
    monkeypatch.setenv("GITHUB_TOKEN", "secret")
    with open_source("https://github.com/octo/cat", ref="v1.0"):
        pass
    url, headers = calls[0]
    assert url.endswith("/zipball/v1.0")
    assert headers["Authorization"] == "Bearer secret"


def test_plain_zip_url(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, dict[str, str]]] = []
    monkeypatch.setattr(sources, "_download", _fake_download(calls))
    with open_source("https://example.com/files/proj.zip") as src:
        assert src.name == "proj"
        assert (src.root / "README.md").exists()
    assert calls[0][0] == "https://example.com/files/proj.zip"


def test_non_https_is_refused(tmp_path: Path) -> None:
    with pytest.raises(SourceError, match="https"):
        sources._download("http://example.com/a.zip", tmp_path / "a.zip", {})


def test_token_is_dropped_on_cross_host_redirect() -> None:
    handler = sources._DropAuthOnCrossHost()
    req = urllib.request.Request(
        "https://api.github.com/repos/o/r/zipball", headers={"Authorization": "Bearer secret"}
    )
    new = handler.redirect_request(
        req,
        None,
        302,
        "Found",
        {},
        "https://codeload.github.com/o/r/legacy.zip/abc",  # type: ignore[arg-type]
    )
    assert new is not None and "Authorization" not in {k.title() for k in new.headers}

    same = handler.redirect_request(
        req,
        None,
        302,
        "Found",
        {},
        "https://api.github.com/other",  # type: ignore[arg-type]
    )
    assert same is not None and same.get_header("Authorization") == "Bearer secret"
