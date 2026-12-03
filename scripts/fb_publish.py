"""Publish queued Facebook Page posts through Meta's official Pages API (Graph API).

Ben, Nov. 27, 2026: after the Bulletin's Instagram account was disabled, posting moves off browser automation
in Business Suite and onto Meta's sanctioned API, so no browser ever acts in Ben's personal Facebook account.

Runs in GitHub Actions (.github/workflows/facebook.yml) with two repository secrets:
  FB_PAGE_ID     the Bulletin Page's numeric id
  FB_PAGE_TOKEN  a long-lived Page access token (pages_manage_posts, pages_read_engagement)
Without them it prints a note and exits 0, so nothing breaks before setup.

Queue: content/social_queue.json, a list of entries scripts/social_queue.py appends:
  {"id": "2026-11-28", "kind": "feed" | "story" | "link" | "reel", "publish_at": "2026-11-28T07:00:00-06:00",
   "images": ["https://bayviewbulletin.com/fb/2026-11-28/01.jpg", ...], "caption": "...",
   "status": "queued"}            (a "link" entry has no images and a "link" field instead;
                                   a "reel" entry has no images and a "video" field, the MP4's URL on the site)
Images must already be live on the site (social_queue.py copies slides to static/fb/<id>/, which build.py
publishes at /fb/<id>/, and the daily run pushes first).

feed:  published now if publish_at is under 11 minutes away, otherwise scheduled with scheduled_publish_time
       (Meta allows 10 minutes to 30 days ahead). Photos are uploaded unpublished with temporary=true, then
       attached to one multi-photo post.
link:  a link post (at most 2 a month, enforced by social_queue.py --link), scheduled or published like feed.
story: Meta can't schedule Stories, so a story is published by the first workflow run at or after publish_at
       (one image per story, via /photo_stories; --wait-for-stories N stays up for Stories due within N minutes).
reel:  (Dec. 3, 2026; silent, no music; the Sunday Reel stays paused until the private test passes) the Pages
       Reels API, three phases (developers.facebook.com/docs/video-api/guides/reels-publishing, checked Dec. 3):
         1. POST /{page-id}/video_reels upload_phase=start            -> video_id, upload_url
         2. POST upload_url (rupload.facebook.com) with headers Authorization: OAuth <token> and
            file_url: <the MP4 on bayviewbulletin.com>               -> {"success": true}
         3. POST /{page-id}/video_reels upload_phase=finish video_id=... description=<caption>
            video_state=PUBLISHED, or SCHEDULED with scheduled_publish_time when publish_at is over 11 minutes away
            (Meta: more than 10 minutes and at most 29 days ahead).
       The video must be live on the site first (social_queue.py --reel copies it to static/fb/<id>/reel.mp4).
--reel-selftest [--scheduled]: private Reel check (see reel_selftest below); never visible, deleted at the end.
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
API_VERSION = "v27.0"
API = f"https://graph.facebook.com/{API_VERSION}"
RUPLOAD = f"https://rupload.facebook.com/video-upload/{API_VERSION}"
# A short silent test clip for --reel-selftest, served from static/fb/selftest/ (never posted publicly).
SELFTEST_REEL = "https://bayviewbulletin.com/fb/selftest/reel.mp4"


def call(path, **params):
    params["access_token"] = os.environ["FB_PAGE_TOKEN"]
    data = urllib.parse.urlencode(params).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(f"{API}/{path}", data=data), timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(e.read().decode()[:500]) from None


def get(path, **params):
    params["access_token"] = os.environ["FB_PAGE_TOKEN"]
    try:
        with urllib.request.urlopen(f"{API}/{path}?{urllib.parse.urlencode(params)}", timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(e.read().decode()[:500]) from None


def delete(obj_id):
    req = urllib.request.Request(f"{API}/{obj_id}?access_token={urllib.parse.quote(os.environ['FB_PAGE_TOKEN'])}", method="DELETE")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read().decode()[:200]
    except urllib.error.HTTPError as e:
        raise RuntimeError(e.read().decode()[:500]) from None


def upload_hosted(upload_url, file_url):
    """Reels phase 2: Meta fetches the MP4 from our site (file_url header) into the upload session."""
    req = urllib.request.Request(upload_url, data=b"", method="POST", headers={
        "Authorization": f"OAuth {os.environ['FB_PAGE_TOKEN']}", "file_url": file_url})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            out = json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(e.read().decode()[:500]) from None
    if not out.get("success"):
        raise RuntimeError(f"reel upload failed: {json.dumps(out)[:300]}")
    return out


def reel_start(page):
    """Reels phase 1: open an upload session. Returns (video_id, upload_url)."""
    r = call(f"{page}/video_reels", upload_phase="start")
    vid = str(r["video_id"])
    return vid, r.get("upload_url") or f"{RUPLOAD}/{vid}"


def reel_finish(page, vid, description, state, when=None):
    """Reels phase 3: PUBLISHED, SCHEDULED (with when, a Unix time) or DRAFT."""
    p = {"video_id": vid, "upload_phase": "finish", "video_state": state, "description": description}
    if state == "SCHEDULED":
        p["scheduled_publish_time"] = str(int(when))
    r = call(f"{page}/video_reels", **p)
    if not r.get("success", False):
        raise RuntimeError(f"reel finish failed: {json.dumps(r)[:300]}")
    return r


def publish_reel(page, x, now):
    at = dt.datetime.fromisoformat(x["publish_at"])
    sched = at - now > dt.timedelta(minutes=11)
    vid, up = reel_start(page)
    x["video_id"] = vid
    upload_hosted(up, x["video"])
    r = reel_finish(page, vid, x["caption"], "SCHEDULED" if sched else "PUBLISHED", at.timestamp() if sched else None)
    x["post_id"] = str(r.get("post_id") or vid)
    x["status"] = "scheduled" if sched else "published"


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


def reel_selftest(page, scheduled=False, video=SELFTEST_REEL, wait=180):
    """Private end-to-end check of the Reels flow (Dec. 3, 2026). Nothing is ever visible on the Page:
    1. start an upload session; 2. Meta fetches the silent test clip from the site (file_url);
    3. finish with video_state=DRAFT (default), or with --scheduled, SCHEDULED 28 days out;
    4. read the video's status (upload, processing, publishing phases) for up to `wait` seconds, so a rejected
       file (format, audio, size) shows up here; 5. DELETE the video. Exit 0 only when every step worked.
    If the delete fails, the script says so loudly: delete the draft/scheduled Reel by hand in Meta Business Suite."""
    ok = True
    vid, up = reel_start(page)
    print(f"reel self-test: upload session {vid}")
    try:
        upload_hosted(up, video)
        print(f"reel self-test: uploaded from {video}")
        if scheduled:
            when = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=28)).timestamp()
            reel_finish(page, vid, "Pages API Reel self-test (deleted automatically)", "SCHEDULED", when)
        else:
            reel_finish(page, vid, "Pages API Reel self-test (deleted automatically)", "DRAFT")
        print(f"reel self-test: finished as {'SCHEDULED (28 days out)' if scheduled else 'DRAFT'}")
        st = {}
        for _ in range(max(1, wait // 15)):
            st = get(vid, fields="status").get("status", {})
            vs = st.get("video_status")
            if vs in ("ready", "error", "upload_failed", "expired"):
                break
            time.sleep(15)
        print("reel self-test: status", json.dumps(st))
        if st.get("video_status") in ("error", "upload_failed", "expired") or \
                (st.get("processing_phase") or {}).get("status") == "error":
            print("reel self-test: Meta rejected or failed to process the video (see status above)")
            ok = False
        elif st.get("video_status") != "ready":
            print("reel self-test: still processing after the wait; the upload itself worked")
    except Exception as e:
        print(f"reel self-test: FAILED: {e}")
        ok = False
    finally:
        try:
            print("reel self-test: deleted:", delete(vid))
        except Exception as e:
            print(f"reel self-test: COULD NOT DELETE video {vid}: {e}. Delete it by hand in Meta Business Suite.")
            ok = False
    print("reel self-test: OK" if ok else "reel self-test: NOT OK")
    return 0 if ok else 1


def main():
    page, token = os.environ.get("FB_PAGE_ID"), os.environ.get("FB_PAGE_TOKEN")
    if not (page and token):
        print("FB_PAGE_ID / FB_PAGE_TOKEN not set: Pages API publishing isn't set up yet. Nothing posted.")
        return 0
    if "--reel-selftest" in sys.argv:
        return reel_selftest(page, scheduled="--scheduled" in sys.argv)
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
        if not all(live(u) for u in x["images"] + ([x["video"]] if x.get("video") else [])):
            print(f'{x["id"]} {x["kind"]}: images or video not live on the site yet; will try on the next run')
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
            elif x["kind"] == "reel":  # Dec. 3, 2026: silent Sunday Reel through the Pages Reels API
                publish_reel(page, x, now)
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
