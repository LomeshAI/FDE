# Security Standards Reference

## Contents
1. Trust zones and boundaries
2. Data-flow diagrams (DFD) and flow labels
3. STRIDE per element
4. Risk rating
5. NIST CSF 2.0: functions and categories
6. OWASP ASVS 5.0: chapters and levels
7. OWASP Top 10 for LLM Applications (2025)
8. Control library (starting points)
9. Domain overlays
10. ID scheme
11. Final checklist

---

## 1. Trust zones and boundaries

A **trust zone** is a set of components that share the same level of trust and the same controls. A **trust boundary** (TB-nn) is any line where data or control passes between zones; that is where attacks happen and where controls must sit.

Default zones (use the `zone` value on diagram groups so the colour shows trust level):

| Zone | `zone` value | Typical members | Default stance |
|------|--------------|-----------------|----------------|
| Z-01 Untrusted | `untrusted` | Internet users, uploaded files, any content the system did not create (including documents an LLM reads) | Authenticate, validate, never execute |
| Z-02 Third party | `third-party` | SaaS and APIs the system calls (LLM provider, payment provider, email) | Contract + TLS + scoped credentials; treat responses as untrusted input |
| Z-03 Edge / DMZ | `edge` | Load balancers, WAF, API gateway, ingress | Terminate TLS, rate-limit, filter, no business data at rest |
| Z-04 Application | `app` | Services and workers the team builds and runs | Least privilege, service identity, input validation at each entry point |
| Z-05 Restricted data | `data` | Databases, object stores, queues holding classified data | Private network only, encryption at rest, access through owning service |
| Z-06 Management | `mgmt` | CI/CD, secrets manager, KMS, logging, admin consoles | Strong workforce identity, MFA, separate roles, audit everything |

Adapt the set to the system (a CLI on a workstation may have only Untrusted, Workstation, Third party), but keep each zone's stance explicit. Place **every** HLSA component in exactly one zone, because an unplaced component is an unreviewed one.

## 2. Data-flow diagrams (DFD) and flow labels

DFD elements map to diagram node types:

| DFD element | Node type | Notes |
|-------------|-----------|-------|
| External entity (person or system outside your control) | `person` or `external` | |
| Process | `service`, `app` or `ai` | One per HLSA component or tightly coupled group |
| Data store | `datastore` or `queue` | Show classification in `tech`, e.g. "Confidential, SSE-KMS" |
| Data flow | edge | Label: `F-nn <protocol>: <data> [<classification>]` |
| Trust boundary | group with `zone` | Nest groups for sub-boundaries (VPC → subnet) |

Every edge that crosses a trust boundary gets an ID `F-nn` at the start of its label, because the threat table refers to flows by ID. Edges inside one zone may stay unlabeled with an ID. Set `"dfd": true` on the DFD page so `check_security_doc.py` can verify every crossing flow is analysed.

## 3. STRIDE per element

Analyse each element and each boundary-crossing flow for the threat categories that apply to its type (Microsoft STRIDE-per-element):

| Element | S Spoofing | T Tampering | R Repudiation | I Information disclosure | D Denial of service | E Elevation of privilege |
|---------|:-:|:-:|:-:|:-:|:-:|:-:|
| External entity | ✓ | | ✓ | | | |
| Process | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Data store | | ✓ | ✓ (if it holds logs) | ✓ | ✓ | |
| Data flow | | ✓ | | ✓ | ✓ | |

Write threats as concrete scenarios in this system ("caller reuses a leaked API key to submit invoices"), not category definitions. Skip categories that genuinely do not apply, and say why in one phrase if a reviewer might expect them.

## 4. Risk rating

Rate each threat before and after controls on a 3 × 3 matrix, so priorities are comparable:

| Likelihood \ Impact | Low | Medium | High |
|---------------------|-----|--------|------|
| **High** | Medium | High | Critical |
| **Medium** | Low | Medium | High |
| **Low** | Low | Low | Medium |

- Likelihood: how easy and how attractive the attack is, given exposure (internet-facing raises it; MFA, private network lower it).
- Impact: worst credible harm to confidentiality, integrity, availability, money or compliance.
- Residual risk: the rating after the listed controls. Anything still High or Critical goes to residual risks with an owner.

## 5. NIST CSF 2.0: functions and categories

Map each control to one primary category (cite the code, e.g. `PR.AA`). The CSF 2.0 core (February 2024) has six functions and 22 categories:

| Function | Category code | Category |
|----------|---------------|----------|
| Govern (GV) | GV.OC | Organizational Context |
| | GV.RM | Risk Management Strategy |
| | GV.RR | Roles, Responsibilities, and Authorities |
| | GV.PO | Policy |
| | GV.OV | Oversight |
| | GV.SC | Cybersecurity Supply Chain Risk Management |
| Identify (ID) | ID.AM | Asset Management |
| | ID.RA | Risk Assessment |
| | ID.IM | Improvement |
| Protect (PR) | PR.AA | Identity Management, Authentication, and Access Control |
| | PR.AT | Awareness and Training |
| | PR.DS | Data Security |
| | PR.PS | Platform Security |
| | PR.IR | Technology Infrastructure Resilience |
| Detect (DE) | DE.CM | Continuous Monitoring |
| | DE.AE | Adverse Event Analysis |
| Respond (RS) | RS.MA | Incident Management |
| | RS.AN | Incident Analysis |
| | RS.CO | Incident Response Reporting and Communication |
| | RS.MI | Incident Mitigation |
| Recover (RC) | RC.RP | Incident Recovery Plan Execution |
| | RC.CO | Incident Recovery Communication |

The coverage summary should show every function. An architecture with only PR controls has no way to notice or recover from an incident; if a function is out of the system's hands (for example GV owned by the organisation), say who owns it.

## 6. OWASP ASVS 5.0: chapters and levels

Map application controls to an ASVS chapter (e.g. `ASVS V6`), and state the target level for the system:

- **L1**: minimum for all software; **L2**: applications handling sensitive or business-critical data (the usual default for business systems); **L3**: high-value systems (critical infrastructure, large financial or health data).

| Chapter | Title |
|---------|-------|
| V1 | Encoding and Sanitization |
| V2 | Validation and Business Logic |
| V3 | Web Frontend Security |
| V4 | API and Web Service |
| V5 | File Handling |
| V6 | Authentication |
| V7 | Session Management |
| V8 | Authorization |
| V9 | Self-contained Tokens |
| V10 | OAuth and OIDC |
| V11 | Cryptography |
| V12 | Secure Communication |
| V13 | Configuration |
| V14 | Data Protection |
| V15 | Secure Coding and Architecture |
| V16 | Security Logging and Error Handling |
| V17 | WebRTC |

Cite chapters, not individual requirement numbers, unless the user's organisation tracks requirement-level compliance: requirement numbering changes between ASVS versions. If the organisation still uses ASVS 4.0.3, say so in the document and map to its chapters instead (V1 Architecture, V2 Authentication, V3 Session, V4 Access Control, V5 Validation, V6 Stored Cryptography, V7 Error Handling and Logging, V8 Data Protection, V9 Communication, V10 Malicious Code, V11 Business Logic, V12 Files and Resources, V13 API, V14 Configuration). Controls with no application aspect (network, backup) may say "n/a (infrastructure)" in the ASVS column; the checker accepts a row as mapped only if some `Vn` chapter is cited, so give the closest chapter (often V13 Configuration or V12 Secure Communication).

## 7. OWASP Top 10 for LLM Applications (2025)

Use this whenever the system sends data to or acts on output from an LLM. Address all ten: say how each applies and which controls handle it, or why it does not apply.

| ID | Risk | Typical architectural controls |
|----|------|-------------------------------|
| LLM01 | Prompt Injection | Treat all document and tool content as data; separate system instructions; constrain output to a strict schema; decisions made by deterministic code, not model text; human approval for actions |
| LLM02 | Sensitive Information Disclosure | Minimise data sent; provider data terms (retention, training use); redact logs; no secrets in prompts |
| LLM03 | Supply Chain | Pin SDK and model versions; vetted providers; dependency scanning; model change goes through evaluation |
| LLM04 | Data and Model Poisoning | Relevant mainly with fine-tuning or RAG; control sources of training and retrieval data; golden-set regression tests |
| LLM05 | Improper Output Handling | Validate output (schema + business rules) before use; never execute or render model output unescaped |
| LLM06 | Excessive Agency | Minimal tools, read separated from write, scoped credentials, approval for side effects, call caps |
| LLM07 | System Prompt Leakage | No secrets or authorisation logic in the system prompt; assume it can be extracted |
| LLM08 | Vector and Embedding Weaknesses | Only with RAG: per-tenant indexes, access control on retrieval, source validation |
| LLM09 | Misinformation | Ground truth evaluation, confidence routing, human review for consequential outputs |
| LLM10 | Unbounded Consumption | Input size limits, `max_tokens`, retry caps, rate limits, spend limits and cost alerts |

## 8. Control library (starting points)

Pick, adapt and name controls for the system; don't paste the whole list. Each control in the catalogue needs: what it does, type (Preventive / Detective / Corrective), the component that implements it, NIST CSF category, ASVS chapter, phase, and how it is verified.

| Area | Common controls | CSF | ASVS |
|------|-----------------|-----|------|
| Workforce identity | SSO via org IdP (OIDC/SAML), MFA, role-based access, joiner-mover-leaver | PR.AA | V6, V8, V10 |
| Service-to-service | Workload identity (IAM roles), mTLS or signed tokens, no shared static keys | PR.AA | V9, V12 |
| API clients | Per-client API keys or OAuth client credentials, hashed at rest, rotation, constant-time compare | PR.AA | V4, V6 |
| Input handling | Allow-list validation, file type by content, size limits, malware scanning for uploads | PR.DS, PR.PS | V2, V5 |
| Secrets | Secrets manager, no secrets in code/config/logs, rotation, secret scanning in CI | PR.AA, PR.DS | V13, V11 |
| Encryption | TLS 1.2+ in transit, encryption at rest with managed keys, key rotation | PR.DS | V11, V12 |
| Data minimisation | Collect and retain only what is needed; retention deletion jobs | PR.DS, ID.AM | V14 |
| Platform hardening | Minimal base images, patching, IaC with policy checks, no public endpoints by default | PR.PS | V13 |
| Network | Private subnets, security groups, egress allow-list, WAF at edge | PR.IR, PR.PS | V12, V13 |
| Resilience | Multi-AZ, backups, restore tests, rate limiting | PR.IR, RC.RP | V13 |
| Logging | Structured security events, no sensitive data in logs, central retention, tamper resistance | DE.CM, PR.PS | V16 |
| Detection | Alerts on auth failures, anomalies, spend; dependency and image scanning | DE.CM, DE.AE, ID.RA | V15, V16 |
| Response | Runbooks, key revocation procedure, contact tree, post-incident review | RS.MA, RS.MI, RS.CO | n/a: cite V16 for evidence |
| Supply chain | Pinned dependencies, SBOM, vendor assessment and contracts | GV.SC, ID.RA | V15 |

## 9. Domain overlays

| Domain signal | Add to the document |
|---------------|---------------------|
| Health data (HIPAA) | BAA with every vendor touching PHI including the LLM provider; access audit log; 6-year audit retention; minimum necessary |
| Card payments (PCI DSS) | Card data only in provider-hosted fields; SAQ scope statement; webhook signature verification |
| EU personal data (GDPR) | Lawful basis, DPA with processors, data residency, subject rights flows, retention |
| Financial records (SOX-style controls) | Immutable audit trail, segregation of duties, change control on rules and prompts |

## 10. ID scheme

Reuse input IDs verbatim: requirement IDs (FR-, NFR-, INT-, BR-, A-, R-, Q-) and HLSA IDs (C-nn components, ADR-nn, TR-n, DQ-n). New IDs in this document:

| Prefix | Meaning |
|--------|---------|
| AS-nn | Asset (data or capability worth protecting) |
| Z-nn | Trust zone |
| TB-nn | Trust boundary |
| F-nn | Data flow crossing a trust boundary |
| T-nn | Threat |
| SC-nn | Security control |
| SDR-nn | Security design decision |
| RR-nn | Residual risk |
| SQ-nn | Open security question |
| S-nn | Diagram page in the security `.drawio` file |

## 11. Final checklist

- [ ] Every HLSA component is in exactly one trust zone (section 5 table).
- [ ] Every boundary-crossing flow on the DFD has an F-nn label and at least one threat row, or a stated reason none applies.
- [ ] Every threat has a pre-control rating, at least one SC-nn control and a residual rating.
- [ ] Every control maps to a NIST CSF 2.0 category and an ASVS chapter, names its component and its verification.
- [ ] All six CSF functions appear in the coverage summary, with an owner for any outside the system.
- [ ] Every Security / Privacy NFR and every compliance obligation is traced to controls.
- [ ] If an LLM is involved, LLM01–LLM10 are each addressed.
- [ ] High or Critical residual risks have an owner and a decision needed.
- [ ] Diagrams generated without errors; one Mermaid block per page embedded under its reference.
- [ ] `check_security_doc.py` passes.
- [ ] No exploit code, attack tooling or step-by-step attack instructions.
