# HLSA: Care-Coordination Assistant

| Field | Value |
|---|---|
| Document type | High-Level Solution Architecture |
| Status | Draft (for design review) |
| Version | 0.1 |
| Date | 2026-12-18 |
| Author | Prepared by Claude for the requester |
| Source requirements | `docs/usecase/PRD-care-coordination-assistant.md` v0.1 (Draft, 2026-12-18) |
| Diagram pack | `HLSA-care-coordination-assistant.drawio` (12 pages) · Mermaid sources in `diagrams/` |

## 1. Executive Summary
The Care-Coordination Assistant lets care coordinators assemble patient context from two EHRs, find slots across three scheduling systems, and book follow-ups and send referrals from one Claude-powered app. The architecture is the one the PRD prescribes (MCP host + Skill + per-system MCP servers + approval-gated write tools, S4 p.16), refined into a **single-agent tool-use loop with a separate, credential-holding Tool executor** that enforces call caps, policy, human approval, idempotency, per-user OAuth, output sanitising and audit on every call. Read and write paths are split into three MCP servers (EHR read, scheduling read, write tools) so each can be scoped, scaled and reviewed separately. Proposed technology is Python with the Anthropic SDK and MCP Python SDK, MCP over Streamable HTTP with OAuth 2.1, a relational store for tasks and approvals, and an append-only audit store. The top risk is that one or more of the five source systems cannot accept per-user OAuth (PRD OQ 4), which would undermine the core security model.

## 2. Architectural Drivers
### 2.1 Key functional drivers
| Req ID | Requirement (short) | Architectural impact |
|---|---|---|
| FR-001, FR-025, BR-007 | App is an MCP host; new systems change only the MCP server | Systems integrated once as shared remote MCP servers; host never calls source systems directly |
| FR-002, BR-003 | EHR exposed read-only as MCP resources | Dedicated EHR MCP server with no write operations at all |
| FR-005, FR-006 | Discharge-summary Skill loaded on demand; no guessed content | Versioned Skill repository; host loads Skill only for discharge intents |
| FR-007, FR-009 | `find_slots` across three systems with partial results | Fan-out inside the Scheduling MCP server with per-system timeout and "unavailable" reporting |
| FR-010 to FR-013, BR-001, BR-006 | Write tools gated by human approval, with idempotency keys | Checkpoint + pause + resume approval in the Tool executor; persisted approvals and keys |
| FR-015 | Read and write tools separate | Separate Write-tools MCP server; separate OAuth scopes |
| FR-016 to FR-018 | Timeouts, bounded retries, per-task call cap, `is_error` results | Centralised in one MCP client caller in the Tool executor |
| FR-019, FR-020, BR-002 | Policy check; per-user token from vault; no shared credentials | Token broker in the executor; model loop never sees tokens |
| FR-022, US-009, BR-005 | Tool output trimmed and marked untrusted | Output trimmer before any result reaches the model |
| FR-023, FR-024 | Audit every call; searchable | Audit writer + append-only, indexed audit store |

### 2.2 Quality attributes (from NFRs)
| NFR ID | Attribute | Target | Architectural response (see §12) |
|---|---|---|---|
| NFR-001 | Compliance | BAA with every PHI vendor before go-live | Claude reached only via a BAA-covered route; BAA is a go-live gate |
| NFR-002 | Compliance | Minimum-necessary fields | Field allowlists in MCP servers + output trimmer; summaries not persisted |
| NFR-003 | Security | 0 credentials in prompts, tools, results, logs | Tokens live only in vault and executor memory; secret scrubbing in trimmer and audit writer |
| NFR-004 | Security | Token rotation on schedule and on exposure | IdP-issued short-lived tokens with refresh; vault revocation hook |
| NFR-005 | Security | TLS 1.2+, AES-256 at rest | mTLS inside, TLS out; encrypted DB, audit and vault storage |
| NFR-006 | Auditability | 100% calls logged, tamper-evident | Audit written by executor for every outcome, hash-chained, WORM storage |
| NFR-007 | Performance | p95 `find_slots` ≤ 5 s; summary ≤ 3 s | Parallel fan-out; 10 s cap per call; partial results |
| NFR-008 | Reliability | Call cap respected; ≤ 3 retries | Cap gate + single retry policy in the executor |
| NFR-009 | Availability | 99.5% in working hours | 2+ replicas per service, managed HA database |
| NFR-010 | Maintainability | New system in 2 weeks | Adapter per source system inside MCP servers; contract tests |
| NFR-011 | Accessibility | WCAG 2.1 AA | Coordinator web app built and tested to WCAG 2.1 AA |

### 2.3 Constraints
- MCP architecture, Skill, read-only EHR resources, `find_slots`, approval-gated write tools, per-user OAuth from a vault, audit log and BAA are prescribed (PRD §1, §5, S4 p.16).
- Remote MCP servers must use Streamable HTTP and OAuth 2.1 (FR-021).
- No shared, service-admin or super-user credentials, ever (BR-002), and no fallback to them on token failure (US-006).
- Built-in server-side tools such as web search are out of scope for PHI workflows (PRD §5 Out of Scope).
- HIPAA applies; every vendor in the PHI path needs a BAA (NFR-001, PRD §13).

## 3. Architecture Principles and Key Decisions
### 3.1 Principles
- **The model proposes; the executor disposes.** Claude only emits `tool_use`. Every side effect passes the executor's cap, policy, approval and token steps, so a prompt injection cannot reach a write without a human (US-009).
- **Act as the user, always.** Every downstream call carries the signed-in coordinator's own token; source systems remain the authority on what the user may see or do (BR-002).
- **Integrate each system once.** Source-system knowledge lives only in MCP servers; hosts and the Skill are system-agnostic (BR-007, FR-025).
- **Tool output is data, not instructions.** Results are trimmed to needed fields and wrapped as untrusted before they reach the model (BR-005, FR-022).
- **Minimum necessary PHI.** PHI is fetched per request, not cached or persisted, except identifiers and action details needed for approvals and audit (NFR-002).
- **Fail loud, not empty.** Every failure returns `is_error: true` with a next step (FR-017).

### 3.2 Decisions
| ID | Decision | Options considered | Rationale | Trade-off accepted | Drives |
|---|---|---|---|---|---|
| AD-001 | Adopt the PRD's MCP host + Skill + MCP servers architecture as the baseline, with a single Claude agent loop | Orchestrator-workers multi-agent; single agent with tools; fixed workflows per task | PRD prescribes it (S4 p.16); tasks are short, interactive and coordinator-driven, so one agent with good tools is the simplest fit | Less parallelism than multi-agent on long tasks; acceptable at this scale | FR-001, FR-005, BR-007 |
| AD-002 | Separate **Tool executor** service holds tokens and enforces cap, policy, approval, idempotency, retries, trimming and audit | Logic inside the host process; logic inside each MCP server; separate executor | Keeps credentials out of the process that holds the model conversation; one place to enforce and test every guard rail | One extra network hop (≈ few ms) and one more service to run | FR-012, FR-016 to FR-020, FR-022, FR-023, NFR-003 |
| AD-003 | Three MCP servers: EHR (read), Scheduling (read), Write tools | One server per source system (5); two servers (EHR, scheduling) with writes mixed in; three servers split by read/write | Read/write separation is a Must (FR-015) and lets write scopes be granted, deployed and reviewed separately; one server per domain keeps "integrate once" | Write-tools server depends on the same scheduling adapters as the read server (shared library) | FR-002, FR-007, FR-010, FR-011, FR-015 |
| AD-004 | Human approval as a persisted checkpoint (pause + resume), with timeout = reject | Chat-text confirmation; UI-only modal; persisted approval record | Survives restarts, gives the auditor an approver id, and blocks writes even if the model claims approval | Coordinator must answer a prompt for every write (approval fatigue risk AR-004) | FR-012, US-004, US-005, BR-001 |
| AD-005 | Idempotency key issued by the executor when the write is proposed and passed to the downstream system | Key generated by the model; dedupe in our store only; key passed through | Key exists before approval, so every retry carries it; downstream dedupe protects against timeouts after the system committed | Requires each scheduling/referral system to honour a key, or the write server to emulate it with a lookup before retry (OQ-10) | FR-013, BR-006 |
| AD-006 | Scheduling MCP server fans out to the three systems in parallel and returns partial results | Sequential calls; parallel with all-or-nothing; parallel with partial | Meets p95 ≤ 5 s and FR-009 | Result ordering differs between calls; UI sorts by time | FR-007, FR-009, NFR-007 |
| AD-007 | Per-user OAuth 2.1 tokens issued by the enterprise IdP, stored in the vault, fetched by the executor per call, passed as bearer to MCP servers which use them (or exchange them) downstream | Service account + user header; token passed from browser; vault-held user tokens | Only option satisfying BR-002 and NFR-003; MCP servers validate tokens per FR-021 | Depends on every source system supporting delegated identity (OQ-4) | FR-020, FR-021, US-006 |
| AD-008 | Append-only, hash-chained audit store separate from the task database | Same DB table; SIEM only; dedicated WORM store | Tamper evidence (NFR-006), independent retention and access control for compliance | Two stores to operate; audit search needs its own index | FR-023, FR-024, NFR-006 |
| AD-009 | Patient summaries are not persisted; only `patient_ref`, action details and audit records are | Cache summaries; persist summaries | Minimum-necessary (NFR-002) and simpler breach surface | Re-fetch per task; small latency cost | NFR-002, NFR-005 |

## 4. System Context
<!-- diagram:context -->
```mermaid
%% System Context: Users and external systems of the Care-Coordination Assistant (PRD sections 4, 10)
flowchart LR
    coordinator(["Care coordinator"]):::person
    compliance(["Compliance officer"]):::person
    int_eng(["Integration engineer"]):::person
    cca["Care-Coordination Assistant"]:::system
    subgraph ctx_ext["Provider-network systems and vendors"]
        idp[["Enterprise IdP<br/><i>[OIDC / OAuth 2.1]</i>"]]:::external
        claude["Claude API<br/><i>[Messages API, under BAA]</i>"]:::ai
        ehrs[["EHR A + EHR B"]]:::external
        scheds[["Scheduling systems 1-3"]]:::external
        ref_dest[["Referral destination"]]:::external
    end
    coordinator -->|"asks, reviews, approves [HTTPS]"| cca
    compliance -->|"audit queries [HTTPS]"| cca
    int_eng -->|"adds systems behind MCP servers"| cca
    cca -->|"sign-in, per-user tokens"| idp
    cca -->|"reasoning + tool-use loop [HTTPS]"| claude
    cca -->|"read patient summaries [as user]"| ehrs
    cca -->|"find slots, book [as user]"| scheds
    cca -->|"send referrals [as user]"| ref_dest
    classDef ai fill:#6B4FBB,stroke:#4E3A8A,color:#fff
    classDef external fill:#999999,stroke:#6B6B6B,color:#fff
    classDef person fill:#08427B,stroke:#073B6F,color:#fff
    classDef system fill:#1168BD,stroke:#0B4884,color:#fff
```
<!-- /diagram:context -->

Coordinators use the assistant for discharge prep, slot search, bookings and referrals, and they approve every write. Compliance officers query the audit trail, and integration engineers add systems behind the MCP servers. The assistant depends on the enterprise IdP for identity, the Claude API (BAA-covered) for reasoning, and five source systems plus a referral destination still to be decided (PRD OQ 3). Patient-facing messaging, EHR writes and billing are out of scope.

## 5. Logical Architecture
<!-- diagram:containers -->
```mermaid
%% Container Architecture: Deployable building blocks; read and write paths are separate MCP servers (FR-001, FR-015, BR-007)
flowchart LR
    subgraph app["Coordinator application"]
        coord_ui["Coordinator web app<br/><i>[proposed: SPA]</i>"]:::ui
        host["MCP host service<br/><i>[proposed: Python + Anthropic SDK]</i>"]:::container
        executor["Tool executor<br/><i>[proposed: Python service]</i>"]:::container
        skill_repo[/"Skill repository"\]:::storage
        app_db[("Task and approval store<br/><i>[proposed: PostgreSQL]</i>")]:::database
    end
    subgraph mcp["Shared MCP server tier"]
        ehr_mcp["EHR MCP server<br/><i>[MCP Python SDK]</i>"]:::container
        sched_mcp["Scheduling MCP server<br/><i>[MCP Python SDK]</i>"]:::container
        write_mcp["Write-tools MCP server<br/><i>[MCP Python SDK]</i>"]:::container
    end
    subgraph plat["Platform services"]
        vault["Secrets vault"]:::infra
        audit[("Audit log store<br/><i>[proposed: append-only, WORM]</i>")]:::database
    end
    subgraph ext["External systems"]
        idp[["Enterprise IdP<br/><i>[OIDC / OAuth 2.1]</i>"]]:::external
        claude["Claude API<br/><i>[Messages API, under BAA]</i>"]:::ai
        ehrs[["EHR A + EHR B"]]:::external
        scheds[["Scheduling systems 1-3"]]:::external
        ref_dest[["Referral destination"]]:::external
    end
    coord_ui -->|"chat, approvals [HTTPS / OIDC session]"| host
    coord_ui -->|"sign-in [OIDC]"| idp
    host -->|"messages + tools [HTTPS]"| claude
    host -->|"load Skill on demand"| skill_repo
    host -->|"tool_use / resource read [internal HTTPS]"| executor
    executor -->|"tasks, approvals, idempotency keys"| app_db
    executor -->|"user token at call time"| vault
    executor -.->|"audit record per call"| audit
    executor -->|"resources [MCP Streamable HTTP]"| ehr_mcp
    executor -->|"find_slots [MCP Streamable HTTP]"| sched_mcp
    executor -->|"approved writes [MCP Streamable HTTP]"| write_mcp
    ehr_mcp -->|"read as user"| ehrs
    sched_mcp -->|"search as user"| scheds
    write_mcp -->|"book as user"| scheds
    write_mcp -->|"refer as user"| ref_dest
    classDef ai fill:#6B4FBB,stroke:#4E3A8A,color:#fff
    classDef container fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef database fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef external fill:#999999,stroke:#6B6B6B,color:#fff
    classDef infra fill:#F5F5F5,stroke:#666666,color:#333
    classDef storage fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef ui fill:#438DD5,stroke:#3C7FC0,color:#fff
```
<!-- /diagram:containers -->

Two tiers matter. The coordinator application (web app, MCP host, Tool executor) owns the conversation and the guard rails. The shared MCP server tier owns all knowledge of the source systems and can be reused by a second host app (US-008). The host talks to the MCP servers only through the executor, so every call passes the same checks, and credentials stay in the executor.

### 5.1 Building blocks
| ID (diagram) | Name | Type | Responsibility | Technology | Owns data | Satisfies |
|---|---|---|---|---|---|---|
| `coord_ui` | Coordinator web app | ui | Chat, results, approval prompts, audit search for compliance role | proposed: SPA (React or similar), WCAG 2.1 AA | none | US-001 to US-005, FR-024, NFR-011 |
| `host` | MCP host service | container | Claude tool-use loop, Skill loading, MCP client per server, conversation state | proposed: Python + Anthropic SDK + MCP Python SDK | conversation (ephemeral) | FR-001, FR-005, FR-006, FR-014 |
| `executor` | Tool executor | container | Cap, policy, approval, idempotency, token, retry, trimming, audit for every call | proposed: Python service | TASK, TOOL_CALL, WRITE_ACTION, APPROVAL (via `app_db`) | FR-012, FR-013, FR-016 to FR-020, FR-022, FR-023 |
| `skill_repo` | Skill repository | storage | Versioned discharge-summary Skill | proposed: Git-backed, deployed with host | SKILL_VERSION | FR-005 |
| `app_db` | Task and approval store | database | Tasks, call counts, pending approvals, idempotency keys | proposed: managed PostgreSQL | TASK, TOOL_CALL, WRITE_ACTION, APPROVAL, APP_USER | FR-012, FR-013, FR-018 |
| `ehr_mcp` | EHR MCP server | container | Read-only patient-summary resources from EHR A and B, source-tagged, minimum fields | MCP Python SDK, Streamable HTTP (FR-021) | none | FR-002 to FR-004, FR-021, FR-025 |
| `sched_mcp` | Scheduling MCP server | container | `find_slots` with typed params, parallel fan-out, partial results | MCP Python SDK, Streamable HTTP | none | FR-007 to FR-009, FR-021, FR-025 |
| `write_mcp` | Write-tools MCP server | container | `book_appointment`, `create_referral`; honours idempotency keys | MCP Python SDK, Streamable HTTP | none (system of record is downstream) | FR-010, FR-011, FR-013, FR-015 |
| `vault` | Secrets vault | infra | Per-user OAuth tokens; Claude API key | enterprise vault (PRD §13) | tokens | FR-020, NFR-003, NFR-004 |
| `audit` | Audit log store | database | Append-only, hash-chained audit events; indexed search | proposed: WORM object store + search index | AUDIT_EVENT | FR-023, FR-024, NFR-006 |
| `idp` | Enterprise IdP | external | Sign-in, per-user OAuth 2.1 tokens | OIDC / OAuth 2.1 | identities | US-006, FR-021 |
| `claude` | Claude API | external (ai) | Reasoning and tool-use | Messages API via BAA-covered route | none retained (per BAA terms) | NFR-001 |
| `ehrs`, `scheds`, `ref_dest` | Source systems | external | Systems of record | per OQ-3, OQ-4 | patient, appointment, referral data | — |

<!-- diagram:tool_executor -->
```mermaid
%% Tool Executor Components and Control Flow: Every tool call and resource read passes these gates in order (FR-012, FR-013, FR-016 to FR-023)
flowchart LR
    host["MCP host service"]:::container
    vault["Secrets vault"]:::infra
    app_db[("Task and approval store")]:::database
    audit[("Audit log store")]:::database
    mcp_servers["EHR / Scheduling / Write-tools MCP servers"]:::container
    subgraph exec_box["Tool executor"]
        cap_gate{"Under task call cap?"}:::gate
        policy_gate{"Allowlisted + in user scope?"}:::gate
        write_gate{"Write tool?"}:::gate
        approval_q(["Coordinator approval"]):::human
        idem["Idempotency keyer"]:::component
        token_broker["Token broker"]:::component
        mcp_caller["MCP client caller"]:::component
        sanitizer["Output trimmer"]:::component
        audit_writer["Audit writer"]:::component
    end
    host -->|"tool_use"| cap_gate
    cap_gate -->|"yes"| policy_gate
    cap_gate -->|"no: stop task"| audit_writer
    policy_gate -->|"allowed"| write_gate
    policy_gate -->|"denied"| audit_writer
    write_gate -->|"read"| token_broker
    write_gate -->|"write"| approval_q
    approval_q -->|"approved"| idem
    approval_q -->|"rejected / expired"| audit_writer
    idem --> token_broker
    token_broker -->|"get token"| vault
    token_broker -->|"bearer token"| mcp_caller
    mcp_caller -->|"MCP call"| mcp_servers
    mcp_caller -->|"result or is_error"| sanitizer
    sanitizer -.->|"tool_result (untrusted)"| host
    sanitizer --> audit_writer
    idem -->|"key + status"| app_db
    approval_q -->|"decision"| app_db
    audit_writer ==>|"append"| audit
    classDef component fill:#85BBF0,stroke:#5D82A8,color:#000
    classDef container fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef database fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef gate fill:#F5A623,stroke:#B57A14,color:#000
    classDef human fill:#FFE6CC,stroke:#D79B00,color:#000
    classDef infra fill:#F5F5F5,stroke:#666666,color:#333
```
<!-- /diagram:tool_executor -->

Every `tool_use` and resource read takes the same path: cap check, allowlist and scope check, then (for writes only) a persisted approval and idempotency key, then a token fetch, a bounded-retry MCP call, and trimming before the result returns to the model. Every exit, including denials, rejections and cap stops, goes through the audit writer, which is what makes "100% of tool calls audited" true by construction.

## 6. Key Flows
### 6.1 Discharge summary from EHR (US-001, US-002)
<!-- diagram:seq_discharge -->
```mermaid
%% Sequence: discharge summary from EHR
sequenceDiagram
    autonumber
    actor C as Care coordinator
    participant H as MCP host service
    participant S as Skill repository
    participant L as Claude API
    participant X as Tool executor
    participant V as Secrets vault
    participant E as EHR MCP server
    participant R as EHR A + EHR B
    participant A as Audit log store
    C->>H: Prepare discharge summary for patient
    H->>S: load discharge-summary Skill
    H->>X: read patient-summary resource
    X->>V: get user's OAuth token
    X->>E: resources/read (bearer = user token)
    E->>R: query EHR A and EHR B as user
    alt user authorised
        R-->>E: summaries (one or both EHRs)
        E-->>X: summaries tagged with source EHR
        X-)A: audit: read, allowed
        X-->>H: trimmed summaries marked untrusted
    else access denied
        R-->>E: 403
        X-)A: audit: read, denied
        X-->>H: is_error: access denied, no PHI
    end
    H->>L: Skill + summaries + request
    L-->>H: draft with gaps marked not available
    Note over H: Differences between EHRs flagged, never merged (FR-004)
    H-->>C: discharge summary with sources
```
<!-- /diagram:seq_discharge -->

- **Trigger:** coordinator asks for a discharge summary for a patient.
- **Happy path:** host loads the Skill, executor reads the patient-summary resource as the user from both EHRs, results are tagged with source and trimmed, and Claude drafts the summary following the Skill, marking sections without data "not available in EHR".
- **Failure handling:** EHR denial returns `is_error` with no PHI and is audited; a timeout on one EHR returns the other with a notice; differing summaries are both shown and flagged (FR-004).

### 6.2 Find slots across three systems (US-003)
<!-- diagram:seq_find_slots -->
```mermaid
%% Sequence: find slots across 3 systems
sequenceDiagram
    autonumber
    actor C as Care coordinator
    participant H as MCP host service
    participant L as Claude API
    participant X as Tool executor
    participant M as Scheduling MCP server
    participant S1 as Scheduling 1
    participant S2 as Scheduling 2
    participant S3 as Scheduling 3
    participant A as Audit log store
    C->>H: Find cardiology follow-up slots next week
    H->>L: messages + tool definitions
    L-->>H: tool_use find_slots(specialty, dates)
    H->>X: execute find_slots
    Note over X: Cap check, policy check, user token (see Tool Executor page)
    X->>M: tools/call find_slots (user token)
    par system 1
        M->>S1: search as user (10 s timeout)
    and system 2
        M->>S2: search as user (10 s timeout)
    and system 3
        M->>S3: search as user (10 s timeout)
    end
    alt all respond
        M-->>X: slots from 3 systems
    else system 3 times out after 3 attempts
        M-->>X: partial slots + unavailable: system 3
    end
    X-)A: audit: find_slots result
    X-->>H: trimmed tool_result (untrusted)
    H->>L: tool_result
    L-->>H: slot options + unavailable systems
    H-->>C: slot list
```
<!-- /diagram:seq_find_slots -->

- **Trigger:** coordinator asks for follow-up slots; Claude emits `find_slots` with typed parameters.
- **Happy path:** the Scheduling MCP server queries the three systems in parallel with a 10 s timeout each and returns slot id, system, provider, location and start time.
- **Failure handling:** timeouts, 429 and 5xx retry up to 3 attempts with backoff and jitter; a system still failing is reported as unavailable while other results are shown (FR-009); the task call cap stops runaway loops (FR-018).

### 6.3 Book appointment with approval (US-004, US-006, US-009)
<!-- diagram:seq_book -->
```mermaid
%% Sequence: book appointment with approval
sequenceDiagram
    autonumber
    actor C as Care coordinator
    participant H as MCP host service
    participant X as Tool executor
    participant D as Task and approval store
    participant V as Secrets vault
    participant W as Write-tools MCP server
    participant S as Scheduling system
    participant A as Audit log store
    H->>X: tool_use book_appointment(slot, patient)
    X->>D: save pending approval + idempotency key
    X->>C: approval prompt: patient, provider, time, system
    alt approved
        C->>X: approve
        X->>V: get user's OAuth token
        opt token expired or revoked
            X-->>C: re-authenticate (no admin fallback)
        end
        X->>W: tools/call book_appointment + idem key
        W->>S: book as user + idem key
        opt timeout, retry
            X->>W: retry, same idem key
            W->>S: dedupe on key, return existing booking
        end
        S-->>W: booking id
        W-->>X: confirmed
        X-)A: audit: write, approver, result
        X-->>H: tool_result confirmed
    else rejected or approval timeout
        X->>D: mark rejected / expired
        X-)A: audit: write rejected
        X-->>H: is_error: not approved, nothing booked
    end
    H-->>C: confirmation or not-booked message
```
<!-- /diagram:seq_book -->

- **Trigger:** Claude proposes `book_appointment` for a selected slot.
- **Happy path:** the executor persists the proposal and an idempotency key, shows the approval prompt, and after approval fetches the user's token and books through the Write-tools MCP server.
- **Failure handling:** rejection or timeout books nothing and is audited; a retry after timeout reuses the same key so only one appointment exists; an expired or revoked token triggers re-authentication, never an admin fallback.

### 6.4 Create referral with validation error (US-005)
<!-- diagram:seq_referral -->
```mermaid
%% Sequence: create referral with validation error
sequenceDiagram
    autonumber
    actor C as Care coordinator
    participant H as MCP host service
    participant L as Claude API
    participant X as Tool executor
    participant W as Write-tools MCP server
    participant F as Referral destination
    participant A as Audit log store
    L-->>H: tool_use create_referral(draft)
    H->>X: execute create_referral
    X->>C: approval prompt: full referral + recipient
    C->>X: approve
    X->>W: tools/call create_referral + idem key
    W->>F: send referral as user
    alt accepted
        F-->>W: referral id
        W-->>X: sent
    else validation error (missing field)
        F-->>W: 400 missing field
        W-->>X: is_error: field X missing, ask user
        Note over X: Validation errors are not retried (FR-016 covers only timeout, 429, 5xx)
    end
    X-)A: audit: write, approver, result
    X-->>H: tool_result
    H->>L: tool_result
    L-->>H: explain what is missing, ask user
    H-->>C: sent, or question about missing data
```
<!-- /diagram:seq_referral -->

- **Trigger:** Claude drafts a referral and proposes `create_referral`.
- **Happy path:** the coordinator approves the full content and recipient; the referral is sent as the user.
- **Failure handling:** a validation error is not retried; it comes back as `is_error` naming the missing field, and Claude asks the coordinator for it (FR-017). A corrected referral needs a fresh approval.

## 7. Data Architecture
<!-- diagram:data_model -->
```mermaid
%% Logical Data Model
erDiagram
    APP_USER {
        uuid user_id PK
        string idp_subject UK
        enum role "coordinator, approver, compliance"
    }
    TASK {
        uuid task_id PK
        uuid user_id FK
        string patient_ref "PHI: EHR id, matching rule OQ-6"
        int tool_call_count "checked against cap"
        enum status
    }
    TOOL_CALL {
        uuid call_id PK
        uuid task_id FK
        string tool_name
        string mcp_server
        enum access_type "read or write"
        int attempts
        enum status
    }
    WRITE_ACTION {
        uuid idempotency_key PK
        uuid call_id FK
        json action_details "PHI: shown on approval prompt"
        enum state "see lifecycle page"
        string external_ref "booking or referral id"
    }
    APPROVAL {
        uuid approval_id PK
        uuid idempotency_key FK
        uuid approver_id FK
        enum decision
        timestamp expires_at
        timestamp decided_at
    }
    AUDIT_EVENT {
        uuid event_id PK
        uuid call_id FK
        uuid user_id
        string patient_ref "PHI"
        string tool_name
        json inputs "PHI, secrets scrubbed"
        uuid approver_id
        string result_status
        timestamp occurred_at
        string prev_hash "hash chain, tamper evidence"
    }
    SKILL_VERSION {
        string skill_id PK
        string version PK
        string owner "OQ-8"
        timestamp approved_at
    }
    APP_USER ||--o{ TASK : "starts"
    TASK ||--o{ TOOL_CALL : "makes"
    TOOL_CALL ||--o| WRITE_ACTION : "is a write"
    WRITE_ACTION ||--o| APPROVAL : "decided by"
    APP_USER ||--o{ APPROVAL : "approves"
    TOOL_CALL ||--|{ AUDIT_EVENT : "recorded in"
    SKILL_VERSION |o--o{ TASK : "used by"
```
<!-- /diagram:data_model -->

The system stores coordination metadata, approvals and audit, not clinical records. `patient_ref` and the approval's `action_details` are PHI and are protected accordingly; full patient summaries stay in the EHRs.

| Entity | Purpose | Classification | Retention | System of record |
|---|---|---|---|---|
| APP_USER | Map IdP identity to role | Internal | life of account | IdP (mirrored) |
| TASK | One coordinator request, its call count and status | PHI (`patient_ref`) | TBD: OQ-5 | this system |
| TOOL_CALL | Each tool or resource call and its attempts | Confidential | TBD: OQ-5 | this system |
| WRITE_ACTION | Proposed booking/referral, state, idempotency key, external ref | PHI | TBD: OQ-5 | this system (booking/referral itself: downstream) |
| APPROVAL | Approver, decision, timestamps | PHI-linked | as audit (OQ-5) | this system |
| AUDIT_EVENT | Who did what to which patient, when, with what result | PHI | HIPAA minimum 6 years assumed; confirm OQ-5 | audit store |
| SKILL_VERSION | Which Skill version produced a summary | Internal | indefinite | Skill repository |

<!-- diagram:write_states -->
```mermaid
%% Write Action Lifecycle
stateDiagram-v2
    direction LR
    state "Proposed" as proposed
    state "Blocked by policy" as blocked
    state "Awaiting approval" as awaiting
    state "Rejected" as rejected
    state "Expired" as expired
    state "Executing" as executing
    state "Retrying (same key)" as retrying
    state "Succeeded" as succeeded
    state "Failed" as failed
    [*] --> proposed : tool_use received
    proposed --> blocked : cap or policy check fails
    proposed --> awaiting : policy ok, key issued
    awaiting --> executing : approved
    awaiting --> rejected : rejected
    awaiting --> expired : approval timeout
    executing --> succeeded : confirmed
    executing --> retrying : timeout / 429 / 5xx
    retrying --> succeeded : confirmed or deduped
    retrying --> failed : 3 attempts used
    executing --> failed : validation or auth error
    blocked --> [*]
    rejected --> [*]
    expired --> [*]
    succeeded --> [*]
    failed --> [*]
```
<!-- /diagram:write_states -->

Each write goes through exactly one approval decision. Only `Executing` and `Retrying` touch the downstream system, and both carry the same idempotency key, which is what keeps BR-006 true across retries.

## 8. Integration Architecture
<!-- diagram:integration -->
```mermaid
%% Integration View: Protocol and auth per interface; INT ids match HLSA section 8
flowchart LR
    subgraph int_app["Care-Coordination Assistant"]
        host["MCP host service"]:::container
        executor["Tool executor"]:::container
        ehr_mcp["EHR MCP server"]:::container
        sched_mcp["Scheduling MCP server"]:::container
        write_mcp["Write-tools MCP server"]:::container
    end
    subgraph int_ehr["Clinical systems"]
        ehr_a[["EHR A"]]:::external
        ehr_b[["EHR B"]]:::external
    end
    subgraph int_sched["Scheduling and referral systems"]
        sched_1[["Scheduling 1"]]:::external
        sched_2[["Scheduling 2"]]:::external
        sched_3[["Scheduling 3"]]:::external
        ref_dest[["Referral destination"]]:::external
    end
    subgraph int_vendor["Vendors and enterprise services"]
        claude["Claude API"]:::ai
        idp[["Enterprise IdP"]]:::external
    end
    host -->|"INT-001 [HTTPS / API key from vault]"| claude
    host -->|"INT-002 [internal HTTPS / mTLS]"| executor
    executor -->|"INT-003 [MCP Streamable HTTP / OAuth 2.1 user token]"| ehr_mcp
    executor -->|"INT-004 [MCP Streamable HTTP / OAuth 2.1 user token]"| sched_mcp
    executor -->|"INT-005 [MCP Streamable HTTP / OAuth 2.1 user token]"| write_mcp
    ehr_mcp -->|"INT-006 [proposed: FHIR R4 / SMART user token]"| ehr_a
    ehr_mcp -->|"INT-006 [proposed: FHIR R4 / SMART user token]"| ehr_b
    sched_mcp -->|"INT-007 read [vendor API / user OAuth]"| sched_1
    sched_mcp -->|"INT-007 read [vendor API / user OAuth]"| sched_2
    sched_mcp -->|"INT-007 read [vendor API / user OAuth]"| sched_3
    write_mcp -->|"INT-008 book [vendor API / user OAuth]"| sched_1
    write_mcp -->|"INT-008 book"| sched_2
    write_mcp -->|"INT-008 book"| sched_3
    write_mcp -->|"INT-009 [TBD: FHIR / HL7 / fax (OQ-3)]"| ref_dest
    host -->|"INT-010 [OIDC / OAuth 2.1]"| idp
    classDef ai fill:#6B4FBB,stroke:#4E3A8A,color:#fff
    classDef container fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef external fill:#999999,stroke:#6B6B6B,color:#fff
```
<!-- /diagram:integration -->

| ID | Interface | From → To | Protocol / format | AuthN / AuthZ | Pattern | Error handling | Satisfies |
|---|---|---|---|---|---|---|---|
| INT-001 | Model calls | `host` → `claude` | HTTPS, Messages API, JSON | API key from vault; BAA route | sync, per turn | retry 429/5xx ×3 with backoff; then error to user | NFR-001 |
| INT-002 | Tool execution | `host` → `executor` | internal HTTPS/JSON | mTLS + user session id | sync per `tool_use`; approval is async resume | `is_error` result on any failure | FR-012, FR-017 |
| INT-003 | Patient summary | `executor` → `ehr_mcp` | MCP Streamable HTTP, resources | OAuth 2.1 user bearer, validated by server | sync | 10 s timeout, 3 attempts | FR-002, FR-021 |
| INT-004 | Slot search | `executor` → `sched_mcp` | MCP Streamable HTTP, `find_slots` | OAuth 2.1 user bearer, read scope | sync | as INT-003; partial results | FR-007, FR-009 |
| INT-005 | Writes | `executor` → `write_mcp` | MCP Streamable HTTP, write tools | OAuth 2.1 user bearer, write scope | sync after approval | retry only timeout/429/5xx with same idempotency key | FR-010, FR-011, FR-013 |
| INT-006 | EHR read | `ehr_mcp` → EHR A, EHR B | proposed: FHIR R4 REST | proposed: SMART on FHIR user token (OQ-4) | sync, parallel | per-EHR timeout; source-tagged partial result | FR-002, FR-003 |
| INT-007 | Slot read | `sched_mcp` → Scheduling 1–3 | vendor APIs (assumption) | per-user OAuth (OQ-4) | sync, parallel | per-system timeout; mark unavailable | FR-007, FR-009 |
| INT-008 | Booking | `write_mcp` → Scheduling 1–3 | vendor APIs | per-user OAuth | sync | idempotency key or lookup-before-retry (OQ-10) | FR-010, FR-013 |
| INT-009 | Referral | `write_mcp` → referral destination | TBD: FHIR ServiceRequest / HL7 v2 / fax (OQ-3) | per-user OAuth where possible | sync | validation errors returned, not retried | FR-011, FR-017 |
| INT-010 | Identity | `host`/`coord_ui` → `idp` | OIDC / OAuth 2.1 | MFA (assumption) | sync at sign-in; refresh as needed | re-authentication prompt | US-006, NFR-004 |

## 9. Deployment Architecture
<!-- diagram:deployment -->
```mermaid
%% Deployment View: Proposed runtime in the provider's private cloud; platform is an assumption (cloud-neutral)
flowchart LR
    subgraph dz_client["Coordinator workstations (hospital network)"]
        browser["Browser"]:::ui
    end
    subgraph dz_edge["Private cloud / DMZ"]
        gw["API gateway + WAF<br/><i>[proposed]</i>"]:::infra
    end
    subgraph dz_app["Private cloud / app subnet (container platform)"]
        host["MCP host service<br/><i>[2+ replicas]</i>"]:::container
        executor["Tool executor<br/><i>[2+ replicas]</i>"]:::container
        ehr_mcp["EHR MCP server<br/><i>[2+ replicas]</i>"]:::container
        sched_mcp["Scheduling MCP server<br/><i>[2+ replicas]</i>"]:::container
        write_mcp["Write-tools MCP server<br/><i>[2+ replicas]</i>"]:::container
        obs["Observability stack<br/><i>[proposed: OpenTelemetry]</i>"]:::infra
    end
    subgraph dz_data["Private cloud / data subnet"]
        app_db[("Task and approval store<br/><i>[managed, HA]</i>")]:::database
        audit[("Audit log store<br/><i>[WORM storage]</i>")]:::database
        vault["Secrets vault"]:::infra
    end
    subgraph dz_ext["External: vendors and source systems"]
        claude["Claude API<br/><i>[BAA-covered route]</i>"]:::ai
        sources[["EHRs, scheduling, referral"]]:::external
    end
    browser -->|"HTTPS TLS 1.2+"| gw
    gw -->|"HTTPS"| host
    host -->|"mTLS"| executor
    executor -->|"mTLS + bearer"| ehr_mcp
    executor -->|"mTLS + bearer"| sched_mcp
    executor -->|"mTLS + bearer"| write_mcp
    executor -->|"TLS"| app_db
    executor -.->|"TLS"| audit
    executor -->|"TLS, workload identity"| vault
    host -->|"egress proxy, TLS"| claude
    ehr_mcp -->|"egress, TLS"| sources
    sched_mcp -->|"egress, TLS"| sources
    write_mcp -->|"egress, TLS"| sources
    host -.->|"traces, metrics"| obs
    classDef ai fill:#6B4FBB,stroke:#4E3A8A,color:#fff
    classDef container fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef database fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef external fill:#999999,stroke:#6B6B6B,color:#fff
    classDef infra fill:#F5F5F5,stroke:#666666,color:#333
    classDef ui fill:#438DD5,stroke:#3C7FC0,color:#fff
```
<!-- /diagram:deployment -->

| Environment | Purpose | Notes |
|---|---|---|
| dev | Build and unit test | Synthetic patients; mock source systems behind the same MCP servers |
| test / staging | Integration, eval set, load and pen tests | Source-system sandboxes; synthetic or de-identified data only |
| prod | Live coordinators | Real PHI; BAA in place with every vendor before go-live (NFR-001) |

All services run as stateless containers with at least two replicas on a container platform in the provider's private cloud (proposed; platform not named in the PRD). Only the gateway is reachable from the hospital network. Outbound traffic to Claude and to the source systems leaves through an egress proxy with an allowlist. State lives in the managed database, the audit store and the vault in a separate data subnet.

## 10. Security Architecture
<!-- diagram:security -->
```mermaid
%% Security and Trust Boundaries: Where PHI and credentials cross trust boundaries (NFR-001 to NFR-006, BR-002, BR-004, BR-005)
flowchart LR
    subgraph tb_user["Untrusted: user device"]
        coord_ui["Coordinator web app"]:::ui
    end
    subgraph tb_app["Trusted: app zone (no credentials held by model loop)"]
        host["MCP host service"]:::container
        executor["Tool executor"]:::container
        mcp_servers["EHR / Scheduling / Write-tools MCP servers"]:::container
    end
    subgraph tb_secret["Restricted: secrets and audit"]
        vault["Secrets vault"]:::infra
        audit[("Audit log store")]:::database
        idp[["Enterprise IdP"]]:::external
    end
    subgraph tb_vendor["External vendor under BAA"]
        claude["Claude API"]:::ai
    end
    subgraph tb_src["Source systems (enforce user permissions)"]
        sources[["EHRs, scheduling, referral"]]:::external
    end
    coord_ui -->|"OIDC sign-in, MFA"| idp
    coord_ui -->|"session token, TLS 1.2+, approvals"| host
    host -->|"minimum-necessary PHI, tool output marked untrusted, TLS"| claude
    host -->|"tool_use only, no tokens, mTLS"| executor
    vault -->|"per-user OAuth token at call time"| executor
    idp -->|"token issue / refresh / revoke"| vault
    executor -->|"allowlist + scope checked, bearer user token"| mcp_servers
    mcp_servers -->|"acts as user, no admin keys"| sources
    executor ==>|"every call, secrets scrubbed, hash-chained"| audit
    classDef ai fill:#6B4FBB,stroke:#4E3A8A,color:#fff
    classDef container fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef database fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef external fill:#999999,stroke:#6B6B6B,color:#fff
    classDef infra fill:#F5F5F5,stroke:#666666,color:#333
    classDef ui fill:#438DD5,stroke:#3C7FC0,color:#fff
    style tb_user stroke:#CC0000,stroke-width:2px,stroke-dasharray:6 3,fill:none
    style tb_app stroke:#CC0000,stroke-width:2px,stroke-dasharray:6 3,fill:none
    style tb_secret stroke:#CC0000,stroke-width:2px,stroke-dasharray:6 3,fill:none
    style tb_vendor stroke:#CC0000,stroke-width:2px,stroke-dasharray:6 3,fill:none
    style tb_src stroke:#CC0000,stroke-width:2px,stroke-dasharray:6 3,fill:none
```
<!-- /diagram:security -->

| Concern | Design |
|---|---|
| Identity & authentication | Enterprise IdP via OIDC; MFA assumed; per-user OAuth 2.1 access tokens for every downstream call (FR-020, FR-021) |
| Authorisation | Executor policy check: tool allowlist per role + user scope (FR-019); source systems enforce their own permissions because calls run as the user; write scopes granted only to the Write-tools server |
| Secrets | Vault only; executor fetches at call time using workload identity; tokens never reach the host, the model, results or logs (NFR-003); rotation on schedule and revocation on suspected exposure (NFR-004) |
| Data protection | TLS 1.2+ everywhere, mTLS internally; AES-256 at rest for DB, audit and vault (NFR-005); minimum-necessary field allowlists; no summary persistence (AD-009) |
| AI-specific controls | Tool output trimmed and wrapped as untrusted (FR-022); system prompt states tool output is data (BR-005); writes need persisted human approval regardless of model output (FR-012); per-task call cap (FR-018); no server-side tools on PHI |
| Audit | Executor writes an event for every call and every outcome (allowed, denied, rejected, failed) with user, tool, scrubbed inputs, approver, result, time; hash-chained in WORM storage; compliance-only search (FR-023, FR-024, NFR-006) |
| Compliance | HIPAA; BAA with Claude deployment route and any hosting vendor before go-live (NFR-001); retention per OQ-5 |

## 11. Observability and Operations
| Signal | What | Where | Alert when |
|---|---|---|---|
| Traces | One trace per task across host, executor, MCP servers; no PHI in span attributes | OpenTelemetry collector (proposed) | — |
| Metrics | `find_slots` p95, summary p95, per-system error and timeout rates, retries, cap hits, approval wait and reject rates | metrics backend | p95 `find_slots` > 5 s for 15 min; any system error rate > 10% |
| LLM usage | model id, prompt/Skill version, tokens, cost per task | metrics + app_db | daily cost above budget (threshold TBD) |
| Security | token failures, policy denials, secret-scrubber hits | SIEM | any secret-scrubber hit (NFR-003 target is 0); spike in denials |
| Audit integrity | hash-chain verification job | audit store | any broken chain |

Runbooks: source system down (MCP server reports unavailable, no action beyond vendor ticket), vault/IdP outage (all tool calls fail closed), suspected token exposure (revoke and rotate). Integration engineers own the MCP servers; the app team owns host and executor.

## 12. NFR Realisation
| NFR ID | Target | How the architecture meets it | How it will be verified |
|---|---|---|---|
| NFR-001 | BAA before go-live | `claude` reached via BAA-covered route only; egress allowlist | Go-live checklist; contract review |
| NFR-002 | Minimum necessary | Field allowlists in `ehr_mcp`/`sched_mcp`; `executor` trimmer; AD-009 | Review of each tool's output schema; sampled transcript review |
| NFR-003 | 0 credentials exposed | Tokens only in `vault` and `executor` memory; scrubber in trimmer and audit writer | Automated secret scan of logs, transcripts and audit; pen test |
| NFR-004 | Token rotation | Short-lived IdP tokens + refresh; revocation runbook | Rotation drill |
| NFR-005 | TLS 1.2+, AES-256 | mTLS mesh, TLS egress, encrypted stores | Config scan; TLS test |
| NFR-006 | 100% audited, tamper-evident | Audit writer on every executor exit path; hash chain, WORM | Reconcile TOOL_CALL vs AUDIT_EVENT counts daily; chain verification |
| NFR-007 | p95 ≤ 5 s / ≤ 3 s | Parallel fan-out (AD-006), per-call timeout, no summary caching needed | Load test against sandboxes |
| NFR-008 | Cap and ≤ 3 retries | `cap_gate` and `mcp_caller` in executor | Unit + fault-injection tests |
| NFR-009 | 99.5% working hours | 2+ replicas, HA DB, stateless services | Uptime monitoring |
| NFR-010 | New system in 2 weeks | Adapter interface inside MCP servers; contract tests; no host or Skill change | Time the first added system |
| NFR-011 | WCAG 2.1 AA | `coord_ui` design system and tests | Automated + manual accessibility audit |

## 13. Resilience and Failure Modes
| Failure | Detection | Response | Data impact |
|---|---|---|---|
| One scheduling system slow or down | per-call timeout | 3 attempts with backoff, then partial results naming the system | none |
| One EHR down | timeout / 5xx | show the other EHR's summary with notice | none |
| Claude API 429/5xx | API errors | retry ×3 with backoff; then tell the user; tasks resumable from `app_db` | none |
| Timeout after downstream booking committed | timeout on write | retry with same idempotency key; downstream dedupe returns existing booking | no duplicate (BR-006) |
| Approval never answered | approval `expires_at` | mark Expired, nothing written, audited | none |
| Token expired or revoked | 401 from MCP server | re-authentication prompt; no fallback credential | none |
| Vault or IdP unavailable | health checks | fail closed: no tool calls | none |
| Audit store unavailable | write failure | fail closed for writes; reads queue audit locally with bounded buffer (decision OQ-11) | risk of audit gap if buffer lost |
| Model loops on tools | call cap reached | stop task with clear message | none |
| Prompt injection in record text | none needed at runtime | trimmer + untrusted marking; approval still required for writes | none |

## 14. Implementation Guidance
### 14.1 Build sequence
| Phase | Scope (components / FRs) | Exit criteria |
|---|---|---|
| 0 | Confirm OQ-3, OQ-4, OQ-6; BAA route; sandbox access | Delegated-identity method agreed for all five systems |
| 1 | Walking skeleton: `coord_ui`, `host`, `executor` (cap, policy, token, audit), `ehr_mcp` for EHR A; FR-001, FR-002, FR-019 to FR-023 | One summary read as a real test user, fully audited |
| 2 | EHR B, Skill (FR-003 to FR-006); `sched_mcp` with three systems (FR-007 to FR-009, FR-016 to FR-018) | US-001 to US-003 acceptance criteria pass; p95 targets in staging |
| 3 | `write_mcp`, approval checkpoint, idempotency (FR-010 to FR-013); referral after OQ-3 | US-004, US-005 pass, including retry-after-timeout test |
| 4 | Hardening: pen test, injection eval set (US-009), audit search (FR-024), WCAG audit, ops runbooks | Security sign-off; go-live checklist incl. BAA |
| 5 | Second host / new system onboarding (US-008, FR-025, NFR-010) | New system added in ≤ 2 weeks with no host change |

### 14.2 Engineering notes
- One shared adapter library per source-system family, used by both the read and the write MCP servers, so `find_slots` and `book_appointment` agree on slot ids.
- Tool definitions follow FR-014 (what, when, when not, params, returns) and are versioned with the server; enums for specialty and visit type (FR-008).
- Model id, prompt version and Skill version are config, logged per call.
- Idempotency key = UUID issued at proposal time and stored in WRITE_ACTION; never generated by the model.
- Keep an evaluation set of injected records ("book all slots") and wrong-patient scenarios in CI.
- The Mermaid sources in `diagrams/*.mmd` are the code-adjacent copies of every diagram; keep them in the repo next to the code they describe.

## 15. Risks, Assumptions and Open Questions
### 15.1 Architecture risks
| ID | Risk | Impact | Likelihood | Mitigation |
|---|---|---|---|---|
| AR-001 | A source system lacks per-user OAuth (PRD OQ 4) | H | M | Confirm in phase 0; consider token exchange or user-impersonation APIs; never shared admin keys |
| AR-002 | Downstream systems don't honour idempotency keys | H | M | Lookup-before-retry in `write_mcp` adapters; reconciliation report |
| AR-003 | Wrong-patient match across EHRs (PRD OQ 6) | H | M | Show both sources; patient identifiers on approval prompt; EMPI if available |
| AR-004 | Approval fatigue / rubber-stamping | M | M | Concise prompts with key identifiers; audit sampling of approvals |
| AR-005 | Executor is a single control point; a bug affects all calls | H | L | Thorough tests and fault injection; replicas; fail closed |
| AR-006 | PHI leaks via traces or logs | H | L | No PHI in spans; scrubber; log access control |

### 15.2 Assumptions
- Technology choices marked "proposed" (Python services, SPA, PostgreSQL, WORM audit store, OpenTelemetry, container platform in a private cloud, API gateway/WAF, FHIR R4 for EHRs) are not stated in the PRD.
- The coordinator can approve their own writes unless OQ 2 decides otherwise (PRD §12).
- Audit retention of at least 6 years is assumed from common HIPAA documentation practice until OQ 5 is answered.
- Approval timeout of 15 minutes (proposed; configurable).
- Default per-task tool-call cap of 20 (proposed; configurable, FR-018).
- Patient summaries are fetched per task and not persisted.

### 15.3 Open questions
| # | Question | Blocks | Owner |
|---|---|---|---|
| OQ-2 (PRD 2) | Who approves bookings and referrals? | Approval roles in `executor` policy | Clinical operations |
| OQ-3 (PRD 3) | Referral destination and format? | INT-009, `write_mcp` referral adapter | Client IT |
| OQ-4 (PRD 4) | Do all five systems support per-user OAuth 2.1? | AD-007, whole security model | Client IT / security |
| OQ-5 (PRD 5) | Audit retention and who may query? | `audit` sizing, access policy | Compliance |
| OQ-6 (PRD 6) | Cross-EHR patient matching method? | `ehr_mcp` merge/flag logic, FR-004 | Client IT |
| OQ-8 (PRD 8) | Discharge Skill content and owner? | `skill_repo` change control | Clinical lead |
| OQ-9 (new) | Which Claude deployment route is covered by the BAA (direct API or cloud-provider route)? | INT-001, deployment egress | Security / procurement |
| OQ-10 (new) | Do the scheduling and referral systems accept an idempotency key? | AD-005, INT-008 | Integration engineers |
| OQ-11 (new) | If the audit store is down, may reads continue with a local buffer, or must all calls stop? | Failure mode, NFR-006 vs NFR-009 | Compliance |
| OQ-12 (new) | Approval timeout and per-task call cap values? | `executor` config | Clinical operations |

PRD OQ 1 (onboarding target) and OQ 7 (time-saved baseline) affect measurement, not architecture.

## 16. Traceability Matrix
| Requirement | Components (ids) | Diagrams | Decisions |
|---|---|---|---|
| FR-001 | `host` | containers | AD-001 |
| FR-002 | `ehr_mcp` | containers, seq_discharge, integration | AD-003 |
| FR-003 | `ehr_mcp` | seq_discharge | AD-003 |
| FR-004 | `ehr_mcp`, `host` | seq_discharge | — |
| FR-005 | `host`, `skill_repo` | containers, seq_discharge | AD-001 |
| FR-006 | `host`, `skill_repo` | seq_discharge | — |
| FR-007 | `sched_mcp` | seq_find_slots, integration | AD-003, AD-006 |
| FR-008 | `sched_mcp` | seq_find_slots | — |
| FR-009 | `sched_mcp` | seq_find_slots | AD-006 |
| FR-010 | `write_mcp`, `executor` | seq_book, write_states | AD-003, AD-004 |
| FR-011 | `write_mcp`, `executor` | seq_referral, write_states | AD-003, AD-004 |
| FR-012 | `executor` (`approval_q`), `app_db` | tool_executor, seq_book, seq_referral, write_states | AD-004 |
| FR-013 | `executor` (`idem`), `write_mcp`, `app_db` | tool_executor, seq_book, write_states | AD-005 |
| FR-014 | `ehr_mcp`, `sched_mcp`, `write_mcp` | containers | — |
| FR-015 | `sched_mcp`, `write_mcp` | containers, integration | AD-003 |
| FR-016 | `executor` (`mcp_caller`) | tool_executor, seq_find_slots | AD-002 |
| FR-017 | `executor`, `write_mcp` | seq_referral | AD-002 |
| FR-018 | `executor` (`cap_gate`), `app_db` | tool_executor | AD-002 |
| FR-019 | `executor` (`policy_gate`) | tool_executor, security | AD-002 |
| FR-020 | `executor` (`token_broker`), `vault` | tool_executor, seq_book, security | AD-007 |
| FR-021 | `ehr_mcp`, `sched_mcp`, `write_mcp`, `idp` | integration, security | AD-007 |
| FR-022 | `executor` (`sanitizer`) | tool_executor, seq_discharge, security | AD-002 |
| FR-023 | `executor` (`audit_writer`), `audit` | tool_executor, all sequences | AD-008 |
| FR-024 | `audit`, `coord_ui` | containers | AD-008 |
| FR-025 | `ehr_mcp`, `sched_mcp` | containers | AD-001, AD-003 |
| NFR-001 to NFR-006 | `vault`, `executor`, `audit`, `claude` | security, deployment | AD-002, AD-007, AD-008, AD-009 |
| NFR-007 to NFR-011 | `sched_mcp`, `executor`, all services, `coord_ui` | deployment, seq_find_slots | AD-006 |

## Appendix A: Diagram Index
| Page | Diagram | Type | Mermaid file |
|---|---|---|---|
| 1 | System Context | graph | `diagrams/01-context.mmd` |
| 2 | Container Architecture | graph | `diagrams/02-containers.mmd` |
| 3 | Tool Executor Components and Control Flow | graph | `diagrams/03-tool_executor.mmd` |
| 4 | Sequence: discharge summary from EHR | sequence | `diagrams/04-seq_discharge.mmd` |
| 5 | Sequence: find slots across 3 systems | sequence | `diagrams/05-seq_find_slots.mmd` |
| 6 | Sequence: book appointment with approval | sequence | `diagrams/06-seq_book.mmd` |
| 7 | Sequence: create referral with validation error | sequence | `diagrams/07-seq_referral.mmd` |
| 8 | Write Action Lifecycle | state | `diagrams/08-write_states.mmd` |
| 9 | Logical Data Model | er | `diagrams/09-data_model.mmd` |
| 10 | Integration View | graph | `diagrams/10-integration.mmd` |
| 11 | Deployment View | graph | `diagrams/11-deployment.mmd` |
| 12 | Security and Trust Boundaries | graph | `diagrams/12-security.mmd` |

## Appendix B: Glossary
| Term | Definition |
|---|---|
| MCP host / server | The app running Claude and its MCP clients / a service wrapping one domain of enterprise systems |
| Tool executor | This design's service that runs every tool call behind policy, approval, token and audit controls |
| Skill | Packaged procedure (discharge summary) loaded on demand |
| Idempotency key | Unique key that makes a retried write create at most one booking or referral |
| PHI / BAA | Protected health information / business associate agreement |
| WORM | Write once, read many storage |
| EMPI | Enterprise master patient index |
