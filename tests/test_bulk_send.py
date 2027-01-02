"""bulk_send: the mistakes that look like success -- a pending row counted as
registered, a record that lost a value, a finished workbook sent twice, an old
dry run compared with new records, a production send nobody allowed. BMRTool is
a stand-in; nothing is sent."""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from eidr_core import bulk_send as B

REC = ('<Film xmlns="u"><B><Status>valid</Status><D>20{n:02d}</D>'
       '<A domain="x">{n}</A><ApproximateLength>PT60M</ApproximateLength></B></Film>')


def _live(n, status="valid", year=None, length="PT1H"):
    return (f'<Self xmlns="u"><B><ID>I{n}</ID><Status>{status}</Status><D>20{year or n:02d}</D>'
            f'<A domain="x">{n}</A><ApproximateLength>{length}</ApproximateLength></B></Self>')


class Tool:
    """BMRTool and StatusTool. ``passes`` and ``answers``: one dict of row ->
    (kind, notes) for each create and each resolve."""

    def __init__(self, rows, passes, answers=()):
        self.rows, self.passes, self.answers = rows, list(passes), list(answers)
        self.calls = []
        self.dry_records = rows
        self.finish_dry = True

    def __call__(self, args):
        args = list(args)
        if args[0] == "StatusTool":
            return 0, "5\n"
        book, out = Path(args[args.index("-bmrin") + 1]), Path(args[args.index("--outdir") + 1])
        function = args[args.index("-m") + 1]
        if "--dryrun" in args:
            self.calls.append("dry")
            for n in range(self.dry_records):
                (out / f"x-{book.stem}-Tab-{n:06d}.xml").write_text(REC.format(n=n), "utf-8")
            if self.finish_dry:
                (out / f"x-{book.stem}.summary.json").write_text(
                    json.dumps({"tabs": [{"rows": self.rows}, {"rows": 0}]}), "utf-8")
            return 0, ""
        self.calls.append(f"{function} {book.name}")
        self.last = args
        step = (self.passes if function == "create" else self.answers).pop(0)
        lines = [{"kind": "outcome", "outcome": {
            "row": n, "row_id": f"row{n}", "kind": kind, "notes": notes, "assigned": f"I{n}"}}
            for n, (kind, notes) in step.items()]
        (out / f"{book.name}.modified.xlsx.journal.jsonl").write_text(
            "\n".join(json.dumps(x) for x in [*lines, {"kind": "end"}]) + "\n", "utf-8")
        return 0, ""


def _sender(tmp_path, tool, read=None, **kw):
    (tmp_path / "forced").mkdir(exist_ok=True)
    kw = {"registry": "sandbox2", "permissions": {"forced_L0_": "Yes, these"}, **kw}
    return B.BulkSender(tmp_path, read=read or (lambda i: _live(int(i[1:]))),
                        queue_party="10.5237/TEST", tool=tool, sleep=lambda s: None, **kw)


def _book(tmp_path, name="forced_L0_001.xlsx"):
    (tmp_path / "forced").mkdir(exist_ok=True)
    p = tmp_path / "forced" / name
    p.write_bytes(b"x")
    return p


def _all(n, kind="registered"):
    return {i: (kind, "") for i in range(n)}


# -- the comparison --------------------------------------------------------------

def test_only_what_was_sent_has_to_be_in_the_record_and_it_has_to_be_valid():
    sent = REC.format(n=7)
    assert B.differences(sent, _live(7)) == []
    assert B.differences(sent, _live(7, year=11)) == ["/B/D 2007"]
    assert B.differences(sent, _live(7).replace('"x"', '"y"')) == ["/B/A 7"]
    assert B.differences(sent, _live(7, length="PT1H1M")) == ["/B/ApproximateLength 3600 s"]
    # The registry stores every kind of space as a plain one.
    spaced = sent.replace("</B>", "<T>a\u202fb</T></B>", 1)
    assert B.differences(spaced, _live(7).replace("</B>", "<T>a b</T></B>", 1)) == []
    no_status = sent.replace("<Status>valid</Status>", "")
    assert B.differences(no_status, _live(7, status="in development")) == [
        "/B/Status is in development"]


def test_a_record_that_cannot_be_read_is_not_confirmed():
    def read(i):
        raise KeyError("gone")
    assert list(B.read_back(read, [("I1", REC.format(n=1))])) == ["I1"]


# -- what may be sent ------------------------------------------------------------

def test_production_needs_the_phrase_and_every_workbook_the_operators_words(tmp_path):
    with pytest.raises(ValueError, match="production_phrase"):
        _sender(tmp_path, Tool(1, []), registry="production")
    _book(tmp_path)
    _book(tmp_path, "forced_L1_001.xlsx")
    tool = Tool(1, [_all(1)])
    with pytest.raises(ValueError, match="forced_L1_001"):
        _sender(tmp_path, tool).run()
    assert tool.calls == []  # the allowed one was not sent either
    with pytest.raises(ValueError, match="no permission"):
        _sender(tmp_path, tool, permissions={"forced_L0_": " ", "": "anything"}).run()


def test_a_dry_run_that_is_not_one_record_per_row_sends_nothing(tmp_path):
    _book(tmp_path)
    tool = Tool(3, [])
    tool.dry_records = 2
    with pytest.raises(B.SendStopped, match="2 records for 3"):
        _sender(tmp_path, tool).run()
    assert tool.calls == ["dry"]


def test_an_interrupted_dry_run_is_done_again(tmp_path):
    _book(tmp_path)
    tool = Tool(2, [_all(2)])
    tool.finish_dry, tool.dry_records = False, 1
    with pytest.raises(B.SendStopped, match="did not finish"):
        _sender(tmp_path, tool).run()
    tool.finish_dry, tool.dry_records = True, 2
    assert _sender(tmp_path, tool).run()[0].registered == {"row0": "I0", "row1": "I1"}


# -- the run ---------------------------------------------------------------------

@pytest.mark.parametrize(("good", "goes_on"), [(100, True), (99, True), (98, False)])
def test_more_than_one_percent_stops_the_run(tmp_path, good, goes_on):
    _book(tmp_path)
    rows = {n: ("registered", "") if n < good else ("refused", "why") for n in range(100)}
    s = _sender(tmp_path, Tool(100, [rows]), read=lambda i: _live(int(i[1:])))
    if goes_on:
        sent, = s.run()
        assert len(sent.registered) == good
        assert list(sent.not_registered.values()) == ["refused: why"] * (100 - good)
    else:
        with pytest.raises(B.SendStopped) as e:
            s.run()
        assert len(e.value.sent.registered) == good
        assert not (tmp_path / "done").exists()


def test_a_record_that_reads_back_differently_has_no_id_in_registered(tmp_path):
    _book(tmp_path)
    tool = Tool(100, [_all(100)])
    sent, = _sender(tmp_path, tool,
                    read=lambda i: _live(int(i[1:]), year=99 if i == "I5" else None)).run()
    assert "row5" not in sent.registered and len(sent.registered) == 99
    assert sent.different == {"I5": ["/B/D 2005"]}


def test_pending_rows_are_asked_about_and_open_rows_sent_again(tmp_path):
    _book(tmp_path)
    tool = Tool(3, passes=[{0: ("registered", ""), 1: ("pending", ""),
                            2: ("held", "Not processed: a sibling is open")},
                           {2: ("registered", "")}],
                answers=[{1: ("pending", "")}, {1: ("succeeded", "")}])
    done = []
    s = _sender(tmp_path, tool)
    sent, = s.run(done.append)
    first = "forced_L0_001.xlsx"
    assert tool.calls == ["dry", f"create {first}", f"resolve {first}.modified.xlsx",
                          f"resolve {first}.modified.xlsx", f"create {first}.modified.xlsx"]
    assert len(sent.registered) == 3 and done == [sent]
    # Finished: neither sent nor read again, and the caller still gets the IDs.
    again = _sender(tmp_path, Tool(3, []), read=lambda i: 1 / 0)
    assert again.run() == [sent]


def test_a_row_that_never_gets_an_answer_is_not_registered(tmp_path):
    _book(tmp_path)
    held = {0: ("held", "Not processed: x")}
    s = _sender(tmp_path, Tool(1, [held] * 9))
    with pytest.raises(B.SendStopped) as e:
        s.run()
    assert e.value.sent.registered == {}


def test_a_workbook_changed_after_a_send_stops_and_one_changed_before_is_read_anew(tmp_path):
    book = _book(tmp_path)
    tool = Tool(2, [_all(2, "refused")])
    with pytest.raises(B.SendStopped):
        _sender(tmp_path, tool).run()
    later = book.stat().st_mtime + 100
    os.utime(book, (later, later))
    with pytest.raises(B.SendStopped, match="changed after"):
        _sender(tmp_path, tool).run()
    assert tool.calls.count("dry") == 1
    for f in (tmp_path / "created").iterdir():
        f.unlink()
    tool.passes = [_all(2)]
    _sender(tmp_path, tool).run()
    assert tool.calls.count("dry") == 2


def test_production_passes_the_phrase_and_waits_for_another_programs_creates(
        tmp_path, monkeypatch):
    _book(tmp_path)

    class Hold:
        alive = True

        def describe(self):
            return "held by another program"

    holds = [Hold(), Hold(), None, None]
    monkeypatch.setattr(B.registry_hold, "current", lambda p: holds.pop(0))
    tool = Tool(1, [_all(1)])
    _sender(tmp_path, tool, registry="production", production_phrase="THE PHRASE").run()
    assert holds == []
    assert tool.last[tool.last.index("--confirm-production") + 1] == "THE PHRASE"
    assert tool.last[tool.last.index("--registry") + 1] == "prod"
    assert (tmp_path / "send.log").read_text("utf-8").count("held by another program") == 1


@pytest.mark.parametrize("answered", [0, 99])
def test_a_create_that_was_cut_short_is_never_sent_again(tmp_path, answered):
    # The batch on its way may be registered; forced accept would make it twice.
    _book(tmp_path)
    tool = Tool(100, [_all(answered)])

    def cut(args):
        code = tool(args)
        if "create" in args and "--dryrun" not in args:
            j, = (tmp_path / "created").glob("*.jsonl")
            lines = j.read_text("utf-8").splitlines()[:-1]
            j.write_text("\n".join([*lines, '{"kind": "outco']), "utf-8")
        return code

    for _ in range(2):  # the run itself, and a restart
        with pytest.raises(B.SendStopped, match="cut short"):
            _sender(tmp_path, cut).run()
    assert sum(c.startswith("create") for c in tool.calls) == 1
    assert not (tmp_path / "done").exists()


def test_a_row_without_any_answer_is_listed(tmp_path):
    _book(tmp_path)
    sent, = _sender(tmp_path, Tool(100, [_all(99)])).run()
    assert sent.not_registered == {"row 99": "no answer"}


def test_a_cut_create_goes_on_when_its_journal_says_what_was_on_its_way(tmp_path):
    _book(tmp_path)
    lost = {5: ("uncertain write", "uncertainwrite: batch k item 6 was sent, no answer")}
    tool = Tool(100, [_all(5), {**_all(100), **lost}, lost, lost, lost, lost])
    cuts = []

    def cut(args):
        code = tool(args)
        if "create" in args and "--dryrun" not in args and not cuts:
            cuts.append(1)
            j, = (tmp_path / "created").glob("*.jsonl")
            run = {"kind": "run", "run": {"journal": 2}}
            sending = {"kind": "sending", "sending": {"key": "k", "rows": []}}
            j.write_text("\n".join([json.dumps(run), *j.read_text("utf-8").splitlines()[:-1],
                                    json.dumps(sending)]), "utf-8")
        return code

    with pytest.raises(B.SendStopped, match="cut short"):
        _sender(tmp_path, cut).run()
    sent, = _sender(tmp_path, cut).run()
    # The row the registry cannot settle is never taken as registered.
    assert len(sent.registered) == 99 and list(sent.not_registered) == ["row5"]


def test_give_way_leaves_the_hold_free_and_looks_again(tmp_path, monkeypatch):
    _book(tmp_path)

    class Hold:
        alive = True

        def describe(self):
            return "held"

    # Met once; free; another program took it meanwhile; free; still free; after the run.
    holds = [Hold(), None, Hold(), None, None, None]
    monkeypatch.setattr(B.registry_hold, "current", lambda p: holds.pop(0))
    slept = []
    (tmp_path / "forced").mkdir(exist_ok=True)
    s = B.BulkSender(tmp_path, registry="production", read=lambda i: _live(int(i[1:])),
                     permissions={"forced_": "Yes"}, queue_party="10.5237/TEST",
                     production_phrase="P", give_way=60, tool=Tool(1, [_all(1)]),
                     sleep=slept.append)
    s.run()
    assert slept == [15, 60, 15, 60] and holds == []
