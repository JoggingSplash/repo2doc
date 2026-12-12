"""CLI"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from repo2doc import __version__
from repo2doc.core import CONTENT_MODES, FORMATS, Options, generate
from repo2doc.sources import SourceError


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="repo2doc",
        description="Convert a whole repository (directory, zip, GitHub URL) into a "
        "Markdown or LaTeX document that AI assistants can read: structure first, "
        "then every file (metadata and outline, not the code unless asked).",
    )
    p.add_argument("source", help="directory, .zip file, GitHub URL or https URL to a .zip")
    p.add_argument(
        "-f", "--format", choices=FORMATS, help="output format (default: from -o, else md)"
    )
    p.add_argument(
        "-o",
        "--output",
        help="output file, or '-' for stdout (default: <repo-name>.<format> in the current dir)",
    )
    p.add_argument(
        "-c",
        "--content",
        choices=CONTENT_MODES,
        default="outline",
        help="none: tree and metadata only; outline: + symbols per file (default); "
        "full: + the source code of every text file",
    )
    p.add_argument("--ref", help="branch, tag or commit for GitHub sources")
    p.add_argument("--token", help="GitHub token (default: $GITHUB_TOKEN)")
    p.add_argument(
        "--max-file-size",
        type=int,
        default=2 * 1024 * 1024,
        metavar="BYTES",
        help="files above this size get no outline/content (default: 2097152)",
    )
    p.add_argument(
        "--no-default-ignores",
        action="store_true",
        help="also include .git, node_modules, __pycache__, venvs and caches",
    )
    p.add_argument(
        "--ignore-dir", action="append", default=[], metavar="NAME", help="extra directory name"
    )
    p.add_argument(
        "--exclude", action="append", default=[], metavar="GLOB", help="glob on path or name"
    )
    p.add_argument(
        "--no-timestamp", action="store_true", help="omit the generation date (reproducible output)"
    )
    p.add_argument("-V", "--version", action="version", version=f"%(prog)s {__version__}")
    return p


def _safe_name(name: str) -> str:
    return re.sub(r"[^\w.-]+", "_", name).strip("._") or "repo"


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)

    fmt = args.format
    if fmt is None:
        suffix = Path(args.output).suffix.lower() if args.output and args.output != "-" else ""
        fmt = "tex" if suffix == ".tex" else "md"

    opts = Options(
        fmt=fmt,
        content=args.content,
        ref=args.ref,
        token=args.token,
        max_file_size=args.max_file_size,
        default_ignores=not args.no_default_ignores,
        ignore_dirs=tuple(args.ignore_dir),
        exclude=tuple(args.exclude),
        timestamp=not args.no_timestamp,
    )
    try:
        result = generate(args.source, opts)
    except SourceError as exc:
        print(f"repo2doc: error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"repo2doc: error: {exc}", file=sys.stderr)
        return 2

    if args.output == "-":
        sys.stdout.flush()
        sys.stdout.buffer.write(result.text.encode("utf-8"))
        sys.stdout.buffer.flush()
        return 0
    out_path = Path(args.output) if args.output else Path(f"{_safe_name(result.name)}.{fmt}")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(result.text, encoding="utf-8", newline="\n")
    info = result.info
    print(
        f"repo2doc: wrote {out_path} ({len(info.files)} files, "
        f"{info.directory_count} directories, {len(info.skipped)} omitted)",
        file=sys.stderr,
    )
    return 0
