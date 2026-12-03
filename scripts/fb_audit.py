"""Read-only Facebook Page snapshot for the monthly audit (Ben, Dec. 2, 2026: "Pages API only", no browser).

Run by .github/workflows/fb-audit.yml (manually or monthly). Uses the same FB_PAGE_ID / FB_PAGE_TOKEN secrets as
fb_publish.py, but only GET requests: it never posts, edits, deletes, likes or comments.
Writes fb-audit.json: the Page's public fields, follower counts, the last 60 days of posts (text, type, time,
permalink, reactions/comments/shares) and, when the token has the read_insights permission, Page and post
insights (views and unique viewers, engagement, clicks; the old *_impressions_unique metrics were retired by Meta and dropped Dec. 3, 2026). Anything the token can't read is recorded under "errors" instead of failing.
Usage: python3 scripts/fb_audit.py [out.json]
"""
import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

API = "https://graph.facebook.com/v27.0"


def get(path, **params):
    params["access_token"] = os.environ["FB_PAGE_TOKEN"]
    url = f"{API}/{path}?{urllib.parse.urlencode(params)}"
    try:
        with urllib.request.urlopen(url, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(e.read().decode()[:400]) from None


def main():
    page, token = os.environ.get("FB_PAGE_ID"), os.environ.get("FB_PAGE_TOKEN")
    out = {"generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "errors": {}}
    if not (page and token):
        out["errors"]["setup"] = "FB_PAGE_ID / FB_PAGE_TOKEN not set"
    else:
        def try_(key, fn):
            try:
                out[key] = fn()
            except Exception as ex:  # noqa: BLE001
                out["errors"][key] = str(ex)
        # token health (Dec. 2): expiry and scopes only, never the token itself
        try_("token", lambda: {k: v for k, v in get("debug_token", input_token=token)["data"].items()
                               if k in ("is_valid", "expires_at", "data_access_expires_at", "scopes", "type")})
        try_("page", lambda: get(page, fields="name,username,about,description,category,website,link,fan_count,followers_count,"
                                           "verification_status,cover,picture{url}"))
        since = int((dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=60)).timestamp())
        # Reading the Page's feed needs pages_read_user_content, which the posting token doesn't have (Dec. 2, 2026),
        # so read our own posts by the post ids fb_publish.py saved in the queue.
        import pathlib
        q = json.loads((pathlib.Path(__file__).resolve().parent.parent / "content/social_queue.json").read_text())
        ids = [x for x in q if x.get("post_id") and x.get("status") in ("published", "scheduled") and x["kind"] != "story"]
        posts, ins = [], {}
        for x in ids:
            pid = x["post_id"]
            try:
                p = get(pid, fields="created_time,message,permalink_url,is_published,"
                                    "reactions.summary(total_count).limit(0),comments.summary(total_count).limit(0),shares")
                p["queue_id"], p["kind"] = x["id"], x["kind"]
                posts.append(p)
            except Exception as ex:  # noqa: BLE001
                posts.append({"id": pid, "queue_id": x["id"], "error": str(ex)[:200]})
                continue
            got = {}
            for m in ("post_clicks", "post_media_view", "post_total_media_view_unique", "post_reactions_by_type_total"):
                try:
                    got[m] = get(f"{pid}/insights", metric=m)["data"][0]["values"][0]["value"]
                except Exception as ex:  # noqa: BLE001
                    got[m] = "n/a: " + str(ex)[:80]
            ins[pid] = got
        out["posts"], out["post_insights"] = posts, ins
        pins = {}
        for m in ("page_follows", "page_daily_follows_unique", "page_views_total", "page_post_engagements",
                  "page_media_view", "page_total_media_view_unique"):
            try:
                pins[m] = [(v["end_time"][:10], v["value"]) for v in get(f"{page}/insights", metric=m, period="day", since=since)["data"][0]["values"]]
            except Exception as ex:  # noqa: BLE001
                pins[m] = "n/a: " + str(ex)[:120]
        out["page_insights"] = pins
    path = sys.argv[1] if len(sys.argv) > 1 else "fb-audit.json"
    with open(path, "w") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    print(f"wrote {path}: {len(out.get('posts') or [])} posts; errors: {list(out['errors'])}")


if __name__ == "__main__":
    main()
