"""Queue a Facebook post for the Pages API publisher (scripts/fb_publish.py, run by GitHub Actions).

Usage:
  python3 scripts/social_queue.py <slides dir> <publish_at> [--stories]
    <slides dir>  a folder written by social_post.py or social_intro.py, e.g. review/social/2026-11-28
    <publish_at>  Central local time, e.g. 2026-11-28T07:00
    --stories     also queue story-01.jpg / story-02.jpg (if present) as Facebook Stories at the same time
  python3 scripts/social_queue.py --link <url> <publish_at> "<message>"
    Queues a real link post (Ben, Dec. 2, 2026: the 2 link posts Meta allows a month, for the biggest Bay View
    stories). Refuses a third in the same calendar month; each one is logged in content/social_schedule.json
    "link_posts".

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


def main():
    if "--link" in sys.argv:
        return queue_link()
    src = pathlib.Path(sys.argv[1])
    at = dt.datetime.fromisoformat(sys.argv[2]).replace(tzinfo=ZoneInfo("America/Chicago"))
    name = src.name
    slides = sorted(p for p in src.glob("*.jpg") if re.fullmatch(r"\d\d\.jpg", p.name))
    if not slides:
        sys.exit(f"No numbered slides in {src}")
    cap = (src / "caption.txt").read_text()
    m = re.search(r"=== FACEBOOK ===\n(.*?)(?:\n=== [A-Z]+ ===|\Z)", cap, re.S)
    caption = (m.group(1) if m else cap).strip()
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
    q = json.loads(QUEUE.read_text()) if QUEUE.exists() else []
    ids = {e["id"] for e in entries}
    for x in q:
        if x["id"] in ids and x.get("status") != "queued":
            sys.exit(f"{x['id']} was already {x['status']}; not queuing it again.")
    q = [x for x in q if x["id"] not in ids] + entries
    QUEUE.write_text(json.dumps(q, indent=2, ensure_ascii=False) + "\n")
    cutoff = dt.date.today() - dt.timedelta(days=14)
    for d in (ROOT / "static/fb").iterdir():
        m = re.match(r"(\d{4}-\d\d-\d\d)", d.name)
        if d.is_dir() and m and dt.date.fromisoformat(m.group(1)) < cutoff:
            shutil.rmtree(d)
    for e in entries:
        print(f'queued {e["kind"]} {e["id"]} for {at:%a %b %d %I:%M %p} Central ({len(e["images"])} image(s))')


if __name__ == "__main__":
    main()
