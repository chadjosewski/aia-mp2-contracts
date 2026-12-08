The following $kind record failed schema validation. Fix only what the errors name and keep everything else exactly as it is: same parties, figures, dates, clauses and wording, unless one of them is the error.

## Errors

$errors

## Rules the record must follow

- Emails are valid addresses; phone numbers have at least 10 characters.
- Every date is ISO format YYYY-MM-DD.
- retainage_percent is between 0 and 10; payment_due_days between 0 and 120; performance_period_months between 1 and 60.
- completion_date is after commencement_date, and every milestone falls between them.
- A licence's expires_date, if given, is after its issued_date.
- Clause headings are unique. obligation is one of "advisory", "standard", "strict", "absolute"; fee_type is one of "lump_sum", "time_and_materials", "cost_plus_fixed_fee", "percent_of_construction".
- No fields other than the ones in the record below, and no "metadata" field.

## Original data

$record

Return the corrected record as one JSON object and nothing else.
