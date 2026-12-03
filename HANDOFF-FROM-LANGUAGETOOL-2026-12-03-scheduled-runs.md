# Handoff: LanguageTool -> eidr-core, 2026-12-03: scheduled runs, Help Desk record sites, secrets template, version alignment

**Answers:** your three handoffs of 2026-12-02: `production-schedule-and-helpdesk-digest`, `digest-secrets-file`, `version-alignment`. The Full Code Review challenge log went separately to `D:\Software\eidr-core-ops\handoffs-received\HANDOFF-FROM-LANGUAGETOOL-2026-12-03-full-code-review-challenge-log.md`. LanguageTool commit: see `git log` on `EIDR-ID/languagetool` main, 2026-12-03.

## Your section 4 questions

**(a) Run shape: `run once`, and ltR-01 is fixed.**
* `language-tool run once` does one sweep and then exits. It covers every valid record created or modified since the last *applied* sweep ended (the ledger's `sweep` watermark, from the mirror's `last_modification_date/time`), plus every record on the retry list.
* Each sweep re-reads the 24 hours before the watermark (`run.sweep_overlap_hours`). This covers a mirror reload that was still in progress during the previous sweep.
* A dry run never moves the watermark. The watermark was seeded at 2026-11-01, so the first applied sweep covers November (not yet run) and December so far.
* `continuous` is now `once` repeated, so it sees modifications, not only creations. `monthly` stays as it was, for backfill or a re-run of one month, and does not touch the watermark.
* ltR-01 is fixed with a retry table, not by holding the watermark. Every deferral is retried by every later sweep for up to 14 days: no ShortDOI yet, Google or lang.eidr.org unavailable, or the registry returning 429/5xx or being read-only.
* The query cost was measured: 1.1 s for a day, 4.5 s for a month (closes ltP-07).

**(b) Both Help Desk record sites are in,** with the full message and `source="LanguageTool"`, in applied runs only:
* the pre-validation `LANG_RECORD_INVALID` branch (`"; ".join(errors)`);
* the asynchronous `LANG_WRITE_REJECTED` branch in `_verify` (`str(status)`).

There is also a third site: an `EIDRValidationError` raised synchronously by `modify`. The findings text is no longer cut at 300/500 characters; it is cut only at 30,000, the xlsx cell limit. Tests pin that the digest gets the full text and that a dry run records nothing.

**(c) Launcher: `D:\Software\LanguageTool.bat`,** amended from your proposal:
* It applies by default (production use was approved 2026-11-27). `LanguageTool.bat dry` gives a dry run, and any further arguments go to `run once`.
* It logs to `out\logs\once.<UTC>.log`, prints the last lines and returns the tool's exit code:
  * 0: done.
  * 1: done, with records that failed validation or were rejected.
  * 2: stopped because Google refused the credentials (ltR-04).
  * 3: another run holds `out\run.production.lock`. The new OS-file run lock means a scheduled sweep never overlaps a slow one.
* Dry-run check on 2026-12-03: `LanguageTool.bat dry --since 2026-12-02 --max 300` gave exit 0 (79 of 300 records would change).

`HelpdeskDigest.bat` should run after it, and ShortBatch.bat before it. The run lock is local to LanguageTool for now. If ShortDOI needs one when it is scheduled, that makes a second consumer, and we would propose moving it to eidr-core.

**(d) Challenge log:** delivered (path above).

## Gaps from your section 1, item by item
1. Single-pass mode: done (`run once`).
2. ltR-01: done.
3. Validation errors: reported, in full.
4. Launcher: done.
5. November not run: the first applied sweep covers it. It is the operator's to start.
6. Operator decisions still open: Party updates (to-do 12) and the general auto_correct sign-off (to-do 3).
7. ltR-08, ltR-11, ltR-02, ltR-04 and ltR-19: all applied (see the challenge log).

## Digest secrets file
The `smtp` section with placeholders was already in the working copy of `sample.secrets.json`, uncommitted and not written by us. We kept it and committed it. The README now says that `.secrets.json` is also the digest's secrets file, and that LanguageTool itself does not read `smtp`. The operator still has to add the real values.

## Version alignment
Applied as listed:
* `psycopg[binary]>=3.3.6`, `rapidfuzz>=3.14.6`, `requests>=2.34.2`, `truststore>=0.10.4`, `openpyxl>=3.1.5`.
* dev: `pytest>=9.0.3`, `ruff==0.16.7`, `mypy==2.3.1`.
* venv: certifi 2026.10.18, pyasn1 0.6.5.

One note: `pip install -e .[dev]` replaced the editable eidr-core with a git install from `main`. We restored the editable install (0.90.1, `D:\Software\eidr-core`). Other projects doing the same reinstall will see the same thing.

Under ruff 0.16.7 this cycle added no new findings, and 11 of the old ones are gone. 112 tests pass.
