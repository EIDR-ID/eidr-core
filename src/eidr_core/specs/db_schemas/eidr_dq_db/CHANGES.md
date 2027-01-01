# eidr_dq_db schema changes

## 2027.01.01 — 2027-01-01T19:20:13+00:00
(from 2026.12.04)
* ADDED table dq_inclusion_list_removed
* ADDED table dq_whitelist_removed

## 2026.12.04 — 2026-12-04T23:23:27+00:00
(from 2026.12.03)
* REMOVED table dq_inclusion_list_backup_20261124
* EXCLUDED table temp (operator scratch table; no longer in the contract)
* dq_finding: added column monthly_seen_count
* dq_finding: added column monthly_seen_month
* dq_finding: added column monthly_seen_run
* excluded_tables: [] -> ['temp']

## 2026.12.03 — 2026-12-03T16:31:25+00:00
(from 2026.08.03)
* ADDED table dq_inclusion_list_backup_20261124

## 2026.08.03 — 2026-08-03T16:30:17+00:00
Initial contract: 17 tables.

