#!/usr/bin/env python3
"""Today's Instagram check list (Ben, Nov. 28, 2026: "rotate thirds").

Every directory business with an Instagram handle is checked every 3 days, signed out of every
Instagram account, one ordinary page load at a time:
  - the event-flyer accounts (content/ig_rotation.json "flyer") every day;
  - frequent posters every day (Ben, Nov. 28): any account whose last visit counted 5+ posts (Dec. 2; was 3+) in the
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

Tiers (Ben, Nov. 29, 2026: cut duplicate effort):
  - "skip": accounts that can't be read signed out (21+ "Restricted profile" age gates); never listed.
    python3 scripts/ig_rotation.py YYYY-MM-DD --restricted <handle> "<reason>"
  - weekly, quiet: an account whose last 2 visits both counted 0 posts in the prior 7 days is checked
    once a week until it posts again.
  - weekly, Facebook mirror: an account seen on at least 4 visits whose Instagram posts showed up in
    the Facebook Pages feed at least 80% of the time (6+ posts compared) is checked once a week;
    the Pages feed covers it the rest of the week.
    python3 scripts/ig_rotation.py YYYY-MM-DD --fb <handle> <ig_posts_compared> <also_in_fb_feed> [...]
        ig_posts_compared = the account's Instagram posts dated yesterday (the day the morning's Pages
        feed read fully covers); also_in_fb_feed = how many of them appeared in that feed from the same
        business. Only for accounts whose directory entry has a Facebook page; skip when 0 posts.
  - --tiers prints every weekly/skip account and why.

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


def tier(h, cfg):
    """None (normal), or the reason the account is checked weekly / skipped."""
    if h in cfg.get("skip", {}):
        return "skip: " + cfg["skip"][h]
    a = cfg.get("activity", {}).get(h, {})
    if a.get("zero_streak", 0) >= 2:
        return "weekly: quiet (0 posts on its last 2 visits)"
    c, m = a.get("fb_checked", 0), a.get("fb_matched", 0)
    if a.get("visits", 0) >= 4 and c >= 6 and m / c >= cfg.get("mirror_share", 0.8):
        return f"weekly: Facebook mirror ({m} of {c} posts also in the Pages feed)"
    return None


def due_weekly(h, day, cfg):
    a = cfg.get("activity", {}).get(h, {})
    last = a.get("checked")
    return not last or (day - dt.date.fromisoformat(last)).days >= 7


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
    weekly = sorted(h for h in set(flyer) | set(handles) if (tier(h, cfg) or "").startswith("weekly") and due_weekly(h, day, cfg))
    out = []
    for h in flyer + frequent + missed + rest:
        t = tier(h, cfg)
        if t is None and h not in out:
            out.append(h)
    for h in weekly:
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
        if h not in lst:
            # e.g. the handle was just marked --restricted (skipped), so it dropped off today's list.
            # Don't silently mark the whole list as missed; run --stopped-after BEFORE --restricted.
            sys.exit(f"@{h} is not on today's list (already skipped?). Nothing changed: run --stopped-after "
                     "before --restricted, or name the last listed handle you opened.")
        cfg["missed"] = lst[lst.index(h) + 1:]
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
            a = act.setdefault(norm(h), {})
            if a.get("checked") != day.isoformat():
                a["visits"] = a.get("visits", 1 if a.get("checked") else 0) + 1
            a["zero_streak"] = a.get("zero_streak", 0) + 1 if int(n) == 0 else 0
            a["checked"], a["posts_7d"] = day.isoformat(), int(n)
        json.dump(cfg, open(CFG, "w"), indent=1)
        print(f"Recorded post counts for {len(vals) // 2} account(s).")
        return
    if "--restricted" in args:
        i = args.index("--restricted")
        h, why = norm(args[i + 1]), (args[i + 2] if len(args) > i + 2 else "21+ restricted profile")
        cfg.setdefault("skip", {})[h] = f"{why} ({day.isoformat()})"
        cfg["missed"] = [x for x in cfg.get("missed", []) if x != h]
        json.dump(cfg, open(CFG, "w"), indent=1)
        print(f"@{h} is skipped from now on: {why}")
        return
    if "--fb" in args:
        vals = args[args.index("--fb") + 1:]
        act = cfg.setdefault("activity", {})
        for h, c, m in zip(vals[0::3], vals[1::3], vals[2::3]):
            a = act.setdefault(norm(h), {})
            a["fb_checked"] = a.get("fb_checked", 0) + int(c)
            a["fb_matched"] = a.get("fb_matched", 0) + int(m)
        json.dump(cfg, open(CFG, "w"), indent=1)
        print(f"Recorded Facebook comparisons for {len(vals) // 3} account(s).")
        return
    if "--tiers" in args:
        directory = json.load(open(ROOT / "content" / "directory.json"))
        hs = sorted({norm(e["instagram"]) for e in directory if e.get("instagram")} | {norm(h) for h in cfg["flyer"]})
        rows = [(h, tier(h, cfg)) for h in hs]
        for h, t in rows:
            if t:
                print(f"@{h}: {t}")
        print(f"{sum(1 for _, t in rows if t)} of {len(hs)} accounts are weekly or skipped.")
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
