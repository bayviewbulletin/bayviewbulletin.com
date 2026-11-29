#!/usr/bin/env python3
"""Which directory businesses' Facebook pages show up in Ben's Feeds > Pages view (Ben, Nov. 29, 2026).

The daily run records the page names it sees in the Pages feed each morning. After 14 days of
records, `report` lists directory businesses with a Facebook page that never showed up: most likely
Ben doesn't follow them (or they've stopped posting), so they go under "Facebook pages to follow
(optional)" in the finish message for Ben to follow himself. The run never follows anything.

Usage:
  python3 scripts/fb_feed.py record YYYY-MM-DD "<Page name>" ["<Page name>" ...]
  python3 scripts/fb_feed.py report [YYYY-MM-DD]     (only meaningful once 14 days are recorded)
"""
import datetime as dt
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "content" / "fb_feed_seen.json"


def norm(s):
    s = s.lower().replace("&", " and ").replace("’", "'")
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\b(the|llc|inc|co|mke|milwaukee|bay view)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def load():
    if LOG.exists():
        return json.load(open(LOG))
    return {"_about": __doc__.strip().splitlines()[0], "since": None, "days": [], "pages": {}}


def seen(entry, pages):
    names = {norm(entry["name"])}
    if entry.get("facebook"):
        names.add(norm(entry["facebook"].split("/")[-1].replace("-", " ")))
    for p in pages:
        for n in names:
            if n and (n in p or p in n):
                return True
    return False


def main():
    a = sys.argv[1:]
    log = load()
    if a and a[0] == "record":
        day, names = a[1], a[2:]
        log["since"] = log["since"] or day
        if day not in log["days"]:
            log["days"].append(day)
        for n in names:
            log["pages"][norm(n)] = {"name": n, "last_seen": day}
        json.dump(log, open(LOG, "w"), indent=1, ensure_ascii=False)
        print(f"Recorded {len(names)} page name(s) for {day}; {len(log['days'])} day(s) logged since {log['since']}.")
        return
    if a and a[0] == "report":
        directory = json.load(open(ROOT / "content" / "directory.json"))
        pages = list(log["pages"].keys())
        missing = [e for e in directory if e.get("facebook") and not seen(e, pages)]
        if len(log["days"]) < 14:
            print(f"Only {len(log['days'])} day(s) logged; wait for 14 before listing pages to follow.")
        print(f"{len(missing)} directory Facebook pages not seen in the Pages feed since {log['since']}:")
        for e in missing:
            fb = e["facebook"]
            url = fb if fb.startswith("http") else f"https://www.facebook.com/{fb}"
            print(f"  {e['name']}: {url}")
        return
    print(__doc__)


if __name__ == "__main__":
    main()
