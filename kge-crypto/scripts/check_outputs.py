#!/usr/bin/env python3
"""Check saved kge-crypto outputs against the repository's acceptance strings."""

import argparse
import json
import sys
from pathlib import Path


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--outputs", type=Path, default=ROOT / "examples" / "regression")
    parser.add_argument("--ids", type=int, nargs="*")
    parser.add_argument("--require-all", action="store_true")
    args = parser.parse_args()

    cases = {case["id"]: case for case in json.loads((ROOT / "test-prompts.json").read_text(encoding="utf-8"))}
    if sorted(cases) != list(range(1, 12)):
        print("FAIL: test-prompts.json 必须正好包含 id 1-11", file=sys.stderr)
        return 1

    discovered = sorted(int(path.stem) for path in args.outputs.glob("[0-9][0-9].md"))
    selected = list(range(1, 12)) if args.require_all else (args.ids or discovered)
    if not selected:
        print("FAIL: 没有找到待验收输出", file=sys.stderr)
        return 1

    failures = []
    for case_id in selected:
        case = cases.get(case_id)
        output = args.outputs / f"{case_id:02d}.md"
        if case is None:
            failures.append(f"{case_id}: 未定义测试")
            continue
        if not output.exists():
            failures.append(f"{case_id}: 缺少 {output.name}")
            continue

        text = output.read_text(encoding="utf-8").casefold()
        checks = case.get("checks", {})
        for required in checks.get("must_contain", []):
            if required.casefold() not in text:
                failures.append(f"{case_id}: 缺少 {required!r}")
        for forbidden in checks.get("must_not_contain", []):
            if forbidden.casefold() in text:
                failures.append(f"{case_id}: 命中禁句 {forbidden!r}")

    if failures:
        print("FAIL")
        print("\n".join(f"- {failure}" for failure in failures))
        return 1

    print(f"PASS: {len(selected)} 个输出通过验收（ids={','.join(map(str, selected))}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
