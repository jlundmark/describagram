# Diagram spec reference

The spec is one JSON object. Only `panels` is required.

## Top level

| Key | Type | Default | Meaning |
|-----|------|---------|---------|
| `title` | string | none | Large heading above the diagram |
| `subtitle` | string | none | One gray line under the title |
| `panels` | list | required | Column panels, left to right |
| `edges` | list | `[]` | Arrows between nodes |
| `edge_types` | object | built-ins | Add or override arrow types |
| `panel_width` | number | `250` | Base panel width in layout pixels |
| `legend` | boolean | `true` | Set `false` to hide the legend |
| `theme` | string | `light` | `light` or `dark`. `--theme` on the command line overrides it |
| `icon_badge` | boolean | `true` | Set `false` to draw icons without the rounded badge behind them |
| `panel_style` | string | `filled` | `filled`, `outline` or `none`. `--panels` on the command line overrides it |

If every panel's `title` is empty, the heading row is left out entirely.

## Panel

| Key | Type | Default | Meaning |
|-----|------|---------|---------|
| `title` | string | `""` | Panel heading (wraps if long) |
| `color` | string | cycles | `blue`, `orange`, `green`, `yellow`, `purple`, `teal`, `red`, `gray` |
| `width` | number | `1` | Multiplier on `panel_width`, e.g. `1.3` or `0.8` |
| `nodes` | list | `[]` | Nodes and groups, top to bottom |

## Node

| Key | Type | Default | Meaning |
|-----|------|---------|---------|
| `id` | string | none | Needed only if an edge refers to the node. Must be unique |
| `label` | string | required | Bold name. Use `\n` to force a line break |
| `sublabel` | string | none | Smaller gray detail line |
| `row` | integer | next free | Grid row, counted from 0. Must increase down the panel |
| `style` | string | `box` | `box`, `dashed` (external or optional item), `text` (no border) |
| `fill` | hex color | theme | Background color, e.g. `"#fff7ed"`. Avoid it if the diagram must work in both themes |
| `icon` | string | none | Name of a bundled Phosphor icon, drawn at the left of the box. Find names with `--list-icons <term>` |

Rows are shared by all panels, and each row is as tall as its tallest node. Leaving rows empty in a panel is fine; it is how you push a node down to line up with a node in another panel.

## Group

A group is an entry in a panel's `nodes` list that wraps other nodes in a dashed, titled container.

| Key | Type | Meaning |
|-----|------|---------|
| `group` | string | Title shown at the top of the container |
| `id` | string | Optional. Lets edges attach to the container itself |
| `nodes` | list | The nodes inside (groups cannot be nested) |

## Edge

| Key | Type | Default | Meaning |
|-----|------|---------|---------|
| `from` | id | required | Source node or group |
| `to` | id | required | Target node or group (arrowhead end) |
| `type` | string | `data` | Arrow type; sets color and legend entry |
| `label` | string | none | Short text on the line |
| `both` | boolean | `false` | Arrowheads at both ends |
| `dashed` | boolean | per type | Override the type's line style for this edge |

Built-in types: `data` (blue, "Data flow"), `control` (green, "Control flow"), `trigger` (orange, "Trigger"), `dependency` (gray dashed, "Dependency").

## Custom edge types

```json
"edge_types": {
  "async": {"color": "#8b5cf6", "dashed": true, "label": "Async event"},
  "data": {"label": "Request"}
}
```

A new name defines a new type. An existing name overrides only the keys you give, which is how you rename a legend entry. Add `"color_dark"` to give a custom type a different color in the dark theme.

## How arrows are routed

Knowing this helps you arrange nodes so the result is tidy:

- **Same panel, neighbors:** a straight vertical arrow.
- **Same panel, with a node in between:** a bracket that loops around the side.
- **Neighboring panels:** out the side, along the gap between the panels, into the target. If both nodes are on the same row, the arrow is a single straight line.
- **Panels further apart:** the line crosses the panels in between along a clear row, or through the space between rows if the direct paths are blocked.

Lines are spread apart automatically when several share a gap. If two still overlap, the script prints a `WARNING`.
