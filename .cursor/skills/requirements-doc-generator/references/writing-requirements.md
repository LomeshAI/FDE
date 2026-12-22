# Writing Good Requirements

## Phrasing
- One requirement per statement: "The system shall …" (mandatory) or "The system should …" (desirable). Avoid "and/or" joining two behaviours.
- Patterns (EARS):
  - Ubiquitous: The system shall <response>.
  - Event-driven: When <trigger>, the system shall <response>.
  - State-driven: While <state>, the system shall <response>.
  - Unwanted behaviour: If <condition>, then the system shall <response>.
  - Optional feature: Where <feature is enabled>, the system shall <response>.
- Banned vague words, unless quantified: fast, quick, easy, user-friendly, intuitive, robust, secure, scalable, flexible, efficient, adequate, as appropriate, etc., TBD (use an Open Question instead).
- Each requirement should be: necessary, unambiguous, verifiable, feasible, traceable, and consistent with the others.

## Priority (MoSCoW)
- **Must**: the release fails without it; legal/compliance; explicitly demanded by the source.
- **Should**: important but there's a workaround.
- **Could**: nice-to-have.
- **Won't (this release)**: explicitly deferred; also list it under Out of Scope.
If the source gives no priority, infer one and add an assumption explaining why.

## User stories
- Format: As a <persona>, I want <capability>, so that <benefit>.
- INVEST: Independent, Negotiable, Valuable, Estimable, Small, Testable.
- Acceptance criteria in Given/When/Then; cover the happy path, at least one error/negative path for Must items, and boundaries (limits, empty states, permissions).

## Non-functional checklist (consider each)
| Category | Typical measurable form |
|---|---|
| Performance | p95 response time ≤ X ms at Y concurrent users |
| Scalability | Supports X records / Y transactions per day; growth Z%/yr |
| Availability & reliability | X% uptime monthly; RPO/RTO |
| Security | AuthN/AuthZ model, encryption in transit/at rest, OWASP ASVS level |
| Privacy & compliance | GDPR/HIPAA/PCI/SOC2 obligations, data retention, consent, audit log |
| Usability & accessibility | WCAG 2.1 AA; supported browsers/devices; localisation |
| Observability | Logging, metrics, alerting, audit trail |
| Maintainability & supportability | Config without redeploy, admin tooling, documentation |
| Interoperability | API standards, data formats, versioning |

If the source says nothing about a category that plausibly matters, add a proposed requirement marked "(proposed — confirm)" or an Open Question.

## Handling gaps and conflicts
- Missing number → propose a reasonable industry default, mark "(proposed — confirm)", add a Q-xxx.
- Inference → A-xxx assumption.
- Two sources disagree → Q-xxx quoting both, and use the more recent / more authoritative one provisionally (say which).
- Out-of-scope hints ("later", "phase 2", "nice to have") → Won't / Out of Scope.
