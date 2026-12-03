# Shortcuts for the common steps. Every target is a thin wrapper around the
# scripts in evals/, which take more options (see README.md).

PYTHON ?= python3
BATCH  ?= $(shell date +%Y-%m-%d)
AGENT  ?= claude
BASELINE ?=
DIR = evals/results/$(BATCH)

.PHONY: help check plan smoke full resume report judge compare

help:
	@echo "make check                 confirm the tools this needs are installed"
	@echo "make plan                  list the runs a full batch would do (costs nothing)"
	@echo "make smoke                 2 quick runs to confirm the setup works"
	@echo "make full   [BATCH=name]   run the whole plan, then write the reports"
	@echo "make resume BATCH=name     finish a batch that stopped part-way"
	@echo "make report BATCH=name     rebuild analysis.md and sources.md for a batch"
	@echo "make judge  BATCH=name     LLM read of every answer -> judge.md"
	@echo "make compare BASELINE=dir BATCH=name   change since an earlier batch (BASELINE is its folder)"
	@echo ""
	@echo "BATCH defaults to today's date. AGENT=codex runs OpenAI Codex instead of Claude Code."

check:
	@$(PYTHON) -c "import sys; assert sys.version_info >= (3, 10), 'Python 3.10+ needed'; print('python', sys.version.split()[0])"
	@git --version
	@claude --version || echo "claude CLI not found (needed for runs with AGENT=claude and for the judge)"
	@codex --version 2>/dev/null || echo "codex CLI not found (only needed for AGENT=codex)"

plan:
	$(PYTHON) evals/run.py --dry-run --agent $(AGENT)

smoke:
	$(PYTHON) evals/run.py --agent $(AGENT) --batch smoke-$(BATCH) --cells niche_fit --variants 1 --modes advise --repeats 1
	$(MAKE) report BATCH=smoke-$(BATCH)

full:
	$(PYTHON) evals/run.py --agent $(AGENT) --batch $(BATCH)
	$(MAKE) report BATCH=$(BATCH)

resume:
	$(PYTHON) evals/run.py --agent $(AGENT) --batch $(BATCH) --resume
	$(MAKE) report BATCH=$(BATCH)

report:
	$(PYTHON) evals/analyze.py $(DIR) > $(DIR)/analysis.md
	$(PYTHON) evals/sources.py $(DIR) > $(DIR)/sources.md
	@echo "wrote $(DIR)/analysis.md and $(DIR)/sources.md"

judge:
	$(PYTHON) evals/judge.py $(DIR) | tee $(DIR)/judge.md

compare:
	@test -n "$(BASELINE)" || { echo "Set BASELINE to the folder of the earlier batch, e.g. make compare BASELINE=evals/results/2026-12 BATCH=2027-01"; exit 1; }
	$(PYTHON) evals/analyze.py $(DIR) > $(DIR)/analysis.md
	$(PYTHON) evals/compare.py $(BASELINE) $(DIR) | tee $(DIR)/compare.md
