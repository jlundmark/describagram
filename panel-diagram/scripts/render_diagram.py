#!/usr/bin/env python3
"""Render a light-theme, panel-style architecture diagram from a JSON spec.

Usage:
    python render_diagram.py spec.json out.png [--theme light|dark]
        [--panels filled|outline|none] [--scale 2]
    python render_diagram.py --list-icons [search term]

The output format follows the file extension (.png, .svg or .pdf).
Only matplotlib is required. See references/spec.md for the spec format.
Icons are Phosphor duotone icons (MIT License), bundled as assets/icons.json.
"""
import argparse
import difflib
import itertools
import json
import sys
from functools import lru_cache
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.font_manager import FontProperties  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import FancyBboxPatch, PathPatch, Polygon  # noqa: E402
from matplotlib.path import Path as MplPath  # noqa: E402
from matplotlib.textpath import TextPath  # noqa: E402

# Layout is done in pixels at 100 dpi, so one point is 100/72 pixels.
PX_PER_PT = 100 / 72
FONT = "DejaVu Sans"  # ships with matplotlib, so it is always available

ASSETS = Path(__file__).resolve().parent.parent / "assets"

# Each palette entry is (panel fill, panel border, accent used for icons).
THEMES = {
    "light": {
        "bg": "#ffffff", "ink": "#1f2937", "title": "#111827", "muted": "#4b5563",
        "node_fill": "#ffffff", "node_border": "#8b95a5", "tint_nodes": True,
        "group_fill": (1, 1, 1, 0.45), "group_border": "#475569",
        "legend_border": "#9ca3af", "badge_alpha": 0.13,
        "palette": {
            "blue": ("#dbe7f5", "#8aa9d0", "#2f6db5"),
            "orange": ("#f8e3cf", "#d9a877", "#c2681c"),
            "green": ("#d6ebe3", "#84b8a4", "#2f8f6b"),
            "yellow": ("#fbf1cc", "#d8c06a", "#a8870f"),
            "purple": ("#e7e0f4", "#a999cf", "#6d4fc2"),
            "red": ("#f8dedd", "#d79a97", "#c0433d"),
            "teal": ("#d3ecef", "#7fb7bf", "#1f8a99"),
            "gray": ("#eceff3", "#a7b0bd", "#4b5563"),
        },
        "edges": {"data": "#2f6db5", "control": "#4f9a3a", "trigger": "#d9822b", "dependency": "#6b7280"},
    },
    "dark": {
        "bg": "#17181a", "ink": "#e4e4e1", "title": "#f4f4f2", "muted": "#9c9fa5",
        "node_fill": "#222326", "node_border": "#4c4f55", "tint_nodes": False,
        "group_fill": (1, 1, 1, 0.05), "group_border": "#7c8087",
        "legend_border": "#3a3c41", "badge_alpha": 0.2,
        "palette": {
            "blue": ("#16263f", "#3b6aa8", "#7fb2f0"),
            "orange": ("#3a2616", "#a8642a", "#f0a868"),
            "green": ("#12302a", "#2f8a6c", "#6fd3ae"),
            "yellow": ("#33290f", "#a08a2a", "#e6cc66"),
            "purple": ("#261d40", "#6f58b5", "#b7a2f2"),
            "red": ("#3a1a1c", "#a84a48", "#f08f8c"),
            "teal": ("#10303a", "#2c8794", "#6fd0de"),
            "gray": ("#1f2733", "#5b6676", "#aab4c2"),
        },
        "edges": {"data": "#60a5fa", "control": "#6dcf5b", "trigger": "#f5a352", "dependency": "#9ca3af"},
    },
}
PALETTE_ORDER = ["blue", "orange", "green", "yellow", "purple", "teal", "red", "gray"]
PANEL_STYLES = ("filled", "outline", "none")

EDGE_DEFS = {
    "data": {"dashed": False, "label": "Data flow"},
    "control": {"dashed": False, "label": "Control flow"},
    "trigger": {"dashed": False, "label": "Trigger"},
    "dependency": {"dashed": True, "label": "Dependency"},
}

MARGIN = 28
GUTTER = 48
PANEL_PAD_X = 24
ROW_GAP = 36
NODE_PAD = 8
GROUP_INSET = 8
GROUP_PAD_BOTTOM = 12
LABEL_PT, SUB_PT, EDGE_PT = 10, 8.5, 7.5
PANEL_TITLE_PT, GROUP_TITLE_PT = 11.5, 9.5
TITLE_PT, SUBTITLE_PT = 21, 10
ARROW_LEN, ARROW_HALF = 8, 3.6
ICON_BOX, ICON_SIZE, ICON_GAP, ICON_GRID = 36, 24, 8, 256  # badge size, glyph size, gap to text


class SpecError(Exception):
    pass


@lru_cache(maxsize=None)
def text_width(text, pt, bold=False):
    if not text.strip():
        return 0.0
    prop = FontProperties(family=FONT, weight="bold" if bold else "normal")
    return TextPath((0, 0), text, size=pt, prop=prop).get_extents().width * PX_PER_PT


@lru_cache(maxsize=None)
def load_icons():
    try:
        with open(ASSETS / "icons.json", encoding="utf-8") as fh:
            return json.load(fh)["icons"]
    except OSError:
        raise SpecError(f"the icon data file is missing: {ASSETS / 'icons.json'}")


def line_height(pt):
    return pt * PX_PER_PT * 1.32


def wrap(text, pt, bold, max_width):
    """Greedy word wrap by measured width. Honors explicit newlines."""
    lines = []
    for para in str(text).split("\n"):
        current = ""
        for word in para.split():
            trial = (current + " " + word).strip()
            if current and text_width(trial, pt, bold) > max_width:
                lines.append(current)
                current = word
            else:
                current = trial
        lines.append(current)
    return [ln for ln in lines if ln] or [""]


class Box:
    """Anything an edge can attach to: a node or a group container."""

    def __init__(self, box_id, panel):
        self.id = box_id
        self.panel = panel
        self.x = self.y = self.w = self.h = 0.0
        self.row_min = self.row_max = 0

    @property
    def cx(self):
        return self.x + self.w / 2

    @property
    def cy(self):
        return self.y + self.h / 2

    @property
    def right(self):
        return self.x + self.w

    @property
    def bottom(self):
        return self.y + self.h


class Node(Box):
    def __init__(self, spec, panel, group):
        super().__init__(spec.get("id"), panel)
        self.label = spec.get("label", "")
        self.sublabel = spec.get("sublabel", "")
        self.style = spec.get("style", "box")
        self.fill = spec.get("fill")
        self.icon = spec.get("icon")
        self.group = group
        self.extra_top = self.extra_bottom = 0.0
        self.label_lines, self.sub_lines = [], []


class Group(Box):
    def __init__(self, spec, panel):
        super().__init__(spec.get("id"), panel)
        self.title = spec.get("group", "")
        self.title_lines = []
        self.children = []


def build(spec, theme_name=None, panel_style=None):
    """Validate the spec and compute the full layout."""
    theme_name = theme_name or spec.get("theme", "light")
    if theme_name not in THEMES:
        raise SpecError(f'unknown theme "{theme_name}". Use one of: {", ".join(THEMES)}')
    theme = THEMES[theme_name]
    palette = theme["palette"]
    panel_style = panel_style or spec.get("panel_style", "filled")
    if panel_style not in PANEL_STYLES:
        raise SpecError(f'unknown panel_style "{panel_style}". Use one of: {", ".join(PANEL_STYLES)}')
    panels_spec = spec.get("panels")
    if not isinstance(panels_spec, list) or not panels_spec:
        raise SpecError('"panels" must be a non-empty list')

    base_w = float(spec.get("panel_width", 250))
    panels, nodes, groups, boxes = [], [], [], {}

    def register(box):
        if box.id is None:
            return
        if box.id in boxes:
            raise SpecError(f'duplicate id "{box.id}"')
        boxes[box.id] = box

    for pi, ps in enumerate(panels_spec):
        color = ps.get("color", PALETTE_ORDER[pi % len(PALETTE_ORDER)])
        if color not in palette:
            raise SpecError(f'panel "{ps.get("title", pi)}": unknown color "{color}". '
                            f'Use one of: {", ".join(palette)}')
        panel = {"title": ps.get("title", ""), "color": color,
                 "w": base_w * float(ps.get("width", 1)), "x": 0.0}
        panels.append(panel)
        inner = panel["w"] - 2 * PANEL_PAD_X
        cursor = 0

        def add_node(ns, group):
            nonlocal cursor
            if "label" not in ns:
                raise SpecError(f'a node in panel "{panel["title"]}" has no "label"')
            node = Node(ns, pi, group)
            row = int(ns.get("row", cursor))
            if row < cursor:
                raise SpecError(f'node "{node.label}": row {row} is above the node before it; '
                                f'rows must increase down a panel')
            node.row_min = node.row_max = row
            cursor = row + 1
            node.w = inner - (2 * GROUP_INSET if group else 0)
            text_w = node.w - 2 * NODE_PAD
            if node.icon:
                if node.icon not in load_icons():
                    close = difflib.get_close_matches(node.icon, load_icons(), 6, 0.5)
                    raise SpecError(f'node "{node.label}": unknown icon "{node.icon}". '
                                    + (f'Did you mean: {", ".join(close)}? ' if close else "")
                                    + "Search names with --list-icons <term>")
                text_w -= ICON_BOX + ICON_GAP
            node.label_lines = wrap(node.label, LABEL_PT, False, text_w)
            node.sub_lines = wrap(node.sublabel, SUB_PT, False, text_w) if node.sublabel else []
            node.h = max(ICON_BOX + 2 * NODE_PAD if node.icon else 40, 2 * NODE_PAD + len(node.label_lines) * line_height(LABEL_PT)
                         + (3 if node.sub_lines else 0)
                         + len(node.sub_lines) * line_height(SUB_PT))
            nodes.append(node)
            register(node)
            return node

        for item in ps.get("nodes", []):
            if "group" in item:
                group = Group(item, pi)
                group.w = inner + 8
                group.title_lines = wrap(group.title, GROUP_TITLE_PT, False, group.w - 16)
                for child_spec in item.get("nodes", []):
                    group.children.append(add_node(child_spec, group))
                if not group.children:
                    raise SpecError(f'group "{group.title}" has no nodes')
                group.children[0].extra_top = 12 + len(group.title_lines) * line_height(GROUP_TITLE_PT)
                group.children[-1].extra_bottom = GROUP_PAD_BOTTOM
                group.row_min = group.children[0].row_min
                group.row_max = group.children[-1].row_max
                groups.append(group)
                register(group)
            else:
                add_node(item, None)

    if not nodes:
        raise SpecError("the diagram has no nodes")

    # Vertical grid shared by all panels so rows line up across the diagram.
    n_rows = max(n.row_max for n in nodes) + 1
    row_h = [0.0] * n_rows
    for n in nodes:
        row_h[n.row_min] = max(row_h[n.row_min], n.extra_top + n.h + n.extra_bottom)
    row_h = [h or 40 for h in row_h]

    title_lines = wrap(spec["title"], TITLE_PT, True, 10_000) if spec.get("title") else []
    y = MARGIN
    title_y = sub_y = None
    if title_lines:
        title_y = y + line_height(TITLE_PT) / 2
        y += line_height(TITLE_PT) + 2
    if spec.get("subtitle"):
        sub_y = y + line_height(SUBTITLE_PT) / 2
        y += line_height(SUBTITLE_PT) + 4
    if title_lines or spec.get("subtitle"):
        y += 10
    panels_top = y

    for p in panels:
        p["title_lines"] = wrap(p["title"], PANEL_TITLE_PT, True, p["w"] - 20)
    header_h = (18 + max(len(p["title_lines"]) for p in panels) * line_height(PANEL_TITLE_PT)
                if any(p["title"] for p in panels) else 0)

    row_y, y = [], panels_top + header_h + 18
    for h in row_h:
        row_y.append(y)
        y += h + ROW_GAP
    panels_bottom = y - ROW_GAP + 20

    x = MARGIN
    for p in panels:
        p["x"] = x
        x += p["w"] + GUTTER
    width = x - GUTTER + MARGIN
    gutters = [p["x"] + p["w"] + GUTTER / 2 for p in panels[:-1]]

    for n in nodes:
        p = panels[n.panel]
        block = n.extra_top + n.h + n.extra_bottom
        n.x = p["x"] + PANEL_PAD_X + (GROUP_INSET if n.group else 0)
        n.y = row_y[n.row_min] + (row_h[n.row_min] - block) / 2 + n.extra_top
    for g in groups:
        first, last = g.children[0], g.children[-1]
        g.x = panels[g.panel]["x"] + PANEL_PAD_X - 4
        g.y = first.y - first.extra_top
        g.h = last.bottom + last.extra_bottom - g.y

    edge_types = {k: dict(v, color=theme["edges"][k]) for k, v in EDGE_DEFS.items()}
    for name, custom in (spec.get("edge_types") or {}).items():
        edge_types.setdefault(name, {"color": theme["ink"], "dashed": False, "label": name})
        custom = dict(custom)
        dark_color = custom.pop("color_dark", None)
        edge_types[name].update(custom)
        if theme_name == "dark" and dark_color:
            edge_types[name]["color"] = dark_color

    edges = []
    for es in spec.get("edges", []):
        for end in ("from", "to"):
            if es.get(end) not in boxes:
                raise SpecError(f'edge {es.get("from")} -> {es.get("to")}: unknown id "{es.get(end)}". '
                                f'Known ids: {", ".join(sorted(boxes))}')
        etype = es.get("type", "data")
        if etype not in edge_types:
            raise SpecError(f'edge {es["from"]} -> {es["to"]}: unknown type "{etype}". '
                            f'Use one of: {", ".join(edge_types)} or define it in "edge_types"')
        if es["from"] == es["to"]:
            raise SpecError(f'edge {es["from"]} -> {es["to"]}: an edge cannot loop to itself')
        edges.append({"a": boxes[es["from"]], "b": boxes[es["to"]], "type": etype,
                      "label": es.get("label", ""), "both": bool(es.get("both")),
                      "dashed": es.get("dashed")})

    warnings = route(edges, nodes, gutters, row_y, row_h, panels_bottom)

    used_types = []
    for e in edges:
        if e["type"] not in used_types:
            used_types.append(e["type"])
    show_legend = spec.get("legend", True) and bool(used_types)
    legend_h = 44 if show_legend else 0
    height = panels_bottom + (14 + legend_h if show_legend else 0) + MARGIN

    return {"width": width, "height": height, "panels": panels, "nodes": nodes,
            "groups": groups, "edges": edges, "edge_types": edge_types,
            "used_types": used_types, "show_legend": show_legend,
            "theme": theme, "panel_style": panel_style, "icon_badge": spec.get("icon_badge", True),
            "title": spec.get("title"), "subtitle": spec.get("subtitle"),
            "title_y": title_y, "sub_y": sub_y, "panels_top": panels_top,
            "panels_bottom": panels_bottom, "header_h": header_h,
            "legend_y": panels_bottom + 14, "legend_h": legend_h, "warnings": warnings}


def route(edges, nodes, gutters, row_y, row_h, panels_bottom):
    """Give every edge an orthogonal path. Returns a list of warnings."""
    warnings = []

    def blocked_between(a, b):
        lo, hi = sorted((a.row_max, b.row_min)) if a.row_max < b.row_min else sorted((b.row_max, a.row_min))
        return any(n.panel == a.panel and lo < n.row_min < hi for n in nodes)

    # 1. Decide which side of each box the edge uses.
    for e in edges:
        a, b = e["a"], e["b"]
        if a.panel == b.panel:
            overlap = not (a.row_max < b.row_min or b.row_max < a.row_min)
            if overlap or blocked_between(a, b):
                e["kind"], e["sa"], e["sb"] = "loop", "right", "right"
            elif a.row_max < b.row_min:
                e["kind"], e["sa"], e["sb"] = "vertical", "bottom", "top"
            else:
                e["kind"], e["sa"], e["sb"] = "vertical", "top", "bottom"
        else:
            e["kind"] = "cross"
            e["sa"], e["sb"] = ("right", "left") if b.panel > a.panel else ("left", "right")
    # Edges that skip over a node loop around it on the side with fewer other connectors.
    for e in edges:
        if e["kind"] == "loop":
            busy = {side: sum(1 for o in edges if o["kind"] == "cross"
                              and ((o["a"] in (e["a"], e["b"]) and o["sa"] == side)
                                   or (o["b"] in (e["a"], e["b"]) and o["sb"] == side)))
                    for side in ("left", "right")}
            e["sa"] = e["sb"] = "left" if busy["left"] < busy["right"] else "right"

    # 2. Spread the attachment points when several edges share one side.
    sides = {}
    for i, e in enumerate(edges):
        sides.setdefault((id(e["a"]), e["sa"]), []).append((i, "a"))
        sides.setdefault((id(e["b"]), e["sb"]), []).append((i, "b"))
    for (_, side), ends in sides.items():
        def other_pos(item):
            e = edges[item[0]]
            other = e["b"] if item[1] == "a" else e["a"]
            return (other.cy if side in ("left", "right") else other.cx, item[0])
        ends.sort(key=other_pos)
        box = edges[ends[0][0]][ends[0][1]]
        length = box.h if side in ("left", "right") else box.w
        spacing = min(14, (length - 10) / len(ends))
        for k, (i, end) in enumerate(ends):
            off = (k - (len(ends) - 1) / 2) * spacing
            if side in ("left", "right"):
                pt = (box.x if side == "left" else box.right, box.cy + off)
            else:
                pt = (box.cx + off, box.y if side == "top" else box.bottom)
            edges[i]["p" + end] = pt

    # 3. Pick a path for edges that cross panels.
    gap_ys = [row_y[r] + row_h[r] + ROW_GAP / 2 for r in range(len(row_y) - 1)]
    gap_ys += [row_y[0] - 9, panels_bottom - 10]

    def hits(y, lo_panel, hi_panel):
        return any(lo_panel < n.panel < hi_panel and n.y - 6 < y < n.bottom + 6 for n in nodes)

    lanes, gap_use = {}, {}
    for e in edges:
        if e["kind"] != "cross":
            continue
        a, b = e["a"], e["b"]
        (ax, ay), (bx, by) = e["pa"], e["pb"]
        lo, hi = min(a.panel, b.panel), max(a.panel, b.panel)
        ga, gb = (a.panel, b.panel - 1) if b.panel > a.panel else (a.panel - 1, b.panel)
        if abs(ay - by) < 0.5 and not hits(ay, lo, hi):
            e["plan"] = ("straight",)
        elif ga == gb or not hits(by, lo, hi):
            e["plan"] = ("one", ga)
        elif not hits(ay, lo, hi):
            e["plan"] = ("one", gb)
        else:
            gy = min(gap_ys, key=lambda g: abs(g - (ay + by) / 2))
            n_used = gap_use.get(gy, 0)
            gap_use[gy] = n_used + 1
            e["plan"] = ("two", ga, gb, gy + (n_used % 3 - 1) * 6 if n_used else gy)
        for g in e["plan"][1:3] if e["plan"][0] != "straight" else ():
            if isinstance(g, int):
                lanes.setdefault(g, []).append(e)

    def lane_x(e, g):
        group = lanes[g]
        return gutters[g] + (group.index(e) - (len(group) - 1) / 2) * min(8, (GUTTER - 14) / len(group))

    loop_count = {}
    for e in edges:
        if e["kind"] == "loop":
            e["loop_k"] = loop_count.get(e["a"].panel, 0)
            loop_count[e["a"].panel] = e["loop_k"] + 1

    def make_pts(e):
        (ax, ay), (bx, by) = e["pa"], e["pb"]
        if e["kind"] == "vertical":
            mid = (ay + by) / 2
            pts = [(ax, ay), (ax, mid), (bx, mid), (bx, by)]
        elif e["kind"] == "loop":
            reach = 11 + e["loop_k"] * 6
            x_out = max(ax, bx) + reach if e["sa"] == "right" else min(ax, bx) - reach
            pts = [(ax, ay), (x_out, ay), (x_out, by), (bx, by)]
        elif e["plan"][0] == "straight":
            pts = [(ax, ay), (bx, by)]
        elif e["plan"][0] == "one":
            gx = lane_x(e, e["plan"][1])
            pts = [(ax, ay), (gx, ay), (gx, by), (bx, by)]
        else:
            _, ga, gb, gy = e["plan"]
            gxa, gxb = lane_x(e, ga), lane_x(e, gb)
            pts = [(ax, ay), (gxa, ay), (gxa, gy), (gxb, gy), (gxb, by), (bx, by)]
        clean = [pts[0]]
        for p in pts[1:]:
            if abs(p[0] - clean[-1][0]) > 0.01 or abs(p[1] - clean[-1][1]) > 0.01:
                clean.append(p)
        e["pts"] = clean

    def clutter():
        """Score overlapping (bad) and crossing (tolerable) lines between different edges."""
        segs = []
        for i, e in enumerate(edges):
            for p, q in zip(e["pts"], e["pts"][1:]):
                horizontal = abs(p[1] - q[1]) < 0.01
                lo, hi = sorted((p[0], q[0]) if horizontal else (p[1], q[1]))
                segs.append((i, horizontal, p[1] if horizontal else p[0], lo, hi))
        score = 0
        for n, (i, h1, c1, lo1, hi1) in enumerate(segs):
            for j, h2, c2, lo2, hi2 in segs[n + 1:]:
                if i == j:
                    continue
                if h1 == h2:
                    if abs(c1 - c2) < 3 and min(hi1, hi2) - max(lo1, lo2) > 2:
                        score += 10
                elif lo1 + 1 < c2 < hi1 - 1 and lo2 + 1 < c1 < hi2 - 1:
                    score += 1
        return score

    for e in edges:
        make_pts(e)
    def order_lanes():
        """Try the possible lane orders inside each gutter and keep the least cluttered."""
        for g, group in lanes.items():
            if not 1 < len(group) <= 6:
                continue
            best, best_score = list(group), None
            for perm in itertools.permutations(group):
                lanes[g] = list(perm)
                for e in perm:
                    make_pts(e)
                score = clutter()
                if best_score is None or score < best_score:
                    best, best_score = list(perm), score
                if best_score == 0:
                    break
            lanes[g] = best
            for e in best:
                make_pts(e)

    order_lanes()
    if clutter() >= 10:
        # Two edges still share a line. Nudge attachment points a few pixels apart.
        for e in edges:
            if e["kind"] != "cross" or e["plan"][0] == "straight":
                continue
            base_a, base_b = e["pa"], e["pb"]
            best = (clutter(), 0, 0)
            for da in (0, -6, 6):
                for db in (0, -6, 6):
                    e["pa"], e["pb"] = (base_a[0], base_a[1] + da), (base_b[0], base_b[1] + db)
                    make_pts(e)
                    score = clutter()
                    if score < best[0]:
                        best = (score, da, db)
            e["pa"], e["pb"] = (base_a[0], base_a[1] + best[1]), (base_b[0], base_b[1] + best[2])
            make_pts(e)
            if best[0] < 10:
                break
        order_lanes()
    if clutter() >= 10:
        warnings.append("some connector lines overlap; try setting \"row\" on nodes so connected "
                        "nodes sit on different rows, or reorder the panels")
    return warnings


def arrow_head(ax, tip, prev, color, zorder):
    dx, dy = tip[0] - prev[0], tip[1] - prev[1]
    length = (dx * dx + dy * dy) ** 0.5 or 1
    ux, uy = dx / length, dy / length
    bx, by = tip[0] - ux * ARROW_LEN, tip[1] - uy * ARROW_LEN
    ax.add_patch(Polygon([tip, (bx - uy * ARROW_HALF, by + ux * ARROW_HALF),
                          (bx + uy * ARROW_HALF, by - ux * ARROW_HALF)],
                         closed=True, facecolor=color, edgecolor=color, lw=0.5, zorder=zorder))
    return (tip[0] - ux * (ARROW_LEN - 1), tip[1] - uy * (ARROW_LEN - 1))


def rounded(ax, x, y, w, h, radius, **kw):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={radius}", **kw))


def text(ax, x, y, s, pt, color, bold=False, ha="center", zorder=6, **kw):
    ax.text(x, y, s, fontsize=pt, fontfamily=FONT, fontweight="bold" if bold else "normal",
            color=color, ha=ha, va="center", zorder=zorder, **kw)


def draw_icon(ax, name, x, y, size, color, zorder):
    """Draw a bundled icon with its top-left corner at (x, y).

    Each icon is a list of layers: an opacity followed by filled polygons.
    The faint layer under the solid one gives the two-tone look.
    """
    scale = size / ICON_GRID
    for layer in load_icons()[name]:
        verts, codes = [], []
        for poly in layer[1:]:
            pts = [(x + poly[i] * scale, y + poly[i + 1] * scale) for i in range(0, len(poly), 2)]
            verts += pts + [pts[0]]
            codes += [MplPath.MOVETO] + [MplPath.LINETO] * (len(pts) - 1) + [MplPath.CLOSEPOLY]
        ax.add_patch(PathPatch(MplPath(verts, codes), facecolor=color, edgecolor="none",
                               alpha=layer[0], zorder=zorder))


def draw(layout, out_path, scale):
    theme, style = layout["theme"], layout["panel_style"]
    ink, muted, palette = theme["ink"], theme["muted"], theme["palette"]
    w, h = layout["width"], layout["height"]
    fig = plt.figure(figsize=(w / 100, h / 100))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, w)
    ax.set_ylim(h, 0)
    ax.axis("off")

    if layout["title"]:
        text(ax, w / 2, layout["title_y"], layout["title"], TITLE_PT, theme["title"], bold=True)
    if layout["subtitle"]:
        text(ax, w / 2, layout["sub_y"], layout["subtitle"], SUBTITLE_PT, muted)

    top, bottom, header_h = layout["panels_top"], layout["panels_bottom"], layout["header_h"]
    for p in layout["panels"]:
        fill, border, accent = palette[p["color"]]
        if style != "none":
            rounded(ax, p["x"], top, p["w"], bottom - top, 10, edgecolor=border, lw=0.8, zorder=1,
                    facecolor=fill if style == "filled" else "none")
        lh = line_height(PANEL_TITLE_PT)
        y0 = top + header_h / 2 - (len(p["title_lines"]) - 1) * lh / 2
        for i, ln in enumerate(p["title_lines"]):
            text(ax, p["x"] + p["w"] / 2, y0 + i * lh, ln, PANEL_TITLE_PT,
                 ink if style == "filled" else accent, bold=True, zorder=2)
        if header_h and p["title"]:
            inset = 12 if style != "none" else PANEL_PAD_X
            ax.add_line(Line2D([p["x"] + inset, p["x"] + p["w"] - inset], [top + header_h] * 2,
                               color=border, lw=1, zorder=2))

    for g in layout["groups"]:
        rounded(ax, g.x, g.y, g.w, g.h, 8, facecolor=theme["group_fill"], edgecolor=theme["group_border"],
                lw=1, linestyle=(0, (4, 3)), zorder=2)
        lh = line_height(GROUP_TITLE_PT)
        for i, ln in enumerate(g.title_lines):
            text(ax, g.cx, g.y + 8 + lh / 2 + i * lh, ln, GROUP_TITLE_PT, muted, zorder=2)

    labels = []
    for e in layout["edges"]:
        et = layout["edge_types"][e["type"]]
        color = et["color"]
        dashed = et.get("dashed") if e["dashed"] is None else e["dashed"]
        pts = list(e["pts"])
        if len(pts) >= 2:
            pts[-1] = arrow_head(ax, pts[-1], pts[-2], color, 3)
            if e["both"]:
                pts[0] = arrow_head(ax, pts[0], pts[1], color, 3)
        ax.add_line(Line2D([p[0] for p in pts], [p[1] for p in pts], color=color, lw=1.2,
                           linestyle=(0, (5, 3)) if dashed else "-", solid_joinstyle="round",
                           solid_capstyle="butt", zorder=3))
        if e["label"]:
            tw = text_width(e["label"], EDGE_PT)
            segs = list(zip(e["pts"], e["pts"][1:]))
            seg_len = lambda s: abs(s[1][0] - s[0][0]) + abs(s[1][1] - s[0][1])  # noqa: E731
            horizontal = [s for s in segs if abs(s[0][1] - s[1][1]) < 0.01 and seg_len(s) >= tw + 30]
            best = max(horizontal or segs, key=seg_len)
            (x1, y1), (x2, y2) = best
            if best == segs[-1]:  # keep clear of the arrowhead
                x2 -= ARROW_LEN * (x2 > x1) - ARROW_LEN * (x2 < x1)
                y2 -= ARROW_LEN * (y2 > y1) - ARROW_LEN * (y2 < y1)
            others = [s for o in layout["edges"] if o is not e for s in zip(o["pts"], o["pts"][1:])]
            hw, hh = tw / 2 + 5, line_height(EDGE_PT) / 2 + 3

            def clear(cx, cy):
                return not any(min(a[0], b[0]) < cx + hw and max(a[0], b[0]) > cx - hw
                               and min(a[1], b[1]) < cy + hh and max(a[1], b[1]) > cy - hh for a, b in others)

            spots = [(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t) for t in (0.5, 0.3, 0.7)]
            for (ax1, ay1), (ax2, ay2) in sorted(horizontal or segs, key=seg_len, reverse=True):
                if seg_len(((ax1, ay1), (ax2, ay2))) >= tw + 30:
                    spots += [(ax1 + (ax2 - ax1) * t, ay1 + (ay2 - ay1) * t) for t in (0.5, 0.3, 0.7)]
            lx_, ly_ = next((s for s in spots if clear(*s)), spots[0])
            labels.append((lx_, ly_, e["label"]))

    for n in layout["nodes"]:
        fill, border, accent = palette[layout["panels"][n.panel]["color"]]
        # Without filled panels, the boxes carry the panel color instead.
        node_fill, node_border = ((theme["node_fill"], theme["node_border"]) if style == "filled"
                                  else (fill if theme["tint_nodes"] else theme["node_fill"], border))
        if n.style != "text":
            rounded(ax, n.x, n.y, n.w, n.h, 6, facecolor=n.fill or node_fill, edgecolor=node_border,
                    lw=0.8 if style == "filled" else 1,
                    linestyle=(0, (4, 3)) if n.style == "dashed" else "-", zorder=4)
        text_x = n.cx
        if n.icon:
            bx, by = n.x + NODE_PAD, n.cy - ICON_BOX / 2
            if layout["icon_badge"]:
                rounded(ax, bx, by, ICON_BOX, ICON_BOX, 8, facecolor=accent, edgecolor="none",
                        alpha=theme["badge_alpha"], zorder=5)
            inset = (ICON_BOX - ICON_SIZE) / 2
            draw_icon(ax, n.icon, bx + inset, by + inset, ICON_SIZE, accent, 5)
            text_x += (ICON_BOX + ICON_GAP) / 2
        lh1, lh2 = line_height(LABEL_PT), line_height(SUB_PT)
        block = len(n.label_lines) * lh1 + (3 if n.sub_lines else 0) + len(n.sub_lines) * lh2
        y = n.cy - block / 2
        for ln in n.label_lines:
            text(ax, text_x, y + lh1 / 2, ln, LABEL_PT, theme["title"], zorder=5)
            y += lh1
        y += 3 if n.sub_lines else 0
        for ln in n.sub_lines:
            text(ax, text_x, y + lh2 / 2, ln, SUB_PT, muted, zorder=5)
            y += lh2

    for x, y, label in labels:
        text(ax, x, y, label, EDGE_PT, theme["title"], zorder=7,
             bbox={"boxstyle": "round,pad=0.25", "facecolor": theme["bg"], "edgecolor": "none", "alpha": 0.92})

    if layout["show_legend"]:
        items = [(layout["edge_types"][t], layout["edge_types"][t].get("label", t)) for t in layout["used_types"]]
        sample, gap = 44, 26
        heading_w = text_width("Legend", 8.5)
        total = heading_w + 18 + sum(sample + 8 + text_width(lbl, 8.5) for _, lbl in items) + gap * (len(items) - 1)
        lx, ly, lh = (w - total - 32) / 2, layout["legend_y"], layout["legend_h"]
        rounded(ax, lx, ly, total + 32, lh, 6, facecolor=theme["bg"], edgecolor=theme["legend_border"], lw=0.8, zorder=2)
        cy, x = ly + lh / 2, lx + 16
        text(ax, x, cy, "Legend", 8.5, ink, ha="left")
        x += heading_w + 18
        for et, lbl in items:
            end = arrow_head(ax, (x + sample, cy), (x, cy), et["color"], 3)
            ax.add_line(Line2D([x, end[0]], [cy, cy], color=et["color"], lw=1.2,
                               linestyle=(0, (5, 3)) if et.get("dashed") else "-", zorder=3))
            text(ax, x + sample + 8, cy, lbl, 8.5, muted, ha="left")
            x += sample + 8 + text_width(lbl, 8.5) + gap

    fig.savefig(out_path, dpi=100 * scale, facecolor=theme["bg"])
    plt.close(fig)


def list_icons(term):
    """Print icon names whose name or tags contain the search term."""
    names = sorted(load_icons())
    try:
        with open(ASSETS / "icon-tags.json", encoding="utf-8") as fh:
            tags = json.load(fh)
    except OSError:
        tags = {}
    term = term.lower().strip()
    hits = [n for n in names if term in n or any(term in t for t in tags.get(n, []))] if term else names
    print(", ".join(hits) if hits else f'no icons match "{term}"')
    print(f"({len(hits)} of {len(names)} icons)")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("spec", nargs="?", help="path to the JSON diagram spec")
    parser.add_argument("output", nargs="?", help="output file (.png, .svg or .pdf)")
    parser.add_argument("--theme", choices=sorted(THEMES), help="override the spec's theme")
    parser.add_argument("--panels", choices=PANEL_STYLES, help="override the spec's panel_style")
    parser.add_argument("--scale", type=float, default=2.0,
                        help="pixel density multiplier for PNG (default 2 = 200 dpi)")
    parser.add_argument("--list-icons", nargs="?", const="", metavar="TERM",
                        help="list bundled icon names, optionally filtered by a search term")
    args = parser.parse_args()
    try:
        if args.list_icons is not None:
            list_icons(args.list_icons)
            return 0
        if not args.spec or not args.output:
            parser.error("spec and output are required")
        with open(args.spec, encoding="utf-8") as fh:
            spec = json.load(fh)
        layout = build(spec, args.theme, args.panels)
    except (SpecError, json.JSONDecodeError, OSError) as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 2
    draw(layout, args.output, args.scale)
    for warning in layout["warnings"]:
        print(f"WARNING: {warning}")
    print(f"OK {args.output} ({round(layout['width'] * args.scale)}x{round(layout['height'] * args.scale)} px, "
          f"aspect {layout['width'] / layout['height']:.2f})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
