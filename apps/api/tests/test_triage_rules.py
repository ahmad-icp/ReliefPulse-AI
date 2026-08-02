from app.models import Priority
from app.triage import TriageFacts, evaluate_triage


def test_life_threatening_fact_always_recommends_p0():
    result = evaluate_triage(
        TriageFacts(
            summary="Two people are trapped on the roof",
            needs=("Evacuation boat",),
            vulnerable_count=0,
        )
    )
    assert result.priority == Priority.P0
    assert any(rule.code == "P0_TRAPPED" for rule in result.rules)


def test_vulnerable_household_recommends_p1_with_explanation():
    result = evaluate_triage(
        TriageFacts(
            summary="Home is currently accessible", needs=("Routine follow up",), vulnerable_count=2
        )
    )
    assert result.priority == Priority.P1
    assert result.rules[0].code == "P1_VULNERABLE_HOUSEHOLD"


def test_no_urgent_facts_defaults_to_routine():
    result = evaluate_triage(
        TriageFacts(
            summary="Requesting rehabilitation visit next month", needs=(), vulnerable_count=0
        )
    )
    assert result.priority == Priority.P3
    assert result.rules[0].code == "P3_ROUTINE"
