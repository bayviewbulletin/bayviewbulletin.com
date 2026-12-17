"""Dec. 16, 2026 persona audit, pass 2 fixes and Ben's picks ("go with your picks"): Start here page, AI footer line,
60-second fill-in, Coming up list, guide past items, school restart dates, openings groups, weekend order, kids tags,
City Hall pin, corrections vs. updates, archive headlines and the snow-emergency tile. Runs on temporary copies."""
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


def test_evening_all_ages_shows_are_not_kids_listings():
    k = _ev_kids()
    assert k({"title": "Band night", "desc": "All ages.", "when": "7 pm"}) == ""
    assert k({"title": "Halftime show", "desc": "Free, all ages.", "when": "11 am"}) == "All ages"
    assert k({"title": "Family skate", "desc": "All ages", "when": "7 pm"}) == "Kids OK"


def _page(built_site, path):
    return (built_site[0] / "docs" / path).read_text()


def test_start_page_and_links(built_site):
    st = _page(built_site, "start.html")
    assert "New to Bay View? Start here" in st and "/explainer/common-council-and-your-alder.html" in st
    home = _page(built_site, "index.html")
    assert 'href="/start.html"' in home
    assert "help of AI tools" in home and 'href="/about.html#how"' in home
    assert 'id="how"' in _page(built_site, "about.html")


def test_story_pages_say_what_the_bulletin_is(built_site):
    s = _page(built_site, "story/2026-12-16-council-oks-llewellyn-apartments-riverwalk-money-and-kk-desi.html")
    assert 'class="aboutline"' in s and "Today&rsquo;s front page" in s


def test_coming_up_list(built_site):
    home = _page(built_site, "index.html")
    cu = home[home.index('class="comingup"'):]
    cu = cu[:cu.index("</section>")]
    assert "No MPS classes" in cu and "The Hive Wellness" in cu and "Winter break with kids" in cu


def test_guide_past_items_and_cross_links(built_site):
    g = _page(built_site, "guide/holiday-markets-and-lights.html")
    past = g[g.index("Already happened"):]
    assert "Christmas on KK" in past
    assert ">Christmas on KK</a></h3>" not in g[:g.index("Already happened")]
    assert "n-christmas-on-kk-2026.jpg" not in g
    assert "/guide/winter-break-with-kids.html" in g
    assert "/guide/winter-break-with-kids.html" in _page(built_site, "index.html")


def test_schools_restart_date_and_month_style(built_site):
    sc = _page(built_site, "schools.html")
    assert "back in class Mon. Jan. 4" in sc
    assert "May." not in sc and "June." not in sc
    assert "/guide/winter-break-with-kids.html" in sc


def test_openings_groups(built_site):
    oc = _page(built_site, "openings.html")
    heads = re.findall(r'<h2 class="kicker"[^>]*>([^<]+)</h2>', oc)
    assert heads.index("Closing soon") < heads.index("On the way")
    assert "Announced, no news in six months" in heads
    just = oc[oc.index(">Just opened<"):oc.index(">Closing soon<")]
    assert "Radish" in just and "Last checked" in just
    home = _page(built_site, "index.html")
    strip = home[home.index('class="ocstrip"'):]
    assert "<a href=" in strip[:strip.index("</ul>")].split("<li>", 1)[1]


def test_weekend_order_photo_and_address(built_site):
    wk = _page(built_site, "weekend.html")
    every = wk[wk.index("Everything this weekend"):]
    fri = every[:every.index("Sat. Dec. 19")]
    times = re.findall(r'<span class="t">([^<]+)</span>', fri)
    assert times.index("5-7 pm") < times.index("6 pm")
    assert "St.." not in wk
    blk = wk[:wk.index("Santa visits Torzala")]
    assert "vn-twisted-path.jpg" not in blk[blk.rindex("<img"):]


def test_city_hall_pin_and_no_duplicate(built_site):
    c = _page(built_site, "section/city.html")
    url = "/story/2026-12-14-city-hall-this-week"
    assert c.count(url) == 1
    pin = c[c.index('class="chw"'):]
    pin = pin[:pin.index("</a>")]
    assert "Updated" in pin and "15-0" in pin


def test_corrections_and_updates_are_apart(built_site):
    c = _page(built_site, "corrections.html")
    assert ">Updates<" in c
    upd = c[c.index(">Updates<"):]
    assert "files 15-0" in upd and "Dec. 15" in upd


def test_archive_lists_headlines(built_site):
    a = _page(built_site, "archive.html")
    assert "Council OKs Llewellyn apartments" in a


def test_rendering_caption_says_image(built_site):
    s = _page(built_site, "story/2026-12-16-inside-the-hive-two-big-saunas-cold-plunges-and-a-jan-2-open.html")
    assert "Image: " in s


def test_snow_emergency_tile(tmp_path):
    shutil.copy(ROOT / "build.py", tmp_path / "build.py")
    for d in ("scripts", "content", "static"):
        shutil.copytree(ROOT / d, tmp_path / d, ignore=shutil.ignore_patterns("__pycache__"))
    f = tmp_path / "content/issues/2026-12-16.json"
    d = json.loads(f.read_text())
    d["utilities"]["snow_emergency"] = {"status": "declared", "text": "Park on the even side by 10 p.m.", "as_of": "5:10 a.m."}
    f.write_text(json.dumps(d, indent=1, ensure_ascii=False))
    r = run([tmp_path / "build.py"], cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    home = (tmp_path / "docs/index.html").read_text()
    assert "Snow emergency declared" in home and "Park on the even side by 10 p.m." in home


def test_stylesheet_address_changes_with_the_styles(built_site):
    """Pass 3: the stylesheet link carries a hash of the CSS, so a cached copy never hides new sections' styles."""
    import hashlib
    html = _page(built_site, "start.html")
    m = re.search(r'href="/assets/v2\.css\?v=([0-9a-f]{8})"', html)
    assert m, "stylesheet link has no version"
    css = (built_site[0] / "docs/assets/v2.css").read_text()
    assert hashlib.sha1(css.encode()).hexdigest()[:8] == m.group(1)
    assert ".startgrid{" in css


def test_pass3_homepage_weekend_line_order_and_updated_time(built_site):
    """Pass 3: weekend chips in time order, a weekend-with-kids line in 60 seconds (Wed-Fri), a real update time,
    and the desktop bookmark hint is text, not a link to About."""
    home = _page(built_site, "index.html")
    brief = home[home.index("Bay View in 60 seconds"):home.index("</section>", home.index("Bay View in 60 seconds"))]
    assert "This weekend with kids:" in brief
    wk = home[home.index("Coming up this weekend"):]
    wk = wk[:wk.index("</section>")]
    times = re.findall(r'<span class="d">([^<]+)</span><span class="t">([^<]+)</span>', wk)
    fri = [t for dd, t in times if dd.startswith("Fri")]
    assert fri and fri[0].startswith("5")
    assert 'href="/about.html#home-screen">Bookmark' not in home
    snow = next((built_site[0] / "docs/story").glob("2026-12-16-the-season-s-first*.html")).read_text()
    upd = json.loads((built_site[0] / "content/issues/2026-12-16.json").read_text())["updated_at"]
    assert f"Updated {upd}" in snow


def test_pass3_catch_up_after_a_missed_day(built_site):
    """Pass 3: Dec. 15 had no edition, so the Dec. 16 homepage says so and links the Dec. 14 edition."""
    home = _page(built_site, "index.html")
    assert "Since our last edition" in home and 'href="/issues/2026-12-14.html"' in home
    assert "There was no edition on" in home


def test_pass3_openings_strip_marks_new_or_says_no_changes(built_site):
    home = _page(built_site, "index.html")
    strip = home[home.index('class="ocstrip"'):]
    strip = strip[:strip.index("</section>")]
    assert 'class="newtag"' in strip or "no changes since" in strip


def test_pass3_later_in_the_day_script_and_chip_end_times(built_site):
    home = _page(built_site, "index.html")
    assert "From this morning" in home and "America/Chicago" in home
    assert 'class="chip" data-end="' in home


def test_pass3_events_page_shows_active_filters(built_site):
    ev = _page(built_site, "events.html")
    assert 'id="evstat"' in ev and "Showing: " in ev


def test_pass3_weekend_page_points_to_the_kids_guide(built_site):
    wk = _page(built_site, "weekend.html")
    assert 'class="guidetease" href="/guide/winter-break-with-kids.html"' in wk


def test_pass3_content_fixes(built_site):
    guide = _page(built_site, "guide/holiday-markets-and-lights.html")
    assert "Santa still to come" in guide and "Torzala" in guide
    hive = _page(built_site, "story/2026-12-16-inside-the-hive-two-big-saunas-cold-plunges-and-a-jan-2-open.html")
    assert 'href="https://hivemke.com/"' in hive
    snow = next((built_site[0] / "docs/story").glob("2026-12-16-the-season-s-first*.html")).read_text()
    assert "24 hours" in snow and "https://city.milwaukee.gov/Snow" in snow
    home = _page(built_site, "index.html")
    assert "No snow emergency as of" in home
    council = _page(built_site, "story/2026-12-16-council-oks-llewellyn-apartments-riverwalk-money-and-kk-desi.html")
    assert "All five Bay View items" in council and "without a no vote" not in council



def test_pass4_safety_page_has_who_to_call_box(built_site):
    c = _page(built_site, "section/safety.html")
    assert 'class="sbox"' in c and "Who to call" in c
    assert "414-933-4444" in c and "3006 S. 27th St." in c
    assert "District-6" in c and "The newest safety story here is from" in c


def test_pass4_events_page_kids_pointer_and_no_family_button(built_site):
    c = _page(built_site, "events.html")
    assert 'id="evkg"' in c and "/guide/" in c
    assert 'data-k="Family"' not in c
    assert "data-end=" in c
    assert "TODAY" not in c


def test_pass4_story_links_are_styled_and_hive_links_tracker(built_site):
    docs = built_site[0] / "docs"
    css = "".join(p.read_text() for p in (docs / "assets").glob("*.css"))
    assert ".morelinks a{" in css
    hive = next((docs / "story").glob("2026-12-16-inside-the-hive*.html")).read_text()
    assert 'href="/openings.html"' in hive


def test_pass4_weather_tile_and_alder_explainer(built_site):
    home = _page(built_site, "index.html")
    assert " wx" in home
    alder = _page(built_site, "explainer/common-council-and-your-alder.html")
    assert "/story/2026-12-16-council-overrides-mayor-s-veto-on-last-pandemic-relief-money.html" in alder
    assert "wtmj.com/news/2026/12/15" not in alder


def test_pass5_home_basics_line_and_start_tiles(built_site):
    home = _page(built_site, "index.html")
    i = home.index('class="basics"')
    assert i < home.index('class="brief')
    assert 'href="/section/safety.html">Who to call' in home[i:i + 600]
    assert "GarbageRecyclingSchedules" in home[i:i + 600]
    start = _page(built_site, "start.html")
    assert 'href="/section/safety.html"' in start and "GarbageRecyclingSchedules" in start


def test_pass5_archive_quiet_days_show_headlines_not_greetings(built_site):
    arch = _page(built_site, "archive.html")
    row = arch[arch.index("/issues/2026-11-28.html"):]
    row = row[:row.index("</a>")]
    assert "Spotlight:" in row and "Good morning" not in row


def test_pass5_buzz_link_label_matches_destination(built_site):
    buzz = _page(built_site, "buzz.html")
    assert "visit their site →" in buzz


def test_pass5_events_and_weather_scripts(built_site):
    ev = _page(built_site, "events.html")
    assert "insertBefore(x,l.nextSibling)" in ev
    home = _page(built_site, "index.html")
    assert "tonight|overnight" in home


def test_pass6_safety_box_meeting_and_status(built_site):
    s = _page(built_site, "section/safety.html")
    assert "first Tuesday of the month" not in s
    assert ("MKE Urban Stables" in s) or ("meeting calendar" in s)


def test_pass6_buzz_page_link_label_and_story_sitetag(built_site):
    b = _page(built_site, "buzz.html")
    assert "facebook.com/torzalabrewing" not in b or "visit their page" in b
    st = _page(built_site, "story/2026-12-16-inside-the-hive-two-big-saunas-cold-plunges-and-a-jan-2-open.html")
    assert 'class="sitetag"' in st and "Links for this story" in st and "More about Inside The Hive" not in st


def test_pass6_start_basics_first_and_weekend_kids_anchor(built_site):
    st = _page(built_site, "start.html")
    assert st.index("Safety and who to call") < st.index("This weekend")
    assert 'id="kids"' in _page(built_site, "weekend.html")
    assert "With kids this weekend" in _page(built_site, "index.html")


def test_pass6_old_edition_and_openings_and_guides(built_site):
    assert "Not rechecked yet" in _page(built_site, "openings.html")
    g = _page(built_site, "guide/winter-break-with-kids.html")
    assert "under 7 need an adult" in g and 'href="/events.html#kids"' in g
    assert "Read it &rarr;" in _page(built_site, "story/2026-12-14-city-hall-this-week-tuesday-s-final-council-votes-on-kk-llew.html")


def test_pass7_gap_note_wraps_and_ticker_copy_unfocusable(built_site):
    home = _page(built_site, "index.html")
    assert 'class="upd">No edition' not in home
    assert 'class="gapnote">No edition' in home
    assert 'aria-hidden="true"><a tabindex="-1"' in home


def test_pass7_kids_pointer_old_edition_and_explainer(built_site):
    ev = _page(built_site, "events.html")
    assert 'class="kgf">Free for kids' in ev
    assert "With kids this weekend" not in _page(built_site, "issues/2026-12-14.html")
    ex = _page(built_site, "explainer/common-council-and-your-alder.html")
    assert "7 working days" in ex and "CH4.pdf" in ex


def test_pass8_halftime_show_not_a_kids_pick(built_site):
    wk = _page(built_site, "weekend.html")
    kids = wk.split('id="kids"', 1)[1].split("</div></div>", 1)[0] if 'id="kids"' in wk else ""
    assert "Halftime Show" not in kids
    assert "This weekend with kids" not in _page(built_site, "index.html") or "Halftime" not in _page(built_site, "index.html").split("This weekend with kids", 1)[1].split("</a>", 1)[0]


def test_pass8_kids_line_names_free_guide_item(built_site):
    # Dec. 16, 2026 (persona pass 8): the free swim from the winter break guide can take the third spot in the kids line.
    html = _page(built_site, "index.html")
    if "This weekend with kids:" in html:
        assert "open swim at Bay View High School" in html
