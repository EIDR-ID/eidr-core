"""Send the forced workbooks of a bulk registration, one at a time, and read
every record back (``specs/bulk-registration.md`` sections 5 and 6).

``bulk_registration.route`` and ``write_workbooks`` decide what may be sent;
python-tools' ``BMRTool`` sends it. This is the loop between them, which every
ingest needs and where a mistake is silent: a workbook sent before the one
above it was answered, a row still pending counted as registered, a record
taken as right because the registry said "success".

Extracted on 2027-01-01 from eidr-tvmaze ``scripts/register.py``, when
eidr-imdb became the next program to need it; the rule that a record which is
not "valid" counts as different is from eidr-wikidata
``scripts/verify_registered_rows.py``. What changed on the way:

* **The caller gives the operator's words, the phrase and the reader.** This
  module holds no credentials, no account and no approval. Without
  ``production_phrase`` it refuses the production registry, and a workbook
  that no entry of ``permissions`` covers stops the run before anything is sent.
* **A finished workbook leaves a mark** (``done/<name>.json``, with the EIDR ID
  of each row), so a run over many days does not read everything again after a
  restart, and the caller has the IDs for the next level.
* **A dry run counts only when it is complete and newer than its workbook.** An
  interrupted one would otherwise stop every later run, and one of an older
  workbook would be compared with records it does not describe. When the
  workbook changed after rows of it were sent, the run stops.
* **A create that was cut short is started again only when its journal says
  what was on its way.** ``register.py`` always did; see ``_CUT_SHORT``.

What is compared is the record as sent (the dry run writes it from the sheet
row) with the live record. That a sheet row becomes the right record is
BMRTool's own contract and its own tests.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from eidr_core import registry_hold

__all__ = [
    "MOST_EXCEPTIONS",
    "BulkSender",
    "SendStopped",
    "Sent",
    "differences",
    "read_back",
    "run_tool",
]

PRODUCTION = "production"
#: The operator's limit for what may fail: above 1% of a workbook, the run stops.
MOST_EXCEPTIONS = 0.01
#: How long BMRTool waits for a batch before it sends the workbook's next one, in seconds. Short:
#: one to five of 100 operations stay pending for minutes after the rest (eidr-imdb, Sandbox 2,
#: 2027-01-01), and meanwhile nothing is sent and no other program can create. The rest gets its
#: answer from ``_ask``. A later WORKBOOK never starts before this one is answered and read back.
_BATCH_WAIT = 30
#: Seconds between two rounds of asking about rows the registry has not answered for.
_ASK_AGAIN = (60, 120, 240, 480, 600)
_PASSES_WITHOUT_CHANGE = 3
_FORCED = ("-dd", "accept", "-b", "-bs", "100")
_LENGTH = re.compile(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:([\d.]+)S)?")

#: Why a create that was cut short is started again only when its journal says what was on its
#: way: BMRTool once wrote a row's answer when it came, not that the row had gone out. Sent again,
#: a batch whose answer was lost is registered twice, because forced accept switches off the check
#: that would catch it (eidr-imdb, Sandbox 2, 2027-01-01: 97 of 100 films). Since python-tools
#: 11cf720 a batch is in the journal before it leaves ("journal": 2 in the run line), and --finish
#: asks the registry about it and never sends an unsettled row.
_CUT_SHORT = ("{book}: BMRTool was cut short, and rows may be registered without an answer here. "
              "Do not send it again: look up every row without an answer at the registry itself, "
              "by its own Alt ID ({journal})")
_JOURNAL_WITH_SENDING = 2

Outcomes = dict[int, dict[str, Any]]


class SendStopped(RuntimeError):
    """The run stopped and a person has to look: a dry run that is not clean,
    more than ``MOST_EXCEPTIONS`` of a workbook failed, or the files changed
    under the run. ``sent`` is the workbook's result when it was sent."""

    def __init__(self, message: str, sent: Sent | None = None) -> None:
        super().__init__(message)
        self.sent = sent


@dataclass(frozen=True)
class Sent:
    """What became of one workbook. ``registered`` maps a Unique Row ID to its
    new EIDR ID, only for records that read back as sent; ``different`` maps an
    EIDR ID to what is missing from its record; ``not_registered`` maps a
    Unique Row ID to the registry's or the tool's reason."""

    workbook: str
    rows: int
    registered: dict[str, str] = field(default_factory=dict)
    different: dict[str, list[str]] = field(default_factory=dict)
    not_registered: dict[str, str] = field(default_factory=dict)


# -- the comparison --------------------------------------------------------------

def _same_length(text: str) -> str:
    """A length in seconds: the registry writes PT60M back as PT1H."""
    found = _LENGTH.fullmatch(text)
    if not found or not any(found.groups()):
        return text
    hours, minutes, seconds = (float(x or 0) for x in found.groups())
    return f"{hours * 3600 + minutes * 60 + seconds:g} s"


def _facts(xml: str | bytes) -> Counter[tuple[str, str, str]]:
    """Every value with its place and attributes, without the root's name (a
    record is sent as ``Season`` and read as ``SelfDefinedMetadata``)."""
    found: Counter[tuple[str, str, str]] = Counter()

    def walk(element: ET.Element, path: str) -> None:
        # Every run of spaces is one plain space: the registry stores U+202F as
        # U+0020 (eidr-tvmaze, production, 2027-01-01).
        text = " ".join((element.text or "").split())
        if element.tag.rsplit("}", 1)[-1] == "ApproximateLength":
            text = _same_length(text)
        if text:
            found[path, json.dumps(sorted(element.attrib.items())), text] += 1
        for child in element:
            walk(child, f"{path}/{child.tag.rsplit('}', 1)[-1]}")

    walk(ET.fromstring(xml), "")
    return found


def differences(sent: str | bytes, live: str | bytes) -> list[str]:
    """What was sent and is not in the live record, as ``"<path> <value>"``,
    and a status other than ``valid``. What the registry adds itself (its ID, a
    system title) does not count, and neither does the kind or number of spaces."""
    there = _facts(live)
    out = [f"{path} {text}" for path, _attributes, text in _facts(sent) - there]
    out += [f"{path} is {text}" for path, _attributes, text in there
            if path.endswith("/Status") and text.casefold() != "valid"]
    return out


def read_back(read: Callable[[str], str | bytes], sent: Iterable[tuple[str, str | bytes]],
              threads: int = 8) -> dict[str, list[str]]:
    """EIDR ID -> differences, for the records that do not read back as sent.

    ``read`` returns the live self-defined record of an ID. A record that
    cannot be read, for any reason, is listed (``not read: ...``): it is not
    confirmed, and an unconfirmed record must never pass as a good one."""

    def one(pair: tuple[str, str | bytes]) -> tuple[str, list[str]]:
        try:
            return pair[0], differences(pair[1], read(pair[0]))
        except Exception as e:  # the reader is the caller's; see above
            return pair[0], [f"not read: {type(e).__name__}: {e}"]

    with ThreadPoolExecutor(threads) as pool:
        return {i: why for i, why in pool.map(one, sent) if why}


# -- BMRTool's journal -----------------------------------------------------------

def _outcomes(journal: Path) -> Outcomes:
    """The last outcome of each row of a journal."""
    out: Outcomes = {}
    with journal.open(encoding="utf-8") as f:
        for line in f:
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:  # cut short when the process was killed
                continue
            if entry["kind"] == "outcome":
                outcome = entry["outcome"]
                if outcome["kind"] == "succeeded":  # pending before, registered now
                    outcome["kind"] = "registered"
                out[int(outcome["row"])] = outcome
    return out


def _ended(journal: Path) -> bool:
    if not journal.exists():
        return False
    lines = journal.read_text("utf-8").splitlines()
    return bool(lines) and '"kind": "end"' in lines[-1]


def _knows_what_was_sent(journal: Path) -> bool:
    """Whether every run in the journal wrote its batches down before sending."""
    shapes = []
    with journal.open(encoding="utf-8") as f:
        for line in f:
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if entry["kind"] == "run":
                shapes.append(int(entry["run"].get("journal") or 1))
    return bool(shapes) and min(shapes) >= _JOURNAL_WITH_SENDING


def _is_open(outcome: Mapping[str, Any]) -> bool:
    """Whether the registry, or the tool, has still to decide about the row."""
    return outcome["kind"] == "pending" or (outcome.get("notes") or "").startswith(
        ("Not processed:", "uncertainwrite:"))


def _journal_of(output: Path) -> Path:
    return output.with_name(f"{output.name}.journal.jsonl")


# -- the run ---------------------------------------------------------------------

def run_tool(args: Sequence[str]) -> tuple[int, str]:
    """Runs a python-tools command: its exit code and what it printed. No
    input: a tool that would ask a question fails instead of waiting."""
    done = subprocess.run(list(args), stdin=subprocess.DEVNULL, capture_output=True,
                          text=True, encoding="utf-8", errors="replace")
    return done.returncode, done.stdout


class BulkSender:
    """Sends the workbooks of ``folder/forced`` and keeps everything it makes
    beside them (``dry``, ``created``, ``asked``, ``done``, ``send.log``).

    ``registry`` is BMRTool's name of it (``"sandbox2"``) or ``"production"``.
    ``read`` returns the live self-defined record of an EIDR ID as XML, for
    example ``lambda i: client.resolve_xml(i, resolution_type="self")``; it is
    called from several threads. ``permissions`` maps the start of a workbook's
    name (``"forced_L0_"``) to the operator's words that allow it, which go in
    the log. ``queue_party`` is the party whose waiting operations are counted for
    the log. ``production_phrase`` is what BMRTool asks for on
    production; the caller writes it out, never this module. ``give_way``:
    after meeting another program's create, leave the hold free for this many
    seconds before taking it, so that a program with more urgent rows can go
    first (eidr-tvmaze's Episodes run for days beside everyone else).

    One sender per folder. ``tool`` and ``sleep`` are for tests.
    """

    def __init__(self, folder: str | Path, *, registry: str, read: Callable[[str], str | bytes],
                 permissions: Mapping[str, str], queue_party: str,
                 production_phrase: str | None = None, give_way: float = 0,
                 tool: Callable[[Sequence[str]], tuple[int, str]] = run_tool,
                 sleep: Callable[[float], None] = time.sleep) -> None:
        if registry == PRODUCTION and not production_phrase:
            raise ValueError("production needs production_phrase, written out by the caller")
        self.folder = Path(folder).resolve()
        self._registry = registry
        self._read = read
        self._permissions = dict(permissions)
        self._party = queue_party
        self._phrase = production_phrase
        self._give_way = give_way
        self._tool = tool
        self._sleep = sleep
        self._created = self.folder / "created"

    def _say(self, text: str) -> None:
        line = f"{datetime.now():%Y-%m-%d %H:%M:%S} {text}"
        print(line, flush=True)
        with (self.folder / "send.log").open("a", encoding="utf-8") as f:
            f.write(line + "\n")

    def _bmrtool(self, function: str, book: Path, *more: str) -> int:
        name = "prod" if self._registry == PRODUCTION else self._registry
        return self._tool(["BMRTool", "--registry", name, "-m", function,
                           "-bmrin", str(book), *more])[0]

    def _queue(self) -> int | None:
        """How many operations wait at the registry; None when it does not say."""
        name = "prod" if self._registry == PRODUCTION else self._registry
        since = (date.today() - timedelta(days=2)).isoformat()
        _code, text = self._tool(["StatusTool", "--registry", name, "-pid", self._party,
                                  "-s", "pending", "-f", "count", "-after", since])
        return int(text) if text.strip().isdigit() else None

    def _permission(self, book: Path) -> str:
        for start, words in self._permissions.items():
            if start and words.strip() and book.name.startswith(start):
                return words
        raise ValueError(f"{book.name}: no permission covers this workbook")

    def _dry_run(self, book: Path) -> dict[int, Path]:
        """The record of each row, as it will be sent."""
        folder = self.folder / "dry" / book.stem
        summary = folder / f"x-{book.stem}.summary.json"
        if summary.exists() and summary.stat().st_mtime < book.stat().st_mtime:
            if _journal_of(self._created / f"{book.name}.modified.xlsx").exists():
                raise SendStopped(f"{book.name} changed after rows of it were sent")
            summary.unlink()
        if not summary.exists():
            if folder.exists():
                shutil.rmtree(folder)  # our own, left by an interrupted or an older dry run
            folder.mkdir(parents=True)
            self._bmrtool("create", book, *_FORCED, "--dryrun", str(folder / "x"),
                          "--outdir", str(folder))
        if not summary.exists():
            raise SendStopped(f"{book.stem}: the dry run did not finish")
        tabs = [t for t in json.loads(summary.read_text("utf-8"))["tabs"] if t["rows"]]
        records = {int(p.stem.rsplit("-", 1)[1]): p for p in folder.glob("x-*.xml")}
        rows = sum(t["rows"] for t in tabs)
        # A row number names a row only within one tab.
        if len(tabs) != 1 or len(records) != rows:
            raise SendStopped(f"{book.stem}: the dry run gave {len(records)} records for "
                              f"{rows} rows on {len(tabs)} tab(s)")
        return records

    def _one_pass(self, source: Path, journal: Path) -> None:
        """Runs BMRTool once. Two runs that create cannot go at the same time; ours waits."""
        more = [*_FORCED, "--outdir", str(self._created), "--finish"]
        if self._registry == PRODUCTION:
            more += ["--confirm-production", str(self._phrase)]
        told = met = False
        while True:
            hold = registry_hold.current(registry_hold.create_hold_path())
            if self._registry == PRODUCTION and hold and hold.alive:
                if not told:
                    self._say(f"waiting: {hold.describe()}")
                    told = True
                met = True
                self._sleep(15)
                continue
            if met and self._give_way:
                met = False  # look again afterwards: someone may have taken it
                self._sleep(self._give_way)
                continue
            waiting = self._queue()
            self._say(f"{source.name}: starts with {waiting} operations waiting at the registry")
            code = self._bmrtool("create", source, *more, "-w", str(_BATCH_WAIT))
            self._say(f"{source.name}: BMRTool ended with exit code {code}")
            hold = registry_hold.current(registry_hold.create_hold_path())
            if journal.exists() or not (hold and hold.alive):
                return
            # Another program was a moment faster, and nothing was sent.

    def _ask(self, output: Path, outcomes: Outcomes) -> None:
        """Asks about the pending rows of an output until each has its answer. It sends nothing
        and holds nothing, so other programs can write in the meantime."""
        told, rounds = 0, 0
        while waiting := sum(o["kind"] == "pending" for o in outcomes.values()):
            if waiting != told:
                self._say(f"{output.name}: {waiting} rows have no answer yet")
                told = waiting
            self._sleep(_ASK_AGAIN[min(rounds, len(_ASK_AGAIN) - 1)])
            rounds += 1
            folder = self.folder / "asked" / f"{datetime.now():%Y%m%d-%H%M%S-%f}"
            folder.mkdir(parents=True)
            self._bmrtool("resolve", output, "--outdir", str(folder))
            journal = _journal_of(folder / f"{output.name}.modified.xlsx")
            if journal.exists():
                outcomes |= _outcomes(journal)

    def _create(self, book: Path) -> Outcomes:
        """Sends the workbook, asks until every row sent has its answer, then sends its output
        again while rows are open: the tool holds a parent's other rows while one is unanswered.
        Each pass writes a new file beside the last one, so a restart finds its place."""
        outcomes: Outcomes = {}
        source, idle = book, 0
        while True:
            output = self._created / f"{source.name}.modified.xlsx"
            journal = _journal_of(output)
            if not _ended(journal):
                if not journal.exists() or _knows_what_was_sent(journal):
                    self._one_pass(source, journal)
                if not _ended(journal):
                    raise SendStopped(_CUT_SHORT.format(book=book.name, journal=journal))
            before = dict(outcomes)
            outcomes |= _outcomes(journal)
            if not _journal_of(self._created / f"{output.name}.modified.xlsx").exists():
                self._ask(output, outcomes)  # else a later pass has the answers
            still_open = Counter(o["kind"] for o in outcomes.values() if _is_open(o))
            if not still_open:
                return outcomes
            idle = idle + 1 if outcomes == before else 0
            if idle == _PASSES_WITHOUT_CHANGE:
                return outcomes
            self._say(f"{book.stem}: another pass for {dict(still_open)}")
            if idle:
                self._sleep(300)
            source = output

    def send(self, book: str | Path) -> Sent:
        """One workbook, from the dry run to the read-back. Returns the earlier
        result without sending or reading anything when the workbook is
        finished. ``SendStopped`` when it must not go on. The same call goes on
        where it stopped. After a create that was cut short (a killed process,
        a closed window) it goes on only when BMRTool wrote each batch down
        before sending it; rows the registry cannot settle are not sent again
        and count as not registered."""
        book = Path(book).resolve()
        words = self._permission(book)
        mark = self.folder / "done" / f"{book.stem}.json"
        if mark.exists() and mark.stat().st_mtime >= book.stat().st_mtime:
            return Sent(**json.loads(mark.read_text("utf-8")))
        self._created.mkdir(parents=True, exist_ok=True)
        records = self._dry_run(book)
        self._say(f'{book.stem}: dry run clean, {len(records)} records; allowed by: "{words}"')
        outcomes = self._create(book)
        made = {n: o for n, o in outcomes.items() if o["kind"] == "registered"}
        wrong = read_back(self._read, [(o["assigned"], records[n].read_bytes())
                                       for n, o in made.items()])
        for eidr_id, why in wrong.items():
            self._say(f"{book.stem}: {eidr_id} reads back differently: {why}")
        sent = Sent(
            book.name, len(records),
            {o["row_id"]: o["assigned"] for o in made.values() if o["assigned"] not in wrong},
            wrong,
            {o["row_id"]: f"{o['kind']}: {o.get('notes') or o.get('detail') or ''}"
             for n, o in outcomes.items() if n not in made}
            | {f"row {n}": "no answer" for n in records if n not in outcomes})
        good = len(made) - len(wrong)
        self._say(f"{book.stem}: {good} of {len(records)} registered and read back")
        if good < len(records) * (1 - MOST_EXCEPTIONS):
            raise SendStopped(f"more than {MOST_EXCEPTIONS:.0%} of {book.stem} did not go "
                              f"through: {good} of {len(records)}", sent)
        mark.parent.mkdir(exist_ok=True)
        part = mark.with_suffix(".part")  # a torn mark would read as a finished workbook
        part.write_text(json.dumps(asdict(sent), ensure_ascii=False, indent=1), "utf-8")
        part.replace(mark)
        return sent

    def run(self, on_done: Callable[[Sent], None] | None = None) -> list[Sent]:
        """Every workbook of ``folder/forced`` in the order of their names, each
        finished before the next starts. ``on_done`` gets each result at once,
        finished earlier or now. Every permission is checked before the first
        send. ``SendStopped`` ends the run."""
        books = sorted((self.folder / "forced").glob("*.xlsx"))
        for book in books:
            self._permission(book)
        self._say(f"{len(books)} workbooks, {self._registry}")
        out = []
        for book in books:
            try:
                out.append(self.send(book))
            except SendStopped as e:
                self._say(f"stopped: {e}")
                raise
            if on_done is not None:
                on_done(out[-1])
        self._say("every workbook is finished")
        return out
