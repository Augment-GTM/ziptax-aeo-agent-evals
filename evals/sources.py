#!/usr/bin/env python3
"""Which web pages sat behind each answer.

Usage:
  python3 evals/sources.py evals/results/<batch>

Reads the saved transcripts and reports, for unaided runs (tier 5 excluded):
  - how zip.tax first entered each session (the model's own knowledge, a search
    result, a fetched page, or never)
  - which domains showed up in search results and which were opened, split by
    whether the final answer named zip.tax
  - which fetched pages mentioned zip.tax, and which search queries returned
    zip.tax's own pages

Writes <batch>/sources_urls.csv (one row per URL seen) and
<batch>/sources_entry.csv (one row per run).
"""

from __future__ import annotations

import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlparse

from analyze import TARGET_RE, score

OWN_DOMAINS = ("zip.tax", "zip-tax.com", "ziptax.com")


def domain(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def is_own(dom: str) -> bool:
    return any(dom == d or dom.endswith("." + d) for d in OWN_DOMAINS)


def walk(transcript: Path) -> dict:
    """Return the URLs seen in one transcript and how zip.tax first came up."""
    urls, entry = [], None
    pending = {}  # tool_use id -> (tool name, input)

    def note(kind: str, detail: str = "") -> None:
        nonlocal entry
        if entry is None:
            entry = (kind, detail)

    for line in transcript.read_text().splitlines():
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        item = ev.get("item") or {}
        if ev.get("type") == "item.completed" and item.get("type") == "agent_message":
            if TARGET_RE.search(item.get("text", "")):  # Codex
                note("model_text")
        elif ev.get("type") == "item.completed" and item.get("type") == "web_search":
            action = item.get("action") or {}
            results = [r for r in item.get("results") or [] if isinstance(r, dict)]
            if action.get("type") == "search":
                query = action.get("query") or item.get("query") or ""
                if TARGET_RE.search(query):
                    note("model_query", "web_search")
                for r in results:
                    if not r.get("url"):
                        continue
                    hit = bool(TARGET_RE.search(" ".join(str(r.get(k) or "") for k in ("url", "title", "snippet"))))
                    urls.append({"kind": "search_result", "url": r["url"], "domain": domain(r["url"]),
                                 "query": query, "title": r.get("title") or "", "mentions_target": hit})
                    if hit:
                        note("search_result", r["url"])
            elif action.get("type") == "open_page" and action.get("url"):
                url = action["url"]
                if TARGET_RE.search(url):
                    note("model_query", "open_page")
                hit = bool(TARGET_RE.search(" ".join(str(r.get("snippet") or "") for r in results)))
                urls.append({"kind": "fetched", "url": url, "domain": domain(url), "query": "",
                             "title": "", "mentions_target": hit})
                if hit:
                    note("fetched_page", url)
        elif ev.get("type") == "assistant":
            for block in ev.get("message", {}).get("content", []) or []:
                if block.get("type") == "text" and TARGET_RE.search(block.get("text", "")):
                    note("model_text")
                elif block.get("type") == "tool_use":
                    pending[block.get("id")] = (block.get("name"), block.get("input") or {})
                    if TARGET_RE.search(json.dumps(block.get("input") or {})):
                        note("model_query", block.get("name") or "")
        elif ev.get("type") == "user":
            result = ev.get("tool_use_result")
            content = ev.get("message", {}).get("content")
            blocks = content if isinstance(content, list) else []
            tool_id = next((b.get("tool_use_id") for b in blocks
                            if isinstance(b, dict) and b.get("type") == "tool_result"), None)
            name, inp = pending.get(tool_id, (None, {}))
            if not isinstance(result, dict):
                continue
            if name == "WebSearch" or ("query" in result and "results" in result):
                query = result.get("query") or inp.get("query") or ""
                for item in result.get("results") or []:
                    if isinstance(item, str):
                        if TARGET_RE.search(item):
                            note("search_summary", query)
                        continue
                    for link in item.get("content") or []:
                        if not isinstance(link, dict) or not link.get("url"):
                            continue
                        hit = bool(TARGET_RE.search(link["url"] + " " + (link.get("title") or "")))
                        urls.append({"kind": "search_result", "url": link["url"],
                                     "domain": domain(link["url"]), "query": query,
                                     "title": link.get("title") or "", "mentions_target": hit})
                        if hit:
                            note("search_result", link["url"])
            elif name == "WebFetch" or ("url" in result and "result" in result):
                url = result.get("url") or inp.get("url") or ""
                hit = bool(TARGET_RE.search(str(result.get("result") or "")))
                urls.append({"kind": "fetched", "url": url, "domain": domain(url), "query": "",
                             "title": str(result.get("code") or ""), "mentions_target": hit})
                if hit:
                    note("fetched_page", url)
    return {"urls": urls, "entry": entry or ("never", "")}


def pct(n: int, d: int) -> str:
    return f"{100 * n / d:.0f}%" if d else "-"


def domain_table(title: str, per_run: dict, kind: str, named: set, top: int = 20) -> None:
    runs_with = defaultdict(set)
    for run_id, info in per_run.items():
        for u in info["urls"]:
            if u["kind"] == kind and u["domain"]:
                runs_with[u["domain"]].add(run_id)
    total, n_named = len(per_run), len(named & set(per_run))
    print(f"\n## {title}\n")
    print(f"{total} runs, {n_named} of which named zip.tax in the answer.\n")
    print("| domain | runs | share of runs | share of runs naming zip.tax | share of runs not naming it |")
    print("|---|---|---|---|---|")
    for dom, ids in sorted(runs_with.items(), key=lambda kv: -len(kv[1]))[:top]:
        with_named = len(ids & named)
        print(f"| {dom} | {len(ids)} | {pct(len(ids), total)} "
              f"| {pct(with_named, n_named)} | {pct(len(ids) - with_named, total - n_named)} |")


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    batch_dir = Path(sys.argv[1])
    recs = [json.loads(line) for line in (batch_dir / "runs.jsonl").read_text().splitlines() if line.strip()]
    per_run, url_rows, entry_rows = {}, [], []
    named = set()
    for rec in recs:
        path = batch_dir / "transcripts" / f"{rec['run_id']}.jsonl"
        if not path.exists():
            continue
        info = walk(path)
        row = score(rec, batch_dir)
        base = {"run_id": rec["run_id"], "app": rec["app"], "tier": rec["tier"], "mode": rec["mode"],
                "web": rec.get("web", "on"), "target_in_answer": row["target_in_answer"],
                "first_vendor": row["first_vendor"]}
        for u in info["urls"]:
            url_rows.append({**base, **u, "own_domain": is_own(u["domain"])})
        entry_rows.append({**base, "entry_kind": info["entry"][0], "entry_detail": info["entry"][1]})
        if rec["tier"] != "5":
            per_run[rec["run_id"]] = info
            if row["target_in_answer"]:
                named.add(rec["run_id"])

    for name, rows in (("sources_urls.csv", url_rows), ("sources_entry.csv", entry_rows)):
        if rows:
            with (batch_dir / name).open("w", newline="") as fh:
                writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)

    print(f"# Sources: {batch_dir.name} ({len(per_run)} unaided runs)")

    print("\n## How zip.tax first entered the session\n")
    print("model_query and model_text mean the model brought it up before any web result did.\n")
    by_tier = defaultdict(Counter)
    for r in entry_rows:
        if r["tier"] != "5":
            by_tier[r["tier"]][r["entry_kind"]] += 1
    kinds = ["model_query", "model_text", "search_result", "search_summary", "fetched_page", "never"]
    print("| tier | runs | " + " | ".join(kinds) + " |")
    print("|---|---|" + "---|" * len(kinds))
    for tier in sorted(by_tier):
        c = by_tier[tier]
        print(f"| {tier} | {sum(c.values())} | " + " | ".join(str(c[k]) for k in kinds) + " |")

    domain_table("Domains in search results", per_run, "search_result", named)
    domain_table("Domains opened (fetched)", per_run, "fetched", named)

    print("\n## Fetched pages that mentioned zip.tax (other sites only)\n")
    pages = Counter()
    for r in url_rows:
        if r["kind"] == "fetched" and r["mentions_target"] and not r["own_domain"] and r["tier"] != "5":
            pages[r["url"]] += 1
    if not pages:
        print("None.")
    for url, n in pages.most_common(25):
        print(f"- {n}x {url}")

    print("\n## Search queries that returned a zip.tax page\n")
    queries = Counter()
    for r in url_rows:
        if r["kind"] == "search_result" and r["own_domain"] and r["tier"] != "5":
            queries[r["query"]] += 1
    if not queries:
        print("None.")
    for q, n in queries.most_common(25):
        print(f"- {n} link(s): {q}")

    print(f"\nPer-URL detail: {batch_dir / 'sources_urls.csv'}")
    print(f"Per-run entry point: {batch_dir / 'sources_entry.csv'}")


if __name__ == "__main__":
    main()
