"""Set the Facebook Page cover photo through the Pages API (Ben, Dec. 3, 2026: "Add API permission").

Run only by hand: the "Facebook posts (Pages API)" workflow with the "set_cover" box checked.
Needs the Page token to include pages_manage_metadata (besides pages_manage_posts). Steps:
1. upload https://bayviewbulletin.com/social/fb-cover.png to the Page as an UNPUBLISHED photo (no feed post);
2. set it as the Page cover with no_feed_story=true (no "updated their cover photo" post).
The image comes from static/social/fb-cover.png (made by scripts/make_social.py). Nothing else on the Page changes.
Usage: python3 scripts/fb_cover.py [image URL]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fb_publish import call, get  # noqa: E402

COVER = "https://bayviewbulletin.com/social/fb-cover.png"


def main():
    page = os.environ.get("FB_PAGE_ID")
    if not (page and os.environ.get("FB_PAGE_TOKEN")):
        print("FB_PAGE_ID / FB_PAGE_TOKEN not set. Nothing changed.")
        return 1
    url = sys.argv[1] if len(sys.argv) > 1 else COVER
    photo = call(f"{page}/photos", url=url, published="false")["id"]
    print(f"cover: uploaded unpublished photo {photo} from {url}")
    res = call(page, cover=photo, no_feed_story="true")
    print(f"cover: set as Page cover: {res}")
    now = get(page, fields="cover").get("cover", {})
    print(f"cover: Page now shows cover id {now.get('cover_id')}")
    return 0 if str(now.get("cover_id")) == str(photo) or res.get("success") else 1


if __name__ == "__main__":
    sys.exit(main())
