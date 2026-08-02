import base64
import hmac
import json
import secrets
from datetime import datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, Query
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import DomainError
from app.core.security import create_token, verify_password
from app.dependencies import Coordinator, OperationsUser, Session
from app.dispatch import ResourceOption, rank_resources
from app.dispatch.state_machine import CASE_STATUS_FOR_ASSIGNMENT, ensure_assignment_transition
from app.duplicates import DuplicateFeatures, contact_fingerprint, score_duplicate
from app.models import (
    Assessment,
    Assignment,
    AssignmentEvent,
    AssignmentStatus,
    AuditLog,
    Case,
    CaseStatus,
    CaseStatusEvent,
    Contact,
    DuplicateCandidate,
    DuplicateDecision,
    FieldTeam,
    Household,
    InventoryItem,
    InventoryTransaction,
    Need,
    OutboxEvent,
    Priority,
    ReliefCenter,
    Report,
    ReportSource,
    ServiceCapability,
    TeamStatus,
    TriggeredRule,
    User,
)
from app.schemas import (
    AssignmentCreate,
    AssignmentStatusRequest,
    AssignmentView,
    CaseDetail,
    CaseList,
    CasePatch,
    CaseSummary,
    DuplicateCandidateView,
    DuplicateDecisionRequest,
    DuplicateDecisionResponse,
    DuplicateEvidence,
    LoginRequest,
    MatchRecommendation,
    PriorityOverrideRequest,
    PublicStatus,
    ReportCreate,
    ReportCreated,
    ResourceAvailability,
    TimelineEvent,
    TokenResponse,
    TriageRuleView,
    TriageView,
    VerifyRequest,
)
from app.state_machine import ensure_transition
from app.triage import TriageFacts, evaluate_triage

router = APIRouter()


def tracking_code() -> str:
    return f"RP-{secrets.token_hex(4).upper()}"


def summary(case: Case, report: Report, household: Household) -> CaseSummary:
    return CaseSummary(
        id=case.id,
        tracking_code=report.tracking_code,
        status=case.status,
        priority=case.priority,
        district=household.district,
        locality=household.locality,
        household_size=household.household_size,
        summary=report.summary,
        version=case.version,
        created_at=case.created_at,
    )


async def load_case(
    session: AsyncSession, case_id: UUID
) -> tuple[Case, Report, Household, Contact]:
    case = await session.scalar(select(Case).where(Case.id == case_id))
    if case is None:
        raise DomainError("CASE_NOT_FOUND", "Case was not found", 404)
    report = await session.get(Report, case.report_id)
    household = await session.get(Household, report.household_id) if report else None
    contact = (
        await session.scalar(select(Contact).where(Contact.household_id == report.household_id))
        if report
        else None
    )
    if report is None or household is None or contact is None:
        raise DomainError("CASE_DATA_INCOMPLETE", "Case data is incomplete", 500)
    return case, report, household, contact


async def detect_candidates(
    session: AsyncSession, case: Case, report: Report, household: Household, contact: Contact
) -> None:
    """Persist explainable candidates for human review; never merge or reject cases."""
    cutoff = report.created_at - timedelta(days=7)
    other_reports = list(
        (
            await session.scalars(
                select(Report).where(Report.id != report.id, Report.created_at >= cutoff)
            )
        ).all()
    )
    fingerprint = contact_fingerprint(contact.phone, get_settings().secret_key)
    found_candidate = False
    for other_report in other_reports:
        other_household = await session.get(Household, other_report.household_id)
        other_contact = await session.scalar(
            select(Contact).where(Contact.household_id == other_report.household_id)
        )
        other_case = await session.scalar(select(Case).where(Case.report_id == other_report.id))
        if other_household is None or other_contact is None or other_case is None:
            continue
        phone_match = hmac.compare_digest(
            fingerprint, contact_fingerprint(other_contact.phone, get_settings().secret_key)
        )
        same_district = household.district.casefold() == other_household.district.casefold()
        if not phone_match and not same_district:
            continue
        score = score_duplicate(
            DuplicateFeatures(
                phone_match=phone_match,
                same_district=same_district,
                same_locality=household.locality.casefold() == other_household.locality.casefold(),
                name_a=household.head_name,
                name_b=other_household.head_name,
                household_size_a=household.household_size,
                household_size_b=other_household.household_size,
                summary_a=report.summary,
                summary_b=other_report.summary,
                hours_apart=abs((report.created_at - other_report.created_at).total_seconds())
                / 3600,
            )
        )
        if score.total < 0.35:
            continue
        session.add(
            DuplicateCandidate(
                case_id=case.id,
                candidate_case_id=other_case.id,
                score=score.total,
                phone_score=score.phone_score,
                location_score=score.location_score,
                name_score=score.name_score,
                household_score=score.household_score,
                time_score=score.time_score,
                needs_score=score.needs_score,
            )
        )
        found_candidate = True
    if found_candidate:
        previous = case.status
        ensure_transition(previous, CaseStatus.POSSIBLE_DUPLICATE)
        case.status = CaseStatus.POSSIBLE_DUPLICATE
        case.version += 1
        session.add(
            CaseStatusEvent(
                case_id=case.id,
                from_status=previous,
                to_status=case.status,
                reason="One or more possible duplicate reports require coordinator review",
            )
        )


async def assess_case(
    session: AsyncSession, case: Case, report: Report, household: Household, actor_id: UUID
) -> Assessment:
    needs = list((await session.scalars(select(Need).where(Need.case_id == case.id))).all())
    result = evaluate_triage(
        TriageFacts(
            summary=report.summary,
            needs=tuple(f"{need.category} {need.description}" for need in needs),
            vulnerable_count=household.vulnerable_count,
        )
    )
    assessment = Assessment(
        case_id=case.id,
        priority=result.priority,
        assessor_id=actor_id,
        rationale="Deterministic recommendation from recorded case facts",
    )
    session.add(assessment)
    await session.flush()
    session.add_all(
        [
            TriggeredRule(
                assessment_id=assessment.id, rule_code=rule.code, explanation=rule.explanation
            )
            for rule in result.rules
        ]
    )
    case.priority = result.priority
    return assessment


@router.get("/health/live")
async def live() -> dict[str, str]:
    return {"status": "alive"}


@router.get("/health/ready")
async def ready(session: Session) -> dict[str, str]:
    try:
        await session.execute(text("SELECT 1"))
    except Exception as exc:
        raise DomainError("DEPENDENCY_UNAVAILABLE", "Database is unavailable", 503, True) from exc
    return {"status": "ready", "database": "available"}


@router.post("/auth/login", response_model=TokenResponse)
async def login(payload: LoginRequest, session: Session) -> TokenResponse:
    user = await session.scalar(select(User).where(User.email == payload.email.lower().strip()))
    if (
        user is None
        or not verify_password(payload.password, user.password_hash)
        or not user.is_active
    ):
        raise DomainError("INVALID_CREDENTIALS", "Email or password is incorrect", 401)
    return TokenResponse(access_token=create_token(user.id, [role.name for role in user.roles]))


@router.post("/reports", response_model=ReportCreated, status_code=201)
async def create_report(
    payload: ReportCreate,
    session: Session,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128)],
) -> ReportCreated:
    existing = await session.scalar(select(Report).where(Report.idempotency_key == idempotency_key))
    if existing:
        case = await session.scalar(select(Case).where(Case.report_id == existing.id))
        return ReportCreated(
            report_id=existing.id,
            case_id=case.id,
            tracking_code=existing.tracking_code,
            status=case.status,
            created_at=existing.created_at,
        )
    source = await session.scalar(select(ReportSource).where(ReportSource.code == payload.source))
    if source is None:
        source = ReportSource(code=payload.source, label=payload.source.replace("_", " ").title())
        session.add(source)
        await session.flush()
    household = Household(
        head_name=payload.head_name,
        household_size=payload.household_size,
        vulnerable_count=payload.vulnerable_count,
        district=payload.district,
        locality=payload.locality,
        landmark=payload.landmark,
    )
    session.add(household)
    await session.flush()
    contact = Contact(household_id=household.id, **payload.contact.model_dump())
    session.add(contact)
    report = Report(
        household_id=household.id,
        source_id=source.id,
        tracking_code=tracking_code(),
        idempotency_key=idempotency_key,
        summary=payload.summary,
        locale=payload.locale,
    )
    session.add(report)
    await session.flush()
    case = Case(report_id=report.id, status=CaseStatus.NEEDS_REVIEW, priority=Priority.P2)
    session.add(case)
    await session.flush()
    session.add_all([Need(case_id=case.id, **need.model_dump()) for need in payload.needs])
    session.add(
        CaseStatusEvent(
            case_id=case.id,
            from_status=None,
            to_status=case.status,
            reason="Structured report received",
        )
    )
    session.add(
        AuditLog(
            action="REPORT_CREATED",
            entity_type="case",
            entity_id=case.id,
            detail="Public or assisted structured intake created",
        )
    )
    session.add(
        OutboxEvent(
            topic="case.created",
            aggregate_id=case.id,
            payload=json.dumps({"case_id": str(case.id)}),
        )
    )
    await detect_candidates(session, case, report, household, contact)
    await session.commit()
    return ReportCreated(
        report_id=report.id,
        case_id=case.id,
        tracking_code=report.tracking_code,
        status=case.status,
        created_at=report.created_at,
    )


@router.get("/reports/{code}/status", response_model=PublicStatus)
async def public_status(code: str, session: Session) -> PublicStatus:
    report = await session.scalar(
        select(Report).where(Report.tracking_code == code.upper().strip())
    )
    if report is None:
        raise DomainError("TRACKING_CODE_NOT_FOUND", "Tracking code was not found", 404)
    case = await session.scalar(select(Case).where(Case.report_id == report.id))
    messages = {
        CaseStatus.NEEDS_REVIEW: "Your report is awaiting review.",
        CaseStatus.VERIFIED: "Your request has been verified.",
    }
    return PublicStatus(
        tracking_code=report.tracking_code,
        status=case.status,
        last_updated=case.updated_at,
        message=messages.get(case.status, "Your request is being processed."),
    )


@router.get("/cases", response_model=CaseList)
async def list_cases(
    _: Coordinator,
    session: Session,
    status: CaseStatus | None = None,
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> CaseList:
    query = select(Case).order_by(Case.created_at.desc(), Case.id.desc()).limit(limit + 1)
    if status:
        query = query.where(Case.status == status)
    if cursor:
        try:
            created_raw, id_raw = base64.urlsafe_b64decode(cursor.encode()).decode().split("|")
            created, item_id = datetime.fromisoformat(created_raw), UUID(id_raw)
        except (ValueError, TypeError) as exc:
            raise DomainError("INVALID_CURSOR", "Pagination cursor is invalid", 400) from exc
        query = query.where(
            (Case.created_at < created) | ((Case.created_at == created) & (Case.id < item_id))
        )
    rows = list((await session.scalars(query)).all())
    has_more = len(rows) > limit
    rows = rows[:limit]
    items = []
    for case in rows:
        report = await session.get(Report, case.report_id)
        household = await session.get(Household, report.household_id)
        items.append(summary(case, report, household))
    next_cursor = None
    if has_more and rows:
        next_cursor = base64.urlsafe_b64encode(
            f"{rows[-1].created_at.isoformat()}|{rows[-1].id}".encode()
        ).decode()
    return CaseList(items=items, next_cursor=next_cursor)


@router.get("/cases/{case_id}", response_model=CaseDetail)
async def case_detail(case_id: UUID, _: Coordinator, session: Session) -> CaseDetail:
    case, report, household, contact = await load_case(session, case_id)
    needs = list((await session.scalars(select(Need).where(Need.case_id == case.id))).all())
    await session.merge(
        AuditLog(
            action="SENSITIVE_CASE_READ",
            entity_type="case",
            entity_id=case.id,
            detail="Authorized coordinator read",
        )
    )
    await session.commit()
    return CaseDetail(
        **summary(case, report, household).model_dump(),
        head_name=household.head_name,
        vulnerable_count=household.vulnerable_count,
        landmark=household.landmark,
        contact_name=contact.name,
        contact_phone=contact.phone,
        preferred_language=contact.preferred_language,
        coordinator_notes=case.coordinator_notes,
        needs=needs,
    )


@router.patch("/cases/{case_id}", response_model=CaseDetail)
async def patch_case(
    case_id: UUID, payload: CasePatch, user: Coordinator, session: Session
) -> CaseDetail:
    case, report, household, contact = await load_case(session, case_id)
    if case.version != payload.version:
        raise DomainError(
            "VERSION_CONFLICT", "Case was changed by another user; reload and retry", 409
        )
    changes = payload.model_dump(exclude_unset=True, exclude={"version"})
    for key in (
        "head_name",
        "household_size",
        "vulnerable_count",
        "district",
        "locality",
        "landmark",
    ):
        if key in changes:
            setattr(household, key, changes.pop(key))
    if "summary" in changes:
        report.summary = changes.pop("summary")
    if "coordinator_notes" in changes:
        case.coordinator_notes = changes.pop("coordinator_notes")
    case.version += 1
    session.add(
        AuditLog(
            actor_id=user.id,
            action="CASE_UPDATED",
            entity_type="case",
            entity_id=case.id,
            detail="Coordinator corrected structured case fields",
        )
    )
    await session.commit()
    return await case_detail(case_id, user, session)


@router.post("/cases/{case_id}/verify", response_model=CaseSummary)
async def verify_case(
    case_id: UUID,
    payload: VerifyRequest,
    user: Coordinator,
    session: Session,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128)],
) -> CaseSummary:
    case, report, household, _ = await load_case(session, case_id)
    prior = await session.scalar(
        select(CaseStatusEvent).where(
            CaseStatusEvent.case_id == case.id, CaseStatusEvent.idempotency_key == idempotency_key
        )
    )
    if prior:
        return summary(case, report, household)
    if case.version != payload.version:
        raise DomainError(
            "VERSION_CONFLICT", "Case was changed by another user; reload and retry", 409
        )
    ensure_transition(case.status, CaseStatus.VERIFIED)
    previous = case.status
    await assess_case(session, case, report, household, user.id)
    case.status = CaseStatus.VERIFIED
    case.version += 1
    session.add(
        CaseStatusEvent(
            case_id=case.id,
            from_status=previous,
            to_status=case.status,
            reason=payload.reason,
            actor_id=user.id,
            idempotency_key=idempotency_key,
        )
    )
    session.add(
        AuditLog(
            actor_id=user.id,
            action="CASE_VERIFIED",
            entity_type="case",
            entity_id=case.id,
            detail=payload.reason,
        )
    )
    session.add(
        OutboxEvent(
            topic="case.verified",
            aggregate_id=case.id,
            payload=json.dumps({"case_id": str(case.id)}),
        )
    )
    await session.commit()
    return summary(case, report, household)


@router.get("/cases/{case_id}/timeline", response_model=list[TimelineEvent])
async def timeline(case_id: UUID, _: Coordinator, session: Session) -> list[CaseStatusEvent]:
    if await session.get(Case, case_id) is None:
        raise DomainError("CASE_NOT_FOUND", "Case was not found", 404)
    return list(
        (
            await session.scalars(
                select(CaseStatusEvent)
                .where(CaseStatusEvent.case_id == case_id)
                .order_by(CaseStatusEvent.created_at)
            )
        ).all()
    )


@router.get("/cases/{case_id}/duplicate-candidates", response_model=list[DuplicateCandidateView])
async def duplicate_candidates(
    case_id: UUID, _: Coordinator, session: Session
) -> list[DuplicateCandidateView]:
    await load_case(session, case_id)
    candidates = list(
        (
            await session.scalars(
                select(DuplicateCandidate)
                .where(DuplicateCandidate.case_id == case_id)
                .order_by(DuplicateCandidate.score.desc())
            )
        ).all()
    )
    result: list[DuplicateCandidateView] = []
    for candidate in candidates:
        other_case, other_report, other_household, _ = await load_case(
            session, candidate.candidate_case_id
        )
        decision = await session.scalar(
            select(DuplicateDecision).where(DuplicateDecision.candidate_id == candidate.id)
        )
        explanations: list[str] = []
        if float(candidate.phone_score):
            explanations.append("Same normalized contact number")
        if float(candidate.location_score) == 1:
            explanations.append("Same district and locality")
        elif float(candidate.location_score):
            explanations.append("Same district")
        if float(candidate.name_score) >= 0.8:
            explanations.append("Very similar household name")
        if float(candidate.household_score) >= 0.8:
            explanations.append("Similar household size")
        if float(candidate.time_score) >= 0.75:
            explanations.append("Reports received in a close time window")
        if float(candidate.needs_score) >= 0.5:
            explanations.append("Similar described needs")
        result.append(
            DuplicateCandidateView(
                id=candidate.id,
                score=float(candidate.score),
                decision=decision.decision if decision else None,
                evidence=DuplicateEvidence(
                    phone=float(candidate.phone_score),
                    location=float(candidate.location_score),
                    name=float(candidate.name_score),
                    household_size=float(candidate.household_score),
                    time_window=float(candidate.time_score),
                    described_needs=float(candidate.needs_score),
                    explanations=explanations,
                ),
                candidate=summary(other_case, other_report, other_household),
            )
        )
    return result


@router.post("/cases/{case_id}/duplicate-decision", response_model=DuplicateDecisionResponse)
async def decide_duplicate(
    case_id: UUID,
    payload: DuplicateDecisionRequest,
    user: Coordinator,
    session: Session,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128)],
) -> DuplicateDecisionResponse:
    case, _, _, _ = await load_case(session, case_id)
    candidate = await session.get(DuplicateCandidate, payload.candidate_id)
    if candidate is None or candidate.case_id != case_id:
        raise DomainError("DUPLICATE_CANDIDATE_NOT_FOUND", "Duplicate candidate was not found", 404)
    prior = await session.scalar(
        select(DuplicateDecision).where(DuplicateDecision.idempotency_key == idempotency_key)
    )
    if prior:
        prior_candidate = await session.get(DuplicateCandidate, prior.candidate_id)
        if prior_candidate is None or prior_candidate.case_id != case_id:
            raise DomainError(
                "IDEMPOTENCY_KEY_REUSED", "Idempotency key belongs to another operation", 409
            )
        if prior.candidate_id != payload.candidate_id or prior.decision != payload.decision:
            raise DomainError(
                "IDEMPOTENCY_KEY_REUSED",
                "Idempotency key was reused with a different duplicate decision",
                409,
            )
        return DuplicateDecisionResponse(
            candidate_id=prior.candidate_id,
            decision=prior.decision,
            case_status=case.status,
            case_version=case.version,
            decided_at=prior.created_at,
        )
    decided = await session.scalar(
        select(DuplicateDecision).where(DuplicateDecision.candidate_id == candidate.id)
    )
    if decided:
        raise DomainError("DUPLICATE_ALREADY_DECIDED", "This candidate already has a decision", 409)
    if case.version != payload.version:
        raise DomainError(
            "VERSION_CONFLICT", "Case was changed by another user; reload and retry", 409
        )
    decision = DuplicateDecision(
        candidate_id=candidate.id,
        decision=payload.decision,
        reason=payload.reason,
        decided_by=user.id,
        idempotency_key=idempotency_key,
    )
    session.add(decision)
    await session.flush()
    candidate_ids = set(
        (
            await session.scalars(
                select(DuplicateCandidate.id).where(DuplicateCandidate.case_id == case_id)
            )
        ).all()
    )
    decided_ids = set(
        (
            await session.scalars(
                select(DuplicateDecision.candidate_id).where(
                    DuplicateDecision.candidate_id.in_(candidate_ids)
                )
            )
        ).all()
    )
    if case.status == CaseStatus.POSSIBLE_DUPLICATE and candidate_ids <= decided_ids:
        previous = case.status
        ensure_transition(previous, CaseStatus.NEEDS_REVIEW)
        case.status = CaseStatus.NEEDS_REVIEW
        case.version += 1
        session.add(
            CaseStatusEvent(
                case_id=case.id,
                from_status=previous,
                to_status=case.status,
                reason=f"Duplicate candidate {payload.decision.value.lower()}: {payload.reason}",
                actor_id=user.id,
            )
        )
    session.add(
        AuditLog(
            actor_id=user.id,
            action=f"DUPLICATE_{payload.decision.value}",
            entity_type="duplicate_candidate",
            entity_id=candidate.id,
            detail=payload.reason,
        )
    )
    await session.commit()
    return DuplicateDecisionResponse(
        candidate_id=candidate.id,
        decision=decision.decision,
        case_status=case.status,
        case_version=case.version,
        decided_at=decision.created_at,
    )


@router.get("/cases/{case_id}/triage", response_model=TriageView)
async def case_triage(case_id: UUID, _: Coordinator, session: Session) -> TriageView:
    case, _, _, _ = await load_case(session, case_id)
    assessment = await session.scalar(
        select(Assessment)
        .where(Assessment.case_id == case_id, Assessment.idempotency_key.is_(None))
        .order_by(Assessment.created_at.desc())
    )
    if assessment is None:
        raise DomainError("ASSESSMENT_NOT_FOUND", "Case has not been assessed yet", 404)
    rules = list(
        (
            await session.scalars(
                select(TriggeredRule).where(TriggeredRule.assessment_id == assessment.id)
            )
        ).all()
    )
    override = await session.scalar(
        select(Assessment)
        .where(Assessment.case_id == case_id, Assessment.idempotency_key.is_not(None))
        .order_by(Assessment.created_at.desc())
    )
    return TriageView(
        assessment_id=assessment.id,
        recommended_priority=assessment.priority,
        effective_priority=case.priority,
        rationale=assessment.rationale,
        rules=[TriageRuleView(code=rule.rule_code, explanation=rule.explanation) for rule in rules],
        override_reason=override.rationale if override else None,
    )


@router.post("/cases/{case_id}/priority-override", response_model=TriageView)
async def override_priority(
    case_id: UUID,
    payload: PriorityOverrideRequest,
    user: Coordinator,
    session: Session,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128)],
) -> TriageView:
    case, _, _, _ = await load_case(session, case_id)
    prior = await session.scalar(
        select(Assessment).where(Assessment.idempotency_key == idempotency_key)
    )
    if prior:
        if prior.case_id != case_id or prior.priority != payload.priority:
            raise DomainError(
                "IDEMPOTENCY_KEY_REUSED", "Idempotency key belongs to another override", 409
            )
        return await case_triage(case_id, user, session)
    if case.version != payload.version:
        raise DomainError(
            "VERSION_CONFLICT", "Case was changed by another user; reload and retry", 409
        )
    case.priority = payload.priority
    case.version += 1
    assessment = Assessment(
        case_id=case.id,
        priority=payload.priority,
        assessor_id=user.id,
        rationale=f"Coordinator override: {payload.reason}",
        idempotency_key=idempotency_key,
    )
    session.add(assessment)
    await session.flush()
    session.add(
        TriggeredRule(
            assessment_id=assessment.id, rule_code="MANUAL_OVERRIDE", explanation=payload.reason
        )
    )
    session.add(
        AuditLog(
            actor_id=user.id,
            action="PRIORITY_OVERRIDDEN",
            entity_type="case",
            entity_id=case.id,
            detail=payload.reason,
        )
    )
    await session.commit()
    return await case_triage(case_id, user, session)


async def build_matches(case: Case, session: AsyncSession) -> list[MatchRecommendation]:
    report = await session.get(Report, case.report_id)
    household = await session.get(Household, report.household_id)
    needs = list((await session.scalars(select(Need).where(Need.case_id == case.id))).all())
    requested_quantities: dict[str, int] = {}
    for need in needs:
        requested_quantities[need.category] = requested_quantities.get(need.category, 0) + (
            need.quantity or 1
        )
    centers = list((await session.scalars(select(ReliefCenter))).all())
    options: list[ResourceOption] = []
    for center in centers:
        capabilities = frozenset(
            (
                await session.scalars(
                    select(ServiceCapability.category).where(
                        ServiceCapability.center_id == center.id
                    )
                )
            ).all()
        )
        inventory_rows = list(
            (
                await session.scalars(
                    select(InventoryItem).where(InventoryItem.center_id == center.id)
                )
            ).all()
        )
        inventory = {
            item.category: item.available_quantity - item.reserved_quantity
            for item in inventory_rows
        }
        teams = list(
            (await session.scalars(select(FieldTeam).where(FieldTeam.center_id == center.id))).all()
        )
        for team in teams:
            active = await session.scalar(
                select(func.count(Assignment.id)).where(
                    Assignment.team_id == team.id,
                    Assignment.status.in_(
                        (AssignmentStatus.ASSIGNED, AssignmentStatus.IN_PROGRESS)
                    ),
                )
            )
            options.append(
                ResourceOption(
                    center_id=str(center.id),
                    center_name=center.name,
                    team_id=str(team.id),
                    team_name=team.name,
                    requested_quantities=requested_quantities,
                    capabilities=capabilities,
                    available_inventory=inventory,
                    team_available=team.status == TeamStatus.AVAILABLE,
                    center_operational=center.is_operational,
                    same_district=center.district.casefold() == household.district.casefold(),
                    active_assignments=int(active or 0),
                )
            )
    return [
        MatchRecommendation(
            center_id=UUID(option.center_id),
            center_name=option.center_name,
            team_id=UUID(option.team_id),
            team_name=option.team_name,
            score=option.score,
            explanations=list(option.explanations),
        )
        for option in rank_resources(options)
    ]


@router.post("/cases/{case_id}/match", response_model=list[MatchRecommendation])
async def match_case(
    case_id: UUID,
    user: Coordinator,
    session: Session,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128)],
) -> list[MatchRecommendation]:
    case, _, _, _ = await load_case(session, case_id)
    prior_event = await session.scalar(
        select(CaseStatusEvent).where(CaseStatusEvent.idempotency_key == idempotency_key)
    )
    if prior_event and prior_event.case_id != case_id:
        raise DomainError("IDEMPOTENCY_KEY_REUSED", "Idempotency key belongs to another match", 409)
    recommendations = await build_matches(case, session)
    if not recommendations:
        if case.status == CaseStatus.VERIFIED:
            previous = case.status
            ensure_transition(previous, CaseStatus.WAITLISTED)
            case.status = CaseStatus.WAITLISTED
            case.version += 1
            session.add(
                CaseStatusEvent(
                    case_id=case.id,
                    from_status=previous,
                    to_status=case.status,
                    reason="No eligible operational resource is currently available",
                    actor_id=user.id,
                    idempotency_key=idempotency_key,
                )
            )
            await session.commit()
        return []
    if case.status in (
        CaseStatus.VERIFIED,
        CaseStatus.WAITLISTED,
        CaseStatus.REASSIGNMENT_NEEDED,
    ):
        previous = case.status
        ensure_transition(previous, CaseStatus.MATCHED)
        case.status = CaseStatus.MATCHED
        case.version += 1
        session.add(
            CaseStatusEvent(
                case_id=case.id,
                from_status=previous,
                to_status=case.status,
                reason="Coordinator generated eligible resource recommendations",
                actor_id=user.id,
                idempotency_key=idempotency_key,
            )
        )
        session.add(
            AuditLog(
                actor_id=user.id,
                action="CASE_MATCHED",
                entity_type="case",
                entity_id=case.id,
                detail="Constraint-first recommendations generated",
            )
        )
        await session.commit()
    elif case.status != CaseStatus.MATCHED:
        raise DomainError("INVALID_CASE_TRANSITION", "Case must be verified before matching", 409)
    return recommendations


@router.get("/resources/availability", response_model=list[ResourceAvailability])
async def resource_availability(_: Coordinator, session: Session) -> list[ResourceAvailability]:
    rows = (
        await session.execute(
            select(InventoryItem, ReliefCenter)
            .join(ReliefCenter, ReliefCenter.id == InventoryItem.center_id)
            .where(ReliefCenter.is_operational.is_(True))
            .order_by(ReliefCenter.name, InventoryItem.category)
        )
    ).all()
    return [
        ResourceAvailability(
            inventory_item_id=item.id,
            center_id=center.id,
            center_name=center.name,
            district=center.district,
            category=item.category,
            available_quantity=item.available_quantity,
            reserved_quantity=item.reserved_quantity,
            version=item.version,
        )
        for item, center in rows
    ]


def assignment_view(assignment: Assignment) -> AssignmentView:
    return AssignmentView(
        id=assignment.id,
        case_id=assignment.case_id,
        center_id=assignment.center_id,
        team_id=assignment.team_id,
        status=assignment.status,
        version=assignment.version,
        created_at=assignment.created_at,
    )


@router.get("/assignments", response_model=list[AssignmentView])
async def list_assignments(_: OperationsUser, session: Session) -> list[AssignmentView]:
    assignments = list(
        (
            await session.scalars(
                select(Assignment).order_by(Assignment.created_at.desc()).limit(100)
            )
        ).all()
    )
    return [assignment_view(item) for item in assignments]


@router.post("/assignments", response_model=AssignmentView, status_code=201)
async def create_assignment(
    payload: AssignmentCreate,
    user: Coordinator,
    session: Session,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128)],
) -> AssignmentView:
    prior = await session.scalar(
        select(Assignment).where(Assignment.idempotency_key == idempotency_key)
    )
    if prior:
        if (
            prior.case_id != payload.case_id
            or prior.team_id != payload.team_id
            or prior.center_id != payload.center_id
        ):
            raise DomainError(
                "IDEMPOTENCY_KEY_REUSED", "Idempotency key belongs to another assignment", 409
            )
        return assignment_view(prior)
    case = await session.scalar(select(Case).where(Case.id == payload.case_id).with_for_update())
    team = await session.scalar(
        select(FieldTeam).where(FieldTeam.id == payload.team_id).with_for_update()
    )
    center = await session.get(ReliefCenter, payload.center_id)
    if case is None or team is None or center is None or team.center_id != center.id:
        raise DomainError(
            "ASSIGNMENT_OPTION_NOT_FOUND", "Selected center or team is unavailable", 404
        )
    if case.version != payload.case_version:
        raise DomainError("VERSION_CONFLICT", "Case was changed; rematch before assigning", 409)
    if (
        case.status != CaseStatus.MATCHED
        or team.status != TeamStatus.AVAILABLE
        or not center.is_operational
    ):
        raise DomainError("STALE_MATCH", "Selected match is no longer operationally eligible", 409)
    needs = list((await session.scalars(select(Need).where(Need.case_id == case.id))).all())
    capabilities = set(
        (
            await session.scalars(
                select(ServiceCapability.category).where(ServiceCapability.center_id == center.id)
            )
        ).all()
    )
    if not {need.category.casefold() for need in needs} <= {
        item.casefold() for item in capabilities
    }:
        raise DomainError(
            "CAPABILITY_UNAVAILABLE", "Center cannot fulfill all required services", 409
        )
    required_quantities: dict[str, int] = {}
    for need in needs:
        category = need.category.casefold()
        required_quantities[category] = required_quantities.get(category, 0) + (need.quantity or 1)
    locked_inventory: list[tuple[InventoryItem, int]] = []
    for category, quantity in required_quantities.items():
        item = await session.scalar(
            select(InventoryItem)
            .where(
                InventoryItem.center_id == center.id,
                func.lower(InventoryItem.category) == category,
            )
            .with_for_update()
        )
        if item is None or payload.inventory_versions.get(item.id) != item.version:
            raise DomainError("STALE_INVENTORY", "Inventory changed; rematch before assigning", 409)
        if item.available_quantity - item.reserved_quantity < quantity:
            raise DomainError(
                "INVENTORY_UNAVAILABLE", "Required inventory is no longer available", 409
            )
        locked_inventory.append((item, quantity))
    assignment = Assignment(
        case_id=case.id,
        center_id=center.id,
        team_id=team.id,
        status=AssignmentStatus.ASSIGNED,
        approved_by=user.id,
        idempotency_key=idempotency_key,
    )
    session.add(assignment)
    await session.flush()
    for item, quantity in locked_inventory:
        item.reserved_quantity += quantity
        item.version += 1
        session.add(
            InventoryTransaction(
                inventory_item_id=item.id,
                assignment_id=assignment.id,
                quantity=quantity,
                transaction_type="RESERVATION",
            )
        )
    previous = case.status
    ensure_transition(previous, CaseStatus.ASSIGNED)
    case.status = CaseStatus.ASSIGNED
    case.version += 1
    team.status = TeamStatus.DEPLOYED
    team.version += 1
    session.add(
        CaseStatusEvent(
            case_id=case.id,
            from_status=previous,
            to_status=case.status,
            reason=f"Assigned to {team.name} at {center.name}",
            actor_id=user.id,
        )
    )
    session.add(
        AssignmentEvent(
            assignment_id=assignment.id,
            from_status=None,
            to_status=assignment.status,
            reason="Coordinator approved assignment",
            actor_id=user.id,
            idempotency_key=idempotency_key,
        )
    )
    session.add(
        AuditLog(
            actor_id=user.id,
            action="ASSIGNMENT_CREATED",
            entity_type="assignment",
            entity_id=assignment.id,
            detail="Inventory reserved in assignment transaction",
        )
    )
    await session.commit()
    return assignment_view(assignment)


@router.post("/assignments/{assignment_id}/status", response_model=AssignmentView)
async def update_assignment_status(
    assignment_id: UUID,
    payload: AssignmentStatusRequest,
    user: OperationsUser,
    session: Session,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128)],
) -> AssignmentView:
    prior = await session.scalar(
        select(AssignmentEvent).where(AssignmentEvent.idempotency_key == idempotency_key)
    )
    assignment = await session.scalar(
        select(Assignment).where(Assignment.id == assignment_id).with_for_update()
    )
    if assignment is None:
        raise DomainError("ASSIGNMENT_NOT_FOUND", "Assignment was not found", 404)
    if prior:
        if prior.assignment_id != assignment.id or prior.to_status != payload.status:
            raise DomainError(
                "IDEMPOTENCY_KEY_REUSED", "Idempotency key belongs to another update", 409
            )
        return assignment_view(assignment)
    if assignment.version != payload.version:
        raise DomainError("VERSION_CONFLICT", "Assignment changed; reload and retry", 409)
    ensure_assignment_transition(assignment.status, payload.status)
    case = await session.scalar(select(Case).where(Case.id == assignment.case_id).with_for_update())
    previous_assignment, previous_case = assignment.status, case.status
    assignment.status = payload.status
    assignment.version += 1
    target_case = CASE_STATUS_FOR_ASSIGNMENT[payload.status]
    ensure_transition(previous_case, target_case)
    case.status = target_case
    case.version += 1
    session.add(
        AssignmentEvent(
            assignment_id=assignment.id,
            from_status=previous_assignment,
            to_status=assignment.status,
            reason=payload.reason,
            actor_id=user.id,
            idempotency_key=idempotency_key,
        )
    )
    session.add(
        CaseStatusEvent(
            case_id=case.id,
            from_status=previous_case,
            to_status=case.status,
            reason=payload.reason,
            actor_id=user.id,
        )
    )
    if payload.status == AssignmentStatus.DELIVERED:
        transactions = list(
            (
                await session.scalars(
                    select(InventoryTransaction).where(
                        InventoryTransaction.assignment_id == assignment.id,
                        InventoryTransaction.transaction_type == "RESERVATION",
                    )
                )
            ).all()
        )
        for transaction in transactions:
            item = await session.scalar(
                select(InventoryItem)
                .where(InventoryItem.id == transaction.inventory_item_id)
                .with_for_update()
            )
            item.reserved_quantity -= transaction.quantity
            item.available_quantity -= transaction.quantity
            item.version += 1
            session.add(
                InventoryTransaction(
                    inventory_item_id=item.id,
                    assignment_id=assignment.id,
                    quantity=transaction.quantity,
                    transaction_type="DELIVERY",
                )
            )
    elif payload.status == AssignmentStatus.REASSIGNMENT_NEEDED:
        transactions = list(
            (
                await session.scalars(
                    select(InventoryTransaction).where(
                        InventoryTransaction.assignment_id == assignment.id,
                        InventoryTransaction.transaction_type == "RESERVATION",
                    )
                )
            ).all()
        )
        for transaction in transactions:
            item = await session.scalar(
                select(InventoryItem)
                .where(InventoryItem.id == transaction.inventory_item_id)
                .with_for_update()
            )
            item.reserved_quantity -= transaction.quantity
            item.version += 1
            session.add(
                InventoryTransaction(
                    inventory_item_id=item.id,
                    assignment_id=assignment.id,
                    quantity=transaction.quantity,
                    transaction_type="RELEASE",
                )
            )
    if payload.status in (AssignmentStatus.CLOSED, AssignmentStatus.REASSIGNMENT_NEEDED):
        team = await session.get(FieldTeam, assignment.team_id)
        team.status = TeamStatus.AVAILABLE
        team.version += 1
    session.add(
        AuditLog(
            actor_id=user.id,
            action="ASSIGNMENT_STATUS_UPDATED",
            entity_type="assignment",
            entity_id=assignment.id,
            detail=payload.reason,
        )
    )
    await session.commit()
    return assignment_view(assignment)
