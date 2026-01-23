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
