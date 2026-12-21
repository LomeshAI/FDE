# Field Service App: Requirements Document

| Field | Value |
|---|---|
| Document status | Draft v0.1 (for dev team review) |
| Source | Kickoff call notes, 3 Dec |
| Kickoff attendees | Operations lead, 2 field technicians, IT |
| Target go-live | Before end of Q2 |
| Users in scope | About 120 field technicians, 6 dispatchers |

---

## 1. Background and Problem Statement

Dispatchers currently send jobs to field technicians over WhatsApp. The kickoff group called this "chaos". The current process has these problems:

- There is no single, structured list of each technician's jobs for the day.
- Job status (started, completed) is not tracked in one place.
- There is no formal proof of completion. Customer disputes about whether work was done cost the business a lot of money. The operations lead says solving this is the **#1 priority**.
- Customer data is not linked to the system of record (SAP).

## 2. Goals and Objectives

| # | Goal | How we measure it (proposed) |
|---|---|---|
| G1 | Replace WhatsApp dispatching with a structured system | 100% of jobs assigned through the new system after go-live |
| G2 | Capture proof of completion to cut down customer disputes | Customer signature captured on at least 95% of completed jobs. Fewer disputes and lower dispute cost than before go-live |
| G3 | Let technicians work reliably where connectivity is poor | No data lost when a technician works offline. Data syncs automatically once the device reconnects |
| G4 | Keep customer data consistent with SAP | Customer master data in the app is no more than 24 hours behind SAP |
| G5 | Go live on time | Production release before end of Q2 |

> The success metrics above are proposals. Product and Ops need to confirm them (see Open Questions).

## 3. Scope

### 3.1 In scope (MVP / Phase 1)
- Android mobile app for technicians
- Web dispatcher console for creating and assigning jobs
- Job lifecycle: assigned, started, completed
- Technician notes and photos on jobs
- Customer signature capture when a job is completed
- Offline-first mobile operation with later sync
- Nightly integration with SAP for customer master data
- Backend services (API, database, file/photo storage, authentication)

### 3.2 Out of scope (Phase 1), may come later
- Route optimisation
- Parts / inventory management
- iOS app ("Android first" implies iOS may follow later)
- Customer-facing portal or notifications (not discussed)

## 4. Users and Personas

| Persona | Count | Description | Key needs |
|---|---|---|---|
| Field Technician | ~120 | Works on site, often in basements with poor signal. Mostly uses low-cost Samsung Android phones | Simple list of today's jobs, fast status updates, photos, signature capture, works offline |
| Dispatcher | 6 | Office-based. Assigns jobs to technicians from a web screen | Quick view of jobs and technicians, easy assignment (drag and drop preferred), visibility of job status |
| Operations Lead | 1+ | Owns field operations and dispute resolution | Proof of completion (signature, photos, timestamps) available for any job |
| IT / SAP Admin | n/a | Owns SAP and integrations | Reliable, monitorable nightly sync. Minimal impact on SAP |

## 5. User Stories

### 5.1 Technician (mobile)
- **US-T1**: As a technician, I want to see my jobs for today in one list so that I do not depend on WhatsApp messages.
- **US-T2**: As a technician, I want to open a job and see the customer name, address, problem description and any attached photos so that I arrive prepared.
- **US-T3**: As a technician, I want to mark a job as *Started* when I arrive so that dispatch knows I am on site.
- **US-T4**: As a technician, I want to add notes and take photos of the finished work so that there is a record of what I did.
- **US-T5**: As a technician, I want the customer to sign on my phone when the job is done so that we have proof of completion.
- **US-T6**: As a technician, I want to mark a job as *Done* so that dispatch and ops know it is complete.
- **US-T7**: As a technician, I want all of the above to work without signal and sync later so that I can work in basements.
- **US-T8**: As a technician, I want to open the job address in my maps app so that I can navigate there. *(Assumed nice-to-have.)*

### 5.2 Dispatcher (web)
- **US-D1**: As a dispatcher, I want to create a job for a customer pulled from SAP master data so that customer details are correct.
- **US-D2**: As a dispatcher, I want to assign jobs to technicians, ideally by drag and drop, so that scheduling is fast.
- **US-D3**: As a dispatcher, I want to reassign or unassign a job so that I can handle changes during the day.
- **US-D4**: As a dispatcher, I want to see each job's status in near real time (subject to technician connectivity) so that I can follow the day's progress.
- **US-D5**: As a dispatcher, I want to view the notes, photos and signature on a completed job so that I can answer customer queries.

### 5.3 Operations Lead
- **US-O1**: As the ops lead, I want to retrieve the signed proof of completion for any job (signature, signer name, timestamp, photos) so that I can resolve disputes.

### 5.4 IT
- **US-I1**: As IT, I want customer master data synced nightly from SAP with logging and failure alerts so that data stays consistent and problems get noticed.

## 6. Functional Requirements

Priority uses MoSCoW: **M** = Must, **S** = Should, **C** = Could, **W** = Won't (this phase).

### 6.1 Mobile App: Job List and Details
| ID | Requirement | Priority |
|---|---|---|
| FR-M-01 | The app shall show the signed-in technician a list of jobs assigned to them for the current day | M |
| FR-M-02 | Each job in the list shall show at least the customer name, address, scheduled time/window (if set) and status | M |
| FR-M-03 | The job detail screen shall show customer name, address, contact phone (if available in SAP), problem description, and any photos attached by the dispatcher | M |
| FR-M-04 | The app shall let the technician open the address in the device's default maps/navigation app | S |
| FR-M-05 | The app shall show new or changed assignments after a sync, with a visual indicator | S |
| FR-M-06 | The app may show upcoming jobs (e.g. tomorrow) in read-only mode | C |

### 6.2 Mobile App: Job Execution
| ID | Requirement | Priority |
|---|---|---|
| FR-M-10 | The technician shall be able to change a job's status from *Assigned* to *Started*. The app shall record the device timestamp | M |
| FR-M-11 | The technician shall be able to add free-text notes to a job | M |
| FR-M-12 | The technician shall be able to take photos with the device camera and attach them to a job. At least 10 photos per job shall be supported | M |
| FR-M-13 | Photos shall be compressed on the device (e.g. max 1600px long edge, JPEG ~80%) to limit storage and data use | M |
| FR-M-14 | The technician shall be able to change a job's status from *Started* to *Done*. The app shall record the device timestamp | M |
| FR-M-15 | The technician should be able to choose from gallery photos as well as take new ones | C |
| FR-M-16 | The app should capture the GPS location at Start and Done, if the technician has granted permission, as supporting evidence | S |

### 6.3 Mobile App: Customer Signature (Top Priority)
| ID | Requirement | Priority |
|---|---|---|
| FR-S-01 | When a job is completed, the app shall present a signature screen where the customer signs with a finger on the touchscreen | M |
| FR-S-02 | The signature screen shall show a summary of the work (job reference, customer, technician notes) so that the customer knows what they are signing for | M |
| FR-S-03 | The app shall capture the signer's printed name along with the signature | M |
| FR-S-04 | The signature shall be stored as an image together with timestamp, technician ID, job ID and (if available) GPS location | M |
| FR-S-05 | Once captured, a signature shall be immutable. It cannot be edited or deleted from the mobile app | M |
| FR-S-06 | By default a job shall not be markable as *Done* without a signature. If the customer is unavailable or refuses, the technician shall record a mandatory reason (e.g. "Customer not present", "Customer refused") plus a photo, and the job shall be flagged for ops review | M |
| FR-S-07 | Signature capture shall work fully offline | M |
| FR-S-08 | The system could email a completion report (PDF with notes, photos, signature) to the customer | C |

### 6.4 Offline Operation and Sync
| ID | Requirement | Priority |
|---|---|---|
| FR-O-01 | The app shall store the technician's assigned jobs, including customer details and dispatcher photos, locally on the device | M |
| FR-O-02 | All technician actions (status changes, notes, photos, signatures) shall work offline and be queued locally | M |
| FR-O-03 | The app shall sync queued data automatically once connectivity returns, without the technician doing anything | M |
| FR-O-04 | The technician shall be able to start a manual sync | S |
| FR-O-05 | The app shall clearly show its offline/online state and how many items are waiting to sync | M |
| FR-O-06 | Locally queued data shall survive app restarts, phone restarts and low-battery shutdowns | M |
| FR-O-07 | Sync shall be idempotent. Retries shall not create duplicate notes, photos or status changes | M |
| FR-O-08 | Large uploads (photos) shall be resumable or retried individually so that one failed photo does not block other data | S |
| FR-O-09 | Conflict rule: if a dispatcher reassigns or cancels a job while the technician is offline, the server state wins for assignment, but technician-captured data (notes, photos, signature) shall never be discarded. Conflicts shall be flagged to the dispatcher | M |
| FR-O-10 | The app shall pull fresh assignments at app start and on a regular interval while online (e.g. every 5 minutes) or via push notification | S |

### 6.5 Dispatcher Web Console
| ID | Requirement | Priority |
|---|---|---|
| FR-D-01 | Dispatchers shall be able to create a job by searching for and selecting a customer from synced SAP master data | M |
| FR-D-02 | A job shall hold: customer (from SAP), service address (defaults to the customer address and can be overridden), problem description, optional photos/attachments, scheduled date and optional time window, priority | M |
| FR-D-03 | Dispatchers shall be able to assign, reassign and unassign jobs to/from technicians | M |
| FR-D-04 | The console should offer a board/calendar view where jobs can be dragged and dropped onto technicians | S |
| FR-D-05 | The console shall show job status (Unassigned, Assigned, Started, Done, Cancelled) and last sync time per technician | M |
| FR-D-06 | Dispatchers shall be able to filter/search jobs by date, technician, status and customer | M |
| FR-D-07 | Dispatchers shall be able to view completed job records: notes, photos, signature, signer name, timestamps, GPS | M |
| FR-D-08 | Dispatchers shall be able to cancel a job with a reason | M |
| FR-D-09 | The console should highlight jobs flagged for review (missing signature, sync conflicts) | S |
| FR-D-10 | Dispatchers could bulk-assign jobs or create jobs by CSV import | C |

### 6.6 SAP Integration
| ID | Requirement | Priority |
|---|---|---|
| FR-I-01 | The system shall import customer master data from SAP at least nightly (customer ID, name, addresses, contact phone/email) | M |
| FR-I-02 | The import shall be incremental (delta) where SAP supports it, with a full-refresh option | S |
| FR-I-03 | The SAP customer ID shall be the system's key for customers. Customer master fields shall be read-only in the app | M |
| FR-I-04 | Sync runs shall be logged (records created/updated/failed). Failures shall alert IT | M |
| FR-I-05 | Customers deleted or blocked in SAP shall be marked inactive and shall not be selectable for new jobs | S |
| FR-I-06 | Writing job completion data back to SAP (e.g. service orders/confirmations) is **not** in Phase 1 unless confirmed (see Open Questions) | W |

### 6.7 User and Access Management
| ID | Requirement | Priority |
|---|---|---|
| FR-U-01 | The system shall support the roles Technician, Dispatcher, Admin (and optionally Ops/Read-only) | M |
| FR-U-02 | Technicians shall only see jobs assigned to them | M |
| FR-U-03 | Admins shall be able to create, deactivate and reset users | M |
| FR-U-04 | Authentication should use the company identity provider (SSO) if one exists. Otherwise username/password with secure policies | S |
| FR-U-05 | Technician sessions shall persist offline (no forced re-login while offline) but expire after a configurable period | M |

### 6.8 Reporting (Basic)
| ID | Requirement | Priority |
|---|---|---|
| FR-R-01 | Ops shall be able to export completed jobs for a date range (CSV) including signature status | S |
| FR-R-02 | A basic dashboard of jobs per status per day/technician | C |

## 7. Job Lifecycle

```
            create            assign             start              complete (+signature)
 [Draft] ----------> [Unassigned] ------> [Assigned] ------> [Started] --------------------> [Done]
                          ^    |             |  ^                |
                          |    | unassign    |  | reassign       | cancel (dispatcher, with reason)
                          +----+-------------+  +--              v
                                                              [Cancelled]
```

- Only dispatchers can create, assign, reassign, unassign or cancel.
- Only the assigned technician can move a job to Started and Done.
- A job marked Done without a signature (exception path) is also flagged *Needs Review*.

## 8. Data Model (Initial)

| Entity | Key attributes |
|---|---|
| Customer | sap_customer_id (PK), name, addresses[], phone, email, active, last_synced_at |
| Job | job_id, customer_id, service_address, problem_description, priority, scheduled_date, time_window, status, assigned_technician_id, created_by, created_at, updated_at |
| JobEvent | event_id, job_id, type (assigned/started/done/cancelled/...), actor_id, device_timestamp, server_timestamp, gps (optional) |
| JobNote | note_id, job_id, author_id, text, device_timestamp |
| Attachment / Photo | attachment_id, job_id, uploaded_by, source (dispatcher/technician), file_ref, taken_at, size |
| Signature | signature_id, job_id, image_ref, signer_name, captured_at, technician_id, gps (optional), no_signature_reason (nullable) |
| User | user_id, name, role, phone, active |

Client-generated UUIDs should be used for every entity created on the mobile device so that offline creation and idempotent sync work.

## 9. Non-Functional Requirements

| ID | Category | Requirement |
|---|---|---|
| NFR-01 | Platform | Android app supporting Android 9 (API 28) and later. It must run well on low-end Samsung devices (e.g. Galaxy A-series, 2-3 GB RAM). Final minimum version to be confirmed after a device inventory |
| NFR-02 | Performance (mobile) | Today's job list opens in under 2 seconds from local storage. Status change and signature save are instant locally (<500 ms) |
| NFR-03 | Performance (web) | Dispatcher console pages load in under 3 seconds. Assignment actions finish in under 1 second |
| NFR-04 | Offline storage | The device must keep at least 3 days of jobs and pending uploads (including photos) offline |
| NFR-05 | Data usage | Photo compression and delta sync keep mobile data use low. Option to upload photos on Wi-Fi only (default off) |
| NFR-06 | Battery | No constant background GPS tracking. Background sync uses OS-friendly schedulers (e.g. WorkManager) |
| NFR-07 | Scalability | Supports 120 technicians and 6 dispatchers with 3x headroom (around 400 techs). Assume 5-10 jobs per technician per day (~1,200 jobs/day) and ~5 photos per job |
| NFR-08 | Availability | Backend at 99.5% during business hours. Mobile keeps working when the backend is down (offline mode) |
| NFR-09 | Security | TLS 1.2+ in transit. Encryption at rest on the server and for the local mobile database. Role-based access control. Remote logout / wipe of app data for lost devices |
| NFR-10 | Data protection | Customer personal data (name, address, phone, signature) handled in line with applicable privacy law (e.g. GDPR if relevant). Retention period for signatures/photos to be defined with Legal |
| NFR-11 | Auditability | All status changes, assignments and signature captures are logged with actor and timestamps (device and server). Signature records are tamper-evident |
| NFR-12 | Usability | Large touch targets, minimal typing, usable with one hand and in poor lighting. Main flows (start job, complete with signature) take 3 taps or fewer beyond data entry |
| NFR-13 | Localisation | UI text externalised so other languages can be added. Language(s) for launch to be confirmed |
| NFR-14 | Distribution | App distributed via managed Google Play / MDM or private APK. Supports forced updates |
| NFR-15 | Observability | Crash reporting and sync-failure telemetry for the mobile app. Monitoring and alerting for the backend and SAP job |

## 10. Integrations and Interfaces

| System | Direction | Frequency | Data | Notes |
|---|---|---|---|---|
| SAP (customer master) | SAP to App | Nightly (batch) | Customers, addresses, contacts | Mechanism to be confirmed with IT (e.g. OData/BAPI/IDoc/flat-file export) |
| Device camera / maps | Local | n/a | Photos, navigation intent | Standard Android intents |
| Push notifications (optional) | Backend to Device | Real time when online | New/changed assignments | e.g. Firebase Cloud Messaging |

## 11. Assumptions

1. Technicians have company-provided or personally owned Android phones with a camera and can install a company app.
2. One technician is assigned per job (no multi-technician jobs in Phase 1).
3. Jobs are created by dispatchers in the new console. No other system creates jobs in Phase 1.
4. Customer master data in SAP is complete and accurate enough to use for job addresses.
5. A finger-drawn signature on the device plus printed name and timestamp is legally sufficient as proof of completion. *(Legal to confirm.)*
6. "Photos maybe" in job details means dispatchers can optionally attach photos when creating a job.
7. Daily job volume is about 5-10 per technician.

## 12. Constraints

- **Timeline:** go-live before end of Q2. This is a fixed deadline, so scope must be kept to the MVP.
- **Devices:** low-cost Android hardware limits memory, storage and performance budgets.
- **Connectivity:** frequent zero-signal environments (basements). Offline-first is mandatory, not optional.
- **SAP:** integration must fit IT's existing SAP landscape. Nightly batch is acceptable.

## 13. Risks

| Risk | Impact | Likelihood | Mitigation |
|---|---|---|---|
| Offline sync complexity (conflicts, data loss) | High | Medium | Choose an offline-first architecture early. Idempotent APIs. Heavy field testing in low-signal sites |
| Q2 deadline is tight for mobile + web + SAP | High | Medium | Strict MVP scope. Treat drag and drop as a "Should". Start the SAP integration spike in week 1 |
| SAP access or interface delays from IT | Medium | Medium | Agree the interface contract early. Use a file-based fallback for the first release |
| Low-end devices perform poorly | Medium | Medium | Test on real target devices from sprint 1. Compress images. Keep the app lightweight |
| Technician adoption (habit of using WhatsApp) | High | Medium | Involve technicians in UX testing. Training. Stop dispatching through WhatsApp at cut-over |
| Signature not accepted as legal proof | High | Low | Confirm requirements with Legal. Capture supporting evidence (name, timestamp, GPS, photos) |

## 14. Phasing and Milestones (Proposed)

| Phase | Content | Indicative timing |
|---|---|---|
| 0. Discovery | Confirm open questions, device inventory, SAP interface spike, UX wireframes | Weeks 1-3 |
| 1. MVP build | Mobile app (jobs, status, notes, photos, signature, offline), dispatcher console (create/assign/status/view), nightly SAP import | Weeks 4-14 |
| 2. Pilot | Pilot with 1-2 dispatchers and ~15 technicians. Fix issues | Weeks 15-17 |
| 3. Rollout | Full rollout to 120 techs / 6 dispatchers. WhatsApp dispatch retired | Before end of Q2 |
| Later | Route optimisation, parts inventory, iOS, SAP write-back, customer notifications | After go-live |

## 15. Acceptance Criteria (Key Scenarios)

**AC-1 Today's jobs**
- Given a technician has 4 jobs assigned for today, when they open the app, then all 4 appear with customer name, address and status, even if the device is offline (after at least one earlier sync).

**AC-2 Offline completion**
- Given the device has no connectivity, when the technician starts a job, adds notes and 3 photos, captures a customer signature and marks it Done, then all data is saved locally, the pending count shows the queued items, and once connectivity returns everything syncs within 2 minutes with no duplicates.

**AC-3 Signature mandatory**
- Given a job is Started, when the technician tries to mark it Done without a signature, then the app blocks it unless a no-signature reason and photo are given, and the job is flagged *Needs Review* in the dispatcher console.

**AC-4 Dispute evidence**
- Given a completed job, when a dispatcher or ops user opens it in the web console, then they see the signature image, signer name, completion timestamp, technician, notes and photos.

**AC-5 Assignment**
- Given an unassigned job, when a dispatcher assigns it to a technician (via drag and drop or a selector), then it appears on that technician's device at the next sync/push and the console shows the status Assigned.

**AC-6 SAP sync**
- Given a customer's address changed in SAP today, when the nightly sync runs, then the new address shows in the console the next morning. A failed sync produces an alert to IT.

**AC-7 Reassignment while offline**
- Given technician A is offline with job J, when a dispatcher reassigns J to technician B, then on A's next sync J is removed from A's list, any data A captured is preserved on the server, and the dispatcher sees a conflict flag.

## 16. Open Questions

| # | Question | Owner |
|---|---|---|
| Q1 | Should completion data (status, notes, signature) be written back to SAP (e.g. as service order confirmations)? If yes, in Phase 1 or later? | IT / Ops |
| Q2 | Which SAP system/version (ECC, S/4HANA) and which interface (OData, BAPI/RFC, IDoc, file export) is available? | IT |
| Q3 | Are phones company-owned (MDM possible) or personal (BYOD)? What are the actual models and Android versions? | IT / Ops |
| Q4 | Is a finger-drawn signature legally sufficient? What retention period applies to signatures and photos? | Legal / Ops |
| Q5 | What happens when the customer is not present or refuses to sign? Is the proposed exception flow acceptable? | Ops lead |
| Q6 | Do jobs have scheduled time windows, priorities or SLAs? | Ops / Dispatch |
| Q7 | Do jobs come from other sources (customer calls, email, SAP service orders), or are they always created manually by dispatchers? | Ops / IT |
| Q8 | Is there a corporate identity provider (Azure AD/Entra, Okta) for SSO? | IT |
| Q9 | Which languages must the app support at launch? | Ops |
| Q10 | Should customers receive a copy of the completion report (email/SMS)? | Ops lead |
| Q11 | Can a job span multiple days or need multiple visits / multiple technicians? | Ops / Techs |
| Q12 | What is the exact go-live date ("before end of Q2"), and is a pilot phase acceptable? | Ops lead |
| Q13 | What are the baseline dispute volume and cost, so we can measure improvement? | Ops lead |

## 17. Glossary

| Term | Meaning |
|---|---|
| Dispatcher | Office staff who create and assign jobs to technicians |
| Technician | Field worker who performs the job at the customer site |
| Job | A unit of field work for a customer at an address |
| Proof of completion | The signature, signer name, timestamps, notes and photos captured at job completion |
| Offline-first | The app works fully on local data and syncs with the server when connectivity is available |
| SAP customer master | The authoritative customer records held in SAP |
| MoSCoW | Prioritisation scheme: Must, Should, Could, Won't |
