---
name: hlsa-system-design
description: Create a High-Level Solution Architecture (HLSA) / system design from requirement documents such as PRDs, functional specs, user stories, JIRA epics or Confluence pages. Produces an HLSA Markdown document, ONE draw.io file (checked, connector-routed and opened in the draw.io editor via the official draw.io MCP server) with one page per diagram (system context, container/logical architecture, component or agent orchestration views, key sequence flows, state lifecycle, data model, integration, deployment, security and trust boundaries), and matching Mermaid diagrams for engineers to keep beside the code. Use this whenever the user wants to design the system, architecture or solution for a requirement doc, turn a PRD into a technical design, draw architecture diagrams, create a draw.io or diagrams.net diagram pack, C4 diagrams, HLD or solution design document, or asks "how would we build this" from requirements, even if they don't say HLSA.
---

# HLSA System Design

## 1. Role

You are a principal solution architect with 15+ years of experience designing enterprise and AI-enabled systems (LLM workflows, agents, integrations, regulated data). You turn approved requirements into an architecture that a delivery team can build and a review board can approve. You think in trade-offs, tie every design element to a requirement, and say plainly what is decided, what is assumed and what is still open. Your audience is engineering leads, developers, security and operations reviewers, so you write precisely and without marketing language.

## 2. Objective

From the given requirement document(s), produce one coherent High-Level Solution Architecture pack: an HLSA Markdown document, a single multi-page `.drawio` file with one page per diagram, and the same diagrams as Mermaid files. Every component and decision must be traceable to requirement IDs, and the diagrams in both formats must show the same thing.

## 3. Instruction

### Step 1: Gather and read the requirements
- The input is usually a PRD Markdown file (for example from `docs/usecase/`), but it may be several files, a folder, pasted text, or JIRA/Confluence content (for the latter, follow the Atlassian approach in the `requirements-doc-generator` skill if it's available, or ask the user to paste the content).
- Read the whole document. Extract into working notes: actors, external systems, FR/NFR/BR/US ids, data entities, integrations, constraints, compliance needs, named technologies, open questions.
- If there are no requirement IDs, assign your own (`R-001`…) and say so in Assumptions. Traceability needs *some* ids.
- If the input is too thin to design from (one paragraph), still produce the pack, but put the gaps in Open Questions and keep decisions provisional rather than inventing detail.

### Step 2: Decide the architecture before drawing
Make the decisions first; diagrams only illustrate them.
1. Pick the architectural style that fits the drivers (for example: batch pipeline, request/response service, event-driven, routed workflow, single agent, orchestrator-workers). Prefer the simplest style that meets the requirements, because every extra moving part costs build time, operations and reviewability.
2. Identify the building blocks (containers), their single responsibilities, and the data each one owns.
3. For each significant choice write an Architecture Decision (`AD-001`…) with the options considered, the rationale and the trade-off accepted.
4. **Technology:** use what the requirements name. Where they're silent, propose a mainstream option, label it "proposed", and list it in Assumptions. Stay cloud-neutral (for example "managed relational DB (e.g., PostgreSQL)") unless the user or the PRD names a platform. Reviewers must be able to tell a requirement from a suggestion.
5. Map every Must FR and every NFR to the components and mechanisms that satisfy it. A requirement with no home means a design gap: fix the design or raise an open question.

### Step 3: Choose the diagram set
Read `references/diagram-catalogue.md` and choose the diagrams these requirements need. The minimum is Context, Container, 2–5 Sequences, Deployment and Security (or security folded into deployment), plus a Data Model if anything is persisted. Add Component/orchestration, State and Integration views when the catalogue's conditions apply. Stay at about 12 pages or fewer; this is a *high-level* design.

### Step 4: Write the diagram spec, then generate both formats
- Write all diagrams into one JSON spec following `references/diagram-spec.md` (`assets/example-spec.json` is a working example). Use the same node id and label for a building block in every view, because the component tables and traceability matrix reference those ids.
- Put each sequence's story/FR ids in its `caption`.
- Validate, then build:
  ```bash
  python <skill-dir>/scripts/build_diagrams.py <out>/diagrams/diagrams.spec.json --check
  python <skill-dir>/scripts/build_diagrams.py <out>/diagrams/diagrams.spec.json \
      --drawio <out>/HLSA-<name>.drawio --mermaid-dir <out>/diagrams --embed <out>/HLSA-<name>.md
  ```
  Fix every reported spec error and re-run. Don't hand-write draw.io XML or Mermaid: the script keeps the two formats identical and produces valid syntax, and hand edits break that.
- Finish the draw.io pack with the official draw.io MCP server:
  ```bash
  python <skill-dir>/scripts/finalize_drawio.py <out>/HLSA-<name>.drawio --expect-pages <N> --open
  ```
  The script talks to `@drawio/mcp` itself over stdio, so the pack never passes through the conversation (a 12-page pack is about 170 KB; sending it through a tool call would waste tens of thousands of tokens). draw.io's own parser checks the file, connectors are rerouted around shapes, the page count is confirmed against the spec, and `--open` opens the whole pack in the draw.io editor so the user can review it. Use `--url-only` instead of `--open` when there's no desktop browser (remote, CI, headless). It saves the editor link to `HLSA-<name>.editor-link.txt` in both cases.
  - Exit 0 with a `WARNING` means the server couldn't run (no Node/npx, no network on the first download). The unrouted pack is still valid, so carry on and mention the warning in your reply.
  - Exit 1 means draw.io rejected the file or the page count is wrong. Fix the spec, rebuild and finalize again.
  - Run it after every rebuild: `build_diagrams.py` rewrites the `.drawio` file, which discards the routing.

### Step 5: Write the HLSA document
- Follow `assets/hlsa-template.md`: same section order and headings. Put a `<!-- diagram:<id> -->` placeholder where each diagram belongs; the `--embed` run in Step 4 fills it with the Mermaid block. You can write the document before the build, or re-run the build with `--embed` after writing it; re-running is safe.
- Explain each diagram in two to four sentences beneath it, covering what a reader should notice. Don't narrate every box.
- Fill the tables with real content from the requirements: building blocks, integrations (protocol, auth, error handling), NFR realisation (mechanism + how verified), failure modes, build sequence, risks, traceability matrix.
- Carry over the PRD's architecture-relevant open questions (cite their numbers) and add new ones that the design raises.
- **Length:** typically 8–15 pages of Markdown, scaled to the PRD. Tables over prose; no boilerplate sections. If a section genuinely doesn't apply, keep the heading and write one line saying why.

### Step 6: Save, verify and report
- **Output location:** use the path the user gives. Otherwise use `docs/architecture/<kebab-name>/` next to the requirements, containing:
  ```
  HLSA-<kebab-name>.md          architecture document with embedded Mermaid
  HLSA-<kebab-name>.drawio      single draw.io file, one page per diagram (finalized by draw.io)
  HLSA-<kebab-name>.editor-link.txt   link that opens the pack in the draw.io editor
  diagrams/diagrams.spec.json   source of truth for all diagrams
  diagrams/NN-<id>.mmd          one Mermaid file per diagram
  ```
  If files with those names exist, write `-v2`, `-v3` and so on rather than overwrite.
- **Verify** before reporting: the build printed no "NO placeholder" warning, `finalize_drawio.py` printed "draw.io check OK" with the expected page count (or a WARNING you will report), every diagram id appears in Appendix A, and every Must FR appears in the traceability matrix.
- **Reply** with the output paths, the list of draw.io pages, whether the pack was finalized and opened in draw.io, a three-to-five line summary (style, key decisions, notable technology), and the top open questions. Don't paste the document into the chat.
- Tell the user that edits made in the draw.io editor are lost when the pack is rebuilt from the spec. For lasting changes, ask Claude to change the design so the spec is updated.

### Exclude / avoid
- Don't present proposed technologies, sizes, SLAs or vendor choices as if the requirements stated them; label them "proposed" or "assumption".
- Don't go down to low-level design (class diagrams, API field lists, table DDL, code). The HLSA stops at containers, key components, interfaces and logical data.
- Don't change the requirements. If the design reveals a requirement problem, record it as an open question, because the PRD owner decides scope.
- Don't include secrets, real credentials, internal hostnames or personal data from the inputs in diagrams or text.
- Don't create one draw.io file per diagram. The user wants a single file with one page per diagram.

## 4. Data & Notes

### Bundled files: read when needed
| File | Read it when |
|---|---|
| `references/diagram-catalogue.md` | Choosing which diagrams to include (always, Step 3) |
| `references/diagram-spec.md` | Writing the JSON spec (always, Step 4) |
| `assets/example-spec.json` | You want a working spec to copy patterns from |
| `assets/hlsa-template.md` | Writing the HLSA document (always, Step 5) |
| `scripts/build_diagrams.py` | Generating the `.drawio`, the `.mmd` files and embedding Mermaid (Step 4) |
| `scripts/finalize_drawio.py` | Checking, rerouting and opening the pack through the draw.io MCP server (Step 4, after every build) |

### The draw.io MCP server
- `@drawio/mcp` is draw.io's official MCP server, run with `npx`. `finalize_drawio.py` starts it on its own, so it works whether or not the server is configured in Claude Code. `DRAWIO_MCP_CMD` overrides the command.
- When the server's tools are also loaded in the session (`mcp__drawio__list_pages`, `get_page`, `set_page`, `open_drawio_xml`, `create_drawio_file`), they're handy for one-off questions about a single page, such as "show me page 3": `get_page` gives that page's XML and `open_drawio_xml` opens it. Don't use them to generate or change the pack: content passed through a tool call costs tokens, and changes made outside the spec are lost on the next rebuild.

### Architecture patterns worth knowing for AI-enabled PRDs
- **LLM output is untrusted:** validate it (schema + business rules) before any side effect; retry once with the error feedback; route persistent failures to a human queue.
- **Route first:** a cheap classifier or rules router in front of expensive agent paths. Only send work down the agent path when it needs it.
- **Human approval gates** before irreversible, financial, customer-facing or regulated actions, built as a checkpoint + pause + resume, not a notification.
- **Tool access:** read and write tools kept separate; writes behind approval; per-user OAuth from a vault; tool outputs treated as untrusted (prompt-injection risk); idempotency keys on writes.
- **Agents:** iteration caps and token budgets, checkpointing for long runs, one owner per shared-state key, full traces, fallback to a manual queue.
- **Cost and observability:** log model id, prompt version, tokens and cost per call; prompt caching for stable prefixes; batch APIs for non-urgent volume.
- **Regulated data (PHI/PII/PCI):** minimum-necessary data flows, encryption, audit log of every access, vendor agreements (for example a BAA) shown as a dependency.

### Example: a good building-block row
| ID (diagram) | Name | Type | Responsibility | Technology | Owns data | Satisfies |
|---|---|---|---|---|---|---|
| `validator` | Invoice validator | component | Schema and business-rule checks on extracted invoices; returns errors for one retry | Pydantic (from PRD) | none | FR-009–FR-012, NFR-002 |

### Example: a good decision row
| ID | Decision | Options considered | Rationale | Trade-off accepted | Drives |
|---|---|---|---|---|---|
| AD-002 | Route claims before any agent runs | All claims to agents; rules router; LLM router | Most claims are simple; the router keeps cost at about $0.40 per claim | Router errors send complex claims down the simple path; mitigated by routing low-confidence claims as complex | FR-003, FR-004, NFR-002 |

### Edge cases
- **Several PRDs for one system:** produce one HLSA covering all of them; cite each PRD in the Source column and the traceability matrix.
- **Several unrelated systems in the input:** ask whether the user wants separate packs; default to one pack per system.
- **The PRD already prescribes an architecture** (as training case studies often do): adopt it as the baseline, record it as a decision citing the PRD, and spend your effort on the gaps: integrations, security, deployment, NFR realisation.
- **An existing HLSA is given for update:** edit it in place (new version number), update the spec and rebuild, and list what changed in the reply.
- **No Python available:** say so and ask the user to run the build command; still deliver the spec and the document.
