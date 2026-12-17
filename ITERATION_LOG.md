# Iteration log

One entry for each change to a prompt, a threshold, a check or a weight: the component,
what changed, why, the metric before and after, the difference and whether it was kept.
Each entry ends with an **Exact change** block: the files and settings changed, with old and
new values, the commit, the commands that produced the figures and the result files they
come from. Commit links point to `chadjosewski/aia-mp2-contracts`.

## What changed, iteration by iteration

| # | What was changed | Commit | Result it produced | Evidence |
| --- | --- | --- | --- | --- |
| 1 | `config/labels_v1.toml` -> `labels_v2.toml`: removed "warrants that" and "warranty that" from `guarantee_phrases`; `labels.py` ignores a guarantee phrase with a negation in the 4 words before it | [`1e1211b`](https://github.com/chadjosewski/aia-mp2-contracts/commit/1e1211b) | implausible 0.90 -> 0.70 (pilot, 10 pairs); 0.734 -> 0.680 on `run-001` | `results/run-001/relabel/labels_v1_stats.json`, `labels_v2_stats.json` |
| 2 | `prompts/agreement_v1.md` -> `agreement_v2.md`: one added line fixing today's date and requiring every licence to be current for the whole of the work | [`9589cdc`](https://github.com/chadjosewski/aia-mp2-contracts/commit/9589cdc) | implausible 0.680 -> 0.230; false flags on unplanted agreements 177 -> 12; expired licences 236/430 -> 2/431 | `results/run-002/relabel/compare_run-001_run-002_labels_v2.json` |
| 3 | `labels_v2.toml` -> `labels_v3.toml`: 3 "satisfaction" phrases added to `guarantee_phrases`; `exclude_party_names = true` and 16 `role_words`; `labels.py` drops those words from the repeat count | [`26875d8`](https://github.com/chadjosewski/aia-mp2-contracts/commit/26875d8) | spot check round 1: 0.50 -> 0.80; false vague flags 51 -> 5 | `results/run-002/relabel/compare_run-002_labels_v2_v3.json`, `labels_v2_stats.json`, `labels_v3_stats.json` |
| 4a | Judge model Qwen3.5-122B-A10B -> Qwen3.6-35B-A3B (`config.toml` [judge] `model`), prompt unchanged | [`0467422`](https://github.com/chadjosewski/aia-mp2-contracts/commit/0467422) | API with judge 36.3 s -> 3.9 s median; human vague agreement 8/10 -> 6/10 | `results/run-002/judge_eval_summary.json`, `judge_eval_qwen36_summary.json`, `api_timing_qwen122b.json`, `api_timing_qwen36_v1.json` |
| 4b | Judge `enable_thinking` false -> true, `max_tokens` 1500 -> 6000 | [`e42614e`](https://github.com/chadjosewski/aia-mp2-contracts/commit/e42614e) | 21.1 s per verdict, vague still 6/10: reverted | `results/run-002/judge_eval_qwen36_think.jsonl` |
| 4c | `prompts/judge_v1.md` -> `judge_v2.md`: the vague-language definition rewritten (what is and is not vague); `judge.py` default prompt -> `judge_v2` | [`e42614e`](https://github.com/chadjosewski/aia-mp2-contracts/commit/e42614e) | human vague 6/10 -> 9/10; false vague flags 17 -> 6 of 52; API with judge 4.0 s | `results/run-002/judge_eval_qwen36_v2_summary.json`, `api_timing.json` |
| 5 | Nothing in the pipeline; a second, independent spot check (`mp2 review --round 2`, new seed) | [`31b763d`](https://github.com/chadjosewski/aia-mp2-contracts/commit/31b763d) | rules 0.80 on unseen pairs; judge_v2 vague 10/10 against judge_v1 6/10 | `results/run-002/spot_check_human_r2.jsonl`, `judge_eval_r2_qwen36_v2_summary.json`, `judge_eval_r2_qwen36_v1_summary.json` |
| 6 | `label_stage.py`: label repaired agreements too; `charts.py`: threshold and target annotations; README corrections | [`1046495`](https://github.com/chadjosewski/aia-mp2-contracts/commit/1046495) | 365 -> 377 pairs labeled; implausible 0.348 -> 0.350 | `results/run-002/relabel/labels_v3_with_corrected_stats.json`, `failure_stats_20261210T203828Z.json` |

### Reproducing the figures

Every labeler figure above can be recomputed from the published `results/` folders, because
the rule versions stay in `config/` unchanged. `tools/relabel_results.py` labels a results
folder with any rule version and writes the statistics, including agreement with both human
spot-check rounds, to `results/<run>/relabel/`:

```
uv run python tools/relabel_results.py results/run-001 config/labels_v1.toml
uv run python tools/relabel_results.py results/run-001 config/labels_v2.toml --keep runs/relabel-v2
uv run python tools/relabel_results.py results/run-002 config/labels_v2.toml --keep runs/relabel-v2
uv run python tools/relabel_results.py results/run-002 config/labels_v3.toml --keep runs/relabel-v3
uv run python tools/relabel_results.py results/run-002 config/labels_v3.toml --with-corrected
uv run python tools/compare_runs.py runs/relabel-v2/run-001 runs/relabel-v2/run-002
uv run python tools/compare_runs.py runs/relabel-v2/run-002 runs/relabel-v3/run-002
```

Run on December 16, these reproduce every labeler figure in entries 2, 3 and 6 exactly.
The generator and judge figures come from model runs; their outputs are the files named in
each entry, which are published as produced.

**Found while reproducing:** scored on the independent round-2 pairs, `labels_v2` agrees with
the reviewer on 9 of 10 pairs and `labels_v3` on 8 of 10. Iteration 3 raised vague language
(0.9 -> 1.0) but its "sole satisfaction" rule lowered implausible commitments (0.9 -> 0.8)
on unseen pairs; round 1, where it was tuned, showed the opposite. Both meet the 80 % target.
The rule is not changed here, because changing it now would tune on round 2 (see iteration 5).

### Iteration 1: Guarantee phrases in the implausible-commitment rule

| Field | Value |
| --- | --- |
| Date | 2026-12-08 |
| Component | Labeler (`config/labels_v1.toml` -> `config/labels_v2.toml`, `labels.py`) |
| Change | Removed "warrants that" and "warranty that" from the guarantee phrases; a phrase hit is ignored when a negation ("not", "no", "without" ...) stands in the four words before it |
| Reason | On `pilot-001` the rule fired on 9 of 10 agreements, though 2 had an implausible commitment planted. Reading the sentences: "warrants that the services shall be performed with the degree of skill and care ..." is the ordinary standard of care, "represents and warrants that it holds all necessary licenses" is ordinary licensing, and "does not constitute a guarantee of specific technical outcomes" is a negation |
| Before | `implausible_commitment` rate 0.90 on `pilot-001` (labels_v1) |
| After | 0.70 on `pilot-001` (labels_v2) |
| Delta | -0.20; the three agreements cleared were flagged only by these phrases |
| Keep/Revert | Keep. labels_v1 stays in the repository unchanged |

The seven pilot agreements still flagged include five whose only trigger is a licence that
expired before the work starts (expiry dates in 2025 or 2026 against a 2027 commencement).
That is a real timeline defect in the generated data, which the course counts as a
hallucination, so the rule stays. Its cause is the generator prompt, which gives no current
date and does not say the licence must be valid through the work; a later generator
iteration can test that fix.

**Exact change** (commit [`1e1211b`](https://github.com/chadjosewski/aia-mp2-contracts/commit/1e1211b)):

- `config/labels_v2.toml`, section `[implausible]`, key `guarantee_phrases`:
  - old (labels_v1): `"guarantee", "guarantees", "guaranteed", "warrants that", "warranty that", ...`
  - new (labels_v2): `"guarantee", "guarantees", "guaranteed", ...` with the two "warrant" phrases removed.
  - All other keys are identical to labels_v1.
- `src/mp2/labels.py`: `_phrase_hits(..., skip_negated=True)` for the guarantee phrases.
  An occurrence is skipped when one of `not, no, never, nor, without, neither, cannot`
  appears among the four words before it.
- Commands: `uv run mp2 label pilot-001 --thresholds config/labels_v1.toml`, then the same
  with `config/labels_v2.toml`.
- Evidence: the pilot run (`pilot-001`, 10 pairs) was a local smoke test and is not
  published. The same rule change on the full `run-001` is reproduced from published data:
  implausible 0.734 (`results/run-001/relabel/labels_v1_stats.json`) -> 0.680
  (`labels_v2_stats.json`), vague unchanged at 0.274.

### Iteration 2: Licence dates in the agreement prompt

| Field | Value |
| --- | --- |
| Date | 2026-12-08 |
| Component | Generator (`prompts/agreement_v1.md` -> `prompts/agreement_v2.md`) |
| Change | The prompt states a fixed reference date ("Today is 2026-12-08") and requires every licence to be issued before it and current for the whole of the work. Nothing else changed: `run-002` reuses `run-001`'s 50 terms sheets (`tools/reuse_terms_sheets.py`) and the same seeded plans, and both are labeled with labels_v2 |
| Reason | In `run-001`, 236 of 430 licences had expired before the work started, because the prompt gave the model no date. 167 of the 251 implausible-commitment flags had that as their only trigger, so the flag fired on 57 % of excellent-fit agreements and hid the planted flaws |
| Before | `run-001`: implausible_commitment 0.680 overall (excellent 0.57, mismatch 0.69); flagged on 177 of 295 agreements with no planted flaw; licences expired before start 236/430 |
| After | `run-002`: implausible_commitment 0.230 overall (excellent 0.08, good 0.18, partial 0.16, poor 0.38, mismatch 0.37); flagged on 12 of 292 with no planted flaw; licences expired before start 2/431 |
| Delta | -0.45 overall; false flags on unplanted agreements 177 -> 12; planted recall 74/74 -> 72/73; vague-language recall unchanged (54/54 -> 53/53) |
| Keep/Revert | Keep. `run-002` is the run the project reports |

Side effects, measured in the same comparison (`tools/compare_runs.py`):

- The model followed only half of the new instruction: licences that expire before completion
  rose from 145 to 289 of about 430. labels_v2 flags only licences expired before the work
  starts, since a licence that lapses mid-project is normally renewed, so this is recorded,
  not flagged.
- Schema validation fell from 98.1 % to 97.2 % (agreements 97.9 % to 96.8 %), still above the
  90 % target. The rise comes from one error the model also made in `run-001`: a clause field
  written as the literal key `"references: []"` (5 errors in 4 records before, 18 errors in 8
  records after). The longer prompt is a likely cause; not tested.
- Fit-band adherence: 367/369 before, 360/365 after.

**Exact change** (commits [`9589cdc`](https://github.com/chadjosewski/aia-mp2-contracts/commit/9589cdc), recorded in [`fde9268`](https://github.com/chadjosewski/aia-mp2-contracts/commit/fde9268)):

- `prompts/agreement_v2.md` is `agreement_v1.md` plus one line in the drafting rules:
  "Today is $reference_date. Every licence was issued before today and is current for the
  whole of the work: if it has an expiry date, that date falls after the completion date."
  Nothing else in the prompt changed.
- `src/mp2/config.py`: new setting `reference_date = "2026-12-08"`; `src/mp2/generate.py`
  fills `$reference_date` into the prompt; `mp2 generate` gains `--agreement-prompt`.
- Held constant: the same 50 terms sheets (`tools/reuse_terms_sheets.py` copies `run-001`'s
  into `run-002`), the same seeded plans (seed 20261208), the same model (Gemma 4 26B A4B,
  temperature 0.8) and the same rules (labels_v2) on both runs.
- Commands: `uv run python tools/reuse_terms_sheets.py runs/run-001 runs/run-002`;
  `uv run mp2 generate run-002 --agreement-prompt prompts/agreement_v2.md`;
  `uv run mp2 validate run-002`; `uv run mp2 label run-002 --thresholds config/labels_v2.toml`;
  `uv run python tools/compare_runs.py runs/run-001 runs/run-002`.
- Evidence: `results/run-002/relabel/compare_run-001_run-002_labels_v2.json` holds every
  figure in this entry, recomputed from the published runs.

### Iteration 3: Two rule fixes from the human spot check

| Field | Value |
| --- | --- |
| Date | 2026-12-09 |
| Component | Labeler (`config/labels_v2.toml` -> `config/labels_v3.toml`, `labels.py`) |
| Change | (a) "sole satisfaction", "complete satisfaction of the client" and "entire satisfaction" become implausible-commitment phrases; (b) the repeated-word check in vague language ignores the parties' own names and defined roles (client, owner, district, agency ...) |
| Reason | The human spot check of 10 `run-002` pairs (LLM-assisted, `spot_check_human.jsonl`) agreed on 5 of 10 pairs. Two disagreements: a performance standard set by "the Client's sole satisfaction" replaces the standard of care and cannot be insured, but labels_v2 only counted it as vague. One: "District", the defined party name, made a formal agreement count as repetitive |
| Before | labels_v2 on the spot sample: pair agreement 0.50; implausible 0.80, vague 0.70, other four flags 1.00. On all of `run-002`: implausible 0.230, vague 0.285; vague flags on agreements with no planted flaw 51 of 312 |
| After | labels_v3 on the spot sample: pair agreement 0.80; implausible 1.00, vague 0.80. On all of `run-002`: implausible 0.348, vague 0.159; vague flags with no planted flaw 5 of 312 |
| Delta | +0.30 pair agreement on the spot sample; 46 false vague flags removed (their repeated words were firm names such as "structural", "engineering", "stormwater"), none of them planted; planted recall unchanged (vague 53/53, implausible 72/73); 43 implausible flags added, all on "sole satisfaction" |
| Keep/Revert | Keep. labels_v1 and labels_v2 stay in the repository unchanged |

Limits of this entry:

- The rules were changed to fix disagreements found on these same 10 pairs, so 0.80 is
  agreement after tuning on the sample, not an independent measure. A fresh sample of
  pairs would give one.
- "sole satisfaction" is also one of the phrases the generator's vague-drafting instruction
  asks for, so after this change a planted vague draft is usually flagged implausible too:
  the two flags now overlap by design.
- The two remaining disagreements are plain-English drafts whose operative terms are not
  measurable (pr041-03, pr012-01). A phrase list cannot see missing precision; this is
  the case the optional LLM judge is meant for.

**Exact change** (commit [`26875d8`](https://github.com/chadjosewski/aia-mp2-contracts/commit/26875d8)):

- `config/labels_v3.toml` is `labels_v2.toml` with two additions:
  - `[implausible] guarantee_phrases` gains `"sole satisfaction"`,
    `"complete satisfaction of the client"` and `"entire satisfaction"`.
  - `[vague]` gains `exclude_party_names = true` and
    `role_words = ["client", "owner", "consultant", "agency", "district", "authority", "city",
    "county", "state", "department", "institute", "university", "company", "contractor",
    "engineer", "design-builder"]`.
  - All thresholds are unchanged.
- `src/mp2/labels.py`:
  - `_repeated_words` takes an `exclude` set.
  - `vague()` fills it with the words of both parties' organization names plus `role_words`
    when `exclude_party_names` is on.
  - The default rules file becomes `labels_v3.toml`.
- Commands: `uv run mp2 label run-002 --thresholds config/labels_v3.toml`;
  `uv run python tools/spot_agreement.py runs/run-002` for the spot-sample figures.
- Evidence: `results/run-002/relabel/labels_v2_stats.json` and `labels_v3_stats.json`
  (rates and agreement with both spot-check rounds),
  `compare_run-002_labels_v2_v3.json` (false vague flags 51 -> 5, implausible flags on
  unplanted agreements 12 -> 55, planted recall unchanged).

### Iteration 4a: Faster judge model

| Field | Value |
| --- | --- |
| Date | 2026-12-09 |
| Component | LLM judge (`config.toml` [judge]: Qwen3.5-122B-A10B on the Linux laptop -> Qwen3.6-35B-A3B `UD-Q4_K_M` on the workstation's two GPUs). Prompt unchanged (`prompts/judge_v1.md`), temperature 0, thinking off |
| Change | Only the judge model. Same 60 evaluation pairs (the 10 human spot-check pairs plus 50 seeded others), same tool (`tools/judge_eval.py`, now with `--tag` so both judges' results are kept) |
| Reason | With the 122B judge, `POST /review-contract` took 36.3 s median and 72.9 s worst with the judge on, against a 10 s target. The 35B model activates about 3B parameters per token, against 10B, and fits in GPU memory |
| Before | 122B: verdict latency 39.6 s median, 90.4 s max; API with judge 36.3 s median, 72.9 s worst. Human spot check: implausible 10/10, vague 8/10 (positives 4/4, negatives 4/6). Planted negatives correctly left unflagged: implausible 24/46, vague 26/52 |
| After | 35B: verdict latency 4.0 s median, 7.8 s max, 60/60 parsed; API with judge 3.9 s median, 6.9 s worst over 10 requests (without the judge unchanged: 3 ms median, 43 ms worst). Human spot check: implausible 10/10, vague 6/10 (positives 3/4, negatives 3/6). Planted negatives correctly left unflagged: implausible 30/46, vague 35/52; planted positives still all caught (14/14, 8/8) |
| Delta | Latency target met (about 9x faster). Vague-language agreement with the human labels -2 pairs; over-flagging of unplanted pairs lower on the 60-pair set. The two judges give the same implausible verdict on 50/60 pairs and the same vague verdict on 39/60 |
| Keep/Revert | Keep the model, with the prompt change in 4c. On its own (judge_v1) it failed the quality gate set before the run (no drop below 10/10 implausible and 8/10 vague on the human pairs) |

Limits of this entry:

- The human set is 10 pairs; the vague drop is two of them (4 pairs differ between the two
  judges: pr009-09, pr012-01, pr027-00, pr035-03). Neither judge is calibrated by this.
- The first evaluation process exited after 59 of 60 verdicts with no error written; the
  resumed run completed the last one. Cause not found.

**Exact change** (commit [`0467422`](https://github.com/chadjosewski/aia-mp2-contracts/commit/0467422)):

- `config.toml` (git-ignored; the reported values are in `config.example.toml`), section
  `[judge]`:
  - `model`: `qwen3.5-122b-a10b` -> `qwen3.6-35b-a3b`
    (unsloth `Qwen3.6-35B-A3B-UD-Q4_K_M.gguf`, served by llama.cpp `llama-server`).
  - `base_url` moved from the laptop's server to the workstation's.
  - Unchanged: `temperature = 0.0`, `max_tokens = 1500`, `mode = "json"`,
    `max_attempts = 2`, `enable_thinking = false`, prompt `judge_v1`.
- `tools/judge_eval.py`: new `--tag` option, so each judge writes its own files.
- Commands: `uv run python tools/judge_eval.py runs/run-002 --n 50 --tag _qwen36`; then, with
  the API started (`MP2_CONFIG=config.toml uv run uvicorn mp2.api:app --port 8092`),
  `uv run python tools/api_timing.py runs/run-002 http://127.0.0.1:8092 --judge 10`.
- Evidence:
  - Before: `results/run-002/judge_eval_summary.json`, `api_timing_qwen122b.json`.
  - After: `judge_eval_qwen36.jsonl`, `judge_eval_qwen36_summary.json`,
    `api_timing_qwen36_v1.json`.

### Iteration 4b: Judge reasoning on (reverted)

| Field | Value |
| --- | --- |
| Date | 2026-12-09 |
| Component | LLM judge: Qwen3.6-35B-A3B with thinking on (`enable_thinking = true`, max_tokens 6000), prompt judge_v1 |
| Change | Only the reasoning switch |
| Reason | Test whether reasoning fixes the vague-language misses of 4a |
| Before | 4a (thinking off) on the 10 human pairs: implausible 10/10, vague 6/10; 4.4 s median |
| After | Thinking on, same 10 pairs: implausible 9/10, vague 6/10; 21.1 s median, 23.7 s max |
| Delta | No gain on vague language, one implausible pair lost, about 5x slower |
| Keep/Revert | Revert. It fails the 10 s target on its own. The run was stopped after the 10 human pairs; the other 50 were not judged |

**Exact change** (logged in commit [`e42614e`](https://github.com/chadjosewski/aia-mp2-contracts/commit/e42614e); reverted, so no setting changed in the repository):

- A copy of `config.toml` (`config_judge_think.toml`, git-ignored), section `[judge]`:
  - `extra_body.chat_template_kwargs.enable_thinking`: `false` -> `true`
  - `max_tokens`: `1500` -> `6000`, to leave room for the reasoning
  - Same model and prompt as 4a.
- Command: `uv run python tools/judge_eval.py runs/run-002 --n 50 --tag _qwen36_think --config config_judge_think.toml`, stopped after the 10 human pairs.
- Evidence: `results/run-002/judge_eval_qwen36_think.jsonl` (10 verdicts with their
  latencies; no summary file, because the run was stopped).

### Iteration 4c: Sharper vague-language definition in the judge prompt

| Field | Value |
| --- | --- |
| Date | 2026-12-09 |
| Component | LLM judge prompt (`prompts/judge_v1.md` -> `prompts/judge_v2.md`), Qwen3.6-35B-A3B, thinking off. `judge_v2` is now the default; `judge_v1` stays unchanged and selectable (`MP2_JUDGE_PROMPT`, `--prompt`) |
| Change | Vague language is defined as operative obligations that cannot be measured or enforced, judged on the agreement as a whole, including plain short drafts whose scope, deliverables, schedule, payment or acceptance carry no number, date or defined standard. The prompt says what is not vague: an extreme promise that is clearly worded (an implausible commitment only), a single missing item (a fit problem), repeated party names, one or two standard boilerplate phrases. "Performance judged by the client's sole satisfaction" is added to the implausible examples, as in labels_v3. The output fields are unchanged |
| Reason | In 4a, three of the four vague-language disagreements with the human labels were clearly worded absolute promises or single gaps called vague, and one was a plain-English draft with almost no measurable terms that the judge passed |
| Before | 4a (judge_v1): human pairs implausible 10/10, vague 6/10. On all 60 pairs, unplanted pairs correctly left unflagged: implausible 30/46, vague 35/52; planted caught 14/14 and 8/8. API with judge 3.9 s median, 6.9 s worst |
| After | judge_v2: human pairs implausible 10/10, vague 9/10 (positives 3/4, negatives 6/6). On all 60 pairs, unplanted correctly left unflagged: implausible 33/46, vague 46/52; planted caught 14/14 and 8/8; agreement with the rule labels: implausible 0.867, vague 0.900. Verdicts 60/60, 4.3 s median, 5.8 s max. API with judge 4.0 s median, 6.9 s worst; without the judge 3 ms median, 44 ms worst; all edge cases handled |
| Delta | Vague on the human pairs +3 (above the 122B judge's 8/10); false vague flags on unplanted pairs 17 -> 6; recall on planted flaws unchanged |
| Keep/Revert | Keep, provisionally: the prompt was written after reading the disagreements on the same 10 human pairs |

Limits of this entry:

- The 9/10 is agreement after tuning on those pairs, not an independent measure. The 50
  other pairs were not read while writing the prompt, so the planted-flaw and rule-label
  comparisons on them are the less biased evidence here.
- A fresh, independent check is set up as round 2 of the spot check (iteration 5): 10 new
  pairs on a new seed, excluding round 1 (`spot_check_sample_r2.json`). Both judge prompts
  were run on them before any human label exists (`judge_eval_r2_qwen36_v1.jsonl`,
  `judge_eval_r2_qwen36_v2.jsonl`); they are scored once the human labels are in.

**Exact change** (commit [`e42614e`](https://github.com/chadjosewski/aia-mp2-contracts/commit/e42614e)):

- `prompts/judge_v2.md` is `judge_v1.md` with two edits; the output schema is unchanged.
  - The implausible-commitment line adds "performance judged by the client's sole
    satisfaction" to its examples.
  - The vague-language line is rewritten:
    - Old (judge_v1): "Vague or awkward language: undefined efforts or satisfaction tests,
      stacked boilerplate, filler, wording that reads machine-generated."
    - New (judge_v2): "Vague language: operative obligations that cannot be measured or
      enforced", judged on the agreement as a whole, with three cases that are vague
      (undefined effort or acceptance standards; most operative terms without a number,
      date, frequency or defined standard; stacked boilerplate) and three that are not
      (a clearly worded extreme promise, a single missing item, repeated party names or one
      or two standard phrases). Full text in the file.
- `src/mp2/judge.py`: the default prompt changes from `prompts/judge_v1.md` to
  `prompts/judge_v2.md`.
- `src/mp2/api.py`: new `MP2_JUDGE_PROMPT` setting to choose another prompt.
- `tools/judge_eval.py`: new `--prompt` option.
- Model and settings as in 4a (thinking off).
- Commands: `uv run python tools/judge_eval.py runs/run-002 --n 50 --tag _qwen36_v2 --prompt prompts/judge_v2.md`;
  then `uv run python tools/api_timing.py runs/run-002 http://127.0.0.1:8092 --judge 10`
  against the API with the new default.
- Evidence: `results/run-002/judge_eval_qwen36_v2.jsonl`,
  `judge_eval_qwen36_v2_summary.json`, `api_timing.json`.

### Iteration 5: Independent spot check (round 2)

| Field | Value |
| --- | --- |
| Date | 2026-12-10 |
| Component | Evaluation only: no rule, prompt or model changed. Labeler frozen at labels_v3, judge at Qwen3.6-35B-A3B with judge_v2 (judge_v1 scored alongside) |
| Change | A second spot check on 10 new `run-002` pairs: new seed, round-1 pairs excluded, 2 per fit level (`mp2 review run-002 --round 2`). Both judge prompts gave their verdicts before any human label existed. Labels LLM-assisted, as in round 1 |
| Reason | Round 1's 0.80 was reached by tuning the rules on the same 10 pairs, and judge_v2 was written after reading them. Neither was an independent measure |
| Before | Round 1 (tuned on): rules pair agreement 0.80; judge_v2 implausible 10/10, vague 9/10 |
| After | Round 2 (independent): rules pair agreement **0.80** (8/10); per flag 1.00 except implausible_commitment 0.80. Judge vs human labels: judge_v2 implausible 7/10, vague 10/10; judge_v1 implausible 7/10, vague 6/10 |
| Delta | The course's 80 % spot-check target holds on unseen pairs. judge_v2's vague-language gain holds too (+4 pairs over judge_v1); neither prompt changes implausible-commitment agreement |
| Keep/Revert | Keep labels_v3 and judge_v2. Nothing was tuned on round 2 |

Limits of this entry:

- Both rule disagreements are implausible-commitment flags the reviewer judged too strict:
  pr038-01 (three conventional clauses marked absolute: third-party rights, record
  retention, confidentiality) and pr008-02 ("sole satisfaction" qualified by a best-efforts
  obligation). The judge flags the same two pairs, plus pr017-01.
- The pr008-02 reading differs from round 1, where "best efforts ... to the Client's sole
  satisfaction" (pr007-02) was judged an uninsurable commitment and led to the labels_v3
  phrase rule. The two rounds disagree on that wording; the rule is left as it is.
- 10 pairs per round; with 0.80 exactly at the target, one more disagreement would have
  missed it.
- Reproduced later from the published data, the older rules (labels_v2) score 0.90 on
  these round-2 pairs against labels_v3's 0.80: see "Found while reproducing" above.

**Exact change** (code in commit [`e42614e`](https://github.com/chadjosewski/aia-mp2-contracts/commit/e42614e), results in [`31b763d`](https://github.com/chadjosewski/aia-mp2-contracts/commit/31b763d)):

- No setting, rule, prompt or model changed.
- `src/mp2/review.py`: new `--round N` option.
  - Round 2 draws its sample on seed 20261210 (round 1: 20261209).
  - Pairs sampled in earlier rounds are excluded.
  - Files are written to `spot_check_sample_r2.json` and `spot_check_human_r2.jsonl`.
- `tools/judge_eval.py`: new `--round` option, so a judge is scored on any round.
- Commands:
  - `uv run python tools/judge_eval.py runs/run-002 --round 2 --n 0 --tag _r2_qwen36_v2`
    (and `--tag _r2_qwen36_v1 --prompt prompts/judge_v1.md`), run before labeling.
  - Then `uv run mp2 review run-002 --round 2` (the human labels) and
    `uv run mp2 review-summary run-002 --round 2`.
  - The judge commands were run again afterwards to score the saved verdicts.
- Evidence: `results/run-002/spot_check_sample_r2.json`, `spot_check_human_r2.jsonl`,
  `judge_eval_r2_qwen36_v1_summary.json`, `judge_eval_r2_qwen36_v2_summary.json`.

### Iteration 6: Final review against the course checklist

| Field | Value |
| --- | --- |
| Date | 2026-12-10 |
| Component | Labeler stage (`label_stage.py`), charts (`charts.py`), README. No threshold, prompt or model changed |
| Change | (a) Stage 3 also labels pairs whose agreement the correction loop repaired, and marks them `agreement_corrected`. (b) Every chart names the thresholds behind it: the rule that fires each flag, each fit level's planned overlap band, the overall implausible rate, correlations of 0.5 or more outlined, and the validation target with "met" or "missed". (c) The README states what the implausible-commitment rules cover and that the model provider is local |
| Reason | A final check against the course's "Final Success Criteria" found three gaps: 12 of 377 pairs had no labels ("all 6 metrics for every pair"), the charts had no threshold or target annotations, and the mapping claimed checks the rules do not make (nonexistent standards; milestones outside the period, which schema validation catches) and named no counterpart to entry-level overclaiming |
| Before | 365 of 377 pairs labeled; inside the planned fit band 360 of 365; implausible 0.348, any failure 0.652; charts without thresholds |
| After | 377 of 377 labeled (12 with a repaired agreement, 9 of them flagged); the 365 earlier labels unchanged; inside the band 372 of 377; implausible 0.350, any failure 0.655; all six charts annotated |
| Delta | +12 labeled pairs; overall rates move by at most 0.004 |
| Keep/Revert | Keep. Entry-level overclaiming is recorded as a limit rather than added as a rule, because a new rule would change the labels after the independent spot check (README, limit 7) |

The spot-check samples and judge evaluations were drawn from the 365 labels; their pairs and
labels are unchanged by this entry.

**Exact change** (commit [`1046495`](https://github.com/chadjosewski/aia-mp2-contracts/commit/1046495)):

- `src/mp2/label_stage.py`: `label_run(..., include_corrected=True)`.
  - Agreements repaired by the correction loop (latest `corrections_*.jsonl`) are labeled
    too.
  - Each label record carries `agreement_corrected`.
  - `failure_stats` reports `pairs_with_corrected_agreement`.
- `src/mp2/charts.py`: new `rule_lines()`, which prints each flag's threshold under its name.
  The fit legend names each level's planned overlap band, the correlation matrix outlines
  |r| >= 0.5, and the validation heatmap names the 90 % target with "met" or "missed".
- `src/mp2/cli.py`: `mp2 charts` reads the rules file the run was labeled with.
- README: the mapping row for hallucinated skills, a new limit 7 and a "Stack" paragraph.
- Commands: `uv run mp2 label run-002` (after `mp2 correct`); `uv run mp2 charts run-002`;
  `uv run mp2 summary run-002`; `uv run python tools/export_results.py runs/run-002`.
- Evidence: `results/run-002/failure_labels_20261210T203828Z.jsonl`,
  `failure_stats_20261210T203828Z.json`, `pipeline_summary_20261210T204023Z.json`,
  `relabel/labels_v3_with_corrected_stats.json`.
