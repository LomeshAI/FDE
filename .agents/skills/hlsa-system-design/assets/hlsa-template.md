# HLSA: [System Name]

| Field | Value |
|---|---|
| Document type | High-Level Solution Architecture |
| Status | Draft |
| Version | 0.1 |
| Date | [YYYY-MM-DD] |
| Author | [Prepared by Claude for the requester; author name if given] |
| Source requirements | [PRD file name(s) / JIRA keys / Confluence pages, with version] |
| Diagram pack | [`HLSA-<name>.drawio`] ([N] pages) · Mermaid sources in [`diagrams/`] |

## 1. Executive Summary
[Three to five sentences: what is being built, the architectural style chosen (for example "routed workflow with an orchestrator-workers agent path"), the main technology choices, and the top risk.]

## 2. Architectural Drivers
### 2.1 Key functional drivers
| Req ID | Requirement (short) | Architectural impact |
|---|---|---|
| FR-xxx | [summary] | [what it forces in the design] |

### 2.2 Quality attributes (from NFRs)
| NFR ID | Attribute | Target | Architectural response (see §12) |
|---|---|---|---|
| NFR-xxx | [Performance / Security / …] | [measurable target] | [mechanism] |

### 2.3 Constraints
- [Technology, regulatory, organisational or timeline constraints, cited to the source]

## 3. Architecture Principles and Key Decisions
### 3.1 Principles
- [Short principle + why, e.g. "LLM output is untrusted until validated: every model output passes schema and rule validation before any side effect"]

### 3.2 Decisions
| ID | Decision | Options considered | Rationale | Trade-off accepted | Drives |
|---|---|---|---|---|---|
| AD-001 | [decision] | [A / B / C] | [why] | [what we give up] | [FR/NFR ids] |

## 4. System Context
<!-- diagram:context -->

[Two to four sentences explaining the context: users, external systems, and what's out of scope.]

## 5. Logical Architecture
<!-- diagram:containers -->

### 5.1 Building blocks
| ID (diagram) | Name | Type | Responsibility | Technology | Owns data | Satisfies |
|---|---|---|---|---|---|---|
| `[node_id]` | [name] | [container / component / store / external] | [single responsibility] | [tech or "proposed: …"] | [entities] | [FR/NFR ids] |

[Add a component and/or orchestration view and its own table here when the catalogue calls for one: `<!-- diagram:<id> -->`.]

## 6. Key Flows
[One subsection per sequence diagram.]
### 6.1 [Flow name] ([US/FR ids])
<!-- diagram:seq_... -->

- **Trigger:** [what starts it]
- **Happy path:** [one or two sentences]
- **Failure handling:** [retries, fallbacks, approvals in the flow]

## 7. Data Architecture
<!-- diagram:data_model -->

| Entity | Purpose | Classification | Retention | System of record |
|---|---|---|---|---|
| [ENTITY] | [why it exists] | [Public / Internal / Confidential / PII / PHI / PCI] | [period or "TBD: OQ-n"] | [this system / external] |

[Add the lifecycle state diagram, if any: `<!-- diagram:<id> -->`.]

## 8. Integration Architecture
| ID | Interface | From → To | Protocol / format | AuthN / AuthZ | Pattern (sync/async, frequency) | Error handling | Satisfies |
|---|---|---|---|---|---|---|---|
| INT-001 | [name] | [a → b] | [REST/JSON, MCP, SFTP/CSV…] | [OAuth2 per user, mTLS, API key from vault] | [sync, per request] | [timeout, retries, DLQ, fallback] | [ids] |

[Add the integration view diagram if the catalogue calls for it.]

## 9. Deployment Architecture
<!-- diagram:deployment -->

| Environment | Purpose | Notes |
|---|---|---|
| dev / test / prod | [ ] | [data used: synthetic or masked outside prod] |

[Runtime, scaling approach, regions, network zones.]

## 10. Security Architecture
<!-- diagram:security -->

| Concern | Design |
|---|---|
| Identity & authentication | [IdP, SSO, per-user tokens] |
| Authorisation | [RBAC/ABAC, least privilege, tool scopes] |
| Secrets | [vault, injection at runtime, rotation] |
| Data protection | [encryption in transit and at rest, masking, minimisation] |
| AI-specific controls | [prompt-injection handling, untrusted tool output, output validation, human approval gates] |
| Audit | [what is logged, where, retention, tamper-evidence] |
| Compliance | [HIPAA / GDPR / SOX / state rules: as the PRD requires] |

## 11. Observability and Operations
| Signal | What | Where | Alert when |
|---|---|---|---|
| Logs / traces | [ ] | [ ] | [ ] |
| Metrics | [latency, error rate, token cost, queue depth…] | [ ] | [threshold] |

[Runbook triggers, on-call ownership, dashboards.]

## 12. NFR Realisation
| NFR ID | Target | How the architecture meets it | How it will be verified |
|---|---|---|---|
| NFR-xxx | [target] | [mechanism + component ids] | [load test, eval set, pen test, audit review…] |

## 13. Resilience and Failure Modes
| Failure | Detection | Response | Data impact |
|---|---|---|---|
| [e.g. LLM API 5xx / timeout] | [ ] | [retry with backoff ×3, then fallback to manual queue] | [none: checkpointed] |

## 14. Implementation Guidance
### 14.1 Build sequence
| Phase | Scope (components / FRs) | Exit criteria |
|---|---|---|
| 1 | [walking skeleton: …] | [ ] |

### 14.2 Engineering notes
- [Conventions: repo layout, config-driven model IDs and prices, prompt versioning, idempotency keys…]
- The Mermaid sources in `diagrams/*.mmd` are the code-adjacent copies of every diagram; keep them in the repo next to the code they describe.

## 15. Risks, Assumptions and Open Questions
### 15.1 Architecture risks
| ID | Risk | Impact | Likelihood | Mitigation |
|---|---|---|---|---|
| AR-001 | [ ] | H/M/L | H/M/L | [ ] |

### 15.2 Assumptions
- [Every technology or sizing choice the requirements didn't specify, marked as an assumption]

### 15.3 Open questions
| # | Question | Blocks | Owner |
|---|---|---|---|
| OQ-1 | [ ] | [decision/component] | [role] |

[Carry over the PRD's open questions that affect architecture; cite their PRD numbers.]

## 16. Traceability Matrix
| Requirement | Components (ids) | Diagrams | Decisions |
|---|---|---|---|
| FR-001 | `[node_id]`, `[node_id]` | [context, seq_x] | [AD-00x] |

## Appendix A: Diagram Index
| Page | Diagram | Type | Mermaid file |
|---|---|---|---|
| 1 | System Context | graph | `diagrams/01-context.mmd` |

## Appendix B: Glossary
| Term | Definition |
|---|---|
| [ ] | [ ] |
