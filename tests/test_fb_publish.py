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


@pytest.fixture
def reels(fb, monkeypatch):
    """Mock the three Reels phases: start returns a session, rupload succeeds, finish succeeds."""
    calls = []

    def fake_call(path, **params):
        calls.append((path, params))
        if params.get("upload_phase") == "start":
            return {"video_id": "V9", "upload_url": "https://rupload.facebook.com/video-upload/v27.0/V9"}
        return {"success": True}

    def fake_upload(upload_url, file_url):
        calls.append(("UPLOAD " + upload_url, {"file_url": file_url}))
        return {"success": True}

    monkeypatch.setattr(fb, "call", fake_call)
    monkeypatch.setattr(fb, "upload_hosted", fake_upload)
    fb.calls = calls
    return fb


def reel_entry(minutes):
    return entry("2027-01-10-reel", "reel", minutes, images=[], video="https://bayviewbulletin.com/fb/2027-01-10-reel/reel.mp4",
                 caption="This week in Bay View.")


def test_reel_three_phase_flow_scheduled(reels):
    q = [reel_entry(120)]
    changed, failed = reels.run_once("PAGE", q, NOW)
    assert (changed, failed) == (True, False)
    assert [c[0] for c in reels.calls] == ["PAGE/video_reels", "UPLOAD https://rupload.facebook.com/video-upload/v27.0/V9", "PAGE/video_reels"]
    assert reels.calls[0][1] == {"upload_phase": "start"}
    assert reels.calls[1][1]["file_url"] == "https://bayviewbulletin.com/fb/2027-01-10-reel/reel.mp4"
    fin = reels.calls[2][1]
    assert fin["upload_phase"] == "finish" and fin["video_id"] == "V9" and fin["description"] == "This week in Bay View."
    assert fin["video_state"] == "SCHEDULED"
    assert fin["scheduled_publish_time"] == str(int((NOW + dt.timedelta(minutes=120)).timestamp()))
    assert q[0]["status"] == "scheduled" and q[0]["post_id"] == "V9" and q[0]["video_id"] == "V9"
    assert reels.run_once("PAGE", q, NOW) == (False, False), "never uploaded twice"


def test_reel_due_now_is_published(reels):
    q = [reel_entry(3)]
    reels.run_once("PAGE", q, NOW)
    fin = reels.calls[-1][1]
    assert fin["video_state"] == "PUBLISHED" and "scheduled_publish_time" not in fin
    assert q[0]["status"] == "published"


def test_reel_waits_for_video_and_records_errors(reels, monkeypatch):
    monkeypatch.setattr(reels, "live", lambda url: not url.endswith(".mp4"))
    q = [reel_entry(120)]
    assert reels.run_once("PAGE", q, NOW) == (False, False) and reels.calls == []
    monkeypatch.setattr(reels, "live", lambda url: True)
    monkeypatch.setattr(reels, "call", lambda path, **p: {"video_id": "V1"} if p.get("upload_phase") == "start" else {"success": False})
    changed, failed = reels.run_once("PAGE", q, NOW)
    assert changed and failed and q[0]["status"] == "error" and "finish failed" in q[0]["error"]


def test_reel_selftest_drafts_then_deletes(reels, monkeypatch, capsys):
    deleted = []
    monkeypatch.setattr(reels, "get", lambda path, **p: {"status": {"video_status": "ready"}})
    monkeypatch.setattr(reels, "delete", lambda vid: deleted.append(vid) or '{"success":true}')
    monkeypatch.setattr(reels.time, "sleep", lambda s: None)
    assert reels.reel_selftest("PAGE") == 0
    fin = reels.calls[-1][1]
    assert fin["video_state"] == "DRAFT" and "scheduled_publish_time" not in fin
    assert reels.calls[1][1]["file_url"] == reels.SELFTEST_REEL
    assert deleted == ["V9"]
    assert "reel self-test: OK" in capsys.readouterr().out


def test_reel_selftest_deletes_even_when_meta_rejects(reels, monkeypatch):
    deleted = []
    monkeypatch.setattr(reels, "get", lambda path, **p: {"status": {"video_status": "error", "processing_phase": {"status": "error"}}})
    monkeypatch.setattr(reels, "delete", lambda vid: deleted.append(vid) or "ok")
    assert reels.reel_selftest("PAGE", scheduled=True) == 1
    assert reels.calls[-1][1]["video_state"] == "SCHEDULED" and deleted == ["V9"]
