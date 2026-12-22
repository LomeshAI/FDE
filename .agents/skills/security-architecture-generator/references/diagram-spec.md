# Diagram Spec for `scripts/security_diagrams.py` (draw.io + Mermaid)

Write one JSON file, `diagrams/security-diagrams.json`, describing all diagrams. From that one spec the script writes two files:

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
python <skill-dir>/scripts/security_diagrams.py <out>/diagrams/security-diagrams.json <out>/diagrams
```

The script prints both file paths and the page titles. It exits non-zero with a message on unknown node ids, unknown node types, duplicate node ids, or duplicate diagram names or page titles; fix the spec and rerun.

## Top level

```json
{"file": "<product-kebab-name>-security-architecture", "diagrams": [ <diagram>, ... ]}
```

| Field | Required | Meaning |
|-------|----------|---------|
| `file` | no | Base name of the outputs, without extension (gives `<file>.drawio` and `<file>.mermaid.md`). Defaults to the spec's file name (`security-diagrams`). |
| `diagrams` | yes | Ordered list of diagrams; each becomes one page, in this order |

Required page order for a security architecture (titles start with the page ID):

| Page | Kind | Content |
|------|------|---------|
| `S-01 Trust zones` | graph | Every HLSA component and external actor placed in a zone group (`zone` set); assets marked; few arrows |
| `S-02 Data flows (DFD)` | graph, `"dfd": true` | Processes, stores, external entities, boundaries; every boundary-crossing edge labelled `F-nn …` |
| `S-03 Identity and access` | sequence | Authentication and authorisation for each actor type and service identity, with an `alt` rejection path |
| `S-04 Secrets and keys` | graph | Where each secret and key lives, who can read it, rotation, encryption at rest |
| `S-05 Network and deployment security` | graph | Network zones, ingress and egress points and the controls on them, per phase if phases differ |
| `S-06 Threats and controls` | graph | Top threats (`threat` nodes) attached to the element they target, and the controls (`control` nodes) that mitigate them |
| `S-07 <critical flow> attack path` | sequence (optional, recommended for LLM systems) | A misuse case such as prompt injection or a forged request, showing where each control stops it |

## Graph diagram (context, container, deployment)

| Field | Required | Meaning |
|-------|----------|---------|
| `name` | yes | Page identifier, unique in the spec, e.g. `context` |
| `title` | no | Page (tab) title shown in draw.io; defaults to `name`. Keep it short and lead with the diagram ID, e.g. `D-01 System context`. Must be unique. |
| `kind` | no | `graph` (default) |
| `direction` | no | `LR` (layers are columns, default) or `TB` (layers are rows) |
| `nodes` | yes | List of nodes |
| `groups` | no | Trust boundaries drawn around member nodes (zones, VPC, subnets) |
| `dfd` | no | `true` on the data-flow page: `check_security_doc.py` then requires every edge between different top-level groups to start with an `F-nn` label |
| `edges` | no | Arrows between nodes |
| `legend` | no | List of short strings shown in a legend box |

**Node:** `id`, `label`, `type`, `layer` (column/row index, 0-based), `order` (position within the layer; decimals such as 0.5 allowed), optional `tech` (shown in small text, e.g. "PostgreSQL 16"), optional `group`, optional `style` (extra draw.io style).

**Node types:** `person`, `app` (UI), `service`, `ai` (LLM/agent), `datastore`, `queue`, `external` (third-party, dashed), `security` (IdP, vault, WAF, KMS), `network` (load balancer, gateway, NAT), `system` (the whole system), `threat` (red hexagon, label `T-nn …`), `control` (green rounded box, label `SC-nn …`).

**Group:** `id`, `label`, optional `zone` (`untrusted`, `third-party`, `edge`, `app`, `data`, `mgmt`: colours the boundary by trust level in draw.io and Mermaid), optional `parent` (nest a group inside another), optional `style`. Start the label with the zone ID, e.g. `Z-04 Application`. A group's box is computed from its member nodes, so keep a group's members in contiguous layers/orders; if two groups' members interleave, their boxes will overlap.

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
{"file": "gym-class-booking-app-security-architecture",
 "diagrams": [
  {"name": "dfd", "title": "S-02 Data flows (DFD)", "dfd": true, "direction": "LR",
   "groups": [
     {"id": "inet", "label": "Z-01 Untrusted", "zone": "untrusted"},
     {"id": "app", "label": "Z-04 Application", "zone": "app"},
     {"id": "data", "label": "Z-05 Restricted data", "zone": "data"}],
   "nodes": [
     {"id": "member", "label": "Gym member", "type": "person", "layer": 0, "order": 0, "group": "inet"},
     {"id": "api", "label": "C-04 Booking API", "type": "service", "layer": 1, "order": 0, "group": "app"},
     {"id": "db", "label": "PostgreSQL", "type": "datastore", "tech": "Confidential, encrypted", "layer": 2, "order": 0, "group": "data"}],
   "edges": [
     {"from": "member", "to": "api", "label": "F-01 HTTPS: booking request + JWT [Internal]"},
     {"from": "api", "to": "db", "label": "F-02 TLS: member and booking rows [Confidential]"}]},
  {"name": "threats", "title": "S-06 Threats and controls", "direction": "LR",
   "nodes": [
     {"id": "t1", "label": "T-01 Stolen token replayed on F-01", "type": "threat", "layer": 0, "order": 0},
     {"id": "api", "label": "C-04 Booking API", "type": "service", "layer": 1, "order": 0},
     {"id": "sc1", "label": "SC-03 Short-lived JWT + refresh rotation", "type": "control", "layer": 2, "order": 0}],
   "edges": [
     {"from": "t1", "to": "api", "label": "targets"},
     {"from": "sc1", "to": "t1", "label": "mitigates", "dashed": true}]}
]}
```
