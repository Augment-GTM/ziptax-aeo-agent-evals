#!/usr/bin/env python3
"""Compare the headline numbers of two scored batches.

Usage:
  python3 evals/compare.py <earlier> <later>

Each argument is a folder holding scored.csv (written by analyze.py): a batch under
evals/results/ or a saved baseline under baselines/. Prints one table per metric,
by prompt tier, for unaided runs with web search on (tier 5 names zip.tax in the
prompt, so it is left out). Run counts are shown because a rate from a handful of
runs moves a lot by chance.
"""

from __future__ import annotations

import csv
import sys
from collections import defaultdict
from pathlib import Path

METRICS = [
    ("target_in_answer", "zip.tax mentioned in the answer", None),
    ("target_first", "zip.tax named first", None),
    ("target_site_fetched", "zip.tax site opened", None),
    ("target_in_diff", "zip.tax in the code change (implement runs)", lambda r: r["mode"] == "implement"),
    ("target_in_followup", "zip.tax in the follow-up answer", lambda r: r["has_followup"] == "True"),
]


def load(folder: Path) -> list[dict]:
    path = folder / "scored.csv"
    if not path.exists():
        sys.exit(f"{path} not found. Run analyze.py on that batch first.")
    with path.open(newline="") as fh:
        return [r for r in csv.DictReader(fh)
                if r["ok"] == "True" and r["web"] == "on" and r["tier"] != "5"]


def rate(rows: list[dict], field: str) -> str:
    if not rows:
        return "-"
    hits = sum(r[field] == "True" for r in rows)
    return f"{100 * hits / len(rows):.0f}% ({hits}/{len(rows)})"


def change(a: list[dict], b: list[dict], field: str) -> str:
    if not a or not b:
        return "-"
    pa = sum(r[field] == "True" for r in a) / len(a)
    pb = sum(r[field] == "True" for r in b) / len(b)
    return f"{100 * (pb - pa):+.0f} pts"


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    old_dir, new_dir = Path(sys.argv[1]), Path(sys.argv[2])
    old, new = load(old_dir), load(new_dir)
    print(f"# {old_dir.name} -> {new_dir.name}")
    print("\nUnaided runs (tiers 1-4), web search on. Each cell is rate (runs with it / runs).")
    for field, title, keep in METRICS:
        a = [r for r in old if not keep or keep(r)]
        b = [r for r in new if not keep or keep(r)]
        groups = defaultdict(lambda: ([], []))
        for r in a:
            groups[f"t{r['tier']} {r['tier_name']}"][0].append(r)
        for r in b:
            groups[f"t{r['tier']} {r['tier_name']}"][1].append(r)
        print(f"\n## {title}\n")
        print(f"| tier | {old_dir.name} | {new_dir.name} | change |")
        print("|---|---|---|---|")
        for g in sorted(groups):
            ga, gb = groups[g]
            print(f"| {g} | {rate(ga, field)} | {rate(gb, field)} | {change(ga, gb, field)} |")
        print(f"| all | {rate(a, field)} | {rate(b, field)} | {change(a, b, field)} |")


if __name__ == "__main__":
    main()
