#!/usr/bin/env python3
"""Today's Instagram check list (Ben, Nov. 28, 2026: "rotate thirds").

Every directory business with an Instagram handle is checked every 3 days, signed out of every
Instagram account, one ordinary page load at a time:
  - the event-flyer accounts (content/ig_rotation.json "flyer") every day;
  - the rest of the directory's handles split into 3 fixed groups (sorted by handle), one group a day;
  - accounts a login wall kept the run from reaching last time come right after the flyer accounts
    (the "missed" list); the day's list is capped at "daily_cap" (80, about 45 minutes).

Usage:
  python3 scripts/ig_rotation.py [YYYY-MM-DD]            print today's list, in order
  python3 scripts/ig_rotation.py YYYY-MM-DD --stopped-after <handle>
        record that the run stopped (login wall, "Try again later", warning) after <handle>;
        everything after it on today's list becomes "missed" and goes first tomorrow
  python3 scripts/ig_rotation.py YYYY-MM-DD --finished   clear the missed list (whole list done)

The run opens each profile with the browser's navigate tool (no scripts that loop through
profiles, no pushState jumps), 20-30 seconds apart, and stops at the first login wall or warning.
"""
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CFG = ROOT / "content" / "ig_rotation.json"


def norm(h):
    return h.strip().lstrip("@").strip("/").lower()


def todays_list(day, cfg):
    flyer = [norm(h) for h in cfg["flyer"]]
    directory = json.load(open(ROOT / "content" / "directory.json"))
    handles = sorted({norm(e["instagram"]) for e in directory if e.get("instagram")} - set(flyer))
    group = day.toordinal() % 3
    rest = [h for i, h in enumerate(handles) if i % 3 == group]
    missed = [norm(h) for h in cfg.get("missed", [])]
    out = []
    for h in flyer + missed + rest:
        if h not in out:
            out.append(h)
    return out[:cfg.get("daily_cap", 80)], group, len(handles)


def main():
    args = sys.argv[1:]
    day = dt.date.fromisoformat(args[0]) if args and not args[0].startswith("--") else dt.date.today()
    cfg = json.load(open(CFG))
    lst, group, n = todays_list(day, cfg)
    if "--stopped-after" in args:
        h = norm(args[args.index("--stopped-after") + 1])
        cfg["missed"] = lst[lst.index(h) + 1:] if h in lst else lst
        cfg["last_run"] = {"date": day.isoformat(), "stopped_after": h, "missed": len(cfg["missed"])}
        json.dump(cfg, open(CFG, "w"), indent=1)
        print(f"Recorded: stopped after @{h}; {len(cfg['missed'])} account(s) go first next time.")
        return
    if "--finished" in args:
        cfg["missed"] = []
        cfg["last_run"] = {"date": day.isoformat(), "stopped_after": None, "missed": 0}
        json.dump(cfg, open(CFG, "w"), indent=1)
        print(f"Recorded: all {len(lst)} account(s) checked.")
        return
    print(f"Instagram list for {day} (signed out; group {group + 1} of 3 of {n} directory handles; "
          f"{len(cfg.get('missed', []))} carried over; about {round(len(lst) * 35 / 60)} min at 20-30 s apart):")
    for h in lst:
        print(f"https://www.instagram.com/{h}/")


if __name__ == "__main__":
    main()
