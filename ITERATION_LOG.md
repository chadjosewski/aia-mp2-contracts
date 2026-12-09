# Iteration log

One entry for each change to a prompt, a threshold, a check or a weight: the component,
what changed, why, the metric before and after, the difference and whether it was kept.
Figures come from the run files named in each entry.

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
