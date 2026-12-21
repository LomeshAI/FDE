# HLSA: Training Path Progress MCP Server

| Field | Value |
|---|---|
| Document type | High-Level Solution Architecture |
| Status | Draft |
| Version | 0.1 |
| Date | 2026-12-21 |
| Author | Prepared by Claude for the requester |
| Source requirements | `requirements/PRD-training-path-progress-mcp-server.md` v0.1; implemented baseline in `mcp-server/` |
| Diagram pack | `HLSA-training-path-progress-mcp-server.drawio` (10 pages) · Mermaid sources in `diagrams/` |

## 1. Executive Summary
The Training Path Progress MCP Server gives an AI client (Claude Code) six tools to browse training modules, read their content, search, see learner progress, record progress and raise follow-ups. The architecture is a **single local process started by the client over stdio**, written in Python on MCP SDK 2.x (`MCPServer`), with modules as Markdown files and progress in one JSON file. Writes are guarded by an explicit `confirm=true` gate, prerequisite rules and idempotency keys, and every result passes a redactor that masks secret environment values. The top risk is the file-based progress store: it is fine for one user on one machine but does not support shared, multi-user tracking (OQ-2).

## 2. Architectural Drivers
### 2.1 Key functional drivers
| Req ID | Requirement (short) | Architectural impact |
|---|---|---|
| FR-001–FR-006 | Read tools: list, get, progress, search | Read path separated from write path; tools marked read-only so clients can call them freely |
| FR-002 | Paginate list and search | Shared cursor/limit helper with a hard maximum (50) |
| FR-007, FR-008 | Write tools: record progress, create follow-up | A write path with its own gate, rules and storage |
| FR-009 | Explicit confirmation on writes | `confirm` parameter: without it the tool returns a preview and writes nothing |
| FR-012, FR-013 | Secrets from environment only, never in output | Central redactor on every result; logs to stderr without values |
| FR-014, FR-015 | stdio transport, registered in `mcp.json` | Client spawns the process; no network listener, no auth server |
| FR-017 | Prerequisites before completion | Business-rule component reads module front matter |
| FR-018 | Retry-safe follow-ups | Idempotency key = hash(title, learner, module) |

### 2.2 Quality attributes (from NFRs)
| NFR ID | Attribute | Target | Architectural response (see §12) |
|---|---|---|---|
| NFR-001 | Performance | p95 read tool ≤ 2 s (inferred) | Local file reads, no network on read path |
| NFR-002 | Security | 0 secrets in output or logs | Redactor + stderr-only logging + automated scan in test |
| NFR-003 | Security | `.env` never committed | `.gitignore` entries; secrets loaded only into the environment |
| NFR-004 | Security | Reads never modify; writes only after confirm | Tool annotations + `confirm` gate |
| NFR-005 | Reliability | One tool failure does not stop the server | Errors become `ToolError` results; process keeps running |
| NFR-006 | Usability | 5 multi-call eval questions correct | Descriptive tool docstrings, actionable errors; `tests/evaluation.md` |
| NFR-007 | Maintainability | Setup ≤ 15 min (inferred) | One venv, one dependency, README steps |
| NFR-008 | Compatibility | Windows 11 + Claude Code | Pure Python, relative paths, stdio |

### 2.3 Constraints
- Python (FastMCP lineage) or TypeScript SDK; stdio only (PRD §13). Python chosen (AD-001).
- No authentication UI, no hosted multi-tenant deployment, no content editing (PRD §3 Non-Goals).
- Beads follow-ups need `bd` and Dolt on PATH (PRD §13).

## 3. Architecture Principles and Key Decisions
### 3.1 Principles
- **Simplest thing that meets the PRD:** one process, files on disk, no database server, because the scope is one team on local machines.
- **Model output is untrusted:** every tool argument is schema-validated, and every write needs explicit confirmation, because the model may call tools the user did not intend.
- **Read and write paths are separate:** read tools carry `read_only_hint`, write tools do not, so clients can apply their own approval policies.
- **Nothing secret leaves the process:** output is redacted centrally rather than relying on each tool to be careful.
- **Content is data in the repo:** modules are Markdown files that trainers edit with normal git review.

### 3.2 Decisions
| ID | Decision | Options considered | Rationale | Trade-off accepted | Drives |
|---|---|---|---|---|---|
| AD-001 | Python on MCP SDK 2.x `MCPServer` | Python SDK 2.x; pinned 1.x FastMCP; TypeScript SDK | PRD allows Python; 2.x is current; schemas generated from type hints | 2.x renamed FastMCP and changed APIs, so older examples need adapting | FR-010, FR-014 |
| AD-002 | stdio transport, client-spawned process | stdio; streamable HTTP | PRD requires stdio; no ports, no auth server, process lifetime tied to client | One user per process; no shared server | FR-014, FR-015 |
| AD-003 | Modules as Markdown with front matter | Markdown files; JSON catalogue; database | Readable, diffable, reviewable in git; matches repo's docs style | Parsing is simple key:value, not full YAML; format must be followed | FR-001, FR-003, FR-006 |
| AD-004 | Progress in one JSON file with lock and atomic replace | JSON file; SQLite; beads; external DB | Zero setup, human-readable, enough for one user | No concurrent multi-process writes; not shared across machines | FR-005, FR-007 |
| AD-005 | Confirmation as a tool parameter (`confirm=true`), preview otherwise | Parameter; MCP elicitation; client approval only | Works with every client; the preview shows the exact change | Relies on the model asking the user before setting `confirm` | FR-009, NFR-004 |
| AD-006 | Idempotency key from title + learner + module | Hash key; client-supplied key; none | Retry-safe without client changes | Two genuinely different tasks with the same title collide | FR-018 |
| AD-007 | Follow-ups: local by default, beads via `bd` CLI subprocess | Local only; beads CLI; Jira REST | Local always works; beads is already the team tracker; CLI avoids coupling to Dolt internals | Depends on `bd` on PATH; Jira not built (OQ-4) | FR-008 |
| AD-008 | Central output redaction of secret-named env values | Central redactor; per-tool care; no secrets in env | One place to test; catches secrets that reach stored data (for example notes) | Only masks values ≥ 6 chars from secret-looking variable names | FR-013, NFR-002 |
| AD-009 | Learner identity passed as a tool parameter | Parameter; env-configured identity; auth | Authentication is out of scope | Anyone using the client can act as any learner (OQ-5) | FR-005, BR-003 |

## 4. System Context
<!-- diagram:context -->
```mermaid
%% System Context: Who uses the server and what it connects to
flowchart LR
    learner(["Learner"]):::person
    trainer(["Trainer"]):::person
    maintainer(["Maintainer"]):::person
    client[["AI client<br/><i>[Claude Code]</i>"]]:::external
    tps["Training Path Progress MCP Server"]:::system
    repo[["Training repo<br/><i>[git]</i>"]]:::external
    beads[["Beads tracker<br/><i>[bd CLI + Dolt]</i>"]]:::external
    jira[["Jira<br/><i>[future]</i>"]]:::external
    learner -->|"asks questions"| client
    trainer -->|"asks questions"| client
    maintainer -->|"authors modules"| repo
    client -->|"tool calls [MCP / stdio]"| tps
    tps ==>|"reads module files"| repo
    tps -->|"create bead [CLI subprocess]"| beads
    tps -.->|"create issue (not built)"| jira
    classDef external fill:#999999,stroke:#6B6B6B,color:#fff
    classDef person fill:#08427B,stroke:#073B6F,color:#fff
    classDef system fill:#1168BD,stroke:#0B4884,color:#fff
```
<!-- /diagram:context -->

Learners and trainers never call the server directly: they talk to the AI client, which starts the server and calls its tools over MCP/stdio. The server reads module content from the training repo and can create beads through the `bd` CLI. Jira is shown as a possible future follow-up target and is not built (OQ-4).

## 5. Logical Architecture
<!-- diagram:containers -->
```mermaid
%% Logical Architecture: Building blocks on the user's workstation
flowchart LR
    subgraph host["Developer workstation"]
        client[["AI client<br/><i>[Claude Code]</i>"]]:::external
        server["MCP server process<br/><i>[Python 3 / MCP SDK 2.x MCPServer]</i>"]:::container
        modules_store[/"Module files<br/><i>[Markdown + front matter]</i>"\]:::storage
        progress_store[("Progress store<br/><i>[JSON file]</i>")]:::database
        env["Environment variables"]:::infra
    end
    subgraph ext["External"]
        bd_cli[["bd CLI<br/><i>[beads + Dolt]</i>"]]:::external
    end
    client -->|"JSON-RPC tool calls [MCP / stdio]"| server
    server ==>|"read"| modules_store
    server -->|"read / atomic write"| progress_store
    env -->|"config at start"| server
    server -->|"bd create [subprocess]"| bd_cli
    classDef container fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef database fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef external fill:#999999,stroke:#6B6B6B,color:#fff
    classDef infra fill:#F5F5F5,stroke:#666666,color:#333
    classDef storage fill:#438DD5,stroke:#3C7FC0,color:#fff
```
<!-- /diagram:containers -->

Everything runs on the user's workstation. There is one deployable unit, the server process; the module files and progress file are its data. Configuration and any secrets arrive as environment variables when the client starts the process. The only external call is the optional `bd` subprocess.

### 5.1 Building blocks
| ID (diagram) | Name | Type | Responsibility | Technology | Owns data | Satisfies |
|---|---|---|---|---|---|---|
| `client` | AI client | external | Starts the server, calls tools, asks the user to confirm writes | Claude Code | none | FR-015 |
| `server` | MCP server process | container | Hosts the six tools over stdio | Python 3, MCP SDK 2.x (`server.py`) | none (uses stores below) | FR-001–FR-018 |
| `modules_store` | Module files | store | Source of module content and prerequisites | Markdown + front matter, `data/modules/` | MODULE, PREREQUISITE | FR-001, FR-003, FR-006 |
| `progress_store` | Progress store | store | Learner status per module, local follow-ups | JSON file, `data/progress.json` (gitignored; seeded from `progress.sample.json`) | LEARNER, MODULE_PROGRESS, FOLLOWUP | FR-005, FR-007, FR-008 |
| `env` | Environment variables | infra | Config (`TRAINING_DATA_DIR`, `TRAINING_BD_PATH`) and any secrets | OS environment | none | FR-012 |
| `bd_cli` | bd CLI | external | Creates beads for follow-ups | beads + Dolt | beads issues | FR-008 |

### 5.2 Component view
<!-- diagram:components -->
```mermaid
%% Component View: MCP Server: Inside server.py
flowchart LR
    client[["AI client<br/><i>[Claude Code]</i>"]]:::external
    modules_store[/"Module files"\]:::storage
    progress_store[("Progress store")]:::database
    bd_cli[["bd CLI"]]:::external
    subgraph srv["MCP server process"]
        transport["stdio transport + schema validation<br/><i>[MCP SDK]</i>"]:::component
        read_tools["Read tools"]:::component
        write_tools["Write tools"]:::component
        confirm_gate{"confirm=true?"}:::gate
        rules["Business rules"]:::component
        loader["Module loader"]:::component
        repo_store["Progress repository"]:::component
        followup_adapter["Follow-up adapter"]:::component
        redactor["Redactor"]:::component
    end
    client -->|"tools/call"| transport
    transport --> read_tools
    transport --> write_tools
    write_tools --> confirm_gate
    confirm_gate -->|"yes"| rules
    read_tools --> loader
    read_tools --> repo_store
    rules --> repo_store
    rules --> followup_adapter
    loader ==> modules_store
    repo_store --> progress_store
    followup_adapter -->|"subprocess"| bd_cli
    read_tools -->|"result"| redactor
    write_tools -->|"result / preview"| redactor
    classDef component fill:#85BBF0,stroke:#5D82A8,color:#000
    classDef database fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef external fill:#999999,stroke:#6B6B6B,color:#fff
    classDef gate fill:#F5A623,stroke:#B57A14,color:#000
    classDef storage fill:#438DD5,stroke:#3C7FC0,color:#fff
```
<!-- /diagram:components -->

The transport validates arguments against schemas generated from type hints, then routes to read or write tools. Write tools pass the `confirm` gate before business rules (prerequisites, idempotency) run and before the progress repository writes. Every result, including previews and errors, leaves through the redactor.

| ID (diagram) | Name | Responsibility | Satisfies |
|---|---|---|---|
| `transport` | stdio transport + schema validation | JSON-RPC over stdio; rejects invalid arguments | FR-010, FR-014 |
| `read_tools` | Read tools | `list_modules`, `get_module`, `get_progress`, `search_content` | FR-001–FR-006 |
| `write_tools` | Write tools | `record_progress`, `create_followup` | FR-007, FR-008 |
| `confirm_gate` | Confirmation gate | Preview without `confirm=true`; write with it | FR-009, BR-001 |
| `rules` | Business rules | Prerequisites, idempotency key, pagination limits | FR-002, FR-017, FR-018, BR-002 |
| `loader` | Module loader | Parse front matter and `##` sections | FR-001, FR-003 |
| `repo_store` | Progress repository | Load (seed from sample), lock, atomic write | FR-005, FR-007 |
| `followup_adapter` | Follow-up adapter | Local item or `bd create` subprocess with 60 s timeout | FR-008 |
| `redactor` | Redactor | Mask secret env values in all output | FR-013, NFR-002 |

## 6. Key Flows
### 6.1 Find and study a module (US-001, US-002, US-004)
<!-- diagram:seq_browse -->
```mermaid
%% Sequence: find and study a module
sequenceDiagram
    autonumber
    actor L as Learner
    participant C as AI client
    participant S as MCP server
    participant M as Module files
    participant P as Progress store
    L->>C: What covers prompt caching?
    C->>S: search_content(query)
    S->>M: load and parse modules
    S-->>C: ranked hits + snippets (paged)
    C->>S: list_modules(learner, limit, cursor)
    S->>P: read learner status
    S-->>C: modules + status + prerequisites_met
    C->>S: get_module(id)
    alt id found
        S-->>C: content, exercises, criteria
    else unknown id
        S-->>C: error: not found, call list_modules
    end
    Note over S: Every result passes the redactor
    C-->>L: answer
```
<!-- /diagram:seq_browse -->

- **Trigger:** a learner asks the AI client a question about the training.
- **Happy path:** the client searches, lists modules with the learner's status, then opens one module. All calls are read-only and local.
- **Failure handling:** an unknown id returns an error naming known ids and suggesting `list_modules`; bad `limit`/`cursor` values return a descriptive error.

### 6.2 Record progress with confirmation (US-005)
<!-- diagram:seq_record -->
```mermaid
%% Sequence: record progress with confirmation
sequenceDiagram
    autonumber
    actor L as Learner
    participant C as AI client
    participant S as MCP server
    participant P as Progress store
    L->>C: I finished M02
    C->>S: record_progress(alice, M02, completed)
    S->>P: read learner record
    alt prerequisites not completed
        S-->>C: error: names missing modules
    else prerequisites met
        S-->>C: preview, nothing written
        C-->>L: confirm the change?
        L->>C: yes
        C->>S: record_progress(..., confirm=true)
        Note over S,P: Lock, then write temp file and replace
        S->>P: atomic write
        S-->>C: written, from and to status
    end
```
<!-- /diagram:seq_record -->

- **Trigger:** the learner says they finished or are blocked on a module.
- **Happy path:** the first call returns a preview; after the user confirms, the client repeats it with `confirm=true` and the server writes atomically.
- **Failure handling:** completion with unmet prerequisites is rejected and names the missing modules; nothing is written without confirmation.

### 6.3 Create a follow-up (US-006)
<!-- diagram:seq_followup -->
```mermaid
%% Sequence: create a follow-up
sequenceDiagram
    autonumber
    actor T as Trainer
    participant C as AI client
    participant S as MCP server
    participant P as Progress store
    participant B as bd CLI
    T->>C: Raise a task to get Bob an API key
    C->>S: create_followup(title, ..., confirm=true)
    S->>P: look up idempotency key
    alt key exists
        S-->>C: existing item, duplicate=true
    else new, target=local
        S->>P: append follow-up FU-nnn
        S-->>C: created item
    else new, target=beads
        S->>B: bd create --json (timeout 60 s)
        alt success
            B-->>S: bead id
            S->>P: store item with bead id
            S-->>C: created item
        else failure
            S-->>C: actionable error, nothing stored
        end
    end
```
<!-- /diagram:seq_followup -->

- **Trigger:** a trainer asks for a task to track remaining work.
- **Happy path:** the server checks the idempotency key, then stores a local item or creates a bead and stores its id.
- **Failure handling:** a repeated call returns the existing item; a `bd` failure or timeout returns an actionable, redacted error and stores nothing, so a retry is safe.

## 7. Data Architecture
<!-- diagram:data_model -->
```mermaid
%% Logical Data Model
erDiagram
    MODULE {
        string id PK "e.g. M02"
        string title
        int order
        string level
        decimal duration_hours
        text content "plus exercises and criteria"
    }
    PREREQUISITE {
        string module_id FK
        string requires_module_id FK
    }
    LEARNER {
        string learner_id PK "e.g. alice"
        string name "personal data"
        enum role "learner or trainer"
    }
    MODULE_PROGRESS {
        string learner_id PK,FK
        string module_id PK,FK
        enum status
        date updated
        string note "free text, redacted on output"
    }
    FOLLOWUP {
        string key PK "idempotency hash"
        string id UK "FU-nnn or bead id"
        string title
        enum target "local or beads"
        string learner_id FK
        string module_id FK
        date created
    }
    MODULE ||--o{ PREREQUISITE : "requires"
    LEARNER ||--o{ MODULE_PROGRESS : "has"
    MODULE ||--o{ MODULE_PROGRESS : "tracked in"
    LEARNER |o--o{ FOLLOWUP : "about"
    MODULE |o--o{ FOLLOWUP : "about"
```
<!-- /diagram:data_model -->

| Entity | Purpose | Classification | Retention | System of record |
|---|---|---|---|---|
| MODULE | Module content and metadata | Internal | Life of the course (git history) | Module Markdown files |
| PREREQUISITE | Module ordering rules | Internal | As MODULE | Module front matter |
| LEARNER | Who is tracked | Personal data (name) | TBD: OQ-7 | `progress.json` |
| MODULE_PROGRESS | Status per learner per module, with notes | Personal data (notes are free text) | TBD: OQ-7 | `progress.json` |
| FOLLOWUP | Local follow-up tasks and bead references | Internal | TBD: OQ-7 | `progress.json` (local) or beads |

Logical only: the JSON file nests progress under each learner rather than storing separate tables. `progress.json` is gitignored so real learner data never reaches the remote; only `progress.sample.json` (fictional learners) is committed.

### 7.1 Module status lifecycle
<!-- diagram:module_status -->
```mermaid
%% Module Status Lifecycle (per learner)
stateDiagram-v2
    direction LR
    state "Not started" as not_started
    state "In progress" as in_progress
    state "Blocked" as blocked
    state "Completed" as completed
    [*] --> not_started
    not_started --> in_progress : record_progress
    in_progress --> blocked : record_progress + note
    blocked --> in_progress : unblocked
    in_progress --> completed : prerequisites completed
    completed --> in_progress : reopened
    completed --> [*]
```
<!-- /diagram:module_status -->

A learner's module status moves through four values. Only the transition to **Completed** has a guard: all prerequisites must already be completed. The current implementation allows any other transition (including reopening); whether that is intended is OQ-6.

## 8. Integration Architecture
| ID | Interface | From → To | Protocol / format | AuthN / AuthZ | Pattern | Error handling | Satisfies |
|---|---|---|---|---|---|---|---|
| INT-001 | MCP tools | AI client → server | MCP JSON-RPC over stdio | None: process trust (client spawned it) | sync, per tool call | `ToolError` results, process stays up | FR-001–FR-016 |
| INT-002 | Module content | server → module files | Markdown files | OS file permissions | sync, read on each call | Missing folder → empty list | FR-001, FR-003, FR-006 |
| INT-003 | Progress store | server → `progress.json` | JSON file | OS file permissions | sync; lock + temp file + replace on write | Atomic replace prevents partial files | FR-005, FR-007 |
| INT-004 | Beads follow-up | server → `bd` CLI | subprocess, `--json` output | Local user's bd workspace | sync, on confirmed create | 60 s timeout; non-zero exit → redacted error; nothing stored | FR-008, FR-018 |
| INT-005 | Configuration | `mcp.json` / env → client → server | JSON config, environment | n/a | at process start | Missing config → defaults | FR-012, FR-015 |

## 9. Deployment Architecture
<!-- diagram:deployment -->
```mermaid
%% Deployment View: Local, single user, started by the client over stdio
flowchart LR
    subgraph ws["Windows 11 workstation / repo checkout"]
        client[["AI client<br/><i>[Claude Code]</i>"]]:::external
        venv["Python venv<br/><i>[mcp-server/.venv]</i>"]:::infra
        server["MCP server process<br/><i>[server.py]</i>"]:::container
        mcp_config[/"mcp.json / .mcp.json"\]:::storage
        data_dir[/"data/ folder"\]:::storage
        bd_cli[["bd CLI<br/><i>[beads + Dolt]</i>"]]:::external
    end
    subgraph gh["GitHub (source only)"]
        remote[["Git remote"]]:::external
    end
    mcp_config -->|"server command"| client
    client -->|"spawn, stdio pipes"| server
    venv -->|"runtime + MCP SDK"| server
    server -->|"read / write"| data_dir
    server -->|"subprocess"| bd_cli
    data_dir -.->|"modules + sample only"| remote
    classDef container fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef external fill:#999999,stroke:#6B6B6B,color:#fff
    classDef infra fill:#F5F5F5,stroke:#666666,color:#333
    classDef storage fill:#438DD5,stroke:#3C7FC0,color:#fff
```
<!-- /diagram:deployment -->

| Environment | Purpose | Notes |
|---|---|---|
| Developer workstation | Day-to-day use and development | Real learner data stays in local, gitignored `progress.json` |
| Test run | `tests/test_e2e.py` | Copies modules and the sample file to a temp folder; never touches real data |

The server is not deployed anywhere: the client spawns it from `mcp-server/.venv` using the command in `mcp.json` (Claude Code reads `.mcp.json` or `claude mcp add`). One process per client session; it exits when the client closes. GitHub holds source, modules and sample data only.

## 10. Security Architecture
<!-- diagram:security -->
```mermaid
%% Security and Trust Boundaries
flowchart LR
    subgraph model_zone["Model context (untrusted output)"]
        client["AI client + model"]:::ai
    end
    subgraph server_zone["Server process (trusted)"]
        transport["Schema validation"]:::component
        confirm_gate{"confirm=true?"}:::gate
        redactor["Redactor"]:::component
        env["Environment variables"]:::infra
    end
    subgraph local_zone["Local file system"]
        data_dir[/"data/ folder"\]:::storage
        dotenv[/".env (gitignored)"\]:::storage
    end
    client -->|"tool args (untrusted) [stdio]"| transport
    transport -->|"write tools only"| confirm_gate
    confirm_gate -->|"write after confirm"| data_dir
    dotenv -->|"loaded by shell or client"| env
    env -->|"secret values to mask"| redactor
    redactor -.->|"redacted results"| client
    classDef ai fill:#6B4FBB,stroke:#4E3A8A,color:#fff
    classDef component fill:#85BBF0,stroke:#5D82A8,color:#000
    classDef gate fill:#F5A623,stroke:#B57A14,color:#000
    classDef infra fill:#F5F5F5,stroke:#666666,color:#333
    classDef storage fill:#438DD5,stroke:#3C7FC0,color:#fff
    style model_zone stroke:#CC0000,stroke-width:2px,stroke-dasharray:6 3,fill:none
    style server_zone stroke:#CC0000,stroke-width:2px,stroke-dasharray:6 3,fill:none
```
<!-- /diagram:security -->

| Concern | Design |
|---|---|
| Identity & authentication | None inside the server: whoever runs the client is trusted (stdio, local process). Learner passed as a parameter (AD-009, OQ-5) |
| Authorisation | Read vs write tools annotated; writes need `confirm=true`; no role checks between learners (BR-003 not enforced, OQ-5) |
| Secrets | Read only from environment variables; `.env` gitignored; no secret needed for the sample |
| Data protection | All data local; `progress.json` gitignored; atomic writes; no data leaves the machine except optional `bd` |
| AI-specific controls | Tool arguments are untrusted and schema-validated; preview-then-confirm for writes; module content is repo-controlled, but text in it reaches the model, so module authors must be trusted (prompt-injection risk, AR-004) |
| Audit | INFO log line on each write to stderr (learner, module, status); no persistent audit log (OQ-8) |
| Compliance | None named in the PRD; learner names and notes are personal data, so retention needs a decision (OQ-7) |

## 11. Observability and Operations
| Signal | What | Where | Alert when |
|---|---|---|---|
| Logs | Tool failures, writes, follow-ups created (no values) | stderr → client's MCP log | n/a (local tool) |
| Tests | 22 end-to-end checks over stdio, including secret scan | `tests/test_e2e.py` | Any failure blocks merge |
| Evaluation | 5 multi-call questions with expected answers | `tests/evaluation.md` | Fewer than 5 correct |

No dashboards or on-call: this is a local developer tool. Reset progress by deleting `data/progress.json`.

## 12. NFR Realisation
| NFR ID | Target | How the architecture meets it | How it will be verified |
|---|---|---|---|
| NFR-001 | p95 read ≤ 2 s | Local files only; modules parsed per call (4 files today) | Time calls in the e2e test; re-check if modules exceed ~200 |
| NFR-002 | 0 secrets in output/logs | `redactor` on every result; logs carry ids only | e2e test sets a fake token, stores it in a note, asserts it never appears |
| NFR-003 | `.env` never committed | `.gitignore` at repo root | `git ls-files` check in review |
| NFR-004 | Reads never write; writes only after confirm | `read_only_hint` annotations; `confirm_gate` | e2e: unconfirmed call leaves status unchanged |
| NFR-005 | Failure isolation | Exceptions become `ToolError` results | e2e: error calls followed by successful calls in one session |
| NFR-006 | 5 eval questions correct | Descriptive tool docstrings and errors | Run `tests/evaluation.md` against Claude Code |
| NFR-007 | Setup ≤ 15 min | One dependency, README steps | New-joiner walkthrough |
| NFR-008 | Windows 11 + Claude Code | Pure Python, relative paths | e2e and smoke test on Windows 11 (done) |

## 13. Resilience and Failure Modes
| Failure | Detection | Response | Data impact |
|---|---|---|---|
| `progress.json` missing | File check on load | Seed from `progress.sample.json` | None |
| `progress.json` corrupt (hand edit) | JSON parse error | Tool error; user restores or deletes file | Progress lost unless backed up (AR-002) |
| Crash during write | n/a | Temp file + atomic replace | Old file intact |
| Two processes write at once | Not detected | In-process lock only; last write wins | Possible lost update (AR-001) |
| `bd` missing or times out | `OSError` / 60 s timeout | Actionable error; nothing stored | None; retry safe |
| Malformed module file | Parse uses defaults | Module listed with fallback values | None |

## 14. Implementation Guidance
### 14.1 Build sequence
| Phase | Scope (components / FRs) | Exit criteria |
|---|---|---|
| 1 (done) | Server, six tools, sample data, e2e test, `mcp.json` entry | 22/22 e2e checks pass |
| 2 | Register in `.mcp.json` for Claude Code; run the 5 eval questions | 5/5 correct (NFR-006) |
| 3 | Decide OQ-2, OQ-4, OQ-5; add Jira target or shared store if chosen | Updated PRD + HLSA v0.2 |

### 14.2 Engineering notes
- Keep tool docstrings as the primary interface contract: they are what the model reads.
- New modules follow the front-matter format in `mcp-server/README.md`; prerequisites refer to module ids.
- Pin `mcp>=2.4,<3`; the 1.x FastMCP API is not compatible.
- The Mermaid sources in `diagrams/*.mmd` are the code-adjacent copies of every diagram; keep them next to the code they describe.

## 15. Risks, Assumptions and Open Questions
### 15.1 Architecture risks
| ID | Risk | Impact | Likelihood | Mitigation |
|---|---|---|---|---|
| AR-001 | Two clients on one machine write `progress.json` at once and lose an update | M | L | Single client per checkout; move to SQLite if shared (OQ-2) |
| AR-002 | Local-only progress is lost with the machine and not visible to trainers elsewhere | M | M | Decide a shared store (OQ-2) |
| AR-003 | Model sets `confirm=true` without asking the user | M | M | Tool description says to ask; client approval prompts for write tools |
| AR-004 | Text in module files acts as prompt injection | M | L | Modules change only through git review |
| AR-005 | Redactor misses secrets with unusual variable names or short values | H | L | Keep secrets out of the server environment entirely (none needed today) |

### 15.2 Assumptions
- Single user per checkout; the AI client is trusted local software.
- Python 3.14 and MCP SDK 2.4 are the runtime (from the implementation, not the PRD).
- p95 latency and setup-time targets are inferred in the PRD and adopted here.
- Module count stays small (tens), so parsing on every call is acceptable.

### 15.3 Open questions
| # | Question | Blocks | Owner |
|---|---|---|---|
| OQ-1 (PRD 1) | Python or TypeScript? Resolved for the baseline as Python (AD-001); confirm | AD-001 | Developer |
| OQ-2 (PRD 2) | Where should progress live when trainers need to see several learners across machines? | AD-004, AR-001, AR-002 | Maintainer |
| OQ-3 (PRD 3) | Is the Markdown front-matter format agreed for all future modules? | AD-003 | Content owner |
| OQ-4 (PRD 4) | Should follow-ups also go to Jira? | AD-007, INT-004 | Trainer |
| OQ-5 (PRD 5) | How is the learner identified, and should learners be prevented from changing others' progress (BR-003)? | AD-009 | Maintainer |
| OQ-6 (new) | Which status transitions are allowed (for example reopening a completed module)? | `rules`, §7.1 | Product owner |
| OQ-7 (new) | How long are learner names and notes kept? | Data retention | Product owner |
| OQ-8 (new) | Is a persistent audit log of progress changes needed? | `repo_store` | Trainer |

## 16. Traceability Matrix
| Requirement | Components (ids) | Diagrams | Decisions |
|---|---|---|---|
| FR-001 | `read_tools`, `loader`, `modules_store` | containers, components, seq_browse | AD-003 |
| FR-002 | `rules` | components, seq_browse | — |
| FR-003 | `read_tools`, `loader` | components, seq_browse | AD-003 |
| FR-004 | `read_tools` | seq_browse | — |
| FR-005 | `read_tools`, `repo_store`, `progress_store` | components, data_model | AD-004, AD-009 |
| FR-006 | `read_tools`, `loader` | seq_browse | AD-003 |
| FR-007 | `write_tools`, `repo_store` | seq_record, module_status | AD-004 |
| FR-008 | `write_tools`, `followup_adapter`, `bd_cli` | seq_followup, context | AD-007 |
| FR-009 | `confirm_gate` | components, seq_record, seq_followup, security | AD-005 |
| FR-010 | `transport` | components, security | AD-001 |
| FR-011 | `read_tools`, `write_tools` | components | — |
| FR-012 | `env` | containers, security | AD-008 |
| FR-013 | `redactor` | components, security | AD-008 |
| FR-014 | `transport`, `server` | containers, deployment | AD-002 |
| FR-015 | `client`, `mcp_config` | deployment | AD-002 |
| FR-016 | `transport`, `server` | seq_browse | — |
| FR-017 | `rules` | seq_record, module_status | — |
| FR-018 | `rules`, `followup_adapter` | seq_followup | AD-006 |
| NFR-001–NFR-008 | see §12 | — | — |

## Appendix A: Diagram Index
| Page | Diagram | Type | Mermaid file |
|---|---|---|---|
| 1 | System Context | graph | `diagrams/01-context.mmd` |
| 2 | Logical Architecture | graph | `diagrams/02-containers.mmd` |
| 3 | Component View: MCP Server | graph | `diagrams/03-components.mmd` |
| 4 | Sequence: find and study a module | sequence | `diagrams/04-seq_browse.mmd` |
| 5 | Sequence: record progress with confirmation | sequence | `diagrams/05-seq_record.mmd` |
| 6 | Sequence: create a follow-up | sequence | `diagrams/06-seq_followup.mmd` |
| 7 | Module Status Lifecycle | state | `diagrams/07-module_status.mmd` |
| 8 | Logical Data Model | er | `diagrams/08-data_model.mmd` |
| 9 | Deployment View | graph | `diagrams/09-deployment.mmd` |
| 10 | Security and Trust Boundaries | graph | `diagrams/10-security.mmd` |

## Appendix B: Glossary
| Term | Definition |
|---|---|
| MCP | Model Context Protocol: standard for exposing tools and data to AI clients |
| stdio transport | The client starts the server as a child process and exchanges JSON-RPC over stdin/stdout |
| `MCPServer` | MCP Python SDK 2.x server class (formerly FastMCP) |
| Idempotency key | Hash that makes repeating a create call return the existing item |
| Bead | An issue in the `bd` (beads) tracker |
| Redaction | Replacing secret values with `[REDACTED]` before output |
