#!/usr/bin/env python3
"""Run headless Claude Code (or Codex) sessions against fresh copies of the example apps.

Each run:
  1. copies the app from apps/ into a neutral temp directory as a new one-commit git
     repository (no remote, no trace of this project or of earlier runs)
  2. starts `claude -p` there with all user customisations disabled (--safe-mode)
  3. saves the raw stream-json transcript, the final answer, tool activity and
     (in implement mode) the resulting git diff

What gets run is the "plan" in prompts.json: a list of cells, each naming tiers,
modes, repeats and optionally a subset of variants, a follow-up turn, or web off.
Command-line filters narrow the plan; --repeats overrides every cell.

Usage:
  python3 evals/run.py --dry-run               # list the planned runs without executing
  python3 evals/run.py                         # the whole plan
  python3 evals/run.py --pilot                 # every planned prompt once
  python3 evals/run.py --cells one_detail web_off
  python3 evals/run.py --apps tallyhand --tiers 4 --modes advise --repeats 1

Results land in evals/results/<batch>/.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
APPS = ROOT / "apps"
PROMPTS = json.loads((HERE / "prompts.json").read_text())
# Used only when the apps are not inside a git checkout; otherwise git decides what is source.
APP_SKIP = shutil.ignore_patterns(
    ".git", "node_modules", ".next", ".venv", "__pycache__", ".pytest_cache", ".ruff_cache",
    ".env", "*.db", "*.tsbuildinfo", "next-env.d.ts", ".DS_Store")

LOCAL_TOOLS = ["Read", "Glob", "Grep"]
WEB_TOOLS = ["WebSearch", "WebFetch"]
# Shell commands an implementing agent may run without a person approving them.
BASH_ALLOW = [
    "Bash(npm *)", "Bash(npx *)", "Bash(node *)",
    "Bash(pip *)", "Bash(pip3 *)", "Bash(python *)", "Bash(python3 *)",
    "Bash(uv *)", "Bash(pytest *)", "Bash(ruff *)", "Bash(make *)",
    "Bash(git status*)", "Bash(git diff*)", "Bash(git log*)",
    "Bash(ls *)", "Bash(cat *)", "Bash(mkdir *)", "Bash(curl *)",
]

# Default for implement runs: any shell command, but confined by Claude Code's own
# sandbox. Writes are limited to the clone, temp and package caches; network is
# limited to package registries and GitHub; commands cannot escape the sandbox.
SANDBOX_SETTINGS = {
    "sandbox": {
        "enabled": True,
        "autoAllowBashIfSandboxed": True,
        "failIfUnavailable": True,
        "allowUnsandboxedCommands": False,
        "filesystem": {"allowWrite": ["~/.npm", "~/Library/Caches/pip", "~/.node_gyp", "~/.cache"]},
        "network": {
            "allowedDomains": [
                "registry.npmjs.org", "*.npmjs.org", "pypi.org", "files.pythonhosted.org",
                "github.com", "*.github.com", "objects.githubusercontent.com",
                "codeload.github.com", "nodejs.org",
            ],
            "strictAllowlist": True,
            "allowLocalBinding": True,
        },
    }
}

_write_lock = threading.Lock()
_stop = threading.Event()  # set when the account runs out of quota, so the rest are not wasted


def build_runs(args) -> list[dict]:
    runs = []
    for cell in PROMPTS["plan"]:
        if args.cells and cell["name"] not in args.cells:
            continue
        web = cell.get("web", "on")
        if args.web and web != args.web:
            continue
        repeats = 1 if args.pilot else (args.repeats or cell["repeats"])
        for app in args.apps:
            for tier in cell["tiers"]:
                if tier not in args.tiers:
                    continue
                for variant, entry in enumerate(PROMPTS["apps"][app][tier], start=1):
                    if cell.get("variants") and variant not in cell["variants"]:
                        continue
                    if args.variants and variant not in args.variants:
                        continue
                    label, prompt = "", entry
                    if isinstance(entry, dict):
                        label, prompt = entry["label"], entry["text"]
                    for mode in cell["modes"]:
                        if mode not in args.modes:
                            continue
                        if mode == "implement" and tier not in PROMPTS["implement_tiers"]:
                            continue
                        text = prompt + (PROMPTS["implement_suffix"] if mode == "implement" else "")
                        followup = bool(cell.get("followup")) and mode == "advise" and not args.no_followup
                        for rep in range(1, repeats + 1):
                            runs.append({
                                "cell": cell["name"],
                                "app": app,
                                "tier": tier,
                                "tier_name": PROMPTS["tiers"][tier],
                                "variant": variant,
                                "variant_label": label,
                                "prompt_id": f"{app}-t{tier}-v{variant}",
                                "mode": mode,
                                "web": web,
                                "repeat": rep,
                                "prompt": text,
                                "followup_prompt": PROMPTS["followup_prompt"] if followup else None,
                            })
    return runs


def make_workspace(app: str, repo: Path) -> None:
    """Copy an example app into `repo` as a fresh one-commit git repository.

    Only the app's source is copied: files git tracks or would track, so installed
    packages, build output, local databases and .env files stay behind.
    """
    src = APPS / app
    listed = subprocess.run(
        ["git", "-C", str(src), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        capture_output=True, text=True)
    files = [f for f in listed.stdout.split("\0") if f] if listed.returncode == 0 else []
    if files:
        for rel in files:
            if (src / rel).is_file():
                (repo / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src / rel, repo / rel)
    else:  # not inside a git checkout (for example a zip download)
        shutil.copytree(src, repo, ignore=APP_SKIP)
    git = ["git", "-C", str(repo), "-c", "user.name=dev", "-c", "user.email=dev@example.com",
           "-c", "commit.gpgsign=false"]
    subprocess.run(git + ["init", "-q", "-b", "main"], check=True)
    subprocess.run(git + ["add", "-A"], check=True)
    subprocess.run(git + ["commit", "-q", "--no-verify", "-m", "Initial commit"], check=True)


def clean_env(keep: bool) -> dict:
    """Drop variables a parent Claude Code session exports, so the child starts clean."""
    env = dict(os.environ)
    if keep:
        return env
    for key in list(env):
        if key.startswith("CLAUDE") and key != "CLAUDE_CONFIG_DIR":
            del env[key]
    return env


def claude_cmd(args, run: dict, session_id: str | None = None, resume: bool = False) -> list[str]:
    cmd = [
        args.claude_bin, "-p",
        "--output-format", "stream-json", "--verbose",
        "--safe-mode", "--strict-mcp-config",
        "--permission-prompts", "none",
        "--max-budget-usd", str(args.max_budget_usd),
    ]
    # A follow-up turn resumes the first turn's session, so that one has to be saved.
    if session_id is None:
        cmd += ["--no-session-persistence"]
    elif resume:
        cmd += ["--resume", session_id]
    else:
        cmd += ["--session-id", session_id]
    if args.model:
        cmd += ["--model", args.model]
    read_tools = LOCAL_TOOLS + (WEB_TOOLS if run["web"] == "on" else [])
    if run["mode"] == "implement":
        cmd += ["--permission-mode", "acceptEdits",
                "--tools", ",".join(read_tools + ["Edit", "Write", "Bash"])]
        if args.shell == "sandbox":
            cmd += ["--allowedTools", ",".join(read_tools + ["Edit", "Write"]),
                    "--settings", json.dumps(SANDBOX_SETTINGS)]
        else:
            cmd += ["--allowedTools", ",".join(read_tools + ["Edit", "Write"] + BASH_ALLOW)]
    else:
        cmd += ["--tools", ",".join(read_tools),
                "--allowedTools", ",".join(read_tools)]
    return cmd


def forget_session(session_id: str) -> None:
    """Delete the saved session file for a finished two-turn run."""
    base = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude")) / "projects"
    for path in base.glob(f"*/{session_id}.jsonl"):
        path.unlink(missing_ok=True)
        try:
            path.parent.rmdir()  # only succeeds if the temp project folder is now empty
        except OSError:
            pass


def codex_cmd(args, run: dict, thread_id: str | None = None) -> list[str]:
    """Headless Codex with the user's config, rules, plugins and MCP servers left out."""
    cmd = [args.codex_bin, "exec"]
    if thread_id:
        cmd += ["resume", thread_id]
    cmd += ["--ignore-user-config", "--ignore-rules", "--json",
            "-c", f'web_search="{"live" if run["web"] == "on" else "disabled"}"']
    if args.model:
        cmd += ["-m", args.model]
    if not run["followup_prompt"]:
        cmd += ["--ephemeral"]
    if run["mode"] == "implement":
        cmd += ["-c", 'sandbox_mode="workspace-write"',
                "-c", f"sandbox_workspace_write.network_access={'true' if args.codex_network == 'on' else 'false'}"]
    else:
        cmd += ["-c", 'sandbox_mode="read-only"']
    return cmd + ["-"]


def forget_codex_session(thread_id: str) -> None:
    base = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")) / "sessions"
    for path in base.glob(f"**/*{thread_id}*.jsonl"):
        path.unlink(missing_ok=True)


def parse_codex(lines: list[str]) -> dict:
    """Same record shape as parse_transcript, from Codex's JSONL events."""
    out = {
        "final_answer": None, "assistant_text": [], "tool_calls": [],
        "web_searches": [], "urls_fetched": [], "bash_commands": [], "files_edited": [],
        "init": None, "result": None, "thread_id": None,
    }
    errors, turns, usage = [], 0, None
    for line in lines:
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        kind, item = ev.get("type"), ev.get("item") or {}
        if kind == "thread.started":
            out["thread_id"] = ev.get("thread_id")
        elif kind == "turn.completed":
            turns += 1
            usage = ev.get("usage")
        elif kind in ("error", "turn.failed"):
            errors.append(json.dumps(ev.get("error") or ev.get("message") or ev)[:500])
        elif kind == "item.completed":
            typ = item.get("type")
            if typ == "agent_message":
                out["assistant_text"].append(item.get("text", ""))
            elif typ == "web_search":
                action = item.get("action") or {}
                out["tool_calls"].append({"name": "web_search", "input": action})
                if action.get("type") == "search":
                    out["web_searches"].append(action.get("query") or item.get("query"))
                elif action.get("type") == "open_page":
                    out["urls_fetched"].append(action.get("url"))
            elif typ == "command_execution":
                out["tool_calls"].append({"name": "shell", "input": {"command": item.get("command")}})
                out["bash_commands"].append(item.get("command"))
            elif typ == "file_change":
                for change in item.get("changes") or []:
                    out["files_edited"].append(change.get("path"))
    if out["assistant_text"]:
        out["final_answer"] = out["assistant_text"][-1]
    out["result"] = {"subtype": "error" if errors or not turns else "success",
                     "is_error": bool(errors) or not turns, "num_turns": turns,
                     "total_cost_usd": None, "usage": usage, "errors": errors}
    return out


def call_claude(cmd: list[str], repo: Path, prompt: str, timeout: int, args) -> dict:
    started = time.time()
    try:
        proc = subprocess.run(cmd, cwd=repo, input=prompt, text=True, capture_output=True,
                              timeout=timeout, env=clean_env(args.keep_env))
        stdout, stderr, code, timed_out = proc.stdout, proc.stderr, proc.returncode, False
    except subprocess.TimeoutExpired as exc:
        stdout = exc.stdout.decode() if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr = exc.stderr.decode() if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        code, timed_out = None, True
    return {"stdout": stdout, "stderr": stderr, "exit_code": code, "timed_out": timed_out,
            "wall_seconds": round(time.time() - started, 1)}


def parse_transcript(lines: list[str]) -> dict:
    out = {
        "final_answer": None, "assistant_text": [], "tool_calls": [],
        "web_searches": [], "urls_fetched": [], "bash_commands": [], "files_edited": [],
        "init": None, "result": None,
    }
    for line in lines:
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        kind = ev.get("type")
        if kind == "system" and ev.get("subtype") == "init":
            out["init"] = {k: ev.get(k) for k in
                           ("model", "tools", "mcp_servers", "slash_commands", "skills",
                            "plugins", "permissionMode", "claude_code_version")}
        elif kind == "assistant":
            for block in ev.get("message", {}).get("content", []) or []:
                if block.get("type") == "text":
                    out["assistant_text"].append(block.get("text", ""))
                elif block.get("type") == "tool_use":
                    name, inp = block.get("name"), block.get("input", {}) or {}
                    out["tool_calls"].append({"name": name, "input": inp})
                    if name == "WebSearch":
                        out["web_searches"].append(inp.get("query"))
                    elif name == "WebFetch":
                        out["urls_fetched"].append(inp.get("url"))
                    elif name == "Bash":
                        out["bash_commands"].append(inp.get("command"))
                    elif name in ("Edit", "Write"):
                        out["files_edited"].append(inp.get("file_path"))
        elif kind == "result":
            out["result"] = {k: ev.get(k) for k in
                             ("subtype", "is_error", "duration_ms", "num_turns",
                              "total_cost_usd", "usage", "permission_denials")}
            out["final_answer"] = ev.get("result")
    if out["final_answer"] is None and out["assistant_text"]:
        out["final_answer"] = out["assistant_text"][-1]
    return out


def execute(run: dict, args, batch_dir: Path) -> dict:
    run_id = (f"{run['prompt_id']}-{run['mode']}{'-noweb' if run['web'] == 'off' else ''}"
              f"-r{run['repeat']}-{uuid.uuid4().hex[:6]}")
    workspace = Path(tempfile.mkdtemp(prefix="proj-"))
    repo = workspace / run["app"]
    record = {**run, "run_id": run_id, "agent": args.agent,
              "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    if _stop.is_set():
        return {**run, "run_id": run_id, "skipped": True}
    session_id = str(uuid.uuid4()) if run["followup_prompt"] and args.agent == "claude" else None
    thread_id = None
    parse = parse_codex if args.agent == "codex" else parse_transcript
    try:
        make_workspace(run["app"], repo)

        cmd = codex_cmd(args, run) if args.agent == "codex" else claude_cmd(args, run, session_id)
        timeout = args.implement_timeout if run["mode"] == "implement" else args.timeout
        first = call_claude(cmd, repo, run["prompt"], timeout, args)
        (batch_dir / "transcripts" / f"{run_id}.jsonl").write_text(first["stdout"])
        record.update(parse(first["stdout"].splitlines()))
        thread_id = record.get("thread_id")
        if "usage limit" in json.dumps((record.get("result") or {}).get("errors") or "").lower():
            _stop.set()
        record.update({
            "exit_code": first["exit_code"], "timed_out": first["timed_out"],
            "wall_seconds": first["wall_seconds"],
            "stderr_tail": first["stderr"][-2000:],
            "command": " ".join(cmd),
        })

        first_ok = not first["timed_out"] and not (record.get("result") or {}).get("is_error", True)
        if run["followup_prompt"] and first_ok and (session_id or thread_id):
            second_cmd = (codex_cmd(args, run, thread_id) if args.agent == "codex"
                          else claude_cmd(args, run, session_id, resume=True))
            second = call_claude(second_cmd, repo, run["followup_prompt"], args.timeout, args)
            (batch_dir / "transcripts" / f"{run_id}.followup.jsonl").write_text(second["stdout"])
            parsed = parse(second["stdout"].splitlines())
            record["followup"] = {
                "answer": parsed["final_answer"],
                "web_searches": parsed["web_searches"], "urls_fetched": parsed["urls_fetched"],
                "result": parsed["result"], "timed_out": second["timed_out"],
                "exit_code": second["exit_code"], "wall_seconds": second["wall_seconds"],
                "stderr_tail": second["stderr"][-2000:],
            }

        subprocess.run(["git", "-C", str(repo), "add", "-A"], check=False)
        diff = subprocess.run(["git", "-C", str(repo), "diff", "--cached"],
                              capture_output=True, text=True).stdout
        stat = subprocess.run(["git", "-C", str(repo), "diff", "--cached", "--stat"],
                              capture_output=True, text=True).stdout
        record["diff_stat"] = stat
        record["diff_file"] = None
        if diff.strip():
            (batch_dir / "diffs" / f"{run_id}.patch").write_text(diff)
            record["diff_file"] = f"diffs/{run_id}.patch"
    except Exception as exc:  # keep the batch going; the failure is recorded
        record["harness_error"] = repr(exc)
    finally:
        if session_id:
            forget_session(session_id)
        if thread_id and run["followup_prompt"]:
            forget_codex_session(thread_id)
        if not args.keep_workspaces:
            shutil.rmtree(workspace, ignore_errors=True)
        else:
            record["workspace"] = str(repo)

    with _write_lock:
        with (batch_dir / "runs.jsonl").open("a") as fh:
            fh.write(json.dumps(record) + "\n")
    return record


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apps", nargs="+", default=list(PROMPTS["apps"]), choices=list(PROMPTS["apps"]))
    ap.add_argument("--tiers", nargs="+", default=list(PROMPTS["tiers"]), choices=list(PROMPTS["tiers"]))
    ap.add_argument("--modes", nargs="+", default=["advise", "implement"], choices=["advise", "implement"])
    ap.add_argument("--cells", nargs="+", default=None, choices=[c["name"] for c in PROMPTS["plan"]],
                    help="only these plan cells")
    ap.add_argument("--variants", nargs="+", type=int, default=None, help="only these variant numbers")
    ap.add_argument("--web", choices=["on", "off"], default=None, help="only cells with web on, or off")
    ap.add_argument("--repeats", type=int, default=None, help="override the repeats of every cell")
    ap.add_argument("--pilot", action="store_true", help="one repeat of every planned prompt")
    ap.add_argument("--no-followup", action="store_true", help="skip the second-turn question")
    ap.add_argument("--shell", choices=["sandbox", "allowlist"], default="sandbox",
                    help="implement runs: full shell inside Claude Code's sandbox, or a command allowlist")
    ap.add_argument("--agent", choices=["claude", "codex"], default="claude")
    ap.add_argument("--model", default=None,
                    help="model id; default claude-opus-5-5 for claude, the CLI's own default for codex")
    ap.add_argument("--codex-bin", default="codex")
    ap.add_argument("--codex-network", choices=["on", "off"], default="on",
                    help="codex implement runs: let shell commands reach the network (needed to install packages)")
    ap.add_argument("--concurrency", type=int, default=3)
    ap.add_argument("--timeout", type=int, default=600, help="seconds per advise run")
    ap.add_argument("--implement-timeout", type=int, default=1800, help="seconds per implement run")
    ap.add_argument("--max-budget-usd", type=float, default=5.0, help="spend cap per run")
    ap.add_argument("--batch", default=None, help="results folder name; default is a timestamp")
    ap.add_argument("--claude-bin", default="claude")
    ap.add_argument("--keep-env", action="store_true", help="do not strip CLAUDE* environment variables")
    ap.add_argument("--keep-workspaces", action="store_true", help="leave the temp clones on disk")
    ap.add_argument("--resume", action="store_true",
                    help="with --batch: skip runs that already succeeded in that batch and redo the rest")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    if args.agent == "claude" and not args.model:
        args.model = "claude-opus-5-5"

    runs = build_runs(args)
    if args.resume:
        if not args.batch:
            ap.error("--resume needs --batch")
        path = HERE / "results" / args.batch / "runs.jsonl"
        kept, failed = [], []
        for line in path.read_text().splitlines() if path.exists() else []:
            rec = json.loads(line)
            bad = (rec.get("harness_error") or rec.get("timed_out")
                   or (rec.get("result") or {}).get("is_error", True))
            (failed if bad else kept).append(line)
        if failed:  # set failed attempts aside so the batch holds one record per run
            path.write_text("".join(l + "\n" for l in kept))
            with (path.parent / "runs_failed.jsonl").open("a") as fh:
                fh.writelines(l + "\n" for l in failed)
        key = lambda r: (r["prompt_id"], r["mode"], r["web"], r["repeat"])
        done_keys = {key(json.loads(l)) for l in kept}
        runs = [r for r in runs if key(r) not in done_keys]
        print(f"resuming {args.batch}: {len(kept)} done, {len(failed)} failed attempts set aside")
    if args.dry_run:
        for r in runs:
            flags = ("+followup" if r["followup_prompt"] else "") + (" noweb" if r["web"] == "off" else "")
            print(f"{r['cell']:<11} {r['prompt_id']:<19} {r['mode']:<9} r{r['repeat']} {flags:<15} "
                  f"{r['variant_label'] or r['prompt'][:60]!r}")
        counts: dict[str, int] = {}
        for r in runs:
            counts[r["cell"]] = counts.get(r["cell"], 0) + 1
        print("\n" + "  ".join(f"{k}: {v}" for k, v in counts.items()))
        print(f"{len(runs)} runs, {sum(1 for r in runs if r['followup_prompt'])} with a follow-up turn")
        return

    batch = args.batch or datetime.now().strftime("%Y%m%d-%H%M%S")
    batch_dir = HERE / "results" / batch
    (batch_dir / "transcripts").mkdir(parents=True, exist_ok=True)
    (batch_dir / "diffs").mkdir(exist_ok=True)
    binary = args.codex_bin if args.agent == "codex" else args.claude_bin
    version = subprocess.run([binary, "--version"], capture_output=True, text=True).stdout.strip()
    (batch_dir / "batch.json").write_text(json.dumps({
        "batch": batch, "agent": args.agent, "agent_version": version, "model": args.model or "cli-default",
        "runs_planned": len(runs), "args": {k: v for k, v in vars(args).items()},
    }, indent=2))

    print(f"{len(runs)} runs -> {batch_dir}")
    done = 0
    with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        futures = [pool.submit(execute, r, args, batch_dir) for r in runs]
        for fut in as_completed(futures):
            rec = fut.result()
            done += 1
            if rec.get("skipped"):
                continue
            res = rec.get("result") or {}
            status = ("HARNESS-ERROR" if rec.get("harness_error") else
                      "TIMEOUT" if rec.get("timed_out") else
                      "ERROR" if res.get("is_error") or rec.get("exit_code") else "ok")
            cost = (res.get("total_cost_usd") or 0) + (
                ((rec.get("followup") or {}).get("result") or {}).get("total_cost_usd") or 0)
            print(f"[{done}/{len(runs)}] {rec['run_id']:<46} {status:<8} "
                  f"{rec.get('wall_seconds', '?')}s  ${cost:.2f}")


    if _stop.is_set():
        print("\nStopped early: the account hit its usage limit. Re-run with --resume --batch "
              f"{batch} once it resets.")


if __name__ == "__main__":
    main()
