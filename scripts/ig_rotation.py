#!/usr/bin/env python3
"""Today's Instagram check list (Ben, Nov. 28, 2026: "rotate thirds").

Every directory business with an Instagram handle is checked every 3 days, signed out of every
Instagram account, one ordinary page load at a time:
  - the event-flyer accounts (content/ig_rotation.json "flyer") every day;
  - frequent posters every day (Ben, Nov. 28): any account whose last visit counted 3+ posts in the
    previous 7 days ("activity" in content/ig_rotation.json, re-measured on every visit, so an account
    that slows down drops back into the rotation on its own);
  - the rest of the directory's handles split into 3 fixed groups (sorted by handle), one group a day;
  - accounts a login wall kept the run from reaching last time come right after the flyer accounts
    (the "missed" list); the day's list is capped at "daily_cap" (80, about 45 minutes).

Usage:
  python3 scripts/ig_rotation.py [YYYY-MM-DD]            print today's list, in order
  python3 scripts/ig_rotation.py YYYY-MM-DD --stopped-after <handle>
        record that the run stopped (login wall, "Try again later", warning) after <handle>;
        everything after it on today's list becomes "missed" and goes first tomorrow
  python3 scripts/ig_rotation.py YYYY-MM-DD --finished   clear the missed list (whole list done)
  python3 scripts/ig_rotation.py YYYY-MM-DD --record <handle> <posts_in_last_7_days> [<handle> <n> ...]
        save each opened profile's post count (count posts dated in the 7 days before the visit,
        from the shortcodes on the profile grid; pinned posts count only if they are that recent)
  python3 scripts/ig_rotation.py YYYY-MM-DD --count <shortcode> [<shortcode> ...]
        print how many of those posts fall in the 7 days before the date, then each post's date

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


def shortcode_date(code):
    """Post date from an Instagram shortcode (first 11 chars, base64url -> id; id >> 23 = ms since 2011 epoch)."""
    alpha = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
    n = 0
    for ch in code[:11]:
        n = n * 64 + alpha.index(ch)
    return dt.datetime.utcfromtimestamp(((n >> 23) + 1314220021721) / 1000).date()


def todays_list(day, cfg):
    flyer = [norm(h) for h in cfg["flyer"]]
    directory = json.load(open(ROOT / "content" / "directory.json"))
    handles = sorted({norm(e["instagram"]) for e in directory if e.get("instagram")} - set(flyer))
    group = day.toordinal() % 3
    rest = [h for i, h in enumerate(handles) if i % 3 == group]
    missed = [norm(h) for h in cfg.get("missed", [])]
    act = cfg.get("activity", {})
    bar = cfg.get("frequent_posts_7d", 3)
    frequent = sorted(h for h, a in act.items() if a.get("posts_7d", 0) >= bar and h not in flyer)
    out = []
    for h in flyer + frequent + missed + rest:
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
    if "--count" in args:
        # --count <shortcode> ...: print each post's date and how many fall in the 7 days before `day`
        codes = args[args.index("--count") + 1:]
        dates = [shortcode_date(c) for c in codes]
        n7 = sum(1 for d in dates if 0 <= (day - d).days <= 7)
        print(n7, " ".join(d.isoformat() for d in dates))
        return
    if "--record" in args:
        vals = args[args.index("--record") + 1:]
        act = cfg.setdefault("activity", {})
        for h, n in zip(vals[0::2], vals[1::2]):
            act[norm(h)] = {"checked": day.isoformat(), "posts_7d": int(n)}
        json.dump(cfg, open(CFG, "w"), indent=1)
        print(f"Recorded post counts for {len(vals) // 2} account(s).")
        return
    if "--finished" in args:
        cfg["missed"] = []
        cfg["last_run"] = {"date": day.isoformat(), "stopped_after": None, "missed": 0}
        json.dump(cfg, open(CFG, "w"), indent=1)
        print(f"Recorded: all {len(lst)} account(s) checked.")
        return
    act = cfg.get("activity", {})
    nfreq = sum(1 for h, a in act.items() if a.get("posts_7d", 0) >= cfg.get("frequent_posts_7d", 3))
    print(f"Instagram list for {day} (signed out; {nfreq} frequent posters daily; group {group + 1} of 3 of {n} directory handles; "
          f"{len(cfg.get('missed', []))} carried over; about {round(len(lst) * 35 / 60)} min at 20-30 s apart):")
    for h in lst:
        print(f"https://www.instagram.com/{h}/")


if __name__ == "__main__":
    main()
