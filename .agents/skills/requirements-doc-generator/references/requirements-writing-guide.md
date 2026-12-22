# Requirements Writing Guide

## Contents
1. Writing a requirement statement
2. ID scheme
3. MoSCoW priorities
4. Acceptance criteria
5. NFR checklist with example targets
6. Handling gaps: assumptions and open questions
7. Final quality checklist

---

## 1. Writing a requirement statement

Use one of these patterns (based on EARS, the Easy Approach to Requirements Syntax):

| Pattern | Template | Example |
|---------|----------|---------|
| Ubiquitous | The system shall [response]. | The system shall store all timestamps in UTC. |
| Event-driven | When [trigger], the system shall [response]. | When a payment fails, the system shall email the customer within 5 minutes. |
| State-driven | While [state], the system shall [response]. | While a booking is pending approval, the system shall hold the slot for 24 hours. |
| Unwanted behaviour | If [condition], then the system shall [response]. | If three consecutive logins fail, then the system shall lock the account for 15 minutes. |
| Optional feature | Where [feature is enabled], the system shall [response]. | Where SSO is configured, the system shall redirect login to the identity provider. |

Each statement should be:
- **Atomic**: one behaviour. Split anything joined by "and" into separate requirements.
- **Testable**: there is a pass/fail check.
- **Unambiguous**: no "fast", "easy", "flexible", "appropriate", "etc.", "and/or", "support" without a definition.
- **Implementation-free**: say what, not how.

| Weak | Strong |
|------|--------|
| The system should be fast. | NFR: p95 API response time ≤ 500 ms at 200 concurrent users. |
| Users can manage their profile. | FR-PROF-01: The system shall allow a signed-in user to edit name, phone and profile photo. FR-PROF-02: … change password … |
| Support notifications. | FR-NOTIF-01: When a class is cancelled, the system shall send a push notification to all booked members within 2 minutes. |

## 2. ID scheme

- Goals `G-n`, user stories `US-nn`, functional `FR-<AREA>-nn`, non-functional `NFR-nn`, interfaces `INT-nn`, business rules `BR-nn`, assumptions `A-n`, risks `R-n`, questions `Q-n`.
- Area codes are short and meaningful: AUTH, PROF, BOOK, PAY, NOTIF, ADMIN, RPT, SRCH.
- IDs are never reused; once reviewed, a removed requirement is marked "Deleted" rather than renumbered.

## 3. MoSCoW priorities

- **Must**: the release fails without it (legal, safety, core value).
- **Should**: important but has a workaround; ships soon after if cut.
- **Could**: nice to have if time allows.
- **Won't (this release)**: agreed out of scope for now; list these under Out of Scope too.

A healthy draft has roughly 60% or less Must. If everything is Must, the priorities aren't helping anyone choose.

## 4. Acceptance criteria

Use Given / When / Then, with concrete values:

```
Given a member with an active membership and 0 bookings today
When they book the 18:00 Yoga class with free places
Then the booking is confirmed, the free-place count drops by 1, and a confirmation appears within 2 seconds
```

For each feature area include at least one happy path, one validation or error path, and one boundary case (limits, empty states, permissions).

## 5. NFR checklist with example targets

| Category | Example target |
|----------|----------------|
| Performance | p95 page load ≤ 2 s on 4G; p95 API ≤ 500 ms |
| Scalability | 10,000 registered users and 500 concurrent at launch; 5× growth without re-architecture |
| Availability | 99.5% monthly uptime (99.9% for payment or critical paths); RPO ≤ 1 h, RTO ≤ 4 h |
| Security | TLS 1.2+ in transit, AES-256 at rest, role-based access control, OWASP Top 10 mitigated, MFA for admins |
| Privacy and compliance | GDPR/CCPA data-subject rights; HIPAA / PCI DSS where the domain implies it; audit log retention 1 year |
| Accessibility | WCAG 2.1 AA |
| Usability | A new user completes the core task in ≤ 3 minutes without help |
| Compatibility | Latest 2 versions of Chrome, Safari, Edge, Firefox; iOS 16+, Android 10+ |
| Localization | Languages, time zones, currencies |
| Maintainability | Automated tests on critical paths; configuration without redeploy for business parameters |
| Observability | Centralized logs, error alerting within 5 minutes, business KPI dashboard |

Leave out a category only if it clearly doesn't apply; otherwise state the target and mark assumed values with an assumption ID.

## 6. Handling gaps: assumptions and open questions

- **Assumption**: you chose a reasonable default and the document depends on it. State it, its impact if wrong, and the requirements that reference it.
- **Open question**: the answer would materially change scope, cost, architecture or compliance and there is no safe default (for example "Will payments be taken in-app or at the front desk?"). Suggest who should answer it.
- Put the 3–5 most consequential open questions first.

## 7. Final quality checklist

- [ ] Every template section is present (write "Not applicable: reason" rather than deleting a section).
- [ ] Every user story has a priority and maps to at least one FR.
- [ ] Every FR has a unique ID, "shall" wording, a priority and a source (US, BR or A).
- [ ] Every Must and Should FR has Given/When/Then acceptance criteria, and each feature area has at least one error case.
- [ ] Every NFR has a measurable target.
- [ ] Every assumption is referenced by at least one requirement; every assumed value points to an assumption.
- [ ] Out of Scope and Open Questions are not empty unless they genuinely have nothing to say.
- [ ] No vague words without numbers; no implementation detail unless it was mandated.
- [ ] The traceability matrix covers every goal.
