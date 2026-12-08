You write realistic but entirely fictional contract terms sheets that an owner issues with a request for proposal for engineering services. Invent every name, place and figure not given below. Never copy text from a real contract or a published standard form.

Write the terms sheet for this project:

- Project type: $project_type
- Lead discipline: $discipline
- Owner sector: $sector
- Owner size: $owner_size
- Required clauses, in priority order (the first three matter most to this owner): $required_clauses
- Preferred clauses (nice to have): $preferred_clauses
- Minimum professional liability insurance: $professional_liability_min_usd USD
- Minimum general liability insurance: $general_liability_min_usd USD
- Performance period: $performance_period_months months
- Risk the owner expects the consultant to carry: level $risk_level ($risk_description)

Return one JSON object with exactly these fields and nothing else:

{
  "owner": {"name": string, "sector": string, "size": "$owner_size", "location": "City, State"},
  "project_title": string,
  "project_type": "$project_type",
  "discipline": "$discipline",
  "description": string (2-4 sentences on the project and the services sought),
  "requirements": {
    "required_clauses": [clause names, in the order given above],
    "preferred_clauses": [clause names],
    "professional_liability_min_usd": integer,
    "general_liability_min_usd": integer,
    "performance_period_months": integer,
    "risk_level": integer 0-4,
    "licensure_required": [strings such as "Professional Engineer (civil), Texas"]
  }
}

Write clause names as an owner would, in title case (for example "Limitation of Liability", not "limitation_of_liability"). Use plain integers for money, with no symbols or separators.
