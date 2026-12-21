# Diagram catalogue: which diagrams an HLSA needs

Pick diagrams by what the requirements contain, not by habit. Every diagram must answer a question an engineer, reviewer or operator will actually ask. Order them in the spec as listed here; that becomes the draw.io page order.

| # | Diagram | Spec type | Include when | Question it answers | Typical content |
|---|---|---|---|---|---|
| 1 | **System Context** | graph | Always | Who uses it and what does it connect to? | 1 `system` node, `person` per user role, `external` per outside system. No internals. 4–10 nodes |
| 2 | **Container / Logical Architecture** | graph | Always | What are the deployable building blocks and how do they talk? | Services, agents, UIs, data stores, queues inside a `boundary` group; externals in an `external` group; edge labels with protocol |
| 3 | **Component view** of the most complex container | graph | A container has ≥4 internal responsibilities (an agent orchestrator, a validation pipeline, a rules engine) | How is that container organised inside? | Components, their dependencies, the stores they own |
| 4 | **Agent / workflow orchestration** | graph | The PRD involves LLM workflows, routers, multi-agent or human-in-the-loop steps | Where does control flow branch, and where do humans approve? | `gate` nodes for routing and approvals, `ai` nodes for model calls, `human` nodes for review queues |
| 5+ | **Key sequence flows** | sequence | Always: 2–5 flows | What happens, in order, for each critical scenario? | One per Must-priority user story or critical path: the happy path plus the main failure/retry/approval branch (`alt`) |
| n | **Entity lifecycle (state)** | state | Any core entity has a status field or a lifecycle in the PRD (claim, invoice, request) | Which states exist and what moves an entity between them? | Start/end, every status, transitions labelled with triggers |
| n | **Logical Data Model** | er | The system stores data | What is persisted, and how is it related? | Core entities, keys, sensitive fields noted (PII/PHI), audit tables |
| n | **Integration view** | graph | 3+ external systems, or protocols/auth vary per system | How does each integration work? | One edge per interface with `tech` = protocol + auth (for example `REST / OAuth2`, `SFTP nightly`, `MCP / per-user OAuth`) |
| n | **Deployment view** | graph | Always | Where does each container run? | `zone` groups for environments, cloud accounts and network zones; `infra` nodes for runtime, gateway, vault, IdP, observability |
| n | **Security & trust boundaries** | graph | Always when there's PII/PHI/payment data, external AI services, or per-user authorisation; otherwise fold it into Deployment | Where does trusted data cross into less-trusted zones, and what protects each crossing? | `trust` groups; edges labelled with authn/authz and encryption; secrets flow from the vault; audit log sink |

Rules of thumb:
- **Minimum set:** Context, Container, at least 2 Sequences, Deployment, Security (or Security folded into Deployment), plus Data Model if anything is stored. That's typically 6–9 pages.
- **Maximum:** about 12 pages. Beyond that the pack stops being "high level". Push detail into the low-level design.
- **Names match across views:** a container called `claims_api` in the container view must be `claims_api` (same id, same label) in the deployment and sequence views. The component table in the HLSA document uses the same ids, which is what makes the diagrams traceable.
- **Every sequence names its story:** put the user story or FR id in the caption, for example `"caption": "US-003 / FR-011, FR-013"`.
