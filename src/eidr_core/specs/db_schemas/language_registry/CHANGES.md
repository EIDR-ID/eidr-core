# language_registry schema changes

## 2026.12.04 — 2026-12-04T23:23:28+00:00
(from 2026.12.03)
* EXCLUDED table temp (operator scratch table; no longer in the contract)
* excluded_tables: [] -> ['temp']

## 2026.12.03 — 2026-12-03T16:31:34+00:00
(from 2026.08.03)
* temp: removed column ISO Language Code	Language Name
* temp: removed column group_code
* temp: removed column group_name
* temp: removed column language_name
* temp: removed column rule_no

## 2026.08.03 — 2026-08-03T16:30:18+00:00
Initial contract: 7 tables.

