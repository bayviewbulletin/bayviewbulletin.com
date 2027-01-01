"""Checks the built site in docs/ (run by GitHub Actions after every push, or locally after build.py).

Fails (exit 1) on: missing CNAME or a wrong domain in it, broken internal links or images, a story page without a photo,
raw link code such as "[label](/story/...)" showing on any page (Jan. 1, 2027),
an unreadable feed.xml/sitemap.xml/events.ics, and (from the Nov. 29, 2026 issue on) a story or Buzz item whose photo is a
news outlet's (Ben, Nov. 28: never re-host news outlets' photos). Warns on photos over 600 KB and on Buzz photos taken from
neighbors' Facebook posts (allowed only when the photo itself is the story).
From the Dec. 6, 2026 issue on, also fails when the newest issue has fewer than 4 news items (held items don't count)
and no "short_reason" (Ben, Dec. 5).
Dec. 7, 2026 (Ben): fails when today's issue is checked before 5:40 a.m. Central (the morning sweep runs 4:40-5:40;
publishing earlier made thin editions) unless the day file has "early_reason"; warns after 6:15 a.m. on a Sunday when
no Reel is queued for that day (or recorded as skipped).
Dec. 16, 2026 (persona audit): warns when a story's "vote_on" date has passed and no later story in its "thread" ran
(unless the newest day file lists the thread in "results_pending").
Jan. 1, 2027 (January audit, Ben: "Fix everything, please"), newest issue only: warns when the lead is a weekly recap, when
an open item in content/civic.json is past its "recheck" date, when a Thursday-Sunday issue has fewer than 3 kids listings
for the weekend, when weekend listings don't say what they cost, and when a story links an explainer last updated before it.
Set SITE_CHECK_NOW (ISO, Central) to test the time checks.
Usage: python3 scripts/site_check.py [docs]
"""
import datetime as dt
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import unquote, urlparse
from zoneinfo import ZoneInfo

D = Path(sys.argv[1] if len(sys.argv) > 1 else "docs")
errors, warnings = [], []

if not (D / "CNAME").exists() or (D / "CNAME").read_text().strip() != "bayviewbulletin.com":
    errors.append("docs/CNAME missing or not exactly bayviewbulletin.com")
for f in ("feed.xml", "sitemap.xml"):
    try:
        ET.parse(D / f)
    except Exception as ex:  # noqa: BLE001
        errors.append(f"{f}: {ex}")
ics = D / "events.ics"
if not ics.exists() or not ics.read_text().startswith("BEGIN:VCALENDAR"):
    errors.append("events.ics missing or malformed")

pages = list(D.rglob("*.html"))
missing = {}
for p in pages:
    h = p.read_text(errors="ignore")
    for attr, url in re.findall(r'\b(href|src)="(/[^"#]*)', h):
        if url.startswith("//"):
            continue
        path = unquote(urlparse(url).path)
        t = D / path.lstrip("/")
        if path.endswith("/"):
            t = t / "index.html"
        if not t.exists():
            missing.setdefault(path, set()).add(str(p.relative_to(D)))
    # Jan. 1, 2027: a link that didn't render prints as "[label](/story/...)". Readers saw that in six stories, so it fails the check.
    _text = re.sub(r"<script\b.*?</script>|<style\b.*?</style>", "", h, flags=re.S)
    _raw = re.search(r"[^<>\n]{0,60}\]\((?:https?:|/|#|mailto:)[^<>\n]{0,60}", _text)
    if _raw:
        errors.append(f"raw link code shows on {p.relative_to(D)}: ...{_raw.group(0).strip()}...")
    if p.parent.name == "story" and "<figure>" not in h:
        errors.append(f"story without a photo: {p.relative_to(D)}")
for path, where in sorted(missing.items()):
    errors.append(f"broken internal link {path} (on {len(where)} page(s), e.g. {sorted(where)[0]})")
for img in (D / "photos").glob("*.jpg"):
    if img.stat().st_size > 600_000:
        warnings.append(f"large photo {img.name}: {img.stat().st_size // 1000} KB")

# Ben, Nov. 28, 2026 (legal review): never re-host a news outlet's photo; neighbors' Facebook photos only when the photo is the story.
NEWS_OUTLETS = re.compile(r"urban milwaukee|onmilwaukee|milwaukee record|journal sentinel|jsonline|\bnns\b|neighborhood news service|spectrum news|"
                          r"fox ?6|tmj ?4|wtmj|wisn|cbs ?58|wuwm|\bwpr\b|wisconsin public radio|shepherd express|milwaukee magazine|biztimes|"
                          r"business journal|daily reporter|associated press|\bap photo|getty|reuters", re.I)
ROOT = D.resolve().parent
for f in sorted((ROOT / "content/issues").glob("*.json")):
    if f.stem < "2026-11-29":
        continue
    day = json.loads(f.read_text())
    items = [("story", s) for v in (day.get("sections") or {}).values() for s in (v or [])] + [("buzz", b) for b in day.get("buzz") or []]
    for kind, x in items:
        if x.get("hold"):
            continue
        name = x.get("title") or x.get("headline") or "?"
        for img in [x.get("image") or {}] + list(x.get("gallery") or []):
            cr = img.get("credit", "")
            if NEWS_OUTLETS.search(cr) and not re.search(r"wikimedia|cc by|cc0|public domain", cr, re.I):
                errors.append(f"{f.stem} {kind} '{name}': photo credited to a news outlet ({cr}); use the business's, agency's, Wikimedia or the editor's photo instead")
        if kind == "buzz" and re.search(r"\(facebook\)|via bay view town hall|via bay view events", (x.get("image") or {}).get("credit", ""), re.I):
            warnings.append(f"{f.stem} buzz '{name}': photo from a neighbor's Facebook post; keep it only if the photo itself is the story")

# Dec. 2, 2026 audit: the newest issue's lead photo should be sharp on desktop (shown about 700-1000 px wide).
_issues = sorted((ROOT / "content/issues").glob("*.json"))
if _issues:
    _d = json.loads(_issues[-1].read_text())
    _src = ((_d.get("lead_image") or {}).get("src") or "")
    _f = ROOT / "static" / _src.lstrip("/") if _src.startswith("/photos/") else None
    if _f and _f.exists():
        try:
            from PIL import Image
            _w = Image.open(_f).width
            if _w < 1000:
                warnings.append(f"{_issues[-1].stem} lead photo {_src} is only {_w} px wide; look for a sharper one (1000+ px)")
        except Exception:  # noqa: BLE001
            pass
    # Dec. 3, 2026 (Ben): headlines over 80 characters run 4-5 lines on a phone; shorten them (aim for 70 or less).
    for _sec, _items in (_d.get("sections") or {}).items():
        for _it in _items or []:
            _t = (_it.get("title") or "") if isinstance(_it, dict) else ""
            if len(_t) > 80 and not _it.get("hold"):
                warnings.append(f"{_issues[-1].stem} {_sec} headline is {len(_t)} characters (over 80; aim for 70 or less): {_t}")

    # Dec. 16, 2026 (persona audit): the same event listed twice under different titles (same day, start time and place),
    # e.g. "Class: The Folkloric Devil" and "Folkloric Devil class at Strange Scene". Keep the better listing, drop the other.
    _slots = {}
    for _ev in _d.get("events") or []:
        _k = (_ev.get("day", ""), (_ev.get("when") or "").strip().lower(), (_ev.get("where") or "").split(",")[0].strip().lower())
        if _k[1] and _k[1] != "all day" and _k[2]:
            _slots.setdefault(_k, []).append(_ev.get("title", ""))
    for (_dy, _wh, _pl), _ts in _slots.items():
        if len(_ts) > 1:
            warnings.append(f"{_issues[-1].stem} events: {len(_ts)} listings at {_pl} on {_dy}, {_wh}; is it one event listed twice? " + " / ".join(_ts))

    # Dec. 16, 2026 (persona audit, Ben: "Do all 8"): results after previews. A story that previews a vote or hearing
    # sets "vote_on" (the date) and "thread". Once that date has passed (up to 14 days back), some later issue needs a
    # story in the same thread reporting the result. Until one runs, the newest day file can list the thread in
    # "results_pending" with why (e.g. the city hasn't posted results); then this is only noted.
    _last = dt.date.fromisoformat(_issues[-1].stem) if re.fullmatch(r"\d{4}-\d\d-\d\d", _issues[-1].stem) else None
    if _last:
        _all = []
        for _f in _issues:
            try:
                _dd = json.loads(_f.read_text())
            except Exception:  # noqa: BLE001
                continue
            for _items in (_dd.get("sections") or {}).values():
                for _it in _items or []:
                    if isinstance(_it, dict) and not _it.get("hold"):
                        _th = _it.get("thread") or []
                        _all.append((_f.stem, _it, [_th] if isinstance(_th, str) else list(_th)))
        _pending = _d.get("results_pending") or {}
        _warned = set()
        for _stem, _it, _ths in _all:
            _v = _it.get("vote_on")
            if not _v:
                continue
            try:
                _vd = dt.date.fromisoformat(_v)
            except ValueError:
                warnings.append(f"{_stem} '{_it.get('title')}': vote_on {_v!r} isn't a date (YYYY-MM-DD)")
                continue
            if not (_vd < _last and (_last - _vd).days <= 14):
                continue
            if not _ths:
                warnings.append(f"{_stem} '{_it.get('title')}' previews a {_v} vote but has no \"thread\", so its result can't be linked")
                continue
            for _t in _ths:
                if (_t, _v) in _warned:
                    continue
                if any(_t in _o_ths and _o_stem > _v for _o_stem, _o_it, _o_ths in _all):
                    continue
                _warned.add((_t, _v))
                if _t in _pending:
                    warnings.append(f"result still to report: thread '{_t}' (vote {_v}); results_pending: {str(_pending[_t]).strip()}")
                else:
                    warnings.append(f"no result story yet for thread '{_t}': '{_it.get('title')}' ({_stem}) previewed a {_v} vote. "
                                    f"Report the result in today's issue with \"thread\": \"{_t}\", or add \"results_pending\": "
                                    f"{{\"{_t}\": \"why\"}} to the day file")

    # Jan. 1, 2027 (January audit, Ben: "Fix everything, please"). All of these are warnings: the edition still publishes.
    def _load(name, default):
        try:
            return json.loads((ROOT / "content" / name).read_text())
        except Exception:  # noqa: BLE001
            return default
    if _last and _issues[-1].stem >= "2027-01-01":
        _stories = [_it for _items in (_d.get("sections") or {}).values() for _it in (_items or []) if isinstance(_it, dict) and not _it.get("hold")]
        # Item 2: a recap never leads. build.py picks the next story on its own; the day file should name it too.
        _lt = (_d.get("lead") or {}).get("title")
        if any(_it.get("title") == _lt and (_it.get("weekly") or _it.get("recap") or re.search(r"roundup|recap", _it.get("tag") or "", re.I)) for _it in _stories):
            warnings.append(f"{_issues[-1].stem} lead '{_lt}' is a weekly recap; the site led with a newer story instead. Name the day's newest story as the lead")
        # Item 5: votes and plans we previewed keep a dated status line until they're decided.
        for _u, _c in (_load("civic.json", {}).get("status") or {}).items():
            if _c.get("state") == "open" and _c.get("recheck") and _c["recheck"] <= _last.isoformat():
                warnings.append(f"civic status '{_c.get('name')}' was due a recheck {_c['recheck']} (content/civic.json {_u}): look up where it stands, then update text, as_of and recheck")
        # Item 3: the weekend, as readers see it on the Events page (day-file events plus content/family_outings.json).
        if _last.weekday() >= 3 and (D / "events.html").exists():
            _rows = re.findall(r'<div class="ev[^>]*>', (D / "events.html").read_text())
            _kids = [_r for _r in _rows if 'data-kids="1"' in _r and re.search(r'data-when="[^"]*\bweekend\b', _r)]
            if len(_kids) < (3 if _last.weekday() < 6 else 1):
                warnings.append(f"only {len(_kids)} kids listings left for this weekend; add dated ones to content/family_outings.json (museums, zoo, rinks, libraries nearby)")
        _noprice = [_e["title"] for _e in _d.get("events") or [] if re.search(r"Fri|Sat|Sun", _e.get("day", "")) and not _e.get("price")
                    and not re.search(r"\$\s?\d|\bfree\b|no cover|donation|sliding scale|included", f"{_e.get('title', '')} {_e.get('desc', '')}", re.I)]
        if _noprice:
            warnings.append(f"{len(_noprice)} weekend listing(s) with no price: set \"price\" (\"$12\", \"Free\" or \"not posted\") on " + "; ".join(_noprice[:8]))
        # Item 4: when a story changes what an explainer says, the explainer changes the same day.
        _ex = {_x["slug"]: _x for _x in _load("explainers.json", [])}
        for _it in _stories:
            _x = _ex.get(_it.get("explainer") or "")
            if _x and (_x.get("updated") or "") < _issues[-1].stem:
                warnings.append(f"'{_it.get('title')}' links the explainer '{_x['slug']}', last updated {_x.get('updated')}: check it still holds, then set \"updated\" (and add a line to \"updates\" if something changed)")

    # Dec. 5, 2026 (Ben): at least 4 Bay View news items a day (the spotlight counts; held items don't). The daily run
    # fills a short day with From the records, On the agenda, By the numbers or (Fridays) New on KK before the push.
    # If nothing checks out, it sets "short_reason" in the day file (why, and what was tried); then this is only a warning.
    if _issues[-1].stem >= "2026-12-06":
        _n = sum(1 for _items in (_d.get("sections") or {}).values() for _it in (_items or [])
                 if isinstance(_it, dict) and not _it.get("hold"))
        if _n < 4:
            _msg = f"{_issues[-1].stem} has {_n} news items (minimum 4)"
            if (_d.get("short_reason") or "").strip():
                warnings.append(f"{_msg}; short_reason: {_d['short_reason'].strip()}")
            else:
                errors.append(f"{_msg}: add a From the records, On the agenda, By the numbers or (Fridays) New on KK item, "
                              "or, if nothing checks out, set \"short_reason\" in the day file")

    # Dec. 7, 2026 (Ben: "Hold publish to 5:40"): the morning run pushed today's edition at 4:50 on Dec. 6 and 7, before
    # its 4:40-5:40 sweep, and the editions were thin. Today's issue can't pass before 5:40 a.m. Central unless the day
    # file says why in "early_reason" (e.g. a snow emergency people must see, or Ben's computer was unreachable).
    _ct = ZoneInfo("America/Chicago")
    _now = (dt.datetime.fromisoformat(os.environ["SITE_CHECK_NOW"]).replace(tzinfo=_ct)
            if os.environ.get("SITE_CHECK_NOW") else dt.datetime.now(_ct))
    _stem = _issues[-1].stem
    if _stem == _now.date().isoformat() and (_now.hour, _now.minute) < (5, 40):
        if (_d.get("early_reason") or "").strip():
            warnings.append(f"{_stem} checked at {_now:%H:%M}, before 5:40; early_reason: {_d['early_reason'].strip()}")
        else:
            errors.append(f"{_stem} checked at {_now:%H:%M} Central: today's edition publishes after the 4:40-5:40 sweep. "
                          "Keep sweeping (Buzz, Pages feed, Town Hall, X, Reddit, news) and push after 5:40, or set "
                          "\"early_reason\" in the day file if it truly can't wait")

    # Dec. 7, 2026 (Ben): the first Sunday Reel (Dec. 6) was never queued. After the run's social step (6:15) on a Sunday,
    # warn when content/social_queue.json has no "<date>-reel" entry (queued, published or skipped with a reason).
    try:
        _sched = json.loads((ROOT / "content/social_schedule.json").read_text())
        _q = json.loads((ROOT / "content/social_queue.json").read_text())
    except Exception:  # noqa: BLE001
        _sched, _q = {}, []
    _day = dt.date.fromisoformat(_stem) if re.fullmatch(r"\d{4}-\d\d-\d\d", _stem) else None
    if (_day and _day.weekday() == 6 and _now.date() == _day and (_now.hour, _now.minute) >= (6, 15)
            and _sched.get("weekly", {}).get("sunday", {}).get("how") == "queue for that time"
            and not any(x.get("id") == f"{_stem}-reel" for x in _q)):
        warnings.append(f"{_stem} is a Sunday and no Reel is queued: build it (scripts/social_reel.py {_stem}) and queue it "
                        f"(scripts/social_queue.py --reel review/social/{_stem}-reel {_stem}T18:00), or record why with "
                        f"scripts/social_queue.py --skip-reel {_stem} \"<reason>\"")

print(f"Checked {len(pages)} pages.")
for w in warnings:
    print("WARNING:", w)
for e in errors:
    print("ERROR:", e)
if errors:
    sys.exit(1)
print("Site check passed.")
