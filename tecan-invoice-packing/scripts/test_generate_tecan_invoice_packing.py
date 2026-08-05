#!/usr/bin/env python3
"""物流恢复回归检查：python scripts/test_generate_tecan_invoice_packing.py"""

from __future__ import annotations

import importlib.util
import sys
import unittest
from argparse import Namespace
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch


def _load_generator():
    script = Path(__file__).with_name("generate_tecan_invoice_packing.py")
    spec = importlib.util.spec_from_file_location("tecan_generator", script)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


generator = _load_generator()


class LogisticsRecoveryTests(unittest.TestCase):
    def test_recovers_gross_weight_or_emits_a_delivery_safe_fallback(self) -> None:
        german = "<table><tr><td>Anzahl1 EW-Pal.:120x100x128 cm</td><td>Gewicht kg295 kg</td></tr></table>"
        recovered = generator.extract_logistics_from_markdown(
            german, fallback_gross_weight=Decimal(76)
        )
        self.assertEqual((recovered.pieces, recovered.gross_weight), (1, Decimal(295)))
        self.assertEqual(recovered.gross_weight_source, "mineru_markdown_labeled")

        damaged = "Shipper 20260729165329898 120x100x128 cm 295"
        heuristic = generator.extract_logistics_from_markdown(
            damaged, fallback_gross_weight=Decimal(76)
        )
        self.assertEqual((heuristic.pieces, heuristic.gross_weight), (1, Decimal(295)))
        self.assertEqual(heuristic.gross_weight_source, "mineru_markdown_heuristic")

        fallback = generator.extract_logistics_from_markdown(
            "无可读物流数字", fallback_gross_weight=Decimal(76)
        )
        self.assertEqual((fallback.pieces, fallback.gross_weight), (1, Decimal(76)))
        self.assertTrue(fallback.warnings)

    def test_damaged_markdown_still_reaches_excel_generation(self) -> None:
        order = generator.OrderRow(2, "30113459", "30113459", 30, Decimal(1), Decimal(30))
        info = generator.InfoRecord(
            "30113459", "PUMP", "Malaysia", Decimal(2), Path("info.xlsx"), 2, "Sheet1", "净重"
        )
        matched = generator.WeightRow(order, info, Decimal(0), Decimal(0))
        captured = {}
        args = Namespace(
            info=["info.xlsx"],
            order="order.xlsx",
            template="template.xlsx",
            prefer_info=None,
            pieces=None,
            gross_weight=None,
        )
        with (
            patch.object(generator, "_existing_xlsx_path", side_effect=lambda value, _label: Path(value)),
            patch.object(generator, "_output_paths", return_value=(Path("output.xlsx"), Path("air.md"), Path("canonical.json"))),
            patch.object(generator, "parse_order_excel", return_value=((order,), "RMB")),
            patch.object(generator, "parse_info_excel", return_value=object()),
            patch.object(generator, "build_info_lookup", return_value={order.pn: info}),
            patch.object(generator, "match_order_info", return_value=(matched,)),
            patch.object(generator, "_resolve_air_waybill_markdown", return_value=("受损文本 295", "air.pdf")),
            patch.object(generator, "_write_text"),
            patch.object(generator, "_write_json"),
            patch.object(generator, "generate_workbook", side_effect=lambda **kwargs: captured.update(kwargs)),
        ):
            result = generator.run(args)

        self.assertEqual(result["summary"]["total_gross_weight"], 295)
        self.assertEqual(captured["gross_weight"], Decimal(295))
        self.assertTrue(result["logistics_warnings"])


if __name__ == "__main__":
    unittest.main()
