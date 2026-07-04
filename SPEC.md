# Product Specification — eParole (Karnataka State Prisons)

## Purpose

An end-to-end digital replacement for Karnataka State Prisons' parole
paper trail. Families and convicts submit applications online (or via
a Case Worker at a prison desk); every hand-off through the prison
hierarchy, police verification, HQ chain, and post-release surrender
tracking is captured with an audit-quality event log; every approval
carries a legally admissible **digital signature**; every downstream
stakeholder (DG P&CS, DC/DM, CJM/CMM, DLSA, COP/DSP, SHO) receives an
automatic copy of the order the moment it's issued.

Three workflow types are supported:

1. **Ordinary Parole** — the standard 15–30 day home leave.
2. **Ordinary Parole Extension** — a top-up to an already-granted
   ordinary parole; no fresh police verification.
3. **Emergency Parole** — expedited, decided at prison level by the
   Chief Superintendent; SHO-only police verification.

The system also carries the tail of every workflow: **surrender
tracking**, and automatic **FIR-trigger** notifications when a
prisoner fails to return on time.

---

## Two audiences, one system

eParole has two distinct front doors:

### 1. Public applicant portal (`apply.eparole.karnataka.gov.in`)
- Registration by mobile OTP + Aadhaar (verification is initially a
  **stub facade** — see §9 for the same rationale as eSign).
- Submit ordinary / extension / emergency application.
- Track application status.
- Furnish surety details.
- Receive endorsement / release / rejection orders as signed PDFs.
- View surrender-date reminders.

### 2. Internal staff portal (`eparole.ksp.gov.in`, KSWAN-only)
- Prison-side chain: Case Worker → Jailor → ASP → Superintendent →
  Chief Superintendent.
- HQ-side chain: HQ Case Worker → Office Superintendent → HQ ASP →
  AIG → DG (P&CS).
- Police-side: Commissioner of Police / District SP → SHO.
- Dashboards and reports for each level.
- Case-worker desk mode: submit an application on behalf of a
  walk-in family.

Both portals hit the same FastAPI backend; roles route the user to
the right UI on login.

---

## Users & Roles

### Applicant (external)
- Verifies identity at signup via mobile OTP + Aadhaar linkage.
- Can only see their own applications (strict `applicant_id`
  isolation, VAPT-style).
- Cannot log into the staff portal.

### Case Worker (Prison) — `case_worker`
- Registers walk-in applications from families.
- Scrutinizes documents.
- Handles Step 2 of every workflow.
- Belongs to exactly one Prison.

### Jailor — `jailor`
- Reviews Step 3 verification; forwards to ASP.
- Belongs to one Prison.

### Assistant Superintendent of Prisons — `asp`
- Reviews Step 3 verification; forwards to Superintendent.

### Superintendent — `superintendent`
- Reviews Step 3 verification; forwards to Chief Superintendent.

### Chief Superintendent — `chief_superintendent`
- **Final prison-level authority**.
- For Ordinary: decides eligibility → routes to Police Verification.
- For Extension: forwards to HQ with a recommendation.
- For Emergency: **approves / rejects directly** (no HQ chain).
- Executes release orders and issues endorsements to applicants.
- Notifies surrender / lodges FIR if surrender missed.

### HQ Case Worker — `hq_case_worker`
- First-line scrutiny at DG Office for Ordinary and Extension flows.

### Office Superintendent — `office_superintendent`
- Second-line examination at DG Office.

### HQ ASP — `hq_asp`
- Third-line verification at DG Office.

### Additional Inspector General — `aig`
- Recommendation stage at DG Office.

### DG (P&CS) — `dg_pcs`
- **Final approver** for Ordinary and Extension.
- Digitally signs the release / rejection order.

### Commissioner of Police / District SP — `commissioner_sp`
- Receives police verification request for Ordinary parole.
- Delegates to SHO.

### SHO (Station House Officer) — `sho`
- Executes ground verification for both Ordinary and Emergency.
- Submits the "Favourable / Not Favourable" recommendation.

### Copy-marking recipients (read-only stakeholders)
Not full accounts — they receive signed-PDF email/portal
notifications only. If they log in later, they get a signed-PDF
inbox view.
- Deputy Commissioner & District Magistrate (`dc_dm`)
- Chief Judicial Magistrate / Chief Metropolitan Magistrate
  (`cjm_cmm`)
- District Legal Services Authority (`dlsa`)

### Super Admin — `super_admin`
- System operator. One at Prisons HQ. Can manage users, prisons,
  role assignments; cannot approve workflow items.

---

## Feature Areas

### 1. Master Data
- **Prisons**: Central Prison Bengaluru, District Prisons (30+),
  Sub-jails. Seeded once from the KSP prisons directory.
- **Prisoners**: registration number (unique per prison),
  personal details, sentence, imprisonment dates, offence
  summary. Deduplicated on `(prison_id, registration_no)`.
- **Districts + Police Stations**: for routing police verification.
  Reuse the same `All District CEN_PS.xlsx`-shaped seed as
  CyberFraud (same 44 PSes).
- **Users**: staff accounts per role. Auto-generated username
  pattern `<prison_code>_<role>` for prison staff;
  `hq_<role>_<n>` for HQ; `<ps_code>_sho` for police.

### 2. Application Submission
- **Applicant portal path**: family logs in, picks the prisoner
  (by prison + registration number, verified against master),
  fills the application form, uploads supporting documents,
  submits.
- **CW desk path**: Case Worker logs in, fills the same form
  on behalf of a walk-in family, uploads the physical docs
  (scanned), submits.
- **Application types**:
  - Ordinary parole — number of days requested, reason category
    (family emergency, education, agricultural work, etc.).
  - Ordinary extension — reference to an active ordinary parole,
    additional days requested, reason.
  - Emergency parole — reason (death in family, serious illness,
    childbirth), max 15 days.
- **Supporting documents**: applicant ID, prisoner ID, reason
  proof (death certificate / medical / etc.). All stored as
  PDF/JPEG on the server filesystem.

### 3. Prison-Side Workflow (Steps 2–4)
- Case Worker: register + scrutinize → forward to Jailor.
- Jailor: verify eligibility → forward to ASP.
- ASP: verify → forward to Superintendent.
- Superintendent: verify → forward to Chief Superintendent.
- Chief Superintendent: final prison-level verification.
  - If **ineligible**: endorsement issued to applicant, process
    ends. Copy-marked to DC/DM, COP/DSP.
  - If **eligible**: routes to next stage (Police Verification for
    Ordinary/Emergency, HQ chain for Extension).

Every hand-off writes an `application_event` row with the
reviewer, timestamp, remarks, decision, and digital signature.

### 4. Police Verification

| Workflow | Route |
|---|---|
| Ordinary | Chief Supt → COP/District SP → SHO → back to COP/DSP → back to Chief Supt |
| Extension | **Skipped** — not required |
| Emergency | Chief Supt → SHO direct → back to Chief Supt |

The verification carries a recommendation (`favourable` /
`not_favourable`) + free-text remarks. All copy-marking recipients
receive the police report as a signed PDF.

### 5. Sureties (Ordinary + Emergency)
- 2 personal sureties (name, address, relation to convict,
  ID proof, contact).
- 2 cash sureties (name, address, amount, receipt reference).
- Case Worker verifies + attaches affidavits.
- Not required for Ordinary Extension (already released).

### 6. HQ Workflow (Ordinary + Extension only)
- HQ Case Worker: initial scrutiny.
- Office Superintendent: examination.
- HQ ASP: verification.
- AIG: recommendation with remarks.
- DG (P&CS): final approval / rejection.

Each step captures reviewer, timestamp, remarks, decision, digital
signature. AIG's recommendation is advisory; DG can override.

### 7. Release / Endorsement / Copy Marking
- **Approved** (Ordinary/Extension): DG (P&CS) digitally signs the
  release order PDF. Order sent to Chief Superintendent. Copy-
  marked to DC/DM, COP/DSP.
- **Approved** (Emergency): Chief Superintendent signs the release
  order PDF directly.
- **Rejected**: rejection endorsement generated, signed by DG (or
  Chief Supt for Emergency), issued to applicant. Copy-marked to
  DC/DM, COP/DSP.
- Chief Superintendent physically releases the prisoner and marks
  release in the system. Full copy-marking chain fires: DG P&CS,
  COP/DSP, SHO, DC/DM, CJM/CMM, DLSA. Each recipient gets a
  signed-PDF notification.

### 8. Surrender Tracking (Post-Release)
- Every released parole has an `expected_surrender_date`
  (release_date + days_granted).
- On the expected date:
  - If prisoner is surrendered back → mark surrendered, close
    application. Copy-mark full chain.
  - If prisoner is NOT surrendered → auto-flag as **overdue**;
    system triggers "Lodge FIR against prisoner + surety members"
    workflow. Copy-mark full chain.
- A daily background job fires at 00:15 IST to sweep for missed
  surrenders and create the FIR-lodge tasks in the Chief Supt's
  queue.

### 9. Digital Signatures
**Kickoff decision (2026-07-04): eSign and Aadhaar verification ship
as facades initially, integrated with real gateways later.**

- Every approval / rejection / order-issue action calls into an
  `ESignProvider` interface. The MVP implementation is a **stub
  provider** that records timestamp + user_id + SHA-256 of the
  document + a synthetic `signature_txn_id` (`stub-<uuid>`).
- The interface is designed against the real eventual providers so
  the swap is a config change:
  - **Aadhaar eSign** (IT Act 2000 §3A/5A — the KSP's intended
    long-term mechanism).
  - **Class 3 DSC via emsigner** (browser plugin, hardware token) —
    fallback for staff without Aadhaar-linked mobiles.
- Same output shape from every provider: signed PDF path + hash +
  provider-specific txn id → stored in `signature_records`.
- The `/sign/verify/{id}` public endpoint works day one against the
  stub provider (returns "verified — stub signature"); once real
  providers land it validates against the CCA root.

### 10. Dashboards & Reports
- **Applicant dashboard**: my applications, status timeline,
  signed order downloads.
- **Case Worker dashboard**: pending in my queue, overdue
  surrenders in my prison.
- **Chief Superintendent dashboard**: prison-wide throughput,
  pending items by age, surrender compliance rate.
- **HQ / DG dashboard**: state-wide throughput, pending at each
  HQ stage with age, per-prison heat map, per-district trends.
- **Police dashboards**: pending verifications by PS, average
  turnaround.
- **PDF reports**: daily submission status per prison, monthly
  compliance report, per-application "file view" showing the
  full audit chain with all signatures visible.

---

## Business Rules

1. **Prisoner uniqueness**: `(prison_id, registration_no)` is
   unique across the system.
2. **One active parole at a time** per prisoner. New application
   is blocked while any prior application is in `RELEASED` state
   and awaiting surrender.
3. **Extension prerequisite**: an ordinary-extension application
   requires a linked ordinary-parole application in `RELEASED`
   state.
4. **Days cap**: max 30 days for Ordinary, max 30 for Extension,
   max 15 for Emergency (configurable per prison).
5. **Surety count**: exactly 2 personal + 2 cash (both required)
   before HQ forwarding for Ordinary, before Chief Supt approval
   for Emergency.
6. **Signature required**: no state transition proceeds without a
   valid signature on the outgoing event.
7. **Immutable events**: `application_event` rows are append-only;
   no updates, no deletes.
8. **Data isolation (applicant)**: an applicant sees only their
   own applications by `applicant_id`.
9. **Data isolation (prison staff)**: staff sees only their own
   prison's applications by `prison_id`. HQ and Police sees
   everything routed to their stage.
10. **FIR auto-trigger**: overdue surrender creates a
    `FIR_LODGE_PENDING` task in the Chief Supt's queue; no
    automatic FIR filing without human confirmation.

---

## Non-Functional Requirements

- **Availability**: 99% within business hours. Backups nightly.
- **Concurrency**: expected ≤ 500 concurrent staff sessions
  state-wide, ≤ 2000 concurrent applicant sessions in peak
  festival season.
- **Public exposure**: applicant portal is internet-facing —
  needs WAF, rate limiting, CAPTCHA on signup and login,
  aggressive input validation, DDoS mitigation via reverse
  proxy CDN.
- **Legal**: signatures must comply with IT Act 2000; audit logs
  must be immutable and admissible.
- **Data retention**: parole records retained 25 years per
  Karnataka Prisons Manual; surrender + FIR records permanently.
- **Multilingual UI**: applicant portal in English + Kannada
  (staff portal English only for MVP).
- **Accessibility**: WCAG 2.1 AA on applicant portal.
