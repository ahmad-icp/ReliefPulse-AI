import pytest

from app.core.errors import DomainError
from app.dispatch.state_machine import ensure_assignment_transition
from app.models import AssignmentStatus


@pytest.mark.parametrize(
    "current,target",
    [
        (AssignmentStatus.ASSIGNED, AssignmentStatus.IN_PROGRESS),
        (AssignmentStatus.IN_PROGRESS, AssignmentStatus.DELIVERED),
        (AssignmentStatus.DELIVERED, AssignmentStatus.CLOSED),
        (AssignmentStatus.ASSIGNED, AssignmentStatus.REASSIGNMENT_NEEDED),
    ],
)
def test_legal_assignment_transitions(current, target):
    ensure_assignment_transition(current, target)


def test_delivery_cannot_skip_in_progress():
    with pytest.raises(DomainError) as error:
        ensure_assignment_transition(AssignmentStatus.ASSIGNED, AssignmentStatus.DELIVERED)
    assert error.value.code == "INVALID_ASSIGNMENT_TRANSITION"
