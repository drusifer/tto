"""Resolve a request path to a file inside a gate's folder, or None.

Everything that is not a plain, visible file strictly inside the (already resolved) root is
"not found": parent-directory climbs, absolute paths, NUL bytes, backslashes, dot-files and
dot-folders, folders without index.html, and symlinks whose target leaves the root.
"""

from __future__ import annotations

from pathlib import Path

INDEX = "index.html"


def _inside(root: Path, path: Path) -> bool:
    return path == root or root in path.parents


def resolve(root: Path, rel: str) -> Path | None:
    if "\x00" in rel or "\\" in rel:
        return None
    parts = [p for p in rel.split("/") if p not in ("", ".")]
    if rel.startswith("/") or any(p.startswith(".") for p in parts):
        return None  # leading slash, "..", and dot-files/folders
    try:
        candidate = root.joinpath(*parts).resolve()
        if not _inside(root, candidate):
            return None
        if candidate.is_dir():
            candidate = (candidate / INDEX).resolve()
            if not _inside(root, candidate):
                return None
        return candidate if candidate.is_file() else None
    except (OSError, ValueError):
        return None
