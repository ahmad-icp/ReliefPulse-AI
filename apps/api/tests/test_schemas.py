import pytest
from pydantic import ValidationError

from app.schemas import ReportCreate

VALID = {
    "head_name": " Amina Khan ",
    "household_size": 5,
    "vulnerable_count": 1,
    "district": "Sindh",
    "locality": "Village One",
    "summary": "Flood water entered the family home.",
    "contact": {"name": "Amina", "phone": "+92 300 1234567"},
    "needs": [{"category": "Water", "description": "Clean drinking water"}],
}


def test_report_normalizes_text():
    report = ReportCreate.model_validate(VALID)
    assert report.head_name == "Amina Khan"


def test_report_requires_need():
    with pytest.raises(ValidationError):
        ReportCreate.model_validate({**VALID, "needs": []})


def test_report_rejects_invalid_phone():
    with pytest.raises(ValidationError):
        ReportCreate.model_validate({**VALID, "contact": {"name": "Amina", "phone": "not-a-phone"}})
