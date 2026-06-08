#!/usr/bin/env python3
"""Convert DOCUMENTATION.md to DOCUMENTATION.docx (minimal markdown support)."""

from __future__ import annotations

import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_BREAK
from docx.shared import Inches, Pt


def add_code_block(doc: Document, lines: list[str]) -> None:
    p = doc.add_paragraph()
    run = p.add_run("\n".join(lines))
    run.font.name = "Consolas"
    run.font.size = Pt(9)


def parse_table_row(line: str) -> list[str]:
    parts = [c.strip() for c in line.strip().strip("|").split("|")]
    return parts


def is_table_separator(line: str) -> bool:
    return bool(re.match(r"^\|[\s\-:|]+\|$", line.strip()))


def convert(md_path: Path, docx_path: Path) -> None:
    text = md_path.read_text(encoding="utf-8")
    lines = text.splitlines()

    doc = Document()
    section = doc.sections[0]
    section.top_margin = Inches(1)
    section.bottom_margin = Inches(1)
    section.left_margin = Inches(1)
    section.right_margin = Inches(1)

    i = 0
    in_code = False
    code_buf: list[str] = []
    table_rows: list[list[str]] = []

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if stripped.startswith("```"):
            if in_code:
                add_code_block(doc, code_buf)
                code_buf = []
                in_code = False
            else:
                in_code = True
            i += 1
            continue

        if in_code:
            code_buf.append(line)
            i += 1
            continue

        # Flush pending table
        if table_rows and (not stripped.startswith("|") or is_table_separator(stripped)):
            if len(table_rows) >= 1:
                cols = len(table_rows[0])
                table = doc.add_table(rows=len(table_rows), cols=cols)
                table.style = "Table Grid"
                for r, row in enumerate(table_rows):
                    for c, cell_text in enumerate(row):
                        if c < cols:
                            table.rows[r].cells[c].text = cell_text
                doc.add_paragraph()
            table_rows = []

        if is_table_separator(stripped):
            i += 1
            continue

        if stripped.startswith("|") and stripped.endswith("|"):
            table_rows.append(parse_table_row(stripped))
            i += 1
            continue

        if stripped.startswith("# "):
            doc.add_heading(stripped[2:].strip(), level=0)
        elif stripped.startswith("## "):
            doc.add_heading(stripped[3:].strip(), level=1)
        elif stripped.startswith("### "):
            doc.add_heading(stripped[4:].strip(), level=2)
        elif stripped.startswith("#### "):
            doc.add_heading(stripped[5:].strip(), level=3)
        elif stripped == "---":
            doc.add_paragraph().add_run().add_break(WD_BREAK.LINE)
        elif stripped.startswith("- "):
            doc.add_paragraph(stripped[2:], style="List Bullet")
        elif stripped.startswith("```"):
            pass
        elif stripped:
            # Inline bold cleanup for Word plain text
            plain = re.sub(r"\*\*([^*]+)\*\*", r"\1", stripped)
            plain = re.sub(r"`([^`]+)`", r"\1", plain)
            doc.add_paragraph(plain)
        else:
            if table_rows:
                cols = len(table_rows[0])
                table = doc.add_table(rows=len(table_rows), cols=cols)
                table.style = "Table Grid"
                for r, row in enumerate(table_rows):
                    for c, cell_text in enumerate(row):
                        if c < cols:
                            table.rows[r].cells[c].text = cell_text
                doc.add_paragraph()
                table_rows = []

        i += 1

    if table_rows:
        cols = len(table_rows[0])
        table = doc.add_table(rows=len(table_rows), cols=cols)
        table.style = "Table Grid"
        for r, row in enumerate(table_rows):
            for c, cell_text in enumerate(row):
                if c < cols:
                    table.rows[r].cells[c].text = cell_text

    doc.save(str(docx_path))
    print(f"Wrote {docx_path}")


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    md = root / "DOCUMENTATION.md"
    out = root / "DOCUMENTATION.docx"
    if len(sys.argv) > 1:
        md = Path(sys.argv[1])
    if len(sys.argv) > 2:
        out = Path(sys.argv[2])
    convert(md, out)


if __name__ == "__main__":
    main()
