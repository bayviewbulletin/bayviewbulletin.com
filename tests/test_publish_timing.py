"""Dec. 7, 2026 (Ben): today's edition can't pass site_check before 5:40 a.m. Central without "early_reason",
and a Sunday with no Reel queued gets a warning after 6:15; social_queue.py refuses a Sunday's daily post until
the Reel is queued or skipped."""
import json
import shutil

from conftest import ROOT, run

ITEM = {"title": "A story", "dek": "One line.", "body": "Text.", "image": {"src": "/photos/x.jpg", "credit": "Wikimedia"}}


def _site(built_site, tmp_path, day, extra=None, queue=None, sunday_how="queue for that time"):
    tmp, _ = built_site
    (tmp_path / "docs").mkdir(parents=True)
    for f in ("CNAME", "feed.xml", "sitemap.xml", "events.ics"):
        shutil.copy(tmp / "docs" / f, tmp_path / "docs" / f)
    (tmp_path / "content/issues").mkdir(parents=True)
    d = {"date": day, "sections": {"top": [dict(ITEM, title=f"Story {i}") for i in range(4)]}, **(extra or {})}
    (tmp_path / f"content/issues/{day}.json").write_text(json.dumps(d))
    (tmp_path / "content/social_schedule.json").write_text(json.dumps({"weekly": {"sunday": {"how": sunday_how}}}))
    (tmp_path / "content/social_queue.json").write_text(json.dumps(queue or []))
    return lambda: run([tmp / "scripts/site_check.py", tmp_path / "docs"], cwd=tmp_path)


def test_today_before_540_fails(built_site, tmp_path, monkeypatch):
    check = _site(built_site, tmp_path, "2099-01-01")
    monkeypatch.setenv("SITE_CHECK_NOW", "2099-01-01T04:52")
    r = check()
    assert r.returncode == 1 and "publishes after the 4:40-5:40 sweep" in r.stdout


def test_early_reason_is_a_warning(built_site, tmp_path, monkeypatch):
    check = _site(built_site, tmp_path, "2099-01-01", {"early_reason": "Snow emergency declared at 4:30."})
    monkeypatch.setenv("SITE_CHECK_NOW", "2099-01-01T04:52")
    r = check()
    assert r.returncode == 0, r.stdout
    assert "WARNING: 2099-01-01 checked at 04:52, before 5:40; early_reason" in r.stdout


def test_after_540_and_other_days_pass(built_site, tmp_path, monkeypatch):
    check = _site(built_site, tmp_path, "2099-01-01")
    for now in ("2099-01-01T05:41", "2099-01-02T04:30"):   # after the window; or the next morning before its issue exists
        monkeypatch.setenv("SITE_CHECK_NOW", now)
        r = check()
        assert r.returncode == 0, r.stdout


def test_sunday_without_reel_warns_after_615(built_site, tmp_path, monkeypatch):
    check = _site(built_site, tmp_path, "2099-01-04")  # a Sunday
    monkeypatch.setenv("SITE_CHECK_NOW", "2099-01-04T06:20")
    r = check()
    assert r.returncode == 0 and "is a Sunday and no Reel is queued" in r.stdout


def test_sunday_with_reel_or_paused_is_quiet(built_site, tmp_path, monkeypatch):
    monkeypatch.setenv("SITE_CHECK_NOW", "2099-01-04T06:20")
    r = _site(built_site, tmp_path / "a", "2099-01-04", queue=[{"id": "2099-01-04-reel", "status": "queued"}])()
    assert "no Reel is queued" not in r.stdout
    r = _site(built_site, tmp_path / "b", "2099-01-04", sunday_how="paused")()
    assert "no Reel is queued" not in r.stdout


def _qroot(tmp_path):
    (tmp_path / "scripts").mkdir()
    (tmp_path / "static/fb").mkdir(parents=True)
    (tmp_path / "content").mkdir()
    shutil.copy(ROOT / "scripts/social_queue.py", tmp_path / "scripts/social_queue.py")
    (tmp_path / "content/social_schedule.json").write_text(json.dumps({"weekly": {"sunday": {"how": "queue for that time"}}}))
    (tmp_path / "content/social_queue.json").write_text("[]\n")
    src = tmp_path / "review/social/2027-01-03"
    src.mkdir(parents=True)
    for n in ("01.jpg", "story-01.jpg"):
        (src / n).write_bytes(b"jpg")
    (src / "caption.txt").write_text("=== FACEBOOK ===\nHello")
    return tmp_path, src


def test_sunday_daily_post_waits_for_the_reel(tmp_path):
    root, src = _qroot(tmp_path)
    q = root / "scripts/social_queue.py"
    r = run([q, src, "2027-01-03T08:00", "--stories"], cwd=root)   # Jan. 3, 2027 is a Sunday
    assert r.returncode != 0 and "its Reel isn't queued" in r.stderr
    assert json.loads((root / "content/social_queue.json").read_text()) == []
    r = run([q, "--skip-reel", "2027-01-03", "Facebook was down all day"], cwd=root)
    assert r.returncode == 0, r.stderr
    r = run([q, src, "2027-01-03T08:00", "--stories"], cwd=root)
    assert r.returncode == 0, r.stderr
    ids = {x["id"]: x["status"] for x in json.loads((root / "content/social_queue.json").read_text())}
    assert ids == {"2027-01-03-reel": "skipped", "2027-01-03": "queued", "2027-01-03-story-01": "queued"}


def test_weekday_daily_post_is_unaffected(tmp_path):
    root, src = _qroot(tmp_path)
    r = run([root / "scripts/social_queue.py", src, "2027-01-04T07:00", "--stories"], cwd=root)
    assert r.returncode == 0, r.stderr
