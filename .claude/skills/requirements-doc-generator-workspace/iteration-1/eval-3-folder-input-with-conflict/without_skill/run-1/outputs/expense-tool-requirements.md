# Requirements Document: Internal Expense Management Tool

| Field | Value |
|---|---|
| Document status | Draft v0.1, needs stakeholder review |
| Date | 2026-12-18 |
| Sources | `01-email-from-cfo.md` (CFO), `02-hr-notes.txt` (HR), `03-it-constraints.txt` (IT) |
| Stakeholders | CFO / Finance, HR, IT, Managers, Employees |

---

## 1. Background and Problem Statement

The current expense process runs on spreadsheets and email. That makes it slow and hard to track, and it does not give a reliable audit trail. The CFO has asked for a simple internal tool where employees submit expenses with receipts, managers approve them, and finance reimburses them through payroll.

## 2. Goals and Objectives

- G1: Replace the spreadsheet and email process with one internal tool.
- G2: Provide a clear, traceable approval workflow (manager approval, plus finance approval above a threshold).
- G3: Reimburse approved expenses through the existing payroll process (Workday).
- G4: Meet audit requirements, including 10-year receipt retention.
- G5: Comply with corporate IT standards (Azure AD SSO, EU data residency).

### Non-Goals (out of scope for this version)

- Expense submission by contractors (explicitly excluded by HR).
- Direct bank or card payments outside payroll.
- Corporate card feeds, mileage tracking, travel booking, multi-currency FX handling (not mentioned in the sources; see Open Questions).

## 3. Users and Roles

| Role | Description | Key permissions |
|---|---|---|
| Employee | Permanent or regular staff member | Create, edit (while in draft), submit, and track own expense claims; upload receipts |
| Contractor | External or contract worker | **No access to expense submission** |
| Manager (Approver) | Line manager of the employee | Approve, reject, or return claims from direct reports; assign a delegate |
| Delegate Approver | Person acting for a manager who is on leave | Same approval rights as the manager for the delegation period |
| Finance Approver | Finance team member | Second-level approval for claims above the threshold; process reimbursements; generate payroll export |
| Finance Admin | Finance team member (possibly the same as above) | Maintain per diem rate table; manage configuration (thresholds) |
| Auditor | Internal or external audit | Read-only access to claims, approvals, and receipts within the retention period |

## 4. Functional Requirements

Priority: **M** = Must, **S** = Should, **C** = Could.

### 4.1 Authentication and Access

| ID | Requirement | Priority | Source |
|---|---|---|---|
| FR-01 | All users must sign in through Azure AD Single Sign-On. No local accounts. | M | IT |
| FR-02 | The system must tell employees apart from contractors (for example, from an Azure AD attribute or HR data) and block contractors from submitting expenses. | M | HR |
| FR-03 | The system must give users role-based access (Employee, Manager, Delegate, Finance, Auditor). | M | Derived |
| FR-04 | The system should get each employee's manager from the directory (Azure AD or HR system) so claims route automatically. | S | Derived |

### 4.2 Expense Submission

| ID | Requirement | Priority | Source |
|---|---|---|---|
| FR-10 | Employees can create an expense claim with one or more line items (date, category, amount, currency, description, country). | M | CFO |
| FR-11 | Every expense line item must have a receipt attachment (image or PDF). Per diem items may be exempt (see FR-30). | M | CFO |
| FR-12 | Employees can save a claim as a draft and submit it later. | S | Derived |
| FR-13 | Employees can see the status of their claims (Draft, Submitted, Pending Manager, Pending Finance, Approved, Rejected, Returned, Reimbursed). | M | Derived |
| FR-14 | Employees can edit and resubmit claims that an approver returned. | S | Derived |
| FR-15 | Employees can withdraw a submitted claim before its first approval. | C | Derived |

### 4.3 Per Diem

| ID | Requirement | Priority | Source |
|---|---|---|---|
| FR-30 | The system must support per diem expenses with rates that differ by country. | M | HR |
| FR-31 | Finance or HR admins must be able to maintain the per diem rate table (country, rate, currency, effective date). | M | HR |
| FR-32 | The per diem amount must be calculated automatically from the country and the number of days, using the rate in effect on the expense date. | S | Derived |
| FR-33 | Changes to the rate table must be versioned so past claims keep their original rates. | S | Derived |

### 4.4 Approval Workflow

| ID | Requirement | Priority | Source |
|---|---|---|---|
| FR-40 | Every submitted claim must be approved by the employee's manager (or the active delegate). | M | CFO |
| FR-41 | Claims with a total **above 1,000 EUR** must also be approved by Finance after the manager approves. See conflict note C-1. | M | HR (overrides CFO) |
| FR-42 | The second-approval threshold must be a configurable setting, not hard-coded. | M | Derived from C-1 |
| FR-43 | Approvers can approve, reject (with a mandatory reason), or return the claim for changes (with a comment). | M | Derived |
| FR-44 | Managers can name a delegate approver for a set period (for example, while on leave). | M | HR |
| FR-45 | During the delegation period, new and pending approvals route to the delegate. The original manager keeps visibility. | M | HR |
| FR-46 | Approvers cannot approve their own claims. A delegate cannot approve a claim that they submitted. | M | Derived (control) |
| FR-47 | The system should notify approvers by email when a claim needs action, and notify submitters when the status changes. | S | Derived |
| FR-48 | The system should send reminders or escalate claims that stay pending for more than X days (X to be defined). | C | Derived |

### 4.5 Reimbursement and Payroll Export

| ID | Requirement | Priority | Source |
|---|---|---|---|
| FR-50 | Fully approved claims must be reimbursed through payroll. No separate payment channel. | M | CFO |
| FR-51 | The system must produce a monthly CSV export of approved, not-yet-exported claims in the format that Workday imports. | M | IT |
| FR-52 | Once a claim is exported, it must be marked as exported or reimbursed so it cannot be exported twice. | M | Derived |
| FR-53 | Finance must be able to preview, run, and re-download each monthly export. Each export run must be logged. | S | Derived |
| FR-54 | The export cut-off date and the CSV field specification must be agreed with Payroll (see Open Questions). | M | Derived |

### 4.6 Audit and Retention

| ID | Requirement | Priority | Source |
|---|---|---|---|
| FR-60 | Receipts and claim records must be kept for **10 years** for audit. | M | CFO |
| FR-61 | During the retention period, receipts and approved claims cannot be deleted or changed. | M | Derived |
| FR-62 | The system must keep a full audit trail: who submitted, approved, rejected, delegated, or exported each claim, and when. | M | Derived |
| FR-63 | Auditors must be able to search for and retrieve claims and receipts by employee, date range, amount, and status. | S | Derived |
| FR-64 | When the retention period ends, records should be deleted or archived according to the data-retention policy. | S | Derived |

### 4.7 Reporting

| ID | Requirement | Priority | Source |
|---|---|---|---|
| FR-70 | Finance should be able to see spend by employee, department, category, and period. | C | Derived |
| FR-71 | Managers should see a list of pending approvals and their team's claim history. | S | Derived |

## 5. Non-Functional Requirements

| ID | Requirement | Category | Source |
|---|---|---|---|
| NFR-01 | All data, including receipts, backups, and logs, must be stored and processed in the EU region. | Data residency / Compliance | IT |
| NFR-02 | Authentication must go through Azure AD SSO only. | Security | IT |
| NFR-03 | Data must be encrypted in transit (TLS) and at rest. | Security | Derived |
| NFR-04 | Receipt storage must stay durable and readable for 10 years, using formats that are still readable over that time (for example, PDF or JPEG). | Durability | CFO |
| NFR-05 | The system must comply with GDPR, because it processes employee personal data. | Compliance | Derived (EU) |
| NFR-06 | The user interface must be simple and usable without training. A web interface that works on mobile is recommended for taking receipt photos. | Usability | CFO ("simple") |
| NFR-07 | Target availability is 99.5% during business hours (to be confirmed). | Availability | Assumption |
| NFR-08 | The system must handle the company's employee headcount and peak month-end volume (figures to be provided). | Scalability | Assumption |

## 6. Process Flow (high level)

```
Employee creates claim + receipts
        |
        v
   Submit claim
        |
        v
Manager (or Delegate) review --- Reject/Return ---> Employee
        |
     Approve
        |
        v
 Total > 1,000 EUR? --- No ----------------------+
        | Yes                                     |
        v                                         |
 Finance review --- Reject/Return ---> Employee   |
        | Approve                                 |
        v                                         v
           Status: Approved (ready for payroll)
                         |
                         v
          Monthly CSV export -> Workday import
                         |
                         v
                Status: Reimbursed
```

## 7. Conflicts and Resolutions

| ID | Conflict | Sources | Resolution applied | Action needed |
|---|---|---|---|---|
| C-1 | **Second-approval threshold**: the CFO email says "above 500 EUR". The HR notes say 1,000 EUR, and add that 500 EUR was the old policy and that 1,000 EUR was agreed with Finance on 1 Dec. | CFO email vs HR notes | This document uses **1,000 EUR**, because the HR note is more specific, more recent, and records an explicit agreement with Finance. The threshold is also configurable (FR-42), so changing it later is low-cost. | **The CFO/Finance must confirm in writing** that 1,000 EUR replaces 500 EUR. Also confirm whether the threshold is "above" (> 1,000) or "at or above" (>= 1,000), and whether it applies to the claim total or to each line item. |

## 8. Assumptions

- A1: Azure AD holds attributes that reliably tell employees apart from contractors, and that identify each user's manager.
- A2: Reimbursements are paid in EUR through payroll. Expenses in other currencies are converted (method to be decided).
- A3: The approval threshold applies to the total claim amount in EUR.
- A4: "Finance reimburses through payroll" means reimbursement only happens through the monthly Workday CSV import. There are no off-cycle payments.
- A5: The 10-year retention applies to receipts and to the related claim and approval records.

## 9. Open Questions

1. Confirm the second-approval threshold (C-1) and how it is applied (claim total or line item; > or >=).
2. What CSV format (columns, codes, employee ID field) and monthly cut-off date does Workday need?
3. Which source decides employee versus contractor status, and who manages manager assignments?
4. Who maintains the per diem table (HR or Finance)? What is the format of the existing table? Do per diem claims need receipts?
5. Can a delegate be set by someone other than the manager (for example, HR or an admin) if the manager is away without warning?
6. Which expense categories are allowed, and are there per-category limits or policies?
7. How should foreign-currency expenses be converted, and at which rate and date?
8. Is there a submission deadline (for example, within 90 days of the expense)?
9. Build or buy: is an off-the-shelf SaaS product that meets the EU residency and Azure AD requirements acceptable?
10. How many users are expected, and what is the target go-live date?

## 10. Acceptance Criteria (key scenarios)

- AC-1: A contractor signed in through SSO cannot create or submit an expense claim.
- AC-2: An employee submits a 400 EUR claim with a receipt. After manager approval it is marked Approved, with no Finance step.
- AC-3: An employee submits a 1,200 EUR claim. After manager approval it routes to Finance, and it is only marked Approved after Finance approves.
- AC-4: A claim of exactly 1,000 EUR follows the rule confirmed for C-1.
- AC-5: While a manager's delegation is active, new claims route to the delegate, and the delegate can approve them.
- AC-6: A per diem claim for country X for 3 days calculates as 3 times the country X rate in effect on the expense date.
- AC-7: The monthly export contains all Approved claims that have not yet been exported, imports into Workday without errors, and marks those claims as Reimbursed.
- AC-8: Receipts and approved claims cannot be deleted or edited by any user role, and they can be retrieved by an auditor.
- AC-9: All stored data and backups are confirmed to be in an EU region.
- AC-10: Users without a valid Azure AD session cannot access the system.

## 11. Source Traceability

| Source | Requirements |
|---|---|
| CFO email | FR-10, FR-11, FR-40, FR-41 (superseded threshold), FR-50, FR-60, NFR-04, NFR-06 |
| HR notes | FR-02, FR-30, FR-31, FR-41, FR-44, FR-45, C-1 |
| IT constraints | FR-01, FR-51, NFR-01, NFR-02 |
