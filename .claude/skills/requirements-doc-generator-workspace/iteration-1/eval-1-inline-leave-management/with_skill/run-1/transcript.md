# Transcript – requirements-doc-generator (with_skill) – inline-leave-management

## Task
"We need a leave management feature in our HR portal. Employees apply for leave (annual, sick, unpaid), managers approve or reject, HR can see everyone's balances. Sick leave over 2 days needs a medical certificate upload. Annual leave accrues monthly. Should integrate with payroll for unpaid leave deductions. Can you write up a proper requirements doc for this?"

Working directory: requirements-doc-generator-workspace/iteration-1/inline-leave-management/with_skill/project

## Steps
1. Listed skill files and read `SKILL.md` (Role / Objective / Instruction / Data & Notes).
2. Read `assets/requirements_template.md`, `references/writing-requirements.md` and `scripts/validate_requirements_doc.py`. Did not read `references/atlassian-sources.md` because the source was not JIRA/Confluence.
3. Identified the source per section 3.1: no JIRA key, Confluence link or file path; the description is inline in the prompt, so I used the prompt text (precedence 4). Atlassian MCP not needed.
4. Analysis (3.2): actors = Employee, Manager, HR, Payroll; leave types = Annual/Sick/Unpaid; rules = manager approval, sick > 2 days needs certificate, monthly annual accrual, unpaid → payroll deduction; integrations = payroll; gaps = accrual amount, working vs calendar days, late certificate upload, carry-over, sick/unpaid caps, negative balances, payroll system/interface/cut-off, holidays, delegation, retention, volumes.
5. Created `requirements/input/` and `requirements/output/` (input left empty; not used).
6. Wrote `requirements/output/hr-portal-leave-management-requirements.md` following the 16-section template: 38 FRs in 7 feature groups, 11 user stories with Given/When/Then ACs (negative paths for Must items), 16 NFRs covering all checklist categories, 9 business rules, data model, integrations, 10 assumptions, 6 risks, 18 open questions, full traceability matrix, and source references that map each source sentence to requirements. Unstated numbers are marked "(proposed — confirm)".
7. Ran `python .../scripts/validate_requirements_doc.py requirements/output/hr-portal-leave-management-requirements.md`
   Output:
   ```
   Summary: 38 FR, 16 NFR, 11 user stories, 101 table IDs
   VALID
   ```
   Exit code 0, no errors or warnings, so no fixes were needed.
8. Copied the document to `with_skill/outputs/hr-portal-leave-management-requirements.md`.

## Final reply to user
I wrote the requirements document and saved it to `requirements/output/hr-portal-leave-management-requirements.md`. It passes the validator.

**Summary**
- Source: your description in the prompt (no JIRA, Confluence or input files).
- **38 functional requirements** in 7 areas: leave application, sick leave and medical certificates, approval workflow, balances and accrual, HR visibility, payroll integration, and audit.
- **11 user stories** with Given/When/Then acceptance criteria, including error cases.
- **16 non-functional requirements** covering performance, security, privacy of health data, accessibility, monitoring and the payroll interface format.
- Also included: 9 business rules, a data model, 10 assumptions, 6 risks, 18 open questions and a traceability matrix.
- Where your description gave no number, I proposed one and marked it "(proposed — confirm)".

**Questions I most need you to answer**
1. **Q-001:** How many days of annual leave accrue each month? Does it vary by grade, tenure or location?
2. **Q-002 / Q-003:** Does "over 2 days" mean working days or calendar days? Can the medical certificate be uploaded after the sick leave is submitted? The draft assumes working days and requires the certificate before submission.
3. **Q-014:** Which payroll system do you use, how does it take data in (API, file or batch), and what are the payroll cut-off dates?
4. **Q-004 / Q-005 / Q-007:** What is the carry-over rule for unused annual leave? Are there limits on sick or unpaid leave? Can an annual leave balance go negative?
5. **Q-009:** How long must medical certificates be kept, and which data protection rules apply?
