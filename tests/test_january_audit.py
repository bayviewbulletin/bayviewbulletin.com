"""Jan. 1, 2027 audit fixes (Ben: "Fix everything, please"): recaps never lead, kids' outings on the weekend list, prices,
explainer updates, where each vote stands, and the shop directory's search and closed list. Each test writes its own small
day on top of the frozen sample edition (tests/sample_content), so none of them depends on today's news."""
import json
import re

import pytest

from conftest import ROOT, copy_sample, run

IMG = {"src": "/photos/radish-dining-room.jpg", "alt": "A dining room", "credit": "Radish", "credit_url": "https://example.com/radish"}


def _story(title, **kw):
    return {"title": title, "dek": "One line.", "body": "Text of the story.", "tag": "Bay View", "image": IMG, **kw}


@pytest.fixture(scope="module")
def friday(tmp_path_factory):
    """A made-up Friday, Jan. 8, 2027: the morning run named a weekly recap as the lead and listed no kids' events."""
    tmp = copy_sample(tmp_path_factory.mktemp("friday"))
    c = tmp / "content"
    day = json.loads((c / "issues/2026-12-16.json").read_text())
    for k in ("results_pending", "coming_up", "weekend", "short_reason", "correction"):
        day.pop(k, None)
    day.update(date="2027-01-08", display_date="Friday, January 8, 2027", updated_at="5:45 a.m.", buzz=[],
               lead={"kind": "story", "title": "New on KK this week"}, lead_image=IMG, briefing=[{"text": "A quiet Friday."}],
               sections={"top": [_story("New on KK this week", weekly=True), _story("A fresh Bay View story from this morning"),
                                 _story("Port lease goes to a committee", tag="City Hall", thread=["port-lease"], vote_on="2027-01-06"),
                                 _story("Night parking fees go up", explainer="winter-parking-and-snow")]},
               events=[{"day": "Today, Fri. Jan. 8", "when": "8 pm", "title": "Band night", "where": "Cactus Club", "link": "https://example.com/a", "kind": "Music", "price": "$12"},
                       {"day": "Sat. Jan. 9", "when": "9 pm", "title": "Karaoke", "where": "Bay View Bowl", "link": "https://example.com/b", "kind": "Music", "desc": "Songs until late."}])
    (c / "issues/2027-01-08.json").write_text(json.dumps(day))
    (c / "family_outings.json").write_text(json.dumps([
        {"title": "Museum family day", "added": "2027-01-07", "checked": "2027-01-07", "dates": {"2027-01-09": "10 am-4 pm", "2027-01-10": "11 am-3 pm"},
         "where": "City Museum", "link": "https://example.com/m", "desc": "Crafts for kids.", "price": "$10; kids free"},
        {"title": "Last week's outing", "added": "2027-01-01", "checked": "2027-01-01", "dates": {"2027-01-02": "10 am-4 pm"},
         "where": "City Museum", "link": "https://example.com/o", "desc": "Over.", "price": "Free"}]))
    (c / "civic.json").write_text(json.dumps({
        "status": {"/story/2027-01-08-port-lease-goes-to-a-committee.html": {"name": "Port lease", "state": "open", "as_of": "2027-01-06", "text": "The committee backed it. The council votes next.",
                                                                            "source": "City file", "url": "https://example.com/file", "recheck": "2027-01-07"}},
        "dates": [{"date": "2027-01-20", "text": "Council votes on the port lease", "url": "https://example.com/agenda"},
                  {"date": "2027-01-05", "text": "A hearing that already happened", "url": "https://example.com/old"}]}))
    ex = json.loads((c / "explainers.json").read_text())
    w = next(x for x in ex if x["slug"] == "winter-parking-and-snow")
    w["updated"] = "2027-01-07"
    w["updates"] = [{"date": "2027-01-07", "text": "The fee change moved to Jan. 17.", "source": "City of Milwaukee", "url": "https://example.com/fee"}]
    (c / "explainers.json").write_text(json.dumps(ex))
    op, shops = (json.loads((c / f).read_text()) for f in ("openings.json", "directory.json"))
    op.append({"date": "2027-01-02", "status": "closed", "name": "A name the directory spells differently", "directory": shops[0]["name"],
               "address": "1 KK Ave.", "note": "It closed after ten years.", "url": "https://example.com/gone", "source": "The shop"})
    (c / "openings.json").write_text(json.dumps(op))
    r = run([tmp / "build.py"], cwd=tmp)
    assert r.returncode == 0, r.stderr
    return tmp, shops[0]["name"]


def _p(friday, path):
    return (friday[0] / "docs" / path).read_text()


def test_a_recap_never_leads(friday):
    home = _p(friday, "index.html")
    lead = re.search(r'<a class="lead\b.*?</h2>', home, re.S).group(0)
    assert "New on KK this week" not in lead and "A fresh Bay View story from this morning" in lead
    assert "New on KK this week" in home  # still on the page, just not first


def test_older_editions_keep_the_lead_they_ran_with(sample_site):
    lead = re.search(r'<a class="lead\b.*?</h2>', (sample_site[0] / "docs/index.html").read_text(), re.S).group(0)
    assert "Radish" in lead


def test_kids_outings_join_the_weekend(friday):
    ev, wk = _p(friday, "events.html"), _p(friday, "weekend.html")
    assert ev.count("Museum family day</a>") >= 2 and "Short drive" in ev  # Saturday and Sunday
    assert re.search(r'data-when="[^"]*weekend[^"]*"[^>]*data-kids="1"', ev)
    assert "Museum family day" in wk.split('id="kids"', 1)[1]
    assert "Last week's outing" not in ev and "Last week&#x27;s outing" not in ev  # over, so gone
    brief = _p(friday, "index.html").split("This weekend with kids:", 1)[1].split("</a>", 1)[0]
    assert brief.count("Museum family day") == 1  # named once, though it runs both days


def test_listings_say_what_they_cost(friday):
    ev = _p(friday, "events.html")
    assert "$12" in ev and "$10; kids free" in ev
    assert "No price listed" in ev.rsplit(">Karaoke</a>", 1)[1][:600]


def test_explainer_shows_what_changed(friday):
    x = _p(friday, "explainer/winter-parking-and-snow.html")
    assert "changed</h2>" in x and "The fee change moved to Jan. 17." in x and "https://example.com/fee" in x


def test_preview_says_where_the_vote_stands(friday):
    s = _p(friday, "story/2027-01-08-port-lease-goes-to-a-committee.html")
    assert "Where it stands" in s and "The committee backed it. The council votes next." in s
    c = _p(friday, "section/city.html")
    assert "Council votes on the port lease" in c and "A hearing that already happened" not in c
    assert "Port lease" in c.split('id="open"', 1)[1]


def test_directory_search_and_closed_shops(friday):
    d = _p(friday, "directory.html")
    assert 'id="dq"' in d and 'class="filters dirf"' in d
    shut = d.split('id="dclosed"', 1)[1]
    assert friday[1].replace("&", "&amp;") in shut and "It closed after ten years." in shut and d.count("It closed after ten years.") == 1


def test_site_search_finds_words_inside_stories(friday):
    rows = json.loads(_p(friday, "search.json"))
    assert any("committee" in (r.get("b") or "") + r.get("t", "").lower() for r in rows)


def test_site_check_reminders(friday):
    r = run([friday[0] / "scripts/site_check.py", friday[0] / "docs"], cwd=friday[0], env={"SITE_CHECK_NOW": "2027-01-08T09:00"})
    out = r.stdout
    assert "lead 'New on KK this week' is a weekly recap" in out
    assert "civic status 'Port lease' was due a recheck 2027-01-07" in out
    assert "only 2 kids listings left for this weekend" in out
    assert "weekend listing(s) with no price" in out and "Karaoke" in out
    assert "links the explainer 'winter-parking-and-snow', last updated 2027-01-07" in out


def test_newest_live_edition_is_not_led_by_a_recap(built_site):
    tmp = built_site[0]
    day = json.loads(sorted((tmp / "content/issues").glob("*.json"))[-1].read_text())
    stories = [s for v in day["sections"].values() for s in v if not s.get("hold")]
    recaps = {s["title"] for s in stories if s.get("weekly") or s.get("recap")}
    lead = re.search(r'<a class="lead\b.*?</h2>', (tmp / "docs/index.html").read_text(), re.S)
    if lead and len(recaps) < len(stories):
        assert not any(t in lead.group(0) for t in recaps)


def test_recaps_say_so(friday):
    s = _p(friday, "story/2027-01-08-new-on-kk-this-week.html")
    assert "Weekly recap" in s and "Read the full story at" not in s


def test_directory_search_knows_kk(friday):
    assert re.search(r'data-s="[^"]*kinnickinnic[^"]* kk', _p(friday, "directory.html"))


def test_just_decided_list(sample_site, tmp_path):
    tmp = copy_sample(tmp_path)
    (tmp / "content/civic.json").write_text(json.dumps({"status": {}, "dates": [], "decided": [
        {"date": "2026-12-15", "text": "Council OKs the library sale, 15-0", "url": "/story/x.html"},
        {"date": "2026-09-01", "text": "An old decision", "url": "/story/y.html"}]}))
    assert run([tmp / "build.py"], cwd=tmp).returncode == 0
    c = (tmp / "docs/section/city.html").read_text()
    assert "Council OKs the library sale, 15-0" in c and "An old decision" not in c


def test_free_only_means_free_for_everyone():
    src = (ROOT / "build.py").read_text()
    ns = {"re": re}
    exec(src[src.index("def ev_free"):src.index("def ctoff")], ns)
    assert ns["ev_free"]({"price": "Free"}) and ns["ev_free"]({"title": "Free yoga"})
    assert not ns["ev_free"]({"price": "Free 12 and under; $27 adults"}) and not ns["ev_free"]({"price": "$10; kids free"})
