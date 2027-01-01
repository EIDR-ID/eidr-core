"""external.thetvdb: the failures that pass silently -- a key in a log line or
an exception, an answer without data read as "nothing there", a copy cut short
at a next-page link nobody could read, a 401 that is retried for ever. HTTP is
mocked throughout; nothing is sent to TheTVDB."""
from __future__ import annotations

import io
import json
import logging
import urllib.error

import pytest

from eidr_core.external import RequestPacer
from eidr_core.external import thetvdb as T

UA = "eidr-test/1.0 (+https://www.eidr.org)"
KEY = "not-a-real-key"


@pytest.fixture(autouse=True)
def _no_sleep(monkeypatch):
    monkeypatch.setattr("eidr_core.external.failover.time.sleep", lambda s: None)


class Resp:
    status = 200

    def __init__(self, body):
        self._raw = json.dumps(body).encode()
        self.headers = {}

    def read(self):
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _http(code, headers=None):
    return urllib.error.HTTPError("u", code, "x", dict(headers or {}), io.BytesIO(b"{}"))


def _login(token="tok1"):
    return Resp({"status": "success", "data": {"token": token}})


def _ok(data, **links):
    return Resp({"status": "success", "data": data, **({"links": links} if links else {})})


class Opener:
    def __init__(self, *answers):
        self.answers, self.requests = list(answers), []

    def __call__(self, req, timeout):
        self.requests.append(req)
        a = self.answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return a

    @property
    def paths(self):
        return [r.full_url.removeprefix(T.THETVDB_API) for r in self.requests]


def _client(*answers, pin=None, **kw):
    op = Opener(*answers)
    pacer = RequestPacer(min_interval=0.0, clock=lambda: 0.0, sleep=lambda s: None)
    return T.ThetvdbClient(T.ThetvdbCredentials(KEY, pin), user_agent=UA, pacer=pacer,
                           opener=op, **kw), op


# -- credentials ----------------------------------------------------------------

def test_credentials_come_from_the_shared_file_and_never_show(tmp_path):
    f = tmp_path / "s.json"
    assert not T.load_credentials(f, environ={})
    f.write_text('{"thetvdb": {"api_key": "", "pin": ""}}', encoding="utf-8")
    assert not T.load_credentials(f, environ={})
    f.write_text(json.dumps({"thetvdb": {"api_key": f" {KEY} ", "pin": ""}}), encoding="utf-8")
    c = T.load_credentials(f, environ={})
    assert (c.api_key, c.pin) == (KEY, None)
    assert KEY not in repr(c)
    f.write_text('{"thetvdb": {"api_key": "' + KEY + '",,}}', encoding="utf-8")
    with pytest.raises(ValueError) as e:
        T.load_credentials(f, environ={})
    assert KEY not in str(e.value)
    env = {"THETVDB_API_KEY": "other", "THETVDB_PIN": "p"}
    assert T.credentials_from_secrets({"thetvdb": {"api_key": KEY}}, environ=env) == (
        T.ThetvdbCredentials("other", "p"))


def test_a_client_needs_a_key_and_the_callers_user_agent():
    with pytest.raises(ValueError, match="api_key"):
        T.ThetvdbClient(T.ThetvdbCredentials(), user_agent=UA)
    with pytest.raises(ValueError, match="user_agent"):
        T.ThetvdbClient(T.ThetvdbCredentials(KEY), user_agent=" ")


# -- login ----------------------------------------------------------------------

def test_one_login_serves_every_request_and_an_empty_pin_is_left_out():
    c, op = _client(_login(), _ok({"id": 1}), _ok({"id": 2}))
    c.record("movies", 1)
    c.record("movies", 2)
    assert op.paths == ["/login", "/movies/1/extended", "/movies/2/extended"]
    assert json.loads(op.requests[0].data) == {"apikey": KEY}
    assert op.requests[0].get_method() == "POST"
    assert op.requests[1].get_method() == "GET"
    assert op.requests[2].get_header("Authorization") == "Bearer tok1"
    assert all(r.get_header("User-agent") == UA for r in op.requests)
    c, op = _client(_login(), _ok([]), pin="1234")
    c.list_page("series")
    assert json.loads(op.requests[0].data) == {"apikey": KEY, "pin": "1234"}


def test_an_expired_token_is_renewed_once_and_a_second_401_stops():
    c, op = _client(_login(), _http(401), _login("tok2"), _ok({"id": 1}))
    assert c.record("series", 1).found
    assert op.requests[3].get_header("Authorization") == "Bearer tok2"
    c, op = _client(_login(), _http(401), _login("tok2"), _http(401))
    with pytest.raises(T.ThetvdbAuthError):
        c.record("series", 1)
    assert not op.answers


def test_a_refused_key_says_so_and_neither_key_nor_token_is_shown(caplog):
    caplog.set_level(logging.DEBUG)
    c, _op = _client(_http(401))
    with pytest.raises(T.ThetvdbAuthError) as e:
        c.record("movies", 1)
    c, _op = _client(_http(503), _http(503), attempts=2)
    with pytest.raises(T.ThetvdbUnavailable) as e2:
        c.record("movies", 1)
    c, _op = _client(_login("secret-token"), _http(503), _http(503), attempts=2)
    with pytest.raises(T.ThetvdbUnavailable) as e3:
        c.record("movies", 1)
    shown = caplog.text + str(e.value) + str(e2.value) + str(e3.value)
    assert KEY not in shown and "secret-token" not in shown


def test_a_login_answer_without_a_token_is_never_an_empty_result():
    c, _op = _client(_ok({}))
    with pytest.raises(T.ThetvdbUnavailable, match="no token"):
        c.find_remote_id("tt0000001")


# -- answers --------------------------------------------------------------------

def test_only_a_404_is_not_found():
    c, _op = _client(_login(), _http(404))
    r = c.record("episodes", 5)
    assert (r.found, r.status, r.data) == (False, 404, None)
    for code, exc in ((400, T.ThetvdbBadRequest), (403, T.ThetvdbForbidden),
                      (302, T.ThetvdbError)):
        c, op = _client(_login(), _http(code))
        with pytest.raises(exc):
            c.record("episodes", 5)
        assert not op.answers


@pytest.mark.parametrize("body", [{"status": "success", "data": None}, {"status": "x"}, []])
def test_a_200_without_data_is_a_failure_not_an_answer(body):
    c, _op = _client(_login(), Resp(body))
    with pytest.raises(T.ThetvdbUnavailable):
        c.record("movies", 1)


def test_no_hit_for_a_remote_id_is_an_empty_list():
    c, op = _client(_login(), _ok(None), _ok([{"movie": {"id": 9}}]), Resp({"status": "x"}))
    assert c.find_remote_id("tt0000001").data == []
    assert c.find_remote_id("10.5240/AB CD").data == [{"movie": {"id": 9}}]
    assert op.paths[2] == "/search/remoteid/10.5240%2FAB%20CD"
    with pytest.raises(T.ThetvdbUnavailable):
        c.find_remote_id("tt0000002")


def test_pages_are_followed_by_number_and_an_unreadable_link_stops():
    c, op = _client(_login(), _ok([1], next=T.THETVDB_API + "/movies?page=1"),
                    _ok([2], next=None), _ok([3], next="https://x/movies"))
    assert c.list_page("movies").next_page == 1
    assert c.list_page("movies", 1).next_page is None
    assert op.paths[1:] == ["/movies?page=0", "/movies?page=1"]
    with pytest.raises(T.ThetvdbError, match="names no page"):
        c.list_page("movies", 2)


def test_the_paths_and_parameters_of_each_call():
    c, op = _client(_login(), *(_ok([]) for _ in range(6)))
    c.record("series", 7, translations=True, short=True)
    c.record("seasons", 8, extended=False)
    c.series_episodes(7, 2, season_type="official")
    c.search("Le Samouraï", kind="movie", year=1967)
    c.updates(1700000000, kind="episodes", action="delete")
    c.updates(1700000000, 3)
    assert op.paths[1:] == [
        "/series/7/extended?meta=translations&short=true", "/seasons/8",
        "/series/7/episodes/official?page=2",
        "/search?query=Le+Samoura%C3%AF&type=movie&year=1967",
        "/updates?since=1700000000&type=episodes&action=delete&page=0",
        "/updates?since=1700000000&page=3"]


def test_a_bad_call_sends_nothing():
    c, op = _client()
    for bad in (lambda: c.record("movie", 1), lambda: c.record("movies", 0),
                lambda: c.record("movies", "tt1"), lambda: c.record("episodes", 1, short=True),
                lambda: c.record("seasons", 1, translations=True),
                lambda: c.record("movies", 1, extended=False, short=True),
                lambda: c.list_page("movies", -1), lambda: c.find_remote_id(" "),
                lambda: c.search(""), lambda: c.search("x", kind="episode"),
                lambda: c.updates(1, action="merge")):
        with pytest.raises(ValueError):
            bad()
    assert op.requests == []


def test_the_pace_has_a_floor(tmp_path):
    assert T.thetvdb_pacer(0.0, scope_dir=str(tmp_path)).min_interval == T.THETVDB_MIN_INTERVAL
