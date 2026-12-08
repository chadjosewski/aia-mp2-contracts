# Mini Project 2: engineering contract review data

**Status: in development.** Schemas, the clause taxonomy and the validation categories are
built and tested. Generation, labeling, correction, the judge, the charts and the API are
not built yet, and no model has been run. Nothing below reports a result.

This is Mini Project 2 of the newline AI Accelerator, adapted from the course's resume
coach to engineering contracts. The pipeline generates synthetic professional-services
agreements for engineering projects, validates them, labels how each one fails the project
it answers, corrects invalid records and serves the review through a REST API.

The data is entirely synthetic. No contract text from a client, an employer or any
confidential source is used, and no commercial standard form is copied. This is a course
exercise, not legal advice and not a contract-review product.

## The mapping

Only the topic changes. The stack, the metrics, the thresholds, the charts and the
evaluation steps are the course's.

| Course (resume coach) | This project (contract review) |
| --- | --- |
| Job description | **Terms sheet**: what an owner's request for proposal requires of the agreement: required and preferred clauses, insurance minimums, performance period, risk level, licensure |
| Resume | **Agreement**: a consultant's draft professional-services agreement answering one terms sheet |
| Resume-job pair | Review pair: one terms sheet and one agreement |
| Fit level (excellent to mismatch) | Fit level, by overlap between the agreement's clauses and the required clauses |
| Skills and skill normalization | Clause headings, normalized to canonical clause types (`src/mp2/taxonomy.py`) |
| Skills overlap (Jaccard) | Jaccard overlap of normalized clause types |
| Experience mismatch | Insurance shortfall: the agreement's professional liability limit below half the required minimum |
| Seniority mismatch (five levels) | Risk-allocation mismatch on a five-level scale, from minimal to severe; more than one level apart is a flag |
| Missing core skills (top three) | Missing any of the first three required clauses |
| Hallucinated skills | Implausible commitments: many absolute obligations, guarantees a design professional cannot insure, cited standards that do not exist, milestones outside the performance period |
| Awkward language | Vague drafting and boilerplate density: undefined efforts standards, open-ended satisfaction tests, repeated legalese |
| Five writing templates | Five drafting styles: public-agency form, short-form letter agreement, design-build subconsultant agreement, master services agreement with task order, international style |
| Niche role flag | Niche project flag (for example nuclear, offshore, rail signalling) |
| Contact, education, experience, skills | Party contacts, licensure, schedule, clauses |
| GPA 0.0-4.0 | Retainage 0-10 % |
| Experience years 0-30 | Performance period 1-60 months |
| End date after start date | Completion after commencement; milestones inside the period |
| `POST /review-resume` | `POST /review-contract`, with `GET /health` and `GET /analysis/failure-rates` |

The decision record for this adaptation is kept in the program plan.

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

Requires Python 3.12 and [uv](https://docs.astral.sh/uv/).

```
uv sync --all-extras
uv run pytest
uv run mp2 schemas          # writes the JSON schemas to docs/schemas/
```

Model settings go in `config.toml` (copy `config.example.toml`). Any OpenAI-compatible
server works; this project runs on local models only.

## Sources

- Clause types are written in this project's own words and cross-checked against the
  architect-engineer and construction clauses of the US Federal Acquisition Regulation
  (a US government work, in the public domain) and the clause categories of the
  Contract Understanding Atticus Dataset (CUAD), The Atticus Project, licensed under
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). No text from either is included.

## Licence

Copyright © 2026 Chad Josewski. All rights reserved. See [LICENSE](LICENSE).
