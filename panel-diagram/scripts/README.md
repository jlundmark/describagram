# panel-diagram/scripts

## Overview

The two command-line scripts the skill runs. `render_diagram.py` turns a JSON spec into a picture (column panels, boxes, routed arrows, legend, icons). `insert_into_docx.py` places a picture into an existing Word document. Both are plain Python scripts with no network use. The spec format for authors is in [`../references/spec.md`](../references/spec.md); this file records what the code enforces.

## Interface

### render_diagram.py

- Usage: `python render_diagram.py spec.json out.png [--theme light|dark] [--panels filled|outline|none] [--scale 2]` or `python render_diagram.py --list-icons [term]`. `[render_diagram.py:main]`
- `spec`, `output`: optional to the parser, but both are required unless `--list-icons` is given. `[render_diagram.py:main]`
- `--theme`: `light` or `dark`. Default: the spec's `theme`, then `light`. Overrides the spec. `[render_diagram.py:--theme]`
- `--panels`: `filled`, `outline` or `none`. Default: the spec's `panel_style`, then `filled`. Overrides the spec. `[render_diagram.py:--panels]`
- `--scale`: float, default `2.0`. The file is saved at `100 * scale` dpi. `[render_diagram.py:--scale]`
- `--list-icons [TERM]`: prints matching icon names on one comma-separated line (or `no icons match "<term>"`), then `(<hits> of <total> icons)`, and returns 0 without rendering. Any spec and output arguments are ignored. A match is a substring of the icon name or of one of its tags; the term is lower-cased. `[render_diagram.py:list_icons]` `[render_diagram.py:main]`
- Output format: chosen by matplotlib from the output file extension (`.png`, `.svg`, `.pdf` are documented). The extension is not validated. `[render_diagram.py:draw]`
- Exit codes: `0` on success; `2` for a `SpecError`, bad JSON, a file the system cannot open, or a usage error. Errors raised while drawing, a spec file that is not valid UTF-8, and non-`SpecError` exceptions in `build` (for example a non-numeric `row`) end in a traceback. `[render_diagram.py:main]`
- Messages: `OK <output> (<w>x<h> px, aspect <n>)` (the size is layout size times `--scale`, printed for SVG and PDF too) and `WARNING: <message>` on stdout; `ERROR: <message>` on stderr. `[render_diagram.py:main]`
- The only warning: connector lines still overlap after lane reordering and nudging. `[render_diagram.py:route]`

Spec keys read by the code:

| Level | Key | Rule |
|-------|-----|------|
| Top | `panels` | Required non-empty list. `[render_diagram.py:build]` |
| Top | `theme`, `panel_style` | Defaults `light`, `filled`. `[render_diagram.py:build]` |
| Top | `title`, `subtitle` | Optional, one centred line each. `[render_diagram.py:build]` |
| Top | `panel_width` | Float, default `250` pixels. `[render_diagram.py:build]` |
| Top | `legend` | Default true; drawn only if at least one edge exists. `[render_diagram.py:build]` |
| Top | `icon_badge` | Default true; tinted badge behind node icons. `[render_diagram.py:build]` |
| Top | `edge_types` | Map of name to `color`, `color_dark`, `dashed`, `label`. A new name defaults to the theme ink colour, solid, labelled with its name; `color_dark` applies only in the dark theme. A built-in name updates that built-in. `[render_diagram.py:build]` |
| Top | `edges` | Optional list. `[render_diagram.py:build]` |
| Panel | `title`, `color`, `width`, `nodes` | `color` defaults by panel position, cycling blue, orange, green, yellow, purple, teal, red, gray (`PALETTE_ORDER`); `width` multiplies `panel_width`. `[render_diagram.py:build]` |
| Node | `label` | Required. `[render_diagram.py:build]` |
| Node | `id`, `sublabel`, `icon`, `row`, `fill`, `style` | `style` is `box` (default), `dashed` or `text`; other values draw a solid box. `[render_diagram.py:Node]` `[render_diagram.py:draw]` |
| Group | `group`, `id`, `nodes` | An entry with a `group` key, whose value is the group title; `nodes` must be non-empty. `[render_diagram.py:Group]` `[render_diagram.py:build]` |
| Edge | `from`, `to` | Required ids of a node or group. `[render_diagram.py:build]` |
| Edge | `type`, `label`, `both`, `dashed` | `type` defaults to `data`. `[render_diagram.py:build]` |

- Built-in edge types: `data`, `control`, `trigger` (solid) and `dependency` (dashed). `[render_diagram.py:EDGE_DEFS]`
- Panel colours: `blue`, `orange`, `green`, `yellow`, `purple`, `red`, `teal`, `gray`. `[render_diagram.py:THEMES]`
- Importable: `SpecError`, `build(spec, theme_name=None, panel_style=None)` (returns a layout dict), `route(edges, nodes, gutters, row_y, row_h, panels_bottom)`, `draw(layout, out_path, scale)`, `load_icons()`, `list_icons(term)`, `main()`. `[render_diagram.py:build]`

### insert_into_docx.py

- Usage: `python insert_into_docx.py report.docx diagram.png [--placeholder TEXT] [--caption TEXT] [--width 6.5] [--output FILE]`. `[insert_into_docx.py:main]`
- `--placeholder`: the first paragraph containing this text (body first, then table cells) receives the picture. Only top-level tables are searched, not tables nested in cells. Without it, or with an empty string, a new paragraph is appended. The picture paragraph is always centred. `[insert_into_docx.py:--placeholder]`
- `--caption`: centred paragraph after the picture, in the `Caption` style, or italic if the document has no such style. `[insert_into_docx.py:--caption]`
- `--width`: float, inches, default `6.5`. `[insert_into_docx.py:--width]`
- `--output`: save path. Omitted means the input document is overwritten. `[insert_into_docx.py:--output]`
- Exit codes: `0` success; `2` placeholder not found or usage error; `3` python-docx not installed (raised at import, before arguments are parsed). Failures opening or saving files end in a traceback. `[insert_into_docx.py:main]`
- Messages: `OK <out>` on stdout; `ERROR: ...` on stderr. `[insert_into_docx.py:main]`

## Invariants

- The matplotlib backend is set to `Agg` before pyplot is imported. `[render_diagram.py:matplotlib.use]`
- Layout is computed in pixels at 100 dpi (`PX_PER_PT = 100 / 72`); text is measured in `DejaVu Sans`, and those measurements set wrapping and box sizes. Changing the font changes every layout. `[render_diagram.py:FONT]`
- Icon data is read from `../assets/icons.json` relative to the script, so `scripts/` and `assets/` must stay siblings. It is loaded only when a node has an `icon` or `--list-icons` is used; a missing file then raises `SpecError`. `[render_diagram.py:ASSETS]` `[render_diagram.py:load_icons]`
- Icon shape format: each icon is a list of layers `[opacity, polygon, ...]`, polygons are flat `x, y` lists on a 256-unit grid. `tools/build_icons.py` must keep writing this shape. `[render_diagram.py:draw_icon]`
- Node and group ids share one namespace across all panels; a duplicate raises `SpecError`. An item without an `id` cannot be an edge endpoint. `[render_diagram.py:build]`
- `row` values must strictly increase down a panel, including across groups, so two nodes in one panel can never share a row; a violation raises `SpecError`. Rows are one grid shared by all panels. `[render_diagram.py:build]`
- `build` raises `SpecError` for: unknown theme, unknown panel style, missing or empty `panels`, unknown panel colour, node without `label`, unknown icon (with close-match suggestions), group without nodes, a diagram with no nodes, an edge with an unknown id or unknown type, and an edge from a node or group to itself. `[render_diagram.py:build]`
- A group nested inside a group is not supported: its entry is treated as a node and fails for lack of `label`. `[render_diagram.py:build]`
- Lane order in a gutter is searched by permutation only for 2 to 6 edges; the overlap warning fires at a clutter score of 10 or more. `[render_diagram.py:route]`
- `--placeholder` replaces all runs of the first matching paragraph, not only the placeholder text; headers and footers are not searched. `[insert_into_docx.py:main]` `[insert_into_docx.py:all_paragraphs]`

## Side Effects

- Reads the spec file, `../assets/icons.json`, and for `--list-icons` also `../assets/icon-tags.json` (silently treated as empty if unreadable). `[render_diagram.py:load_icons]`
- Writes the picture to the output path, overwriting an existing file. `[render_diagram.py:draw]`
- Sets the process-wide matplotlib backend at import time. `[render_diagram.py:matplotlib.use]`
- Caches text widths and icon data in memory for the life of the process; nothing is cached on disk. `[render_diagram.py:text_width]`
- `route` mutates the edge dicts it is given. `[render_diagram.py:route]`
- `insert_into_docx.py` reads the document and picture, then writes `--output` or overwrites the input document in place. `[insert_into_docx.py:--output]`
- Both scripts print to stdout and stderr and end with `sys.exit`. Neither uses the network. `[render_diagram.py:main]` `[insert_into_docx.py:main]`

## Verification

- Run: `<test-command>` (the repository has no automated tests).
- Manual check, from the repository root: `python panel-diagram/scripts/render_diagram.py examples/order-pipeline.json out.png` should print a line starting with `OK`.
