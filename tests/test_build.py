"""build.py builds the whole site from a temporary copy, and the post-build checks pass on it."""
from conftest import run

PAGES = ["index.html", "events.html", "buzz.html", "spotlight.html", "feed.xml", "sitemap.xml",
         "events.ics", "CNAME", "404.html", "robots.txt", "search.json"]


def test_build_runs_without_errors(built_site):
    tmp, r = built_site
    assert r.returncode == 0, r.stdout + r.stderr
    assert "built" in r.stdout


def test_build_writes_main_pages(built_site):
    tmp, _ = built_site
    docs = tmp / "docs"
    missing = [p for p in PAGES if not (docs / p).is_file() or (docs / p).stat().st_size == 0]
    assert not missing, f"missing or empty: {missing}"
    assert (docs / "CNAME").read_text().strip() == "bayviewbulletin.com"
    assert "<rss" in (docs / "feed.xml").read_text()
    assert "<urlset" in (docs / "sitemap.xml").read_text()
    assert any((docs / "story").glob("*.html")), "no story pages were built"


def test_retired_pages_redirect_home(built_site):
    """map.html and milwaukee.html stay as redirects to the front page for old links."""
    docs = built_site[0] / "docs"
    for p in ("map.html", "milwaukee.html"):
        assert 'http-equiv="refresh"' in (docs / p).read_text()


def test_site_check_passes(built_site):
    tmp, _ = built_site
    r = run([tmp / "scripts/site_check.py", tmp / "docs"], cwd=tmp)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Site check passed." in r.stdout


def test_check_repeats_runs(built_site):
    """check_repeats.py runs on the newest issue. Exit 1 only means it found repeats to look at, not a crash."""
    tmp, _ = built_site
    r = run([tmp / "scripts/check_repeats.py"], cwd=tmp)
    assert r.returncode in (0, 1), r.stderr
    assert r.stdout.startswith("Checked "), r.stdout + r.stderr
    assert "Traceback" not in r.stderr


def test_retired_redirect_pages_are_noindex_not_blocked(built_site):
    """Dec. 7, 2026: Search Console flagged "Blocked by robots.txt" for the retired redirect pages.
    They must be crawlable (no Disallow) and carry noindex so Google drops them."""
    built = built_site[0] / "docs"
    robots = (built / "robots.txt").read_text()
    assert "Disallow" not in robots and "Sitemap:" in robots
    for page in ("map.html", "milwaukee.html"):
        html = (built / page).read_text()
        assert '<meta name="robots" content="noindex">' in html and 'http-equiv="refresh"' in html
