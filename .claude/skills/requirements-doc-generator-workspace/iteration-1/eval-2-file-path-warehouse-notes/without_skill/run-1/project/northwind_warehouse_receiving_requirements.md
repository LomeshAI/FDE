# Requirements Document: Mobile Warehouse Receiving App

**Client:** Northwind Logistics
**Source:** Kickoff call notes (warehouse_meeting_notes.txt)
**Status:** Draft v0.1
**Date:** 2026-12-21

---

## 1. Introduction

### 1.1 Purpose
This document defines the requirements for a mobile inventory receiving application for Northwind Logistics warehouse staff. It replaces the current paper-based receiving process with barcode scanning on Android handhelds and real-time goods receipt posting to SAP S/4HANA.

### 1.2 Background and Problem Statement
Warehouse staff currently record pallet receipts on paper and re-key them into SAP S/4 at the end of each shift. This causes data-entry errors, with roughly a **3% mismatch rate** between physical receipts and ERP records, and delays inventory visibility until end of shift.

### 1.3 Goals
| ID | Goal | Measure of success |
|----|------|--------------------|
| G-1 | Remove manual re-keying of receipts | 100% of receipts posted from the app; no end-of-shift re-entry |
| G-2 | Lower receiving data errors | Mismatch rate below 0.5% (from about 3%); target to be confirmed |
| G-3 | Real-time inventory visibility | Goods receipts appear in SAP within 1 minute of confirmation when online |
| G-4 | Regulatory compliance | Complete audit trail kept for 7 years |
| G-5 | Live before peak | In production at all 4 warehouses before Q3 peak season |

### 1.4 Scope

**In scope (Phase 1)**
- Android mobile app for Zebra TC52 handhelds
- Barcode scanning of inbound pallets, linked to SAP purchase order (PO) lines
- Quantity confirmation and real-time goods receipt (GR) posting to SAP S/4
- Offline operation with later synchronisation (cold-storage areas)
- Supervisor approval workflow for discrepancies over 5%
- Azure AD single sign-on
- Audit trail with 7-year retention

**Candidate / later phases**
- Label printing (Phase 2)
- Manager dashboard for receiving throughput per hour ("nice to have"; phase to be confirmed)

**Out of scope**
- Outbound / picking / shipping processes
- Inventory counts, put-away and transfers (unless confirmed later)
- Changes to SAP S/4 master data processes
- Non-Zebra or iOS devices

### 1.5 Stakeholders
| Role | Interest |
|------|----------|
| Warehouse receiving staff (~120 users) | Primary app users |
| Warehouse supervisors | Approve discrepancies |
| Warehouse / operations managers | Throughput visibility (dashboard) |
| Ravi, IT | Identity, integration, infrastructure; requires Azure AD SSO |
| Quality / food safety compliance | Audit trail and retention |
| SAP / ERP team | Goods receipt integration |

### 1.6 Definitions
| Term | Meaning |
|------|---------|
| GR | Goods Receipt: SAP posting that records receipt of goods against a PO (movement type 101) |
| PO | Purchase Order |
| Discrepancy | Difference between the quantity received and the expected PO line quantity |
| Sync queue | Local store of transactions captured offline, waiting to be posted |

---

## 2. User Roles

| Role | Description | Key permissions |
|------|-------------|-----------------|
| Receiver | Warehouse staff receiving pallets | Scan, view PO lines, confirm quantities, submit receipts |
| Supervisor | Shift / area supervisor | All Receiver permissions plus approve or reject discrepancies over 5% |
| Manager | Warehouse or operations manager | View dashboards and reports (when delivered) |
| Administrator | IT / system admin | Manage configuration, warehouses, role mapping, thresholds |

Roles are assigned through Azure AD groups.

---

## 3. Functional Requirements

Priority uses MoSCoW: **M** = Must, **S** = Should, **C** = Could, **W** = Won't (this phase).

### 3.1 Authentication and Access
| ID | Requirement | Priority |
|----|-------------|----------|
| FR-01 | Users must sign in through Azure AD single sign-on. No local app accounts. | M |
| FR-02 | The app must map Azure AD groups to roles (Receiver, Supervisor, Manager, Admin). | M |
| FR-03 | The app should support shared devices: quick user switching and auto-logout after a configurable idle time. | S |
| FR-04 | Users must be able to keep working offline after signing in, within a configurable token or session grace period. | M |
| FR-05 | Each user is limited to the warehouses they are assigned to. | S |

### 3.2 Receiving and Scanning
| ID | Requirement | Priority |
|----|-------------|----------|
| FR-10 | The app must scan pallet and PO barcodes with the Zebra TC52 built-in scanner (DataWedge / EMDK). | M |
| FR-11 | After a scan, the app must find and show the matching PO and PO line(s): material, description, expected quantity, unit of measure, quantity still open. | M |
| FR-12 | The user must confirm or edit the received quantity before submitting. | M |
| FR-13 | The app must support manual entry of a PO or material number when a barcode can't be read. | S |
| FR-14 | The app must reject or warn on invalid scans: unknown barcode, PO closed, wrong warehouse, line already fully received. | M |
| FR-15 | The app should capture batch / lot number and best-before or expiry date where the material needs them (food safety). | S |
| FR-16 | The app could let users attach a photo (for example, damaged pallets) to a receipt or discrepancy. | C |
| FR-17 | The app should support receiving several pallets against one PO line in one session. | S |

### 3.3 SAP S/4 Goods Receipt Integration
| ID | Requirement | Priority |
|----|-------------|----------|
| FR-20 | Confirmed receipts within tolerance must be posted to SAP S/4 as goods receipts in real time when the device is online. | M |
| FR-21 | The app must show posting status for each receipt: pending, posted (with SAP material document number), failed (with reason). | M |
| FR-22 | Failed postings must be retried automatically. Persistent failures must be flagged for user or supervisor action. | M |
| FR-23 | Posting must be idempotent: a receipt must never be posted twice, including after offline sync or retries. | M |
| FR-24 | PO data must be pulled from SAP. A local cache must be kept for offline lookup. | M |

### 3.4 Offline Operation and Synchronisation
| ID | Requirement | Priority |
|----|-------------|----------|
| FR-30 | The app must stay fully usable for scanning and quantity confirmation when Wi-Fi is lost (for example, in cold storage). | M |
| FR-31 | Offline transactions must be stored on the device in a persistent, encrypted queue that survives app restarts and battery swaps. | M |
| FR-32 | When connectivity returns, queued transactions must sync automatically in capture order. | M |
| FR-33 | The app must clearly show online/offline status and how many transactions are waiting to sync. | M |
| FR-34 | Open POs for the user's warehouse must be pre-cached so PO lines can be looked up offline. | M |
| FR-35 | Sync conflicts (for example, PO changed or closed in SAP while the device was offline) must be detected and sent to a supervisor to resolve. They must not be dropped silently. | M |

### 3.5 Discrepancy Approval
| ID | Requirement | Priority |
|----|-------------|----------|
| FR-40 | If the received quantity differs from the expected PO line quantity by **more than 5%**, the receipt must be held and not posted until a supervisor approves it. | M |
| FR-41 | The 5% threshold must be configurable (globally and, if needed, per warehouse). | S |
| FR-42 | Receivers must pick a reason code for a discrepancy and can add a comment. | S |
| FR-43 | Supervisors must see a queue of pending discrepancies and approve or reject each one with a comment. | M |
| FR-44 | Supervisors should get a notification when a discrepancy is waiting. | S |
| FR-45 | Approved discrepancies post to SAP. Rejected ones go back to the receiver for recount or correction. | M |
| FR-46 | Discrepancies of 5% or less post without approval but are still recorded. | M |

### 3.6 Audit Trail
| ID | Requirement | Priority |
|----|-------------|----------|
| FR-50 | The system must record every receiving event: user, device, warehouse, timestamp (device time and server time), PO / line, scanned barcode, quantities, batch/lot, SAP document number. | M |
| FR-51 | The system must record every approval, rejection, edit, sync and posting failure with the acting user. | M |
| FR-52 | Audit records must be immutable (append-only, tamper-evident). | M |
| FR-53 | Audit records must be kept for **7 years** (food safety regulations). | M |
| FR-54 | Authorised users must be able to search and export audit records (for example, by PO, date, user, batch) for regulatory inspections. | S |

### 3.7 Manager Dashboard (Nice to have)
| ID | Requirement | Priority |
|----|-------------|----------|
| FR-60 | Show receiving throughput (pallets per hour) for each warehouse. | C |
| FR-61 | Show pending discrepancies, sync backlog and posting failures. | C |
| FR-62 | Filter by warehouse, date range and shift. | C |

### 3.8 Label Printing (Phase 2)
| ID | Requirement | Priority |
|----|-------------|----------|
| FR-70 | Print pallet / GR labels to networked Zebra label printers after receipt. | W (Phase 2) |

### 3.9 Administration
| ID | Requirement | Priority |
|----|-------------|----------|
| FR-80 | Admins can configure warehouses, discrepancy thresholds, reason codes and the role-to-group mapping. | S |
| FR-81 | App deployment and updates are managed through the client's MDM (for example, Zebra StageNow / SOTI / Intune); to be confirmed. | S |

---

## 4. Non-Functional Requirements

| ID | Category | Requirement |
|----|----------|-------------|
| NFR-01 | Capacity | Support 4 warehouses, ~120 named users and peak volume of ~2,000 pallets/day per warehouse (~8,000/day total). Design for at least 2x headroom. |
| NFR-02 | Performance | Scan-to-PO-line display ≤ 2 seconds online and ≤ 1 second from local cache. |
| NFR-03 | Performance | GR posted to SAP ≤ 60 seconds after confirmation when online (excluding receipts held for approval). |
| NFR-04 | Offline | Hold at least one full shift of transactions offline (for example, ≥ 1,000 per device) with no data loss. |
| NFR-05 | Availability | Backend available 99.5% during operating hours; the app keeps working offline during backend outages. |
| NFR-06 | Security | Azure AD SSO (OIDC/OAuth 2.0); TLS 1.2+ in transit; on-device data encrypted at rest; least-privilege SAP service account. |
| NFR-07 | Data integrity | Exactly-once posting to SAP; no lost or duplicated receipts. |
| NFR-08 | Compliance | 7-year immutable audit retention; supports food-safety traceability (for example, FSMA / local equivalent; to be confirmed). |
| NFR-09 | Usability | Usable with gloves in cold storage: large touch targets, scan-first flow, minimal typing, high-contrast display; audible / haptic scan feedback. |
| NFR-10 | Device | Runs on Zebra TC52 at the client's Android version; works across shift-long battery use. |
| NFR-11 | Environment | Works reliably in cold storage; tolerates intermittent Wi-Fi. |
| NFR-12 | Observability | Central logging and monitoring of sync backlog, posting errors and device health, with alerts. |
| NFR-13 | Maintainability | Thresholds and reason codes configurable without an app release. |

---

## 5. User Stories and Acceptance Criteria

**US-01: Receive a pallet (online)**
As a receiver, I want to scan a pallet and confirm its quantity so that the goods receipt is posted to SAP right away.
- Given I am signed in and online, when I scan a valid pallet/PO barcode, then the matching PO line shows within 2 seconds.
- When I confirm a quantity within 5% of expected, then a GR is posted to SAP and I see the SAP document number.

**US-02: Receive offline**
As a receiver in cold storage, I want to keep scanning when Wi-Fi drops so that my work isn't interrupted.
- Given the device is offline, when I scan and confirm a receipt, then it is saved locally and the pending-sync counter goes up.
- When connectivity returns, then queued receipts post automatically with no duplicates.

**US-03: Discrepancy over threshold**
As a receiver, I want quantities that differ by more than 5% to go to a supervisor so that errors are caught before posting.
- Given expected quantity 100, when I enter 94, then the receipt is held for approval and I must choose a reason code.
- Given expected quantity 100, when I enter 96, then the receipt posts without approval.

**US-04: Approve a discrepancy**
As a supervisor, I want to review and approve or reject held receipts so that only verified quantities reach SAP.
- When I approve, then the GR posts and my approval is written to the audit log.
- When I reject, then the receipt goes back to the receiver with my comment.

**US-05: Sign in with SSO**
As a user, I want to sign in with my company Azure AD account so that I don't need another password.

**US-06: Audit lookup**
As a compliance officer, I want to find every receipt for a batch or PO so that I can answer food-safety inspections.
- Records from up to 7 years ago can be found and exported.

**US-07: Throughput dashboard (Could)**
As a manager, I want to see pallets received per hour for each warehouse so that I can plan staffing.

---

## 6. Process Flow (Phase 1)

1. Receiver signs in (Azure AD SSO) and selects or is assigned a warehouse.
2. Receiver scans the pallet/PO barcode.
3. App shows the PO line (from SAP, or from the cache if offline).
4. Receiver confirms or enters the quantity (plus batch/expiry if required).
5. App calculates the variance:
   - ≤ 5%: queue for posting.
   - > 5%: capture reason code; send to the supervisor approval queue.
6. When online, the posting service sends the GR to SAP S/4. If offline, it is queued and synced later.
7. SAP document number and status are returned and shown to the user.
8. Every step is written to the audit log.

---

## 7. Integration and Technical Considerations

- **SAP S/4HANA:** GR posting through standard APIs (for example, OData API_MATERIAL_DOCUMENT_SRV or BAPI_GOODSRECEIPT_CREATE). PO read through API_PURCHASEORDER_PROCESS_SRV or similar. Need to confirm the S/4 version (cloud vs on-premise), middleware (SAP BTP / CPI / other) and network path.
- **Azure AD:** OIDC with MSAL for Android; group claims for roles. May need to consider a shared-device mode.
- **Zebra TC52:** DataWedge intents for scanning; MDM for deployment.
- **Backend / middleware:** Recommended, to handle the sync queue, idempotency, approval workflow, audit storage and dashboard data, rather than having devices call SAP directly. To be decided.
- **Audit storage:** WORM / immutable storage with a 7-year retention policy.

---

## 8. Assumptions

1. Each pallet carries a barcode (SSCC or similar) that can be linked to a PO and PO line, or the PO number is printed on delivery documents. *Barcode formats need to be confirmed.*
2. "Discrepancy over 5%" means the absolute variance from the expected (open) PO line quantity, in either direction (over or under).
3. Approved receipts post the actual received quantity.
4. All 4 warehouses use the same SAP S/4 instance and the same receiving process.
5. The existing Zebra TC52 fleet is enough; no new hardware is needed for Phase 1.
6. The Wi-Fi gaps are limited to known zones (cold storage), and the devices reconnect within the shift.
7. "Before Q3 peak season" means production go-live by end of June 2027 (to be confirmed).

---

## 9. Risks

| ID | Risk | Impact | Mitigation |
|----|------|--------|------------|
| R-1 | Offline postings conflict with SAP changes (PO closed or changed) | Failed or wrong GRs | Conflict detection; supervisor resolution queue; short cache refresh |
| R-2 | Duplicate GR postings after retries or sync | Inventory overstated | Idempotency keys; reconciliation report |
| R-3 | SAP integration complexity or access delays | Schedule slip | Engage the SAP team early; agree the API approach in discovery |
| R-4 | Tight timeline to Q3 peak | Go-live during peak is risky | Phased rollout (pilot at 1 warehouse); code freeze before peak |
| R-5 | Cold environment and gloves hurt usability | Slow adoption, errors | On-site UX testing in cold storage |
| R-6 | Offline token expiry blocks users | Work stops | Offline session grace period agreed with IT security |
| R-7 | Audit data volume over 7 years | Storage cost | Tiered or archival storage |

---

## 10. Open Questions

1. Which barcode symbologies and formats are on inbound pallets (SSCC-18, GS1-128, vendor-specific)? Does the barcode identify the PO, or must the user scan or select the PO separately?
2. SAP S/4 deployment (on-premise / RISE / public cloud) and preferred integration layer (BTP/CPI, PI/PO, direct OData)?
3. Is the 5% threshold the same for all materials and warehouses? Does it apply to over-receipt, under-receipt or both? Is there an absolute quantity threshold too?
4. Can a supervisor approve from the handheld, or do they also need a web or desktop view?
5. Which food safety regulation applies (FSMA, EU 178/2002, other)? Is batch/lot and expiry capture mandatory?
6. Is the manager dashboard in Phase 1 or later? Where should it live (web app, Power BI, SAP analytics)?
7. Label printing in Phase 2: which printers and label formats?
8. Exact go-live date and rollout plan (big bang vs phased by warehouse)?
9. Which MDM is used to manage the TC52 fleet? What Android version do the devices run?
10. Are devices shared between shifts (shared-device sign-in)?
11. Are partial receipts or multiple deliveries per PO line expected?
12. Should returns or rejected (damaged) goods be handled in this app?

---

## 11. Proposed Release Plan (Indicative)

| Phase | Content |
|-------|---------|
| Phase 1 (MVP, pre-Q3 peak) | SSO, scanning, PO lookup, quantity confirmation, real-time GR posting, offline sync, discrepancy approval, audit trail |
| Phase 1.1 (optional) | Manager throughput dashboard |
| Phase 2 | Label printing; further enhancements |

---

## 12. Traceability to Source Notes

| Source note | Requirement(s) |
|-------------|----------------|
| Mobile app on Zebra TC52 to scan barcodes when receiving | FR-10–FR-17, NFR-10 |
| Paper + re-keying, ~3% mismatch | G-1, G-2 |
| Scan → PO line → confirm qty → real-time GR to SAP | FR-11, FR-12, FR-20–FR-24 |
| Wi-Fi drops in cold storage, keep working and sync later | FR-30–FR-35, NFR-04, NFR-11 |
| Supervisors approve discrepancies over 5% | FR-40–FR-46 |
| 4 warehouses, ~120 users, 2,000 pallets/day per warehouse | NFR-01 |
| Azure AD SSO mandatory (Ravi, IT) | FR-01, FR-02, NFR-06 |
| Label printing maybe Phase 2 | FR-70 |
| Manager throughput dashboard, nice to have | FR-60–FR-62 |
| Audit trail 7 years (food safety) | FR-50–FR-54, NFR-08 |
| Go-live before Q3 peak | G-5, R-4, Section 11 |
