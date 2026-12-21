# HLSA: Invoice Extraction Service

| Field | Value |
|---|---|
| Document type | High-Level Solution Architecture |
| Status | Draft |
| Version | 0.1 |
| Date | 2026-12-18 |
| Author | Prepared by Claude for the requester |
| Source requirements | `docs/usecase/PRD-invoice-extraction-service.md` (v0.1, Draft, 2026-12-18) |
| Diagram pack | `HLSA-invoice-extraction-service.drawio` (12 pages) · Mermaid sources in `diagrams/` |

## 1. Executive Summary
The Invoice Extraction Service turns supplier invoices (native PDFs and scanned images) into validated, structured JSON using the Claude Messages API with a forced `record_invoice` tool call. The chosen style is a **single-process batch pipeline**: one Python extraction library, driven by a CLI runner (Must) and optionally by a FastAPI endpoint (Could), with deterministic gates around one LLM step. Model output is treated as untrusted: Pydantic schema and business-rule validation (BR-001 to BR-004) decides every outcome, with exactly one self-correction retry and a `needs_review` output for everything else. Token usage and cost are logged per call from configuration-held prices, and the design leaves room for prompt caching and the Batches API without touching validation. The top risk is the model "reconciling" a genuinely wrong supplier total on retry so that it passes validation (AR-001).

## 2. Architectural Drivers
### 2.1 Key functional drivers
| Req ID | Requirement (short) | Architectural impact |
|---|---|---|
| FR-001, FR-002 | Accept PDF and scanned images; send as document / base64 image blocks | File loader with type detection; request builder with two block types; unsupported files never reach the model |
| FR-004, FR-005, FR-007 | `record_invoice` tool schema, forced `tool_choice`, find the `tool_use` block | Tool schema and Pydantic model must be generated from one definition; response parser searches content blocks |
| FR-008 | `max_tokens` stop = failed attempt | Response parser classifies truncation as failure feeding the retry controller |
| FR-009 to FR-012 | Pydantic types + total and PO rules | Dedicated validator component; tolerance from config |
| FR-013, FR-014 | Exactly one retry with `tool_result is_error`; then `needs_review` | Retry controller keeps the conversation for the second call; hard cap of 2 calls |
| FR-015, FR-016 | Separate valid and review outputs with reasons and raw response | Outcome router writes to exactly one of two stores |
| FR-017 | One failure must not stop the run | Per-invoice error isolation in the CLI runner |
| FR-018 to FR-020 | Per-call token/cost logging, prices from config, run summary | Cost tracker component and cost log; config loader |
| FR-022 to FR-024 (Could) | FastAPI endpoint, prompt caching, Batches API | Pipeline exposed as a library so additional drivers reuse it unchanged |

### 2.2 Quality attributes (from NFRs)
| NFR ID | Attribute | Target | Architectural response (see §12) |
|---|---|---|---|
| NFR-001 | Accuracy | 8/8 valid test invoices exactly correct | Forced tool schema, null-not-guess instruction, eval harness on the test set |
| NFR-002 | Safety | 0 rule-breaking invoices in valid output | Validator is the only path to `valid_out` |
| NFR-003 | Reliability | ≤2 model calls per invoice (sync) | Retry controller hard cap |
| NFR-004 | Performance | 10 invoices < 5 min (sync) | Sequential run is enough (≈ 20 calls); bounded concurrency optional |
| NFR-005 | Cost | Cost to ≥4 dp; summary = sum of call logs | Summary computed from cost log records, Decimal arithmetic |
| NFR-006 | Cost efficiency | Start Sonnet, move to Haiku if accuracy holds | Model id in config; eval harness compares tiers |
| NFR-007 | Security | API key only from `ANTHROPIC_API_KEY`, never logged | Secrets injected at runtime; log redaction |
| NFR-008 | Privacy | Logs/outputs on local or access-controlled storage | Single access-controlled file store |
| NFR-009 | Auditability | Every output traceable to file and API calls | `file_id`/`call_id` correlation across outputs and logs |
| NFR-010 | Scalability | ~50k invoices/month via Batches + caching, same validation | Batch driver feeds results into the same validator/router |

### 2.3 Constraints
- Python with the `anthropic` SDK and Pydantic; FastAPI for the stretch goal (PRD §13).
- Claude API access with current model IDs and prices from docs.claude.com (PRD §13).
- `max_tokens` around 2,048 per invoice; one invoice per request (PRD §13, FR-003).
- Built by teams of 2 in 70 minutes (PRD §13), which favours the simplest possible runtime.
- No ERP posting, payment or three-way matching (PRD Non-Goals, BR-007).

## 3. Architecture Principles and Key Decisions
### 3.1 Principles
- **LLM output is untrusted until validated:** nothing reaches `valid_out` without passing the Pydantic model and business rules (NFR-002, PRD S2 p.7).
- **One contract, two uses:** the `record_invoice` JSON schema and the `Invoice` Pydantic model come from one definition so they cannot drift (FR-004, FR-009).
- **Fail to a person, not silently:** every non-valid path ends in `needs_review` with reasons (FR-014, FR-015).
- **Configuration over code:** model ids, prices and tolerance live in config (FR-019).
- **Measure every call:** tokens and cost are logged for every attempt, including retries and failures (FR-018).

### 3.2 Decisions
| ID | Decision | Options considered | Rationale | Trade-off accepted | Drives |
|---|---|---|---|---|---|
| AD-001 | Single-process batch pipeline (CLI) as the core runtime | CLI batch; queue + workers; serverless per file | 10-invoice test set, 70-minute build, no throughput NFR beyond NFR-004 | No horizontal scaling in the core release; NFR-010 covered by the Batches API instead | FR-001, FR-017, NFR-004 |
| AD-002 | Extraction pipeline packaged as a library shared by CLI, HTTP and batch drivers | Logic inside CLI script; separate microservice | Lets FR-022 and FR-024 reuse validation and routing unchanged (NFR-010) | Slightly more structure than a single script | FR-022, FR-024, NFR-010 |
| AD-003 | Forced tool call (`tool_choice` = `record_invoice`) for structured output | Free-text JSON parsing; forced tool call | PRD mandates it (S2 p.17, p.21); gives schema-shaped input | Tool schema must be maintained alongside Pydantic model | FR-004, FR-005, FR-007 |
| AD-004 | Pydantic validator as the single gate to the valid output | Validate in prompt only; Pydantic + rules; separate rules engine | PRD names Pydantic (S2 p.18); deterministic and testable | Rules live in code, not a business-editable engine | FR-009 to FR-012, NFR-002 |
| AD-005 | One retry inside the same conversation using `tool_result` with `is_error: true` | No retry; N retries; fresh request on retry | PRD mandates exactly one (FR-013, BR-006); keeps context for correction | Up to 2× cost for failing invoices; retry prompt must ask to re-read, not reconcile (AR-001) | FR-013, NFR-003 |
| AD-006 | File-based outputs: JSON per invoice for valid and `needs_review`, JSONL for cost and raw call logs (proposed) | Local files; relational DB; message queue | PRD assumes local JSON (§12); zero infrastructure; easy to inspect | No concurrent multi-writer support or querying; revisit with OQ-4 | FR-015, FR-016, FR-018, FR-021 |
| AD-007 | Model id and prices in a config file; API key only from environment | Hard-coded; config file; remote config service | FR-019 and NFR-007 | Config must be refreshed when prices change (AR-004) | FR-019, NFR-006, NFR-007 |
| AD-008 | Bulk mode submits first attempts through the Batches API and runs any retry synchronously (proposed) | Retry via a second batch; retry synchronously | Keeps BR-006 and the same validator; retries are a small fraction | Retried invoices pay synchronous prices | FR-024, NFR-010 |

## 4. System Context
<!-- diagram:context -->
```mermaid
%% System Context: Users, upstream invoice source and external services. ERP posting and payment are out of scope (PRD Non-Goals).
flowchart LR
    supplier_docs[["Supplier invoices"]]:::external
    fde(["FDE / Operator"]):::person
    ap_clerk(["AP Clerk"]):::person
    finance_owner(["Finance Owner"]):::person
    ies["Invoice Extraction Service"]:::system
    claude_api[["Claude Messages API<br/><i>[Anthropic]</i>"]]:::external
    batches_api[["Claude Batches API<br/><i>[Anthropic, Could]</i>"]]:::external
    erp[["Downstream ERP / workflow"]]:::external
    supplier_docs ==>|"invoice files"| ies
    fde -->|"runs batch / configures [CLI]"| ies
    ies -->|"forced record_invoice call [HTTPS]"| claude_api
    ies -.->|"bulk extraction (stretch) [HTTPS]"| batches_api
    ies -.->|"needs_review entries"| ap_clerk
    ies -.->|"run cost summary"| finance_owner
    ies -.->|"valid JSON records (future)"| erp
    classDef external fill:#999999,stroke:#6B6B6B,color:#fff
    classDef person fill:#08427B,stroke:#073B6F,color:#fff
    classDef system fill:#1168BD,stroke:#0B4884,color:#fff
```
<!-- /diagram:context -->

The service sits between a folder of supplier invoices and three groups of people: the operator who runs it, AP clerks who resolve flagged invoices, and the finance owner who reads the cost summary. Its only runtime dependency is Anthropic's Claude API (Messages, plus Batches for the stretch goal). The downstream ERP is shown dashed because posting is explicitly out of scope; it is a future consumer of the valid JSON only.

## 5. Logical Architecture
<!-- diagram:containers -->
```mermaid
%% Container Architecture: One Python codebase: a shared extraction pipeline library driven by a CLI runner (Must) and an optional FastAPI endpoint (Could).
flowchart LR
    fde(["FDE / Operator"]):::person
    client_sys[["Calling system"]]:::external
    subgraph svc["Invoice Extraction Service"]
        input_store[/"Input folder<br/><i>[local / access-controlled FS]</i>"\]:::storage
        config[/"Config<br/><i>[YAML + env]</i>"\]:::storage
        cli_runner["CLI batch runner<br/><i>[Python]</i>"]:::container
        http_api["Extraction HTTP API<br/><i>[FastAPI, Could]</i>"]:::container
        pipeline["Extraction pipeline<br/><i>[Python lib, anthropic SDK, Pydantic]</i>"]:::container
        valid_out[/"Valid output<br/><i>[JSON files]</i>"\]:::storage
        review_out(["needs_review output<br/><i>[JSON files]</i>"]):::human
        cost_log[("Cost log<br/><i>[JSONL]</i>")]:::database
        audit_log[/"Raw call log<br/><i>[JSONL]</i>"\]:::storage
    end
    subgraph ext["Anthropic (external)"]
        claude_api["Claude Messages API<br/><i>[Anthropic]</i>"]:::ai
        batches_api["Claude Batches API<br/><i>[Anthropic, Could]</i>"]:::ai
    end
    fde -->|"run [shell]"| cli_runner
    client_sys -->|"POST invoice [HTTPS multipart]"| http_api
    input_store ==>|"PDF / PNG / JPEG"| cli_runner
    config -->|"models, prices, TOL"| pipeline
    cli_runner -->|"process(file) [in-process]"| pipeline
    http_api -->|"process(file) [in-process]"| pipeline
    pipeline -->|"messages.create [HTTPS / API key]"| claude_api
    pipeline -.->|"batch submit / poll [HTTPS / API key]"| batches_api
    pipeline ==>|"validated Invoice"| valid_out
    pipeline ==>|"errors + raw response"| review_out
    pipeline ==>|"tokens + cost per call"| cost_log
    pipeline ==>|"request meta + raw response"| audit_log
    classDef ai fill:#6B4FBB,stroke:#4E3A8A,color:#fff
    classDef container fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef database fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef external fill:#999999,stroke:#6B6B6B,color:#fff
    classDef human fill:#FFE6CC,stroke:#D79B00,color:#000
    classDef person fill:#08427B,stroke:#073B6F,color:#fff
    classDef storage fill:#438DD5,stroke:#3C7FC0,color:#fff
```
<!-- /diagram:containers -->

Everything runs from one Python codebase. The extraction pipeline holds all logic; the CLI runner and the optional HTTP API are thin drivers, so FR-022 adds an entry point without a second implementation. The four stores are plain files on access-controlled storage, which keeps the core release free of infrastructure.

### 5.1 Building blocks
| ID (diagram) | Name | Type | Responsibility | Technology | Owns data | Satisfies |
|---|---|---|---|---|---|---|
| `cli_runner` | CLI batch runner | container | Iterates the input folder, isolates per-invoice failures, prints run cost summary | Python (from PRD) | RUN | FR-001, FR-017, FR-020 |
| `http_api` | Extraction HTTP API | container (Could) | Accepts one invoice file, rejects unsupported types with 4xx, returns result | FastAPI (from PRD, stretch) | none | FR-022, US-008 |
| `pipeline` | Extraction pipeline | container (library) | Build request, call Claude, parse, validate, retry once, route, log cost | Python, `anthropic` SDK, Pydantic (from PRD) | none (writes stores) | FR-002 to FR-016, FR-018, FR-021 |
| `input_store` | Input folder | store | Holds invoice files to process | Local / access-controlled FS (assumption) | SOURCE_FILE (bytes) | FR-001 |
| `config` | Config | store | Model ids, per-million-token prices, tolerance, limits | YAML file + env vars (proposed) | price table | FR-019, NFR-006 |
| `valid_out` | Valid output | store | One JSON per validated invoice | JSON files (assumption, PRD §12) | INVOICE, LINE_ITEM | FR-016 |
| `review_out` | needs_review output | store / human queue | One JSON per failed invoice with reasons, attempts, raw response | JSON files (assumption) | REVIEW_ITEM | FR-014, FR-015 |
| `cost_log` | Cost log | store | Per-call token usage and cost | JSONL (proposed) | API_CALL | FR-018, FR-020, NFR-005 |
| `audit_log` | Raw call log | store | Request metadata and raw responses for audit/debug | JSONL (proposed) | raw responses | FR-021, NFR-009 |
| `claude_api` | Claude Messages API | external | Vision + tool-use extraction | Anthropic (from PRD) | n/a | FR-002, FR-005 |
| `batches_api` | Claude Batches API | external (Could) | Asynchronous bulk extraction at lower price | Anthropic (from PRD, stretch) | n/a | FR-024 |

### 5.2 Component view: extraction pipeline
<!-- diagram:components -->
```mermaid
%% Component View: Extraction Pipeline: Inside the pipeline container. Each component has one responsibility; only claude_client talks to Anthropic.
flowchart LR
    valid_out[/"Valid output<br/><i>[JSON files]</i>"\]:::storage
    review_out(["needs_review output<br/><i>[JSON files]</i>"]):::human
    cost_log[("Cost log<br/><i>[JSONL]</i>")]:::database
    subgraph pipe["Extraction pipeline (Python)"]
        loader["File loader"]:::component
        config_loader["Config loader"]:::component
        block_builder["Request builder"]:::component
        claude_client["Claude client<br/><i>[anthropic SDK]</i>"]:::component
        response_parser["Response parser"]:::component
        validator["Invoice validator<br/><i>[Pydantic]</i>"]:::component
        retry_ctrl["Retry controller"]:::component
        router["Outcome router"]:::component
        cost_tracker["Cost tracker"]:::component
    end
    subgraph ext["Anthropic (external)"]
        claude_api["Claude Messages API<br/><i>[Anthropic]</i>"]:::ai
    end
    loader -->|"bytes + media type"| block_builder
    loader -.->|"unreadable / unsupported"| router
    config_loader -->|"model id"| claude_client
    config_loader -->|"prices"| cost_tracker
    block_builder -->|"request"| claude_client
    claude_client -->|"messages.create [HTTPS]"| claude_api
    claude_client -->|"response"| response_parser
    claude_client -.->|"usage"| cost_tracker
    response_parser -->|"tool_use input"| validator
    validator -->|"errors (attempt 1)"| retry_ctrl
    retry_ctrl -.->|"tool_result is_error"| claude_client
    validator -->|"result"| router
    router ==> valid_out
    router ==> review_out
    cost_tracker ==> cost_log
    classDef ai fill:#6B4FBB,stroke:#4E3A8A,color:#fff
    classDef component fill:#85BBF0,stroke:#5D82A8,color:#000
    classDef database fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef human fill:#FFE6CC,stroke:#D79B00,color:#000
    classDef storage fill:#438DD5,stroke:#3C7FC0,color:#fff
```
<!-- /diagram:components -->

The pipeline splits into single-purpose components so each rule is testable on its own. Only `claude_client` talks to Anthropic, which gives one place for timeouts, SDK retries on 429/5xx and usage capture. The retry controller loops back to the client exactly once; the outcome router is the only writer to the two outputs.

| ID (diagram) | Name | Responsibility | Satisfies |
|---|---|---|---|
| `loader` | File loader | Detect media type (PDF/PNG/JPEG), check size and readability, reject unsupported without a model call | FR-001, US-002, US-008 |
| `config_loader` | Config loader | Load model ids, prices, tolerance; fail fast if missing | FR-019 |
| `block_builder` | Request builder | Build document or base64 image block, system prompt (null-not-guess, extract-as-printed), `record_invoice` tool, `tool_choice`; cache-control marker when enabled | FR-002 to FR-006, FR-023 |
| `claude_client` | Claude client | Call Messages API with timeout and SDK transport retries; return response and usage | FR-005, FR-018 |
| `response_parser` | Response parser | Locate the `tool_use` block by type; treat `max_tokens` or missing block as failed attempt | FR-007, FR-008 |
| `validator` | Invoice validator | Pydantic `Invoice`/`LineItem` types plus BR-001 to BR-004; returns all errors | FR-009 to FR-012 |
| `retry_ctrl` | Retry controller | On attempt-1 failure send all errors as `tool_result` with `is_error: true`; never a third call | FR-013, NFR-003 |
| `router` | Outcome router | Write to exactly one of `valid_out` / `review_out` with traceability ids | FR-014 to FR-016, NFR-009 |
| `cost_tracker` | Cost tracker | Compute cost per call (BR-008) with Decimal; write cost log; aggregate run summary | FR-018, FR-020, NFR-005 |

### 5.3 Workflow and human review
<!-- diagram:workflow -->
```mermaid
%% Extraction Workflow and Human Review: Control flow per invoice: deterministic gates around one LLM step; humans review anything that is not proven valid (FR-005, FR-008, FR-013, FR-014, BR-006).
flowchart LR
    wf_file[/"Invoice file"\]:::storage
    wf_type{"Supported and readable?"}:::gate
    wf_extract["Claude extract<br/><i>[forced record_invoice]</i>"]:::ai
    wf_stop{"tool_use present and not max_tokens?"}:::gate
    wf_validate["Invoice validator<br/><i>[Pydantic + BR-001..BR-004]</i>"]:::component
    wf_valid{"Valid?"}:::gate
    wf_attempt{"Attempt 1?"}:::gate
    wf_feedback["Send errors as tool_result is_error"]:::component
    valid_out[/"Valid output<br/><i>[JSON files]</i>"\]:::storage
    review_out(["needs_review output<br/><i>[JSON files]</i>"]):::human
    wf_clerk(["AP Clerk resolves (manual)"]):::human
    wf_file --> wf_type
    wf_type -->|"yes"| wf_extract
    wf_type -->|"no"| review_out
    wf_extract --> wf_stop
    wf_stop -->|"yes"| wf_validate
    wf_stop -->|"no"| wf_attempt
    wf_validate --> wf_valid
    wf_valid -->|"yes"| valid_out
    wf_valid -->|"no"| wf_attempt
    wf_attempt -->|"yes"| wf_feedback
    wf_feedback -.->|"retry once"| wf_extract
    wf_attempt -->|"no, attempt 2"| review_out
    review_out -.-> wf_clerk
    classDef ai fill:#6B4FBB,stroke:#4E3A8A,color:#fff
    classDef component fill:#85BBF0,stroke:#5D82A8,color:#000
    classDef gate fill:#F5A623,stroke:#B57A14,color:#000
    classDef human fill:#FFE6CC,stroke:#D79B00,color:#000
    classDef storage fill:#438DD5,stroke:#3C7FC0,color:#fff
```
<!-- /diagram:workflow -->

This view shows where control branches per invoice. There is one LLM step, surrounded by three deterministic gates (file check, response check, validation) and one retry loop. Every "no" path ends at the `needs_review` output and an AP clerk, because a human stays in the loop for anything not proven valid (BR-007).

## 6. Key Flows
### 6.1 Extract and validate one invoice with one retry (US-001, US-003, US-004, US-005)
<!-- diagram:seq_extract -->
```mermaid
%% Sequence: extract and validate one invoice with one retry
sequenceDiagram
    autonumber
    participant Run as CLI batch runner
    participant Pipe as Extraction pipeline
    participant Claude as Claude Messages API
    participant Val as Invoice validator
    participant Cost as Cost log
    participant Out as Valid output
    participant Rev as needs_review output
    Run->>Pipe: process(invoice.pdf)
    Pipe->>Claude: messages.create(document block, tool_choice=record_invoice)
    Claude-->>Pipe: tool_use input + usage
    Pipe-)Cost: log attempt 1 tokens + cost
    Pipe->>Val: Invoice.model_validate(input)
    alt valid on attempt 1
        Val-->>Pipe: ok
        Pipe-)Out: write invoice JSON
    else invalid on attempt 1
        Val-->>Pipe: errors (e.g. subtotal + tax != total)
        Pipe->>Claude: tool_result is_error=true with all errors
        Claude-->>Pipe: corrected tool_use + usage
        Pipe-)Cost: log attempt 2 tokens + cost
        Pipe->>Val: validate again
        alt valid on attempt 2
            Pipe-)Out: write invoice JSON
        else still invalid
            Pipe-)Rev: file, errors, attempts=2, raw response
        end
    end
    Note over Pipe,Claude: Never a third call (NFR-003, BR-006)
    Pipe-->>Run: outcome
```
<!-- /diagram:seq_extract -->

- **Trigger:** the CLI runner (or HTTP API) passes one invoice file to the pipeline.
- **Happy path:** one forced `record_invoice` call returns a `tool_use` block that passes the Pydantic model and BR-001 to BR-004; the invoice is written to the valid output and the call's tokens and cost are logged.
- **Failure handling:** on a validation failure all errors go back as `tool_result` with `is_error: true`; the corrected output is validated again. A second failure routes the invoice to `needs_review` with errors, attempt count and raw response. No third call.

### 6.2 Scanned invoice and processing failures (US-002, US-006)
<!-- diagram:seq_scan_failure -->
```mermaid
%% Sequence: scanned invoice and processing failures
sequenceDiagram
    autonumber
    participant Run as CLI batch runner
    participant Load as File loader
    participant Pipe as Extraction pipeline
    participant Claude as Claude Messages API
    participant Rev as needs_review output
    Run->>Load: load(scan.jpg)
    alt unsupported type or unreadable file
        Load-)Rev: reason, attempts=0, no model call
    else readable image
        Load->>Pipe: bytes + image/jpeg
        Pipe->>Claude: messages.create(base64 image block)
        alt API error after SDK retries
            Claude-->>Pipe: 429 / 5xx / timeout
            Pipe-)Rev: reason=api_failure, error logged
        else stop_reason=max_tokens or no tool_use
            Claude-->>Pipe: truncated response
            Note over Pipe: Counts as failed attempt, uses the one retry
        else blank scan, all fields null
            Claude-->>Pipe: tool_use with nulls
            Pipe-)Rev: validation errors after retry
        end
    end
    Run->>Run: continue with next invoice
```
<!-- /diagram:seq_scan_failure -->

- **Trigger:** a PNG/JPEG scan (or an unsupported/corrupt file) is found in the input folder.
- **Happy path:** the loader identifies the image, the pipeline sends it as a base64 image block, and the rest follows flow 6.1.
- **Failure handling:** unsupported or unreadable files go straight to `needs_review` without a model call; API errors after SDK transport retries go to `needs_review` with `reason=api_failure`; truncated or tool-less responses count as a failed attempt; the runner always continues with the next file (FR-017).

### 6.3 Batch run and cost summary (US-007)
<!-- diagram:seq_cost_summary -->
```mermaid
%% Sequence: batch run and cost summary
sequenceDiagram
    autonumber
    actor Op as FDE / Operator
    participant Run as CLI batch runner
    participant Cfg as Config
    participant Pipe as Extraction pipeline
    participant Cost as Cost log
    Op->>Run: run --input ./invoices
    Run->>Cfg: load model IDs, prices, TOL
    Cfg-->>Run: config (no API key in file)
    loop each invoice file
        Run->>Pipe: process(file)
        Pipe-)Cost: 1-2 call records
        Pipe-->>Run: valid or needs_review
    end
    Run->>Cost: aggregate this run
    Cost-->>Run: tokens, cost per call
    Run-->>Op: print summary: counts, tokens, total and avg cost
    Note over Run,Cost: Summary total = sum of call records, 4 dp
```
<!-- /diagram:seq_cost_summary -->

- **Trigger:** the operator runs the CLI against an input folder.
- **Happy path:** config is loaded once; each invoice produces one or two cost records; at the end the runner aggregates the cost log for this `run_id` and prints counts, tokens, total and average cost.
- **Failure handling:** calls that fail before returning usage are logged with an error outcome and zero tokens, so the summary still prints (US-007 AC3).

### 6.4 Bulk mode via Batches API (US-009, Could)
<!-- diagram:seq_batch -->
```mermaid
%% Sequence: bulk mode via Batches API (Could)
sequenceDiagram
    autonumber
    participant Run as CLI batch runner
    participant Pipe as Extraction pipeline
    participant Batch as Claude Batches API
    participant Claude as Claude Messages API
    participant Val as Invoice validator
    Run->>Pipe: process_batch(files)
    Pipe-)Batch: create batch (cached system prompt, custom_id=file)
    loop until batch ended
        Pipe->>Batch: poll status
    end
    Batch-->>Pipe: results per custom_id + usage
    loop each result
        Pipe->>Val: same validation as sync path
        opt invalid on attempt 1
            Pipe->>Claude: synchronous retry with tool_result is_error
        end
    end
    Note over Pipe,Claude: Retries reuse the sync path so validation logic is unchanged
```
<!-- /diagram:seq_batch -->

- **Trigger:** the operator runs the CLI in batch mode for large volumes.
- **Happy path:** all first attempts are submitted as one batch with the cached system prompt, keyed by `custom_id`; results are validated and routed exactly as in the synchronous path.
- **Failure handling:** an invalid first result gets its single retry synchronously (AD-008); expired or errored batch entries go to `needs_review`.

## 7. Data Architecture
<!-- diagram:data_model -->
```mermaid
%% Logical Data Model
erDiagram
    RUN {
        uuid run_id PK
        timestamp started_at
        enum mode "sync or batch"
        string model_id
        int invoice_count
        decimal total_cost
    }
    SOURCE_FILE {
        uuid file_id PK
        uuid run_id FK
        string file_name
        string media_type
        string sha256
        enum status "valid or needs_review"
    }
    INVOICE {
        uuid invoice_id PK
        uuid file_id FK
        string vendor_name
        string invoice_number
        date invoice_date
        string po_number "required by BR-003"
        string currency
        decimal subtotal
        decimal tax
        decimal total
    }
    LINE_ITEM {
        uuid line_id PK
        uuid invoice_id FK
        string description
        decimal quantity
        decimal unit_price
        decimal amount
    }
    REVIEW_ITEM {
        uuid review_id PK
        uuid file_id FK
        json errors
        int attempts
        json raw_response "Confidential"
    }
    API_CALL {
        uuid call_id PK
        uuid file_id FK
        int attempt
        string model_id
        int input_tokens
        int output_tokens
        int cache_read_tokens
        decimal cost
        enum outcome
    }
    RUN ||--|{ SOURCE_FILE : "processes"
    SOURCE_FILE ||--o| INVOICE : "yields valid"
    SOURCE_FILE ||--o| REVIEW_ITEM : "flagged as"
    INVOICE ||--|{ LINE_ITEM : "contains"
    SOURCE_FILE ||--o{ API_CALL : "costed by"
```
<!-- /diagram:data_model -->

| Entity | Purpose | Classification | Retention | System of record |
|---|---|---|---|---|
| RUN | One execution of the CLI or batch, for the cost summary | Internal | TBD: OQ-7 | This system (cost log) |
| SOURCE_FILE | Original invoice file and its processing status | Confidential (supplier commercial and banking data) | TBD: OQ-7 | Input store |
| INVOICE | Validated header fields | Confidential | TBD: OQ-7 | This system until a downstream consumer exists |
| LINE_ITEM | Validated invoice lines | Confidential | TBD: OQ-7 | This system |
| REVIEW_ITEM | Failed invoice with errors, attempts and raw model response | Confidential | TBD: OQ-7 | This system |
| API_CALL | Per-call model, tokens, cost and outcome | Internal | TBD: OQ-7 | This system (cost log) |

The data model is logical: in the core release each entity is a JSON document or JSONL record keyed by the ids shown (AD-006). `file_id` and `call_id` link every output back to its source file and API calls (NFR-009).

<!-- diagram:invoice_states -->
```mermaid
%% Invoice Processing Lifecycle
stateDiagram-v2
    direction LR
    state "Received" as received
    state "Extracting (attempt 1)" as extracting
    state "Validating" as validating
    state "Retrying (attempt 2)" as retrying
    state "Valid" as valid
    state "Needs review" as needs_review
    [*] --> received
    received --> extracting : supported and readable
    received --> needs_review : unsupported / unreadable
    extracting --> validating : tool_use returned
    extracting --> retrying : max_tokens / no tool_use
    validating --> valid : passes
    validating --> retrying : fails on attempt 1
    retrying --> validating : corrected tool_use
    validating --> needs_review : fails on attempt 2
    retrying --> needs_review : API failure
    valid --> [*]
    needs_review --> [*] : handed to AP Clerk
```
<!-- /diagram:invoice_states -->

The lifecycle shows that an invoice can reach the model at most twice and always ends in exactly one terminal state, `Valid` or `Needs review` (FR-014, US-006 AC2).

## 8. Integration Architecture
| ID | Interface | From → To | Protocol / format | AuthN / AuthZ | Pattern (sync/async, frequency) | Error handling | Satisfies |
|---|---|---|---|---|---|---|---|
| INT-001 | Claude Messages API | `pipeline` → `claude_api` | HTTPS / JSON, document + image blocks, tool use | API key (`ANTHROPIC_API_KEY`) via `x-api-key` header | Sync, 1–2 calls per invoice | SDK retries with backoff on 429/5xx/timeouts (proposed: 2 transport retries, 60 s timeout); then `needs_review` with `api_failure` | FR-002, FR-005, FR-013 |
| INT-002 | Claude Batches API (Could) | `pipeline` → `batches_api` | HTTPS / JSONL batch requests | API key | Async, submit + poll per bulk run | Errored/expired entries routed to `needs_review`; invalid results get one sync retry | FR-024, NFR-010 |
| INT-003 | Invoice intake | `input_store` → `cli_runner` | File system, PDF/PNG/JPEG | OS file permissions | Batch, per run | Unsupported/unreadable files to `needs_review`; run continues | FR-001, FR-017 |
| INT-004 | Extraction HTTP API (Could) | `client_sys` → `http_api` | HTTPS multipart upload → JSON | Proposed: API key or SSO token at gateway (OQ-9) | Sync, per request | 4xx for unsupported type before any model call; 5xx/`needs_review` result for processing failures | FR-022, US-008 |
| INT-005 | Outputs to downstream | `valid_out` → downstream ERP (future) | JSON files | File permissions | Batch, pull by consumer | Not integrated in this release (Non-Goal) | FR-016 |

An integration view diagram is omitted: there is one external service family (Anthropic) and file-based I/O, which the container and deployment views already show.

## 9. Deployment Architecture
<!-- diagram:deployment -->
```mermaid
%% Deployment View: Core release runs as a CLI job on one host or container; the FastAPI service is an optional second process on the same image (proposed).
flowchart LR
    fde(["FDE / Operator"]):::person
    subgraph env["Company environment / private network (proposed)"]
        host["Batch host<br/><i>[Linux VM or container, Python 3.x]</i>"]:::infra
        cli_runner["CLI batch runner<br/><i>[Python]</i>"]:::container
        http_api["Extraction HTTP API<br/><i>[FastAPI, Could]</i>"]:::container
        secrets["Secrets store<br/><i>[env var / vault]</i>"]:::infra
        fileshare[/"Access-controlled file store"\]:::storage
        egress["Egress proxy / firewall<br/><i>[allow api.anthropic.com]</i>"]:::infra
    end
    subgraph saas["Anthropic (external SaaS)"]
        claude_api["Claude Messages API<br/><i>[Anthropic]</i>"]:::ai
        batches_api["Claude Batches API<br/><i>[Anthropic, Could]</i>"]:::ai
    end
    fde -->|"SSH / CI job [SSO]"| host
    host -->|"runs"| cli_runner
    host -->|"runs (optional)"| http_api
    secrets -->|"ANTHROPIC_API_KEY at runtime"| host
    fileshare ==>|"read / write [mounted volume]"| cli_runner
    cli_runner -->|"HTTPS"| egress
    http_api -->|"HTTPS"| egress
    egress -->|"TLS 1.2+"| claude_api
    egress -.->|"TLS 1.2+"| batches_api
    classDef ai fill:#6B4FBB,stroke:#4E3A8A,color:#fff
    classDef container fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef infra fill:#F5F5F5,stroke:#666666,color:#333
    classDef person fill:#08427B,stroke:#073B6F,color:#fff
    classDef storage fill:#438DD5,stroke:#3C7FC0,color:#fff
```
<!-- /diagram:deployment -->

| Environment | Purpose | Notes |
|---|---|---|
| dev (laptop) | Build and demo during the session | Synthetic 10-invoice test set; personal API key in env var |
| test | Run the eval harness across model tiers (NFR-006) | Same test set; separate API key and spend limit (proposed) |
| prod (proposed) | Process real supplier invoices | Access-controlled host and file store; real invoices only here |

The core release is a CLI job on one Linux VM or container (proposed, cloud-neutral). The optional FastAPI process runs from the same image behind the existing ingress. Outbound traffic goes only to the Anthropic API through an egress allow-list. No scaling is needed for the test set; volume growth is handled by the Batches API (NFR-010) rather than more hosts.

## 10. Security Architecture
<!-- diagram:security -->
```mermaid
%% Security and Trust Boundaries: Invoice content and model output cross trust boundaries; the validator is the control that stops untrusted output reaching the valid store (NFR-002, NFR-007 to NFR-009).
flowchart LR
    subgraph untrusted_in["Untrusted input (supplier documents)"]
        supplier_docs[["Supplier invoices"]]:::external
    end
    subgraph trusted["Trusted processing zone"]
        pipeline["Extraction pipeline<br/><i>[Python lib, anthropic SDK, Pydantic]</i>"]:::container
        validator{"Invoice validator<br/><i>[Pydantic]</i>"}:::gate
        secrets["Secrets store<br/><i>[env var / vault]</i>"]:::infra
        valid_out[/"Valid output<br/><i>[JSON files]</i>"\]:::storage
        review_out(["needs_review output<br/><i>[JSON files]</i>"]):::human
        audit_log[/"Raw call log<br/><i>[JSONL]</i>"\]:::storage
    end
    subgraph saas["Third-party AI service (Anthropic)"]
        claude_api["Claude Messages API<br/><i>[Anthropic]</i>"]:::ai
    end
    supplier_docs ==>|"file type + size checks"| pipeline
    secrets -->|"API key, never logged"| pipeline
    pipeline -->|"invoice content [TLS, x-api-key]"| claude_api
    claude_api -.->|"untrusted tool_use output"| pipeline
    pipeline -->|"schema + BR checks"| validator
    validator ==>|"only if valid"| valid_out
    validator ==>|"otherwise"| review_out
    pipeline ==>|"redacted request meta + raw response"| audit_log
    classDef ai fill:#6B4FBB,stroke:#4E3A8A,color:#fff
    classDef container fill:#438DD5,stroke:#3C7FC0,color:#fff
    classDef external fill:#999999,stroke:#6B6B6B,color:#fff
    classDef gate fill:#F5A623,stroke:#B57A14,color:#000
    classDef human fill:#FFE6CC,stroke:#D79B00,color:#000
    classDef infra fill:#F5F5F5,stroke:#666666,color:#333
    classDef storage fill:#438DD5,stroke:#3C7FC0,color:#fff
    style untrusted_in stroke:#CC0000,stroke-width:2px,stroke-dasharray:6 3,fill:none
    style trusted stroke:#CC0000,stroke-width:2px,stroke-dasharray:6 3,fill:none
```
<!-- /diagram:security -->

The two trust crossings are supplier documents coming in and model output coming back. Both are treated as untrusted: files are type- and size-checked before use, and model output can only reach the valid store through the validator. The API key flows only from the secrets store into the process and is redacted from all logs.

| Concern | Design |
|---|---|
| Identity & authentication | Operators reach the host through company SSO/SSH or a CI job (proposed). Claude API uses an organisation API key. HTTP API auth to be decided (OQ-9). |
| Authorisation | File-system permissions limit the input, outputs and logs to the AP/engineering group; separate API keys per environment with spend limits (proposed). |
| Secrets | `ANTHROPIC_API_KEY` from env/vault at runtime only; never in config files, logs, outputs or git (NFR-007); log redaction filter on headers. |
| Data protection | TLS 1.2+ to Anthropic; outputs and logs on access-controlled, encrypted-at-rest storage (NFR-008); raw responses kept only in `review_out` and `audit_log`. |
| AI-specific controls | Forced tool schema; Pydantic + BR validation before any write to `valid_out`; one bounded retry; retry prompt asks to re-read, not reconcile (AR-001); invoice text treated as data, so instructions embedded in a document cannot change routing, because routing is decided by code, not the model. |
| Audit | Every call logged with `file_id`, `call_id`, attempt, model, tokens, cost, outcome; every output carries `file_id` and the `call_id`s that produced it (NFR-009). |
| Compliance | No specific regime named in the PRD; supplier banking details are treated as Confidential. Data-processing terms with Anthropic and retention to be confirmed (OQ-7, OQ-10). |

## 11. Observability and Operations
| Signal | What | Where | Alert when |
|---|---|---|---|
| Logs | Per-call record (FR-018), raw request metadata and response (FR-021), per-invoice outcome | `cost_log`, `audit_log` (JSONL) | Any run with API failures > 0 |
| Metrics | Valid vs review rate, retry rate, tokens and cost per invoice, run duration | Run summary (stdout); later a dashboard (proposed) | Review rate above baseline (e.g. > 20%, proposed); avg cost per invoice above budget |
| Eval | Accuracy on the 10-invoice test set per model tier | Eval harness output | Any valid test invoice mismatched or defective invoice passed |

Runbook triggers: API key or quota errors (rotate key / raise limit), price or model changes on docs.claude.com (update config), rising review rate (inspect `review_out` reasons). The FDE team owns operation in this release.

## 12. NFR Realisation
| NFR ID | Target | How the architecture meets it | How it will be verified |
|---|---|---|---|
| NFR-001 | 8/8 valid invoices correct | Forced `record_invoice` schema; null-not-guess prompt; PDF as document block, scans as image block (`block_builder`) | Eval harness comparing outputs to expected values |
| NFR-002 | 0 defective invoices in valid output | `router` writes to `valid_out` only after `validator` passes | 2 defective test invoices must land in `review_out`; unit tests for BR-001 to BR-004 |
| NFR-003 | ≤2 calls per invoice | `retry_ctrl` hard cap; transport retries do not count as attempts | Unit test on retry controller; count `API_CALL` records per `file_id` |
| NFR-004 | 10 invoices < 5 min | Sequential processing; optional bounded concurrency (proposed: 4) | Timed run on test set |
| NFR-005 | 4 dp; summary = sum of logs | `cost_tracker` uses Decimal; summary aggregated from `cost_log` | Test that summary equals sum of records |
| NFR-006 | Sonnet first, Haiku if accuracy holds | Model id in `config` | Eval harness on both tiers |
| NFR-007 | API key never exposed | Env/vault injection; log redaction | Secret scan of repo and logs |
| NFR-008 | Access-controlled storage | Single access-controlled file store for inputs, outputs, logs | Permission review |
| NFR-009 | Full traceability | `file_id` / `call_id` on every record and output | Spot-check: trace 3 outputs to source and calls |
| NFR-010 | ~50k/month without changing validation | Pipeline library + batch driver (AD-002, AD-008), prompt caching | Batch run of test set produces identical routing |

## 13. Resilience and Failure Modes
| Failure | Detection | Response | Data impact |
|---|---|---|---|
| Claude API 429 / 5xx / timeout | SDK exception | SDK transport retries with backoff; then `needs_review` with `api_failure`; run continues | None; invoice can be re-run |
| `stop_reason = max_tokens` or no `tool_use` block | `response_parser` | Counts as failed attempt; uses the single retry (FR-008) | None |
| Validation failure twice | `validator` | `needs_review` with all errors and raw response | None; human resolves |
| Unsupported or unreadable file | `loader` | `needs_review` with reason, no model call | None |
| Model "fixes" a wrong supplier total on retry | Not detectable by rules alone | Extract-as-printed prompt; raw attempt-1 response kept in `audit_log` for audit | Risk of wrong but consistent totals (AR-001) |
| Crash mid-run | Process exit | Re-run is idempotent: files already in an output (by `sha256`) are skipped (proposed) | Possible repeat cost for in-flight invoice only |
| Stale prices or model id | Cost mismatch vs console | Update `config`; prices are never in code | Historic cost records keep the price used |

## 14. Implementation Guidance
### 14.1 Build sequence
| Phase | Scope (components / FRs) | Exit criteria |
|---|---|---|
| 1 | Walking skeleton: `config_loader`, `loader`, `block_builder`, `claude_client`, `response_parser` for PDFs (FR-001 to FR-008) | One PDF returns a parsed `tool_use` input |
| 2 | `validator` with BR-001 to BR-004; `router` and both outputs (FR-009 to FR-012, FR-014 to FR-016) | 2 defective test invoices land in `needs_review` |
| 3 | `retry_ctrl` (FR-013); scans as image blocks (FR-002); per-invoice error isolation (FR-017) | 8/8 valid correct, 2/2 flagged, ≤2 calls each |
| 4 | `cost_tracker`, cost log, run summary, raw call log (FR-018 to FR-021) | Summary printed and equals sum of records |
| 5 (Could) | `http_api` (FR-022), prompt caching (FR-023), batch mode (FR-024) | Same routing results through each driver |

### 14.2 Engineering notes
- Define the invoice schema once (Pydantic `Invoice` / `LineItem`) and derive the `record_invoice` tool `input_schema` from it, so FR-004 and FR-009 cannot drift. Keep `po_number` nullable in the tool schema and enforce BR-003 in the validator, so a missing PO is reported rather than guessed (pending OQ-1).
- Use `Decimal` for all amounts and costs; tolerance `TOL` from config (default 0.01, PRD assumption).
- Version the system prompt and log the version in each `API_CALL` record.
- Suggested layout: `invoice_extraction/{config,loader,request,client,parser,validator,retry,router,cost}.py`, `cli.py`, `api.py` (Could), `tests/` with the 10-invoice set.
- The Mermaid sources in `diagrams/*.mmd` are the code-adjacent copies of every diagram; keep them in the repo next to the code they describe. Edit `diagrams/diagrams.spec.json` and regenerate rather than editing the `.mmd` or `.drawio` by hand.

## 15. Risks, Assumptions and Open Questions
### 15.1 Architecture risks
| ID | Risk | Impact | Likelihood | Mitigation |
|---|---|---|---|---|
| AR-001 | On retry the model adjusts a genuinely wrong supplier total so the invoice passes | H | M | Retry prompt asks to re-read the document, not reconcile; compare attempt-1 and attempt-2 totals and route to review if a printed amount changed (proposed); keep raw responses |
| AR-002 | Low-quality scans produce wrong digits that still satisfy the totals rules | H | L | Arithmetic rules catch most cases; flag low-confidence scans (future); eval on real scans before prod |
| AR-003 | File-based outputs do not support concurrent writers or querying at volume | M | M | Acceptable for core release; revisit with OQ-4 before NFR-010 volumes |
| AR-004 | Stale model id or prices give wrong cost figures | M | M | Config-only values; check docs.claude.com before runs |
| AR-005 | Raw responses with supplier banking data leak through logs | H | L | Access-controlled store, redaction, retention policy (OQ-7) |

### 15.2 Assumptions
- Runtime: one Linux VM or container, cloud-neutral (proposed).
- Storage: JSON files for outputs, JSONL for cost and raw call logs, on one access-controlled file store (PRD §12 assumption, proposed format).
- Config format: YAML plus environment variables (proposed).
- SDK transport retries: 2 retries, 60-second timeout (proposed); they do not count as extraction attempts.
- Bulk-mode retries run synchronously (AD-008, proposed).
- Idempotent re-runs by file hash (proposed).
- Optional concurrency of 4 parallel invoices if NFR-004 is at risk (proposed).

### 15.3 Open questions
| # | Question | Blocks | Owner |
|---|---|---|---|
| OQ-1 | Is a PO number required for every supplier? (PRD OQ 1) | BR-003 rule in `validator` | AP process owner |
| OQ-2 | Total-check tolerance and whether it varies by currency (PRD OQ 2) | `validator` config | Finance owner |
| OQ-3 | Are any line-item amounts tax-inclusive? (PRD OQ 3) | BR-001 logic | AP process owner |
| OQ-4 | Output format and location for valid and `needs_review` (PRD OQ 4) | AD-006, downstream integration | Engineering |
| OQ-5 | Cost reported in USD only or converted? (PRD OQ 5) | `cost_tracker` | Finance owner |
| OQ-6 | Which model tier meets accuracy at lowest cost? (PRD OQ 6) | `config` model id | Engineering |
| OQ-7 | Retention and access rules for logs and raw responses (PRD OQ 7) | `audit_log`, `review_out` | Compliance |
| OQ-8 | Should a change in a printed amount between attempt 1 and 2 force review even if attempt 2 is valid? (new, AR-001) | `retry_ctrl`, `router` | Finance owner |
| OQ-9 | How should callers of the HTTP API authenticate? (new) | `http_api` | Security / engineering |
| OQ-10 | Are data-processing terms with Anthropic in place for supplier banking data? (new) | Prod go-live | Compliance |

## 16. Traceability Matrix
| Requirement | Components (ids) | Diagrams | Decisions |
|---|---|---|---|
| FR-001 | `input_store`, `cli_runner`, `loader` | context, containers, components, seq_scan_failure | AD-001 |
| FR-002 | `loader`, `block_builder`, `claude_api` | components, seq_extract, seq_scan_failure | AD-003 |
| FR-003 | `block_builder` | components | AD-003 |
| FR-004 | `block_builder`, `validator` | components | AD-003, AD-004 |
| FR-005 | `block_builder`, `claude_client` | components, workflow, seq_extract | AD-003 |
| FR-006 | `block_builder` | components | AD-003 |
| FR-007 | `response_parser` | components, workflow | AD-003 |
| FR-008 | `response_parser`, `retry_ctrl` | workflow, seq_scan_failure, invoice_states | AD-005 |
| FR-009 | `validator` | components, workflow, seq_extract, security | AD-004 |
| FR-010 | `validator` | components, seq_extract | AD-004 |
| FR-011 | `validator` | components, seq_extract | AD-004 |
| FR-012 | `validator` | components, seq_extract | AD-004 |
| FR-013 | `retry_ctrl`, `claude_client` | components, workflow, seq_extract, invoice_states | AD-005 |
| FR-014 | `router`, `review_out` | workflow, seq_extract, seq_scan_failure, invoice_states | AD-005, AD-006 |
| FR-015 | `router`, `review_out` | containers, data_model | AD-006 |
| FR-016 | `router`, `valid_out` | containers, seq_extract, data_model | AD-006 |
| FR-017 | `cli_runner` | seq_scan_failure, seq_cost_summary | AD-001 |
| FR-018 | `cost_tracker`, `cost_log` | containers, components, seq_extract, seq_cost_summary, data_model | AD-006 |
| FR-019 | `config`, `config_loader` | containers, components, seq_cost_summary | AD-007 |
| FR-020 | `cli_runner`, `cost_tracker` | seq_cost_summary | AD-001 |
| FR-021 | `audit_log` | containers, security | AD-006 |
| FR-022 | `http_api` | containers, deployment | AD-002 |
| FR-023 | `block_builder`, `cost_tracker` | seq_batch | AD-002 |
| FR-024 | `pipeline`, `batches_api` | context, containers, seq_batch | AD-002, AD-008 |
| NFR-001 | `block_builder`, `validator` | components | AD-003 |
| NFR-002 | `validator`, `router` | workflow, security | AD-004 |
| NFR-003 | `retry_ctrl` | seq_extract, invoice_states | AD-005 |
| NFR-004 | `cli_runner` | seq_cost_summary | AD-001 |
| NFR-005 | `cost_tracker`, `cost_log` | seq_cost_summary | AD-007 |
| NFR-006 | `config` | containers | AD-007 |
| NFR-007 | `secrets` | deployment, security | AD-007 |
| NFR-008 | `fileshare` | deployment, security | AD-006 |
| NFR-009 | `router`, `cost_log`, `audit_log` | data_model, security | AD-006 |
| NFR-010 | `pipeline`, `batches_api` | seq_batch, deployment | AD-002, AD-008 |

## Appendix A: Diagram Index
| Page | Diagram | Type | Mermaid file |
|---|---|---|---|
| 1 | System Context | graph | `diagrams/01-context.mmd` |
| 2 | Container Architecture | graph | `diagrams/02-containers.mmd` |
| 3 | Component View: Extraction Pipeline | graph | `diagrams/03-components.mmd` |
| 4 | Extraction Workflow and Human Review | graph | `diagrams/04-workflow.mmd` |
| 5 | Sequence: extract and validate one invoice with one retry | sequence | `diagrams/05-seq_extract.mmd` |
| 6 | Sequence: scanned invoice and processing failures | sequence | `diagrams/06-seq_scan_failure.mmd` |
| 7 | Sequence: batch run and cost summary | sequence | `diagrams/07-seq_cost_summary.mmd` |
| 8 | Sequence: bulk mode via Batches API (Could) | sequence | `diagrams/08-seq_batch.mmd` |
| 9 | Invoice Processing Lifecycle | state | `diagrams/09-invoice_states.mmd` |
| 10 | Logical Data Model | er | `diagrams/10-data_model.mmd` |
| 11 | Deployment View | graph | `diagrams/11-deployment.mmd` |
| 12 | Security and Trust Boundaries | graph | `diagrams/12-security.mmd` |

## Appendix B: Glossary
| Term | Definition |
|---|---|
| HLSA | High-Level Solution Architecture |
| Forced tool call | `tool_choice` set to a named tool so Claude must answer with that tool's structured input |
| `needs_review` | Output holding invoices that are not proven valid, for an AP clerk to resolve |
| Transport retry | SDK-level retry of a failed HTTP call; not counted as an extraction attempt |
| Extraction attempt | One model response evaluated by the validator; maximum two per invoice |
| TOL | Allowed rounding difference when comparing totals |
| BR | Business rule from the PRD (BR-001 to BR-008) |
| Batches API | Anthropic asynchronous bulk processing at a lower price |
