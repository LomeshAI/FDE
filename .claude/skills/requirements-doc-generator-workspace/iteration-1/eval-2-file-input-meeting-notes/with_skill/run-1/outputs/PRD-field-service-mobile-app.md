# PRD: Field Service Mobile App and Dispatch Console

| Field | Value |
|---|---|
| Document status | Draft |
| Version | 0.1 |
| Date | 2026-12-18 |
| Author | Prepared by Claude for the requester (no author named in the source) |
| Sources | meeting-notes.txt (kickoff call, 3 Dec; attendees: ops lead, 2 technicians, IT) |

## 1. Overview
Field technicians currently receive their jobs from dispatchers over WhatsApp, which the kickoff call described as "chaos". This project delivers an Android-first mobile app that shows each technician the day's jobs, lets them record progress, notes, photos and a customer signature, and works offline in poor-coverage locations. A web-based dispatch console lets dispatchers assign jobs, and customer master data is synchronised nightly from the existing SAP system.

## 2. Problem Statement
Dispatchers (6) assign jobs to around 120 technicians through WhatsApp messages. There is no structured job record, no reliable status tracking, and no proof of completion. The operations lead identified customer disputes about completed work as a significant cost to the business; a captured customer signature at completion is the single most important capability requested. Technicians often work in basements with little or no connectivity, so any replacement must keep working offline.

## 3. Goals and Success Metrics
| Goal | Metric | Target | Source |
|---|---|---|---|
| Replace WhatsApp-based job dispatch | Share of jobs assigned through the dispatch console | 100% of jobs within 4 weeks of go-live | inferred |
| Reduce completion disputes | Jobs closed with a captured customer signature | ≥ 95% of completed jobs | meeting-notes.txt (goal); target inferred |
| Reduce completion disputes | Number of disputed completions per month | 50% reduction versus pre-launch baseline within 3 months | inferred (baseline not provided) |
| Support all field staff | Active technicians using the app | All ~120 technicians and 6 dispatchers onboarded at go-live | meeting-notes.txt (user counts); target inferred |
| Deliver on time | Production go-live date | Before end of Q2 (year to be confirmed) | meeting-notes.txt |

### Non-Goals
- Route optimisation (mentioned as "maybe later").
- Parts inventory management (mentioned as "maybe later").
- An iOS app in the first release ("Android first").

## 4. Stakeholders and Personas
| Persona / Stakeholder | Description | Key needs |
|---|---|---|
| Field technician | ~120 staff who visit customer sites; most use low-cost Samsung Android phones | See today's jobs clearly; update status, notes and photos quickly; capture signature; work without signal |
| Dispatcher | 6 office staff who plan and assign jobs | Assign jobs to technicians quickly (drag and drop preferred); see job status |
| Operations lead | Owns field operations and the business case | Proof of completion to cut dispute costs; visibility of work done |
| IT | Owns systems and integrations | Integration with existing SAP customer master data; supportable solution |
| Customer | Person at the service site | Confirm completed work by signing; their data handled correctly |

## 5. Scope
### In Scope
- Android mobile app for technicians: today's job list, job detail, start/complete status, notes, photos, customer signature.
- Offline operation with later synchronisation.
- Web dispatch console for creating/assigning jobs to technicians and viewing status.
- Nightly import of customer master data from SAP.
- User authentication and role-based access for technicians and dispatchers (inferred; not discussed).

### Out of Scope
- Route optimisation (deferred: "maybe later").
- Parts inventory (deferred: "maybe later").
- iOS app (deferred: Android first).
- Real-time (intra-day) SAP synchronisation (nightly confirmed acceptable by IT).
- Writing job outcomes back to SAP (not discussed; see Open Questions).

## 6. User Stories and Acceptance Criteria
**US-001: View today's jobs** (Must · meeting-notes.txt)
As a technician, I want to see a list of the jobs assigned to me for today so that I know where to go and what to do without relying on WhatsApp messages.
- *Given* I am signed in and have 4 jobs assigned for today, *when* I open the app, *then* I see those 4 jobs with customer name, address and status.
- *Given* I have no jobs assigned for today, *when* I open the app, *then* I see a clear "No jobs assigned for today" message.
- *Given* the device is offline, *when* I open the app, *then* I see the job list as of the last successful sync and the time of that sync.

**US-002: View job details** (Must · meeting-notes.txt)
As a technician, I want to see the full details of a job so that I arrive prepared.
- *Given* a job in my list, *when* I open it, *then* I see the customer name, address, problem description and any attached photos.
- *Given* a job has no attached photos, *when* I open it, *then* the photo area shows "No photos" rather than an error.

**US-003: Mark a job as started** (Must · meeting-notes.txt)
As a technician, I want to mark a job as started so that the dispatcher knows I am on site.
- *Given* a job with status "Assigned", *when* I tap "Start job", *then* its status changes to "In progress" and the start time is recorded.
- *Given* the device is offline, *when* I tap "Start job", *then* the status change is saved locally and sent to the server on the next successful sync with the original timestamp.
- *Given* a job already marked "Completed", *when* I view it, *then* the "Start job" action is not available.

**US-004: Add notes and photos to a job** (Must · meeting-notes.txt)
As a technician, I want to add notes and take photos of the finished work so that there is a record of what was done.
- *Given* a job "In progress", *when* I enter a note and save it, *then* the note is stored against the job with a timestamp.
- *Given* a job "In progress", *when* I take a photo with the in-app camera, *then* the photo is attached to the job.
- *Given* the device is offline, *when* I attach 5 photos, *then* they are stored on the device and uploaded on the next successful sync without loss.
- *Given* the device has insufficient storage, *when* I try to take a photo, *then* I see a message explaining the problem and the note/job data already entered is not lost.

**US-005: Capture customer signature on completion** (Must · meeting-notes.txt — identified as the #1 priority)
As a technician, I want the customer to sign on my phone when I complete a job so that the business has proof the work was accepted.
- *Given* a job "In progress", *when* I choose "Complete job", *then* I am shown a signature screen with the customer's name and a summary of the work before the job can be completed.
- *Given* the signature screen, *when* the customer signs and I confirm, *then* the job status changes to "Completed" and the signature, signer name and timestamp are stored with the job.
- *Given* the signature pad is empty, *when* I try to confirm, *then* the job is not completed and I am prompted to capture a signature.
- *Given* the customer is unavailable or refuses to sign, *when* I choose "Complete without signature", *then* I must select a reason and the job is flagged for dispatcher review (inferred; see Open Questions).
- *Given* the device is offline, *when* the job is completed with a signature, *then* the signature is stored locally and synced later, and cannot be edited after confirmation.

**US-006: Work offline and sync later** (Must · meeting-notes.txt)
As a technician working in basements with poor coverage, I want the app to keep working offline so that I can complete jobs without signal.
- *Given* I have synced at the start of the day, *when* I lose connectivity, *then* I can view jobs, change status, add notes, take photos and capture signatures.
- *Given* I have unsynced changes, *when* connectivity returns, *then* the changes are uploaded automatically without any action from me.
- *Given* a dispatcher reassigned a job while I was offline and I updated it, *when* sync runs, *then* the conflict is handled by the agreed rule (BR-006) and both the dispatcher and I are notified.

**US-007: Assign jobs to technicians** (Must · meeting-notes.txt)
As a dispatcher, I want to create jobs and assign them to technicians in a web screen so that technicians receive their work in the app.
- *Given* a new job with customer, address and problem description, *when* I assign it to a technician for today, *then* it appears in that technician's job list after their next sync.
- *Given* a customer that does not exist in the synced SAP customer data, *when* I try to create a job for them, *then* I am told the customer was not found (handling of new customers to be confirmed; see Open Questions).
- *Given* a job is "Completed", *when* I try to reassign it, *then* the system prevents reassignment.

**US-008: Assign jobs by drag and drop** (Should · meeting-notes.txt — "would be nice")
As a dispatcher, I want to drag a job onto a technician to assign it so that planning the day is fast.
- *Given* an unassigned job and a list of technicians, *when* I drag the job onto a technician, *then* the job is assigned to that technician.
- *Given* I drop a job outside a valid technician target, *when* I release it, *then* the job remains unassigned and nothing changes.

**US-009: Monitor job status** (Should · inferred)
As a dispatcher, I want to see the current status of every job so that I can answer customer queries and react to delays without phoning technicians.
- *Given* a technician has synced a status change, *when* I view the console, *then* I see the updated status and time.
- *Given* a technician has not synced for more than 2 hours during working hours, *when* I view their jobs, *then* I see a "last synced" indicator so I know the status may be stale.

**US-010: View proof of completion** (Must · inferred from dispute-reduction goal)
As an operations lead, I want to look up a completed job and see its signature, photos and notes so that I can resolve customer disputes.
- *Given* a completed job, *when* I open it in the web console, *then* I see the signature, signer name, completion time, notes and photos.
- *Given* a job completed without a signature, *when* I open it, *then* I see the recorded reason clearly flagged.

## 7. Functional Requirements
| ID | Requirement | Priority | Related story | Source |
|---|---|---|---|---|
| FR-001 | The system shall provide a native or installable mobile app for Android devices for technicians. | Must | US-001 | meeting-notes.txt |
| FR-002 | The system shall require technicians and dispatchers to authenticate before accessing job data. | Must | US-001, US-007 | inferred |
| FR-003 | The system shall display to a signed-in technician the list of jobs assigned to them for the current day. | Must | US-001 | meeting-notes.txt |
| FR-004 | The system shall show, for each job, the customer name, address, problem description and current status. | Must | US-001, US-002 | meeting-notes.txt |
| FR-005 | The system shall allow photos to be attached to a job at creation and shall display them to the assigned technician. | Could | US-002 | meeting-notes.txt ("photos maybe") |
| FR-006 | The system shall allow a technician to change a job's status from "Assigned" to "In progress", recording the timestamp. | Must | US-003 | meeting-notes.txt |
| FR-007 | The system shall allow a technician to add free-text notes to a job, each stored with a timestamp. | Must | US-004 | meeting-notes.txt |
| FR-008 | The system shall allow a technician to take photos with the device camera and attach them to a job. | Must | US-004 | meeting-notes.txt |
| FR-009 | The system shall require a customer signature, captured on the device screen, before a job can be marked "Completed", except via the exception path in FR-011. | Must | US-005 | meeting-notes.txt |
| FR-010 | The system shall store with each signature the signer's printed name, the completion timestamp and the technician's identity. | Must | US-005 | inferred |
| FR-011 | The system shall allow a technician to complete a job without a signature only after selecting a reason from a predefined list, and shall flag such jobs for review. | Should | US-005 | inferred |
| FR-012 | The system shall prevent editing of a signature, completion time, notes or photos once a job is "Completed". | Must | US-005 | inferred |
| FR-013 | The system shall allow technicians to view jobs, change status, add notes, take photos and capture signatures while the device has no network connection. | Must | US-006 | meeting-notes.txt |
| FR-014 | The system shall store offline changes on the device and synchronise them automatically when connectivity returns, preserving the original timestamps. | Must | US-006 | meeting-notes.txt |
| FR-015 | The system shall display to the technician the time of the last successful sync and the number of changes waiting to sync. | Should | US-001, US-006 | inferred |
| FR-016 | The system shall provide a web console where dispatchers can create jobs with customer, address, problem description and optional photos. | Must | US-007 | meeting-notes.txt |
| FR-017 | The system shall allow a dispatcher to assign, reassign or unassign a job to a technician for a given date. | Must | US-007 | meeting-notes.txt |
| FR-018 | The system shall allow a dispatcher to assign a job by dragging it onto a technician in the web console. | Should | US-008 | meeting-notes.txt |
| FR-019 | The system shall show dispatchers the current status and last-sync time of each job and technician. | Should | US-009 | inferred |
| FR-020 | The system shall allow dispatchers and the operations lead to view a completed job's signature, notes and photos in the web console. | Must | US-010 | inferred |
| FR-021 | The system shall import customer master data from SAP at least once every 24 hours (nightly batch). | Must | US-007 | meeting-notes.txt |
| FR-022 | The system shall let dispatchers select the job's customer from the SAP-sourced customer data. | Must | US-007 | meeting-notes.txt (implied by SAP integration) |
| FR-023 | The system shall log failures of the nightly SAP import and notify IT. | Should | — | inferred |
| FR-024 | The system shall prevent reassignment of a job that is "Completed". | Must | US-007 | inferred |

## 8. Non-Functional Requirements
| ID | Category | Requirement (measurable) | Priority | Source |
|---|---|---|---|---|
| NFR-001 | Compatibility | The mobile app shall run on Android 10 and later and be usable on entry-level devices with 3 GB RAM and 32 GB storage (e.g. Samsung Galaxy A-series). | Must | meeting-notes.txt ("cheap Samsung phones"); versions inferred |
| NFR-002 | Offline / reliability | The app shall support a full working day (up to 15 jobs, 10 photos each) entirely offline with zero data loss after sync. | Must | meeting-notes.txt (offline); volumes inferred |
| NFR-003 | Sync performance | Pending changes excluding photos shall sync within 30 seconds of connectivity being restored; photos shall upload in the background without blocking use of the app. | Should | inferred |
| NFR-004 | Performance | The job list shall open within 2 seconds on a target device, online or offline. | Should | inferred |
| NFR-005 | Data efficiency | Photos shall be compressed to ≤ 1 MB each before upload to limit mobile data use. | Should | inferred |
| NFR-006 | Scalability | The system shall support at least 150 concurrent technicians and 10 concurrent dispatchers (≈25% headroom over stated numbers). | Must | meeting-notes.txt (120 techs, 6 dispatchers); headroom inferred |
| NFR-007 | Availability | The server and web console shall be available 99.5% of the time during business hours (hours to be confirmed). | Should | inferred |
| NFR-008 | Security | All data shall be encrypted in transit (TLS 1.2+) and data stored on the device shall be encrypted at rest. | Must | inferred |
| NFR-009 | Security | Technicians shall only see jobs assigned to them; only dispatchers and the operations lead shall access the web console. | Must | inferred |
| NFR-010 | Compliance / privacy | Customer personal data and signatures shall be handled in line with applicable data-protection law; retention period to be agreed. | Must | inferred |
| NFR-011 | Evidence integrity | Completed-job records (signature, timestamps, photos) shall be retained for at least 2 years and be tamper-evident. | Should | inferred |
| NFR-012 | Usability | A technician shall be able to complete a job (notes, photo, signature) in under 2 minutes after a 30-minute onboarding session. | Should | inferred |
| NFR-013 | Accessibility | The web console shall meet WCAG 2.1 AA; mobile touch targets shall be at least 48 dp. | Could | inferred |

## 9. User / System Flow
```mermaid
flowchart TD
    S[SAP customer master] -- nightly import --> C[(Customer data)]
    C --> D[Dispatcher creates job in web console]
    D --> A[Dispatcher assigns job to technician<br/>drag and drop]
    A --> SY1[Technician app syncs: today's jobs downloaded]
    SY1 --> V[Technician views job details]
    V --> ST[Mark job started]
    ST --> W[Do work, add notes and photos]
    W --> SIG{Customer available to sign?}
    SIG -- Yes --> CAP[Capture signature + name]
    SIG -- No --> RSN[Select reason, flag for review]
    CAP --> DONE[Job marked Completed, locked]
    RSN --> DONE
    DONE --> NET{Online?}
    NET -- Yes --> UP[Upload changes to server]
    NET -- No --> Q[Queue on device] --> UP
    UP --> MON[Dispatcher / ops lead see status and proof of completion]
```

## 10. Data and Integrations
| Entity / System | Description | Direction / Notes |
|---|---|---|
| SAP (customer master data) | Existing system of record for customers | Read into the new system; nightly batch confirmed acceptable by IT. Interface method (IDoc, BAPI, OData, file export) to be confirmed |
| Customer | Name, address, contact details (sourced from SAP) | Read-only in the new system |
| Job | Customer, address, problem description, attached photos, assigned technician, date, status, timestamps | Created in web console; updated by mobile app |
| Job note | Free text, author, timestamp | Created on mobile |
| Job photo | Image captured on site or attached at creation | Created on mobile or web; compressed before upload |
| Signature | Signature image, signer name, timestamp, technician | Created on mobile; immutable once confirmed |
| User | Technician, dispatcher, operations lead, admin | Source of identities (SAP HR, company directory, or local) to be confirmed |
| WhatsApp | Current dispatch channel | To be retired for dispatch; no integration |

## 11. Business Rules
- **BR-001**: A job is visible in the mobile app only to the technician it is assigned to.
- **BR-002**: Job status moves Assigned → In progress → Completed; it cannot skip "In progress" unless the dispatcher allows it (to be confirmed).
- **BR-003**: A job cannot be marked "Completed" without a captured customer signature, unless a no-signature reason is recorded (FR-011).
- **BR-004**: Once "Completed", a job's signature, notes, photos and timestamps cannot be changed.
- **BR-005**: Customer records used in jobs come from SAP; the new system does not change SAP customer master data.
- **BR-006**: When an offline update conflicts with a dispatcher change, technician completion data (signature, notes, photos) is never discarded; the dispatcher resolves the assignment conflict (inferred; to be confirmed).

## 12. Assumptions
- MoSCoW priorities were inferred from the wording of the notes: "#1 thing" and "must" → Must; "would be nice" → Should; "maybe" → Could; "maybe later" → Won't (this release).
- "Go live before end of Q2" refers to Q2 2027, since the kickoff was on 3 December and the document date is December 2026.
- Technicians work one job at a time, and jobs are planned per day.
- "Photos maybe" in the job description means dispatcher-attached photos are optional (Could), whereas technician completion photos are requested (Must).
- Each technician has their own company or personal Android phone with a working camera and enough storage.
- A web console is also needed for proof-of-completion lookup and job status monitoring, though only assignment was mentioned.
- All targets marked `inferred` in sections 3 and 8 are proposals for review, not agreed figures.
- One technician per job; multi-technician jobs are not required.

## 13. Dependencies and Constraints
- **Timeline**: production go-live before end of Q2 (fixed constraint from the kickoff).
- **SAP access**: IT must provide an interface and credentials for the nightly customer master data extract.
- **Devices**: must work on low-cost Samsung Android phones already in technicians' hands.
- **Connectivity**: frequent no-signal locations (basements) make offline capability mandatory.
- **Rollout**: ~120 technicians and 6 dispatchers need training and onboarding before WhatsApp dispatch stops.
- **Identity**: depends on an agreed source of user accounts (see Open Questions).

## 14. Risks
| Risk | Impact | Likelihood | Mitigation |
|---|---|---|---|
| Offline sync conflicts or data loss erode trust in the app | High | Med | Define conflict rules early (BR-006); test extensively in no-signal conditions; never delete local data until server confirms receipt |
| Q2 deadline is tight for mobile + web + SAP integration | High | Med | Prioritise Must items (signature, offline, job list, assignment); treat drag and drop as a fast-follow if needed |
| Low-end devices perform poorly (photos, storage) | Med | Med | Test on the actual device models early; compress photos; limit local cache |
| SAP integration delayed by access or interface questions | Med | Med | Engage SAP team at project start; agree file format; allow a manual import fallback |
| Technicians keep using WhatsApp | Med | Med | Ops lead to set a cut-over date; simple UX; on-site training |
| Signatures not legally sufficient to settle disputes | High | Low | Confirm with legal what evidence (name, time, photo, GPS) is needed |

## 15. Open Questions
| # | Question | Why it matters | Owner (if known) |
|---|---|---|---|
| 1 | Which year's Q2 is the go-live target, and is there a hard date? | Drives scope and phasing | Ops lead |
| 2 | What happens if the customer is absent or refuses to sign? Is completion without signature allowed? | Determines FR-011 and dispute handling | Ops lead |
| 3 | What evidence must accompany a signature to settle disputes (printed name, GPS location, photo, emailed copy to customer)? | Affects FR-010 and legal value of proof | Ops lead / Legal |
| 4 | Should job outcomes (completion, signature, notes) be written back to SAP or another system (e.g. for invoicing)? | Could add a significant integration | IT |
| 5 | Which SAP interface will provide customer data (IDoc, BAPI, OData, flat file), and which fields are needed? | Defines the integration design and effort | IT |
| 6 | How are jobs created today — does a dispatcher type them in, or do they originate elsewhere (phone, email, SAP service orders)? | Affects whether job creation is manual or integrated | Ops lead / Dispatchers |
| 7 | How should new customers not yet in SAP be handled? | Nightly sync means same-day new customers would be missing | IT / Dispatchers |
| 8 | Where do user accounts come from (company directory, SAP, local accounts), and how do technicians sign in? | Authentication design and onboarding | IT |
| 9 | Are phones company-owned or personal (BYOD)? | Security, device management and data-protection approach | IT |
| 10 | Is an iOS version expected later, and when? | Influences technology choice now | IT / Ops lead |
| 11 | Are the proposed NFR targets (offline volume, sync time, availability, retention) acceptable? | They are inferred and need agreement before estimation | Ops lead / IT |
| 12 | Should customers receive a copy of the signed completion record (e.g. by email or SMS)? | Could strengthen dispute prevention | Ops lead |
| 13 | What is the current monthly number and cost of disputes? | Needed as a baseline for the success metric | Ops lead |

## 16. Traceability
| Source | Requirements derived |
|---|---|
| meeting-notes.txt: jobs via WhatsApp, "chaos" | Problem statement, US-001, US-007, FR-003, FR-016, FR-017 |
| meeting-notes.txt: Android-first mobile app, cheap Samsung phones, today's jobs | US-001, FR-001, FR-003, NFR-001, NFR-004 |
| meeting-notes.txt: customer name, address, problem description, photos maybe | US-002, FR-004, FR-005 |
| meeting-notes.txt: mark started/done, notes, photos of finished work | US-003, US-004, FR-006, FR-007, FR-008 |
| meeting-notes.txt: customer signature, #1 priority, disputes | US-005, US-010, FR-009, FR-010, FR-012, FR-020, BR-003, BR-004 |
| meeting-notes.txt: bad connectivity, offline and sync later | US-006, FR-013, FR-014, NFR-002, NFR-003 |
| meeting-notes.txt: dispatcher web screen, drag and drop | US-007, US-008, FR-016, FR-017, FR-018 |
| meeting-notes.txt: SAP customer master data, nightly OK | FR-021, FR-022, BR-005 |
| meeting-notes.txt: maybe later route optimisation, parts inventory | Non-Goals, Out of Scope |
| meeting-notes.txt: ~120 techs, 6 dispatchers | NFR-006, Goals |
| meeting-notes.txt: go live before end of Q2 | Goals, Dependencies and Constraints |
| inferred | US-009, US-010, FR-002, FR-010, FR-011, FR-012, FR-015, FR-019, FR-020, FR-023, FR-024, NFR-003–NFR-005, NFR-007–NFR-013, BR-006 |

## Appendix: Glossary
| Term | Definition |
|---|---|
| Dispatcher | Office staff member who creates jobs and assigns them to technicians |
| Job | A single service visit to a customer site |
| Offline mode | Use of the mobile app with no network connection; changes are queued on the device |
| Sync | Exchange of data between the mobile app and the server when connectivity is available |
| SAP customer master data | Customer records held in the company's existing SAP system |
| Proof of completion | The signature, timestamps, notes and photos recorded when a job is completed |
| MoSCoW | Must have / Should have / Could have / Won't have (this release) |
