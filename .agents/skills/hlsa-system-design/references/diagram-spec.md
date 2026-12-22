# Diagram spec format (`diagrams.spec.json`)

`scripts/build_diagrams.py` turns this one JSON file into **both** a multi-page `.drawio` file and one Mermaid `.mmd` file per diagram. Editing the spec and re-running the script is the only way the two stay in sync, so never hand-edit the generated `.drawio` or `.mmd` files as the source of truth.

A complete working example covering every diagram type: `assets/example-spec.json`.

## Contents
1. Top level
2. `graph` diagrams (context, container, component, deployment, security, integration, flow)
3. `state` diagrams
4. `er` diagrams
5. `sequence` diagrams
6. Layout tips
7. Running the script and common errors

---

## 1. Top level
```json
{
  "system": "Name of the system",
  "diagrams": [ { "id": "context", "type": "graph", "title": "System Context", "caption": "optional subtitle", ... } ]
}
```
- `id`: letters, digits and `_`, starting with a letter; unique. It becomes the Mermaid file name (`NN-<id>.mmd`) and the Markdown placeholder `<!-- diagram:<id> -->`.
- `type`: `graph` | `state` | `er` | `sequence`.
- `title`: becomes the draw.io page name, prefixed with its number (`1. System Context`).
- Diagram order in the list = page order in draw.io = numbering of the `.mmd` files.

Avoid Mermaid keywords as any id (`end`, `graph`, `subgraph`, `style`, `class`, `state`, `note`, `loop`, `alt`, `opt`, `par`, `and`, …). The script rejects them.

## 2. `graph` diagrams
```json
{
  "id": "containers", "type": "graph", "title": "Container Architecture", "direction": "LR",
  "groups": [ {"id": "core", "label": "Claims Platform", "style": "boundary"} ],
  "nodes": [
    {"id": "api", "kind": "container", "label": "Claims API", "tech": "FastAPI", "desc": "Intake and status", "group": "core"}
  ],
  "edges": [
    {"from": "api", "to": "db", "label": "reads/writes", "tech": "SQL/TLS", "kind": "sync"}
  ]
}
```
**Node `kind`** (sets shape and colour in both outputs):

| kind | Use for | draw.io look |
|---|---|---|
| `person` | Human users, roles | Actor figure |
| `system` | The system in scope (context view) | Dark blue box |
| `external` | Systems you don't own | Grey box |
| `container` | Deployable app/service/agent | Blue box |
| `component` | Part inside a container | Light blue box |
| `ui` | Web/mobile front end | Rounded blue box |
| `ai` | LLM / model / agent runtime | Purple box |
| `database` | Relational / document DB | Cylinder |
| `queue` | Queue, topic, event bus | Horizontal cylinder |
| `storage` | File / object storage | Document shape |
| `gate` | Decision point, approval gate | Orange diamond |
| `human` | Human-in-the-loop step / queue | Pale orange rounded box |
| `infra` | Hosts, clusters, gateways, vaults, IdP | Light grey box |
| `note` | Callout text | Yellow note |

Optional node fields: `tech` (shown as *[tech]*), `desc` (small text, draw.io only), `group`, `layer` (force the column/row; integer, 0 = first), `order` (position within its layer).

**Group `style`:** `boundary` (blue dashed, system boundary), `trust` (red dashed, a security trust boundary), `zone` (grey filled, a network zone, cloud account, subnet or environment), `external` (grey dashed, third parties). Groups are one level deep. For nesting (cloud › VPC › subnet), flatten it into the label, for example `"AWS eu-west-1 / VPC / private subnet"`.

**Edge `kind`:** `sync` (solid arrow, request/response), `async` (dashed open arrow, events and messages), `data` (thick green, bulk data flow), `return` (dashed grey, response worth showing). Optional `label`, `tech` (protocol, shown in brackets).

`legend` (default `true`) adds a legend of the node kinds used to the draw.io page.

## 3. `state` diagrams
```json
{
  "id": "claim_states", "type": "state", "title": "Claim Lifecycle", "direction": "LR",
  "nodes": [ {"id": "s0", "kind": "start"}, {"id": "triaged", "label": "Triaged"}, {"id": "s1", "kind": "end"} ],
  "edges": [ {"from": "s0", "to": "triaged"}, {"from": "triaged", "to": "s1", "label": "approved"} ]
}
```
Node kinds: `start`, `end`, `state` (default). Both start and end render as `[*]` in Mermaid.

## 4. `er` diagrams
```json
{
  "id": "data_model", "type": "er", "title": "Logical Data Model",
  "nodes": [
    {"id": "CLAIM", "fields": [
      {"name": "claim_id", "type": "uuid", "key": "PK"},
      {"name": "policy_id", "type": "uuid", "key": "FK", "note": "from policy admin"}
    ]}
  ],
  "edges": [ {"from": "POLICY", "to": "CLAIM", "card": "1:N", "label": "covers"} ]
}
```
- Entity ids: UPPER_SNAKE_CASE by convention.
- Field `type`: one word (`uuid`, `string`, `decimal`, `int`, `timestamp`, `json`, `enum`…). `key`: `PK`, `FK`, `UK` or a comma list.
- `card` = `<from side>:<to side>`, each one of `1`, `0..1`, `N` (zero or many), `0..N`, `1..N`.

## 5. `sequence` diagrams
```json
{
  "id": "seq_triage", "type": "sequence", "title": "Sequence: triage a complex claim",
  "participants": [
    {"id": "Adj", "label": "Adjuster", "kind": "actor"},
    {"id": "Orc", "label": "Orchestrator", "kind": "ai"},
    {"id": "DB", "label": "Checkpoint store", "kind": "database"},
    {"id": "Leg", "label": "Legacy claims", "kind": "external"}
  ],
  "steps": [
    {"from": "Leg", "to": "Orc", "msg": "new claim event", "kind": "async"},
    {"note": "Iteration cap 10", "over": ["Orc"]},
    {"block": "alt", "branches": [
      {"label": "simple", "steps": [ ... ]},
      {"label": "complex", "steps": [ ... ]}
    ]},
    {"block": "loop", "branches": [ {"label": "each worker", "steps": [ ... ]} ]}
  ]
}
```
- Participant `kind`: `actor`, `ai`, `external`, `database`, or omitted (service).
- Message `kind`: `sync` (`->>`), `async` (`-)`), `return` (`-->>`). Messages are auto-numbered identically in both outputs (`"autonumber": false` to disable).
- Blocks: `alt` (branches = if / else), `opt` (one branch), `loop` (one branch), `par` (branches run in parallel). Blocks nest.
- `note.over`: one or two participant ids.
- Keep message text short (under ~60 characters) and avoid `;` and `#`. The script replaces them for Mermaid, but readers lose meaning.

## 6. Layout tips
- The layout is automatic: graph nodes are placed in layers along `direction` (`LR` = left to right, `TB` = top to bottom) by following edges. Each group (and each ungrouped node) is packed as a block next to the nodes that feed it. Group boxes never overlap each other or swallow non-member nodes, and blocks whose layers don't overlap share space, so the page stays compact.
- If something sits in an odd place, set `"layer"` on a few nodes rather than adding fake edges.
- Keep each graph to about 15 nodes or fewer. Split larger ones (for example one container view plus one component view per complex container) because crowded diagrams don't get read.
- Back-edges (responses) don't affect layering; mark them `"kind": "return"` so they read as responses.
- The draw.io output is fully editable; people may tidy it by hand afterwards. Mermaid layout is Mermaid's own.

## 7. Running the script
```bash
python <skill>/scripts/build_diagrams.py diagrams/diagrams.spec.json --check            # validate only
python <skill>/scripts/build_diagrams.py diagrams/diagrams.spec.json \
    --drawio HLSA-<name>.drawio --mermaid-dir diagrams --embed HLSA-<name>.md
```
Then finish the draw.io file with the official draw.io MCP server (checks it with draw.io's parser, reroutes connectors around shapes, opens it in the editor):
```bash
python <skill>/scripts/finalize_drawio.py HLSA-<name>.drawio --expect-pages <N> --open      # or --url-only
```

`--embed` replaces each `<!-- diagram:<id> -->` placeholder in the Markdown with a `mermaid` code block wrapped in `<!-- diagram:<id> -->` … `<!-- /diagram:<id> -->`. Re-running replaces the blocks in place, so it's safe to run again after editing the spec. It prints any diagram that had no placeholder.

Common errors and fixes:
| Message | Fix |
|---|---|
| `unknown 'to' node` | The edge references an id that isn't in `nodes` (check spelling and case) |
| `is a Mermaid keyword` | Rename the id (`end` → `end_state`) |
| `references unknown group` | Add the group to `groups` or fix the id |
| `card must be like '1:N'` | Use the cardinality tokens listed in section 4 |
