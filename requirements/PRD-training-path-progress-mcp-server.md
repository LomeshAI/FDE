# PRD: Training Path Progress MCP Server

| Field | Value |
|---|---|
| Document status | Draft |
| Version | 0.1 |
| Date | 2026-12-21 |
| Author | Prepared by Claude for the requester |
| Sources | prompt (problem statement in conversation) |

## 1. Overview
The Training Path Progress MCP Server gives AI clients (such as Claude) structured, safe access to the AI training path: its modules and content, each learner's progress, and follow-up work items. It exposes a small set of typed tools over the Model Context Protocol so that learners and trainers can browse, search and track training without leaving the conversation.

## 2. Problem Statement
Training content (modules, skills, docs, exercises) lives in the repository, while progress and work items are tracked separately in beads, Jira and Confluence. An AI assistant cannot see all of this in one place, so learners and trainers look things up by hand and paste context into prompts. Answers go stale, work is duplicated, and every integration is custom. Credentials in `.env` must also stay out of the model's context.

## 3. Goals and Success Metrics
| Goal | Metric | Target | Source |
|---|---|---|---|
| Let an AI client complete the core training workflow in one conversation | End-to-end flow (list modules, open one, record progress, create follow-up) succeeds | 100% of runs in acceptance test | prompt |
| Answers to training questions are accurate | Evaluation questions requiring multiple tool calls answered correctly | ≥ 5 questions, all correct | prompt |
| Protect secrets | Secrets appearing in tool output or logs | 0 occurrences | prompt |
| Responsive tool use | 95th-percentile latency for read tools | ≤ 2 s | inferred |

### Non-Goals
- Authentication user interface.
- Hosted, multi-tenant deployment.
- Editing course content.

## 4. Stakeholders and Personas
| Persona / Stakeholder | Description | Key needs |
|---|---|---|
| Learner | Person following the AI training path | See modules and status, read content, record own progress |
| Trainer | Person guiding learners | View learner progress, spot blocked learners, create follow-ups |
| Developer / Maintainer | Owns the repo and MCP config | Simple registration in `mcp.json`, safe handling of secrets |
| AI client (Claude) | Consumes the tools | Clear tool descriptions, typed schemas, actionable errors |

## 5. Scope
### In Scope
- Six tools: `list_modules`, `get_module`, `get_progress`, `search_content`, `record_progress`, `create_followup`.
- stdio transport; implementation in Python (FastMCP) or TypeScript (MCP SDK).
- Registration of the server in `mcp.json`.
- Secrets supplied through environment variables only.
- Explicit confirmation for write tools.

### Out of Scope
- Authentication UI.
- Hosted multi-tenant deployment.
- Editing course content.

## 6. User Stories and Acceptance Criteria
**US-001: Browse modules** (Must · prompt)
As a learner, I want to list training modules with status and prerequisites so that I know what to study next.
- *Given* modules exist, *when* I call `list_modules`, *then* I get each module's id, title, status and prerequisites.
- *Given* more modules than one page, *when* I call `list_modules` with a page cursor, *then* I get the next page and a cursor or end marker.
- *Given* no modules exist, *when* I call `list_modules`, *then* I get an empty list, not an error.

**US-002: Read a module** (Must · prompt)
As a learner, I want to fetch a module's content and exercises so that I can study without leaving the chat.
- *Given* a valid module id, *when* I call `get_module`, *then* I receive its content, exercises and acceptance criteria.
- *Given* an unknown module id, *when* I call `get_module`, *then* I receive a clear "module not found" error that suggests calling `list_modules`.

**US-003: See progress** (Must · prompt)
As a trainer, I want a learner's completion summary so that I can see who is stuck.
- *Given* a learner with recorded progress, *when* I call `get_progress`, *then* I see counts and per-module status (completed, in progress, blocked).
- *Given* an unknown learner, *when* I call `get_progress`, *then* I receive a "learner not found" error and no data from other learners.

**US-004: Search content** (Should · prompt)
As a learner, I want to search docs and skills by keyword so that I can find relevant material quickly.
- *Given* a keyword that matches content, *when* I call `search_content`, *then* I get ranked matches with module, location and a short snippet.
- *Given* a keyword with no matches, *when* I call `search_content`, *then* I get an empty result set and a hint to broaden the query.

**US-005: Record progress** (Must · prompt)
As a learner, I want to mark a module or exercise complete so that my progress is saved.
- *Given* a valid module and `confirm=true`, *when* I call `record_progress`, *then* the status is saved and the new status is returned.
- *Given* `confirm` is missing or false, *when* I call `record_progress`, *then* nothing is written and the response explains confirmation is required.
- *Given* an unmet prerequisite, *when* I call `record_progress`, *then* the write is rejected with the missing prerequisites named.

**US-006: Create follow-up** (Should · prompt)
As a trainer, I want to create a follow-up task for remaining work so that nothing is lost.
- *Given* a title, description and `confirm=true`, *when* I call `create_followup`, *then* a work item is created and its id and link are returned.
- *Given* the target tracker is unreachable, *when* I call `create_followup`, *then* I receive an actionable error and no duplicate item is created on retry.

**US-007: Keep secrets safe** (Must · prompt)
As a maintainer, I want credentials read only from environment variables so that tokens never reach the model or logs.
- *Given* a token is set in the environment, *when* any tool runs, *then* the token never appears in output or logs.
- *Given* a required variable is missing, *when* the server starts or a tool needs it, *then* the error names the variable but never prints any value.

## 7. Functional Requirements
| ID | Requirement | Priority | Related story | Source |
|---|---|---|---|---|
| FR-001 | The system shall expose a `list_modules` tool returning module id, title, status and prerequisites. | Must | US-001 | prompt |
| FR-002 | The system shall paginate `list_modules` and `search_content` results and return a cursor or end marker. | Must | US-001, US-004 | prompt |
| FR-003 | The system shall expose a `get_module` tool returning a module's content, exercises and acceptance criteria by id. | Must | US-002 | prompt |
| FR-004 | The system shall return a "not found" error with a suggested next step when an id is unknown. | Must | US-002, US-003 | inferred |
| FR-005 | The system shall expose a `get_progress` tool returning a learner's completion summary and per-module status. | Must | US-003 | prompt |
| FR-006 | The system shall expose a `search_content` tool that searches docs and skills by keyword and returns ranked matches with snippets. | Should | US-004 | prompt |
| FR-007 | The system shall expose a `record_progress` tool that saves a module or exercise status for a learner. | Must | US-005 | prompt |
| FR-008 | The system shall expose a `create_followup` tool that creates a work item (bead or Jira issue) and returns its id and link. | Should | US-006 | prompt |
| FR-009 | The system shall require an explicit `confirm=true` parameter on every write tool and shall not write without it. | Must | US-005, US-006 | prompt |
| FR-010 | The system shall validate all tool inputs against typed schemas and reject invalid input with a descriptive message. | Must | US-001 to US-006 | prompt |
| FR-011 | The system shall provide a description for each tool that tells the AI client when and how to use it. | Must | US-001 to US-006 | prompt |
| FR-012 | The system shall read all credentials from environment variables only. | Must | US-007 | prompt |
| FR-013 | The system shall never include credentials in tool output, error messages or logs. | Must | US-007 | prompt |
| FR-014 | The system shall communicate over the stdio transport. | Must | all | prompt |
| FR-015 | The system shall be registered in `mcp.json` so an MCP client can start it. | Must | all | prompt |
| FR-016 | The system shall return actionable errors without stack traces. | Must | all | prompt |
| FR-017 | The system shall reject `record_progress` when module prerequisites are not met and name the missing ones. | Should | US-005 | inferred |
| FR-018 | The system shall make `create_followup` safe to retry without creating duplicate items. | Could | US-006 | inferred |

## 8. Non-Functional Requirements
| ID | Category | Requirement (measurable) | Priority | Source |
|---|---|---|---|---|
| NFR-001 | Performance | 95th-percentile latency of read tools ≤ 2 s on the full training path content. | Should | inferred |
| NFR-002 | Security | 0 secrets in tool output or logs, verified by an automated scan of test run output. | Must | prompt |
| NFR-003 | Security | `.env` remains gitignored and is never committed. | Must | prompt |
| NFR-004 | Security | Read tools never modify data; write tools modify only after confirmation. | Must | prompt |
| NFR-005 | Reliability | A failure in one tool does not stop the server; the next call still works. | Should | inferred |
| NFR-006 | Usability | At least 5 evaluation questions needing multiple tool calls are answered correctly by a client using only the tool descriptions. | Must | prompt |
| NFR-007 | Maintainability | Setup and registration documented so a new developer can run the server in ≤ 15 minutes. | Could | inferred |
| NFR-008 | Compatibility | Runs on Windows 11 and works with Claude Code as the MCP client. | Must | inferred |

## 9. User / System Flow
```mermaid
sequenceDiagram
    participant U as Learner
    participant C as AI client
    participant S as MCP server
    participant D as Content and progress data
    participant T as Tracker (beads / Jira)
    U->>C: What should I study next?
    C->>S: list_modules
    S->>D: read modules and status
    S-->>C: modules with status
    C->>S: get_module(id)
    S-->>C: content and exercises
    U->>C: I finished it
    C->>S: record_progress(id, confirm=true)
    S->>D: save status
    S-->>C: new status
    C->>S: create_followup(title, confirm=true)
    S->>T: create item
    S-->>C: item id and link
```

## 10. Data and Integrations
| Entity / System | Description | Direction / Notes |
|---|---|---|
| Training modules and content | Modules, docs, skills, exercises in the repository | Read |
| Learner progress | Per-learner module and exercise status | Read and write (location to be decided) |
| Beads (`bd`) | Local issue tracker | Write via `create_followup` |
| Jira / Confluence | Optional trackers and docs through Atlassian | Write (Jira) / read (Confluence); needs credentials |
| Environment variables | Tokens such as GitHub and Atlassian credentials | Read only, never exposed |
| `mcp.json` | MCP client configuration | Server registered here |

## 11. Business Rules
- **BR-001**: A write tool changes data only when `confirm=true` is supplied.
- **BR-002**: A module can be marked complete only after its prerequisites are complete (inferred).
- **BR-003**: A learner can see and change only their own progress unless acting as a trainer (inferred).
- **BR-004**: Secrets are never returned, logged or stored in the repository.

## 12. Assumptions
- Priorities (MoSCoW) are inferred from the problem statement, which did not set them.
- The data format of modules (for example Markdown with front matter) and the location of progress data are not yet decided.
- "Learner" identity is supplied as a parameter or configuration value because authentication UI is out of scope.
- The server runs locally for one team, started by the MCP client over stdio.
- Latency and onboarding targets are proposed values, not given in the source.

## 13. Dependencies and Constraints
- Implementation language is Python (FastMCP) or TypeScript (MCP SDK); one must be chosen.
- stdio transport only.
- Access to Jira, Confluence or GitHub needs valid tokens in the environment.
- Beads uses a local Dolt database, so `create_followup` for beads needs `bd` and Dolt available on PATH.
- No hosted or multi-tenant deployment in this release.

## 14. Risks
| Risk | Impact | Likelihood | Mitigation |
|---|---|---|---|
| Secrets leak through logs or error messages | High | Med | Redact values, add an output scan to tests (NFR-002) |
| Accidental writes by the AI client | High | Med | Require `confirm=true`; describe write tools clearly (FR-009) |
| Module format is undefined, so parsing is brittle | Med | Med | Agree a content format early; validate on load |
| Tracker outage breaks `create_followup` | Med | Med | Actionable errors, retry-safe behaviour (FR-018) |
| Progress data conflicts when several people edit it | Med | Low | Decide on storage and conflict rules (Open Question 2) |

## 15. Open Questions
| # | Question | Why it matters | Owner (if known) |
|---|---|---|---|
| 1 | Python (FastMCP) or TypeScript (MCP SDK)? | Decides project setup and tooling | Developer |
| 2 | Where is learner progress stored (file, beads, database)? | Affects `get_progress`, `record_progress` and conflict handling | Maintainer |
| 3 | What is the module content format and folder layout? | Needed for `list_modules`, `get_module`, `search_content` | Content owner |
| 4 | Should `create_followup` target beads, Jira or both? | Determines integrations and credentials | Trainer |
| 5 | How is the learner identified without an authentication UI? | Affects privacy rules (BR-003) | Maintainer |
| 6 | Are the proposed latency (≤ 2 s) and setup (≤ 15 min) targets acceptable? | Sets measurable acceptance | Product owner |

## 16. Traceability
| Source | Requirements derived |
|---|---|
| prompt (problem statement) | US-001 to US-007, FR-001 to FR-003, FR-005 to FR-016, NFR-002 to NFR-004, NFR-006, NFR-008 |
| inferred | FR-004, FR-017, FR-018, NFR-001, NFR-005, NFR-007, BR-002, BR-003 |

## Appendix: Glossary
| Term | Definition |
|---|---|
| MCP | Model Context Protocol, a standard for connecting AI clients to tools and data |
| FastMCP | Python framework for building MCP servers |
| stdio | Transport where the client starts the server and talks over standard input and output |
| Bead | An issue tracked with the `bd` tool |
| MoSCoW | Must / Should / Could / Won't prioritisation |
| FR / NFR | Functional / non-functional requirement |
