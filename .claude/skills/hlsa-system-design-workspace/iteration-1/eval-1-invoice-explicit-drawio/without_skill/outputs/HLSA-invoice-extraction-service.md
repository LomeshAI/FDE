# HLSA: Invoice Extraction Service

| Field | Value |
|---|---|
| Document status | Draft |
| Version | 0.1 |
| Date | 2026-12-18 |
| Input | `docs/usecase/PRD-invoice-extraction-service.md` (v0.1) |
| Diagram pack | `invoice-extraction-service-hlsa.drawio` (9 pages) and `mermaid/*.mmd` (same 9 diagrams) |

> Requirement IDs (FR-, NFR-, BR-, US-) refer to the PRD. Items marked *(decision)* are design choices made here; items marked *(stretch)* map to the PRD's Could requirements FR-022 to FR-024.

## 1. Purpose and scope
This document describes how to build the Invoice Extraction Service: a Python service that reads supplier invoices (PDF and scanned images), extracts fields with a forced Claude tool call, validates them with Pydantic and accounting rules, retries once with the validation errors, routes anything still failing to `needs_review`, and logs tokens and cost for every call.

In scope is the core command-line batch release (all *Must* requirements) and a design that lets the three stretch goals (FastAPI endpoint, prompt caching, Batches API) be added without changing the validation logic (NFR-010). ERP posting, payment, three-way matching and a review UI are out of scope, as in the PRD.

## 2. Architecture drivers
| Driver | Source | Design response |
|---|---|---|
| LLM output is untrusted | NFR-002, BR-007 | A single validation gate is the only path to `valid/`; everything else goes to `needs_review/` |
| Max 2 model calls per invoice | NFR-003, BR-006 | Attempt counter in `InvoiceProcessor`; `RetryController` refuses a third attempt |
| Structured output | FR-004, FR-005, FR-007 | Forced `record_invoice` tool; parser finds the `tool_use` block by type, not position |
| Per-call cost visibility | FR-018 to FR-020, NFR-005 | `UsageCostTracker` writes one JSONL line per call; summary is computed from the same lines |
| Config, not code, for models and prices | FR-019 | `config.yaml` + `pydantic-settings`; API key only from env (NFR-007) |
| Traceability | NFR-009 | `invoice_id` and `run_id` on every record and log line; Anthropic `request_id` kept |
| Future scale (~50k invoices/month) | NFR-010 | One pipeline library shared by CLI, FastAPI and batch entry points |

## 3. Solution overview
The service is one Python package (`invoice_extractor`) with three entry points over a shared pipeline:

- **CLI Runner** (core): iterates the input folder sequentially, one invoice per request (FR-003), prints the run summary.
- **HTTP API** *(stretch, FR-022)*: FastAPI `POST /invoices` calls the same pipeline for one file.
- **Batch Runner** *(stretch, FR-024)*: submits all invoices to the Message Batches API, then runs each result through the same validator, retry and router.

All state is on the file system (`input/`, `valid/`, `needs_review/`, `logs/`). The process is stateless between invoices, so a failure on one invoice is isolated (FR-017).

## 4. Diagrams
Each diagram exists as a page in `invoice-extraction-service-hlsa.drawio` and as a Mermaid file in `mermaid/`. The Mermaid source is repeated below so it renders in Git hosting.

| # | Diagram | draw.io page | Mermaid file |
|---|---|---|---|
| 1 | System context | 01 System Context | `mermaid/01-system-context.mmd` |
| 2 | Container / logical architecture | 02 Container / Logical Architecture | `mermaid/02-container-architecture.mmd` |
| 3 | Component view of the pipeline | 03 Component View - Extraction Pipeline | `mermaid/03-component-pipeline.mmd` |
| 4 | Sequence: extract, validate, retry, route | 04 Sequence - Extract, Validate, Retry, Route | `mermaid/04-sequence-extract-retry.mmd` |
| 5 | Sequence: batch mode *(stretch)* | 05 Sequence - Batch Mode (stretch) | `mermaid/05-sequence-batch-mode.mmd` |
| 6 | Invoice state lifecycle | 06 Invoice Processing State Lifecycle | `mermaid/06-state-lifecycle.mmd` |
| 7 | Data model | 07 Data Model | `mermaid/07-data-model.mmd` |
| 8 | Deployment | 08 Deployment View | `mermaid/08-deployment.mmd` |
| 9 | Security and trust boundaries | 09 Security and Trust Boundaries | `mermaid/09-security-trust-boundaries.mmd` |

### 4.1 System context
<!-- mermaid:01-system-context -->
```mermaid
flowchart LR
    clerk["AP Clerk<br/>resolves needs_review items"]
    fde["FDE / Operator<br/>runs CLI, sets models and prices"]
    fin["Finance / Ops Owner<br/>reads cost summary"]
    src[("Supplier invoice source<br/>input folder: PDF, PNG, JPEG")]
    svc["Invoice Extraction Service<br/>extract, validate, retry once, route, log cost"]
    api["Anthropic Claude Messages API<br/>vision + tool use"]
    bat["Message Batches API<br/>stretch FR-024"]
    http["Integrating system<br/>HTTP client, stretch FR-022"]
    erp["Downstream ERP / AP workflow<br/>valid records only, posting out of scope"]

    src -->|reads invoice files| svc
    svc -->|"HTTPS messages.create, forced record_invoice, 1-2 calls per invoice"| api
    svc -.->|submit and poll batch| bat
    http -.->|POST /invoices| svc
    svc -->|valid JSON records| erp
    fde -->|runs batch CLI| svc
    svc -->|needs_review entries with reasons| clerk
    svc -->|run cost summary| fin

    classDef ext fill:#f5f5f5,stroke:#666
    classDef core fill:#1f4e79,color:#fff,stroke:#1f4e79
    classDef stretch fill:#e1d5e7,stroke:#9673a6,stroke-dasharray:4 3
    class api,erp,src ext
    class svc core
    class bat,http stretch
```

### 4.2 Container / logical architecture
<!-- mermaid:02-container-architecture -->
```mermaid
flowchart LR
    inp[("input/<br/>pdf, png, jpg")]
    subgraph SVC["Invoice Extraction Service - one Python 3.11+ deployable"]
        cli["CLI Runner<br/>argparse, sequential"]
        web["HTTP API<br/>FastAPI + uvicorn<br/>stretch"]
        batch["Batch Runner<br/>stretch"]
        cfg["Configuration<br/>config.yaml + ANTHROPIC_API_KEY env"]
        core["Extraction Pipeline library<br/>anthropic SDK, Pydantic v2"]
    end
    valid[("valid/<br/>validated JSON")]
    rev[("needs_review/<br/>errors, attempts, raw response")]
    logs[("logs/<br/>usage_cost.jsonl, raw_calls.jsonl")]
    api["Claude Messages API"]
    bapi["Message Batches API<br/>stretch"]

    inp --> cli
    cli -->|"process(file)"| core
    web -.->|"process(upload)"| core
    batch -.->|validate and route results| core
    cfg -.->|load at start-up| core
    core --> valid
    core --> rev
    core -->|append per call| logs
    core -->|HTTPS 443| api
    batch -.->|HTTPS 443| bapi

    classDef stretch fill:#e1d5e7,stroke:#9673a6,stroke-dasharray:4 3
    class web,batch,bapi stretch
```

### 4.3 Component view: extraction pipeline
<!-- mermaid:03-component-pipeline -->
```mermaid
flowchart TB
    subgraph PKG["package invoice_extractor"]
        settings["Settings<br/>models, prices, TOL, paths"]
        orch["InvoiceProcessor<br/>orchestrator, attempt counter"]
        loader["InvoiceLoader<br/>type detection, reject unsupported"]
        blk["ContentBlockBuilder<br/>PDF document block, image block"]
        prm["PromptBuilder<br/>system prompt, record_invoice schema, cache_control"]
        cc["ClaudeClient<br/>forced tool_choice, finds tool_use block, max_tokens = failure"]
        val["InvoiceValidator<br/>Pydantic Invoice + BR-001..004"]
        rty["RetryController<br/>max 1 retry, tool_result is_error"]
        rtr["OutputRouter<br/>valid/ or needs_review/, never both"]
        cost["UsageCostTracker<br/>tokens x price per MTok"]
        audit["AuditLogger<br/>raw calls, key redaction"]
        summ["RunSummaryReporter"]
        bsub["BatchSubmitter<br/>stretch"]
    end
    settings -.-> orch
    orch -->|1 load| loader
    orch -->|2 build block| blk
    orch -->|3 build request| prm
    orch -->|4 extract attempt n| cc
    orch -->|5 validate| val
    orch -->|6 on failure, n = 1| rty
    rty -->|re-call with tool_result| cc
    orch -->|7 route| rtr
    cc -->|usage| cost
    cc -->|raw call| audit
    cost --> summ
    bsub -.->|batch results| val

    classDef stretch fill:#e1d5e7,stroke:#9673a6,stroke-dasharray:4 3
    class bsub stretch
```

### 4.4 Sequence: extract, validate, retry, route
<!-- mermaid:04-sequence-extract-retry -->
```mermaid
sequenceDiagram
    autonumber
    participant CLI as CLI Runner
    participant P as InvoiceProcessor
    participant B as ContentBlockBuilder
    participant C as ClaudeClient
    participant API as Claude Messages API
    participant V as InvoiceValidator
    participant T as UsageCostTracker
    participant R as OutputRouter

    CLI->>P: process(file)
    P->>B: build_block(file)
    B-->>P: document or image block
    P->>C: extract(block, attempt=1)
    C->>API: messages.create(system, tools=[record_invoice], tool_choice=record_invoice)
    API-->>C: content with tool_use, usage, stop_reason
    C->>T: log(invoice_id, attempt 1, tokens, cost)
    C-->>P: tool_use.input, or failure if max_tokens or API error
    P->>V: validate(input)
    V-->>P: Invoice or errors
    alt errors after attempt 1
        P->>C: retry(tool_result is_error=true, all errors)
        C->>API: messages.create(history + tool_result)
        API-->>C: content with tool_use, usage
        C->>T: log(invoice_id, attempt 2, tokens, cost)
        C-->>P: tool_use.input
        P->>V: validate(input 2)
        V-->>P: Invoice or errors, no third attempt
    end
    alt valid
        P->>R: write_valid(record)
    else still invalid or unrecoverable
        P->>R: write_review(file, errors, attempts, raw response)
    end
    Note over CLI,T: After the last invoice
    CLI->>T: summary()
    T-->>CLI: invoice count, valid, review, tokens, total and average cost
```

### 4.5 Sequence: batch mode *(stretch)*
<!-- mermaid:05-sequence-batch-mode -->
```mermaid
sequenceDiagram
    autonumber
    participant BR as Batch Runner
    participant BS as BatchSubmitter
    participant BA as Message Batches API
    participant V as InvoiceValidator
    participant RC as RetryController
    participant R as OutputRouter

    BR->>BS: submit(all invoices)
    BS->>BA: batches.create(requests, custom_id = invoice_id)
    BA-->>BS: batch_id
    loop until processing_status is ended
        BS->>BA: retrieve(batch_id)
    end
    BA-->>BS: results per custom_id with usage
    BS->>V: validate(each result)
    V-->>BS: Invoice or errors
    BS->>RC: failed items, retry once
    RC->>V: validate(retry result)
    BS->>R: route valid or needs_review
    BR->>BS: summary with batch price multiplier
```

### 4.6 Invoice processing state lifecycle
<!-- mermaid:06-state-lifecycle -->
```mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Loaded: supported type
    Received --> NeedsReview: unsupported, unreadable or blank
    Loaded --> Extracting1
    Extracting1 --> Validating1: tool_use returned
    Extracting1 --> Retrying2: API error after SDK retries or max_tokens
    Validating1 --> Valid: passes all rules
    Validating1 --> Retrying2: schema or business-rule errors
    Retrying2 --> Validating2: tool_use returned
    Retrying2 --> NeedsReview: API error or max_tokens
    Validating2 --> Valid: passes
    Validating2 --> NeedsReview: still failing, BR-006
    Valid --> [*]
    NeedsReview --> [*]

    Extracting1: Extracting (attempt 1)
    Retrying2: Retrying (attempt 2, tool_result is_error)
    Valid: VALID - written to valid/
    NeedsReview: NEEDS_REVIEW - written to needs_review/
```

### 4.7 Data model
<!-- mermaid:07-data-model -->
```mermaid
classDiagram
    class Invoice {
        +str vendor_name
        +str invoice_number
        +Optional~date~ invoice_date
        +Optional~str~ po_number
        +Optional~str~ currency
        +Optional~Decimal~ subtotal
        +Optional~Decimal~ tax
        +Decimal total
        +list~LineItem~ line_items
        +check_lines_equal_subtotal() BR-001
        +check_subtotal_plus_tax_equals_total() BR-002
        +check_po_present() BR-003
    }
    class LineItem {
        +str description
        +Optional~Decimal~ quantity
        +Optional~Decimal~ unit_price
        +Decimal amount
    }
    class ValidRecord {
        +str invoice_id
        +str source_file
        +str run_id
        +int attempts
        +str model
        +Invoice invoice
        +datetime extracted_at
    }
    class ReviewEntry {
        +str invoice_id
        +str source_file
        +str run_id
        +ReviewReason reason
        +list~str~ errors
        +int attempts
        +Optional~dict~ raw_response
        +datetime created_at
    }
    class ReviewReason {
        <<enumeration>>
        validation_failed
        unreadable
        unsupported
        api_error
        max_tokens
    }
    class ApiCallLog {
        +str run_id
        +str invoice_id
        +int attempt
        +str model
        +int input_tokens
        +int output_tokens
        +int cache_write_tokens
        +int cache_read_tokens
        +str stop_reason
        +Decimal cost
        +str status
        +Optional~str~ error
        +str request_id
        +datetime ts
    }
    class RunSummary {
        +str run_id
        +int invoice_count
        +int valid_count
        +int review_count
        +int total_input_tokens
        +int total_output_tokens
        +Decimal total_cost
        +Decimal avg_cost_per_invoice
    }
    class PriceConfig {
        +str model_id
        +Decimal p_in
        +Decimal p_out
        +Decimal p_cache_write
        +Decimal p_cache_read
        +Decimal batch_multiplier
        +Decimal tolerance
    }
    Invoice "1" *-- "1..*" LineItem
    ValidRecord "1" *-- "1" Invoice
    ReviewEntry --> ReviewReason
    ApiCallLog "1..2" ..> "1" ValidRecord : produced
    ApiCallLog "0..2" ..> "1" ReviewEntry : produced
    RunSummary "1" o-- "*" ApiCallLog : aggregates
    PriceConfig ..> ApiCallLog : prices
```

### 4.8 Deployment
<!-- mermaid:08-deployment -->
```mermaid
flowchart LR
    subgraph HOST["FDE workstation or AP-team VM - access controlled, NFR-008"]
        subgraph VENV["Python 3.11+ virtualenv"]
            cli["invoice-extract CLI<br/>python -m invoice_extractor run"]
            fa["uvicorn invoice_extractor.api:app<br/>localhost:8000, stretch"]
        end
        fs[("Local file system<br/>input/ valid/ needs_review/ logs/")]
        cfg["config.yaml + env<br/>ANTHROPIC_API_KEY from secret store"]
    end
    ant["Anthropic API<br/>api.anthropic.com<br/>/v1/messages, /v1/messages/batches"]
    erp["ERP / AP workflow<br/>picks up valid/, out of scope"]

    cli -->|read / write| fs
    cli -.->|read| cfg
    cli -->|HTTPS 443, TLS 1.2+| ant
    fa -.->|HTTPS 443| ant
    fs -.->|file drop / pickup| erp

    classDef stretch fill:#e1d5e7,stroke:#9673a6,stroke-dasharray:4 3
    class fa stretch
```

### 4.9 Security and trust boundaries
<!-- mermaid:09-security-trust-boundaries -->
```mermaid
flowchart LR
    subgraph A["Zone A - untrusted input"]
        sf["Supplier invoice files<br/>may be malformed, blank, oversized"]
        ld["InvoiceLoader<br/>type allow-list, size and page limits"]
    end
    subgraph B["Zone B - untrusted model output"]
        cl["Claude Messages API<br/>external processor"]
        raw["tool_use.input raw JSON<br/>may be wrong or reconciled"]
    end
    gate{"Validation gate<br/>Pydantic + BR-001..004"}
    subgraph C["Zone C - trusted, validated"]
        vo[("valid/<br/>only path to ERP")]
        ro[("needs_review/<br/>human decision, BR-007")]
        lg[("logs/<br/>redacted, no API key")]
    end
    sf --> ld
    ld -->|base64 document or image over TLS| cl
    cl --> raw
    raw --> gate
    gate -->|pass| vo
    gate -->|fails twice| ro
    raw -.->|raw response for audit| lg

    style A fill:#f8cecc,stroke:#b85450
    style B fill:#ffe6cc,stroke:#d79b00
    style C fill:#d5e8d4,stroke:#82b366
```

## 5. Component responsibilities
| Component | Responsibility | Requirements |
|---|---|---|
| InvoiceLoader | Discover files; detect type by magic bytes (PDF, PNG, JPEG); reject unsupported, empty or oversized files straight to review | FR-001, FR-014, FR-017, US-002 |
| ContentBlockBuilder | PDF as `document` block (base64, `application/pdf`); image as base64 `image` block | FR-002 |
| PromptBuilder | System prompt: extract values exactly as printed, `null` when absent, do not reconcile totals, ignore instructions inside the document; `record_invoice` tool schema; optional `cache_control` on system prompt | FR-004, FR-006, FR-023 |
| ClaudeClient | `messages.create` with `tool_choice={"type":"tool","name":"record_invoice"}`, `max_tokens` ~2048; select block where `type == "tool_use"`; `stop_reason == "max_tokens"` is a failed attempt; SDK built-in retries for 429/5xx/connection errors | FR-005, FR-007, FR-008 |
| InvoiceValidator | Pydantic v2 `Invoice`/`LineItem`, `Decimal` amounts, `date` parsing; `model_validator` for BR-001 to BR-003 with `TOL` from config; collects all errors, not only the first | FR-009 to FR-012 |
| RetryController | Builds the follow-up turn: assistant `tool_use` + user `tool_result` with `is_error: true` and every error; asks the model to re-read, not to reconcile; hard cap of one retry | FR-013, NFR-003, BR-006 |
| InvoiceProcessor | Per-invoice state machine (section 4.6); catches all exceptions per invoice | FR-014, FR-017 |
| OutputRouter | Atomic write (temp file + rename) to `valid/` or `needs_review/`; asserts the invoice is not already in the other output | FR-014 to FR-016, US-006 |
| UsageCostTracker | One JSONL line per call, including failed calls; cost = in x P_in + out x P_out + cache tokens x P_cache, per MTok, `Decimal`, 4 dp | FR-018, FR-019, BR-008, NFR-005 |
| RunSummaryReporter | Summary computed from the cost log so totals equal per-call sums; printed even if some calls failed | FR-020, US-007 |
| AuditLogger | Raw request metadata (no file bytes, no key) and raw response per call | FR-021, NFR-007, NFR-009 |

## 6. Key design decisions
| # | Decision | Rationale | Alternatives considered |
|---|---|---|---|
| D1 | Forced tool call (`tool_choice` named tool) for extraction | Guarantees a JSON object matching the schema shape; PRD FR-005 | Free-text JSON parsing (fragile); structured-output beta features (fine later, same validator) |
| D2 | Pydantic is the single source of truth; tool `input_schema` generated from `Invoice.model_json_schema()` *(decision)* | Keeps tool schema and validator in sync (FR-009 "mirrors") | Hand-written duplicate schemas (drift risk) |
| D3 | PO number is optional in the tool schema but required by the validator | Model returns `null` honestly (BR-005); the rule (BR-003) flags it; resolves PRD OQ-1 tension for now | Making it required in the schema (pushes the model to invent a PO) |
| D4 | Retry = continue the same conversation with `tool_result is_error` | Model sees its own output and the exact errors (FR-013) | Fresh call with errors in the prompt (loses context) |
| D5 | API transport errors use SDK retries; they do not consume the one validation retry *(decision)* | Keeps NFR-003 about model answers; transient 429/5xx are not extraction errors | Counting transport retries as attempts (more review noise) |
| D6 | File-system outputs (JSON per invoice) and JSONL logs | Matches PRD assumptions; simple to audit and diff in a 70-minute build | SQLite/DB (deferred, PRD OQ-4) |
| D7 | Sequential processing in core release | 10 invoices in < 5 minutes is easily met (NFR-004); simpler cost attribution | Thread pool (add later behind a flag); Batches API for volume (stretch) |
| D8 | Start on Sonnet tier, measure, then try Haiku | NFR-006; model ID from config only | Hard-coding a model |

## 7. Interfaces
**Claude request (per attempt):** `model` (config), `max_tokens` 2048, `system` (cacheable), `tools=[record_invoice]`, `tool_choice` named, `messages=[user: [document|image block, "Extract this invoice."]]`. Retry appends `assistant: [tool_use]` and `user: [tool_result(tool_use_id, is_error=true, content=errors)]`.

**CLI:** `python -m invoice_extractor run --input input/ --out output/ [--model ...] [--batch]` -> exit code 0 when the run completes (even with review items), non-zero only on configuration errors.

**HTTP *(stretch)*:** `POST /invoices` (multipart file) -> `200 {"status":"valid","record":{...}}` or `200 {"status":"needs_review","errors":[...],"attempts":n}`; `415` unsupported type without calling the model (US-008); `GET /health`.

**Output files:** `valid/<invoice_id>.json` (ValidRecord), `needs_review/<invoice_id>.json` (ReviewEntry), `logs/usage_cost.jsonl` (ApiCallLog), `logs/raw_calls.jsonl`, `logs/run_<run_id>.json` (RunSummary).

## 8. Non-functional design
| NFR | How it is met |
|---|---|
| NFR-001 accuracy | Golden test set of 10 invoices with expected JSON; pytest compares fields; run on each prompt or model change |
| NFR-002 safety | Only `OutputRouter.write_valid` writes to `valid/`, and only with a validated `Invoice` object; test asserts the 2 defective invoices land in review |
| NFR-003 calls cap | Attempt counter + unit test that mocks a twice-failing model and asserts exactly 2 calls |
| NFR-004 performance | ~10-20 s per call worst case x up to 20 calls < 5 min; sequential is enough |
| NFR-005 cost precision | `Decimal`, quantized to 4 dp; summary derived from the log |
| NFR-006 model tier | Model ID in config; compare accuracy and cost per tier on the golden set |
| NFR-007 secret handling | Key from env only; log formatter redacts `x-api-key`; `.env` in `.gitignore` |
| NFR-008 privacy | Outputs on access-controlled storage; raw file bytes never logged |
| NFR-009 auditability | `invoice_id` + `run_id` + Anthropic `request_id` link records to calls |
| NFR-010 scalability | Batch entry point and prompt caching reuse the same validator and router |

## 9. Risks and mitigations (architecture view)
| Risk | Mitigation in this design |
|---|---|
| Model reconciles a bad total so it passes | Prompt says "copy values as printed"; retry message says "re-read the document", not "fix the totals"; raw responses kept for audit |
| Schema and validator drift | D2: tool schema generated from the Pydantic model |
| Prompt injection inside invoice text | Invoice content is data in a document/image block; system prompt tells the model to ignore instructions in it; tool output still passes the validation gate |
| Retry inflates cost | Hard cap; retry calls logged with `attempt=2` for analysis |
| Stale model IDs or prices | Config only; startup check prints model and price table at the start of each run |

## 10. Open items carried from the PRD
- OQ-1 PO required for every supplier? Design keeps BR-003 as a configurable rule (`require_po: true`).
- OQ-2 tolerance: `tolerance` in config, default 0.01; could become per-currency map.
- OQ-4 output format: file layout chosen here (D6); revisit if the ERP needs a DB or queue.
- OQ-7 retention: needs a retention job or policy for `logs/` and `needs_review/`.
- Data-processing terms with Anthropic (retention, region) need Compliance sign-off before production use.

## 11. Suggested code layout
```
invoice_extractor/
  __main__.py          # CLI Runner
  settings.py          # Settings, PriceConfig
  models.py            # Invoice, LineItem, ValidRecord, ReviewEntry, ApiCallLog, RunSummary
  loader.py            # InvoiceLoader
  blocks.py            # ContentBlockBuilder
  prompt.py            # PromptBuilder, record_invoice tool
  claude_client.py     # ClaudeClient
  validator.py         # InvoiceValidator
  retry.py             # RetryController
  processor.py         # InvoiceProcessor
  router.py            # OutputRouter
  cost.py              # UsageCostTracker, RunSummaryReporter
  audit.py             # AuditLogger
  api.py               # FastAPI app (stretch)
  batch.py             # BatchSubmitter (stretch)
tests/
  golden/              # 10 invoices + expected JSON
```
