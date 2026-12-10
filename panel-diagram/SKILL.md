---
name: panel-diagram
description: Create clean architecture diagrams as PNG pictures, in a light or dark theme, with icons, colored column panels (or no panels), boxes, arrows and a legend, and insert them into Word documents. Use this skill whenever the user asks for an architecture diagram, system diagram, solution overview, component diagram, data-flow or integration diagram, or any boxes-and-arrows picture, especially when the result will go into a Word document, report, as-built or design document, PDF or slide, or when they ask for a light, dark, white-background or print-friendly diagram. Also use it when a document you are building has a section that calls for a diagram, even if the user did not ask for one by name.
---

# Panel Diagram

Draw an architecture diagram as a picture file, in a light or dark theme, then place it in a document.

The diagram is a row of colored column panels (for example "User Interface", "Automation", "Data"). Each panel holds a stack of boxes, each with an optional icon. Arrows connect the boxes, and a legend explains the arrow colors. You describe the diagram in a small JSON file; a bundled script does the layout and drawing, so you never compute coordinates.

## Workflow

1. **Plan the content.** Work out the panels (3 to 5 reads best), the boxes in each, and the arrows. Take names from the user's material; do not invent components.
2. **Write the spec** as a JSON file. Start from the example below. `references/spec.md` has every option.
3. **Render it:**
   ```bash
   python scripts/render_diagram.py diagram.json diagram.png
   ```
   The script needs only matplotlib. If the import fails, run `pip install matplotlib` and retry.
4. **Look at the picture** before using it. Open the PNG and check it the way a reader would: every label readable, arrows going where intended, nothing overlapping. Fix the spec and re-render until it is clean. This step matters because layout problems are only visible in the picture, never in the JSON.
5. **Deliver it**: insert it into the Word document (below), or hand over the PNG.

If the script prints `ERROR`, the message names the node or edge at fault. If it prints `WARNING`, the picture was written but some lines overlap; see "Fixing a crowded diagram".

## Minimal spec

```json
{
  "title": "Order Processing",
  "subtitle": "Optional one-line description",
  "panels": [
    {"title": "Clients", "color": "gray", "nodes": [
      {"id": "web", "label": "Web Shop", "sublabel": "Browser", "icon": "globe"}
    ]},
    {"title": "Services", "color": "green", "nodes": [
      {"id": "api", "label": "Order API", "icon": "hard-drives"},
      {"id": "worker", "label": "Worker", "sublabel": "Background jobs"}
    ]},
    {"title": "Data", "color": "purple", "nodes": [
      {"id": "db", "label": "Orders Database", "icon": "database", "row": 1}
    ]}
  ],
  "edges": [
    {"from": "web", "to": "api", "label": "HTTPS"},
    {"from": "api", "to": "worker", "type": "control"},
    {"from": "worker", "to": "db"}
  ]
}
```

Key points:

- **Panels** run left to right in the order listed. Colors: `blue`, `orange`, `green`, `yellow`, `purple`, `teal`, `red`, `gray`.
- **Nodes** stack top to bottom. `label` is the bold name; `sublabel` is one short line of detail. Text wraps automatically.
- **Rows** are shared across panels. A node sits on the next free row unless you set `"row"`. Two connected nodes on the same row get a straight horizontal arrow, so use `row` to line them up.
- **Groups** put a dashed, titled box around several nodes: `{"group": "Chat Agent", "id": "agent", "nodes": [...]}`. Arrows can point at the group's `id` or at a node inside it.
- **Edges** have a `type` that sets the color and legend entry: `data` (blue, the default), `control` (green), `trigger` (orange), `dependency` (gray, dashed). Add `"both": true` for a two-way arrow. Define your own types under `"edge_types"`.

## Theme and panel style

Two top-level spec keys set the look. Both can also be overridden on the command line, so one spec can produce every version:

```bash
python scripts/render_diagram.py diagram.json diagram-dark.png --theme dark --panels none
```

| Key | Values | Effect |
|-----|--------|--------|
| `"theme"` | `light` (default), `dark` | Light has a white background. Dark has a deep navy background with light text. |
| `"panel_style"` | `filled` (default), `outline`, `none` | `filled` draws tinted panels with white boxes. `outline` draws panel borders only. `none` draws no panels: only a colored heading per column, and the boxes take the column's color. |

Choosing: use `light` for anything printed or going into a Word document or PDF, unless the user asks for dark, because dark backgrounds print poorly and clash with white pages. Use `dark` for slides, screens and dark-themed sites. Use `none` for a lighter, more open look or when the columns are loose categories; keep panels when the grouping itself is the point (layers, tiers, trust boundaries). If the user asks for both versions, render twice from the same spec.

## Icons

Add `"icon": "<name>"` to a node to draw an icon at the left of the box. About 1,500 open-source Phosphor icons are bundled in their two-tone style. Each sits on a soft rounded badge and takes the column's accent color, in both themes.

Icon names are specific, so search rather than guess:

```bash
python scripts/render_diagram.py --list-icons database
```

The search matches names and descriptive tags (so `storage`, `login` or `message` also find things). An unknown name stops the render with suggestions.

Commonly useful names: `user`, `users`, `globe`, `monitor`, `device-mobile`, `chat-circle`, `robot`, `brain`, `hard-drives` (server), `cloud`, `database`, `hard-drive`, `stack`, `folder`, `file-text`, `magnifying-glass`, `flow-arrow`, `tree-structure`, `network`, `plugs-connected`, `code`, `terminal-window`, `cpu`, `package`, `cube`, `function`, `queue`, `lock`, `key`, `shield-check`, `envelope`, `bell`, `calendar-check`, `clock`, `lightning`, `pulse`, `gear`, `credit-card`, `shopping-cart`, `buildings`.

Use icons on every node or on none; a mix looks unfinished. Pick by what the thing is (a database, a person, a queue), and reuse the same icon for the same kind of thing.

The set also has some brand marks, named with a `-logo` suffix (search `--list-icons logo`), for example `microsoft-teams-logo`, `slack-logo` or `github-logo`. Use one only for that actual product. There are no icons for individual cloud services such as specific Azure or AWS resources, so use the generic icon and name the service in the label.

Set `"icon_badge": false` at the top level to draw the icons without the badge behind them.

## Writing a good diagram

- Keep labels short: 1 to 4 words for a label, under about 8 for a sublabel. Long text makes tall boxes and a cramped picture. Put detail in the document's prose instead.
- Order the panels so most arrows go to a neighboring panel. Arrows that jump over a panel are supported but add clutter.
- Aim for at most 5 or 6 nodes per panel and about 15 arrows in total. Beyond that, split the subject into two diagrams (for example an overview and a detail view).
- Label only the arrows that need explaining. Edge labels of 1 to 3 words work best.
- Use arrow types consistently, since the legend is generated from the types you use.

## Fixing a crowded diagram

Try these in order, re-rendering after each:

1. Set `"row"` so connected nodes in neighboring panels share a row.
2. Reorder panels, or the nodes within a panel, so connected things sit closer together.
3. Remove edge labels that restate the obvious.
4. Widen everything with `"panel_width": 290` at the top level, or one panel with `"width": 1.3` on that panel.
5. Split the diagram in two.

## Inserting into a Word document

For a document that already exists, use the bundled helper. It keeps the document's template, styles, headers and footers intact:

```bash
python scripts/insert_into_docx.py report.docx diagram.png \
  --placeholder "[[DIAGRAM]]" --caption "Figure 1: Solution architecture"
```

- With `--placeholder`, the paragraph containing that text is replaced by the picture. Without it, the picture is appended at the end.
- `--width` is in inches; the default 6.5 fills a Letter or A4 page with 1 inch margins. Use about 9 for a landscape page.
- The helper needs python-docx (`pip install python-docx`).

If you are building the document with another tool or skill (python-docx directly, docx-js, a company template skill), insert the PNG with that tool's normal picture method instead. Set only the width and keep the aspect ratio; the render script prints the aspect ratio (width divided by height) for tools that need both dimensions. For a 6.5 inch wide picture, height = 6.5 / aspect.

Diagrams much wider than tall (aspect above about 2.2) get small on a portrait page. Either reduce the number of panels or put the figure on a landscape page.

## Other outputs

The output format follows the file extension: `.png` (default, 200 dpi, right for Word and slides), `.svg` or `.pdf` (vector). Pass `--scale 3` for a sharper PNG for large-format printing.

## Limits

- Icons cover general concepts and a few brand marks; there are no icons for individual cloud services.
- The layout is columns of stacked boxes. It does not draw sequence diagrams, flowcharts with decision diamonds, org charts or free-form layouts.
- The output is a picture. To change it, edit the JSON spec and render again, so keep the spec file next to the picture.
