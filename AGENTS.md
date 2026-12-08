# Working in this repository

- Work on a branch, never on `main`. Commit as Chad Josewski <cjosewski@gmail.com>. Push only
  on Chad's go.
- Python 3.12 with uv. Run `uv run pytest` and `uv run ruff check .` before every commit.
- Local models only; no hosted API spend. Every model run needs Chad's go.
- Prompts are versioned files under `prompts/`; a prompt that has been used in a run is never
  edited again. A change is a new version and an iteration-log entry.
- Never weaken a threshold or a check to make a target pass. Never present a judge as
  calibrated when it is not. Report the judge's hit rate on human passes and on human fails.
- Only Chad makes human labels. He may use an LLM as verifier; such labels are recorded as
  LLM-assisted.
- All contract data is synthetic. No contract text from a client, an employer or any
  confidential source, and no text from a commercial standard form. No material from a
  former employer.
- Raw runs stay in `runs/` (ignored). `results/` is written only by the export tool, which
  checks for local machine names, addresses and paths before anything is committed.
