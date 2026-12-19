# Prompt versions

- `request_to_filters.txt`: natural-language request → JSON filters.
- `fit_reasons.txt`: one-line explanation for each matched catalogue row.
- `related_subjects.txt`: related subjects constrained to the uploaded catalogue.

## One prompt improvement included

The filter prompt explicitly says to return `null` when a subject is not an exact catalogue label, instead of guessing a near-match. This is intended to reduce false matches for misspellings such as `databse`.

The project has **not** been tested here, by request. Run the test suite and the manual `databse` case yourself before claiming the prompt change improved results. Compare the original and revised prompt on the same inputs and record the outcome in `test-log.md`.
