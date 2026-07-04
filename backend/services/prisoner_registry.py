"""Prisoner registry facade — third facade in eParole, alongside
`esign` and `identity`.

eParole does NOT own prisoner master data. It lives in the upstream
`ePrisons` system (NIC's prisoner management platform used across
Indian state prisons). Everything on the "Application Details" screen
above the "Prisoner Leave Application Details" section — personal
details, case details, remission history, punishment history,
sentence calculation — is a read-only projection of ePrisons data.

Design:
  * `PrisonerRegistry` is a Protocol. Workflow / route code depends
    on this interface only.
  * MVP wire-up is `StubPrisonerRegistry`, which serves ~20 curated
    test prisoners with realistic-shape data (multi-case sentences,
    remission chains, occasional punishment records). Enough to
    exercise the eligible-list + application-form UI without a real
    ePrisons connection.
  * Real integration lands in Phase 12 as `EPrisonsApiRegistry`,
    selected via `EPRL_PRISONER_REGISTRY_PROVIDER`.
  * Records returned by the stub carry `source='stub'` so a later
    audit can tell which prisoner records came in before the real
    integration and which after.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Protocol

from config import settings


# ── Data shapes (mirror the NIC screenshots) ─────────────────────


@dataclass
class PrisonerCore:
    """Header row on the eligible-prisoners list + the top of the
    application form (Personal Details block)."""
    pid: int                            # ePrisons integer PID
    jid_no: str                         # e.g. "1-548-2026-CT"
    jail_code: str                      # matches prisons.code in our seed (e.g. "cp_mysuru")
    name: str
    father_name: str | None
    mother_name: str | None
    spouse_name: str | None
    gender: str                         # 'M' | 'F' | 'O'
    age: int
    religion: str | None
    caste: str | None
    location_in_country: str            # 'IN' etc.
    present_address: str
    permanent_address: str
    district: str
    state: str
    photo_url: str | None
    last_parole_date: date | None
    source: str = "stub"                # 'stub' | 'eprisons_api'


@dataclass
class CaseAgainstPrisoner:
    """One row of the Case Details table."""
    fir_case_no: str
    police_station: str
    court: str
    judge_name: str | None
    dated: date | None
    act_section: str                    # e.g. "302,307,376,354"
    sentence_text: str                  # e.g. "70 Years 0 Months 0 Days" — free-form as ePrisons stores it
    fine_paid: str                      # "Not Required" | "Paid" | "Not Paid"
    fine_amount: float
    sentence_if_fine_not_paid: str
    case_group: str


@dataclass
class RemissionRecord:
    remission_no: int
    remission_date: date
    remission_earn_date: date
    remission_earn_date_to: date
    remission_type: str                 # "Annual Good Conduct Remission" | "Regular Remission" | ...
    remission_by: str | None
    rem_days: int


@dataclass
class PunishmentRecord:
    punishment_no: int
    punishment_date: date
    punishment: str                     # e.g. "Revoke Remission"
    reason: str
    period_from: date
    period_to: date
    order_no: str
    punishment_by: str


@dataclass
class SentenceCalculation:
    """The auto-computed block in NIC. Keep as raw Y/M/D so we
    render exactly what ePrisons calculated, rather than round-
    tripping through a Python duration and drifting."""
    awarded_years: int
    awarded_months: int
    awarded_days: int
    date_of_sentence: date
    period_undergone_years: int
    period_undergone_months: int
    period_undergone_days: int
    remission_years: int
    remission_months: int
    remission_days: int
    period_undergone_with_remission_years: int
    period_undergone_with_remission_months: int
    period_undergone_with_remission_days: int


@dataclass
class PrisonerFull:
    """Everything the application form needs to render its read-only
    sections."""
    core: PrisonerCore
    cases: list[CaseAgainstPrisoner] = field(default_factory=list)
    remissions: list[RemissionRecord] = field(default_factory=list)
    punishments: list[PunishmentRecord] = field(default_factory=list)
    sentence_calc: SentenceCalculation | None = None


# ── Facade contract ──────────────────────────────────────────────


class PrisonerRegistry(Protocol):
    async def list_eligible(
        self,
        *,
        jail_code: str | None = None,
        search: str | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[PrisonerCore], int]:
        """Return (page, total_count). `jail_code` restricts to one
        prison (Jailor sees only their own). `search` is a fuzzy
        match across name / JID / PID."""
        ...

    async def get_full(self, pid: int) -> PrisonerFull:
        """Fetch every readonly section for the application form.
        Raises `PrisonerNotFound` if the pid is unknown."""
        ...


class PrisonerNotFound(Exception):
    pass


# ── Stub implementation ──────────────────────────────────────────


class StubPrisonerRegistry:
    """In-memory registry backed by a curated seed. Realistic-shape
    data so the eligible list, search, and application form can be
    demoed end-to-end without an ePrisons connection."""

    def __init__(self, prisoners: list[PrisonerFull] | None = None):
        # Late import to keep the seed data out of the hot path.
        if prisoners is None:
            from services._prisoner_seed_data import build_seed_prisoners
            prisoners = build_seed_prisoners()
        self._by_pid: dict[int, PrisonerFull] = {p.core.pid: p for p in prisoners}

    async def list_eligible(
        self,
        *,
        jail_code: str | None = None,
        search: str | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[PrisonerCore], int]:
        rows = [p.core for p in self._by_pid.values()]
        if jail_code:
            rows = [r for r in rows if r.jail_code == jail_code]
        if search:
            needle = search.strip().lower()
            rows = [
                r for r in rows
                if needle in r.name.lower()
                or needle in r.jid_no.lower()
                or needle in str(r.pid)
            ]
        rows.sort(key=lambda r: (r.jail_code, r.pid))
        total = len(rows)
        return rows[offset : offset + limit], total

    async def get_full(self, pid: int) -> PrisonerFull:
        p = self._by_pid.get(pid)
        if p is None:
            raise PrisonerNotFound(f"Unknown prisoner PID {pid}")
        return p


# ── Provider selection ───────────────────────────────────────────


_registry: PrisonerRegistry | None = None


def get_prisoner_registry() -> PrisonerRegistry:
    """Process-wide registry, selected by config.

    Phase 12 will add an `eprisons_api` branch that reads over HTTPS
    from NIC's ePrisons API (with local caching in a `prisoners`
    table so search / list are still fast). Until then this always
    returns the stub.
    """
    global _registry
    if _registry is None:
        # Reserved for Phase 12:
        #   if settings.PRISONER_REGISTRY_PROVIDER == "eprisons_api":
        #       _registry = EPrisonsApiRegistry(base_url=settings.EPRISONS_BASE_URL, ...)
        _ = settings.PRISONER_REGISTRY_PROVIDER  # guards against typos via Pydantic Settings
        _registry = StubPrisonerRegistry()
    return _registry
