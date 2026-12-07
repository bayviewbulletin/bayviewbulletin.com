"""Queue a Facebook post for the Pages API publisher (scripts/fb_publish.py, run by GitHub Actions).

Usage:
  python3 scripts/social_queue.py <slides dir> <publish_at> [--stories]
    <slides dir>  a folder written by social_post.py, e.g. review/social/2026-11-28
    <publish_at>  Central local time, e.g. 2026-11-28T07:00
    --stories     also queue story-01.jpg / story-02.jpg (if present) as Facebook Stories at the same time
  python3 scripts/social_queue.py --link <url> <publish_at> "<message>"
    Queues a real link post (Ben, Dec. 2, 2026: the 2 link posts Meta allows a month, for the biggest Bay View
    stories). Refuses a third in the same calendar month; each one is logged in content/social_schedule.json
    "link_posts".
  python3 scripts/social_queue.py --reel <reel dir> <publish_at> [--even-if-paused]
    Queues the Sunday Reel (Dec. 3, 2026; silent, no music) built by scripts/social_reel.py, e.g.
    review/social/2026-12-06-reel. Copies reel.mp4 (and poster.jpg) to static/fb/<folder name>/, served at
    https://bayviewbulletin.com/fb/<folder name>/reel.mp4, and appends a kind "reel" entry that fb_publish.py
    publishes through the Pages Reels API. Refused while content/social_schedule.json weekly.sunday.how is
    "paused", unless --even-if-paused is given (only with Ben's OK).
  python3 scripts/social_queue.py --skip-reel <YYYY-MM-DD> "<reason>"
    Records that a Sunday's Reel is skipped on purpose (a "<date>-reel" entry with status "skipped"), so the Sunday
    check below and site_check.py stop asking for it.

Sunday check (Dec. 7, 2026; the first Reel, Dec. 6, was never queued): while weekly.sunday.how is "queue for that
time", queuing the daily post with --stories for a Sunday is refused until that day's Reel is queued or skipped.

It copies the numbered slides (01.jpg, 02.jpg, ...) and story frames into static/fb/<folder name>/ so build.py
publishes them at https://bayviewbulletin.com/fb/<folder name>/, and appends entries to content/social_queue.json
with the FACEBOOK caption from caption.txt. Then run build.py and push as usual; the workflow posts after the
site deploys. Folders older than 14 days are deleted from static/fb/. Re-queuing the same folder replaces its
entries only while they are still "queued".
"""
import datetime as dt
import json
import pathlib
import re
import shutil
import sys
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parent.parent
QUEUE = ROOT / "content/social_queue.json"
SITE = "https://bayviewbulletin.com"


MAX_LINK_POSTS = 2  # per calendar month (Meta's limit for many Pages)


def queue_link():
    i = sys.argv.index("--link")
    url, when, msg = sys.argv[i + 1], sys.argv[i + 2], sys.argv[i + 3]
    at = dt.datetime.fromisoformat(when).replace(tzinfo=ZoneInfo("America/Chicago"))
    sf = ROOT / "content/social_schedule.json"
    sched = json.loads(sf.read_text())
    log = sched.setdefault("link_posts", [])
    month = at.strftime("%Y-%m")
    used = [x for x in log if x["date"].startswith(month)]
    if len(used) >= MAX_LINK_POSTS:
        sys.exit(f"Already {len(used)} link posts in {month}: " + "; ".join(x["url"] for x in used) + ". Not queuing another.")
    if not url.startswith(SITE):
        sys.exit("Link posts only point to bayviewbulletin.com pages.")
    q = json.loads(QUEUE.read_text()) if QUEUE.exists() else []
    lid = f"{at:%Y-%m-%d}-link"
    if any(x["id"] == lid for x in q):
        sys.exit(f"{lid} is already in the queue.")
    q.append({"id": lid, "kind": "link", "publish_at": at.isoformat(), "images": [], "link": url, "caption": msg.strip(),
              "status": "queued"})
    QUEUE.write_text(json.dumps(q, indent=2, ensure_ascii=False) + "\n")
    log.append({"date": at.strftime("%Y-%m-%d"), "url": url})
    sf.write_text(json.dumps(sched, indent=2, ensure_ascii=False) + "\n")
    print(f"queued link post {lid} for {at:%a %b %d %I:%M %p} Central ({len(used) + 1} of {MAX_LINK_POSTS} this month)")


def save_entries(entries):
    """Add entries to the queue, replacing ones with the same id only while they are still "queued"."""
    q = json.loads(QUEUE.read_text()) if QUEUE.exists() else []
    ids = {e["id"] for e in entries}
    for x in q:
        if x["id"] in ids and x.get("status") != "queued":
            sys.exit(f"{x['id']} was already {x['status']}; not queuing it again.")
    q = [x for x in q if x["id"] not in ids] + entries
    QUEUE.write_text(json.dumps(q, indent=2, ensure_ascii=False) + "\n")


def prune_static():
    cutoff = dt.date.today() - dt.timedelta(days=14)
    for d in (ROOT / "static/fb").iterdir():
        m = re.match(r"(\d{4}-\d\d-\d\d)", d.name)
        if d.is_dir() and m and dt.date.fromisoformat(m.group(1)) < cutoff:
            shutil.rmtree(d)


def fb_caption(src):
    cap = (src / "caption.txt").read_text()
    m = re.search(r"=== FACEBOOK ===\n(.*?)(?:\n=== [A-Z]+ ===|\Z)", cap, re.S)
    return (m.group(1) if m else cap).strip()


def queue_reel():
    """Sunday Reel (Dec. 3, 2026): one kind "reel" entry with the MP4's public URL."""
    i = sys.argv.index("--reel")
    src, when = pathlib.Path(sys.argv[i + 1]), sys.argv[i + 2]
    sf = ROOT / "content/social_schedule.json"
    sched = json.loads(sf.read_text()) if sf.exists() else {}
    if sched.get("weekly", {}).get("sunday", {}).get("how") == "paused" and "--even-if-paused" not in sys.argv:
        sys.exit("Sunday Reels are paused (content/social_schedule.json weekly.sunday.how); not queuing the Reel.")
    if not (src / "reel.mp4").exists():
        sys.exit(f"No reel.mp4 in {src}; build it with scripts/social_reel.py <date> --build first.")
    at = dt.datetime.fromisoformat(when).replace(tzinfo=ZoneInfo("America/Chicago"))
    name = src.name
    q = json.loads(QUEUE.read_text()) if QUEUE.exists() else []
    old = next((x for x in q if x["id"] == name), None)
    if old and old.get("status") != "queued":
        sys.exit(f"{name} was already {old['status']}; not queuing it again.")
    dest = ROOT / "static/fb" / name
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    shutil.copy(src / "reel.mp4", dest / "reel.mp4")
    if (src / "poster.jpg").exists():
        shutil.copy(src / "poster.jpg", dest / "poster.jpg")
    entry = {"id": name, "kind": "reel", "publish_at": at.isoformat(), "images": [], "video": f"{SITE}/fb/{name}/reel.mp4",
             "caption": fb_caption(src), "status": "queued"}
    save_entries([entry])
    prune_static()
    mb = (dest / "reel.mp4").stat().st_size / 1e6
    print(f"queued reel {name} for {at:%a %b %d %I:%M %p} Central ({mb:.1f} MB, {entry['video']})")


def skip_reel():
    i = sys.argv.index("--skip-reel")
    day, reason = sys.argv[i + 1], " ".join(sys.argv[i + 2:]).strip()
    if not reason:
        sys.exit("Say why: --skip-reel <YYYY-MM-DD> \"<reason>\"")
    q = json.loads(QUEUE.read_text()) if QUEUE.exists() else []
    old = next((x for x in q if x["id"] == f"{day}-reel"), None)
    if old and old.get("status") != "queued":
        sys.exit(f"{day}-reel was already {old['status']}; leaving it.")
    save_entries([{"id": f"{day}-reel", "kind": "reel", "publish_at": dt.datetime.fromisoformat(f"{day}T18:00").replace(tzinfo=ZoneInfo("America/Chicago")).isoformat(), "images": [],
                   "caption": "", "status": "skipped", "error": f"skipped: {reason}"}])
    print(f"recorded {day}-reel as skipped: {reason}")


def sunday_reel_missing(day):
    """True when `day` is a Sunday, Reels are on, and no "<day>-reel" entry exists yet."""
    if day.weekday() != 6:
        return False
    sf = ROOT / "content/social_schedule.json"
    sched = json.loads(sf.read_text()) if sf.exists() else {}
    if sched.get("weekly", {}).get("sunday", {}).get("how") != "queue for that time":
        return False
    q = json.loads(QUEUE.read_text()) if QUEUE.exists() else []
    return not any(x["id"] == f"{day.isoformat()}-reel" for x in q)


def main():
    if "--skip-reel" in sys.argv:
        return skip_reel()
    if "--link" in sys.argv:
        return queue_link()
    if "--reel" in sys.argv:
        return queue_reel()
    src = pathlib.Path(sys.argv[1])
    at = dt.datetime.fromisoformat(sys.argv[2]).replace(tzinfo=ZoneInfo("America/Chicago"))
    name = src.name
    if "--stories" in sys.argv and sunday_reel_missing(at.date()):
        d = at.date().isoformat()
        sys.exit(f"{d} is a Sunday and its Reel isn't queued. First: python3 scripts/social_reel.py {d}, look at it, then "
                 f"python3 scripts/social_queue.py --reel review/social/{d}-reel {d}T18:00. To skip it on purpose: "
                 f"python3 scripts/social_queue.py --skip-reel {d} \"<reason>\". Then queue this post again.")
    slides = sorted(p for p in src.glob("*.jpg") if re.fullmatch(r"\d\d\.jpg", p.name))
    if not slides:
        sys.exit(f"No numbered slides in {src}")
    caption = fb_caption(src)
    dest = ROOT / "static/fb" / name
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    for p in slides:
        shutil.copy(p, dest / p.name)
    entries = [{"id": name, "kind": "feed", "publish_at": at.isoformat(),
                "images": [f"{SITE}/fb/{name}/{p.name}" for p in slides], "caption": caption, "status": "queued"}]
    if "--stories" in sys.argv:
        for s in ("story-01.jpg", "story-02.jpg"):
            if (src / s).exists():
                shutil.copy(src / s, dest / s)
                entries.append({"id": f"{name}-{s[:-4]}", "kind": "story", "publish_at": at.isoformat(),
                                "images": [f"{SITE}/fb/{name}/{s}"], "caption": "", "status": "queued"})
    save_entries(entries)
    prune_static()
    for e in entries:
        print(f'queued {e["kind"]} {e["id"]} for {at:%a %b %d %I:%M %p} Central ({len(e["images"])} image(s))')


if __name__ == "__main__":
    main()
