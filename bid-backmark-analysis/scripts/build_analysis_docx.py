#!/usr/bin/env python3
"""Build a Chinese bid backmark / bid analysis table from analysis.json."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List

from docx import Document  # type: ignore
from docx.enum.section import WD_ORIENT  # type: ignore
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT  # type: ignore
from docx.enum.text import WD_ALIGN_PARAGRAPH  # type: ignore
from docx.oxml import OxmlElement  # type: ignore
from docx.oxml.ns import qn  # type: ignore
from docx.shared import Cm, Pt  # type: ignore

FONT_NAME = "Microsoft YaHei"


def as_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return str(value.get("text", ""))
    if isinstance(value, list):
        return "\n".join(str(item) for item in value)
    return str(value)


def set_run_font(run: Any, size: float | None = None, bold: bool | None = None) -> None:
    run.font.name = FONT_NAME
    run._element.rPr.rFonts.set(qn("w:eastAsia"), FONT_NAME)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold


def apply_paragraph_font(paragraph: Any, size: float = 8.5, bold: bool | None = None) -> None:
    for run in paragraph.runs:
        set_run_font(run, size=size, bold=bold)
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.paragraph_format.line_spacing = 1.05


def set_cell_shading(cell: Any, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_margins(cell: Any, top: int = 80, start: int = 80, bottom: int = 80, end: int = 80) -> None:
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for m, v in {"top": top, "start": start, "bottom": bottom, "end": end}.items():
        node = tc_mar.find(qn(f"w:{m}"))
        if node is None:
            node = OxmlElement(f"w:{m}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(v))
        node.set(qn("w:type"), "dxa")


def set_cell_text(cell: Any, text: str, size: float = 8.5, bold: bool = False, align_center: bool = False) -> None:
    cell.text = ""
    lines = text.split("\n") if text else [""]
    paragraph = cell.paragraphs[0]
    for line_index, line in enumerate(lines):
        if line_index > 0:
            paragraph = cell.add_paragraph()
        run = paragraph.add_run(line)
        set_run_font(run, size=size, bold=bold)
        paragraph.paragraph_format.space_after = Pt(0)
        paragraph.paragraph_format.line_spacing = 1.05
        if align_center:
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
    set_cell_margins(cell)


def set_cell_width(cell: Any, width_cm: float) -> None:
    cell.width = Cm(width_cm)
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_w = tc_pr.find(qn("w:tcW"))
    if tc_w is None:
        tc_w = OxmlElement("w:tcW")
        tc_pr.append(tc_w)
    tc_w.set(qn("w:w"), str(int(width_cm * 567)))
    tc_w.set(qn("w:type"), "dxa")


def configure_page(document: Document, bidder_count: int) -> float:
    section = document.sections[0]
    section.orientation = WD_ORIENT.LANDSCAPE
    if bidder_count >= 4:
        section.page_width = Cm(42.0)
        section.page_height = Cm(29.7)
        usable_width = 40.0
    else:
        section.page_width = Cm(29.7)
        section.page_height = Cm(21.0)
        usable_width = 27.7
    section.top_margin = Cm(0.9)
    section.bottom_margin = Cm(0.9)
    section.left_margin = Cm(0.9)
    section.right_margin = Cm(0.9)
    return usable_width


def add_project_header(document: Document, data: Dict[str, Any]) -> None:
    project = data.get("project") or {}
    title = data.get("title") or (str(project.get("name") or "") + " 汇标分析表").strip()
    if not title:
        title = "汇标分析表"

    p = document.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(title)
    set_run_font(r, size=16, bold=True)

    header_parts: List[str] = []
    if project.get("name"):
        header_parts.append(f"项目名称：{project['name']}")
    if project.get("bid_no"):
        header_parts.append(str(project["bid_no"]))
    if project.get("budget"):
        header_parts.append(str(project["budget"]))
    if header_parts:
        p2 = document.add_paragraph("  ".join(header_parts))
        apply_paragraph_font(p2, size=9)


def build_main_table(document: Document, data: Dict[str, Any], usable_width: float) -> None:
    bidders = list(data.get("bidders") or [])
    rows = list(data.get("rows") or [])
    if not bidders:
        raise ValueError("analysis json must include non-empty bidders")
    if not rows:
        raise ValueError("analysis json must include non-empty rows")

    table = document.add_table(rows=1, cols=1 + len(bidders))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    table.style = "Table Grid"

    first_col = 5.2 if len(bidders) >= 4 else 5.0
    bidder_col = max(4.2, (usable_width - first_col) / len(bidders))
    widths = [first_col] + [bidder_col] * len(bidders)

    header_cells = table.rows[0].cells
    set_cell_text(header_cells[0], "评分项/评分依据", size=8.8, bold=True, align_center=True)
    set_cell_shading(header_cells[0], "D9EAF7")
    set_cell_width(header_cells[0], widths[0])
    for idx, bidder in enumerate(bidders, start=1):
        set_cell_text(header_cells[idx], f"{bidder}\n核心举措/承诺", size=8.8, bold=True, align_center=True)
        set_cell_shading(header_cells[idx], "D9EAF7")
        set_cell_width(header_cells[idx], widths[idx])

    for row_data in rows:
        cells = table.add_row().cells
        set_cell_text(cells[0], as_text(row_data.get("criterion")), size=8.2, bold=False)
        set_cell_width(cells[0], widths[0])
        cell_map = row_data.get("cells") or {}
        for idx, bidder in enumerate(bidders, start=1):
            text = as_text(cell_map.get(bidder, "未见与本评分项直接对应的证据。"))
            set_cell_text(cells[idx], text, size=8.2, bold=False)
            set_cell_width(cells[idx], widths[idx])


def add_appendices(document: Document, appendices: Iterable[Dict[str, Any]]) -> None:
    for appendix in appendices:
        heading = appendix.get("heading")
        if heading:
            document.add_page_break()
            p = document.add_paragraph()
            r = p.add_run(str(heading))
            set_run_font(r, size=13, bold=True)
        for paragraph_text in appendix.get("paragraphs") or []:
            p = document.add_paragraph(str(paragraph_text))
            apply_paragraph_font(p, size=9)
        table_data = appendix.get("table")
        if table_data:
            headers = table_data.get("headers") or []
            body_rows = table_data.get("rows") or []
            table = document.add_table(rows=1, cols=len(headers))
            table.style = "Table Grid"
            for idx, header in enumerate(headers):
                set_cell_text(table.rows[0].cells[idx], str(header), size=8.5, bold=True, align_center=True)
                set_cell_shading(table.rows[0].cells[idx], "D9EAF7")
            for body in body_rows:
                cells = table.add_row().cells
                for idx, value in enumerate(body):
                    set_cell_text(cells[idx], str(value), size=8.2)


def build_docx(data: Dict[str, Any], output_path: Path) -> None:
    document = Document()
    usable_width = configure_page(document, len(data.get("bidders") or []))
    styles = document.styles
    styles["Normal"].font.name = FONT_NAME
    styles["Normal"]._element.rPr.rFonts.set(qn("w:eastAsia"), FONT_NAME)
    styles["Normal"].font.size = Pt(9)

    add_project_header(document, data)
    build_main_table(document, data, usable_width)
    add_appendices(document, data.get("appendices") or [])
    document.save(output_path)


def main() -> int:
    parser = argparse.ArgumentParser(description="build a docx bid analysis table from analysis.json")
    parser.add_argument("analysis_json", help="path to utf-8 analysis json")
    parser.add_argument("output_docx", help="path to output docx")
    args = parser.parse_args()

    data_path = Path(args.analysis_json)
    output_path = Path(args.output_docx)
    data = json.loads(data_path.read_text(encoding="utf-8"))
    build_docx(data, output_path)
    print(f"wrote {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
