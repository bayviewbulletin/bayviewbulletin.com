#!/usr/bin/env python3
"""Flag stories, Buzz items and events in an issue that repeat earlier days.

Usage: python3 scripts/check_repeats.py [YYYY-MM-DD]   (default: newest issue)

Checks the issue against every earlier issue for:
  - stories and Buzz items with the same source_url or a similar title/body
  - duplicate events inside the issue (same day and similar title or same link)
  - (Dec. 16, 2026) a business in today's headline that already led a story in the last 7 days, unless the story
    has "repeat_ok" (what's new) or shares a "thread" with the earlier one
Exits 1 when anything is found, so the daily run can fix it before publishing.
Spotlights are skipped (they are checked against content/spotlights.json).
"""
import glob
import json
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
files = sorted(glob.glob(str(ROOT / "content/issues/*.json")))
target = next((f for f in files if sys.argv[1:] and sys.argv[1] in f), files[-1])
earlier = [f for f in files if f < target]


def items(d):
    out = []
    for b in d.get("buzz", []):
        out.append(("buzz", b["headline"], b.get("source_url", ""), b.get("body", ""), set()))
    for s, its in d.get("sections", {}).items():
        if s == "spotlight":
            continue
        for i in its:
            th = i.get("thread") or []
            out.append((s, i["title"], i.get("source_url", ""), i.get("body", ""), {th} if isinstance(th, str) else set(th)))
    return out


def words(t):
    return set(re.findall(r"[a-z]{5,}", t.lower()))


today = json.load(open(target))
mine = items(today)
problems = []
for f in earlier:
    for k, t, u, b, th in items(json.load(open(f))):
        for k2, t2, u2, b2, th2 in mine:
            same_url = bool(u) and u == u2
            ratio = SequenceMatcher(None, t.lower(), t2.lower()).ratio()
            overlap = len(words(b) & words(b2)) / max(1, min(len(words(b)), len(words(b2))))
            # Dec. 16, 2026: a follow-up in the same "thread" (e.g. a vote result after its preview) shares much of its
            # background with earlier steps, so body overlap alone doesn't flag it; the same link or headline still does.
            if same_url or ratio > 0.6 or (overlap > 0.45 and not (th & th2)):
                problems.append(f"REPEAT {k2}: '{t2}'\n    ran {Path(f).stem} ({k}): '{t}'"
                                f"  [same link: {same_url}, title {ratio:.2f}, body overlap {overlap:.2f}]")

ev = today.get("events", [])
for i, a in enumerate(ev):
    for b in ev[i + 1:]:
        if a["day"].replace("Today, ", "") != b["day"].replace("Today, ", ""):
            continue
        same_place = a.get("where", "").split(",")[0] == b.get("where", "").split(",")[0]
        if a.get("link") and a.get("link") == b.get("link") or \
                same_place and SequenceMatcher(None, a["title"].lower(), b["title"].lower()).ratio() > 0.6:
            problems.append(f"DUPLICATE EVENT {a['day']}: '{a['title']}' / '{b['title']}'")

# Dec. 16, 2026 (persona audit, Ben: "Do all 8"): the same business shouldn't lead a story again within 7 days
# (The Hive was in the Dec. 11 roundup and then in four places on Dec. 16). A business "leads" a story when its name is
# in the headline. Businesses are the directory (minus schools, churches and other institutions), the openings tracker
# and past spotlights. Stories that share a "thread" are follow-ups and don't count. When there's real news, set
# "repeat_ok" on the story with what's new, and this check lets it through.
import datetime as _dt
SKIP_TYPES = {"School", "Church", "Library", "Community center", "Nonprofit", "Credit union", "Law office", "Real estate", "Counseling",
              "Adult day care", "Dentist", "Chiropractor", "Veterinarian", "Physical & occupational therapy"}
COMMON = set("""aerial afterglow backyard badger bay beer beyond black bleeding blue bravo breathe brewing cafe café canteen cedar chase china
chiropractic classic club coffee community company component copper country crafty cream delaware dynamic east family finishing
front golden good green gyros happy harbor himalayan holiday house howell humboldt hungry integrative jones kinnickinnic ladies lake
lakeview landmark lincoln linear little milwaukee minnesota mother neutral new newport north oklahoma old pizza port potter quick red
restaurant royal russell shape small social solemn solid south still stone straight strange sugar sushi the three trailer twisted
view wander west wheel while white wiggle wisconsin""".split())


def _biz_keys():
    names = set()
    try:
        names |= {b["name"] for b in json.load(open(ROOT / "content/directory.json")) if b.get("type") not in SKIP_TYPES}
    except Exception:  # noqa: BLE001
        pass
    try:
        names |= {o["name"] for o in json.load(open(ROOT / "content/openings.json"))}
    except Exception:  # noqa: BLE001
        pass
    for f in files:
        for sp in json.load(open(f)).get("sections", {}).get("spotlight", []):
            names.add(re.sub(r"^Spotlight:\s*", "", sp["title"]))
    keys = {}
    for n in names:
        core = re.sub(r"\(.*?\)", "", n).strip()
        the = re.match(r"the\s+(\S+)", core, re.I)
        core = re.sub(r"^the\s+", "", core, flags=re.I)
        core = re.sub(r"\s+(taproom|bay view|mke|milwaukee)$", "", core, flags=re.I).strip()
        ks = {core.lower()} if len(core) >= 4 and core.lower() not in COMMON else set()
        first = re.sub(r"[^\w'’]", "", core.split()[0]) if core.split() else ""
        if len(first) >= 5 and first.lower() not in COMMON and first[0].isupper():
            ks.add(first.lower())
        if the and len(the.group(1)) >= 3:
            ks.add("the " + re.sub(r"[^\w'’]", "", the.group(1)).lower())
        for k in ks:
            keys.setdefault(k, n)
    return keys


def _threads(s):
    t = s.get("thread") or []
    return {t} if isinstance(t, str) else set(t)


BIZ = _biz_keys()


def _biz_in(title):
    t = re.sub(r"^Spotlight:\s*", "", title).lower()
    return {BIZ[k] for k in BIZ if re.search(r"(?<!\w)" + re.escape(k) + r"(?!\w)", t)}


_tday = _dt.date.fromisoformat(Path(target).stem)
for _sec, _its in today.get("sections", {}).items():
    for _s in _its:
        if _s.get("hold") or _s.get("repeat_ok"):
            continue
        _mine = _biz_in(_s["title"])
        if not _mine:
            continue
        for f in earlier:
            if (_tday - _dt.date.fromisoformat(Path(f).stem)).days > 7:
                continue
            for _s2 in (x for v in json.load(open(f)).get("sections", {}).values() for x in v):
                if _s2.get("hold") or (_threads(_s) & _threads(_s2)):
                    continue
                _both = _mine & _biz_in(_s2["title"])
                if _both:
                    problems.append(f"REPEAT BUSINESS {_sec}: '{_s['title']}'\n    {', '.join(sorted(_both))} also led '{_s2['title']}' on {Path(f).stem}."
                                    " Drop it, or if there's real news set \"repeat_ok\" on the story saying what's new")

print(f"Checked {Path(target).stem} against {len(earlier)} earlier issue(s).")
print("\n".join(problems) if problems else "No repeats found.")
sys.exit(1 if problems else 0)
