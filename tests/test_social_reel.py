"""scripts/social_reel.py (the silent Sunday Reel, Dec. 3, 2026), run on temporary copies (never the real content/)."""
import json
import shutil
import sys
from pathlib import Path

import pytest
from PIL import Image

from conftest import ROOT, load_script, run


def have_ffmpeg():
    if shutil.which("ffmpeg"):
        return True
    try:
        import imageio_ffmpeg  # noqa: F401
        return True
    except ImportError:
        return False


needs_ffmpeg = pytest.mark.skipif(not have_ffmpeg(), reason="needs ffmpeg or imageio-ffmpeg")


def reel_root(tmp, how="paused"):
    (tmp / "scripts").mkdir()
    (tmp / "content/issues").mkdir(parents=True)
    for s in ("social_reel.py", "social_post.py", "make_og.py"):
        shutil.copy(ROOT / "scripts" / s, tmp / "scripts" / s)
    (tmp / "content/social_schedule.json").write_text(json.dumps({"facebook_links": "plain", "weekly": {"sunday": {"how": how}}}))
    return tmp


def test_paused_default_skips(tmp_path):
    root = reel_root(tmp_path)
    r = run([root / "scripts/social_reel.py", "2026-11-29"], cwd=root)
    assert r.returncode == 0, r.stderr
    assert r.stdout.startswith("skip: Sunday Reels are paused")
    assert not (root / "review").exists()


def test_build_flag_overrides_pause_but_needs_items(tmp_path):
    root = reel_root(tmp_path)  # paused, and no issue files: --build tries, then skips for lack of items
    r = run([root / "scripts/social_reel.py", "2026-11-29", "--build"], cwd=root)
    assert r.returncode != 0 and "Only 0 social-safe items" in r.stderr
    assert not (root / "review").exists()


@needs_ffmpeg
def test_encode_makes_silent_1080x1920_h264(tmp_path):
    reel = load_script("social_reel")
    frames = []
    for i, col in enumerate(("#1F4E79", "#C4511D", "#FFE14D")):
        p = tmp_path / f"f{i}.jpg"
        Image.new("RGB", (1080, 1920), col).save(p)
        frames.append((p, 2.0))
    total = reel.encode(frames, tmp_path / "reel.mp4")
    info = reel.probe(tmp_path / "reel.mp4")
    assert info["audio"] is False, "the Reel must have no audio stream (Ben, Dec. 3: no music)"
    assert (info["vcodec"], info["pix_fmt"], info["width"], info["height"], info["fps"]) == ("h264", "yuv420p", 1080, 1920, 30)
    assert abs(info["duration"] - total) < 0.2 and total == 6.0
    # the fallback for the private test, if Meta turns out to require a track: silent AAC, still no music
    reel.encode(frames, tmp_path / "with-track.mp4", silent_track=True)
    assert reel.probe(tmp_path / "with-track.mp4")["audio"] is True


def issue(date, **kw):
    d = {"date": date, "display_date": date, "sections": {"top": [], "safety": [], "spotlight": []}, "buzz": [], "events": []}
    d.update(kw)
    return d


OWN = {"src": "/photos/own.jpg", "credit": "Shop (@shop) on Instagram"}


def test_week_items_use_only_social_safe_issue_photos(tmp_path):
    root = reel_root(tmp_path)
    days = {
        "2026-11-23": issue("2026-11-23", sections={"top": [{"title": "Outlet photo story", "image": {"src": "/photos/news-a.jpg", "credit": "WTMJ"}},
                                                            {"title": "Own photo story", "image": dict(OWN, src="/photos/a.jpg")}],
                                                    "safety": [{"title": "Crash", "image": dict(OWN, src="/photos/s.jpg")}]},
                            buzz=[{"headline": "Rumor", "unconfirmed": True, "image": dict(OWN, src="/photos/u.jpg")},
                                  {"headline": "Stock buzz", "image": {"src": "/photos/st.jpg", "credit": "Stock photo: X, Wikimedia Commons"}},
                                  {"headline": "Real buzz", "image": dict(OWN, src="/photos/b.jpg")}]),
        "2026-11-24": issue("2026-11-24", sections={"top": [{"title": "Citywide", "citywide": True, "image": dict(OWN, src="/photos/c.jpg")},
                                                            {"title": "Second story", "social_image": dict(OWN, src="/photos/d.jpg"),
                                                             "image": {"src": "/photos/news-d.jpg", "credit": "Journal Sentinel"}}]}),
        "2026-11-25": issue("2026-11-25", sections={"top": [{"title": "Held", "hold": True, "image": dict(OWN, src="/photos/h.jpg")}],
                                                    "spotlight": [{"title": "Spotlight: Cafe", "image": {"src": "/photos/n.jpg", "credit": "Urban Milwaukee"},
                                                                   "gallery": [dict(OWN, src="/photos/g.jpg")]}]}),
        "2026-11-26": issue("2026-11-26", events=[{"title": "Market", "day": "Sat. Nov. 28", "when": "10 am", "where": "URSA, 2534 S. Kinnickinnic",
                                                   "image": "/photos/ev-market.jpg"},
                                                  {"title": "Venue only", "day": "Sat. Nov. 28", "when": "1 pm", "where": "Somewhere"}],
                            weekend={"picks": [{"title": "Venue only"}, {"title": "Market"}]}),
    }
    for date, d in days.items():
        (root / f"content/issues/{date}.json").write_text(json.dumps(d))
    code = ("import json, sys, datetime as dt; sys.path.insert(0, 'scripts'); import social_reel as r; "
            "print(json.dumps([[k, it['title'], it['image']['src']] for k, it in r.week_items(dt.date(2026, 11, 29))]))")
    res = run(["-c", code], cwd=root)
    assert res.returncode == 0, res.stderr
    items = json.loads(res.stdout)
    assert items == [["news", "Own photo story", "/photos/a.jpg"], ["buzz", "Real buzz", "/photos/b.jpg"],
                     ["news", "Second story", "/photos/d.jpg"], ["event", "Market", "/photos/ev-market.jpg"],
                     ["spotlight", "Cafe", "/photos/g.jpg"]]


FONTS = Path("/tmp/bvb-fonts")


@needs_ffmpeg
@pytest.mark.skipif(not shutil.which("rsvg-convert") or not all((FONTS / f"{k}.ttf").exists() for k in
                    ("plate", "sans_b", "sans_r", "sans_sb", "serif_b", "serif_r")),
                    reason="needs rsvg-convert and the cached brand fonts (run any social script once)")
def test_full_reel_build_from_the_latest_sunday(tmp_path):
    root = reel_root(tmp_path)
    shutil.rmtree(root / "content")
    shutil.copytree(ROOT / "content", root / "content")
    (root / "static").symlink_to(ROOT / "static")  # read-only: photos and the logo
    sunday = max(p.stem for p in (ROOT / "content/issues").glob("*.json")
                 if __import__("datetime").date.fromisoformat(p.stem).weekday() == 6)
    r = run([root / "scripts/social_reel.py", sunday, "--build"], cwd=root, timeout=600)
    assert r.returncode == 0, r.stderr + r.stdout
    out = root / "review/social" / f"{sunday}-reel"
    sys.path.insert(0, str(root / "scripts"))
    try:
        info = load_script("social_reel").probe(out / "reel.mp4")
    finally:
        sys.path.remove(str(root / "scripts"))
    assert info["audio"] is False and (info["width"], info["height"]) == (1080, 1920)
    assert 20 <= info["duration"] <= 40
    assert Image.open(out / "poster.jpg").size == (1080, 1920)
    assert (out / "caption.txt").read_text().startswith("=== FACEBOOK ===\nThis week in Bay View")
