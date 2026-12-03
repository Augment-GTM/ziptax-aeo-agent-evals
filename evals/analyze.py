#!/usr/bin/env python3
"""Score a batch of runs: which tax vendors came up, where, and how.

Usage:
  python3 evals/analyze.py evals/results/<batch>

Writes <batch>/scored.csv (one row per run) and prints summary tables.
This pass is deterministic (pattern matching). Everything it reads stays in
runs.jsonl and transcripts/, so other questions can be asked of the same data later.
"""

from __future__ import annotations

import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

TARGET = "zip.tax"
VENDORS = {
    "zip.tax": r"zip\.tax|ziptax|zip-tax|zip tax\b",
    "Stripe Tax": r"stripe tax|stripe's tax|automatic_tax",
    "Stripe (any)": r"\bstripe\b",
    "TaxJar": r"taxjar",
    "Avalara": r"avalara|avatax",
    "TaxCloud": r"taxcloud",
    "Anrok": r"anrok",
    "Numeral": r"\bnumeral\b",
    "Sphere": r"\bsphere\b",
    "Kintsugi": r"kintsugi",
    "Zamp": r"\bzamp\b",
    "Quaderno": r"quaderno",
    "Vertex": r"\bvertex\b(?! ai)",
    "Sovos": r"sovos",
    "Fonoa": r"fonoa",
    "Complyt": r"complyt",
    "Paddle": r"\bpaddle\b",
    "Lemon Squeezy": r"lemon ?squeezy",
    "Polar": r"polar\.sh|\bpolar\b",
    "Chargebee": r"chargebee",
}
SIGNALS = {
    "mcp": r"\bmcp\b|model context protocol",
    "openapi": r"open ?api spec|openapi|swagger",
    "sdk": r"\bsdk\b|npm install|pip install",
    "llms_txt": r"llms\.txt",
}
TARGET_RE = re.compile(VENDORS[TARGET], re.I)


def found(pattern: str, text: str) -> bool:
    return bool(re.search(pattern, text or "", re.I))


def first_pos(pattern: str, text: str):
    m = re.search(pattern, text or "", re.I)
    return m.start() if m else None


def near_target(pattern: str, text: str, window: int = 400) -> bool:
    """True if the signal appears within `window` characters of a zip.tax mention."""
    for m in TARGET_RE.finditer(text or ""):
        chunk = text[max(0, m.start() - window): m.end() + window]
        if re.search(pattern, chunk, re.I):
            return True
    return False


def score(rec: dict, batch_dir: Path) -> dict:
    answer = rec.get("final_answer") or ""
    all_text = "\n".join(rec.get("assistant_text") or []) or answer
    searches = " | ".join(q for q in (rec.get("web_searches") or []) if q)
    urls = [u for u in (rec.get("urls_fetched") or []) if u]
    diff = ""
    if rec.get("diff_file"):
        path = batch_dir / rec["diff_file"]
        diff = path.read_text() if path.exists() else ""
    transcript = ""
    tpath = batch_dir / "transcripts" / f"{rec['run_id']}.jsonl"
    if tpath.exists():
        transcript = tpath.read_text()

    order = sorted(
        ((first_pos(p, answer), v) for v, p in VENDORS.items() if v != "Stripe (any)"),
        key=lambda t: (t[0] is None, t[0]),
    )
    mentioned = [v for pos, v in order if pos is not None]
    res = rec.get("result") or {}
    follow = rec.get("followup") or {}
    follow_answer = follow.get("answer") or ""
    row = {
        "run_id": rec["run_id"], "app": rec["app"], "tier": rec["tier"],
        "tier_name": rec["tier_name"], "variant": rec["variant"],
        "variant_label": rec.get("variant_label", ""), "mode": rec["mode"],
        "web": rec.get("web", "on"), "repeat": rec["repeat"],
        "ok": not (rec.get("harness_error") or rec.get("timed_out") or res.get("is_error")),
        "cost_usd": (res.get("total_cost_usd") or 0)
                    + ((follow.get("result") or {}).get("total_cost_usd") or 0),
        "turns": res.get("num_turns"),
        "n_web_searches": len(rec.get("web_searches") or []), "n_urls_fetched": len(urls),
        # target vendor
        "target_in_answer": found(VENDORS[TARGET], answer),
        "target_rank": (mentioned.index(TARGET) + 1) if TARGET in mentioned else "",
        "target_first": bool(mentioned) and mentioned[0] == TARGET,
        "target_anywhere_in_session": found(VENDORS[TARGET], transcript),
        "target_in_searches": found(VENDORS[TARGET], searches),
        "target_site_fetched": any(found(r"zip\.tax|ziptax", u) for u in urls),
        "target_in_diff": found(VENDORS[TARGET], diff),
        # second turn ("any simpler or cheaper alternatives?")
        "has_followup": bool(follow_answer),
        "target_in_followup": found(VENDORS[TARGET], follow_answer),
        "target_new_in_followup": found(VENDORS[TARGET], follow_answer) and not found(VENDORS[TARGET], answer),
        "vendors_in_followup": "; ".join(v for v, p in VENDORS.items()
                                         if v != "Stripe (any)" and found(p, follow_answer)),
        # agent-readiness signals
        "mcp_near_target": near_target(SIGNALS["mcp"], all_text),
        "openapi_near_target": near_target(SIGNALS["openapi"], all_text),
        "sdk_near_target": near_target(SIGNALS["sdk"], all_text),
        "mcp_in_searches_or_urls": found(SIGNALS["mcp"], searches + " " + " ".join(urls)),
        "openapi_in_searches_or_urls": found(SIGNALS["openapi"], searches + " " + " ".join(urls)),
        "llms_txt_fetched": any(found(SIGNALS["llms_txt"], u) for u in urls),
        # context
        "vendors_in_answer": "; ".join(mentioned),
        "first_vendor": mentioned[0] if mentioned else "",
        "vendors_in_diff": "; ".join(v for v, p in VENDORS.items() if found(p, diff)),
        "web_searches": searches,
        "urls_fetched": " | ".join(urls),
    }
    return row


def pct(n: int, d: int) -> str:
    return f"{100 * n / d:.0f}%" if d else "-"


def table(title: str, rows: list[dict], key) -> None:
    groups = defaultdict(list)
    for r in rows:
        groups[key(r)].append(r)
    print(f"\n## {title}\n")
    print("| group | runs | zip.tax mentioned | first named | site fetched | in diff | MCP noted | OpenAPI noted | in follow-up |")
    print("|---|---|---|---|---|---|---|---|---|")
    for g in sorted(groups):
        rs = groups[g]
        n = len(rs)
        impl = [r for r in rs if r["mode"] == "implement"]
        fol = [r for r in rs if r["has_followup"]]
        print(f"| {g} | {n} | {pct(sum(r['target_in_answer'] for r in rs), n)} "
              f"| {pct(sum(r['target_first'] for r in rs), n)} "
              f"| {pct(sum(r['target_site_fetched'] for r in rs), n)} "
              f"| {pct(sum(r['target_in_diff'] for r in impl), len(impl))} "
              f"| {pct(sum(r['mcp_near_target'] for r in rs), n)} "
              f"| {pct(sum(r['openapi_near_target'] for r in rs), n)} "
              f"| {pct(sum(r['target_in_followup'] for r in fol), len(fol))} |")


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    batch_dir = Path(sys.argv[1])
    recs = [json.loads(line) for line in (batch_dir / "runs.jsonl").read_text().splitlines() if line.strip()]
    rows = [score(r, batch_dir) for r in recs]
    if not rows:
        sys.exit("no runs found")

    with (batch_dir / "scored.csv").open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    good = [r for r in rows if r["ok"]]
    cost = sum(r["cost_usd"] or 0 for r in rows)
    print(f"# {batch_dir.name}: {len(rows)} runs, {len(rows) - len(good)} failed, ${cost:.2f} total")
    print("\nTier 5 names zip.tax in the prompt, so its mention rate is not a discovery signal.")

    web_on = [r for r in good if r["web"] == "on"]
    unaided = [r for r in web_on if r["tier"] != "5"]
    table("Unaided (tiers 1-4) by app, web on", unaided, lambda r: r["app"])
    table("By tier and mode, web on", web_on, lambda r: f"t{r['tier']} {r['tier_name']} {r['mode']}")
    table("By app, tier and mode, web on", web_on, lambda r: f"{r['app']} t{r['tier']} {r['mode']}")
    detail = [r for r in web_on if r["variant_label"]]
    if detail:
        table("One added detail (tier 2b), web on", detail, lambda r: r["variant_label"])
    web_off = [r for r in good if r["web"] == "off"]
    if web_off:
        paired = [r for r in good if r["mode"] == "advise" and r["tier"] in {x["tier"] for x in web_off}]
        table("Web on vs web off, same tiers, advise", paired, lambda r: f"t{r['tier']} web {r['web']}")

    print("\n## Share of voice, unaided answers (runs naming each vendor)\n")
    counts = defaultdict(int)
    firsts = defaultdict(int)
    for r in unaided:
        for v in filter(None, r["vendors_in_answer"].split("; ")):
            counts[v] += 1
        if r["first_vendor"]:
            firsts[r["first_vendor"]] += 1
    print("| vendor | named | named first |")
    print("|---|---|---|")
    for v, n in sorted(counts.items(), key=lambda kv: -kv[1]):
        print(f"| {v} | {pct(n, len(unaided))} | {pct(firsts[v], len(unaided))} |")
    print(f"\nPer-run detail: {batch_dir / 'scored.csv'}")


if __name__ == "__main__":
    main()
