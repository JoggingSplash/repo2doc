"""LaTeX writer. Compile the result with ``xelatex`` or ``lualatex`` (UTF-8 safe)."""

from __future__ import annotations

import re

from repo2doc.models import FileEntry, RepoInfo, human_size
from repo2doc.tree import tree_lines

_TEX = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}
_CTRL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def tex_escape(text: str) -> str:
    return "".join(_TEX.get(c, c) for c in _CTRL.sub("", text))


def tex_path(text: str) -> str:
    """Escape and allow line breaks after path separators."""
    out = []
    for c in _CTRL.sub("", text):
        out.append(_TEX.get(c, c))
        if c in "/._-":
            out.append(r"\allowbreak{}")
    return "".join(out)


def _tt(text: str) -> str:
    return rf"\texttt{{{tex_path(text)}}}"


def _verbatim_safe(text: str) -> str:
    text = _CTRL.sub("", text)
    return text.replace(r"\end{RepoCode}", r"\end{RepoCode }")

# xelatex >>>
PREAMBLE = r"""\documentclass[10pt,a4paper]{article}
% Compile with xelatex or lualatex.
\usepackage{iftex}
\ifPDFTeX
  \usepackage[utf8]{inputenc}
  \usepackage[T1]{fontenc}
\else
  \usepackage{fontspec}
\fi
\usepackage[margin=2cm]{geometry}
\usepackage{fvextra}
\usepackage{longtable}
\usepackage{booktabs}
\usepackage{enumitem}
\DefineVerbatimEnvironment{RepoCode}{Verbatim}{breaklines,breakanywhere,fontsize=\footnotesize}
\setlength{\parindent}{0pt}
\setlength{\parskip}{4pt}
"""


def _render_file(f: FileEntry) -> list[str]:
    out = [rf"\subsubsection*{{{_tt(f.path)}}}", r"\begin{itemize}[nosep]"]
    meta = [tex_escape(f.language), human_size(f.size)]
    if f.lines is not None:
        meta.append(f"{f.lines} lines")
    out.append(r"\item " + "; ".join(meta) + rf"; SHA-256 \texttt{{{f.sha256[:12]}}}")
    if f.is_binary:
        out.append(r"\item Binary file: content not included")
    elif f.too_large:
        out.append(r"\item Larger than the analysis limit: outline and content not included")
    if f.symbols:
        out.append(r"\item Outline: " + ", ".join(_tt(s) for s in f.symbols))
    out.append(r"\end{itemize}")
    if f.content is not None:
        out += [r"\begin{RepoCode}", _verbatim_safe(f.content).rstrip("\n"), r"\end{RepoCode}"]
    out.append("")
    return out


def render_latex(info: RepoInfo, content_mode: str = "outline") -> str:
    files = info.files
    total = sum(f.size for f in files)
    out: list[str] = [PREAMBLE, rf"\title{{Repository: {tex_escape(info.name)}}}"]
    date = tex_escape(info.generated_at) if info.generated_at else ""
    out.append(rf"\date{{{date}}}")
    out += [r"\author{}", r"\begin{document}", r"\maketitle", ""]

    out.append(r"\begin{itemize}[nosep]")
    out.append(rf"\item Source: {_tt(info.origin)}")
    out.append(
        rf"\item {len(files)} files in {info.directory_count} directories; "
        rf"{human_size(total)} total"
    )
    if info.skipped:
        out.append(rf"\item {len(info.skipped)} entries intentionally omitted (see section 4)")
    out += [r"\end{itemize}", ""]

    out += [r"\section*{How to read this document}", r"\begin{enumerate}[nosep]"]
    out += [
        r"\item \textbf{Directory structure}: the complete tree. Directories come first at every "
        r"level, then files grouped by type, then by name.",
        r"\item \textbf{Summary by type}: counts, lines and size per file type.",
        r"\item \textbf{Files by type}: one entry per file with size, line count, short SHA-256 "
        r"and an outline of its symbols.",
        r"\item \textbf{Omitted entries}: anything deliberately left out, with the reason.",
        r"\end{enumerate}",
    ]
    if content_mode == "full":
        out.append("Source code is included under each file entry.")
    else:
        out.append(
            r"Source code is \textbf{not} included: use the outline to decide which files "
            r"to ask for."
        )
    out.append("")

    out += [r"\section{Directory structure}", r"\begin{Verbatim}[fontsize=\footnotesize]"]
    out += tree_lines(info.root, ascii_only=True)
    out += [r"\end{Verbatim}", ""]

    out += [
        r"\section{Summary by type}",
        r"\begin{longtable}{lrrr}",
        r"\toprule Type & Files & Lines & Size \\ \midrule \endhead",
    ]
    for s in info.language_stats():
        out.append(rf"{tex_escape(s.language)} & {s.files} & {s.lines} & {human_size(s.size)} \\")
    out += [r"\bottomrule", r"\end{longtable}", ""]

    out.append(r"\section{Files by type}")
    for language, group in info.files_by_language():
        out.append(rf"\subsection{{{tex_escape(language)} ({len(group)} files)}}")
        for f in group:
            out += _render_file(f)

    if info.skipped:
        out += [r"\section{Omitted entries}", r"\begin{itemize}[nosep]"]
        out += [rf"\item {_tt(s.path)}: {tex_escape(s.reason)}" for s in info.skipped]
        out += [r"\end{itemize}", ""]

    out.append(r"\end{document}")
    return "\n".join(out) + "\n"
