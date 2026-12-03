"""scripts/social_queue.py, run in a temporary repo copy (never the real content/ files)."""
import json
import shutil

import pytest

from conftest import ROOT, run


@pytest.fixture
def qroot(tmp_path):
    (tmp_path / "scripts").mkdir()
    (tmp_path / "content").mkdir()
    (tmp_path / "static/fb").mkdir(parents=True)
    shutil.copy(ROOT / "scripts/social_queue.py", tmp_path / "scripts/social_queue.py")
    (tmp_path / "content/social_schedule.json").write_text(json.dumps({"facebook_links": "plain", "link_posts": []}))
    (tmp_path / "content/social_queue.json").write_text("[]\n")
    return tmp_path


def queue(root):
    return json.loads((root / "content/social_queue.json").read_text())


def link(root, url, when, msg="A big Bay View story. #BayView"):
    return run([root / "scripts/social_queue.py", "--link", url, when, msg], cwd=root)


def test_link_posts_two_per_month_then_refuses(qroot):
    a = link(qroot, "https://bayviewbulletin.com/story/a.html", "2027-01-05T16:30")
    b = link(qroot, "https://bayviewbulletin.com/story/b.html", "2027-01-19T16:30")
    assert a.returncode == 0 and b.returncode == 0, a.stderr + b.stderr
    assert "2 of 2 this month" in b.stdout
    c = link(qroot, "https://bayviewbulletin.com/story/c.html", "2027-01-28T16:30")
    assert c.returncode != 0
    assert "Already 2 link posts in 2027-01" in c.stderr
    q = queue(qroot)
    assert [x["id"] for x in q] == ["2027-01-05-link", "2027-01-19-link"]
    assert all(x["kind"] == "link" and x["status"] == "queued" and x["images"] == [] for x in q)
    log = json.loads((qroot / "content/social_schedule.json").read_text())["link_posts"]
    assert [x["date"] for x in log] == ["2027-01-05", "2027-01-19"]


def test_link_posts_new_month_starts_over(qroot):
    for day in ("05", "19"):
        assert link(qroot, f"https://bayviewbulletin.com/story/{day}.html", f"2027-01-{day}T16:30").returncode == 0
    r = link(qroot, "https://bayviewbulletin.com/story/feb.html", "2027-02-02T16:30")
    assert r.returncode == 0, r.stderr
    assert "1 of 2 this month" in r.stdout


def test_link_posts_only_to_the_site(qroot):
    r = link(qroot, "https://example.com/story.html", "2027-01-05T16:30")
    assert r.returncode != 0
    assert queue(qroot) == []


def test_slides_and_stories_queue_once(qroot):
    src = qroot / "review/social/2027-01-05"
    src.mkdir(parents=True)
    for n in ("01.jpg", "02.jpg", "story-01.jpg", "story-02.jpg", "notes.jpg"):
        (src / n).write_bytes(b"jpg")
    (src / "caption.txt").write_text("=== FACEBOOK ===\nHello Bay View.\n")
    r = run([qroot / "scripts/social_queue.py", src, "2027-01-05T07:00", "--stories"], cwd=qroot)
    assert r.returncode == 0, r.stderr
    q = queue(qroot)
    assert [(x["id"], x["kind"]) for x in q] == [("2027-01-05", "feed"), ("2027-01-05-story-01", "story"),
                                                  ("2027-01-05-story-02", "story")]
    assert q[0]["caption"] == "Hello Bay View."
    assert q[0]["images"] == ["https://bayviewbulletin.com/fb/2027-01-05/01.jpg", "https://bayviewbulletin.com/fb/2027-01-05/02.jpg"]
    assert q[0]["publish_at"] == "2027-01-05T07:00:00-06:00"
    assert sorted(p.name for p in (qroot / "static/fb/2027-01-05").iterdir()) == ["01.jpg", "02.jpg", "story-01.jpg", "story-02.jpg"]
    # once an entry has gone out, queuing the same folder again is refused
    q[0]["status"] = "scheduled"
    (qroot / "content/social_queue.json").write_text(json.dumps(q))
    again = run([qroot / "scripts/social_queue.py", src, "2027-01-05T07:15", "--stories"], cwd=qroot)
    assert again.returncode != 0
    assert "already scheduled" in again.stderr


def reel_dir(root, name="2027-01-10-reel"):
    src = root / "review/social" / name
    src.mkdir(parents=True)
    (src / "reel.mp4").write_bytes(b"\x00\x00\x00\x18ftypmp42")
    (src / "poster.jpg").write_bytes(b"jpg")
    (src / "f01.jpg").write_bytes(b"jpg")
    (src / "caption.txt").write_text("=== FACEBOOK ===\nThis week in Bay View.\n")
    return src


def test_reel_queues_with_its_video_url(qroot):
    src = reel_dir(qroot)
    r = run([qroot / "scripts/social_queue.py", "--reel", src, "2027-01-10T18:00"], cwd=qroot)
    assert r.returncode == 0, r.stderr
    q = queue(qroot)
    assert q == [{"id": "2027-01-10-reel", "kind": "reel", "publish_at": "2027-01-10T18:00:00-06:00", "images": [],
                  "video": "https://bayviewbulletin.com/fb/2027-01-10-reel/reel.mp4", "caption": "This week in Bay View.",
                  "status": "queued"}]
    assert sorted(p.name for p in (qroot / "static/fb/2027-01-10-reel").iterdir()) == ["poster.jpg", "reel.mp4"]
    q[0]["status"] = "scheduled"
    (qroot / "content/social_queue.json").write_text(json.dumps(q))
    again = run([qroot / "scripts/social_queue.py", "--reel", src, "2027-01-10T18:30"], cwd=qroot)
    assert again.returncode != 0 and "already scheduled" in again.stderr


def test_reel_refused_while_paused(qroot):
    (qroot / "content/social_schedule.json").write_text(json.dumps({"weekly": {"sunday": {"how": "paused"}}}))
    src = reel_dir(qroot)
    r = run([qroot / "scripts/social_queue.py", "--reel", src, "2027-01-10T18:00"], cwd=qroot)
    assert r.returncode != 0 and "paused" in r.stderr
    assert queue(qroot) == [] and not (qroot / "static/fb/2027-01-10-reel").exists()
    ok = run([qroot / "scripts/social_queue.py", "--reel", src, "2027-01-10T18:00", "--even-if-paused"], cwd=qroot)
    assert ok.returncode == 0, ok.stderr
    assert [x["kind"] for x in queue(qroot)] == ["reel"]
