"""Automated tests for the deterministic CSV and pandas layer.

These tests are provided for the project owner to run locally.
They were NOT executed while preparing this project.
Run: pytest -q
"""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import apply_filters, validate_and_normalize_csv


@pytest.fixture
def sample():
    return pd.DataFrame([
        {"title": "SQL Basics", "author": "A. Author", "subject": "Database",
         "level": "Beginner", "availability": "Available", "copies": 2, "shelf": "B1"},
        {"title": "Database Design", "author": "B. Author", "subject": "Database",
         "level": "Advanced", "availability": "Unavailable", "copies": 0, "shelf": "B2"},
        {"title": "Python Intro", "author": "C. Author", "subject": "Programming",
         "level": "Beginner", "availability": "Available", "copies": 3, "shelf": "A1"},
    ])


def test_valid_csv_normalizes_columns(sample):
    frame, error = validate_and_normalize_csv(sample.rename(columns=str.upper))
    assert error is None
    assert frame is not None
    assert len(frame) == 3


def test_empty_csv_is_rejected():
    frame, error = validate_and_normalize_csv(pd.DataFrame())
    assert frame is None
    assert "empty" in error.lower()


def test_missing_required_column_is_rejected(sample):
    frame, error = validate_and_normalize_csv(sample.drop(columns=["shelf"]))
    assert frame is None
    assert "shelf" in error


def test_non_numeric_copies_is_rejected(sample):
    sample.loc[0, "copies"] = "many"
    frame, error = validate_and_normalize_csv(sample)
    assert frame is None
    assert "copies" in error


def test_negative_copies_is_rejected(sample):
    sample.loc[0, "copies"] = -1
    frame, error = validate_and_normalize_csv(sample)
    assert frame is None


def test_zero_copies_becomes_reserve_only(sample):
    frame, error = validate_and_normalize_csv(sample)
    assert error is None
    row = frame.loc[frame["title"] == "Database Design"].iloc[0]
    assert row["display_availability"] == "Reserve only"


def test_subject_filter_is_exact(sample):
    frame, _ = validate_and_normalize_csv(sample)
    result = apply_filters(frame, {"subject": "Database", "level": None, "availability": "any"})
    assert set(result["title"]) == {"SQL Basics", "Database Design"}


def test_level_filter_uses_pandas(sample):
    frame, _ = validate_and_normalize_csv(sample)
    result = apply_filters(frame, {"subject": None, "level": None, "availability": "any"},
                           selected_level="Beginner")
    assert set(result["title"]) == {"SQL Basics", "Python Intro"}


def test_available_filter_excludes_zero_copies(sample):
    frame, _ = validate_and_normalize_csv(sample)
    result = apply_filters(frame, {"subject": "Database", "level": None, "availability": "available"})
    assert list(result["title"]) == ["SQL Basics"]


def test_reserve_only_filter_returns_zero_copies(sample):
    frame, _ = validate_and_normalize_csv(sample)
    result = apply_filters(frame, {"subject": None, "level": None, "availability": "reserve only"})
    assert list(result["title"]) == ["Database Design"]


def test_nonexistent_subject_returns_no_rows(sample):
    frame, _ = validate_and_normalize_csv(sample)
    result = apply_filters(frame, {"subject": "Book That Does Not Exist", "level": None,
                                   "availability": "any"})
    assert result.empty


def test_combined_filters(sample):
    frame, _ = validate_and_normalize_csv(sample)
    result = apply_filters(frame, {"subject": "Database", "level": "Beginner",
                                   "availability": "available"})
    assert list(result["title"]) == ["SQL Basics"]
