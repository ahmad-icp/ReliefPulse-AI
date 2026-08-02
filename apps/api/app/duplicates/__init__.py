"""Human-supervised duplicate candidate detection."""

from app.duplicates.scoring import (
    DuplicateFeatures,
    DuplicateScore,
    contact_fingerprint,
    score_duplicate,
)

__all__ = ["DuplicateFeatures", "DuplicateScore", "contact_fingerprint", "score_duplicate"]
