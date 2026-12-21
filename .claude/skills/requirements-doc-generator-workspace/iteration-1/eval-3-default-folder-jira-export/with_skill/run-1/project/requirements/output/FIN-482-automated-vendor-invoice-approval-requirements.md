# Automated Vendor Invoice Approval (FIN-482) – Requirements Specification

| Field | Value |
|---|---|
| Document version | 0.1 (Draft) |
| Date | 2026-12-21 |
| Status | Draft – pending review |
| Source(s) | FIN-482 (Epic, manual JIRA export: `requirements/input/FIN-482_export.txt`) |
| Prepared by | Generated draft |

## 1. Introduction

### 1.1 Purpose
This document specifies the functional and non-functional requirements for automating the capture, extraction, matching, approval routing and ERP export of vendor invoices handled by the Accounts Payable (AP) team. It is meant for engineering, QA, product owners and Finance stakeholders, so they can estimate and start design without reading the original epic.

### 1.2 Background & Problem Statement
The AP team handles about 4,000 vendor invoices a month, and they arrive by email. The work is largely manual today. The AP lead reports that the current OCR vendor's extraction quality is poor ("terrible"). The epic asks for invoices to be captured automatically, either uploaded as PDFs or emailed to the AP inbox. Key fields are then extracted, matched against the purchase order (PO) and goods receipt (a 3-way match), routed for approval by amount threshold, and approved invoices are exported to NetSuite for payment. Duplicate invoices must be flagged.

### 1.3 Goals & Success Metrics
| ID | Goal | Metric / Target |
|---|---|---|
| G-001 | Remove manual invoice data entry | ≥ 95% of invoices captured and extracted without manual re-keying (proposed — confirm) |
| G-002 | Improve extraction quality over the current OCR vendor | Field-level extraction accuracy ≥ 95% on the 5 key fields (proposed — confirm, see Q-003) |
| G-003 | Enforce the approval authority matrix | 100% of exported invoices carry an approval that matches their amount band |
| G-004 | Prevent duplicate payments | 100% of exact-duplicate invoices flagged before approval |
| G-005 | Handle current volume | Process ≥ 4,000 invoices/month without backlog |

### 1.4 Definitions & Glossary
| Term | Definition |
|---|---|
| AP | Accounts Payable team |
| PO | Purchase Order |
| GR / Goods receipt | Record confirming that goods or services on a PO were received |
| 3-way match | Checking that the invoice, its PO and its goods receipt agree (vendor, quantities/amounts) |
| Auto-approve | Approval granted by the system without a human approver |
| NetSuite | The ERP system that payments are made from |
| AP inbox | The AP team's shared email inbox (referred to as `ap@` in the source) |
| MVP | Minimum viable product, the first release covered by this document |

## 2. Scope

### 2.1 In Scope
- Invoice intake by manual PDF upload and by email to the AP inbox
- Automated extraction of vendor, invoice number, invoice date, amount and PO number
- 3-way matching of invoice, PO and goods receipt
- Duplicate invoice detection and flagging
- Approval routing by amount threshold (auto-approve, department manager, CFO)
- Export of approved invoices to NetSuite for payment
- Manual review and correction of extraction results and match exceptions by AP staff (inferred, see A-003)

### 2.2 Out of Scope
- Vendor self-service portal showing invoice status (deferred past MVP per AP lead, 2026-10-10)
- Payment execution itself (handled in NetSuite)
- Non-PDF invoice formats (paper, EDI, image files), unless confirmed otherwise (see Q-007)
- Choosing a specific OCR/extraction technology (a design decision)

## 3. Stakeholders & User Personas
| Persona / Stakeholder | Description | Key Needs |
|---|---|---|
| AP Clerk / AP team | Processes incoming vendor invoices | Automatic capture, accurate extraction, clear exception queue |
| AP Lead | Owns the AP process | Extraction accuracy better than the current OCR vendor; throughput |
| Department Manager | Approves invoices from $2,500 (see Q-001) to $50,000 for their department | Clear approval requests with supporting PO/GR detail |
| CFO | Approves invoices over $50,000 | Concise view of high-value invoices and match status |
| Finance Controller | Owns financial controls and audit compliance | Thresholds that match the audit committee's decision; audit trail |
| Audit Committee | Sets approval limits | Evidence that controls are enforced |
| Vendor | Submits invoices | (Post-MVP) visibility of invoice status |

## 4. Functional Requirements

### 4.1 Invoice Capture
| ID | Requirement | Priority | Source |
|---|---|---|---|
| FR-001 | The system shall allow AP users to upload one or more vendor invoices in PDF format. | Must | FIN-482 description |
| FR-002 | When an email with a PDF attachment arrives in the AP inbox, the system shall automatically capture each PDF attachment as a separate invoice record. | Must | FIN-482 description |
| FR-003 | If an email to the AP inbox contains no PDF attachment, then the system shall place the email in an exception queue for AP review. | Should | Inferred (A-004) |
| FR-004 | The system shall keep the original PDF and, for emailed invoices, the sender address and received timestamp with each invoice record. | Must | Inferred (A-005) |

### 4.2 Data Extraction
| ID | Requirement | Priority | Source |
|---|---|---|---|
| FR-005 | The system shall extract the vendor name from each captured invoice. | Must | FIN-482 description |
| FR-006 | The system shall extract the invoice number from each captured invoice. | Must | FIN-482 description |
| FR-007 | The system shall extract the invoice date from each captured invoice. | Must | FIN-482 description |
| FR-008 | The system shall extract the invoice total amount from each captured invoice. | Must | FIN-482 description |
| FR-009 | The system shall extract the PO number from each captured invoice. | Must | FIN-482 description |
| FR-010 | The system shall assign a confidence score to each extracted field and send invoices with any key field below the confidence threshold (90%, proposed — confirm) to manual review. | Must | FIN-482 comment (AP lead, 2026-10-02); A-006 |
| FR-011 | The system shall allow AP users to view the source PDF next to the extracted fields and correct any field before matching. | Must | Inferred (A-003) |

### 4.3 Duplicate Detection
| ID | Requirement | Priority | Source |
|---|---|---|---|
| FR-012 | The system shall flag an invoice as a potential duplicate when another invoice with the same vendor and invoice number already exists. | Must | FIN-482 description |
| FR-013 | The system shall flag an invoice as a potential duplicate when another invoice from the same vendor has the same amount and invoice date (proposed — confirm). | Should | FIN-482 description; Q-005 |
| FR-014 | While an invoice is flagged as a potential duplicate, the system shall block it from approval and export until an AP user confirms or dismisses the flag. | Must | Inferred (A-007) |

### 4.4 3-Way Matching
| ID | Requirement | Priority | Source |
|---|---|---|---|
| FR-015 | The system shall look up the PO referenced by the extracted PO number and the goods receipt(s) recorded against that PO. | Must | FIN-482 description |
| FR-016 | The system shall mark the 3-way match as passed when the invoice vendor matches the PO vendor and the invoice amount matches the received value within the configured tolerance (0%, proposed — confirm). | Must | FIN-482 description; Q-004 |
| FR-017 | If the PO number is missing or not found, or no goods receipt exists, or amounts are outside tolerance, then the system shall mark the 3-way match as failed, record the reason, and send the invoice to the AP exception queue. | Must | FIN-482 description; Q-002 |

### 4.5 Approval Routing
| ID | Requirement | Priority | Source |
|---|---|---|---|
| FR-018 | When an invoice amount is below $2,500 and the 3-way match has passed, the system shall auto-approve the invoice. | Must | FIN-482 comment (Finance Controller, 2026-10-09) |
| FR-019 | When an invoice amount is from $2,500 up to and including $50,000, the system shall route the invoice to the responsible department manager for approval. | Must | FIN-482 description + comment 2026-10-09; Q-001 |
| FR-020 | When an invoice amount is over $50,000, the system shall route the invoice to the CFO for approval. | Must | FIN-482 description |
| FR-021 | The system shall allow an approver to approve or reject an invoice, and shall require a reason on rejection. | Must | Inferred (A-008) |
| FR-022 | The system shall keep the approval thresholds as configuration that an authorised Finance administrator can change without a code release. | Should | Inferred from threshold change in FIN-482 comments (A-009) |

### 4.6 ERP Export
| ID | Requirement | Priority | Source |
|---|---|---|---|
| FR-023 | When an invoice is approved (automatically or manually), the system shall export it to NetSuite for payment. | Must | FIN-482 description |
| FR-024 | If an export to NetSuite fails, then the system shall retry it (3 attempts, proposed — confirm), and after the final failed attempt shall alert the AP team and show the invoice as "Export failed". | Must | Inferred (A-010) |
| FR-025 | The system shall show each invoice's processing status (Captured, Extracted, Needs review, Matched, Pending approval, Approved, Rejected, Exported, Export failed) to AP users. | Should | Inferred (A-003) |

### 4.7 Deferred
| ID | Requirement | Priority | Source |
|---|---|---|---|
| FR-026 | The system shall provide a vendor portal where vendors can view the status of their submitted invoices. | Won't | FIN-482 comment (AP lead, 2026-10-10): "not for MVP" |

## 5. User Stories & Acceptance Criteria

### US-001: Capture emailed invoices automatically
**As an** AP clerk, **I want** invoices emailed to the AP inbox to be captured automatically, **so that** I no longer have to download and key them in by hand.
Related: FR-002, FR-003, FR-004

**Acceptance Criteria**
- **AC-001.1** Given an email with two PDF invoice attachments arrives in the AP inbox, When the system processes the inbox, Then two invoice records are created, each linked to its PDF, sender address and received timestamp.
- **AC-001.2** (negative) Given an email with no PDF attachment arrives in the AP inbox, When the system processes it, Then no invoice record is created and the email appears in the AP exception queue.

### US-002: Upload invoice PDFs
**As an** AP clerk, **I want** to upload invoice PDFs directly, **so that** invoices received outside email enter the same workflow.
Related: FR-001, FR-004

**Acceptance Criteria**
- **AC-002.1** Given I am an authenticated AP user, When I upload a valid PDF invoice, Then an invoice record is created with status "Captured".
- **AC-002.2** (negative) Given I am an authenticated AP user, When I upload a non-PDF file, Then the upload is rejected with a message stating that only PDF is accepted.

### US-003: Extract key invoice fields
**As an** AP clerk, **I want** vendor, invoice number, date, amount and PO number extracted automatically, **so that** I only review invoices the system is unsure about.
Related: FR-005, FR-006, FR-007, FR-008, FR-009, FR-010

**Acceptance Criteria**
- **AC-003.1** Given a captured PDF invoice, When extraction completes, Then vendor, invoice number, invoice date, amount and PO number are populated, each with a confidence score.
- **AC-003.2** (negative) Given an extracted field has confidence below the configured threshold, When extraction completes, Then the invoice status is "Needs review" and it does not proceed to matching.

### US-004: Review and correct extracted data
**As an** AP clerk, **I want** to see the PDF next to the extracted fields and fix mistakes, **so that** wrong data never reaches matching or payment.
Related: FR-011, FR-025

**Acceptance Criteria**
- **AC-004.1** Given an invoice in "Needs review", When I correct the amount and save, Then the corrected value is stored, the change is logged with my user ID, and the invoice proceeds to duplicate check and matching.
- **AC-004.2** (negative) Given a required field is empty, When I try to submit the invoice for matching, Then the submission is blocked and the empty field is highlighted.

### US-005: Flag duplicate invoices
**As an** AP lead, **I want** duplicate invoices flagged before approval, **so that** we never pay the same invoice twice.
Related: FR-012, FR-013, FR-014

**Acceptance Criteria**
- **AC-005.1** Given invoice INV-100 from Vendor A already exists, When another invoice INV-100 from Vendor A is captured, Then it is flagged "Potential duplicate" and blocked from approval and export.
- **AC-005.2** Given a flagged invoice, When an AP user dismisses the flag with a reason, Then the invoice continues to matching and the decision is recorded in the audit log.
- **AC-005.3** (negative) Given invoice INV-100 exists for Vendor A, When invoice INV-100 is captured for Vendor B, Then it is not flagged on the invoice-number rule.

### US-006: Perform 3-way match
**As an** AP clerk, **I want** each invoice matched against its PO and goods receipt automatically, **so that** we only pay for what was ordered and received.
Related: FR-015, FR-016, FR-017

**Acceptance Criteria**
- **AC-006.1** Given an invoice whose vendor and amount agree with its PO and goods receipt, When matching runs, Then the match status is "Passed".
- **AC-006.2** (negative) Given an invoice whose PO number does not exist, When matching runs, Then the match status is "Failed – PO not found" and the invoice is in the exception queue.
- **AC-006.3** (negative) Given an invoice whose PO has no goods receipt, When matching runs, Then the match status is "Failed – no goods receipt".

### US-007: Route invoices for approval by amount
**As a** Finance Controller, **I want** invoices routed according to the approved authority limits, **so that** our controls match the audit committee's decision.
Related: FR-018, FR-019, FR-020, FR-022

**Acceptance Criteria**
- **AC-007.1** Given a matched invoice of $2,499.99, When routing runs, Then it is auto-approved.
- **AC-007.2** (boundary) Given a matched invoice of exactly $2,500.00, When routing runs, Then it is routed to the department manager.
- **AC-007.3** (boundary) Given an invoice of exactly $50,000.00, When routing runs, Then it is routed to the department manager.
- **AC-007.4** Given an invoice of $50,000.01, When routing runs, Then it is routed to the CFO.
- **AC-007.5** (negative) Given an invoice of $1,000 whose 3-way match failed, When routing runs, Then it is not auto-approved and stays in the exception queue.

### US-008: Approve or reject invoices
**As a** department manager or CFO, **I want** to approve or reject invoices assigned to me with the PO and receipt details visible, **so that** I can decide without asking AP for documents.
Related: FR-021

**Acceptance Criteria**
- **AC-008.1** Given an invoice assigned to me, When I approve it, Then its status becomes "Approved" and my user ID and timestamp are recorded.
- **AC-008.2** (negative) Given an invoice assigned to me, When I reject it without a reason, Then the rejection is blocked until a reason is entered.
- **AC-008.3** (negative) Given an invoice of $60,000, When a department manager attempts to approve it, Then the action is denied.

### US-009: Export approved invoices to NetSuite
**As an** AP clerk, **I want** approved invoices exported to NetSuite automatically, **so that** they are paid without re-entry.
Related: FR-023, FR-024, FR-025

**Acceptance Criteria**
- **AC-009.1** Given an invoice is approved, When the export runs, Then a matching vendor bill exists in NetSuite and the invoice status is "Exported".
- **AC-009.2** (negative) Given NetSuite is unavailable, When the export has failed after the final retry, Then the invoice status is "Export failed" and the AP team receives an alert.

## 6. Non-Functional Requirements
| ID | Category | Requirement | Priority |
|---|---|---|---|
| NFR-001 | Scalability | The system shall process at least 4,000 invoices per month, with headroom for 8,000 per month (proposed — confirm) and peaks of 500 invoices per day (proposed — confirm). | Must |
| NFR-002 | Performance | The system shall complete capture, extraction, duplicate check and matching for a single invoice within 5 minutes of receipt at the 95th percentile (proposed — confirm). | Should |
| NFR-003 | Accuracy | Field-level extraction accuracy for the 5 key fields shall be ≥ 95% on a representative sample of 500 historical invoices (proposed — confirm). | Must |
| NFR-004 | Security | The system shall require authenticated access through the organisation's SSO and enforce role-based permissions (AP clerk, AP lead, department manager, CFO, Finance admin). | Must |
| NFR-005 | Security | Invoice documents and data shall be encrypted in transit (TLS 1.2+) and at rest (AES-256). | Must |
| NFR-006 | Compliance / Audit | The system shall keep an immutable audit trail of every field correction, duplicate decision, approval, rejection, threshold change and export, with user ID and timestamp. | Must |
| NFR-007 | Compliance / Retention | Invoice records and PDFs shall be retained for 7 years (proposed — confirm with Finance/legal). | Should |
| NFR-008 | Availability | The system shall be available 99.5% monthly during business hours (proposed — confirm); emails received during downtime shall be processed once service resumes, with none lost. | Should |
| NFR-009 | Observability | The system shall provide metrics and alerts for intake volume, extraction confidence, exception queue size, approval ageing and export failures. | Should |
| NFR-010 | Usability / Accessibility | Approval and review screens shall meet WCAG 2.1 AA and support current versions of Chrome and Edge (proposed — confirm). | Should |
| NFR-011 | Maintainability | Approval thresholds, confidence threshold and match tolerance shall be configurable by an authorised administrator without redeployment. | Should |
| NFR-012 | Interoperability | The NetSuite export shall be idempotent, so that retries never create duplicate vendor bills. | Must |

## 7. Business Rules
| ID | Rule |
|---|---|
| BR-001 | Invoices below $2,500 are auto-approved only if the 3-way match passes (Finance Controller correction of 2026-10-09 replaces the original $5,000 limit, per the audit committee). |
| BR-002 | Invoices from $2,500 to $50,000 require department manager approval (lower bound inferred from BR-001, see Q-001). |
| BR-003 | Invoices over $50,000 require CFO approval. |
| BR-004 | Only approved invoices may be exported to NetSuite. |
| BR-005 | An invoice flagged as a potential duplicate cannot be approved or exported until the flag is resolved. |
| BR-006 | An invoice whose 3-way match failed cannot be auto-approved. |

## 8. Data Requirements

**Invoice**
| Field | Type | Required | Notes |
|---|---|---|---|
| Invoice ID | System ID | Yes | Internal unique ID |
| Vendor | Text / vendor reference | Yes | Extracted; matched to the vendor master |
| Invoice number | Text | Yes | Extracted; used for duplicate detection |
| Invoice date | Date | Yes | Extracted |
| Amount | Currency (2 dp) | Yes | Extracted invoice total; currency handling, see Q-006 |
| PO number | Text | Yes (for 3-way match) | Extracted; see Q-002 for non-PO invoices |
| Source channel | Enum (Upload, Email) | Yes | |
| Source PDF | File | Yes | Original document kept |
| Field confidence scores | Number per field | Yes | |
| Duplicate flag / resolution | Enum + reason | No | |
| Match status / reason | Enum + text | Yes | |
| Status | Enum | Yes | See FR-025 |
| Approver, decision, timestamp, reason | Reference / text | Conditional | |
| NetSuite reference | Text | After export | |

Reference data read from source systems: purchase orders and goods receipts (see Section 9).

## 9. Integrations & Interfaces
| System | Direction | Purpose | Notes |
|---|---|---|---|
| AP email inbox (`ap@`) | Inbound | Receive emailed invoices | Mail platform and access method to be confirmed (Q-008) |
| PO / goods receipt system of record | Inbound | Retrieve PO and goods receipt data for the 3-way match | Assumed to be NetSuite (A-002, Q-008) |
| NetSuite | Outbound | Export approved invoices for payment | |
| Identity provider (SSO) | Inbound | Authenticate users and resolve roles / department managers | Assumed (A-011) |
| Notification channel (email) | Outbound | Notify approvers and alert AP of failures | Assumed |

## 10. Constraints
- Approved invoices must be exported to NetSuite (mandated by the source).
- Invoice intake format for MVP is PDF.
- Approval limits are set by the audit committee and must not be changed without Finance Controller authorisation.

## 11. Assumptions
| ID | Assumption |
|---|---|
| A-001 | The Finance Controller's 2026-10-09 comment ($2,500 auto-approve limit) is the latest authoritative decision and supersedes the description's $5,000. |
| A-002 | POs and goods receipts are held in NetSuite and can be read through its API. |
| A-003 | AP users need a review and correction interface and a status view; the source implies these but does not state them. |
| A-004 | Emails without PDF attachments should be routed to an exception queue rather than discarded. |
| A-005 | Keeping the original PDF and email metadata is needed for audit and duplicate investigation. |
| A-006 | The AP lead's "accuracy needs to be good" means a measurable accuracy target and confidence-based manual review. |
| A-007 | Flagged duplicates must be blocked from payment (not just labelled) to prevent double payment. |
| A-008 | Approvers can reject invoices, and a rejection needs a reason for audit. |
| A-009 | Thresholds may change again (they already changed once), so they should be configurable. |
| A-010 | NetSuite export failures need retry and alerting. |
| A-011 | Users authenticate through corporate SSO and each invoice can be mapped to a department and its manager. |
| A-012 | All invoices are in a single currency (USD). |
| A-013 | Priority "High" on the epic means the core flow (capture → extract → match → approve → export) is Must for MVP. |

## 12. Dependencies
- NetSuite API access and credentials for PO/GR reads and invoice export
- Access to the AP mailbox
- A mapping of departments to department managers, and the CFO identity, for approval routing
- A representative sample of historical invoices to benchmark extraction accuracy
- An extraction/OCR capability that meets NFR-003 (replacing or supplementing the current OCR vendor)

## 13. Risks
| ID | Risk | Impact | Mitigation |
|---|---|---|---|
| R-001 | Extraction accuracy does not exceed the current OCR vendor | High: manual effort remains and wrong amounts may be approved | Benchmark candidate tools on historical invoices before committing; confidence-based review (FR-010) |
| R-002 | Approval thresholds implemented incorrectly ($5,000 vs $2,500) | High: audit finding, control failure | Confirm Q-001 with the Finance Controller; boundary tests AC-007.1 to AC-007.4 |
| R-003 | Duplicate detection misses near-duplicates (e.g. "INV-100" vs "INV100") | High: double payment | Normalise invoice numbers; secondary rule FR-013 |
| R-004 | PO/goods receipt data is incomplete or late in NetSuite | Medium: high exception volume | Measure the match failure rate in a pilot; define a tolerance (Q-004) |
| R-005 | Invoices without POs cannot complete a 3-way match | Medium: process gap | Resolve Q-002 |
| R-006 | Export retries create duplicate vendor bills in NetSuite | High: double payment | Idempotent export (NFR-012) |

## 14. Open Questions
| ID | Question | Related | Owner |
|---|---|---|---|
| Q-001 | The description says the manager band is "$5,000–$50,000"; the 2026-10-09 comment lowers auto-approve to $2,500. Do invoices from $2,500 to $4,999.99 now go to the department manager? Provisionally yes (FR-019). Also, are the boundaries exactly $2,500 and $50,000 inclusive as assumed? | FR-018, FR-019, BR-001, BR-002 | Finance Controller |
| Q-002 | How should invoices without a PO (services, utilities) be handled: a 2-way match, manual approval, or rejection? | FR-017 | AP Lead |
| Q-003 | What extraction accuracy target is acceptable? 95% field-level is proposed. How does the current OCR vendor perform today, as a baseline? | NFR-003, G-002 | AP Lead |
| Q-004 | What price/quantity tolerance is allowed in the 3-way match (0% proposed)? Is matching at header or line level? | FR-016 | Finance Controller |
| Q-005 | Which fields define a duplicate beyond vendor + invoice number? Is the amount + date rule wanted? | FR-012, FR-013 | AP Lead |
| Q-006 | Are any invoices in currencies other than USD? If so, are thresholds applied after conversion, and at what rate? | BR-001–BR-003, A-012 | Finance Controller |
| Q-007 | Are non-PDF invoices (scanned images, EDI, paper) received, and are they in scope? | FR-001, FR-002 | AP Lead |
| Q-008 | Which mail platform hosts the `ap@` inbox, and is NetSuite the system of record for POs and goods receipts? | Section 9, A-002 | IT / Finance Systems |
| Q-009 | Who approves when the department manager or CFO is absent (delegation)? Is there an escalation time limit? | FR-019, FR-020 | Finance Controller |
| Q-010 | Does the approval threshold use the invoice total including tax, or the net amount? | FR-018–FR-020 | Finance Controller |
| Q-011 | What retention period applies to invoice records (7 years proposed)? | NFR-007 | Finance / Legal |
| Q-012 | Confirm the proposed availability, performance and browser-support targets. | NFR-002, NFR-008, NFR-010 | Product Owner |

## 15. Traceability Matrix
| Requirement | Source | User Story | Acceptance Criteria |
|---|---|---|---|
| FR-001 | FIN-482 description | US-002 | AC-002.1, AC-002.2 |
| FR-002 | FIN-482 description | US-001 | AC-001.1 |
| FR-003 | Inferred (A-004) | US-001 | AC-001.2 |
| FR-004 | Inferred (A-005) | US-001, US-002 | AC-001.1 |
| FR-005 | FIN-482 description | US-003 | AC-003.1 |
| FR-006 | FIN-482 description | US-003 | AC-003.1 |
| FR-007 | FIN-482 description | US-003 | AC-003.1 |
| FR-008 | FIN-482 description | US-003 | AC-003.1 |
| FR-009 | FIN-482 description | US-003 | AC-003.1 |
| FR-010 | FIN-482 comment (AP lead, 2026-10-02) | US-003 | AC-003.2 |
| FR-011 | Inferred (A-003) | US-004 | AC-004.1, AC-004.2 |
| FR-012 | FIN-482 description | US-005 | AC-005.1, AC-005.3 |
| FR-013 | FIN-482 description | US-005 | (pending Q-005) |
| FR-014 | Inferred (A-007) | US-005 | AC-005.1, AC-005.2 |
| FR-015 | FIN-482 description | US-006 | AC-006.1 |
| FR-016 | FIN-482 description | US-006 | AC-006.1 |
| FR-017 | FIN-482 description | US-006 | AC-006.2, AC-006.3 |
| FR-018 | FIN-482 comment (Finance Controller, 2026-10-09) | US-007 | AC-007.1, AC-007.5 |
| FR-019 | FIN-482 description + comment 2026-10-09 | US-007 | AC-007.2, AC-007.3 |
| FR-020 | FIN-482 description | US-007 | AC-007.4 |
| FR-021 | Inferred (A-008) | US-008 | AC-008.1, AC-008.2, AC-008.3 |
| FR-022 | Inferred (A-009) | US-007 | (admin configuration test) |
| FR-023 | FIN-482 description | US-009 | AC-009.1 |
| FR-024 | Inferred (A-010) | US-009 | AC-009.2 |
| FR-025 | Inferred (A-003) | US-004, US-009 | AC-009.1, AC-009.2 |
| FR-026 | FIN-482 comment (AP lead, 2026-10-10) | — (Won't, post-MVP) | — |

## 16. Source References
- `requirements/input/FIN-482_export.txt`: a manual paste of JIRA Epic **FIN-482** "Automated vendor invoice approval" (Priority: High). Read from the default input folder; the JIRA instance was not queried.
  - Description: intake channels, 5 extraction fields, 3-way match, approval thresholds, NetSuite export, duplicate flagging, volume of ~4,000/month.
  - Comment 2026-10-02 (AP lead): extraction accuracy concern → FR-010, NFR-003, R-001.
  - Comment 2026-10-09 (Finance Controller): **overrides** the auto-approve limit from $5,000 to $2,500 per the audit committee → FR-018, BR-001. This latest explicit decision was applied; the knock-on effect on the manager band is raised as Q-001.
  - Comment 2026-10-10 (AP lead): vendor status portal deferred past MVP → FR-026 (Won't), Out of Scope.
- Commenters are referred to by role only.
