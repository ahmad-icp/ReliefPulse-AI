from dataclasses import dataclass


@dataclass(frozen=True)
class ResourceOption:
    center_id: str
    center_name: str
    team_id: str
    team_name: str
    requested_quantities: dict[str, int]
    capabilities: frozenset[str]
    available_inventory: dict[str, int]
    team_available: bool
    center_operational: bool
    same_district: bool
    active_assignments: int


@dataclass(frozen=True)
class MatchOption:
    center_id: str
    center_name: str
    team_id: str
    team_name: str
    score: float
    explanations: tuple[str, ...]


def rank_resources(options: list[ResourceOption]) -> list[MatchOption]:
    """Apply hard constraints before ranking; no assignment is created here."""
    eligible: list[MatchOption] = []
    for option in options:
        needed = {
            category.casefold(): quantity
            for category, quantity in option.requested_quantities.items()
        }
        capabilities = {capability.casefold() for capability in option.capabilities}
        inventory = {
            category.casefold(): quantity
            for category, quantity in option.available_inventory.items()
        }
        if not option.center_operational or not option.team_available:
            continue
        if not set(needed) <= capabilities:
            continue
        if any(inventory.get(category, 0) < quantity for category, quantity in needed.items()):
            continue
        if not option.same_district:
            continue
        score = max(0.0, 1.0 - min(option.active_assignments, 10) * 0.06)
        eligible.append(
            MatchOption(
                center_id=option.center_id,
                center_name=option.center_name,
                team_id=option.team_id,
                team_name=option.team_name,
                score=round(score, 3),
                explanations=(
                    "Required capabilities available",
                    "Inventory available",
                    "Operational team in the same service district",
                    f"Team currently has {option.active_assignments} active assignment(s)",
                ),
            )
        )
    return sorted(eligible, key=lambda item: (-item.score, item.center_name, item.team_name))
