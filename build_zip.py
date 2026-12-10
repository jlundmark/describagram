#!/usr/bin/env python3
"""Rebuild panel-diagram.zip from the panel-diagram/ folder."""
import zipfile
from pathlib import Path

root = Path(__file__).parent
skill = root / "panel-diagram"
out = root / "panel-diagram.zip"

with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
    for path in sorted(skill.rglob("*")):
        # README.md and CLAUDE.md are notes for people changing the code, not part of the skill.
        if path.is_file() and "__pycache__" not in path.parts and path.name not in ("README.md", "CLAUDE.md"):
            zf.write(path, path.relative_to(root).as_posix())
            print(path.relative_to(root).as_posix())
print(f"Wrote {out.name}")
