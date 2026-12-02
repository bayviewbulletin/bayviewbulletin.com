"""Publish queued Facebook Page posts through Meta's official Pages API (Graph API).

Ben, Nov. 27, 2026: after the Bulletin's Instagram account was disabled, posting moves off browser automation
in Business Suite and onto Meta's sanctioned API, so no browser ever acts in Ben's personal Facebook account.

Runs in GitHub Actions (.github/workflows/facebook.yml) with two repository secrets:
  FB_PAGE_ID     the Bulletin Page's numeric id
  FB_PAGE_TOKEN  a long-lived Page access token (pages_manage_posts, pages_read_engagement)
Without them it prints a note and exits 0, so nothing breaks before setup.

Queue: content/social_queue.json, a list of entries scripts/social_queue.py appends:
  {"id": "2026-11-28", "kind": "feed" | "story" | "link", "publish_at": "2026-11-28T07:00:00-06:00",
   "images": ["https://bayviewbulletin.com/fb/2026-11-28/01.jpg", ...], "caption": "...",
   "status": "queued"}            (a "link" entry has no images and a "link" field instead)
Images must already be live on the site (social_queue.py copies slides to static/fb/<id>/, which build.py
publishes at /fb/<id>/, and the daily run pushes first).

feed:  published now if publish_at is under 11 minutes away, otherwise scheduled with scheduled_publish_time
       (Meta allows 10 minutes to 30 days ahead). Photos are uploaded unpublished with temporary=true, then
       attached to one multi-photo post.
link:  a link post (at most 2 a month, enforced by social_queue.py --link), scheduled or published like feed.
story: Meta can't schedule Stories, so a story is published by the first workflow run at or after publish_at
       (one image per story, via /photo_stories; --wait-for-stories N stays up for Stories due within N minutes).
Each entry gets status "scheduled" / "published" / "error" plus post_id or error, written back to the queue.
Entries older than 14 days are dropped. Never posts the same entry twice.
"""
import datetime as dt
import json
import os
import pathlib
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
QUEUE = ROOT / "content/social_queue.json"
API = "https://graph.facebook.com/v27.0"


def call(path, **params):
    params["access_token"] = os.environ["FB_PAGE_TOKEN"]
    data = urllib.parse.urlencode(params).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(f"{API}/{path}", data=data), timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(e.read().decode()[:500]) from None


def upload_photo(page, url, scheduled):
    p = {"url": url, "published": "false"}
    if scheduled:
        p["temporary"] = "true"
    return call(f"{page}/photos", **p)["id"]


def live(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=20) as r:
            return r.status == 200
    except Exception:
        return False


def selftest(page):
    """Private end-to-end check: schedule a photo post 7 days out, then delete it. Nothing is ever visible."""
    at = int((dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=7)).timestamp())
    pid = upload_photo(page, "https://bayviewbulletin.com/og-default.png", True)
    post = call(f"{page}/feed", message="Pages API self-test (deleted automatically)",
                **{"attached_media[0]": json.dumps({"media_fbid": pid})},
                published="false", scheduled_publish_time=str(at))["id"]
    print(f"self-test: scheduled post created ({post})")
    req = urllib.request.Request(f"{API}/{post}?access_token={urllib.parse.quote(os.environ['FB_PAGE_TOKEN'])}", method="DELETE")
    with urllib.request.urlopen(req, timeout=60) as r:
        print("self-test: deleted:", r.read().decode()[:100])
    print("self-test: OK")
    return 0


def main():
    page, token = os.environ.get("FB_PAGE_ID"), os.environ.get("FB_PAGE_TOKEN")
    if not (page and token):
        print("FB_PAGE_ID / FB_PAGE_TOKEN not set: Pages API publishing isn't set up yet. Nothing posted.")
        return 0
    if "--selftest" in sys.argv:
        return selftest(page)
    q = json.loads(QUEUE.read_text()) if QUEUE.exists() else []
    now = dt.datetime.now(dt.timezone.utc)
    q = [x for x in q if dt.datetime.fromisoformat(x["publish_at"]) > now - dt.timedelta(days=14)]
    changed, failed = run_once(page, q, now)
    # Dec. 2, 2026: GitHub's "every 15 minutes" schedule really fires about every 2 hours, so a 7:00 Story
    # could sit until 9. With --wait-for-stories N (used by the push-triggered run), stay up and publish
    # each queued Story at its own time when it is due within N minutes.
    wait = 0
    if "--wait-for-stories" in sys.argv:
        wait = int(sys.argv[sys.argv.index("--wait-for-stories") + 1])
    while wait:
        now = dt.datetime.now(dt.timezone.utc)
        due = sorted(dt.datetime.fromisoformat(x["publish_at"]) for x in q
                     if x.get("status") == "queued" and x["kind"] == "story"
                     and now < dt.datetime.fromisoformat(x["publish_at"]) <= now + dt.timedelta(minutes=wait))
        if not due:
            break
        pause = (due[0] - now).total_seconds() + 5
        print(f"waiting {int(pause)} s for the Story due at {due[0].isoformat()}")
        time.sleep(pause)
        c, f = run_once(page, q, dt.datetime.now(dt.timezone.utc))
        changed, failed = changed or c, failed or f
    if changed:
        QUEUE.write_text(json.dumps(q, indent=2, ensure_ascii=False) + "\n")
    return 1 if failed else 0


def run_once(page, q, now):
    """One pass over the queue: schedule feed posts, publish Stories that are due. Returns (changed, failed)."""
    changed, failed = False, False
    for x in q:
        if x.get("status") != "queued":
            continue
        at = dt.datetime.fromisoformat(x["publish_at"])
        if not all(live(u) for u in x["images"]):
            print(f'{x["id"]} {x["kind"]}: images not live on the site yet; will try on the next run')
            continue
        try:
            if x["kind"] == "feed":
                sched = at - now > dt.timedelta(minutes=11)
                ids = [upload_photo(page, u, sched) for u in x["images"]]
                p = {"message": x["caption"]}
                for i, mid in enumerate(ids):
                    p[f"attached_media[{i}]"] = json.dumps({"media_fbid": mid})
                if sched:
                    p.update(published="false", scheduled_publish_time=str(int(at.timestamp())))
                x["post_id"] = call(f"{page}/feed", **p)["id"]
                x["status"] = "scheduled" if sched else "published"
            elif x["kind"] == "link":  # Ben, Dec. 2, 2026: at most 2 a month (social_queue.py enforces it)
                sched = at - now > dt.timedelta(minutes=11)
                p = {"message": x["caption"], "link": x["link"]}
                if sched:
                    p.update(published="false", scheduled_publish_time=str(int(at.timestamp())))
                x["post_id"] = call(f"{page}/feed", **p)["id"]
                x["status"] = "scheduled" if sched else "published"
            elif x["kind"] == "story":
                if at > now:
                    continue
                pid = upload_photo(page, x["images"][0], False)
                x["post_id"] = call(f"{page}/photo_stories", photo_id=pid).get("post_id", pid)
                x["status"] = "published"
            else:
                raise RuntimeError(f"unknown kind {x['kind']}")
        except Exception as e:  # report and keep going; never retry automatically
            x["status"], x["error"] = "error", str(e)
            failed = True
        x["done_at"] = now.isoformat(timespec="seconds")
        changed = True
        print(f'{x["id"]} {x["kind"]}: {x["status"]} {x.get("post_id", x.get("error", ""))}')
    return changed, failed


if __name__ == "__main__":
    sys.exit(main())
