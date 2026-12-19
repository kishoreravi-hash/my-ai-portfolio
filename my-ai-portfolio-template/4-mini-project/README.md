# AI Library Book Finder

A Streamlit app that searches a library CSV using natural-language requests. It uses **OpenAI GPT-OSS 20B through the Groq API** to interpret a request as JSON filters and to write short explanations for actual matching catalogue rows.

> This repository is a starter implementation. The app and tests were not run while creating the ZIP, as requested.

## Features

- Upload and preview a CSV using `st.file_uploader` and `st.dataframe`.
- Validate required columns and reject empty/invalid files.
- Convert a natural-language request into JSON (`subject`, `level`, `availability`) with Groq.
- Apply every filter and calculate every total using pandas.
- Show title, author, subject, level, shelf, availability, copies, and a one-line fit explanation.
- Mark every zero-copy record as **Reserve only**.
- If no rows match, suggest only related subject labels that already exist in the CSV (with a local fallback).
- Handle missing API keys, API errors, invalid model JSON, and empty results.
- Never ask the model to invent books or ISBNs.

## Dataset and problem statement

The problem is a small library catalogue discovery task: help readers find real books by subject, difficulty level, and current availability.

`data/sample_books.csv` is a synthetic demonstration dataset created for this project. It is not copied from a real library or external catalogue. Replace it with a permitted, non-confidential catalogue CSV when deploying.

Required CSV columns:

| Column | Meaning |
|---|---|
| `title` | Book title |
| `author` | Author name |
| `subject` | Catalogue subject |
| `level` | Reading / study level |
| `availability` | Source availability label |
| `copies` | Non-negative number of copies |
| `shelf` | Shelf or location label |

An optional `isbn` column is allowed, but the app does not generate or display ISBNs.

## AI workflow

1. The user uploads a CSV. Pandas validates and normalizes its columns.
2. The user enters a natural-language request.
3. The app sends the request plus the actual catalogue subject and level labels to Groq.
4. GPT-OSS returns JSON filters. The app validates the JSON and accepts only exact subject labels present in the catalogue.
5. Pandas applies subject, level, and availability filters. The LLM does not calculate counts or decide which rows exist.
6. Only matched rows and the request are sent to the model for one-line explanations.
7. If there are no matches, the model may suggest only subject labels supplied from the catalogue. Suggestions are validated against that list; a local fuzzy-match fallback is also catalogue-constrained.

### Model and API

- Provider: Groq API
- Model: `openai/gpt-oss-20b`
- Python SDK: `groq`
- The model identifier is documented by Groq: https://console.groq.com/docs/model/openai/gpt-oss-20b

## Run locally

Python 3.10+ is recommended.

```bash
# 1. Create and activate a virtual environment
python -m venv .venv

# Windows PowerShell
.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Create a local environment file
copy .env.example .env
# Edit .env and set GROQ_API_KEY to your own key.

# 4. Start the app (you run this explicitly)
streamlit run app.py
```

Upload `data/sample_books.csv` in the app.

## API key setup

### Local development

Copy `.env.example` to `.env` and set:

```dotenv
GROQ_API_KEY=your_real_key_here
```

`.env` is ignored by Git. Never commit it.

### Streamlit Community Cloud

1. Push this project to your GitHub repository.
2. Create a Streamlit Community Cloud app pointing to `app.py`.
3. In the app's settings, open **Secrets**.
4. Add:

```toml
GROQ_API_KEY = "your_real_key_here"
```

5. Deploy or reboot the app.

Do not put the key in `app.py`, README, screenshots, or GitHub.

## Tests

Test code is included in `tests/test_app.py`. It covers CSV validation, empty/malformed data, zero-copy reservation labels, exact subject matching, availability filtering, level filtering, combined filters, and nonexistent subjects.

The tests have **not** been executed in this deliverable. Run them yourself:

```bash
pytest -q
```

At least 10 manual test cases and five manual-filter verification rows are listed in `test-log.md`. Update that file with real pass/fail outcomes after you run the app. It also documents one prompt improvement and explicitly leaves its re-test result pending.

## Responsible AI and data safeguards

- The uploaded CSV is the authority for book titles, authors, shelves, and copy counts.
- The model receives only the catalogue labels needed for filter extraction, and only the matched book columns needed for explanations.
- Model-suggested subjects are accepted only if they exactly match a subject in the uploaded CSV.
- No result row is created by the model.
- Counts, totals, and filters are computed with pandas.
- Zero copies always display as `Reserve only`.
- Do not upload real personal, student, borrower, or confidential library data.
- Review all AI explanations before relying on them.

## GitHub and deployment checklist

- [ ] Create a GitHub repository and upload the project files.
- [ ] Keep `.env` and `.streamlit/secrets.toml` out of Git.
- [ ] Add the Groq key in Streamlit Community Cloud Secrets.
- [ ] Deploy `app.py` on Streamlit Community Cloud.
- [ ] Run `pytest -q` and complete the manual cases in `test-log.md`.
- [ ] Verify five searches against manual pandas/spreadsheet filtering.
- [ ] Record actual results and the prompt re-test outcome in `test-log.md`.
- [ ] Add your GitHub repository URL and live app URL below after deployment.

## Submission links

- GitHub repository: _Add your repository URL_
- Live Streamlit app: _Add your deployed app URL_
