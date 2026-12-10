# Panel Diagram

A Claude skill that draws clean architecture diagrams as pictures, in a light or dark theme with icons, and places them in Word documents.

Describe your system in plain English. Claude plans the panels, boxes and arrows, a bundled script draws the picture, and the result is a PNG ready for a report, design document or slide.

| Light | Dark |
|-------|------|
| ![Light theme](examples/document-search-agent.png) | ![Dark theme](examples/document-search-agent-dark.png) |

| No panels, light | No panels, dark |
|------------------|-----------------|
| ![No panels](examples/order-pipeline-no-panels.png) | ![No panels, dark](examples/order-pipeline-dark-no-panels.png) |

- **Light and dark themes:** one spec renders both. Light is print friendly; dark suits slides and screens.
- **Panels or no panels:** tinted column panels, outlined panels, or just colored column headings.
- **Icons included:** about 1,500 open-source [Phosphor](https://phosphoricons.com) icons in their two-tone style are bundled and searchable by name or tag.
- **Made for documents:** PNG at 200 dpi by default; SVG and PDF also supported.
- **Word ready:** a helper inserts the picture at a placeholder in an existing `.docx` and keeps the document's template and styles intact.
- **No services, no accounts:** everything runs locally in Claude's code sandbox. The only dependency is matplotlib (plus python-docx for the Word helper).
- **No layout work:** arrows are routed and spaced automatically.

## Install

### claude.ai

Code execution must be turned on (Settings → Capabilities).

1. Download [`panel-diagram.zip`](panel-diagram.zip).
2. In claude.ai go to **Customize → Skills**.
3. Click **+**, then **Create skill**, then **Upload a skill**, and choose the zip.
4. Switch the skill on.

### Claude Code

Unzip into your skills folder:

```bash
unzip panel-diagram.zip -d ~/.claude/skills/
```

## Use

Ask for a diagram and say where it should go:

```
Create an architecture diagram for this system and add it to the
Solution Overview section of the Word document:

- React web app and mobile app
- API gateway with authentication
- Order, payment and notification services
- PostgreSQL database and an event queue
```

To change it, just say what to change ("move the cache into the Data panel", "label the arrow to the queue").

## Run the script yourself

The renderer is an ordinary Python script, so it works without Claude:

```bash
pip install matplotlib python-docx
python panel-diagram/scripts/render_diagram.py examples/order-pipeline.json order-pipeline.png
python panel-diagram/scripts/render_diagram.py examples/order-pipeline.json dark.png --theme dark --panels none
python panel-diagram/scripts/render_diagram.py --list-icons database
python panel-diagram/scripts/insert_into_docx.py report.docx order-pipeline.png --placeholder "[[DIAGRAM]]"
```

The spec format is documented in [`panel-diagram/references/spec.md`](panel-diagram/references/spec.md). Two complete specs are in [`examples/`](examples).

## Limits

- Icons cover general concepts and a few brand marks. There are no icons for individual cloud services (specific Azure or AWS resources and so on).
- Column layout only. It does not draw sequence diagrams, decision flowcharts or org charts.
- The picture is not editable by hand. Keep the JSON spec and re-render to change it.

## Repository layout

```
panel-diagram/            the skill (this folder is what the zip contains)
  SKILL.md                instructions Claude follows
  scripts/                render_diagram.py, insert_into_docx.py
  references/spec.md      full spec reference
  assets/                 icons.json (Phosphor icons as shape data), icon-tags.json, Phosphor licence
examples/                 sample specs and their rendered pictures
panel-diagram.zip         ready-to-upload skill package
build_zip.py              rebuilds the zip after you change the skill
tools/build_icons.py      regenerates assets/icons.json from a newer Phosphor release
```

After editing anything under `panel-diagram/`, run `python build_zip.py` and commit the new zip.

## License

MIT. See [LICENSE](LICENSE).

The bundled icons come from [Phosphor Icons](https://phosphoricons.com) and are licensed under the MIT License. The full notice is in [`panel-diagram/assets/LICENSE-phosphor.txt`](panel-diagram/assets/LICENSE-phosphor.txt). The icon data was converted from the original SVG files into shape coordinates by `tools/build_icons.py`. Brand marks in the set (the icons whose names end in `-logo`) are trademarks of their respective owners; use them only to refer to those products.
