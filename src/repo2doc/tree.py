"""Directory tree rendering shared by the Markdown and LaTeX writers."""

from __future__ import annotations

from repo2doc.models import DirNode


def tree_lines(root: DirNode, *, ascii_only: bool = False) -> list[str]:
    """Render root as a tree. Directories are listed first and end with "/"."""
    if ascii_only:
        branch, last, vert = "|-- ", "`-- ", "|   "
    else:
        branch, last, vert = "├── ", "└── ", "│   "
    blank = "    "
    lines = [f"{root.name}/"]

    def walk(node: DirNode, prefix: str) -> None:
        children: list[tuple[str, DirNode | None]] = [(d.name + "/", d) for d in node.dirs]
        children += [(f.name, None) for f in node.files]
        for i, (label, sub) in enumerate(children):
            is_last = i == len(children) - 1
            lines.append(prefix + (last if is_last else branch) + label)
            if sub is not None:
                walk(sub, prefix + (blank if is_last else vert))

    walk(root, "")
    return lines
