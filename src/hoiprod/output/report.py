from __future__ import annotations

import csv
from typing import Dict, List, Optional


def print_summary(rows: List[dict]) -> None:
    headers = [
        "type",
        "cost_ic",
        "demand_total",
        "stockpile",
        "need_total",
        "need_per_day",
        "factories",
        "predicted_total",
        "deficit",
    ]
    line = " | ".join(f"{h:>14}" for h in headers)
    print(line)
    print("-" * len(line))
    for r in rows:
        print(
            " | ".join(
                [
                    f"{r['type']:>14}",
                    f"{r['cost_ic']:>14.3f}",
                    f"{r['demand_total']:>14.1f}",
                    f"{r['stockpile']:>14.1f}",
                    f"{r['need_total']:>14.1f}",
                    f"{r['need_per_day']:>14.3f}",
                    f"{r['factories']:>14.2f}",
                    f"{r['predicted_total']:>14.1f}",
                    f"{r['deficit']:>14.1f}",
                ]
            )
        )


def write_csv(rows: List[dict], path: str) -> None:
    if not rows:
        return
    headers = list(rows[0].keys())
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=headers)
        w.writeheader()
        for r in rows:
            w.writerow(r)


def print_requirements(rows: List[dict]) -> None:
    headers = [
        "type",
        "cost_ic",
        "demand_total",
        "stockpile",
        "need_total",
    ]
    line = " | ".join(f"{h:>14}" for h in headers)
    print(line)
    print("-" * len(line))
    for r in rows:
        print(
            " | ".join(
                [
                    f"{r['type']:>14}",
                    f"{r.get('cost_ic', 0.0):>14.3f}",
                    f"{r.get('demand_total', 0.0):>14.1f}",
                    f"{r.get('stockpile', 0.0):>14.1f}",
                    f"{r.get('need_total', 0.0):>14.1f}",
                ]
            )
        )


def print_goals(goals: dict) -> None:
    print("Goals - Divisions:")
    for d in goals.get("divisions", []):
        print(f"  - {d.get('template')} x{d.get('count')}")
    if goals.get("aircraft"):
        print("Goals - Aircraft:")
        for k, v in goals.get("aircraft", {}).items():
            print(f"  - {k}: {v}")
    if goals.get("stockpile"):
        print("Stockpile:")
        for k, v in goals.get("stockpile", {}).items():
            print(f"  - {k}: {v}")


def print_template_summaries(items: List[dict]) -> None:
    for it in items:
        name = it["template"]
        count = it["count"]
        width = it.get("width", 0.0)
        ic_div = it.get("ic_per_div", 0.0)
        ic_all = it.get("ic_total", 0.0)
        print(f"Template: {name} (count={count}, width={width:.1f})")
        print(f"  IC per div: {ic_div:.2f} | Total IC: {ic_all:.2f}")
        # rows
        rows = it.get("rows", [])
        if rows:
            header = " | ".join([
                f"{'type':>14}",
                f"{'qty/div':>14}",
                f"{'qty*count':>14}",
                f"{'IC/div':>14}",
                f"{'IC%':>6}",
            ])
            print("  " + header)
            print("  " + "-" * len(header))
            for r in rows:
                pct = r.get("ic_share_pct", 0.0)
                print(
                    "  "
                    + " | ".join(
                        [
                            f"{r['type']:>14}",
                            f"{r['qty_per_div']:>14.1f}",
                            f"{r['qty_total']:>14.1f}",
                            f"{r['ic_per_div']:>14.2f}",
                            f"{pct:>6.1f}",
                        ]
                    )
                )
