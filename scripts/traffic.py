#!/usr/bin/env python3
"""Print yesterday's bayviewbulletin.com traffic from GoatCounter.

Usage: GOATCOUNTER_TOKEN=... python3 scripts/traffic.py [YYYY-MM-DD]
The token is read-only (Read statistics). Never commit it to the repo.
With no date, reports yesterday (Central time). Location is country and
U.S. state only; GoatCounter does not record cities. On Mondays it also prints
the past 7 days, day by day.
"""
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

BASE = "https://bayviewbulletin.goatcounter.com/api/v0"
TOKEN = os.environ.get("GOATCOUNTER_TOKEN", "")


RETRY_CODES = {404, 429, 500, 502, 503, 504}  # one-off 404s failed the snapshot on Dec. 6 and Dec. 8, 2026; a rerun passed
RETRY_WAITS = (15, 45)  # seconds before the 2nd and 3rd tries


def get(path, **params):
    url = f"{BASE}{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {TOKEN}",
                                               "Content-Type": "application/json"})
    for attempt in range(len(RETRY_WAITS) + 1):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            # Show GoatCounter's own message (never the token) so failures are diagnosable.
            body = e.read().decode("utf-8", "replace")[:300]
            if e.code in RETRY_CODES and attempt < len(RETRY_WAITS):
                print(f"GoatCounter {e.code} on {path}; retrying in {RETRY_WAITS[attempt]} s", file=sys.stderr)
                time.sleep(RETRY_WAITS[attempt])
                continue
            sys.exit(f"GoatCounter {e.code} on {path}: {body}")


def span(day):
    """Midnight-to-midnight Central time for `day`, as UTC timestamps for the API."""
    tz, utc = ZoneInfo("America/Chicago"), dt.timezone.utc
    a = dt.datetime.combine(day, dt.time(0), tz).astimezone(utc)
    b = (dt.datetime.combine(day + dt.timedelta(days=1), dt.time(0), tz) - dt.timedelta(seconds=1)).astimezone(utc)
    f = "%Y-%m-%dT%H:%M:%SZ"
    return {"start": a.strftime(f), "end": b.strftime(f)}


def total(day):
    return get("/stats/total", **span(day)).get("total", 0)


def main():
    if not TOKEN:
        sys.exit("GOATCOUNTER_TOKEN is not set")
    today = dt.datetime.now(ZoneInfo("America/Chicago")).date()
    day = dt.date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else today - dt.timedelta(days=1)
    d = span(day)

    print(f"Traffic for {day:%a. %b. %-d, %Y}: {total(day)} visitors")

    hits = get("/stats/hits", **d, limit=5).get("hits", [])
    pages = [h for h in hits if not h.get("event")]
    if pages:
        print("Top pages:")
        for h in pages[:5]:
            print(f"  {h.get('count', 0):>4}  {h.get('title') or h.get('path')}  ({h.get('path')})")

    refs = get("/stats/toprefs", **d, limit=5).get("stats", [])
    if refs:
        print("Where they came from:")
        for r in refs[:5]:
            print(f"  {r.get('count', 0):>4}  {r.get('name') or '(direct / unknown)'}")

    countries = get("/stats/locations", **d, limit=5).get("stats", [])
    if countries:
        print("Where they are:")
        for c in countries[:5]:
            print(f"  {c.get('count', 0):>4}  {c.get('name') or 'Unknown'}")
            if c.get("id") == "US":
                for r in get("/stats/locations/US", **d, limit=5).get("stats", [])[:5]:
                    print(f"        {r.get('count', 0):>4}  {r.get('name') or 'Unknown state'}")

    if day.weekday() == 6:  # report for Sunday = Monday morning's run
        print("Past 7 days:")
        week = []
        for i in range(6, -1, -1):
            x = day - dt.timedelta(days=i)
            n = total(x)
            week.append(n)
            print(f"  {x:%a %b %-d}: {n}")
        print(f"  Week total: {sum(week)}")


if __name__ == "__main__":
    main()
