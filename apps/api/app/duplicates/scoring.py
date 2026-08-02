import hashlib
import hmac
import re
from dataclasses import dataclass
from difflib import SequenceMatcher


def _normalized(value: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", value.casefold()))


def _tokens(value: str) -> set[str]:
    return set(_normalized(value).split())


def contact_fingerprint(phone: str, secret: str) -> str:
    """Create a non-reversible, deployment-specific blocking key without exposing contact data."""
    normalized = "".join(character for character in phone if character.isdigit())
    return hmac.new(secret.encode(), normalized.encode(), hashlib.sha256).hexdigest()


@dataclass(frozen=True)
class DuplicateFeatures:
    phone_match: bool
    same_district: bool
    same_locality: bool
    name_a: str
    name_b: str
    household_size_a: int
    household_size_b: int
    summary_a: str
    summary_b: str
    hours_apart: float


@dataclass(frozen=True)
class DuplicateScore:
    total: float
    phone_score: float
    location_score: float
    name_score: float
    household_score: float
    time_score: float
    needs_score: float

    @property
    def evidence(self) -> list[str]:
        items: list[str] = []
        if self.phone_score:
            items.append("Same normalized contact number")
        if self.location_score >= 0.75:
            items.append("Same district and locality")
        elif self.location_score:
            items.append("Same district")
        if self.name_score >= 0.8:
            items.append("Very similar household name")
        if self.household_score >= 0.8:
            items.append("Similar household size")
        if self.time_score >= 0.75:
            items.append("Reports received in a close time window")
        if self.needs_score >= 0.5:
            items.append("Similar described needs")
        return items


def score_duplicate(features: DuplicateFeatures) -> DuplicateScore:
    """Return an explainable 0..1 score; this never makes an operational decision."""
    name_score = SequenceMatcher(
        None, _normalized(features.name_a), _normalized(features.name_b)
    ).ratio()
    largest_household = max(features.household_size_a, features.household_size_b, 1)
    household_score = 1 - min(
        abs(features.household_size_a - features.household_size_b) / largest_household, 1
    )
    location_score = 1.0 if features.same_locality else 0.45 if features.same_district else 0.0
    time_score = max(0.0, 1 - features.hours_apart / 168)
    tokens_a, tokens_b = _tokens(features.summary_a), _tokens(features.summary_b)
    needs_score = (
        len(tokens_a & tokens_b) / len(tokens_a | tokens_b) if tokens_a | tokens_b else 0.0
    )
    phone_score = 1.0 if features.phone_match else 0.0
    total = (
        phone_score * 0.35
        + location_score * 0.20
        + name_score * 0.15
        + household_score * 0.10
        + time_score * 0.10
        + needs_score * 0.10
    )
    return DuplicateScore(
        total=round(total, 4),
        phone_score=phone_score,
        location_score=round(location_score, 4),
        name_score=round(name_score, 4),
        household_score=round(household_score, 4),
        time_score=round(time_score, 4),
        needs_score=round(needs_score, 4),
    )
