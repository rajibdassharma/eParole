"""Curated Karnataka seed data — districts, prisons, police stations.

Not exhaustive. Real deployment expands via User Management. This
file targets a realistic demo footprint: all 31 districts, 9 Central
Prisons, ~18 District Prisons, 1 PS per district.

Sources: publicly-listed KSP data as of the project kickoff. Any
name change (district rename, prison relocation) is a one-line
edit here + a fresh `python seed.py --fresh`.
"""

# ── Districts (31, Karnataka as of 2020 reorganisation) ──────────
DISTRICTS: list[str] = [
    "Bagalkote",
    "Ballari",
    "Belagavi",
    "Bengaluru Rural",
    "Bengaluru Urban",
    "Bidar",
    "Chamarajanagara",
    "Chikkaballapura",
    "Chikkamagaluru",
    "Chitradurga",
    "Dakshina Kannada",
    "Davanagere",
    "Dharwad",
    "Gadag",
    "Hassan",
    "Haveri",
    "Kalaburagi",
    "Kodagu",
    "Kolar",
    "Koppal",
    "Mandya",
    "Mysuru",
    "Raichur",
    "Ramanagara",
    "Shivamogga",
    "Tumakuru",
    "Udupi",
    "Uttara Kannada",
    "Vijayanagara",
    "Vijayapura",
    "Yadgir",
]


# ── Prisons ──────────────────────────────────────────────────────
# tuple: (name, district_name, kind)
PRISONS: list[tuple[str, str, str]] = [
    # Central Prisons (9) — max security, long-sentence.
    ("Central Prison, Parappana Agrahara, Bengaluru", "Bengaluru Urban", "central"),
    ("Central Prison, Mysuru",                        "Mysuru",           "central"),
    ("Central Prison, Belagavi",                      "Belagavi",         "central"),
    ("Central Prison, Kalaburagi",                    "Kalaburagi",       "central"),
    ("Central Prison, Ballari",                       "Ballari",          "central"),
    ("Central Prison, Vijayapura",                    "Vijayapura",       "central"),
    ("Central Prison, Dharwad",                       "Dharwad",          "central"),
    ("Central Prison, Shivamogga",                    "Shivamogga",       "central"),
    ("Central Prison, Bidar",                         "Bidar",            "central"),

    # District Prisons — one per major district (representative subset).
    ("District Prison, Tumakuru",         "Tumakuru",         "district"),
    ("District Prison, Chitradurga",      "Chitradurga",      "district"),
    ("District Prison, Mandya",           "Mandya",           "district"),
    ("District Prison, Hassan",           "Hassan",           "district"),
    ("District Prison, Mangaluru",        "Dakshina Kannada", "district"),
    ("District Prison, Udupi",            "Udupi",            "district"),
    ("District Prison, Davanagere",       "Davanagere",       "district"),
    ("District Prison, Chikkamagaluru",   "Chikkamagaluru",   "district"),
    ("District Prison, Kolar",            "Kolar",            "district"),
    ("District Prison, Chikkaballapura",  "Chikkaballapura",  "district"),
    ("District Prison, Raichur",          "Raichur",          "district"),
    ("District Prison, Koppal",           "Koppal",           "district"),
    ("District Prison, Bagalkote",        "Bagalkote",        "district"),
    ("District Prison, Haveri",           "Haveri",           "district"),
    ("District Prison, Gadag",            "Gadag",            "district"),
    ("District Prison, Yadgir",           "Yadgir",           "district"),
    ("District Prison, Karwar",           "Uttara Kannada",   "district"),
    ("District Prison, Madikeri",         "Kodagu",           "district"),
]


# ── Police Stations ──────────────────────────────────────────────
# One representative PS per district for MVP. Real deployment adds
# the sub-district and city PSes via super_admin later.
def _police_station_for_district(district: str) -> str:
    """One canonical PS name per district — reads naturally on the
    login dropdown ('Bengaluru Urban City PS')."""
    return f"{district} City PS"


POLICE_STATIONS: list[tuple[str, str]] = [
    (_police_station_for_district(d), d) for d in DISTRICTS
]


# ── Prison staff roles seeded per prison ─────────────────────────
# username = <prison_code>_<suffix>
PRISON_STAFF_ROLES: list[tuple[str, str]] = [
    # (role, username_suffix)
    ("case_worker",         "cw"),
    ("jailor",              "jailor"),
    ("asp",                 "asp"),
    ("superintendent",      "supt"),
    ("chief_superintendent","csp"),
]


# ── HQ staff (one of each, state-wide) ───────────────────────────
HQ_STAFF_USERS: list[tuple[str, str]] = [
    # (role, username)
    ("hq_case_worker",       "hq_cw"),
    ("office_superintendent","hq_os"),
    ("hq_asp",               "hq_asp"),
    ("aig",                  "aig"),
    ("dg_pcs",               "dg_pcs"),
]
