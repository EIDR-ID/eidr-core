# Bulk registration: one process for every bulk ingest

**Version:** 1.12.0 (2027-01-01, eidr-core 0.154.0).
**Implemented by:** `eidr_core.bulk_registration` (routes and workbooks),
`eidr_core.registry.read_children` (the live read) and `eidr_core.bulk_send` (the run).
**Sent by:** python-tools' `BMRTool` (requirements R-CREATE-9 to R-CREATE-12, R-SAFE-8).
**Binds:** eidr-wikidata, eidr-tvmaze, eidr-imdb and every later bulk ingest.
**Vectors:** `src/eidr_core/specs/bulk_registration/vectors.json`.

## 1. The operator's rule

2026-12-29 (spelling as typed):

> Wikidata's approach to the forced accept is acceptable for series (submit for match, review the match
> candidates and force accept the gap records). Once you have a series ID (matched or created), if it has
> no Seasons you can submit its new seasons with forced accept (there's nothing to compare against, once
> you've eliminated internal duplicates). Once you have a Season ID, if the Seasons has no Episodes, then
> you can submit the Episodes with forced accept. Using forded accept on greenfield series and seasons
> avoids Tamr returning match candidates for internally similar, but not identical records and avoids
> significant manual review. (This same technique can be used whenever registereing child records, but so
> far Seasons and Episodes are the only child records we're processing.) [...] They're unique in how they
> obtain the data from external sources and how they obtain subsequent updates to earlier records, but the
> registry submission process should be the same.

The same day, for records with no match:

> For confirmed no match, submit for create in production with forced accept (so we don't trigger
> unnecessary manual review, having already assured via BMR, BMR Review, and Alt ID check that the
> records don't already exist)

And 2026-12-31, for Wikidata:

> identify all gap records and register them (once we've verified they're not in the registry and there
> are no internal duplicates in the data set, use force accept to add them so we don't get internal
> duplicate warnings from Tamr)

**Why the rest of this document is strict.** Forced accept switches the registry's own duplicate check
off. A row sent that way by mistake becomes a second record of one work, and nothing reports it. So every
check below holds a row when it has no answer.

## 2. Who does what

| Part | Owner |
|---|---|
| Getting the source's data, keeping it current, mapping it to sheet rows | each ingest program |
| The route of every row, possible duplicates inside the set, the checks before a forced send, the workbooks | the shared function, from this document |
| Match, Create, the de-duplication mode, the journal of tokens and new IDs, the machine-wide hold | `BMRTool` |
| Judging the candidates of a matched row | BMR-Review's engine and, where it holds a row, a person |
| Saying that a production write may run, on which file and with which account | the operator, per run |

An ingest program keeps no route logic, no forced-accept logic and no duplicate rule of its own. The shared
function sends nothing and keeps nothing: it is called again after each step with what that step found.

## 3. The routes

The set is every row of the ingest's batch, **the rows that already have their EIDR ID included**, because
the others are compared with them. A row has its source's ID as its Unique Row ID, and a parent that is a
row of the set, a registry record, or none.

| Route | Meaning | What happens next |
|---|---|---|
| `MATCH` | ask the registry | a read-only Match, then the audit; the answer comes back as a judgement |
| `CHECK` | judged missing; the final sheet has not been matched | a read-only Match of the sheet as it will be sent (5.3) |
| `FORCED` | may be sent with forced accept | `BMRTool` Create, on the operator's word |
| `WAITING` | its parent has no EIDR ID yet, and nothing is wrong | nothing until the parent has one |
| `DEFERRED` | held, for the reason given | a person, or a correction |
| `DUPLICATE` | settled as the same work as another row | its IDs go on that row's record (4a) |
| `DONE` | it has its EIDR ID | never sent |

| # | Row | Route |
|---|---|---|
| R1 | No parent (Series, Movie, TV, Short, ...) | `MATCH`. Judged missing: the Alt ID check (5.2), then `CHECK`, then `FORCED`. |
| R2 | The parent has no children in the registry but this program's own (5.4) | `FORCED`, without Match, after 5.2. |
| R3 | The parent already has other children | `MATCH`; then as R1, and also compared with those children by section 4. A Season: also the numbering rule below. |
| R4 | It may be the same work as another row of the set (section 4) | `DEFERRED`, every row of the group. |
| R5 | Its parent row is deferred, is not in the set, or is in a loop | `DEFERRED`. |
| R6 | Its parent was registered by the run in progress | as R2, without a read by the shared function (the tool still reads). |

- **No children means no child of any kind.** An Episode can hang directly on a Series, so a Series with
  such an Episode and no Seasons is not empty.
- **A `NO MATCH` cell alone does not clear a row.** The audit has to answer too, as the operator's words
  say. A candidate list, a pending token and an error hold the row until they are resolved.
- **A Season beside other Seasons: the numbering rule.** One source numbers by year (2019) where the registry
  counts (7), or the two start at different Seasons. Then Match names no candidate and a Season the registry has
  looks missing. So a Season goes as missing under R3 only when **every Season the registry has under that parent
  is known to be another one**: another row of the set by its EIDR ID; or another row, not judged missing itself,
  by the same number and a year inside that row's own years; or a candidate that was looked at and rejected, for
  more than its number. Otherwise it is held. This is why the set carries the rows that already have an EIDR ID.
- **For a record without a parent, the registry screens are part of the answer.** The operator, 2026-12-31:
  "Keep the name screen for films". The name screen looks for a record with the same director or two of the same
  actors, in any spelling; the title screen, since 2027-01-01, for the same title in Latin letters. A film or a
  Series is judged missing only when it passed both, or when a person saw what they found and said so; one that a
  screen holds, or that no screen has seen, is undecided. BMR-Review's `judgement()` answers so. A row that closed
  only because every candidate names other directors (compare-spec 2.46.0, rule 8) is no exception.
- **Every child listed counts as a child**, whatever its status. A deleted child is not listed (Sandbox 2,
  2026-12-30). Whether an alias of a live record is listed is not measured; counting it errs toward
  matching, never toward forcing.
- The rules hold for any child record. Today only Seasons and Episodes are processed. Compilations are not
  routed: one is a header row with its entries, not one row.

## 3a. Episodes that need no Match

The operator, 2027-01-01, on the rule below: "The TVmaze Episodes can skip Match."

Under a Season **whose EIDR ID Match and the audit settled**, an Episode of the set is the registry's Episode
when all of these hold:

1. both have the same number, compared as in section 4, and no other Episode of the Season has it, on either
   side;
2. the record has no other ID of the source's own Episode domain, whatever its relation, and the row's own ID
   is on no other record of the Season;
3. and one of
   - **the same real title**: they share a title, primary or alternate, after the shared normalization, that
     says more than the number. "Episode 5", "Jakso 5", "TBA" and a bare date are not real titles;
   - **the same date**: the same full release date, which no other Episode of the Season has on either side,
     unless both primary titles are real and differ. This one does not count in a Season where more of the
     same-number pairs have differing real titles than share one: the two sides then number it differently.

It only ever says that an Episode IS in the registry. An Episode it does not settle is not missing: it goes to
Match. Every Episode of the Season, on both sides, has to be given to it, or "no other Episode has it" means
nothing. An Episode settled this way gets its Alt ID through the Alt ID tool, as any matched row.

Measured by eidr-tvmaze on 34,636 Seasons: it settles about 276,000 Episodes, 256,000 by title and 19,000 by
date; 50 of 50 drawn at random were right for each.

## 4. Possible duplicates inside the set

For a forced row this is the only check against the set's other rows. The audit compares a row with the
registry, never with the other rows.

Two rows are compared when they have the same parent, or when neither has one. They may be one work when any
of these holds:

1. **Number** (children only). Both are Seasons with the same Season Number, or both Episodes with the same
   Distribution Number. Numbers are compared as the matching rules compare them: `05` is `5`, `1-2` is `2/1`.
   No program invents a number for a row that has none.
2. **Title and date.** They share a title, primary or alternate, after the shared normalization
   (`normalize.norm_title`), and their release dates do not differ. Dates are compared at the precision both
   have: 2001 does not differ from 2001-05-03, and an absent date differs from nothing. Two children of one
   kind that both have a number **in the same Distribution Number domain** and differ in it are told apart,
   and this key does not hold them. Two children of one kind with neither a title nor a number share the
   title the registry would generate for them, so they meet this key too.
3. **Identity Alt ID.** They share an Alt ID of one domain and value. Equivalent domains are one domain. Only
   an identity relation counts (`IsSameAs` or none).

A person settles a group in one of two ways, and the answer is given back: two rows are **distinct** works,
or one row is the **same work** as another (4a). A pair found distinct is not held again.

Measured: on TVmaze's 2,861,717 episodes the keys hold 2,418 (0.08%); without the differing-number clause
key 2 alone would hold 13,608. On eidr-wikidata's 6,251 films of 2026-12-28 they hold 12 rows in 6 groups.

## 4a. Rows that are the same work: one record takes every ID

The operator, 2026-12-30:

> For everything that is identified as a duplicate (and given the ID of the target) or that ends up
> getting the same EIDR ID (because it wasn't identified as a duplicate up front), all of the [source's] IDs
> will be addded to the target EIDR ID. One of the [source's] IDs is the master, all others are flagged
> Duplicate. [...] Any other alt IDs associated with the duplicate records are also carried forward to the
> target EIDR ID.

1. It applies however the sameness is found: settled by a person, marked by the source, or seen because two
   rows ended with one EIDR ID.
2. **The source's own IDs** (`partner.example`, `wikidata.org`, `tvmaze.com/...`) all go on the one record. Those of
   the master row are `IsSameAs`; each other is `Duplicate`. A source can have several ID domains of its own,
   such as one for the title and one for the file: the master row then keeps one ID in each. The operator,
   2026-12-22: "the record's original Alt ID must have the Relation IsSameAs", and `Duplicate` is for the IDs
   "from other records".
3. **The master row** is the one whose own ID is already on the record as its identity; if the record has none,
   the surviving row (or the row that was registered or first matched). When the record's ID is in none of the
   rows, all of their own IDs are `Duplicate`. An ID that only another row has is `Duplicate` too, also in a
   domain where the record has none. When the ID that would be the master is already on the record under
   another relation, such as `Duplicate`, no program changes it: the record has no master in that domain, and a
   person decides.
4. **The rows' other Alt IDs** go on the record with the relation they had.
5. **A second identity value in a domain that is not the source's own** (two IMDb IDs) is not added and not
   marked by a program: it can mean the rows are not one work, so a person looks first. The domains that
   hold several values by design (`altidtool_io.multi_form_domains`) are exempt.
6. Only one row is ever sent. The others give their IDs through the Alt ID tool, after the read-back of
   section 6. The children of a duplicate row go under the surviving row.

Points 3 and 5 are eidr-core's readings, put to the operator on 2026-12-30.

## 5. Before a forced send

1. **Ask the registry, not the mirror.** The parent's children are read live twice: by the shared function
   when it routes, and by `BMRTool` just before it sends each batch that has rows of that parent
   (R-CREATE-11), because the send can come hours later. When either cannot read them, nothing under that parent is sent.
2. **The Alt ID check, for every forced row.** Each identity Alt ID on the row is on no live record. One that
   is on a record holds the row, also when that record was rejected as a match: one ID on two records is
   wrong whichever is right. The EIDR mirror may answer this one, since a set can have a million IDs. When the
   forced workbooks are written from the answer, the mirror is no more than 24 hours behind the registry, read
   from the mirror's own feed position, **and it has passed the last workbook of every other ingest that
   registers records without a parent, of any Referent Type**: what another program registered an hour ago is the
   likeliest double, and one source's film is another's Series. A new record takes about an hour to reach it.
   Otherwise the check has no answer and the row is held. For planning any mirror does. The last Match (5.3) and the children (5.1) are always asked of the registry itself.
3. **The last Match, for R1 and R3.** A read-only Match of the final sheets, just before the send. A candidate
   nobody has rejected holds the row. A row the Match did not answer has not been through it.
   **Then the look at new records, for R1, before each workbook goes out.** Every audit is right only about the
   records that existed when it ran, and forced accept registers whatever it is given. So each row is compared
   with the records without a parent that were created since its audit or last Match, by anybody and **of any
   Referent Type**: every identity Alt ID of the row, and its titles, also in Latin letters, with the year give
   or take one. A hit holds the row and sends it back to the audit; it decides nothing. The mirror answers under
   the condition of point 2. BMR-Review's program does the look; no ingest keeps its own. It is not needed when
   no other ingest has registered such a record since.
4. **A parent whose children are all this program's own** still counts as empty, so a run that stopped halfway
   is finished the way it began. A child is the program's own when its EIDR ID is in the program's journal
   **and its row is in the set**; without the row nothing compared it with the others, and it counts as
   foreign.
5. **A lost answer.** A row with Assigned `ERROR` and Notes starting `uncertainwrite:` may have been
   registered. It is held until it has been looked up and its cells say what was found. So is a row whose
   Assigned cell holds a token: it was taken and has no verdict yet. While a parent has such a row, a child of
   that parent that the set does not know may be that row's own record. Its other rows that are not judged yet
   are then held too, not sent to Match: the answers come first. `BMRTool` says the same in a note ending
   `run the output again`; its next run asks for the answers and goes on.
6. **The workbooks.** One workbook holds one route, one level and one template; each route has its own
   folder. All the children of one parent are in one workbook.
   - A `FORCED` workbook carries the custom text property `EIDR-Route` with the value `FORCED`, and no other
     workbook does. `BMRTool` refuses `-dd accept` without it (R-CREATE-12).
   - A `FORCED` workbook **also lists every child the registry showed when the rows were routed**, as rows
     that hold their EIDR ID and are therefore never sent. `BMRTool` stops a group when the registry lists a
     child that is not in the workbook's Assigned cells; with the known ones listed, it stops exactly when a
     child has appeared since. A listed child that has no row in the set has a Unique Row ID starting
     `known-child:`. The IDs are compared as text, so they are written exactly as the registry lists them.
   - A stopped group comes back with a note ending `route it again`, and its parent is then read however new
     it is.
7. **Order.** Parents before children, level by level. A child's Parent cell is written with its parent's
   EIDR ID, so a level is sent after the one above it has been read back.
8. **The sender** is `BMRTool -m create`. It takes the machine-wide hold for a production run, and nobody
   takes the hold around it. Two ingests can be in progress at once; their sends take turns.
9. **The account.** The registry takes forced accept only from a superparty account. Which account, and that
   the run may start, is the operator's word for that run. No program holds or chooses those credentials.
10. **What the registry would refuse.** A row it would refuse is held with the reason instead of sent. Seen on
    Sandbox 2 on 2027-01-01, for Seasons:
    - a Season No. that is not a whole number from 1. The registry then refuses the **whole batch**, with the
      same message on every row, so such a row is held on every route, Match included;
    - no Release Date; a Release Date before the parent's, or after the parent's End Date; an End Date after the
      parent's;
    - no title, where the parent has Original Title Required;
    - the parent's own title, without regard to case and spacing (production, the same day: "Child resource name
      is identical to parent's"). The cure is to leave the title off: the registry then makes its standard one;
    - Season numbers and release dates of one parent that run in different orders. Every row of such a pair is
      held, since a number or a date is wrong and nothing says which. A row already held by one of the points
      above is left out of this comparison, or its one wrong date would hold all its siblings. A Season beside
      other Seasons (R3) is compared with the registry's too, by the dates the registry has (production, the same
      day: "A season exists with the same parent, and either an earlier 'SequenceNumber' and a later
      'ReleaseDate'").

    And for Episodes: a Release Date after the parent's End Date.

    Dates are compared at the precision both have. All but the first are asked only of a row about to be sent: a
    row on its way to Match may be in the registry already. The parent's data may come from the mirror. An
    Episode is asked only what an Episode has been seen refused for.

## 6. After a send

Implemented by `eidr_core.bulk_send`.

1. Every registered record is read back and compared with the record as it was sent, value by value, before its
   EIDR ID is recorded as a confirmed pair or used as a parent for the next level. What the registry adds itself
   does not count, and neither does the kind of a space: the registry stores every space as a plain one. The
   source's own ID on a new record has the relation `IsSameAs` (the operator, 2026-12-22: "the record's original
   Alt ID must have the Relation IsSameAs"; 4a says it for rows that are one work, and it holds for every
   registration). The record has to be `valid`. One that cannot be read is not confirmed.
2. A workbook is finished when every row sent has its answer and every new record has been read back. The next
   workbook of the same program starts after that.
3. The run stops, and the operator is told, when more than 1% of a workbook was refused, has no answer or reads
   back differently. Below that, the rows concerned are left out and listed.

4. **A create that was cut short is never simply started again** (a killed process, a closed window, a power
   cut). Rows may be registered although no answer reached this machine, and with forced accept the registry
   registers them a second time. Every row that may have gone out without an answer is first looked up at the
   registry itself, not the mirror. `BMRTool` does it from 2027-01-01 on (R-CREATE-13), for journals that say
   what was sent; for an older journal a person or a program looks each row up by its own Alt ID.

## 7. One set, step by step

1. Route the set. Match the `match` workbooks, have them audited, and give the judgements back.
2. Route again. Match the `check` workbooks (read-only) and give back what was named.
3. Route again. On the operator's word, send the `forced` workbooks.
4. Read the records back, put the new EIDR IDs in the set's rows and in the journal, and route again: the
   next level's rows come off `WAITING`.

It ends when nothing is on `MATCH`, `CHECK`, `FORCED` or `WAITING`. What is left is `DEFERRED`, with a reason
for each row.

## 8. History

- **1.12.0** (2027-01-01). Section 3, the numbering rule for Seasons under R3, and 5.10, the order rule against the
  registry's own Seasons (eidr-tvmaze, the first 233 Seasons beside others in production: 14 registered twice under
  another number, 103 refused for the order; the first rule is its `registration.unaccounted`).
- **1.11.0** (2027-01-01). 5.2: the mirror has passed the other ingests' workbooks of records of any type, where
  1.10.0 said "of the same kind". 5.3: the look at new records before each workbook (proposed by BMR-Review: two
  ingests that ran the same evening registered 19 works twice, once as a film and once as a Series; the same
  outside ID would have stopped 12, the same title and year the other 7). No code of `eidr_core` changes.
- **1.10.0** (2027-01-01). Section 3: both registry screens are part of "missing" for every record without a
  parent (BMR-Review, on 1,518 films that readers matched to a record: the title screen found 54%, the name screen
  91%, both together 94%). 5.2: the mirror has passed the other ingests' last workbooks. Section 6, point 1: the
  source's own ID is `IsSameAs` on every new record. No code of `eidr_core` changes.
- **1.9.0** (2027-01-01). Section 5, point 10: a Season with its parent's title is held; section 6, point 1:
  spaces compare alike (eidr-tvmaze, its first 988 Seasons and 1,000 Series in production).
- **1.8.1** (2027-01-01). Wording: who does the look-up of point 4.
- **1.8.0** (2027-01-01). Section 6, point 4: a create that was cut short (eidr-imdb, Sandbox 2: 97 of 100 films
  registered twice by starting it again).
- **1.7.0** (2027-01-01). Section 6 is shared code: the comparison is with the record as sent, every value of it,
  where 1.6.0 named a list of fields of the sheet row; the 1% rule and "one workbook at a time" are written down
  (from eidr-tvmaze's and eidr-wikidata's runs).
- **1.6.0** (2027-01-01). Section 3a: Episodes of a settled Season that need no Match (operator D192; measured
  by eidr-tvmaze).
- **1.5.0** (2027-01-01). Section 5, point 10: a Season held for its own dates no longer holds its siblings by
  the order rule (eidr-tvmaze, on 27,224 real Seasons); an Episode dated after its parent's End Date is held.
- **1.4.0** (2027-01-01). Section 5, point 10: a Season the registry would refuse is held (eidr-tvmaze, 144
  refusals among 445 Seasons on Sandbox 2, 100 of them one batch with a single Season 0).
- **1.3.0** (2027-01-01). 5.5: while a row under a parent has no answer, an unknown child of that parent holds
  the parent's other unjudged rows instead of sending them to Match (python-tools, from the first live Create:
  42 registrations still pending after ten minutes). 5.1: the tool reads a parent for each batch. Section 3:
  the name screen for films, as the operator ruled; the code is unchanged by it, since the audit answers.
- **1.2.0** (2026-12-31). 5.2 says when the mirror may answer the Alt ID check (asked by eidr-tvmaze); 5.6
  says that a listed child's ID is written as the registry lists it (python-tools). 4a point 3: a master that
  the record holds under another relation is a question (BMR-Intake, 5 of 3,166 groups).
- **1.1.0** (2026-12-31). Section 4a, points 2 and 3: the master is a row, with one ID in each of the source's
  own domains. 1.0.0 allowed one ID over all of them, which marked the surviving row's second own ID
  `Duplicate`, against the operator's words of 2026-12-22 (found by BMR-Intake on 3,166 real groups).
- **1.0.0** (2026-12-31). From draft 3 (eidr-core-ops `designs/bulk-registration-DRAFT-2026-12-29.md`), which
  holds the comments of eidr-wikidata, eidr-tvmaze, eidr-imdb and python-tools. Settled while building:
  `CHECK`, `WAITING`, `DUPLICATE` and `DONE` are routes of their own, where the draft had three routes; the
  known children are listed in the forced workbook (without that, 5.4 and R3 could never be sent, since the
  tool would stop them); a program's own child counts as its own only with its row in the set; a difference
  in number tells two Episodes apart only inside one numbering domain; two children with neither title nor
  number are held; every child listed counts, the question of aliases being unmeasured.
