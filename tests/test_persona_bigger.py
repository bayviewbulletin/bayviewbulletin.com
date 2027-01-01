"""Dec. 16, 2026 persona audit, bigger changes (Ben: "Do all 8"): follow-this-story threads, results after previews,
kids tags on events, one brief on every screen, archive bars on old editions, published/source dates, City Hall
filing, the repeat-business check, the styled feed and the bookmark hint. Runs on temporary copies, never on the
real content/ or docs/.

Jan. 1, 2027: tests of one day's front page run on sample_site (a frozen Dec. 16 edition); tests of lasting behavior run
on any_site (today's content and the frozen edition both)."""
import datetime as dt
import json
import re
import shutil

from conftest import ROOT, run


def _ev_kids():
    src = (ROOT / "build.py").read_text()
    ns = {"re": re, "dt": dt}
    exec(src[src.index("KIDS_RE"):src.index("def ev_free")], ns)
    return ns["ev_kids"]


def test_ev_kids_tags():
    k = _ev_kids()
    assert k({"title": "Toddler story time", "kind": "Library"}) == "Kids OK"
    assert k({"title": "Holiday market", "kind": "Family"}) == "Kids OK"
    assert k({"title": "Trivia night", "desc": "21+ only, bar trivia"}) == ""
    assert k({"title": "Trivia night", "kids": "no"}) == ""
    assert k({"title": "Bar show", "kids": "All ages"}) == "All ages"


def test_follow_box_and_newer_link(any_site):
    docs = any_site[0] / "docs" / "story"
    new = next(docs.glob("2026-12-16-council-asks-for-an-outside-review*.html")).read_text()
    old = next(docs.glob("2026-12-11-state-picks-its-i-794-plan*.html")).read_text()
    assert "Follow this story: I-794 and the Hoan Bridge link downtown" in new
    assert "(this story)" in new
    assert 'class="fwd"' in old and "2026-12-16-council-asks-for-an-outside-review" in old
    assert 'class="fwd"' not in new  # the newest step has nothing newer


def test_publine_on_story_pages(any_site):
    page = next((any_site[0] / "docs/story").glob("2026-12-16-council-asks*.html")).read_text()
    assert "Published in the Bulletin Wednesday, December 16, 2026" in page
    assert "Source: Urban Milwaukee, December 15, 2026" in page


def test_one_brief_on_the_front_page(any_site):
    html = (any_site[0] / "docs/index.html").read_text()
    assert len(re.findall(r'<section class="brief', html)) == 1


def test_old_editions_get_archive_bar_and_no_ticker(sample_site):
    issues = sample_site[0] / "docs/issues"
    old = (issues / "2026-12-14.html").read_text()
    assert 'class="archbar"' in old and "Today&rsquo;s front page" in old
    assert 'class="ticker"' not in old
    newest = sorted(issues.glob("2026-*.html"))[-1].read_text()
    assert 'class="archbar"' not in newest


def test_events_kids_filter_and_tags(any_site):
    docs = any_site[0] / "docs"
    ev = (docs / "events.html").read_text()
    assert 'data-kids="1"' in ev and ">With kids" in ev
    assert 'class="kid"' in ev and re.search(r'<div[^>]*data-kids="1"', ev)


def test_city_hall_page_files_civic_and_threads(any_site):
    page = (any_site[0] / "docs/section/city.html").read_text()
    assert "/explainer/common-council-and-your-alder.html" in page
    assert "outside-review-of-the-state-s-i-794-plan" in page


def test_feed_is_styled_and_bookmark_hint(any_site):
    docs = any_site[0] / "docs"
    assert "https://bayviewbulletin.com/feed.xml" in (docs / "rss.html").read_text()
    home = (docs / "index.html").read_text()
    assert '<a href="/rss.html">RSS</a>' in home and '<a href="/feed.xml">' not in home
    assert "hs-desk" in home and "hs-phone" in home


def test_new_explainer_and_guide_pages(any_site):
    docs = any_site[0] / "docs"
    ex = (docs / "explainer/common-council-and-your-alder.html").read_text()
    assert "414-286-3769" in ex and "Room 205" in ex
    assert "286-3456" not in ex  # that's the office fax
    g = (docs / "guide/winter-break-with-kids.html").read_text()
    assert "Wilson Ice Arena" in g


def _copy(tmp_path, content=ROOT / "content"):
    shutil.copytree(ROOT / "scripts", tmp_path / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(content, tmp_path / "content")
    return tmp_path


def _without_results(built_site, tmp_path, pending):
    """A work copy of the site as it stood on the morning of Dec. 16, before the council results story was added."""
    tmp, _ = built_site
    work = _copy(tmp_path, tmp / "content")
    shutil.copytree(tmp / "docs", work / "docs")
    f = work / "content/issues/2026-12-16.json"
    d = json.loads(f.read_text())
    d["sections"]["top"] = [s for s in d["sections"]["top"] if "llewellyn" not in (s.get("thread") or [])]
    if pending:
        d["results_pending"] = {"llewellyn": "No results turned up in a Dec. 16 morning search."}
    else:
        d.pop("results_pending", None)
    f.write_text(json.dumps(d, indent=1, ensure_ascii=False))
    return work


def test_site_check_notes_pending_results(sample_site, tmp_path):
    work = _without_results(sample_site, tmp_path, pending=True)
    r = run([work / "scripts/site_check.py", work / "docs"], cwd=work)
    assert "result still to report: thread 'llewellyn'" in r.stdout


def test_site_check_warns_with_no_result_story(sample_site, tmp_path):
    work = _without_results(sample_site, tmp_path, pending=False)
    r = run([work / "scripts/site_check.py", work / "docs"], cwd=work)
    assert "no result story yet for thread 'llewellyn'" in r.stdout


def test_site_check_quiet_once_results_story_runs(any_site):
    tmp, _ = any_site
    r = run([tmp / "scripts/site_check.py", tmp / "docs"], cwd=tmp)
    assert "thread 'llewellyn'" not in r.stdout


def test_repeat_business_check(tmp_path):
    work = _copy(tmp_path)
    r = run([work / "scripts/check_repeats.py", "2026-12-16"], cwd=work)
    assert r.returncode == 0, r.stdout  # the Hive story says what's new with repeat_ok
    f = work / "content/issues/2026-12-16.json"
    d = json.loads(f.read_text())
    for sec in d["sections"].values():
        for s in sec:
            s.pop("repeat_ok", None)
    f.write_text(json.dumps(d, indent=1, ensure_ascii=False))
    r = run([work / "scripts/check_repeats.py", "2026-12-16"], cwd=work)
    assert r.returncode == 1 and "REPEAT BUSINESS" in r.stdout
