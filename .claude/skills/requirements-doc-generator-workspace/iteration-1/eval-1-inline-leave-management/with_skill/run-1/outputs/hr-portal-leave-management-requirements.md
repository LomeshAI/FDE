# HR Portal Leave Management – Requirements Specification

| Field | Value |
|---|---|
| Document version | 0.1 (Draft) |
| Date | 2026-12-21 |
| Status | Draft – pending review |
| Source(s) | prompt |
| Prepared by | Generated draft |

## 1. Introduction

### 1.1 Purpose
This document specifies the functional and non-functional requirements for a Leave Management feature in the existing HR portal. It is intended for the engineers, QA, product owners and HR/payroll stakeholders who will estimate, design, build, test and accept the feature.

### 1.2 Background & Problem Statement
The organisation's HR portal does not currently provide a leave management capability (source: "We need a leave management feature in our HR portal"). The feature must let employees apply for annual, sick and unpaid leave; let managers approve or reject requests; give HR visibility of all employees' leave balances; enforce medical-certificate evidence for sick leave longer than 2 days; accrue annual leave monthly; and pass unpaid leave to payroll so that salary deductions can be made.

Current-state processes, volumes and existing policies were not provided; these are captured as assumptions and open questions.

### 1.3 Goals & Success Metrics
| ID | Goal | Metric / Target |
|---|---|---|
| G-001 | Employees can request leave without leaving the HR portal | 100% of annual, sick and unpaid leave requests submitted through the portal within 3 months of go-live (proposed — confirm) |
| G-002 | Managers decide on requests promptly | Median time from submission to decision ≤ 2 working days (proposed — confirm) |
| G-003 | HR has accurate, current balances for all employees | Zero manual balance reconciliations required per month after go-live (proposed — confirm) |
| G-004 | Unpaid leave is reflected correctly in pay | 100% of approved unpaid leave days in a payroll period are received by payroll before that period's cut-off (proposed — confirm) |

### 1.4 Definitions & Glossary
| Term | Definition |
|---|---|
| Leave request | An employee's application for one or more days of a specific leave type over a date range |
| Leave type | One of: Annual, Sick, Unpaid (the only types named in the source) |
| Leave balance | The number of days of a given leave type an employee currently has available |
| Accrual | The periodic (monthly) addition of annual leave days to an employee's balance |
| Medical certificate | A document from a medical practitioner supporting a sick leave absence |
| Manager | The employee's line manager / approver as recorded in the HR portal |
| HR user | A member of the HR function with organisation-wide access to leave data |
| Payroll system | The system that calculates employee pay; receives unpaid leave data for deductions |
| Working day | A day the employee is scheduled to work (excludes weekends and public holidays – see A-004) |
| Payroll cut-off | The date after which changes no longer affect the current payroll period |

## 2. Scope

### 2.1 In Scope
- Leave application by employees for Annual, Sick and Unpaid leave
- Cancellation of pending leave requests by the employee
- Manager approval and rejection of requests from their direct reports
- Medical certificate upload, mandatory for sick leave longer than 2 days
- Leave balance tracking per employee and leave type
- Monthly accrual of annual leave
- HR view of all employees' leave balances
- Notifications to employees and managers on request events
- Integration with the payroll system for unpaid leave deductions
- Audit trail of leave requests, decisions and balance changes

### 2.2 Out of Scope
- Leave types other than Annual, Sick and Unpaid (e.g. maternity/paternity, compassionate, study) – not named in the source; see Q-010
- Timesheet or attendance tracking
- Payroll calculation itself (the payroll system performs deductions; this feature only supplies data)
- Shift/rota planning and team capacity forecasting
- Native mobile apps (unless confirmed – see Q-012)
- Migration of historical leave records from any legacy system (see Q-011)

## 3. Stakeholders & User Personas
| Persona / Stakeholder | Description | Key Needs |
|---|---|---|
| Employee | Any staff member with an HR portal account | Apply for leave, see own balances and request status, upload medical certificates |
| Manager | Line manager responsible for one or more employees | See and decide on pending requests from their reports, see team leave to judge cover |
| HR user | HR team member | See all employees' balances and requests, verify medical certificates, correct balances, configure leave policy |
| Payroll team / Payroll system | Owners and system responsible for pay | Receive accurate, timely unpaid leave data to apply salary deductions |
| HR portal product owner | Owner of the HR portal | Feature fits within existing portal roles, navigation and security model |

## 4. Functional Requirements

### 4.1 Leave application
| ID | Requirement | Priority | Source |
|---|---|---|---|
| FR-001 | The system shall allow an employee to submit a leave request specifying leave type (Annual, Sick or Unpaid), start date, end date and an optional comment. | Must | prompt |
| FR-002 | The system shall calculate and display the number of working days in a requested date range before the employee submits the request. | Must | prompt (inferred) |
| FR-003 | The system shall support half-day leave requests (morning or afternoon). | Should | inferred (A-005) |
| FR-004 | If an Annual leave request exceeds the employee's available Annual leave balance, then the system shall block submission and display the available balance. | Must | prompt (inferred) |
| FR-005 | If a leave request overlaps an existing pending or approved request for the same employee, then the system shall block submission and identify the overlapping request. | Must | inferred |
| FR-006 | The system shall allow an employee to cancel their own leave request while it is in Pending status. | Should | inferred |
| FR-007 | The system shall allow an employee to view the status (Pending, Approved, Rejected, Cancelled) and history of their own leave requests. | Must | prompt (inferred) |
| FR-008 | The system shall allow an employee to view their current balance for each leave type. | Must | prompt (inferred) |

### 4.2 Sick leave and medical certificates
| ID | Requirement | Priority | Source |
|---|---|---|---|
| FR-009 | When a Sick leave request covers more than 2 days, the system shall require the employee to upload a medical certificate. | Must | prompt |
| FR-010 | If a Sick leave request covers more than 2 days and no medical certificate has been uploaded, then the system shall prevent the request from being submitted for approval (subject to Q-003 on late upload). | Must | prompt |
| FR-011 | The system shall accept medical certificate files in PDF, JPG and PNG format up to 10 MB per file (proposed — confirm). | Must | prompt (inferred) |
| FR-012 | The system shall allow the approving manager and HR users to view the medical certificate attached to a sick leave request. | Must | prompt (inferred) |
| FR-013 | The system shall not show a medical certificate to any user other than the requesting employee, their approving manager and HR users. | Must | inferred (privacy) |

### 4.3 Approval workflow
| ID | Requirement | Priority | Source |
|---|---|---|---|
| FR-014 | When an employee submits a leave request, the system shall route it to the employee's manager as recorded in the HR portal. | Must | prompt |
| FR-015 | The system shall allow a manager to view all Pending leave requests from their direct reports. | Must | prompt |
| FR-016 | The system shall allow a manager to approve a Pending leave request. | Must | prompt |
| FR-017 | The system shall allow a manager to reject a Pending leave request and shall require a rejection reason. | Must | prompt |
| FR-018 | The system shall prevent a user from approving or rejecting their own leave request. | Must | inferred |
| FR-019 | The system shall prevent a manager from approving or rejecting requests from employees who are not their direct reports. | Must | inferred |
| FR-020 | When a leave request is submitted, approved, rejected or cancelled, the system shall notify the affected employee and manager by email and in-portal notification. | Should | inferred |
| FR-021 | If a request remains Pending for more than 3 working days, then the system shall send a reminder to the manager (proposed — confirm). | Could | inferred |

### 4.4 Balances and accrual
| ID | Requirement | Priority | Source |
|---|---|---|---|
| FR-022 | The system shall maintain a separate balance per employee for each leave type that has a balance (Annual and Sick; see Q-005 for Unpaid). | Must | prompt |
| FR-023 | On the first calendar day of each month, the system shall add the monthly Annual leave accrual amount to each eligible employee's Annual leave balance. | Must | prompt |
| FR-024 | The system shall allow HR users to configure the monthly Annual leave accrual amount without a code deployment. | Must | prompt (inferred) |
| FR-025 | The system shall pro-rate the first month's Annual leave accrual for employees who join mid-month (proposed — confirm). | Should | inferred |
| FR-026 | When a leave request is approved, the system shall deduct the approved working days from the relevant leave balance. | Must | prompt (inferred) |
| FR-027 | When an approved leave request is cancelled, the system shall restore the deducted days to the relevant balance. | Should | inferred |
| FR-028 | The system shall allow HR users to make manual balance adjustments, requiring a reason for each adjustment. | Should | inferred |
| FR-029 | The system shall apply the organisation's carry-over rule for unused Annual leave at the end of the leave year (rule to be confirmed – Q-004). | Should | inferred |

### 4.5 HR visibility and reporting
| ID | Requirement | Priority | Source |
|---|---|---|---|
| FR-030 | The system shall allow HR users to view the current leave balances of all employees. | Must | prompt |
| FR-031 | The system shall allow HR users to filter the balance view by employee name, employee ID, department and leave type. | Should | inferred |
| FR-032 | The system shall allow HR users to export the balance view to CSV. | Could | inferred |
| FR-033 | The system shall allow HR users to view all leave requests across the organisation and their status. | Should | inferred |

### 4.6 Payroll integration
| ID | Requirement | Priority | Source |
|---|---|---|---|
| FR-034 | When an Unpaid leave request is approved, the system shall make the employee ID, leave dates and number of unpaid days available to the payroll system. | Must | prompt |
| FR-035 | When an approved Unpaid leave request is cancelled or changed, the system shall send the correction to the payroll system. | Must | prompt (inferred) |
| FR-036 | If unpaid leave data cannot be delivered to the payroll system, then the system shall retry and, after 3 failed attempts (proposed — confirm), alert HR and payroll administrators. | Must | inferred |
| FR-037 | The system shall record, for each Unpaid leave request, whether and when it was successfully delivered to the payroll system. | Should | inferred |

### 4.7 Audit
| ID | Requirement | Priority | Source |
|---|---|---|---|
| FR-038 | The system shall record an audit entry for every leave request creation, status change, balance change, accrual and payroll transmission, including the acting user and timestamp. | Must | inferred (compliance) |

## 5. User Stories & Acceptance Criteria

### US-001: Apply for leave
**As an** employee, **I want** to apply for annual, sick or unpaid leave in the HR portal, **so that** my absence is recorded and approved.
Related: FR-001, FR-002, FR-003, FR-005, FR-007

**Acceptance Criteria**
- **AC-001.1** Given I am logged in as an employee, When I select Annual leave, choose 2026-03-02 to 2026-03-04 and submit, Then a request for 3 working days is created with status Pending.
- **AC-001.2** Given I am entering a date range, When I select the start and end dates, Then the number of working days is displayed before I submit.
- **AC-001.3** Given half-day leave is enabled, When I request a morning half-day, Then the request is for 0.5 days.
- **AC-001.4** (negative) Given I already have an approved request for 2026-03-03, When I submit a request covering 2026-03-02 to 2026-03-04, Then submission is blocked and the overlapping request is identified.
- **AC-001.5** (negative) Given I enter an end date earlier than the start date, When I submit, Then submission is blocked with a validation message.

### US-002: Prevent annual leave beyond balance
**As an** employee, **I want** to be told when I don't have enough annual leave, **so that** I don't submit a request that can't be granted.
Related: FR-004, FR-008

**Acceptance Criteria**
- **AC-002.1** Given my Annual balance is 5 days, When I view my balances, Then Annual shows 5 days.
- **AC-002.2** (negative) Given my Annual balance is 2 days, When I request 3 working days of Annual leave, Then submission is blocked and my available balance of 2 days is shown.
- **AC-002.3** Given my Annual balance is 3 days, When I request exactly 3 working days, Then the request is submitted.

### US-003: Cancel a pending request
**As an** employee, **I want** to cancel a request that hasn't been decided yet, **so that** I can change my plans.
Related: FR-006, FR-027

**Acceptance Criteria**
- **AC-003.1** Given I have a Pending request, When I cancel it, Then its status becomes Cancelled and my manager no longer sees it as Pending.
- **AC-003.2** (negative) Given my request has been Rejected, When I view it, Then no cancel option is available.
- **AC-003.3** Given an approved request is cancelled through the process confirmed in Q-008, When the cancellation completes, Then the deducted days are restored to my balance.

### US-004: Upload a medical certificate for longer sick leave
**As an** employee, **I want** to attach a medical certificate to a sick leave request, **so that** my absence of more than 2 days is supported by evidence.
Related: FR-009, FR-010, FR-011

**Acceptance Criteria**
- **AC-004.1** Given I request Sick leave for 2 days, When I submit without a certificate, Then the request is submitted.
- **AC-004.2** (negative) Given I request Sick leave for 3 days, When I submit without a certificate, Then submission is blocked with a message that a medical certificate is required.
- **AC-004.3** Given I request Sick leave for 3 days, When I upload a 2 MB PDF certificate and submit, Then the request is submitted with the certificate attached.
- **AC-004.4** (negative) Given I request Sick leave for 3 days, When I upload a 12 MB file or a .exe file, Then the upload is rejected with the allowed formats and size limit shown.

### US-005: Protect medical certificates
**As an** employee, **I want** my medical certificate to be seen only by people who need it, **so that** my health information stays private.
Related: FR-012, FR-013

**Acceptance Criteria**
- **AC-005.1** Given a sick leave request with a certificate, When the approving manager or an HR user opens the request, Then they can view the certificate.
- **AC-005.2** (negative) Given a sick leave request with a certificate, When another employee or a different manager tries to open the certificate, Then access is denied and the attempt is logged.

### US-006: Approve or reject leave
**As a** manager, **I want** to approve or reject leave requests from my team, **so that** I can manage cover and workload.
Related: FR-014, FR-015, FR-016, FR-017, FR-018, FR-019, FR-026

**Acceptance Criteria**
- **AC-006.1** Given a direct report has submitted a request, When I open my pending approvals, Then the request is listed with leave type, dates, working days and any attachment.
- **AC-006.2** Given a Pending Annual request for 3 days and a balance of 10, When I approve it, Then its status becomes Approved and the employee's Annual balance becomes 7.
- **AC-006.3** Given a Pending request, When I reject it with the reason "Team cover required", Then its status becomes Rejected, the reason is visible to the employee and no balance is deducted.
- **AC-006.4** (negative) Given a Pending request, When I try to reject it without a reason, Then the rejection is blocked.
- **AC-006.5** (negative) Given I have a Pending request of my own, When I view my approvals, Then I cannot approve or reject my own request.
- **AC-006.6** (negative) Given an employee who does not report to me, When I attempt to act on their request (e.g. via a direct link), Then access is denied.

### US-007: Be notified about leave events
**As an** employee or manager, **I want** to be notified when a request needs action or changes status, **so that** I don't have to keep checking the portal.
Related: FR-020, FR-021

**Acceptance Criteria**
- **AC-007.1** Given an employee submits a request, When submission completes, Then the manager receives an email and in-portal notification.
- **AC-007.2** Given a manager approves or rejects a request, When the decision is saved, Then the employee receives an email and in-portal notification with the outcome.
- **AC-007.3** Given a request has been Pending for more than 3 working days, When the daily reminder job runs, Then the manager receives a reminder.

### US-008: Accrue annual leave monthly
**As an** HR user, **I want** annual leave to accrue automatically every month, **so that** balances are always correct without manual updates.
Related: FR-022, FR-023, FR-024, FR-025, FR-029

**Acceptance Criteria**
- **AC-008.1** Given the monthly accrual is configured as 2 days and an employee has 4 days, When the accrual runs on the 1st of the month, Then the employee's Annual balance becomes 6.
- **AC-008.2** Given HR changes the monthly accrual amount, When the next accrual runs, Then the new amount is applied without a code deployment.
- **AC-008.3** (negative) Given the accrual for a month has already run, When the job is triggered again for the same month, Then no additional days are added.
- **AC-008.4** Given an employee joined on the 16th of a 30-day month, When the first accrual runs, Then a pro-rated amount is applied per the confirmed rule (Q-006).

### US-009: View and adjust all balances
**As an** HR user, **I want** to see and, when necessary, correct every employee's leave balances, **so that** I can answer queries and keep records accurate.
Related: FR-028, FR-030, FR-031, FR-032, FR-033

**Acceptance Criteria**
- **AC-009.1** Given I am an HR user, When I open the balances view, Then I see Annual and Sick balances for all employees.
- **AC-009.2** Given I filter by department "Finance", When the results load, Then only Finance employees are shown.
- **AC-009.3** Given I adjust an employee's Annual balance by +1 day with reason "Correction", When I save, Then the balance updates and an audit entry records the change and reason.
- **AC-009.4** (negative) Given I am an employee or manager without the HR role, When I try to open the all-employee balances view, Then access is denied.
- **AC-009.5** Given I click Export, When the export completes, Then a CSV containing the currently filtered balances is downloaded.

### US-010: Send unpaid leave to payroll
**As a** payroll administrator, **I want** approved unpaid leave to reach payroll automatically, **so that** salary deductions are correct.
Related: FR-034, FR-035, FR-036, FR-037

**Acceptance Criteria**
- **AC-010.1** Given an Unpaid leave request for 2 days is approved, When the payroll transfer runs, Then payroll receives the employee ID, dates and 2 unpaid days, and the request is marked as delivered.
- **AC-010.2** Given a delivered Unpaid request is cancelled before payroll cut-off, When the cancellation is saved, Then a correction is sent to payroll.
- **AC-010.3** (negative) Given the payroll system is unavailable, When delivery fails 3 times, Then HR and payroll administrators are alerted and the request is marked as not delivered.
- **AC-010.4** (negative) Given an Annual or Sick leave request is approved, When the payroll transfer runs, Then it is not sent as unpaid leave.

### US-011: Audit leave activity
**As an** HR user, **I want** a full history of leave activity, **so that** I can resolve disputes and meet audit obligations.
Related: FR-038

**Acceptance Criteria**
- **AC-011.1** Given a request is submitted, approved and later cancelled, When I view its history, Then each event shows the acting user and timestamp.
- **AC-011.2** (negative) Given I am any user, When I attempt to edit or delete an audit entry, Then the action is not available.

## 6. Non-Functional Requirements
| ID | Category | Requirement | Priority |
|---|---|---|---|
| NFR-001 | Performance | Leave request submission and approval actions shall complete with p95 response time ≤ 2 seconds at 200 concurrent users (proposed — confirm). | Should |
| NFR-002 | Performance | The HR all-employee balances view shall load the first page of 50 rows with p95 ≤ 3 seconds for up to 10,000 employees (proposed — confirm). | Should |
| NFR-003 | Scalability | The system shall support at least 10,000 employees and 100,000 leave requests per year without degradation beyond NFR-001/NFR-002 targets (proposed — confirm; see Q-013). | Should |
| NFR-004 | Availability & reliability | The leave management feature shall be available 99.5% of each calendar month, excluding planned maintenance (proposed — confirm). | Should |
| NFR-005 | Availability & reliability | The monthly accrual job shall be idempotent and, if it fails, shall be re-runnable without double-crediting balances. | Must |
| NFR-006 | Security | Access to leave functions shall use the HR portal's existing authentication and role-based authorisation (Employee, Manager, HR). | Must |
| NFR-007 | Security | Medical certificates shall be encrypted at rest and in transit (TLS 1.2 or higher). | Must |
| NFR-008 | Security | Uploaded files shall be malware-scanned before being made available to viewers. | Should |
| NFR-009 | Privacy & compliance | Medical certificates shall be treated as special-category (health) personal data and retained no longer than the period defined by HR policy (see Q-009). | Must |
| NFR-010 | Privacy & compliance | Every view of a medical certificate shall be recorded in the audit log. | Should |
| NFR-011 | Usability & accessibility | All leave screens shall conform to WCAG 2.1 AA (proposed — confirm). | Should |
| NFR-012 | Usability & accessibility | All leave screens shall work on the latest two versions of Chrome, Edge, Firefox and Safari, including mobile browser widths ≥ 360 px (proposed — confirm). | Should |
| NFR-013 | Observability | Failures of the accrual job and the payroll transfer shall raise an alert to the support team within 15 minutes (proposed — confirm). | Must |
| NFR-014 | Observability | Audit entries shall be retained for at least 7 years (proposed — confirm). | Should |
| NFR-015 | Maintainability | Leave policy values (accrual amount, sick-certificate threshold, file size limit, reminder interval) shall be configurable by HR administrators without a code deployment. | Should |
| NFR-016 | Interoperability | Data sent to payroll shall use a documented, versioned format agreed with the payroll system owner. | Must |

## 7. Business Rules
| ID | Rule |
|---|---|
| BR-001 | The leave types available are Annual, Sick and Unpaid. |
| BR-002 | A Sick leave request longer than 2 days requires a medical certificate. Whether "days" means working or calendar days is open (Q-002); this draft assumes working days (A-003). |
| BR-003 | Annual leave accrues monthly; the monthly amount is set by HR policy (Q-001). |
| BR-004 | Leave requests require approval from the employee's manager before they take effect. |
| BR-005 | Approved Unpaid leave results in a salary deduction calculated by the payroll system. |
| BR-006 | Balances are deducted only on approval, not on submission. |
| BR-007 | An employee cannot have overlapping pending or approved leave requests. |
| BR-008 | Annual leave cannot be taken beyond the available balance (negative balances are not allowed unless Q-007 decides otherwise). |
| BR-009 | Rejection of a request requires a reason. |

## 8. Data Requirements

**Leave Request**
| Field | Type | Rules |
|---|---|---|
| Request ID | Identifier | Unique, system-generated |
| Employee ID | Reference | Must reference an active employee |
| Leave type | Enum | Annual, Sick, Unpaid |
| Start date / End date | Date | End ≥ Start |
| Half-day flag | Enum | None, Morning, Afternoon (start/end day only) |
| Working days | Decimal (0.5 steps) | Calculated |
| Comment | Text | Optional, ≤ 500 characters |
| Status | Enum | Pending, Approved, Rejected, Cancelled |
| Approver ID | Reference | Manager at time of submission |
| Decision date / Rejection reason | Date / Text | Reason mandatory on rejection |
| Payroll delivery status | Enum | Not applicable, Pending, Delivered, Failed (Unpaid only) |

**Medical Certificate**
| Field | Type | Rules |
|---|---|---|
| Certificate ID | Identifier | Unique |
| Request ID | Reference | Sick leave request only |
| File | Binary | PDF/JPG/PNG, ≤ 10 MB (proposed — confirm) |
| Uploaded by / at | Reference / Timestamp | Captured automatically |

**Leave Balance**
| Field | Type | Rules |
|---|---|---|
| Employee ID, Leave type | Reference, Enum | One balance per employee per balance-tracked type |
| Available days | Decimal | ≥ 0 for Annual unless Q-007 decides otherwise |
| Last accrual date | Date | Prevents double accrual |

**Balance Transaction** (accrual, deduction, restoration, manual adjustment): employee, leave type, amount, reason, related request, acting user, timestamp.

**Audit Entry**: entity, action, acting user, timestamp, before/after values; immutable.

Retention: medical certificates per HR policy (Q-009); audit entries per NFR-014.

## 9. Integrations & Interfaces
| System | Direction | Purpose | Notes |
|---|---|---|---|
| Payroll system | Outbound (HR portal → payroll) | Supply approved Unpaid leave and corrections for salary deduction | Payroll product, interface method (API, file, batch) and cut-off dates not specified – Q-014 |
| HR portal employee/org data | Internal read | Employee records, manager hierarchy, department, join date | Assumed to exist in the portal (A-001) |
| Email service | Outbound | Leave notifications | Assumed available to the portal (A-007) |
| Public holiday calendar | Internal read | Working-day calculation | Source and regions not specified – Q-015 |

## 10. Constraints
- The feature must be delivered within the existing HR portal (source: "in our HR portal"), using its existing user accounts and roles.
- Salary deductions are calculated in the payroll system; the leave feature must integrate with it rather than replace any payroll function.

## 11. Assumptions
| ID | Assumption |
|---|---|
| A-001 | The HR portal already holds employee records including manager, department and join date. |
| A-002 | Each employee has exactly one approving manager; delegation when a manager is absent is not covered until Q-008/Q-016 are answered. |
| A-003 | "Sick leave over 2 days" means more than 2 working days; a 3-day request requires a certificate, a 2-day request does not. |
| A-004 | Leave is counted in working days, excluding weekends and public holidays. |
| A-005 | Half-day leave is useful but not stated in the source, hence "Should". |
| A-006 | Unpaid leave has no balance or cap; it is tracked only as days taken (see Q-005). |
| A-007 | The HR portal can send email notifications. |
| A-008 | Priorities were inferred: features named in the source are Must; supporting capabilities not in the source are Should/Could. |
| A-009 | The leave year is the calendar year (January–December). |
| A-010 | Sick leave has a balance/entitlement (see Q-005); if not, FR-022 applies to Annual only. |

## 12. Dependencies
- Agreement with the payroll system owner on the interface format, delivery schedule and cut-off dates (NFR-016, Q-014).
- Accurate manager hierarchy in the HR portal for approval routing.
- HR confirmation of leave policies: accrual amount, carry-over, sick leave entitlement, negative balances, certificate retention.
- A public holiday calendar source for working-day calculation.
- Availability of file storage with encryption at rest for medical certificates.

## 13. Risks
| ID | Risk | Impact | Mitigation |
|---|---|---|---|
| R-001 | Leave policy details (accrual amount, carry-over, sick entitlement) are not yet defined | High – balances will be wrong and rework is needed | Resolve Q-001, Q-004, Q-005 before build; make values configurable (NFR-015) |
| R-002 | Payroll interface fails or misses cut-off | High – incorrect salaries | Retries and alerts (FR-036, NFR-013); delivery status tracking (FR-037); reconciliation report |
| R-003 | Medical certificates exposed to unauthorised users | High – privacy breach and regulatory exposure | Strict access control (FR-013), encryption (NFR-007), access logging (NFR-010) |
| R-004 | Incorrect manager hierarchy routes requests to the wrong approver | Medium – delayed or improper approvals | Validate hierarchy data before go-live; HR override for reassignment |
| R-005 | Opening balances unknown at go-live | Medium – employees see wrong balances | Agree an opening-balance load approach (Q-011) |
| R-006 | Approved-leave cancellation after payroll cut-off creates pay discrepancies | Medium | Define cancellation rules and payroll corrections process (Q-008) |

## 14. Open Questions
| ID | Question | Related | Owner |
|---|---|---|---|
| Q-001 | What is the monthly Annual leave accrual amount, and does it vary by grade, tenure, location or contract type? | FR-023, FR-024, BR-003 | HR |
| Q-002 | Is the 2-day sick leave threshold in working days or calendar days, and is a certificate needed when it is exactly 2 days? | FR-009, BR-002, A-003 | HR |
| Q-003 | Can employees submit sick leave first and upload the certificate later (e.g. on return to work)? If so, within how many days? | FR-010 | HR |
| Q-004 | What is the carry-over rule for unused Annual leave at year end (none, capped, expiry date)? | FR-029 | HR |
| Q-005 | Do Sick and Unpaid leave have annual entitlements or caps? | FR-022, A-006, A-010 | HR |
| Q-006 | How should accrual be pro-rated for joiners and leavers? | FR-025 | HR |
| Q-007 | Can Annual leave go negative (borrowing against future accrual)? | FR-004, BR-008 | HR |
| Q-008 | Can employees cancel or amend already-approved leave, and does it need re-approval? | FR-006, FR-027, FR-035 | HR / Product owner |
| Q-009 | How long must medical certificates be retained, and which data-protection regulations apply (e.g. GDPR)? | NFR-009 | HR / Legal |
| Q-010 | Are other leave types (maternity, paternity, compassionate, etc.) needed now or later? | Scope | HR |
| Q-011 | How will opening balances be loaded at go-live, and is historical leave data to be migrated? | Scope, R-005 | HR / Product owner |
| Q-012 | Is native mobile access required, or is responsive web enough? | NFR-012 | Product owner |
| Q-013 | How many employees and leave requests per year should the system support? | NFR-003 | Product owner |
| Q-014 | Which payroll system is used, what interface does it support (API, file, batch), and what are the payroll cut-off dates? | FR-034, NFR-016 | Payroll |
| Q-015 | Which public holiday calendars apply (single country or multiple locations)? | FR-002, A-004 | HR |
| Q-016 | Who approves when a manager is absent, or for employees without a manager? Is there an escalation or delegation path? | FR-014, A-002 | HR |
| Q-017 | Should managers be able to see a team leave calendar when deciding? | FR-015 | Product owner |
| Q-018 | Do the proposed performance, availability and accessibility targets (NFR-001, NFR-002, NFR-004, NFR-011) match portal standards? | NFR-001 – NFR-013 | Product owner / IT |

## 15. Traceability Matrix
| Requirement | Source | User Story | Acceptance Criteria |
|---|---|---|---|
| FR-001 | prompt | US-001 | AC-001.1, AC-001.5 |
| FR-002 | prompt (inferred) | US-001 | AC-001.2 |
| FR-003 | inferred (A-005) | US-001 | AC-001.3 |
| FR-004 | prompt (inferred) | US-002 | AC-002.2, AC-002.3 |
| FR-005 | inferred | US-001 | AC-001.4 |
| FR-006 | inferred | US-003 | AC-003.1, AC-003.2 |
| FR-007 | prompt (inferred) | US-001 | AC-001.1 |
| FR-008 | prompt (inferred) | US-002 | AC-002.1 |
| FR-009 | prompt | US-004 | AC-004.1, AC-004.2 |
| FR-010 | prompt | US-004 | AC-004.2 |
| FR-011 | prompt (inferred) | US-004 | AC-004.3, AC-004.4 |
| FR-012 | prompt (inferred) | US-005 | AC-005.1 |
| FR-013 | inferred (privacy) | US-005 | AC-005.2 |
| FR-014 | prompt | US-006 | AC-006.1 |
| FR-015 | prompt | US-006 | AC-006.1 |
| FR-016 | prompt | US-006 | AC-006.2 |
| FR-017 | prompt | US-006 | AC-006.3, AC-006.4 |
| FR-018 | inferred | US-006 | AC-006.5 |
| FR-019 | inferred | US-006 | AC-006.6 |
| FR-020 | inferred | US-007 | AC-007.1, AC-007.2 |
| FR-021 | inferred | US-007 | AC-007.3 |
| FR-022 | prompt | US-008 | AC-008.1 |
| FR-023 | prompt | US-008 | AC-008.1, AC-008.3 |
| FR-024 | prompt (inferred) | US-008 | AC-008.2 |
| FR-025 | inferred | US-008 | AC-008.4 |
| FR-026 | prompt (inferred) | US-006 | AC-006.2, AC-006.3 |
| FR-027 | inferred | US-003 | AC-003.3 |
| FR-028 | inferred | US-009 | AC-009.3 |
| FR-029 | inferred | US-008 | (pending Q-004) |
| FR-030 | prompt | US-009 | AC-009.1, AC-009.4 |
| FR-031 | inferred | US-009 | AC-009.2 |
| FR-032 | inferred | US-009 | AC-009.5 |
| FR-033 | inferred | US-009 | AC-009.1 |
| FR-034 | prompt | US-010 | AC-010.1, AC-010.4 |
| FR-035 | prompt (inferred) | US-010 | AC-010.2 |
| FR-036 | inferred | US-010 | AC-010.3 |
| FR-037 | inferred | US-010 | AC-010.1, AC-010.3 |
| FR-038 | inferred (compliance) | US-011 | AC-011.1, AC-011.2 |

## 16. Source References
- Provided in prompt (2026-12-21): "We need a leave management feature in our HR portal. Employees apply for leave (annual, sick, unpaid), managers approve or reject, HR can see everyone's balances. Sick leave over 2 days needs a medical certificate upload. Annual leave accrues monthly. Should integrate with payroll for unpaid leave deductions."
- Source statement coverage: HR portal context → Constraints, Scope; three leave types → FR-001, BR-001; manager approve/reject → FR-014–FR-019; HR sees all balances → FR-030; sick > 2 days certificate → FR-009–FR-013, BR-002, Q-002; monthly accrual → FR-022–FR-025, BR-003, Q-001; payroll integration for unpaid deductions → FR-034–FR-037, BR-005, Q-014.
- No JIRA issues, Confluence pages or input files were used.
