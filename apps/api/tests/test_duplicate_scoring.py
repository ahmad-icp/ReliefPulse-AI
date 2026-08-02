from app.duplicates import DuplicateFeatures, contact_fingerprint, score_duplicate


def features(**overrides):
    values = {
        "phone_match": False,
        "same_district": True,
        "same_locality": True,
        "name_a": "Amina Khan",
        "name_b": "Amina Kahn",
        "household_size_a": 5,
        "household_size_b": 5,
        "summary_a": "Need clean water and food after flood",
        "summary_b": "Food and clean water needed after flooding",
        "hours_apart": 2,
    }
    values.update(overrides)
    return DuplicateFeatures(**values)


def test_strong_candidate_has_explainable_high_score():
    result = score_duplicate(features(phone_match=True))
    assert result.total >= 0.8
    assert "Same normalized contact number" in result.evidence
    assert "Same district and locality" in result.evidence


def test_unrelated_report_scores_below_candidate_threshold():
    result = score_duplicate(
        features(
            same_district=False,
            same_locality=False,
            name_b="Different Family",
            household_size_b=20,
            summary_b="Roof repair materials",
            hours_apart=168,
        )
    )
    assert result.total < 0.35


def test_scoring_is_deterministic_and_bounded():
    first = score_duplicate(features())
    second = score_duplicate(features())
    assert first == second
    assert 0 <= first.total <= 1


def test_contact_fingerprint_is_stable_without_exposing_phone():
    first = contact_fingerprint("+92 300 123 4567", "deployment-secret")
    second = contact_fingerprint("923001234567", "deployment-secret")
    assert first == second
    assert "923001234567" not in first
    assert first != contact_fingerprint("923001234567", "different-secret")
