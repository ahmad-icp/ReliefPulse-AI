# Phase 1 architectural decisions

## Modular monolith
The FastAPI application is deployed as one service with domain boundaries inside `app`. This keeps database transactions and operational debugging straightforward while preserving seams for later providers.

## Manual-first workflow
Phase 1 does not invoke AI during report processing. A typed provider protocol and deterministic mock prove the integration boundary without presenting simulated output as operational intelligence.

## PostgreSQL and append-only history
PostgreSQL is the sole supported relational database. Case status events, audit logs, and outbox events form separate append-only operational records. Inventory, dispatch, and provider integrations remain deferred.

## Concurrency and retries
Public creation and verification require idempotency keys. Cases carry integer versions; coordinator edits and verification reject stale versions. Legal lifecycle transitions are enforced by the backend state machine.

## Privacy boundary
Public tracking returns only tracking code, status, generic message, and update time. Names, contacts, locations, needs, notes, and internal identifiers remain behind coordinator authorization.

## Candidate-only duplicate detection
New reports are blocked against reports from the prior seven days by normalized contact number or district. Eligible pairs receive an explainable weighted score from contact, locality, household name and size, time window, and need-description overlap. The threshold only creates a candidate: it never merges, rejects, closes, or changes aid eligibility. An authorized coordinator must record a reason to link or dismiss a candidate, and that decision is idempotent and audited.
