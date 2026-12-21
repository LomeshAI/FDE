# PRD: Invoice Extraction Service

| Field | Value |
|---|---|
| Document status | Draft |
| Version | 0.1 |
| Date | 2026-12-18 |
| Author | Prepared by Claude for the requester |
| Sources | `FDE_Session_2_-_LLM_Fundamentals_and_Claude_API.pdf`: p. 21 (project brief, primary); pp. 2, 7, 11, 15, 17, 18, 19–20, 22 (supporting design guidance) |

> **Source shorthand used in this document:** `S2 p.21` = page 21 of the Session 2 deck; other page numbers are cited the same way. `inferred` = added from professional judgement and not stated in the source.

## 1. Overview
The Invoice Extraction Service reads supplier invoices, both native PDFs and scanned images, and turns each one into validated, structured data. It uses the Claude Messages API with a forced tool call to extract fields, checks the result against a schema and accounting business rules, retries once with the error details, and sends anything that still fails to a human-review queue. Token usage and cost are logged for every invoice so the team can measure and tune running costs from the start.

## 2. Problem Statement
Accounts-payable teams receive supplier invoices in inconsistent layouts and quality, including scans. Keying them in by hand is slow and error-prone. An LLM can read them, but its output is probabilistic and must not be trusted as-is (S2 p.7): a wrong total or a missing purchase-order (PO) number that reaches the ERP or a payment run causes financial errors. The service must therefore extract data automatically, prove every result valid before it goes downstream, and put the invoices it can't make valid in front of a person instead of passing them on silently.

## 3. Goals and Success Metrics
| Goal | Metric | Target | Source |
|---|---|---|---|
| Extract valid invoices correctly | Valid invoices in the test set whose extracted fields match the expected values | 8 of 8 | S2 p.21 |
| Catch defective invoices | Invoices with deliberate errors (bad totals, missing PO) routed to `needs_review` | 2 of 2 | S2 p.21 |
| No defective invoice passes as valid | Invalid invoices placed in the valid output | 0 | inferred from S2 p.7, p.18 |
| Cost visibility | Cost summary printed at the end of a run | 1 summary per run | S2 p.21 |
| Per-invoice cost tracking | Invoices with logged input/output tokens and cost | 100% | S2 p.21, p.14 |

### Non-Goals
- Posting invoices to an ERP, approving them or triggering payment. A human stays in the loop for payments (S2 p.7).
- Three-way matching of invoices against POs and goods receipts, or contract interpretation (S2 p.11 places these in separate workflows).
- A user interface for the human-review queue.
- Prompt optimisation for exception handling (planned for the next session, S2 p.22).

## 4. Stakeholders and Personas
| Persona / Stakeholder | Description | Key needs |
|---|---|---|
| Accounts-payable (AP) clerk | Processes supplier invoices and resolves exceptions | Trustworthy structured data; clear reasons when an invoice needs review |
| Forward Deployed Engineer (builder) | Builds and operates the service (teams of 2, S2 p.21) | Reliable JSON, simple retry and routing logic, token and cost data |
| Finance / operations owner | Owns AP process cost and accuracy | Error rate kept low, cost per invoice known and controlled |
| Downstream system (ERP / workflow) | Consumes extracted invoices (S2 p.7) | Only schema-valid, rule-checked records |

## 5. Scope
### In Scope
- Ingesting supplier invoices as PDFs and as scanned images (S2 p.21).
- Extracting structured invoice data through a forced Claude tool call (S2 p.21, p.17).
- Schema validation and business-rule validation with Pydantic (S2 p.21, p.18).
- One retry per invoice that sends the validation errors back to the model (S2 p.21, p.18).
- Routing invoices that still fail to a `needs_review` output (S2 p.21).
- Logging tokens and cost per invoice and printing a run-level cost summary (S2 p.21).

### Out of Scope (stretch goals for this release)
- An HTTP endpoint built with FastAPI (S2 p.21, stretch).
- Prompt caching of the system prompt (S2 p.21, stretch).
- Processing invoices through the Batches API (S2 p.21, stretch).

These are captured as *Could* requirements below so they can be built if time allows.

## 6. User Stories and Acceptance Criteria

**US-001: Extract data from a native PDF invoice** (Must · S2 p.21)
As an AP clerk, I want a PDF invoice turned into structured fields so that I don't have to key it in.
- *Given* a valid text-based PDF invoice, *when* it is processed, *then* the service returns a record with vendor name, invoice number, invoice date, PO number, currency, line items, subtotal, tax and total that match the document.
- *Given* a field that is not present on the invoice, *when* it is processed, *then* that field is returned as `null`, not a guessed value (S2 p.17).

**US-002: Extract data from a scanned invoice** (Must · S2 p.21, p.15)
As an AP clerk, I want scanned invoices handled the same way as PDFs so that I don't have to sort them by format first.
- *Given* a scanned invoice image (for example PNG or JPEG), *when* it is processed, *then* it is sent to Claude as an image content block and returns the same structured record as a PDF would.
- *Given* an unreadable or blank scan, *when* it is processed, *then* the invoice is routed to `needs_review` with a reason, and the run continues.

**US-003: Reject invoices whose totals don't add up** (Must · S2 p.21, p.18)
As a finance owner, I want invoices with inconsistent totals flagged so that wrong amounts never reach the ERP.
- *Given* an extracted invoice whose line-item amounts sum to the subtotal and whose subtotal plus tax equals the total (within tolerance), *when* it is validated, *then* it passes.
- *Given* an invoice whose subtotal plus tax differs from the stated total by more than the tolerance, *when* it is validated and still fails after one retry, *then* it is routed to `needs_review` with the error "subtotal + tax does not equal total".

**US-004: Flag invoices with no PO number** (Must · S2 p.21)
As an AP clerk, I want invoices with no PO number flagged so that I can chase the supplier before payment.
- *Given* an invoice that shows a PO number, *when* it is validated, *then* the PO rule passes.
- *Given* an invoice with no PO number (extracted as `null`), *when* it is validated, *then* it is routed to `needs_review` with the reason "missing PO number".

**US-005: Self-correct once using validation feedback** (Must · S2 p.21, p.18)
As an engineer, I want the model to get one chance to fix a validation failure so that transient extraction mistakes don't create unnecessary manual work.
- *Given* a first extraction that fails validation, *when* the retry runs, *then* the validation errors are sent back as a `tool_result` with `is_error` set, and the corrected output is validated again.
- *Given* a second extraction that also fails, *when* processing ends, *then* no third attempt is made and the invoice is routed to `needs_review`.
- *Given* a first extraction that passes, *when* processing ends, *then* no retry call is made.

**US-006: Review failed invoices** (Must · S2 p.21, p.18)
As an AP clerk, I want each flagged invoice to come with its reasons and the model's raw output so that I can resolve it quickly.
- *Given* an invoice routed to `needs_review`, *when* I open its entry, *then* I see the source file name, every validation error, the attempt count and the raw model response.
- *Given* a batch run, *when* it finishes, *then* valid and review outputs are kept apart, and no invoice appears in both.

**US-007: See what each invoice costs** (Must · S2 p.21, p.14)
As a finance owner, I want token usage and cost logged per invoice and summarised per run so that I can track and control spend.
- *Given* any API call, *when* it completes, *then* its input tokens, output tokens, model and computed cost are logged against the invoice, including retry calls.
- *Given* a completed run, *when* it ends, *then* a cost summary is printed showing invoice count, valid and review counts, total tokens, total cost and average cost per invoice.
- *Given* an API call that errors before returning usage, *when* it is logged, *then* the entry records the failure, and the summary still prints.

**US-008: Call extraction over HTTP** (Could · S2 p.21 stretch)
As an engineer integrating another system, I want an HTTP endpoint so that other services can submit an invoice and receive the result.
- *Given* a POST with a supported invoice file, *when* processing ends, *then* the response contains either the validated record or a `needs_review` result with reasons.
- *Given* an unsupported file type, *when* it is posted, *then* the endpoint rejects it with a 4xx error and a clear message, without calling the model.

**US-009: Reduce cost with prompt caching and batching** (Could · S2 p.21 stretch, p.20)
As a finance owner, I want the repeated system prompt cached, and bulk runs processed through the Batches API, so that the monthly cost falls at volume.
- *Given* prompt caching is enabled, *when* consecutive invoices are processed, *then* the system prompt is served from cache, and the log shows cache read tokens separately from ordinary input tokens.
- *Given* a batch run, *when* the batch completes, *then* each result goes through the same validation, retry and routing path as a synchronous call.

## 7. Functional Requirements
| ID | Requirement | Priority | Related story | Source |
|---|---|---|---|---|
| FR-001 | The system shall accept supplier invoices supplied as PDF files and as scanned image files from a configured input location. | Must | US-001, US-002 | S2 p.21 |
| FR-002 | The system shall send PDF invoices to Claude as document content blocks and scanned invoices as base64 image content blocks. | Must | US-001, US-002 | S2 p.15, p.21 |
| FR-003 | The system shall process each invoice in its own request containing only that invoice and the extraction instructions. | Must | US-001 | S2 p.5 |
| FR-004 | The system shall define a `record_invoice` tool whose input schema includes vendor_name, invoice_number, invoice_date, po_number, currency, subtotal, tax, total and line_items (description, quantity, unit_price, amount). | Must | US-001 | S2 p.17 |
| FR-005 | The system shall force the model to answer with the `record_invoice` tool through `tool_choice`. | Must | US-001 | S2 p.17, p.21 |
| FR-006 | The system shall instruct the model to return `null` for fields not present on the invoice instead of guessing. | Must | US-001 | S2 p.17 |
| FR-007 | The system shall read the extracted data from the `tool_use` content block and shall not assume the first content block is that block. | Must | US-001 | S2 p.14 |
| FR-008 | The system shall treat a response whose `stop_reason` is `max_tokens` as a failed attempt. | Must | US-005 | S2 p.14 |
| FR-009 | The system shall validate each extraction against an `Invoice` Pydantic model that mirrors the tool schema, including types (date, decimal amounts). | Must | US-003 | S2 p.18 |
| FR-010 | The system shall reject an invoice when the sum of line-item amounts differs from the subtotal by more than the configured tolerance. | Must | US-003 | S2 p.18 |
| FR-011 | The system shall reject an invoice when subtotal plus tax differs from the total by more than the configured tolerance. | Must | US-003 | S2 p.18, p.21 |
| FR-012 | The system shall reject an invoice whose PO number is missing or empty. | Must | US-004 | S2 p.21 |
| FR-013 | On a validation failure, the system shall retry exactly once, returning every validation error to the model as a `tool_result` with `is_error: true`. | Must | US-005 | S2 p.18, p.21 |
| FR-014 | The system shall route an invoice to the `needs_review` output when its second attempt fails validation or when it can't be processed at all (unreadable file, API failure after retry). | Must | US-002, US-006 | S2 p.18, p.21 |
| FR-015 | Each `needs_review` entry shall include the source file name, all validation errors, the number of attempts and the raw model response. | Must | US-006 | S2 p.18 |
| FR-016 | The system shall write invoices that pass validation to a separate valid output as structured JSON. | Must | US-006 | S2 p.21 (inferred format) |
| FR-017 | The system shall continue processing the remaining invoices when one invoice fails. | Must | US-002 | inferred |
| FR-018 | The system shall log for every API call the invoice identifier, attempt number, model, input tokens, output tokens and computed cost. | Must | US-007 | S2 p.14, p.21 |
| FR-019 | The system shall read model IDs and per-million-token prices from configuration, not from code. | Must | US-007 | S2 p.13, p.20 |
| FR-020 | At the end of a run the system shall print a cost summary with invoice count, valid count, review count, total input and output tokens, total cost and average cost per invoice. | Must | US-007 | S2 p.21 |
| FR-021 | The system shall log the raw request metadata and raw response for each call for debugging and audit. | Should | US-006 | S2 p.7 |
| FR-022 | The system shall expose an HTTP endpoint (FastAPI) that accepts one invoice file and returns the valid record or the `needs_review` result. | Could | US-008 | S2 p.21 stretch |
| FR-023 | The system shall mark the system prompt for prompt caching and log cache-write and cache-read tokens separately. | Could | US-009 | S2 p.20, p.21 stretch |
| FR-024 | The system shall offer a batch mode that submits all invoices through the Batches API and applies FR-009 to FR-016 to each result. | Could | US-009 | S2 p.20, p.21 stretch |

## 8. Non-Functional Requirements
| ID | Category | Requirement (measurable) | Priority | Source |
|---|---|---|---|---|
| NFR-001 | Accuracy | 100% of the 8 valid test invoices extracted with every required field matching expected values. | Must | S2 p.21 |
| NFR-002 | Safety | 0 invoices that break a business rule are written to the valid output. | Must | S2 p.7, p.18 |
| NFR-003 | Reliability | No more than 2 model calls per invoice in synchronous mode (1 attempt + 1 retry). | Must | S2 p.18, p.21 |
| NFR-004 | Performance | The full 10-invoice test set processes end to end in under 5 minutes in synchronous mode. | Should | inferred |
| NFR-005 | Cost | Cost per invoice is reported to at least 4 decimal places in the run's currency; summary totals equal the sum of per-call logs. | Must | S2 p.21 (precision inferred) |
| NFR-006 | Cost efficiency | Start on the balanced (Sonnet) tier, then move down to Haiku if the accuracy target still holds on the test set. | Should | S2 p.9–11 |
| NFR-007 | Security | The API key is read from the `ANTHROPIC_API_KEY` environment variable and never written to logs, outputs or source control. | Must | S2 p.13 |
| NFR-008 | Privacy | Logs and outputs are kept on local or access-controlled storage, because invoices contain supplier commercial and banking data. | Should | inferred |
| NFR-009 | Auditability | Every `needs_review` entry and every valid record can be traced back to its source file and to the API calls that produced it. | Must | S2 p.7, p.18 |
| NFR-010 | Scalability | The design supports moving to the Batches API and prompt caching for volumes of around 50,000 invoices a month without changing validation logic. | Could | S2 p.20 |

## 9. User / System Flow
```mermaid
flowchart TD
    A[Invoice file in input folder] --> B{File type}
    B -- PDF --> C[Build document block]
    B -- Scan image --> D[Build base64 image block]
    B -- Unsupported / unreadable --> R
    C --> E[Claude call with forced record_invoice tool]
    D --> E
    E --> L1[Log tokens and cost]
    L1 --> F[Validate with Pydantic: types + business rules]
    F -- Valid --> V[Write to valid output]
    F -- Invalid, attempt 1 --> G[Send errors back as tool_result is_error]
    G --> E
    F -- Invalid, attempt 2 --> R[Write to needs_review with errors + raw response]
    V --> S[Next invoice / print cost summary at end]
    R --> S
```

## 10. Data and Integrations
| Entity / System | Description | Direction / Notes |
|---|---|---|
| Supplier invoice (PDF / scan) | Source document; test set of 10, 2 with deliberate errors | Read from input location |
| Claude Messages API | Extraction model with vision and tool use | Outbound HTTPS; 1–2 calls per invoice |
| `record_invoice` tool schema | Contract for extracted fields (FR-004); vendor_name, invoice_number and total required | Sent with each request |
| `Invoice` / `LineItem` model | Pydantic validation mirroring the tool schema plus total checks | In-process |
| Valid output | Validated invoice records | Write; JSON (format inferred) |
| `needs_review` output | Failed invoices with reasons and raw response | Write; JSON (format inferred) |
| Cost log | Per-call token usage and cost | Write; printed summary per run |
| Price configuration | P_in, P_out and P_cache per million tokens, model IDs | Read at start-up |
| Batches API, FastAPI (stretch) | Async bulk processing; HTTP interface | Optional |

## 11. Business Rules
- **BR-001**: The sum of line-item amounts must equal the subtotal within the tolerance (S2 p.18).
- **BR-002**: Subtotal plus tax must equal the total within the tolerance (S2 p.18).
- **BR-003**: Every invoice must have a PO number (S2 p.21: "missing PO" is a deliberate error).
- **BR-004**: Invoice date must parse as a valid date; amounts must parse as decimals (S2 p.18).
- **BR-005**: Fields not on the invoice must be `null`, never inferred by the model (S2 p.17).
- **BR-006**: At most one retry per invoice; a second failure always goes to human review (S2 p.18).
- **BR-007**: No extracted invoice triggers payment or ERP posting without a human (S2 p.7).
- **BR-008**: Cost = input tokens × P_in + output tokens × P_out (+ cache tokens × P_cache when caching), with prices per million tokens from configuration (S2 p.20).

## 12. Assumptions
- MoSCoW priorities were inferred: the six numbered build steps and the "Done when" criteria are *Must*; the stretch goals are *Could*.
- Line-item amounts are tax-exclusive, so BR-001 compares against the subtotal (inferred from the validator on S2 p.18).
- The tolerance (`TOL`) is 0.01 in the invoice currency until set otherwise (inferred).
- Valid and `needs_review` outputs are JSON files or folders on local disk (inferred; the source says only "output").
- An invoice is one file. Multi-invoice PDFs and multi-page scans split across files are out of scope (inferred).
- The run is a command-line batch over a folder for the core release; the HTTP endpoint is a stretch goal.
- Model choice follows S2 p.11: field extraction suits the Haiku tier, but the build starts on Sonnet and moves down only after measurement.

## 13. Dependencies and Constraints
- Access to the Claude API with a valid key, and current model IDs and prices from docs.claude.com (S2 p.9, p.20).
- Python with the `anthropic` SDK and Pydantic (S2 p.13, p.18); FastAPI for the stretch goal.
- The 10-invoice test set with known expected values, including the 2 deliberately defective invoices (S2 p.21).
- Time box: built by teams of 2 in 70 minutes, with demos at the 60-minute mark (S2 p.21).
- Every request must fit the context window, with room left for output (S2 p.5); `max_tokens` around 2,048 is enough for one invoice (S2 p.17).

## 14. Risks
| Risk | Impact | Likelihood | Mitigation |
|---|---|---|---|
| Model "corrects" a bad total so it passes, hiding a genuine supplier error | High | Med | Instruct extraction of values exactly as printed; on retry, ask the model to re-read, not to reconcile; keep raw response for audit |
| Low-quality scans produce wrong digits | High | Med | Validation rules catch inconsistent totals; route unreadable scans to review |
| Retry loop increases cost | Low | Med | Hard cap of one retry (NFR-003); retry tokens logged separately |
| Stale model IDs or prices make cost figures wrong | Med | Med | Keep IDs and prices in configuration; check docs.claude.com before runs |
| Extraction truncated at `max_tokens` on long line-item lists | Med | Low | Treat `max_tokens` stop as failure (FR-008); raise the limit for long invoices |
| Sensitive supplier data leaks through logs | High | Low | Local storage, no key logging (NFR-007, NFR-008) |

## 15. Open Questions
| # | Question | Why it matters | Owner (if known) |
|---|---|---|---|
| 1 | The tool schema on S2 p.17 makes `po_number` optional, but S2 p.21 treats a missing PO as an error. Should PO be required for every supplier, or are some non-PO invoices allowed? | Decides whether BR-003 applies to all invoices | AP process owner |
| 2 | What tolerance should total checks use (0.01? a percentage?), and does it vary by currency? | Tight tolerance creates false review flags; loose tolerance lets errors through | Finance owner |
| 3 | Are line-item amounts tax-inclusive on any supplier invoices? | Changes BR-001 and would fail valid invoices | AP process owner |
| 4 | What format and location should the valid and `needs_review` outputs use (JSON files, CSV, database)? | Needed for downstream integration | Engineering |
| 5 | Should cost be reported in USD only, or converted to a local currency? | Affects the cost summary | Finance owner |
| 6 | Which model tier passes the accuracy target at lowest cost on the test set? | Sets operating cost (NFR-006) | Engineering |
| 7 | How long must logs and raw responses be kept, and who may see them? | Privacy and audit requirements | Compliance |

## 16. Traceability
| Source | Requirements derived |
|---|---|
| S2 p.21 (project brief) | US-001 to US-009; FR-001, FR-005, FR-011 to FR-016, FR-018, FR-020, FR-022 to FR-024; NFR-001, NFR-003; BR-003 |
| S2 p.5 (context window) | FR-003 |
| S2 p.7 (LLM output untrusted) | FR-021; NFR-002, NFR-009; BR-007; Non-Goals |
| S2 p.9–11 (model selection) | NFR-006; Assumptions |
| S2 p.13–14 (request / response) | FR-007, FR-008, FR-018, FR-019; NFR-007 |
| S2 p.15 (vision) | FR-002; US-002 |
| S2 p.17 (forced tool call) | FR-004 to FR-006; BR-005 |
| S2 p.18 (validation, retry, review) | FR-009 to FR-011, FR-013 to FR-015; BR-001, BR-002, BR-004, BR-006 |
| S2 p.20 (cost levers) | FR-023, FR-024; NFR-010; BR-008 |
| inferred | FR-017; NFR-004, NFR-005 (precision), NFR-008; tolerance and output format assumptions |

## Appendix: Glossary
| Term | Definition |
|---|---|
| Forced tool call | Setting `tool_choice` to a named tool so that Claude must answer with that tool's structured input |
| `needs_review` | The output where invoices that fail validation after one retry are kept for a person to resolve |
| PO | Purchase order; its number links an invoice to an approved purchase |
| Pydantic | Python data-validation library used to check types and business rules |
| Prompt caching | Reusing a repeated prompt prefix at a lower per-token price |
| Batches API | Asynchronous bulk processing of requests at a lower price |
| P_in / P_out / P_cache | Price per million input, output and cache-read tokens |
| TOL | Allowed rounding difference when comparing totals |
| MoSCoW | Must / Should / Could / Won't priority scheme |
