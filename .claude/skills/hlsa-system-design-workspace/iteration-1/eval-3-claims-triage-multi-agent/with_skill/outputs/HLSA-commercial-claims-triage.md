# HLSA: Commercial Claims Triage

| Field | Value |
|---|---|
| Document type | High-Level Solution Architecture |
| Status | Draft |
| Version | 0.1 |
| Date | 2026-12-18 |
| Author | Prepared by Claude for the requester |
| Source requirements | `docs/usecase/PRD-commercial-claims-triage.md` v0.1 (Draft, 2026-12-18) |
| Diagram pack | `HLSA-commercial-claims-triage.drawio` (12 pages) · Mermaid sources in `diagrams/` |

## 1. Executive Summary
Commercial Claims Triage ingests new commercial claims from the legacy claims system, routes each one as simple or complex, and produces an evidence-backed recommendation (payout, denial or referral) that an adjuster must approve before anything leaves the system. The architecture is a **routed workflow with an orchestrator-workers agent path**, implemented as one LangGraph graph (the PRD names LangGraph): simple claims run a fixed three-step workflow, complex or low-confidence claims fan out to documents, coverage and fraud-signal workers in parallel and then a drafting worker, and both paths stop at a checkpointed approval interrupt. Durable PostgreSQL checkpoints, iteration caps, token budgets, full traces and a manual-queue fallback are built into the engine rather than bolted on. All external data access goes through a separate read-only tool service, and the only write to the legacy system is an approved-outcome event sent by the adapter after a recorded adjuster decision. The top risk is the undefined simple/complex criteria (PRD OQ-2), which drives router accuracy (≥ 94 %) and the cost targets ($0.40 / $3.00 per claim).

## 2. Architectural Drivers
### 2.1 Key functional drivers
| Req ID | Requirement (short) | Architectural impact |
|---|---|---|
| FR-001, FR-002 | Ingest claims from legacy with backoff, no dropped claims | Dedicated adapter + durable intake/retry queue; idempotency on claim ID |
| FR-003, FR-004 | Route simple/complex with confidence; low confidence never simple | Router as the first graph node; rules first, model second; asymmetric fallback to complex |
| FR-005, FR-006 | Fixed three-step simple workflow with validation gates and citations | Deterministic graph edges, schema validation between nodes, coverage tool returns section IDs |
| FR-007 – FR-009 | Orchestrator with four workers, parallel, one state key per worker | LangGraph fan-out (Send) with per-worker state keys and a single merge node |
| FR-010 | Fraud indicators with evidence, SIU threshold | Structured `FRAUD_SIGNAL` output with evidence references; SIU flag on recommendation |
| FR-011 – FR-014 | Approval gate before any payout/denial; record decision | LangGraph `interrupt` at an approval node + Approval Service + workspace; adapter writes back only after approval |
| FR-015 – FR-017, FR-019 | Durable checkpoints, caps, budgets, retry then manual queue | Postgres checkpointer, per-run budget accounting, manual-queue node reachable from every node |
| FR-018 | Full trace per claim | Trace/audit store fed by every node, tool call and model call |
| FR-020 – FR-022 | Reporting, cost alerts, routing corrections | Scheduled reporting job over triage records; routing-label capture in the approval view |

### 2.2 Quality attributes (from NFRs)
| NFR ID | Attribute | Target | Architectural response (see §12) |
|---|---|---|---|
| NFR-001 | Performance | Median intake → recommendation ≤ 4 h; simple path ≤ 5 min processing | Queue-driven autoscaled engine; parallel workers; simple path avoids agents |
| NFR-002 | Cost | ≤ $0.40 simple, ≤ $3.00 complex (model cost) | Route-first, smaller model on router and simple path, token budgets, prompt caching |
| NFR-003 | Accuracy | Routing ≥ 94 % vs adjuster labels | Hybrid rules + model router, routing labels captured, offline eval set |
| NFR-004 | Reliability | 0 runs past cap; 100 % crashed runs resumable | Caps enforced in graph; durable checkpointer keyed by thread ID |
| NFR-005 | Auditability | 100 % complete trace + approval record | Append-only trace store; approval record mandatory before outcome event |
| NFR-006 | Compliance | State claim-handling deadlines | Regulatory due date on each claim; deadline monitor and escalation |
| NFR-007 | Security & privacy | TLS 1.2+, AES-256, RBAC, access logged | Restricted data zone, vault, SSO + RBAC, audit events |
| NFR-008 | Scalability | 2× current volume | Horizontal engine workers on queue depth; stateless services |
| NFR-009 | Availability | 99.5 % business hours; catch-up after outages | HA databases, durable queue buffers claims during outages |
| NFR-010 | Fairness | Quarterly disparate-impact review | Routing and fraud-signal outcomes retained with reasons for offline analysis |

### 2.3 Constraints
- LangGraph is the orchestration framework, with a durable checkpointer (PostgreSQL given as the example); MemorySaver is development-only (PRD §13, S5 p.9).
- The legacy claims system is integrated through an adapter, not replaced, and its load limits must be respected (PRD §3 Non-Goals, §13).
- No automatic payout or denial; payment execution and letter dispatch are out of scope (PRD §3, §5).
- The Claude API is the model provider (PRD §10).
- State unfair-claims-settlement-practices rules apply; the states are not yet known (PRD NFR-006, OQ-5).

## 3. Architecture Principles and Key Decisions
### 3.1 Principles
- **Route first, agents only where needed:** the cheapest path that can handle a claim is taken; multi-agent reasoning is reserved for complex claims (BR-002, BR-003).
- **The system recommends, the adjuster decides:** no code path emits an outcome to downstream systems without a recorded approval (BR-001, FR-014).
- **Model output is untrusted until validated:** every model output is parsed against a schema and business rules before it is checkpointed as a result; tool outputs (documents in particular) are treated as data, never as instructions.
- **Never guess:** a run that hits a cap, budget or unrecoverable error stops in the manual queue with its reason and last step (BR-005).
- **One owner per state key:** workers write only their own key; only the orchestrator merges (BR-004).
- **Read and write separated:** all external reads go through the read-only tool service; the single write path to legacy is the adapter, after approval.

### 3.2 Decisions
| ID | Decision | Options considered | Rationale | Trade-off accepted | Drives |
|---|---|---|---|---|---|
| AD-001 | Adopt the PRD's architecture as baseline: router → fixed workflow / orchestrator-workers → approval gate, in a single LangGraph graph | Separate services per path; one graph with subgraphs; all-agent design | PRD prescribes it (S5 p.16); one graph gives one thread ID, one checkpoint history and one trace per claim | Graph code is a single deployable that both paths share; mitigated by subgraphs per path | FR-003, FR-005, FR-007, FR-015 |
| AD-002 | Hybrid router: deterministic rules first (value, coverages count, litigation/fraud flags), model classifier only for claims rules can't decide; below threshold → complex | Rules only; model only; rules + model | Rules are free and auditable; the model handles the ambiguous middle; asymmetric fallback protects against misrouting | Rules need maintenance by claims leadership; low-confidence claims cost complex-path money | FR-003, FR-004, NFR-002, NFR-003 |
| AD-003 | Parallel workers via LangGraph fan-out with per-worker state keys and a single merge node; drafting worker runs after merge | Sequential workers; free-form shared scratchpad | Parallelism cuts wall-clock time; isolated keys prevent overwrites (FR-009) | Merge must handle partial results; workers can't see each other's findings until merge | FR-007, FR-008, FR-009, NFR-001 |
| AD-004 | Approval implemented as a LangGraph `interrupt` at a checkpoint, resumed by the Approval Service with the adjuster's decision on the same thread ID | Notification + separate post-approval job; approval outside the graph | Pause/resume keeps the decision in the run's state and trace; edited values flow downstream exactly as approved | Runs can wait days in `Awaiting Approval`; checkpoint store must retain them | FR-011 – FR-014, US-005 |
| AD-005 | PostgreSQL checkpointer (managed, HA) for graph state; separate logical DB for triage records | One DB for both; document DB; MemorySaver | PRD names Postgres; separating checkpoints (framework-owned blobs) from triage records (queryable, reported) keeps reporting off the hot path | Two schemas to operate (can share one cluster) | FR-015, NFR-004, FR-020 |
| AD-006 | Separate read-only Tool Service in front of policy admin, legacy documents and fraud data | Engine calls systems directly; MCP servers per system | Central place for read-only scopes, field minimisation, rate limiting against legacy limits, and retries; can be exposed as MCP later | One more service to run | FR-017, NFR-007, PRD §13 load limits |
| AD-007 | Adapter is the only writer to legacy, consuming an approved-outcome event | Adjuster keys outcome manually; engine writes directly | Keeps write credentials in one component and enforces FR-014 structurally | Write-back mechanism still undecided (OQ-4); event can wait in the outbox until resolved | FR-014, OQ-4 |
| AD-008 | Model tiering (proposed): a smaller, cheaper Claude model for router and simple path; a more capable model for orchestrator and workers; model IDs and prices in config | One model everywhere | Needed to meet $0.40 / $3.00 targets; config allows swapping without code change | Two prompt sets to evaluate | NFR-002, FR-018 |
| AD-009 | Budget and cap enforcement inside the engine: per-run token budget and per-loop iteration cap checked before every model call | Provider-side limits only; post-hoc alerts | Hard stop is the only way to guarantee NFR-004 and NFR-002 | Some complex claims will fall to manual when budgets are tight; tune with data | FR-016, NFR-002, NFR-004 |
| AD-010 | Queue-driven intake (proposed managed queue) between adapter and engine, with retry and dead-letter | Synchronous adapter → engine call | Buffers legacy bursts and outages, enables autoscaling, no dropped claims | Eventual, not immediate, start of triage | FR-002, NFR-008, NFR-009 |

## 4. System Context
<!-- diagram:context -->
```mermaid
%% System Context: Users, systems of record and the AI service the triage system depends on
flowchart LR
    adjuster(["Claims Adjuster"]):::person
    ops_mgr(["Claims Ops Manager"]):::person
    siu(["SIU Investigator"]):::person
    compliance(["Compliance Reviewer"]):::person
    cct["Commercial Claims Triage"]:::system
    legacy[["Legacy Claims System"]]:::external
    policy_admin[["Policy Admin System"]]:::external
    fraud_data[["Fraud Data Sources"]]:::external
    claude[["Claude API<br/><i>[Anthropic Messages API]</i>"]]:::external
    idp[["Corporate IdP<br/><i>[SSO (proposed)]</i>"]]:::external
    adjuster -->|"Approve / edit / reject outcomes"| cct
    ops_mgr -->|"Cost and routing reports"| cct
    siu -->|"Fraud-signal referrals"| cct
    compliance -->|"Traces and approval records"| cct
    legacy -.->|"New claims + documents"| cct
    cct -.->|"Approved outcome (method TBD, OQ-4)"| legacy
    cct -->|"Read coverages"| policy_admin
    cct -->|"Read fraud indicators"| fraud_data
    cct -->|"Route, extract, analyse, draft [HTTPS]"| claude
    cct -->|"Authenticate users [OIDC]"| idp
    classDef external fill:#999999,stroke:#6B6B6B,color:#fff
    classDef person fill:#08427B,stroke:#073B6F,color:#fff
    classDef system fill:#1168BD,stroke:#0B4884,color:#fff
```
<!-- /diagram:context -->

Four human roles use the system: adjusters approve outcomes, operations managers watch cost and routing, SIU receives fraud referrals, and compliance reads traces. The system reads from the legacy claims system, policy administration and fraud data sources, calls the Claude API for routing and analysis, and authenticates users through the corporate IdP. Payment execution and letter dispatch remain in existing downstream systems; the triage system only sends an approved-outcome event, and how that reaches legacy is still open (OQ-4).

## 5. Logical Architecture
<!-- diagram:containers -->
```mermaid
%% Container Architecture: Deployable building blocks of the triage platform
flowchart LR
    subgraph plat["Commercial Claims Triage platform"]
        adapter["Legacy Adapter<br/><i>[Python service (proposed)]</i>"]:::container
        intake_q[/"Intake / Retry Queue<br/><i>[Managed queue (proposed)]</i>"/]:::queue
        triage_engine["Triage Engine<br/><i>[LangGraph (PRD)]</i>"]:::ai
        tool_svc["Read-only Tool Service<br/><i>[Python API (proposed)]</i>"]:::container
        approval_svc["Approval Service<br/><i>[REST API (proposed)]</i>"]:::container
        approval_ui["Adjuster Workspace<br/><i>[Web app (proposed)]</i>"]:::ui
        reporting["Reporting and Alerting Job<br/><i>[Scheduled job (proposed)]</i>"]:::container
        checkpoint_db[("Checkpoint Store<br/><i>[PostgreSQL (PRD example)]</i>")]:::database
        triage_db[("Triage Records DB<br/><i>[PostgreSQL (proposed)]</i>")]:::database
        trace_store[("Trace and Audit Store<br/><i>[Append-only (proposed)]</i>")]:::database
    end
    subgraph ext["External systems"]
        legacy[["Legacy Claims System"]]:::external
        policy_admin[["Policy Admin System"]]:::external
        fraud_data[["Fraud Data Sources"]]:::external
        claude["Claude API<br/><i>[Messages API]</i>"]:::ai
    end
    legacy -.->|"new claims [legacy API / DB view (TBD)]"| adapter
    adapter -.->|"claim-received event"| intake_q
    intake_q -.->|"start run (thread_id = claim_id)"| triage_engine
    triage_engine -->|"model calls [HTTPS / API key]"| claude
    triage_engine -->|"read tools [REST / mTLS]"| tool_svc
    tool_svc -->|"coverages"| policy_admin
    tool_svc -->|"documents"| legacy
    tool_svc -->|"fraud history"| fraud_data
    triage_engine ==>|"checkpoint every node"| checkpoint_db
    triage_engine ==>|"routing, results, fallbacks"| triage_db
    triage_engine ==>|"traces, tokens, cost"| trace_store
    triage_engine -.->|"approval task on interrupt"| approval_svc
    approval_ui -->|"approve / edit / reject [HTTPS / OIDC]"| approval_svc
    approval_svc -.->|"resume run with decision"| triage_engine
    approval_svc -.->|"approved outcome event"| adapter
    reporting -->|"aggregate metrics"| triage_db
    classDef ai fill:#6B4FBB,stroke:#4E3A8A,color:#fff
    classDef container fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef database fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef external fill:#999999,stroke:#6B6B6B,color:#fff
    classDef queue fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef ui fill:#438DD5,stroke:#3C7FC0,color:#fff
```
<!-- /diagram:containers -->

The adapter decouples the legacy system from the engine through a durable queue, so outages and bursts don't drop claims. All LangGraph logic lives in one Triage Engine container that writes checkpoints, triage records and traces to three separate stores. External reads go through the read-only Tool Service; the Approval Service is the only path back into a paused run, and the only route to a legacy write-back via the adapter.

### 5.1 Building blocks
| ID (diagram) | Name | Type | Responsibility | Technology | Owns data | Satisfies |
|---|---|---|---|---|---|---|
| `adapter` | Legacy Adapter | container | Poll/receive new claims, retry with backoff, publish claim-received events; consume approved-outcome events and write back | Python service (proposed) | ingest watermark, outbox | FR-001, FR-002, FR-014 |
| `intake_q` | Intake / Retry Queue | queue | Durable buffer between adapter and engine; retry and dead-letter | Managed queue (proposed, e.g., SQS / RabbitMQ) | in-flight claim events | FR-002, NFR-008, NFR-009 |
| `triage_engine` | Triage Engine | container (AI) | Run the triage graph: router, simple workflow, orchestrator + workers, approval interrupt, manual-queue fallback; enforce caps and budgets | Python + LangGraph (PRD) | run state (via checkpointer) | FR-003 – FR-011, FR-015 – FR-019 |
| `tool_svc` | Read-only Tool Service | container | Read tools for documents, policy coverages and fraud history; minimise fields; rate-limit calls to legacy | Python REST API (proposed); MCP-compatible later | none (cache optional) | FR-006, FR-010, FR-017, NFR-007 |
| `approval_svc` | Approval Service | container | Create approval and manual-queue tasks, serve evidence, record decisions, resume runs, emit approved-outcome events | REST API (proposed) | approval tasks | FR-011 – FR-014, FR-019, FR-022 |
| `approval_ui` | Adjuster Workspace | ui | Task lists, evidence-first approval view, edit/reject, routing correction; read-only trace view for compliance; SIU referral list | Web app (proposed) | none | FR-012, FR-022, US-006, US-008 |
| `reporting` | Reporting and Alerting Job | container | Daily metrics by route, cost per route, triage time, routing accuracy; cost and regulatory-deadline alerts | Scheduled job (proposed) | report snapshots | FR-020, FR-021, NFR-006 |
| `checkpoint_db` | Checkpoint Store | store | LangGraph checkpoints per thread ID | PostgreSQL checkpointer (PRD example), managed HA | CHECKPOINT | FR-015, NFR-004 |
| `triage_db` | Triage Records DB | store | Claims references, runs, routing decisions and labels, worker results, fraud signals, recommendations, approvals, fallbacks | PostgreSQL (proposed) | all entities in §7 except TRACE_EVENT, CHECKPOINT | FR-003, FR-013, FR-019, FR-020 |
| `trace_store` | Trace and Audit Store | store | Append-only trace of every node, tool call, handoff, model ID, tokens and cost | Append-only store (proposed; OpenTelemetry/LangSmith-style tracing into WORM storage) | TRACE_EVENT | FR-018, NFR-005 |
| `legacy` | Legacy Claims System | external | System of record for claims and documents | existing | claims | FR-001 |
| `policy_admin` | Policy Admin System | external | Policy terms and coverages | existing | policies | FR-006 |
| `fraud_data` | Fraud Data Sources | external | Internal history, industry databases (TBD) | existing (OQ-7) | fraud history | FR-010 |
| `claude` | Claude API | external | Model inference for router, workflow steps and workers | Anthropic Messages API (PRD) | none | FR-003, FR-005, FR-007 |

### 5.2 Triage Engine orchestration
<!-- diagram:orchestration -->
```mermaid
%% Triage Engine: Agent and Workflow Orchestration: Inside the Triage Engine: router, fixed simple workflow, orchestrator-workers path and the shared approval gate. Every node checkpoints; caps and API failures go to the manual queue.
flowchart LR
    router["Router<br/><i>[rules + small Claude model (proposed)]</i>"]:::ai
    route_gate{"Simple and confident?"}:::gate
    subgraph simple["Simple path: fixed workflow"]
        extract["Extract claim fields"]:::ai
        val_gate{"Extraction valid?"}:::gate
        coverage_chk["Check coverage (cite sections)"]:::ai
        draft_simple["Draft outcome"]:::ai
    end
    subgraph complex["Complex path: orchestrator-workers"]
        orchestrator["Orchestrator"]:::ai
        w_docs["Documents Worker"]:::ai
        w_cov["Coverage Worker"]:::ai
        w_fraud["Fraud-signal Worker"]:::ai
        merge["Orchestrator Merge"]:::component
        w_draft["Drafting Worker"]:::ai
    end
    subgraph hitl["Human in the loop"]
        approval_gate{"Approval Gate (interrupt + checkpoint)"}:::gate
        adjuster_review(["Adjuster Review"]):::human
        manual_q(["Manual Queue (reason + last step)"]):::human
    end
    router --> route_gate
    route_gate -->|"yes"| extract
    route_gate -->|"complex or low confidence"| orchestrator
    extract --> val_gate
    val_gate -->|"yes"| coverage_chk
    val_gate -.->|"no"| manual_q
    coverage_chk --> draft_simple
    orchestrator -->|"parallel"| w_docs
    orchestrator -->|"parallel"| w_cov
    orchestrator -->|"parallel"| w_fraud
    w_docs --> merge
    w_cov --> merge
    w_fraud --> merge
    merge --> w_draft
    draft_simple --> approval_gate
    w_draft --> approval_gate
    approval_gate -->|"pause"| adjuster_review
    orchestrator -.->|"cap / budget / API failure"| manual_q
    classDef ai fill:#6B4FBB,stroke:#4E3A8A,color:#fff
    classDef component fill:#85BBF0,stroke:#5D82A8,color:#000
    classDef gate fill:#F5A623,stroke:#B57A14,color:#000
    classDef human fill:#FFE6CC,stroke:#D79B00,color:#000
```
<!-- /diagram:orchestration -->

Control branches in exactly two places before approval: the router gate (simple and confident, otherwise complex) and the extraction validation gate on the simple path. Documents, coverage and fraud-signal workers run in parallel and each writes only its own state key; only the merge node combines them, marking any failed worker's analysis as incomplete. Every path converges on one approval gate, and every node can drop to the manual queue (only the main ones are drawn) when a validation, cap, budget or API failure occurs.

| ID (diagram) | Component | Model / logic | Output (state key) | Limits | Satisfies |
|---|---|---|---|---|---|
| `router` | Router | Rules, then smaller Claude model with structured output (proposed) | `routing` | 1 call, retry once | FR-003, FR-004 |
| `route_gate` | Route gate | Deterministic | — | — | FR-004 |
| `extract` | Extract claim fields | Smaller model, forced tool schema | `extraction` | retry once on schema error | FR-005 |
| `val_gate` | Extraction valid? | Schema + business rules (e.g., loss date present) | — | — | FR-005, US-003 |
| `coverage_chk` | Coverage check | Model + policy tool; must cite section IDs | `coverage` | — | FR-006 |
| `draft_simple` | Draft outcome | Model | `draft` | — | FR-005 |
| `orchestrator` | Orchestrator | Capable model; builds structured handoffs | `plan` | iteration cap, run token budget | FR-007, FR-016 |
| `w_docs` | Documents worker | Capable model + document tool | `docs` | per-worker cap/budget | FR-008 |
| `w_cov` | Coverage worker | Capable model + policy tool | `coverage` | per-worker cap/budget | FR-008, FR-006 |
| `w_fraud` | Fraud-signal worker | Capable model + fraud tool; evidence per indicator | `fraud` | per-worker cap/budget | FR-010 |
| `merge` | Orchestrator merge | Code, not a model | `merged` | — | FR-009, US-004 |
| `w_draft` | Drafting worker | Capable model | `draft` | per-worker cap/budget | FR-007 |
| `approval_gate` | Approval gate | LangGraph `interrupt` after checkpoint | `approval` | — | FR-011 |
| `adjuster_review` | Adjuster review | Human via workspace | `approval` | — | FR-012, FR-013 |
| `manual_q` | Manual queue | Fallback node; records reason + last step | `fallback` | — | FR-016, FR-017, FR-019 |

## 6. Key Flows
### 6.1 Ingest and route a new claim (US-001, US-002)
<!-- diagram:seq_intake -->
```mermaid
%% Sequence: ingest and route a new claim
sequenceDiagram
    autonumber
    participant Leg as Legacy Claims System
    participant Ad as Legacy Adapter
    participant Q as Intake / Retry Queue
    participant Eng as Triage Engine
    participant LLM as Claude API
    participant CP as Checkpoint Store
    participant Ops as Ops alerting
    Ad->>Leg: poll new claims since watermark
    alt legacy available
        Leg-->>Ad: claim, policy ref, loss details, doc refs
        Ad-)Q: claim-received (idempotency key = claim_id)
    else unavailable after backoff retries
        Ad-)Q: re-queue claim for retry
        Ad-)Ops: operations alert
    end
    Q-)Eng: start run, thread_id = claim_id
    Eng->>Eng: apply deterministic routing rules
    Eng->>LLM: classify ambiguous claim (structured output)
    LLM-->>Eng: route, reason, confidence
    Note over Eng: confidence below threshold => complex, never simple (FR-004)
    Eng->>CP: checkpoint routing decision
```
<!-- /diagram:seq_intake -->

- **Trigger:** the adapter's poll (or a push from legacy, if available) finds a new claim.
- **Happy path:** the adapter publishes an idempotent claim-received event; the engine starts a run with `thread_id = claim_id`, applies routing rules, asks the model only for undecided claims, and checkpoints the decision with reason and confidence.
- **Failure handling:** legacy read failures retry with exponential backoff, then re-queue with an ops alert; the queue's dead-letter catches poison messages. Low-confidence classifications go to complex (or manual, pending OQ-3).

### 6.2 Simple-claim workflow (US-003)
<!-- diagram:seq_simple -->
```mermaid
%% Sequence: simple-claim workflow
sequenceDiagram
    autonumber
    participant Eng as Triage Engine
    participant LLM as Claude API
    participant Tools as Read-only Tool Service
    participant CP as Checkpoint Store
    participant DB as Triage Records DB
    participant Appr as Approval Service
    Eng->>Tools: get claim documents
    Tools-->>Eng: documents
    Eng->>LLM: extract fields (forced tool schema)
    LLM-->>Eng: extracted fields
    Eng->>CP: checkpoint after extract
    alt validation fails after one retry
        Eng->>DB: fallback: reason + last step
        Eng-)Appr: manual-queue task
    else valid
        Eng->>Tools: get policy coverages
        Tools-->>Eng: coverage sections
        Eng->>LLM: coverage check with section citations
        Eng->>LLM: draft recommendation
        Eng->>CP: checkpoint, interrupt at approval gate
        Eng-)Appr: approval task
    end
```
<!-- /diagram:seq_simple -->

- **Trigger:** routing result is simple with confidence above threshold.
- **Happy path:** documents → extract (forced schema) → validate → coverage check with cited sections → draft → checkpoint and interrupt for approval.
- **Failure handling:** a schema failure gets one retry with the errors fed back; persistent failure writes a FALLBACK record and creates a manual-queue task. Tool and model calls retry with backoff (FR-017).

### 6.3 Complex claim with specialist workers (US-004, US-006, US-007)
<!-- diagram:seq_complex -->
```mermaid
%% Sequence: complex claim with specialist workers
sequenceDiagram
    autonumber
    participant Orc as Orchestrator
    participant Doc as Documents Worker
    participant Cov as Coverage Worker
    participant Fr as Fraud-signal Worker
    participant Dr as Drafting Worker
    participant Tools as Read-only Tool Service
    participant CP as Checkpoint Store
    Note over Orc: iteration cap + token budget per worker and per run
    par documents
        Orc->>Doc: handoff: task, inputs, return format
        Doc->>Tools: read documents
        Doc->>CP: write state key docs
    and coverage
        Orc->>Cov: handoff: task, inputs, return format
        Cov->>Tools: read policy coverages
        Cov->>CP: write state key coverage
    and fraud signals
        Orc->>Fr: handoff: task, inputs, return format
        Fr->>Tools: read fraud history
        Fr->>CP: write state key fraud (indicators + evidence)
    end
    Orc->>CP: merge worker keys
    alt a worker failed after retries
        Note over Orc: analysis marked incomplete, claim flagged for adjuster
    else cap, budget or API failure on the run
        Orc->>CP: fallback to manual queue with reason
    end
    Orc->>Dr: handoff merged findings + SIU flag
    Dr-->>Orc: draft outcome
    Orc->>CP: checkpoint, interrupt at approval gate
```
<!-- /diagram:seq_complex -->

- **Trigger:** routing result is complex or low confidence.
- **Happy path:** the orchestrator sends structured handoffs (task, inputs, return format) to three workers in parallel; each writes its own state key; the merge node combines them, the SIU flag is set if the fraud score exceeds the configured threshold, and the drafting worker produces the outcome before the approval interrupt.
- **Failure handling:** a failed worker yields an `incomplete` result and the claim is flagged for the adjuster rather than presented as complete; hitting an iteration cap, token budget or exhausted API retries ends the run in the manual queue with its trace.

### 6.4 Adjuster approval and resume (US-005, US-007, US-008)
<!-- diagram:seq_approval -->
```mermaid
%% Sequence: adjuster approval and resume
sequenceDiagram
    autonumber
    actor Adj as Claims Adjuster
    participant UI as Adjuster Workspace
    participant Appr as Approval Service
    participant Eng as Triage Engine
    participant CP as Checkpoint Store
    participant DB as Triage Records DB
    participant Ad as Legacy Adapter
    Adj->>UI: open approval task (SSO)
    UI->>Appr: get recommendation, evidence, signals, draft
    Adj->>UI: approve, edit or reject (+ route correction)
    UI->>Appr: submit decision
    Appr->>DB: record decision, identity, edits, reason
    Appr->>Eng: resume thread_id with decision
    Eng->>CP: load last checkpoint
    alt approved or edited
        Eng->>DB: final outcome = adjuster version
        Eng-)Ad: approved outcome event
    else rejected
        Eng->>DB: no outcome issued, back to adjuster queue
    end
    Note over Eng,CP: engine crash at any point: restart resumes same thread_id from last checkpoint
```
<!-- /diagram:seq_approval -->

- **Trigger:** an approval task appears in the adjuster's workspace.
- **Happy path:** the adjuster reviews evidence-first, approves or edits; the Approval Service records decision, identity, timestamp and edits, then resumes the paused thread; the engine stores the adjuster's version as final and emits an approved-outcome event to the adapter.
- **Failure handling:** a rejection records the reason and issues no outcome. If the engine crashes before or after resume, the restarted worker loads the last checkpoint for the same thread ID; resume is idempotent on the approval ID, so a double submit doesn't emit two outcomes.

## 7. Data Architecture
<!-- diagram:data_model -->
```mermaid
%% Logical Data Model
erDiagram
    CLAIM_REF {
        string claim_id PK "legacy claim ID"
        string policy_ref
        string loss_summary "PII"
        timestamp received_at
        timestamp regulatory_due_at "OQ-5"
    }
    TRIAGE_RUN {
        uuid run_id PK
        string claim_id FK
        string thread_id UK
        enum route
        enum status
        decimal total_cost
    }
    ROUTING_DECISION {
        uuid decision_id PK
        uuid run_id FK
        enum route
        string reason
        decimal confidence
        string router_version
    }
    ROUTING_LABEL {
        uuid label_id PK
        uuid decision_id FK
        enum corrected_route
        string adjuster_id
    }
    WORKER_RESULT {
        uuid result_id PK
        uuid run_id FK
        enum state_key "docs, coverage, fraud, draft"
        enum status "complete or incomplete"
        json payload "may hold PII"
    }
    FRAUD_SIGNAL {
        uuid signal_id PK
        uuid run_id FK
        string indicator
        string evidence_ref
        decimal score
    }
    RECOMMENDATION {
        uuid rec_id PK
        uuid run_id FK
        enum outcome "pay, deny, refer"
        decimal amount
        json cited_sections
        boolean siu_flag
    }
    APPROVAL {
        uuid approval_id PK
        uuid rec_id FK
        string adjuster_id
        enum decision
        decimal edited_amount
        string reason
        timestamp decided_at
    }
    FALLBACK {
        uuid fallback_id PK
        uuid run_id FK
        string reason
        string last_step
    }
    TRACE_EVENT {
        uuid event_id PK
        uuid run_id FK
        string node
        string model_id
        int tokens
        decimal cost
        timestamp ts
    }
    CHECKPOINT {
        string thread_id PK
        string checkpoint_id PK
        json state "LangGraph-managed"
    }
    CLAIM_REF ||--|{ TRIAGE_RUN : "triaged by"
    TRIAGE_RUN ||--|| ROUTING_DECISION : "routed by"
    ROUTING_DECISION ||--o{ ROUTING_LABEL : "corrected by"
    TRIAGE_RUN ||--o{ WORKER_RESULT : "produces"
    TRIAGE_RUN ||--o{ FRAUD_SIGNAL : "raises"
    TRIAGE_RUN ||--o| RECOMMENDATION : "drafts"
    RECOMMENDATION ||--o| APPROVAL : "decided by"
    TRIAGE_RUN ||--o{ FALLBACK : "falls back"
    TRIAGE_RUN ||--|{ TRACE_EVENT : "traced by"
    TRIAGE_RUN ||--|{ CHECKPOINT : "checkpointed as"
```
<!-- /diagram:data_model -->

| Entity | Purpose | Classification | Retention | System of record |
|---|---|---|---|---|
| CLAIM_REF | Reference to the legacy claim, minimal loss summary, regulatory due date | Confidential / PII | TBD: OQ-6 | Legacy (this system holds a reference copy) |
| TRIAGE_RUN | One triage attempt per claim run; route, status, total cost | Internal | TBD: OQ-6 | this system |
| ROUTING_DECISION | Route, reason, confidence, router version | Internal | TBD: OQ-6 | this system |
| ROUTING_LABEL | Adjuster corrections used as ground truth | Internal | Life of router + eval set | this system |
| WORKER_RESULT | Per-state-key worker output and completeness | Confidential / PII | TBD: OQ-6 | this system |
| FRAUD_SIGNAL | Indicator, evidence reference, score | Confidential / PII (sensitive) | TBD: OQ-6; SIU policy | this system |
| RECOMMENDATION | Draft outcome, amount, cited sections, SIU flag | Confidential | TBD: OQ-6 | this system |
| APPROVAL | Adjuster decision, identity, edits, reason, time | Confidential; regulatory record | Regulatory period (OQ-6) | this system |
| FALLBACK | Reason and last completed step for manual-queue runs | Internal | TBD: OQ-6 | this system |
| TRACE_EVENT | Node, tool call, handoff, model ID, tokens, cost | Confidential (may hold PII in tool I/O) | Regulatory period (OQ-6) | this system (trace store) |
| CHECKPOINT | LangGraph state per thread | Confidential / PII | Until run closes + short grace (proposed 30 days), then purge | this system (checkpointer) |

Claims, policies and documents stay in their systems of record; the triage platform keeps only what's needed for triage, audit and reporting. Health information may appear in some commercial claims (e.g., injury reports); it's treated under the same PII controls until compliance confirms otherwise (OQ-10).

### 7.1 Triage run lifecycle
<!-- diagram:claim_states -->
```mermaid
%% Triage Run Lifecycle
stateDiagram-v2
    direction LR
    state "Received" as received
    state "Ingest Retry" as ingest_retry
    state "Routing" as routing
    state "Simple Triage" as simple_triage
    state "Complex Triage" as complex_triage
    state "Awaiting Approval" as awaiting_approval
    state "Manual Queue" as manual
    state "Approved" as approved
    state "Rejected" as rejected
    state "Outcome Sent" as outcome_sent
    [*] --> received : adapter ingests
    received --> ingest_retry : legacy read fails
    ingest_retry --> received : retry succeeds
    received --> routing : run starts
    routing --> simple_triage : simple + confident
    routing --> complex_triage : complex or low confidence
    simple_triage --> awaiting_approval : draft ready
    complex_triage --> awaiting_approval : draft ready
    simple_triage --> manual : validation fails
    complex_triage --> manual : cap / budget / API failure
    awaiting_approval --> approved : approve or edit
    awaiting_approval --> rejected : reject
    approved --> outcome_sent : event to adapter
    outcome_sent --> [*]
    rejected --> [*] : adjuster handles
    manual --> [*] : adjuster handles
```
<!-- /diagram:claim_states -->

The status on TRIAGE_RUN follows this lifecycle. Every terminal path either records an approved outcome or hands the claim to a human with a reason; there's no state where the system closes a claim on its own. `Awaiting Approval` can last days, which is why checkpoints are durable and the deadline monitor watches this state.

## 8. Integration Architecture
<!-- diagram:integration -->
```mermaid
%% Integration View: One edge per interface, labelled with protocol and authentication (proposed unless the PRD names it)
flowchart LR
    subgraph plat["Commercial Claims Triage platform"]
        adapter["Legacy Adapter"]:::container
        tool_svc["Read-only Tool Service"]:::container
        triage_engine["Triage Engine"]:::ai
        approval_svc["Approval Service"]:::container
        reporting["Reporting and Alerting Job"]:::container
    end
    subgraph carrier["Carrier systems"]
        legacy[["Legacy Claims System"]]:::external
        policy_admin[["Policy Admin System"]]:::external
        fraud_data[["Fraud Data Sources"]]:::external
        idp[["Corporate IdP"]]:::external
        ops_alert[["Ops Alerting / Work-queue Tool"]]:::external
    end
    subgraph third["Third parties"]
        claude["Claude API"]:::ai
    end
    adapter -->|"INT-001 read claims + docs [legacy API or DB view / service account]"| legacy
    adapter -.->|"INT-002 write approved outcome [TBD OQ-4]"| legacy
    tool_svc -->|"INT-003 coverages [REST / OAuth2 client creds]"| policy_admin
    tool_svc -->|"INT-004 fraud history [REST or SQL read replica / TBD OQ-7]"| fraud_data
    triage_engine -->|"INT-005 model calls [HTTPS / API key from vault]"| claude
    approval_svc -->|"INT-006 user auth [OIDC / SAML SSO]"| idp
    approval_svc -.->|"INT-007 tasks mirror (optional) [REST / webhook]"| ops_alert
    reporting -.->|"INT-008 cost and SLA alerts [webhook / email]"| ops_alert
    classDef ai fill:#6B4FBB,stroke:#4E3A8A,color:#fff
    classDef container fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef external fill:#999999,stroke:#6B6B6B,color:#fff
```
<!-- /diagram:integration -->

| ID | Interface | From → To | Protocol / format | AuthN / AuthZ | Pattern (sync/async, frequency) | Error handling | Satisfies |
|---|---|---|---|---|---|---|---|
| INT-001 | Read new claims and documents | `adapter` → `legacy` (and `tool_svc` → `legacy` for documents) | Legacy API or read-only DB view (TBD with client IT) | Service account from vault, least privilege | Poll every N minutes (proposed 5) or push if available | Exponential backoff, re-queue, ops alert; respect rate limits | FR-001, FR-002 |
| INT-002 | Write approved outcome | `adapter` → `legacy` | TBD (OQ-4) | Separate write service account | Async, per approved claim, via outbox | Retry with idempotency key = approval ID; DLQ + alert | FR-014 |
| INT-003 | Policy coverages | `tool_svc` → `policy_admin` | REST/JSON (proposed) | OAuth2 client credentials (proposed) | Sync, per claim | Timeout, 3 retries with backoff, then fallback | FR-006 |
| INT-004 | Fraud history | `tool_svc` → `fraud_data` | TBD (OQ-7) | Read-only credentials | Sync, complex claims only | Retry, then worker result `incomplete` | FR-010 |
| INT-005 | Model inference | `triage_engine` → `claude` | HTTPS / Messages API, structured outputs and tool use | API key from vault, via egress proxy | Sync, per node | Retry 429/5xx with backoff; budget check before each call; then manual queue | FR-003, FR-005, FR-007, FR-017 |
| INT-006 | User authentication | `approval_svc` → `idp` | OIDC / SAML SSO | SSO + MFA; roles from IdP groups | Per session | Fail closed | NFR-007 |
| INT-007 | Work-queue mirror (optional) | `approval_svc` → `ops_alert` | REST / webhook | API token from vault | Async on task create/close | Retry; workspace stays the source of truth | PRD §13 work-queue tool |
| INT-008 | Alerts | `reporting` → `ops_alert` | Webhook / email | Token from vault | Daily + on threshold | Retry; alert on alert failure via platform monitoring | FR-021, NFR-006 |
| INT-009 | Engine ↔ tool service | `triage_engine` → `tool_svc` | REST/JSON over mTLS | Service identity; read scopes only | Sync, per tool call | Retry with backoff; tool output validated and treated as untrusted | FR-017, NFR-007 |

## 9. Deployment Architecture
<!-- diagram:deployment -->
```mermaid
%% Deployment View: Proposed cloud-neutral production topology; dev and test mirror it with synthetic or masked data
flowchart LR
    subgraph onprem["Carrier data centre / network"]
        legacy[["Legacy Claims System"]]:::external
        policy_admin[["Policy Admin System"]]:::external
    end
    subgraph web["Cloud account (prod) / DMZ subnet"]
        api_gw["API Gateway / WAF"]:::infra
        approval_ui["Adjuster Workspace"]:::ui
    end
    subgraph app["Cloud account (prod) / private app subnet: container platform"]
        adapter["Legacy Adapter<br/><i>[1-2 replicas]</i>"]:::container
        intake_q[/"Intake / Retry Queue"/]:::queue
        triage_engine["Triage Engine<br/><i>[N workers, autoscale on queue depth]</i>"]:::ai
        tool_svc["Read-only Tool Service"]:::container
        approval_svc["Approval Service"]:::container
        reporting["Reporting and Alerting Job<br/><i>[daily schedule]</i>"]:::container
    end
    subgraph data["Cloud account (prod) / private data subnet"]
        checkpoint_db[("Checkpoint Store<br/><i>[managed PostgreSQL, HA]</i>")]:::database
        triage_db[("Triage Records DB<br/><i>[managed PostgreSQL, HA]</i>")]:::database
        trace_store[("Trace and Audit Store<br/><i>[WORM / append-only]</i>")]:::database
    end
    subgraph shared["Shared services"]
        idp[["Corporate IdP"]]:::external
        vault["Secrets Vault"]:::infra
    end
    subgraph third["Third-party SaaS"]
        claude["Claude API"]:::ai
    end
    approval_ui -->|"[HTTPS]"| api_gw
    api_gw -->|"[HTTPS / JWT]"| approval_svc
    adapter -->|"private link / VPN [TLS]"| legacy
    tool_svc -->|"private link / VPN [TLS]"| policy_admin
    adapter -.-> intake_q
    intake_q -.-> triage_engine
    triage_engine -->|"[mTLS]"| tool_svc
    triage_engine ==> checkpoint_db
    triage_engine ==> trace_store
    approval_svc ==> triage_db
    reporting --> triage_db
    triage_engine -->|"egress proxy [HTTPS]"| claude
    vault -.->|"secrets at runtime"| triage_engine
    api_gw -->|"token validation [OIDC]"| idp
    classDef ai fill:#6B4FBB,stroke:#4E3A8A,color:#fff
    classDef container fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef database fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef external fill:#999999,stroke:#6B6B6B,color:#fff
    classDef infra fill:#F5F5F5,stroke:#666666,color:#333
    classDef queue fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef ui fill:#438DD5,stroke:#3C7FC0,color:#fff
```
<!-- /diagram:deployment -->

| Environment | Purpose | Notes |
|---|---|---|
| dev | Engineering, prompt iteration | Synthetic claims only; MemorySaver allowed locally, Postgres checkpointer in shared dev |
| test / eval | Integration tests, router eval set, cost and load tests | Masked historical claims with adjuster labels; legacy stub or test instance |
| prod | Live triage | Real PII; private connectivity to carrier network; HA databases |

Proposed runtime: a container platform in a private app subnet of the carrier's cloud account (cloud-neutral; no platform is named in the PRD). The Triage Engine runs as N stateless workers consuming the intake queue and scales on queue depth and approval-resume traffic; any worker can resume any thread because state is in the checkpointer. Databases are managed PostgreSQL with HA in a private data subnet; the trace store is append-only/WORM. Connectivity to the legacy and policy systems uses a private link or VPN; Claude API traffic leaves through an egress proxy only. A single region is assumed; DR beyond backups and point-in-time recovery depends on the availability decision (OQ-11).

## 10. Security Architecture
<!-- diagram:security -->
```mermaid
%% Security and Trust Boundaries: Where claimant PII crosses trust boundaries and what protects each crossing
flowchart LR
    subgraph users["Corporate users (SSO)"]
        adjuster(["Claims Adjuster"]):::person
        idp[["Corporate IdP"]]:::external
    end
    subgraph platform["Triage platform trust zone"]
        api_gw["API Gateway / WAF"]:::infra
        approval_svc["Approval Service"]:::container
        triage_engine["Triage Engine"]:::ai
        tool_svc["Read-only Tool Service"]:::container
        adapter["Legacy Adapter"]:::container
        vault["Secrets Vault"]:::infra
    end
    subgraph restricted["Restricted data zone (PII, encrypted AES-256)"]
        checkpoint_db[("Checkpoint Store")]:::database
        triage_db[("Triage Records DB")]:::database
        trace_store[("Trace and Audit Store")]:::database
    end
    subgraph carrier["Carrier systems of record"]
        legacy[["Legacy Claims System"]]:::external
    end
    subgraph third["Untrusted / third-party: model provider"]
        claude["Claude API"]:::ai
    end
    adjuster -->|"SSO + MFA"| idp
    adjuster -->|"bearer token [TLS 1.2+]"| api_gw
    api_gw -->|"authz: role + claim assignment [JWT]"| approval_svc
    approval_svc -->|"resume (service identity) [mTLS]"| triage_engine
    triage_engine -->|"read-only tool calls [mTLS]"| tool_svc
    triage_engine -->|"minimum-necessary claim data, no retention terms (OQ-9) [TLS 1.2+]"| claude
    tool_svc -->|"read service account [TLS]"| legacy
    adapter -->|"write after recorded approval only [TLS]"| legacy
    triage_engine ==>|"encrypted at rest"| checkpoint_db
    approval_svc ==>|"decision + identity"| triage_db
    triage_engine ==>|"audit events"| trace_store
    vault -.->|"API key, DB creds"| triage_engine
    classDef ai fill:#6B4FBB,stroke:#4E3A8A,color:#fff
    classDef container fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef database fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef external fill:#999999,stroke:#6B6B6B,color:#fff
    classDef infra fill:#F5F5F5,stroke:#666666,color:#333
    classDef person fill:#08427B,stroke:#073B6F,color:#fff
    style users stroke:#CC0000,stroke-width:2px,stroke-dasharray:6 3,fill:none
    style platform stroke:#CC0000,stroke-width:2px,stroke-dasharray:6 3,fill:none
    style restricted stroke:#CC0000,stroke-width:2px,stroke-dasharray:6 3,fill:none
    style carrier stroke:#CC0000,stroke-width:2px,stroke-dasharray:6 3,fill:none
```
<!-- /diagram:security -->

| Concern | Design |
|---|---|
| Identity & authentication | Corporate IdP SSO with MFA for all users; service identities (mTLS) between platform services |
| Authorisation | RBAC roles: adjuster (assigned claims only), SIU (flagged claims), compliance (read-only traces/approvals), ops (reports), platform engineer (no PII by default); tool service exposes read scopes only; only the adapter holds legacy write credentials |
| Secrets | Vault-managed API key and DB/service credentials injected at runtime; rotation per carrier policy; none in code or config repos |
| Data protection | TLS 1.2+ in transit; AES-256 at rest for all three stores (NFR-007); field minimisation in tool service so models see only the fields a step needs; PII redaction in logs outside the trace store |
| AI-specific controls | Claim documents are untrusted input (prompt-injection risk): system prompts separate instructions from document content, tools are read-only, outputs validated against schema and business rules, no tool can trigger payouts; approval gate on every outcome; fraud signals require evidence (BR-006) |
| Audit | Every node, tool call, model call, approval and data access written to the append-only trace/audit store with user or service identity; retention per OQ-6 |
| Compliance | State unfair-claims-settlement rules via regulatory due dates and escalation (NFR-006, OQ-5); data processing terms with the model provider covering claimant PII and retention (OQ-9); quarterly fairness review data (NFR-010) |

## 11. Observability and Operations
| Signal | What | Where | Alert when |
|---|---|---|---|
| Traces | Per-claim trace: nodes, handoffs, tool I/O, model ID, prompt version, tokens, cost | `trace_store` (+ tracing UI) | Missing trace for a closed run |
| Metrics | Queue depth, run latency per route, model 429/5xx rate, cap/budget hits, manual-queue rate | Platform monitoring (proposed) | Queue depth or latency threatens NFR-001; manual-queue rate spike |
| Cost | Average cost per claim by route | `reporting` over `triage_db` | Simple > $0.40 or complex > $3.00 for the period (FR-021) |
| Quality | Routing accuracy vs adjuster labels; incomplete-analysis rate; edit rate on drafts | `reporting` | Accuracy < 94 % (NFR-003) |
| Compliance | Claims approaching regulatory deadline in any non-terminal state | `reporting` deadline monitor | Due within configured window (OQ-5) |
| Ingest | Adapter backoff/retry, DLQ size | Platform monitoring | Any DLQ message; legacy unavailable > N minutes |

Runbooks: legacy outage (queue buffers, ops alert), model provider outage (runs park at last checkpoint, resume on recovery), cost spike (tighten budgets, inspect traces), DLQ triage. Ownership: platform team on-call for services; claims operations owns manual queue and SLA escalations.

## 12. NFR Realisation
| NFR ID | Target | How the architecture meets it | How it will be verified |
|---|---|---|---|
| NFR-001 | Median ≤ 4 h; simple ≤ 5 min processing | Queue-driven autoscaled `triage_engine`; parallel workers (AD-003); simple path is three model calls | Load test at 2× volume; production latency metric per route |
| NFR-002 | ≤ $0.40 / ≤ $3.00 per claim | Route-first (AD-002), model tiering (AD-008), budgets (AD-009), prompt caching of stable policy/system prefixes | Cost per claim from traces on eval set before launch; daily report after |
| NFR-003 | Routing ≥ 94 % | Hybrid router, low-confidence → complex, labels from `ROUTING_LABEL` | Offline eval on labelled historical claims; monthly accuracy report |
| NFR-004 | 0 runs past cap; 100 % resumable | Caps checked before each model call; Postgres checkpointer per node; idempotent resume | Chaos test: kill engine mid-run and resume; unit tests on cap enforcement |
| NFR-005 | 100 % trace + approval record | Trace written per node; outcome event requires APPROVAL row | Daily reconciliation job: closed runs without trace or approval = 0 |
| NFR-006 | State deadlines met | `regulatory_due_at` on CLAIM_REF; deadline monitor and escalation | Compliance review of deadline report; test cases per state rule once known |
| NFR-007 | TLS 1.2+, AES-256, RBAC, logged | Restricted data zone, vault, SSO + RBAC, audit events (§10) | Security review and pen test; access-log audit |
| NFR-008 | 2× volume | Stateless services, horizontal engine workers, queue buffering | Load test at 2× peak (volume from OQ-8) |
| NFR-009 | 99.5 % business hours | HA databases, multi-replica services, durable queue | Availability SLO dashboard; failover test |
| NFR-010 | Quarterly fairness review | Routing and fraud-signal reasons retained; export for analysis | Quarterly review report signed off by compliance |

## 13. Resilience and Failure Modes
| Failure | Detection | Response | Data impact |
|---|---|---|---|
| Legacy system unavailable | Adapter read errors | Backoff retries, re-queue, ops alert (FR-002) | None: claims stay in legacy until read |
| Claude API 429 / 5xx / timeout | Client errors in engine | Retry with backoff; then park run at checkpoint or fall back to manual queue (FR-017) | None: checkpointed |
| Engine worker crash | Container restart, message redelivery | New worker resumes same thread ID from last checkpoint (FR-015) | None |
| Iteration cap or token budget hit | Engine budget check | Stop, FALLBACK record, manual queue with trace (FR-016) | Partial results kept for adjuster |
| Worker fails after retries | Worker result status | Mark analysis incomplete, flag claim (US-004) | Missing analysis visible, not hidden |
| Invalid model output | Schema / rule validation | One retry with errors; then manual queue (FR-005) | None |
| Duplicate claim event | Idempotency key on claim ID | Ignore duplicate; single thread per claim | None |
| Double approval submit | Idempotency on approval ID | Single resume, single outcome event | None |
| Checkpoint DB outage | DB health checks | Engine pauses consumption; queue buffers; HA failover | Runs resume after recovery |
| Write-back to legacy fails | Adapter outbox retry / DLQ | Retry, alert, manual reconciliation | Approved outcome retained in outbox |
| Prompt injection in a claim document | Output validation, anomaly in tool requests | Tools are read-only; output rejected or claim to manual queue | None: no write path from the model |

## 14. Implementation Guidance
### 14.1 Build sequence
| Phase | Scope (components / FRs) | Exit criteria |
|---|---|---|
| 1 | Walking skeleton: `adapter` (read), `intake_q`, `triage_engine` with router + simple path, `checkpoint_db`, `trace_store`, approval interrupt with a minimal `approval_ui` (FR-001 – FR-006, FR-011 – FR-015, FR-018) | A synthetic simple claim flows end to end, pauses, is approved, and has a full trace; crash/resume test passes |
| 2 | Router evaluation and hardening: rules + model, thresholds, labelled eval set (FR-003, FR-004, FR-022) | Routing accuracy ≥ 94 % offline; cost per simple claim ≤ $0.40 |
| 3 | Complex path: orchestrator, three parallel workers, merge, drafting worker, `tool_svc` with policy and fraud tools, caps and budgets (FR-007 – FR-010, FR-016, FR-017) | Complex claims eval: complete merged results, cost ≤ $3.00, no runs past cap |
| 4 | Approval Service full feature set, SIU flag, write-back via adapter (pending OQ-4), RBAC and SSO (FR-012 – FR-014, US-006) | UAT with adjusters; security review passed |
| 5 | Reporting, cost and deadline alerts, fairness export, load test at 2× (FR-020, FR-021, NFR-006, NFR-008, NFR-010) | Reports match reconciliation; load test meets NFR-001 |

### 14.2 Engineering notes
- One LangGraph graph with two subgraphs (simple, complex) and a shared approval node; state is a typed schema with one key per worker and a reducer only on the merge key.
- `thread_id = claim_id` (plus a run suffix if re-triage is allowed); all writes downstream carry idempotency keys (claim ID for ingest, approval ID for outcomes).
- Model IDs, per-model prices, caps, budgets, routing thresholds and SIU threshold live in configuration, not code; log the config version on every trace.
- Prompts are versioned files; the prompt version is recorded per model call.
- Use structured outputs / forced tool schemas for every model step, validated with a schema library (e.g., Pydantic, proposed).
- Use prompt caching for stable system prompts and policy text; consider the batch API for non-urgent re-triage or eval runs.
- The Mermaid sources in `diagrams/*.mmd` are the code-adjacent copies of every diagram; keep them in the repo next to the code they describe. Edit `diagrams/diagrams.spec.json` and rebuild rather than editing the `.drawio` or `.mmd` files directly.

## 15. Risks, Assumptions and Open Questions
### 15.1 Architecture risks
| ID | Risk | Impact | Likelihood | Mitigation |
|---|---|---|---|---|
| AR-001 | Simple/complex criteria not defined in time; router can't hit 94 % | H | M | Start with conservative rules (most claims complex), tune with labels (AD-002); OQ-2 |
| AR-002 | Complex-path cost exceeds $3.00 | M | M | Budgets (AD-009), tiering (AD-008), caching; cost alerts |
| AR-003 | Legacy integration limits (no API, low rate limits) delay phase 1 | H | M | Tool service and adapter rate-limit; agree read method with client IT early |
| AR-004 | Long-lived paused runs grow checkpoint store | L | M | Purge checkpoints after closure + grace; index by thread ID |
| AR-005 | Prompt injection through claim documents skews recommendations | M | L | Untrusted-content handling, read-only tools, evidence-first approval view |
| AR-006 | Automation bias: adjusters rubber-stamp drafts | H | M | Evidence-first UI, incomplete-analysis flags, sampling audits (PRD §14) |
| AR-007 | Claimant PII sent to model provider without suitable terms | H | L | Data processing terms and retention agreed before prod (OQ-9); field minimisation |

### 15.2 Assumptions
- Python as the implementation language (LangGraph's primary SDK); not stated in the PRD.
- Managed queue, container platform, managed PostgreSQL for triage records, append-only trace store, egress proxy, secrets vault and API gateway are **proposed**, cloud-neutral choices.
- Model tiering (smaller model for router and simple path) is **proposed** to meet NFR-002; specific model IDs are chosen at build time and kept in config.
- The adjuster workspace is a new thin web app; an existing work-queue tool, if any, gets tasks mirrored (INT-007).
- Approved outcomes are sent to legacy by the adapter as an event; the write mechanism is unresolved (OQ-4).
- Checkpoints are purged after a run closes (proposed 30 days); the durable audit record is the trace store plus triage records.
- Commercial claims may contain health information (injury); treated as PII-plus until compliance confirms.

### 15.3 Open questions
| # | Question | Blocks | Owner |
|---|---|---|---|
| OQ-1 | Is the triage-time target 2 days → 4 hours? (PRD OQ-1) | NFR-001 load test targets | Engagement lead |
| OQ-2 | What criteria define a simple claim? (PRD OQ-2) | `router` rules, AD-002, NFR-003 | Claims leadership |
| OQ-3 | Low-confidence routing: complex path or manual queue? (PRD OQ-3) | `route_gate`, cost model | Claims operations |
| OQ-4 | How do approved outcomes reach legacy? (PRD OQ-4) | INT-002, AD-007 | Client IT |
| OQ-5 | Which states' regulations and deadlines apply? (PRD OQ-5) | Deadline monitor, NFR-006 | Compliance |
| OQ-6 | Retention for traces and approval records? (PRD OQ-6) | `trace_store`, `triage_db` sizing and purge | Compliance |
| OQ-7 | Which fraud data sources and SIU threshold? (PRD OQ-7) | INT-004, `w_fraud` | SIU lead |
| OQ-8 | Daily volume and peak? (PRD OQ-8) | Engine scaling, NFR-008 test | Claims operations |
| OQ-9 | Are data processing and retention terms with the model provider in place for claimant PII (new)? | INT-005, go-live | Legal / procurement |
| OQ-10 | Do commercial claims include health information requiring additional controls (new)? | Data classification, §10 | Compliance |
| OQ-11 | What DR objective (RPO/RTO) is required beyond 99.5 % business-hours availability (new)? | Deployment topology, region strategy | Client IT |
| OQ-12 | Does legacy offer an API/event feed, or only a DB view, and what are its rate limits (new)? | INT-001, adapter design | Legacy claims-system owner |
| OQ-13 | Can a claim be re-triaged (new run) after rejection or new documents (new)? | Thread ID scheme, CLAIM_REF → TRIAGE_RUN cardinality | Claims operations |

## 16. Traceability Matrix
| Requirement | Components (ids) | Diagrams | Decisions |
|---|---|---|---|
| FR-001 | `adapter`, `intake_q`, `legacy` | context, containers, seq_intake, integration | AD-010 |
| FR-002 | `adapter`, `intake_q` | containers, seq_intake, claim_states | AD-010 |
| FR-003 | `router`, `triage_engine`, `triage_db` | orchestration, seq_intake, data_model | AD-001, AD-002 |
| FR-004 | `route_gate`, `router` | orchestration, seq_intake, claim_states | AD-002 |
| FR-005 | `extract`, `val_gate`, `coverage_chk`, `draft_simple` | orchestration, seq_simple | AD-001 |
| FR-006 | `coverage_chk`, `tool_svc`, `policy_admin` | orchestration, seq_simple, integration | AD-006 |
| FR-007 | `orchestrator`, `w_docs`, `w_cov`, `w_fraud`, `w_draft` | orchestration, seq_complex | AD-001, AD-003 |
| FR-008 | `w_docs`, `w_cov`, `w_fraud`, `w_draft` | orchestration, seq_complex | AD-003 |
| FR-009 | `merge`, `checkpoint_db` | orchestration, seq_complex | AD-003 |
| FR-010 | `w_fraud`, `tool_svc`, `fraud_data` | orchestration, seq_complex, data_model | AD-006 |
| FR-011 | `approval_gate`, `checkpoint_db`, `approval_svc` | orchestration, seq_simple, seq_complex, seq_approval, claim_states | AD-004 |
| FR-012 | `approval_ui`, `approval_svc` | containers, seq_approval | AD-004 |
| FR-013 | `approval_svc`, `triage_db` | seq_approval, data_model | AD-004 |
| FR-014 | `approval_svc`, `adapter`, `legacy` | containers, seq_approval, security, claim_states | AD-004, AD-007 |
| FR-015 | `checkpoint_db`, `triage_engine` | containers, seq_approval, deployment | AD-005 |
| FR-016 | `orchestrator`, `manual_q` | orchestration, seq_complex | AD-009 |
| FR-017 | `tool_svc`, `triage_engine`, `manual_q` | seq_complex, integration | AD-006 |
| FR-018 | `trace_store`, `triage_engine` | containers, data_model, security | AD-008 |
| FR-019 | `manual_q`, `triage_db` | orchestration, seq_simple, data_model | AD-009 |
| FR-020 | `reporting`, `triage_db` | containers, integration | AD-005 |
| FR-021 | `reporting` | integration | AD-009 |
| FR-022 | `approval_ui`, `approval_svc`, `triage_db` | seq_approval, data_model | AD-002 |
| NFR-001 | `intake_q`, `triage_engine` | deployment, seq_complex | AD-003, AD-010 |
| NFR-002 | `router`, `triage_engine` | orchestration | AD-002, AD-008, AD-009 |
| NFR-003 | `router`, `reporting` | orchestration, data_model | AD-002 |
| NFR-004 | `checkpoint_db`, `triage_engine` | seq_approval, deployment | AD-005, AD-009 |
| NFR-005 | `trace_store`, `triage_db` | data_model, security | AD-004 |
| NFR-006 | `reporting`, `triage_db` | data_model | — (OQ-5) |
| NFR-007 | `api_gw`, `vault`, `tool_svc`, all stores | security, deployment | AD-006 |
| NFR-008 | `intake_q`, `triage_engine` | deployment | AD-010 |
| NFR-009 | `intake_q`, `checkpoint_db`, `triage_db` | deployment | AD-010 |
| NFR-010 | `triage_db`, `reporting` | data_model | — |

## Appendix A: Diagram Index
| Page | Diagram | Type | Mermaid file |
|---|---|---|---|
| 1 | System Context (`context`) | graph | `diagrams/01-context.mmd` |
| 2 | Container Architecture (`containers`) | graph | `diagrams/02-containers.mmd` |
| 3 | Triage Engine: Agent and Workflow Orchestration (`orchestration`) | graph | `diagrams/03-orchestration.mmd` |
| 4 | Sequence: ingest and route a new claim (`seq_intake`) | sequence | `diagrams/04-seq_intake.mmd` |
| 5 | Sequence: simple-claim workflow (`seq_simple`) | sequence | `diagrams/05-seq_simple.mmd` |
| 6 | Sequence: complex claim with specialist workers (`seq_complex`) | sequence | `diagrams/06-seq_complex.mmd` |
| 7 | Sequence: adjuster approval and resume (`seq_approval`) | sequence | `diagrams/07-seq_approval.mmd` |
| 8 | Triage Run Lifecycle (`claim_states`) | state | `diagrams/08-claim_states.mmd` |
| 9 | Logical Data Model (`data_model`) | er | `diagrams/09-data_model.mmd` |
| 10 | Integration View (`integration`) | graph | `diagrams/10-integration.mmd` |
| 11 | Deployment View (`deployment`) | graph | `diagrams/11-deployment.mmd` |
| 12 | Security and Trust Boundaries (`security`) | graph | `diagrams/12-security.mmd` |

## Appendix B: Glossary
| Term | Definition |
|---|---|
| HLSA | High-Level Solution Architecture |
| Routed workflow | A design where a router sends each input down one of several fixed or agentic paths |
| Orchestrator-workers | A lead agent delegates structured tasks to specialist workers and merges their results |
| Thread ID | LangGraph identifier for a run's checkpoint history; here equal to the claim ID |
| Interrupt | LangGraph mechanism that pauses a run at a checkpoint until resumed with input |
| State key | A named slot in graph state with exactly one writer |
| Manual queue | Adjuster queue for claims the system could not triage safely |
| SIU | Special investigations unit |
| WORM | Write once, read many storage, used for tamper-evident audit |
| DLQ | Dead-letter queue for messages that repeatedly fail |
