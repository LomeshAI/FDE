# Leave Management Feature – Requirements Document

**Product:** HR Portal
**Feature:** Leave Management
**Version:** 0.1 (Draft)
**Date:** 2026-12-21
**Status:** Draft for review

---

## 1. Purpose

This document defines the requirements for a Leave Management feature in the HR Portal. The feature lets employees apply for leave, lets managers approve or reject requests, gives HR visibility of all leave balances, enforces medical certificate rules for sick leave, accrues annual leave monthly, and sends unpaid leave data to payroll for salary deductions.

## 2. Scope

### 2.1 In Scope
- Leave application for three leave types: Annual, Sick, Unpaid
- Manager approval / rejection workflow
- HR view of all employees' leave balances and history
- Medical certificate upload for sick leave longer than 2 days
- Monthly accrual of annual leave
- Integration with payroll for unpaid leave deductions
- Notifications for key workflow events
- Leave balance display for employees

### 2.2 Out of Scope (for this release)
- Other leave types (maternity/paternity, bereavement, compensatory off, etc.)
- Half-day / hourly leave (see Open Questions)
- Mobile native apps (web portal only, responsive)
- Public holiday calendar management (assumed to exist or be provided)
- Timesheet / attendance integration

## 3. Stakeholders and User Roles

| Role | Description | Key Capabilities |
|------|-------------|------------------|
| Employee | Any staff member with portal access | Apply for, view, and cancel own leave; view own balance |
| Manager | Employee's direct line manager | Approve/reject team requests; view team leave calendar and balances |
| HR Administrator | HR team member | View all balances and requests; adjust balances; configure policy; view audit logs |
| Payroll System | External system | Receives approved unpaid leave data |

## 4. Definitions

| Term | Definition |
|------|------------|
| Working day | A day the employee is scheduled to work, excluding weekends and public holidays |
| Leave balance | Number of days available for a leave type |
| Accrual | Periodic addition of annual leave days to an employee's balance |
| Payroll period | The pay cycle (e.g., monthly) used by payroll |

## 5. Functional Requirements

### 5.1 Leave Application (Employee)

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-01 | The employee shall be able to submit a leave request specifying leave type (Annual, Sick, Unpaid), start date, end date, and an optional reason/comment. | Must |
| FR-02 | The system shall calculate the number of working days requested, excluding weekends and public holidays. | Must |
| FR-03 | The system shall display the employee's current balance for the selected leave type before submission. | Must |
| FR-04 | The system shall prevent submission of Annual leave requests that exceed the available balance (unless a negative-balance policy is configured – see Open Questions). | Must |
| FR-05 | The system shall prevent overlapping leave requests for the same employee. | Must |
| FR-06 | The system shall reject requests where end date is earlier than start date. | Must |
| FR-07 | The employee shall be able to view the status of all their requests (Pending, Approved, Rejected, Cancelled). | Must |
| FR-08 | The employee shall be able to cancel a Pending request. Cancelling an Approved request for future dates shall require manager re-approval or notify the manager (configurable). | Should |
| FR-09 | Sick leave may be submitted retroactively (for past dates) within a configurable window (default: 7 days). | Should |

### 5.2 Sick Leave and Medical Certificates

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-10 | For Sick leave requests of more than 2 consecutive working days, the system shall require the employee to upload a medical certificate. | Must |
| FR-11 | Accepted file formats shall be PDF, JPG, JPEG, and PNG, with a maximum size of 10 MB per file. | Must |
| FR-12 | The employee may submit a sick leave request > 2 days without the certificate and upload it later within a configurable grace period (default: 3 working days after return); the request shall remain flagged "Certificate Pending" until uploaded. | Should |
| FR-13 | Medical certificates shall be viewable only by the employee, their manager, and HR. | Must |
| FR-14 | If the certificate is not provided by the grace deadline, the system shall notify the employee, manager, and HR. | Should |

### 5.3 Approval Workflow (Manager)

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-15 | On submission, the request shall be routed to the employee's direct manager with status Pending. | Must |
| FR-16 | The manager shall be able to approve or reject a request. Rejection shall require a comment. | Must |
| FR-17 | The manager shall see the employee's balance, the team leave calendar, and any attached certificate when reviewing. | Must |
| FR-18 | Leave balance shall be deducted only when a request is Approved; Pending requests shall be shown as "reserved" against the balance. | Must |
| FR-19 | If a manager is unavailable, requests shall be delegable to an alternate approver, or escalate to HR after a configurable period (default: 5 working days). | Should |
| FR-20 | A manager shall not be able to approve their own leave; their requests route to their own manager. | Must |

### 5.4 HR Administration

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-21 | HR shall be able to view the leave balances (Annual, Sick, Unpaid taken) of all employees, with filters by department, manager, location, and leave type. | Must |
| FR-22 | HR shall be able to view all leave requests and their history. | Must |
| FR-23 | HR shall be able to export balances and leave history to CSV/Excel. | Should |
| FR-24 | HR shall be able to manually adjust a balance, with a mandatory reason; adjustments shall be logged. | Must |
| FR-25 | HR shall be able to configure leave policy parameters: accrual rate, max carry-forward, sick leave entitlement, certificate threshold, grace periods. | Should |
| FR-26 | HR shall be able to override (approve/reject/cancel) any request, with a reason recorded. | Should |

### 5.5 Annual Leave Accrual

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-27 | The system shall accrue annual leave monthly at a configurable rate (e.g., annual entitlement / 12) on a fixed day of the month (default: 1st). | Must |
| FR-28 | Employees joining or leaving mid-month shall have accrual pro-rated by days employed in that month. | Should |
| FR-29 | Accrual shall be paused during periods of unpaid leave exceeding a configurable threshold (see Open Questions). | Could |
| FR-30 | The system shall support a year-end carry-forward cap; excess days shall expire or follow configured policy. | Should |
| FR-31 | Each accrual run shall be logged, and failed runs shall be retryable without double-crediting (idempotent). | Must |

### 5.6 Payroll Integration (Unpaid Leave)

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-32 | When Unpaid leave is approved, the system shall make the leave record (employee ID, dates, number of days) available to the payroll system. | Must |
| FR-33 | Data shall be sent to payroll before the payroll cutoff date of each period, either via API push or a scheduled export (mechanism TBD). | Must |
| FR-34 | Cancellations or changes to approved unpaid leave after transmission shall generate a correction/reversal record to payroll. | Must |
| FR-35 | Unpaid leave spanning two payroll periods shall be split by period. | Must |
| FR-36 | Integration failures shall be logged, retried automatically, and alerted to HR/IT after repeated failure. | Must |
| FR-37 | HR shall be able to view a reconciliation report of unpaid leave sent to payroll per period. | Should |

### 5.7 Notifications

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-38 | Email (and in-portal) notifications shall be sent to: manager on new request; employee on approval/rejection; manager on cancellation; employee on missing certificate. | Must |
| FR-39 | Managers shall receive a reminder for requests pending more than 2 working days. | Should |

### 5.8 Audit

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-40 | All actions (submit, approve, reject, cancel, balance adjustment, accrual, payroll transmission) shall be recorded in an audit log with user, timestamp, and before/after values. | Must |

## 6. Business Rules

| ID | Rule |
|----|------|
| BR-01 | Leave days are counted in working days only. |
| BR-02 | Sick leave > 2 consecutive working days requires a medical certificate. |
| BR-03 | Annual leave accrues monthly; balance cannot go below zero unless policy allows. |
| BR-04 | Unpaid leave has no balance limit by default but requires manager approval. |
| BR-05 | Approved unpaid leave results in a payroll deduction for the affected pay period. |
| BR-06 | Only approved leave reduces balances. |

## 7. User Stories and Acceptance Criteria

**US-01 – Apply for annual leave**
As an employee, I want to apply for annual leave so that I can take planned time off.
- Given I have 10 days of annual leave, when I request 3 working days, then the request is submitted as Pending and 3 days are shown as reserved.
- Given I have 2 days available, when I request 5 days, then the system blocks submission and shows the available balance.

**US-02 – Apply for sick leave with certificate**
As an employee, I want to record sick leave and upload a certificate when required.
- Given I request 3 working days of sick leave, when I submit without a certificate, then the request is flagged "Certificate Pending" and I am reminded to upload it.
- Given I request 2 working days of sick leave, when I submit, then no certificate is required.

**US-03 – Approve or reject leave**
As a manager, I want to approve or reject my team's leave requests.
- Given a pending request from my report, when I approve it, then the balance is deducted and the employee is notified.
- When I reject it without a comment, then the system requires a comment before saving.

**US-04 – View all balances**
As an HR administrator, I want to see every employee's leave balance so that I can monitor leave usage.
- Given I am HR, when I open the balances report, then I see all employees with Annual, Sick, and Unpaid figures and can filter and export.

**US-05 – Monthly accrual**
As an employee, I want my annual leave to accrue monthly so my balance is always current.
- Given an annual entitlement of 24 days, when the monthly accrual runs, then 2 days are added and the run is logged once.

**US-06 – Payroll deduction for unpaid leave**
As a payroll administrator, I want approved unpaid leave sent to payroll so salaries are adjusted correctly.
- Given 2 days of unpaid leave are approved before cutoff, when the payroll sync runs, then payroll receives a record of 2 days for that employee and period.
- Given that leave is later cancelled, then payroll receives a reversal record.

## 8. Non-Functional Requirements

| ID | Category | Requirement |
|----|----------|-------------|
| NFR-01 | Security | Role-based access control: employees see only their own data; managers see their team; HR sees all. |
| NFR-02 | Privacy | Medical certificates are sensitive health data; encrypt at rest and in transit, restrict access, and apply a retention policy compliant with applicable law (e.g., GDPR / local labour law). |
| NFR-03 | Performance | Leave pages load in < 2 seconds for 95% of requests; HR balance report for up to 10,000 employees returns in < 5 seconds. |
| NFR-04 | Availability | 99.5% uptime during business hours. |
| NFR-05 | Usability | Responsive web UI usable on desktop and mobile browsers; WCAG 2.1 AA compliance. |
| NFR-06 | Reliability | Accrual and payroll jobs are idempotent and retry safely. |
| NFR-07 | Auditability | Audit logs retained for at least 7 years (or per policy). |
| NFR-08 | Scalability | Support organisation growth to 2x current headcount without redesign. |

## 9. Data Requirements

Key entities:
- **Employee** – ID, name, department, manager ID, location, join date, employment status
- **LeaveType** – code (ANNUAL, SICK, UNPAID), paid flag, certificate threshold
- **LeaveRequest** – ID, employee ID, type, start/end date, working days, status, reason, approver, decision comment, timestamps
- **Attachment** – request ID, file reference, uploaded by, uploaded at
- **LeaveBalance** – employee ID, type, accrued, taken, reserved, adjusted, available
- **AccrualRun** – period, run date, status, employees processed
- **PayrollExport** – period, request ID, days, record type (deduction/reversal), status

## 10. Integrations

| System | Direction | Data | Notes |
|--------|-----------|------|-------|
| Payroll | HR Portal → Payroll | Approved unpaid leave, reversals | API vs. file export TBD |
| HRIS / Employee directory | → HR Portal | Employee, manager hierarchy, join/leave dates | Assumed existing |
| Email service | HR Portal → | Notifications | Existing SMTP/service |
| Holiday calendar | → HR Portal | Public holidays per location | Source TBD |

## 11. Assumptions
- The HR Portal already has user authentication and an employee/manager hierarchy.
- Each employee has exactly one direct manager for approvals.
- Leave is requested in full days.
- The payroll system can accept inbound data via API or file.
- Sick leave has an annual entitlement defined by HR policy.

## 12. Risks

| Risk | Impact | Mitigation |
|------|--------|------------|
| Payroll integration timing misses cutoff | Incorrect salaries | Cutoff-aware scheduling, reconciliation report, alerts |
| Mishandling of medical data | Legal/compliance exposure | Encryption, access control, retention policy |
| Accrual job runs twice | Inflated balances | Idempotent job design and run logging |
| Unclear policy rules across locations | Rework | Make policy parameters configurable |

## 13. Open Questions
1. What is the annual leave entitlement and is it the same for all employees/locations?
2. Can annual leave balances go negative (advance leave)?
3. What is the sick leave entitlement per year, and is sick leave paid?
4. Is the "more than 2 days" rule counted in working days or calendar days?
5. Is half-day leave required?
6. What is the carry-forward policy at year end?
7. Which payroll system is used, and does it support an API? What is the payroll cutoff?
8. Should unpaid leave affect annual leave accrual?
9. Is multi-level approval needed (e.g., for long leave)?
10. What happens to a sick leave request if the certificate is never provided (convert to unpaid?)

## 14. Traceability

| Source Statement | Requirements |
|------------------|--------------|
| Employees apply for leave (annual, sick, unpaid) | FR-01 – FR-09, US-01 |
| Managers approve or reject | FR-15 – FR-20, US-03 |
| HR can see everyone's balances | FR-21 – FR-26, US-04 |
| Sick leave > 2 days needs medical certificate | FR-10 – FR-14, BR-02, US-02 |
| Annual leave accrues monthly | FR-27 – FR-31, US-05 |
| Payroll integration for unpaid leave deductions | FR-32 – FR-37, US-06 |
