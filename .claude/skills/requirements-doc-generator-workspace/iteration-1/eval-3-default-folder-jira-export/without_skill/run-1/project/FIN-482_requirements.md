# Requirements Document: Automated Vendor Invoice Approval

| Field | Value |
|---|---|
| Source | JIRA Epic FIN-482 (manual export: `requirements/input/FIN-482_export.txt`) |
| Priority | High |
| Document status | Draft v0.1 |
| Date | 2026-12-21 |
| Stakeholders | Priya (AP Lead), Mark (Finance Controller), CFO, Department Managers, AP team |

---

## 1. Purpose and Background

The Accounts Payable (AP) team processes roughly **4,000 vendor invoices per month**, mostly received by email. Processing is manual, and the current OCR vendor gives poor extraction accuracy. This project automates invoice capture, data extraction, 3-way matching, threshold-based approval routing, duplicate detection, and export of approved invoices to NetSuite for payment.

## 2. Goals and Success Measures

| ID | Goal | Proposed measure (to confirm) |
|---|---|---|
| G-1 | Cut manual effort in invoice entry | Most invoices captured with no manual keying |
| G-2 | Extract data accurately | Field-level accuracy target to be agreed (see OQ-1) |
| G-3 | Enforce approval policy | 100% of invoices routed per the threshold policy; full audit trail |
| G-4 | Prevent duplicate payments | 100% of exact duplicates flagged before approval |
| G-5 | Pay approved invoices smoothly | Approved invoices exported to NetSuite with no re-keying |

## 3. Scope

### 3.1 In Scope (MVP)
- Invoice intake by PDF upload and by email to the AP inbox (`ap@`).
- Automated extraction of key fields: vendor, invoice number, invoice date, amount, PO number.
- 3-way match: invoice vs. Purchase Order (PO) vs. Goods Receipt (GR).
- Approval routing based on amount thresholds.
- Duplicate invoice detection and flagging.
- Export of approved invoices to NetSuite for payment.

### 3.2 Out of Scope (MVP)
- Vendor self-service portal for invoice status (planned for a later phase, per Priya, 2026-10-10).
- Payment execution itself (handled in NetSuite).

## 4. Users and Roles

| Role | Description |
|---|---|
| AP Clerk / AP Team | Uploads invoices, reviews extraction results, resolves exceptions and duplicates |
| AP Lead | Oversees the AP queue and exception handling |
| Department Manager | Approves invoices from $2,500 to $50,000 (see FR-14) |
| CFO | Approves invoices over $50,000 |
| Finance Controller / Audit | Owns approval policy, reviews audit trail |
| System (Integration) | Exports approved invoices to NetSuite |

## 5. Functional Requirements

### 5.1 Invoice Capture
- **FR-1:** The system shall let users upload one or more invoice PDFs through a web interface.
- **FR-2:** The system shall monitor the `ap@` mailbox and automatically capture PDF invoice attachments from incoming emails.
- **FR-3:** The system shall keep the original invoice file and the source metadata (sender, received time, email subject) with each captured invoice.
- **FR-4:** The system shall flag emails that contain no attachment, or no PDF attachment, for manual review.

### 5.2 Data Extraction
- **FR-5:** The system shall extract these fields from each invoice: vendor name, invoice number, invoice date, invoice total amount, and PO number.
- **FR-6:** The system shall give each extracted field a confidence score.
- **FR-7:** Invoices with any required field missing, or below the confidence threshold, shall go to a manual review queue where AP users can correct the values.
- **FR-8:** The system shall record manual corrections, so they can be audited and used to improve accuracy.

### 5.3 3-Way Matching
- **FR-9:** The system shall retrieve the PO referenced on the invoice, along with the related Goods Receipt(s).
- **FR-10:** The system shall compare the invoice against the PO and GR (vendor, amount, and where available quantities and unit prices) and record a match result of Pass or Fail, with the reasons.
- **FR-11:** Invoices that fail the 3-way match, or have no valid PO, shall go to an exception queue for AP review.

### 5.4 Approval Routing
Approval thresholds (based on the audit committee correction from Mark, Finance Controller, 2026-10-09):

| Invoice amount | Approval path |
|---|---|
| Under $2,500 | Auto-approve, **only if the 3-way match passes** |
| $2,500 to $50,000 | Department Manager approval |
| Over $50,000 | CFO approval |

- **FR-12:** Invoices under $2,500 that pass the 3-way match and are not flagged as duplicates shall be auto-approved.
- **FR-13:** Invoices under $2,500 that fail the 3-way match shall not be auto-approved. They go to the exception queue (FR-11).
- **FR-14:** Invoices from $2,500 to $50,000 shall be routed to the responsible Department Manager for approval.
- **FR-15:** Invoices over $50,000 shall be routed to the CFO for approval.
- **FR-16:** Approvers shall be able to approve or reject an invoice, and give a reason when they reject.
- **FR-17:** The system shall notify approvers of pending approvals and send reminders for overdue items.
- **FR-18:** The system shall keep a complete audit trail of every invoice: capture, extraction, edits, match result, routing, approval or rejection (who, when, and the action taken).

### 5.5 Duplicate Detection
- **FR-19:** The system shall flag a likely duplicate when an incoming invoice has the same vendor and invoice number as an existing invoice. It should also catch near-duplicates (for example, same vendor, amount and date).
- **FR-20:** Flagged duplicates shall not be auto-approved or exported until an AP user resolves them (confirms as duplicate and rejects it, or overrides with a reason).

### 5.6 NetSuite Export
- **FR-21:** Approved invoices shall be exported to NetSuite as vendor bills, with the extracted fields, a PO reference and the original PDF attachment.
- **FR-22:** The system shall record the export status (success or failure) and the NetSuite record ID, and shall retry failed exports and alert AP about them.
- **FR-23:** An invoice shall be exported only once (idempotent export).

### 5.7 Tracking and Reporting
- **FR-24:** AP users shall be able to search and filter invoices by status (Captured, In Review, Exception, Pending Approval, Approved, Rejected, Exported, Duplicate).
- **FR-25:** The system shall provide basic reporting on volumes, auto-approval rate, exception rate, and approval cycle time.

## 6. Non-Functional Requirements

| ID | Category | Requirement |
|---|---|---|
| NFR-1 | Capacity | Handle at least 4,000 invoices per month, with headroom for peaks (for example, month-end spikes) |
| NFR-2 | Accuracy | Field-level extraction accuracy must be clearly better than the current OCR vendor. Target to be agreed (OQ-1) |
| NFR-3 | Performance | Capture and extraction finished within a few minutes of receipt (target to be confirmed) |
| NFR-4 | Security | Role-based access control. Encryption in transit and at rest for invoice documents and financial data |
| NFR-5 | Auditability | Audit logs cannot be changed, and are kept for the period required by finance and audit policy |
| NFR-6 | Availability | Available during business hours at a minimum. Email capture must not lose messages during outages |
| NFR-7 | Integration | Integration with NetSuite must be reliable, with retry and alerts |
| NFR-8 | Configurability | Approval thresholds must be configurable by authorized finance admins, without code changes |

## 7. User Stories and Acceptance Criteria

**US-1 – Email capture**
As an AP clerk, I want invoices emailed to `ap@` to be captured automatically, so that I don't need to download and enter them by hand.
- Given an email with a PDF invoice attached arrives at `ap@`, when the system processes the mailbox, then a new invoice record is created with the PDF and the email metadata.

**US-2 – Low-value auto-approval**
As the AP Lead, I want low-value invoices that match cleanly to be approved automatically.
- Given an invoice for $1,800 that passes the 3-way match and is not a duplicate, when it is processed, then it is auto-approved and queued for NetSuite export.
- Given an invoice for $2,400 that fails the 3-way match, when it is processed, then it is NOT auto-approved and goes to the exception queue.

**US-3 – Manager approval**
As a Department Manager, I want to review invoices between $2,500 and $50,000 for my department.
- Given an invoice for $12,000, when it is ready for approval, then it is routed to the responsible Department Manager, who is notified.

**US-4 – CFO approval**
- Given an invoice for $75,000, when it is ready for approval, then it is routed to the CFO.

**US-5 – Duplicate flagging**
As an AP clerk, I want duplicate invoices flagged, so that we never pay twice.
- Given an invoice with the same vendor and invoice number as an existing invoice, when it is captured, then it is flagged as a duplicate and blocked from approval and export.

**US-6 – NetSuite export**
- Given an invoice is approved, when the export runs, then a vendor bill is created in NetSuite and its record ID is stored on the invoice.

## 8. Assumptions
- A-1: The PO and Goods Receipt data is available in NetSuite, or another system the solution can query.
- A-2: Invoices come in as PDFs (digital or scanned). Other formats (for example XML/EDI or images) are not required for MVP.
- A-3: The department responsible for an invoice can be worked out from the PO, which tells the system which manager should approve it.
- A-4: Amounts are in USD. Multi-currency handling is not specified.
- A-5: The latest stakeholder comment (2026-10-09) replaces the threshold in the epic description.

## 9. Risks
| ID | Risk | Mitigation |
|---|---|---|
| R-1 | Poor extraction accuracy (a known problem with the current OCR vendor) | Evaluate vendors on a sample of real invoices. Use confidence scores and human review |
| R-2 | The epic description and comments disagree on the auto-approve threshold | Use $2,500 per audit committee. Get Finance sign-off, and update the epic description |
| R-3 | Invoices that don't match a PO (non-PO spend) | Define the non-PO workflow (OQ-3) |
| R-4 | NetSuite integration limits or failures | Retry and queue design. Monitoring and alerts |

## 10. Open Questions
- **OQ-1:** What is the target field-level extraction accuracy, and how will it be measured?
- **OQ-2:** What tolerances apply to the 3-way match (amount and quantity variance, tax and freight)?
- **OQ-3:** How should invoices without a PO be handled?
- **OQ-4:** Which way do the boundary values go? Is exactly $2,500 a manager approval, and is exactly $50,000 a manager or CFO approval?
- **OQ-5:** Should invoices over $50,000 also need Department Manager approval before the CFO, or only the CFO?
- **OQ-6:** Who approves when an approver is unavailable (delegation and escalation), and what are the approval SLAs?
- **OQ-7:** Must invoices from $2,500 and up also pass the 3-way match before they go to an approver, or can approvers override a failed match?
- **OQ-8:** How long must invoice data and audit records be kept?
- **OQ-9:** Is multi-currency support required?

## 11. Future Considerations
- Vendor portal where vendors can see their invoice status (requested by Priya for after the MVP).

## 12. Traceability

| Source item | Requirements |
|---|---|
| Upload or email capture | FR-1 to FR-4, US-1 |
| Key field extraction | FR-5 to FR-8, NFR-2 |
| 3-way match | FR-9 to FR-11 |
| Approval thresholds (corrected to $2,500) | FR-12 to FR-17, US-2 to US-4 |
| NetSuite export | FR-21 to FR-23, US-6 |
| Duplicate flagging | FR-19, FR-20, US-5 |
| Accuracy comment (Priya) | NFR-2, R-1, OQ-1 |
| Vendor portal comment (Priya) | Section 3.2, Section 11 |
