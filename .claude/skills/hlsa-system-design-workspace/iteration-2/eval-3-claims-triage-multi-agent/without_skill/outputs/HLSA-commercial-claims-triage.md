# High-Level Solution Architecture: Commercial Claims Triage

| Field | Value |
|---|---|
| Document status | Draft for engineering kick-off |
| Version | 0.1 |
| Date | 2026-12-18 |
| Input | `docs/usecase/PRD-commercial-claims-triage.md` (PRD v0.1) |
| Diagram pack | `diagrams/commercial-claims-triage-hlsa.drawio` (one page per diagram below) |
| Mermaid sources | `mermaid/*.mmd` (same diagrams, for the repo) |

> Notation: `FR-xxx`, `NFR-xxx`, `BR-xxx`, `US-xxx` refer to the PRD. `ADR-xx` refers to the decisions in section 4. Items marked **(assumption)** are architect's choices not fixed by the PRD and should be confirmed.

---

## 1. Summary

The solution is a **route-first, durable agent graph** built on LangGraph and the Claude API, sitting beside the carrier's legacy claims system:

1. A **Legacy Claims Adapter** pulls new claims (with backoff and a retry queue) and publishes an idempotent `ClaimReceived` event.
2. A **Triage Runtime** (stateless Python workers running a LangGraph `StateGraph`) starts one run per claim, `thread_id = claim_id`. Every node is checkpointed to **Postgres**.
3. A **Router** (deterministic rules first, then a small-model classifier) picks the path. Uncertain claims never go simple (FR-004).
4. **Simple path:** a fixed three-node workflow `extract -> check_coverage -> draft` with validation gates (FR-005).
5. **Complex path:** an **orchestrator** fans out structured handoffs to **documents, coverage and fraud-signal workers in parallel** (LangGraph `Send`), each writing only to its own state key; the orchestrator merges, then calls the **drafting worker** (FR-007..FR-009).
6. Both paths converge on an **Approval Gate** implemented with LangGraph `interrupt()`; the run sleeps at a checkpoint until an adjuster approves, edits or rejects in the **Adjuster Workbench** (FR-011..FR-014).
7. Only after recorded approval does the **Outcome Publisher** write back to the legacy system through the adapter (transactional outbox). No code path can issue a payout/denial without an approval record (BR-001).
8. Cross-cutting **Guardrails** (iteration caps, token budgets, retries) send any unrecoverable run to the **Manual Queue** with reason and last step (FR-016, FR-017, FR-019). Every step is traced (OpenTelemetry/LangSmith) and summarised into an **append-only audit store** and a **reporting mart** (FR-018, FR-020).

---

## 2. Architecture drivers

| Driver | Source | Architectural consequence |
|---|---|---|
| Cheap, predictable path for most claims | Goals, BR-002, BR-003, NFR-002 | Router in front; simple path is a fixed workflow, not an agent; small model tier by default |
| Multi-agent only for complex claims | FR-007..FR-009, BR-004 | Orchestrator-workers subgraph with `Send` fan-out and per-worker state keys |
| Human owns every payout/denial | FR-011..FR-014, BR-001 | `interrupt()` approval gate; write-back only via approval-gated outbox; DB constraint enforcing approval |
| Never lose work, never loop | FR-015..FR-017, NFR-004 | Durable Postgres checkpointer; caps/budgets in state; retry with backoff; manual-queue fallback |
| Explain everything to a regulator | FR-018, FR-019, NFR-005 | OTel traces per node/tool; immutable audit records with model version, cost, decision |
| Legacy system limits | FR-001, FR-002, §13 | Dedicated adapter with rate limiting, backoff, retry queue; no direct coupling from agents |
| Cost and routing quality visibility | FR-020..FR-022, NFR-003 | Per-run cost accounting in state; routing corrections captured as labels; reporting mart and alerts |
| PII / regulated data | NFR-007, NFR-006 | Private network, TLS, AES-256 at rest, RBAC, PII-minimised prompts and traces, zero-retention API terms |

---

## 3. Diagrams

### 3.1 System context (draw.io page 1: "1 System Context")

Who and what the system talks to. The triage system is a recommender; the legacy claims system remains the system of record.

```mermaid
flowchart LR
    adjuster(["Claims adjuster"])
    siu(["SIU investigator"])
    ops(["Claims operations manager"])
    comp(["Compliance reviewer"])
    eng(["FDE / platform engineer"])

    subgraph sys["Commercial Claims Triage System"]
        cts["Triage platform<br/>route, triage, draft, approval gate"]
    end

    legacy[("Legacy claims system<br/>system of record")]
    pas[("Policy administration system")]
    docs[("Claim document repository<br/>FNOL, invoices, photos, reports")]
    fraud[("Fraud data sources<br/>internal history, industry DBs")]
    claude["Claude API<br/>Anthropic"]
    wq["Adjuster work-queue tool"]
    idp["Corporate identity provider<br/>SSO / OIDC"]

    legacy -- "new claims (poll / events)" --> cts
    cts -- "approved outcome write-back" --> legacy
    cts -- "read policy terms" --> pas
    cts -- "read documents" --> docs
    cts -- "read fraud indicators" --> fraud
    cts -- "LLM inference (HTTPS)" --> claude
    cts -- "approval and manual-queue tasks" --> wq
    idp -- "SSO tokens" --> cts

    adjuster -- "review, approve, edit, reject" --> cts
    siu -- "review fraud referrals" --> cts
    ops -- "dashboards, alerts" --> cts
    comp -- "traces, audit records" --> cts
    eng -- "operate, traces, replays" --> cts
```

### 3.2 Container / logical architecture (page 2: "2 Containers")

```mermaid
flowchart TB
    subgraph ext["External / existing systems"]
        legacy[("Legacy claims system")]
        pas[("Policy admin system")]
        docrepo[("Document repository")]
        fraudsrc[("Fraud data sources")]
        claude["Claude API"]
    end

    subgraph ingest["Integration layer"]
        adapter["Legacy Claims Adapter<br/>poll/CDC, rate limit, backoff"]
        retryq[["Intake retry queue + DLQ"]]
        bus[["Claim event queue<br/>ClaimReceived"]]
        publisher["Outcome Publisher<br/>outbox relay, approval-gated"]
    end

    subgraph core["Triage runtime (LangGraph workers, Python)"]
        api["Triage API<br/>start / resume / status"]
        tgraph["Triage Graph<br/>router, simple workflow,<br/>complex orchestrator + workers,<br/>approval gate"]
        guard["Guardrails<br/>caps, token budgets, retries"]
        tools["Tool Gateway<br/>policy, documents, fraud, OCR"]
        llm["LLM Client<br/>model tiering, cost metering"]
    end

    subgraph human["Human-in-the-loop"]
        wb["Adjuster Workbench<br/>web UI + BFF"]
        wq["Work-queue tool<br/>approval + manual queues"]
    end

    subgraph data["Data and observability"]
        ckpt[("Postgres<br/>LangGraph checkpointer")]
        opdb[("Postgres<br/>triage operational DB<br/>runs, decisions, outbox")]
        obj[("Object storage<br/>document text cache")]
        trace[("Trace store<br/>OTel / LangSmith")]
        audit[("Append-only audit store<br/>WORM")]
        mart[("Reporting mart<br/>+ dashboards, alerts")]
    end

    legacy --> adapter
    adapter -- "transient failure" --> retryq --> adapter
    adapter --> bus --> api
    api --> tgraph
    tgraph --> guard
    tgraph --> tools
    tgraph --> llm --> claude
    tools --> pas
    tools --> docrepo
    tools --> fraudsrc
    tools --> obj
    tgraph <--> ckpt
    tgraph --> opdb
    tgraph -- "interrupt: approval task" --> wq
    wb <--> wq
    wb -- "decision (resume)" --> api
    opdb -- "outbox rows" --> publisher --> adapter --> legacy
    tgraph -.->|spans| trace
    opdb -.->|CDC| audit
    opdb -.->|ETL| mart
    trace -.->|"cost, latency"| mart
```

### 3.3 Triage graph: router, workflow and orchestrator-workers (page 3: "3 Agent Graph")

This is the LangGraph topology engineers implement. Solid boxes are graph nodes; every node transition is a checkpoint.

```mermaid
flowchart TD
    START((start)) --> load["load_claim<br/>normalize intake payload"]
    load --> route{"router<br/>rules then classifier"}
    route -- "simple, confidence >= threshold" --> ex["simple.extract"]
    route -- "complex OR low confidence" --> orch["complex.orchestrator<br/>plan handoffs"]
    route -- "cannot classify / invalid" --> manual

    ex --> v1{"validate extraction"}
    v1 -- "fail" --> manual
    v1 -- "pass" --> cov["simple.check_coverage<br/>cite policy sections"]
    cov --> v2{"validate coverage"}
    v2 -- "fail" --> manual
    v2 -- "pass" --> dr["simple.draft"]
    dr --> gate

    orch -- "Send" --> wd["worker.documents<br/>writes state.documents"]
    orch -- "Send" --> wc["worker.coverage<br/>writes state.coverage"]
    orch -- "Send" --> wf["worker.fraud_signals<br/>writes state.fraud"]
    wd --> merge["complex.merge<br/>orchestrator only"]
    wc --> merge
    wf --> merge
    merge --> wdr["worker.drafting<br/>writes state.draft"]
    wdr --> gate

    gate[["approval_gate<br/>interrupt and wait for adjuster"]]
    gate -- "approve / edit" --> rec["record_decision<br/>+ enqueue outbox"]
    gate -- "reject" --> back["return_to_adjuster_queue"]
    rec --> END((end))
    back --> END
    manual["manual_queue<br/>reason + last step"] --> END

    guard{{"guardrail check on every node:<br/>iteration cap, token budget,<br/>retries exhausted"}} -.->|breach| manual
```

### 3.4 Sequence: simple claim (page 4: "4 Seq Simple")

```mermaid
sequenceDiagram
    autonumber
    participant L as Legacy claims system
    participant A as Legacy adapter
    participant Q as Claim event queue
    participant G as Triage graph
    participant C as Checkpointer (Postgres)
    participant T as Tool gateway
    participant M as Claude API
    participant W as Work queue / Workbench

    A->>L: poll new claims (rate limited)
    L-->>A: claim + document refs
    A->>Q: ClaimReceived (idempotency key = claim_id)
    Q->>G: start run, thread_id = claim_id
    G->>C: checkpoint (load_claim)
    G->>M: router classification (small tier)
    M-->>G: simple, confidence 0.97, reason
    G->>C: checkpoint (router)
    G->>T: fetch documents and text
    G->>M: extract claim fields (structured output)
    G->>G: validate extraction
    G->>C: checkpoint (extract)
    G->>T: get policy coverages
    G->>M: coverage check with cited sections
    G->>C: checkpoint (check_coverage)
    G->>M: draft outcome
    G->>C: checkpoint (draft)
    G->>W: create approval task
    G->>C: checkpoint (interrupt, run paused)
    Note over G,W: Run sleeps; no compute held while waiting
```

### 3.5 Sequence: complex claim with approval and write-back (page 5: "5 Seq Complex")

```mermaid
sequenceDiagram
    autonumber
    participant G as Orchestrator node
    participant D as Documents worker
    participant V as Coverage worker
    participant F as Fraud-signal worker
    participant R as Drafting worker
    participant C as Checkpointer
    participant W as Adjuster Workbench
    participant O as Operational DB + outbox
    participant P as Outcome publisher
    participant L as Legacy claims system

    G->>C: checkpoint (plan: 3 handoffs)
    par parallel fan-out (Send)
        G->>D: Handoff(task, inputs, return schema)
        D-->>G: state.documents
    and
        G->>V: Handoff(task, inputs, return schema)
        V-->>G: state.coverage
    and
        G->>F: Handoff(task, inputs, return schema)
        F-->>G: state.fraud (indicators + evidence)
    end
    G->>C: checkpoint (merge; missing results marked incomplete)
    G->>R: Handoff(merged findings)
    R-->>G: state.draft
    G->>C: checkpoint (draft)
    G->>W: approval task (recommendation, amount, evidence, fraud flags, SIU flag)
    Note over G,C: interrupt() - run paused at checkpoint
    W->>G: resume(thread_id, decision = approve with edits)
    G->>O: insert decision + outbox row (one transaction)
    G->>C: checkpoint (record_decision)
    P->>O: poll outbox
    P->>L: write approved outcome (via adapter, idempotent)
    L-->>P: ack
    P->>O: mark outbox row sent
```

### 3.6 Claim triage run lifecycle (page 6: "6 Run Lifecycle")

```mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Routing: run started
    Received --> IntakeRetry: adapter failure
    IntakeRetry --> Received: retry succeeds
    IntakeRetry --> ManualQueue: retries exhausted
    Routing --> SimpleTriage: simple and confident
    Routing --> ComplexTriage: complex or low confidence
    SimpleTriage --> AwaitingApproval: draft ready
    ComplexTriage --> AwaitingApproval: draft ready
    SimpleTriage --> ManualQueue: validation failed
    ComplexTriage --> ManualQueue: cap, budget or API failure
    AwaitingApproval --> Approved: approve or edit
    AwaitingApproval --> Rejected: reject with reason
    AwaitingApproval --> Escalated: regulatory deadline near
    Escalated --> AwaitingApproval: reassigned
    Approved --> WrittenBack: outbox delivered
    Rejected --> [*]
    ManualQueue --> [*]
    WrittenBack --> [*]
```

### 3.7 Data model (page 7: "7 Data Model")

Operational DB tables owned by the triage platform. LangGraph checkpoint tables are managed by the library and keyed by `thread_id`.

```mermaid
erDiagram
    CLAIM_INTAKE ||--o{ TRIAGE_RUN : "triaged by"
    TRIAGE_RUN ||--|| ROUTING_DECISION : has
    TRIAGE_RUN ||--o{ WORKER_RESULT : produces
    WORKER_RESULT ||--o{ FRAUD_INDICATOR : contains
    TRIAGE_RUN ||--o| DRAFT_OUTCOME : produces
    DRAFT_OUTCOME ||--o| ADJUSTER_DECISION : "decided by"
    ADJUSTER_DECISION ||--o| OUTBOX_EVENT : emits
    TRIAGE_RUN ||--o{ MANUAL_QUEUE_ITEM : "falls back to"
    TRIAGE_RUN ||--o{ COST_LEDGER : meters
    ROUTING_DECISION ||--o| ROUTING_LABEL : "corrected by"

    CLAIM_INTAKE {
        string claim_id PK
        string policy_ref
        json loss_details
        json document_refs
        timestamp received_at
        timestamp regulatory_due_at
    }
    TRIAGE_RUN {
        uuid run_id PK
        string claim_id FK
        string thread_id
        string path
        string status
        int iteration_count
        int tokens_used
        decimal cost_usd
        string trace_id
    }
    ROUTING_DECISION {
        uuid run_id PK
        string route
        float confidence
        string reason
        string rules_version
        string model_version
    }
    WORKER_RESULT {
        uuid id PK
        uuid run_id FK
        string worker
        string status
        json payload
        string model_version
    }
    FRAUD_INDICATOR {
        uuid id PK
        uuid worker_result_id FK
        string indicator
        float score
        json evidence_ref
    }
    DRAFT_OUTCOME {
        uuid id PK
        uuid run_id FK
        string recommendation
        decimal amount
        text draft_text
        json cited_sections
        boolean siu_flag
    }
    ADJUSTER_DECISION {
        uuid id PK
        uuid draft_id FK
        string adjuster_id
        string decision
        json edits
        string reason
        timestamp decided_at
    }
    OUTBOX_EVENT {
        uuid id PK
        uuid decision_id FK
        string status
        int attempts
    }
    MANUAL_QUEUE_ITEM {
        uuid id PK
        uuid run_id FK
        string reason
        string last_step
    }
    COST_LEDGER {
        uuid id PK
        uuid run_id FK
        string node
        string model
        int input_tokens
        int output_tokens
        decimal cost_usd
    }
    ROUTING_LABEL {
        uuid run_id PK
        string corrected_route
        string adjuster_id
    }
```

### 3.8 Deployment (page 8: "8 Deployment")

Cloud-neutral; shown on Kubernetes in the carrier's private cloud VPC **(assumption)**.

```mermaid
flowchart TB
    subgraph corp["Carrier corporate network"]
        users(["Adjusters, SIU, ops, compliance"])
        legacy[("Legacy claims system")]
        pas[("Policy admin system")]
        docrepo[("Document repository")]
        idp["Identity provider (OIDC)"]
    end

    subgraph vpc["Private cloud VPC"]
        subgraph k8s["Kubernetes cluster"]
            ing["Internal ingress / WAF"]
            wbpod["workbench-ui + bff<br/>2+ replicas"]
            apipod["triage-api<br/>2+ replicas"]
            workers["triage-workers<br/>LangGraph runtime, HPA on queue depth"]
            adapterpod["legacy-adapter<br/>singleton poller + leader election"]
            pubpod["outcome-publisher<br/>2 replicas"]
            otel["otel-collector"]
        end
        mq[["Managed message queue<br/>events, retry, DLQ"]]
        pg[("Managed Postgres HA<br/>checkpointer + operational DB")]
        s3[("Object storage, SSE AES-256")]
        audit[("WORM audit bucket")]
        dw[("Reporting warehouse + BI")]
        kms["KMS / secrets manager"]
        egress["Egress proxy, allow-list"]
    end

    claude["Claude API"]

    users --> ing --> wbpod --> apipod
    idp -.-> ing
    adapterpod <--> legacy
    adapterpod --> mq --> workers
    workers --> pg
    workers --> s3
    workers --> pas
    workers --> docrepo
    workers --> egress --> claude
    pubpod --> pg
    pubpod --> adapterpod
    workers --> otel --> dw
    pg -.-> audit
    kms -.-> workers
```

### 3.9 Security and trust boundaries (page 9: "9 Trust Boundaries")

```mermaid
flowchart LR
    subgraph tb1["TB1: Corporate users (SSO, RBAC)"]
        adj(["Adjuster"])
        siu(["SIU"])
        comp(["Compliance (read-only)"])
    end

    subgraph tb2["TB2: Triage platform (private VPC)"]
        wb["Workbench BFF<br/>authZ per claim"]
        rt["Triage runtime"]
        tg["Tool gateway<br/>read-only, allow-listed tools"]
        red["PII minimiser / redactor"]
        appr["Approval service<br/>only path to outbox"]
    end

    subgraph tb3["TB3: Systems of record (corporate)"]
        legacy[("Legacy claims")]
        pas[("Policy admin")]
        fraud[("Fraud data")]
    end

    subgraph tb4["TB4: External AI provider"]
        claude["Claude API<br/>zero data retention terms"]
    end

    adj -- "OIDC + MFA, TLS 1.2+" --> wb
    siu -- "OIDC, SIU role" --> wb
    comp -- "OIDC, auditor role" --> wb
    wb -- "decision with adjuster identity" --> appr
    rt -- "read-only service account" --> tg --> pas
    tg --> fraud
    rt --> red -- "TLS, minimum necessary data" --> claude
    appr -- "approved outcomes only, mTLS" --> legacy
    rt --x|"no write path"| legacy
```

---

## 4. Key design decisions (ADRs)

| ID | Decision | Alternatives considered | Rationale | PRD links |
|---|---|---|---|---|
| ADR-01 | **Single LangGraph `StateGraph` per claim with two subgraphs** (simple workflow, complex orchestrator) behind a router node. | Two separate services; fully agentic single agent for all claims. | One graph gives one thread, one checkpoint history and one trace per claim, which makes audit (FR-018) and resume (FR-015) uniform. Subgraphs keep the simple path a fixed workflow so it stays cheap (BR-002, BR-003). | FR-003, FR-005, FR-007 |
| ADR-02 | **Hybrid router: deterministic rules first, then a small-model classifier** returning `{route, confidence, reason}` via structured output. Rule hits for complex criteria (value threshold, multiple coverages, litigation/fraud flags) short-circuit. Confidence below threshold forces `complex` (or manual, per PRD OQ3; config flag). | LLM-only router; rules-only router. | Rules are explainable and free; the classifier handles fuzzy cases. Asymmetric error handling protects against the highest-impact risk (complex routed simple). Rules version and model version are recorded for audit. | FR-003, FR-004, NFR-003 |
| ADR-03 | **Simple path is code-defined with validation gates between steps** (Pydantic schemas on every model output). Validation failure goes to manual queue; no LLM self-repair loop beyond one schema-retry. | Agent with tools on the simple path. | Predictability and cost target of $0.40 (NFR-002). | FR-005, FR-006, US-003 |
| ADR-04 | **Orchestrator-workers using LangGraph `Send` for parallel fan-out; each worker writes to its own state key** (`documents`, `coverage`, `fraud`, `draft`) declared in a typed `TypedDict`/Pydantic state. Only `complex.merge` reads all keys. Workers receive a `Handoff{task, inputs, return_schema}` and an isolated message context. | Shared scratchpad / group chat; sequential workers. | Enforces BR-004 at the type level; parallelism serves the 4-hour target; isolated contexts reduce token cost and cross-talk. A failed worker yields `status=incomplete` rather than blocking the merge. | FR-007, FR-008, FR-009, US-004 |
| ADR-05 | **Approval gate via LangGraph `interrupt()`**; resume through `Command(resume=decision)` from the Workbench API on the same `thread_id`. | Polling a flag in a loop; separate approval workflow engine. | Native pause-at-checkpoint with zero compute held while waiting (approvals may take hours/days). Edits from the adjuster replace the draft in state before resuming, so downstream receives the edited version (US-005). | FR-011, FR-012, FR-013 |
| ADR-06 | **Approval-gated transactional outbox for write-back.** `record_decision` writes the decision and an outbox row in one Postgres transaction; a separate publisher delivers it to the legacy adapter idempotently. A DB constraint requires a non-null `adjuster_decision_id` with `decision in ('approve','approve_with_edits')` for any outcome outbox row. The runtime service account has **no** write permission to the legacy system. | Graph node calls legacy API directly. | Makes "no payout/denial without approval" structurally impossible to bypass (FR-014, BR-001) and decouples from legacy outages. Integration mechanics remain open (PRD OQ4); only the publisher changes. | FR-014, US-005 |
| ADR-07 | **Durable Postgres checkpointer (`PostgresSaver`), `thread_id = claim_id` (+ run suffix on re-triage)**; checkpoint after every node. Workers are stateless and horizontally scalable; any worker can resume any thread. | MemorySaver (dev only); Redis. | Required by FR-015/NFR-004; Postgres is already in the stack for the operational DB and supports HA and PITR. | FR-015, US-007 |
| ADR-08 | **Guardrails as state + node wrapper**: every node increments `iteration_count` and adds `tokens_used`/`cost_usd`; a wrapper checks caps (e.g. max 8 orchestrator turns, max 4 tool loops per worker, per-claim token budget derived from cost ceilings) before running the node. Retries use exponential backoff with jitter (tenacity) for tool and model calls; on exhaustion the graph routes to `manual_queue` with `reason` and `last_step`. | Rely on LangGraph `recursion_limit` only. | `recursion_limit` raises an error rather than a controlled fallback; explicit caps produce the auditable reason required by FR-019. | FR-016, FR-017, FR-019, BR-005 |
| ADR-09 | **Model tiering by node** **(assumption, tune with evals)**: small/fast tier (Haiku class) for router and simple-path extraction; mid tier (Sonnet class) for coverage reasoning, fraud signals, orchestrator and drafting. Prompt caching for policy text and system prompts. Model IDs pinned in config and recorded per call. | One model everywhere. | Keeps simple claims well under $0.40 and complex under $3.00 (NFR-002); pinned versions support explainability (FR-018). | NFR-002, FR-018 |
| ADR-10 | **Observability: OpenTelemetry spans for every node, tool call, handoff and model call**, exported to LangSmith (or equivalent) for engineers and summarised into an **append-only WORM audit store** for compliance. Cost ledger rows per model call feed the reporting mart; alerts on average cost per route and routing accuracy. | Application logs only. | Regulator-grade explainability needs an immutable, queryable record independent of the dev tooling. | FR-018, FR-020, FR-021, NFR-005 |
| ADR-11 | **Legacy adapter as an isolated service with rate limiting, leader-elected poller (or CDC if available), retry queue and DLQ.** Emits `ClaimReceived` with idempotency key `claim_id`. | Agents call legacy APIs directly as tools. | Protects legacy load limits, isolates the brittle integration, guarantees no dropped claims (US-001). | FR-001, FR-002 |
| ADR-12 | **Evidence-first Workbench**: approval view shows evidence, citations, fraud signals and incomplete-analysis banners before the recommendation; SIU flag blocks a "pay" recommendation from showing without the flag. Adjuster route corrections captured as labels. | Recommendation-first view. | Mitigates automation bias and supports FR-022 routing accuracy measurement. | FR-012, FR-022, US-006 |
| ADR-13 | **PII minimisation before model calls**: a redaction step drops fields not needed for the task (SSNs, bank details, health info unless relevant); traces store references to documents, not raw content. | Send full claim file. | NFR-007; reduces exposure in the external trust boundary. | NFR-007 |

---

## 5. Component responsibilities

| Component | Responsibility | Tech (proposed) | Key FRs |
|---|---|---|---|
| Legacy Claims Adapter | Poll/CDC new claims, fetch metadata and document refs, rate-limit, retry with backoff, publish `ClaimReceived`; deliver approved outcomes to legacy | Python service, tenacity, message queue client | FR-001, FR-002 |
| Claim event queue | Buffer intake, absorb peaks, retry and DLQ | Managed queue (SQS / Service Bus / Kafka) | FR-002, NFR-008 |
| Triage API | Start runs, resume on adjuster decision, run status, replay for engineers | FastAPI | FR-011, FR-015 |
| Triage Graph | Router, simple workflow, orchestrator, workers, merge, approval gate, manual fallback | LangGraph (Python), Pydantic state | FR-003..FR-013 |
| Tool Gateway | Read-only, allow-listed tools: policy lookup, document text (OCR), fraud lookup; caching in object storage | Python module, per-tool timeouts and retries | FR-006, FR-010 |
| LLM Client | Model selection by node, structured outputs, prompt caching, token/cost metering | Anthropic Python SDK | FR-018, NFR-002 |
| Guardrails | Iteration caps, token budgets, retry policy, fallback routing | Node wrapper / decorator | FR-016, FR-017, FR-019 |
| Adjuster Workbench | Approval and manual-queue views, approve/edit/reject, routing correction, SIU referral | Web UI + BFF, integrated with existing work-queue tool | FR-012, FR-013, FR-022 |
| Outcome Publisher | Outbox relay to adapter, idempotent, retries | Python worker | FR-014 |
| Checkpointer DB | LangGraph checkpoints and writes | Postgres (`langgraph-checkpoint-postgres`) | FR-015 |
| Operational DB | Runs, routing decisions, worker results, drafts, decisions, outbox, cost ledger | Postgres | FR-013, FR-019 |
| Trace store / Audit store | Engineering traces; immutable compliance records | OTel + LangSmith; WORM object storage | FR-018, NFR-005 |
| Reporting mart | Claims by route, cost per route, triage time, routing accuracy, alerts | Warehouse + BI | FR-020, FR-021 |

---

## 6. Typed graph state (implementation sketch)

```python
class Handoff(BaseModel):
    task: str
    inputs: dict
    return_schema: str          # name of the Pydantic model the worker must return

class WorkerOutput(BaseModel):
    status: Literal["complete", "incomplete", "failed"]
    payload: dict | None
    evidence: list[EvidenceRef]
    model_version: str

class ClaimTriageState(TypedDict):
    claim: ClaimIntake                  # owner: load_claim
    route: RoutingDecision | None       # owner: router
    extraction: Extraction | None       # owner: simple.extract
    documents: WorkerOutput | None      # owner: worker.documents
    coverage: WorkerOutput | None       # owner: worker.coverage / simple.check_coverage
    fraud: WorkerOutput | None          # owner: worker.fraud_signals
    merged: MergedFindings | None       # owner: complex.merge (orchestrator only)
    draft: DraftOutcome | None          # owner: worker.drafting / simple.draft
    decision: AdjusterDecision | None   # owner: approval_gate (from resume)
    budget: Budget                      # iteration_count, tokens_used, cost_usd (reducer: add)
    fallback: Fallback | None           # reason, last_step
```

One owner per key (BR-004) is enforced in code review and by a unit test that inspects each node's returned keys.

---

## 7. Non-functional requirements mapping

| NFR | How the architecture meets it |
|---|---|
| NFR-001 Performance (median <= 4 h; simple <= 5 min processing) | Event-driven start; parallel workers via `Send`; HPA on queue depth; adjuster wait dominates, so Workbench queue ordering by regulatory due date and age. |
| NFR-002 Cost (<= $0.40 / <= $3.00) | Router first; small tier for simple path; prompt caching; per-claim token budget; cost ledger + alert (FR-021). |
| NFR-003 Routing accuracy >= 94% | Hybrid router; offline eval set from labelled history before launch; adjuster corrections as labels; monthly accuracy report; rules/model versions recorded. |
| NFR-004 Reliability | Postgres checkpointer, idempotent nodes (tools are read-only; write-back only via outbox), caps enforced by wrapper. |
| NFR-005 Auditability | OTel traces + WORM audit store; decision records with identity and timestamp; retention configurable (PRD OQ6). |
| NFR-006 Compliance | `regulatory_due_at` per claim; escalation job for claims near deadline; human decision on every outcome. |
| NFR-007 Security & privacy | Trust boundaries in 3.9; TLS 1.2+/mTLS; AES-256 via KMS; RBAC via OIDC roles; PII minimiser; egress allow-list. |
| NFR-008 Scalability (2x volume) | Stateless workers scale horizontally; queue buffers bursts; adapter rate limits protect legacy. |
| NFR-009 Availability 99.5% | Multi-replica services, managed HA Postgres and queue; claims arriving in outages stay queued and are processed on recovery. |
| NFR-010 Fairness | Reporting mart retains routing and fraud-signal outcomes for quarterly disparate-impact review; fraud signals never auto-act. |

---

## 8. Failure handling

| Failure | Detection | Behaviour |
|---|---|---|
| Legacy system down at intake | Adapter call fails | Backoff; claim ref to retry queue; ops alert after N failures; DLQ never silently dropped (US-001) |
| Worker crash / pod eviction | Run not progressing | Another worker resumes from last checkpoint on same `thread_id` (FR-015) |
| Model API 429/5xx | SDK error | Exponential backoff with jitter; on exhaustion -> manual queue with reason (FR-017) |
| Model output fails schema | Pydantic validation | One structured retry, then manual queue (simple) or `incomplete` worker result (complex) |
| One complex worker fails | Worker status `failed` | Merge marks analysis incomplete; Workbench shows banner; claim flagged (US-004) |
| Cap or budget reached | Guardrail wrapper | Stop, manual queue with trace link (FR-016) |
| Write-back fails | Outbox attempts | Publisher retries; after limit, ops alert; decision already recorded so nothing is lost |
| Adjuster never acts | Due-date job | Escalate to supervisor queue before regulatory deadline |

---

## 9. Traceability: requirements to components

| Requirement | Components / diagram |
|---|---|
| FR-001, FR-002 | Legacy adapter, event queue, retry queue (3.2, 3.4, 3.6) |
| FR-003, FR-004 | Router node (3.3), routing_decision table (3.7) |
| FR-005, FR-006 | Simple subgraph (3.3, 3.4) |
| FR-007..FR-010 | Orchestrator, workers, merge (3.3, 3.5); fraud_indicator (3.7) |
| FR-011..FR-014 | Approval gate, Workbench, approval-gated outbox (3.3, 3.5, 3.9) |
| FR-015..FR-017, FR-019 | Checkpointer, guardrails, manual queue (3.2, 3.3, 3.6) |
| FR-018 | OTel, trace store, audit store (3.2, 3.8) |
| FR-020..FR-022 | Cost ledger, routing_label, reporting mart (3.2, 3.7) |
| NFR-007 | Trust boundaries (3.9), deployment (3.8) |

---

## 10. Architecture risks and open questions

| # | Item | Impact on design | Proposed default until answered |
|---|---|---|---|
| PRD OQ2 | Simple vs complex criteria | Router rules content | Start with value threshold + single coverage + no litigation/fraud flags = simple; tune on labelled history |
| PRD OQ3 | Low-confidence routing target | Router config flag | Route to complex |
| PRD OQ4 | Write-back mechanism | Outcome publisher implementation | Outbox + adapter call; swappable to "adjuster enters in legacy" (publisher then only notifies) |
| PRD OQ5 | State deadlines | `regulatory_due_at` computation | Config table per state; escalation at 80% of window |
| PRD OQ6 | Retention period | Audit store lifecycle | WORM with configurable retention, default 7 years **(assumption)** |
| PRD OQ7 | Fraud data sources, SIU threshold | Tool gateway connectors; threshold config | Internal history only in phase 1 |
| PRD OQ8 | Volume and peaks | Worker sizing, queue throughput, model rate limits | Size for 2x stated volume; confirm API rate limits with provider |
| A-1 | Data residency / provider terms for PII to Claude API | May require a specific deployment channel (direct API vs cloud marketplace) | Confirm with compliance before build |
| A-2 | Existing work-queue tool API | Workbench may embed in it or stand alone | Integrate tasks via its API; Workbench as deep-linked view |

---

## 11. Suggested build sequence

1. Graph skeleton with typed state, Postgres checkpointer, guardrail wrapper, manual-queue fallback, OTel tracing (walking skeleton end to end on fixture claims).
2. Router (rules + classifier) with offline eval harness on labelled historical claims (target >= 94%).
3. Simple path + approval gate + Workbench minimal view + outbox (stubbed publisher).
4. Complex orchestrator and workers with `Send` fan-out; incomplete-result handling.
5. Legacy adapter and real outcome publisher (after OQ4).
6. Cost ledger, reporting mart, alerts; fairness review dataset.
7. Load test at 2x volume; chaos tests (kill workers mid-run, API faults) to prove resume and fallback.

---

## Appendix: file index

| File | Content |
|---|---|
| `HLSA-commercial-claims-triage.md` | This document |
| `diagrams/commercial-claims-triage-hlsa.drawio` | draw.io file, 9 pages matching sections 3.1 to 3.9 |
| `mermaid/01-system-context.mmd` ... `mermaid/09-trust-boundaries.mmd` | Mermaid sources extracted from section 3 |
| `scripts/build_diagrams.py` | Regenerates the draw.io file and extracts the Mermaid files from this document |
