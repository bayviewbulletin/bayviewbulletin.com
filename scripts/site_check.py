"""Checks the built site in docs/ (run by GitHub Actions after every push, or locally after build.py).

Fails (exit 1) on: missing CNAME or a wrong domain in it, broken internal links or images, a story page without a photo,
an unreadable feed.xml/sitemap.xml/events.ics, and (from the Nov. 29, 2026 issue on) a story or Buzz item whose photo is a
news outlet's (Ben, Nov. 28: never re-host news outlets' photos). Warns on photos over 600 KB and on Buzz photos taken from
neighbors' Facebook posts (allowed only when the photo itself is the story).
From the Dec. 6, 2026 issue on, also fails when the newest issue has fewer than 4 news items (held items don't count)
and no "short_reason" (Ben, Dec. 5).
Usage: python3 scripts/site_check.py [docs]
"""
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import unquote, urlparse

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

print(f"Checked {len(pages)} pages.")
for w in warnings:
    print("WARNING:", w)
for e in errors:
    print("ERROR:", e)
if errors:
    sys.exit(1)
print("Site check passed.")
