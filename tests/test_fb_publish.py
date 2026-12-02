"""scripts/fb_publish.py with the Graph API call mocked: nothing is ever sent to Facebook."""
import datetime as dt

import pytest

from conftest import load_script

NOW = dt.datetime(2027, 1, 5, 12, 0, tzinfo=dt.timezone.utc)  # 6 a.m. Central


def at(minutes):
    return (NOW + dt.timedelta(minutes=minutes)).isoformat()


@pytest.fixture
def fb(monkeypatch):
    mod = load_script("fb_publish")
    calls = []

    def fake_call(path, **params):
        calls.append((path, params))
        return {"id": f"id{len(calls)}", "post_id": f"story{len(calls)}"}

    monkeypatch.setattr(mod, "call", fake_call)
    monkeypatch.setattr(mod, "live", lambda url: True)
    mod.calls = calls
    return mod


def entry(id_, kind, minutes, **kw):
    x = {"id": id_, "kind": kind, "publish_at": at(minutes), "images": kw.pop("images", [f"https://bayviewbulletin.com/fb/{id_}/01.jpg"]),
         "caption": "Hello Bay View.", "status": "queued"}
    x.update(kw)
    return x


def test_feed_post_far_ahead_is_scheduled(fb):
    q = [entry("f", "feed", 60, images=["https://x/01.jpg", "https://x/02.jpg"])]
    changed, failed = fb.run_once("PAGE", q, NOW)
    assert (changed, failed) == (True, False)
    assert [c[0] for c in fb.calls] == ["PAGE/photos", "PAGE/photos", "PAGE/feed"]
    assert fb.calls[0][1]["temporary"] == "true" and fb.calls[0][1]["published"] == "false"
    feed = fb.calls[2][1]
    assert feed["published"] == "false"
    assert feed["scheduled_publish_time"] == str(int((NOW + dt.timedelta(minutes=60)).timestamp()))
    assert "attached_media[0]" in feed and "attached_media[1]" in feed
    assert q[0]["status"] == "scheduled" and q[0]["post_id"] == "id3"


def test_feed_post_due_soon_is_published_now(fb):
    q = [entry("f", "feed", 5)]
    fb.run_once("PAGE", q, NOW)
    assert "scheduled_publish_time" not in fb.calls[-1][1]
    assert q[0]["status"] == "published"


def test_link_post(fb):
    q = [entry("l", "link", 240, images=[], link="https://bayviewbulletin.com/story/x.html")]
    fb.run_once("PAGE", q, NOW)
    assert len(fb.calls) == 1
    path, params = fb.calls[0]
    assert path == "PAGE/feed"
    assert params["link"] == "https://bayviewbulletin.com/story/x.html"
    assert params["message"] == "Hello Bay View."
    assert params["published"] == "false" and "scheduled_publish_time" in params
    assert q[0]["status"] == "scheduled"


def test_story_waits_until_due_then_publishes(fb):
    q = [entry("s", "story", 30)]
    changed, _ = fb.run_once("PAGE", q, NOW)
    assert not changed and fb.calls == [] and q[0]["status"] == "queued"
    changed, _ = fb.run_once("PAGE", q, NOW + dt.timedelta(minutes=31))
    assert changed and q[0]["status"] == "published"
    assert [c[0] for c in fb.calls] == ["PAGE/photos", "PAGE/photo_stories"]
    assert fb.calls[0][1]["published"] == "false" and "temporary" not in fb.calls[0][1]


def test_never_schedules_twice(fb):
    q = [entry("f", "feed", 60), entry("s", "story", -1), entry("l", "link", 300, images=[], link="https://bayviewbulletin.com/")]
    fb.run_once("PAGE", q, NOW)
    n = len(fb.calls)
    assert [x["status"] for x in q] == ["scheduled", "published", "scheduled"]
    changed, failed = fb.run_once("PAGE", q, NOW + dt.timedelta(minutes=5))
    assert (changed, failed) == (False, False)
    assert len(fb.calls) == n, "a second pass must not call the API again"
    feeds = [c for c in fb.calls if c[0] == "PAGE/feed"]
    assert len(feeds) == 2


def test_images_not_live_yet_waits(fb, monkeypatch):
    monkeypatch.setattr(fb, "live", lambda url: False)
    q = [entry("f", "feed", 60)]
    changed, failed = fb.run_once("PAGE", q, NOW)
    assert (changed, failed) == (False, False) and fb.calls == [] and q[0]["status"] == "queued"


def test_error_is_recorded_not_retried(fb, monkeypatch):
    def boom(path, **params):
        raise RuntimeError("token expired")
    monkeypatch.setattr(fb, "call", boom)
    q = [entry("f", "feed", 60), entry("x", "carousel", 60)]
    changed, failed = fb.run_once("PAGE", q, NOW)
    assert changed and failed
    assert [x["status"] for x in q] == ["error", "error"]
    assert "token expired" in q[0]["error"] and "unknown kind" in q[1]["error"]
    assert fb.run_once("PAGE", q, NOW) == (False, False)


def test_without_secrets_does_nothing(fb, monkeypatch, capsys):
    monkeypatch.delenv("FB_PAGE_ID", raising=False)
    monkeypatch.delenv("FB_PAGE_TOKEN", raising=False)
    assert fb.main() == 0
    assert "Nothing posted" in capsys.readouterr().out
    assert fb.calls == []
