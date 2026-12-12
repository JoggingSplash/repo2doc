# repo2doc

Turn a whole repository into **one Markdown or LaTeX document** that an AI assistant can read well.

The document is built in the order an AI needs it:

## Install

```bash
pip install repo2doc
```

Python 3.10+. No runtime dependencies.

## Usage

```bash
# A local folder
repo2doc ./my-project -o my-project.md

# A zip file
repo2doc project.zip -f tex -o project.tex

# A GitHub repository (optionally a branch/tag/commit)
repo2doc https://github.com/owner/repo
repo2doc https://github.com/owner/repo/tree/develop
repo2doc owner-repo-url --ref v1.2.0

# Private repo or higher rate limit
GITHUB_TOKEN=ghp_xxx repo2doc https://github.com/owner/private-repo

# Include the source code too (full), or only tree + metadata (none)
repo2doc ./my-project --content full
repo2doc ./my-project --content none

# Print to stdout
repo2doc ./my-project -o -
```

| Option                   | Meaning                                                        |
|--------------------------|----------------------------------------------------------------|
| `-f md\|tex`             | Output format (default: inferred from `-o`, else `md`)         |
| `-o FILE`                | Output file, `-` for stdout (default `<repo>.<format>`)        |
| `-c none\|outline\|full` | How much of each file to include (default `outline`)           |
| `--ref REF`              | Branch, tag or commit for GitHub sources                       |
| `--exclude GLOB`         | Skip paths/names matching the glob (repeatable)                |
| `--ignore-dir NAME`      | Skip an extra directory name (repeatable)                      |
| `--no-default-ignores`   | Also walk `.git`, `node_modules`, `__pycache__`, venvs, caches |
| `--max-file-size BYTES`  | Larger files get no outline/content (default 2 MiB)            |
| `--no-timestamp`         | Reproducible output                                            |

Compile the LaTeX output with `xelatex` or `lualatex`:

```bash
xelatex project.tex
```

## Example output (Markdown)

```text
# Repository: demo
## How to read this document
## 1. Directory structure      <- complete tree, directories first
## 2. Summary by type          <- files / lines / size per type
## 3. Files by type            <- one entry per file: metadata + outline
## 4. Omitted entries          <- what was left out and why
```

## Security

* Zip extraction rejects path traversal (`../`), does not extract symlinks and enforces
  entry-count and size limits (zip-bomb guard).
* Symlinks in directories are never followed (no loops, no escaping the repo).
* The GitHub token is sent only to GitHub and is dropped on cross-host redirects.
* Only `https` downloads are accepted.

## Development

```bash
python -m pip install -e ".[dev]"
ruff check . && ruff format --check . && mypy && pytest
```

## License

MIT
