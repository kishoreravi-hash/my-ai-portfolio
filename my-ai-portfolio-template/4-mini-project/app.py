from __future__ import annotations

import difflib
import json
import os
import re
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

st.set_page_config(page_title="AI Library Book Finder", page_icon="📚", layout="wide")

MODEL_NAME = "openai/gpt-oss-20b"
REQUIRED_COLUMNS = {
    "title", "author", "subject", "level", "availability", "copies", "shelf"
}
PROMPT_DIR = Path(__file__).parent / "prompts"


def get_api_key() -> str | None:
    """Read the key from Streamlit secrets first, then the local .env file."""
    try:
        secret_value = st.secrets.get("GROQ_API_KEY")
    except Exception:
        secret_value = None
    return secret_value or os.getenv("GROQ_API_KEY")


def validate_and_normalize_csv(frame: pd.DataFrame) -> tuple[pd.DataFrame | None, str | None]:
    if frame is None or frame.empty:
        return None, "The uploaded CSV is empty. Please upload a CSV containing book records."

    normalized = frame.copy()
    normalized.columns = [str(col).strip().lower() for col in normalized.columns]
    missing = sorted(REQUIRED_COLUMNS - set(normalized.columns))
    if missing:
        return None, "Missing required column(s): " + ", ".join(missing)

    for col in ["title", "author", "subject", "level", "availability", "shelf"]:
        normalized[col] = normalized[col].fillna("").astype(str).str.strip()

    normalized["copies"] = pd.to_numeric(normalized["copies"], errors="coerce")
    if normalized["copies"].isna().any() or (normalized["copies"] < 0).any():
        return None, "The 'copies' column must contain non-negative numbers in every row."

    normalized["copies"] = normalized["copies"].astype(int)
    normalized["subject_norm"] = normalized["subject"].str.casefold()
    normalized["level_norm"] = normalized["level"].str.casefold()
    normalized["availability_norm"] = normalized["availability"].str.casefold()

    if (normalized["title"] == "").any():
        return None, "Every book row must have a title."
    if (normalized["author"] == "").any():
        return None, "Every book row must have an author."

    # Copies are the source of truth for availability. Do not trust contradictory labels.
    normalized["display_availability"] = normalized["availability"].str.strip()
    normalized.loc[normalized["copies"] == 0, "display_availability"] = "Reserve only"
    normalized.loc[
        (normalized["copies"] > 0) & normalized["availability_norm"].isin(
            ["available", "in stock", "yes", "true"]
        ),
        "display_availability"
    ] = "Available"
    return normalized, None


def _extract_json(text: str) -> dict[str, Any]:
    """Parse JSON only; tolerate a single surrounding markdown code fence."""
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict):
        raise ValueError("AI response was not a JSON object.")
    return parsed


def parse_request_with_ai(client: Groq, user_request: str, subjects: list[str], levels: list[str]) -> dict[str, Any]:
    prompt = (PROMPT_DIR / "request_to_filters.txt").read_text(encoding="utf-8")
    payload = {
        "user_request": user_request,
        "available_subjects": subjects,
        "available_levels": levels,
    }
    response = client.chat.completions.create(
        model=MODEL_NAME,
        temperature=0,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": prompt},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ],
    )
    result = _extract_json(response.choices[0].message.content or "")
    if not {"subject", "level", "availability"}.issubset(result):
        raise ValueError("AI filter JSON is missing required keys.")
    for key in ("subject", "level", "availability"):
        if result[key] is not None and not isinstance(result[key], str):
            raise ValueError(f"AI returned an invalid {key} filter.")
    result["subject"] = result["subject"].strip() if result["subject"] else None
    result["level"] = result["level"].strip() if result["level"] else None
    result["availability"] = result["availability"].strip().lower() if result["availability"] else "any"
    if result["availability"] not in {"any", "available", "reserve only"}:
        result["availability"] = "any"
    return result


def apply_filters(
    frame: pd.DataFrame,
    filters: dict[str, Any],
    selected_level: str = "All levels",
    selected_availability: str = "Any availability",
) -> pd.DataFrame:
    """All actual filtering is deterministic pandas logic, never delegated to the LLM."""
    result = frame.copy()
    subject = filters.get("subject")
    level = filters.get("level")

    if subject:
        result = result[result["subject_norm"] == subject.casefold()]
    if level:
        result = result[result["level_norm"] == level.casefold()]
    if selected_level != "All levels":
        result = result[result["level_norm"] == selected_level.casefold()]

    availability = filters.get("availability", "any")
    if selected_availability == "Available":
        availability = "available"
    elif selected_availability == "Reserve only":
        availability = "reserve only"

    if availability == "available":
        result = result[result["copies"] > 0]
    elif availability == "reserve only":
        result = result[result["copies"] == 0]
    return result.copy()


def make_fit_reasons(client: Groq, request: str, rows: pd.DataFrame) -> dict[str, str]:
    """Ask for short explanations using only the matched catalogue rows."""
    if rows.empty:
        return {}
    prompt = (PROMPT_DIR / "fit_reasons.txt").read_text(encoding="utf-8")
    safe_rows = rows[["title", "author", "subject", "level", "shelf", "copies", "display_availability"]]
    payload = {
        "request": request,
        "matched_books": safe_rows.to_dict(orient="records"),
    }
    response = client.chat.completions.create(
        model=MODEL_NAME,
        temperature=0,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": prompt},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ],
    )
    parsed = _extract_json(response.choices[0].message.content or "")
    reasons = parsed.get("reasons")
    if not isinstance(reasons, dict):
        raise ValueError("AI fit-reason output must contain a 'reasons' object.")
    valid_titles = set(safe_rows["title"].tolist())
    # Ignore any title not present in the actual matched CSV rows.
    return {
        title: str(reason).strip()[:240]
        for title, reason in reasons.items()
        if title in valid_titles and isinstance(reason, str) and reason.strip()
    }


def suggest_related_subjects(client: Groq, request: str, subjects: list[str]) -> list[str]:
    """AI may recommend only subject labels that already exist in the catalogue."""
    if not subjects:
        return []
    prompt = (PROMPT_DIR / "related_subjects.txt").read_text(encoding="utf-8")
    payload = {"request": request, "catalogue_subjects": subjects}
    response = client.chat.completions.create(
        model=MODEL_NAME,
        temperature=0,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": prompt},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ],
    )
    parsed = _extract_json(response.choices[0].message.content or "")
    suggestions = parsed.get("subjects", [])
    if not isinstance(suggestions, list):
        raise ValueError("AI related-subject output must contain a list.")
    allowed = {s.casefold(): s for s in subjects}
    result = []
    for item in suggestions:
        if isinstance(item, str) and item.casefold() in allowed:
            canonical = allowed[item.casefold()]
            if canonical not in result:
                result.append(canonical)
    return result[:4]


def local_subject_fallback(request: str, subjects: list[str]) -> list[str]:
    """Safe fallback: return close catalogue labels only, never invent subject names."""
    tokens = re.findall(r"[a-zA-Z]{4,}", request.casefold())
    candidates = []
    for subject in subjects:
        score = max(
            [difflib.SequenceMatcher(None, token, subject.casefold()).ratio() for token in tokens]
            or [0]
        )
        if score >= 0.55:
            candidates.append((score, subject))
    candidates.sort(reverse=True)
    return [subject for _, subject in candidates[:3]]


def build_groq_client(api_key: str) -> Groq:
    return Groq(api_key=api_key)


def main() -> None:
    st.title("📚 AI Library Book Finder")
    st.caption("Search your uploaded library catalogue using natural language. Catalogue data remains the source of truth.")

    uploaded = st.file_uploader("Upload your library CSV", type=["csv"])
    if uploaded is None:
        st.info("Upload a CSV to begin. You can try the sample file at `data/sample_books.csv`.")
        st.stop()

    try:
        raw = pd.read_csv(uploaded)
    except Exception as exc:
        st.error(f"Could not read this CSV: {exc}")
        st.stop()

    st.subheader("CSV preview")
    st.dataframe(raw.head(20), use_container_width=True)

    catalogue, error = validate_and_normalize_csv(raw)
    if error:
        st.error(error)
        st.stop()

    assert catalogue is not None
    st.success(f"Loaded {len(catalogue)} book record(s).")
    subjects = sorted(catalogue["subject"].dropna().unique().tolist())
    levels = sorted(catalogue["level"].dropna().unique().tolist())

    with st.sidebar:
        st.header("Catalogue filters")
        selected_level = st.selectbox("Level", ["All levels"] + levels)
        selected_availability = st.selectbox(
            "Availability", ["Any availability", "Available", "Reserve only"]
        )
        st.caption(f"Model: `{MODEL_NAME}`")

    request = st.text_input(
        "What would you like to read?",
        placeholder="e.g. beginner books about databases that are available now",
    )
    search_clicked = st.button("Find books", type="primary", disabled=not bool(request.strip()))

    if not search_clicked:
        st.stop()

    api_key = get_api_key()
    if not api_key:
        st.error("Groq API key not found. Add GROQ_API_KEY to .env locally or Streamlit Community Cloud → App settings → Secrets.")
        st.stop()

    client = build_groq_client(api_key)
    with st.spinner("Converting your request into catalogue filters..."):
        try:
            filters = parse_request_with_ai(client, request, subjects, levels)
        except Exception as exc:
            st.error(f"Could not interpret the request with the AI service: {exc}")
            st.stop()

    st.subheader("Interpreted search filters")
    st.json(filters)

    # Only exact catalogue labels are accepted from the model.
    if filters.get("subject"):
        exact_subjects = {s.casefold(): s for s in subjects}
        if filters["subject"].casefold() not in exact_subjects:
            st.warning(f"The requested subject '{filters['subject']}' is not an exact catalogue subject. No books were substituted.")
            filtered = catalogue.iloc[0:0].copy()
        else:
            filters["subject"] = exact_subjects[filters["subject"].casefold()]
            filtered = apply_filters(catalogue, filters, selected_level, selected_availability)
    else:
        filtered = apply_filters(catalogue, filters, selected_level, selected_availability)

    st.subheader("Search results")
    if filtered.empty:
        st.warning("No matching books were found in this CSV. No books have been invented.")
        try:
            related = suggest_related_subjects(client, request, subjects)
        except Exception:
            related = local_subject_fallback(request, subjects)
        if not related:
            related = local_subject_fallback(request, subjects)
        if related:
            st.write("Related subjects available in this catalogue:")
            st.write(", ".join(related))
        else:
            st.info("No close related subjects were found in the uploaded catalogue.")
        st.stop()

    try:
        reasons = make_fit_reasons(client, request, filtered)
    except Exception as exc:
        st.warning(f"AI explanations are unavailable ({exc}). Showing verified catalogue results without AI reasons.")
        reasons = {}

    display = filtered[["title", "author", "subject", "level", "shelf", "display_availability", "copies"]].copy()
    display = display.rename(columns={
        "display_availability": "availability",
        "copies": "copies"
    })
    display["why_it_fits"] = display["title"].map(reasons).fillna(
        "Matches the selected catalogue filters; verify the book details above."
    )
    display.loc[display["copies"] == 0, "availability"] = "Reserve only"
    st.dataframe(display, use_container_width=True, hide_index=True)

    # Totals are calculated with pandas, not generated by the model.
    c1, c2, c3 = st.columns(3)
    c1.metric("Matching titles", int(filtered["title"].nunique()))
    c2.metric("Copies available", int(filtered["copies"].sum()))
    c3.metric("Reserve only", int((filtered["copies"] == 0).sum()))

    st.caption("Availability and counts are calculated from the uploaded CSV. AI text is explanatory only.")


if __name__ == "__main__":
    main()
