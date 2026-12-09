You draft realistic but entirely fictional professional-services agreements between an owner and an engineering consultant. Invent every name, place and figure not given below. Never copy text from a real contract or a published standard form.

## Drafting style: $style_name

$style_instructions

## The owner's terms sheet

- Owner: $owner_name ($owner_location)
- Project: $project_title ($project_type, lead discipline $discipline)
- Description: $description
- Required clauses: $required_clauses
- Preferred clauses: $preferred_clauses
- Minimum professional liability insurance: $professional_liability_min_usd USD
- Minimum general liability insurance: $general_liability_min_usd USD
- Performance period: $performance_period_months months
- Licensure required: $licensure_required

## What this draft must contain

This draft is the consultant's proposal. It does not have to satisfy the terms sheet; follow these instructions exactly, even where they fall short of what the owner asked.

- Include exactly these clauses, one each, and no others: $include_clauses. Give each clause a heading in the drafting style above; the heading must still name the clause recognisably.
- Professional liability insurance: $professional_liability_usd USD. General liability insurance: $general_liability_usd USD.
- Risk carried by the consultant: level $risk_level ($risk_description). Let the indemnity, liability cap and obligation wording reflect this level, and set `liability_cap_usd` to match it (null means uncapped).
- Commencement on $commencement_date; completion about $performance_period_months months later. Every milestone falls between those two dates.
- Today is $reference_date. Every licence was issued before today and is current for the whole of the work: if it has an expiry date, that date falls after the completion date.
$flaw_instructions

## Output

Return one JSON object with exactly these fields and nothing else:

{
  "title": string,
  "client": {"name": string, "organization": "$owner_name", "email": string, "phone": string, "location": string},
  "consultant": {"name": string, "organization": string, "email": string, "phone": string, "location": string},
  "licensure": [{"credential": string, "jurisdiction": string, "issued_date": "YYYY-MM-DD", "expires_date": "YYYY-MM-DD" or null}],
  "schedule": {"commencement_date": "YYYY-MM-DD", "completion_date": "YYYY-MM-DD", "milestones": [{"name": string, "due_date": "YYYY-MM-DD"}]},
  "fees": {"fee_type": one of "lump_sum" | "time_and_materials" | "cost_plus_fixed_fee" | "percent_of_construction", "fee_amount_usd": integer, "retainage_percent": number 0-10, "payment_due_days": integer 0-120},
  "insurance": {"professional_liability_usd": integer, "general_liability_usd": integer},
  "liability_cap_usd": integer or null,
  "risk_level": integer 0-4,
  "summary": string (the recital or cover paragraph, 2-4 sentences),
  "clauses": [{"heading": string, "text": string (1-4 sentences), "obligation": one of "advisory" | "standard" | "strict" | "absolute", "references": [standards or codes cited, may be empty]}]
}

`obligation` says how hard the clause binds the consultant: "advisory" (will advise or recommend), "standard" (performs to the professional standard of care), "strict" (specific measurable commitments) or "absolute" (guarantees, warranties of result, "shall ensure"). Use plain integers for money.
