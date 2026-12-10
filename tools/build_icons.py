#!/usr/bin/env python3
"""Convert Phosphor duotone SVG icons into panel-diagram/assets/icons.json.

Maintainer tool; it is not part of the skill package. The renderer draws icons
as plain filled polygons so it needs nothing beyond matplotlib. This script
flattens every SVG path (curves and arcs included) into those polygons and
keeps each path's opacity, which is what gives the two-tone look.

Usage:
    pip install svgelements
    npm pack @phosphor-icons/core && tar -xzf phosphor-icons-core-*.tgz
    python tools/build_icons.py package

Phosphor icons are filled shapes on a 256x256 grid, which is what this script
and the renderer assume.
"""
import json
import re
import sys
from pathlib import Path

from svgelements import SVG, Arc, Close, CubicBezier, Line, Move, Path as SvgPath, QuadraticBezier, Shape

ASSETS = Path(__file__).resolve().parent.parent / "panel-diagram" / "assets"
SUFFIX = "-duotone"


def flatten(svg_file):
    """Return [[opacity, polygon, polygon, ...], ...] with polygons as flat x,y lists."""
    layers = []
    for element in SVG.parse(str(svg_file)).elements():
        if not isinstance(element, Shape):
            continue
        opacity = float(element.values.get("opacity", 1) or 1)
        path = SvgPath(element)
        path.reify()
        polygons, current = [], []
        for seg in path:
            if isinstance(seg, Move):
                if len(current) > 2:
                    polygons.append(current)
                current = [seg.end]
            elif isinstance(seg, (Line, Close)):
                current.append(seg.end)
            elif isinstance(seg, (Arc, CubicBezier, QuadraticBezier)):
                steps = max(3, min(18, int(seg.length(error=1e-2) * 0.16) + 2))
                current.extend(seg.point(i / steps) for i in range(1, steps + 1))
        if len(current) > 2:
            polygons.append(current)
        if polygons:
            layers.append([opacity] + [[round(v, 1) for pt in poly if pt is not None for v in (pt.x, pt.y)]
                                       for poly in polygons])
    return layers


def read_tags(package):
    """Pull each icon's search tags out of the package's metadata module."""
    text = (package / "dist" / "index.mjs").read_text(encoding="utf-8")
    tags = {}
    for name, raw in re.findall(r'name:\s*"([^"]+)",.*?tags:\s*\[(.*?)\]', text, flags=re.S):
        words = [t for t in re.findall(r'"([^"]+)"', raw) if not t.startswith("*")]
        tags[name] = words
    return tags


def main():
    package = Path(sys.argv[1])
    icons = {}
    for svg_file in sorted((package / "assets" / "duotone").glob("*.svg")):
        layers = flatten(svg_file)
        if layers:
            icons[svg_file.stem.removesuffix(SUFFIX)] = layers
    ASSETS.mkdir(parents=True, exist_ok=True)
    out = ASSETS / "icons.json"
    out.write_text(json.dumps({"source": "Phosphor Icons (https://phosphoricons.com), MIT License",
                               "grid": 256, "icons": icons}, separators=(",", ":")), encoding="utf-8")
    tags = {name: words for name, words in read_tags(package).items() if name in icons}
    (ASSETS / "icon-tags.json").write_text(json.dumps(tags, separators=(",", ":")), encoding="utf-8")
    print(f"Wrote {len(icons)} icons ({out.stat().st_size // 1024} KB) and tags for {len(tags)}")


if __name__ == "__main__":
    main()
