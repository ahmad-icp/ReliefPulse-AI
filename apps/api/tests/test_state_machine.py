import pytest

from app.core.errors import DomainError
from app.models import CaseStatus
from app.state_machine import ensure_transition


@pytest.mark.parametrize(
    "current,target",
    [
        (CaseStatus.NEEDS_REVIEW, CaseStatus.VERIFIED),
        (CaseStatus.VERIFIED, CaseStatus.MATCHED),
        (CaseStatus.DELIVERED, CaseStatus.CLOSED),
        (CaseStatus.REASSIGNMENT_NEEDED, CaseStatus.MATCHED),
    ],
)
def test_legal_transition(current, target):
    ensure_transition(current, target)


@pytest.mark.parametrize(
    "current,target",
    [
        (CaseStatus.NEEDS_REVIEW, CaseStatus.DELIVERED),
        (CaseStatus.CLOSED, CaseStatus.RECEIVED),
        (CaseStatus.VERIFIED, CaseStatus.IN_PROGRESS),
    ],
)
def test_illegal_transition(current, target):
    with pytest.raises(DomainError) as error:
        ensure_transition(current, target)
    assert error.value.code == "INVALID_CASE_TRANSITION"
