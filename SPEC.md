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
- **Prisoners**: **NOT owned by eParole** — served through the
  `PrisonerRegistry` facade backed by NIC's upstream ePrisons
  system (see §11). Every prisoner-related section of the
  application form (Personal Details, Case Details, Remission,
  Punishment, Sentence Calculation) is a read-only projection
  from ePrisons.
- **Districts + Police Stations**: for routing police verification.
  Reuse the same `All District CEN_PS.xlsx`-shaped seed as
  CyberFraud (same 44 PSes).
- **Users**: staff accounts per role. Auto-generated username
  pattern `<prison_code>_<role>` for prison staff;
  `hq_<role>_<n>` for HQ; `<ps_code>_sho` for police.

### 2. Application Submission

**Primary flow — Jailor-driven** (matches NIC's e-Parole shape,
see screenshots reviewed on 2026-07-04):

  1. Jailor logs in, lands on the **Eligible Prisoners** list —
     paginated grid of prisoners eligible for parole/farlough/interim
     bail, scoped to the Jailor's prison. Columns: PID, JID No, Jail,
     Prisoner Name, Father Name, Gender, Age, Last Parole Date, Action.
     Populated from `PrisonerRegistry.list_eligible(jail_code=…)`.
  2. Advance Search across name / JID / PID.
  3. Jailor clicks Action on a prisoner. If the prisoner has prior
     applications, a **Previous Applied Applications** modal shows
     the movement history (Forward By → Forward To → Dated → Feedback
     → Application Status). Jailor either opens an existing draft or
     clicks **New Application**.
  4. New Application opens the form with these sections:
     - **Personal Details** *(readonly, from ePrisons)*: photo, name,
       father/husband, mother, spouse, gender/age, religion/caste,
       location, present + permanent address, district, state, JID
       No, Jail Name.
     - **Case Details** *(readonly, from ePrisons)*: one row per case —
       FIR/Case No, Police Station, Court, Judge, Dated, Act/Section,
       Sentence, Fine Paid, Fine Amount, Sentence-if-fine-not-paid,
       Case Group.
     - **Remission Details** *(readonly)*: one row per remission —
       Remission No, Date, Earn Date range, Type (Annual Good Conduct
       Remission / Regular Remission), Rem Days.
     - **Punishment for jail offence** *(readonly)*: one row per
       punishment — No, Date, Punishment, Reason, Period, Order No.
     - **Leave History** *(readonly)*: prior parole records for this
       prisoner.
     - **Sentence Calculation** *(readonly, computed)*: Awarded
       Sentence (Y/M/D), Date of Sentence, Period Undergone (Y/M/D),
       Remission (Y/M/D), Period Undergone with Remission (Y/M/D).
     - **Prisoner Leave Application Details** *(editable)*: Apply
       Date, Leave Type (Parole / Farlough / Interim Bail), Leave Sub
       Type, Leave Ground (enum: Death of a Family Member / Critical
       family conditions on accident or death / Delivery of a child by
       the wife of the convict / Any other emergent circumstances /
       …), Apply Period (Days or in Dates).
     - **Application Details** *(editable — family info)*:
       Applicant's Name, Applicant's Father Name, Gender, Age,
       Contact Number, Email-ID, Relation with Prisoner, Address,
       State, District, Police Station.
     - **Correspondence / Visiting Address** *(editable)*: radio —
       New Address / Prisoner's Present Address / Prisoner's
       Permanent Address — with Address, State, District, PS.
     - **Jail Conduct** *(free text)*.
     - **Remarks** *(free text)*.
  5. Save → application enters the workflow at
     `SUBMITTED → CW_SCRUTINY_PENDING` and is visible to the Case
     Worker's queue.

**Secondary flow — Applicant portal ("Optional online submission
alongside Jailor")**: family self-signs on the public portal (§Two
audiences), looks up the prisoner by PID/JID, fills the same form
(minus the Jail Conduct + Remarks fields, which the Jailor adds on
pickup), and submits. The application lands in the Jailor's queue
as `SUBMITTED_BY_APPLICANT` — Jailor scrutinizes + accepts (or
rejects with a reason) before the workflow continues. Duplicate
applications for the same prisoner while any prior is unresolved
are 409-blocked at submit.

**Application types** (kept for internal state-machine wiring —
map to Leave Sub Type on the form):
  - Ordinary parole — `ordinary`
  - Ordinary extension — `extension` (requires linked ordinary in
    `RELEASED` state)
  - Emergency parole — `emergency`, max 15 days

**Supporting documents**: applicant ID, reason proof (death
certificate / medical certificate / etc.). Stored as PDF/JPEG on
the server filesystem.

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

### 11. ePrisons integration (facade-first)

Kickoff refinement (2026-07-04, after reviewing NIC's eParole
screenshots). Same facade pattern as §9 (eSign) and §Two audiences
(Aadhaar verification).

- Every prisoner-related section on the application form is
  read-only projection from ePrisons. eParole owns nothing about
  the prisoner: no photo, no case list, no remission history, no
  sentence math.
- `PrisonerRegistry` Protocol has two methods:
  `list_eligible(jail_code, search, offset, limit) → (page, total)`
  and `get_full(pid) → PrisonerFull`.
- MVP wire-up is `StubPrisonerRegistry` with a curated seed (~20
  test prisoners across Karnataka Central Prisons + a few District
  Prisons) — enough to demo the eligible list + application form
  end-to-end without an ePrisons connection.
- Real integration is Phase 12 (`EPrisonsApiRegistry` over HTTPS,
  with a local `prisoners` cache table for search performance).
  Toggled via `EPRL_PRISONER_REGISTRY_PROVIDER`.
- Stub-source records carry `source='stub'` so post-integration
  audit can distinguish demo data from real ePrisons pulls.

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
