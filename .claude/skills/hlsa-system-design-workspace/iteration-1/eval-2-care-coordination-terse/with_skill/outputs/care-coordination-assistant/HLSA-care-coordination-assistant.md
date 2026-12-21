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
The Care-Coordination Assistant lets care coordinators read patient context from two EHRs, search slots across three scheduling systems, and book appointments or send referrals after human approval, all from one coordinator app. The architecture adopts the PRD's prescribed shape (FR-001, BR-007): a **single-agent Claude tool-use loop inside an MCP host**, talking to **three shared MCP servers** (EHR read-only, Scheduling read, Write-actions), with a central **Tool gateway** in the host that enforces the call cap, allowlist/scope policy, human approval, idempotency, output sanitisation and audit for every call. Every downstream call runs as the signed-in user, with per-user OAuth tokens fetched from a vault at call time; there are no shared or admin credentials. Technologies named by the PRD (MCP Python SDK, Streamable HTTP, OAuth 2.1, vault, BAA-covered Claude) are used; everything else is labelled "proposed". The top risk is that one or more of the five source systems cannot do per-user OAuth (PRD OQ 4), which would block the core security model.

## 2. Architectural Drivers
### 2.1 Key functional drivers
| Req ID | Requirement (short) | Architectural impact |
|---|---|---|
| FR-001, FR-025, BR-007 | MCP host; each system integrated once as an MCP server, reused by any host | Shared, independently deployable MCP servers; adapters per source system inside each server |
| FR-002, BR-003 | EHR exposed as read-only resources | EHR MCP server has no write capability at all; write path is a separate server |
| FR-004 | Show both EHR sources, flag differences | Deterministic diff in EHR MCP server, not LLM merging |
| FR-005, FR-006 | Discharge Skill loaded on demand; no guessed content | Versioned Skill repository; Skill loader in host; prompt rule + output check for "not available in EHR" |
| FR-007 to FR-009 | `find_slots` across three systems, partial results | Parallel fan-out with per-system timeout in Scheduling MCP server |
| FR-010 to FR-013, BR-001, BR-006 | Write tools behind approval; idempotent | Checkpoint + pause + resume approval in Tool gateway; pending-action store; idempotency receipts in Write-actions server |
| FR-015 | Read and write tools separate | Separate servers and separate allowlist entries for read vs write |
| FR-016 to FR-018 | 10 s timeout, 3 retries with backoff, call cap, `is_error` results | Executor in Tool gateway (cap, policy) plus per-system retry in MCP servers |
| FR-019 to FR-021, BR-002 | Policy check; per-user OAuth from vault; OAuth 2.1 on Streamable HTTP | Gateway policy engine; MCP servers validate user token and fetch per-system user token from vault |
| FR-022, BR-005 | Trim outputs, mark untrusted | Output sanitiser in gateway, field allowlists in MCP servers |
| FR-023, FR-024 | Audit every call; searchable | Dedicated Audit service, append-only hash-chained store with query index |

### 2.2 Quality attributes (from NFRs)
| NFR ID | Attribute | Target | Architectural response (see §12) |
|---|---|---|---|
| NFR-001 | Compliance | BAA with every PHI vendor before go-live | BAA-covered Claude route; deployment inside client HIPAA-eligible environment |
| NFR-002 | Compliance | Minimum-necessary fields | Per-tool field allowlists in MCP servers + gateway sanitiser |
| NFR-003, NFR-004 | Security | 0 credentials exposed; token rotation | Vault-only secrets, fetched server-side; never passed to model; log scrubbing |
| NFR-005 | Security | TLS 1.2+, AES-256 at rest | TLS/mTLS on all hops; encrypted DB, audit store, vault |
| NFR-006 | Auditability | 100% calls logged; tamper-evident | Gateway emits audit for every call; hash-chained WORM store |
| NFR-007 | Performance | p95 `find_slots` ≤ 5 s; summary ≤ 3 s | Parallel fan-out; per-system timeouts; prompt caching on Skill and tool definitions |
| NFR-008 | Reliability | Call cap; ≤ 3 retries | Executor counters persisted per task |
| NFR-009 | Availability | 99.5% in working hours | ≥ 2 replicas per container; stateless services; managed DB with failover |
| NFR-010 | Maintainability | New system in 2 weeks | Adapter interface per MCP server; `CONNECTED_SYSTEM` registry |
| NFR-011 | Accessibility | WCAG 2.1 AA | Web app conformance testing |

### 2.3 Constraints
- MCP architecture, discharge Skill, read-only EHR, write tools with approval, per-user OAuth from vault, audit log and BAA are prescribed by the PRD (§1, S4 p.16).
- MCP Python SDK (or equivalent) and Streamable HTTP for shared servers (PRD §13).
- Built-in server-side tools (e.g., web search) are excluded on PHI workflows (PRD §5 Out of Scope).
- No writes to the EHR (BR-003); no autonomous writes (BR-001).
- Source-system rate limits and maintenance windows (PRD §13).

## 3. Architecture Principles and Key Decisions
### 3.1 Principles
- **One choke point for tool calls.** Every tool call and resource read goes through the Tool gateway, so policy, approval, caps and audit cannot be bypassed by a prompt.
- **Model output and tool output are untrusted.** A `tool_use` is a proposal; tool results are data, not instructions (BR-005). Writes need a human approval regardless of what the model says.
- **Act as the user, never as a service.** Downstream systems see the signed-in coordinator; missing tokens fail closed (BR-002).
- **Integrate each system once.** System-specific code lives in MCP server adapters, never in the host or the Skill (FR-025).
- **Deterministic where possible.** Diffing EHR data, retry policy, idempotency and approval are code, not prompt behaviour.

### 3.2 Decisions
| ID | Decision | Options considered | Rationale | Trade-off accepted | Drives |
|---|---|---|---|---|---|
| AD-001 | Adopt the PRD's MCP host + shared MCP servers architecture with a **single-agent** tool-use loop | Single agent; orchestrator-workers multi-agent; direct API integrations per app | PRD prescribes it (S4 p.16); tasks are short, coordinator-driven and sequential, so a single loop is enough | Long multi-patient batches are not optimised; revisit if needed | FR-001, FR-025, BR-007 |
| AD-002 | Three MCP servers: EHR (read resources), Scheduling (read tool `find_slots`), **Write-actions** (`book_appointment`, `create_referral`) | Write tools inside Scheduling server; write tools as in-host client tools; separate server | Keeps read and write physically separate (FR-015), lets write server have its own scopes, deployment and review; still reusable by other hosts (US-008) | One extra deployable; write server needs its own adapters to scheduling systems | FR-010, FR-011, FR-015, US-008 |
| AD-003 | **Tool gateway** in the host enforces call cap, allowlist + scope policy, approval, executor retry/timeout, sanitising and audit emission | Logic spread across host and servers; policy only in MCP servers | One reviewable enforcement point; servers stay simple; model never talks to servers directly | Gateway is critical path; must be highly available and well tested | FR-012, FR-016 to FR-019, FR-022, FR-023 |
| AD-004 | Two-layer identity: host passes the user's IdP access token (audience = each MCP server); each MCP server validates it (OAuth 2.1) and fetches that user's per-system token from the vault at call time | Host fetches all downstream tokens; token exchange at IdP only; shared service account | Matches FR-020/FR-021; downstream tokens never enter the host or model context | Every source system must support per-user OAuth (PRD OQ 4); vault availability becomes critical | FR-019 to FR-021, NFR-003, NFR-004 |
| AD-005 | Approval as **checkpoint + pause + resume**: gateway persists a pending action (params hash, idempotency key, expiry), shows the full details, resumes only on approval bound to that hash | In-chat "OK?" confirmation by the model; notification only | Approval cannot be forged by model text; approval is bound to exact parameters; survives restarts | Extra click per write; risk of approval fatigue (PRD risk) | FR-012, BR-001, US-004, US-005 |
| AD-006 | Idempotency key minted by the gateway at proposal; Write-actions server stores a receipt per key and returns the original result on retry | Rely on target-system idempotency; no retries for writes | Works even when target systems lack idempotency; safe retries after timeout | Receipt store must be durable; keys expire with retention policy | FR-013, BR-006 |
| AD-007 | `find_slots` fans out in parallel with per-system 10 s timeout, 3 retries with backoff+jitter, returns partial results + unavailable list | Sequential search; fail whole call on any error | Meets p95 ≤ 5 s target in the normal case and FR-009 | p95 under a slow system is bounded by the timeout, not 5 s | FR-007, FR-009, FR-016, NFR-007 |
| AD-008 | Cross-EHR comparison is deterministic in the EHR MCP server; both sources returned with a `differences` list | Let Claude merge; pick one EHR as master | Avoids silent merging (FR-004) and model hallucination in PHI | Needs a patient-matching rule (PRD OQ 6) | FR-003, FR-004 |
| AD-009 | Separate **Audit service** with append-only, hash-chained store and query index; gateway and MCP servers emit events with a shared correlation id | Application log lines; DB table in app store | Tamper evidence (NFR-006), separate access control, searchable by user/patient/tool/date (FR-024) | Extra component; async emission needs an outbox so no event is lost | FR-023, FR-024, NFR-006 |
| AD-010 | Claude reached via a BAA-covered route; Skill + tool definitions cached as a stable prompt prefix; model id and prompt/Skill version configured, not hard-coded | Any public endpoint; no caching | NFR-001 is a go-live gate; caching cuts latency and cost | Route choice depends on client contracts (new OQ-9) | NFR-001, NFR-007 |

## 4. System Context
<!-- diagram:context -->
```mermaid
%% System Context: Users, enterprise systems and vendors around the Care-Coordination Assistant
flowchart LR
    coordinator(["Care coordinator"]):::person
    approver(["Approver"]):::person
    compliance(["Compliance officer"]):::person
    cca["Care-Coordination Assistant"]:::system
    idp[["Identity provider<br/><i>[OIDC / OAuth 2.1]</i>"]]:::external
    claude[["Claude API<br/><i>[BAA-covered route]</i>"]]:::external
    ehr_a[["EHR A"]]:::external
    ehr_b[["EHR B"]]:::external
    sched_sys[["Scheduling systems 1-3"]]:::external
    referral_dest[["Referral destination"]]:::external
    coordinator -->|"Requests, reviews output [HTTPS]"| cca
    approver -->|"Approves writes [HTTPS]"| cca
    compliance -->|"Audit queries [HTTPS]"| cca
    cca -->|"SSO, per-user tokens"| idp
    cca -->|"Tool-use loop [HTTPS]"| claude
    cca -->|"Read patient summary [per-user OAuth]"| ehr_a
    cca -->|"Read patient summary [per-user OAuth]"| ehr_b
    cca -->|"Find slots, book [per-user OAuth]"| sched_sys
    cca -->|"Create referral [per-user OAuth]"| referral_dest
    classDef external fill:#999999,stroke:#6B6B6B,color:#fff
    classDef person fill:#08427B,stroke:#073B6F,color:#fff
    classDef system fill:#1168BD,stroke:#0B4884,color:#fff
```
<!-- /diagram:context -->

Coordinators, approvers and compliance officers are the only human users; patients have no access (PRD non-goal). The assistant depends on five clinical/scheduling systems, an undecided referral destination, the client identity provider and a BAA-covered Claude route. Billing, insurance and EHR writes are out of scope.

## 5. Logical Architecture
<!-- diagram:containers -->
```mermaid
%% Container Architecture: Deployable building blocks; every tool call passes through the tool gateway
flowchart LR
    coordinator(["Care coordinator"]):::person
    subgraph host["Coordinator app (MCP host)"]
        coord_ui["Coordinator web app<br/><i>[proposed: React SPA]</i>"]:::ui
        host_backend["Host service<br/><i>[proposed: Python]</i>"]:::container
        tool_gateway["Tool gateway<br/><i>[proposed: Python]</i>"]:::container
        app_db[("Session and approval store<br/><i>[proposed: PostgreSQL]</i>")]:::database
        skill_repo[/"Skill repository"\]:::storage
    end
    subgraph servers["Shared MCP servers (reused by any host)"]
        ehr_mcp["EHR MCP server<br/><i>[MCP SDK / Streamable HTTP]</i>"]:::container
        sched_mcp["Scheduling MCP server<br/><i>[MCP SDK / Streamable HTTP]</i>"]:::container
        actions_mcp["Write-actions MCP server<br/><i>[MCP SDK / Streamable HTTP]</i>"]:::container
        audit_svc["Audit service"]:::container
        audit_store[("Audit store<br/><i>[proposed: WORM storage + index]</i>")]:::database
    end
    subgraph ext["External / enterprise systems"]
        vault["Token vault<br/><i>[proposed: HashiCorp Vault]</i>"]:::infra
        claude["Claude API<br/><i>[Messages API, BAA]</i>"]:::ai
        ehr_sys[["EHR A / EHR B"]]:::external
        sched_sys[["Scheduling systems 1-3"]]:::external
        referral_dest[["Referral destination"]]:::external
    end
    coordinator -->|"uses"| coord_ui
    coord_ui -->|"chat, approvals [HTTPS / OIDC session]"| host_backend
    host_backend -->|"messages + tools [HTTPS]"| claude
    host_backend -->|"load Skill on demand"| skill_repo
    host_backend -->|"every tool_use / resource read"| tool_gateway
    tool_gateway -->|"pending actions, call counts [SQL/TLS]"| app_db
    tool_gateway -->|"resources/read [MCP / OAuth 2.1]"| ehr_mcp
    tool_gateway -->|"find_slots [MCP / OAuth 2.1]"| sched_mcp
    tool_gateway -->|"approved writes + idempotency key [MCP / OAuth 2.1]"| actions_mcp
    tool_gateway -.->|"audit event"| audit_svc
    audit_svc ==>|"append"| audit_store
    ehr_mcp -->|"user token"| vault
    sched_mcp -->|"user token"| vault
    actions_mcp -->|"user token"| vault
    ehr_mcp -->|"read [FHIR/REST (proposed)]"| ehr_sys
    sched_mcp -->|"search [vendor APIs]"| sched_sys
    actions_mcp -->|"book [vendor APIs]"| sched_sys
    actions_mcp -->|"refer [TBD (OQ-3)]"| referral_dest
    classDef ai fill:#6B4FBB,stroke:#4E3A8A,color:#fff
    classDef container fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef database fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef external fill:#999999,stroke:#6B6B6B,color:#fff
    classDef infra fill:#F5F5F5,stroke:#666666,color:#333
    classDef person fill:#08427B,stroke:#073B6F,color:#fff
    classDef storage fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef ui fill:#438DD5,stroke:#3C7FC0,color:#fff
```
<!-- /diagram:containers -->

The host side (web app, host service, tool gateway, session/approval store, Skill repository) is specific to this app; the MCP servers and audit service are shared platform pieces any future host can reuse (US-008). Note that the host never holds downstream system tokens: MCP servers fetch them from the vault per call.

### 5.1 Building blocks
| ID (diagram) | Name | Type | Responsibility | Technology | Owns data | Satisfies |
|---|---|---|---|---|---|---|
| `coord_ui` | Coordinator web app | container (UI) | Chat, results with source labels, approval prompts, re-auth prompts | proposed: React SPA | none | US-001 to US-005, NFR-011 |
| `host_backend` | Host service | container | Session, Claude tool-use loop, MCP clients (one per server), Skill loader, prompt caching | proposed: Python service; MCP Python SDK (PRD) | `COORD_TASK` | FR-001, FR-005, FR-006 |
| `tool_gateway` | Tool gateway | container | Call cap, allowlist + scope policy, approval checkpoint, executor (timeout, backoff), sanitiser, audit emission | proposed: Python module/service | `TOOL_CALL`, `PENDING_ACTION`, `TOOL_POLICY` | FR-012, FR-013, FR-016 to FR-019, FR-022, FR-023 |
| `app_db` | Session and approval store | store | Tasks, call counters, pending actions, tool policy | proposed: managed PostgreSQL, encrypted | as above | FR-012, FR-018 |
| `skill_repo` | Skill repository | store | Versioned discharge-summary Skill (procedure, sections, checks) | proposed: Git-backed, deployed as artifact | Skill versions | FR-005 |
| `ehr_mcp` | EHR MCP server | container | Read-only patient-summary resources from EHR A and B; source tagging; cross-EHR diff; field allowlist | MCP SDK, Streamable HTTP (PRD) | `CONNECTED_SYSTEM` (ehr) | FR-002 to FR-004, FR-021, NFR-002 |
| `sched_mcp` | Scheduling MCP server | container | `find_slots` with typed params, parallel fan-out, partial results | MCP SDK, Streamable HTTP (PRD) | `CONNECTED_SYSTEM` (scheduling) | FR-007 to FR-009, FR-014, FR-016 |
| `actions_mcp` | Write-actions MCP server | container | `book_appointment`, `create_referral`; idempotency receipts; clear validation errors | MCP SDK, Streamable HTTP (PRD) | `WRITE_RECEIPT` | FR-010, FR-011, FR-013, FR-017 |
| `audit_svc` | Audit service | container | Append-only hash-chained audit records; query API by user/patient/tool/date | proposed | `AUDIT_RECORD` | FR-023, FR-024, NFR-006 |
| `audit_store` | Audit store | store | Immutable audit storage + search index | proposed: WORM object storage + search index | `AUDIT_RECORD` | NFR-006 |
| `vault` | Token vault | infra | Per-user OAuth tokens per system; Claude API key | enterprise vault (PRD); proposed: HashiCorp Vault | tokens | FR-020, NFR-003, NFR-004 |
| `idp` | Identity provider | external | SSO, MFA, user access tokens for MCP servers | client IdP (proposed: OIDC) | identities | US-006 |
| `claude` | Claude API | external (AI) | Reasoning and tool-use loop | Claude via BAA-covered route (PRD) | none (zero retention to confirm) | NFR-001 |
| `ehr_sys`, `sched_sys`, `referral_dest` | Source systems | external | Systems of record | client-owned | clinical and scheduling data | — |

### 5.2 Tool-use orchestration
<!-- diagram:orchestration -->
```mermaid
%% Tool-Use Orchestration and Approval Gates: Single-agent tool-use loop; tool gateway enforces cap, policy, approval and sanitisation (FR-012, FR-018, FR-019, FR-022)
flowchart LR
    request(["Coordinator request"]):::human
    skill_loader["Skill loader"]:::component
    agent_loop["Claude tool-use loop<br/><i>[host_backend]</i>"]:::ai
    cap_gate{"Call cap reached?"}:::gate
    policy_gate{"Allowlisted and in user scope?"}:::gate
    rw_gate{"Read or write?"}:::gate
    approval_q(["Approval prompt"]):::human
    approved_gate{"Approved before timeout?"}:::gate
    executor["Executor"]:::component
    sanitiser["Output sanitiser"]:::component
    audit_svc["Audit service"]:::container
    stop_msg>"Stop with clear message"]:::note
    err_result>"tool_result is_error: true"]:::note
    request --> skill_loader
    skill_loader -->|"system prompt + Skill"| agent_loop
    agent_loop -->|"tool_use"| cap_gate
    cap_gate -->|"yes"| stop_msg
    cap_gate -->|"no"| policy_gate
    policy_gate -->|"denied"| err_result
    policy_gate -->|"allowed"| rw_gate
    rw_gate -->|"read"| executor
    rw_gate -->|"write"| approval_q
    approval_q --> approved_gate
    approved_gate -->|"yes, with idempotency key"| executor
    approved_gate -->|"rejected / expired"| err_result
    executor -->|"MCP result"| sanitiser
    sanitiser -.->|"tool_result"| agent_loop
    err_result -.-> agent_loop
    executor -.->|"every call"| audit_svc
    policy_gate -.->|"denials"| audit_svc
    classDef ai fill:#6B4FBB,stroke:#4E3A8A,color:#fff
    classDef component fill:#85BBF0,stroke:#5D82A8,color:#000
    classDef container fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef gate fill:#F5A623,stroke:#B57A14,color:#000
    classDef human fill:#FFE6CC,stroke:#D79B00,color:#000
    classDef note fill:#FFF2CC,stroke:#D6B656,color:#000
```
<!-- /diagram:orchestration -->

There is one agent loop and no autonomous write path: every write `tool_use` lands on a human approval gate, and denials, rejections and expiries come back to the model as `is_error` tool results so it can explain them (FR-017). The call-cap gate is checked before policy so a runaway loop stops even if every call would be allowed (FR-018, the S4 p.2 retry-loop incident).

## 6. Key Flows
### 6.1 Discharge summary from both EHRs (US-001, US-002)
<!-- diagram:seq_discharge -->
```mermaid
%% Sequence: discharge summary from both EHRs
sequenceDiagram
    autonumber
    actor C as Coordinator
    participant H as Host service
    participant LLM as Claude API
    participant G as Tool gateway
    participant E as EHR MCP server
    participant V as Token vault
    participant EHR as EHR A / EHR B
    participant A as Audit service
    C->>H: Prepare discharge summary for patient X
    H->>H: Load discharge-summary Skill
    H->>G: read patient-summary resource
    G->>E: resources/read (user access token)
    E->>V: get user's EHR tokens
    par EHR A
        E->>EHR: GET summary as user (EHR A)
    and EHR B
        E->>EHR: GET summary as user (EHR B)
    end
    opt patient in both EHRs and data differs
        Note over E: Deterministic diff, both sources kept, differences flagged
    end
    E-->>G: summaries with source EHR
    G->>G: trim to needed fields, mark untrusted
    G-)A: audit: user, resource, patient, result
    H->>LLM: Skill + untrusted summaries
    LLM-->>H: summary, gaps = not available in EHR
    H-->>C: Discharge summary with sources
```
<!-- /diagram:seq_discharge -->

- **Trigger:** coordinator asks for a discharge summary.
- **Happy path:** host loads the Skill, gateway reads the patient-summary resource; EHR MCP server reads both EHRs in parallel as the user, tags sources, diffs, trims; Claude drafts the summary following the Skill, marking empty sections "not available in EHR".
- **Failure handling:** one EHR unavailable → summary from the other with the gap stated; access denied → see 6.4.

### 6.2 Find slots with partial failure (US-003)
<!-- diagram:seq_find_slots -->
```mermaid
%% Sequence: find slots with partial failure
sequenceDiagram
    autonumber
    participant LLM as Claude API
    participant H as Host service
    participant G as Tool gateway
    participant S as Scheduling MCP server
    participant S1 as Scheduling 1
    participant S2 as Scheduling 2
    participant S3 as Scheduling 3
    participant A as Audit service
    LLM-->>H: tool_use find_slots(specialty, location, dates)
    H->>G: execute find_slots
    Note over G: Cap check + allowlist + user scope
    G->>S: tools/call find_slots
    par system 1
        S->>S1: search as user
    and system 2
        S->>S2: search as user
    and system 3
        S->>S3: search as user
    end
    alt system 3 timeout / 429 / 5xx
        loop max 3 attempts, backoff + jitter
            S->>S3: retry search
        end
        Note over S: Still failing: mark system 3 unavailable
    else all respond
        S3-->>S: slots
    end
    S-->>G: slots + unavailable systems list
    G-)A: audit find_slots call
    G-->>H: trimmed untrusted tool_result
    H->>LLM: tool_result
```
<!-- /diagram:seq_find_slots -->

- **Trigger:** model calls `find_slots` with specialty, location and date range (typed enums, FR-008).
- **Happy path:** parallel search across three systems; merged slots with system, provider, location, start time, slot id.
- **Failure handling:** timeout/429/5xx retried up to 3 attempts with backoff and jitter; then the system is reported unavailable and the others' results are still returned.

### 6.3 Approved booking or referral (US-004, US-005)
<!-- diagram:seq_book -->
```mermaid
%% Sequence: approved booking or referral
sequenceDiagram
    autonumber
    actor C as Coordinator / approver
    participant LLM as Claude API
    participant H as Host service
    participant G as Tool gateway
    participant DB as Approval store
    participant W as Write-actions MCP server
    participant X as Scheduling / referral system
    participant A as Audit service
    LLM-->>H: tool_use book_appointment(slot, patient)
    H->>G: execute write tool
    G->>DB: save pending action + idempotency key
    G->>C: approval prompt: patient, provider, time, system
    alt approved
        C->>G: approve
        G->>DB: status approved, approver recorded
        G->>W: tools/call with idempotency key
        W->>X: book as user
        opt timeout then retry
            G->>W: retry, same idempotency key
            Note over W: Key already executed: return original result
        end
        W-->>G: confirmation ref
    else rejected or approval timeout
        G->>DB: status rejected / expired
        Note over G: Nothing executed
    else validation error from target
        W-->>G: is_error: missing field X
        Note over G,H: No blind retry: model asks coordinator
    end
    G-)A: audit: user, tool, inputs, approver, result
    G-->>H: tool_result
    H->>LLM: tool_result
```
<!-- /diagram:seq_book -->

- **Trigger:** model proposes `book_appointment` or `create_referral`.
- **Happy path:** gateway stores a pending action with idempotency key, shows the approval prompt, executes after approval, records approver, audits.
- **Failure handling:** reject/timeout → nothing executed, logged; timeout on execute → retry with same key returns the original result; validation error → explained to coordinator, no blind retry.

### 6.4 Per-user identity and denials (US-006, US-001 negative path, US-007)
<!-- diagram:seq_auth -->
```mermaid
%% Sequence: per-user identity and denials
sequenceDiagram
    autonumber
    actor C as Coordinator
    participant IDP as Identity provider
    participant H as Host service
    participant G as Tool gateway
    participant E as EHR MCP server
    participant V as Token vault
    participant EHR as EHR A
    participant A as Audit service
    C->>IDP: SSO sign-in + consent per system
    IDP-)V: store user's refresh tokens
    C->>H: request (session)
    H->>G: resource read for patient Y
    G->>E: call with user access token (aud = EHR MCP)
    E->>E: validate OAuth 2.1 token
    E->>V: get user's EHR A token
    alt token expired or revoked
        E-->>G: is_error: re-authentication required
        G->>C: re-authenticate prompt (no fallback credential)
    else user not authorised for patient
        E->>EHR: GET summary as user
        EHR-->>E: 403
        E-->>G: is_error: access denied, no PHI
    end
    G-)A: audit denied attempt
```
<!-- /diagram:seq_auth -->

- **Trigger:** any tool call.
- **Happy path:** user token validated by the MCP server; per-system token fetched from vault; source system sees the coordinator as actor.
- **Failure handling:** expired/revoked token → re-authentication prompt, no fallback credential; source returns 403 → access denied, no PHI, attempt audited.

## 7. Data Architecture
<!-- diagram:data_model -->
```mermaid
%% Logical Data Model
erDiagram
    COORD_TASK {
        uuid task_id PK
        string user_id "IdP subject"
        string patient_ref "PHI"
        string skill_version
        int tool_call_count
        enum status
    }
    TOOL_CALL {
        uuid call_id PK
        uuid task_id FK
        string tool_name
        int attempts
        boolean is_error
        string model_id
        int tokens
    }
    PENDING_ACTION {
        uuid action_id PK
        uuid call_id FK
        string idempotency_key UK
        string params_hash
        json action_details "PHI, encrypted"
        enum status
        string approver_id
        timestamp expires_at
    }
    AUDIT_RECORD {
        uuid audit_id PK
        int seq_no UK
        string prev_hash "tamper evidence"
        string user_id
        string patient_ref "PHI"
        string tool_name
        json inputs "PHI, secrets stripped"
        string approver_id
        enum result_status
        timestamp occurred_at
    }
    TOOL_POLICY {
        string tool_name PK
        enum access "read or write"
        string required_scope
        boolean needs_approval
    }
    CONNECTED_SYSTEM {
        string system_id PK
        enum server "ehr or scheduling"
        string adapter
        boolean enabled
    }
    WRITE_RECEIPT {
        string idempotency_key PK
        string system_id FK
        string external_ref
        json result
    }
    COORD_TASK ||--o{ TOOL_CALL : "makes"
    TOOL_CALL ||--o| PENDING_ACTION : "proposes"
    TOOL_CALL ||--|{ AUDIT_RECORD : "audited by"
    TOOL_POLICY ||--o{ TOOL_CALL : "governs"
    PENDING_ACTION ||--o| WRITE_RECEIPT : "executed as"
    CONNECTED_SYSTEM ||--o{ WRITE_RECEIPT : "target of"
```
<!-- /diagram:data_model -->

| Entity | Purpose | Classification | Retention | System of record |
|---|---|---|---|---|
| `COORD_TASK` | One coordinator request/conversation; call counter; Skill version | PHI (patient ref) | proposed 30 days; TBD OQ-10 | this system |
| `TOOL_CALL` | Each tool call's status, attempts, model id, tokens | Internal (no payload) | as `COORD_TASK` | this system |
| `PENDING_ACTION` | Write proposals awaiting approval; params hash; idempotency key | PHI | as `COORD_TASK` | this system |
| `AUDIT_RECORD` | Who did what to which patient, when, approved by whom | PHI | TBD (PRD OQ 5; HIPAA documentation practice suggests ≥ 6 years, assumption) | this system |
| `TOOL_POLICY` | Allowlist, read/write, required scope, approval flag | Internal | life of system | this system (config) |
| `CONNECTED_SYSTEM` | Registry of EHR/scheduling adapters | Internal | life of system | this system (config) |
| `WRITE_RECEIPT` | Idempotency receipts with external reference | PHI (minimal) | ≥ max retry window; proposed 30 days | Write-actions server |
| Patient summary | Read per request; not persisted beyond the session | PHI | transient (assumption) | EHR A / EHR B |
| Appointment / referral | Created in target systems | PHI | per target system | Scheduling systems / referral destination |

<!-- diagram:action_states -->
```mermaid
%% Write Action Lifecycle
stateDiagram-v2
    direction LR
    state "Proposed" as proposed
    state "Pending approval" as pending_approval
    state "Approved" as approved
    state "Executing" as executing
    state "Succeeded" as succeeded
    state "Failed" as failed
    state "Rejected" as rejected
    state "Expired" as expired
    [*] --> proposed : write tool_use
    proposed --> pending_approval : policy ok, key assigned
    proposed --> rejected : policy denied
    pending_approval --> approved : approver approves
    pending_approval --> rejected : approver rejects
    pending_approval --> expired : approval timeout
    approved --> executing : executor call
    executing --> executing : retry same key (max 3)
    executing --> succeeded : confirmation
    executing --> failed : validation error / retries exhausted
    succeeded --> [*]
    failed --> [*]
    rejected --> [*]
    expired --> [*]
```
<!-- /diagram:action_states -->

The write-action lifecycle shows that execution is only reachable through `Approved`, and that retries loop inside `Executing` on the same idempotency key, so one approval can never produce two bookings.

## 8. Integration Architecture
<!-- diagram:integration -->
```mermaid
%% Integration View: One edge per interface: protocol and authentication (INT-001 to INT-010)
flowchart LR
    subgraph sys["Care-Coordination Assistant"]
        host_backend["Host service"]:::container
        tool_gateway["Tool gateway"]:::container
        ehr_mcp["EHR MCP server"]:::container
        sched_mcp["Scheduling MCP server"]:::container
        actions_mcp["Write-actions MCP server"]:::container
        audit_svc["Audit service"]:::container
    end
    subgraph ext["External / enterprise"]
        idp[["Identity provider"]]:::external
        vault["Token vault"]:::infra
        claude["Claude API"]:::ai
        ehr_sys[["EHR A / EHR B"]]:::external
        sched_sys[["Scheduling systems 1-3"]]:::external
        referral_dest[["Referral destination"]]:::external
        siem[["SIEM (proposed)"]]:::external
    end
    host_backend -->|"INT-001 SSO [OIDC auth code + PKCE]"| idp
    host_backend -->|"INT-002 tool-use loop [HTTPS / API key from vault]"| claude
    tool_gateway -->|"INT-003 [MCP Streamable HTTP / OAuth 2.1]"| ehr_mcp
    tool_gateway -->|"INT-004 [MCP Streamable HTTP / OAuth 2.1]"| sched_mcp
    tool_gateway -->|"INT-005 [MCP Streamable HTTP / OAuth 2.1]"| actions_mcp
    ehr_mcp -->|"INT-006 [FHIR R4 REST (proposed) / per-user OAuth]"| ehr_sys
    sched_mcp -->|"INT-007 [vendor REST / per-user OAuth]"| sched_sys
    actions_mcp -->|"INT-007 book [vendor REST / per-user OAuth]"| sched_sys
    actions_mcp -->|"INT-008 [TBD: FHIR / HL7 / fax (OQ-3)]"| referral_dest
    ehr_mcp -->|"INT-009 token fetch [vault API / workload identity]"| vault
    audit_svc -.->|"INT-010 export [syslog/TLS]"| siem
    classDef ai fill:#6B4FBB,stroke:#4E3A8A,color:#fff
    classDef container fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef external fill:#999999,stroke:#6B6B6B,color:#fff
    classDef infra fill:#F5F5F5,stroke:#666666,color:#333
```
<!-- /diagram:integration -->

| ID | Interface | From → To | Protocol / format | AuthN / AuthZ | Pattern | Error handling | Satisfies |
|---|---|---|---|---|---|---|---|
| INT-001 | SSO | `coord_ui`/`host_backend` → `idp` | OIDC auth code + PKCE | MFA per client policy | sync, per session | re-auth on expiry | US-006 |
| INT-002 | Model calls | `host_backend` → `claude` | HTTPS / Messages API with tools | API key from vault | sync, per turn | retry 429/5xx with backoff; fallback "assistant unavailable" | NFR-001 |
| INT-003 | EHR resources | `tool_gateway` → `ehr_mcp` | MCP Streamable HTTP / JSON-RPC | user access token (OAuth 2.1, aud = server) + mTLS | sync | `is_error` results | FR-002, FR-021 |
| INT-004 | Slot search | `tool_gateway` → `sched_mcp` | MCP Streamable HTTP | as INT-003 | sync | partial results | FR-007, FR-021 |
| INT-005 | Write actions | `tool_gateway` → `actions_mcp` | MCP Streamable HTTP | as INT-003 + write scope; only after approval | sync | idempotent retry; validation errors surfaced | FR-010 to FR-013 |
| INT-006 | EHR read | `ehr_mcp` → EHR A/B | proposed: FHIR R4 REST (confirm per EHR) | per-user OAuth from vault | sync, 10 s timeout | 3 retries; 403 → access denied | FR-002, FR-020 |
| INT-007 | Scheduling read/write | `sched_mcp`, `actions_mcp` → systems 1–3 | vendor REST APIs (assumption) | per-user OAuth from vault | sync, 10 s timeout | 3 retries; per-system unavailable | FR-007, FR-010 |
| INT-008 | Referral | `actions_mcp` → referral destination | TBD: FHIR ServiceRequest / HL7 v2 / fax (PRD OQ 3) | per-user OAuth (TBD) | sync | idempotent retry | FR-011 |
| INT-009 | Token fetch | MCP servers → `vault` | vault API | workload identity of each server; per-user path policy | sync, per call | fail closed | FR-020 |
| INT-010 | Audit export | `audit_svc` → SIEM (proposed) | syslog/TLS or vendor API | service credential from vault | async | buffered, retried | NFR-006 |

## 9. Deployment Architecture
<!-- diagram:deployment -->
```mermaid
%% Deployment View: Proposed cloud-neutral deployment in the client's HIPAA-eligible environment
flowchart LR
    subgraph workstation["Coordinator workstation"]
        browser["Browser"]:::ui
    end
    subgraph dmz["Client cloud / edge subnet"]
        waf["WAF + API gateway"]:::infra
        coord_ui["Coordinator web app<br/><i>[static hosting]</i>"]:::ui
    end
    subgraph app_zone["Client cloud / private app subnet (prod)"]
        k8s["Container runtime<br/><i>[proposed: Kubernetes]</i>"]:::infra
        host_backend["Host service"]:::container
        tool_gateway["Tool gateway"]:::container
        ehr_mcp["EHR MCP server"]:::container
        sched_mcp["Scheduling MCP server"]:::container
        actions_mcp["Write-actions MCP server"]:::container
        audit_svc["Audit service"]:::container
    end
    subgraph data_zone["Client cloud / private data subnet"]
        app_db[("Session and approval store")]:::database
        audit_store[("Audit store")]:::database
        vault["Token vault"]:::infra
        obs["Observability<br/><i>[proposed: OpenTelemetry]</i>"]:::infra
    end
    subgraph clinical["Client network / clinical systems"]
        ehr_sys[["EHR A / EHR B"]]:::external
        sched_sys[["Scheduling systems 1-3"]]:::external
    end
    subgraph vendor["AI vendor (BAA)"]
        claude["Claude API"]:::ai
    end
    browser -->|"[HTTPS]"| waf
    waf --> coord_ui
    waf -->|"[HTTPS]"| host_backend
    host_backend --> tool_gateway
    tool_gateway -->|"[mTLS]"| ehr_mcp
    tool_gateway -->|"[mTLS]"| sched_mcp
    tool_gateway -->|"[mTLS]"| actions_mcp
    tool_gateway -.-> audit_svc
    tool_gateway -->|"[TLS]"| app_db
    audit_svc ==> audit_store
    ehr_mcp --> vault
    ehr_mcp -->|"[private link / VPN]"| ehr_sys
    sched_mcp -->|"[private link / VPN]"| sched_sys
    host_backend -->|"[egress proxy / TLS 1.2+]"| claude
    k8s -.->|"logs, traces, metrics"| obs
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
| dev | Build and unit test | Synthetic patients only; mocked EHR/scheduling adapters; no PHI |
| test / staging | Integration, evals, performance, pen test | Vendor sandbox systems with synthetic data; same topology as prod |
| prod | Live coordinators | Client HIPAA-eligible environment; BAA in place before go-live (NFR-001) |

All containers run as ≥ 2 stateless replicas on a container runtime (proposed: Kubernetes) in a private subnet; only the WAF/API gateway is exposed. MCP servers reach clinical systems over private connectivity (proposed: private link or site-to-site VPN). Outbound traffic to Claude goes through an egress proxy restricted to the BAA-covered endpoint. Region and cloud provider are not specified by the PRD (assumption: single US region, multi-AZ).

## 10. Security Architecture
<!-- diagram:security -->
```mermaid
%% Security and Trust Boundaries: PHI crossings, identity propagation, secrets and audit (US-006, US-007, US-009, NFR-001 to NFR-006)
flowchart LR
    subgraph untrusted["Untrusted: user device and tool-output content"]
        browser["Browser"]:::ui
        record_text>"Record / slot free text = data, never instructions"]:::note
    end
    subgraph trusted["Trusted app zone (PHI in memory, encrypted at rest)"]
        host_backend["Host service"]:::container
        tool_gateway["Tool gateway"]:::container
        ehr_mcp["EHR MCP server"]:::container
        sched_mcp["Scheduling MCP server"]:::container
        actions_mcp["Write-actions MCP server"]:::container
    end
    subgraph secrets["Secrets and audit zone"]
        idp["Identity provider"]:::infra
        vault["Token vault"]:::infra
        audit_svc["Audit service"]:::container
    end
    subgraph phi_systems["Clinical systems of record (PHI)"]
        ehr_sys[["EHR A / EHR B"]]:::external
        sched_sys[["Scheduling systems 1-3"]]:::external
    end
    subgraph vendor["AI vendor under BAA"]
        claude["Claude API"]:::ai
    end
    browser -->|"OIDC session [TLS 1.2+]"| host_backend
    browser -->|"SSO + MFA"| idp
    host_backend -->|"minimum-necessary PHI, no secrets [TLS, BAA]"| claude
    host_backend -->|"tool_use"| tool_gateway
    tool_gateway -->|"user token, read-only [OAuth 2.1 + mTLS]"| ehr_mcp
    tool_gateway -->|"user token, read [OAuth 2.1 + mTLS]"| sched_mcp
    tool_gateway -->|"approved write + idempotency key [OAuth 2.1 + mTLS]"| actions_mcp
    vault -->|"per-user token at call time"| ehr_mcp
    vault -->|"per-user token at call time"| actions_mcp
    ehr_mcp -->|"acts as signed-in user [TLS]"| ehr_sys
    actions_mcp -->|"acts as signed-in user [TLS]"| sched_sys
    record_text -.->|"sanitised, marked untrusted"| tool_gateway
    tool_gateway -.->|"every call, secrets stripped"| audit_svc
    classDef ai fill:#6B4FBB,stroke:#4E3A8A,color:#fff
    classDef container fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef external fill:#999999,stroke:#6B6B6B,color:#fff
    classDef infra fill:#F5F5F5,stroke:#666666,color:#333
    classDef note fill:#FFF2CC,stroke:#D6B656,color:#000
    classDef ui fill:#438DD5,stroke:#3C7FC0,color:#fff
    style untrusted stroke:#CC0000,stroke-width:2px,stroke-dasharray:6 3,fill:none
    style trusted stroke:#CC0000,stroke-width:2px,stroke-dasharray:6 3,fill:none
    style secrets stroke:#CC0000,stroke-width:2px,stroke-dasharray:6 3,fill:none
    style phi_systems stroke:#CC0000,stroke-width:2px,stroke-dasharray:6 3,fill:none
```
<!-- /diagram:security -->

| Concern | Design |
|---|---|
| Identity & authentication | Client IdP SSO with MFA; user access tokens audience-scoped per MCP server; MCP servers validate OAuth 2.1 tokens (FR-021) |
| Authorisation | Gateway allowlist + user scope check per call (FR-019); target systems enforce their own patient-level access as the user (US-001 negative path); write tools need write scope + approval |
| Secrets | Per-user tokens and Claude API key only in vault; fetched server-side at call time; never in prompts, tool definitions, results or logs (NFR-003); rotation schedule + emergency revoke (NFR-004) |
| Data protection | TLS 1.2+ / mTLS between services; AES-256 at rest for DB, audit store, vault (NFR-005); minimum-necessary field allowlists (NFR-002); patient summaries not persisted |
| AI-specific controls | Tool outputs trimmed and wrapped as untrusted data (FR-022, BR-005); writes only through approval bound to params hash; call cap; no server-side tools on PHI; injection test cases in eval set (US-009) |
| Audit | Every call, denial, approval and rejection; hash-chained append-only store; access restricted to compliance role; export to SIEM |
| Compliance | HIPAA; BAA with every PHI vendor including the Claude route (NFR-001); access logs for HIPAA accounting |

## 11. Observability and Operations
| Signal | What | Where | Alert when |
|---|---|---|---|
| Traces | One trace per task across host, gateway, MCP servers (correlation id shared with audit) | proposed: OpenTelemetry backend (PHI-scrubbed) | — |
| Metrics | Tool latency p95 per system, error/timeout rate per system, retries, call-cap hits, approval wait time, reject rate | metrics backend | `find_slots` p95 > 5 s for 15 min; any system error rate > 10%; call-cap hits spike |
| LLM cost | Model id, prompt/Skill version, input/output/cached tokens, cost per task | metrics + `TOOL_CALL` | daily cost above budget |
| Security | Auth failures, 403 rates, token refresh failures, policy denials | SIEM | unusual denial spikes; any secret-pattern match in logs |
| Audit health | Audit outbox lag, hash-chain verification | audit service | lag > 1 min; chain break |

Runbooks: source system down (disable adapter via `CONNECTED_SYSTEM`, coordinators informed); token exposure (revoke + rotate, NFR-004); Claude unavailable (app shows degraded mode; coordinators use native systems).

## 12. NFR Realisation
| NFR ID | Target | How the architecture meets it | How it will be verified |
|---|---|---|---|
| NFR-001 | BAA for all PHI vendors | BAA-covered Claude route (AD-010); hosting in client environment | Contract checklist as go-live gate |
| NFR-002 | Minimum necessary | Field allowlists in `ehr_mcp`/`sched_mcp`; `tool_gateway` sanitiser | Contract tests on tool outputs; privacy review |
| NFR-003 | 0 credentials exposed | `vault` only; tokens used inside MCP servers; log scrubbing | Secret scanning of logs/transcripts; pen test |
| NFR-004 | Token rotation | Vault rotation policy; revoke endpoint in runbook | Rotation drill |
| NFR-005 | TLS 1.2+, AES-256 | mTLS mesh; encrypted stores | Config scan; pen test |
| NFR-006 | 100% audited, tamper-evident | Gateway emits per call via outbox; `audit_svc` hash chain | Reconcile `TOOL_CALL` vs `AUDIT_RECORD` daily; chain verification job |
| NFR-007 | p95 ≤ 5 s / ≤ 3 s | Parallel fan-out (AD-007); prompt caching; keep-alive connections | Load test with vendor sandboxes |
| NFR-008 | Cap; ≤ 3 retries | Executor counters in `app_db` | Fault-injection tests |
| NFR-009 | 99.5% working hours | ≥ 2 replicas, multi-AZ, managed DB failover; partial-result degradation | Availability SLO dashboard |
| NFR-010 | New system ≤ 2 weeks | Adapter interface + registry; no host/Skill change (FR-025) | Time the first new-system onboarding |
| NFR-011 | WCAG 2.1 AA | UI component library + audits | Accessibility audit |

## 13. Resilience and Failure Modes
| Failure | Detection | Response | Data impact |
|---|---|---|---|
| One scheduling system slow/down | per-system timeout / 5xx | 3 retries with backoff, then partial results + unavailable list | none |
| EHR unavailable | timeout / 5xx | Return available EHR with explicit gap; summary marks missing data | none |
| Claude API error / 429 | HTTP status | retry with backoff; then "assistant unavailable", task state kept | none; tasks resumable |
| Write call timeout after approval | executor timeout | retry same idempotency key; receipt returns original result | no duplicate (BR-006) |
| Gateway/host pod restart mid-approval | health checks | pending action persisted in `app_db`; resume on approval | none |
| Vault unavailable | token fetch error | fail closed with clear message; no fallback credential | none; calls blocked |
| Audit service down | outbox lag alert | outbox buffers; if outbox write fails, the tool call is refused (no unaudited PHI access) | none |
| Model loop runaway | call-cap counter | stop with message (FR-018) | none |
| Prompt injection in record text | eval + approval gate | text treated as data; any write still needs approval | none |

## 14. Implementation Guidance
### 14.1 Build sequence
| Phase | Scope (components / FRs) | Exit criteria |
|---|---|---|
| 1 Walking skeleton | `coord_ui`, `host_backend`, `tool_gateway` (cap, policy, audit), `ehr_mcp` with EHR A only, `vault`, `audit_svc`; FR-001, FR-002, FR-019 to FR-023 | Coordinator reads one patient summary as themselves, fully audited, on synthetic data |
| 2 Discharge Skill | Skill repo + loader, EHR B adapter, diff; FR-003 to FR-006 | Skill eval set passes; differences flagged |
| 3 Slot search | `sched_mcp` with three adapters; FR-007 to FR-009, FR-016 to FR-018 | p95 ≤ 5 s in load test; partial-result test passes |
| 4 Write actions | `actions_mcp`, approval flow, idempotency; FR-010 to FR-013 | Duplicate-retry and reject/timeout tests pass; security review |
| 5 Hardening | audit search (FR-024), SIEM, injection evals (US-009), pen test, WCAG, BAA gate | Go-live checklist signed off |

### 14.2 Engineering notes
- Tool definitions (FR-014) live with each MCP server, reviewed like API contracts; include "when not to use".
- Model id, prices, call cap, timeouts, approval expiry are configuration, not code. Version the Skill and prompts; record versions in `COORD_TASK`/`TOOL_CALL`.
- Wrap all tool results as untrusted data blocks before returning to Claude; never echo tokens or headers.
- Idempotency key = gateway-minted UUID tied to `PENDING_ACTION.params_hash`.
- Audit events via transactional outbox in the gateway so no call is executed without its audit record.
- The Mermaid sources in `diagrams/*.mmd` are the code-adjacent copies of every diagram; keep them in the repo next to the code they describe. Edit `diagrams/diagrams.spec.json` and rebuild rather than editing the `.drawio` or `.mmd` files.

## 15. Risks, Assumptions and Open Questions
### 15.1 Architecture risks
| ID | Risk | Impact | Likelihood | Mitigation |
|---|---|---|---|---|
| AR-001 | A source system lacks per-user OAuth | H | M | Confirm in phase 0 (OQ 4); acceptable delegated alternative agreed with security; never shared admin keys |
| AR-002 | Wrong patient matched across EHRs | H | M | No silent merge (AD-008); show identifiers in approvals; EMPI decision (OQ 6) |
| AR-003 | Approval fatigue / rubber-stamping | M | M | Concise prompts showing patient, provider, time, system; audit sampling |
| AR-004 | Gateway is a single critical path | M | L | Stateless replicas; persisted state; strong test coverage |
| AR-005 | Referral integration format unknown | M | H | Isolate in `actions_mcp` adapter; phase 4 depends on OQ 3 |
| AR-006 | PHI leakage via traces/logs | H | L | PHI-scrubbed telemetry; payloads only in audit store with restricted access |

### 15.2 Assumptions
- Container runtime (Kubernetes), PostgreSQL, HashiCorp Vault, React, OpenTelemetry, WORM audit storage, FHIR R4 for EHRs, SIEM export: all **proposed**, not stated in the PRD.
- Patient summaries are not persisted beyond the session.
- Deployment in a single US region, multi-AZ, inside the client's HIPAA-eligible environment.
- The approver uses the same coordinator app (PRD OQ 2 may change this).
- Audit retention of ≥ 6 years until compliance answers PRD OQ 5.
- Write tools are packaged as a third MCP server (AD-002) rather than in-host client tools.

### 15.3 Open questions
| # | Question | Blocks | Owner |
|---|---|---|---|
| OQ-1 (PRD 4) | Do all five systems support per-user OAuth 2.1? If not, what delegated identity is acceptable? | AD-004, INT-006/007 | Client IT / security |
| OQ-2 (PRD 3) | Referral destination and format (FHIR, HL7 v2, fax)? | `actions_mcp`, INT-008, phase 4 | Client IT |
| OQ-3 (PRD 2) | Who approves: same coordinator, supervisor, clinician for referrals? | Approval routing, `PENDING_ACTION` model | Clinical operations |
| OQ-4 (PRD 6) | Cross-EHR patient matching key (MRN, EMPI)? | AD-008 | Client IT |
| OQ-5 (PRD 5) | Audit retention period and who may query? | `audit_store` sizing, access model | Compliance |
| OQ-6 (PRD 8) | Discharge Skill content and owner; change-control process? | `skill_repo` governance | Clinical lead |
| OQ-7 (new) | Which Claude deployment route is BAA-covered for this client, and does it offer zero data retention? | AD-010, go-live | Engagement lead / legal |
| OQ-8 (new) | What is the approval expiry timeout? | `action_states` | Clinical operations |
| OQ-9 (new) | What tool-call cap per task is acceptable? | FR-018 configuration | Product owner |
| OQ-10 (new) | Retention for task/session data containing PHI? | `app_db` | Compliance |
| OQ-11 (new) | Hosting platform / cloud provider for the client environment? | Deployment view | Client IT |

## 16. Traceability Matrix
| Requirement | Components (ids) | Diagrams | Decisions |
|---|---|---|---|
| FR-001 | `host_backend` | containers, orchestration | AD-001 |
| FR-002 | `ehr_mcp` | containers, seq_discharge | AD-002 |
| FR-003 | `ehr_mcp` | seq_discharge | AD-008 |
| FR-004 | `ehr_mcp` | seq_discharge | AD-008 |
| FR-005 | `host_backend`, `skill_repo` | orchestration, seq_discharge | AD-001 |
| FR-006 | `host_backend`, `claude` | seq_discharge | — |
| FR-007 | `sched_mcp` | seq_find_slots, integration | AD-007 |
| FR-008 | `sched_mcp` | seq_find_slots | — |
| FR-009 | `sched_mcp` | seq_find_slots | AD-007 |
| FR-010 | `actions_mcp` | seq_book, action_states | AD-002 |
| FR-011 | `actions_mcp` | seq_book, integration | AD-002 |
| FR-012 | `tool_gateway`, `coord_ui`, `app_db` | orchestration, seq_book, action_states | AD-005 |
| FR-013 | `tool_gateway`, `actions_mcp` | seq_book, action_states, data_model | AD-006 |
| FR-014 | `ehr_mcp`, `sched_mcp`, `actions_mcp` | containers | — |
| FR-015 | `ehr_mcp`, `sched_mcp`, `actions_mcp` | containers, security | AD-002 |
| FR-016 | `tool_gateway`, `sched_mcp` | seq_find_slots | AD-003, AD-007 |
| FR-017 | `tool_gateway`, `actions_mcp` | orchestration, seq_book | AD-003 |
| FR-018 | `tool_gateway`, `app_db` | orchestration | AD-003 |
| FR-019 | `tool_gateway` | orchestration, seq_auth | AD-003 |
| FR-020 | `ehr_mcp`, `sched_mcp`, `actions_mcp`, `vault` | seq_auth, security | AD-004 |
| FR-021 | MCP servers, `idp` | seq_auth, integration | AD-004 |
| FR-022 | `tool_gateway` | orchestration, security | AD-003 |
| FR-023 | `tool_gateway`, `audit_svc`, `audit_store` | all sequences, data_model | AD-009 |
| FR-024 | `audit_svc` | data_model | AD-009 |
| FR-025 | MCP servers | containers, integration | AD-001 |
| NFR-001 | `claude`, deployment | deployment, security | AD-010 |
| NFR-002 | MCP servers, `tool_gateway` | security | AD-003 |
| NFR-003, NFR-004 | `vault` | security | AD-004 |
| NFR-005 | all stores, all hops | deployment, security | — |
| NFR-006 | `audit_svc`, `audit_store` | data_model, security | AD-009 |
| NFR-007 | `sched_mcp`, `ehr_mcp`, `host_backend` | seq_find_slots | AD-007, AD-010 |
| NFR-008 | `tool_gateway` | orchestration | AD-003 |
| NFR-009 | all containers | deployment | — |
| NFR-010 | MCP servers | integration, data_model | AD-001 |
| NFR-011 | `coord_ui` | — | — |
| BR-001 to BR-007 | `tool_gateway`, MCP servers, `vault` | orchestration, action_states, security | AD-002 to AD-006 |

## Appendix A: Diagram Index
| Page | Diagram | Type | Mermaid file |
|---|---|---|---|
| 1 | System Context | graph | `diagrams/01-context.mmd` |
| 2 | Container Architecture | graph | `diagrams/02-containers.mmd` |
| 3 | Tool-Use Orchestration and Approval Gates | graph | `diagrams/03-orchestration.mmd` |
| 4 | Sequence: discharge summary from both EHRs | sequence | `diagrams/04-seq_discharge.mmd` |
| 5 | Sequence: find slots with partial failure | sequence | `diagrams/05-seq_find_slots.mmd` |
| 6 | Sequence: approved booking or referral | sequence | `diagrams/06-seq_book.mmd` |
| 7 | Sequence: per-user identity and denials | sequence | `diagrams/07-seq_auth.mmd` |
| 8 | Write Action Lifecycle | state | `diagrams/08-action_states.mmd` |
| 9 | Logical Data Model | er | `diagrams/09-data_model.mmd` |
| 10 | Integration View | graph | `diagrams/10-integration.mmd` |
| 11 | Deployment View | graph | `diagrams/11-deployment.mmd` |
| 12 | Security and Trust Boundaries | graph | `diagrams/12-security.mmd` |

## Appendix B: Glossary
| Term | Definition |
|---|---|
| MCP host / server | App that runs the model and MCP clients / wrapper exposing one domain's systems as tools and resources |
| Tool gateway | Host-side enforcement point for every tool call: cap, policy, approval, execution, sanitising, audit |
| Pending action | A proposed write saved with its parameters hash and idempotency key until approved, rejected or expired |
| Idempotency key | Unique key that makes a retried write return the original result |
| Hash chain | Each audit record includes the hash of the previous one, so edits or deletions are detectable |
| PHI / BAA | Protected health information / business associate agreement |
| EMPI | Enterprise master patient index |
