"""traffic.py retries GoatCounter's one-off errors (Dec. 8, 2026: a 404 on /stats/total failed the 3:47 a.m.
snapshot; a rerun minutes later passed) and still fails clearly on a lasting error. Offline: urlopen is mocked."""
import io
import json
import urllib.error

import pytest

from conftest import load_script


class Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def http_error(code):
    return urllib.error.HTTPError("https://x/api", code, "err", {}, io.BytesIO(b'{"error":"not found"}'))


@pytest.fixture
def traffic(monkeypatch):
    mod = load_script("traffic")
    monkeypatch.setattr(mod.time, "sleep", lambda s: None)
    return mod


def test_retries_a_one_off_404(traffic, monkeypatch):
    calls = []

    def fake(req, timeout=30):
        calls.append(req.full_url)
        if len(calls) == 1:
            raise http_error(404)
        return Resp(json.dumps({"total": 7}).encode())
    monkeypatch.setattr(traffic.urllib.request, "urlopen", fake)
    assert traffic.get("/stats/total", start="a", end="b") == {"total": 7}
    assert len(calls) == 2


def test_gives_up_after_three_tries(traffic, monkeypatch):
    calls = []

    def fake(req, timeout=30):
        calls.append(1)
        raise http_error(404)
    monkeypatch.setattr(traffic.urllib.request, "urlopen", fake)
    with pytest.raises(SystemExit) as e:
        traffic.get("/stats/total")
    assert len(calls) == 3
    assert "GoatCounter 404 on /stats/total" in str(e.value)


def test_no_retry_on_auth_error(traffic, monkeypatch):
    calls = []

    def fake(req, timeout=30):
        calls.append(1)
        raise http_error(403)
    monkeypatch.setattr(traffic.urllib.request, "urlopen", fake)
    with pytest.raises(SystemExit):
        traffic.get("/stats/total")
    assert len(calls) == 1
