"""site_check.py enforces the four-item floor on the newest issue (Ben, Dec. 5, 2026)."""
import json
import shutil

from conftest import run

ITEM = {"title": "A story", "dek": "One line.", "body": "Text.", "image": {"src": "/photos/x.jpg", "credit": "Wikimedia"}}


def _check(built_site, tmp_path, n, short_reason=None, held=0):
    tmp, _ = built_site
    (tmp_path / "docs").mkdir()
    for f in ("CNAME", "feed.xml", "sitemap.xml", "events.ics"):  # just enough of the built site for the other checks
        shutil.copy(tmp / "docs" / f, tmp_path / "docs" / f)
    (tmp_path / "content/issues").mkdir(parents=True)
    items = [dict(ITEM, title=f"Story {i}") for i in range(n)] + [dict(ITEM, title="Held", hold=True)] * held
    day = {"date": "2099-01-01", "sections": {"top": items}}
    if short_reason:
        day["short_reason"] = short_reason
    (tmp_path / "content/issues/2099-01-01.json").write_text(json.dumps(day))
    return run([tmp / "scripts/site_check.py", tmp_path / "docs"], cwd=tmp_path)


def test_three_items_fail(built_site, tmp_path):
    r = _check(built_site, tmp_path, 3, held=2)
    assert r.returncode == 1
    assert "has 3 news items (minimum 4)" in r.stdout


def test_four_items_pass(built_site, tmp_path):
    r = _check(built_site, tmp_path, 4)
    assert r.returncode == 0, r.stdout
    assert "minimum 4" not in r.stdout


def test_short_reason_turns_it_into_a_warning(built_site, tmp_path):
    r = _check(built_site, tmp_path, 2, short_reason="No records, agenda or numbers item checked out.")
    assert r.returncode == 0, r.stdout
    assert "WARNING: 2099-01-01 has 2 news items" in r.stdout
