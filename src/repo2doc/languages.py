"""file-type detection and lightweight symbol extraction"""

from __future__ import annotations

import ast
import json
import re
from collections.abc import Callable

MAX_SYMBOLS = 60

_TEXT_EXT: dict[str, str] = {}

# fucking crap
for _lang, _exts in {
    "Python": ".py .pyi .pyw",
    "JavaScript": ".js .mjs .cjs .jsx",
    "TypeScript": ".ts .tsx .mts .cts",
    "Go": ".go",
    "Rust": ".rs",
    "Java": ".java",
    "Kotlin": ".kt .kts",
    "Scala": ".scala",
    "C#": ".cs",
    "C": ".c .h",
    "C++": ".cpp .cc .cxx .hpp .hh .hxx",
    "Objective-C": ".m .mm",
    "Swift": ".swift",
    "Ruby": ".rb .rake .gemspec",
    "PHP": ".php",
    "Dart": ".dart",
    "Lua": ".lua",
    "R": ".r",
    "Elixir": ".ex .exs",
    "Haskell": ".hs",
    "Shell": ".sh .bash .zsh .fish",
    "PowerShell": ".ps1 .psm1",
    "Batch": ".bat .cmd",
    "SQL": ".sql",
    "HTML": ".html .htm",
    "CSS": ".css",
    "SCSS": ".scss .sass .less",
    "Vue": ".vue",
    "Svelte": ".svelte",
    "Markdown": ".md .markdown",
    "reStructuredText": ".rst",
    "LaTeX": ".tex .sty .cls .bib",
    "JSON": ".json .jsonc .json5",
    "YAML": ".yaml .yml",
    "TOML": ".toml",
    "INI": ".ini .cfg .conf .properties",
    "XML": ".xml .xsd .xsl .svg",
    "CSV": ".csv .tsv",
    "Text": ".txt .log",
    "Lockfile": ".lock",
    "Jupyter Notebook": ".ipynb",
    "Terraform": ".tf .tfvars",
    "Protocol Buffers": ".proto",
    "GraphQL": ".graphql .gql",
}.items():
    for _e in _exts.split():
        _TEXT_EXT[_e] = _lang

_BINARY_EXT: dict[str, str] = {}
for _lang, _exts in {
    "Image": ".png .jpg .jpeg .gif .bmp .ico .webp .tif .tiff .icns .heic",
    "PDF": ".pdf",
    "Archive": ".zip .tar .gz .tgz .bz2 .xz .7z .rar .jar .war .whl",
    "Font": ".ttf .otf .woff .woff2 .eot",
    "Audio/Video": ".mp3 .wav .ogg .flac .mp4 .mov .avi .mkv .webm",
    "Compiled": ".exe .dll .so .dylib .o .a .class .pyc .wasm .bin",
}.items():
    for _e in _exts.split():
        _BINARY_EXT[_e] = _lang

_BY_NAME = {
    "dockerfile": "Dockerfile",
    "makefile": "Makefile",
    "gnumakefile": "Makefile",
    "justfile": "Makefile",
    "jenkinsfile": "Groovy",
    "gemfile": "Ruby",
    "rakefile": "Ruby",
    "license": "Text",
    "licence": "Text",
    "notice": "Text",
    "authors": "Text",
    "codeowners": "Text",
    ".gitignore": "Git config",
    ".gitattributes": "Git config",
    ".gitmodules": "Git config",
    ".dockerignore": "Git config",
    ".editorconfig": "INI",
}


def detect_language(name: str, ext: str, is_binary: bool) -> str:
    """Return the type label used to group a file. Binary content always wins over names."""
    if is_binary:
        return _BINARY_EXT.get(ext, "Binary")
    by_name = _BY_NAME.get(name.lower())
    if by_name:
        return by_name
    if ext in _TEXT_EXT:
        return _TEXT_EXT[ext]
    if ext in _BINARY_EXT:  # e.g. a .png that is not really binary
        return _BINARY_EXT[ext]
    return "Other" if ext else "No extension"


# --------------------------------------------------------------------------- symbols

Pattern = tuple[str, "re.Pattern[str]"]


def _p(kind: str, rx: str) -> Pattern:
    return kind, re.compile(rx, re.MULTILINE)


_JS = [
    _p("class", r"^\s*(?:export\s+)?(?:default\s+)?(?:abstract\s+)?class\s+(\w+)"),
    _p("function", r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\*?\s+(\w+)"),
    _p("const", r"^\s*export\s+(?:const|let|var)\s+(\w+)"),
    _p("interface", r"^\s*(?:export\s+)?interface\s+(\w+)"),
    _p("type", r"^\s*(?:export\s+)?type\s+(\w+)\s*(?:<[^>]*>)?\s*="),
    _p("enum", r"^\s*(?:export\s+)?(?:const\s+)?enum\s+(\w+)"),
]
_JVM = [
    _p("type", r"^\s*(?:[\w@()\"=, ]+\s+)*?(?:class|interface|enum|record|object|trait)\s+(\w+)"),
    _p("fun", r"^\s*(?:[\w]+\s+)*fun\s+(?:<[^>]*>\s*)?(?:[\w.]+\.)?(\w+)\s*\("),
    _p("def", r"^\s*(?:[\w]+\s+)*def\s+(\w+)"),
]
_CSHARP = [
    _p(
        "type",
        r"^\s*(?:(?:public|private|protected|internal|static|abstract|sealed|partial|"
        r"readonly|unsafe|new)\s+)*(?:class|interface|enum|record|struct)\s+(\w+)",
    ),
]
_C = [_p("type", r"^\s*(?:typedef\s+)?(?:class|struct|enum|namespace|union)\s+(\w+)")]
_GO = [
    _p("func", r"^func\s+(?:\([^)]*\)\s*)?(\w+)"),
    _p("type", r"^type\s+(\w+)\s+(?:struct|interface)"),
]
_RUST = [
    _p("fn", r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?(?:unsafe\s+)?fn\s+(\w+)"),
    _p("struct", r"^\s*(?:pub(?:\([^)]*\))?\s+)?struct\s+(\w+)"),
    _p("enum", r"^\s*(?:pub(?:\([^)]*\))?\s+)?enum\s+(\w+)"),
    _p("trait", r"^\s*(?:pub(?:\([^)]*\))?\s+)?trait\s+(\w+)"),
    _p("mod", r"^\s*(?:pub(?:\([^)]*\))?\s+)?mod\s+(\w+)"),
]
_RUBY = [_p("def", r"^\s*(?:class|module|def)\s+([\w:.]+)")]
_PHP = [_p("def", r"^\s*(?:abstract\s+|final\s+)?(?:class|interface|trait|function)\s+(\w+)")]
_SHELL = [_p("function", r"^\s*(?:function\s+)?([A-Za-z_][\w-]*)\s*\(\)\s*\{?")]
_SQL = [
    _p(
        "create",
        r"(?i)^\s*create\s+(?:or\s+replace\s+)?(?:table|view|function|procedure|index)"
        r"\s+(?:if\s+not\s+exists\s+)?([\w.\"]+)",
    )
]
_YAML = [_p("key", r"^([A-Za-z_][\w.-]*):")]
_TOML = [_p("table", r"^\[\[?([^\]]+)\]\]?\s*$")]
_PROTO = [_p("def", r"^\s*(?:message|service|enum)\s+(\w+)")]
_TF = [_p("block", r'^(?:resource|module|variable|output|data)\s+"?([\w-]+)"?(?:\s+"([\w-]+)")?')]

_REGEX_BY_LANGUAGE: dict[str, list[Pattern]] = {
    "JavaScript": _JS,
    "TypeScript": _JS,
    "Vue": _JS,
    "Svelte": _JS,
    "Java": _JVM,
    "Kotlin": _JVM,
    "Scala": _JVM,
    "C#": _CSHARP,
    "C": _C,
    "C++": _C,
    "Objective-C": _C,
    "Go": _GO,
    "Rust": _RUST,
    "Ruby": _RUBY,
    "PHP": _PHP,
    "Shell": _SHELL,
    "SQL": _SQL,
    "YAML": _YAML,
    "TOML": _TOML,
    "Protocol Buffers": _PROTO,
    "Terraform": _TF,
}


def _python_symbols(text: str) -> list[str]:
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return _regex_symbols(
            text,
            [
                _p("class", r"^class\s+(\w+)"),
                _p("def", r"^(?:async\s+)?def\s+(\w+)"),
            ],
        )
    out: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            out.append(f"class {node.name}")
            for sub in node.body:
                if isinstance(sub, ast.FunctionDef | ast.AsyncFunctionDef):
                    out.append(f"method {node.name}.{sub.name}")
        elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            out.append(f"def {node.name}")
    return out


def _markdown_symbols(text: str) -> list[str]:
    out: list[str] = []
    in_fence = False
    for line in text.splitlines():
        stripped = line.lstrip()
        if stripped.startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = re.match(r"^(#{1,6})\s+(.+?)\s*#*\s*$", line)
        if m:
            out.append(f"h{len(m.group(1))} {m.group(2)}")
    return out


def _json_symbols(text: str) -> list[str]:
    try:
        data = json.loads(text)
    except ValueError:
        return []
    if isinstance(data, dict):
        return [f"key {k}" for k in data]
    return []


def _regex_symbols(text: str, patterns: list[Pattern]) -> list[str]:
    found: list[tuple[int, str]] = []
    for kind, rx in patterns:
        for m in rx.finditer(text):
            groups = [g for g in m.groups() if g]
            if groups:
                found.append((m.start(), f"{kind} {'.'.join(groups)}"))
    found.sort()
    return [s for _, s in found]


_SPECIAL: dict[str, Callable[[str], list[str]]] = {
    "Python": _python_symbols,
    "Markdown": _markdown_symbols,
    "JSON": _json_symbols,
}


def extract_symbols(language: str, text: str) -> list[str]:
    """Return a short outline of text."""
    special = _SPECIAL.get(language)
    if special is not None:
        symbols = special(text)
    else:
        patterns = _REGEX_BY_LANGUAGE.get(language)
        symbols = _regex_symbols(text, patterns) if patterns else []
    if len(symbols) > MAX_SYMBOLS:
        extra = len(symbols) - MAX_SYMBOLS
        symbols = [*symbols[:MAX_SYMBOLS], f"... (+{extra} more)"]
    return symbols
