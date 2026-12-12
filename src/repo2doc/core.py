"""source -> tree -> document text."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import datetime, timezone

from repo2doc.models import RepoInfo
from repo2doc.render_md import render_markdown
from repo2doc.render_tex import render_latex
from repo2doc.sources import open_source
from repo2doc.walker import DEFAULT_IGNORED_DIRS, WalkOptions, build_tree

FORMATS = ("md", "tex")
CONTENT_MODES = ("none", "outline", "full")


@dataclass(slots=True)
class Options:
    fmt: str = "md"
    content: str = "outline"
    ref: str | None = None
    token: str | None = None
    max_file_size: int = 2 * 1024 * 1024
    default_ignores: bool = True
    ignore_dirs: tuple[str, ...] = ()
    exclude: tuple[str, ...] = ()
    timestamp: bool = True


@dataclass(slots=True)
class Result:
    name: str
    text: str
    info: RepoInfo = field(repr=False)


def _timestamp() -> str:
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    now = (
        datetime.fromtimestamp(int(epoch), tz=timezone.utc)
        if epoch and epoch.isdigit()
        else datetime.now(timezone.utc)
    )
    return now.strftime("%Y-%m-%d %H:%M UTC")


def generate(source: str, opts: Options | None = None) -> Result:
    opts = opts or Options()
    if opts.fmt not in FORMATS:
        raise ValueError(f"unknown format {opts.fmt!r}; expected one of {FORMATS}")
    if opts.content not in CONTENT_MODES:
        raise ValueError(f"unknown content mode {opts.content!r}; expected one of {CONTENT_MODES}")

    ignored = (DEFAULT_IGNORED_DIRS if opts.default_ignores else frozenset()) | set(
        opts.ignore_dirs
    )
    with open_source(source, ref=opts.ref, token=opts.token) as src:
        walk = WalkOptions(
            content=opts.content,
            max_file_size=opts.max_file_size,
            ignored_dirs=frozenset(ignored),
            exclude=opts.exclude,
            skipped=list(src.notes),
        )
        root = build_tree(src.root, walk)
        info = RepoInfo(
            name=src.name,
            origin=src.origin,
            root=root,
            skipped=walk.skipped,
            generated_at=_timestamp() if opts.timestamp else None,
        )
        root.name = src.name  # the temp dir name is meaningless
    render = render_markdown if opts.fmt == "md" else render_latex
    return Result(name=src.name, text=render(info, opts.content), info=info)
