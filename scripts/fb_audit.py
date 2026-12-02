"""Read-only Facebook Page snapshot for the monthly audit (Ben, Dec. 2, 2026: "Pages API only", no browser).

Run by .github/workflows/fb-audit.yml (manually or monthly). Uses the same FB_PAGE_ID / FB_PAGE_TOKEN secrets as
fb_publish.py, but only GET requests: it never posts, edits, deletes, likes or comments.
Writes fb-audit.json: the Page's public fields, follower counts, the last 60 days of posts (text, type, time,
permalink, reactions/comments/shares) and, when the token has the read_insights permission, Page and post
insights (reach, engagement, clicks). Anything the token can't read is recorded under "errors" instead of failing.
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
        try_("page", lambda: get(page, fields="name,username,about,description,category,website,link,fan_count,followers_count,"
                                           "verification_status,cover,picture{url}"))
        since = int((dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=60)).timestamp())
        try_("posts", lambda: get(f"{page}/posts", since=since, limit=100,
                                  fields="id,created_time,message,permalink_url,status_type,attachments{media_type,type,url},"
                                         "reactions.summary(total_count).limit(0),comments.summary(total_count).limit(0),shares")["data"])
        try_("page_insights", lambda: get(f"{page}/insights", period="day", since=since,
                                          metric="page_impressions_unique,page_post_engagements,page_follows,page_views_total")["data"])
        posts = out.get("posts") or []
        ins = {}
        for p in posts[:40]:
            try:
                ins[p["id"]] = get(f'{p["id"]}/insights', metric="post_impressions_unique,post_clicks,post_reactions_by_type_total")["data"]
            except Exception as ex:  # noqa: BLE001
                ins[p["id"]] = {"error": str(ex)[:200]}
        out["post_insights"] = ins
    path = sys.argv[1] if len(sys.argv) > 1 else "fb-audit.json"
    with open(path, "w") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    print(f"wrote {path}: {len(out.get('posts') or [])} posts; errors: {list(out['errors'])}")


if __name__ == "__main__":
    main()
