# ReliefPulse AI — System Architecture

> **Tagline:** Every distress signal. The right response.

## 1. Product definition

ReliefPulse AI is a multilingual, human-supervised disaster-relief coordination platform. It converts voice or text reports into structured cases, identifies potentially urgent needs, flags likely duplicates, matches verified cases with available resources, and tracks assistance through delivery.

The system supports flood response first, while its data model and workflows remain reusable for earthquakes, heatwaves, medical camps, ration distribution, displacement, and other emergencies.

### Core principles

- AI extracts and recommends; authorized people decide.
- Every recommendation is explainable and auditable.
- The system remains usable when AI, speech, mapping, or internet services fail.
- No AI output enters operations without schema validation.
- Every write operation is idempotent to prevent duplicate cases and assignments.
- Sensitive data is minimized, masked, access-controlled, and never exposed in logs.

## 2. Users and interfaces

| User | Main interface | Primary actions |
| --- | --- | --- |
| Affected person | Mobile-first public PWA | Submit voice/text request, share location, receive tracking code, check status |
| Volunteer/intake officer | Assisted intake | Enter a request on someone's behalf, correct transcript, add evidence |
| Coordinator | Operations command center | Verify cases, review urgency and duplicates, assign teams/resources |
| Field responder | Mobile field view | Accept assignment, navigate, update status, record delivery proof |
| Administrator | Administration console | Manage users, roles, centers, inventory, rules, retention, and audit logs |

## 3. System topology

```mermaid
flowchart TD
    A["Public and field PWA"] --> B["FastAPI API gateway"]
    C["Operations dashboard"] --> B
    B --> D["Domain services"]
    D --> E["PostgreSQL"]
    D --> F["Redis queue and cache"]
    D --> G["AI provider gateway"]
    G --> H["Alibaba Qwen and embeddings"]
    G --> I["Speech provider or local Whisper"]
    D --> J["Object storage"]
    D --> K["Notification adapter"]
```

The backend is a modular monolith, not a collection of microservices. This preserves clear boundaries while avoiding deployment and debugging complexity during a hackathon.

## 4. Core workflow

```mermaid
stateDiagram-v2
    [*] --> Received
    Received --> NeedsReview
    NeedsReview --> Verified
    NeedsReview --> PossibleDuplicate
    PossibleDuplicate --> NeedsReview
    Verified --> Matched
    Verified --> Waitlisted
    Waitlisted --> Matched
    Matched --> Assigned
    Assigned --> InProgress
    InProgress --> Delivered
    Delivered --> Closed
    Assigned --> ReassignmentNeeded
    ReassignmentNeeded --> Matched
```

No case is silently deleted or automatically rejected. Suspected duplicates are linked and placed in human review. Every state change creates an immutable status event and audit record.

## 5. Frontend architecture

### Technology

- Next.js with TypeScript
- Tailwind CSS and accessible component primitives
- TanStack Query for server state
- React Hook Form with Zod validation
- Leaflet and OpenStreetMap for maps
- Framer Motion for restrained animations
- Service worker and IndexedDB for offline request capture

### Public experience

- Language selection before data entry
- Large Voice, Type, and Assisted Intake choices
- Step-by-step form with auto-save
- Location via GPS, map pin, typed village/landmark, or volunteer confirmation
- Transcript review before submission
- Tracking code and printable/shareable confirmation
- Offline queue with visible Pending Sync status

### Operations command center

- Live situation summary: new, urgent, unverified, assigned, and delivered cases
- Map/list split view with priority markers and clustering
- Priority inbox sorted by deterministic operational rules
- Case detail drawer showing original message, transcript, extracted facts, AI confidence, explanation, and history
- Side-by-side duplicate comparison; never an automatic merge
- Resource and inventory availability board
- Field-team workload and assignment panel
- Audit timeline and coordinator override controls

### Visual direction

- Calm operational design rather than a dramatic emergency aesthetic
- Deep navy base, relief teal primary, amber warning, and red reserved for life-threatening cases
- Subtle pulsing markers only for active critical cases
- Animated state transitions, route drawing, and count changes
- Skeleton loading, optimistic feedback, and clear error recovery
- Full keyboard support, high contrast, visible focus states, and reduced-motion support

## 6. Backend modules

```text
backend/app/
├── api/v1/              # versioned HTTP routes
├── core/                # configuration, security, logging, errors
├── auth/                # users, roles and sessions
├── intake/              # text, voice and assisted reports
├── cases/               # cases, needs and state transitions
├── triage/              # deterministic priority rules and explanations
├── duplicates/          # candidate retrieval and hybrid scoring
├── resources/           # centers, inventory and service capabilities
├── dispatch/            # matching, assignments and reassignment
├── ai_gateway/          # provider-neutral AI adapters
├── notifications/       # SMS, email or messaging adapters
├── audit/               # immutable operational history
├── workers/             # transcription, extraction and notifications
└── tests/
```

### API conventions

- Base path: `/api/v1`
- OpenAPI generated from FastAPI
- Pydantic request and response models
- `Idempotency-Key` required for case creation, assignment, and status updates
- Correlation/request ID returned on every request
- Standard error envelope with machine code, safe message, and retryability
- Cursor pagination for lists
- Optimistic concurrency through record versions
- UTC timestamps in storage; localized time in the interface

### Essential endpoints

| Method and path | Purpose |
| --- | --- |
| `POST /reports` | Submit text, voice metadata, or assisted intake |
| `POST /reports/{id}/attachments` | Upload evidence through signed storage access |
| `GET /reports/{tracking_code}/status` | Public, privacy-safe status lookup |
| `GET /cases` | Filtered coordinator work queue |
| `GET /cases/{id}` | Complete authorized case view |
| `POST /cases/{id}/verify` | Human verification and corrections |
| `GET /cases/{id}/duplicate-candidates` | Review likely duplicate cases |
| `POST /cases/{id}/duplicate-decision` | Link, dismiss, or merge with audit trail |
| `POST /cases/{id}/match` | Generate resource/team recommendations |
| `POST /assignments` | Create an approved assignment |
| `POST /assignments/{id}/status` | Field status update |
| `GET /resources/availability` | Current service and inventory availability |
| `GET /health/live` | Process liveness |
| `GET /health/ready` | Database, queue, and configuration readiness |

## 7. AI gateway and safe API calling

The application never calls Qwen directly from UI code. All calls pass through a backend provider gateway.

```text
AIProvider
├── transcribe(audio)
├── extract_case(text, locale)
├── embed(text)
├── translate(text, target_locale)
└── health_check()
```

### Extraction pipeline

1. Validate file type, duration, and size.
2. Transcribe through the configured speech adapter.
3. Preserve original audio and raw transcript separately.
4. Call Qwen in structured JSON mode.
5. Validate output against the Pydantic case schema.
6. Normalize known terms without inventing missing facts.
7. Calculate field-level confidence and mark missing critical fields.
8. Apply deterministic triage rules.
9. Present the complete result to a human reviewer.

### Reliability policy

- Connection and response timeouts on every external call
- Maximum two retries for transient failures using exponential backoff and jitter
- No retry for authentication, validation, or quota-exhaustion errors
- Circuit breaker after repeated provider failures
- Background queue for slow transcription, embedding, and notifications
- Dead-letter queue for jobs requiring operator attention
- Structured logs with provider, latency, token usage, and outcome, but no raw PII
- Schema validation before database persistence
- Provider adapter selected by configuration, never hard-coded
- Mock provider for development and live demonstrations without credentials

### Graceful fallbacks

| Failure | System behavior |
| --- | --- |
| Speech service fails | Show manual transcript entry; preserve audio for later processing |
| Qwen unavailable | Save case as Needs Review; use the manual structured form |
| Invalid AI JSON | Validate, retry once with repair prompt, then switch to manual review |
| Embedding service unavailable | Run phone/location/time/name similarity only |
| Map unavailable | Use district, tehsil, union council, and landmark list view |
| Notification fails | Keep case valid, queue retry, and show delivery status to coordinator |
| Internet disappears | Save encrypted draft locally and synchronize with the same idempotency key |
| Inventory changes during assignment | Reject stale assignment through version check and rematch |

Alibaba Qwen structured JSON output is used with server-side schema validation. Model-generated priority decisions are never accepted directly.

## 8. Triage and duplicate logic

### Human-supervised triage

AI extracts facts such as trapped persons, injury, pregnancy, medication dependency, water level, and shelter loss. A transparent rule engine then recommends:

- **P0 Critical:** immediate threat to life, trapped persons, severe injury, or time-critical medicine
- **P1 Urgent:** unsafe shelter, vulnerable household, or urgent medical support
- **P2 High need:** food, water, sanitation, or essential supplies
- **P3 Routine:** non-urgent follow-up or rehabilitation

The interface displays the triggered rules. Coordinators can override priority only with a recorded reason.

### Duplicate detection

Candidates are retrieved using safe blocking keys, then scored using:

- Hashed phone/contact match
- Geographic distance
- Household/name similarity
- Household-size similarity
- Time window
- Semantic similarity of needs and incident description

The output is a possible duplicate with evidence and confidence. It never automatically merges or rejects a household.

## 9. Resource matching

Matching uses constraints before ranking:

1. Required service capability must exist.
2. Inventory or team capacity must be available.
3. Center/team must be operational.
4. Geographic/service-area constraints must be satisfied.
5. Critical cases outrank lower-priority cases.

Eligible options are ranked by travel estimate, capacity, workload, and urgency fit. A coordinator approves the assignment. Inventory reservation and assignment creation occur in one database transaction.

## 10. Data model

Core entities:

- `incidents`
- `reports` and `report_sources`
- `households` and `contacts`
- `cases` and `needs`
- `assessments` and `triggered_rules`
- `duplicate_candidates` and `duplicate_decisions`
- `relief_centers` and `service_capabilities`
- `inventory_items` and `inventory_transactions`
- `field_teams` and `team_status`
- `assignments` and `assignment_events`
- `attachments`
- `notifications` and `delivery_attempts`
- `ai_runs`
- `users`, `roles`, and `permissions`
- `audit_logs`
- `outbox_events`

Attachments live in object storage; only metadata and secured references live in PostgreSQL. Operational events are append-only.

## 11. Security and privacy

- Role-based access control with least privilege
- Short-lived access tokens and secure refresh flow
- Sensitive fields encrypted at rest and masked in list views
- Signed, expiring attachment URLs
- TLS for every network connection
- API rate limits and upload limits
- Secrets exclusively in environment/secret management
- PII redaction in application and AI logs
- Audit record for reads of sensitive case details
- Configurable retention and deletion policy
- Synthetic data for demos and automated tests
- No facial recognition and no automated aid eligibility rejection

## 12. Deployment

### Local and demonstration mode

- Docker Compose
- Next.js frontend
- FastAPI backend
- PostgreSQL
- Redis worker queue
- Local object-storage emulator
- Mock AI provider or live Alibaba adapter

### Alibaba Cloud target

- Containerized frontend/backend on the provided compute service
- Alibaba Model Studio for Qwen
- Managed PostgreSQL where credits allow; containerized PostgreSQL fallback
- Redis-compatible cache/queue where available
- OSS for attachments
- HTTPS reverse proxy
- Automated database migrations before application rollout

The platform starts in degraded manual mode when AI credentials are missing, but production readiness fails if database or security configuration is invalid.

## 13. Testing and release gates

### Automated tests

- Unit tests for triage, duplicate scoring, state transitions, and matching
- Schema/contract tests using recorded, anonymized AI responses
- Integration tests for PostgreSQL, Redis, and object storage
- API tests for authorization, validation, idempotency, and concurrency
- Playwright end-to-end tests for public intake and coordinator assignment
- Offline synchronization tests
- Load test for burst intake
- Security checks for dependencies, secrets, and unsafe uploads

### Failure drills

- Qwen timeout and malformed JSON
- Speech provider outage
- Duplicate submission from offline synchronization
- Two coordinators assigning the same resource
- Inventory depletion during assignment
- Notification failure
- Expired authentication during a field update
- Database restart and queued-job recovery

### Release gate

A release is allowed only when formatting, linting, type checking, migrations, unit tests, integration tests, production build, and critical end-to-end flows pass in CI.

## 14. Repository structure

```text
reliefpulse-ai/
├── apps/
│   ├── web/
│   └── api/
├── packages/
│   ├── contracts/
│   └── ui/
├── infrastructure/
│   ├── docker/
│   └── deployment/
├── docs/
├── tests/
│   ├── e2e/
│   ├── load/
│   └── fixtures/
├── .github/workflows/
├── docker-compose.yml
├── .env.example
└── README.md
```

## 15. Build sequence

1. Freeze API contracts, state machine, and schemas.
2. Build repository, CI, authentication, and database migrations.
3. Implement manual intake and coordinator workflow without AI.
4. Add assignments, inventory transactions, and audit events.
5. Integrate AI gateway, structured extraction, and fallbacks.
6. Add hybrid duplicate detection and transparent triage.
7. Build the command-center UI and field PWA.
8. Add offline synchronization, notifications, and maps.
9. Run failure drills, accessibility checks, and load tests.
10. Freeze a tested demo release and prepare an offline backup recording.

## 16. Hackathon scope boundary

The judged MVP must make these flows flawless:

- Voice/text report to validated structured case
- Human review and correction
- Explainable urgency recommendation
- Possible-duplicate comparison
- Resource/team matching and assignment
- Field status updates through delivered/closed
- Dashboard, map, and complete audit timeline
- Manual operation when AI is unavailable

Forecasting, satellite imagery, drones, payments, facial recognition, and fully autonomous dispatch remain outside the MVP. They increase risk without strengthening the central demonstration.
