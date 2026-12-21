# PRD: Prior-Authorization Review Assistant

| Field | Value |
|---|---|
| Document status | Draft |
| Version | 0.1 |
| Date | 2026-12-18 |
| Author | Prepared by Claude for the requester |
| Sources | `Prompt_and_Context_Engineering.pdf` (FDE Session 3): p. 16 (case study, primary use case); p. 15 (self-check scenarios, applied as quality and operating requirements); pp. 3–6, 8–10, 12–13 (supporting design guidance) |

> **Source shorthand:** `S3 p.16` = page 16 of the Session 3 deck; other pages are cited the same way. `inferred` = added from professional judgement and not stated in the source. The source calls the client "illustrative", so client-specific facts (payer names, volumes, SLAs) are not given and appear as open questions.

## 1. Overview
The Prior-Authorization (PA) Review Assistant helps clinical reviewers at a US healthcare client decide PA requests faster and more consistently. For each request it reads the relevant payer policy and the patient's records, extracts verbatim quotes as evidence, and produces a recommendation that cites those quotes. A clinician must sign off on every recommendation. Prompts are versioned and tested like regulated code, and the prompt version is logged against every decision so each one can be audited (S3 p.16).

## 2. Problem Statement
PA review today means reading long payer-policy documents alongside patient records for each request. Decisions are inconsistent between reviewers, the review takes a lot of time, and the work is subject to audit rules (S3 p.16). An AI assistant can speed this up, but only if every recommendation is traceable to evidence, the system stays reliable over long documents and long case threads, and prompt changes are controlled. The page 15 scenarios show what goes wrong in production without these practices: outputs drift after an untracked prompt edit, mid-document clauses get missed, long sessions forget earlier decisions, and outputs copy the few-shot examples (S3 p.15).

## 3. Goals and Success Metrics
| Goal | Metric | Target | Source |
|---|---|---|---|
| Reduce reviewer effort | Median clinician review time per PA request, compared with a pre-launch baseline | 60% reduction | S3 p.16 (outcome of the illustrative case; baseline must be measured) |
| Improve decision consistency | Agreement between assistant recommendation and final clinician decision on the regression eval set | ≥ 90% (target inferred; source states only "↑ consistency") | S3 p.16, inferred |
| Full auditability | Decisions with a logged prompt version, model ID and cited quotes | 100% | S3 p.16 |
| Evidence-backed output | Recommendations where every cited quote is found verbatim in a source document | 100% | S3 p.16, p.9 |
| Safe changes | Prompt releases that passed the regression eval gate and a named reviewer's approval | 100% | S3 p.10, p.15 |

### Non-Goals
- Issuing final PA approvals or denials without a clinician. The assistant recommends and the clinician decides (S3 p.16).
- Submitting decisions to payers or sending patient or provider notices (inferred).
- Building or maintaining the payer-policy library or EHR integrations themselves (inferred; the assistant consumes them).
- Clinical diagnosis or treatment advice.

## 4. Stakeholders and Personas
| Persona / Stakeholder | Description | Key needs |
|---|---|---|
| Clinical reviewer (nurse / physician) | Reviews PA requests and signs off decisions | Concise recommendation, cited quotes, easy disagreement and override |
| Prompt owner (FDE / ML engineer) | Owns one prompt in the registry (S3 p.10) | Versioning, eval results, staged rollout, rollback |
| Prompt reviewer / approver | Named person who approves prompt releases (S3 p.10) | Eval report and diff before approving |
| Compliance / audit officer | Ensures decisions meet audit rules (S3 p.16) | Complete trail: inputs, quotes, prompt version, model, sign-off |
| UM / operations manager | Manages review throughput | Review time and consistency metrics |

## 5. Scope
### In Scope
- Ingesting a PA request with its payer-policy PDFs and patient records (S3 p.16).
- An orchestrator with a templated system prompt and few-shot cases, and compaction for long case threads (S3 p.16).
- A policy subagent that does quote-first extraction from cached policy documents (S3 p.16).
- A records subagent that does quote-first extraction per patient-record document (S3 p.16).
- A decision step that uses extended thinking only for borderline cases (S3 p.16).
- A recommendation with cited quotes, routed for clinician sign-off (S3 p.16).
- A prompt registry: Git versions, regression tests, an approval gate, and the version logged per decision (S3 p.16).
- Operating safeguards from the page 15 scenarios: change control, a thinking on/off policy, long-document handling, session-memory hygiene and example diversity (S3 p.15).

### Out of Scope
- Fully automated decisions without sign-off (regulatory and safety reasons).
- Payer-portal submission and status tracking (inferred).
- Retrieval across the whole policy corpus. The policies for each request are assumed to be supplied with it (open question 2).

## 6. User Stories and Acceptance Criteria

**US-001: Receive a cited recommendation for a PA request** (Must · S3 p.16)
As a clinical reviewer, I want a recommendation backed by quotes from the policy and the patient record so that I can confirm the decision without reading every page.
- *Given* a PA request with its payer policy and patient records, *when* the assistant finishes, *then* I see a recommendation (approve, deny or more information needed) and each criterion with its supporting policy quote and record quote, each citing document and section or page.
- *Given* a policy criterion with no matching evidence in the records, *when* the recommendation is produced, *then* the criterion is shown as "not evidenced", and the assistant does not recommend approval on the strength of that criterion.

**US-002: Sign off or override every recommendation** (Must · S3 p.16)
As a clinical reviewer, I want to accept, change or reject the recommendation, with a reason, so that the final decision is always a clinician's.
- *Given* a recommendation, *when* I accept or override it, *then* my decision, my identity, the timestamp and any override reason are stored with the case.
- *Given* a recommendation with no sign-off, *when* anyone tries to finalise the case, *then* finalisation is blocked.

**US-003: Accurate reading of long payer policies** (Must · S3 p.16, p.15 #3, p.9)
As a clinical reviewer, I want criteria buried in the middle of long policies found reliably so that recommendations don't miss clauses.
- *Given* a long policy document, *when* the policy subagent runs, *then* the document is placed before the question, relevant quotes are extracted before any conclusion, and documents beyond the configured size are chunked by section and merged (map-reduce).
- *Given* an eval case whose deciding clause is in the middle of a 200-page-plus policy, *when* the regression suite runs, *then* that clause is cited in the output.

**US-004: Evidence from each patient record** (Must · S3 p.16)
As a clinical reviewer, I want each patient record examined separately so that evidence isn't mixed up between documents.
- *Given* multiple patient-record documents, *when* the records subagent runs, *then* each document is processed in its own context, and each quote is tagged with its source document.
- *Given* two records that conflict (for example, different dates for a prior therapy), *when* results are merged, *then* both quotes are shown and the conflict is flagged for the reviewer.

**US-005: Use extra reasoning only on borderline cases** (Must · S3 p.16, p.15 #2, p.5)
As an operations manager, I want extended thinking used only where it improves accuracy so that clear cases stay fast and cheap.
- *Given* a case where all criteria are clearly met or clearly unmet, *when* the decision step runs, *then* extended thinking is not enabled.
- *Given* a borderline case (as defined by the borderline rules, open question 3), *when* the decision step runs, *then* extended thinking is enabled with a configured budget, and its use is logged.

**US-006: Continue a long case thread without forgetting decisions** (Must · S3 p.16, p.15 #4, p.8)
As a clinical reviewer working a case over several days, I want earlier findings and decisions kept so that the assistant stays fast and consistent.
- *Given* a case thread approaching the configured context threshold, *when* the next turn runs, *then* older turns are compacted into a summary, recent turns are kept verbatim, and bulky tool results are pruned.
- *Given* a decision recorded on day 1 (for example, "step therapy criterion met"), *when* the case resumes on day 3, *then* the decision is reloaded from case memory and is not re-asked or contradicted.

**US-007: Release prompt changes safely** (Must · S3 p.16, p.15 #1, p.10)
As a prompt owner, I want every prompt change versioned, tested and approved so that quality never drops silently.
- *Given* a prompt change in a pull request, *when* the regression eval set runs, *then* the results are attached, and merge is blocked below the threshold or without a named approver.
- *Given* a release that degrades quality in production, *when* rollback is triggered, *then* the last good version is redeployed, and later decisions log that version.

**US-008: Audit any past decision** (Must · S3 p.16)
As a compliance officer, I want to reconstruct how any decision was made so that we meet audit rules.
- *Given* a decided case, *when* I open its audit record, *then* I see the input document identifiers, cited quotes, prompt version, model ID, whether extended thinking was used, the recommendation, and the clinician sign-off.
- *Given* a case decided before a prompt rollback, *when* I audit it, *then* the version shown is the one live at decision time.

**US-009: Few-shot examples that teach judgement, not wording** (Should · S3 p.15 #5, p.4)
As a prompt owner, I want the few-shot cases to be diverse so that outputs don't copy example wording or values.
- *Given* the few-shot set, *when* it is reviewed, *then* it contains 3–5 varied examples covering approve, deny and need-more-information outcomes, each marked as illustrative.
- *Given* the regression suite, *when* it runs, *then* a check flags outputs that reproduce example-specific text (names, values, phrasing).

## 7. Functional Requirements
| ID | Requirement | Priority | Related story | Source |
|---|---|---|---|---|
| FR-001 | The system shall accept a PA request together with one or more payer-policy PDFs and one or more patient-record documents. | Must | US-001 | S3 p.16 |
| FR-002 | The orchestrator shall build each request from a versioned system-prompt template (role, coverage rules, output schema, citation format, escalation triggers), with variables filled at runtime. | Must | US-001, US-007 | S3 p.16, p.4, p.14 |
| FR-003 | The orchestrator shall include a few-shot set of 3–5 diverse, labelled cases in `<example>` tags, kept separate from document data. | Must | US-009 | S3 p.16, p.4 |
| FR-004 | The orchestrator shall delegate policy analysis and patient-records analysis to separate subagents, each running in a fresh context and returning only its structured findings. | Must | US-003, US-004 | S3 p.16, p.8 |
| FR-005 | The policy subagent shall place the policy document before the question, wrapped in `<document>` tags with `<source>` metadata. | Must | US-003 | S3 p.9 |
| FR-006 | The policy subagent shall extract verbatim quotes for each coverage criterion before stating whether the criterion applies. | Must | US-003 | S3 p.16, p.9 |
| FR-007 | The system shall mark payer-policy document blocks for prompt caching so they can be reused across requests and follow-ups. | Must | US-003 | S3 p.16, p.9 |
| FR-008 | The system shall split documents beyond a configured size into section-level chunks, extract quotes per chunk, and merge results, removing duplicates and flagging conflicts. | Must | US-003 | S3 p.15 #3, p.9 |
| FR-009 | The records subagent shall run quote-first extraction separately for each patient-record document and tag each quote with its source document and location. | Must | US-004 | S3 p.16 |
| FR-010 | The system shall flag conflicting evidence between records, or between policy chunks, to the reviewer rather than resolving it silently. | Must | US-004 | S3 p.9, inferred |
| FR-011 | The decision step shall classify each case as clear or borderline using configured rules, and enable extended thinking only for borderline cases. | Must | US-005 | S3 p.16, p.15 #2 |
| FR-012 | The decision step shall produce structured output: recommendation (approve / deny / more information needed), per-criterion status (met / unmet / not evidenced), cited quote IDs and a short rationale. | Must | US-001 | S3 p.16, p.7 |
| FR-013 | The system shall verify that every cited quote appears verbatim in its source document, and shall flag the case for the reviewer if any quote fails. | Must | US-001 | inferred from S3 p.16 "auditable evidence" |
| FR-014 | The system shall never recommend approval for a criterion with no evidence; such criteria shall be reported as "not evidenced". | Must | US-001 | inferred |
| FR-015 | The system shall route every recommendation to a clinician queue and block case finalisation until a clinician signs off. | Must | US-002 | S3 p.16 |
| FR-016 | The system shall record the clinician's decision, identity, timestamp and override reason when it differs from the recommendation. | Must | US-002 | S3 p.16, inferred |
| FR-017 | For case threads exceeding a configured token threshold, the orchestrator shall compact older turns into a summary and keep the most recent N turns verbatim. | Must | US-006 | S3 p.16, p.8 |
| FR-018 | The system shall prune bulky, single-use tool results from case history once their findings are recorded. | Should | US-006 | S3 p.15 #4, p.8 |
| FR-019 | The system shall persist key case decisions and findings in a case memory store outside the context window and reload them when the case resumes. | Must | US-006 | S3 p.15 #4, p.8 |
| FR-020 | All prompts, few-shot sets and eval sets shall be stored in a Git prompt registry with one named owner per prompt, a CHANGELOG and semantic versioning (MAJOR = schema, MINOR = behaviour, PATCH = wording). | Must | US-007 | S3 p.16, p.10 |
| FR-021 | A prompt change shall not merge unless it passes the regression eval set at or above the configured threshold and a named reviewer approves it. | Must | US-007 | S3 p.16, p.10, p.15 #1 |
| FR-022 | The system shall support staged rollout of a prompt version (5% → 50% → 100%) and one-step rollback to the last good tagged version. | Should | US-007 | S3 p.10 |
| FR-023 | The system shall log, for every decision, the prompt version, model ID, input document identifiers, cited quotes, extended-thinking use, token usage, recommendation and clinician sign-off. | Must | US-008 | S3 p.16, p.10 |
| FR-024 | The regression eval set shall include mid-document-clause cases, borderline cases, multi-day thread cases, conflicting-record cases and example-copying checks. | Must | US-003, US-005, US-006, US-009 | S3 p.15, p.14 |

## 8. Non-Functional Requirements
| ID | Category | Requirement (measurable) | Priority | Source |
|---|---|---|---|---|
| NFR-001 | Compliance | All patient data is handled under HIPAA, including a BAA with every service provider that processes PHI. | Must | inferred (US healthcare context, S3 p.16) |
| NFR-002 | Security | PHI encrypted in transit (TLS 1.2+) and at rest (AES-256); access role-based and logged. | Must | inferred |
| NFR-003 | Auditability | 100% of decisions have a complete, immutable audit record (FR-023), retained for the regulatory period (open question 6). | Must | S3 p.16 |
| NFR-004 | Quality | Regression eval pass rate ≥ the approved threshold (proposed 95%) before any prompt release. | Must | S3 p.10 (threshold inferred) |
| NFR-005 | Quality | 0 fabricated quotes: every cited quote matches source text verbatim. | Must | inferred from S3 p.16 |
| NFR-006 | Performance | 95th-percentile time from complete submission to recommendation ≤ 3 minutes for non-borderline cases and ≤ 6 minutes for borderline ones. | Should | inferred |
| NFR-007 | Cost | Extended-thinking tokens limited by a configured budget and used on ≤ the measured share of borderline cases; cost per case reported monthly. | Should | S3 p.5, p.11, p.16 |
| NFR-008 | Context efficiency | Cached policy documents served from cache on repeat use (cache reads cost about 10% of base input), with the cache-hit rate monitored. | Should | S3 p.9 |
| NFR-009 | Availability | 99.5% monthly availability during the client's review hours. | Should | inferred |
| NFR-010 | Accessibility | Reviewer UI conforms to WCAG 2.1 AA. | Should | inferred |
| NFR-011 | Change safety | 100% of production responses log a prompt version that exists in the registry; no untracked prompt edits. | Must | S3 p.12, p.15 #1 |

## 9. User / System Flow
```mermaid
flowchart TD
    A[PA request + payer policy PDFs + patient records] --> O[Orchestrator: templated system prompt + few-shot cases]
    O --> P[Policy subagent: cached doc, doc first, quote-first, chunk + map-reduce if long]
    O --> R[Records subagent: quote-first per document]
    P --> M[Merge evidence, flag conflicts, verify quotes]
    R --> M
    M --> B{Borderline case?}
    B -- No --> D1[Decision step, no extended thinking]
    B -- Yes --> D2[Decision step with extended thinking]
    D1 --> REC[Recommendation with cited quotes]
    D2 --> REC
    REC --> C{Clinician sign-off}
    C -- Accept / Override with reason --> F[Final decision + audit record with prompt version + model ID]
    O -. long thread .-> K[Compaction + pruning; decisions saved to case memory]
    K -. resume .-> O
```

Prompt release flow (S3 p.10): Draft (branch / PR) → Test against the eval set → Owner approves → Staged rollout → Monitor quality and cost → Rollback to the last good tag on regression.

## 10. Data and Integrations
| Entity / System | Description | Direction / Notes |
|---|---|---|
| PA request | Requested service or medication, patient and provider identifiers, payer | Read; intake channel TBD (open question 1) |
| Payer policy PDFs | Medical-necessity and coverage criteria; long documents | Read; cached per policy version |
| Patient records | Clinical notes, labs, prior therapies (PHI) | Read; source system TBD (open question 1) |
| Claude Messages API | Orchestrator, subagents, decision step | Outbound; prompt caching, extended thinking |
| Prompt registry (Git) | System prompts, few-shot sets, eval sets, CHANGELOG | Read at runtime by version tag; write through pull requests |
| Case memory store | Persisted decisions and findings per case | Read/write |
| Clinician review queue | Recommendations awaiting sign-off | Write recommendation; read decision |
| Audit log | Immutable decision records (FR-023) | Append-only |

## 11. Business Rules
- **BR-001**: The assistant recommends; only a clinician makes the final decision (S3 p.16).
- **BR-002**: Every recommendation must cite verbatim quotes from the source documents; recommendations without evidence are invalid (S3 p.16).
- **BR-003**: A criterion with no evidence is "not evidenced", never "met" (inferred).
- **BR-004**: A deny recommendation is always presented to a physician-level reviewer (inferred from US utilisation-management practice; confirm in open question 4).
- **BR-005**: Extended thinking is used only for cases the borderline rules mark as borderline (S3 p.16).
- **BR-006**: No prompt reaches production without passing the eval gate and a named reviewer's approval (S3 p.10).
- **BR-007**: The prompt version and model ID are logged with every decision (S3 p.16, p.10).
- **BR-008**: When sources conflict, the conflict is shown to the reviewer, not resolved silently (S3 p.9, inferred).

## 12. Assumptions
- MoSCoW priorities were inferred: every component in the p.16 architecture and every p.15 fix is *Must*; operational refinements (staged rollout, pruning) are *Should*.
- The recommendation has three outcomes (approve / deny / more information needed). The source says only "recommendation".
- The policies relevant to each request are supplied with it, so no corpus-wide retrieval is needed.
- The 60% review-time reduction is the outcome of the illustrative case study; it is used as the target, measured against a baseline the client establishes.
- The p.15 scenarios are treated as failure modes this system must guard against, not as a separate use case.
- Model choice (tier and IDs) is left to configuration and eval results.

## 13. Dependencies and Constraints
- Access to payer-policy documents and patient records through client systems (EHR / document management) under a HIPAA-compliant arrangement.
- Claude API with prompt caching and extended thinking; context-window limits (200K typical, 1M on select models; S3 p.6) govern chunk sizes.
- A labelled regression eval set of past PA cases with final clinician decisions, including borderline and long-document cases.
- Named prompt owners and approvers before launch.
- Client audit and record-retention rules (S3 p.16).

## 14. Risks
| Risk | Impact | Likelihood | Mitigation |
|---|---|---|---|
| Incorrect deny recommendation harms patient care | High | Med | Mandatory clinician sign-off (BR-001); physician review of denials (BR-004) |
| Mid-document policy clause missed ("lost in the middle") | High | Med | Doc first, quote-first, chunk + map-reduce; dedicated eval cases (FR-024) |
| Fabricated or paraphrased quote presented as evidence | High | Low | Verbatim quote verification (FR-013) |
| Silent prompt edit degrades decisions | High | Med | Git registry, eval gate, approval, version logging (FR-020 to FR-023) |
| Long threads lose earlier decisions | Med | Med | Compaction + case memory (FR-017, FR-019) |
| Reviewers rubber-stamp recommendations (automation bias) | High | Med | Per-criterion evidence display, override tracking, periodic audit of agreement rates |
| PHI exposure | High | Low | Encryption, access control, BAA (NFR-001, NFR-002) |
| Thinking cost overruns | Med | Med | Borderline-only use, budget cap, monthly cost report (NFR-007) |

## 15. Open Questions
| # | Question | Why it matters | Owner (if known) |
|---|---|---|---|
| 1 | Where do PA requests and patient records come from (EHR, fax/scan intake, payer portal), and in what formats? | Decides ingestion and OCR needs | Client IT |
| 2 | How is the right payer policy chosen for a request: supplied with it, or looked up from a policy library? | Retrieval may be in scope | Client UM lead |
| 3 | What makes a case "borderline" (for example, a criterion with only partial evidence, conflicting records, a low-confidence classification)? | Drives the extended-thinking trigger and cost | Clinical lead + FDE |
| 4 | Must every deny recommendation go to a physician, and are there state or payer rules on turnaround times? | Affects routing and performance targets | Compliance |
| 5 | What regression pass threshold and eval-set size will the approver require? | Sets the release gate | Prompt owner / approver |
| 6 | How long must audit records and case memory be retained? | Storage and compliance design | Compliance |
| 7 | What is the current baseline review time and inter-reviewer consistency? | Needed to measure the 60% and consistency goals | Operations manager |
| 8 | Does the client already hold a BAA covering the Claude deployment route it plans to use? | PHI cannot be processed without one | Legal / compliance |

## 16. Traceability
| Source | Requirements derived |
|---|---|
| S3 p.16 (case study) | US-001 to US-008; FR-001 to FR-007, FR-009, FR-011, FR-012, FR-015, FR-017, FR-020, FR-021, FR-023; NFR-003; BR-001, BR-002, BR-005, BR-007; Goals |
| S3 p.15 #1 (change control) | US-007; FR-021; NFR-011 |
| S3 p.15 #2 (when to turn off thinking) | US-005; FR-011 |
| S3 p.15 #3 (missed mid-document clauses) | US-003; FR-008, FR-024 |
| S3 p.15 #4 (slow, forgetful sessions) | US-006; FR-018, FR-019 |
| S3 p.15 #5 (copying examples) | US-009; FR-024 |
| S3 p.4 (few-shot and templates) | FR-002, FR-003 |
| S3 p.5–6 (reasoning, context budget) | NFR-007; constraints |
| S3 p.8 (context management) | FR-004, FR-017 to FR-019 |
| S3 p.9 (long documents) | FR-005 to FR-008, FR-010; NFR-008; BR-008 |
| S3 p.10, p.12 (versioning) | FR-020 to FR-023; NFR-004, NFR-011; BR-006 |
| inferred | FR-013, FR-014, FR-016; NFR-001, NFR-002, NFR-005, NFR-006, NFR-009, NFR-010; BR-003, BR-004 |

## Appendix: Glossary
| Term | Definition |
|---|---|
| Prior authorization (PA) | A payer's requirement to approve a service or medication before it is provided |
| Payer policy | The insurer's coverage and medical-necessity criteria for a service |
| PHI / HIPAA / BAA | Protected health information / US health-privacy law / business associate agreement |
| Quote-first | Extracting verbatim evidence before drawing a conclusion |
| Map-reduce | Processing a long document in chunks, then merging the results |
| Compaction | Summarising older conversation turns while keeping recent ones verbatim |
| Pruning | Removing stale or bulky content (such as tool results) from history |
| Subagent | A model call in a fresh context that handles one subtask and returns only results |
| Extended thinking | Native model reasoning before the final answer, capped by a token budget |
| Eval gate | A regression test set a prompt version must pass before release |
| SemVer | Semantic versioning: MAJOR.MINOR.PATCH |
| MoSCoW | Must / Should / Could / Won't priority scheme |
