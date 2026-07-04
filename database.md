# Database Design Conventions — eParole

Source of truth for **how to write schema-changing code** that won't
break on deploy. Every lesson from the CyberFraud FK-collation
incident (2026-06-20) is codified here from day one.

> **TL;DR for migration authors:** new tables and new columns that
> reference an existing column **must match its `CHARSET`,
> `COLLATE`, and exact type**. Always declare both CHARSET and
> COLLATE on new tables. Let ADD COLUMN inherit.

---

## 1. Production database parameters

| Property | Value |
|---|---|
| Server | MySQL 8+ (Ubuntu 24.04) |
| Database | `eparole` |
| Default charset | `utf8mb4` |
| Default collation | `utf8mb4_unicode_ci` |
| Engine | `InnoDB` |

Verify on any environment:

```sql
SELECT default_character_set_name, default_collation_name
FROM information_schema.schemata
WHERE schema_name = 'eparole';
```

Local dev MySQL may default to `utf8mb4_0900_ai_ci` — migrations
must be explicit, not rely on env defaults.

---

## 2. ID column convention — VARCHAR(36) UUIDs

Following the CyberFraud VAPT v1.0.1 lesson: parent records use
`VARCHAR(36)` UUIDv4 to prevent enumeration / IDOR.

| Table category | ID type | Rationale |
|---|---|---|
| Parent records (`applications`, `prisoners`, `application_events`, `orders`, `signature_records`, `police_verification_requests`, `sureties`, `surrender_records`, `copy_marking_records`, `identity_records`) | `VARCHAR(36)` UUIDv4 | VAPT — enumeration protection |
| Lookup tables (`prisons`, `districts`, `police_stations`) | `INT AUTO_INCREMENT` | Stable, small, not exposed as URL param |
| Auth (`users`, `revoked_tokens`) | `INT AUTO_INCREMENT` | Not exposed to client; JWT carries `user_id` |
| Reference fields to lookups (`prison_id`, `ps_id`, `user_id`) | `INT` | Match the lookup PK |

Source of truth = the SQLAlchemy models in `backend/models/*.py`.

---

## 3. Rules for writing schema migrations

### 3.1 New tables — always declare both charset and collation

```sql
CREATE TABLE foo (
    id VARCHAR(36) NOT NULL,
    ...
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
```

### 3.2 New columns on existing tables — let the table default win

`ALTER TABLE ... ADD COLUMN` inherits the table's CHARSET/COLLATE;
do NOT specify them explicitly on the column.

### 3.3 New foreign keys — sanity check before writing the SQL

Before you write `FOREIGN KEY (x) REFERENCES y(z)`, run:

```sql
SELECT column_name, column_type, character_set_name, collation_name
FROM information_schema.columns
WHERE table_schema = 'eparole'
  AND table_name = '<target_table>'
  AND column_name = '<target_column>';
```

Copy `column_type` + charset + collation onto the referencing
column. The combination must match.

### 3.4 Migrations must be idempotent

Every migration checks `INFORMATION_SCHEMA` for tables / columns /
indexes / constraints before creating them. Use Alembic (adopted
from Phase 1) or hand-rolled scripts with `_table_exists`,
`_column_exists`, `_index_exists`, `_fk_exists` helpers.

### 3.5 Never UPDATE or DELETE from append-only tables

`application_events` and `signature_records` are append-only. All
"changes" become new rows. No migration should introduce an update
route or a delete cascade on these tables.

---

## 4. Migration registry

_(populated as migrations land — Phase 1+)_

---

## 4a. Prisoner data — NOT eParole-owned

Post-NIC review (2026-07-04): the prisoner master lives in the
upstream ePrisons system and is served through
`services/prisoner_registry.py`. eParole does NOT own tables for
personal details, case history, remission records, punishment
records, or sentence calculation.

Phase 12 will add a **local `prisoners` cache table** so the
eligible-list view can search / filter without hitting ePrisons on
every keystroke. Cache design (subject to refinement when the real
API contract is known):

  - Populated lazily on `PrisonerRegistry.get_full` hits + a
    nightly refresh sweep for the eligible-set.
  - `synced_at` timestamp per row.
  - Read-only from every workflow code path — writes only from the
    `EPrisonsApiRegistry` sync helper.

Until Phase 12, the stub keeps all data in memory — no schema
changes needed.

---

## 5. Common operations cheat-sheet

### Add a new child table referencing `applications`

```sql
CREATE TABLE my_new_child (
    id             VARCHAR(36) NOT NULL,
    application_id VARCHAR(36) NOT NULL,
    -- ... columns ...
    PRIMARY KEY (id),
    CONSTRAINT fk_my_new_child_application_id
        FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
```

### Check FK compatibility before writing one

```sql
SELECT
    cs.character_set_name AS charset,
    cl.collation_name     AS collation
FROM information_schema.columns c
JOIN information_schema.character_sets cs USING (character_set_name)
JOIN information_schema.collations cl USING (collation_name)
WHERE c.table_schema = 'eparole'
  AND c.table_name = 'applications'
  AND c.column_name = 'id';
```

---

## 6. When in doubt

1. **Read the actual prod schema, not Architecture.md** — `SHOW CREATE TABLE x\G`.
2. **Match the referenced column's full definition** when writing FKs.
3. **Test the migration on a copy of prod data** before pushing.
4. **Run migrations through `deploy/update.sh`**, never by hand.
