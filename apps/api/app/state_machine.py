from app.core.errors import DomainError
from app.models import CaseStatus

TRANSITIONS: dict[CaseStatus, frozenset[CaseStatus]] = {
    CaseStatus.RECEIVED: frozenset({CaseStatus.NEEDS_REVIEW, CaseStatus.CANCELLED}),
    CaseStatus.NEEDS_REVIEW: frozenset(
        {CaseStatus.VERIFIED, CaseStatus.POSSIBLE_DUPLICATE, CaseStatus.CANCELLED}
    ),
    CaseStatus.POSSIBLE_DUPLICATE: frozenset({CaseStatus.NEEDS_REVIEW, CaseStatus.CANCELLED}),
    CaseStatus.VERIFIED: frozenset(
        {CaseStatus.MATCHED, CaseStatus.WAITLISTED, CaseStatus.CANCELLED}
    ),
    CaseStatus.WAITLISTED: frozenset({CaseStatus.MATCHED, CaseStatus.CANCELLED}),
    CaseStatus.MATCHED: frozenset(
        {CaseStatus.ASSIGNED, CaseStatus.WAITLISTED, CaseStatus.CANCELLED}
    ),
    CaseStatus.ASSIGNED: frozenset(
        {CaseStatus.IN_PROGRESS, CaseStatus.REASSIGNMENT_NEEDED, CaseStatus.CANCELLED}
    ),
    CaseStatus.REASSIGNMENT_NEEDED: frozenset({CaseStatus.MATCHED, CaseStatus.CANCELLED}),
    CaseStatus.IN_PROGRESS: frozenset({CaseStatus.DELIVERED, CaseStatus.REASSIGNMENT_NEEDED}),
    CaseStatus.DELIVERED: frozenset({CaseStatus.CLOSED}),
    CaseStatus.CLOSED: frozenset(),
    CaseStatus.CANCELLED: frozenset(),
}


def ensure_transition(current: CaseStatus, target: CaseStatus) -> None:
    if target not in TRANSITIONS[current]:
        raise DomainError(
            "INVALID_CASE_TRANSITION",
            f"Cannot transition from {current.value} to {target.value}",
            409,
        )
