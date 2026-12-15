# eidr_mirror_db schema changes

## 2026.12.15 — 2026-12-15T23:16:00+00:00
(from 2026.12.04)
* content_associated_orgs: added column sort_name
* content_associated_orgs_self: added column sort_name
* party_core: added column organization_id
* service_core: added column region

## 2026.12.04 — 2026-12-04T23:23:28+00:00
(from 2026.08.03-1)
* EXCLUDED table temp (operator scratch table; no longer in the contract)
* excluded_tables: [] -> ['temp']
* schema.sql only (the manifest carries no indexes, so the tool's diff cannot
  see these; added by hand 2026-12-04): duplicate indexes
  idx_content_provenance_content_id and idx_countries_self_cid dropped by the
  operator (2026-12-04); lookup indexes idx_content_alt_ids_lower_alt_id,
  idx_content_credits_lower_name and idx_content_credits_self_lower_name
  (btree on lower(...)) present since the 2026-12-03 dump.

## 2026.08.03-1 — alias tracking
(from 2026.08.03)
* ADDED table alias_log (id serial PK, content_id UNIQUE, creation_type,
  logged_at DEFAULT now; index on logged_at DESC). Written by MCP before
  record deletion (alias tracking, MCP commit 7d0e02a); excluded from
  TRUNCATABLE/DELETABLE. Retroactive entry: the manifest edit predated
  the live table; the table was created 2026-08-03 with a corrected DDL
  (the hand-written contract omitted the id SET DEFAULT nextval, which
  would have failed MCP's insert path) and the contract regenerated from
  the live DB.

## 2026.08.03 — 2026-08-03T16:30:17+00:00
(from 2026.08.03) No structural changes; regenerated.

