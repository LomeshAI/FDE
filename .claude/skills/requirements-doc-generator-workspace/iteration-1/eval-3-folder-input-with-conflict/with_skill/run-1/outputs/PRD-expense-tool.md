# PRD: Internal Expense Tool

| Field | Value |
|---|---|
| Document status | Draft |
| Version | 0.1 |
| Date | 2026-12-18 |
| Author | Prepared by Claude for the requester |
| Sources | 01-email-from-cfo.md, 02-hr-notes.txt, 03-it-constraints.txt (folder `inputs/eval-3`) |

## 1. Overview
An internal web tool that replaces today's spreadsheet-and-email expense process. Employees submit expense claims with receipts, their manager (or a delegate) approves them, finance gives a second approval on high-value claims, and approved claims are reimbursed through payroll via a monthly CSV export to Workday. Receipts are kept for 10 years for audit.

## 2. Problem Statement
Expense claims are currently handled through spreadsheets and email (01-email-from-cfo.md). This makes approvals hard to track, slows reimbursement, depends on a manager being available to approve, and makes long-term receipt retention for audit unreliable. Employees, managers and finance all deal with manual hand-offs and no single record of a claim's status.

## 3. Goals and Success Metrics
| Goal | Metric | Target | Source |
|---|---|---|---|
| Replace spreadsheets and email for expense claims | Share of expense claims submitted through the tool | 100% within 3 months of go-live | 01-email-from-cfo.md (goal); target inferred |
| Reimburse employees reliably through payroll | Approved claims included in the next monthly payroll export | 100% of claims fully approved before the export cut-off | 03-it-constraints.txt (goal); target inferred |
| Avoid approval bottlenecks when managers are away | Median time from submission to final approval | ≤ 5 working days | 02-hr-notes.txt (goal); target inferred |
| Meet audit retention obligations | Receipts retrievable for claims up to 10 years old | 100% | 01-email-from-cfo.md |

### Non-Goals
- Expense submission by contractors (02-hr-notes.txt).
- Paying reimbursements directly (bank transfers); payment happens through payroll (01-email-from-cfo.md, 03-it-constraints.txt).
- Replacing or changing Workday itself.

## 4. Stakeholders and Personas
| Persona / Stakeholder | Description | Key needs |
|---|---|---|
| Employee (claimant) | Permanent staff member who incurs business expenses | Quick submission with receipt, clear status, timely reimbursement |
| Line manager (approver) | Approves or rejects their direct reports' claims | Simple approve/reject queue; ability to hand off approvals while on leave |
| Delegate approver | Person nominated to approve on a manager's behalf during leave | Sees and acts on delegated claims only for the delegation period |
| Finance approver | Finance team member giving second approval on high-value claims and running reimbursement | Queue of claims above threshold; payroll export; audit access |
| CFO | Sponsor of the tool | Process control and audit compliance |
| HR | Owner of eligibility and per-diem policy | Only employees can claim; per-diem rates applied correctly |
| IT | Owner of platform constraints | Azure AD SSO, EU data residency, Workday integration |
| Contractor | Non-employee worker | Not a user: must be blocked from submitting |

## 5. Scope
### In Scope
- Expense claim creation and submission with receipt attachments by employees.
- Per-diem claims calculated from a country rate table.
- Manager approval, with delegate approvers during leave.
- Second approval by finance for claims above the threshold (1,000 EUR, see BR-002 and Open Question 1).
- Monthly payroll export as a CSV for Workday import.
- Receipt and claim retention for 10 years.
- Sign-in via Azure AD SSO; employee-only eligibility.

### Out of Scope
- Contractor expenses (HR: employees only).
- Corporate card feeds, mileage tracking, multi-currency conversion beyond EUR display, and mobile apps (not mentioned in sources; can be considered later).
- Direct bank payments (reimbursement is via payroll).

## 6. User Stories and Acceptance Criteria

**US-001: Sign in with company account** (Must · 03-it-constraints.txt, 02-hr-notes.txt)
As an employee, I want to sign in with my Azure AD account so that I don't need a separate password and only eligible staff get access.
- *Given* an employee with an active Azure AD account, *when* they open the tool, *then* they are signed in through SSO and see their claims.
- *Given* a user flagged as a contractor in the identity data, *when* they sign in, *then* they cannot create or submit claims and see a message that expense claims are for employees only.
- *Given* an account disabled in Azure AD, *when* the user tries to access the tool, *then* access is denied.

**US-002: Submit an expense claim with receipts** (Must · 01-email-from-cfo.md)
As an employee, I want to submit an expense with its receipt so that I can be reimbursed.
- *Given* I have entered date, category, amount in EUR, description and attached at least one receipt, *when* I submit, *then* the claim status becomes "Submitted" and my manager (or active delegate) is notified.
- *Given* I have not attached a receipt to a non-per-diem expense line, *when* I try to submit, *then* submission is blocked and I am told a receipt is required.
- *Given* a receipt file in an unsupported format or above the size limit, *when* I upload it, *then* the upload is rejected with the allowed formats and size shown.

**US-003: Claim per diem by country** (Must · 02-hr-notes.txt)
As an employee travelling on business, I want the per-diem amount to be filled in from the country rate table so that I claim the correct allowance.
- *Given* I choose a per-diem line, a country and a number of days, *when* I save the line, *then* the amount is calculated as country rate × days and cannot be edited by me.
- *Given* a country with no rate in the table, *when* I select it, *then* I am told no rate exists and the line cannot be submitted until finance adds one.

**US-004: Approve or reject a claim as manager** (Must · 01-email-from-cfo.md)
As a line manager, I want to approve or reject my team's claims so that only valid expenses are reimbursed.
- *Given* a submitted claim from my direct report, *when* I approve it, *then* it moves to "Approved" if its total is at or below the threshold, or to "Awaiting finance approval" if above it.
- *Given* a submitted claim, *when* I reject it, *then* I must enter a reason and the claimant is notified with that reason.
- *Given* a claim I submitted myself, *when* I view the approval queue, *then* I cannot approve my own claim.

**US-005: Nominate a delegate approver** (Must · 02-hr-notes.txt)
As a manager going on leave, I want to nominate a delegate approver for a date range so that my team's claims are not held up.
- *Given* I nominate a colleague with start and end dates, *when* the period starts, *then* new and pending claims from my team appear in the delegate's queue and the delegate can act on them.
- *Given* the delegation end date has passed, *when* the delegate opens their queue, *then* my team's claims no longer appear and approval returns to me.
- *Given* the delegate is the claimant, *when* their own claim is routed, *then* it is not sent to them but escalated (see Open Question 3).

**US-006: Second approval by finance** (Must · 01-email-from-cfo.md, 02-hr-notes.txt)
As a finance approver, I want to review claims above the threshold after manager approval so that high-value spending is controlled.
- *Given* a manager-approved claim with a total above 1,000 EUR, *when* I approve it, *then* its status becomes "Approved" and it is queued for the next payroll export.
- *Given* a claim with a total of exactly 1,000 EUR or less, *when* the manager approves it, *then* it does not enter the finance queue.
- *Given* I reject a claim, *when* I enter a reason, *then* the claimant and the approving manager are notified.

**US-007: Export approved claims to payroll** (Must · 03-it-constraints.txt, 01-email-from-cfo.md)
As a finance user, I want to generate the monthly payroll CSV so that Workday reimburses employees in their salary.
- *Given* approved claims not yet exported, *when* I run the monthly export, *then* a CSV in the Workday import format is produced and those claims are marked "Exported" with the export date.
- *Given* a claim already exported, *when* the next export runs, *then* it is not included again.
- *Given* the export file fails Workday's format validation, *when* finance re-runs the export after correction, *then* the same set of claims is produced and none is duplicated or lost.

**US-008: Track claim status** (Should · inferred)
As an employee, I want to see the status and history of my claims so that I don't need to chase approvers by email.
- *Given* I have submitted claims, *when* I open "My claims", *then* I see each claim's status, current approver and timestamps of each step.
- *Given* a rejected claim, *when* I open it, *then* I see the rejection reason and can correct and resubmit it.

**US-009: Retrieve receipts for audit** (Must · 01-email-from-cfo.md)
As a finance or audit user, I want to retrieve any claim and its receipts for up to 10 years so that we pass audits.
- *Given* a claim submitted up to 10 years ago, *when* I search by employee, date range or claim ID, *then* I can view the claim, its approval history and the original receipts.
- *Given* a user tries to delete a receipt from a submitted claim, *when* they attempt it, *then* the action is refused.

## 7. Functional Requirements
| ID | Requirement | Priority | Related story | Source |
|---|---|---|---|---|
| FR-001 | The system shall authenticate all users through Azure AD single sign-on. | Must | US-001 | 03-it-constraints.txt |
| FR-002 | The system shall allow only users classified as employees to create and submit expense claims. | Must | US-001 | 02-hr-notes.txt |
| FR-003 | The system shall prevent contractors from creating or submitting expense claims and show an explanatory message. | Must | US-001 | 02-hr-notes.txt |
| FR-004 | The system shall let an employee create a claim containing one or more expense lines, each with date, category, amount in EUR and description. | Must | US-002 | 01-email-from-cfo.md |
| FR-005 | The system shall require at least one receipt attachment per non-per-diem expense line before submission. | Must | US-002 | 01-email-from-cfo.md |
| FR-006 | The system shall accept receipt files in PDF, JPG and PNG format up to 10 MB each. | Should | US-002 | inferred |
| FR-007 | The system shall maintain a per-diem rate table with a daily rate per country, editable only by finance. | Must | US-003 | 02-hr-notes.txt |
| FR-008 | The system shall calculate a per-diem line amount as the selected country's daily rate multiplied by the number of days, and shall not let the claimant edit it. | Must | US-003 | 02-hr-notes.txt |
| FR-009 | The system shall route each submitted claim to the claimant's line manager, or to the manager's active delegate if one exists. | Must | US-004, US-005 | 01-email-from-cfo.md, 02-hr-notes.txt |
| FR-010 | The system shall let an approver approve or reject a claim, and shall require a reason on rejection. | Must | US-004, US-006 | 01-email-from-cfo.md |
| FR-011 | The system shall prevent any user from approving their own claim. | Must | US-004, US-005 | inferred |
| FR-012 | The system shall let a manager nominate a delegate approver for a defined start and end date. | Must | US-005 | 02-hr-notes.txt |
| FR-013 | The system shall give the delegate approval rights over the manager's team claims only during the delegation period. | Must | US-005 | 02-hr-notes.txt |
| FR-014 | The system shall route a manager-approved claim with a total above 1,000 EUR to finance for second approval. | Must | US-006 | 02-hr-notes.txt (supersedes 500 EUR in 01-email-from-cfo.md) |
| FR-015 | The system shall store the second-approval threshold as a configurable value editable by finance administrators. | Should | US-006 | inferred |
| FR-016 | The system shall generate, on demand by finance, a monthly CSV of approved and not-yet-exported claims in the Workday payroll import format. | Must | US-007 | 03-it-constraints.txt |
| FR-017 | The system shall mark exported claims with the export date and exclude them from later exports. | Must | US-007 | inferred |
| FR-018 | The system shall notify the claimant by email at each status change (submitted, approved, rejected, exported). | Should | US-008 | inferred |
| FR-019 | The system shall notify approvers by email when a claim enters their queue. | Should | US-004, US-006 | inferred |
| FR-020 | The system shall show each claim's status, current approver and timestamped history to the claimant. | Should | US-008 | inferred |
| FR-021 | The system shall let a claimant correct and resubmit a rejected claim. | Should | US-008 | inferred |
| FR-022 | The system shall retain every claim, its receipts and approval history for 10 years from submission. | Must | US-009 | 01-email-from-cfo.md |
| FR-023 | The system shall prevent deletion or modification of receipts and claim data once a claim is submitted, except through resubmission after rejection, which keeps the prior version. | Must | US-009 | 01-email-from-cfo.md (audit); detail inferred |
| FR-024 | The system shall let finance and audit users search claims by employee, date range, status and claim ID. | Must | US-009 | inferred |
| FR-025 | The system shall log every approval, rejection, delegation and export action with user and timestamp. | Must | US-004–US-009 | inferred (audit) |

## 8. Non-Functional Requirements
| ID | Category | Requirement (measurable) | Priority | Source |
|---|---|---|---|---|
| NFR-001 | Compliance / Data residency | All application data, receipts, backups and logs shall be stored and processed in EU-region data centres only. | Must | 03-it-constraints.txt |
| NFR-002 | Security | Authentication shall be via Azure AD SSO only; no local accounts. | Must | 03-it-constraints.txt |
| NFR-003 | Security | Role-based access: employees see only their own claims; approvers see only claims routed to them; finance/audit roles see all claims. | Must | inferred |
| NFR-004 | Security | Data shall be encrypted in transit (TLS 1.2+) and at rest. | Must | inferred |
| NFR-005 | Compliance / Retention | Receipts and claim records shall be retained for 10 years and be retrievable within 1 minute for audit; deletion before that shall be technically prevented. | Must | 01-email-from-cfo.md (10 years); retrieval target inferred |
| NFR-006 | Compliance / Privacy | Personal data shall be processed in line with GDPR, including defined handling of records after the 10-year retention period. | Must | inferred |
| NFR-007 | Performance | 95th-percentile page load ≤ 2 s and receipt upload (≤ 10 MB) ≤ 5 s on the corporate network. | Should | inferred |
| NFR-008 | Availability | 99.5% availability during business hours (Mon–Fri, 07:00–19:00 CET). | Should | inferred |
| NFR-009 | Scalability | Support all company employees with up to 200 concurrent users and month-end peaks without degradation beyond NFR-007. | Should | inferred |
| NFR-010 | Accessibility | User interface shall conform to WCAG 2.1 AA. | Should | inferred |
| NFR-011 | Auditability | Audit log entries (FR-025) shall be immutable and retained for the same 10-year period. | Must | inferred |

## 9. User / System Flow
```mermaid
flowchart TD
    A[Employee signs in via Azure AD SSO] --> B{Employee?}
    B -- No / contractor --> X[Blocked: employees only]
    B -- Yes --> C[Create claim: lines, receipts, per diem]
    C --> D[Submit]
    D --> E{Manager on leave with active delegate?}
    E -- Yes --> F[Delegate reviews]
    E -- No --> G[Manager reviews]
    F --> H{Approved?}
    G --> H
    H -- No --> R[Rejected with reason -> claimant may correct & resubmit]
    R --> C
    H -- Yes --> I{Total > 1,000 EUR?}
    I -- Yes --> J[Finance second approval]
    J -- Rejected --> R
    J -- Approved --> K[Approved, awaiting export]
    I -- No --> K
    K --> L[Monthly CSV export]
    L --> M[Workday imports -> reimbursed in payroll]
    M --> N[Claim + receipts retained 10 years]
```

## 10. Data and Integrations
| Entity / System | Description | Direction / Notes |
|---|---|---|
| Azure AD | Identity provider for SSO; source of user identity and, ideally, employee vs contractor type and manager relationship | Read, at sign-in (and sync if needed); see Open Question 2 |
| Workday | HR/payroll system that imports reimbursements | Outbound CSV file, monthly, imported by Workday; file format to be supplied |
| Expense claim | Header: claimant, status, totals, dates, approval history | Created by employee; read/updated by approvers and finance |
| Expense line | Date, category, amount (EUR), description, receipts, per-diem country/days | Part of a claim |
| Receipt | Uploaded file attached to a line | Stored in EU region, immutable after submission, 10-year retention |
| Per-diem rate table | Daily rate per country | Maintained by finance; existing table from HR to be loaded at go-live |
| Delegation | Manager, delegate, start date, end date | Created by manager |
| Audit log | Record of all approval/delegation/export actions | Write-only append; 10-year retention |

## 11. Business Rules
- **BR-001**: Only employees may submit expense claims; contractors may not. (02-hr-notes.txt)
- **BR-002**: Claims with a total above 1,000 EUR require a second approval from finance after manager approval. This replaces the 500 EUR threshold in the CFO email, which HR says was the old policy, changed by agreement with finance on 1 December. (02-hr-notes.txt; conflict with 01-email-from-cfo.md, see Open Question 1)
- **BR-003**: Every claim requires manager approval (or delegate approval while the manager is on leave). (01-email-from-cfo.md, 02-hr-notes.txt)
- **BR-004**: Per-diem amounts are set by the country rate table and cannot be changed by the claimant. (02-hr-notes.txt)
- **BR-005**: Approved claims are reimbursed only through payroll via the monthly Workday CSV import. (01-email-from-cfo.md, 03-it-constraints.txt)
- **BR-006**: Receipts are retained for 10 years for audit. (01-email-from-cfo.md)
- **BR-007**: No one may approve their own claim. (inferred)
- **BR-008**: The threshold is applied to the claim total, not to individual lines. (inferred, see Open Question 4)

## 12. Assumptions
- The 1,000 EUR threshold from HR (agreed with finance on 1 December) is current policy because it is the more recent statement; the CFO's 500 EUR figure is treated as outdated. This needs explicit confirmation (Open Question 1).
- "Above 1,000 EUR" means strictly greater than 1,000 EUR; a claim of exactly 1,000 EUR needs only manager approval.
- All amounts are entered and reimbursed in EUR.
- Azure AD (or an HR feed) can identify whether a user is an employee or contractor and who their line manager is.
- "Finance reimburses through payroll" means the tool generates the CSV and finance uploads it to Workday; the tool does not pay anyone directly.
- MoSCoW priorities were inferred: items stated as "must", "mandatory" or as policy in the sources are Must; items not mentioned but implied by good practice are Should.
- All performance, availability, scalability and file-size targets, and the success metric targets in Section 3, are proposals (`inferred`) pending stakeholder agreement.

## 13. Dependencies and Constraints
- **Azure AD SSO is mandatory** (03-it-constraints.txt).
- **All data must stay in the EU region** (03-it-constraints.txt), which constrains hosting, storage, backup and any third-party services (for example OCR or email).
- **Workday payroll import** accepts a CSV monthly (03-it-constraints.txt); the exact column format and cut-off date must be provided by the Workday/payroll owner.
- **Per-diem rate table** exists with HR/finance and must be provided for initial load (02-hr-notes.txt).
- Availability of employee type and manager hierarchy data in Azure AD or Workday.
- 10-year retention requires long-term, immutable storage in the EU region.

## 14. Risks
| Risk | Impact | Likelihood | Mitigation |
|---|---|---|---|
| Wrong approval threshold implemented because sources disagree (500 vs 1,000 EUR) | High | Med | Confirm with CFO and finance before build; make threshold configurable (FR-015) |
| Employee/contractor status or manager hierarchy not reliably available from Azure AD | High | Med | Confirm data source early; fallback to Workday HR data feed |
| CSV format mismatch causes Workday import failure and delayed reimbursement | Med | Med | Obtain Workday spec; test import before go-live; idempotent re-export (US-007) |
| Claims stuck when manager is absent and no delegate set | Med | Med | Reminders and escalation rule (Open Question 3) |
| Third-party components (OCR, email) process data outside the EU | High | Low | Vet all vendors for EU residency |
| Retention storage cost/complexity over 10 years | Low | Med | Use tiered EU archive storage |

## 15. Open Questions
| # | Question | Why it matters | Owner (if known) |
|---|---|---|---|
| 1 | **Conflict:** Is the finance second-approval threshold 1,000 EUR (HR notes, agreed with finance on 1 December) or 500 EUR (CFO email)? This PRD uses 1,000 EUR as the more recent statement. | Determines routing logic (FR-014, BR-002) and finance workload | CFO / Finance |
| 2 | Where does the tool get employee vs contractor status and each employee's line manager: Azure AD attributes or Workday? | Needed for FR-002, FR-003, FR-009 | IT / HR |
| 3 | What happens if a manager is absent without a delegate, or the delegate is the claimant? Escalate to the manager's manager after N days? | Avoids stuck claims | HR |
| 4 | Does the threshold apply per claim total, per line, or per trip? Is splitting claims to stay under the threshold controlled? | Affects FR-014 and fraud risk | Finance |
| 5 | What is the exact Workday CSV format, and what is the monthly cut-off date? | Required to build FR-016 | Payroll / IT |
| 6 | Are expenses in foreign currencies allowed, and if so how are they converted to EUR? | Scope and data model | Finance |
| 7 | What expense categories and policy limits (if any) apply beyond per diem? | Validation rules | Finance |
| 8 | Is the 10-year retention counted from submission, approval or payment date, and what happens to records afterwards (deletion/anonymisation)? | NFR-005, NFR-006, GDPR | Finance / Legal |
| 9 | Who maintains the per-diem rate table and how often do rates change? Should historic rates be kept for past claims? | FR-007, audit accuracy | HR / Finance |
| 10 | Are the proposed NFR targets (NFR-007 to NFR-010) and success metrics acceptable? | Testability of the release | IT / Product owner |
| 11 | Is a mobile app or mobile-friendly web capture of receipts required? | Scope | Product owner |

## 16. Traceability
| Source | Requirements derived |
|---|---|
| 01-email-from-cfo.md | US-002, US-004, US-006, US-007, US-009; FR-004, FR-005, FR-009, FR-010, FR-022, FR-023; NFR-005; BR-003, BR-005, BR-006 (500 EUR threshold superseded, see BR-002) |
| 02-hr-notes.txt | US-001, US-003, US-005, US-006; FR-002, FR-003, FR-007, FR-008, FR-009, FR-012, FR-013, FR-014; BR-001, BR-002, BR-003, BR-004 |
| 03-it-constraints.txt | US-001, US-007; FR-001, FR-016; NFR-001, NFR-002; BR-005 |
| inferred | US-008; FR-006, FR-011, FR-015, FR-017–FR-021, FR-024, FR-025; NFR-003, NFR-004, NFR-006–NFR-011; BR-007, BR-008 |

## Appendix: Glossary
| Term | Definition |
|---|---|
| Claim | A set of one or more expense lines submitted together for reimbursement |
| Per diem | A fixed daily allowance for business travel, set per country |
| Delegate approver | A person temporarily authorised to approve on a manager's behalf |
| Second approval | Finance approval required after manager approval for claims above the threshold |
| Azure AD | Microsoft Entra ID, the company identity provider used for SSO |
| Workday | The HR and payroll system that imports the reimbursement CSV |
| MoSCoW | Must / Should / Could / Won't prioritisation |
