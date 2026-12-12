# Changelog

All notable changes to this project are documented here.
Format based on [Keep a Changelog](https://keepachangelog.com/), versioning follows [SemVer](https://semver.org/).

## [0.1.0] - 2026-12-11

### Added
- Sources: local directory, `.zip` file, GitHub URL (`/tree/<ref>` supported), https URL to a `.zip`.
- Recursive walk of every file; order: directories first, then files grouped by type, then by name.
- Markdown and LaTeX output: tree first, then summary by type, then one entry per file.
- Content modes: `none`, `outline` (default, no source code) and `full`.
- Safe zip extraction (path traversal, symlinks, zip-bomb limits); GitHub token never forwarded across hosts.
- CI (lint, types, tests on 3 OSes, packaging, dogfooding with LaTeX compilation) and tag-driven release workflow.
