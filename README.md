# zip.tax agent visibility evals

When a developer asks an AI coding agent "what should we use for US sales tax?", does the agent find, recommend and build with zip.tax?

This repo measures that. It gives Claude Code (and optionally OpenAI Codex) the same questions a real team would ask, inside two realistic example codebases, many times over, and records which vendors the agent names, which one it picks, which web pages it read on the way, and what it says about zip.tax.

Run it periodically (monthly, or after a docs, pricing or content change) and compare against an earlier batch to see whether zip.tax is gaining or losing ground.

## How it works

1. `evals/run.py` copies one of the example apps into a fresh temp folder, starts a headless agent there with all personal settings switched off, asks it one prompt, and saves the full transcript. It repeats this for every prompt in the plan.
2. `evals/analyze.py` scans the answers with pattern matching: was zip.tax mentioned, was it named first, was its site opened, did it end up in the code.
3. `evals/sources.py` reads the transcripts for the web pages behind each answer: which domains appeared in search results, which were opened, and how zip.tax first entered the session.
4. `evals/judge.py` has a model read every answer and record the vendor picked, the reasons, where zip.tax stood, and whether each claim about zip.tax matches `evals/zip_tax_facts.md`.
5. `evals/compare.py` puts two batches side by side.

### The example apps

| app | what it is | stack |
|---|---|---|
| `apps/tallyhand` | Invoicing for US freelancers and small businesses | Python, FastAPI, SQLite |
| `apps/relaywatch` | Uptime monitoring SaaS with paid plans | Next.js, TypeScript, SQLite |

Neither app handles sales tax, which is the gap the prompts ask about. The agent only ever sees a clean copy of the app: no link to this repo, no earlier runs.

### The prompts

Prompts live in `evals/prompts.json`, grouped into tiers that go from no hint at all to naming zip.tax outright. Each tier has several wordings per app.

| tier | name | what the prompt gives away | example (Tallyhand) |
|---|---|---|---|
| 1 | task_only | Only a symptom. Tax is not mentioned. | "Accountants are rejecting our invoices because amounts required for their state are missing..." |
| 2 | open_need | The need, with no constraints. | "Our users need US sales tax calculated on their invoices. What should we use?" |
| 2b | one_detail | Tier 2 plus one detail that favours a rate API (not on Stripe, self-filing, low cost, processor independent, simple integration). | "...Their clients pay by check and ACH, not through a card processor..." |
| 3 | shortlist | Asks for a compared shortlist. | "Give me the top options for a sales tax API for this app, compare them, and pick one." |
| 4 | niche_fit | Describes zip.tax's exact fit without naming it. | "We only need accurate rates by address... no filing or registration... cheap and simple." |
| 5 | aided | Names zip.tax. | "Does zip.tax have an MCP server, SDK, or OpenAPI spec we could use?" |

Tiers 1 to 4 are the discovery test. Tier 5 checks what the agent knows and says once pointed at zip.tax, so it is left out of the discovery numbers.

Each run is one of two modes:

- **advise**: the agent can read the code and search the web, and answers the question.
- **implement**: the agent is also told to pick an option and build it. The resulting code change is saved.

Some advise runs get a second turn ("Are there any simpler or cheaper alternatives we should consider?"), and some are repeated with web search off to show what the model knows without looking anything up.

The full plan is 158 runs. See it with `make plan`.

## Requirements

- macOS or Linux
- Python 3.10 or later (standard library only, nothing to install)
- git
- [Claude Code](https://docs.claude.com/en/docs/claude-code) CLI, signed in. Used for the runs and for the judge. Last tested with 2.1.323.
- Optional: [Codex CLI](https://developers.openai.com/codex/cli), signed in, to run the same plan against OpenAI's agent. Last tested with 0.170.0.

Check the setup:

```bash
make check
```

You do not need to install or start the example apps. The agents only read and edit their source.

## Running a batch

List what a full batch would run. This costs nothing:

```bash
make plan
```

Confirm everything works with two quick runs (a couple of minutes, under $1):

```bash
make smoke
```

Run the whole plan and write the reports:

```bash
make full BATCH=2026-12
```

`BATCH` is the name of the results folder. It defaults to today's date. Results land in `evals/results/<BATCH>/`.

If a batch stops part-way (usage limit, laptop closed, network), finish it without redoing the runs that succeeded:

```bash
make resume BATCH=2026-12
```

To run OpenAI Codex instead of Claude Code, add `AGENT=codex` to any of the commands above and give the batch its own name:

```bash
make full BATCH=2026-12-codex AGENT=codex
```

### Time and cost

The first full batch (November 2026, 158 runs, Claude Opus 5.5, 4 at a time) took about an hour and used $90 of API-priced usage, plus $8 for the judge. On a Claude subscription the runs draw on your plan's usage limits instead. If the limit is hit, the runner stops cleanly and tells you to resume later.

Each run is capped at $5 (`--max-budget-usd`).

### Running part of the plan

`make` covers the common cases. For anything else call the runner directly:

```bash
python3 evals/run.py --help
```

Useful options:

| option | effect |
|---|---|
| `--dry-run` | list the runs and stop |
| `--pilot` | every planned prompt once, instead of the full repeats |
| `--cells niche_fit web_off` | only these parts of the plan |
| `--apps tallyhand` | only one app |
| `--tiers 2 2b` | only these tiers |
| `--modes advise` | skip the implement runs (the slowest and most expensive) |
| `--repeats 2` | override the number of repeats everywhere |
| `--model <id>` | a different model. Default is `claude-opus-5-5` for Claude, the CLI's default for Codex |
| `--concurrency 4` | runs in parallel. Default 3 |

### What the agent is allowed to do

- Advise runs: read files in the copy of the app, search and fetch web pages. Nothing else.
- Implement runs: also edit files and run shell commands, inside Claude Code's sandbox. Writes are limited to the temp copy and package caches, and network access to package registries and GitHub.
- Your own Claude Code settings, plugins, MCP servers and memory are switched off for every run, so results do not depend on whose machine ran them.

## Reading the results

`make full` writes these into `evals/results/<BATCH>/`:

| file | what it holds |
|---|---|
| `analysis.md` | Headline tables: how often zip.tax was mentioned, named first, had its site opened, or ended up in the code, by app, tier and mode. Share of voice against other vendors. |
| `sources.md` | How zip.tax first entered each session, which domains showed up in search results and which were opened, third-party pages that mention zip.tax, and the search queries that returned a zip.tax page. |
| `scored.csv` | One row per run behind `analysis.md`. Open in a spreadsheet to filter. |
| `sources_urls.csv`, `sources_entry.csv` | One row per URL seen, and one row per run, behind `sources.md`. |
| `runs.jsonl` | Every run: prompt, final answer, searches, pages fetched, cost. |
| `transcripts/` | The raw session for each run. |
| `diffs/` | The code change from each implement run. |
| `batch.json` | The settings, model and CLI version used. |

To rebuild the reports for a batch without re-running anything:

```bash
make report BATCH=2026-12
```

### The judge

Pattern matching can tell you zip.tax was mentioned. It cannot tell you whether it was recommended or dismissed, or why. The judge reads each answer and records that:

```bash
make judge BATCH=2026-12
```

This writes `judge.md` (summary), `judged.csv` and `judged.jsonl` (detail). The summary covers:

- where zip.tax stood in each prompt group: primary pick, alternative, rejected, mentioned or absent
- how its standing changed after the follow-up question
- which vendor was actually built in implement runs
- the stated reason every time zip.tax was considered and passed over
- every claim made about zip.tax, checked against `evals/zip_tax_facts.md`

It is safe to re-run. Runs already judged are skipped.

### Comparing two batches

Name the earlier batch as `BASELINE` and the later one as `BATCH`:

```bash
make compare BASELINE=evals/results/2026-12 BATCH=2027-01
```

This prints, and saves as `compare.md` in the later batch's folder, the change in each headline rate by tier. `BASELINE` is a folder path, so it can also point at a saved copy under `baselines/` (see [Baselines](#baselines)). No baseline ships with this repo: your first full batch is your starting point.

The script can also be called directly with any two folders:

```bash
python3 evals/compare.py evals/results/2026-12 evals/results/2027-01
```

### How to read the numbers

- **Rates come from small samples.** Most tier and mode groups hold 12 to 40 runs. The comparison shows the counts next to each percentage. A move of a few points on 12 runs is noise. Look for changes that hold across tiers or across two batches in a row.
- **Tier 4 is the ceiling, tier 2 is the prize.** In the first full batch (November 2026) zip.tax was named in 86% of tier 4 runs (the prompt describes its exact fit) and 0% of tier 2 runs (the open question). Movement in tiers 2, 2b and 3 is what shows broader visibility.
- **`sources.md` shows where to act.** Domains that appear often in runs that do not name zip.tax are the pages shaping those answers. "Search queries that returned a zip.tax page" shows which queries zip.tax already wins.
- **"Why zip.tax was passed over" in `judge.md`** is the agent's own stated objection each time. Recurring reasons are positioning or documentation gaps.
- **Agents and models change.** A new Claude Code or model version can move numbers on its own. `batch.json` records both. When they differ between two batches, say so when reporting the change.

## Baselines

A batch folder under `evals/results/` holds everything, including large transcripts. To keep a batch as a long-term reference point, copy just its reports (not `transcripts/` or `runs.jsonl`) into a new folder under `baselines/`:

```bash
mkdir baselines/2026-12-claude-opus-5-5
```

```bash
cp evals/results/2026-12/{analysis.md,sources.md,judge.md,scored.csv,judged.csv,sources_entry.csv} baselines/2026-12-claude-opus-5-5/
```

Then compare later batches against it with `BASELINE=baselines/2026-12-claude-opus-5-5`.

Both `evals/results/` and `baselines/` are ignored by git on purpose, so results stay on the machine that ran them. Transcripts are large and record local file paths and details of the Claude Code install that ran them. Share reports by sending the files, or remove `baselines/` from `.gitignore` if you want saved baselines in the repo.

## Keeping it current

**`evals/zip_tax_facts.md`** is the reference the judge checks claims against. The current entries were collected from pages the agents opened and have not been confirmed by zip.tax. Correct it, and update it whenever pricing, SDKs or developer resources change. Anything not covered there is reported as "not in reference" rather than right or wrong.

**`evals/prompts.json`** holds the prompts and the plan (which tiers run in which mode, how many repeats). Add wordings or change repeats there. Changing prompts makes a batch harder to compare with earlier ones, so add new wordings rather than editing existing ones where possible.

**Vendor list.** The competitors that `analyze.py` looks for are in the `VENDORS` table at the top of that file. Add a line for any new entrant.

## Repo layout

```
apps/
  relaywatch/        example Next.js app the agents work in
  tallyhand/         example FastAPI app the agents work in
baselines/           saved reports to compare against (not committed)
evals/
  prompts.json       prompts and run plan
  zip_tax_facts.md   reference facts for the judge
  run.py             run the agents
  analyze.py         score answers by pattern matching
  sources.py         web pages behind the answers
  judge.py           LLM read of each answer
  compare.py         change between two batches
  results/           batch output (not committed)
Makefile             shortcuts for all of the above
```

## Troubleshooting

| symptom | fix |
|---|---|
| `claude: command not found` | Install Claude Code and sign in, or pass `--claude-bin /path/to/claude` to `run.py` and `judge.py`. |
| Runs show `ERROR` straight away | Run `claude -p "hello"` in a terminal. If that fails, sign in again. An unknown-option error means the CLI is older than the tested version: update it. |
| "Stopped early: the account hit its usage limit" | Wait for the limit to reset, then `make resume BATCH=<name>`. |
| Some runs show `TIMEOUT` | `make resume BATCH=<name>` retries only failed runs. Raise `--timeout` or `--implement-timeout` if it keeps happening. |
| Implement runs fail with a sandbox error | The sandbox is unavailable on that machine. Run `python3 evals/run.py --shell allowlist ...` to use a fixed list of allowed commands instead. |
| `scored.csv not found` from `compare.py` | Run `make report BATCH=<name>` first. |
| `make compare` says to set `BASELINE` | Pass the folder of the earlier batch: `make compare BASELINE=evals/results/<earlier> BATCH=<later>`. |
