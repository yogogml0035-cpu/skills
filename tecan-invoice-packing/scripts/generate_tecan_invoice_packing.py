#!/usr/bin/env python3
"""生成帝肯进口发票和箱单工作簿。

这是可移植的帝肯工作流实现：

    空运单 PDF → MinerU → 持久化 Markdown → 校验物流数据
    → 匹配订单/信息工作簿 → 发票和箱单 .xlsx

MinerU 服务地址固定为 http://10.11.0.110:6006/，无需运行时配置。
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import time
import uuid
from collections.abc import Iterable, Mapping, Sequence
from copy import copy
from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.request import Request, urlopen

try:
    from openpyxl import load_workbook
except ImportError as exc:  # pragma: no cover - 取决于调用智能体的环境
    raise SystemExit(
        "缺少依赖 openpyxl。请在技能目录中执行 "
        "python -m pip install -r requirements.txt。"
    ) from exc


SKILL_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TEMPLATE = SKILL_ROOT / "assets" / "Tecan_进口_发票箱单_空运.xlsx"
DEFAULT_MINERU_BASE_URL = "http://10.11.0.110:6006/"
DEFAULT_MINERU_BACKEND = "vlm-auto-engine"

CUSTOMS_INVOICE_SHEET = "Customs invoice"
PACKING_LIST_SHEET = "Packing List"
DETAIL_START_ROW = 33
MAX_TEMPLATE_DETAIL_ROWS = 25
DETAIL_INSERT_ROW = DETAIL_START_ROW + MAX_TEMPLATE_DETAIL_ROWS
CUSTOMS_TOTAL_ROW = 66
PACKING_TOTAL_PCS_ROW = 68
OUTPUT_FILENAME_PREFIX = "Tecan_进口_发票箱单_空运"
WEIGHT_QUANT = Decimal("0.001")

ORDER_REQUIRED_HEADERS = frozenset({"PN", "Order Qty", "Amount"})
ORDER_FIELD_NAMES = ("PN", "Order Qty", "Amount")
INFO_REQUIRED_HEADERS = frozenset({"料号", "英文品名", "原产国"})
INFO_WEIGHT_HEADERS = ("净重", "参考净重")
INFO_WORKSHEET_NAME = "Sheet1"

_CURRENCY_TOKEN_PATTERN = r"(?:US\$|[$¥￥€£]|USD|EUR|CNY|RMB|JPY|GBP|SGD|HKD|CHF|AUD|CAD)"
_CURRENCY_PREFIX_RE = re.compile(rf"^{_CURRENCY_TOKEN_PATTERN}", flags=re.IGNORECASE)
_CURRENCY_SUFFIX_RE = re.compile(rf"{_CURRENCY_TOKEN_PATTERN}$", flags=re.IGNORECASE)
_CURRENCY_TEXT_RE = re.compile(_CURRENCY_TOKEN_PATTERN, flags=re.IGNORECASE)
_MONEY_TEXT_RE = re.compile(
    r"^[+-]?(?:\d+(?:\.\d+)?|\d{1,3}(?:,\d{3})+(?:\.\d+)?)$"
)
_NUMBER_FORMAT_DOLLAR_RE = re.compile(r"\$\$|\$(?!-)")

# MinerU Markdown 锚点与当前帝肯规范实现保持一致。
_PIECES_LABEL_RE = re.compile(
    r"\bNo\.?\s+of\s+Pieces(?:\s+RCP)?\b", flags=re.IGNORECASE
)
_GROSS_WEIGHT_LABEL_RE = re.compile(r"\bGross\s+Weight\b", flags=re.IGNORECASE)
_SPEDITIONSAUFTRAG_LABEL_RE = re.compile(r"\bSpeditionsauftrag\b", re.IGNORECASE)
_ANZAHL_LABEL_RE = re.compile(r"Anzahl", re.IGNORECASE)
_GEWICHT_LABEL_RE = re.compile(r"Gewicht\s*kg", re.IGNORECASE)
_PALLET_TOKEN_RE = re.compile(
    r"(?P<count>\d+)\s*(?:EW-?Pal(?:ette)?|Pal(?:ette)?|托盘|托)\b",
    re.IGNORECASE,
)
_ANZAHL_COUNT_RE = re.compile(r"Anzahl\s*:?\s*(?P<count>\d+)\b", re.IGNORECASE)
_DIMENSION_TOKEN_RE = re.compile(r"\d+\s*[xX×]\s*\d+(?:\s*[xX×]\s*\d+)?")
_PALLET_LABEL_RE = re.compile(r"\bPALLETS?\b", re.IGNORECASE)
_BILL_OF_LADING_WEIGHT_TOKEN_RE = re.compile(
    r"(?<![\d])(\d{1,3}(?:[\.,]\d{3})+(?:[\.,]\d+)?|\d+(?:[\.,]\d+)?)\s*KGS?\b",
    re.IGNORECASE,
)
_AWB_DATA_LINE_RE = re.compile(
    r"^\s*(?P<pieces>\d+)\s+(?P<weight>\d+(?:[\.,]\d+)?)\s*K(?:G|GS)?\b",
    re.IGNORECASE,
)
_NUMBER_TOKEN_RE = re.compile(
    r"(?<!\w)([+-]?\d+(?:[\.,]\d+)?)(?!\d)(?:\s*[Kk]+[GgSs]*)?"
)
_PACKAGING_WORD_PATTERN = (
    r"(?:PCS?|PIECES?|PKGS?|PACKAGES?|CTNS?|CARTONS?|PALLETS?|PAL(?:LET)?|托盘|托|件)"
)
_BEST_EFFORT_PIECES_RE = re.compile(
    rf"(?:(?P<before>\d+)\s*{_PACKAGING_WORD_PATTERN}|"
    rf"{_PACKAGING_WORD_PATTERN}\s*:?\s*(?P<after>\d+))",
    re.IGNORECASE,
)
_BEST_EFFORT_WEIGHT_UNIT_RE = re.compile(
    r"(?<!\d)(?P<weight>\d{1,3}(?:[\.,]\d{3})+(?:[\.,]\d+)?|"
    r"\d+(?:[\.,]\d+)?)\s*(?:K(?:\s*[Gg68]\s*[Ss5]?)?|千克|公斤)(?!\w)",
    re.IGNORECASE,
)
_HTML_TABLE_RE = re.compile(r"<table\b.*?</table>", re.IGNORECASE | re.DOTALL)

_TASK_RUNNING_STATUSES = frozenset(
    {"pending", "processing", "queued", "running", "submitted", "in_progress"}
)
_TASK_COMPLETED_STATUSES = frozenset({"completed", "done", "success", "succeeded"})
_TASK_FAILED_STATUSES = frozenset({"failed", "error", "cancelled", "canceled"})


class TecanSkillError(RuntimeError):
    """预期内、可由用户解决的校验或服务错误。"""


@dataclass(frozen=True)
class OrderRow:
    excel_row: int
    pn: str
    raw_pn: str
    order_qty: int
    net_price: Decimal
    amount: Decimal


@dataclass(frozen=True)
class InfoRecord:
    pn: str
    description: str
    origin_country: str
    unit_net_weight: Decimal
    source_path: Path
    source_row: int
    source_sheet: str
    weight_header: str

    def value_key(self) -> tuple[str, str, Decimal]:
        return (self.description, self.origin_country, self.unit_net_weight)


@dataclass(frozen=True)
class WeightRow:
    order_row: OrderRow
    info_record: InfoRecord
    net_weight: Decimal
    gross_weight: Decimal


@dataclass(frozen=True)
class LogisticsResolution:
    pieces: int
    gross_weight: Decimal
    pieces_source: str
    gross_weight_source: str
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class ParsedInfoWorkbook:
    source_path: Path
    records: tuple[InfoRecord, ...]
    invalid_by_pn: Mapping[str, tuple[dict[str, Any], ...]]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "根据订单工作簿、1 至 2 份信息工作簿和空运单 PDF，生成帝肯进口发票箱单 Excel。"
        )
    )
    parser.add_argument("--order", required=True, help="帝肯订单 .xlsx 路径")
    parser.add_argument(
        "--info",
        action="append",
        required=True,
        help="帝肯配件/设备信息 .xlsx 路径；提供 1 次或 2 次",
    )
    air_waybill = parser.add_mutually_exclusive_group(required=True)
    air_waybill.add_argument(
        "--air-waybill", help="交给固定 MinerU 服务解析的空运单 PDF"
    )
    air_waybill.add_argument(
        "--air-waybill-markdown",
        help="已有的 MinerU Markdown；使用它时不再次调用 MinerU",
    )
    parser.add_argument(
        "--output",
        default=".",
        help=(
            "输出 .xlsx 路径或输出目录。目录会生成标准的帝肯时间戳文件名。"
        ),
    )
    parser.add_argument(
        "--template",
        default=str(DEFAULT_TEMPLATE),
        help="发票箱单 .xlsx 模板路径（默认：内置当前模板）",
    )
    parser.add_argument(
        "--markdown-output",
        help="持久化 MinerU Markdown 审计产物的可选路径",
    )
    parser.add_argument(
        "--canonical-output",
        help="已校验物流 JSON 审计产物的可选路径",
    )
    parser.add_argument(
        "--prefer-info",
        help=(
            "仅当提供的信息工作簿对同一 PN 存在冲突值时，显式指定要使用的信息工作簿。"
        ),
    )
    parser.add_argument(
        "--pieces",
        help="可选：从空运单视觉复核后指定总件数，覆盖 Markdown 自动提取值。",
    )
    parser.add_argument(
        "--gross-weight",
        help="可选：从空运单视觉复核后指定总毛重（kg），覆盖 Markdown 自动提取值。",
    )
    parser.add_argument(
        "--timeout-seconds",
        type=float,
        default=600.0,
        help="使用 --air-waybill 时 MinerU 的总等待时间（默认：600 秒）",
    )
    parser.add_argument(
        "--poll-seconds",
        type=float,
        default=1.0,
        help="MinerU 状态轮询间隔（秒，默认：1）",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    # Windows 控制台可能默认使用旧代码页；含中文文件名的 JSON 必须可被所有调用智能体读取。
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    try:
        result = run(args)
    except TecanSkillError as exc:
        print(
            json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False),
            file=sys.stderr,
        )
        return 2
    except KeyboardInterrupt:
        print(json.dumps({"ok": False, "error": "操作已取消。"}, ensure_ascii=False), file=sys.stderr)
        return 130
    print(json.dumps({"ok": True, **result}, ensure_ascii=False, indent=2))
    return 0


def run(args: argparse.Namespace) -> dict[str, Any]:
    info_args = list(args.info or [])
    if len(info_args) not in {1, 2}:
        raise TecanSkillError("必须提供 1 至 2 个帝肯信息 Excel（重复使用 --info）。")

    order_path = _existing_xlsx_path(args.order, "订单 Excel")
    info_paths = tuple(_existing_xlsx_path(value, "信息 Excel") for value in info_args)
    template_path = _existing_xlsx_path(args.template, "发票箱单模板")
    output_path, markdown_path, canonical_path = _output_paths(args)

    order_rows, currency = parse_order_excel(order_path)
    info_workbooks = tuple(parse_info_excel(path) for path in info_paths)
    prefer_info = _optional_existing_xlsx_path(args.prefer_info, "指定的信息 Excel")
    info_by_pn = build_info_lookup(info_workbooks, prefer_info=prefer_info)
    matched_rows = match_order_info(order_rows, info_by_pn, info_workbooks)

    markdown, source_filename = _resolve_air_waybill_markdown(args)
    persisted_markdown = _wrap_mineru_markdown(source_filename, markdown)
    _write_text(markdown_path, persisted_markdown)
    fallback_gross_weight = sum(
        (
            _quantize(row.info_record.unit_net_weight * Decimal(row.order_row.order_qty))
            for row in matched_rows
        ),
        Decimal(0),
    )
    logistics = extract_logistics_from_markdown(
        persisted_markdown,
        fallback_gross_weight=fallback_gross_weight,
        pieces_override=args.pieces,
        gross_weight_override=args.gross_weight,
    )
    _write_json(
        canonical_path,
        {
            "schema_version": 1,
            "source": "mineru_markdown_best_effort",
            "source_markdown": str(markdown_path),
            "pieces": {
                "value": logistics.pieces,
                "confidence": _logistics_confidence(logistics.pieces_source),
                "source": logistics.pieces_source,
            },
            "gross_weight": {
                "value": _decimal_json(logistics.gross_weight),
                "confidence": _logistics_confidence(logistics.gross_weight_source),
                "source": logistics.gross_weight_source,
            },
            "manual_check_fields": _logistics_manual_check_fields(logistics),
            "warnings": list(logistics.warnings),
        },
    )

    weight_rows, total_net_weight = calculate_weight_rows(matched_rows, logistics.gross_weight)
    generate_workbook(
        template_path=template_path,
        output_path=output_path,
        weight_rows=weight_rows,
        pieces=logistics.pieces,
        gross_weight=logistics.gross_weight,
        currency=currency,
    )
    non_primary_sources = [
        {
            "pn": row.info_record.pn,
            "source_filename": row.info_record.source_path.name,
            "source_sheet": row.info_record.source_sheet,
            "source_row": row.info_record.source_row,
        }
        for row in matched_rows
        if row.info_record.source_sheet != INFO_WORKSHEET_NAME
    ]
    return {
        "output": str(output_path),
        "mineru_markdown": str(markdown_path),
        "logistics_canonical": str(canonical_path),
        "summary": {
            "order_row_count": len(order_rows),
            "item_count": len(weight_rows),
            "currency": currency,
            "pieces": logistics.pieces,
            "total_net_weight": _decimal_json(total_net_weight),
            "total_gross_weight": _decimal_json(logistics.gross_weight),
        },
        "non_primary_sheet_sources": non_primary_sources,
        "logistics_warnings": list(logistics.warnings),
    }


# ---------------------------------------------------------------------------
# 工作簿输入解析与确定性匹配
# ---------------------------------------------------------------------------


def parse_order_excel(path: Path) -> tuple[tuple[OrderRow, ...], str]:
    try:
        workbook = load_workbook(path, read_only=True, data_only=True)
    except Exception as exc:
        raise TecanSkillError(f"无法读取订单 Excel：{path.name}。") from exc
    try:
        sheet = workbook.worksheets[0]
        header_cells = next(sheet.iter_rows(min_row=1, max_row=1), ())
        header_indexes = _header_indexes(header_cells)
        missing_headers = sorted(ORDER_REQUIRED_HEADERS.difference(header_indexes))
        if missing_headers:
            raise TecanSkillError(
                f"订单 Excel 缺少必要表头：PN、Order Qty、Amount（缺少：{', '.join(missing_headers)}）。"
            )
        has_net_price = "Net Price" in header_indexes
        parsed_rows: list[OrderRow] = []
        errors: list[dict[str, Any]] = []
        currencies: set[str] = set()
        for excel_row, cells in enumerate(sheet.iter_rows(min_row=2), start=2):
            if _is_empty_order_row(cells, header_indexes):
                continue
            pn_cell = _cell(cells, header_indexes["PN"])
            qty_cell = _cell(cells, header_indexes["Order Qty"])
            amount_cell = _cell(cells, header_indexes["Amount"])
            net_price_cell = _cell(cells, header_indexes["Net Price"]) if has_net_price else None

            pn = normalize_pn(_cell_value(pn_cell))
            qty = _parse_positive_integer(_cell_value(qty_cell))
            amount, amount_currencies = _parse_money_cell(amount_cell)
            net_price, price_currencies = _parse_money_cell(net_price_cell) if has_net_price else (None, ())
            invalid: list[str] = []
            if not pn:
                invalid.append("PN")
            if qty is None:
                invalid.append("Order Qty")
            if has_net_price and net_price is None:
                invalid.append("Net Price")
            if amount is None:
                invalid.append("Amount")
            if not has_net_price and qty is not None and amount is not None:
                net_price = amount / Decimal(qty)
            if invalid:
                errors.append(
                    {
                        "excel_row": excel_row,
                        "pn": _public_cell_text(_cell_value(pn_cell)),
                        "invalid_fields": invalid,
                    }
                )
                continue
            assert qty is not None and net_price is not None and amount is not None
            currencies.update(amount_currencies)
            currencies.update(price_currencies)
            parsed_rows.append(
                OrderRow(
                    excel_row=excel_row,
                    pn=pn,
                    raw_pn=_public_cell_text(_cell_value(pn_cell)),
                    order_qty=qty,
                    net_price=net_price,
                    amount=amount,
                )
            )
        if errors:
            raise TecanSkillError(
                "订单 Excel 存在非法行；请修正 PN、Order Qty、Amount，"
                "以及存在时的 Net Price。详情："
                + json.dumps(errors, ensure_ascii=False)
            )
        if not parsed_rows:
            raise TecanSkillError("订单 Excel 没有可生成的有效明细行。")
        if len(currencies) > 1:
            raise TecanSkillError(
                "订单 Excel 存在多个币种，请保持整张订单表只使用单一币种："
                + ", ".join(sorted(currencies))
            )
        return tuple(parsed_rows), next(iter(currencies), "RMB")
    finally:
        workbook.close()


def parse_info_excel(path: Path) -> ParsedInfoWorkbook:
    try:
        workbook = load_workbook(path, read_only=True, data_only=True)
    except Exception as exc:
        raise TecanSkillError(f"无法读取信息 Excel：{path.name}。") from exc
    try:
        recognized: list[tuple[str, Any, dict[str, int], tuple[str, ...]]] = []
        for sheet in workbook.worksheets:
            header_cells = next(sheet.iter_rows(min_row=1, max_row=1), ())
            header_indexes = _header_indexes(header_cells)
            missing = INFO_REQUIRED_HEADERS.difference(header_indexes)
            weight_headers = tuple(
                header for header in INFO_WEIGHT_HEADERS if header in header_indexes
            )
            if not missing and weight_headers:
                recognized.append((sheet.title, sheet, header_indexes, weight_headers))
        if not recognized:
            raise TecanSkillError(
                f"信息 Excel {path.name} 缺少必要表头：料号、英文品名、原产国，以及 净重 或 参考净重。"
            )

        # 对每个 PN 优先使用 Sheet1，随后按工作簿顺序使用其他工作表。
        recognized.sort(key=lambda spec: (spec[0] != INFO_WORKSHEET_NAME,))
        selected_by_pn: dict[str, InfoRecord] = {}
        invalid_by_pn: dict[str, list[dict[str, Any]]] = {}

        for sheet_name, sheet, header_indexes, weight_headers in recognized:
            complete_by_pn: dict[str, list[InfoRecord]] = {}
            local_invalid: dict[str, list[dict[str, Any]]] = {}
            for excel_row, cells in enumerate(sheet.iter_rows(min_row=2), start=2):
                pn = normalize_pn(_cell_value(_cell(cells, header_indexes["料号"])))
                if not pn:
                    continue
                description = _required_text(_cell_value(_cell(cells, header_indexes["英文品名"])))
                origin_country = _required_text(_cell_value(_cell(cells, header_indexes["原产国"])))
                weight = _parse_info_weight(cells, header_indexes, weight_headers)
                missing_fields: list[str] = []
                if description is None:
                    missing_fields.append("英文品名")
                if origin_country is None:
                    missing_fields.append("原产国")
                if weight is None:
                    missing_fields.append("净重/参考净重")
                if missing_fields:
                    local_invalid.setdefault(pn, []).append(
                        {
                            "source_filename": path.name,
                            "source_sheet": sheet_name,
                            "source_row": excel_row,
                            "missing_fields": missing_fields,
                        }
                    )
                    continue
                weight_header, unit_net_weight = weight
                complete_by_pn.setdefault(pn, []).append(
                    InfoRecord(
                        pn=pn,
                        description=description,
                        origin_country=origin_country,
                        unit_net_weight=unit_net_weight,
                        source_path=path,
                        source_row=excel_row,
                        source_sheet=sheet_name,
                        weight_header=weight_header,
                    )
                )

            local_selected: dict[str, InfoRecord] = {}
            for pn, records in complete_by_pn.items():
                first = records[0]
                if any(record.value_key() != first.value_key() for record in records[1:]):
                    raise TecanSkillError(
                        f"信息 Excel {path.name} 的 {sheet_name} 中，料号 {pn} 存在互相冲突的完整记录；"
                        "请先明确要采用的唯一记录。"
                    )
                local_selected[pn] = first
            for pn, record in local_selected.items():
                selected_by_pn.setdefault(pn, record)
            for pn, invalid in local_invalid.items():
                if pn not in selected_by_pn:
                    invalid_by_pn.setdefault(pn, []).extend(invalid)

        return ParsedInfoWorkbook(
            source_path=path,
            records=tuple(selected_by_pn.values()),
            invalid_by_pn={key: tuple(value) for key, value in invalid_by_pn.items()},
        )
    finally:
        workbook.close()


def build_info_lookup(
    workbooks: Iterable[ParsedInfoWorkbook], *, prefer_info: Path | None
) -> dict[str, InfoRecord]:
    candidates_by_pn: dict[str, list[InfoRecord]] = {}
    for parsed in workbooks:
        for record in parsed.records:
            candidates_by_pn.setdefault(record.pn, []).append(record)

    selected: dict[str, InfoRecord] = {}
    for pn, candidates in candidates_by_pn.items():
        first = candidates[0]
        if all(candidate.value_key() == first.value_key() for candidate in candidates[1:]):
            selected[pn] = first
            continue
        if prefer_info is not None:
            preferred = [
                candidate
                for candidate in candidates
                if candidate.source_path.resolve() == prefer_info.resolve()
            ]
            if preferred and all(
                candidate.value_key() == preferred[0].value_key() for candidate in preferred[1:]
            ):
                selected[pn] = preferred[0]
                continue
        details = [
            {
                "source_filename": candidate.source_path.name,
                "source_sheet": candidate.source_sheet,
                "source_row": candidate.source_row,
                "description": candidate.description,
                "origin_country": candidate.origin_country,
                "unit_net_weight": _decimal_json(candidate.unit_net_weight),
            }
            for candidate in candidates
        ]
        raise TecanSkillError(
            f"料号 {pn} 在信息 Excel 中存在关键字段冲突。请以 --prefer-info 显式选择一份信息表后重试："
            + json.dumps(details, ensure_ascii=False)
        )
    return selected


def match_order_info(
    order_rows: Iterable[OrderRow],
    info_by_pn: Mapping[str, InfoRecord],
    info_workbooks: Iterable[ParsedInfoWorkbook],
) -> tuple[WeightRow, ...]:
    del info_workbooks  # Keeps the validation boundary explicit in the public workflow.
    missing = [
        {"excel_row": order.excel_row, "pn": order.pn}
        for order in order_rows
        if order.pn not in info_by_pn
    ]
    if missing:
        raise TecanSkillError(
            "订单 PN 未在信息 Excel 的所有工作表中找到完整唯一记录："
            + json.dumps(missing, ensure_ascii=False)
        )
    return tuple(
        WeightRow(
            order_row=order,
            info_record=info_by_pn[order.pn],
            net_weight=Decimal(0),
            gross_weight=Decimal(0),
        )
        for order in order_rows
    )


def calculate_weight_rows(
    matched_rows: Iterable[WeightRow], gross_total: Decimal
) -> tuple[tuple[WeightRow, ...], Decimal]:
    rows = tuple(matched_rows)
    if not rows:
        raise TecanSkillError("订单和信息表匹配结果为空，无法计算净重和毛重分摊。")
    net_weights = tuple(
        _quantize(row.info_record.unit_net_weight * Decimal(row.order_row.order_qty))
        for row in rows
    )
    total_net_weight = sum(net_weights, Decimal(0))
    if total_net_weight <= 0:
        raise TecanSkillError("订单总净重为 0 或无法计算，无法分摊总毛重。")

    gross_total = _quantize(gross_total)
    gross_weights: list[Decimal] = []
    allocated = Decimal(0)
    for index, net_weight in enumerate(net_weights):
        if index == len(net_weights) - 1:
            gross_weight = gross_total - allocated
        else:
            gross_weight = _quantize((net_weight / total_net_weight) * gross_total)
            allocated += gross_weight
        gross_weights.append(gross_weight)
    return (
        tuple(
            WeightRow(
                order_row=row.order_row,
                info_record=row.info_record,
                net_weight=net_weight,
                gross_weight=gross_weight,
            )
            for row, net_weight, gross_weight in zip(
                rows, net_weights, gross_weights, strict=True
            )
        ),
        total_net_weight,
    )


# ---------------------------------------------------------------------------
# MinerU PDF → Markdown（可移植 HTTP 客户端）及 Markdown 提取
# ---------------------------------------------------------------------------


def _resolve_air_waybill_markdown(args: argparse.Namespace) -> tuple[str, str]:
    if args.air_waybill_markdown:
        path = _existing_path(args.air_waybill_markdown, "MinerU Markdown")
        try:
            return path.read_text(encoding="utf-8"), path.name
        except OSError as exc:
            raise TecanSkillError(f"无法读取 MinerU Markdown：{path.name}。") from exc

    pdf_path = _existing_path(args.air_waybill, "空运单 PDF")
    if pdf_path.suffix.lower() != ".pdf":
        raise TecanSkillError("空运单必须是 .pdf，或改用 --air-waybill-markdown。")
    return _parse_pdf_with_mineru(pdf_path, args), pdf_path.name


def _parse_pdf_with_mineru(pdf_path: Path, args: argparse.Namespace) -> str:
    base_url = DEFAULT_MINERU_BASE_URL
    backend = DEFAULT_MINERU_BACKEND
    if args.timeout_seconds <= 0 or args.poll_seconds <= 0:
        raise TecanSkillError("MinerU 超时和轮询间隔必须为正数。")

    headers = {"Accept": "application/json"}
    try:
        pdf_bytes = pdf_path.read_bytes()
    except OSError as exc:
        raise TecanSkillError(f"无法读取空运单 PDF：{pdf_path.name}。") from exc
    payload, content_type = _multipart_payload(
        fields={"backend": backend, "return_md": "true"},
        filename=pdf_path.name,
        file_bytes=pdf_bytes,
    )
    submit_headers = {**headers, "Content-Type": content_type}
    submission = _request_json(
        _join_service_endpoint(base_url, "tasks"),
        method="POST",
        headers=submit_headers,
        body=payload,
        timeout=args.timeout_seconds,
    )
    _raise_if_service_error(submission, phase="提交")
    task_id = _task_id(submission)
    if not task_id:
        raise TecanSkillError("MinerU 提交成功但服务未返回 task_id。")

    deadline = time.monotonic() + args.timeout_seconds
    status_url = _canonicalize_endpoint(base_url, _task_url(submission, "status_url", f"tasks/{task_id}"))
    result_url = _canonicalize_endpoint(
        base_url, _task_url(submission, "result_url", f"tasks/{task_id}/result")
    )
    while True:
        if time.monotonic() >= deadline:
            raise TecanSkillError("MinerU 解析超时，请稍后重试。")
        status_payload = _request_json(
            status_url,
            method="GET",
            headers=headers,
            body=None,
            timeout=min(args.timeout_seconds, max(1.0, deadline - time.monotonic())),
        )
        status = _task_status(status_payload)
        if status in _TASK_COMPLETED_STATUSES:
            break
        if status in _TASK_FAILED_STATUSES:
            _raise_if_service_error(status_payload, phase="轮询")
            raise TecanSkillError(f"MinerU 解析失败，任务状态：{status}。")
        _raise_if_service_error(status_payload, phase="轮询", allow_running=True)
        time.sleep(min(args.poll_seconds, max(0.0, deadline - time.monotonic())))

    while True:
        if time.monotonic() >= deadline:
            raise TecanSkillError("MinerU 结果获取超时，请稍后重试。")
        status_code, result_payload = _request_json_with_status(
            result_url,
            method="GET",
            headers=headers,
            body=None,
            timeout=min(args.timeout_seconds, max(1.0, deadline - time.monotonic())),
        )
        if status_code == 202:
            time.sleep(min(args.poll_seconds, max(0.0, deadline - time.monotonic())))
            continue
        _raise_if_service_error(result_payload, phase="获取结果")
        markdown = _markdown_value(result_payload, filename=pdf_path.name)
        if markdown:
            return markdown
        raise TecanSkillError("MinerU 解析成功但未返回 Markdown 内容。")


def _multipart_payload(
    *, fields: Mapping[str, str], filename: str, file_bytes: bytes
) -> tuple[bytes, str]:
    boundary = f"----TecanSkill{uuid.uuid4().hex}"
    chunks: list[bytes] = []
    for key, value in fields.items():
        chunks.extend(
            [
                f"--{boundary}\r\n".encode(),
                f'Content-Disposition: form-data; name="{key}"\r\n\r\n'.encode(),
                str(value).encode("utf-8"),
                b"\r\n",
            ]
        )
    safe_filename = filename.replace('"', "_").replace("\r", "_").replace("\n", "_")
    chunks.extend(
        [
            f"--{boundary}\r\n".encode(),
            (
                'Content-Disposition: form-data; name="files"; '
                f'filename="{safe_filename}"\r\n'
            ).encode(),
            b"Content-Type: application/pdf\r\n\r\n",
            file_bytes,
            b"\r\n",
            f"--{boundary}--\r\n".encode(),
        ]
    )
    return b"".join(chunks), f"multipart/form-data; boundary={boundary}"


def _request_json(
    url: str, *, method: str, headers: Mapping[str, str], body: bytes | None, timeout: float
) -> Mapping[str, Any]:
    _status, payload = _request_json_with_status(
        url, method=method, headers=headers, body=body, timeout=timeout
    )
    return payload


def _request_json_with_status(
    url: str, *, method: str, headers: Mapping[str, str], body: bytes | None, timeout: float
) -> tuple[int, Mapping[str, Any]]:
    request = Request(url, data=body, headers=dict(headers), method=method)
    try:
        with urlopen(request, timeout=timeout) as response:
            status = int(response.status)
            raw = response.read()
    except HTTPError as exc:
        raw = exc.read()
        detail = _response_detail(raw)
        suffix = f"（{detail}）" if detail else ""
        raise TecanSkillError(f"MinerU 服务返回 HTTP {exc.code}{suffix}。") from exc
    except URLError as exc:
        raise TecanSkillError("MinerU 服务不可达，请检查地址或网络连通性。") from exc
    except TimeoutError as exc:
        raise TecanSkillError("MinerU 请求超时，请稍后重试。") from exc
    try:
        decoded = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise TecanSkillError("MinerU 服务返回了无法识别的 JSON。") from exc
    if not isinstance(decoded, Mapping):
        raise TecanSkillError("MinerU 服务返回了无法识别的 JSON 对象。")
    return status, decoded


def _response_detail(raw: bytes) -> str:
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return ""
    return _payload_message(payload) if isinstance(payload, Mapping) else ""


def _join_service_endpoint(base_url: str, path: str) -> str:
    return urljoin(_normalized_base_url(base_url), path.lstrip("/"))


def _canonicalize_endpoint(base_url: str, endpoint_url: str) -> str:
    parsed = urlsplit(endpoint_url)
    if parsed.scheme or parsed.netloc:
        joined = urljoin(_normalized_base_url(base_url), parsed.path or "/")
        parts = urlsplit(joined)
        return urlunsplit((parts.scheme, parts.netloc, parts.path, parsed.query, parsed.fragment))
    return urljoin(_normalized_base_url(base_url), endpoint_url)


def _normalized_base_url(base_url: str) -> str:
    return base_url if base_url.endswith("/") else f"{base_url}/"


def _task_id(payload: Mapping[str, Any]) -> str | None:
    for candidate in (
        payload.get("task_id"),
        payload.get("id"),
        _mapping(payload.get("data")).get("task_id"),
        _mapping(payload.get("data")).get("id"),
    ):
        text = _string(candidate)
        if text:
            return text
    return None


def _task_url(payload: Mapping[str, Any], key: str, fallback: str) -> str:
    return _string(payload.get(key)) or _string(_mapping(payload.get("data")).get(key)) or fallback


def _task_status(payload: Mapping[str, Any]) -> str | None:
    for candidate in (
        payload.get("status"),
        payload.get("state"),
        _mapping(payload.get("data")).get("status"),
        _mapping(payload.get("data")).get("state"),
    ):
        text = _string(candidate)
        if text:
            return text.casefold()
    if payload.get("completed") is True:
        return "completed"
    if payload.get("failed") is True:
        return "failed"
    return None


def _raise_if_service_error(
    payload: Mapping[str, Any], *, phase: str, allow_running: bool = False
) -> None:
    success = payload.get("success")
    status = _task_status(payload)
    code = payload.get("code")
    is_bad_code = isinstance(code, int) and code not in {0, 200}
    if success is False or status in _TASK_FAILED_STATUSES or is_bad_code:
        detail = _payload_message(payload)
        suffix = f"：{detail}" if detail else ""
        raise TecanSkillError(f"MinerU {phase}失败{suffix}。")
    if not allow_running and status in _TASK_RUNNING_STATUSES:
        return


def _payload_message(payload: Mapping[str, Any]) -> str:
    for key in ("message", "msg", "detail", "error"):
        value = payload.get(key)
        if isinstance(value, Mapping):
            nested = _payload_message(value)
            if nested:
                return nested
        text = _string(value)
        if text:
            return text
    return ""


def _markdown_value(payload: Mapping[str, Any], *, filename: str) -> str | None:
    candidates = (
        payload,
        _mapping(payload.get("data")),
        _mapping(payload.get("result")),
        _mapping(_mapping(payload.get("result")).get("data")),
    )
    for candidate in candidates:
        for key in ("md_content", "markdown", "md"):
            text = _string(candidate.get(key))
            if text:
                return text
    results = _mapping(payload.get("results"))
    if results:
        preferred = _mapping(results.get(filename))
        values = [preferred] if preferred else []
        if len(results) == 1:
            values.append(_mapping(next(iter(results.values()))))
        for candidate in values:
            for key in ("md_content", "markdown", "md"):
                text = _string(candidate.get(key))
                if text:
                    return text
    return None


def _wrap_mineru_markdown(source_filename: str, markdown: str) -> str:
    text = markdown.strip()
    if not text:
        text = "（MinerU 未返回可读 Markdown；物流字段将使用末级回退策略生成。）"
    return "\n".join(
        [
            "# 帝肯进口 MinerU 空运单 Markdown",
            "",
            f"<!-- source_file: {Path(source_filename).name}; service: MinerU -->",
            "",
            text,
            "",
        ]
    )


def extract_logistics_from_markdown(
    markdown: str,
    *,
    fallback_gross_weight: Decimal,
    pieces_override: str | None = None,
    gross_weight_override: str | None = None,
) -> LogisticsResolution:
    """从 MinerU 结果恢复物流字段，并在缺失时仍交付可审计的工作簿。"""

    warnings: list[str] = []
    pieces = _parse_markdown_positive_integer(pieces_override) if pieces_override else None
    pieces_source = "explicit_override" if pieces is not None else ""
    if pieces_override and pieces is None:
        raise TecanSkillError("--pieces 必须是正整数。")
    if pieces is None:
        pieces = _extract_pieces_from_markdown(markdown)
        pieces_source = "mineru_markdown_labeled" if pieces is not None else ""
    if pieces is None:
        pieces = _extract_best_effort_pieces(markdown)
        if pieces is not None:
            pieces_source = "mineru_markdown_heuristic"
            warnings.append("件数未命中标准锚点，已从 MinerU Markdown 的包装数量候选恢复。")
    if pieces is None:
        pieces = 1
        pieces_source = "single_consignment_default"
        warnings.append("件数无法从 MinerU Markdown 确定，已按单票空运单默认 1 件生成，请核对。")

    gross_weight = (
        _parse_markdown_positive_decimal(gross_weight_override)
        if gross_weight_override
        else None
    )
    gross_weight_source = "explicit_override" if gross_weight is not None else ""
    if gross_weight_override and gross_weight is None:
        raise TecanSkillError("--gross-weight 必须是正数（单位：kg）。")
    if gross_weight is None:
        gross_weight = _extract_gross_weight_from_markdown(markdown)
        gross_weight_source = "mineru_markdown_labeled" if gross_weight is not None else ""
    if gross_weight is None:
        gross_weight = _extract_best_effort_gross_weight(
            markdown, minimum=fallback_gross_weight
        )
        if gross_weight is not None:
            gross_weight_source = "mineru_markdown_heuristic"
            warnings.append("毛重未命中标准锚点，已从 MinerU Markdown 的重量/数值候选恢复。")
    if gross_weight is None:
        gross_weight = _quantize(fallback_gross_weight)
        gross_weight_source = "order_info_total_net_weight"
        warnings.append(
            "毛重无法从 MinerU Markdown 恢复，已以订单总净重作为末级回退生成，请核对。"
        )

    return LogisticsResolution(
        pieces=pieces,
        gross_weight=gross_weight,
        pieces_source=pieces_source,
        gross_weight_source=gross_weight_source,
        warnings=tuple(warnings),
    )


def _extract_pieces_from_markdown(markdown: str) -> int | None:
    pair = _extract_air_waybill_line_logistics(markdown)
    if pair is not None:
        return pair[0]
    bill_value = _extract_pieces_from_bill_of_lading(markdown)
    if bill_value is not None:
        return bill_value
    english = _extract_logistics_number(
        markdown, _PIECES_LABEL_RE, parser=_parse_markdown_positive_integer
    )
    return english if english is not None else _extract_pieces_from_german(markdown)


def _extract_gross_weight_from_markdown(markdown: str) -> Decimal | None:
    pair = _extract_air_waybill_line_logistics(markdown)
    if pair is not None:
        return pair[1]
    bill_value = _extract_gross_weight_from_bill_of_lading(markdown)
    if bill_value is not None:
        return bill_value
    english = _extract_logistics_number(
        markdown, _GROSS_WEIGHT_LABEL_RE, parser=_parse_markdown_positive_decimal
    )
    return english if english is not None else _extract_gross_weight_from_german(markdown)


def _extract_logistics_number(
    markdown: str, label: re.Pattern[str], *, parser: Any
) -> Any:
    table_candidates = _html_table_number_candidates(markdown, label)
    if table_candidates:
        return parser(table_candidates[0]) if len(table_candidates) == 1 else None
    candidates: list[str] = []
    lines = _normalized_lines(markdown)
    for index, line in enumerate(lines):
        match = label.search(line)
        if match is None:
            continue
        inline = _number_tokens(line[match.end() :])
        if inline:
            candidates.append(inline[0])
            continue
        candidates.extend(_following_number_candidates(lines, index))
    if len(candidates) != 1:
        return None
    return parser(candidates[0])


def _extract_air_waybill_line_logistics(markdown: str) -> tuple[int, Decimal] | None:
    text = markdown.casefold()
    looks_like_awb = (
        "air waybill" in text
        or ("no. of" in text and "pieces" in text and "gross" in text and "weight" in text)
        or "slac" in text
    )
    if not looks_like_awb:
        return None
    pairs: list[tuple[int, Decimal]] = []
    seen: set[tuple[int, str]] = set()
    for line in _normalized_lines(markdown):
        match = _AWB_DATA_LINE_RE.search(line)
        if match is None:
            continue
        pieces = _parse_markdown_positive_integer(match.group("pieces"))
        gross = _parse_markdown_positive_decimal(match.group("weight"))
        if pieces is None or gross is None:
            continue
        token = (pieces, _decimal_json(gross))
        if token not in seen:
            seen.add(token)
            pairs.append((pieces, gross))
    return pairs[0] if len(pairs) == 1 else None


def _extract_pieces_from_bill_of_lading(markdown: str) -> int | None:
    rows = _bill_of_lading_pallet_rows(markdown)
    counts = [count for count, _ in rows if count is not None]
    return sum(counts) if counts and len(counts) == len(rows) else None


def _extract_gross_weight_from_bill_of_lading(markdown: str) -> Decimal | None:
    rows = _bill_of_lading_pallet_rows(markdown)
    weights = [weight for _, weight in rows if weight is not None]
    return sum(weights, Decimal(0)) if weights and len(weights) == len(rows) else None


def _bill_of_lading_pallet_rows(markdown: str) -> list[tuple[int | None, Decimal | None]]:
    if not _PALLET_LABEL_RE.search(markdown):
        return []
    lines = _bill_of_lading_lines(markdown)
    return [
        (_pallet_count_near_line(lines, index), _pallet_weight_near_line(lines, index))
        for index, line in enumerate(lines)
        if _PALLET_LABEL_RE.search(line)
    ]


def _bill_of_lading_lines(markdown: str) -> tuple[str, ...]:
    table_lines: list[str] = []
    for table in _HTML_TABLE_RE.finditer(markdown):
        for row in _parse_html_table(table.group(0)):
            joined = " | ".join(cell for cell in row if cell.strip())
            if joined:
                table_lines.append(joined)
    return tuple(table_lines) if table_lines else _normalized_lines(markdown)


def _pallet_count_near_line(lines: Sequence[str], index: int) -> int | None:
    count = _pallet_count_from_line(lines[index])
    if count is not None:
        return count
    for offset in (-1, 1, -2, 2):
        nearby = index + offset
        if 0 <= nearby < len(lines):
            count = _single_positive_integer_line(lines[nearby])
            if count is not None:
                return count
    return None


def _pallet_count_from_line(line: str) -> int | None:
    before = list(
        re.finditer(r"(?P<count>\d+)\s+(?:PALLETS?|托盘|托)\b", line, re.IGNORECASE)
    )
    if before:
        return _parse_markdown_positive_integer(before[-1].group("count"))
    after = re.search(
        r"\b(?:PALLETS?|托盘|托)\b\s*:?\s*(?P<count>\d+)\b", line, re.IGNORECASE
    )
    return _parse_markdown_positive_integer(after.group("count")) if after else None


def _single_positive_integer_line(line: str) -> int | None:
    values = re.findall(r"\b\d+\b", line.strip())
    return _parse_markdown_positive_integer(values[0]) if len(values) == 1 else None


def _pallet_weight_near_line(lines: Sequence[str], index: int) -> Decimal | None:
    for offset in (0, -1, -2, -3, -4, -5, -6, 1, 2):
        nearby = index + offset
        if not 0 <= nearby < len(lines):
            continue
        weights = _unique_bill_weights(lines[nearby])
        if len(weights) == 1:
            return weights[0]
        if len(weights) > 1:
            return None
    return None


def _unique_bill_weights(text: str) -> list[Decimal]:
    values: list[Decimal] = []
    seen: set[str] = set()
    for match in _BILL_OF_LADING_WEIGHT_TOKEN_RE.finditer(text):
        value = _parse_bill_weight(match.group(1))
        if value is None:
            continue
        token = _decimal_json(value)
        if token not in seen:
            seen.add(token)
            values.append(value)
    return values


def _parse_bill_weight(value: str) -> Decimal | None:
    text = value.strip()
    if "." in text and "," in text:
        decimal_separator = "," if text.rfind(",") > text.rfind(".") else "."
        grouping = "." if decimal_separator == "," else ","
        text = text.replace(grouping, "").replace(decimal_separator, ".")
    elif "," in text:
        head, tail = text.rsplit(",", 1)
        text = head + tail if len(tail) == 3 and head.isdigit() else text.replace(",", ".")
    elif "." in text:
        head, tail = text.rsplit(".", 1)
        text = head + tail if len(tail) == 3 and head.isdigit() else text
    return _parse_markdown_positive_decimal(text)


def _extract_pieces_from_german(markdown: str) -> int | None:
    regions = _german_regions(markdown)
    values: list[int] = []
    for region in regions:
        for match in _PALLET_TOKEN_RE.finditer(region):
            value = _parse_markdown_positive_integer(match.group("count"))
            if value is not None:
                values.append(value)
        for match in _ANZAHL_COUNT_RE.finditer(region):
            tail = region[match.end() :]
            if _PALLET_TOKEN_RE.match(tail) or _DIMENSION_TOKEN_RE.match(tail):
                continue
            value = _parse_markdown_positive_integer(match.group("count"))
            if value is not None:
                values.append(value)
    unique = list(dict.fromkeys(values))
    return unique[0] if len(unique) == 1 else None


def _extract_gross_weight_from_german(markdown: str) -> Decimal | None:
    values: list[Decimal] = []
    seen: set[str] = set()
    for region in _german_regions(markdown):
        for match in _GEWICHT_LABEL_RE.finditer(region):
            tokens = _number_tokens(region[match.end() :])
            if not tokens:
                continue
            value = _parse_markdown_positive_decimal(tokens[0])
            if value is None:
                continue
            token = _decimal_json(value)
            if token not in seen:
                seen.add(token)
                values.append(value)
    return values[0] if len(values) == 1 else None


def _german_regions(markdown: str) -> list[str]:
    regions: list[str] = []
    for table in _HTML_TABLE_RE.finditer(markdown):
        html = table.group(0)
        if not _has_german_anchor(html):
            continue
        for row in _parse_html_table(html):
            regions.extend(cell for cell in row if _has_german_anchor(cell))
    if regions:
        return regions
    return [markdown] if _has_german_anchor(markdown) else []


def _has_german_anchor(text: str) -> bool:
    return bool(
        _SPEDITIONSAUFTRAG_LABEL_RE.search(text)
        or _ANZAHL_LABEL_RE.search(text)
        or _GEWICHT_LABEL_RE.search(text)
    )


def _html_table_number_candidates(markdown: str, label: re.Pattern[str]) -> list[str]:
    candidates: list[str] = []
    for table in _HTML_TABLE_RE.finditer(markdown):
        rows = _parse_html_table(table.group(0))
        for row_index, row in enumerate(rows):
            for cell_index, cell in enumerate(row):
                if not label.search(cell):
                    continue
                inline = _number_tokens(cell)
                if inline:
                    candidates.extend(inline)
                    continue
                if cell_index + 1 < len(row):
                    following = _number_tokens(row[cell_index + 1])
                    if following:
                        candidates.extend(following)
                        continue
                for data_index in range(row_index + 1, len(rows)):
                    data_row = rows[data_index]
                    if cell_index >= len(data_row):
                        break
                    following = _number_tokens(data_row[cell_index])
                    if following:
                        candidates.extend(following)
                    break
    return candidates


class _HtmlTableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: list[list[str]] = []
        self.current_row: list[str] | None = None
        self.current_cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        del attrs
        if tag.lower() == "tr":
            self.current_row = []
        elif tag.lower() in {"td", "th"} and self.current_row is not None:
            self.current_cell = []

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in {"td", "th"} and self.current_cell is not None and self.current_row is not None:
            self.current_row.append(_clean_cell("".join(self.current_cell)))
            self.current_cell = None
        elif tag == "tr" and self.current_row is not None:
            if any(cell for cell in self.current_row):
                self.rows.append(self.current_row)
            self.current_row = None

    def handle_data(self, data: str) -> None:
        if self.current_cell is not None:
            self.current_cell.append(data)


def _parse_html_table(table_html: str) -> list[list[str]]:
    parser = _HtmlTableParser()
    parser.feed(table_html)
    return [row for row in parser.rows if any(cell.strip() for cell in row)]


def _normalized_lines(text: str) -> tuple[str, ...]:
    return tuple(line.strip() for line in text.splitlines() if line.strip())


def _following_number_candidates(lines: Sequence[str], label_index: int) -> tuple[str, ...]:
    for scanned, index in enumerate(range(label_index + 1, len(lines)), start=1):
        if scanned > 8:
            break
        line = lines[index]
        if _PIECES_LABEL_RE.search(line) or _GROSS_WEIGHT_LABEL_RE.search(line):
            break
        values = _number_tokens(line)
        if values:
            return tuple(values)
    return ()


def _number_tokens(text: str) -> tuple[str, ...]:
    return tuple(match.group(1) for match in _NUMBER_TOKEN_RE.finditer(text))


def _parse_markdown_positive_integer(value: str) -> int | None:
    text = value.strip()
    if not re.fullmatch(r"\+?\d+", text):
        return None
    parsed = int(text)
    return parsed if parsed > 0 else None


def _parse_markdown_positive_decimal(value: str) -> Decimal | None:
    text = re.sub(r"\s*[Kk]+[GgSs]*\s*$", "", value.strip()).replace(",", ".")
    if not re.fullmatch(r"\+?\d+(?:\.\d+)?", text):
        return None
    try:
        parsed = Decimal(text)
    except InvalidOperation:
        return None
    return parsed if parsed.is_finite() and parsed > 0 else None


def _extract_best_effort_pieces(markdown: str) -> int | None:
    candidates: list[int] = []
    for match in _BEST_EFFORT_PIECES_RE.finditer(markdown):
        value = _parse_markdown_positive_integer(match.group("before") or match.group("after") or "")
        if value is not None:
            candidates.append(value)
    return max(candidates) if candidates else None


def _extract_best_effort_gross_weight(markdown: str, *, minimum: Decimal) -> Decimal | None:
    weighted: list[Decimal] = []
    for match in _BEST_EFFORT_WEIGHT_UNIT_RE.finditer(markdown):
        value = _parse_bill_weight(match.group("weight"))
        if value is not None and value >= minimum:
            weighted.append(value)
    if weighted:
        return max(weighted)

    cleaned = _DIMENSION_TOKEN_RE.sub(" ", markdown)
    ceiling = max(minimum * Decimal(100), Decimal(10000))
    candidates: list[Decimal] = []
    for match in _NUMBER_TOKEN_RE.finditer(cleaned):
        raw = match.group(1)
        if len(re.sub(r"\D", "", raw)) > 6:
            continue
        value = _parse_bill_weight(raw)
        if value is None or value < minimum or value > ceiling:
            continue
        if value == value.to_integral_value() and Decimal(1900) <= value <= Decimal(2100):
            continue
        candidates.append(value)
    return max(candidates) if candidates else None


def _logistics_confidence(source: str) -> str:
    if source in {"explicit_override", "mineru_markdown_labeled"}:
        return "high"
    if source == "mineru_markdown_heuristic":
        return "medium"
    return "low"


def _logistics_manual_check_fields(resolution: LogisticsResolution) -> list[dict[str, str]]:
    fields: list[dict[str, str]] = []
    for label, source in (
        ("件数", resolution.pieces_source),
        ("毛重", resolution.gross_weight_source),
    ):
        if _logistics_confidence(source) == "high":
            continue
        fields.append({"label": label, "risk": "high"})
    return fields


# ---------------------------------------------------------------------------
# 输出工作簿生成：保留内置当前模板
# ---------------------------------------------------------------------------


def generate_workbook(
    *,
    template_path: Path,
    output_path: Path,
    weight_rows: Sequence[WeightRow],
    pieces: int,
    gross_weight: Decimal,
    currency: str,
) -> None:
    if not weight_rows:
        raise TecanSkillError("至少需要一条帝肯明细才能生成发票箱单。")
    try:
        workbook = load_workbook(template_path, data_only=False)
    except Exception as exc:
        raise TecanSkillError(f"无法读取发票箱单模板：{template_path.name}。") from exc
    try:
        customs = workbook[CUSTOMS_INVOICE_SHEET]
        packing = workbook[PACKING_LIST_SHEET]
    except KeyError as exc:
        raise TecanSkillError("发票箱单模板缺少 Customs invoice 或 Packing List 工作表。") from exc

    extra_rows = max(0, len(weight_rows) - MAX_TEMPLATE_DETAIL_ROWS)
    if extra_rows:
        _insert_extra_detail_rows(customs, extra_rows)
        _insert_extra_detail_rows(packing, extra_rows)
    _write_customs_invoice(
        customs,
        weight_rows,
        total_row=CUSTOMS_TOTAL_ROW + extra_rows,
        currency=currency,
    )
    _write_packing_list(
        packing,
        weight_rows,
        total_pcs_row=PACKING_TOTAL_PCS_ROW + extra_rows,
        pieces=pieces,
        gross_weight=gross_weight,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        workbook.save(output_path)
    except OSError as exc:
        raise TecanSkillError(f"无法写入发票箱单：{output_path}。") from exc
    finally:
        workbook.close()


def _insert_extra_detail_rows(sheet: Any, amount: int) -> None:
    source_row = DETAIL_INSERT_ROW - 1
    sheet.insert_rows(DETAIL_INSERT_ROW, amount=amount)
    for target_row in range(DETAIL_INSERT_ROW, DETAIL_INSERT_ROW + amount):
        source_dimension = sheet.row_dimensions[source_row]
        target_dimension = sheet.row_dimensions[target_row]
        target_dimension.height = source_dimension.height
        for column in range(1, sheet.max_column + 1):
            source = sheet.cell(source_row, column)
            target = sheet.cell(target_row, column)
            target.font = copy(source.font)
            target.fill = copy(source.fill)
            target.border = copy(source.border)
            target.alignment = copy(source.alignment)
            target.protection = copy(source.protection)
            target.number_format = source.number_format


def _write_customs_invoice(
    sheet: Any, rows: Sequence[WeightRow], *, total_row: int, currency: str
) -> None:
    amount_total = Decimal(0)
    sheet.cell(24, 8).value = f"( {currency})"
    sheet.cell(24, 9).value = f"({currency})"
    for item, row in enumerate(rows, start=1):
        target = DETAIL_START_ROW + item - 1
        order, info = row.order_row, row.info_record
        sheet.cell(target, 2).value = item
        sheet.cell(target, 3).value = order.pn
        sheet.cell(target, 4).value = info.description
        sheet.cell(target, 6).value = order.order_qty
        sheet.cell(target, 7).value = info.origin_country
        sheet.cell(target, 8).value = order.net_price
        sheet.cell(target, 9).value = order.amount
        amount_total += order.amount
    sheet.cell(total_row, 5).value = "Total Amount:"
    sheet.cell(total_row, 8).value = currency
    sheet.cell(total_row, 9).value = amount_total


def _write_packing_list(
    sheet: Any,
    rows: Sequence[WeightRow],
    *,
    total_pcs_row: int,
    pieces: int,
    gross_weight: Decimal,
) -> None:
    total_net_weight = Decimal(0)
    for item, row in enumerate(rows, start=1):
        target = DETAIL_START_ROW + item - 1
        order, info = row.order_row, row.info_record
        sheet.cell(target, 2).value = item
        sheet.cell(target, 3).value = order.pn
        sheet.cell(target, 4).value = info.description
        sheet.cell(target, 6).value = order.order_qty
        sheet.cell(target, 7).value = row.net_weight
        sheet.cell(target, 8).value = row.gross_weight
        total_net_weight += row.net_weight
    sheet.cell(total_pcs_row, 4).value = "TOTAL PCS:"
    sheet.cell(total_pcs_row, 7).value = pieces
    sheet.cell(total_pcs_row + 1, 4).value = "TOTAL NET WEIGHT: "
    sheet.cell(total_pcs_row + 1, 7).value = total_net_weight
    sheet.cell(total_pcs_row + 2, 4).value = "TOTAL GROSS WEIGHT: "
    sheet.cell(total_pcs_row + 2, 7).value = gross_weight


# ---------------------------------------------------------------------------
# 通用数值、格式与文件系统辅助函数
# ---------------------------------------------------------------------------


def _header_indexes(cells: Sequence[Any]) -> dict[str, int]:
    indexes: dict[str, int] = {}
    for index, cell in enumerate(cells):
        header = normalize_header(_cell_value(cell))
        if header and header not in indexes:
            indexes[header] = index
    return indexes


def normalize_header(value: Any) -> str:
    return " ".join(str(value or "").strip().split())


def normalize_pn(value: Any) -> str:
    if _is_empty(value):
        return ""
    if isinstance(value, bool):
        return str(value).strip()
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if math.isfinite(value) and value.is_integer():
            return str(int(value))
        return str(value).strip()
    if isinstance(value, Decimal):
        return format(value.quantize(Decimal(1)), "f") if value == value.to_integral_value() else format(value, "f").strip()
    text = str(value).strip()
    match = re.fullmatch(r"([+-]?\d+)\.0+", text)
    return match.group(1) if match else text


def _is_empty_order_row(cells: Sequence[Any], header_indexes: Mapping[str, int]) -> bool:
    return all(_is_empty(_cell_value(_cell(cells, header_indexes[field]))) for field in ORDER_FIELD_NAMES)


def _cell(cells: Sequence[Any], index: int) -> Any | None:
    return cells[index] if index < len(cells) else None


def _cell_value(cell: Any | None) -> Any:
    return None if cell is None else getattr(cell, "value", cell)


def _cell_number_format(cell: Any | None) -> str | None:
    value = getattr(cell, "number_format", None)
    return value.strip() if isinstance(value, str) and value.strip() else None


def _is_empty(value: Any) -> bool:
    return value is None or (isinstance(value, str) and value.strip() in {"", "/"})


def _parse_positive_integer(value: Any) -> int | None:
    if _is_empty(value) or isinstance(value, bool):
        return None
    if isinstance(value, int):
        parsed = value
    elif isinstance(value, float):
        if not math.isfinite(value) or not value.is_integer():
            return None
        parsed = int(value)
    elif isinstance(value, Decimal):
        if not value.is_finite() or value != value.to_integral_value():
            return None
        parsed = int(value)
    else:
        text = str(value).strip()
        if not re.fullmatch(r"\+?\d+", text):
            return None
        parsed = int(text)
    return parsed if parsed > 0 else None


def _parse_decimal(value: Any) -> Decimal | None:
    if _is_empty(value) or isinstance(value, bool):
        return None
    try:
        if isinstance(value, Decimal):
            parsed = value
        elif isinstance(value, int):
            parsed = Decimal(value)
        elif isinstance(value, float):
            if not math.isfinite(value):
                return None
            parsed = Decimal(str(value))
        else:
            parsed = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None
    return parsed if parsed.is_finite() else None


def _parse_money_cell(cell: Any | None) -> tuple[Decimal | None, tuple[str, ...]]:
    value = _cell_value(cell)
    parsed = _parse_decimal(value)
    if parsed is None and isinstance(value, str):
        candidate = _money_text_candidate(value)
        if candidate is not None:
            try:
                parsed = Decimal(candidate)
            except InvalidOperation:
                parsed = None
    number_format = _cell_number_format(cell) or ""
    return parsed, _merge_currencies(
        _currencies_from_text(value) if isinstance(value, str) else (),
        _currencies_from_text(number_format),
        ("USD",) if _NUMBER_FORMAT_DOLLAR_RE.search(number_format) else (),
    )


def _money_text_candidate(value: str) -> str | None:
    text = "".join(value.strip().split()).replace("，", ",").replace("．", ".")
    if not text:
        return None
    sign = ""
    if text[:1] in "+-":
        sign, text = text[0], text[1:]
    text = _CURRENCY_PREFIX_RE.sub("", text)
    if text[:1] in "+-":
        if sign:
            return None
        sign, text = text[0], text[1:]
    text = _CURRENCY_SUFFIX_RE.sub("", text)
    candidate = sign + text
    return candidate.replace(",", "") if _MONEY_TEXT_RE.fullmatch(candidate) else None


def _currencies_from_text(value: str) -> tuple[str, ...]:
    mapping = {
        "¥": "RMB",
        "￥": "RMB",
        "RMB": "RMB",
        "CNY": "RMB",
        "$": "USD",
        "US$": "USD",
        "USD": "USD",
        "€": "EUR",
        "EUR": "EUR",
        "£": "GBP",
        "GBP": "GBP",
        "JPY": "JPY",
        "SGD": "SGD",
        "HKD": "HKD",
        "CHF": "CHF",
        "AUD": "AUD",
        "CAD": "CAD",
    }
    return _merge_currencies(
        tuple(mapping[token.upper()] for token in _CURRENCY_TEXT_RE.findall(value.upper()) if token.upper() in mapping)
    )


def _merge_currencies(*groups: Iterable[str]) -> tuple[str, ...]:
    values: list[str] = []
    seen: set[str] = set()
    for group in groups:
        for value in group:
            if value not in seen:
                seen.add(value)
                values.append(value)
    return tuple(values)


def _required_text(value: Any) -> str | None:
    if _is_empty(value):
        return None
    text = str(value).strip()
    return text or None


def _parse_info_weight(
    cells: Sequence[Any], header_indexes: Mapping[str, int], weight_headers: Iterable[str]
) -> tuple[str, Decimal] | None:
    for header in weight_headers:
        parsed = _parse_decimal(_cell_value(_cell(cells, header_indexes[header])))
        if parsed is not None:
            return header, parsed
    return None


def _quantize(value: Decimal) -> Decimal:
    return value.quantize(WEIGHT_QUANT, rounding=ROUND_HALF_UP)


def _public_cell_text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _existing_path(value: str | Path, label: str) -> Path:
    path = Path(value).expanduser().resolve()
    if not path.is_file():
        raise TecanSkillError(f"{label}不存在或不是文件：{path}")
    return path


def _existing_xlsx_path(value: str | Path, label: str) -> Path:
    path = _existing_path(value, label)
    if path.suffix.lower() != ".xlsx":
        raise TecanSkillError(f"{label}只支持 .xlsx：{path.name}")
    return path


def _optional_existing_xlsx_path(value: str | None, label: str) -> Path | None:
    return _existing_xlsx_path(value, label) if value else None


def _output_paths(args: argparse.Namespace) -> tuple[Path, Path, Path]:
    requested = Path(args.output).expanduser()
    timestamp = datetime.now().astimezone().strftime("%Y%m%d%H%M%S")
    output_path = (
        requested
        if requested.suffix.lower() == ".xlsx"
        else requested / f"{OUTPUT_FILENAME_PREFIX}-{timestamp}.xlsx"
    ).resolve()
    markdown_path = (
        Path(args.markdown_output).expanduser().resolve()
        if args.markdown_output
        else output_path.parent / f"帝肯进口-MinerU空运单Markdown-{timestamp}.md"
    )
    canonical_path = (
        Path(args.canonical_output).expanduser().resolve()
        if args.canonical_output
        else output_path.parent / f"帝肯进口-空运单物流Canonical-{timestamp}.json"
    )
    return output_path, markdown_path, canonical_path


def _write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _write_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _mapping(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _string(value: Any) -> str | None:
    text = str(value).strip() if value is not None else ""
    return text or None


def _clean_cell(value: str) -> str:
    return " ".join(value.split())


def _decimal_json(value: Decimal) -> int | str:
    normalized = value.normalize()
    return int(normalized) if normalized == normalized.to_integral_value() else format(normalized, "f")


if __name__ == "__main__":
    raise SystemExit(main())
