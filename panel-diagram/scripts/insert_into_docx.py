#!/usr/bin/env python3
"""Insert a diagram picture into an existing Word document.

Usage:
    python insert_into_docx.py report.docx diagram.png
        [--placeholder "[[DIAGRAM]]"] [--caption "Figure 1: ..."]
        [--width 6.5] [--output report-with-diagram.docx]

With --placeholder, the first paragraph containing that text is replaced by
the picture. Body text and table cells are searched; headers and footers are not.
Without it, the picture is appended at the end of the document.
The document's own styles, headers and footers are left untouched.
Requires python-docx (pip install python-docx).
"""
import argparse
import sys

try:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Inches
except ImportError:
    print("ERROR: python-docx is not installed. Run: pip install python-docx", file=sys.stderr)
    sys.exit(3)


def all_paragraphs(doc):
    yield from doc.paragraphs
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                yield from cell.paragraphs


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("docx", help="Word document to add the picture to")
    parser.add_argument("image", help="picture file (PNG recommended)")
    parser.add_argument("--placeholder", help="text marking where the picture goes")
    parser.add_argument("--caption", help="caption placed under the picture")
    parser.add_argument("--width", type=float, default=6.5,
                        help="picture width in inches (default 6.5 = full width of a Letter/A4 page with 1 inch margins)")
    parser.add_argument("--output", help="where to save (default: overwrite the input document)")
    args = parser.parse_args()

    doc = Document(args.docx)
    target = None
    if args.placeholder:
        target = next((p for p in all_paragraphs(doc) if args.placeholder in p.text), None)
        if target is None:
            print(f'ERROR: placeholder "{args.placeholder}" was not found in {args.docx}', file=sys.stderr)
            return 2
        for run in list(target.runs):
            run._element.getparent().remove(run._element)
    else:
        target = doc.add_paragraph()

    target.alignment = WD_ALIGN_PARAGRAPH.CENTER
    target.add_run().add_picture(args.image, width=Inches(args.width))

    if args.caption:
        try:
            caption = doc.add_paragraph(args.caption, style="Caption")
        except KeyError:  # the template has no Caption style
            caption = doc.add_paragraph(args.caption)
            for run in caption.runs:
                run.italic = True
        caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
        target._element.addnext(caption._element)

    out = args.output or args.docx
    doc.save(out)
    print(f"OK {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
