from app.dispatch import ResourceOption, rank_resources


def option(**overrides):
    values = dict(
        center_id="center",
        center_name="District Hub",
        team_id="team",
        team_name="Alpha",
        requested_quantities={"Water": 5},
        capabilities=frozenset({"Water"}),
        available_inventory={"Water": 10},
        team_available=True,
        center_operational=True,
        same_district=True,
        active_assignments=0,
    )
    values.update(overrides)
    return ResourceOption(**values)


def test_constraints_are_applied_before_ranking():
    assert rank_resources([option(available_inventory={"Water": 4})]) == []
    assert rank_resources([option(capabilities=frozenset())]) == []
    assert rank_resources([option(team_available=False)]) == []
    assert rank_resources([option(same_district=False)]) == []


def test_lower_workload_ranks_first_with_explanations():
    busy = option(team_id="busy", team_name="Busy", active_assignments=4)
    available = option(team_id="available", team_name="Available", active_assignments=0)
    result = rank_resources([busy, available])
    assert [item.team_id for item in result] == ["available", "busy"]
    assert "Inventory available" in result[0].explanations
