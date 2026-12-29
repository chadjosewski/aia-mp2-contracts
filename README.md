# Engineering contract review: synthetic data, failure labels and a review API

**Status (2026-12-10):** the pipeline runs end to end: generation, validation, failure
labels, correction loop, charts, review API and pipeline summary. Two full runs are
reported below; `run-002` is the run the project reports. Every target below is met,
including the 80 % human spot check on a second, independent sample and the 10 s API
target with the optional LLM judge (Qwen3.6-35B-A3B, local).

This project tests how an AI reviewer can check engineering contracts without using any
real contract. The pipeline generates synthetic professional-services
agreements for engineering projects, validates them, labels how each one fails the project
it answers, corrects invalid records and serves the review through a REST API.

The data is entirely synthetic. No contract text from a client, an employer or any
confidential source is used, and no commercial standard form is copied. This is a
demonstration, not legal advice and not a contract-review product.

## At a glance

| | |
| --- | --- |
| **Problem** | Check whether an AI reviewer can test a draft engineering agreement against what the client asked for, without using any real contract |
| **Status** | Complete. A demonstration on synthetic data, run locally: not legal advice and not a product |
| **Data** | 50 synthetic terms sheets and 377 agreements answering them, planned at five fit levels and five drafting styles |
| **Models** | All local, behind an OpenAI-compatible server: Gemma 4 26B A4B generates and corrects; Qwen3.6-35B-A3B is the optional judge |
| **Serving** | FastAPI `POST /review-contract`: median 3 ms rules-only, median 4.0 s with the judge; 7 of 7 edge cases handled |
| **Evaluation** | Schema validation (97.2%), a correction loop with an audit of every repair (12 of 12 genuine), and a blind human spot check on new pairs with every rule frozen (0.80 agreement, target 0.80) |
| **More** | Project page with charts: <https://aia-portfolio.cjosewski.workers.dev/projects/contracts> · write-up: <https://aia-portfolio.cjosewski.workers.dev/posts/synthetic-data-llm-judges> |

## Results (`run-002`)

Generator: Gemma 4 26B A4B (Q4_0, local, thinking off), prompts `terms_sheet_v1`,
`agreement_v2`, five drafting styles. Labels: `labels_v3`. Everything below comes from
`results/run-002/`.

| Measure | Result | Target |
| --- | --- | --- |
| Terms sheets / agreements / pairs | 50 / 377 / 377, all 377 labeled (12 of them after the correction loop repaired their agreement) | 50+ / 250+ pairs |
| Fit levels and drafting styles | each between 19 % and 21 % of pairs | at least 15 % each |
| Schema validation | 97.2 % (terms sheets 100 %, agreements 96.8 %); the 22 errors are 18 format violations and 4 logical inconsistencies | above 90 % |
| Agreements inside their planned fit band | 372 of 377 | |
| Correction loop | 12 of 12 invalid agreements corrected, all on the first attempt; all 12 audited as genuine repairs | above 50 % within 3 attempts |
| Human spot check, round 1 (10 pairs) | 0.50 pair agreement with `labels_v2`; 0.80 with `labels_v3`, after fixing the disagreements found on the same pairs (not an independent measure) | 80 % |
| Human spot check, round 2 (10 new pairs) | **0.80** pair agreement with `labels_v3` frozen: an independent measure | 80 % |
| `POST /review-contract`, rules only | median 3 ms, worst 44 ms over 30 requests | under 2 s |
| `POST /review-contract`, with judge | median 4.0 s, worst 6.9 s over 10 requests | under 10 s |
| API edge cases | 7 of 7 handled (empty clause list 200; missing field, malformed JSON and wrong body 422 with JSON detail) | |

Failure rates by planned fit level (share of pairs flagged):

| Flag | excellent | good | partial | poor | mismatch |
| --- | --- | --- | --- | --- | --- |
| Low clause overlap | 0.00 | 0.00 | 0.00 | 1.00 | 1.00 |
| Insurance shortfall | 0.00 | 0.00 | 0.00 | 0.24 | 0.52 |
| Risk mismatch | 0.00 | 0.00 | 0.07 | 0.49 | 1.00 |
| Missing core clauses | 0.00 | 0.18 | 0.52 | 1.00 | 1.00 |
| Implausible commitment | 0.11 | 0.25 | 0.37 | 0.51 | 0.52 |
| Vague language | 0.04 | 0.08 | 0.23 | 0.23 | 0.23 |
| Any failure | 0.12 | 0.41 | 0.76 | 1.00 | 1.00 |

The six charts are in `results/run-002/visualizations/`. Each names the rule that fires
every flag, the fit chart names each level's planned overlap band, the correlation matrix
outlines pairs with |r| of 0.5 or more, and the validation heatmap names the 90 % target.

### The evaluation in charts (`run-002`)

| | |
| --- | --- |
| ![Failure rates by fit level](results/run-002/visualizations/failure_rates_by_fit_level.png) | ![Failure rates by drafting style](results/run-002/visualizations/failure_rates_by_template.png) |
| ![Implausible commitments by risk level](results/run-002/visualizations/implausible_by_risk_level.png) | ![Niche versus standard terms sheets](results/run-002/visualizations/failure_rates_niche_vs_standard.png) |
| ![Correlation between failure flags](results/run-002/visualizations/failure_correlation_matrix.png) | ![Schema validation by field](results/run-002/visualizations/schema_validation_heatmap.png) |

The same six charts for `run-001`, the before-picture of iteration 2, are in `results/run-001/visualizations/`.

**Stack.** Python 3.12, Pydantic, Instructor, Pandas, Matplotlib and Seaborn, FastAPI. Every model runs locally (Gemma 4 for generation and correction, Qwen3.6 for
the judge) behind an OpenAI-compatible server, called through the same OpenAI client and
Instructor. A hosted provider works by changing the endpoint and model in `config.toml`.

## The LLM judge

The judge (`prompts/judge_v2.md`, Qwen3.6-35B-A3B `UD-Q4_K_M`, temperature 0, thinking off,
on two 16 GB GPUs) is a different model family from the generator (Gemma 4), so its
agreement with the generated data is not the generator agreeing with itself. It returns
a structured verdict: implausible commitments, vague language, a 0-1 quality
score, a fit assessment, recommendations and red flags. It is optional per request
(`"use_judge": true`).

`tools/judge_eval.py` ran it on the 10 round-1 spot-check pairs and 50 other seeded pairs
(`judge_eval_qwen36_v2_summary.json`: 60 verdicts, none failed), and on the 10 round-2 pairs
before they were labeled (`judge_eval_r2_qwen36_v2_summary.json`).

| Compared with | Flag | Agreement | Hit rate on positives | Hit rate on negatives |
| --- | --- | --- | --- | --- |
| Human, round 2 (10 pairs, independent) | Implausible commitment | 0.70 | 4 of 4 | 3 of 6 |
| Human, round 2 (10 pairs, independent) | Vague language | 1.00 | 1 of 1 | 9 of 9 |
| Human, round 1 (10 pairs, prompt tuned on them) | Implausible commitment | 1.00 | 6 of 6 | 4 of 4 |
| Human, round 1 (10 pairs, prompt tuned on them) | Vague language | 0.90 | 3 of 4 | 6 of 6 |
| Planted flaws (60 pairs) | Implausible commitment | 0.78 | 14 of 14 | 33 of 46 |
| Planted flaws (60 pairs) | Vague language | 0.90 | 8 of 8 | 46 of 52 |
| Rule labels, `labels_v3` (60 pairs) | Implausible commitment | 0.87 | 20 of 21 | 32 of 39 |
| Rule labels, `labels_v3` (60 pairs) | Vague language | 0.90 | 8 of 8 | 46 of 52 |

Mean quality score falls with fit: excellent 0.77, good 0.67, partial 0.60, poor 0.50,
mismatch 0.32.

Reading these: the judge catches every planted flaw and every implausible commitment the
human reviewer found, and all but one of the five vague drafts (round 1, 3 of 4; round 2,
1 of 1). Its weakness is implausible
commitments: it flags too many, like the rules (round 2: 3 of 6 clean pairs flagged; two of
them are the same pairs the rules over-flag). On vague language it is better than the rules
at the case they cannot see, plain drafts whose terms are not measurable. **The judge is not
calibrated**: 20 human-reviewed pairs cannot calibrate it, and none of its figures is
presented as a measured accuracy.

Latency: median 4.3 s per verdict in the evaluation (worst 5.8 s); through the API, median
4.0 s and worst 6.9 s. The first judge, Qwen3.5-122B-A10B on a laptop GPU sharing system
memory, took 39.6 s per verdict and 36.3 s through the API; its results are kept in
`judge_eval_summary.json` (iteration 4a in the log).

## What changed between runs

Six iterations are logged in [ITERATION_LOG.md](ITERATION_LOG.md). The log opens with a
table of what was changed in each one and the result it produced. Each entry gives the
metric before and after, and an exact record of the change: the files and settings with old
and new values, the commit, the commands run and the result files the figures come from.
Every labeler figure can be recomputed from `results/` with `tools/relabel_results.py`.
In short:

1. **Labeler, guarantee phrases** (`labels_v1` -> `labels_v2`): ordinary standard-of-care
   wording ("warrants that the services shall be performed with the degree of skill and
   care ...") and negated guarantees no longer count as implausible commitments.
2. **Generator, licence dates** (`agreement_v1` -> `agreement_v2`): `run-001` had no date in
   its prompt, and 236 of 430 licences had expired before the work started. Stating a
   reference date cut false implausible flags from 177 of 295 unplanted agreements to 12 of
   292. `run-002` reuses `run-001`'s terms sheets and plans, so only the prompt differs.
3. **Labeler, from the human spot check** (`labels_v2` -> `labels_v3`): "the Client's sole
   satisfaction" counts as an implausible commitment, and the parties' own names no longer
   count as repetition (46 false vague flags removed, none of them planted).
4. **Judge, speed and prompt** (Qwen3.5-122B -> Qwen3.6-35B-A3B; `judge_v1` -> `judge_v2`):
   the smaller model brought the API with judge from 36.3 s to 3.9 s but agreed with the
   human on vague language less often (6 of 10 against 8 of 10). Turning its reasoning on
   did not help and took 21 s (reverted). A sharper definition of vague language in the
   prompt (`judge_v2`) brought it to 9 of 10 and cut false vague flags on unplanted pairs
   from 17 to 6.
5. **Independent spot check**: 10 new pairs on a new seed, rules and judge frozen. Rules
   0.80 pair agreement; judge vague language 10 of 10 with `judge_v2` against 6 of 10 with
   `judge_v1`.
6. **Final review against the acceptance criteria**: the 12 pairs whose agreements the
   correction loop repaired are labeled (377 of 377), every chart names its thresholds and
   targets, and the README states exactly which implausible-commitment checks exist.

### The iteration log in charts

![What each iteration changed, in figures](results/iteration_charts.png)

Each panel takes its figures from the iteration named in its title; the before and after
values and the result files they come from are in [ITERATION_LOG.md](ITERATION_LOG.md).
`tools/iteration_charts.py` redraws it (`uv run --extra analysis python tools/iteration_charts.py`).
`run-001` is kept in `results/run-001/` as the before-picture of iteration 2 (labeled with
`labels_v2`).

## Self-evaluation

- **Can a "poor fit" label be explained?** Yes. Every label record carries its evidence: the
  asked and written clause types, the missing core clauses, the insurance ratio, the risk
  gap, and the phrases, absolute clauses and dates that set the two text flags
  (`failure_labels_*.jsonl`, `evidence`).
- **Do the charts show something non-obvious?** Two things. Risk level is U-shaped: agreements
  at the lowest (0) and highest (3-4) risk levels fail far more often (any failure 0.87 and
  0.81-0.94) than those at levels 1-2 (0.41-0.58), because the mismatches sit two or three
  levels from the owner's, which pushes them to the ends of the scale. And drafting style
  matters little: any-failure rates run from 0.61 (design-build subconsultant) to 0.72
  (short-form letter). Niche projects fail slightly less often than standard ones (0.61
  against 0.67).
- **Does the correction loop improve data or mask errors?** Mostly it improves it, but not
  always. `tools/audit_corrections.py` checks that a correction changed only the fields in
  error and filled nothing with placeholders. `run-002`: 12 of 12 genuine. `run-001`: 7 of 8
  genuine, and 1 masked: an agreement missing its fees, insurance, risk level and summary came
  back with a fee of 1 USD and still no clauses. It passes the schema; the data is invented.
- **Does the API handle edge cases?** Yes, 7 of 7 (above).
- **Are failures distributed as expected across fit levels?** The four structural flags rise
  with poorer fit by construction: fit levels are controlled by a seeded plan, so these rates
  mostly show that the generator followed its plans. The two text flags rise too, but less
  steeply.

## Limits found

1. **Planted flaws and the labeler share vocabulary.** The generator's vague-drafting
   instruction names "best efforts", "sole satisfaction", "including but not limited to" and
   "any and all", which the vague-language rule counts. Recall on planted vague drafts
   (53 of 53) is therefore partly circular and is not evidence that the rules detect vague
   drafting in general.
2. **Rules cannot see missing precision.** The two disagreements left after `labels_v3` are
   plain-English drafts whose operative terms are not measurable. No phrase list catches
   that; the judge with `judge_v2` catches one of the two.
3. **The human check is small and LLM-assisted.** Two rounds of 10 pairs, labeled with an
   LLM as verifier. Round 1's 0.80 was reached by fixing disagreements on those same pairs;
   round 2's 0.80 is independent but sits exactly on the target, so one more disagreement
   would have missed it. The rounds also disagree on one wording: "best efforts ... to the
   Client's sole satisfaction" was judged an uninsurable commitment in round 1 (and became a
   `labels_v3` rule), but not in round 2, where it is qualified by best efforts. Both round-2
   disagreements are implausible-commitment flags the reviewer found too strict. Scored on
   round 2, the older `labels_v2` agrees on 9 of 10 pairs against `labels_v3`'s 8 of 10:
   iteration 3's vague-language fix holds on unseen pairs, its "sole satisfaction" rule
   does not. The rule is left unchanged, because changing it would tune on round 2.
4. **The generator follows instructions only partly.** With `agreement_v2`, licences are
   current at the start but 289 of 431 expire before completion, against the prompt. The
   model also repeatedly wrote a clause field as the literal key `"references: []"`.
5. **The judge over-flags implausible commitments.** On round 2 it flagged 3 of 6 pairs the
   reviewer judged clean, and 13 of 46 unplanted pairs in the 60-pair evaluation. Its
   vague-language prompt was sharpened (`judge_v2`); its implausible-commitment definition
   was not.
6. **One generator model and low name diversity.** All drafts come from one model at one
   temperature; invented firm names repeat, and clause headings often copy the plan's names.
7. **No check for overclaiming by firm size.** A full overclaiming check would cover
   promises out of proportion to the firm, excessive absolute promises and impossible
   timelines. The rules here cover the last two (absolute obligations, impossible licence dates). A small firm
   or a low-risk job carrying many absolute promises is not checked as such. Adding it
   would change the rules after the independent spot check, so it is left out and stated
   here. Cited standards that do not exist are not checked either; a milestone outside the
   performance period is caught by schema validation, not by the labeler.

## The design

The project's elements, one row each. The stack is under **Stack** in the results.

| Element | In this project |
| --- | --- |
| Requirements document | **Terms sheet**: what an owner's request for proposal requires of the agreement: required and preferred clauses, insurance minimums, performance period, risk level, licensure |
| Response document | **Agreement**: a consultant's draft professional-services agreement answering one terms sheet |
| Review pair | One terms sheet and one agreement |
| Fit level | By overlap between the agreement's clauses and the required clauses, from excellent to mismatch |
| Clause normalization | Clause headings, normalized to canonical clause types (`src/mp2/taxonomy.py`) |
| Clause overlap | Jaccard overlap of normalized clause types |
| Insurance shortfall | The agreement's professional liability limit below half the required minimum |
| Risk-allocation mismatch | A five-level scale, from minimal to severe; more than one level apart is a flag |
| Missing core clauses | Missing any of the first three required clauses |
| Implausible commitments | Many absolute obligations (3 or more, or 40 % of clauses), guarantees a design professional cannot insure, and impossible licence dates. No rule checks overclaiming by firm size (limit 7) |
| Vague language | Vague drafting and boilerplate density: undefined efforts standards, open-ended satisfaction tests, repeated legalese |
| Drafting styles | Five: public-agency form, short-form letter agreement, design-build subconsultant agreement, master services agreement with task order, international style |
| Niche project flag | For example nuclear, offshore, rail signalling |
| Record fields | Party contacts, licensure, schedule, clauses |
| Numeric ranges | Retainage 0-10 %; performance period 1-60 months |
| Date logic | Completion after commencement; milestones inside the period |
| Review API | `POST /review-contract`, with `GET /health` and `GET /analysis/failure-rates` |

## Validation categories

Every schema error falls into one of four categories (`src/mp2/validation.py`):

- **Missing required field**: a field or a required list is absent or empty.
- **Type mismatch**: a value of the wrong type, including an unknown enum value such as an
  obligation strength that does not exist.
- **Format violation**: email, phone, a date that is not ISO `YYYY-MM-DD`, a number outside
  its range, or an unknown field.
- **Logical inconsistency**: completion before commencement, a milestone outside the
  performance period, a licence that expires before it is issued, a duplicated clause.

## Quickstart

Requires Python 3.12, [uv](https://docs.astral.sh/uv/) and an OpenAI-compatible model
server (llama-server, Ollama or LM Studio). Copy `config.example.toml` to `config.toml`
and set the endpoints.

```
uv sync --all-extras
uv run pytest
```

## Running the pipeline

| Step | Command | Writes (in `runs/<run-id>/`) |
| --- | --- | --- |
| 1. Generate | `uv run mp2 generate <run-id> [--agreement-prompt prompts/agreement_v2.md]` | `terms_sheets.jsonl`, `agreements.jsonl`, `pairs.jsonl`, plans, `run.json` |
| 2. Validate | `uv run mp2 validate <run-id>` | `validated_data_*.json`, `invalid_*.jsonl`, `schema_failure_modes_*.json` |
| 3. Label | `uv run mp2 label <run-id>` (run it again after step 5 to label the repaired records too) | `failure_labels_*.jsonl`, `failure_stats_*.json` |
| 4. Charts | `uv run mp2 charts <run-id>` | `visualizations/*.png` |
| 5. Correct | `uv run mp2 correct <run-id>` | `corrections_*.jsonl`, `correction_stats_*.json` |
| Spot check | `uv run mp2 review <run-id> [--round N]`, then `uv run mp2 review-summary <run-id> [--round N]` | `spot_check_human.jsonl` (round 1), `spot_check_human_r<N>.jsonl` |
| API | `MP2_RUN_DIR=runs/<run-id> uv run uvicorn mp2.api:app --port 8092` | OpenAPI docs at `/docs` |
| Summary | `uv run mp2 summary <run-id>` | `pipeline_summary_*.json` |

`runs/` is git-ignored. `tools/export_results.py` copies a run's reportable files into
`results/<run-id>/`, under stamped names (`terms_sheets_{stamp}.jsonl`, `agreements_{stamp}.jsonl`,
`pairs_{stamp}.jsonl`), and refuses to
write anything that contains a local machine name, account or path. Other tools:
`compare_runs.py`, `audit_corrections.py`, `spot_agreement.py`, `api_timing.py`,
`pilot_check.py`, `reuse_terms_sheets.py`, and `relabel_results.py`, which re-labels a
published `results/` folder with any rule version to reproduce the iteration log.

## Running the API as a service

The review API has a container image (`Dockerfile`), settings read from environment
variables and checked at start-up, one JSON log line per request with a request id and no
contract text, optional Langfuse tracing (one trace per review, with the judge's model
call, tokens and latency, and no contract text unless asked), and CI that lints, tests,
builds the image and smoke-tests it on every pull request. [docs/deploy.md](docs/deploy.md) has the settings, the `docker run` commands and
what the service does not protect (no authentication or TLS of its own).

## Sources

- Clause types are written in this project's own words and cross-checked against the
  architect-engineer and construction clauses of the US Federal Acquisition Regulation
  (a US government work, in the public domain) and the clause categories of the
  Contract Understanding Atticus Dataset (CUAD), The Atticus Project, licensed under
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). No text from either is included.

## Licence

Copyright © 2026 Chad Josewski. All rights reserved. See [LICENSE](LICENSE).
