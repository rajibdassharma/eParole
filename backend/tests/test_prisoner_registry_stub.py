"""Stub prisoner registry — facade contract holds so a real
ePrisons API implementation in Phase 12 can drop in without
workflow-code changes."""
import pytest

from services.prisoner_registry import (
    PrisonerNotFound,
    StubPrisonerRegistry,
    get_prisoner_registry,
)


@pytest.mark.asyncio
async def test_default_selector_returns_stub():
    reg = get_prisoner_registry()
    assert isinstance(reg, StubPrisonerRegistry)


@pytest.mark.asyncio
async def test_list_eligible_paginates_and_totals():
    reg = StubPrisonerRegistry()
    page, total = await reg.list_eligible(limit=5)
    assert 1 <= len(page) <= 5
    assert total >= len(page)
    # Full sweep matches the total.
    all_rows, total2 = await reg.list_eligible(limit=1000)
    assert len(all_rows) == total2 == total


@pytest.mark.asyncio
async def test_list_eligible_filters_by_jail_code():
    reg = StubPrisonerRegistry()
    mysuru, _ = await reg.list_eligible(jail_code="cp_mysuru", limit=1000)
    assert mysuru, "seed should include CP Mysuru prisoners"
    assert all(r.jail_code == "cp_mysuru" for r in mysuru)


@pytest.mark.asyncio
async def test_list_eligible_search_matches_name_and_jid_and_pid():
    reg = StubPrisonerRegistry()

    by_name, _ = await reg.list_eligible(search="MANJIT")
    assert any(r.name == "MANJIT SINGH" for r in by_name)

    by_jid, _ = await reg.list_eligible(search="1-548-2026")
    assert any(r.jid_no == "1-548-2026-CT" for r in by_jid)

    by_pid, _ = await reg.list_eligible(search="82")
    assert any(r.pid == 82 for r in by_pid)


@pytest.mark.asyncio
async def test_get_full_returns_rich_record():
    reg = StubPrisonerRegistry()
    full = await reg.get_full(82)
    assert full.core.name == "RAM LUBHAYA"
    assert len(full.cases) >= 2, "prisoner 82 has multi-case sentences"
    assert len(full.remissions) >= 1
    assert len(full.punishments) >= 1
    assert full.sentence_calc is not None
    assert full.core.source == "stub"


@pytest.mark.asyncio
async def test_get_full_raises_for_unknown():
    reg = StubPrisonerRegistry()
    with pytest.raises(PrisonerNotFound):
        await reg.get_full(999_999)
