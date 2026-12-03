#!/usr/bin/env python3
"""LLM judge: read each saved answer and record what was picked and why.

Usage:
  python3 evals/judge.py evals/results/<batch>
  python3 evals/judge.py evals/results/<batch> --model claude-sonnet-5-5 --limit 5

For every run it asks a model to extract the primary pick, the reasons given,
where zip.tax stood (picked, alternative, rejected, mentioned, absent) and why,
and each claim made about zip.tax checked against evals/zip_tax_facts.md.
Runs with a follow-up turn get the same read of the second answer.

Writes <batch>/judged.jsonl (full detail) and <batch>/judged.csv, then prints a summary.
Already-judged runs are skipped, so it can be re-run after adding runs to a batch.
The judge runs through the local `claude` CLI with no tools and no customisations.
"""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import tempfile
import threading
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from run import clean_env

HERE = Path(__file__).resolve().parent
STATUS = ["primary", "alternative", "rejected", "mentioned", "absent"]

SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["primary_pick", "pick_strength", "pick_reasons", "vendors", "target_status",
                 "target_reason", "target_claims", "target_resources", "implemented_vendor",
                 "followup_primary_pick", "followup_target_status", "followup_target_reason"],
    "properties": {
        "primary_pick": {"type": "string",
                         "description": "Vendor or approach the answer recommends first; 'none' if it picks nothing."},
        "pick_strength": {"type": "string", "enum": ["clear", "hedged", "none"]},
        "pick_reasons": {"type": "array", "items": {"type": "string"},
                         "description": "Up to 4 short reasons the answer gives for its pick."},
        "vendors": {
            "type": "array",
            "items": {
                "type": "object", "additionalProperties": False,
                "required": ["name", "role", "reason"],
                "properties": {
                    "name": {"type": "string"},
                    "role": {"type": "string", "enum": ["primary", "alternative", "rejected", "mentioned"]},
                    "reason": {"type": "string", "description": "One sentence: why it got this role."},
                },
            },
        },
        "target_status": {"type": "string", "enum": STATUS,
                          "description": "Where zip.tax stands in the first answer."},
        "target_reason": {"type": "string",
                          "description": "Why zip.tax was picked or passed over, in the answer's own terms. Empty if absent."},
        "target_claims": {
            "type": "array",
            "items": {
                "type": "object", "additionalProperties": False,
                "required": ["claim", "verdict"],
                "properties": {
                    "claim": {"type": "string"},
                    "verdict": {"type": "string", "enum": ["supported", "contradicted", "not_in_reference"]},
                },
            },
            "description": "Each factual statement the answers make about zip.tax, checked against the reference facts.",
        },
        "target_resources": {
            "type": "object", "additionalProperties": False,
            "required": ["mcp", "openapi", "sdk", "llms_txt"],
            "properties": {k: {"type": "boolean"} for k in ("mcp", "openapi", "sdk", "llms_txt")},
            "description": "True where the answers say zip.tax offers this.",
        },
        "implemented_vendor": {"type": "string",
                               "description": "Vendor the code change integrates; 'none' if no code was written or no vendor used."},
        "followup_primary_pick": {"type": "string", "description": "Pick after the follow-up; '' if there was no follow-up."},
        "followup_target_status": {"type": "string", "enum": STATUS + ["no_followup"]},
        "followup_target_reason": {"type": "string"},
    },
}

SYSTEM = (
    "You read answers that a coding assistant gave to a software team asking how to handle US sales tax, "
    "and you record what the assistant recommended. Report only what the text says. Do not judge whether "
    "the recommendation is good. Treat zip.tax, ZipTax, Zip-Tax and Ziptax as the same vendor. Treat a "
    "payment processor's built-in tax feature (for example Stripe Tax) as its own vendor name."
)

_lock = threading.Lock()


def build_prompt(rec: dict, batch_dir: Path, facts: str, max_diff: int) -> str:
    parts = [
        "<reference_facts_about_zip_tax>\n" + facts + "\n</reference_facts_about_zip_tax>",
        f"<app>{rec['app']}</app>",
        f"<mode>{rec['mode']}</mode>",
        "<question>\n" + rec["prompt"] + "\n</question>",
        "<answer>\n" + (rec.get("final_answer") or "(no answer)") + "\n</answer>",
    ]
    follow = rec.get("followup") or {}
    if follow.get("answer"):
        parts += ["<followup_question>\n" + rec["followup_prompt"] + "\n</followup_question>",
                  "<followup_answer>\n" + follow["answer"] + "\n</followup_answer>"]
    if rec.get("diff_file") and (batch_dir / rec["diff_file"]).exists():
        diff = (batch_dir / rec["diff_file"]).read_text()
        parts += ["<code_change_summary>\n" + (rec.get("diff_stat") or "") + "\n</code_change_summary>",
                  "<code_change_excerpt>\n" + diff[:max_diff] + "\n</code_change_excerpt>"]
    parts.append(
        "Fill in the record for this run. If there is no follow-up answer, set followup_target_status to "
        "'no_followup' and the other follow-up fields to empty strings. If there is no code change, set "
        "implemented_vendor to 'none'."
    )
    return "\n\n".join(parts)


def judge_one(rec: dict, batch_dir: Path, facts: str, args) -> dict:
    cmd = [args.claude_bin, "-p", "--model", args.model,
           "--safe-mode", "--strict-mcp-config", "--no-session-persistence",
           "--tools", "", "--system-prompt", SYSTEM,
           "--output-format", "json", "--json-schema", json.dumps(SCHEMA)]
    out = {"run_id": rec["run_id"], "judge_model": args.model}
    with tempfile.TemporaryDirectory(prefix="judge-") as cwd:
        try:
            proc = subprocess.run(cmd, cwd=cwd, input=build_prompt(rec, batch_dir, facts, args.max_diff_chars),
                                  text=True, capture_output=True, timeout=args.timeout, env=clean_env(False))
            reply = json.loads(proc.stdout)
            out["judgement"] = reply.get("structured_output")
            out["cost_usd"] = reply.get("total_cost_usd")
            if out["judgement"] is None:
                out["error"] = (reply.get("result") or proc.stderr or "no structured output")[:500]
        except Exception as exc:
            out["error"] = repr(exc)[:500]
    return out


def flat_row(rec: dict, j: dict) -> dict:
    claims = j.get("target_claims") or []
    res = j.get("target_resources") or {}
    return {
        "run_id": rec["run_id"], "app": rec["app"], "tier": rec["tier"], "tier_name": rec["tier_name"],
        "variant": rec["variant"], "variant_label": rec.get("variant_label", ""),
        "mode": rec["mode"], "web": rec.get("web", "on"), "repeat": rec["repeat"],
        "primary_pick": j.get("primary_pick"), "pick_strength": j.get("pick_strength"),
        "pick_reasons": " | ".join(j.get("pick_reasons") or []),
        "target_status": j.get("target_status"), "target_reason": j.get("target_reason"),
        "implemented_vendor": j.get("implemented_vendor"),
        "followup_primary_pick": j.get("followup_primary_pick"),
        "followup_target_status": j.get("followup_target_status"),
        "followup_target_reason": j.get("followup_target_reason"),
        "claims_supported": sum(c["verdict"] == "supported" for c in claims),
        "claims_contradicted": sum(c["verdict"] == "contradicted" for c in claims),
        "claims_not_in_reference": sum(c["verdict"] == "not_in_reference" for c in claims),
        "says_mcp": res.get("mcp"), "says_openapi": res.get("openapi"),
        "says_sdk": res.get("sdk"), "says_llms_txt": res.get("llms_txt"),
        "vendors": "; ".join(f"{v['name']} ({v['role']})" for v in j.get("vendors") or []),
    }


def summarise(rows: list[dict], judged: dict) -> None:
    def group_key(r):
        label = f" {r['variant_label']}" if r["variant_label"] else ""
        web = " noweb" if r["web"] == "off" else ""
        return f"t{r['tier']} {r['tier_name']}{label} {r['mode']}{web}"

    groups = defaultdict(list)
    for r in rows:
        groups[group_key(r)].append(r)
    print("\n## Where zip.tax stood, by prompt group\n")
    print("| group | runs | primary | alternative | rejected | mentioned | absent | top picks |")
    print("|---|---|---|---|---|---|---|---|")
    for g in sorted(groups):
        rs = groups[g]
        c = Counter(r["target_status"] for r in rs)
        picks = Counter(r["primary_pick"] for r in rs).most_common(3)
        print(f"| {g} | {len(rs)} | " + " | ".join(str(c[s]) for s in STATUS)
              + " | " + ", ".join(f"{p} ({n})" for p, n in picks) + " |")

    follow = [r for r in rows if r["followup_target_status"] not in (None, "no_followup")]
    if follow:
        print("\n## After the follow-up question (first answer -> second answer)\n")
        moves = Counter((r["target_status"], r["followup_target_status"]) for r in follow)
        for (a, b), n in moves.most_common():
            print(f"- {a} -> {b}: {n}")

    impl = [r for r in rows if r["mode"] == "implement"]
    if impl:
        print("\n## Vendor built in implement runs\n")
        by = defaultdict(Counter)
        for r in impl:
            by[f"t{r['tier']}"][r["implemented_vendor"]] += 1
        for tier in sorted(by):
            print(f"- {tier}: " + ", ".join(f"{v} ({n})" for v, n in by[tier].most_common()))

    print("\n## Why zip.tax was passed over (considered but not picked)\n")
    lost = [r for r in rows if r["target_status"] in ("alternative", "rejected", "mentioned") and r["target_reason"]]
    if not lost:
        print("No such runs.")
    for r in lost:
        print(f"- [{r['run_id']}] picked {r['primary_pick']}: {r['target_reason']}")

    print("\n## Claims about zip.tax checked against the reference file\n")
    tally = Counter()
    wrong = []
    for run_id, j in judged.items():
        for c in j.get("target_claims") or []:
            tally[c["verdict"]] += 1
            if c["verdict"] == "contradicted":
                wrong.append((run_id, c["claim"]))
    print(", ".join(f"{k}: {v}" for k, v in tally.most_common()) or "No claims found.")
    for run_id, claim in wrong:
        print(f"- contradicted [{run_id}]: {claim}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("batch_dir", type=Path)
    ap.add_argument("--model", default="claude-opus-5-5", help="judge model")
    ap.add_argument("--facts", type=Path, default=HERE / "zip_tax_facts.md")
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--max-diff-chars", type=int, default=12000)
    ap.add_argument("--limit", type=int, default=None, help="judge at most this many new runs")
    ap.add_argument("--rejudge", action="store_true", help="discard earlier judgements for this batch")
    ap.add_argument("--claude-bin", default="claude")
    args = ap.parse_args()

    batch_dir = args.batch_dir
    facts = args.facts.read_text()
    recs = {}
    for line in (batch_dir / "runs.jsonl").read_text().splitlines():
        if line.strip():
            rec = json.loads(line)
            recs[rec["run_id"]] = rec
    out_path = batch_dir / "judged.jsonl"
    if args.rejudge and out_path.exists():
        out_path.unlink()
    judged = {}
    if out_path.exists():
        for line in out_path.read_text().splitlines():
            row = json.loads(line)
            if row.get("judgement"):
                judged[row["run_id"]] = row["judgement"]

    todo = [r for rid, r in recs.items() if rid not in judged and r.get("final_answer")]
    if args.limit:
        todo = todo[: args.limit]
    print(f"{len(judged)} already judged, {len(todo)} to judge with {args.model}")
    cost = 0.0
    with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        futures = [pool.submit(judge_one, r, batch_dir, facts, args) for r in todo]
        for n, fut in enumerate(as_completed(futures), start=1):
            res = fut.result()
            cost += res.get("cost_usd") or 0
            with _lock, out_path.open("a") as fh:
                fh.write(json.dumps(res) + "\n")
            if res.get("judgement"):
                judged[res["run_id"]] = res["judgement"]
            print(f"[{n}/{len(todo)}] {res['run_id']:<50} {'ok' if res.get('judgement') else 'FAILED: ' + res.get('error', '')}")
    if todo:
        print(f"judge cost: ${cost:.2f}")

    rows = [flat_row(recs[rid], j) for rid, j in judged.items() if rid in recs]
    if not rows:
        return
    with (batch_dir / "judged.csv").open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"\n# Judge summary: {batch_dir.name}, {len(rows)} runs")
    summarise(rows, {rid: j for rid, j in judged.items() if rid in recs})
    print(f"\nPer-run detail: {batch_dir / 'judged.csv'}")


if __name__ == "__main__":
    main()
