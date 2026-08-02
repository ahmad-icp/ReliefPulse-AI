from app.core.errors import DomainError
from app.models import AssignmentStatus, CaseStatus

ASSIGNMENT_TRANSITIONS = {
    AssignmentStatus.ASSIGNED: {AssignmentStatus.IN_PROGRESS, AssignmentStatus.REASSIGNMENT_NEEDED},
    AssignmentStatus.IN_PROGRESS: {
        AssignmentStatus.DELIVERED,
        AssignmentStatus.REASSIGNMENT_NEEDED,
    },
    AssignmentStatus.DELIVERED: {AssignmentStatus.CLOSED},
    AssignmentStatus.REASSIGNMENT_NEEDED: set(),
    AssignmentStatus.CLOSED: set(),
}

CASE_STATUS_FOR_ASSIGNMENT = {
    AssignmentStatus.IN_PROGRESS: CaseStatus.IN_PROGRESS,
    AssignmentStatus.DELIVERED: CaseStatus.DELIVERED,
    AssignmentStatus.CLOSED: CaseStatus.CLOSED,
    AssignmentStatus.REASSIGNMENT_NEEDED: CaseStatus.REASSIGNMENT_NEEDED,
}


def ensure_assignment_transition(current: AssignmentStatus, target: AssignmentStatus) -> None:
    if target not in ASSIGNMENT_TRANSITIONS[current]:
        raise DomainError(
            "INVALID_ASSIGNMENT_TRANSITION",
            f"Cannot transition from {current.value} to {target.value}",
            409,
        )
