"""Transparent, deterministic operational triage."""

from app.triage.rules import TriageFacts, TriageResult, evaluate_triage

__all__ = ["TriageFacts", "TriageResult", "evaluate_triage"]
