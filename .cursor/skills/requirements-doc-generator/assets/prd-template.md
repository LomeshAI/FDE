# PRD: [Feature / Product Name]

| Field | Value |
|---|---|
| Document status | Draft |
| Version | 0.1 |
| Date | [YYYY-MM-DD] |
| Author | [Prepared by Claude for the requester; author name if given] |
| Sources | [prompt / file names / JIRA keys / Confluence page titles] |

## 1. Overview
[Two to four sentences: what is being built and why, in plain language.]

## 2. Problem Statement
[The current pain point or opportunity, who experiences it, and its impact.]

## 3. Goals and Success Metrics
| Goal | Metric | Target | Source |
|---|---|---|---|
| [Business or user goal] | [Measurable indicator] | [Number / date] | [source or inferred] |

### Non-Goals
- [What is explicitly out of scope for this release]

## 4. Stakeholders and Personas
| Persona / Stakeholder | Description | Key needs |
|---|---|---|
| [Name of role] | [Who they are] | [What they need from this feature] |

## 5. Scope
### In Scope
- [Capability]

### Out of Scope
- [Capability, with reason if known]

## 6. User Stories and Acceptance Criteria
**US-001: [Short title]** ([Priority] · [Source])
As a [persona], I want [capability] so that [benefit].
- *Given* [context], *when* [action], *then* [outcome].
- *Given* [edge / negative context], *when* [action], *then* [outcome].

## 7. Functional Requirements
| ID | Requirement | Priority | Related story | Source |
|---|---|---|---|---|
| FR-001 | The system shall … | Must | US-001 | [source] |

## 8. Non-Functional Requirements
| ID | Category | Requirement (measurable) | Priority | Source |
|---|---|---|---|---|
| NFR-001 | Performance | [e.g. 95th-percentile page load ≤ 2 s at 500 concurrent users] | Should | [source or inferred] |

## 9. User / System Flow
[A Mermaid diagram for multi-step flows; omit this section for trivial features.]
```mermaid
flowchart TD
    A[Start] --> B[Step]
```

## 10. Data and Integrations
| Entity / System | Description | Direction / Notes |
|---|---|---|
| [Data entity or external system] | [What it is] | [Read/write, API, frequency] |

## 11. Business Rules
- **BR-001**: [Rule]

## 12. Assumptions
- [Assumption made because the source was silent or ambiguous]

## 13. Dependencies and Constraints
- [Technical, organisational, regulatory or timeline dependency]

## 14. Risks
| Risk | Impact | Likelihood | Mitigation |
|---|---|---|---|
| [Risk] | High/Med/Low | High/Med/Low | [Mitigation] |

## 15. Open Questions
| # | Question | Why it matters | Owner (if known) |
|---|---|---|---|
| 1 | [Question] | [What it blocks] | [Role] |

## 16. Traceability
| Source | Requirements derived |
|---|---|
| [JIRA ABC-123 / file / prompt] | [FR-001, US-001, …] |

## Appendix: Glossary
| Term | Definition |
|---|---|
| [Term] | [Definition] |
