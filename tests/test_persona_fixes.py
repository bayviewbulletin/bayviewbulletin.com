"""Dec. 16, 2026 persona-audit fixes: calendar end times, archive gap lines, the About button, the parking explainer
links and the duplicate-event warning. Runs on the temporary built site from conftest, never on the real docs/."""
import datetime as dt
import json
import re
import shutil
import urllib.parse as u

from conftest import ROOT, run


def _ev_end():
    src = (ROOT / "build.py").read_text()
    ns = {"re": re, "dt": dt}
    exec(src[src.index("def ev_end"):src.index("def ev_ics")], ns)
    return ns["ev_end"]


def test_calendar_end_uses_the_listing_range():
    end = _ev_end()
    t = lambda h, m=0: dt.datetime(2026, 12, 19, h, m)
    assert end({"when": "8 pm-12 am"}, t(20)) == dt.datetime(2026, 12, 20, 0, 0)
    assert end({"when": "3-6 pm"}, t(15)) == t(18)
    assert end({"when": "10:30-11:30 am"}, t(10, 30)) == t(11, 30)
    assert end({"when": "6-7:15 pm"}, t(18)) == t(19, 15)
    assert end({"when": "7 pm"}, t(19)) == t(21)  # no end given: 2 hours
    assert end({"when": "2 pm, 6 pm"}, t(14)) == t(16)


def test_google_links_match_listed_end_times(built_site):
    tmp, _ = built_site
    html = (tmp / "docs/events.html").read_text()
    for m in re.finditer(r'calendar\.google\.com/calendar/render\?([^"]+)', html):
        q = u.parse_qs(m.group(1).replace("&amp;", "&"))
        a, b = q["dates"][0].split("/")
        if "T" in a:
            assert dt.datetime.strptime(b, "%Y%m%dT%H%M%S") > dt.datetime.strptime(a, "%Y%m%dT%H%M%S")


def test_archive_notes_days_with_no_edition(built_site):
    tmp, _ = built_site
    dates = sorted(p.stem for p in (tmp / "content/issues").glob("*.json"))
    first, last = dt.date.fromisoformat(dates[0]), dt.date.fromisoformat(dates[-1])
    missing = (last - first).days + 1 - len(dates)
    assert (tmp / "docs/archive.html").read_text().count("No edition this day") == missing


def test_about_button_text_is_visible(built_site):
    tmp, _ = built_site
    assert ".story .body a.btn{color:var(--paper)" in (tmp / "docs/assets/v2.css").read_text()


def test_parking_story_links_the_explainer(built_site):
    tmp, _ = built_site
    page = tmp / "docs/story/2026-11-12-winter-parking-rules-start-dec-1-check-your-block-now.html"
    if page.exists():
        assert 'href="/explainer/winter-parking-and-snow.html"' in page.read_text()


def test_site_check_warns_on_one_event_listed_twice(tmp_path, built_site):
    src, _ = built_site
    for d in ("scripts", "content", "docs"):
        shutil.copytree(src / d, tmp_path / d)
    latest = sorted((tmp_path / "content/issues").glob("*.json"))[-1]
    d = json.loads(latest.read_text())
    # pick a listing with a clock time: "All day" listings are never compared (site_check skips them)
    first = next(e for e in d["events"] if (e.get("when") or "").strip().lower() not in ("", "all day"))
    ev = dict(first, title=first["title"] + " (second listing)")
    d["events"].append(ev)
    latest.write_text(json.dumps(d))
    r = run([tmp_path / "scripts/site_check.py"], cwd=tmp_path)
    assert "one event listed twice?" in r.stdout
