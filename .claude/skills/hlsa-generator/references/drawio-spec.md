# Diagram Spec for `scripts/drawio_from_spec.py` (draw.io + Mermaid)

Write one JSON file, `diagrams/hlsa-diagrams.json`, describing all diagrams. From that one spec the script writes two files:

- `<file>.drawio`: **one** draw.io file, one page (tab) per diagram in the order listed, for visual review and editing.
- `<file>.mermaid.md`: the same diagrams as Mermaid, one heading (the page title) and one ```` ```mermaid ```` block per diagram, in the same order with the same ids and labels. This is the copy for engineering implementation: it is text that engineers and coding agents can read and diff, and it renders on GitHub, GitLab and in IDEs. Paste each block into the HLSA under its diagram reference.

Keeping the spec next to the output lets anyone regenerate or tweak the diagrams later. Change the spec, not the outputs, so the draw.io and Mermaid versions stay identical.

How the spec maps to Mermaid:

| Spec | Mermaid |
|------|---------|
| graph diagram | `flowchart LR` or `flowchart TB` (from `direction`) |
| group (and `parent`) | `subgraph` (nested) with a dashed border |
| node type | shape plus a `classDef` with the draw.io colours: person stadium, service rounded, ai hexagon, datastore cylinder, queue flag, security double-border box, network trapezoid; external is dashed grey |
| node `tech` | second line of the label, in small type |
| edge `dashed` / `both` | `-.->` / `<-->` (`<-.->` for both) |
| sequence diagram | `sequenceDiagram` with `autonumber` when `numbered`; `person` participants become `actor` |
| message `reply` / `note` | `-->>` / `Note right of <target>` |
| message `alt` | `alt <label>` block. It runs until the next `alt`, a message with `alt_end: true`, or the end of the diagram |
| `legend` | bullet list under the block |

Ids are made Mermaid-safe (non-alphanumerics become `_`, reserved words such as `end` get a trailing `_`), so ids like `api-gw` still work.

```bash
python <skill-dir>/scripts/drawio_from_spec.py <out>/diagrams/hlsa-diagrams.json <out>/diagrams
```

The script prints both file paths and the page titles. It exits non-zero with a message on unknown node ids, unknown node types, duplicate node ids, or duplicate diagram names or page titles; fix the spec and rerun.

## Top level

```json
{"file": "<product-kebab-name>-architecture", "diagrams": [ <diagram>, ... ]}
```

| Field | Required | Meaning |
|-------|----------|---------|
| `file` | no | Base name of the outputs, without extension (gives `<file>.drawio` and `<file>.mermaid.md`). Defaults to the spec's file name (`hlsa-diagrams`). |
| `diagrams` | yes | Ordered list of diagrams; each becomes one page, in this order |

Recommended page order: system context, containers, sequence flows, deployment, then any extras (data flow, state machine).

## Graph diagram (context, container, deployment)

| Field | Required | Meaning |
|-------|----------|---------|
| `name` | yes | Page identifier, unique in the spec, e.g. `context` |
| `title` | no | Page (tab) title shown in draw.io; defaults to `name`. Keep it short and lead with the diagram ID, e.g. `D-01 System context`. Must be unique. |
| `kind` | no | `graph` (default) |
| `direction` | no | `LR` (layers are columns, default) or `TB` (layers are rows) |
| `nodes` | yes | List of nodes |
| `groups` | no | Boundaries drawn around member nodes (trust zones, VPC, subnets, the system boundary) |
| `edges` | no | Arrows between nodes |
| `legend` | no | List of short strings shown in a legend box |

**Node:** `id`, `label`, `type`, `layer` (column/row index, 0-based), `order` (position within the layer; decimals such as 0.5 allowed), optional `tech` (shown in small text, e.g. "PostgreSQL 16"), optional `group`, optional `style` (extra draw.io style).

**Node types:** `person`, `app` (UI), `service`, `ai` (LLM/agent), `datastore`, `queue`, `external` (third-party, dashed), `security` (IdP, vault, WAF), `network` (load balancer, gateway), `system` (the whole system on a context diagram).

**Group:** `id`, `label`, optional `parent` (nest a group inside another), optional `style`. A group's box is computed from its member nodes, so keep a group's members in contiguous layers/orders; if two groups' members interleave, their boxes will overlap.

**Edge:** `from`, `to`, optional `label` (protocol and purpose, e.g. "HTTPS/JSON: book class"), `dashed: true` for async or optional flows, `both: true` for two-way.

Layout tips:
- Put people in layer 0, the UI next, then services, then data stores and externals, so arrows flow one way.
- Space orders 0, 1, 2 … for a column; use .5 to slot a node between two others.
- Keep diagrams under ~15 nodes. Split a crowded diagram into two pages rather than one crowded page.

## Sequence diagram

| Field | Required | Meaning |
|-------|----------|---------|
| `name`, `title` | as above | |
| `kind` | yes | `sequence` |
| `participants` | yes | Ordered list of `{id, label, type}` (left to right) |
| `messages` | yes | Ordered list of messages |
| `numbered` | no | Prefix messages with step numbers (default true) |

**Message:** `from`, `to`, `label`, optional `reply: true` (dashed return), optional `note` (annotation at right), optional `alt` (starts a highlighted band labelled e.g. "alt: source system timeout" before this message, for error or alternative paths; in Mermaid an `alt` block), optional `alt_end: true` (closes the Mermaid `alt` block after this message so later happy-path steps sit outside it; set it whenever more steps follow the error path).

## Example

```json
{"file": "gym-class-booking-app-architecture",
 "diagrams": [
  {"name": "context", "title": "D-01 System context", "direction": "LR",
   "nodes": [
     {"id": "member", "label": "Gym member", "type": "person", "layer": 0, "order": 0},
     {"id": "staff", "label": "Front-desk staff", "type": "person", "layer": 0, "order": 1},
     {"id": "sys", "label": "Class Booking Platform", "type": "system", "layer": 1, "order": 0.5},
     {"id": "mms", "label": "Membership system", "type": "external", "layer": 2, "order": 0},
     {"id": "push", "label": "APNs / FCM", "type": "external", "layer": 2, "order": 1}],
   "edges": [
     {"from": "member", "to": "sys", "label": "Mobile app (HTTPS)"},
     {"from": "staff", "to": "sys", "label": "Web console (HTTPS)"},
     {"from": "sys", "to": "mms", "label": "REST: membership status"},
     {"from": "sys", "to": "push", "label": "Push reminders", "dashed": true}]},
  {"name": "seq-book", "title": "D-03 Book a class (full-class path)", "kind": "sequence",
   "participants": [
     {"id": "app", "label": "Mobile app", "type": "app"},
     {"id": "api", "label": "Booking API", "type": "service"},
     {"id": "db", "label": "PostgreSQL", "type": "datastore"}],
   "messages": [
     {"from": "app", "to": "api", "label": "POST /bookings (Idempotency-Key)"},
     {"from": "api", "to": "db", "label": "lock class row, check capacity"},
     {"from": "api", "to": "app", "label": "201 Created", "reply": true},
     {"from": "api", "to": "app", "label": "409 Class full, offer waitlist", "reply": true, "alt": "alt: class at capacity"}]}
]}
```
