#!/usr/bin/env python3
"""Extract bid documents into page-indexed json and markdown.

Supports text pdf files directly. For doc/docx files, uses libreoffice to render a
temporary pdf first, then extracts page text from that pdf. This gives page
numbers that are closer to what reviewers see in a rendered document.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List


def normalize_text(text: str) -> str:
    text = text.replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def convert_office_to_pdf(src: Path, work_dir: Path) -> Path:
    soffice = shutil.which("libreoffice") or shutil.which("soffice")
    if not soffice:
        raise RuntimeError("libreoffice/soffice not found; cannot convert office document to pdf")

    out_dir = work_dir / "pdf"
    out_dir.mkdir(parents=True, exist_ok=True)
    home_dir = work_dir / "home"
    home_dir.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env["HOME"] = str(home_dir)

    cmd = [
        soffice,
        "--headless",
        "--convert-to",
        "pdf",
        "--outdir",
        str(out_dir),
        str(src),
    ]
    proc = subprocess.run(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if proc.returncode != 0:
        raise RuntimeError(
            "libreoffice conversion failed\nstdout:\n{}\nstderr:\n{}".format(proc.stdout, proc.stderr)
        )

    candidates = sorted(out_dir.glob(src.stem + "*.pdf")) or sorted(out_dir.glob("*.pdf"))
    if not candidates:
        raise RuntimeError("libreoffice conversion succeeded but no pdf was created")
    return candidates[0]


def extract_pdf_pages(pdf_path: Path) -> List[Dict[str, Any]]:
    pages: List[Dict[str, Any]] = []
    try:
        import pdfplumber  # type: ignore

        with pdfplumber.open(str(pdf_path)) as pdf:
            for index, page in enumerate(pdf.pages, start=1):
                try:
                    text = page.extract_text(x_tolerance=1, y_tolerance=3) or ""
                except Exception:
                    text = ""
                pages.append({"page": index, "text": normalize_text(text)})
        return pages
    except Exception as exc:
        print(f"warning: pdfplumber failed for {pdf_path}: {exc}; falling back to pypdf", file=sys.stderr)

    from pypdf import PdfReader  # type: ignore

    reader = PdfReader(str(pdf_path))
    for index, page in enumerate(reader.pages, start=1):
        try:
            text = page.extract_text() or ""
        except Exception:
            text = ""
        pages.append({"page": index, "text": normalize_text(text)})
    return pages


def write_outputs(record: Dict[str, Any], out_dir: Path) -> Dict[str, str]:
    source = Path(record["source_file"])
    safe_stem = re.sub(r"[^A-Za-z0-9_.\-\u4e00-\u9fff]+", "_", source.stem).strip("_") or "document"
    json_path = out_dir / f"{safe_stem}.pages.json"
    md_path = out_dir / f"{safe_stem}.pages.md"

    json_path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [f"# {source.name}", "", f"page_count: {record['page_count']}", ""]
    for page in record["pages"]:
        lines.append(f"## p{page['page']}")
        lines.append(page.get("text", ""))
        lines.append("")
    md_path.write_text("\n".join(lines), encoding="utf-8")
    return {"json": str(json_path), "markdown": str(md_path)}


def process_file(path: Path, out_dir: Path, keep_intermediate_pdf: bool = False) -> Dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(path)

    suffix = path.suffix.lower()
    with tempfile.TemporaryDirectory(prefix="bid_text_") as tmp:
        work_dir = Path(tmp)
        if suffix == ".pdf":
            pdf_path = path
            extracted_from = str(path)
        elif suffix in {".docx", ".doc"}:
            pdf_path = convert_office_to_pdf(path, work_dir)
            extracted_from = str(pdf_path)
            if keep_intermediate_pdf:
                kept = out_dir / f"{path.stem}.rendered.pdf"
                shutil.copy2(pdf_path, kept)
                extracted_from = str(kept)
        else:
            raise ValueError(f"unsupported file type: {path.suffix}")

        pages = extract_pdf_pages(pdf_path)

    total_chars = sum(len(p.get("text", "")) for p in pages)
    warnings: List[str] = []
    if pages and total_chars < max(80, 40 * len(pages)):
        warnings.append(
            "extracted text is very short; the file may be scanned or image-based. ask for a text pdf/docx or use careful manual verification."
        )

    record: Dict[str, Any] = {
        "source_file": str(path),
        "source_name": path.name,
        "input_type": suffix.lstrip("."),
        "extracted_from": extracted_from,
        "page_count": len(pages),
        "total_extracted_chars": total_chars,
        "warnings": warnings,
        "pages": pages,
    }
    record["outputs"] = write_outputs(record, out_dir)
    return record


def main() -> int:
    parser = argparse.ArgumentParser(description="extract bid documents into page-indexed json and markdown")
    parser.add_argument("files", nargs="+", help="pdf/docx/doc files to extract")
    parser.add_argument("--out-dir", default="extracted_pages", help="directory for .pages.json and .pages.md outputs")
    parser.add_argument("--keep-intermediate-pdf", action="store_true", help="keep rendered pdf for doc/docx inputs")
    args = parser.parse_args()

    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    records: List[Dict[str, Any]] = []
    had_error = False
    for raw in args.files:
        try:
            record = process_file(Path(raw).resolve(), out_dir, args.keep_intermediate_pdf)
            records.append(record)
            print(f"ok: {record['source_name']} -> {record['outputs']['json']}")
            for warning in record.get("warnings", []):
                print(f"warning: {record['source_name']}: {warning}", file=sys.stderr)
        except Exception as exc:
            had_error = True
            print(f"error: failed to process {raw}: {exc}", file=sys.stderr)

    if records:
        combined = out_dir / "combined.pages.json"
        combined.write_text(json.dumps({"documents": records}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"combined: {combined}")

    return 1 if had_error else 0


if __name__ == "__main__":
    raise SystemExit(main())
