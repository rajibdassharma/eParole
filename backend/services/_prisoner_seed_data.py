"""Curated ePrisons stub data — 20 test prisoners across Karnataka
Central Prisons + a few District Prisons. Realistic shape (multi-
case sentences, remission chains, an occasional punishment record)
so the eligible list, search, and application form can be demoed.

All names are fictional. All FIRs are made up. Anything that looks
like a real case is a coincidence.
"""
from __future__ import annotations

from datetime import date

from services.prisoner_registry import (
    CaseAgainstPrisoner,
    PrisonerCore,
    PrisonerFull,
    PunishmentRecord,
    RemissionRecord,
    SentenceCalculation,
)


def _core(**kw) -> PrisonerCore:
    """Small factory that fills defaults so the seed rows stay legible."""
    kw.setdefault("mother_name", None)
    kw.setdefault("spouse_name", None)
    kw.setdefault("religion", None)
    kw.setdefault("caste", None)
    kw.setdefault("location_in_country", "IN")
    kw.setdefault("photo_url", None)
    kw.setdefault("last_parole_date", None)
    kw.setdefault("source", "stub")
    return PrisonerCore(**kw)


def build_seed_prisoners() -> list[PrisonerFull]:
    seed: list[PrisonerFull] = []

    # Prisoner 1 — CP Bengaluru, multi-case IPC 302
    seed.append(PrisonerFull(
        core=_core(
            pid=31, jid_no="1-955-2026-CT", jail_code="cp_bengaluru",
            name="MANJIT SINGH", father_name="KAKA SINGH",
            gender="M", age=48,
            religion="Sikh",
            present_address="No 12, 5th Cross, Bengaluru",
            permanent_address="Same as present",
            district="Bengaluru Urban", state="Karnataka",
            last_parole_date=date(2025, 7, 4),
        ),
        cases=[
            CaseAgainstPrisoner(
                fir_case_no="45/2021", police_station="Yeshwanthpura",
                court="Sessions Court, Bengaluru", judge_name="Hon. J. Krishnan",
                dated=date(2022, 1, 12), act_section="302,307",
                sentence_text="Life imprisonment",
                fine_paid="Not Required", fine_amount=0,
                sentence_if_fine_not_paid="", case_group="IPC",
            ),
        ],
        remissions=[
            RemissionRecord(
                remission_no=1, remission_date=date(2024, 8, 15),
                remission_earn_date=date(2024, 8, 15),
                remission_earn_date_to=date(2024, 8, 15),
                remission_type="Annual Good Conduct Remission",
                remission_by="Chief Superintendent", rem_days=30,
            ),
        ],
        punishments=[],
        sentence_calc=SentenceCalculation(
            awarded_years=999, awarded_months=0, awarded_days=0,
            date_of_sentence=date(2022, 1, 12),
            period_undergone_years=4, period_undergone_months=5, period_undergone_days=22,
            remission_years=0, remission_months=1, remission_days=0,
            period_undergone_with_remission_years=4,
            period_undergone_with_remission_months=6,
            period_undergone_with_remission_days=22,
        ),
    ))

    # Prisoner 2 — CP Mysuru, multi-case with punishment
    seed.append(PrisonerFull(
        core=_core(
            pid=82, jid_no="1-548-2026-CT", jail_code="cp_mysuru",
            name="RAM LUBHAYA", father_name="KASHMIR SINGH",
            mother_name="puppy sing", spouse_name="gulabpreet",
            gender="M", age=66, religion="Sikh", caste="Unknown",
            present_address="VILL BHALAN, PS NANGAL",
            permanent_address="VILL BAKHLOR, PS SANKATPUR",
            district="Rupnagar", state="Punjab",
        ),
        cases=[
            CaseAgainstPrisoner(
                fir_case_no="3", police_station="NANGAL",
                court="Chief Judicial Magistrate, Amravati", judge_name="mr vikas",
                dated=date(2026, 8, 15), act_section="302,307,376,354",
                sentence_text="70 Years 0 Months 0 Days",
                fine_paid="Not Required", fine_amount=0,
                sentence_if_fine_not_paid="1 Years 13 Months 0 Days",
                case_group="IPC",
            ),
            CaseAgainstPrisoner(
                fir_case_no="22/2024", police_station="CITY KURALI",
                court="Chief Judicial Magistrate, Gadchiroli", judge_name="opal",
                dated=date(2026, 4, 28), act_section="25,118",
                sentence_text="349 Years 650 Months 473 Days",
                fine_paid="Not Required", fine_amount=0,
                sentence_if_fine_not_paid="55 Years 340 Months 260 Days",
                case_group="Arms Act",
            ),
        ],
        remissions=[
            RemissionRecord(
                remission_no=1, remission_date=date(2026, 3, 17),
                remission_earn_date=date(2025, 5, 27),
                remission_earn_date_to=date(2025, 5, 27),
                remission_type="Annual Good Conduct Remission",
                remission_by=None, rem_days=0,
            ),
            RemissionRecord(
                remission_no=2, remission_date=date(2026, 5, 13),
                remission_earn_date=date(2026, 5, 6),
                remission_earn_date_to=date(2026, 5, 6),
                remission_type="Annual Good Conduct Remission",
                remission_by=None, rem_days=8,
            ),
            RemissionRecord(
                remission_no=3, remission_date=date(2026, 5, 13),
                remission_earn_date=date(2026, 3, 1),
                remission_earn_date_to=date(2026, 3, 1),
                remission_type="Regular Remission",
                remission_by=None, rem_days=30,
            ),
        ],
        punishments=[
            PunishmentRecord(
                punishment_no=1, punishment_date=date(2026, 3, 17),
                punishment="Revoke Remission", reason="Damages to Prison Property",
                period_from=date(2021, 3, 1), period_to=date(2023, 3, 1),
                order_no="213", punishment_by="125",
            ),
        ],
        sentence_calc=SentenceCalculation(
            awarded_years=349, awarded_months=650, awarded_days=473,
            date_of_sentence=date(2026, 4, 28),
            period_undergone_years=0, period_undergone_months=0, period_undergone_days=0,
            remission_years=0, remission_months=1, remission_days=8,
            period_undergone_with_remission_years=0,
            period_undergone_with_remission_months=1,
            period_undergone_with_remission_days=8,
        ),
    ))

    # A batch of shorter test records across other prisons so the
    # eligible-list view has variety when Jailors browse.
    _bulk = [
        (110, "1-37-2025-CT",   "cp_mysuru",     "HARSHVINDER SINGH @ BILLA", "LAKHBIR SINGH", "M", 33, date(2025, 12, 5)),
        (113, "1-1189-2025-CT", "cp_mysuru",     "KARAN ANAND",               "ANIL ANAND",    "M", 33, None),
        (121, "1-1823-2024-CT", "cp_mysuru",     "RAJVINDER SINGH",           "HARBHAJAN SINGH", "M", 52, None),
        (132, "1-327-2026-CT",  "cp_mysuru",     "AJAY KUMAR",                "SARDA NAND",    "M", 36, None),
        (135, "1-689-2014-CT",  "cp_mysuru",     "JODH SINGH 4344",           "JAGDEV SINGH",  "M", 36, None),
        (136, "1-2339-2024-CT", "cp_mysuru",     "ISHU",                       "ASHOK KUMAR",   "M", 37, None),
        (149, "1-414-2023-CT",  "cp_mysuru",     "HARPREET SINGH",             "BALWINDER SINGH", "M", 41, None),
        (152, "1-608-2023-CT",  "cp_mysuru",     "HARPREET SINGH",             "BALWINDER SINGH", "M", 42, None),
        (201, "1-88-2024-CT",   "cp_belagavi",   "SURESH PATIL",               "RAMCHANDRA PATIL", "M", 45, None),
        (202, "1-89-2024-CT",   "cp_belagavi",   "MANJUNATH KULKARNI",         "SHIVARAM KULKARNI", "M", 39, None),
        (301, "1-140-2024-CT",  "cp_kalaburagi", "RAMESH BIRADAR",             "BASAVARAJ",      "M", 55, None),
        (302, "1-141-2024-CT",  "cp_kalaburagi", "PRIYA SHETTY",               "GANESH SHETTY",  "F", 28, None),
        (401, "1-202-2025-CT",  "cp_ballari",    "MANOJ RAO",                  "SRINIVAS RAO",   "M", 44, date(2025, 11, 3)),
        (402, "1-203-2025-CT",  "cp_ballari",    "VENKATESH",                  "KRISHNA",        "M", 62, None),
        (501, "1-33-2026-CT",   "cp_vijayapura", "IMRAN KHAN",                 "AKBAR KHAN",     "M", 30, None),
        (601, "1-70-2026-CT",   "cp_dharwad",    "RAGHU HEGDE",                "SHANKAR HEGDE",  "M", 51, None),
        (701, "1-14-2026-CT",   "cp_shivamogga", "NAVEEN GOWDA",               "SIDDA GOWDA",    "M", 27, None),
        (801, "1-9-2026-CT",    "cp_bidar",      "MALLIKARJUN",                "BASAPPA",        "M", 68, None),
    ]
    for pid, jid, jc, name, father, gender, age, last_parole in _bulk:
        seed.append(PrisonerFull(
            core=_core(
                pid=pid, jid_no=jid, jail_code=jc,
                name=name, father_name=father, gender=gender, age=age,
                present_address="—", permanent_address="—",
                district="—", state="Karnataka",
                last_parole_date=last_parole,
            ),
        ))

    return seed
