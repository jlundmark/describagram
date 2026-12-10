# tools

## Overview

Maintainer tooling that is not part of the shipped skill. `build_icons.py` converts the Phosphor duotone SVG icons into the shape data the renderer draws, so the skill needs no SVG parser at run time. Run it only when updating to a newer Phosphor release.

## Interface

- Usage: `python tools/build_icons.py <package>`, where `<package>` is an unpacked `@phosphor-icons/core` package folder. One positional argument, no flags, no help output. `[build_icons.py:main]`
- Requires the `svgelements` package and Python 3.9 or later (`str.removesuffix`). `[build_icons.py:main]`
- Prints one line on success: `Wrote <n> icons (<kb> KB) and tags for <m>`. `[build_icons.py:main]`
- Exit status: no explicit exit code. Any failure (missing argument, missing input file, parse error) is an uncaught exception with a traceback. `[build_icons.py:main]`
- `flatten(svg_file)`: returns a list of layers `[[opacity, polygon, ...], ...]`, one per SVG shape that yields a polygon. Each polygon is a flat list `[x0, y0, x1, y1, ...]` rounded to one decimal. `[build_icons.py:flatten]`
- `read_tags(package)`: returns `{icon_name: [tag, ...]}` parsed from `<package>/dist/index.mjs`. Tags starting with `*` are dropped. `[build_icons.py:read_tags]`
- Output `icons.json`: `{"source": "...", "grid": 256, "icons": {name: layers}}`. The icon name is the SVG file name without `-duotone`. `[build_icons.py:main]`
- Output `icon-tags.json`: `{name: [tag, ...]}`, only for names present in `icons.json`. `[build_icons.py:main]`
- Both files are minified JSON, UTF-8. `[build_icons.py:main]`

## Invariants

- Reads SVGs only from `<package>/assets/duotone/*.svg`; no other icon weight is used. `[build_icons.py:main]`
- The 256-unit grid is written as a constant and never checked against the SVG view box. `[build_icons.py:main]`
- Shapes are treated as filled polygons. Only each element's `opacity` is read (missing or empty becomes 1.0); fill and stroke are ignored. `[build_icons.py:flatten]`
- Curves are sampled at 3 to 18 points per segment depending on length. `[build_icons.py:flatten]`
- Subpaths with fewer than three points are dropped; an SVG that yields no polygons is left out. `[build_icons.py:flatten]`
- Tag parsing depends on the text layout of `dist/index.mjs` (`name: "..."` followed by `tags: [...]`). A change in that file's format yields missing tags, not an error. `[build_icons.py:read_tags]`
- The output layer format must match what `panel-diagram/scripts/render_diagram.py` reads; see [`../panel-diagram/scripts/README.md`](../panel-diagram/scripts/README.md). `[build_icons.py:flatten]`

## Side Effects

- Reads every SVG in `<package>/assets/duotone/` and `<package>/dist/index.mjs`. `[build_icons.py:main]`
- Overwrites `panel-diagram/assets/icons.json` and `panel-diagram/assets/icon-tags.json`, located relative to the script, not the current folder. Creates the folder if missing. No backup is kept. `[build_icons.py:ASSETS]`
- Not atomic: `icons.json` is written before the tag file is read, so a failure there leaves a new `icons.json` beside an old `icon-tags.json`. A wrong `<package>` path writes an `icons.json` with no icons before failing. `[build_icons.py:main]`
- No network use and no subprocesses. `[build_icons.py:main]`

## Verification

- Run: `<test-command>` (the repository has no automated tests).
- Manual check after a rebuild: `python panel-diagram/scripts/render_diagram.py --list-icons database` should list icons, then re-render an example from `examples/`.
