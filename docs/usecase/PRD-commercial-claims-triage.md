# PRD: Commercial Claims Triage

| Field | Value |
|---|---|
| Document status | Draft |
| Version | 0.1 |
| Date | 2026-12-18 |
| Author | Prepared by Claude for the requester |
| Sources | `Agents_Workflows__Multi-Agent_Systems.pdf` (FDE Session 5): p. 16 (case study, primary use case); pp. 2–13, 15 (supporting design guidance) |

> **Source shorthand:** `S5 p.16` = page 16 of the Session 5 deck; other pages are cited the same way. `inferred` = added from professional judgement and not stated in the source. The source describes an "illustrative" US insurance carrier and marks its outcomes "(illustrative)", so the figures are treated as targets, not measured results.

## 1. Overview
The Commercial Claims Triage system speeds up handling of new commercial insurance claims at a US carrier with high claim volume, legacy systems and regulatory review. A legacy adapter brings each new claim in, and a router classifies it as simple or complex. Simple claims go through a fixed, low-cost workflow: extract the data, check coverage, draft the outcome. Complex claims go to an orchestrator that hands parallel specialist work to four workers: documents, coverage, fraud signals and drafting. An adjuster approves every payout or denial. The system is built on LangGraph, with checkpoints, iteration caps, full traces and a fallback to the manual queue (S5 p.16).

## 2. Problem Statement
Triage of commercial claims currently takes about two days per claim (S5 p.16, reconstructed figure), and adjusters spend time on routine claims that follow predictable steps. Using agents for every claim would add cost, latency and opacity without adding accuracy, as the returns-processing example on S5 p.2 shows. Using no automation leaves the backlog. The carrier needs a system that sends most claims down a cheap, predictable workflow, uses multi-agent reasoning only where a claim is truly complex, and keeps every payout and denial under adjuster control for regulatory review.

## 3. Goals and Success Metrics
| Goal | Metric | Target | Source |
|---|---|---|---|
| Faster triage | Median time from claim intake to triage recommendation ready for an adjuster | From 2 days to 4 hours (figure reconstructed; see open question 1) | S5 p.16 |
| Save adjuster effort | Adjuster hours spent on triage, compared with a pre-launch baseline | 30% reduction | S5 p.16 |
| Accurate routing | Share of claims routed simple/complex in agreement with adjuster-labelled ground truth | ≥ 94% | S5 p.16 |
| Controlled cost | Average model cost per claim | ≤ $0.40 simple, ≤ $3.00 complex | S5 p.16 |
| Human control | Payouts and denials executed with a recorded adjuster approval | 100% | S5 p.16 |
| No lost work | Runs that resume from a checkpoint after a failure instead of restarting | 100% of recoverable failures | S5 p.16, p.15 #4 |

### Non-Goals
- Automatic payment or denial of any claim. Adjusters own every payout and denial (S5 p.16).
- Replacing the legacy claims system. The system integrates through an adapter (S5 p.16).
- Final fraud determination. The system raises fraud signals for humans; it doesn't accuse or decide (inferred).
- Personal-lines claims (the source is about commercial claims; inferred).

## 4. Stakeholders and Personas
| Persona / Stakeholder | Description | Key needs |
|---|---|---|
| Claims adjuster | Reviews triaged claims and approves payouts or denials | Clear recommendation, evidence, draft outcome, ability to edit or reject |
| Claims operations manager | Owns throughput and staffing | Triage time, adjuster hours, queue health |
| Special investigations unit (SIU) | Investigates suspected fraud | Fraud signals with supporting evidence |
| Compliance / regulatory reviewer | Ensures claim handling meets state regulations and audit | Traceable decisions, human approval on every outcome |
| FDE / platform engineer | Builds and operates the system | Traces, checkpoints, caps, cost data, fallback paths |
| Legacy claims-system owner | Runs the system of record | A stable adapter that respects system limits |

## 5. Scope
### In Scope
- A legacy adapter that ingests new claims (S5 p.16).
- A router that classifies each claim as simple or complex (S5 p.16).
- A simple-claim workflow: extract → check coverage → draft (S5 p.16).
- A complex-claim orchestrator with four worker roles (documents, coverage, fraud signals, drafting) and structured handoffs (S5 p.16, p.6).
- An adjuster approval gate before any payout or denial (S5 p.16).
- LangGraph checkpoints, iteration caps, traces and fallback to the manual queue (S5 p.16).
- Cost and routing-accuracy reporting (S5 p.16).

### Out of Scope
- Payment execution and denial-letter dispatch (done by existing systems after approval; inferred).
- Subrogation, reserving and litigation management (inferred).
- Replacing adjuster judgement on coverage disputes.

## 6. User Stories and Acceptance Criteria

**US-001: Ingest new claims from the legacy system** (Must · S5 p.16)
As a claims operations manager, I want new claims pulled from the legacy system automatically so that triage starts without manual re-entry.
- *Given* a new claim recorded in the legacy system, *when* the adapter polls or receives it, *then* a triage run starts with the claim ID, policy reference, loss details and attached documents.
- *Given* the legacy system is unavailable, *when* the adapter retries with backoff and still fails, *then* the claim is queued for retry and an operations alert is raised, and no claim is dropped.

**US-002: Route each claim as simple or complex** (Must · S5 p.16)
As an operations manager, I want each claim sent down the cheapest path that can handle it so that agents are used only where needed.
- *Given* a claim that meets the simple-claim criteria, *when* the router runs, *then* it is sent to the simple workflow, and the routing decision and reason are recorded.
- *Given* a claim that meets any complex criterion (for example, high value, multiple coverages, litigation indicator or fraud indicator), *when* the router runs, *then* it is sent to the complex orchestrator.
- *Given* the router's confidence is below the threshold, *when* it runs, *then* the claim is routed as complex (or to the manual queue, per open question 3), never as simple.

**US-003: Triage a simple claim through a fixed workflow** (Must · S5 p.16, p.4)
As a claims adjuster, I want routine claims pre-processed into extracted facts, a coverage check and a draft outcome so that I can approve them quickly.
- *Given* a simple claim, *when* the workflow runs, *then* it extracts claim fields, checks them against the policy's coverage, and produces a draft recommendation with cited policy sections.
- *Given* the extraction fails validation (for example, a missing loss date), *when* the gate between steps checks it, *then* the workflow stops and routes the claim to the manual queue with the reason.

**US-004: Triage a complex claim with specialist workers** (Must · S5 p.16, p.6)
As a claims adjuster, I want complex claims analysed in parallel by specialists so that I get a full picture in hours instead of days.
- *Given* a complex claim, *when* the orchestrator runs, *then* it sends structured tasks to the documents, coverage and fraud-signal workers in parallel, then gives their results to the drafting worker.
- *Given* each worker finishes, *when* it returns results, *then* they are written only to that worker's own state key, and the orchestrator merges them.
- *Given* a worker fails after retries, *when* the orchestrator merges, *then* the missing analysis is shown as incomplete, and the claim is flagged for the adjuster, not presented as complete.

**US-005: Approve, edit or reject the outcome** (Must · S5 p.16, p.10)
As a claims adjuster, I want to review the proposed payout or denial with its evidence and be able to change it so that every outcome is my decision.
- *Given* a draft outcome, *when* the run reaches the approval gate, *then* it pauses at a checkpoint and shows me the recommendation, amount (if any), evidence, fraud signals and draft text.
- *Given* I edit the amount or wording and approve, *when* the run resumes, *then* the edited version is the one recorded and passed downstream.
- *Given* I reject the outcome, *when* the run resumes, *then* no payout or denial is issued, and the claim returns to my queue with my reason.

**US-006: Review fraud signals** (Must · S5 p.16)
As an SIU investigator, I want fraud indicators surfaced with their evidence so that I can decide whether to investigate.
- *Given* a complex claim, *when* the fraud-signal worker finds indicators, *then* each indicator cites the document or data point it is based on.
- *Given* a claim with fraud signals above the configured threshold, *when* triage completes, *then* the claim is flagged for SIU referral, and no automated recommendation to pay is shown without that flag.

**US-007: Recover from failures without losing work** (Must · S5 p.16, p.10, p.15)
As a platform engineer, I want runs checkpointed and capped so that crashes and loops never lose work or run up cost.
- *Given* a run crashes mid-way, *when* it restarts, *then* it resumes from the last checkpoint on the same thread ID.
- *Given* an agent reaches its iteration cap or token budget, *when* the cap is hit, *then* the run stops and the claim goes to the manual queue with the trace.
- *Given* a downstream API keeps failing after retries, *when* the run cannot continue, *then* the claim falls back to the manual queue, and nothing is half-processed.

**US-008: Explain any triage decision** (Must · S5 p.16, p.12)
As a compliance reviewer, I want a full trace of every step, tool call and handoff so that any recommendation can be explained to a regulator.
- *Given* a triaged claim, *when* I open its trace, *then* I see the routing decision, every node and worker step, tool inputs and outputs, handoffs, the model version, cost and the adjuster's decision.
- *Given* a claim that fell back to manual, *when* I open its trace, *then* the reason for the fallback is recorded.

**US-009: Monitor cost and routing quality** (Should · S5 p.16)
As an operations manager, I want daily reporting of cost per claim and routing accuracy so that I can spot drift.
- *Given* a reporting period, *when* I open the report, *then* it shows claim counts by route, average cost per route, triage time and routing accuracy against adjuster corrections.
- *Given* average complex-claim cost exceeds $3.00 for the period, *when* the report runs, *then* an alert is raised.

## 7. Functional Requirements
| ID | Requirement | Priority | Related story | Source |
|---|---|---|---|---|
| FR-001 | The legacy adapter shall ingest each new claim with its claim ID, policy reference, loss details and attached documents. | Must | US-001 | S5 p.16 |
| FR-002 | The adapter shall retry failed reads with exponential backoff and queue claims it cannot ingest, raising an operations alert. | Must | US-001 | S5 p.10 |
| FR-003 | The router shall classify each claim as simple or complex using configured criteria, and record its decision, reason and confidence. | Must | US-002 | S5 p.16 |
| FR-004 | Claims below the routing confidence threshold shall never be routed as simple. | Must | US-002 | inferred |
| FR-005 | The simple path shall be a fixed workflow of three steps (extract, check coverage, draft), with validation between steps. | Must | US-003 | S5 p.16, p.4, p.10 |
| FR-006 | The coverage check shall cite the policy sections it relied on. | Must | US-003 | inferred |
| FR-007 | The complex path shall use an orchestrator that delegates structured tasks (task, inputs, return format) to documents, coverage, fraud-signal and drafting workers. | Must | US-004 | S5 p.16, p.6 |
| FR-008 | The documents, coverage and fraud-signal workers shall run in parallel, each in its own isolated context; the drafting worker shall run after them. | Must | US-004 | S5 p.6, p.16 (ordering inferred) |
| FR-009 | Each worker shall write results only to its own shared-state key; only the orchestrator shall merge them. | Must | US-004 | S5 p.6, p.15 #3 |
| FR-010 | The fraud-signal worker shall return each indicator with the evidence it is based on, and flag claims above a configured threshold for SIU referral. | Must | US-006 | S5 p.16, inferred threshold |
| FR-011 | Both paths shall end at an approval gate that pauses the run at a checkpoint before any payout or denial. | Must | US-005 | S5 p.16, p.10 |
| FR-012 | The approval view shall show the recommendation, amount, evidence, fraud signals and draft text, and let the adjuster approve, edit or reject. | Must | US-005 | S5 p.10 |
| FR-013 | The system shall record the adjuster's decision, identity, timestamp, any edits and any rejection reason. | Must | US-005 | inferred |
| FR-014 | No payout or denial shall be issued without a recorded adjuster approval. | Must | US-005 | S5 p.16 |
| FR-015 | The system shall checkpoint typed state after every graph node using a durable checkpointer (for example, Postgres), and resume from the last checkpoint on the same thread ID. | Must | US-007 | S5 p.16, p.9 |
| FR-016 | Every agent loop shall have an iteration cap and a token budget; on reaching either, the claim shall go to the manual queue. | Must | US-007 | S5 p.16, p.10 |
| FR-017 | Tool and API calls shall retry with exponential backoff; after retries are exhausted, the claim shall fall back to the manual queue. | Must | US-007 | S5 p.10, p.16 |
| FR-018 | The system shall trace every node, tool call, handoff, model version, token usage and cost per claim. | Must | US-008 | S5 p.16, p.12 |
| FR-019 | Every fallback to the manual queue shall record its reason and the last completed step. | Must | US-007, US-008 | S5 p.16 |
| FR-020 | The system shall report claim counts per route, average cost per route, triage time and routing accuracy, measured against adjuster corrections. | Should | US-009 | S5 p.16 |
| FR-021 | The system shall alert when average cost per claim on either route exceeds its target. | Should | US-009 | inferred |
| FR-022 | Adjusters shall be able to correct a routing decision, and the correction shall be stored as a label for routing-accuracy measurement. | Should | US-009 | inferred |

## 8. Non-Functional Requirements
| ID | Category | Requirement (measurable) | Priority | Source |
|---|---|---|---|---|
| NFR-001 | Performance | Median intake-to-recommendation time ≤ 4 hours; simple-path median ≤ 5 minutes of processing (excluding queue wait). | Must | S5 p.16 (simple-path figure inferred) |
| NFR-002 | Cost | Average model cost ≤ $0.40 per simple claim and ≤ $3.00 per complex claim. | Must | S5 p.16 |
| NFR-003 | Accuracy | Routing accuracy ≥ 94% against adjuster-labelled claims, measured monthly. | Must | S5 p.16 |
| NFR-004 | Reliability | 0 runs that loop past their iteration cap; 100% of crashed runs resumable from the last checkpoint. | Must | S5 p.10, p.15 |
| NFR-005 | Auditability | 100% of claims have a complete trace and approval record, retained for the regulatory period (open question 6). | Must | S5 p.16 |
| NFR-006 | Compliance | Claim handling meets the applicable state unfair-claims-settlement-practices rules, including acknowledgement and decision deadlines. | Must | inferred ("regulatory review", S5 p.16) |
| NFR-007 | Security & privacy | Claimant PII and any health information encrypted in transit (TLS 1.2+) and at rest (AES-256); access role-based and logged. | Must | inferred |
| NFR-008 | Scalability | Handles at least 2× the current daily claim volume without breaching NFR-001 (volume to be confirmed). | Should | inferred ("high claim volume") |
| NFR-009 | Availability | 99.5% availability during business hours; claims arriving during outages are processed once service returns. | Should | inferred |
| NFR-010 | Fairness | Routing and fraud-signal outcomes reviewed quarterly for disparate impact across protected classes. | Should | inferred |

## 9. User / System Flow
```mermaid
flowchart TD
    A[New claim in legacy system] --> B[Legacy adapter]
    B --> R{Router: simple or complex?}
    R -- Simple --> S1[Extract] --> G1{Valid?}
    G1 -- No --> MQ[Manual queue with reason]
    G1 -- Yes --> S2[Check coverage] --> S3[Draft outcome]
    R -- Complex / low confidence --> O[Orchestrator]
    O --> W1[Documents worker]
    O --> W2[Coverage worker]
    O --> W3[Fraud-signals worker]
    W1 --> M[Orchestrator merges state]
    W2 --> M
    W3 --> M
    M --> W4[Drafting worker]
    S3 --> AP{{Adjuster approval gate - checkpoint + pause}}
    W4 --> AP
    AP -- Approve / edit --> OUT[Payout or denial recorded downstream]
    AP -- Reject --> Q[Back to adjuster queue]
    O -. cap / budget / API failure .-> MQ
```
Cross-cutting (S5 p.16): LangGraph checkpoints after every node · iteration caps · full traces · fallback to the manual queue.

## 10. Data and Integrations
| Entity / System | Description | Direction / Notes |
|---|---|---|
| Legacy claims system | System of record for claims | Read via adapter; outcome write-back after approval (method TBD, open question 4) |
| Policy administration system | Policy terms and coverages | Read by coverage step and worker |
| Claim documents | FNOL, invoices, photos, reports | Read by extract step and documents worker |
| Fraud data sources | Internal history, industry databases (if any) | Read by fraud-signal worker (sources TBD) |
| Claude API | Router, workflow steps, workers | Outbound |
| LangGraph checkpointer | Durable state (for example, Postgres) | Read/write after every node |
| Trace store | Steps, tool calls, handoffs, cost | Append-only |
| Adjuster work queue | Approval tasks and manual-queue claims | Write tasks; read decisions |

## 11. Business Rules
- **BR-001**: Adjusters own every payout and denial; the system only recommends (S5 p.16).
- **BR-002**: Route first. Claims go to the complex path only when they meet complex criteria or routing is uncertain (S5 p.16, inferred for uncertainty).
- **BR-003**: Multi-agent processing is used only for complex claims (S5 p.16).
- **BR-004**: Each shared-state key has one owner; the orchestrator alone merges (S5 p.6).
- **BR-005**: Any run that reaches a cap or can't recover goes to the manual queue; the system never guesses a result (S5 p.16, p.10).
- **BR-006**: Fraud signals are indicators for human review, not determinations (inferred).

## 12. Assumptions
- MoSCoW priorities were inferred: p.16 architecture and outcome targets are *Must*; reporting refinements are *Should*.
- "2 d  4 h" in the extracted text is read as triage time falling from 2 days to 4 hours (an arrow lost in extraction).
- The cost figures "$0.40 / $3" are average model cost per claim on the simple and complex paths.
- The drafting worker runs after the other three workers, because drafting needs their findings.
- Simple and complex criteria are defined jointly with the carrier's claims leadership (open question 2).
- Write-back of approved outcomes to the legacy system is done by existing processes or a separate adapter call after approval.

## 13. Dependencies and Constraints
- A legacy adapter with read access to claims, documents and policies, within the legacy system's load limits.
- LangGraph with a durable checkpointer in production (MemorySaver is for development only; S5 p.9).
- A labelled set of historical claims for router evaluation and routing-accuracy measurement.
- Adjuster capacity and a work-queue tool for approvals and manual fallback.
- State insurance regulations on claim-handling timelines and documentation.

## 14. Risks
| Risk | Impact | Likelihood | Mitigation |
|---|---|---|---|
| Complex claim misrouted as simple, so issues are missed | High | Med | Low-confidence claims go to the complex path (FR-004); adjuster correction feedback (FR-022) |
| Agent loops or runaway cost on complex claims | Med | Med | Iteration caps, token budgets, cost alerts (FR-016, FR-021) |
| Workers overwrite each other's results | Med | Low | One owner per state key (FR-009) |
| Legacy system outages stall triage | Med | Med | Backoff, retry queue, checkpoint and resume (FR-002, FR-015) |
| Adjusters rubber-stamp drafts (automation bias) | High | Med | Evidence-first approval view; sampling audits of approvals |
| False fraud signals harm legitimate claimants | High | Med | Signals need evidence; human decision only; fairness review (NFR-010) |
| Regulatory deadline missed due to queueing | High | Low | Track deadlines per claim; escalate claims near their deadline (open question 5) |

## 15. Open Questions
| # | Question | Why it matters | Owner (if known) |
|---|---|---|---|
| 1 | Is the triage-time outcome "2 days → 4 hours"? (The extracted text reads "2 d  4 h".) | Sets the primary performance target | Engagement lead |
| 2 | What criteria define a simple claim (claim type, value threshold, number of coverages, indicators)? | Drives router design and the 94% accuracy target | Claims leadership |
| 3 | Should low-confidence routing go to the complex path or straight to the manual queue? | Trade-off between cost and adjuster load | Claims operations |
| 4 | How do approved outcomes get back into the legacy system: by adjusters, by the adapter, or by another process? | Defines the integration boundary | Client IT |
| 5 | Which states' regulations apply, and what are their acknowledgement and decision deadlines? | Compliance and SLA design | Compliance |
| 6 | How long must traces and approval records be kept? | Storage and audit design | Compliance |
| 7 | What fraud data sources may the fraud-signal worker use, and what threshold triggers SIU referral? | Data access and referral volume | SIU lead |
| 8 | What is the daily claim volume and peak load? | Capacity and parallelism planning | Claims operations |

## 16. Traceability
| Source | Requirements derived |
|---|---|
| S5 p.16 (case study) | US-001 to US-009; FR-001, FR-003, FR-005, FR-007, FR-010, FR-011, FR-014 to FR-020; NFR-001 to NFR-003, NFR-005; BR-001 to BR-003, BR-005; Goals |
| S5 p.2–4, p.13 (workflow vs agent) | FR-005; BR-002; Problem Statement |
| S5 p.6 (multi-agent anatomy) | FR-007 to FR-009; BR-004 |
| S5 p.9 (LangGraph checkpoints, interrupt) | FR-011, FR-015 |
| S5 p.10 (approval gates, recovery) | FR-002, FR-011, FR-012, FR-016, FR-017; BR-005 |
| S5 p.12 (common mistakes) | FR-018 |
| S5 p.15 (self-check) | FR-009, FR-015, FR-016; NFR-004 |
| inferred | FR-004, FR-006, FR-013, FR-021, FR-022; NFR-006 to NFR-010; BR-006 |

## Appendix: Glossary
| Term | Definition |
|---|---|
| Triage | Initial assessment of a claim to decide how it is handled |
| Router | A step that classifies input and sends it down one of several paths |
| Workflow | A code-defined path where the model fills in each step |
| Orchestrator-workers | A lead agent splits a task at runtime, delegates to workers and combines results |
| Handoff | A structured task (task, inputs, return format) passed to a worker |
| Shared state key | A named slot in the run state owned by one component |
| Checkpoint | Saved state after a graph node, used to pause, resume or recover |
| Iteration cap / token budget | Hard limits on agent loop turns and tokens |
| SIU | Special investigations unit (insurance fraud investigation) |
| FNOL | First notice of loss: the initial claim report |
| MoSCoW | Must / Should / Could / Won't priority scheme |
