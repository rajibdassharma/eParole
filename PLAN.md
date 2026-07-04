# Implementation Plan — eParole

## Project Status: 2.5/11 phases complete

- ✓ Phase 0 — scaffolding (2026-07-04, commit `629e56c`)
- ✓ Phase 1 — master data + role infra + applicant signup (2026-07-04, commit `9e392f5`)
- ✓ Phase 1.5 — ePrisons prisoner-registry facade (2026-07-04, post-NIC-screenshot review)
- ▷ Phase 2 next — Jailor's Eligible Prisoners list + rich application form matching NIC's shape


Fresh green-field build. All conventions and lessons carried over from
the CyberFraud Data Entry project — same tech stack, same deploy
shape, same auth patterns — with day-one hardening on things we
learned the hard way there (fail-loud JWT secret, bcrypt pin, per-PS
user dropdown, etc.).

---

## Phasing

Each phase is one focused PR. Numbers are rough scope; anything
sub-tagged is a foreseen follow-up in the same phase.

### Phase 0 — Scaffolding + master data infra
- Repo layout: `backend/` + `frontend-applicant/` + `frontend-staff/`
  + `shared/` + `deploy/` + planning docs.
- FastAPI skeleton with `EPRL_` env prefix; JWT auth (fail-loud on
  weak secret from day one).
- Two Vite skeletons (applicant + staff); shared api-client library.
- MySQL schema init via SQLAlchemy `metadata.create_all` for MVP,
  then migration files from Phase 1 onward.
- `deploy/update.sh`, `deploy/rotate-jwt-secret.sh`,
  `deploy/backup-db.sh`, systemd unit files.
- CLAUDE.md, database.md, .gitignore, .env.example.
- MyProjectDashboard entry.

### Phase 1 — Master data + role infra ✓
- ✓ Models: `districts`, `prisons`, `police_stations`, updated `users`
  (13 role types + applicant + super_admin).
- ✓ Seed script drops-all + reseeds pre-prod:
  31 real Karnataka districts, 27 prisons (9 Central + 18 District),
  1 PS per district, 5 prison staff per prison + 5 HQ staff +
  1 SHO per PS + super_admin. Auto-generated `<code>_<role>` usernames.
  Credentials written to a timestamped CSV.
- ✓ Public login-support endpoints:
  `/api/v1/apply/districts/public`, `/apply/prisons/public`,
  `/staff/districts/public`, `/staff/prisons/public`,
  `/staff/police-stations/public`, `/staff/users/public`
  (with `prison_id` / `ps_id` / `hq=true` scoping).
- ✓ Staff login form: Scope tabs (Prison / HQ / Police) → cascading
  District → Prison → User ID dropdown. No free-text usernames.
- ✓ Applicant signup: two-step OTP flow via the identity facade.
  Stub mode surfaces `is_stub: true` so the SPA can show a
  "test mode: OTP = mobile last 4" hint.
- ✓ Alembic wiring for future prod migrations.
- **Deferred to a later phase**: User Management UI (super_admin
  CRUD). Seed script + direct DB access is enough for MVP.

### Phase 1.5 — ePrisons prisoner-registry facade ✓
Scope refinement after reviewing NIC's e-Parole screenshots on
2026-07-04. Kickoff had planned to own the prisoner table in
Phase 2; NIC's design shows prisoners are read-only from ePrisons.
Same facade pattern as eSign / Aadhaar verification.

- ✓ `services/prisoner_registry.py` — `PrisonerRegistry` Protocol +
  `PrisonerCore` / `CaseAgainstPrisoner` / `RemissionRecord` /
  `PunishmentRecord` / `SentenceCalculation` / `PrisonerFull`
  data classes (shape mirrors NIC's application-form sections).
- ✓ `StubPrisonerRegistry` with ~20 seed prisoners across Karnataka
  Central Prisons + a few District Prisons. Multi-case sentences,
  remission chains, an occasional punishment record.
- ✓ `EPRL_PRISONER_REGISTRY_PROVIDER=stub` config toggle.
- ✓ `/api/v1/features` surfaces `prisoner_registry_provider` +
  `prisoner_registry_is_stub`.
- ✓ Facade contract test — pagination, jail-code filter, search
  (name / JID / PID), get_full raises `PrisonerNotFound` on unknown.
- Phase 12 adds `EPrisonsApiRegistry` over HTTPS + local
  `prisoners` cache table.

### Phase 2 — Eligible-list + application submission (NEXT)
Now shaped by the NIC screenshots. Two entry points converge into
the same `applications` table + `application_events` audit log.

- **Jailor path**: `GET /api/v1/staff/prisoners/eligible` reads
  through `PrisonerRegistry.list_eligible(jail_code=…)`; frontend-
  staff renders the grid with Advance Search + Action button.
  Action → Previous Applied Applications modal → New Application →
  form with the 10 sections from SPEC.md §2. Save writes
  `applications` + `application_documents` + initial
  `application_events` row.
- **Applicant path**: applicant SPA gains a Prisoner Lookup step
  (PID + JID No + surname triangulation) that hits
  `PrisonerRegistry.get_full` through a scoped `/apply/*` route
  (no jail-code restriction — an applicant can be from any jail
  their family member is at). Same form, minus Jail Conduct +
  Remarks. Save → `SUBMITTED_BY_APPLICANT` state, appears in
  Jailor's queue for scrutiny.
- **State machine**: introduce enum + guard table; illegal
  transitions return 409 with the allowed set.
- **Documents**: PDF/JPEG upload, 10 MB max, stored under
  `/opt/eparole/uploads/applications/<id>/`.
- **Business rules**: one active parole per prisoner
  (409-blocked); extension requires linked ordinary in `RELEASED`.
- **Signature stub**: `esign.initiate` fires at submit; the
  workflow layer records the pending-signature ref. Real eSign
  wires in Phase 8.

### Phase 3 — Prison-side workflow (Steps 2–4)
- Case Worker queue: scrutinize + register + forward.
- Jailor → ASP → Superintendent → Chief Superintendent chain, each
  as an actionable queue with forward/reject buttons.
- CSP eligibility decision → route to Police Verification /
  Endorsement / HQ (per workflow type).
- **Signature stub** (records timestamp + hash + user id +
  signature_method='pending_esign'). Real eSign wired in Phase 8.
- Every transition writes an immutable `application_event`.

### Phase 4 — Police verification (Ordinary + Emergency)
- Verification request endpoint (Chief Supt kicks it off).
- SHO queue (own PS).
- COP/District SP routing queue (assigns to SHO, receives report).
- Police report entry: `favourable | not_favourable` + remarks +
  supporting docs.
- Auto-copy-marking notification to DG P&CS, DC/DM, CJM/CMM, DLSA.
- Emergency-flow variant: SHO direct (no COP routing).

### Phase 5 — Sureties (Ordinary + Emergency)
- Surety entry form for applicant portal (2 personal + 2 cash).
- CW verification of sureties (attach affidavits).
- Business rule: HQ forwarding (Ordinary) / CSP approval
  (Emergency) blocked until all 4 sureties verified.

### Phase 6 — HQ workflow (Ordinary + Extension only)
- HQ CW → OS → HQ ASP → AIG queue.
- Per-stage forward with remarks; AIG carries a formal
  recommendation.
- DG (P&CS) final approval / rejection.
- Release order PDF generation (via reportlab, same base as
  CyberFraud) — signature applied here.
- Endorsement PDF generation for rejections.
- Extension order PDF (variant of release order).

### Phase 7 — Release + copy marking + surrender tracking
- Chief Superintendent release action → prisoner marked released
  in system.
- Full copy-marking chain fires: DG P&CS, COP/DSP, SHO, DC/DM,
  CJM/CMM, DLSA. Each recipient gets a signed-PDF notification
  (email + portal inbox for those with accounts).
- `expected_surrender_date` computed from release_date +
  days_granted.
- Daily 00:15 IST sweep (`eparole-surrender-sweep.timer`) →
  overdue detection.
- Surrender-back workflow: CSP marks prisoner returned.
- FIR-lodge task creation for overdue cases.

### Phase 8 — Signature + identity facades (real integration deferred)
Kickoff decision (2026-07-04): ship facades now, integrate real
gateways later once KSP has the MoU/credentials in place. The
facade shape is production-real — swapping providers is a config
flip, not a workflow rewrite.

- `services/esign.py`: `ESignProvider` protocol + `StubESignProvider`
  (hashes PDF, records synthetic txn id, marks
  `signature_method='stub'`).
- `services/identity.py`: `IdentityVerifier` protocol +
  `StubIdentityVerifier` (accepts any OTP where `otp == mobile[-4:]`,
  marks `method='stub'`).
- Signature `init` / `complete` / `verify` endpoints wired against
  the facade.
- Public `/sign/verify/{id}` returns `{status: "stub", audit: ...}`
  for stub records — designed to keep returning valid results after
  real providers land.
- Retrofit every workflow action from Phases 3–7 to route through
  `get_esign_provider().initiate(...)`.
- **Not in scope for this phase**: NSDL / CDAC integration,
  emsigner integration, UIDAI eKYC integration. Those land in a
  future "Phase 12 — real government-gateway integration" once the
  paperwork is done.

### Phase 9 — Dashboards
- Applicant dashboard: my applications with status timeline and
  signed-PDF downloads.
- Prison staff dashboards (per role): my queue + prison summary.
- Chief Supt dashboard: throughput, aging, surrender compliance
  rate.
- HQ dashboards: state-wide throughput, per-prison heatmap.
- Police dashboards: pending SHO verifications, average
  turnaround.

### Phase 10 — PDF reports + polish
- Per-application "file view" PDF: full audit chain with all
  signatures.
- Daily submission status per prison (mirrors CyberFraud's PDF).
- Monthly compliance report per district.
- Kannada localization pass on the applicant portal.
- WCAG 2.1 AA audit on the applicant portal.

### Phase 12 — Real government-gateway integration (future)
Deferred at kickoff (2026-07-04). Trigger: KSP finalizes MoU with
the eSign / Aadhaar eKYC provider.

- Implement `AadhaarESignProvider` against NSDL or CDAC API.
- Implement `Class3DscProvider` against emsigner.
- Implement `AadhaarOtpVerifier` against UIDAI OTP-eKYC API.
- Toggle via `EPRL_ESIGN_PROVIDER` / `EPRL_IDENTITY_VERIFIER` env
  vars — zero data-model change.
- Re-verify all `signature_method='stub'` records: keep as-is
  (audit trail preserved) but mark them clearly in the file-view
  PDF so a court can distinguish pre-integration and post-
  integration signatures.

### Phase 11 — Production hardening
- Cloudflare WAF in front of applicant portal.
- Rate limiting middleware (5 signups / hr / IP, 10 logins / hr /
  IP).
- CAPTCHA (hCaptcha or self-hosted) on signup and after 3 failed
  logins.
- Nightly backups verified via restore drill.
- Penetration test + fix pass (VAPT round, like the CyberFraud
  Innspark cycle).
- Load test to 2000 concurrent applicant sessions.

---

## Technical Debt Ledger (proactively tracked)

| Item | Impact | Phase | Note |
|---|---|---|---|
| Test coverage | High | Phase 0+ | Start with pytest + httpx from Phase 0 unlike CyberFraud where tests were an afterthought. |
| Migration tooling | Medium | Phase 1 | Adopt Alembic from Phase 1 rather than the hand-rolled scripts we grew into on CyberFraud. |
| Frontend form validation | Medium | Phase 2 | Zod schemas from day one; no ad-hoc validators. |
| File storage | Low | Phase 10 | Local filesystem for MVP; consider S3-compatible object store if the retention (25 years) becomes painful. |
| Message queue | Medium | Phase 7 | Copy-marking notifications currently sync. Consider RabbitMQ / Redis Streams if notification count balloons. |

---

## Development Guidelines (inherited from CyberFraud, sharpened)

### Adding a new workflow transition
1. Add the new state to the enum + the state-machine transition
   table.
2. Define the source→target transition guard in
   `services/state_machine.py`.
3. Add the action endpoint on `staff/applications/{id}/transition`.
4. Write a test that asserts illegal transitions 409.
5. Update the frontend state-timeline component with the new
   status label.

### Adding a new PDF / signed order
1. Renderer in `reports/<order_type>_pdf.py` using
   `reports/base.py` chrome.
2. Route in `api/routes_orders.py`.
3. Sign step calls `services/esign.py.initiate(pdf_bytes)`.
4. Verify callback stores `signature_records` row + updates the
   linked event's `signature_id`.

### Adding a new role
1. Add to the role enum in `models/user.py`.
2. Add the required-role dependency in `api/deps.py`.
3. Add role-scoped user seeding in the seed script.
4. Add the queue endpoint (or add to `/queue` role-branching).
5. Add the dashboard tile if applicable.

---

## Things to explicitly NOT do (lessons from CyberFraud)

- Do NOT default JWT secret to a placeholder string. Fail-loud
  from day one.
- Do NOT let bcrypt drift past 4.0.x. Pin `<4.1` from day one.
- Do NOT put usernames on the login form as free text. Dropdown
  from day one.
- Do NOT skip migration files even in early phases. Alembic from
  Phase 1.
- Do NOT write UPDATE routes for the audit-log table. Append-only
  is the guarantee.
- Do NOT expose FastAPI's default `/docs` on prod. `EPRL_DISABLE_DOCS=true`.
- Do NOT create `.env`, passwords CSVs, or production data
  Excel/PDF files in the repo — same rules as CyberFraud.
