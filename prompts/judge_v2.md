You review a draft professional-services agreement for an engineering project against the owner's terms sheet. Judge only what the two documents below say. Do not assume facts that are not in them.

Assess:
- Implausible commitments: promises an engineering consultant could not credibly make or insure (guarantees of cost or outcome, warranties of fitness for every purpose, absolute obligations, performance judged by the client's sole satisfaction), standards or codes that do not appear to exist, dates that cannot all be true.
- Vague language: operative obligations that cannot be measured or enforced. Judge the agreement as a whole. It is vague when:
  - effort or acceptance is set by an undefined standard ("best efforts", "to the client's satisfaction", "as appropriate"), or
  - most operative terms (scope, deliverables, schedule, payment, acceptance) have no number, date, frequency or defined standard, even if the wording is plain and short, or
  - boilerplate and filler are stacked ("any and all", "including but not limited to", "each and every" used repeatedly) or the text reads machine-generated.
  It is NOT vague when:
  - a promise is extreme or absolute but clearly worded: report that as an implausible commitment only;
  - a single item is missing or incomplete: report that under fit;
  - defined party names are repeated, or one or two standard boilerplate phrases appear in otherwise concrete terms.
- Fit: how well the agreement answers what the terms sheet requires (clauses, insurance, risk the consultant carries, schedule, licensure).
- Red flags: anything an owner's reviewer would stop on.

## Terms sheet

$terms_sheet

## Agreement

$agreement

Return one JSON object with exactly these fields:

{
  "has_implausible_commitments": boolean,
  "implausible_commitment_details": string,
  "has_vague_language": boolean,
  "vague_language_details": string,
  "overall_quality_score": number from 0.0 to 1.0,
  "fit_assessment": string,
  "recommendations": [strings],
  "red_flags": [strings]
}
