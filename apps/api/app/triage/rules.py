import re
from dataclasses import dataclass

from app.models import Priority


@dataclass(frozen=True)
class TriageFacts:
    summary: str
    needs: tuple[str, ...]
    vulnerable_count: int


@dataclass(frozen=True)
class TriggeredTriageRule:
    code: str
    priority: Priority
    explanation: str


@dataclass(frozen=True)
class TriageResult:
    priority: Priority
    rules: tuple[TriggeredTriageRule, ...]


RULES = (
    (
        "P0_TRAPPED",
        Priority.P0,
        r"\b(trapped|drowning|cannot escape|roof rescue)\b",
        "Report indicates people may be trapped or in immediate danger.",
    ),
    (
        "P0_SEVERE_INJURY",
        Priority.P0,
        r"\b(unconscious|severe bleeding|critical injury)\b",
        "Report describes a potentially life-threatening injury.",
    ),
    (
        "P0_MEDICINE",
        Priority.P0,
        r"\b(insulin|oxygen|dialysis|life[- ]saving medicine)\b",
        "Report identifies time-critical medication or treatment dependency.",
    ),
    (
        "P1_SHELTER",
        Priority.P1,
        r"\b(roof collapsed|unsafe shelter|house collapsed|no shelter)\b",
        "Household reports unsafe or unavailable shelter.",
    ),
    (
        "P1_MEDICAL",
        Priority.P1,
        r"\b(pregnant|pregnancy|injured|medical|medicine)\b",
        "Household reports a vulnerable person or urgent medical support need.",
    ),
    (
        "P2_ESSENTIALS",
        Priority.P2,
        r"\b(food|water|sanitation|hygiene|ration)\b",
        "Household reports an essential food, water, sanitation, or supply need.",
    ),
)


def evaluate_triage(facts: TriageFacts) -> TriageResult:
    text = " ".join((facts.summary, *facts.needs)).casefold()
    triggered = [
        TriggeredTriageRule(code, priority, explanation)
        for code, priority, pattern, explanation in RULES
        if re.search(pattern, text)
    ]
    if facts.vulnerable_count > 0:
        triggered.append(
            TriggeredTriageRule(
                "P1_VULNERABLE_HOUSEHOLD",
                Priority.P1,
                "Household includes children, older people, or medically vulnerable people.",
            )
        )
    rank = {Priority.P0: 0, Priority.P1: 1, Priority.P2: 2, Priority.P3: 3}
    priority = min((rule.priority for rule in triggered), key=rank.get, default=Priority.P3)
    if not triggered:
        triggered.append(
            TriggeredTriageRule(
                "P3_ROUTINE",
                Priority.P3,
                "No immediate threat or urgent essential need was recorded.",
            )
        )
    return TriageResult(priority=priority, rules=tuple(triggered))
