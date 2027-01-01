"""external.tvmaze: the failures that pass silently -- a request that could
not be completed stored as "no such show", an embed that never came back
read as an empty list, a redirect followed off the API host, one program's
fast pace breaking the limit for every program on the address, a 403 retried
until it works. HTTP is mocked throughout; nothing is sent to TVmaze."""
from __future__ import annotations

import gzip
import io
import json
import urllib.error
from datetime import timezone

import pytest

from eidr_core.external import RequestPacer
from eidr_core.external import _http as H
from eidr_core.external import tvmaze as V

UA = "eidr-test/1.0 (+https://www.eidr.org)"


@pytest.fixture(autouse=True)
def _no_sleep(monkeypatch):
    monkeypatch.setattr("eidr_core.external.failover.time.sleep", lambda s: None)


class Resp:
    def __init__(self, body, *, gz=False, status=200, headers=None, raw=None):
        data = raw if raw is not None else json.dumps(body).encode()
        self.plain = data
        self._raw = gzip.compress(data) if gz else data
        self.status = status
        self.headers = dict(headers or {})
        if gz:
            self.headers["Content-Encoding"] = "gzip"

    def read(self):
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class Opener:
    def __init__(self, *answers):
        self.answers = list(answers)
        self.requests = []

    def __call__(self, req, timeout):
        self.requests.append(req)
        a = self.answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return a

    @property
    def urls(self):
        return [r.full_url for r in self.requests]


class Pacer(RequestPacer):
    def __init__(self):
        super().__init__(min_interval=0.0, clock=lambda: 0.0, sleep=lambda s: None)
        self.backed = []

    def back_off(self, seconds):
        self.backed.append(seconds)


def _http(code, *, headers=None, body=b""):
    return urllib.error.HTTPError("u", code, "x", dict(headers or {}), io.BytesIO(body))


def _client(*answers, pacer=None, **kw):
    op = Opener(*answers)
    return V.TvmazeClient(user_agent=UA, pacer=pacer or Pacer(), opener=op, **kw), op


# -- construction and pace ------------------------------------------------------

def test_a_client_needs_the_callers_user_agent_and_sends_it():
    with pytest.raises(ValueError, match="user_agent"):
        V.TvmazeClient(user_agent="  ", pacer=Pacer())
    c, op = _client(Resp({"id": 1}))
    c.show(1)
    req = op.requests[0]
    assert req.get_header("User-agent") == UA
    assert req.get_header("Accept-encoding") == "gzip"


def test_the_pacer_is_machine_wide_and_never_under_the_floor(tmp_path):
    # In shared mode the last caller's interval sets the next start, so a
    # caller asking for less than the floor would break the limit for all.
    fast = V.tvmaze_pacer(0.05, scope_dir=str(tmp_path))
    slow = V.tvmaze_pacer(1.0, scope_dir=str(tmp_path))
    assert fast.shared_scope == slow.shared_scope == V.TVMAZE_SCOPE == "tvmaze-api"
    assert fast.min_interval == V.TVMAZE_MIN_INTERVAL == 0.55
    assert slow.min_interval == 1.0
    # A large show takes over a second; a Wikimedia-style pause would add hours.
    assert fast.slow_pause == 0.0


# -- the answer, whole -------------------------------------------------------------

def test_a_200_comes_back_whole_bytes_json_headers_and_time():
    r = Resp({"id": 82, "name": "Game of Thrones"}, gz=True,
             headers={"Cache-Control": "max-age=3600", "Last-Modified": "x"})
    c, op = _client(r)
    got = c.show(82)
    assert got.found and got.status == 200
    assert got.body == r.plain  # the bytes as sent, after gzip decoding
    assert got.data == {"id": 82, "name": "Game of Thrones"}
    assert got.url == "https://api.tvmaze.com/shows/82" == op.urls[0]
    assert got.header("cache-control") == "max-age=3600"
    assert got.header("ETag") is None
    assert got.fetched_at.tzinfo is timezone.utc
    assert "Game of Thrones" not in repr(got)  # a log line never carries the body


def test_an_empty_list_is_a_valid_answer_not_a_miss():
    c, _op = _client(Resp([]))
    got = c.show_episodes(5)
    assert got.found and got.data == [] and got.body == b"[]"


def test_404_is_the_only_not_found_and_is_never_retried():
    c, op = _client(_http(404, body=b'{"name":"Not Found"}'), Resp({"never": 1}))
    got = c.show(999999)
    assert not got.found and got.status == 404 and got.data is None
    assert len(op.requests) == 1


# -- a failure is not an answer -------------------------------------------------------

def test_a_request_that_cannot_be_completed_raises_it_is_never_none_or_not_found():
    # BMR-Intake's lesson: its client returned None for a 404 AND for retries
    # run out, and the caller cached "no such show" for good.
    c, op = _client(TimeoutError("t"), _http(503), ConnectionResetError("r"), _http(429))
    with pytest.raises(V.TvmazeUnavailable) as e:
        c.show(1)
    assert len(op.requests) == 4
    assert e.value.status == 429 and "nothing is known" in str(e.value)


def test_a_transient_failure_is_retried_and_then_answers():
    c, op = _client(_http(502), TimeoutError("t"), Resp({"id": 1}))
    assert c.show(1).data == {"id": 1}
    assert len(op.requests) == 3


class _TornGzip(Resp):
    def __init__(self):
        super().__init__({"id": 1}, gz=True)
        self._raw = self._raw[:10]


def test_a_200_with_a_torn_or_non_json_body_is_retried_then_raises():
    c, op = _client(_TornGzip(), Resp(None, raw=b"<html>proxy error</html>"), Resp({"id": 7}))
    assert c.show(7).data == {"id": 7}
    assert len(op.requests) == 3
    c, _op = _client(*[Resp(None, raw=b"<html>") for _ in range(4)])
    with pytest.raises(V.TvmazeUnavailable):
        c.show(7)


def test_retry_after_makes_the_next_request_wait_for_every_program():
    p = Pacer()
    c, _op = _client(_http(429, headers={"Retry-After": "7"}), Resp({"id": 1}), pacer=p)
    c.show(1)
    assert p.backed == [7.0]


def test_403_and_400_raise_at_once_and_are_never_retried():
    c, op = _client(_http(403), Resp({"never": 1}))
    with pytest.raises(V.TvmazeForbidden, match="Stop and report"):
        c.show(1)
    assert len(op.requests) == 1
    c, op = _client(_http(400), Resp({"never": 1}))
    with pytest.raises(V.TvmazeBadRequest):
        c.show(1, embed=["nosuchpart"])
    assert len(op.requests) == 1
    # Both are TvmazeError, and neither is the "try again later" kind.
    assert issubclass(V.TvmazeForbidden, V.TvmazeError)
    assert not issubclass(V.TvmazeForbidden, V.TvmazeUnavailable)


def test_any_other_final_status_raises_with_its_status():
    c, _op = _client(_http(410))
    with pytest.raises(V.TvmazeError) as e:
        c.episode(3)
    assert e.value.status == 410 and type(e.value) is V.TvmazeError


# -- embeds ------------------------------------------------------------------------

def test_several_embeds_use_the_array_form_and_one_the_plain_form():
    c, op = _client(Resp({"id": 1, "_embedded": {"episodeswithspecials": [], "seasons": []}}),
                    Resp({"id": 1, "_embedded": {"cast": []}}))
    c.show(1, embed=["episodeswithspecials", "seasons"])
    c.show(1, embed=["cast"])
    assert op.urls == [
        "https://api.tvmaze.com/shows/1?embed[]=episodeswithspecials&embed[]=seasons",
        "https://api.tvmaze.com/shows/1?embed=cast",
    ]


def test_an_embed_that_did_not_come_back_raises_instead_of_reading_as_empty():
    c, _op = _client(Resp({"id": 1, "_embedded": {"episodeswithspecials": []}}))
    with pytest.raises(V.TvmazeIncomplete) as e:
        c.show(1, embed=["episodeswithspecials", "seasons", "akas"])
    assert e.value.missing == ("seasons", "akas")
    c, _op = _client(Resp({"id": 1}))  # no _embedded at all
    with pytest.raises(V.TvmazeIncomplete):
        c.show(1, embed=["seasons"])


def test_an_optional_embed_may_be_absent_and_a_404_is_not_checked():
    # TVmaze sends nextepisode "only if one such episode currently exists".
    c, _op = _client(Resp({"id": 1, "_embedded": {"seasons": []}}), _http(404))
    assert c.show(1, embed=["seasons", "nextepisode"]).found
    assert not c.show(2, embed=["seasons"]).found
    assert {"nextepisode", "previousepisode"} == V.OPTIONAL_EMBEDS


def test_bad_embed_names_and_ids_are_the_callers_error_before_any_request():
    c, op = _client()
    for bad in (0, -3, "x", "1.5", True, None, "007"):
        with pytest.raises(ValueError):
            c.show(bad)
    with pytest.raises(ValueError):
        c.show(1, embed=["seasons", "seasons"])
    with pytest.raises(ValueError):
        c.show(1, embed=[" "])
    with pytest.raises(ValueError):
        c.updates("year")
    with pytest.raises(ValueError):
        c.search_shows("  ")
    assert op.requests == []


# -- redirects ---------------------------------------------------------------------

def test_a_lookup_redirect_is_followed_once_within_the_api_host_as_a_second_request():
    # The Location may say http: the second request still goes to our HTTPS base.
    c, op = _client(_http(301, headers={"Location": "http://api.tvmaze.com/shows/82"}),
                    Resp({"id": 82}))
    got = c.lookup_show(imdb="TT0944947")
    assert got.found and got.data == {"id": 82}
    assert op.urls == ["https://api.tvmaze.com/lookup/shows?imdb=tt0944947",
                       "https://api.tvmaze.com/shows/82"]
    assert got.url == "https://api.tvmaze.com/shows/82"


def test_a_lookup_with_no_match_is_not_found():
    c, _op = _client(_http(404))
    assert not c.lookup_show(thetvdb=121361).found


def test_a_redirect_off_the_api_host_is_never_followed():
    c, op = _client(_http(301, headers={"Location": "https://www.tvmaze.com/shows/82/x"}),
                    Resp({"never": 1}))
    with pytest.raises(V.TvmazeError, match="off the API host"):
        c.lookup_show(imdb="tt0944947")
    assert len(op.requests) == 1


def test_a_redirect_where_none_is_documented_raises_and_is_not_followed():
    c, op = _client(_http(302, headers={"Location": "https://api.tvmaze.com/shows/2"}),
                    Resp({"never": 1}))
    with pytest.raises(V.TvmazeError, match="not followed"):
        c.show(1)
    assert len(op.requests) == 1


def test_the_default_opener_follows_no_redirect():
    # urllib follows 3xx by default; the client's own opener must not.
    handlers = [type(h).__name__ for h in H._OPENER.handlers]
    assert "NoRedirect" in handlers and "HTTPRedirectHandler" not in handlers
    assert H.NoRedirect().redirect_request(None, None, 301, "m", {}, "u") is None


def test_lookup_takes_exactly_one_well_formed_id():
    c, op = _client()
    for kw in ({}, {"imdb": "tt1", "thetvdb": 2}, {"imdb": "nm0000001"}, {"tvrage": "abc"}):
        with pytest.raises(ValueError):
            c.lookup_show(**kw)
    assert op.requests == []


# -- the other calls -------------------------------------------------------------------

def test_updates_episodes_episode_and_search_build_the_documented_addresses():
    c, op = _client(Resp({"1": 1700000000}), Resp({"1": 1700000000}), Resp([]), Resp([]),
                    Resp({"id": 9}), Resp([{"score": 0.9, "show": {"id": 1}}]))
    assert c.updates().data == {"1": 1700000000}
    c.updates("day")
    c.show_episodes(5)
    c.show_episodes(5, specials=False)
    c.episode("9")
    assert c.search_shows(" under the dome ").data[0]["show"]["id"] == 1
    assert op.urls == [
        "https://api.tvmaze.com/updates/shows",
        "https://api.tvmaze.com/updates/shows?since=day",
        "https://api.tvmaze.com/shows/5/episodes?specials=1",  # specials by default
        "https://api.tvmaze.com/shows/5/episodes",
        "https://api.tvmaze.com/episodes/9",
        "https://api.tvmaze.com/search/shows?q=under+the+dome",
    ]


def test_nothing_goes_to_the_website():
    assert V.TVMAZE_API == "https://api.tvmaze.com"
    c, op = _client(Resp({"id": 1}))
    c.get("/shows/1")
    assert op.urls == ["https://api.tvmaze.com/shows/1"]


# -- counts ----------------------------------------------------------------------------

def test_counts_say_what_the_hidden_retries_cost():
    # A run log must count rate-limit answers; the retries are inside the
    # client, and this library's log wording is not a contract.
    c, _op = _client(_http(429), _http(503), TimeoutError("t"), Resp({"id": 1}),
                     Resp(None, raw=b"<html>"), Resp({"id": 2}), _http(404))
    assert c.counts == {"requests": 0, "rate_limited": 0, "transient": 0}
    c.show(1)
    assert c.counts == {"requests": 4, "rate_limited": 1, "transient": 2}
    c.show(2)   # a non-JSON 200 is a retried failure too
    c.show(3)   # a 404 is an answer, not a failure
    assert c.counts == {"requests": 7, "rate_limited": 1, "transient": 3}


def test_counts_include_a_followed_redirect_and_are_a_copy():
    c, _op = _client(_http(301, headers={"Location": "/shows/82"}), Resp({"id": 82}))
    c.lookup_show(imdb="tt0944947")
    got = c.counts
    assert got["requests"] == 2
    got["requests"] = 99
    assert c.counts["requests"] == 2

