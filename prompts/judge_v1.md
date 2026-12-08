You review a draft professional-services agreement for an engineering project against the owner's terms sheet. Judge only what the two documents below say. Do not assume facts that are not in them.

Assess:
- Implausible commitments: promises an engineering consultant could not credibly make or insure (guarantees of cost or outcome, warranties of fitness for every purpose, absolute obligations), standards or codes that do not appear to exist, dates that cannot all be true.
- Vague or awkward language: undefined efforts or satisfaction tests, stacked boilerplate, filler, wording that reads machine-generated.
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
