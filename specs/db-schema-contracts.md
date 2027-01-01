# Database Schema Contracts — mirror, DQ, language, imdb, tvmaze (register 2.4) (SPEC v1.1.2)

**Status: ✅ APPROVED (operator, 2026-08-03) and LANDED.** Supersedes the
`mirror-schema.md` draft; scope expanded per the approval: **all
portfolio databases, one pattern** (three at approval; four since 2026-09-11; five since 2026-12-28).
**v1.1 (2026-12-04):** operator scratch tables are excluded from the
contracts and from the drift check ("Operator scratch tables" below;
operator ruling 2026-12-04). History at the end.

## The contracts

Generated FROM the live databases — the authoritative source (§7.1) — and
packaged so every consumer locates them via importlib.resources:

| Database | Owner/writer | Contract | Change cadence |
|---|---|---|---|
| `eidr_mirror_db` (48 tables since 2026.12.04; `temp` excluded) | EIDR MCP | `src/eidr_core/specs/db_schemas/eidr_mirror_db/` | rare |
| `eidr_dq_db` (18 tables since 2027.01.01; `temp` excluded) | eidr-dq | `…/eidr_dq_db/` | infrequent (most active of the three) |
| `language_registry` (6 tables since 2026.12.04; `temp` excluded) | LanguageCode | `…/language_registry/` | rare |
| `imdb_snapshot_db` | eidr-imdb | `…/imdb_snapshot_db/` | rare (snapshot reloads; added 2026-09-11 on eidr-imdb's request — the fourth database is the 2026-08-03 pattern applied, not a new decision) |
| `tvmaze_db` (13 tables at 2026.12.28) | eidr-tvmaze | `…/tvmaze_db/` | rare (added 2026-12-28 on eidr-tvmaze's request, before its first ingest; the pattern applied) |

Each directory: `manifest.json` (the machine contract: tables → columns with
type + nullability, date version, provenance, and since v1.1
`excluded_tables`), `schema.sql` (normalized `pg_dump --schema-only`, the
human/provisioning form), `CHANGES.md` (per-version entries naming changed
tables).

## Operator scratch tables (v1.1, 2026-12-04)

The operator keeps a table, `public.temp`, in `eidr_dq_db`, `eidr_mirror_db`
and `language_registry` for bulk updates. The operator's ruling of
2026-12-04, verbatim: "I use it on occasion to perform bulk updates. (I'll
populate it with data, run a script to apply that to the database.) It is
never used by any program. It should be excluded (whitelisted) from schema
verification for all PostgreSQL-driven applications (DQ, Mirror, and
Language)."

1. **Never part of a contract.** An operator scratch table is left out of
   `manifest.json`'s `tables` and out of `schema.sql` (the dump tool passes
   `pg_dump --exclude-table`). Its columns change with every bulk update; in
   the contract, each update looked like a schema change (language 2026.12.03
   was bumped for nothing else).
2. **Never drift.** `--check` ignores an excluded table whether it is present
   in the live database or absent from it. Any other table, column, type or
   nullability difference is drift as before.
3. **Listed in the manifest.** `manifest.json` carries `excluded_tables`, a
   sorted list of names (empty when nothing is excluded), so a reader of the
   contract sees what it does not cover. A manifest written before v1.1 has no
   key, which means nothing was excluded. Changing the list is a structural
   change: the version moves and `CHANGES.md` records it (`EXCLUDED table
   <name>`, `excluded_tables: [...] -> [...]`).
4. **One list.** The per-database list lives in the dump tool
   (`EXCLUDED_TABLES` in `eidr-core-ops/tools/dump_db_schema.py`); today
   `temp` for `mirror`, `dq` and `language`, nothing for `imdb` and `tvmaze`
   (which have no such table). Adding a name is an operator decision, recorded here.
5. **Consumers are unaffected.** No program reads a scratch table, so no
   `assert_tables` declaration names one; `eidr_core.db_schemas` reads
   `tables` only and passes the new key through `load_manifest` unchanged.
   A declaration that did name `temp` now fails at startup, which is the
   intent: a program must not depend on the operator's scratch space.

## Tooling

* **Regenerate** (deliberate act, part of any schema change):
  `python D:\Software\eidr-core-ops\tools\dump_db_schema.py --db {mirror|dq|language|imdb|tvmaze}`
  (the tool moved to the PRIVATE ops repo in the 2026-08-30 split; it writes into this
  checkout via `EIDR_CORE_ROOT` / `--spec-root`) —
  dumps live DB → manifest + DDL, bumps the date version, prepends the
  CHANGES entry with the computed table/column diff. Commit + push eidr-core.
* **Drift check**: same tool with `--check` — compares the live DB to the
  committed contract; exit 1 = DRIFT ("the published contract is stale"); since 2026-12-03 the tool also tells the causes apart: exit 2 = bad configuration or `--dsn`, exit 3 = the live database could not be reached or queried, exit 4 = no contract yet (regenerate without `--check`).
* **Consumer assertion**: `eidr_core.db_schemas.assert_tables(db, needs)` —
  a reader declares only the tables/columns it actually uses and gets a
  startup-time failure naming the contract version instead of a mid-run SQL
  error. First adopter: BMR-Review (`tests/test_db_schemas.py::MIRROR_NEEDS`
  doubles as its declaration). No typed models, no query layer — reaffirmed.

## Design amendments vs the draft (operator Q&A, 2026-08-03)

1. **`EXPECTED_SCHEMA` stays code-owned in MCP** (draft had proposed
   re-sourcing it from the manifest). Two reasons: the operator clarified its
   purpose — it declares what the CODE expects, so live-DB divergence flags a
   code-synchronization issue — and inspection showed its keys also derive
   MCP's TRUNCATABLE/DELETABLE table lists, so sourcing it from a DB dump
   would put unmanaged tables into destructive-operation lists. Instead,
   MCP's `schema_validator` gained an ADDITIVE, warn-only
   **contract-freshness check**: live DB vs the published contract, catching
   "DB changed but nobody regenerated" — the failure mode that would strand
   readers on a stale contract. (Gracefully skipped if eidr-core is absent.)
2. **Stray DDL copies retired**: MCP `src/eidr_mirror_db.sql` (out of date —
   operator deleted), XML_to_JSON's copy (outdated — operator deleted), and
   MCP `db/eidr_mirror_db.sql` (was current, manually maintained — deleted
   2026-08-03 now that the generated contract + dump tool replace the manual
   workflow; recoverable from MCP git history). **The manual-update workflow
   is replaced by running the dump tool.**
3. **Reader list includes the match-audit reader** (§7.5) — folded into BMR-Review; its
   audit path reads the mirror through the same package, so BMR-Review's
   assertion covers it.
4. **MySQL export kit: out of scope** (§7.4).
5. Owner provisioning/bootstrap scripts (e.g. eidr-dq's `db/eidr_dq_db.sql`,
   which also seeds reference data) remain in their repos where genuinely
   needed for CREATION; the eidr-core contract is what CONSUMERS build
   against, and `--check` is the drift alarm between the two.

## Change workflow (the alert loop)

1. Schema change happens in the owner program (MCP / eidr-dq / LanguageCode /
   eidr-imdb / eidr-tvmaze).
2. Owner (or operator) runs the dump tool for that DB → version bump +
   CHANGES entry → commit/push eidr-core.
3. Consumers learn via: their `assert_tables` startup checks / test suites;
   the CHANGES entry naming affected tables (operator relays targeted
   warnings via CLAUDE.md change logs); and MCP's freshness warning if
   regeneration was forgotten.

## History

* **v1.0 (2026-08-03)**: approved and landed (unversioned until v1.1); the
  fourth database (2026-09-11) and the exit codes 2-4 (2026-12-03) were
  added without a version.
* **v1.1 (2026-12-04)**: operator scratch tables (rule added, operator
  ruling 2026-12-04): excluded from `manifest.json` `tables`, `schema.sql`
  and `--check`; listed in the new manifest key `excluded_tables`. The
  dq, language and mirror contracts were regenerated to 2026.12.04 (eidr-core
  0.95.0).
* **v1.1.1 (2026-12-28)**: the fifth database, `tvmaze_db` (owner and only
  writer eidr-tvmaze; first contract 2026.12.28, 13 tables, no excluded
  table). No rule, format or exit code changes, so the patch level moves and
  no existing contract is regenerated (eidr-core 0.126.0).
* **v1.1.2 (2027-01-01)**: the table count of `eidr_dq_db`, whose contract is
  regenerated to 2027.01.01 (eidr-core 0.142.1). No rule changes.
