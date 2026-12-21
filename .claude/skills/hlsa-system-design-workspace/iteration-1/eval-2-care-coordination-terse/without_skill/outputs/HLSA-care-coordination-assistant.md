# High-Level Solution Architecture: Care-Coordination Assistant

| Field | Value |
|---|---|
| Status | Draft for design review |
| Version | 0.1 |
| Date | 2026-12-18 |
| Input | `docs/usecase/PRD-care-coordination-assistant.md` (v0.1) |
| Diagram pack | `care-coordination-assistant-architecture.drawio` (9 pages, one per diagram below); Mermaid sources in `mermaid/` |

> References such as `FR-012`, `NFR-003`, `US-004`, `BR-001`, `OQ-4` point to the PRD (OQ = PRD section 15 open question). Items marked **[Decision]** are design choices made here and are proposed for confirmation at the review; items marked **[Assumption]** fill gaps the PRD leaves open.

---

## 1. Summary

The assistant is built as an **MCP host application** (the Coordinator App) that runs Claude's tool-use loop on the server side, and reaches enterprise systems only through **three MCP servers**, each integrated once and reusable by any future host (BR-007, FR-001, FR-025):

| MCP server | Exposes | Mode |
|---|---|---|
| **EHR MCP server** | `patient://{id}/summary` resources for EHR A and EHR B | Read-only (BR-003, FR-002) |
| **Scheduling MCP server** | `find_slots` tool, fan-out to scheduling systems 1–3 | Read-only (FR-007) |
| **Care-Actions MCP server** | `book_appointment`, `create_referral` | Write, approval-gated, idempotent (FR-010–FR-013) |

Five architectural guardrails carry most of the PRD's risk:

1. **Every call is made as the signed-in user.** Per-user OAuth tokens live in a vault and are fetched by a Token Broker at execution time. They never enter the model context, prompts, tool results or logs (FR-020, NFR-003, BR-002/004).
2. **Writes need a signed approval, enforced twice.** The host pauses the loop and shows an approval card. The Care-Actions server will not execute without a short-lived approval token bound to the exact action payload (FR-012, BR-001).
3. **A single Tool Gateway sits in front of every tool call.** It applies the allowlist and user scope, the call cap, timeouts, retries, output trimming, untrusted-data marking and audit logging. No tool call can bypass it (FR-016–FR-019, FR-022, FR-023).
4. **The audit log is append-only and tamper-evident**, with a searchable index by user, patient, tool and date (FR-023, FR-024, NFR-006).
5. **Everything on the PHI path sits inside a BAA boundary**, including the Claude endpoint (NFR-001).

---

## 2. Architecture drivers

| Driver | Source | Architectural response |
|---|---|---|
| Integrate each system once, reuse across hosts | BR-007, FR-025, US-008, NFR-010 | MCP servers with a pluggable adapter per backend system; hosts only know MCP |
| Read freely, write only after human approval | BR-001, FR-012 | Approval Service + signed approval token checked by the Care-Actions server |
| Act only with the user's own permissions | US-006, FR-019–FR-021 | OIDC SSO, OAuth 2.1 at MCP servers, Token Broker + vault for downstream tokens; no service or admin credentials |
| Zero credential exposure | NFR-003, BR-004 | Tokens are handled only in server-side code below the model boundary; log scrubbing; secret scanning on transcripts |
| 100% audited tool calls | FR-023, NFR-006 | Gateway-level audit interceptor plus server-side audit at each MCP server; hash-chained WORM store |
| Prompt-injection resistance | US-009, BR-005, FR-022 | Output sanitizer (field allowlist + `<untrusted_data>` envelope); writes can't skip approval |
| Robust tool engineering | FR-013–FR-018, NFR-008 | 10 s timeout, 3 attempts with jittered backoff, per-task call cap, `is_error` results, idempotency keys |
| Partial results across 3 schedulers | FR-009, NFR-007 | Parallel fan-out with per-adapter timeout and a `unavailable_systems` field |
| Don't merge divergent EHR data | FR-004, US-001 | Patient-link lookup returns both sources; diff flagged, never merged |
| HIPAA minimum necessary, encryption | NFR-002, NFR-005 | Field-level projections in adapters; TLS 1.2+ everywhere; AES-256 at rest with KMS |

---

## 3. System context

Who and what the assistant interacts with. EHR access is strictly read; scheduling is read plus approved booking.

```mermaid
flowchart LR
    coord([Care coordinator])
    approver([Approver<br/>coordinator or supervisor - OQ-2])
    comp([Compliance officer])
    eng([Integration engineer])

    subgraph sys[Care-Coordination Assistant]
        cca[Coordinator App + MCP servers]
    end

    idp[Enterprise IdP<br/>OIDC / OAuth 2.1]
    vault[Secrets vault]
    claude[Claude API<br/>under BAA]
    ehrA[(EHR A)]
    ehrB[(EHR B)]
    s1[(Scheduling 1)]
    s2[(Scheduling 2)]
    s3[(Scheduling 3)]
    ref[Referral destination<br/>TBD - OQ-3]
    empi[EMPI / patient matching<br/>OQ-6]
    siem[SIEM / audit archive]

    coord -->|asks, reviews, chooses| cca
    approver -->|approves / rejects writes| cca
    comp -->|queries audit log| cca
    eng -->|adds adapters| cca
    cca -->|SSO, token validation| idp
    cca -->|per-user tokens| vault
    cca -->|messages + tool use| claude
    cca -->|read patient summary| ehrA
    cca -->|read patient summary| ehrB
    cca -->|search slots / book| s1
    cca -->|search slots / book| s2
    cca -->|search slots / book| s3
    cca -->|send referral| ref
    cca -->|match patient ids| empi
    cca -->|stream audit events| siem
```

---

## 4. Container / logical architecture

```mermaid
flowchart TB
    subgraph client[Coordinator workstation]
        ui[Coordinator Web UI<br/>SPA, WCAG 2.1 AA]
    end

    subgraph host[Coordinator App - MCP host]
        bff[API / BFF<br/>session, SSE streaming]
        orch[Agent Orchestrator<br/>Claude tool-use loop]
        skills[Skill Registry<br/>discharge-summary Skill]
        gw[Tool Gateway<br/>policy, limits, sanitize, audit]
        appr[Approval Service]
        mcpc[MCP Client Manager<br/>1 client per server]
        conv[(Conversation store<br/>encrypted)]
    end

    subgraph sec[Security services]
        broker[Token Broker]
        vault[(Secrets vault<br/>per-user OAuth tokens)]
        idp[Enterprise IdP]
    end

    subgraph mcp[MCP server tier - Streamable HTTP + OAuth 2.1]
        ehrsrv[EHR MCP server<br/>resources: patient summary]
        schsrv[Scheduling MCP server<br/>tool: find_slots]
        actsrv[Care-Actions MCP server<br/>tools: book_appointment, create_referral]
        idem[(Idempotency store)]
    end

    subgraph audit[Audit]
        alog[(Audit log<br/>append-only, hash-chained)]
        aidx[(Audit search index)]
        aapi[Audit query API]
    end

    claude[Claude API under BAA]
    ehrA[(EHR A)]
    ehrB[(EHR B)]
    sch[(Scheduling 1-3)]
    ref[Referral destination]

    ui -->|HTTPS + OIDC session| bff
    bff --> orch
    orch --> skills
    orch -->|Messages API| claude
    orch -->|every tool_use / resource read| gw
    gw --> appr
    appr -->|approval card| bff
    gw --> mcpc
    orch --> conv
    mcpc -->|user access token| ehrsrv
    mcpc -->|user access token| schsrv
    mcpc -->|user access token + approval token| actsrv
    ehrsrv --> broker
    schsrv --> broker
    actsrv --> broker
    broker --> vault
    broker --> idp
    bff --> idp
    ehrsrv --> ehrA
    ehrsrv --> ehrB
    schsrv --> sch
    actsrv --> sch
    actsrv --> ref
    actsrv --> idem
    gw --> alog
    ehrsrv --> alog
    schsrv --> alog
    actsrv --> alog
    alog --> aidx
    aapi --> aidx
```

### 4.1 Container responsibilities

| Container | Responsibility | Key PRD refs | Tech (proposed) |
|---|---|---|---|
| Coordinator Web UI | Chat, patient context panel, slot picker, approval cards, re-auth prompts | US-001–US-005, NFR-011 | React SPA |
| API / BFF | OIDC session, CSRF, streaming responses (SSE), approval endpoints | US-006 | Python (FastAPI) |
| Agent Orchestrator | Runs the Claude tool-use loop; builds system prompt; loads Skills on demand; enforces per-task call cap | FR-005, FR-018 | Python + Anthropic SDK |
| Skill Registry | Versioned Skills (discharge-summary: sections, checks, data sources); change control by the clinical owner | FR-005, FR-006, OQ-8 | Git-backed, signed releases |
| Tool Gateway | Single choke point: allowlist + scope check, approval interception for write tools, 10 s timeout, retry/backoff, `is_error` shaping, output trimming + untrusted envelope, audit | FR-012, FR-016–FR-019, FR-022, FR-023 | In-process library + sidecar policy (OPA) |
| Approval Service | Creates approval requests, renders the action summary, records the decision, issues signed approval tokens, enforces timeout | FR-012, US-004, US-005 | Python, Postgres |
| MCP Client Manager | One MCP client per server connection; passes the user's audience-scoped access token | FR-001, FR-021 | MCP Python SDK |
| EHR MCP server | Read-only patient-summary resources; adapters for EHR A/B (FHIR R4 assumed); field projection; patient-link lookup; dual-source diff | FR-002–FR-004, NFR-002 | MCP Python SDK, Streamable HTTP |
| Scheduling MCP server | `find_slots` with typed/enum params; parallel fan-out to 3 adapters; partial results | FR-007–FR-009, NFR-007 | MCP Python SDK |
| Care-Actions MCP server | `book_appointment`, `create_referral`; verifies approval token; idempotency; validation errors returned as actionable `is_error` | FR-010–FR-013, FR-015, FR-017 | MCP Python SDK, Postgres |
| Token Broker | Resolves user → downstream system token from the vault; refresh; never returns tokens upward to the host or model | FR-020, NFR-004 | Vault client service |
| Audit log + index + API | Append-only hash-chained records; search by user/patient/tool/date; export to SIEM | FR-023, FR-024, NFR-006 | WORM object storage + OpenSearch |

### 4.2 Tool and resource catalogue

| Name | Kind | Server | Read/Write | Approval | Key inputs | Key outputs |
|---|---|---|---|---|---|---|
| `patient://{patient_ref}/summary` | MCP resource | EHR | Read | No | patient_ref (+ optional source EHR) | demographics, problems, meds, recent encounters, `source_ehr`, `divergence_flags` |
| `find_slots` | MCP tool | Scheduling | Read | No | specialty (enum), visit_type (enum), location, date_from, date_to | slots[slot_id, system, provider, location, start], `unavailable_systems` |
| `book_appointment` | MCP tool | Care-Actions | Write | Yes | patient_ref, slot_id, system, idempotency_key | booking_id, status |
| `create_referral` | MCP tool | Care-Actions | Write | Yes | patient_ref, recipient, reason, clinical_summary, idempotency_key | referral_id, status |

Each tool description states what it does, when to use it, when not to, its parameters and what it returns (FR-014). No tool both reads and writes (FR-015).

---

## 5. Coordinator App components (agent orchestration view)

The orchestrator is a single agent with a Skill, not a multi-agent system. One agent with a well-defined tool set and Skill-based procedure meets every story. More agents would add hand-offs on the PHI path without adding value. **[Decision]**

```mermaid
flowchart LR
    subgraph orch[Agent Orchestrator]
        ctx[Context builder<br/>system prompt, user role,<br/>untrusted-data rules]
        loop[Tool-use loop<br/>stop_reason handling]
        cap[Call-cap counter<br/>per task]
        skl[Skill loader<br/>on-demand]
    end

    subgraph gw[Tool Gateway pipeline]
        p1[1 Validate schema]
        p2[2 Policy check<br/>allowlist + user scope]
        p3{3 Write tool?}
        p4[4 Approval hold]
        p5[5 Execute via MCP client<br/>10 s timeout, 3 attempts]
        p6[6 Shape result<br/>is_error + next step]
        p7[7 Sanitize output<br/>trim fields + untrusted envelope]
        p8[8 Audit record]
    end

    claude[Claude API]
    appr[Approval Service]
    mcpc[MCP Client Manager]

    ctx --> loop
    skl --> ctx
    loop <-->|messages| claude
    loop -->|tool_use| cap
    cap -->|under cap| p1
    p1 --> p2 --> p3
    p3 -->|yes| p4
    p4 <--> appr
    p4 -->|approved + token| p5
    p3 -->|no| p5
    p5 <--> mcpc
    p5 --> p6 --> p7 --> p8
    p8 -->|tool_result| loop
```

Rules implemented by the pipeline:

- **Policy denial** returns `is_error: true` with "not permitted for your role". It is audited, and the loop does not retry it.
- **Retry** covers only timeouts, 429 and 5xx, with exponential backoff and full jitter, up to 3 attempts (FR-016). 4xx validation errors return straight to the model with a corrective message (US-005).
- **Call cap**: when the cap is reached, the loop stops with a clear user message (FR-018). Proposed default: 25 tool calls per task. **[Assumption]**
- **Untrusted envelope**: results are wrapped as `<untrusted_data source="ehr_a">…</untrusted_data>`. The system prompt says such content is data only (BR-005). Even if injection succeeds, a write cannot run without the human approval step.

---

## 6. Key flows

### 6.1 Discharge summary and slot search (read path)

```mermaid
sequenceDiagram
    autonumber
    actor C as Coordinator
    participant UI as Web UI / BFF
    participant O as Agent Orchestrator
    participant CL as Claude API
    participant G as Tool Gateway
    participant E as EHR MCP server
    participant S as Scheduling MCP server
    participant TB as Token Broker / Vault
    participant A as Audit log

    C->>UI: "Prepare discharge for patient X, find cardiology follow-up next week"
    UI->>O: task (user session)
    O->>O: load discharge-summary Skill (FR-005)
    O->>G: read resource patient://X/summary
    G->>G: policy check (scope, allowlist)
    G->>E: resources/read + user access token
    E->>TB: downstream token for user, EHR A/B
    TB-->>E: token (stays server-side)
    E->>E: query EHR A + EHR B, project fields, diff
    E-->>G: summary (source_ehr, divergence_flags)
    G->>G: trim + untrusted envelope
    G->>A: audit read (user, patient, resource, status)
    O->>CL: messages + Skill + summary
    CL-->>O: tool_use find_slots(cardiology, follow_up, dates)
    O->>G: find_slots
    G->>S: tools/call + user access token
    S->>TB: downstream tokens (sched 1-3)
    par fan-out with 10 s timeout each
        S->>S: adapter 1
    and
        S->>S: adapter 2
    and
        S->>S: adapter 3 (times out)
    end
    S-->>G: slots + unavailable_systems=[sched_3]
    G->>A: audit read
    G-->>O: tool_result
    O->>CL: tool_result
    CL-->>O: discharge summary + slot options
    O-->>UI: stream answer
    UI-->>C: summary, slots, "Scheduling 3 unavailable"
```

### 6.2 Approved booking with idempotent retry (write path)

```mermaid
sequenceDiagram
    autonumber
    actor C as Coordinator / Approver
    participant UI as Web UI / BFF
    participant O as Agent Orchestrator
    participant CL as Claude API
    participant G as Tool Gateway
    participant AP as Approval Service
    participant W as Care-Actions MCP server
    participant ID as Idempotency store
    participant SCH as Scheduling system
    participant A as Audit log

    C->>UI: "Book slot S-123"
    O->>CL: messages
    CL-->>O: tool_use book_appointment(patient X, S-123)
    O->>G: book_appointment
    G->>G: policy check, write tool detected
    G->>AP: create approval request (action hash, idem key)
    AP->>A: audit approval_requested
    AP-->>UI: approval card (patient, DOB, provider, location, time, system)
    alt approved
        C->>UI: Approve
        UI->>AP: decision=approve (user session)
        AP->>A: audit approved (approver)
        AP-->>G: signed approval token (bound to action hash, 5 min TTL)
        G->>W: tools/call + user token + approval token + idem key
        W->>W: verify approval token, hash, approver
        W->>ID: reserve idem key
        W->>SCH: book slot as user
        SCH--xW: timeout
        G->>W: retry (same idem key)
        W->>ID: key exists, in progress
        W->>SCH: reconcile booking status
        SCH-->>W: booked (booking B-9)
        W->>ID: store result
        W-->>G: booking B-9 confirmed
        G->>A: audit write (user, approver, inputs, result)
        G-->>O: tool_result
        O-->>UI: confirmation
    else rejected or timed out
        AP->>A: audit rejected / expired
        AP-->>G: denied
        G-->>O: is_error - user declined booking, do not retry
        O-->>UI: no booking made
    end
```

### 6.3 Expired or revoked token (US-006)

If the Token Broker reports that the user's downstream token is expired and cannot be refreshed, or has been revoked, the MCP server returns an `auth_required` error. The Gateway turns it into a re-authentication prompt in the UI. The system never falls back to another credential, and the attempt is audited.

---

## 7. Write-action lifecycle (state)

```mermaid
stateDiagram-v2
    [*] --> Proposed: model emits write tool_use
    Proposed --> PolicyDenied: scope / allowlist fails
    Proposed --> AwaitingApproval: policy ok
    AwaitingApproval --> Rejected: approver rejects
    AwaitingApproval --> Expired: approval timeout
    AwaitingApproval --> Approved: approver approves
    Approved --> Executing: approval token verified
    Approved --> Expired: token TTL passes before execution
    Executing --> Succeeded: backend confirms
    Executing --> Retrying: timeout / 429 / 5xx
    Retrying --> Executing: same idempotency key
    Retrying --> Failed: 3 attempts exhausted
    Executing --> Failed: validation error (4xx)
    Succeeded --> [*]
    Failed --> [*]
    Rejected --> [*]
    Expired --> [*]
    PolicyDenied --> [*]
```

Every transition writes an audit record. `Failed` after exhausted retries is flagged for manual reconciliation because the backend outcome may be unknown.

---

## 8. Data model (system-owned data)

The assistant stores **no clinical system of record**. Patient data is fetched per request and kept only in the encrypted conversation store, which has a short retention period. **[Assumption: 30 days, pending OQ-5]**

```mermaid
erDiagram
    USER ||--o{ SESSION : opens
    SESSION ||--o{ TASK : contains
    TASK ||--o{ TOOL_CALL : issues
    TOOL_CALL ||--o| APPROVAL_REQUEST : "write calls require"
    APPROVAL_REQUEST ||--o| APPROVAL_DECISION : receives
    TOOL_CALL ||--o| IDEMPOTENCY_RECORD : "write calls reserve"
    TOOL_CALL ||--|{ AUDIT_RECORD : produces
    APPROVAL_DECISION ||--|| AUDIT_RECORD : produces
    PATIENT_LINK ||--o{ TOOL_CALL : "referenced by"

    USER {
        string user_id PK
        string idp_subject
        string role
    }
    SESSION {
        string session_id PK
        string user_id FK
        datetime started_at
    }
    TASK {
        string task_id PK
        string session_id FK
        string skill_version
        int tool_call_count
        string status
    }
    TOOL_CALL {
        string call_id PK
        string task_id FK
        string tool_name
        string server
        string patient_ref
        json inputs_redacted
        string status
        int attempts
        datetime started_at
    }
    APPROVAL_REQUEST {
        string approval_id PK
        string call_id FK
        string action_hash
        json display_summary
        datetime expires_at
    }
    APPROVAL_DECISION {
        string approval_id PK
        string approver_id
        string decision
        datetime decided_at
    }
    IDEMPOTENCY_RECORD {
        string idem_key PK
        string action_hash
        string status
        string backend_ref
        datetime created_at
    }
    AUDIT_RECORD {
        string audit_id PK
        string prev_hash
        string record_hash
        string user_id
        string approver_id
        string tool_name
        string patient_ref
        json inputs_redacted
        string result_status
        datetime ts
    }
    PATIENT_LINK {
        string patient_ref PK
        string ehr_a_mrn
        string ehr_b_mrn
        string match_source
    }
```

Notes:
- `inputs_redacted`: tool inputs with any secret-like values removed. PHI identifiers stay so audit queries by patient work (FR-024). Access to audit data is itself controlled and audited.
- `PATIENT_LINK` is a cache of EMPI results, or the EMPI is called directly (OQ-6).

---

## 9. Integration view

| Interface | Protocol | Auth | Direction | Notes |
|---|---|---|---|---|
| UI ↔ BFF | HTTPS, SSE | OIDC session cookie (httpOnly, SameSite) | Bi | Streaming answers, approval cards |
| Orchestrator → Claude | HTTPS Messages API | Org API key in vault (service credential; carries no PHI permissions) | Out | Zero-data-retention/BAA route: Anthropic API with BAA, or AWS Bedrock / Google Vertex under the cloud BAA **[Decision pending]** |
| Host → MCP servers | MCP over Streamable HTTP | OAuth 2.1 bearer, audience = each server, user `sub` | Out | FR-021 |
| MCP servers → Token Broker | mTLS gRPC/HTTPS | Workload identity | Internal | Returns downstream token to the server only |
| EHR server → EHR A/B | FHIR R4 REST **[Assumption]** | User-delegated OAuth (SMART on FHIR) | Read | Field projection per NFR-002 |
| Scheduling server → Sched 1–3 | Vendor REST / FHIR Slot **[Assumption]** | User-delegated OAuth | Read | Per-adapter 10 s timeout |
| Care-Actions → Sched 1–3 | Vendor REST / FHIR Appointment | User-delegated OAuth | Write | Idempotency key forwarded where supported |
| Care-Actions → Referral dest. | TBD: FHIR ServiceRequest / HL7v2 / Direct (OQ-3) | User-delegated | Write | Adapter added once OQ-3 resolved |
| Audit → SIEM | Syslog/HTTPS stream | Workload identity | Out | Security monitoring |

**Adapter contract (US-008, NFR-010):** each backend system is a plug-in adapter implementing `search()`, `get()` or `execute()` against a normalized model, with its own config, timeouts and field projections. A new scheduling system means one new adapter and its config in the Scheduling MCP server. The host, the Skill and the tool schema stay unchanged.

---

## 10. Deployment view

```mermaid
flowchart TB
    subgraph cloud[HIPAA-eligible cloud account - BAA]
        subgraph edge[Edge]
            waf[WAF + load balancer<br/>TLS 1.2+]
        end
        subgraph k8s[Kubernetes cluster - private subnets, 2+ AZs]
            subgraph nsapp[namespace: host]
                bff[BFF pods]
                orch[Orchestrator pods]
                appr[Approval Service pods]
            end
            subgraph nsmcp[namespace: mcp]
                ehrsrv[EHR MCP server pods]
                schsrv[Scheduling MCP server pods]
                actsrv[Care-Actions MCP server pods]
            end
            subgraph nssec[namespace: security]
                broker[Token Broker pods]
                opa[Policy engine OPA]
            end
        end
        subgraph data[Managed data - encrypted AES-256, KMS]
            pg[(Postgres: approvals,<br/>idempotency, conversations)]
            worm[(WORM object store:<br/>audit log)]
            os[(Search index: audit)]
        end
        vault[(Secrets vault HA)]
        obs[Observability: metrics, traces<br/>PHI-scrubbed logs]
    end

    onprem[Client data centre / vendor clouds<br/>EHR A, EHR B, Sched 1-3]
    claude[Claude endpoint under BAA]
    idp[Enterprise IdP]
    users([Coordinators])

    users --> waf --> bff
    bff --> orch --> appr
    orch --> claude
    orch --> ehrsrv
    orch --> schsrv
    orch --> actsrv
    ehrsrv --> broker
    schsrv --> broker
    actsrv --> broker
    broker --> vault
    ehrsrv -->|private link / VPN| onprem
    schsrv -->|private link / VPN| onprem
    actsrv -->|private link / VPN| onprem
    appr --> pg
    actsrv --> pg
    orch --> worm
    worm --> os
    bff --> idp
```

- **Availability (NFR-009, 99.5% in working hours):** at least 2 replicas per service across 2 AZs, multi-AZ managed Postgres, HA vault. Each MCP server scales on its own.
- **Performance (NFR-007):** the Scheduling server fans out in parallel, so p95 is roughly the slowest adapter capped at 10 s. Short-TTL slot caching (≤ 60 s, keyed per user) is an option if p95 > 5 s. **[Decision: off by default]**
- **Environments:** dev / test (synthetic data only) / prod. PHI exists only in prod.

---

## 11. Security and trust boundaries

```mermaid
flowchart LR
    subgraph tb0[Untrusted: user device]
        ui[Browser UI]
    end
    subgraph tb1[Trust boundary 1: Host - model sees no secrets]
        orch[Orchestrator]
        gw[Tool Gateway]
        appr[Approval Service]
    end
    subgraph tb2[Trust boundary 2: Model provider - BAA]
        claude[Claude API]
    end
    subgraph tb3[Trust boundary 3: MCP servers - OAuth 2.1 resource servers]
        ehr[EHR MCP]
        sch[Scheduling MCP]
        act[Care-Actions MCP]
    end
    subgraph tb4[Trust boundary 4: Secrets - only broker reads]
        broker[Token Broker]
        vault[(Vault)]
    end
    subgraph tb5[Trust boundary 5: Systems of record]
        sor[(EHR A/B, Sched 1-3,<br/>Referral dest.)]
    end
    alog[(Audit log WORM)]

    ui -->|OIDC session, CSRF| orch
    orch -->|prompts + sanitized data, no tokens| claude
    claude -->|tool_use proposals = untrusted| orch
    orch --> gw
    gw -->|write| appr
    appr -->|human approval| ui
    gw -->|user access token, audience-bound| ehr
    gw -->|user access token| sch
    gw -->|user token + signed approval token| act
    ehr --> broker
    sch --> broker
    act --> broker
    broker --> vault
    ehr -->|delegated user token| sor
    sch -->|delegated user token| sor
    act -->|delegated user token| sor
    gw --> alog
    act --> alog
```

| Threat (STRIDE-style) | Control | PRD ref |
|---|---|---|
| Model or injected text triggers an unintended write | Approval gate in Gateway, plus approval token verified by Care-Actions server and bound to the action hash | FR-012, US-009 |
| Privilege escalation via shared credentials | No service/admin tokens to systems of record; downstream calls use user-delegated tokens; target systems enforce their own ACLs | FR-020, BR-002 |
| Credential leakage into model or logs | Tokens resolved below the MCP server and never returned; log scrubber + secret scanner on transcripts; vault access is limited to the broker's workload identity | NFR-003, BR-004 |
| Prompt injection from record text | Field projection, untrusted envelope, system-prompt rule, tool allowlist per task, writes approval-gated | FR-022, BR-005 |
| Replay / duplicate writes | Idempotency key + single-use approval token (jti), 5 min TTL | FR-013, BR-006 |
| Repudiation | Hash-chained, WORM audit with user and approver identity; daily chain verification job | FR-023, NFR-006 |
| Error loops overloading backends | Per-call timeout, bounded retries, per-task cap, per-user rate limit at Gateway | FR-016–FR-018 |
| PHI over-exposure | Minimum-necessary projections, short conversation retention, encryption in transit/at rest | NFR-002, NFR-005 |
| Token theft/compromise | Short-lived access tokens, refresh rotation, immediate revoke-and-rotate runbook | NFR-004 |

---

## 12. Key design decisions

| # | Decision | Alternatives considered | Rationale |
|---|---|---|---|
| D1 | Write tools run in a separate **Care-Actions MCP server**, not in the Scheduling server or inside the host | Inline host functions; add writes to Scheduling server | Keeps read/write separation (FR-015). A separate deployable can be audited and scaled on its own. Server-side approval-token checks give defense in depth. Other hosts can reuse it under the same rules (US-008). |
| D2 | **Double enforcement of approval** (Gateway hold + server-side token verification) | Host-only approval | A bug or a new host can't bypass approval (BR-001) |
| D3 | **Token Broker below the MCP servers**; host passes only an audience-bound MCP access token | Host fetches downstream tokens and forwards them | Downstream tokens never transit the host or the model context (NFR-003) |
| D4 | **Single agent + Skill**, no sub-agents | Planner/worker multi-agent | Simpler PHI path, fewer hand-offs, easier audit |
| D5 | **No PHI persistence beyond conversation retention**; fetch from systems of record per request | Local patient cache | Minimum necessary; avoids becoming a shadow record |
| D6 | **Show both EHR sources and flag differences**; patient matching via EMPI | Merge into a golden record | FR-004; wrong-patient risk |
| D7 | **Hash-chained audit on WORM storage** + searchable index | Plain DB table | Tamper evidence (NFR-006) with query support (FR-024) |
| D8 | Claude reached via a **BAA-covered endpoint** (Anthropic API with BAA, or Bedrock/Vertex) | Unspecified | NFR-001. To be chosen with the client's cloud and BAA position. |

---

## 13. Requirements traceability

| Requirement | Realised by |
|---|---|
| FR-001, FR-021 | MCP Client Manager; Streamable HTTP MCP servers with OAuth 2.1 |
| FR-002, FR-003, FR-004 | EHR MCP server (resources, `source_ehr`, `divergence_flags`), patient link |
| FR-005, FR-006 | Skill Registry + Skill loader; Skill rule "not available in EHR" |
| FR-007, FR-008, FR-009 | Scheduling MCP server `find_slots`, enum schema, parallel fan-out, `unavailable_systems` |
| FR-010, FR-011, FR-013, FR-015 | Care-Actions MCP server, idempotency store |
| FR-012 | Tool Gateway approval hold + Approval Service + approval token |
| FR-014 | Tool catalogue descriptions (section 4.2) |
| FR-016, FR-017, FR-018 | Gateway execution stage + result shaping; orchestrator call cap |
| FR-019 | Gateway policy check (OPA allowlist + scope) |
| FR-020 | Token Broker + vault |
| FR-022 | Gateway sanitizer + adapter field projection |
| FR-023, FR-024 | Gateway + server audit, WORM log, search index, Audit query API |
| FR-025 | Adapter contract (section 9) |
| NFR-001 | BAA boundary (sections 10, 11, D8) |
| NFR-002, NFR-005 | Field projection, encryption, retention |
| NFR-003, NFR-004 | Token Broker, scrubbing, rotation runbook |
| NFR-006 | Hash-chained WORM audit |
| NFR-007, NFR-009 | Parallel fan-out, HA deployment |
| NFR-008 | Retry policy + call cap |
| NFR-010 | Adapter plug-in model |
| NFR-011 | Web UI built to WCAG 2.1 AA |

---

## 14. Risks, open questions and their architectural impact

| PRD open question | Architectural impact | Default until answered |
|---|---|---|
| OQ-2 Who approves? | Approval Service routing rules (self vs supervisor vs clinician queue) | Self-approval by the drafting coordinator. Routing is configurable per action type. |
| OQ-3 Referral destination/format | Care-Actions referral adapter | Adapter interface defined; implementation blocked |
| OQ-4 Per-user OAuth support in all 5 systems | Token Broker strategy; a system without delegated auth **cannot** be integrated without a new security decision | Treat as a go/no-go gate per system; no admin-key fallback |
| OQ-5 Audit retention and access | WORM retention policy, index sizing, conversation retention | 6 years (common HIPAA documentation baseline) **[Assumption]** |
| OQ-6 Cross-EHR patient matching | PATIENT_LINK source; EMPI integration | EMPI lookup required; without a match, show the patient as two separate records |
| OQ-8 Skill content and owner | Skill Registry change control | Clinical lead approves Skill releases |

Additional technical risks:
- **Unknown write outcome after timeout.** Mitigation: idempotency plus a backend status reconciliation step; `Failed` states go to a manual queue.
- **Approval fatigue.** Mitigation: concise, diff-style approval cards with patient identifiers; periodic audit sampling.
- **Model latency on long Skill outputs.** Mitigation: streaming to the UI; prompt caching for the system prompt and Skill.

---

## 15. Diagram index

| # | Diagram | draw.io page | Mermaid file |
|---|---|---|---|
| 1 | System context | `1 System Context` | `mermaid/01-system-context.mmd` |
| 2 | Container architecture | `2 Containers` | `mermaid/02-containers.mmd` |
| 3 | Agent orchestration and Tool Gateway | `3 Agent Orchestration` | `mermaid/03-agent-orchestration.mmd` |
| 4 | Read path sequence | `4 Seq - Discharge and Slots` | `mermaid/04-seq-read-path.mmd` |
| 5 | Write path sequence | `5 Seq - Approved Booking` | `mermaid/05-seq-write-path.mmd` |
| 6 | Write-action lifecycle | `6 Write Action States` | `mermaid/06-write-action-states.mmd` |
| 7 | Data model | `7 Data Model` | `mermaid/07-data-model.mmd` |
| 8 | Deployment | `8 Deployment` | `mermaid/08-deployment.mmd` |
| 9 | Security and trust boundaries | `9 Security Boundaries` | `mermaid/09-security-boundaries.mmd` |
