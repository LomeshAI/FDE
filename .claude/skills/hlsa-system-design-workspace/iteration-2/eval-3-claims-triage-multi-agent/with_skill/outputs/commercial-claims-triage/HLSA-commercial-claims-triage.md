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
Commercial Claims Triage ingests new commercial claims from the carrier's legacy claims system, routes each one as simple or complex, and produces an evidence-backed recommendation that an adjuster must approve, edit or reject before any payout or denial. The architectural style is a **routed workflow with an orchestrator-workers agent path**, as the PRD prescribes. All claim processing runs as one LangGraph graph in a **Triage Engine**, with a Postgres checkpointer, a human-approval interrupt, iteration caps, token budgets and a manual-queue fallback. Claude provides routing, extraction and worker reasoning through a single in-process **Model Gateway** that enforces budgets, minimises PII and logs cost. Everything outside LangGraph, Postgres and Claude (queue, object storage, review console, hosting) is proposed and cloud-neutral. The top risk is **misrouting complex claims as simple**, followed by adjuster automation bias and an undefined write-back path to the legacy system (OQ-4).

## 2. Architectural Drivers
### 2.1 Key functional drivers
| Req ID | Requirement (short) | Architectural impact |
|---|---|---|
| FR-001, FR-002 | Ingest claims via a legacy adapter, retry with backoff, never drop a claim | Separate adapter container plus a durable intake queue with a retry/dead-letter queue; idempotency on `claim_id` |
| FR-003, FR-004 | Route simple/complex with reason and confidence; low confidence never simple | Router is the graph's entry node; decisions persisted in `ROUTING_DECISION`; confidence threshold in config |
| FR-005, FR-006 | Fixed 3-step simple workflow with validation gates; coverage cites policy sections | Deterministic graph edges, schema-validated outputs between steps, citations kept in `RECOMMENDATION.policy_citations` |
| FR-007 – FR-009 | Orchestrator delegates structured tasks; 3 workers in parallel, drafting after; one owner per state key | LangGraph fan-out/fan-in; typed state with one reducer-free key per worker; only the merge node writes the merged view |
| FR-010 | Fraud indicators with evidence; threshold triggers SIU flag | Fraud worker output schema requires `evidence_ref`; threshold is a config value (OQ-7) |
| FR-011 – FR-014 | Approval gate pauses at a checkpoint; approve/edit/reject; record decision; no outcome without approval | LangGraph `interrupt` + Triage API `resume`; `APPROVAL` record is a precondition for write-back; the engine has no payout/denial tool |
| FR-015 – FR-017, FR-019 | Checkpoint every node, resume on thread ID, caps/budgets, backoff, manual fallback with reason | Postgres checkpointer; `thread_id = claim_id`-derived; at-least-once queue redelivery; fallback node writes `MANUAL_QUEUE_ITEM` |
| FR-018 | Trace every node, tool call, handoff, model version, tokens, cost | Trace emitted by the engine and Model Gateway to an append-only Trace Store |
| FR-020 – FR-022 | Route/cost/accuracy reporting, cost alerts, routing corrections as labels | Reporting & Cost Monitor reads Triage DB + Trace Store; `ROUTING_LABEL` captured in the review console |

### 2.2 Quality attributes (from NFRs)
| NFR ID | Attribute | Target | Architectural response (see §12) |
|---|---|---|---|
| NFR-001 | Performance | Median intake-to-recommendation ≤ 4 h; simple path ≤ 5 min processing | Event-driven intake, autoscaled engine workers, parallel complex workers |
| NFR-002 | Cost | ≤ $0.40 simple, ≤ $3.00 complex (average model cost) | Route first, per-run token budgets in the Model Gateway, prompt caching, model tier per node |
| NFR-003 | Accuracy | Routing ≥ 94% vs adjuster labels, monthly | Versioned router, offline eval set, adjuster correction labels |
| NFR-004 | Reliability | 0 runs past cap; 100% crashed runs resumable | Caps enforced in graph + gateway; durable checkpoints; queue redelivery |
| NFR-005 | Auditability | 100% claims with trace + approval record, retained (OQ-6) | Append-only Trace Store with WORM retention; `APPROVAL` table |
| NFR-006 | Compliance | State unfair-claims-practices deadlines | `regulatory_due_at` per claim, deadline-aware queue priority and escalation (OQ-5) |
| NFR-007 | Security & privacy | TLS 1.2+, AES-256 at rest, RBAC, access logged | Regulated data zone, IdP + RBAC, access audit events, vault-managed secrets |
| NFR-008 | Scalability | 2× current daily volume | Stateless engine workers scaled on queue depth; checkpoint DB sized for 2× (OQ-8) |
| NFR-009 | Availability | 99.5% business hours; catch up after outages | Multi-replica services, multi-AZ data stores, durable queue buffers outages |
| NFR-010 | Fairness | Quarterly disparate-impact review | Routing and fraud outputs stored with features used; quarterly review extract from Reporting |

### 2.3 Constraints
- LangGraph is the orchestration framework, with a durable checkpointer in production (Postgres named as the example; MemorySaver is dev only) (PRD §1, §13, FR-015).
- Claude API is the model provider (PRD §10).
- The legacy claims system stays the system of record and must be accessed within its load limits (PRD §3 Non-Goals, §13).
- Adjusters own every payout and denial; the system only recommends (BR-001, FR-014).
- Payment execution and denial-letter dispatch are out of scope and stay in existing systems (PRD §5).
- State claim-handling regulations apply (NFR-006, PRD §13).

## 3. Architecture Principles and Key Decisions
### 3.1 Principles
- **Route first, agents only where needed:** the cheapest path that can handle a claim wins; uncertainty goes to the more careful path, never the cheaper one (BR-002, BR-003, FR-004).
- **LLM output is untrusted until validated:** every model output is parsed against a schema and business rules before it moves state forward; failures go to the manual queue, not to a guess (BR-005).
- **The system recommends, humans decide:** there is no tool in the engine that can pay or deny; write-back needs an `APPROVAL` record (BR-001, FR-014).
- **One owner per state key:** workers write only their own key; the orchestrator's merge node is the single writer of the merged view (BR-004, FR-009).
- **Every step is resumable and explainable:** checkpoint after every node and trace every call, so a crash costs time, not work, and any outcome can be explained to a regulator (FR-015, FR-018).
- **Minimum necessary data to third parties:** only the fields a step needs are sent to the model.

### 3.2 Decisions
| ID | Decision | Options considered | Rationale | Trade-off accepted | Drives |
|---|---|---|---|---|---|
| AD-001 | Adopt the PRD's routed workflow + orchestrator-workers architecture as the baseline | All claims to agents; workflow only; routed hybrid (PRD) | PRD prescribes it (S5 p.16); keeps most claims on a cheap, predictable path | Two paths to build, test and monitor | FR-003, FR-005, FR-007, NFR-002 |
| AD-002 | One LangGraph application (Triage Engine) hosts router, simple workflow, orchestrator and workers as subgraphs | Separate microservice per worker; one graph with subgraphs | Shared checkpointing, interrupt and tracing; parallel fan-out is native; fewer network hops | Workers scale together, not independently; acceptable at stated volume (OQ-8) | FR-007 – FR-009, FR-015 |
| AD-003 | Router = deterministic rules first, then Claude classifier for the rest; confidence below threshold routes complex | Rules only; LLM only; rules + LLM | Hard criteria (value, litigation, fraud flag) are cheap and explainable; LLM handles the ambiguous middle | Two mechanisms to maintain; criteria still pending (OQ-2) | FR-003, FR-004, NFR-003 |
| AD-004 | Low-confidence claims go to the complex path (not the manual queue) by default, behind a config switch | Complex path; manual queue | Keeps adjuster load down while staying on the safe side; switch lets claims ops choose (OQ-3) | Higher average cost if many claims are low-confidence | FR-004, NFR-002 |
| AD-005 | Postgres checkpointer with `thread_id` derived from `claim_id` + run number | Postgres; Redis; MemorySaver | Named in the PRD; durable, transactional, familiar to ops | Checkpoint table growth; needs pruning policy aligned to retention (OQ-6) | FR-015, NFR-004 |
| AD-006 | Approval gate = LangGraph `interrupt` + resume via Triage API; adjuster tasks created in the existing work-queue tool, which deep-links to a proposed Review Console | Build full queue UI; use only the existing work queue; hybrid | Reuses the adjusters' existing queue; console provides the evidence-first view FR-012 needs | Two adjuster touchpoints; integration with the work-queue tool to confirm (OQ-9) | FR-011 – FR-013, US-005 |
| AD-007 | Single in-process Model Gateway library for every Claude call | Direct SDK calls per node; shared gateway service; in-process library | One place for model IDs, budgets, PII minimisation, retries, cost logging without another network hop | Library must be used consistently; enforced by code review and lint rule | FR-016 – FR-018, NFR-002, NFR-007 |
| AD-008 | Durable intake queue with retry and dead-letter queues between adapter and engine | Direct calls; database polling; managed queue | Buffers legacy outages and engine downtime; at-least-once delivery + idempotent `claim_id` gives no loss, no duplicates | One more managed component | FR-002, NFR-009 |
| AD-009 | Append-only Trace Store with WORM retention, separate from operational DB | Tracing SaaS only; operational DB; dedicated append-only store | Regulatory audit needs tamper evidence and long retention independent of app data | Storage cost; retention period unknown (OQ-6) | FR-018, FR-019, NFR-005 |
| AD-010 | Read-only tools for agents; the only write to the legacy system is the adapter's post-approval write-back, keyed by `approval_id` | Agents write directly; adapter writes after approval | Removes any path to an unapproved outcome; idempotent write-back | Write-back method still open (OQ-4) | FR-014, BR-001 |
| AD-011 | Cloud-neutral, containerised deployment in the carrier's cloud tenancy with private connectivity to the data centre | On-prem; cloud; hybrid | PRD names no platform; containers keep the choice open | Platform-specific services (queue, object store) to be chosen later | NFR-008, NFR-009 |

## 4. System Context
<!-- diagram:context -->
```mermaid
%% System Context: Users, existing carrier systems and outside services around Commercial Claims Triage
flowchart LR
    adjuster(["Claims Adjuster"]):::person
    ops_manager(["Claims Ops Manager"]):::person
    siu(["SIU Investigator"]):::person
    compliance(["Compliance Reviewer"]):::person
    cct["Commercial Claims Triage"]:::system
    legacy_claims[["Legacy Claims System"]]:::external
    policy_admin[["Policy Admin System"]]:::external
    fraud_sources[["Fraud Data Sources"]]:::external
    work_queue[["Adjuster Work Queue"]]:::external
    claude[["Claude API<br/><i>[Anthropic Messages API]</i>"]]:::external
    legacy_claims -->|"New claims + documents [via adapter]"| cct
    cct -->|"Read coverages"| policy_admin
    cct -->|"Read fraud indicators"| fraud_sources
    cct -->|"Routing, extraction, worker reasoning [HTTPS]"| claude
    cct -.->|"Approval + manual-queue tasks"| work_queue
    adjuster -->|"Approve / edit / reject"| cct
    siu -->|"Review fraud signals"| cct
    ops_manager -->|"Cost + routing reports"| cct
    compliance -->|"Read traces + approvals"| cct
    cct -.->|"Approved outcome (OQ-4)"| legacy_claims
    classDef external fill:#999999,stroke:#6B6B6B,color:#fff
    classDef person fill:#08427B,stroke:#073B6F,color:#fff
    classDef system fill:#1168BD,stroke:#0B4884,color:#fff
```
<!-- /diagram:context -->

The system sits between the legacy claims system (source of new claims and destination of approved outcomes) and four human roles. It reads policy coverages and fraud data, uses Claude for reasoning, and hands every recommendation and every fallback to adjusters through their existing work queue. Payment execution, denial letters, subrogation and reserving are out of scope and stay in existing systems.

## 5. Logical Architecture
<!-- diagram:containers -->
```mermaid
%% Container Architecture: Deployable building blocks of Commercial Claims Triage
flowchart LR
    subgraph cct_b["Commercial Claims Triage"]
        legacy_adapter["Legacy Adapter<br/><i>[proposed: Python service]</i>"]:::container
        intake_queue[/"Intake & Retry Queue<br/><i>[proposed: managed queue + DLQ]</i>"/]:::queue
        doc_store[/"Document Staging Store<br/><i>[proposed: object storage]</i>"\]:::storage
        triage_engine["Triage Engine<br/><i>[LangGraph (from PRD)]</i>"]:::container
        llm_gateway["Model Gateway<br/><i>[proposed: in-process library]</i>"]:::component
        checkpoint_db[("Checkpoint Store<br/><i>[Postgres checkpointer (from PRD)]</i>")]:::database
        triage_db[("Triage Records DB<br/><i>[proposed: PostgreSQL]</i>")]:::database
        trace_store[("Trace Store<br/><i>[proposed: append-only (WORM)]</i>")]:::database
        triage_api["Triage API<br/><i>[proposed: REST service]</i>"]:::container
        review_console["Adjuster Review Console<br/><i>[proposed: web app]</i>"]:::ui
        reporting["Reporting & Cost Monitor<br/><i>[proposed: scheduled job + BI]</i>"]:::container
    end
    subgraph ext["External / existing systems"]
        legacy_claims[["Legacy Claims System"]]:::external
        claude["Claude API<br/><i>[Messages API]</i>"]:::ai
        policy_admin[["Policy Admin System"]]:::external
        fraud_sources[["Fraud Data Sources"]]:::external
        work_queue[["Adjuster Work Queue"]]:::external
    end
    legacy_claims -->|"claims, docs [adapter API (OQ-4)]"| legacy_adapter
    legacy_adapter ==>|"stage documents"| doc_store
    legacy_adapter -.->|"ClaimReceived"| intake_queue
    intake_queue -.->|"start run (thread_id)"| triage_engine
    triage_engine -->|"model calls"| llm_gateway
    llm_gateway -->|"messages [HTTPS / API key]"| claude
    triage_engine -->|"checkpoint per node [SQL/TLS]"| checkpoint_db
    triage_engine -->|"decisions, results [SQL/TLS]"| triage_db
    triage_engine ==>|"spans, cost"| trace_store
    triage_engine -->|"read documents"| doc_store
    triage_engine -->|"coverages [REST]"| policy_admin
    triage_engine -->|"indicators [REST]"| fraud_sources
    triage_engine -.->|"approval / manual task"| work_queue
    review_console -->|"view + decide [HTTPS / OIDC]"| triage_api
    triage_api -->|"approval record"| triage_db
    triage_api -->|"resume(thread_id, decision)"| triage_engine
    triage_engine -.->|"approved outcome"| legacy_adapter
    reporting -->|"routes, labels, times"| triage_db
    reporting -->|"cost per claim"| trace_store
    classDef ai fill:#6B4FBB,stroke:#4E3A8A,color:#fff
    classDef component fill:#85BBF0,stroke:#5D82A8,color:#000
    classDef container fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef database fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef external fill:#999999,stroke:#6B6B6B,color:#fff
    classDef queue fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef storage fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef ui fill:#438DD5,stroke:#3C7FC0,color:#fff
```
<!-- /diagram:containers -->

The design is deliberately small: one adapter, one queue, one LangGraph engine, one API plus console for humans, three stores and a reporting job. All model access goes through the Model Gateway, and the only route back into the legacy system is the adapter, which writes an outcome only after an approval is recorded.

### 5.1 Building blocks
| ID (diagram) | Name | Type | Responsibility | Technology | Owns data | Satisfies |
|---|---|---|---|---|---|---|
| `legacy_adapter` | Legacy Adapter | container | Poll/receive new claims, stage documents, publish `ClaimReceived`; write back approved outcomes | proposed: Python service | adapter cursor | FR-001, FR-002, FR-014 |
| `intake_queue` | Intake & Retry Queue | queue | Durable hand-off to the engine; retry and dead-letter queues | proposed: managed queue | in-flight messages | FR-002, NFR-009 |
| `doc_store` | Document Staging Store | storage | Encrypted copy of claim documents for the run | proposed: object storage | staged documents | FR-001, NFR-007 |
| `triage_engine` | Triage Engine | container | LangGraph graph: router, simple workflow, orchestrator, 4 workers, approval interrupt, fallback | LangGraph (from PRD), Python | run state (via checkpointer) | FR-003 – FR-019 |
| `llm_gateway` | Model Gateway | component | Model IDs per node, token budgets, PII minimisation, retries, schema validation, cost logging | proposed: in-process library over Claude SDK | none | FR-016 – FR-018, NFR-002, NFR-007 |
| `checkpoint_db` | Checkpoint Store | database | Typed state after every node; resume by thread | Postgres checkpointer (from PRD) | `CHECKPOINT` | FR-011, FR-015, NFR-004 |
| `triage_db` | Triage Records DB | database | Runs, routing decisions, worker results, fraud signals, recommendations, approvals, manual items, labels | proposed: PostgreSQL | all entities in §7 except `CHECKPOINT`, `TRACE_SPAN` | FR-003, FR-013, FR-019, FR-022 |
| `trace_store` | Trace Store | database | Append-only trace of every node, tool call, handoff, model, tokens, cost | proposed: append-only store with WORM retention | `TRACE_SPAN` | FR-018, FR-019, NFR-005 |
| `triage_api` | Triage API | container | Serve recommendation packages; record decisions; resume runs; store routing labels; RBAC | proposed: REST service | none (writes `APPROVAL`, `ROUTING_LABEL`) | FR-011 – FR-013, FR-022 |
| `review_console` | Adjuster Review Console | ui | Evidence-first approval view; compliance trace view; SIU view | proposed: web app | none | FR-012, US-006, US-008 |
| `reporting` | Reporting & Cost Monitor | container | Daily route counts, cost per route, triage time, routing accuracy; cost alerts | proposed: scheduled job + BI tool | report views | FR-020, FR-021, NFR-003, NFR-010 |
| `claude` | Claude API | external (ai) | Routing classification, extraction, coverage, worker reasoning, drafting | Anthropic Messages API (from PRD) | none | FR-003, FR-005, FR-007 |
| `legacy_claims`, `policy_admin`, `fraud_sources`, `work_queue` | Carrier systems | external | System of record; coverages; fraud indicators; adjuster tasks | existing | their own | FR-001, FR-006, FR-010, FR-011 |

### 5.2 Agent workflow orchestration
<!-- diagram:orchestration -->
```mermaid
%% Agent Workflow Orchestration: LangGraph graph inside the Triage Engine: route first, fixed simple workflow, orchestrator-workers for complex claims, one approval gate (FR-003 to FR-017)
flowchart LR
    router["Router<br/><i>[rules + Claude classifier]</i>"]:::ai
    route_gate{"Simple and confident?"}:::gate
    outcome_out["Record outcome + write back"]:::component
    subgraph simple_path["Simple path: fixed workflow (target <= $0.40)"]
        extract["Extract fields"]:::ai
        valid_gate{"Valid?"}:::gate
        coverage_check["Check coverage"]:::ai
        draft_simple["Draft outcome"]:::ai
    end
    subgraph complex_path["Complex path: orchestrator-workers (target <= $3.00)"]
        orchestrator["Orchestrator"]:::ai
        docs_worker["Documents worker"]:::ai
        coverage_worker["Coverage worker"]:::ai
        fraud_worker["Fraud-signals worker"]:::ai
        merge["Orchestrator merge"]:::component
        drafting_worker["Drafting worker"]:::ai
    end
    subgraph hitl["Human in the loop"]
        approval_gate{"Adjuster approval (interrupt + checkpoint)"}:::gate
        adjuster_review(["Adjuster review"]):::human
        manual_queue(["Manual queue"]):::human
    end
    router --> route_gate
    route_gate -->|"simple"| extract
    route_gate -->|"complex or low confidence"| orchestrator
    extract --> valid_gate
    valid_gate -->|"yes"| coverage_check
    valid_gate -->|"no"| manual_queue
    coverage_check --> draft_simple
    draft_simple --> approval_gate
    orchestrator -->|"parallel"| docs_worker
    orchestrator -->|"parallel"| coverage_worker
    orchestrator -->|"parallel"| fraud_worker
    docs_worker --> merge
    coverage_worker --> merge
    fraud_worker --> merge
    merge --> drafting_worker
    drafting_worker --> approval_gate
    orchestrator -.->|"cap / budget / API failure"| manual_queue
    approval_gate -->|"pause"| adjuster_review
    adjuster_review -->|"approve / edit"| outcome_out
    adjuster_review -.->|"reject: back to adjuster"| manual_queue
    classDef ai fill:#6B4FBB,stroke:#4E3A8A,color:#fff
    classDef component fill:#85BBF0,stroke:#5D82A8,color:#000
    classDef gate fill:#F5A623,stroke:#B57A14,color:#000
    classDef human fill:#FFE6CC,stroke:#D79B00,color:#000
```
<!-- /diagram:orchestration -->

This is the LangGraph graph inside `triage_engine`. Notice that the only branch toward the cheap path requires both "simple" and "confident"; every other outcome takes the complex path. The three analysis workers fan out in parallel and only the merge node combines their keys before the drafting worker runs. Both paths converge on a single approval gate, and every failure edge ends in the manual queue rather than a guessed result.

| ID (diagram) | Name | Type | Responsibility | Model / mechanism | State key owned | Satisfies |
|---|---|---|---|---|---|---|
| `router` | Router | ai node | Rules, then classifier; decision + reason + confidence | proposed: rules + small/fast Claude model | `routing` | FR-003, FR-004 |
| `route_gate` | Route gate | gate | Simple only if criteria met and confidence ≥ threshold | config | none | FR-004, BR-002 |
| `extract` / `valid_gate` | Extract fields + validation | ai node + gate | Structured extraction; schema and required-field checks (e.g. loss date) | Claude, forced tool/JSON output | `extraction` | FR-005, US-003 |
| `coverage_check` | Check coverage | ai node | Compare facts to policy terms; cite sections | Claude + Policy Admin read tool | `coverage` | FR-005, FR-006 |
| `draft_simple` | Draft outcome | ai node | Draft recommendation, amount, text | Claude | `draft` | FR-005 |
| `orchestrator` | Orchestrator | ai node | Plan and send structured handoffs (task, inputs, return format); enforce caps | Claude (larger model) | `plan` | FR-007, FR-016 |
| `docs_worker` | Documents worker | ai node | Analyse FNOL, invoices, photos, reports | Claude, isolated context, read-only doc tool | `documents` | FR-008, FR-009 |
| `coverage_worker` | Coverage worker | ai node | Multi-coverage analysis with citations | Claude + Policy Admin tool | `coverage` | FR-006, FR-008 |
| `fraud_worker` | Fraud-signals worker | ai node | Indicators with evidence; SIU flag above threshold | Claude + fraud data tool | `fraud_signals` | FR-010, BR-006 |
| `merge` | Orchestrator merge | component | Merge worker keys; mark failed analyses incomplete; flag claim | code | `merged` | FR-009, US-004 |
| `drafting_worker` | Drafting worker | ai node | Draft outcome from merged findings | Claude | `draft` | FR-007, FR-008 |
| `approval_gate` / `adjuster_review` | Approval gate | gate + human | `interrupt` with checkpoint; resume with decision | LangGraph interrupt | `decision` | FR-011 – FR-014 |
| `manual_queue` | Manual queue | human | Fallback with reason and last step | work-queue task | none | FR-016, FR-017, FR-019 |
| `outcome_out` | Record outcome + write back | component | Persist final outcome; publish to adapter with `approval_id` | code | none | FR-013, FR-014 |

## 6. Key Flows
### 6.1 Ingest, route and triage a simple claim (US-001, US-002, US-003)
<!-- diagram:seq_simple -->
```mermaid
%% Sequence: ingest, route and triage a simple claim
sequenceDiagram
    autonumber
    participant LCS as Legacy Claims System
    participant ADP as Legacy Adapter
    participant Q as Intake & Retry Queue
    participant ENG as Triage Engine
    participant LLM as Claude API
    participant PAS as Policy Admin System
    participant CP as Checkpoint Store
    participant WQ as Adjuster Work Queue
    ADP->>LCS: poll new claims
    alt claim read
        LCS-->>ADP: claim, policy ref, loss, docs
        ADP-)Q: ClaimReceived (idempotent claim_id)
    else legacy unavailable after backoff
        ADP-)Q: park claim on retry queue + ops alert
    end
    Q-)ENG: start run, thread_id = claim_id
    ENG->>LLM: classify claim (router)
    LLM-->>ENG: route, reason, confidence
    Note over ENG: Confidence below threshold is never routed simple
    ENG->>CP: checkpoint: routed simple
    ENG->>LLM: extract fields
    LLM-->>ENG: structured fields
    alt fields valid
        ENG->>PAS: get policy coverages
        PAS-->>ENG: coverage terms
        ENG->>LLM: coverage check + draft with citations
        LLM-->>ENG: draft recommendation
        ENG->>CP: checkpoint + interrupt at approval gate
        ENG-)WQ: create approval task
    else validation fails
        ENG-)WQ: manual-queue task with reason
    end
```
<!-- /diagram:seq_simple -->

- **Trigger:** the adapter's poll (or a legacy event, if available) finds a new claim.
- **Happy path:** the claim is queued idempotently, the engine routes it as simple with sufficient confidence, extracts and validates fields, checks coverage with citations, drafts an outcome, then checkpoints and pauses at the approval gate while an approval task is created.
- **Failure handling:** legacy read failures back off and park the claim on the retry queue with an ops alert (never dropped); extraction that fails validation goes to the manual queue with the reason.

### 6.2 Complex claim with parallel workers (US-004, US-006)
<!-- diagram:seq_complex -->
```mermaid
%% Sequence: complex claim with parallel workers
sequenceDiagram
    autonumber
    participant ORC as Orchestrator
    participant DOC as Documents worker
    participant COV as Coverage worker
    participant FRD as Fraud-signals worker
    participant DRF as Drafting worker
    participant CP as Checkpoint Store
    participant WQ as Adjuster Work Queue
    Note over ORC: Iteration cap + token budget per worker and per run
    par documents
        ORC->>DOC: handoff: task, inputs, return format
        DOC-->>ORC: write state key documents
    and coverage
        ORC->>COV: handoff: task, inputs, return format
        COV-->>ORC: write state key coverage
    and fraud signals
        ORC->>FRD: handoff: task, inputs, return format
        FRD-->>ORC: indicators with evidence
    end
    ORC->>CP: checkpoint after each worker node
    opt a worker failed after retries
        Note over ORC: Merge marks analysis incomplete and flags claim
    end
    opt fraud score above threshold
        Note over ORC,FRD: SIU referral flag set, no unflagged pay recommendation
    end
    ORC->>DRF: handoff: merged findings
    DRF-->>ORC: draft outcome + amount
    alt within cap and budget
        ORC->>CP: checkpoint + interrupt at approval gate
        ORC-)WQ: create approval task
    else cap or budget reached
        ORC-)WQ: manual-queue task with trace link
    end
```
<!-- /diagram:seq_complex -->

- **Trigger:** the router sends a complex or low-confidence claim to the orchestrator.
- **Happy path:** documents, coverage and fraud-signal workers run in parallel with structured handoffs and write their own state keys; the orchestrator merges and passes the findings to the drafting worker; the run pauses at the approval gate.
- **Failure handling:** a worker that fails after retries is marked incomplete and the claim is flagged; fraud scores above threshold set the SIU flag; reaching the iteration cap or token budget sends the claim to the manual queue with a trace link.

### 6.3 Adjuster approves, edits or rejects (US-005)
<!-- diagram:seq_approval -->
```mermaid
%% Sequence: adjuster approves, edits or rejects
sequenceDiagram
    autonumber
    actor ADJ as Claims Adjuster
    participant UI as Adjuster Review Console
    participant API as Triage API
    participant DB as Triage Records DB
    participant ENG as Triage Engine
    participant ADP as Legacy Adapter
    participant LCS as Legacy Claims System
    ADJ->>UI: open approval task (SSO)
    UI->>API: GET recommendation
    API->>DB: load draft, evidence, fraud signals
    DB-->>API: recommendation package
    API-->>UI: evidence-first view
    ADJ->>UI: approve, edit or reject
    UI->>API: POST decision
    API->>DB: record decision, identity, edits, reason
    API->>ENG: resume(thread_id, decision)
    alt approved or edited
        ENG-)ADP: approved outcome (approval_id)
        ADP->>LCS: write back outcome (idempotent, OQ-4)
    else rejected
        Note over ENG: No payout or denial issued, claim back to adjuster queue
    end
    opt adjuster corrects the route
        API->>DB: store routing label
    end
```
<!-- /diagram:seq_approval -->

- **Trigger:** the adjuster opens the approval task from the work queue.
- **Happy path:** the console shows recommendation, amount, evidence, fraud signals and draft text; the decision (with identity, timestamp, edits) is recorded first, then the run resumes and the edited version, if any, goes to the adapter for idempotent write-back.
- **Failure handling:** a rejection issues nothing and returns the claim to the adjuster's queue with the reason; if write-back fails, the outcome stays recorded and the adapter retries (the run is not re-executed). Optional routing correction is stored as a label.

### 6.4 Crash recovery and manual fallback (US-007, US-008)
<!-- diagram:seq_recovery -->
```mermaid
%% Sequence: crash recovery and manual fallback
sequenceDiagram
    autonumber
    participant Q as Intake & Retry Queue
    participant ENG as Triage Engine
    participant CP as Checkpoint Store
    participant EXT as Downstream API
    participant TR as Trace Store
    participant WQ as Adjuster Work Queue
    Note over ENG: Worker pod crashes mid-run, message not acknowledged
    Q-)ENG: redeliver run (thread_id)
    ENG->>CP: load latest checkpoint
    CP-->>ENG: typed state + next node
    loop retry with exponential backoff, max N
        ENG->>EXT: tool / API call (idempotency key)
    end
    alt call succeeds
        EXT-->>ENG: result
        ENG->>CP: checkpoint and continue
    else retries exhausted or cap reached
        ENG-)TR: fallback reason + last step
        ENG-)WQ: manual-queue task
    end
    ENG-->>Q: ack message
```
<!-- /diagram:seq_recovery -->

- **Trigger:** an engine worker crashes, or a downstream call keeps failing.
- **Happy path:** the queue redelivers the unacknowledged run; the engine loads the latest checkpoint for the thread and continues from the next node; tool calls use idempotency keys so repeats are safe.
- **Failure handling:** after retries are exhausted or a cap is hit, the fallback reason and last completed step are traced and a manual-queue task is created; the message is acknowledged so the run is not retried forever.

## 7. Data Architecture
<!-- diagram:data_model -->
```mermaid
%% Logical Data Model
erDiagram
    CLAIM_REF {
        uuid claim_id PK
        string legacy_claim_no UK "from legacy system"
        string policy_ref
        string loss_summary "PII possible"
        timestamp regulatory_due_at "OQ-5"
    }
    TRIAGE_RUN {
        uuid run_id PK
        uuid claim_id FK
        string thread_id UK "LangGraph thread"
        enum route
        enum status
        decimal total_cost_usd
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
        enum state_key "one owner per key"
        enum status "complete or incomplete"
        json payload
    }
    FRAUD_SIGNAL {
        uuid signal_id PK
        uuid run_id FK
        string indicator
        string evidence_ref
        decimal score
        boolean siu_referral
    }
    RECOMMENDATION {
        uuid rec_id PK
        uuid run_id FK
        enum outcome "pay or deny"
        decimal amount
        json policy_citations
        string draft_text "PII"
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
    MANUAL_QUEUE_ITEM {
        uuid item_id PK
        uuid run_id FK
        string reason
        string last_step
    }
    TRACE_SPAN {
        uuid span_id PK
        uuid run_id FK
        string node
        string model_id
        string prompt_version
        int tokens
        decimal cost_usd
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
    TRIAGE_RUN ||--o{ MANUAL_QUEUE_ITEM : "falls back to"
    TRIAGE_RUN ||--|{ TRACE_SPAN : "traced by"
    TRIAGE_RUN ||--|{ CHECKPOINT : "checkpointed as"
```
<!-- /diagram:data_model -->

The system stores only triage artefacts; claims, policies and documents remain owned by their systems of record (documents are staged copies). `CHECKPOINT` is managed by LangGraph and is not queried by other components.

| Entity | Purpose | Classification | Retention | System of record |
|---|---|---|---|---|
| CLAIM_REF | Reference to the legacy claim plus regulatory due date | Confidential, PII possible | TBD: OQ-6 | Legacy claims system (this is a reference) |
| TRIAGE_RUN | One triage execution, route, status, cost | Internal | TBD: OQ-6 | This system |
| ROUTING_DECISION | Route, reason, confidence, router version | Internal | TBD: OQ-6 | This system |
| ROUTING_LABEL | Adjuster correction for accuracy measurement | Internal | Life of router evaluation set | This system |
| WORKER_RESULT | Per-worker output, one state key each | Confidential, PII | TBD: OQ-6 | This system |
| FRAUD_SIGNAL | Indicator, evidence, score, SIU flag | Confidential, sensitive | TBD: OQ-6 / SIU policy | This system |
| RECOMMENDATION | Draft outcome, amount, citations, text | Confidential, PII | TBD: OQ-6 | This system |
| APPROVAL | Adjuster decision, identity, edits, reason | Confidential, audit record | Regulatory period (OQ-6) | This system |
| MANUAL_QUEUE_ITEM | Fallback reason and last step | Internal | TBD: OQ-6 | This system |
| TRACE_SPAN | Step-level trace, model, prompt version, tokens, cost | Confidential (may contain PII in tool I/O) | Regulatory period, WORM (OQ-6) | This system |
| CHECKPOINT | LangGraph typed state per node | Confidential, PII | Until run complete + recovery window (proposed 30 days) | This system |
| Staged documents | Copies of FNOL, invoices, photos, reports | Confidential, PII, possibly health info | Proposed: delete after run closes | Legacy claims system |

<!-- diagram:claim_states -->
```mermaid
%% Triage Run Lifecycle
stateDiagram-v2
    direction LR
    state "Ingest retry" as ingest_retry
    state "Received" as received
    state "Routing" as routing
    state "Simple triage" as simple_triage
    state "Complex triage" as complex_triage
    state "Awaiting approval" as awaiting_approval
    state "Approved" as approved
    state "Rejected" as rejected
    state "Manual queue" as manual
    state "Outcome recorded" as outcome_recorded
    [*] --> received : adapter ingests
    [*] --> ingest_retry : legacy read fails
    ingest_retry --> received : retry succeeds
    received --> routing : run started
    routing --> simple_triage : simple, confident
    routing --> complex_triage : complex or low confidence
    simple_triage --> awaiting_approval : draft ready
    complex_triage --> awaiting_approval : draft ready
    simple_triage --> manual : validation fails
    complex_triage --> manual : cap, budget, API failure
    awaiting_approval --> approved : approve or edit
    awaiting_approval --> rejected : reject + reason
    approved --> outcome_recorded : write-back confirmed
    rejected --> [*]
    manual --> [*]
    outcome_recorded --> [*]
```
<!-- /diagram:claim_states -->

A run either reaches "Awaiting approval" or the manual queue; there is no state from which an outcome is recorded without passing through "Approved". "Ingest retry" exists before "Received" so that a claim the adapter could not read is visible rather than lost.

## 8. Integration Architecture
| ID | Interface | From → To | Protocol / format | AuthN / AuthZ | Pattern (sync/async, frequency) | Error handling | Satisfies |
|---|---|---|---|---|---|---|---|
| INT-001 | Read new claims + documents | `legacy_adapter` → `legacy_claims` | proposed: legacy API or CDC feed; JSON + binary docs | Service account from vault, private link | Poll every N min (rate-limited to legacy limits) or event | Exponential backoff; retry queue; ops alert; idempotent on claim no. | FR-001, FR-002 |
| INT-002 | Write back approved outcome | `legacy_adapter` → `legacy_claims` | TBD (OQ-4) | Service account | Async, per approval | Idempotency key = `approval_id`; retry + DLQ + alert | FR-013, FR-014 |
| INT-003 | Policy coverages | `triage_engine` → `policy_admin` | REST/JSON (proposed) | OAuth2 client credentials, read-only scope | Sync per claim | Timeout + backoff (FR-017); fallback to manual | FR-006 |
| INT-004 | Fraud indicators | `triage_engine` → `fraud_sources` | REST/JSON (proposed; sources OQ-7) | OAuth2 / per-source agreement | Sync per complex claim | Timeout + backoff; worker marked incomplete if unavailable | FR-010 |
| INT-005 | Model calls | `llm_gateway` → `claude` | HTTPS, Anthropic Messages API | API key from vault, egress proxy | Sync per node; Batch API not used (latency target) | Backoff on 429/5xx; budget exceeded → manual queue | FR-003, FR-005, FR-007, FR-016 |
| INT-006 | Approval and manual-queue tasks | `triage_engine` → `work_queue` | proposed: REST or event, deep link to console | Service account | Async, per run | Retry + DLQ; task creation idempotent per run | FR-011, FR-019 |
| INT-007 | Adjuster SSO | `triage_api` → `idp` | OIDC | MFA, role claims | Per session | Standard token refresh | NFR-007 |
| INT-008 | Cost and ops alerts | `reporting` → ops channel / `work_queue` | Event / webhook | Service account | Daily + threshold | Retry | FR-021, FR-002 |

<!-- diagram:integration -->
```mermaid
%% Integration View: One edge per interface; label = purpose, brackets = protocol / auth (INT-001 to INT-009)
flowchart LR
    subgraph cct_b["Commercial Claims Triage"]
        legacy_adapter["Legacy Adapter"]:::container
        triage_engine["Triage Engine"]:::container
        llm_gateway["Model Gateway"]:::component
        triage_api["Triage API"]:::container
        reporting["Reporting & Cost Monitor"]:::container
    end
    subgraph core["Carrier core systems"]
        legacy_claims[["Legacy Claims System"]]:::external
        policy_admin[["Policy Admin System"]]:::external
        fraud_sources[["Fraud Data Sources"]]:::external
        work_queue[["Adjuster Work Queue"]]:::external
        idp["Corporate IdP"]:::infra
    end
    subgraph saas["Third-party SaaS"]
        claude["Claude API"]:::ai
    end
    legacy_adapter -->|"INT-001 read claims + docs [poll API or CDC / service account]"| legacy_claims
    legacy_adapter -->|"INT-002 write back outcome [API, idempotent / service account (OQ-4)]"| legacy_claims
    triage_engine -->|"INT-003 coverages [REST / OAuth2 client creds]"| policy_admin
    triage_engine -->|"INT-004 indicators [REST / OAuth2 (OQ-7)]"| fraud_sources
    llm_gateway -->|"INT-005 model calls [HTTPS / API key from vault]"| claude
    triage_engine -->|"INT-006 tasks [REST or event / service account]"| work_queue
    triage_api -->|"INT-007 adjuster SSO [OIDC]"| idp
    triage_engine -->|"in-process"| llm_gateway
    reporting -.->|"INT-008 alerts (cost, ops) [event / webhook]"| work_queue
    classDef ai fill:#6B4FBB,stroke:#4E3A8A,color:#fff
    classDef component fill:#85BBF0,stroke:#5D82A8,color:#000
    classDef container fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef external fill:#999999,stroke:#6B6B6B,color:#fff
    classDef infra fill:#F5F5F5,stroke:#666666,color:#333
```
<!-- /diagram:integration -->

Every integration to a carrier system is read-only except INT-002, which is reachable only after an approval record exists. INT-002's mechanism is the biggest integration unknown and is shown provisional.

## 9. Deployment Architecture
<!-- diagram:deployment -->
```mermaid
%% Deployment View: Proposed cloud-neutral deployment in the carrier's cloud tenancy (platform not named in the PRD)
flowchart LR
    subgraph app_zone["Carrier cloud / VPC / private app subnet (container platform)"]
        review_console["Adjuster Review Console"]:::ui
        triage_api["Triage API<br/><i>[2+ replicas]</i>"]:::container
        triage_engine["Triage Engine<br/><i>[autoscaled workers]</i>"]:::container
        legacy_adapter["Legacy Adapter<br/><i>[1 active + standby]</i>"]:::container
        reporting["Reporting & Cost Monitor<br/><i>[scheduled]</i>"]:::container
    end
    subgraph data_zone["Carrier cloud / VPC / private data subnet"]
        intake_queue[/"Intake & Retry Queue"/]:::queue
        checkpoint_db[("Checkpoint Store<br/><i>[Postgres, multi-AZ]</i>")]:::database
        triage_db[("Triage Records DB<br/><i>[multi-AZ]</i>")]:::database
        trace_store[("Trace Store<br/><i>[WORM retention]</i>")]:::database
        doc_store[/"Document Staging Store"\]:::storage
    end
    subgraph shared["Shared platform services"]
        gateway["API Gateway / WAF"]:::infra
        idp["Corporate IdP"]:::infra
        vault["Secrets Vault"]:::infra
        observability["Observability (logs, metrics, alerts)"]:::infra
    end
    subgraph onprem["Carrier data centre"]
        legacy_claims[["Legacy Claims System"]]:::external
    end
    subgraph saas["Anthropic (SaaS)"]
        claude["Claude API"]:::ai
    end
    gateway -->|"HTTPS"| review_console
    review_console -->|"HTTPS"| triage_api
    triage_api -->|"TLS"| triage_db
    triage_api -->|"resume"| triage_engine
    legacy_claims -->|"private link / VPN"| legacy_adapter
    legacy_adapter -.-> intake_queue
    legacy_adapter ==> doc_store
    intake_queue -.-> triage_engine
    triage_engine -->|"TLS"| checkpoint_db
    triage_engine ==> trace_store
    triage_engine -->|"egress proxy, TLS 1.2+"| claude
    reporting --> triage_db
    vault -->|"secrets at runtime"| triage_engine
    triage_engine -.->|"metrics, alerts"| observability
    gateway -->|"OIDC"| idp
    classDef ai fill:#6B4FBB,stroke:#4E3A8A,color:#fff
    classDef container fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef database fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef external fill:#999999,stroke:#6B6B6B,color:#fff
    classDef infra fill:#F5F5F5,stroke:#666666,color:#333
    classDef queue fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef storage fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef ui fill:#438DD5,stroke:#3C7FC0,color:#fff
```
<!-- /diagram:deployment -->

| Environment | Purpose | Notes |
|---|---|---|
| dev | Build and unit test | Synthetic claims only; MemorySaver allowed here only |
| test / UAT | Integration, router evaluation, adjuster UAT | Masked historical claims; legacy test instance; separate Claude API key and budget |
| prod | Live triage | Real PII; multi-AZ data stores; WORM trace retention |

All services are containers on the carrier's container platform in a private app subnet (proposed; no cloud named in the PRD). Triage Engine workers scale horizontally on intake queue depth; they are stateless because state lives in the checkpointer. The adapter runs as one active instance with a standby to respect legacy load limits. Outbound Claude traffic leaves through an egress proxy; the legacy data centre is reached over private link or VPN.

## 10. Security Architecture
<!-- diagram:security -->
```mermaid
%% Security & Trust Boundaries: Where claimant PII crosses zones and what protects each crossing (NFR-005, NFR-007)
flowchart LR
    subgraph corp_users["Corporate network: authenticated staff"]
        adjuster(["Claims Adjuster"]):::person
        idp["Corporate IdP<br/><i>[OIDC + MFA]</i>"]:::infra
    end
    subgraph platform["Triage platform trust zone"]
        triage_api["Triage API"]:::container
        triage_engine["Triage Engine"]:::container
        llm_gateway["Model Gateway"]:::component
        vault["Secrets Vault"]:::infra
    end
    subgraph regulated["Regulated data zone (PII, encrypted at rest AES-256)"]
        triage_db[("Triage Records DB")]:::database
        doc_store[/"Document Staging Store"\]:::storage
        trace_store[("Trace Store<br/><i>[append-only audit]</i>")]:::database
    end
    subgraph core["Carrier core systems"]
        legacy_claims[["Legacy Claims System"]]:::external
    end
    subgraph third["Third-party AI provider"]
        claude["Claude API"]:::ai
    end
    adjuster -->|"SSO + MFA"| idp
    adjuster -->|"HTTPS, bearer token, role check"| triage_api
    triage_api -->|"TLS, service identity"| triage_db
    triage_api -.->|"access audit events"| trace_store
    triage_engine -->|"TLS, read-only role"| doc_store
    triage_engine -->|"prompts"| llm_gateway
    llm_gateway -->|"minimum-necessary data, TLS 1.2+"| claude
    claude -.->|"untrusted output: validate"| llm_gateway
    vault -->|"API key, rotated"| llm_gateway
    vault -->|"service credentials"| triage_engine
    triage_engine ==>|"every step, tool call, decision"| trace_store
    legacy_claims -->|"via adapter, mTLS / private link"| triage_engine
    classDef ai fill:#6B4FBB,stroke:#4E3A8A,color:#fff
    classDef component fill:#85BBF0,stroke:#5D82A8,color:#000
    classDef container fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef database fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef external fill:#999999,stroke:#6B6B6B,color:#fff
    classDef infra fill:#F5F5F5,stroke:#666666,color:#333
    classDef person fill:#08427B,stroke:#073B6F,color:#fff
    classDef storage fill:#438DD5,stroke:#3C7FC0,color:#fff
    style corp_users stroke:#CC0000,stroke-width:2px,stroke-dasharray:6 3,fill:none
    style platform stroke:#CC0000,stroke-width:2px,stroke-dasharray:6 3,fill:none
    style regulated stroke:#CC0000,stroke-width:2px,stroke-dasharray:6 3,fill:none
```
<!-- /diagram:security -->

| Concern | Design |
|---|---|
| Identity & authentication | Corporate IdP with OIDC and MFA for adjusters, SIU, compliance and ops; service identities for each container |
| Authorisation | RBAC in the Triage API: adjuster (own/assigned claims, decide), SIU (fraud views), compliance (read traces + approvals), ops (reports). Agents get read-only tools; no payout or denial tool exists |
| Secrets | Vault-issued Claude API key and service credentials injected at runtime; rotation schedule; nothing in config files |
| Data protection | TLS 1.2+ on every hop, AES-256 at rest for DBs, object storage and trace store (NFR-007); Model Gateway sends minimum necessary fields (no bank details or identifiers the step doesn't need); staged documents deleted after run close (proposed) |
| AI-specific controls | Claim documents and tool outputs treated as untrusted (prompt-injection risk): kept in data blocks, never as instructions; all model outputs schema-validated before state changes; iteration caps and token budgets; approval gate as a checkpoint + interrupt, not a notification |
| Audit | Every node, tool call, handoff, model version, cost, fallback and adjuster decision in the append-only Trace Store; data-access events from the Triage API; WORM retention for the regulatory period (OQ-6) |
| Compliance | State unfair-claims-settlement-practices deadlines tracked per claim (NFR-006, OQ-5); fairness review extract quarterly (NFR-010); data-processing terms with Anthropic covering retention and PII (OQ-10) |

## 11. Observability and Operations
| Signal | What | Where | Alert when |
|---|---|---|---|
| Traces | Per-claim graph run: nodes, tool calls, handoffs, model id, prompt version, tokens, cost | Trace Store + observability platform | Run without approval record after N hours; trace write failures |
| Metrics | Intake lag, queue depth, DLQ depth, route mix, triage time per path, cost per claim per path, cap/budget hits, manual-queue rate, worker failure rate | Observability platform | Median triage time > 4 h; avg cost > $0.40 / $3.00 (FR-021); DLQ > 0; manual-queue rate spike |
| Quality | Routing accuracy vs `ROUTING_LABEL`, adjuster edit/reject rate, SIU referral rate | Reporting | Accuracy < 94% monthly; sudden edit-rate change (drift / rubber-stamping) |
| Compliance | Claims near `regulatory_due_at` not yet decided | Reporting + work queue | Within configured margin of deadline |
| Logs | Structured service logs, PII-redacted | Observability platform | Error rate threshold |

Runbooks: legacy outage (queue drain after recovery), Claude API degradation (pause intake or switch to manual), cost spike (inspect cap hits by node), DLQ handling. The platform team owns on-call; claims ops owns manual-queue staffing.

## 12. NFR Realisation
| NFR ID | Target | How the architecture meets it | How it will be verified |
|---|---|---|---|
| NFR-001 | Median ≤ 4 h; simple ≤ 5 min processing | Event-driven intake; autoscaled `triage_engine`; parallel workers; approval tasks created immediately | Load test with replayed volume; production median from Reporting |
| NFR-002 | ≤ $0.40 / ≤ $3.00 per claim | Route first (`router`); model tier per node; prompt caching of stable policy/system prefixes; token budget per run in `llm_gateway` | Cost per claim from `TRACE_SPAN` on the eval set before launch; daily report + alert |
| NFR-003 | Routing ≥ 94% | Rules + classifier router, versioned; labelled historical set; `ROUTING_LABEL` feedback | Offline eval gate before each router release; monthly accuracy report |
| NFR-004 | 0 runs past cap; 100% resumable | Caps in graph and gateway; Postgres checkpointer; queue redelivery | Chaos test: kill workers mid-run; unit tests for cap enforcement |
| NFR-005 | 100% trace + approval record | Trace emitted for every node; write-back requires `approval_id` | Daily reconciliation job: approved outcomes vs traces vs approvals |
| NFR-006 | State deadlines met | `regulatory_due_at`, deadline-ordered queues, escalation alert | Compliance review of deadline report (OQ-5) |
| NFR-007 | TLS 1.2+, AES-256, RBAC, logged access | Regulated data zone, IdP/RBAC, vault, access audit events | Security review and pen test; config scans |
| NFR-008 | 2× volume | Horizontal engine scaling; DB sizing headroom | Load test at 2× peak (volume OQ-8) |
| NFR-009 | 99.5% business hours | Multi-replica services, multi-AZ stores, durable queue | Synthetic availability probe; outage drill |
| NFR-010 | Quarterly fairness review | Routing and fraud outputs stored with inputs used; review extract | Quarterly review report signed off by compliance |

## 13. Resilience and Failure Modes
| Failure | Detection | Response | Data impact |
|---|---|---|---|
| Legacy system unavailable | Adapter read errors, intake lag | Backoff, park on retry queue, ops alert; drain on recovery | None: claims queued, not dropped |
| Claude API 429/5xx/timeout | Gateway error metrics | Backoff ×N; then fallback to manual queue | None: checkpointed state; trace records reason |
| Engine worker crash | Pod restart, unacked message | Queue redelivers; resume from last checkpoint | None beyond the in-flight node |
| Worker exceeds cap or budget | Cap/budget counters | Stop run, manual queue with trace | Partial results kept, labelled incomplete |
| One complex worker fails after retries | Worker error | Merge marks analysis incomplete; claim flagged for adjuster | Draft shows missing analysis |
| Invalid model output | Schema validation | One retry with error feedback (proposed), then manual queue | None |
| Write-back to legacy fails | Adapter error, DLQ | Retry idempotently by `approval_id`; alert | Approval recorded; legacy update delayed |
| Checkpoint DB unavailable | DB health checks | Engine stops consuming; queue buffers | None; processing delayed |
| Trace store write fails | Trace error metric | Block run progress (audit is mandatory) and alert | None; delayed |
| Router drift | Monthly accuracy, edit rate | Raise threshold (more complex routing), retrain/revise rules | Higher cost until fixed |

## 14. Implementation Guidance
### 14.1 Build sequence
| Phase | Scope (components / FRs) | Exit criteria |
|---|---|---|
| 1 | Walking skeleton: `legacy_adapter` (read only) → `intake_queue` → `triage_engine` with router + simple path → `checkpoint_db`, `trace_store`, approval interrupt, minimal `triage_api` (FR-001–FR-006, FR-011, FR-015, FR-018) | Simple claim from test legacy instance reaches approval with full trace; crash/resume test passes |
| 2 | Review console, approval records, manual queue, work-queue integration (FR-012–FR-014, FR-019) | Adjuster UAT on simple claims; no outcome possible without approval |
| 3 | Complex path: orchestrator, 3 parallel workers, merge, drafting worker, caps and budgets (FR-007–FR-010, FR-016, FR-017) | Complex eval set within $3.00 average; cap tests pass |
| 4 | Write-back (INT-002), reporting, cost alerts, routing labels (FR-020–FR-022) | Reconciliation job clean; reports reviewed by claims ops |
| 5 | Hardening: router eval gate ≥ 94%, load test at 2×, security review, fairness extract (NFR-003, NFR-007, NFR-008, NFR-010) | Go-live review sign-off |

### 14.2 Engineering notes
- Keep the graph definition in one module with subgraphs per path; state is a typed schema where each worker owns exactly one key (enforce in code review and tests).
- Model IDs, prices, budgets, caps, routing thresholds and SIU threshold are configuration, not code; every call logs model id and prompt version.
- Prompts are versioned files; changes go through the eval set (routing accuracy, cost per claim) before release.
- Idempotency keys: `claim_id` for intake, `run_id + node` for tool calls, `approval_id` for write-back.
- Use LangGraph's Postgres checkpointer in every non-dev environment; MemorySaver only in unit tests.
- The Mermaid sources in `diagrams/*.mmd` are the code-adjacent copies of every diagram; keep them in the repo next to the code they describe. `diagrams/diagrams.spec.json` is the source of truth for both the Mermaid files and the draw.io pack.

## 15. Risks, Assumptions and Open Questions
### 15.1 Architecture risks
| ID | Risk | Impact | Likelihood | Mitigation |
|---|---|---|---|---|
| AR-001 | Complex claims misrouted as simple | H | M | Rules for hard complex criteria; low confidence → complex (AD-003, AD-004); `ROUTING_LABEL` feedback; eval gate |
| AR-002 | Adjusters rubber-stamp drafts (automation bias) | H | M | Evidence-first console; incomplete analyses flagged; edit/reject-rate monitoring; sampling audits |
| AR-003 | Write-back mechanism to legacy undefined | M | H | Isolate in adapter behind `approval_id`; phase 4; OQ-4 |
| AR-004 | Complex-path cost exceeds $3.00 | M | M | Token budgets, model tiering, prompt caching, cost alerts |
| AR-005 | Prompt injection via claim documents | M | M | Documents as data blocks; read-only tools; schema validation; no write tools for agents |
| AR-006 | PII sent to third-party model beyond need | H | L | Model Gateway minimisation; vendor data terms (OQ-10) |
| AR-007 | Legacy load limits throttle intake at 2× volume | M | M | Rate-limited adapter; CDC/event feed if available (OQ-8) |
| AR-008 | False fraud signals harm claimants | H | M | Evidence required per indicator; humans decide; fairness review |

### 15.2 Assumptions
- Hosting: carrier-controlled cloud tenancy with a container platform and private connectivity to the data centre (proposed; PRD names no platform).
- Intake queue, object storage, Triage Records DB (PostgreSQL), append-only trace store, review console and reporting/BI tool are proposed technologies.
- The existing adjuster work-queue tool can create tasks via API and deep-link to an external page (OQ-9).
- Router uses rules plus a Claude classifier; model tier per node (smaller for routing/extraction, larger for orchestrator) is proposed.
- `thread_id` is derived from `claim_id` and a run number so a re-triage gets a new thread.
- Staged documents are deleted after a run closes; checkpoints kept 30 days after run completion (proposed, subject to OQ-6).
- Invalid model output gets one retry with error feedback before the manual queue (proposed; PRD says only "validation between steps").
- A corporate IdP with OIDC and MFA exists.

### 15.3 Open questions
| # | Question | Blocks | Owner |
|---|---|---|---|
| OQ-1 | Confirm triage-time target "2 days → 4 hours" (PRD OQ 1) | NFR-001 sizing | Engagement lead |
| OQ-2 | Simple-claim criteria (PRD OQ 2) | `router` rules, eval set | Claims leadership |
| OQ-3 | Low-confidence claims: complex path or manual queue? (PRD OQ 3) | AD-004 default | Claims operations |
| OQ-4 | How approved outcomes reach the legacy system (PRD OQ 4) | INT-002, `legacy_adapter` scope | Client IT |
| OQ-5 | Which states' rules and deadlines apply (PRD OQ 5) | `regulatory_due_at`, escalation | Compliance |
| OQ-6 | Retention period for traces and approvals (PRD OQ 6) | Trace Store WORM, checkpoint pruning | Compliance |
| OQ-7 | Allowed fraud data sources and SIU threshold (PRD OQ 7) | INT-004, `fraud_worker` | SIU lead |
| OQ-8 | Daily volume and peak (PRD OQ 8) | Scaling, legacy rate limits | Claims operations |
| OQ-9 | Can the existing work-queue tool create tasks by API and deep-link to the console, or must the console host the queue? (new) | AD-006, INT-006 | Client IT |
| OQ-10 | Data-processing and retention terms with Anthropic for claimant PII / health information (new) | INT-005, go-live | Legal / procurement |
| OQ-11 | Does the legacy system offer events/CDC, or only polling? (new) | INT-001 latency and load | Legacy system owner |
| OQ-12 | Which cloud platform and existing shared services (queue, object store, observability) must be used? (new) | Deployment, AD-011 | Enterprise architecture |

## 16. Traceability Matrix
| Requirement | Components (ids) | Diagrams | Decisions |
|---|---|---|---|
| FR-001 | `legacy_adapter`, `intake_queue`, `doc_store` | context, containers, seq_simple, integration | AD-008 |
| FR-002 | `legacy_adapter`, `intake_queue` | containers, seq_simple, claim_states | AD-008 |
| FR-003 | `router`, `triage_db` | orchestration, seq_simple, data_model | AD-001, AD-003 |
| FR-004 | `router`, `route_gate` | orchestration, seq_simple, claim_states | AD-003, AD-004 |
| FR-005 | `extract`, `valid_gate`, `coverage_check`, `draft_simple` | orchestration, seq_simple | AD-001 |
| FR-006 | `coverage_check`, `coverage_worker`, `policy_admin` | orchestration, seq_simple, integration | AD-002 |
| FR-007 | `orchestrator`, `drafting_worker` | orchestration, seq_complex | AD-001, AD-002 |
| FR-008 | `docs_worker`, `coverage_worker`, `fraud_worker`, `drafting_worker` | orchestration, seq_complex | AD-002 |
| FR-009 | `merge`, `checkpoint_db` | orchestration, seq_complex, data_model | AD-002 |
| FR-010 | `fraud_worker`, `fraud_sources` | orchestration, seq_complex, data_model, integration | AD-002 |
| FR-011 | `approval_gate`, `checkpoint_db`, `work_queue` | orchestration, seq_simple, seq_complex, seq_approval, claim_states | AD-006 |
| FR-012 | `review_console`, `triage_api` | containers, seq_approval | AD-006 |
| FR-013 | `triage_api`, `triage_db` | seq_approval, data_model | AD-006 |
| FR-014 | `outcome_out`, `legacy_adapter` | orchestration, seq_approval, claim_states, security | AD-010 |
| FR-015 | `triage_engine`, `checkpoint_db` | containers, seq_recovery, data_model | AD-005 |
| FR-016 | `orchestrator`, `llm_gateway`, `manual_queue` | orchestration, seq_complex, seq_recovery | AD-007 |
| FR-017 | `triage_engine`, `llm_gateway`, `manual_queue` | seq_recovery, integration | AD-007 |
| FR-018 | `trace_store`, `llm_gateway` | containers, security, data_model | AD-009 |
| FR-019 | `manual_queue`, `trace_store`, `triage_db` | orchestration, seq_recovery, data_model | AD-009 |
| FR-020 | `reporting` | containers, deployment | n/a |
| FR-021 | `reporting` | integration | AD-007 |
| FR-022 | `review_console`, `triage_api`, `triage_db` | seq_approval, data_model | AD-003 |
| NFR-001 – NFR-010 | see §12 | deployment, security | AD-002, AD-005, AD-007 – AD-011 |

## Appendix A: Diagram Index
| Page | Diagram | Type | Mermaid file |
|---|---|---|---|
| 1 | System Context | graph | `diagrams/01-context.mmd` |
| 2 | Container Architecture | graph | `diagrams/02-containers.mmd` |
| 3 | Agent Workflow Orchestration | graph | `diagrams/03-orchestration.mmd` |
| 4 | Sequence: ingest, route and triage a simple claim | sequence | `diagrams/04-seq_simple.mmd` |
| 5 | Sequence: complex claim with parallel workers | sequence | `diagrams/05-seq_complex.mmd` |
| 6 | Sequence: adjuster approves, edits or rejects | sequence | `diagrams/06-seq_approval.mmd` |
| 7 | Sequence: crash recovery and manual fallback | sequence | `diagrams/07-seq_recovery.mmd` |
| 8 | Triage Run Lifecycle | state | `diagrams/08-claim_states.mmd` |
| 9 | Logical Data Model | er | `diagrams/09-data_model.mmd` |
| 10 | Integration View | graph | `diagrams/10-integration.mmd` |
| 11 | Deployment View | graph | `diagrams/11-deployment.mmd` |
| 12 | Security & Trust Boundaries | graph | `diagrams/12-security.mmd` |

## Appendix B: Glossary
| Term | Definition |
|---|---|
| HLSA | High-Level Solution Architecture |
| Triage | Initial assessment of a claim to decide how it is handled |
| Router | Graph entry node that classifies a claim as simple or complex |
| Orchestrator-workers | A lead agent delegates structured tasks to specialist workers and merges results |
| Checkpoint / thread | LangGraph's saved state after each node, grouped by thread ID, used to pause, resume and recover |
| Interrupt | LangGraph mechanism that pauses a run at a node until resumed with input (the approval gate) |
| Model Gateway | In-process library through which every Claude call passes (budgets, minimisation, cost logging) |
| WORM | Write once, read many: storage that prevents modification or deletion during retention |
| DLQ | Dead-letter queue for messages that repeatedly fail |
| SIU | Special investigations unit |
| FNOL | First notice of loss |
