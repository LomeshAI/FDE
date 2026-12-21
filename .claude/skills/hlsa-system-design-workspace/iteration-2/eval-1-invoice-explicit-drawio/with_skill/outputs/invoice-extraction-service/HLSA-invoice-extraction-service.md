# HLSA: Invoice Extraction Service

| Field | Value |
|---|---|
| Document type | High-Level Solution Architecture |
| Status | Draft |
| Version | 0.1 |
| Date | 2026-12-18 |
| Author | Prepared by Claude for the requester |
| Source requirements | `docs/usecase/PRD-invoice-extraction-service.md` (v0.1, Draft) |
| Diagram pack | `HLSA-invoice-extraction-service.drawio` (12 pages) · Mermaid sources in `diagrams/` |

## 1. Executive Summary
The Invoice Extraction Service turns supplier invoices (native PDFs and scanned PNG/JPEG images) into validated, structured JSON. The chosen style is a **single-process batch pipeline** (Python CLI) with a deterministic control loop: build content block, call Claude with a forced `record_invoice` tool, validate with Pydantic (types + business rules), retry once with the errors returned as `tool_result is_error`, and route anything still failing to a `needs_review` output. Every API call is logged with tokens and cost, and a cost summary is printed at the end of each run. The Could-priority FastAPI endpoint, prompt caching and Batches API mode reuse the same pipeline so validation logic never forks. The top risk is the model "reconciling" a genuinely wrong supplier total on retry so that it passes validation.

## 2. Architectural Drivers
### 2.1 Key functional drivers
| Req ID | Requirement (short) | Architectural impact |
|---|---|---|
| FR-001, FR-002 | PDF and scanned images from an input folder; document vs image blocks | `content_builder` with file-type allow-list and two content-block builders |
| FR-003 | One invoice per request | Per-invoice loop in `run_controller`; no multi-invoice prompts |
| FR-004–FR-007 | Forced `record_invoice` tool, nulls not guesses, find the `tool_use` block | `extractor` owns tool schema, `tool_choice`, and response parsing by block type |
| FR-008 | `max_tokens` stop = failed attempt | Failure classification inside `extractor`, feeds the retry policy |
| FR-009–FR-012 | Pydantic types + line sum, subtotal+tax=total, PO required | `validator` is a separate component returning a full error list, not first error |
| FR-013, FR-014 | Exactly one retry; then `needs_review` | `retry_router` enforces max 2 attempts (AD-003) |
| FR-015, FR-016 | Review entry with file, errors, attempts, raw response; separate valid output | Two disjoint stores written by `output_writer`; outcome recorded once per file |
| FR-017 | One failure does not stop the run | Per-invoice exception isolation in `run_controller` |
| FR-018–FR-020 | Per-call cost log, config-driven prices, run summary | `cost_tracker` + `config`; summary computed from the log (NFR-005) |
| FR-022–FR-024 (Could) | HTTP API, prompt caching, Batches API | `http_api` and batch mode are adapters over the same pipeline (AD-005) |

### 2.2 Quality attributes (from NFRs)
| NFR ID | Attribute | Target | Architectural response (see §12) |
|---|---|---|---|
| NFR-001 | Accuracy | 8/8 valid test invoices correct | Forced tool call, null-not-guess instruction, Sonnet start tier |
| NFR-002 | Safety | 0 rule-breaking invoices in valid output | Validator is the only path to `valid_store` |
| NFR-003 | Reliability | ≤2 model calls per invoice (sync) | Attempt counter in `retry_router` |
| NFR-004 | Performance | 10 invoices < 5 min | Sequential sync calls (~10–20 s each) fit; optional bounded concurrency |
| NFR-005 | Cost | 4 dp; summary = sum of per-call logs | Decimal arithmetic; summary derived from `cost_log` |
| NFR-006 | Cost efficiency | Sonnet first, Haiku if accuracy holds | Model ID in config; eval set rerun per tier |
| NFR-007 | Security | API key from env, never logged | SDK reads env var; log redaction |
| NFR-008 | Privacy | Local / access-controlled storage | All stores in access-controlled zone |
| NFR-009 | Auditability | Trace every output to file and calls | `file_id` + `sha256` on every record; `API_CALL` rows keyed by file |
| NFR-010 | Scalability | ~50k invoices/month via Batches + caching | Batch adapter and cached system prompt, same validator |

### 2.3 Constraints
- Python with the `anthropic` SDK and Pydantic; FastAPI for the stretch goal (PRD §13).
- Claude Messages API with vision and tool use; current model IDs and prices from docs.claude.com (PRD §13).
- `max_tokens` around 2,048 per invoice; each request must fit the context window (PRD §13).
- Time box: teams of 2, 70 minutes (PRD §13), so the design must stay a single deployable.
- Non-goals: no ERP posting, payment, three-way matching or review UI (PRD §3).

## 3. Architecture Principles and Key Decisions
### 3.1 Principles
- **LLM output is untrusted until validated:** nothing reaches `valid_store` except through `validator` (NFR-002).
- **Deterministic control flow around a probabilistic step:** retries, routing and cost are plain code, not model decisions.
- **One pipeline, many entry points:** CLI, HTTP and batch mode call the same per-invoice functions so the rules can't diverge (NFR-010).
- **Configuration, not code, for models and prices** (FR-019).
- **Fail one invoice, not the run** (FR-017).

### 3.2 Decisions
| ID | Decision | Options considered | Rationale | Trade-off accepted | Drives |
|---|---|---|---|---|---|
| AD-001 | Single-process Python batch pipeline (CLI) | Microservices + queue; serverless functions; single process | Volume is 10 test invoices; 70-minute build; one deployable is easiest to reason about and audit | No horizontal scaling in the core release; Batches API covers volume later | FR-001, FR-017, NFR-004 |
| AD-002 | Structured output via forced tool call `record_invoice` | Free-text JSON prompt; JSON mode; forced tool | PRD mandates it; schema-shaped output; parse by `tool_use` block type | Tool schema and Pydantic model must be kept in sync (generate one from the other, proposed) | FR-004–FR-007 |
| AD-003 | Validation in a separate Pydantic component, one retry with `tool_result is_error` | No retry; unlimited retries; one retry | PRD rule BR-006; bounds cost (NFR-003) while fixing transient errors | Some fixable invoices go to review after 2 attempts | FR-009–FR-014, NFR-002, NFR-003 |
| AD-004 | Retry prompt asks the model to **re-read the document**, not reconcile totals | Send errors only; send errors + "re-read as printed" | Mitigates the model "fixing" a genuine supplier error (PRD risk 1) | Slightly longer retry prompt | FR-013, NFR-002 |
| AD-005 | CLI, HTTP API and batch mode are thin adapters over one pipeline module | Separate implementations per mode | Keeps FR-009–FR-016 identical in every mode (FR-024, NFR-010) | Adapter boundaries must be designed up front | FR-022, FR-024, NFR-010 |
| AD-006 | File-based JSON outputs (one file per invoice, proposed) and JSONL call log | SQLite; CSV; JSON files | PRD assumes local JSON; zero infra; easy to diff against expected values | No query engine; revisit with OQ-4 | FR-015, FR-016, FR-018 |
| AD-007 | Cost computed per call from config prices; run summary derived from the log | Compute summary from in-memory counters | Guarantees summary = sum of logs (NFR-005) and survives crashes | Re-reading the log at end of run (trivial at this volume) | FR-018–FR-020, NFR-005 |
| AD-008 | Start on Sonnet tier, test Haiku against the same eval set | Haiku first; Opus | PRD NFR-006; accuracy first, then cost | Higher cost until measured | NFR-001, NFR-006 |

## 4. System Context
<!-- diagram:context -->
```mermaid
%% System Context: Users, the system in scope and the external systems it depends on
flowchart LR
    ap_clerk(["AP Clerk"]):::person
    engineer(["FDE / Operator"]):::person
    finance_owner(["Finance Owner"]):::person
    ies["Invoice Extraction Service"]:::system
    claude_api[["Claude Messages API<br/><i>[Anthropic]</i>"]]:::external
    batches_api[["Claude Batches API<br/><i>[Anthropic, Could]</i>"]]:::external
    downstream[["ERP / AP workflow"]]:::external
    engineer -->|"Starts run, sets config [CLI]"| ies
    ies -->|"Extract fields (forced tool call) [HTTPS]"| claude_api
    ies -.->|"Bulk extraction (stretch) [HTTPS]"| batches_api
    ies -.->|"needs_review entries + reasons"| ap_clerk
    ies -.->|"Run cost summary"| finance_owner
    ies ==>|"Valid invoice JSON (pull)"| downstream
    classDef external fill:#999999,stroke:#6B6B6B,color:#fff
    classDef person fill:#08427B,stroke:#073B6F,color:#fff
    classDef system fill:#1168BD,stroke:#0B4884,color:#fff
```
<!-- /diagram:context -->

The service sits between an input folder of supplier invoices and three groups of people: the operator who runs it, the AP clerk who resolves `needs_review` items, and the finance owner who reads the cost summary. Its only runtime dependency is Anthropic's API (Messages now, Batches as a stretch goal). The ERP is shown as a downstream consumer of the valid JSON but posting to it is explicitly out of scope (PRD non-goal, BR-007).

## 5. Logical Architecture
<!-- diagram:containers -->
```mermaid
%% Container Architecture: Deployable building blocks of the core release plus the Could-priority HTTP API
flowchart LR
    engineer(["FDE / Operator"]):::person
    subgraph svc["Invoice Extraction Service"]
        input_folder[/"Input folder<br/><i>[PDF / PNG / JPEG]</i>"\]:::storage
        config[/"Config<br/><i>[model IDs, prices, TOL]</i>"\]:::storage
        runner["Extraction runner<br/><i>[Python CLI]</i>"]:::container
        http_api["Extraction HTTP API<br/><i>[FastAPI, Could]</i>"]:::container
        valid_store[/"Valid output<br/><i>[JSON]</i>"\]:::storage
        review_store(["needs_review output<br/><i>[JSON]</i>"]):::human
        cost_log[("Call & cost log<br/><i>[JSONL]</i>")]:::database
    end
    subgraph ext["Anthropic (external)"]
        claude_api["Claude Messages API<br/><i>[Sonnet then Haiku]</i>"]:::ai
        batches_api[["Claude Batches API<br/><i>[Could]</i>"]]:::external
    end
    engineer -->|"run [CLI]"| runner
    input_folder ==>|"invoice files"| runner
    config -->|"load at start-up"| runner
    http_api -->|"process(file) [in-process]"| runner
    runner -->|"record_invoice tool [HTTPS]"| claude_api
    runner -.->|"batch submit/poll [HTTPS]"| batches_api
    runner ==>|"valid records"| valid_store
    runner ==>|"failed + reasons"| review_store
    runner ==>|"tokens, cost, raw I/O"| cost_log
    classDef ai fill:#6B4FBB,stroke:#4E3A8A,color:#fff
    classDef container fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef database fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef external fill:#999999,stroke:#6B6B6B,color:#fff
    classDef human fill:#FFE6CC,stroke:#D79B00,color:#000
    classDef person fill:#08427B,stroke:#073B6F,color:#fff
    classDef storage fill:#438DD5,stroke:#3C7FC0,color:#fff
```
<!-- /diagram:containers -->

The core release is one container, `runner`, with file-based stores around it. The Could-priority `http_api` is an adapter that calls the same pipeline in-process, so it adds no new validation path. Valid and review outputs are separate stores and every file ends in exactly one of them.

### 5.1 Building blocks
| ID (diagram) | Name | Type | Responsibility | Technology | Owns data | Satisfies |
|---|---|---|---|---|---|---|
| `runner` | Extraction runner | container | Per-invoice pipeline: build, extract, validate, retry, route, log | Python CLI (from PRD) | RUN | FR-001–FR-020 |
| `http_api` | Extraction HTTP API | container (Could) | Accept one file over POST, reject unsupported types with 4xx, return record or review result | FastAPI (from PRD, stretch) | none | FR-022, US-008 |
| `input_folder` | Input folder | storage | Holds invoice files for a run | Local disk / file share (assumption) | SOURCE_FILE (bytes) | FR-001 |
| `config` | Config | storage | Model IDs, P_in/P_out/P_cache, TOL, paths | YAML/TOML or env (proposed) | config | FR-019, BR-008 |
| `valid_store` | Valid output | storage | Validated invoice records | JSON files (PRD assumption) | INVOICE, LINE_ITEM | FR-016 |
| `review_store` | needs_review output | storage / human queue | Failed invoices with reasons and raw response | JSON files (PRD assumption) | REVIEW_ITEM | FR-014, FR-015 |
| `cost_log` | Call & cost log | store | Per-call tokens, cost, status, raw request metadata / response | JSONL (proposed) | API_CALL | FR-018, FR-021, NFR-009 |
| `claude_api` | Claude Messages API | external (AI) | Vision + tool-use extraction | Anthropic, Sonnet tier then Haiku | none | FR-002, FR-005 |
| `batches_api` | Claude Batches API | external (Could) | Async bulk extraction at lower price | Anthropic | none | FR-024 |

### 5.2 Component view: Extraction runner
<!-- diagram:components -->
```mermaid
%% Component View: Extraction runner: Internal modules of the runner; one responsibility each
flowchart LR
    input_folder[/"Input folder"\]:::storage
    config[/"Config"\]:::storage
    valid_store[/"Valid output"\]:::storage
    review_store(["needs_review output"]):::human
    cost_log[("Call & cost log")]:::database
    subgraph rn["Extraction runner (Python)"]
        run_controller["Run controller"]:::component
        content_builder["Content builder"]:::component
        extractor["Extraction client<br/><i>[anthropic SDK]</i>"]:::component
        validator["Invoice validator<br/><i>[Pydantic]</i>"]:::component
        retry_router{"Retry / route policy"}:::gate
        output_writer["Output writer"]:::component
        cost_tracker["Cost tracker"]:::component
    end
    subgraph ext["Anthropic (external)"]
        claude_api["Claude Messages API"]:::ai
    end
    input_folder -->|"list files"| run_controller
    config -->|"model ID"| extractor
    config -->|"prices"| cost_tracker
    run_controller -->|"file"| content_builder
    content_builder -->|"content block"| extractor
    extractor -->|"messages.create [HTTPS]"| claude_api
    extractor -->|"usage per call"| cost_tracker
    extractor -->|"tool_use input"| validator
    validator -->|"ok / errors"| retry_router
    retry_router -.->|"retry with is_error"| extractor
    retry_router -->|"valid / needs_review"| output_writer
    output_writer ==> valid_store
    output_writer ==> review_store
    cost_tracker ==> cost_log
    classDef ai fill:#6B4FBB,stroke:#4E3A8A,color:#fff
    classDef component fill:#85BBF0,stroke:#5D82A8,color:#000
    classDef database fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef gate fill:#F5A623,stroke:#B57A14,color:#000
    classDef human fill:#FFE6CC,stroke:#D79B00,color:#000
    classDef storage fill:#438DD5,stroke:#3C7FC0,color:#fff
```
<!-- /diagram:components -->

The runner splits into seven modules with one responsibility each. Note that `retry_router` is the only component that decides between another attempt and an output, and `output_writer` only writes what the router hands it, which is what makes NFR-002 and NFR-003 easy to test.

| ID (diagram) | Name | Type | Responsibility | Technology | Owns data | Satisfies |
|---|---|---|---|---|---|---|
| `run_controller` | Run controller | component | Enumerate files, per-invoice exception isolation, start/end run | Python | RUN | FR-001, FR-017 |
| `content_builder` | Content builder | component | Type/size allow-list; PDF → document block; scan → base64 image block | Python | none | FR-001, FR-002, US-002 |
| `extractor` | Extraction client | component | Build request with `record_invoice` + `tool_choice`, find `tool_use` block, treat `max_tokens` as failure, send `tool_result is_error` on retry | `anthropic` SDK | none | FR-003–FR-008, FR-013 |
| `validator` | Invoice validator | component | `Invoice`/`LineItem` Pydantic model; BR-001–BR-004 with TOL; returns all errors | Pydantic (from PRD) | none | FR-009–FR-012 |
| `retry_router` | Retry / route policy | component (gate) | Attempt counter (max 2), decide retry vs valid vs review | Python | attempt state | FR-013, FR-014, NFR-003 |
| `output_writer` | Output writer | component | Write valid record or review entry, never both | Python | INVOICE, REVIEW_ITEM | FR-015, FR-016 |
| `cost_tracker` | Cost tracker | component | Cost per call (BR-008), append to log, print run summary | Python `Decimal` | API_CALL | FR-018–FR-020, NFR-005 |

### 5.3 Workflow and review gate
<!-- diagram:workflow -->
```mermaid
%% Extraction Workflow and Review Gate: Where control branches: file-type routing, one retry, human review (FR-001..FR-017)
flowchart LR
    wf_file[/"Invoice file"\]:::storage
    wf_type{"File type?"}:::gate
    wf_doc["Document block"]:::component
    wf_img["Base64 image block"]:::component
    wf_llm["Claude forced record_invoice"]:::ai
    wf_log[("Log tokens + cost")]:::database
    wf_valid{"Schema + rules pass?"}:::gate
    wf_attempt{"Attempt 1?"}:::gate
    wf_out[/"Valid output"\]:::storage
    wf_review(["needs_review (AP clerk)"]):::human
    wf_note>"No ERP posting or payment without a human (BR-007)"]:::note
    wf_file --> wf_type
    wf_type -->|"PDF"| wf_doc
    wf_type -->|"PNG / JPEG"| wf_img
    wf_type -->|"unsupported / unreadable"| wf_review
    wf_doc --> wf_llm
    wf_img --> wf_llm
    wf_llm ==> wf_log
    wf_llm -->|"tool_use"| wf_valid
    wf_valid -->|"yes"| wf_out
    wf_valid -->|"no"| wf_attempt
    wf_attempt -.->|"yes: tool_result is_error"| wf_llm
    wf_attempt -->|"no"| wf_review
    classDef ai fill:#6B4FBB,stroke:#4E3A8A,color:#fff
    classDef component fill:#85BBF0,stroke:#5D82A8,color:#000
    classDef database fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef gate fill:#F5A623,stroke:#B57A14,color:#000
    classDef human fill:#FFE6CC,stroke:#D79B00,color:#000
    classDef note fill:#FFF2CC,stroke:#D6B656,color:#000
    classDef storage fill:#438DD5,stroke:#3C7FC0,color:#fff
```
<!-- /diagram:workflow -->

This view shows every branch in control flow. There are three exits to human review: unsupported/unreadable files, API failure, and a second validation failure. The human gate is the end of the automated path: nothing in this system posts to an ERP or triggers payment (BR-007).

## 6. Key Flows
### 6.1 Extract a valid invoice (US-001, US-002 / FR-001–FR-009, FR-016, FR-018)
<!-- diagram:seq_extract_valid -->
```mermaid
%% Sequence: extract a valid invoice
sequenceDiagram
    autonumber
    actor Op as Operator
    participant RC as Run controller
    participant CB as Content builder
    participant EX as Extraction client
    participant CL as Claude Messages API
    participant VA as Invoice validator
    participant CT as Cost tracker
    participant VS as Valid output
    Op->>RC: run input folder
    RC->>CB: build content(file)
    alt PDF
        CB->>CB: document block
    else PNG / JPEG scan
        CB->>CB: base64 image block
    end
    CB->>EX: content block
    EX->>CL: messages.create(tool_choice=record_invoice)
    CL-->>EX: tool_use + usage
    EX-)CT: log tokens, model, cost (attempt 1)
    Note over EX: Find tool_use block by type, stop_reason max_tokens = failure
    EX->>VA: Invoice.model_validate(input)
    VA-->>RC: valid
    RC->>VS: write record JSON + source ref
```
<!-- /diagram:seq_extract_valid -->

- **Trigger:** operator starts a run over the input folder.
- **Happy path:** the content builder makes a document block (PDF) or base64 image block (scan); the extraction client forces `record_invoice`; usage is logged; the validator passes on attempt 1 and the record is written to the valid output with its source reference.
- **Failure handling:** `stop_reason = max_tokens` or a missing `tool_use` block is treated as a failed attempt and enters the retry flow (6.2).

### 6.2 Retry once, then route to review (US-003–US-006 / FR-010–FR-015)
<!-- diagram:seq_retry_review -->
```mermaid
%% Sequence: retry once, then route to review
sequenceDiagram
    autonumber
    participant RC as Run controller
    participant EX as Extraction client
    participant CL as Claude Messages API
    participant VA as Invoice validator
    participant RR as Retry / route policy
    participant VS as Valid output
    participant RQ as needs_review output
    EX->>VA: validate attempt 1
    VA-->>RR: errors (totals mismatch / missing PO)
    RR->>EX: retry allowed (attempt 1 of 2)
    EX->>CL: tool_result is_error=true + all errors
    CL-->>EX: corrected tool_use
    EX->>VA: validate attempt 2
    alt passes
        VA-->>RR: valid
        RR->>VS: write valid record
    else still fails
        VA-->>RR: errors
        Note over RR: No third attempt (BR-006, NFR-003)
        RR->>RQ: file, errors, attempts=2, raw response
    end
    RR-->>RC: outcome
```
<!-- /diagram:seq_retry_review -->

- **Trigger:** attempt 1 fails validation (for example subtotal + tax ≠ total, or PO number null).
- **Happy path:** all errors go back as one `tool_result` with `is_error: true`, asking the model to re-read the document (AD-004); attempt 2 passes and is written as valid.
- **Failure handling:** a second failure is never retried again; the invoice goes to `needs_review` with file name, all errors, `attempts = 2` and the raw model response.

### 6.3 Unreadable file or API failure (US-002, US-007 / FR-014, FR-017, FR-018)
<!-- diagram:seq_unreadable -->
```mermaid
%% Sequence: unreadable file or API failure
sequenceDiagram
    autonumber
    participant RC as Run controller
    participant CB as Content builder
    participant EX as Extraction client
    participant CL as Claude Messages API
    participant CT as Cost tracker
    participant RQ as needs_review output
    RC->>CB: build content(file)
    alt unsupported type or corrupt file
        CB-->>RC: IntakeError
        RC->>RQ: route, reason, attempts=0
    else API error or timeout
        EX->>CL: messages.create
        CL-->>EX: 5xx / 429 / timeout
        EX-)CT: log failed call, no usage
        EX->>CL: SDK retry with backoff
        opt still failing
            EX-->>RC: ExtractionError
            RC->>RQ: route, reason=api_failure
        end
    else blank scan (model returns nulls)
        CL-->>EX: tool_use with null fields
        Note over EX: Fails validation twice, then routed as in the retry flow
    end
    Note over RC: Run continues with the next invoice (FR-017)
```
<!-- /diagram:seq_unreadable -->

- **Trigger:** an unsupported/corrupt file, an API error (429, 5xx, timeout), or a blank scan.
- **Happy path:** n/a; this is the failure flow.
- **Failure handling:** intake errors go straight to review with `attempts = 0`; API errors use the SDK's transport retries with backoff (these are not extraction attempts and do not count toward NFR-003, see OQ-8), then go to review with `reason = api_failure`; failed calls are logged without usage. The run always continues with the next invoice.

### 6.4 Cost logging and run summary (US-007 / FR-018–FR-020, NFR-005)
<!-- diagram:seq_cost_summary -->
```mermaid
%% Sequence: cost logging and run summary
sequenceDiagram
    autonumber
    actor Fin as Finance Owner
    participant RC as Run controller
    participant EX as Extraction client
    participant CT as Cost tracker
    participant CF as Config
    participant LG as Call & cost log
    CT->>CF: load model IDs + P_in, P_out, P_cache
    loop each API call incl. retries
        EX->>CT: invoice id, attempt, model, usage
        CT->>CT: cost = in x P_in + out x P_out (BR-008)
        CT->>LG: append call record (4 dp)
    end
    RC->>CT: end of run
    CT->>LG: sum per-call records
    CT-->>Fin: print summary: counts, tokens, total, avg
```
<!-- /diagram:seq_cost_summary -->

- **Trigger:** every API call, including retries; end of run.
- **Happy path:** the cost tracker loads prices from config, computes `in × P_in + out × P_out` per call with `Decimal`, appends a record, and at the end sums the log to print counts, tokens, total and average cost.
- **Failure handling:** calls that error before returning usage are logged with status `failed` and zero tokens; the summary still prints.

## 7. Data Architecture
<!-- diagram:data_model -->
```mermaid
%% Logical Data Model
erDiagram
    RUN {
        uuid run_id PK
        timestamp started_at
        enum mode "sync / batch / http"
        string model_id
        decimal total_cost
    }
    SOURCE_FILE {
        uuid file_id PK
        uuid run_id FK
        string file_name
        enum media_type
        string sha256
        enum outcome "valid / needs_review"
    }
    INVOICE {
        uuid file_id PK,FK
        string vendor_name "supplier commercial data"
        string invoice_number
        date invoice_date
        string po_number "required BR-003"
        string currency
        decimal subtotal
        decimal tax
        decimal total
    }
    LINE_ITEM {
        uuid file_id FK
        int line_no PK
        string description
        decimal quantity
        decimal unit_price
        decimal amount
    }
    REVIEW_ITEM {
        uuid file_id PK,FK
        string reason
        json errors
        int attempts
        json raw_response "may hold banking data"
    }
    API_CALL {
        uuid call_id PK
        uuid file_id FK
        int attempt
        string model_id
        int input_tokens
        int output_tokens
        int cache_read_tokens "Could FR-023"
        decimal cost
        enum status
    }
    RUN ||--o{ SOURCE_FILE : "processes"
    SOURCE_FILE ||--o| INVOICE : "valid as"
    SOURCE_FILE ||--o| REVIEW_ITEM : "flagged as"
    INVOICE ||--|{ LINE_ITEM : "contains"
    SOURCE_FILE ||--o{ API_CALL : "costed by"
```
<!-- /diagram:data_model -->

This is a logical model; in the core release each entity is a JSON document or JSONL line, not a table (AD-006). `SOURCE_FILE` is the audit anchor: every valid record, review entry and API call carries its `file_id` (NFR-009), and the `outcome` field enforces "never both outputs".

| Entity | Purpose | Classification | Retention | System of record |
|---|---|---|---|---|
| RUN | One execution, its mode, model and totals | Internal | TBD: OQ-7 | this system |
| SOURCE_FILE | Input file identity (name, hash, media type) and outcome | Confidential (supplier commercial) | TBD: OQ-7 | input folder is source; this system records hash |
| INVOICE / LINE_ITEM | Validated extraction | Confidential (supplier commercial, may include bank details) | TBD: OQ-7 | this system until consumed downstream |
| REVIEW_ITEM | Failed invoice with errors and raw response | Confidential | TBD: OQ-7 | this system |
| API_CALL | Tokens, cost, status, raw request metadata / response | Confidential (raw response holds invoice data) | TBD: OQ-7 | this system |

### 7.1 Invoice processing states
<!-- diagram:invoice_states -->
```mermaid
%% Invoice Processing States
stateDiagram-v2
    direction LR
    state "Received" as received
    state "Extracting (attempt 1)" as extracting
    state "Validating" as validating
    state "Retrying (attempt 2)" as retrying
    state "Valid" as valid
    state "Needs review" as needs_review
    [*] --> received : file found
    received --> extracting : supported file
    received --> needs_review : unsupported / unreadable
    extracting --> validating : tool_use returned
    extracting --> needs_review : API failure after SDK retries
    validating --> valid : passes
    validating --> retrying : fails, attempt 1
    retrying --> validating : corrected tool_use
    validating --> needs_review : fails, attempt 2
    valid --> [*]
    needs_review --> [*]
```
<!-- /diagram:invoice_states -->

Each invoice has exactly two terminal states, `Valid` and `Needs review`. The only loop is `Validating → Retrying → Validating`, and it is bounded by the attempt counter.

## 8. Integration Architecture
| ID | Interface | From → To | Protocol / format | AuthN / AuthZ | Pattern (sync/async, frequency) | Error handling | Satisfies |
|---|---|---|---|---|---|---|---|
| INT-001 | Claude Messages API | `extractor` → `claude_api` | HTTPS, JSON (`messages.create`, document/image blocks, tools) | API key in `x-api-key` from `ANTHROPIC_API_KEY` | sync, 1–2 per invoice | SDK retries on 429/5xx with backoff, timeout (proposed 60 s); then review queue | FR-002–FR-008, FR-013 |
| INT-002 | Claude Batches API (Could) | `runner` → `batches_api` | HTTPS, JSON batch submit / poll / results | same API key | async, per run | Per-result errors go through the same validate/route path; retry is a follow-up single call | FR-024, NFR-010 |
| INT-003 | Input folder | `input_folder` → `run_controller` | File system read; PDF, PNG, JPEG | OS file permissions | per run | Unsupported / unreadable → review, run continues | FR-001, FR-017 |
| INT-004 | Valid and review outputs | `output_writer` → stores | JSON files (assumption, OQ-4) | OS file permissions | per invoice | Atomic write (temp file + rename, proposed) | FR-015, FR-016 |
| INT-005 | HTTP endpoint (Could) | client → `http_api` | HTTPS POST multipart → JSON | Proposed: API key or network restriction (OQ-9) | sync, per request | 4xx for unsupported type without a model call; 5xx on internal error | FR-022, US-008 |
| INT-006 | Downstream consumer | `valid_store` → ERP / AP workflow | JSON files, pulled by consumer | outside scope | outside scope | outside scope (non-goal) | US context |

## 9. Deployment Architecture
<!-- diagram:deployment -->
```mermaid
%% Deployment View: Core release: one Python process on a controlled host; stretch API optional
flowchart LR
    engineer(["FDE / Operator"]):::person
    subgraph host["Controlled host (dev laptop / batch VM or container, proposed)"]
        env_secret["ANTHROPIC_API_KEY<br/><i>[env var / secrets store]</i>"]:::infra
        runner["Extraction runner<br/><i>[Python 3 + anthropic + Pydantic]</i>"]:::container
        http_api["Extraction HTTP API<br/><i>[FastAPI / uvicorn, Could]</i>"]:::container
    end
    subgraph storage_zone["Access-controlled storage (local disk or file share)"]
        input_folder[/"Input folder"\]:::storage
        config[/"Config"\]:::storage
        valid_store[/"Valid output"\]:::storage
        review_store(["needs_review output"]):::human
        cost_log[("Call & cost log")]:::database
    end
    subgraph saas["Anthropic (external SaaS)"]
        claude_api["Claude Messages API"]:::ai
        batches_api[["Claude Batches API"]]:::external
    end
    engineer -->|"CLI [shell]"| runner
    env_secret -->|"key at runtime"| runner
    http_api -->|"in-process"| runner
    input_folder ==>|"read"| runner
    config -->|"read"| runner
    runner ==>|"write"| valid_store
    runner ==>|"write"| review_store
    runner ==>|"append"| cost_log
    runner -->|"HTTPS [TLS 1.2+]"| claude_api
    runner -.->|"HTTPS (Could) [TLS 1.2+]"| batches_api
    classDef ai fill:#6B4FBB,stroke:#4E3A8A,color:#fff
    classDef container fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef database fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef external fill:#999999,stroke:#6B6B6B,color:#fff
    classDef human fill:#FFE6CC,stroke:#D79B00,color:#000
    classDef infra fill:#F5F5F5,stroke:#666666,color:#333
    classDef person fill:#08427B,stroke:#073B6F,color:#fff
    classDef storage fill:#438DD5,stroke:#3C7FC0,color:#fff
```
<!-- /diagram:deployment -->

| Environment | Purpose | Notes |
|---|---|---|
| dev (engineer laptop) | Build and run against the 10-invoice test set | Test invoices only; key in local env, never committed |
| test / eval | Re-run the test set per model tier (NFR-006) | Same code and config schema; expected-values file for scoring |
| prod (proposed: batch VM or container) | Scheduled or on-demand runs over real invoices | Access-controlled share for input and outputs; secrets store injects key |

Runtime is one Python process. Scaling for ~50k invoices a month is by the Batches API and prompt caching, not by more instances (NFR-010). Optional bounded concurrency (proposed 4 workers) is available if NFR-004 is at risk.

## 10. Security Architecture
<!-- diagram:security -->
```mermaid
%% Security and Trust Boundaries: Supplier commercial and banking data leaves the trusted zone only to Anthropic over TLS
flowchart LR
    subgraph trusted["Trusted zone: operator host + access-controlled storage"]
        env_secret["ANTHROPIC_API_KEY<br/><i>[env var, never logged]</i>"]:::infra
        content_builder["Content builder"]:::component
        extractor["Extraction client"]:::component
        validator{"Invoice validator"}:::gate
        valid_store[/"Valid output"\]:::storage
        review_store(["needs_review output"]):::human
        cost_log[("Call & cost log<br/><i>[key redacted]</i>")]:::database
    end
    subgraph untrusted_in["Untrusted input"]
        supplier_doc[/"Supplier invoice file"\]:::storage
    end
    subgraph saas["Anthropic (external processor)"]
        claude_api["Claude Messages API"]:::ai
    end
    supplier_doc ==>|"untrusted content"| content_builder
    content_builder -->|"content block"| extractor
    env_secret -->|"x-api-key header"| extractor
    extractor -->|"invoice data [HTTPS TLS 1.2+]"| claude_api
    claude_api -.->|"tool_use (untrusted)"| extractor
    extractor -->|"schema + rules"| validator
    validator ==>|"only valid"| valid_store
    validator ==>|"failed + raw"| review_store
    extractor ==>|"audit, no secrets"| cost_log
    classDef ai fill:#6B4FBB,stroke:#4E3A8A,color:#fff
    classDef component fill:#85BBF0,stroke:#5D82A8,color:#000
    classDef database fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef gate fill:#F5A623,stroke:#B57A14,color:#000
    classDef human fill:#FFE6CC,stroke:#D79B00,color:#000
    classDef infra fill:#F5F5F5,stroke:#666666,color:#333
    classDef storage fill:#438DD5,stroke:#3C7FC0,color:#fff
    style trusted stroke:#CC0000,stroke-width:2px,stroke-dasharray:6 3,fill:none
```
<!-- /diagram:security -->

| Concern | Design |
|---|---|
| Identity & authentication | Operator authenticates to the host (OS login). Service authenticates to Anthropic with an API key. HTTP API auth proposed (OQ-9). |
| Authorisation | File-system permissions limit input, outputs and logs to the AP/engineering group (NFR-008). |
| Secrets | `ANTHROPIC_API_KEY` from environment / secrets store at runtime; never in config files, logs, outputs or source control; `.env` git-ignored (NFR-007). |
| Data protection | TLS 1.2+ to Anthropic; outputs and logs on access-controlled storage; disk encryption on the host (proposed). Raw responses can hold supplier bank details: same protection as outputs. |
| AI-specific controls | Invoice content treated as untrusted input (possible embedded instructions): forced tool choice limits the model to one structured action; no tools with side effects; all output validated before it's written as valid; human review gate; no ERP/payment action (BR-007). |
| Audit | `API_CALL` per call with file id, attempt, model, tokens, cost, raw request metadata and response (FR-018, FR-021); `sha256` per source file (NFR-009). |
| Compliance | No regulated PHI/PCI stated; supplier banking data is commercially sensitive. Anthropic data-retention terms to be confirmed (OQ-7). |

## 11. Observability and Operations
| Signal | What | Where | Alert when |
|---|---|---|---|
| Logs | Per-call record: invoice id, attempt, model, tokens, cost, status, latency | `cost_log` (JSONL) | Any `failed` call status (operator reviews after run) |
| Metrics (per run) | Invoice count, valid/review counts, retry rate, total and average cost | Printed summary (FR-020) | Review rate > expected (proposed 20%); avg cost above budget |
| Eval | Field-level match vs expected values on the test set | Eval script (proposed) | Any of 8 valid invoices mismatches (NFR-001) or a defective invoice in valid output (NFR-002) |

Ownership: the FDE team runs and tunes the service; the AP clerk works the review output. No on-call for the core release.

## 12. NFR Realisation
| NFR ID | Target | How the architecture meets it | How it will be verified |
|---|---|---|---|
| NFR-001 | 8/8 valid invoices correct | `extractor` forced tool + null-not-guess prompt; Sonnet tier first | Eval run against expected values |
| NFR-002 | 0 rule breakers in valid output | `validator` is the only route to `valid_store`; `output_writer` writes one outcome per file | Test set includes 2 defective invoices; unit tests for BR-001–BR-004 |
| NFR-003 | ≤2 model calls per invoice | `retry_router` attempt counter | Count `API_CALL` rows per file in the log |
| NFR-004 | 10 invoices < 5 min | Sequential sync calls; optional bounded concurrency | Timed test run |
| NFR-005 | 4 dp; summary = sum of logs | `cost_tracker` with `Decimal`, summary from log | Unit test comparing summary to log sum |
| NFR-006 | Sonnet, then Haiku if accurate | Model ID in `config` | Run eval per tier; record result in OQ-6 |
| NFR-007 | Key never logged | Env var / secrets store; redaction in logger | Grep logs and outputs for key prefix; secret scan in CI |
| NFR-008 | Access-controlled storage | All stores in access-controlled zone | Permission review of host and share |
| NFR-009 | Traceability | `file_id` + `sha256` on every record and call | Spot-check trace from output to log |
| NFR-010 | 50k/month via Batches + caching | Adapters over one pipeline; cached system prompt (`cache_control`) | Batch mode run on test set gives identical outcomes to sync mode |

## 13. Resilience and Failure Modes
| Failure | Detection | Response | Data impact |
|---|---|---|---|
| Claude API 429 / 5xx / timeout | SDK exception | SDK retry with backoff (proposed 3), then `needs_review` reason `api_failure` | Logged as failed call; run continues |
| `stop_reason = max_tokens` | `extractor` check | Counted as a failed attempt; retry once (proposed: raise `max_tokens` on retry) | None |
| No `tool_use` block in response | `extractor` check | Failed attempt → retry flow | None |
| Validation fails twice | `retry_router` | `needs_review` with errors and raw response | None |
| Unsupported / corrupt / blank file | `content_builder` or validation | `needs_review`, attempts 0 (or 2 for blank scans) | None |
| Process crash mid-run | Missing end summary | Re-run; skip files already with an outcome (idempotency by `sha256`, proposed) | Partial outputs remain valid |
| Wrong price config | Cost per invoice looks off | Prices from config checked against docs.claude.com before runs | Cost figures only |

## 14. Implementation Guidance
### 14.1 Build sequence
| Phase | Scope (components / FRs) | Exit criteria |
|---|---|---|
| 1 | Walking skeleton: `run_controller`, `content_builder` (PDF), `extractor` with forced tool (FR-001–FR-007) | One PDF extracted to JSON |
| 2 | `validator` + `retry_router` + `output_writer` (FR-009–FR-017) | 2 defective invoices routed to review; no file in both outputs |
| 3 | Scans (image blocks), `max_tokens` handling (FR-002, FR-008) | All 10 test invoices processed |
| 4 | `cost_tracker`, config, summary (FR-018–FR-021) | Summary equals sum of logs; demo-ready |
| 5 (Could) | `http_api`, prompt caching, batch mode (FR-022–FR-024) | Same outcomes as sync mode on the test set |

### 14.2 Engineering notes
- Proposed layout: `invoice_extractor/{cli.py, pipeline.py, content.py, extract.py, validate.py, route.py, outputs.py, cost.py, config.py}`, with `api.py` and `batch.py` as adapters calling `pipeline.process_invoice()`.
- Generate the `record_invoice` tool input schema from the Pydantic model (or the reverse) so the two can't drift (AD-002).
- Keep the system prompt and tool definition stable and versioned; that makes them cacheable (FR-023) and makes runs comparable.
- Use `Decimal` for all money and cost values; compare totals with TOL from config.
- The Mermaid sources in `diagrams/*.mmd` are the code-adjacent copies of every diagram; keep them in the repo next to the code they describe.
- Edits made directly in the draw.io editor are lost when the pack is rebuilt from `diagrams/diagrams.spec.json`; change the spec instead.

## 15. Risks, Assumptions and Open Questions
### 15.1 Architecture risks
| ID | Risk | Impact | Likelihood | Mitigation |
|---|---|---|---|---|
| AR-001 | Retry "reconciles" a genuine supplier error into a passing invoice | H | M | AD-004 re-read prompt; keep attempt-1 raw response; flag invoices that passed only on retry for sampling (proposed) |
| AR-002 | Tool schema and Pydantic model drift apart | M | M | Single source of truth (AD-002 note) |
| AR-003 | Low-quality scans give wrong digits that still sum correctly | H | L | Business rules catch most; sample review of scanned invoices (proposed) |
| AR-004 | Raw responses in logs leak supplier banking data | H | L | Access-controlled storage, retention policy (OQ-7) |
| AR-005 | Prompt injection embedded in an invoice | M | L | No side-effecting tools; forced single tool; validation; human gate |

### 15.2 Assumptions
- Single Python process on a controlled host; batch VM or container for prod is **proposed**.
- Outputs are JSON files, one per invoice; call log is JSONL (**proposed**, PRD assumption on JSON).
- Config format (YAML/TOML/env) is **proposed**.
- TOL = 0.01 in invoice currency (PRD assumption).
- SDK transport retries (proposed 3, with backoff) do not count as extraction attempts for NFR-003 (see OQ-8).
- Proposed timeout 60 s per call and optional 4-worker concurrency are sizing **assumptions**.
- HTTP API auth mechanism is unspecified; API key or network restriction **proposed**.

### 15.3 Open questions
| # | Question | Blocks | Owner |
|---|---|---|---|
| OQ-1 | (PRD OQ 1) Is PO required for every supplier? Tool schema makes it optional, the brief treats it as an error. | BR-003 in `validator` | AP process owner |
| OQ-2 | (PRD OQ 2) Tolerance value and whether it varies by currency | `validator`, `config` | Finance owner |
| OQ-3 | (PRD OQ 3) Are any line items tax-inclusive? | BR-001 | AP process owner |
| OQ-4 | (PRD OQ 4) Output format and location for valid / review outputs | AD-006, INT-004, INT-006 | Engineering |
| OQ-5 | (PRD OQ 5) Cost currency: USD only or converted? | `cost_tracker` | Finance owner |
| OQ-6 | (PRD OQ 6) Which tier meets accuracy at lowest cost? | AD-008, `config` | Engineering |
| OQ-7 | (PRD OQ 7) Retention and access for logs and raw responses; Anthropic data-retention terms | §7, §10 | Compliance |
| OQ-8 | New: do SDK transport retries count toward the "≤2 model calls" limit in NFR-003? | `extractor` retry config | Engineering + PRD owner |
| OQ-9 | New: who calls the HTTP API and how is it authenticated? | INT-005, `http_api` | Engineering |
| OQ-10 | New: should invoices that pass only on retry be flagged for sampling review? | `retry_router`, AR-001 | Finance owner |

## 16. Traceability Matrix
| Requirement | Components (ids) | Diagrams | Decisions |
|---|---|---|---|
| FR-001 | `input_folder`, `run_controller`, `content_builder` | containers, components, workflow, seq_extract_valid | AD-001 |
| FR-002 | `content_builder`, `extractor`, `claude_api` | workflow, seq_extract_valid | AD-002 |
| FR-003 | `run_controller`, `extractor` | components, seq_extract_valid | AD-001 |
| FR-004 | `extractor` | components | AD-002 |
| FR-005 | `extractor`, `claude_api` | workflow, seq_extract_valid | AD-002 |
| FR-006 | `extractor` | seq_unreadable | AD-002 |
| FR-007 | `extractor` | seq_extract_valid | AD-002 |
| FR-008 | `extractor`, `retry_router` | seq_extract_valid, invoice_states | AD-003 |
| FR-009 | `validator` | components, seq_extract_valid | AD-003 |
| FR-010 | `validator` | seq_retry_review | AD-003 |
| FR-011 | `validator` | seq_retry_review | AD-003 |
| FR-012 | `validator` | seq_retry_review | AD-003 |
| FR-013 | `retry_router`, `extractor` | workflow, seq_retry_review, invoice_states | AD-003, AD-004 |
| FR-014 | `retry_router`, `review_store` | workflow, seq_retry_review, seq_unreadable, invoice_states | AD-003 |
| FR-015 | `output_writer`, `review_store` | seq_retry_review, data_model | AD-006 |
| FR-016 | `output_writer`, `valid_store` | seq_extract_valid, data_model | AD-006 |
| FR-017 | `run_controller` | seq_unreadable | AD-001 |
| FR-018 | `cost_tracker`, `cost_log` | seq_cost_summary, data_model | AD-007 |
| FR-019 | `config`, `cost_tracker`, `extractor` | components, seq_cost_summary | AD-007, AD-008 |
| FR-020 | `cost_tracker` | seq_cost_summary | AD-007 |
| FR-021 (Should) | `cost_log` | data_model, security | AD-006 |
| FR-022 (Could) | `http_api` | containers, deployment | AD-005 |
| FR-023 (Could) | `extractor`, `cost_tracker` | data_model | AD-005 |
| FR-024 (Could) | `runner`, `batches_api` | containers, deployment | AD-005 |
| NFR-001 | `extractor`, `claude_api` | seq_extract_valid | AD-002, AD-008 |
| NFR-002 | `validator`, `output_writer` | security, workflow | AD-003, AD-004 |
| NFR-003 | `retry_router` | seq_retry_review | AD-003 |
| NFR-004 | `run_controller` | deployment | AD-001 |
| NFR-005 | `cost_tracker` | seq_cost_summary | AD-007 |
| NFR-006 | `config` | containers | AD-008 |
| NFR-007 | `env_secret`, `extractor` | deployment, security | — |
| NFR-008 | `valid_store`, `review_store`, `cost_log` | deployment, security | AD-006 |
| NFR-009 | `cost_log`, `output_writer` | data_model, security | AD-006 |
| NFR-010 | `batches_api`, `runner` | containers, deployment | AD-005 |

## Appendix A: Diagram Index
| Page | Diagram | Type | Mermaid file |
|---|---|---|---|
| 1 | System Context | graph | `diagrams/01-context.mmd` |
| 2 | Container Architecture | graph | `diagrams/02-containers.mmd` |
| 3 | Component View: Extraction runner | graph | `diagrams/03-components.mmd` |
| 4 | Extraction Workflow and Review Gate | graph | `diagrams/04-workflow.mmd` |
| 5 | Sequence: extract a valid invoice | sequence | `diagrams/05-seq_extract_valid.mmd` |
| 6 | Sequence: retry once, then route to review | sequence | `diagrams/06-seq_retry_review.mmd` |
| 7 | Sequence: unreadable file or API failure | sequence | `diagrams/07-seq_unreadable.mmd` |
| 8 | Sequence: cost logging and run summary | sequence | `diagrams/08-seq_cost_summary.mmd` |
| 9 | Invoice Processing States | state | `diagrams/09-invoice_states.mmd` |
| 10 | Logical Data Model | er | `diagrams/10-data_model.mmd` |
| 11 | Deployment View | graph | `diagrams/11-deployment.mmd` |
| 12 | Security and Trust Boundaries | graph | `diagrams/12-security.mmd` |

## Appendix B: Glossary
| Term | Definition |
|---|---|
| HLSA | High-Level Solution Architecture |
| Forced tool call | `tool_choice` set to a named tool so Claude must answer with that tool's input |
| `needs_review` | Output for invoices that fail after one retry or can't be processed |
| TOL | Allowed rounding difference when comparing totals |
| P_in / P_out / P_cache | Price per million input, output and cache-read tokens |
| Batches API | Anthropic's asynchronous bulk processing at a lower price |
