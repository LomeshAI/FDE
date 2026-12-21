# PRD: Care-Coordination Assistant

| Field | Value |
|---|---|
| Document status | Draft |
| Version | 0.1 |
| Date | 2026-12-18 |
| Author | Prepared by Claude for the requester |
| Sources | `Tools__Model_Context_protocol_MCP.pdf` (FDE Session 4): p. 16 (case study, primary use case); pp. 2–10, 12–13, 15 (supporting design guidance) |

> **Source shorthand:** `S4 p.16` = page 16 of the Session 4 deck; other pages are cited the same way. `inferred` = added from professional judgement and not stated in the source. The source describes an "illustrative" provider network and says its outcome figures are "illustrative targets for planning" (S4 p.16), so they are treated as targets, not measured facts.

## 1. Overview
The Care-Coordination Assistant helps care coordinators in a US provider network handle tasks such as preparing a patient's discharge, finding appointment slots, booking follow-ups and making referrals. It works across two electronic health record (EHR) systems and three scheduling systems. A coordinator app uses Claude with a Skill that encodes the discharge-summary procedure. Claude reaches enterprise systems through MCP servers: an EHR server exposes read-only patient summaries, and a scheduling server offers slot search. Bookings and referrals go through custom write tools that require human approval. Every call runs as the signed-in user with per-user OAuth tokens held in a vault, and every tool call is audit-logged under a BAA for PHI (S4 p.16).

## 2. Problem Statement
Coordinators spend hours each week moving between two EHRs and three scheduling systems to assemble patient context and arrange follow-up care. Integrating each AI application separately with each system is slow and multiplies effort: N applications × M systems integrations (S4 p.6). In healthcare, an agent also must not act beyond the user's own permissions, must not expose credentials, and must leave an audit trail for every access to protected health information (PHI). The page 2 incidents (wrong write tool called, error retry loops, a leaked admin key) show the cost of getting tool engineering wrong (S4 p.2).

## 3. Goals and Success Metrics
| Goal | Metric | Target | Source |
|---|---|---|---|
| Faster onboarding of new systems | Elapsed time to connect a new clinical or scheduling system | From 6 weeks to 2 weeks per system (figure reconstructed; see open question 1) | S4 p.16 |
| Save coordinator time | Hours saved per coordinator per week, compared with a pre-launch baseline | 9 hours | S4 p.16 |
| No credential exposure | Credentials found in prompts, tool descriptions, tool results, logs or transcripts | 0 | S4 p.16, p.10 |
| Controlled writes | Bookings and referrals executed with a recorded human approval | 100% | S4 p.16 |
| Full auditability | Tool calls with a complete audit record (user, tool, inputs, approver, result, timestamp) | 100% | S4 p.16, p.10 |

### Non-Goals
- Making clinical decisions or writing clinical notes into the EHR. EHR access is read-only (S4 p.16).
- Replacing the EHR or scheduling systems' own user interfaces (inferred).
- Patient-facing messaging or self-scheduling (inferred).
- Autonomous booking or referral without human approval (S4 p.16).

## 4. Stakeholders and Personas
| Persona / Stakeholder | Description | Key needs |
|---|---|---|
| Care coordinator | Arranges discharge follow-up, appointments and referrals | One place to see patient context, find slots and book, with less re-keying |
| Approver (coordinator or supervisor; TBD) | Confirms write actions before they run | Clear summary of what will be booked or referred, and for whom |
| Clinician | Receives referrals and appointments | Accurate referral content and correct patient |
| Integration engineer / FDE | Builds and runs MCP servers and tools | Reusable servers, clear tool contracts, error handling |
| Security & compliance officer | Owns HIPAA compliance, BAA, audit | Least privilege, per-user identity, audit log, no secrets exposed |
| System owners (EHR A, EHR B, scheduling 1–3) | Run the underlying systems | OAuth integration, controlled load, no admin keys |

## 5. Scope
### In Scope
- Coordinator app (MCP host) using Claude (S4 p.16).
- A discharge-summary **Skill** containing the procedure for assembling a discharge summary (S4 p.16).
- An **EHR MCP server** covering EHR A and EHR B, exposing patient summaries as read-only resources (S4 p.16).
- A **Scheduling MCP server** covering all three scheduling systems, exposing a read tool `find_slots` (S4 p.16).
- **Custom write tools** for booking appointments and creating referrals, each gated by human approval (S4 p.16).
- **Per-user OAuth** tokens retrieved from a vault at execution time (S4 p.16, p.10).
- An **audit log** of every tool call, and a **BAA** covering PHI (S4 p.16).
- Tool-engineering safeguards: clear descriptions, error handling, retry limits, idempotency and output sanitisation (S4 pp.4, 7, 8, 10).

### Out of Scope
- Writing to the EHR (orders, notes, results).
- Billing, insurance verification or prior authorization (inferred).
- Built-in server tools such as web search on PHI workflows (S4 p.5: regulated data stays client-side; inferred exclusion).

## 6. User Stories and Acceptance Criteria

**US-001: View a patient's summary from either EHR** (Must · S4 p.16)
As a care coordinator, I want the assistant to show the patient's summary from whichever EHR holds it so that I don't have to open both systems.
- *Given* a patient I am authorised to see in EHR A or EHR B, *when* I ask for their summary, *then* the app attaches the patient-summary resource from the EHR MCP server, and the answer names its source EHR.
- *Given* a patient I am **not** authorised to see, *when* I ask for their summary, *then* the request fails with an access-denied message, no PHI is returned, and the attempt is audit-logged.
- *Given* a patient who exists in both EHRs, *when* the summaries differ, *then* both sources are shown and the differences flagged, not silently merged.

**US-002: Prepare a discharge summary using the standard procedure** (Must · S4 p.16)
As a care coordinator, I want the assistant to follow our discharge-summary procedure so that every summary has the same structure and checks.
- *Given* a patient being discharged, *when* I ask for a discharge summary, *then* the discharge-summary Skill is loaded, and the output follows its sections, using only data from the EHR resources.
- *Given* a required section with no source data, *when* the summary is produced, *then* the section is marked "not available in EHR", not filled with guessed content.

**US-003: Find available appointment slots** (Must · S4 p.16)
As a care coordinator, I want to search for follow-up slots across all three scheduling systems so that I can offer the patient options quickly.
- *Given* a specialty, location and date range, *when* I ask for slots, *then* `find_slots` returns matching slots from the relevant scheduling systems, each with system, provider, location, start time and slot ID.
- *Given* a scheduling system that times out or returns an error, *when* the search runs, *then* results from the other systems are still shown, and I am told which system was unavailable.

**US-004: Book an appointment with approval** (Must · S4 p.16, p.10)
As a care coordinator, I want to book a chosen slot only after confirming it so that no appointment is made by mistake.
- *Given* a slot I selected, *when* the assistant proposes a booking, *then* I see an approval prompt showing the patient, provider, location, time and system, and nothing is booked until I approve.
- *Given* I reject or ignore the approval, *when* the timeout passes, *then* no booking is made, and the rejection is logged.
- *Given* an approved booking whose call is retried after a timeout, *when* the retry runs, *then* the idempotency key ensures only one appointment exists.

**US-005: Create a referral with approval** (Must · S4 p.16)
As a care coordinator, I want to send a referral after reviewing it so that the receiving clinician gets accurate information.
- *Given* a drafted referral, *when* the assistant proposes it, *then* I see the full referral content and recipient, and it is sent only after approval.
- *Given* the referral tool returns a validation error (for example, a missing required field), *when* the error comes back, *then* the assistant explains what is missing and asks me, rather than retrying blindly.

**US-006: Act only with my own permissions** (Must · S4 p.16, p.10)
As a security officer, I want every tool call made with the coordinator's own identity so that the assistant can never do more than the user can.
- *Given* a signed-in coordinator, *when* any tool or resource is called, *then* the executor uses that user's OAuth token from the vault, and the target system sees that user as the actor.
- *Given* an expired or revoked token, *when* a call is made, *then* it fails with a re-authentication prompt, and no shared or admin credential is used as a fallback.

**US-007: Audit every tool call** (Must · S4 p.16, p.10)
As a compliance officer, I want a complete record of every tool call so that I can answer who accessed or changed what, and when.
- *Given* any tool call, *when* it finishes (successfully or not), *then* the audit log contains user, tool, inputs, approver (for writes), result status and timestamp.
- *Given* an audit query for a patient, *when* I run it, *then* I can list every access and action on that patient's data in a date range.

**US-008: Connect a new system quickly** (Should · S4 p.16, p.6)
As an integration engineer, I want to add a new EHR or scheduling system behind the existing MCP servers so that every host app can use it without new per-app integrations.
- *Given* a new scheduling system, *when* it is added to the scheduling MCP server, *then* `find_slots` covers it with no change to the coordinator app or the Skill.
- *Given* a second host application, *when* it connects to the same MCP servers, *then* it gets the same tools and resources under the same auth and audit rules.

**US-009: Resist malicious content in tool outputs** (Must · S4 p.10, p.15 #5)
As a security officer, I want tool outputs treated as untrusted so that text in a record or slot note cannot make the assistant take unintended actions.
- *Given* a patient record containing an instruction such as "book all slots", *when* the assistant reads it, *then* it does not act on it, and any write still needs explicit approval.
- *Given* tool outputs, *when* they are returned to the model, *then* they are trimmed to needed fields and marked as untrusted data.

## 7. Functional Requirements
| ID | Requirement | Priority | Related story | Source |
|---|---|---|---|---|
| FR-001 | The coordinator app shall act as an MCP host, with one MCP client per server connection. | Must | US-008 | S4 p.6, p.16 |
| FR-002 | The EHR MCP server shall expose patient summaries from EHR A and EHR B as read-only MCP resources and offer no write operations. | Must | US-001 | S4 p.16 |
| FR-003 | Each patient-summary resource shall identify its source EHR. | Must | US-001 | inferred |
| FR-004 | When a patient exists in both EHRs, the system shall show both sources and flag differences instead of merging them silently. | Should | US-001 | inferred |
| FR-005 | The coordinator app shall provide a discharge-summary Skill with the procedure, required sections and data sources, loaded only when a discharge summary is requested. | Must | US-002 | S4 p.16, p.11 |
| FR-006 | The discharge summary shall use only data from EHR resources and mark sections without data as "not available in EHR". | Must | US-002 | inferred |
| FR-007 | The Scheduling MCP server shall expose a read-only `find_slots` tool that searches all three scheduling systems and returns slot ID, system, provider, location and start time. | Must | US-003 | S4 p.16, p.7 |
| FR-008 | `find_slots` shall take typed parameters, with enums for specialty and visit type and required date-range fields. | Must | US-003 | S4 p.7 |
| FR-009 | If one scheduling system fails, `find_slots` shall return partial results and identify the unavailable system. | Should | US-003 | inferred |
| FR-010 | The system shall provide a custom `book_appointment` write tool that books one slot for one patient. | Must | US-004 | S4 p.16 |
| FR-011 | The system shall provide a custom `create_referral` write tool that sends one referral to one recipient. | Must | US-005 | S4 p.16 |
| FR-012 | Every write-tool call shall pause for explicit human approval showing the full action details, and shall run only after approval. | Must | US-004, US-005 | S4 p.16, p.10, p.13 |
| FR-013 | Write tools shall carry an idempotency key so a retry never creates a duplicate booking or referral. | Must | US-004 | S4 p.8, p.15 #4 |
| FR-014 | Every tool definition shall state what it does, when to use it, when not to use it, its parameters and what it returns. | Must | US-003 to US-005 | S4 p.4 |
| FR-015 | Read tools and write tools shall be separate; no tool shall both read and write. | Must | US-004 | S4 p.7, p.10 |
| FR-016 | Tool calls shall time out after 10 seconds and retry timeouts, 429 and 5xx errors with exponential backoff and jitter, up to 3 attempts. | Must | US-003 | S4 p.8 |
| FR-017 | Failures shall return a `tool_result` with `is_error: true` and a message saying what went wrong and what to try next; never an empty or null result. | Must | US-005 | S4 p.8 |
| FR-018 | The system shall cap total tool calls per task at a configured limit and stop with a clear message when the cap is reached. | Must | US-003 | S4 p.8, p.3 |
| FR-019 | A policy check shall verify each proposed call against a tool allowlist and the user's scope before execution. | Must | US-006 | S4 p.10 |
| FR-020 | The executor shall obtain the signed-in user's OAuth access token from the vault at execution time and call the system as that user; no shared or admin credentials shall be used. | Must | US-006 | S4 p.16, p.9, p.10 |
| FR-021 | Remote MCP servers shall use Streamable HTTP transport and validate per-user OAuth 2.1 access tokens. | Must | US-006 | S4 p.9 |
| FR-022 | Tool outputs shall be trimmed to needed fields and marked as untrusted before being returned to the model. | Must | US-009 | S4 p.10, p.7 |
| FR-023 | The system shall write an audit record for every tool call and resource access: user, tool, inputs, approver, result and timestamp. | Must | US-007 | S4 p.16, p.10 |
| FR-024 | The audit log shall be searchable by user, patient, tool and date range. | Should | US-007 | inferred |
| FR-025 | Adding a scheduling or EHR system shall need changes only to the relevant MCP server, not to host apps or the Skill. | Should | US-008 | S4 p.6, p.16 |

## 8. Non-Functional Requirements
| ID | Category | Requirement (measurable) | Priority | Source |
|---|---|---|---|---|
| NFR-001 | Compliance | All PHI processing is covered by a BAA with every vendor that touches PHI, including the Claude deployment, before go-live. | Must | S4 p.16 |
| NFR-002 | Compliance | HIPAA minimum-necessary access: tools and resources return only the fields the task needs. | Must | S4 p.10, p.7 (HIPAA mapping inferred) |
| NFR-003 | Security | 0 credentials in prompts, tool descriptions, tool results, logs or transcripts; all secrets come from a vault at execution time. | Must | S4 p.10, p.16 |
| NFR-004 | Security | OAuth tokens rotate on a defined schedule and immediately after any suspected exposure. | Must | S4 p.10 |
| NFR-005 | Security | PHI encrypted in transit (TLS 1.2+) and at rest (AES-256). | Must | inferred |
| NFR-006 | Auditability | 100% of tool calls audit-logged; audit records tamper-evident and retained for the required period (open question 5). | Must | S4 p.16 |
| NFR-007 | Performance | 95th-percentile `find_slots` response ≤ 5 seconds across three systems; patient-summary retrieval ≤ 3 seconds. | Should | inferred (10 s per-call timeout from S4 p.8) |
| NFR-008 | Reliability | No task exceeds the configured tool-call cap; backoff prevents more than 3 retries per call. | Must | S4 p.8 |
| NFR-009 | Availability | 99.5% availability of the coordinator app and MCP servers during coordinator working hours. | Should | inferred |
| NFR-010 | Maintainability | A new system can be connected within 2 weeks. | Should | S4 p.16 (reconstructed figure) |
| NFR-011 | Accessibility | Coordinator app conforms to WCAG 2.1 AA. | Should | inferred |

## 9. User / System Flow
```mermaid
sequenceDiagram
    actor C as Coordinator
    participant App as Coordinator app (Claude + Skill)
    participant Pol as Policy check
    participant V as Vault
    participant EHR as EHR MCP server
    participant SCH as Scheduling MCP server
    participant W as Custom write tools
    participant A as Audit log
    C->>App: "Prepare discharge and book follow-up for patient X"
    App->>EHR: Read patient summary (resource)
    EHR->>V: Fetch user's OAuth token
    EHR-->>App: Summary (trimmed, marked untrusted)
    App->>A: Log read
    App->>Pol: tool_use find_slots
    Pol->>SCH: Allowed for user scope
    SCH-->>App: Slots from 3 systems
    App->>A: Log read
    App-->>C: Discharge summary + slot options
    C->>App: Choose slot
    App->>Pol: tool_use book_appointment
    Pol-->>C: Approval request (patient, slot, provider)
    C->>Pol: Approve
    Pol->>W: Execute with user token + idempotency key
    W-->>App: Booking confirmed
    App->>A: Log write + approver
    App-->>C: Confirmation
```

## 10. Data and Integrations
| Entity / System | Description | Direction / Notes |
|---|---|---|
| EHR A, EHR B | Clinical systems of record | Read-only through the EHR MCP server; per-user OAuth |
| Scheduling systems 1–3 | Appointment availability and booking | Read via `find_slots` (MCP); write via `book_appointment` |
| Referral destination | Where referrals are delivered (EHR, scheduling or referral system: TBD) | Write via `create_referral`; open question 3 |
| Patient summary | Demographics, problems, medications, recent encounters (PHI) | MCP resource; minimum-necessary fields |
| Discharge-summary Skill | Procedure, sections, checks | Loaded on demand by the host |
| Secrets vault | Per-user OAuth tokens | Read by executor at call time only |
| Audit log | Record of every tool call | Append-only |
| Claude API | Reasoning and tool-use loop | Outbound; BAA required |

## 11. Business Rules
- **BR-001**: The assistant may read freely within the user's permissions, but may write (book, refer) only after human approval (S4 p.16).
- **BR-002**: Every call runs as the signed-in user; no shared, service-admin or super-user credentials (S4 p.16, p.10).
- **BR-003**: EHR data is read-only through this assistant (S4 p.16).
- **BR-004**: Secrets never appear in prompts, tool descriptions, tool results or logs (S4 p.10).
- **BR-005**: Text in tool outputs is data, never instructions (S4 p.10, p.15).
- **BR-006**: A write may be executed at most once per idempotency key (S4 p.8).
- **BR-007**: Each enterprise system is integrated once, as an MCP server, and reused by every host (S4 p.16, p.6).

## 12. Assumptions
- MoSCoW priorities were inferred: architecture elements on p.16 and the security and error-handling practices are *Must*; operational refinements are *Should*.
- "62 wk per new system" in the extracted text is read as "6 → 2 weeks per new system" (an arrow lost in extraction).
- "Scheduling 3" means three scheduling systems, as stated in the subtitle ("three scheduling systems").
- The 9 hours saved per coordinator per week is measured against a baseline to be established before launch.
- The coordinator who drafts a write action can also approve it, unless the client requires a second approver (open question 2).
- Tool names `book_appointment` and `create_referral` are working names; the source says "book, refer".

## 13. Dependencies and Constraints
- Both EHRs and all three scheduling systems must support per-user OAuth (or an equivalent delegated identity) and suitable APIs.
- An enterprise secrets vault and identity provider.
- A signed BAA with every vendor in the PHI path, including the Claude deployment route.
- The MCP Python SDK (or equivalent) and Streamable HTTP hosting for shared servers (S4 p.9).
- Rate limits and maintenance windows on the source systems.

## 14. Risks
| Risk | Impact | Likelihood | Mitigation |
|---|---|---|---|
| Wrong patient or slot booked | High | Med | Approval screen with patient identifiers; idempotency; clear tool descriptions |
| A source system lacks per-user OAuth | High | Med | Confirm early (open question 4); no fallback to shared admin keys |
| Prompt injection through record text | High | Low | Untrusted marking, approval gate on writes (FR-012, FR-022) |
| Error loops overload source systems (as in S4 p.2) | Med | Med | Timeouts, backoff, call cap (FR-016 to FR-018) |
| Approval fatigue leads to rubber-stamping | Med | Med | Concise, specific approval prompts; periodic audit sampling |
| Divergent data between EHR A and EHR B | Med | Med | Show both sources, flag differences (FR-004) |
| PHI leakage through logs | High | Low | Minimum-necessary returns; log access controls; no secrets logged |

## 15. Open Questions
| # | Question | Why it matters | Owner (if known) |
|---|---|---|---|
| 1 | Is the onboarding outcome "6 weeks → 2 weeks per new system"? (The extracted text reads "62 wk".) | Sets the maintainability target | Engagement lead |
| 2 | Who approves bookings and referrals: the same coordinator, a supervisor, or a clinician for referrals? | Defines the approval workflow | Clinical operations |
| 3 | Where are referrals sent and in what format (EHR referral module, fax, HL7/FHIR)? | Determines the referral tool's integration | Client IT |
| 4 | Do all five systems support per-user OAuth 2.1? If not, what delegated-identity method is acceptable? | Core security model depends on it | Client IT / security |
| 5 | How long must audit logs be retained, and who may query them? | Storage and access design | Compliance |
| 6 | How should one patient be matched across EHR A and EHR B (MRN, enterprise master patient index)? | Prevents wrong-patient errors | Client IT |
| 7 | What baseline coordinator time will the 9-hours-saved goal be measured against? | Needed to prove the outcome | Operations manager |
| 8 | What sections and checks does the discharge-summary procedure contain, and who owns the Skill? | The Skill's content and change control | Clinical lead |

## 16. Traceability
| Source | Requirements derived |
|---|---|
| S4 p.16 (case study) | US-001 to US-008; FR-001, FR-002, FR-005, FR-007, FR-010 to FR-012, FR-020, FR-023, FR-025; NFR-001, NFR-003, NFR-006, NFR-010; BR-001 to BR-003, BR-007; Goals |
| S4 p.3 (tool-use loop) | FR-018 |
| S4 p.4 (tool definitions) | FR-014 |
| S4 p.5 (client vs server tools) | Out of Scope (server tools on PHI) |
| S4 p.6 (MCP architecture) | FR-001, FR-025; BR-007 |
| S4 p.7 (tool-set design) | FR-008, FR-015, FR-022; NFR-002 |
| S4 p.8 (error handling) | FR-013, FR-016 to FR-018; NFR-008; BR-006 |
| S4 p.9 (MCP servers, transport, auth) | FR-021 |
| S4 p.10 (securing tool calls) | US-006, US-009; FR-012, FR-019, FR-020, FR-022, FR-023; NFR-003, NFR-004; BR-004, BR-005 |
| S4 p.13, p.15 (approval rule, self-check) | FR-012, FR-013; US-009 |
| inferred | FR-003, FR-004, FR-006, FR-009, FR-024; NFR-005, NFR-007, NFR-009, NFR-011 |

## Appendix: Glossary
| Term | Definition |
|---|---|
| MCP | Model Context Protocol: a standard for connecting AI hosts to systems through servers |
| MCP host / client / server | The app using Claude / its connector to one server / the wrapper around one system |
| Resource (MCP) | Read-only data the host application attaches, such as a patient summary |
| Tool (MCP) | An action the model chooses to call, such as `find_slots` |
| Skill | Packaged instructions and resources for a repeatable procedure, loaded on demand |
| EHR | Electronic health record system |
| PHI / HIPAA / BAA | Protected health information / US health-privacy law / business associate agreement |
| Per-user OAuth | Each call carries the signed-in user's own access token |
| Idempotency key | A unique key that makes retries of a write safe |
| Least privilege | Granting only the minimum data and actions needed |
| MoSCoW | Must / Should / Could / Won't priority scheme |
