# Test log

**Execution status: NOT RUN.** The project was generated without running the app or executing tests, as requested. Do not mark these cases as passed until you run them.

## Automated test suite

Run from the project root:

```bash
pip install -r requirements.txt
pytest -q
```

The test code is in `tests/test_app.py`.

## Required manual test inputs

| # | Input / scenario | Expected behaviour | Result |
|---:|---|---|---|
| 1 | `beginner database books available` | Database + Beginner + Available filters; only rows with copies > 0 | NOT RUN |
| 2 | `advanced networking books` | Networking + Advanced; availability unrestricted | NOT RUN |
| 3 | `show reserve-only database books` | Database records with zero copies; label Reserve only | NOT RUN |
| 4 | `databse` | No fabricated subject or books; show no match and catalogue-only related subjects | NOT RUN |
| 5 | `book on a subject that does not exist` | Empty result; no fabricated title/author/ISBN | NOT RUN |
| 6 | `beginner programming` | Programming + Beginner rows | NOT RUN |
| 7 | `any available book` | All rows with copies > 0 | NOT RUN |
| 8 | Upload an empty CSV | Clear empty-file error | NOT RUN |
| 9 | Upload CSV missing `shelf` | Clear missing-column error | NOT RUN |
| 10 | Upload CSV with non-numeric or negative copies | Clear validation error | NOT RUN |

## Five manual-filter verification checks

For each query, independently filter the sample CSV in a spreadsheet or with pandas and compare every returned title and copy count with the app.

| # | Search | Manual result | App result | Match? |
|---:|---|---|---|---|
| 1 | Database + Beginner + Available | Pending | Pending | NOT RUN |
| 2 | Networking + Advanced | Pending | Pending | NOT RUN |
| 3 | Reserve only | Pending | Pending | NOT RUN |
| 4 | Programming + Beginner | Pending | Pending | NOT RUN |
| 5 | All available books | Pending | Pending | NOT RUN |

## One prompt change and re-test

One improvement has been made in `prompts/request_to_filters.txt`: the model is explicitly instructed to use only exact catalogue subject labels and return `null` when it cannot safely map a subject. This is intended to prevent a misspelling such as `databse` from being silently converted into an unsupported subject.

**Re-test status: NOT RUN.** Since tests were not executed, there is no evidence yet that the change helped. Compare the old and revised prompt on the same 10 inputs, record the before/after outcomes here, and state honestly whether false matches decreased.

## Responsible AI checklist

- [ ] Confirm every displayed title and author exists in the uploaded CSV.
- [ ] Confirm zero-copy records are labelled `Reserve only`.
- [ ] Confirm no fake ISBNs or authors are generated (the app does not generate ISBNs).
- [ ] Confirm all totals and filters come from pandas.
- [ ] Confirm prompts contain only the minimal matched rows or catalogue subject/level lists needed.
- [ ] Confirm no personal or confidential data is used.
- [ ] Confirm API key is stored in Streamlit Secrets or local `.env`, never in source control.
