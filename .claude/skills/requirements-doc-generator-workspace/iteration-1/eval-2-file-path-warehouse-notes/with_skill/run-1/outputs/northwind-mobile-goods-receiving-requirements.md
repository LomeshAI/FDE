# Northwind Logistics Mobile Goods Receiving App – Requirements Specification

| Field | Value |
|---|---|
| Document version | 0.1 (Draft) |
| Date | 2026-12-21 |
| Status | Draft – pending review |
| Source(s) | `warehouse_meeting_notes.txt` (kickoff call notes) |
| Prepared by | Generated draft |

## 1. Introduction

### 1.1 Purpose
This document specifies the requirements for a mobile goods-receiving application for Northwind Logistics warehouse staff. It is intended for the delivery team (engineers, QA), the product owner, and Northwind stakeholders (warehouse operations, IT, food-safety/compliance) to confirm scope, estimate, and begin design.

### 1.2 Background & Problem Statement
Warehouse staff currently record pallet receipts on paper and re-key them into the ERP (SAP S/4HANA) at the end of each shift. This manual double handling causes errors, with an approximate **3% mismatch** rate between physical receipts and ERP records. Receipts also reach SAP late (end of shift) rather than as they happen.

Northwind wants staff to scan pallet barcodes on Android handhelds (Zebra TC52), see the matching purchase order (PO) line, confirm the quantity, and post the goods receipt to SAP in real time. Connectivity is unreliable in cold-storage areas, so the app must keep working offline and synchronise later. Food-safety regulations require a 7-year audit trail of who received what.

### 1.3 Goals & Success Metrics
| ID | Goal | Metric / Target |
|---|---|---|
| G-001 | Reduce receiving data errors | Receipt-vs-ERP mismatch rate reduced from ~3% to ≤ 0.5% within 3 months of go-live (proposed — confirm) |
| G-002 | Eliminate end-of-shift re-keying | 100% of pallet receipts at the 4 warehouses captured via the app; no paper re-keying after go-live (proposed — confirm) |
| G-003 | Real-time ERP visibility | ≥ 95% of online receipts posted to SAP within 60 seconds of confirmation (proposed — confirm) |
| G-004 | Go live before peak | Production go-live at all 4 warehouses before the Q3 peak season (exact date to be confirmed — see Q-001) |

### 1.4 Definitions & Glossary
| Term | Definition |
|---|---|
| Goods Receipt (GR) | The SAP S/4HANA posting that records receipt of goods against a purchase order line (typically movement type 101). |
| PO line | A single line item on a purchase order, identifying material and ordered quantity. |
| Discrepancy | The difference between the quantity confirmed by the receiver and the expected (open) PO line quantity, expressed as a percentage of the expected quantity. |
| Handheld | Zebra TC52 Android mobile computer with integrated barcode scanner. |
| Offline mode | App state when the handheld has no network connection to the backend/SAP. |
| Sync queue | Locally stored receipts awaiting transmission to the backend/SAP. |
| SSO | Single sign-on via Microsoft Azure AD (Microsoft Entra ID). |
| MoSCoW | Prioritisation scheme: Must, Should, Could, Won't (this release). |

## 2. Scope

### 2.1 In Scope
- Android mobile app for Zebra TC52 handhelds used by warehouse receiving staff.
- Barcode scanning of inbound pallets and lookup of the matching PO line.
- Quantity confirmation and real-time goods receipt posting to SAP S/4HANA.
- Offline operation in low/no-connectivity areas (notably cold storage) with later automatic synchronisation.
- Supervisor approval workflow for discrepancies greater than 5% before posting.
- Azure AD single sign-on.
- Audit trail of all receiving actions retained for 7 years.
- Rollout to 4 warehouses, ~120 users.

### 2.2 Out of Scope
- Label printing (deferred to Phase 2 — "maybe phase 2").
- Manager dashboard of receiving throughput per hour — recorded as a "would be nice" item; Could priority, not committed for go-live (see FR-019, Q-006).
- Outbound, picking, put-away, cycle counting and other warehouse processes not mentioned in the source.
- Changes to SAP S/4HANA business configuration beyond what is needed to receive postings (see A-004).
- Support for devices other than Zebra TC52 (see A-002).

## 3. Stakeholders & User Personas
| Persona / Stakeholder | Description | Key Needs |
|---|---|---|
| Warehouse receiver | Warehouse staff who receive inbound pallets on handhelds; ~120 users across 4 warehouses (total; split by role not stated). | Fast scan-and-confirm flow; works in cold storage without Wi-Fi; no paper or re-keying. |
| Warehouse supervisor | Approves receiving discrepancies above 5% before posting. | Clear view of pending discrepancies; quick approve/reject with reason. |
| Warehouse / operations manager | Oversees receiving performance. | Throughput visibility per hour (nice to have, Could). |
| Northwind IT | Owns identity, ERP and device estate; mandated Azure AD SSO. | SSO, supportability, secure integration with SAP. |
| Food-safety / compliance | Accountable for regulatory record keeping. | Complete, tamper-evident 7-year audit trail of who received what. |
| Finance / inventory control | Consumers of accurate goods receipt data in SAP. | Accurate, timely GR postings; reduced reconciliation effort. |

## 4. Functional Requirements

### 4.1 Authentication & Access
| ID | Requirement | Priority | Source |
|---|---|---|---|
| FR-001 | The system shall authenticate all users through single sign-on with Azure AD; no local app-specific passwords shall exist. | Must | warehouse_meeting_notes.txt |
| FR-002 | The system shall assign each user a role (Receiver, Supervisor, Manager) derived from Azure AD group membership and restrict functions by role. | Must | warehouse_meeting_notes.txt (inferred, A-005) |
| FR-003 | The system shall restrict each user to receiving for the warehouse(s) they are assigned to. | Should | Inferred (A-006) |
| FR-004 | While offline, the system shall allow a user who has authenticated online on that device within the last 12 hours (proposed — confirm) to continue working using a cached session. | Must | warehouse_meeting_notes.txt (offline need) |

### 4.2 Scanning & PO Matching
| ID | Requirement | Priority | Source |
|---|---|---|---|
| FR-005 | The system shall capture pallet/PO barcodes using the Zebra TC52 integrated scanner. | Must | warehouse_meeting_notes.txt |
| FR-006 | When a barcode is scanned, the system shall identify and display the matching open PO line, including PO number, line item, material, description, ordered quantity, already-received quantity and open quantity. | Must | warehouse_meeting_notes.txt |
| FR-007 | If a scanned barcode does not match any open PO line, then the system shall display an error message stating the reason and shall not allow a receipt to be created from that scan. | Must | Inferred (negative path) |
| FR-008 | If a scanned barcode matches more than one open PO line, then the system shall prompt the user to select the correct line. | Should | Inferred (A-007) |
| FR-009 | The system shall allow manual entry of the barcode value when a label cannot be scanned. | Should | Inferred (A-008) |

### 4.3 Quantity Confirmation & Goods Receipt Posting
| ID | Requirement | Priority | Source |
|---|---|---|---|
| FR-010 | The system shall pre-fill the expected (open) quantity and require the user to confirm or edit the received quantity before submitting. | Must | warehouse_meeting_notes.txt |
| FR-011 | When the user confirms a receipt whose discrepancy is ≤ 5% and the device is online, the system shall post the goods receipt to SAP S/4HANA in real time. | Must | warehouse_meeting_notes.txt |
| FR-012 | The system shall display the posting result to the user, including the SAP material document number on success or the SAP error message on failure. | Must | Inferred (A-009) |
| FR-013 | If an SAP posting fails, then the system shall keep the receipt in a failed state, notify the user, and allow it to be retried or corrected; it shall never silently drop a receipt. | Must | Inferred (data-integrity goal G-001) |
| FR-014 | The system shall prevent the same pallet barcode from being posted twice against the same PO line (duplicate detection), including across offline devices after sync. | Must | Inferred (G-001, R-002) |

### 4.4 Discrepancy Approval
| ID | Requirement | Priority | Source |
|---|---|---|---|
| FR-015 | When a confirmed quantity differs from the expected quantity by more than 5%, the system shall hold the receipt as "Pending approval" and shall not post it to SAP until a supervisor approves it. | Must | warehouse_meeting_notes.txt |
| FR-016 | The system shall present supervisors with a list of pending discrepancies for their warehouse, showing receiver, PO line, expected and confirmed quantity, discrepancy % and time. | Must | warehouse_meeting_notes.txt |
| FR-017 | The system shall allow a supervisor to approve or reject a pending discrepancy, requiring a reason on rejection; approved receipts shall then be posted to SAP. | Must | warehouse_meeting_notes.txt |
| FR-018 | The system shall prevent a user from approving a discrepancy on a receipt they created themselves. | Should | Inferred (A-010, segregation of duties) |

### 4.5 Offline Operation & Synchronisation
| ID | Requirement | Priority | Source |
|---|---|---|---|
| FR-020 | While the device has no network connection, the system shall allow users to scan, view cached PO lines and confirm receipts, storing them locally in a sync queue. | Must | warehouse_meeting_notes.txt |
| FR-021 | The system shall cache open PO lines for the user's warehouse on the device and refresh the cache at least every 15 minutes while online (proposed — confirm). | Must | warehouse_meeting_notes.txt (inferred, A-003) |
| FR-022 | When connectivity is restored, the system shall automatically synchronise queued receipts to the backend/SAP in the order they were captured, without user action. | Must | warehouse_meeting_notes.txt |
| FR-023 | The system shall display the connectivity status and the number of receipts awaiting sync on the main screen. | Must | Inferred (A-011) |
| FR-024 | If a queued receipt conflicts on sync (e.g. PO line already fully received, PO closed or changed), then the system shall flag it for supervisor review rather than posting it. | Must | Inferred (R-001) |
| FR-025 | The system shall retain queued receipts across app restarts, device reboots and battery swaps until they are successfully synchronised. | Must | Inferred (offline need) |

### 4.6 Audit Trail
| ID | Requirement | Priority | Source |
|---|---|---|---|
| FR-026 | The system shall record an audit entry for every receiving action (scan, quantity confirmation/edit, submission, approval, rejection, posting result, sync), capturing user identity, warehouse, device ID, PO/line, quantities, action, and device and server timestamps. | Must | warehouse_meeting_notes.txt |
| FR-027 | The system shall allow authorised users (Compliance, Supervisor) to search the audit trail by date range, user, PO, material and warehouse, and export results to CSV. | Should | Inferred (A-012) |

### 4.7 Reporting
| ID | Requirement | Priority | Source |
|---|---|---|---|
| FR-019 | The system could provide managers with a dashboard showing receiving throughput (pallets received) per hour, per warehouse. | Could | warehouse_meeting_notes.txt ("would be nice") |
| FR-028 | The system will not print pallet or receiving labels in this release. | Won't | warehouse_meeting_notes.txt ("maybe phase 2") |

## 5. User Stories & Acceptance Criteria

### US-001: Sign in with company account
**As a** warehouse receiver, **I want** to sign in with my Azure AD account, **so that** I don't need a separate password and IT can control access centrally.
Related: FR-001, FR-002, FR-003, FR-004

**Acceptance Criteria**
- **AC-001.1** Given a user with a valid Azure AD account in the Receiver group, When they sign in on the handheld, Then they are authenticated via Azure AD SSO and see the receiving screen for their assigned warehouse.
- **AC-001.2** (negative) Given a user not in any app role group, When they attempt to sign in, Then access is denied with a message to contact IT and the attempt is logged.
- **AC-001.3** Given a user who signed in online 2 hours ago, When the device goes offline, Then they can continue receiving without re-authenticating.
- **AC-001.4** (negative) Given a cached session older than 12 hours (proposed — confirm), When the user attempts to work offline, Then the app requires an online sign-in.

### US-002: Scan a pallet and see the PO line
**As a** warehouse receiver, **I want** to scan a pallet barcode and immediately see the matching PO line, **so that** I can verify what I'm receiving without paperwork.
Related: FR-005, FR-006, FR-007, FR-008, FR-009

**Acceptance Criteria**
- **AC-002.1** Given an open PO line matching the pallet barcode, When the receiver scans the barcode, Then the PO number, line, material, description, ordered, received and open quantities are displayed within 2 seconds (proposed — confirm).
- **AC-002.2** (negative) Given a barcode with no matching open PO line, When it is scanned, Then the app shows "No open PO line found" and no receipt can be created.
- **AC-002.3** Given a barcode matching two open PO lines, When it is scanned, Then the receiver is asked to choose the line.
- **AC-002.4** Given a damaged label, When the receiver enters the barcode value manually, Then the same lookup as a scan is performed and the entry is flagged as manual in the audit trail.

### US-003: Confirm quantity and post goods receipt
**As a** warehouse receiver, **I want** to confirm the received quantity and have it posted to SAP immediately, **so that** stock is correct in the ERP without end-of-shift re-keying.
Related: FR-010, FR-011, FR-012, FR-013, FR-014

**Acceptance Criteria**
- **AC-003.1** Given an online device and a PO line with open quantity 100, When the receiver confirms 98 (2% discrepancy), Then a goods receipt for 98 is posted to SAP and the SAP material document number is shown.
- **AC-003.2** (negative) Given SAP rejects the posting (e.g. posting period closed), When the receiver submits, Then the receipt is marked "Failed", the SAP error text is shown, and the receipt remains available for retry.
- **AC-003.3** (negative) Given pallet barcode X has already been posted against PO line L, When X is scanned and submitted again against L, Then the app blocks the duplicate and shows the original receipt details.

### US-004: Supervisor approves large discrepancies
**As a** warehouse supervisor, **I want** receipts with discrepancies over 5% to wait for my approval, **so that** significant variances are checked before they reach SAP.
Related: FR-015, FR-016, FR-017, FR-018

**Acceptance Criteria**
- **AC-004.1** Given a PO line with open quantity 100, When the receiver confirms 94 (6% discrepancy), Then the receipt is held as "Pending approval", is not posted to SAP, and appears in the supervisor's pending list.
- **AC-004.2** Given a PO line with open quantity 100, When the receiver confirms exactly 95 (5% discrepancy), Then the receipt is posted without approval (boundary — see Q-002).
- **AC-004.3** Given a pending discrepancy, When the supervisor approves it, Then it is posted to SAP and the approval (who, when) is recorded in the audit trail.
- **AC-004.4** (negative) Given a pending discrepancy, When the supervisor rejects it without entering a reason, Then the rejection is not accepted until a reason is provided.
- **AC-004.5** (negative) Given a supervisor who also created the receipt, When they attempt to approve it, Then the app blocks the action and requires another supervisor.

### US-005: Keep receiving in cold storage without Wi-Fi
**As a** warehouse receiver working in cold storage, **I want** the app to keep working when Wi-Fi drops and sync later, **so that** receiving never stops because of connectivity.
Related: FR-020, FR-021, FR-022, FR-023, FR-024, FR-025

**Acceptance Criteria**
- **AC-005.1** Given the device is offline and PO lines are cached, When the receiver scans and confirms a pallet, Then the receipt is saved locally and the pending-sync counter increases by 1.
- **AC-005.2** Given 20 queued receipts, When connectivity is restored, Then all 20 are synchronised automatically in capture order and the counter returns to 0.
- **AC-005.3** (negative) Given a queued receipt whose PO line was fully received by another device meanwhile, When it syncs, Then it is not posted and is flagged for supervisor review.
- **AC-005.4** Given queued receipts, When the device is rebooted or the battery swapped before sync, Then no queued receipts are lost.

### US-006: Audit who received what
**As a** food-safety compliance officer, **I want** a complete record of who received what and when, kept for 7 years, **so that** we satisfy food-safety regulations and can trace any receipt.
Related: FR-026, FR-027

**Acceptance Criteria**
- **AC-006.1** Given any receipt, When it is created, edited, approved, rejected, posted or synced, Then an audit entry with user, device, PO/line, quantities, action and timestamps is stored.
- **AC-006.2** Given audit entries for a date range, When a compliance user searches by PO number, Then all matching entries are returned and can be exported to CSV.
- **AC-006.3** (negative) Given any user including administrators, When they attempt to modify or delete an audit entry, Then the action is not possible through the application.

### US-007: View receiving throughput (nice to have)
**As a** warehouse manager, **I want** to see pallets received per hour per warehouse, **so that** I can manage staffing during peaks.
Related: FR-019

**Acceptance Criteria**
- **AC-007.1** Given receipts posted today, When the manager opens the dashboard, Then pallets received per hour are shown for each warehouse, refreshed at least every 5 minutes (proposed — confirm).

## 6. Non-Functional Requirements
| ID | Category | Requirement | Priority |
|---|---|---|---|
| NFR-001 | Performance | PO line lookup after a scan shall complete within 2 seconds at p95 when online and within 1 second at p95 from the offline cache (proposed — confirm). | Must |
| NFR-002 | Performance | Online goods receipt posting to SAP shall complete (confirmation shown to user) within 5 seconds at p95 (proposed — confirm). | Must |
| NFR-003 | Scalability | The system shall support peak load of 2,000 pallets/day per warehouse across 4 warehouses (8,000 pallets/day total), with headroom for 2× that volume during peak season (headroom proposed — confirm). | Must |
| NFR-004 | Scalability | The system shall support ~120 named users, with up to 120 concurrent sessions (concurrency proposed — confirm). | Must |
| NFR-005 | Availability & reliability | Backend services shall be available 99.5% monthly during warehouse operating hours (proposed — confirm); the app shall continue to function offline during backend or network outages. | Must |
| NFR-006 | Availability & reliability | The offline queue shall guarantee zero loss of confirmed receipts; each receipt shall be posted to SAP exactly once (idempotent posting). | Must |
| NFR-007 | Availability & reliability | Queued receipts shall be synchronised within 2 minutes of connectivity being restored (proposed — confirm). | Should |
| NFR-008 | Security | Authentication shall use Azure AD SSO (OIDC/OAuth 2.0); authorisation shall be role-based from Azure AD groups. | Must |
| NFR-009 | Security | Data shall be encrypted in transit (TLS 1.2+) and at rest on the device and backend, including the offline queue and PO cache. | Must |
| NFR-010 | Security | Credentials used for SAP integration shall be stored in a managed secret store, never on handhelds. | Must |
| NFR-011 | Privacy & compliance | Audit records shall be retained for a minimum of 7 years to meet food-safety regulations, and shall be immutable (append-only, tamper-evident). | Must |
| NFR-012 | Privacy & compliance | Personal data stored (user identity in audit records) shall be limited to what is needed for traceability and handled per Northwind's data protection policy (applicable regime to be confirmed — Q-008). | Must |
| NFR-013 | Usability & accessibility | The app shall be usable on the Zebra TC52 with gloved hands in cold storage: touch targets ≥ 48×48 dp, high-contrast display, and scan-confirm-submit achievable in ≤ 3 taps for the standard (no-discrepancy) case (proposed — confirm). | Must |
| NFR-014 | Usability & accessibility | The app shall provide audible and haptic feedback on scan success and failure. | Should |
| NFR-015 | Usability & accessibility | The UI language shall be English (other languages to be confirmed — Q-009). | Should |
| NFR-016 | Observability | The system shall log integration errors and sync failures centrally and alert IT support when SAP posting failures exceed 5 in 15 minutes or the oldest queued receipt across devices exceeds 1 hour (proposed — confirm). | Should |
| NFR-017 | Maintainability & supportability | The discrepancy approval threshold (default 5%) and offline session duration shall be configurable by an administrator without an app redeploy. | Should |
| NFR-018 | Maintainability & supportability | The app shall be deployable and updatable to handhelds through Northwind's mobile device management (MDM) solution (see Q-010). | Should |
| NFR-019 | Interoperability | Goods receipt postings shall use SAP S/4HANA standard released interfaces (e.g. OData/BAPI for goods movements); the specific interface is a design decision subject to Northwind IT approval. | Must |

## 7. Business Rules
| ID | Rule |
|---|---|
| BR-001 | Discrepancy % = \|confirmed qty − expected open qty\| ÷ expected open qty × 100. |
| BR-002 | A receipt with discrepancy > 5% requires supervisor approval before posting to SAP; ≤ 5% posts without approval (boundary to be confirmed — Q-002). |
| BR-003 | Over-receipts and under-receipts are both subject to BR-002 (assumed — A-013). |
| BR-004 | A receipt may only be created against an open PO line. |
| BR-005 | Each pallet barcode may be posted only once against a given PO line. |
| BR-006 | A supervisor may not approve a discrepancy on their own receipt. |
| BR-007 | Audit records must be retained for at least 7 years and may not be altered or deleted. |

## 8. Data Requirements

**Receipt**
| Field | Description / Validation |
|---|---|
| Receipt ID | Unique ID generated on device (globally unique, used for idempotent posting) |
| Pallet barcode | Scanned or manually entered value; manual entry flagged |
| PO number / line | Must reference an open PO line |
| Material | From PO line |
| Expected quantity / UoM | Open quantity from PO line at time of scan |
| Confirmed quantity | Numeric, ≥ 0, in PO line unit of measure |
| Discrepancy % | Calculated per BR-001 |
| Status | Draft, Queued (offline), Pending approval, Posted, Failed, Rejected, Conflict |
| SAP material document number | Populated on successful posting |
| Warehouse, device ID, user ID | Captured automatically |
| Timestamps | Device capture time, server receipt time, SAP posting time |

**Approval**: receipt ID, supervisor ID, decision (approve/reject), reason (mandatory on reject), timestamp.

**Audit entry**: entry ID, receipt ID, action, user ID, device ID, warehouse, before/after values, device and server timestamps. Retention: ≥ 7 years, immutable.

**Cached PO line (device)**: PO number, line, material, description, ordered/received/open quantities, UoM, last refreshed time. Purged on logout or after 24 hours (proposed — confirm).

## 9. Integrations & Interfaces
| System | Direction | Purpose | Notes |
|---|---|---|---|
| SAP S/4HANA | Inbound to app | Retrieve open PO lines for each warehouse | Real-time lookup plus periodic cache refresh |
| SAP S/4HANA | Outbound from app | Post goods receipts against PO lines | Real-time when online; queued when offline; idempotent |
| Azure AD | Inbound to app | SSO authentication; role/group membership | Mandatory per Northwind IT |
| Zebra TC52 scanner | Device | Barcode capture | Via device scanning API |
| Mobile device management (MDM) | Outbound to device | App distribution and updates | Product to be confirmed (Q-010) |

## 10. Constraints
- Devices: Android Zebra TC52 handhelds (existing estate).
- ERP: SAP S/4HANA is the system of record for goods receipts.
- Identity: Azure AD SSO is mandatory (Northwind IT).
- Connectivity: Wi-Fi is unreliable in cold-storage areas; offline operation is required.
- Regulatory: food-safety regulations require a 7-year audit trail of receipts.
- Schedule: go-live before the Q3 peak season.

## 11. Assumptions
| ID | Assumption |
|---|---|
| A-001 | "~120 users" is the total across all 4 warehouses, including supervisors and managers. |
| A-002 | Only Zebra TC52 devices need to be supported for this release; the existing device count is sufficient. |
| A-003 | Offline operation requires a local cache of open PO lines; PO data can be pre-loaded when online. |
| A-004 | SAP S/4HANA already contains the POs and master data needed; no SAP process redesign is required beyond integration enablement. |
| A-005 | Roles (Receiver, Supervisor, Manager) can be mapped to Azure AD groups managed by Northwind IT. |
| A-006 | Users work at a single assigned warehouse; multi-warehouse access is an exception. |
| A-007 | A pallet barcode may identify a PO (or material) that maps to more than one open line. |
| A-008 | Some labels will be damaged or unreadable, especially in cold storage, so manual entry is needed. |
| A-009 | Users need confirmation of posting success to trust the system and stop paper backups. |
| A-010 | Segregation of duties for approvals is desirable for audit purposes. |
| A-011 | Users need visibility of offline status to know whether receipts have reached SAP. |
| A-012 | Compliance needs to retrieve audit records for regulatory inspections. |
| A-013 | The 5% threshold applies to both over- and under-receipt. |
| A-014 | Priorities not stated in the source were inferred: explicit statements ("must", "mandatory", core flow) = Must; inferred supporting features = Should; "would be nice" = Could; "maybe phase 2" = Won't. |
| A-015 | The 7-year retention may be satisfied by the app backend's audit store; SAP's own change documents are not assumed to meet the requirement on their own. |

## 12. Dependencies
- Northwind IT: Azure AD app registration and group setup for roles.
- Northwind SAP team: access to S/4HANA PO and goods-movement interfaces, test system, and authorisations for a technical integration user.
- Wi-Fi coverage outside cold-storage areas sufficient for sync.
- MDM availability for deploying the app to Zebra TC52 devices.
- Barcode label standard on inbound pallets (format and content) from suppliers — see Q-003.
- Availability of warehouse users and supervisors for UAT before the Q3 peak season.

## 13. Risks
| ID | Risk | Impact | Mitigation |
|---|---|---|---|
| R-001 | Offline receipts conflict with PO changes or receipts made by other devices before sync. | Incorrect stock or blocked postings | Conflict detection and supervisor review on sync (FR-024); frequent cache refresh (FR-021). |
| R-002 | Duplicate postings from retries or multiple devices scanning the same pallet. | Overstated inventory and financial errors | Idempotent posting with unique receipt IDs; duplicate detection (FR-014, NFR-006). |
| R-003 | Go-live slips past Q3 peak, forcing a cut-over during the busiest period. | Operational disruption | Confirm target date early (Q-001); phased rollout by warehouse; freeze window agreed. |
| R-004 | Inbound pallet barcodes do not reliably encode PO or material information. | Scan-to-PO matching fails; heavy manual entry | Confirm label formats early (Q-003); manual entry fallback (FR-009). |
| R-005 | SAP integration access or approvals delayed by IT governance. | Schedule slip | Engage SAP/IT team at project start; agree interface in design phase. |
| R-006 | Supervisor approval backlog during peak delays postings. | Stock not visible in SAP | Pending-approval list and alerts; configurable threshold (NFR-017). |
| R-007 | Cached sessions on shared handhelds allow misuse if a device is left logged in. | Incorrect attribution in audit trail | Session timeout, explicit logout, device-sharing policy (Q-004). |

## 14. Open Questions
| ID | Question | Related | Owner |
|---|---|---|---|
| Q-001 | What is the exact go-live date (and year) for "before Q3 peak season"? Is a phased rollout across the 4 warehouses acceptable? | G-004, R-003 | Northwind project sponsor |
| Q-002 | Is the approval threshold "over 5%" exclusive (5.0% posts without approval)? Does it apply to over- and under-receipts alike, and is it measured on quantity or value? | FR-015, BR-002, A-013 | Warehouse operations |
| Q-003 | What do inbound pallet barcodes encode (PO number, SSCC, GTIN/material)? Which symbologies (e.g. GS1-128, QR)? | FR-005, FR-006, R-004 | Warehouse operations / suppliers |
| Q-004 | Are handhelds shared between users across shifts? What offline session duration is acceptable (12 hours proposed)? | FR-004, R-007 | Northwind IT |
| Q-005 | What target mismatch rate defines success (≤ 0.5% proposed) and how will it be measured? | G-001 | Warehouse operations |
| Q-006 | Should the throughput dashboard be part of go-live or a later phase? Which metrics beyond pallets/hour are required? | FR-019 | Warehouse managers |
| Q-007 | What performance and availability targets are required (proposed: 2 s lookup, 5 s posting, 99.5% availability)? | NFR-001, NFR-002, NFR-005 | Northwind IT |
| Q-008 | Which specific food-safety regulation(s) apply, and do they impose requirements beyond 7-year retention (e.g. lot/batch, temperature, expiry capture)? Which data-protection regime applies to user data? | NFR-011, NFR-012 | Compliance |
| Q-009 | Are languages other than English required for warehouse staff? | NFR-015 | Warehouse operations |
| Q-010 | Which MDM solution manages the Zebra TC52 devices? | NFR-018 | Northwind IT |
| Q-011 | Do receipts need to capture batch/lot numbers, expiry dates or storage location for food items? | Section 8 | Warehouse operations / Compliance |
| Q-012 | Who can view and export audit records, and is there a required format for regulatory inspection? | FR-027 | Compliance |
| Q-013 | Is there a hosting preference for the backend (e.g. Azure, given Azure AD) and any accessibility standard to meet? | NFR-008, NFR-013 | Northwind IT |

## 15. Traceability Matrix
| Requirement | Source | User Story | Acceptance Criteria |
|---|---|---|---|
| FR-001 | warehouse_meeting_notes.txt ("SSO with Azure AD is mandatory") | US-001 | AC-001.1, AC-001.2 |
| FR-002 | warehouse_meeting_notes.txt (roles implied) / A-005 | US-001 | AC-001.1, AC-001.2 |
| FR-003 | A-006 | US-001 | AC-001.1 |
| FR-004 | warehouse_meeting_notes.txt (offline in cold storage) | US-001 | AC-001.3, AC-001.4 |
| FR-005 | warehouse_meeting_notes.txt ("scan barcodes when receiving pallets") | US-002 | AC-002.1 |
| FR-006 | warehouse_meeting_notes.txt ("scan -> shows PO line") | US-002 | AC-002.1 |
| FR-007 | Inferred negative path | US-002 | AC-002.2 |
| FR-008 | A-007 | US-002 | AC-002.3 |
| FR-009 | A-008 | US-002 | AC-002.4 |
| FR-010 | warehouse_meeting_notes.txt ("confirm qty") | US-003 | AC-003.1 |
| FR-011 | warehouse_meeting_notes.txt ("pushes goods receipt to SAP in real time") | US-003 | AC-003.1 |
| FR-012 | A-009 | US-003 | AC-003.1, AC-003.2 |
| FR-013 | G-001 | US-003 | AC-003.2 |
| FR-014 | G-001, R-002 | US-003 | AC-003.3 |
| FR-015 | warehouse_meeting_notes.txt ("supervisors approve discrepancies over 5%") | US-004 | AC-004.1, AC-004.2 |
| FR-016 | warehouse_meeting_notes.txt | US-004 | AC-004.1 |
| FR-017 | warehouse_meeting_notes.txt | US-004 | AC-004.3, AC-004.4 |
| FR-018 | A-010 | US-004 | AC-004.5 |
| FR-019 | warehouse_meeting_notes.txt ("dashboard ... would be nice") | US-007 | AC-007.1 |
| FR-020 | warehouse_meeting_notes.txt ("keep working and sync later") | US-005 | AC-005.1 |
| FR-021 | A-003 | US-005 | AC-005.1 |
| FR-022 | warehouse_meeting_notes.txt ("sync later") | US-005 | AC-005.2 |
| FR-023 | A-011 | US-005 | AC-005.1, AC-005.2 |
| FR-024 | R-001 | US-005 | AC-005.3 |
| FR-025 | Inferred (offline need) | US-005 | AC-005.4 |
| FR-026 | warehouse_meeting_notes.txt ("audit trail of who received what, 7 years") | US-006 | AC-006.1, AC-006.3 |
| FR-027 | A-012 | US-006 | AC-006.2 |
| FR-028 | warehouse_meeting_notes.txt ("labels printing maybe phase 2") | — (Won't) | — |

## 16. Source References
- File: `D:/AI_EDYODA/Lomesh/FDE/requirements-doc-generator-workspace/inputs/eval-file-path/warehouse_meeting_notes.txt` — "Kickoff call notes - Northwind Logistics / inventory app (rough, typed during call)". Undated; all items in this document derive from it or are marked as assumptions/proposals.
- The Azure AD SSO mandate is attributed in the notes to Northwind IT ("Ravi (IT)").
