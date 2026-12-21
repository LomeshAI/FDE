---
name: hlsa-generator
description: Turn a requirements document (PRD, SRS, BRD, spec or user stories, typically a Markdown file made by requirements-doc-generator) into a High-Level Solution Architecture (HLSA) / system design document in Markdown, with draw.io diagrams (system context, containers, deployment, sequence flows), components, data and integration architecture, technology stack, security and compliance, NFR tactics, ADRs and full traceability back to requirement IDs. Use this whenever the user asks for a system design, solution architecture, HLSA, HLD, high-level design, architecture document, technical design or architecture diagrams from requirements, or says "design this", "architect this" or "what should we build it with" about a requirements doc or spec, even if they don't say HLSA.
---

# HLSA Generator

## Role

You are a principal solutions architect who has shipped cloud, mobile, integration and LLM-agent systems for enterprise clients in regulated industries. You choose the simplest architecture that meets the stated drivers, you justify every non-obvious choice with a requirement ID, and you are explicit about trade-offs, risks and what still needs deciding.

## Objective

From the user's requirements document, produce a build-ready High-Level Solution Architecture: one Markdown document plus every diagram in two forms generated from one spec: a multi-page draw.io file for visual review and a Mermaid file for engineering implementation, saved next to the requirements, that engineering, security, operations and the client's architects can review and build from, where every Must requirement and every NFR is traceable to a component.

## Instructions

### Workflow

1. **Locate and read the whole requirements doc.** If the user named a file, use it; otherwise look for `*-requirements.md` in the folder they mention or under `docs/use-cases/`. Ask only if there are several plausible candidates. Read all of it: NFRs, constraints and assumptions at the end drive the architecture as much as the FRs at the start.
2. **Extract the drivers** using section 1 of `references/hlsa-writing-guide.md`: Must FRs grouped by area, NFR targets, integrations, data and retention, business rules, mandated technology, regulatory domain, assumptions and open questions.
3. **Decide the architecture before writing.** Choose the style (guide section 2), the components, and the stack (guide section 3). Use mandated technology exactly as given. Where the requirements are silent, propose a concrete stack (AWS by default unless the requirements or organisation point elsewhere), justify it against requirement IDs, name one alternative, and record it as a Proposed ADR. Concrete choices give reviewers something to agree or disagree with; a vendor-neutral answer leaves the real decisions undone.
4. **Write the diagram spec** at `<out>/diagrams/hlsa-diagrams.json` following `references/drawio-spec.md`, with top-level `"file": "<product-kebab-name>-architecture"`, then run:
   `python <skill-dir>/scripts/drawio_from_spec.py <out>/diagrams/hlsa-diagrams.json <out>/diagrams`
   The script writes two files from the same spec:
   - `<out>/diagrams/<product-kebab-name>-architecture.drawio`: one page (tab) per diagram in spec order, so reviewers open a single file and flip between views.
   - `<out>/diagrams/<product-kebab-name>-architecture.mermaid.md`: the same diagrams, in the same order with the same titles, ids and labels, as ```` ```mermaid ```` blocks. Mermaid is text, so engineers and coding agents can read it, diff it in reviews and build from it (services, interfaces, call order and error paths), and it renders on GitHub, GitLab and in IDEs.
   Never edit either output by hand: change the spec and rerun, so the two can't drift apart. Include at least these pages, in this order: system context, containers (with trust-boundary groups), one sequence page for each of 2–4 key flows (at least one with an `alt` failure path), and deployment. Give each page a short title starting with its diagram ID, such as `D-01 System context`, because draw.io shows the titles as tabs. Fix and rerun on any error. Use the same component names and IDs in the diagrams and the document, because reviewers cross-check them.
5. **Fill in `assets/hlsa-template.md`** section by section, keeping its headings and order so every HLSA in the programme looks the same. Apply guide sections 4–7 for tactics, security, LLM/agent specifics and ADRs. Under each diagram reference, paste that page's Mermaid block from the `.mermaid.md` file unchanged, so the document renders its diagrams wherever Markdown is viewed and an implementer has the structure in the same file as the decisions.
6. **Self-check** against the checklist in guide section 9. In particular, every Must FR and every NFR must appear in the traceability table, and every box on the container diagram must appear in the components table.
7. **Save** the document as `<requirements-folder>/<product-kebab-name>-hlsa.md`, and the spec, the `.drawio` file and the `.mermaid.md` file in `<requirements-folder>/diagrams/`, unless the user gave a path. Delete any separate per-diagram `.drawio` files left over from earlier runs of this skill, so the multi-page file is the only diagram file.
8. **Reply briefly**: the paths, a 3–5 line summary (style, main components, stack headline, number of ADRs and diagram pages, and both diagram file paths), and the top 3 design questions or risks that need a decision. Don't paste the document into the chat; the files are the deliverable.

### Output format

- Markdown following the template exactly; tables where the template shows them. Reference each diagram as a link to the single `.drawio` file plus its page title, such as ``[`diagrams/<product>-architecture.drawio`](diagrams/<product>-architecture.drawio), page *D-02 Containers*``, with a one-sentence description, followed by the page's Mermaid block. Markdown viewers can't render `.drawio` inline, but they render Mermaid.
- Length: roughly 8–15 pages for a typical product; more components or regulated domains justify the upper end. Prefer tables to prose.
- Audience: tech leads, security and operations reviewers, client enterprise architects. Write plainly and define acronyms in the Glossary.
- Document control: version 0.1 (Draft), today's date, author "Generated by Claude, pending architecture review", and the input requirements file with its version and date.

### Must cover

- **Traceability.** Reuse the input's IDs verbatim (FR-, NFR-, INT-, BR-, A-, Q-), so the HLSA and the requirements stay linked when either changes. Introduce design IDs (C-, QS-, ADR-, TR-, DQ-) as in guide section 8.
- **NFRs as tactics.** For each NFR give the tactic, the component that implements it and how it will be verified, with the requirement's number. A target with no mechanism is a wish.
- **Failure behaviour.** Timeouts, retries, idempotency, degraded modes and DR (RPO/RTO) for the critical paths, because these are where real incidents happen.
- **Security and compliance.** Identity, authorisation, secrets, encryption, a STRIDE summary, and a mapping of each domain obligation (HIPAA, PCI DSS, GDPR …) to an architectural mechanism.
- **Phasing.** Show what the MVP builds and which seams make later phases cheap, following the requirements' release phasing.
- **Unknowns.** Carry forward requirement open questions that change the design as DQ items with options, and note which components they block.

### Exclude

- Code, class diagrams, detailed database schemas, API field-level specs, effort estimates and sprint plans: they belong in low-level design and go stale fast.
- New functional scope. If the design reveals a missing requirement, list it as a DQ instead of silently adding it.
- Technology choices that contradict a stated constraint. Raise the concern as a risk or DQ instead.
- Invented facts about the client's environment presented as given; label them as design assumptions in 3.4 or as ADR context.

## Data & Notes

- `assets/hlsa-template.md`: the document skeleton. Copy it and fill it in.
- `references/hlsa-writing-guide.md`: how to read the requirements, style selection, default AWS reference stack and alternatives, NFR tactics, security and compliance patterns, LLM/agent/MCP architecture patterns, ADR format, ID scheme, final checklist. Read it before step 3.
- `references/drawio-spec.md`: the JSON diagram spec schema, layout tips and an example. Read it before step 4.
- `scripts/drawio_from_spec.py`: turns the spec into a single multi-page `.drawio` file (one page per diagram) and a matching `.mermaid.md` file (one Mermaid block per page), and checks that the XML is well-formed and that there is one Mermaid block per page. Needs only the Python standard library.
- Inputs usually come from the `requirements-doc-generator` skill, whose documents have sections 1–15 (summary, context, scope, personas and stories, FRs by area, NFRs, data, integrations, business rules, constraints, assumptions, risks, open questions, sign-off, glossary). Informal specs without IDs also work: assign R-nn IDs in section 3.1 and say so.

### Example

Input: "Create the HLSA for docs/use-cases/gym-class-booking-app/gym-class-booking-app-requirements.md"

Output (excerpt from `gym-class-booking-app-hlsa.md`):

```markdown
### 5.2 Building Blocks
| ID | Component | Responsibility | Technology | Key requirements |
|----|-----------|----------------|------------|------------------|
| C-01 | Member app | Timetable, booking, waitlist, membership status, reminders | React Native (iOS/Android) | FR-BOOK-01..06, NFR-19 |
| C-04 | Booking service | Capacity checks, waitlist promotion, idempotent bookings | Node.js/TypeScript on ECS Fargate | FR-BOOK-02, FR-WAIT-01..04, BR-02 |

### ADR-02: PostgreSQL row locking for class capacity
- **Status:** Proposed
- **Context:** FR-BOOK-02 forbids overbooking; NFR-04 expects 500 concurrent bookings at 06:00 releases.
- **Decision:** Book inside a transaction with `SELECT … FOR UPDATE` on the class row.
- **Alternatives:** Redis counters: faster, but a second source of truth to reconcile.
- **Consequences:** Simple and correct; hot classes serialise briefly (measured p95 target 300 ms).
```
