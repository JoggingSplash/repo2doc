"""Markdown writer."""

from __future__ import annotations

import re

from repo2doc.models import FileEntry, RepoInfo, human_size
from repo2doc.tree import tree_lines

_FENCE_LANG = {
    "C#": "csharp",
    "C++": "cpp",
    "Objective-C": "objectivec",
    "Shell": "bash",
    "Jupyter Notebook": "json",
    "Protocol Buffers": "protobuf",
    "Terraform": "hcl",
    "LaTeX": "latex",
    "reStructuredText": "rst",
    "Makefile": "make",
}
_NO_FENCE_LANG = {"Other", "No extension", "Text", "Lockfile", "Git config", "CSV", "Binary"}


def md_code(text: str) -> str:
    """Inline code span that survives backticks inside ``text``."""
    longest = max((len(m) for m in re.findall(r"`+", text)), default=0)
    delim = "`" * (longest + 1)
    pad = " " if text.startswith("`") or text.endswith("`") else ""
    return f"{delim}{pad}{text}{pad}{delim}"


def _fence_for(content: str) -> str:
    longest = max((len(m) for m in re.findall(r"`+", content)), default=0)
    return "`" * max(3, longest + 1)


def _cell(text: str) -> str:
    return text.replace("|", "\\|")


def _fence_lang(language: str) -> str:
    if language in _NO_FENCE_LANG:
        return ""
    return _FENCE_LANG.get(language, language.lower().replace(" ", ""))


def _render_file(f: FileEntry, content_mode: str) -> list[str]:
    out = [f"#### {md_code(f.path)}", ""]
    meta = [f"{f.language}", human_size(f.size)]
    if f.lines is not None:
        meta.append(f"{f.lines} lines")
    meta.append(f"sha256 {f.sha256[:12]}")
    out.append("- " + " · ".join(meta))
    if f.is_binary:
        out.append("- Binary file: content not included")
    elif f.too_large:
        out.append("- Larger than the analysis limit: outline and content not included")
    if f.symbols:
        out.append("- Outline: " + ", ".join(md_code(s) for s in f.symbols))
    if f.content is not None:
        fence = _fence_for(f.content)
        body = f.content if f.content.endswith("\n") else f.content + "\n"
        if not f.content:
            body = ""
        out += ["", f"{fence}{_fence_lang(f.language)}", body + fence]
    out.append("")
    return out


def render_markdown(info: RepoInfo, content_mode: str = "outline") -> str:
    files = info.files
    total = sum(f.size for f in files)
    out: list[str] = [f"# Repository: {info.name}", ""]
    out.append(f"- Source: {info.origin}")
    if info.generated_at:
        out.append(f"- Generated: {info.generated_at}")
    out.append(
        f"- {len(files)} files in {info.directory_count} directories · {human_size(total)} total"
    )
    if info.skipped:
        out.append(f"- {len(info.skipped)} entries intentionally omitted (see section 4)")
    out += ["", "## How to read this document", ""]
    out += [
        "1. **Directory structure**: the complete tree. Directories come first at every level, "
        "then files grouped by type, then by name.",
        "2. **Summary by type**: counts, lines and size per file type.",
        "3. **Files by type**: one entry per file with size, line count, short SHA-256 and an "
        "outline of its symbols (classes, functions, headings, config keys).",
        "4. **Omitted entries**: anything deliberately left out, with the reason.",
        "",
    ]
    if content_mode == "full":
        out.append("Source code is included under each file entry.")
    else:
        out.append(
            "Source code is **not** included: use the outline to decide which files to ask for."
        )
    out += ["", "## 1. Directory structure", "", "```text", *tree_lines(info.root), "```", ""]

    out += ["## 2. Summary by type", "", "| Type | Files | Lines | Size |", "|---|---:|---:|---:|"]
    for s in info.language_stats():
        out.append(f"| {_cell(s.language)} | {s.files} | {s.lines} | {human_size(s.size)} |")
    out += ["", "## 3. Files by type", ""]
    for language, group in info.files_by_language():
        out += [f"### {language} ({len(group)} files)", ""]
        for f in group:
            out += _render_file(f, content_mode)

    if info.skipped:
        out += ["## 4. Omitted entries", ""]
        out += [f"- {md_code(s.path)}: {s.reason}" for s in info.skipped]
        out.append("")
    return "\n".join(out).rstrip() + "\n"
