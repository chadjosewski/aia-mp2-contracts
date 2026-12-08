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
