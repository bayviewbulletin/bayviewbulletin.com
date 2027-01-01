> **Social media, Nov. 27, 2026 (Ben):** the Bulletin is on **Facebook only** (facebook.com/thebayviewbulletin). Its Instagram account was permanently disabled on Nov. 27 and will not be replaced: never create, sign in to, link or mention a Bulletin Instagram account anywhere (site, slides, captions, docs). Instagram is read signed out only (see INSTAGRAM ROTATION). `content/social_schedule.json` one-off notes still apply; social_post.py prints "DO NOT POST TODAY" or a "SCHEDULE NOTE" when one applies.

# The Bay View Bulletin

Bay View's morning paper: bayviewbulletin.com

- `content/issues/YYYY-MM-DD.json`: one file per daily issue
- `content/directory.json`: Bay View business directory
- `build.py`: builds the static site into `docs/` (front-page layout v2; `--preview` writes to preview_v2/)
- `scripts/post_check.py`: post-publish check of the live site (images that could be upgraded, dead links, rule slips, phone/desktop layout); run after every push, fix, re-push
- `scripts/check_repeats.py`: flags stories, Buzz items and events that repeat earlier days (run before every publish); also a business that led a story in the last 7 days (Dec. 16)
- `content/x_sources.json`: Ben's private X list and the daily X searches (Nov. 17)
- `scripts/records.py`: public-records leads for Bay View (Legistar files, District 14 liquor licenses, property sales, building permits); run by the overnight gather (the morning run only if the overnight file says it didn't finish), verify before publishing
- `scripts/traffic_latest.sh`: yesterday's GoatCounter traffic for the daily run, from the "Traffic snapshot" workflow (`.github/workflows/traffic.yml`, ~2:41 a.m. CST). Dec. 6, 2026: the token is only the GOATCOUNTER_TOKEN repo secret; never put it in a prompt, file or commit
- `review/`: items held for editor review (never published)

Run `python3 build.py` after adding an issue, then commit and push.

## Repo map (Dec. 2026)
- `build.py`: builds the whole site from `content/` and `static/` into `docs/` (served by GitHub Pages). `--preview` writes `preview_v2/` instead (git-ignored).
- `content/`: the data (issues, directory, history, listings, guides, social queue and schedule, Instagram rotation, and so on). `static/`: photos, icons, link-preview images and the Facebook slides in `static/fb/`, copied into `docs/` as is. `docs/`: the built site; never edit it by hand.
- `scripts/` (all run as `python3 scripts/<name>.py ...`):
  - `check_repeats.py`: flags stories, Buzz items and events that repeat earlier days (before every publish), and a business in today's headline that led a story in the last 7 days unless the story has `repeat_ok` or shares a `thread` (Dec. 16).
  - `site_check.py`: checks the built `docs/` (CNAME, internal links and images, feed/sitemap/ics, story photos, news-outlet photo credits); fails on fewer than 4 news items without `short_reason` (Dec. 5) and on today's issue before 5:40 a.m. without `early_reason` (Dec. 7); warns on lead photos under 1000 px, headlines over 80 characters, neighbors' Facebook photos, a Sunday after 6:15 a.m. with no Reel queued or skipped, and a passed `vote_on` date with no result story in its `thread` (Dec. 16).
  - `post_check.py`: post-publish check of the live site (see POST-PUBLISH CHECK).
  - `records.py`: public-records leads (Legistar, District 14 liquor licenses, MPROP sales, building permits).
  - `weather.py`: the NWS weather tile and alerts.
  - `traffic.py`: yesterday's GoatCounter traffic (needs GOATCOUNTER_TOKEN; run by `.github/workflows/traffic.yml` with the repo secret). The daily run reads the result with `bash scripts/traffic_latest.sh`.
  - `site_events.py`: reads every directory website for schema.org events and dated lines.
  - `fetch_image.py`: saves a photo from an Instagram post, a web page's og:image or a direct image URL to `static/photos/`.
  - `geocode_listings.py`: adds lat/lon to real estate listings (U.S. Census geocoder).
  - `ig_rotation.py`: the day's signed-out Instagram check list and its records (see INSTAGRAM ROTATION).
  - `fb_feed.py`: logs the Facebook Pages-feed page names seen each morning and reports directory pages that never show up.
  - `social_post.py`: makes the Facebook carousel, Story frames and caption (`--weekend`, `--history`, `--spotlight`, `--realestate`).
  - `social_queue.py`: queues slides, Stories and (at most 2 a month) link posts for the Pages API.
  - `fb_publish.py`: publishes the queue through Meta's Pages API; run only by `.github/workflows/facebook.yml`.
  - `fb_queue_save.py` (Dec. 7, 2026): the workflow's save step; merges the run's queue statuses onto the newest main and retries the push, so a conflict with the daily run can't lose a "published" status and re-post it.
  - `social_reel.py`: the silent Sunday Reel (live since Dec. 6, 2026; prints a skip message only while `weekly.sunday.how` is "paused"; see REELS THROUGH THE PAGES API).
  - `make_og.py`: the 1200x630 link-preview images. `make_social.py`: the Facebook profile picture and cover.
- `.github/workflows/`: `facebook.yml` (Pages API publisher), `site-check.yml` (site_check on every push to main), `uptime.yml` (hourly: site up and HTTPS valid; the daily freshness check is the 6:45 a.m. live check task since Dec. 18), `tests.yml` (the test suite), `traffic.yml` (the GoatCounter snapshot, about 2:41 a.m. CST, token in the GOATCOUNTER_TOKEN secret), `fb-audit.yml` ("Facebook audit snapshot (read only)", GET requests only, monthly on the 1st and by hand).
- `tests/`: the offline test suite (below).
- `review/` (git-ignored): held items and social slides for editor review; never published.

## Tests
`python3 -m pytest -q tests` (needs `pip install pytest pillow fonttools imageio-ffmpeg`; about a minute). It runs offline, never posts anything and never writes to the real `content/` or `docs/`: it builds the site into a temporary copy and runs site_check.py and check_repeats.py on it, checks that social_queue.py refuses a third link post in a month (on temporary files), runs fb_publish.py's queue pass with the Graph API mocked (feed, link and story posts, never scheduled twice), checks that the Instagram list is the same for a given date, and checks records.py's table-readiness logic with the city portal mocked (empty permits table skipped, liquor and MPROP still run). Reel tests (Dec. 3): the paused default still skips, the encoder makes a 1080x1920 H.264 yuv420p 30 fps MP4 with no audio stream, the week's items use only social-safe issue photos, social_queue.py `--reel` queues (and refuses while paused), fb_publish.py runs the three-phase Reels flow and the Reel self-test against a mock; a full Reel build from the latest Sunday runs when rsvg-convert and the cached brand fonts are present (skipped otherwise, e.g. in GitHub Actions). Since Dec. 5-8 it also checks the four-item floor, the 5:40 a.m. publish gate and the Sunday Reel check (`test_four_items.py`, `test_publish_timing.py`), the queue-status merge with a real two-clone race (`test_fb_queue_save.py`), and traffic.py's retry on GoatCounter's one-off errors (`test_traffic.py`). GitHub Actions runs it on every push and pull request (`.github/workflows/tests.yml`). When you change a script's behavior on purpose, update its test in the same commit.

Story fields (optional): `correction` (text shown as a Correction note on the story and listed on /corrections.html), `correction_type: "update"` to label it Update instead, `updated` (YYYY-MM-DD, used as dateModified).

Site basics written by build.py (Nov. 17): 404.html, feed.xml (RSS), sitemap.xml, robots.txt, NewsArticle structured data on story pages, Event structured data on events.html.

Day fields (optional, Nov. 17): `briefing` = 3-5 items [{text, url}] for the homepage "Bay View in 60 seconds" box (if omitted, build.py writes one from the weather, lead story, tonight's event, top Buzz item and spotlight). The homepage also shows "This weekend" events automatically, "Earlier this week" stories on thin days (fewer than 6 news stories), and a smaller photo when the lead story is a Safety story.

Events and Buzz (Nov. 17): build.py writes events.ics (a subscribable calendar of every listed event), one .ics file per event in /ics/ with Apple/Outlook and Google "Add to calendar" links. Events without a flyer show a venue photo (Ben, Nov. 17: no text tiles). buzz.html shows the last 7 days; every day's Buzz also has its own page at /buzz/<date>.html, linked from "Earlier Buzz".

Content features (Nov. 17): `content/explainers.json` holds evergreen explainers (slug, title, dek, updated, topic, body, links, optional image), built at /explainer/<slug>.html and listed on /explainers.html; a story links one with `"explainer": "<slug>"`. /weekend.html lists every weekend event, plus the editor's picks from a day file's `weekend` field ({intro, picks: [{title, why}]}, titles matching event titles). /ask.html invites reader questions (the tip form prefilled with "Ask the Bulletin: "); stories with `"ask": true` are labeled Ask the Bulletin and listed there.

Back end (Nov. 17): `scripts/weather.py` (NWS API weather tile + alerts), `scripts/site_check.py` (run after build; also runs in GitHub Actions on every push), `.github/workflows/uptime.yml` (hourly: site up, HTTPS valid for 14+ days). build.py writes 640 px phone copies of photos to /photos/sm/ with srcset. The private admin dashboard lives on claude.ai, not in this public repo.

## DEC. 2, 2026 FIXES
- **Public records:** `scripts/records.py` now waits only for the liquor-license and MPROP tables. The city's building-permits table has sat empty on the data portal since late November, and waiting on it made the liquor and sales sections come back empty every morning. Permits are checked once and skipped if empty.
- **Social slides:** the cover slide's footer reads "Free every morning: bayviewbulletin.com", and the Story frames say "Read it free at bayviewbulletin.com" / "Every event at bayviewbulletin.com/events" (the Pages API can't add link stickers, so "Tap the link" was wrong). GoatCounter showed Facebook sending almost no visitors (1-2 clicks Nov. 13-Dec. 2), so the address now appears where people actually look.
- **Facebook captions and link posts (Ben chose "both"):** `content/social_schedule.json` "facebook_links" is "plain", so captions end with the address typed as plain text. Up to 2 real link posts a calendar month for the biggest stories: `python3 scripts/social_queue.py --link <story URL> <YYYY-MM-DDTHH:MM> "<message>"` (refuses a third; logged in "link_posts"; fb_publish.py posts kind "link" with the `link` field). First one: Dec. 2, Best of Milwaukee, 4:30 p.m.
- **Stories on time:** GitHub's 15-minute cron really fires about every 2 hours. The push-triggered "Facebook posts" run now saves the queue, then runs `fb_publish.py --wait-for-stories 180`, staying up to publish each Story due within 3 hours at its own time (job timeout 240 minutes).
- **Instagram:** "frequent_posts_7d" is 5 (was 3), so fewer accounts are checked every day.
- **Thin-day features (Ben):** "From the records" short stories when the records turn up something real, and a Friday "New on KK this week" roundup in "openings" (`"weekly": "newonkk"`). Rules in the daily-run instructions doc, section 6 (Regular features).

## DEC. 3, 2026 AUDIT PROPOSALS (Ben approved all)
- **"Updated" time:** day field `"updated_at": "5:20 a.m."`, written by the daily run at publish (and when a later push changes content). build.py shows it after the greeting; without it no time shows. Code rebuilds never move it.
- **Link previews for small photos:** `og_img()` in build.py gives a story or history page whose photo is under 1000 px wide the 1200x630 section card (or og-default.png) as og:image. The page keeps its photo.
- **Fonts:** self-hosted in `static/fonts/` (Fontsource Latin subsets, SIL OFL; license files alongside). `FONT_FACES` is prepended to v2.css; only Playfair is preloaded.
- **Thumbnails:** build.py writes 360 px copies of photos over 480 px wide to `photos/th/` and adds them to srcset; event thumbnails use `sizes="(max-width: 700px) 110px, 200px"`.
- **Phone menu:** the Search icon is the first item on phones (CSS `order:-1`).
- **`--warm-ink`** (#B04718 light, #F29A55 dark) for orange text on cream tints.
- **Contact email:** `CONTACT_EMAIL = "editor@bayviewbulletin.com"` (live Dec. 3; a Squarespace forward to Ben's Gmail) shows on About, Privacy and in the footer.

## DEC. 5, 2026: THE RUN IS SPLIT IN THREE (Ben approved)
Morning runs kept cutting the Instagram sweep "by time" and skipping the thin-day fills and upkeep, so the work is split:
- **Overnight gather** (scheduled task "Bay View Bulletin: overnight gather", about 2:47 a.m., on Ben's computer with Claude in Chrome): the signed-out Instagram rotation, `site_events.py`, `records.py`, Legistar and agenda checks, the officials' pages, and the calendars. It writes `content/overnight/<date>.json` (the date of the edition it feeds) and pushes by 4:20 a.m.
- **Morning run** (4:30 a.m., unchanged task): reads that file first, then only the overnight news, the Facebook Pages feed, the public groups Bay View Town Hall and Bay View Events & Other Shenanigans (facebook.com/groups/1895566320664278; restored Dec. 7, 2026), X, Reddit via Google and the tip sheet; writes, publishes, posts.
- **Weekly upkeep** (scheduled task "Bay View Bulletin: weekly upkeep", Mondays about 12:37 p.m.): directory upkeep, real estate (M3 lead list, agents' pages, DOR, commercial brokers) and the monthly license-map check.

`content/overnight/<date>.json` (this repo is public, so it holds only public, verifiable business, organizer and agency information: no private individuals' names, no Facebook content, no rumors or unconfirmed claims about anyone):
```
{"date": "YYYY-MM-DD", "finished_at": "3:58 a.m.",
 "instagram": {"opened": 80, "of": 80, "stopped_after": null, "warning": null},
 "events": [ <event objects in the day-file format, flyer already saved with fetch_image.py> ],
 "leads": [ {"kind": "opening|closing|menu|news|records|agenda|numbers|spotlight", "name": "...", "summary": "own words, facts only",
             "url": "source page or post", "date": "post/publish date", "image": "/photos/... or null", "verified": true|false} ],
 "fills": [ <ready-to-use From the records / On the agenda / By the numbers drafts, in the day-file item format> ],
 "skipped": ["what wasn't done and why"],
 "alerts": ["account-safety warnings or anything Ben must act on; the morning run puts these at the top of its finish message"]}
```
The morning run treats leads as leads: it re-checks anything unverified, applies the no-repeats rule, and still verifies publish dates. Files older than 14 days are pruned by the monthly cleanup.

**Four items a day (hard check):** from the Dec. 6 issue on, `site_check.py` fails when the newest issue has fewer than 4 non-held news items in `sections` (the spotlight counts) unless the day file has `"short_reason"` (why, and which fills were tried); then it only warns.

## PAGE COVER THROUGH THE API (Dec. 3, 2026)
`scripts/fb_cover.py` sets the Page cover to https://bayviewbulletin.com/social/fb-cover.png (from `scripts/make_social.py`): an unpublished photo upload, then `cover` with `no_feed_story`. Run it only by hand: the "Facebook posts (Pages API)" workflow with "set_cover" checked. Needs `pages_manage_metadata` on the Page token.

## POST-PUBLISH CHECK (daily-run duty; Ben, Nov. 18, 2026)
This step is part of the daily task. It runs right after the push in BUILD & PUBLISH and before the finish message, and it overrides the older rules noted below.

1. **Wait for the deploy.** Poll https://bayviewbulletin.com/ until it shows today's date (GitHub Pages usually takes 1-2 minutes).
2. **Run the checker:** `python3 scripts/post_check.py <date> --shots <scratchpad>/post`. It reports four parts: LIVE (pages and images return 200), IMAGES (stock photos, Facebook Buzz posts, events on the venue fallback, with any og:image it finds on the event's link), LINKS AND RULES (dead source links, deks of 120+ characters, event descs and kinds, long quotes, Buzz credits), and LAYOUT (phone 390 px and desktop 1280 px screenshots, broken images, horizontal scroll). Look at the screenshots yourself.
3. **Re-read every published item against the standing rules**, not only what the script flags: no repeats, quotes under 15 words with at most one per source, no private names, Buzz credit format, freshness (the publish date is on the page), and facts (dates, times, addresses, names) checked against the source.
4. **Upgrade images, in this priority order.** First the lead story and the other top stories, then the Buzz, then the spotlight, then events (today's and the weekend's first).
   - **Events (every one on the venue fallback):** try the event link's og:image, then the organizer's and performers' Instagram posts, then the venue's own post about the event. Use what fits after a contact-sheet look.
   - **Legal review (Ben, Nov. 28; overrides the lines below):** never use a news outlet's photo anywhere (site_check fails on it from the Nov. 29 issue on), including a screening promo copied from an outlet. Neighbors' Facebook group photos only when the photo itself is the story (site_check warns on each). Negative unconfirmed Buzz is held, never run as "unconfirmed". See `claude/bay-view-legal-review.md` and the instructions doc's sections 7 (Editorial rules) and 8 (Images).
   - **Film screenings (Ben, Nov. 18):** a screening may use the organizer's or venue's promo image even when it's a still from the movie, credited to that page. Example: the Nov. 18 Hanksgiving 'Burbs screening uses Milwaukee Record's image. Movie stills are still rejected for anything else.
   - **Facebook posts in public groups (Ben, Nov. 18; this overrides the old "Facebook photos can't be used" Buzz rule).** For a Buzz item from a public-group post, use the post's own photo only when the photo itself is the story (Nov. 28) and it shows no people or faces, no minors, no license plates and no house numbers.
     - Open the post in Chrome and click the photo to open the viewer.
     - Move the mouse off the image, then capture it with the computer tool's `zoom` and `save_to_disk`.
     - Convert it to JPEG in static/photos/.
     - Credit "<First name> <last initial>. via Bay View Town Hall (Facebook)" (or "via Bay View Events & Other Shenanigans (Facebook)" for that group) and set credit_url to the post.
     - Examples (Nov. 18): the Lime scooter in the Humboldt Park lagoon, and the Pup Stand on Oklahoma.
     - Don't use the Chrome tool to fetch the image URL itself; screenshots only.
   - Stock photos stay the last resort.
5. **Fix and re-push.** Fix anything clear-cut right away: a better photo, a broken link, a typo, a dek that's too long, a rule slip. For a fact that was wrong in a published story, use the corrections fields. Then re-run check_repeats.py, build.py and site_check.py, commit ("Bay View Bulletin: <date> post-publish fixes") and push.
6. **Time limit: 6:15 a.m. Central.** Work in the priority order above until 6:15. Anything left unchecked goes in the report.
7. **Report.**
   - **Finish message:** add a short "Post-publish check" section listing what was checked, what was fixed (e.g. "3 photos upgraded, 1 dead link removed") and what's left.
   - **Admin dashboard:** add these fields to today's runs.json row: `post_images_upgraded`, `post_links_fixed`, `post_rule_fixes`, `post_layout_issues`, `post_left` (the number of problems still open).

## HISTORY BANK (Ben, Nov. 18, 2026; replaces the daily MPL archive step)
The daily run NO LONGER opens the MPL Journal/Sentinel archive (the CountyCat sign-in never lasted until 4:30 a.m.). Instead:
- **Weekly session (Sundays, about 10 a.m. Central, its own scheduled task "Bay View Bulletin: weekly history bank"):**
  - It runs while Ben is awake. He signs in to CountyCat when the session pings him.
  - It banks 10 complete history items in `content/history_bank.json`: 7 dated ones for the coming Monday through Sunday, matched "on this day" first, plus 3 undated spares.
  - It crops archive page photos into static/photos/ (labeled "(public domain)" for pre-1931 pages).
  - It fills `content/archive_research.json` with spotlight backstory, then-and-now pairs and an anniversaries calendar.
- **Daily run, history item, in this order:**
  1. The bank entry whose `run_on` is today.
  2. A spare whose subject fits (e.g. the same week or month).
  3. Free web sources: Bay View Compass back issues on Issuu (issuu.com/bayviewcompass), the Bay View Historical Society's Historian newsletter PDFs (bayviewhistoricalsociety.org/wp-content/uploads/...), Urban Milwaukee, OnMilwaukee and Milwaukee Record history pieces, Encyclopedia of Milwaukee (emke.uwm.edu), MPL's free digital photo collections (mpl.org/special_collections/images), the Wisconsin Historical Society property records, and Chronicling America.
- **Before using a banked item:** re-check its subject against content/history.json (no repeats within 365 days) and read its notes. Then move it from `dated`/`spares` to `used` with the date it ran, and append it to content/history.json as usual.
- **Spotlights:** check `archive_research.json` > `spotlight_backstory` for the day's business. For the history item's `now` line, check `then_and_now`.
- **Finish message:** say whether the history item came from the bank, a spare or the free fallback, and how many banked items are left. If fewer than 2 dated items remain for the coming days, say so.
- **Never:** type a library card number, barcode, PIN or password; use paid archives; use the library archive for current news.

## FACEBOOK PROFILE SWITCH (daily-run duty; Ben, Nov. 20, 2026)
If Facebook in Ben's Chrome is acting as a different profile or Page (on Nov. 20 it was acting as the "Milwaukee Marquee" Page, so Feeds > Pages came back empty), the daily run has Ben's permission to switch Facebook back to **Ben's own personal profile** with the Claude in Chrome tools, then read the feed as usual.
- How: open the profile menu (round profile picture, top right), choose "See all profiles", pick Ben's personal profile, then reload facebook.com/?filter=pages&sk=h_chr and check that page posts appear.
- Only switch back to Ben's personal profile. Don't switch to any other profile or Page, change settings, or post, react, follow or message.
- If the switch asks for a password, a code or any other sign-in step, stop, skip the feed and say so in the finish message. Never type credentials.
- In the finish message, say that the profile was switched and which profile or Page Facebook had been on.

## INSTAGRAM ROTATION (Ben, Nov. 28, 2026; replaces the Nov. 27 flyer-only limit)
The scripted pushState sweep (Nov. 25-27, signed in as the now-disabled @bayviewbulletin) stays retired. Instead, every directory business with an Instagram handle is checked every 3 days, **signed out of every Instagram account** (log out first; skip Instagram for the day if that fails):
- `python3 scripts/ig_rotation.py <date>` prints today's list: the event-flyer accounts in `content/ig_rotation.json` every day, then frequent posters (5+ posts in the 7 days before their last visit, since Dec. 2; `--record <handle> <n> ...` after each sweep, so they move in and out on their own), then any accounts missed last time, then one third of the directory's other handles (about 65-80 accounts, capped at 80, roughly 40-45 minutes). `--count <shortcode> ...` decodes post dates.
- Open each profile with the browser's navigate tool, one ordinary page load at a time, 20-30 seconds apart. No scripts that loop through profiles, no pushState jumps, no hashtag pages.
- Stop at the first login wall, "Try again later" or suspicious-activity notice, then run `python3 scripts/ig_rotation.py <date> --stopped-after <last handle opened>` so the rest goes first next time. If the whole list was done, run `--finished`.
- **Tiers (Ben, Nov. 29):** `--restricted <handle>` puts 21+ age-gated profiles in "skip" (never listed; they can't be read signed out). Accounts with 0 posts on 2 visits in a row, and accounts whose posts reliably also appear in the Facebook Pages feed (`--fb <handle> <yesterday's IG posts> <how many were in the feed>`; 4+ visits, 6+ posts compared, 80%+), drop to a weekly check. `--tiers` lists them. Instagram-only businesses never become mirrors.
- **Pages feed log (Nov. 29):** `scripts/fb_feed.py record <date> "<Page name>" ...` logs the page names seen in the Feeds > Pages view each morning (content/fb_feed_seen.json); from Dec. 13, `scripts/fb_feed.py report` lists directory Facebook pages that never showed up, for Ben to follow himself.
- Handle fixes from Nov. 21 stay in the directory (Goodkind @goodkindbayview, McLaughlin & Hayes @mhhatmilmke; @bay_view_fitness and @gingerzmke removed).

## NOV. 25, 2026 UPDATES (Ben)
- **Lead and thin days:** weather leads only when a story has `"urgent": true` (snow emergency, storm warning). Non-urgent weather and `"citywide"` stories never lead. A day file can set `"lead": {"kind": "buzz" | "spotlight" | "event" | "story", "title": "..."}`; without it, on days with no leadable story, build.py leads with the first confirmed Buzz item with a real (non-stock) photo, then the spotlight, then today's event with a flyer. The right column fills with a Buzz item and today's events when there are fewer than 3 side headlines, and the "Top news" ticker hides with fewer than 3 different headlines.
- **Opened & closed tracker:** `content/openings.json` → /openings.html (More page, footer, homepage strip of the 3 newest). Entry: `{date, status: opened|coming|closing|closed|seasonal|moved|renamed, name, address, note, url, source}`.
- **City Hall this week (Mondays):** a "development" story with `"weekly": "cityhall"` is pinned at the top of the City Hall page. Story bodies can now hold bullet lists: a paragraph whose lines all start with "- ".
- **Seasonal guides:** `content/guides.json` → /guide/<slug>.html and /guides.html. Fields: slug, title, dek, tease, updated, season {start, end} (homepage tease while in season), image, intro, sections [{heading, intro, items [{name, when, where, text, url, source}]}], outro. `"status": "planned"` + `publish_by` keeps a guide off the site (listed as "coming later"). Planned: fish fry (by Feb. 10, 2027), patios and beer gardens (by May 1, 2027).
- **Event photos (Ben, Nov. 26):** an event without its own flyer shows a photo of the business itself: directory entries carry `"photo": {src, alt, credit, credit_url}` (the business's own Instagram/website photo of its space, saved as /photos/vn-<slug>.jpg; no logos, no customers' faces), matched to events by address or name in build.py (`dir_photo`) and social_post.py (`venue_photo`). Add one whenever an event venue lacks it. Seeded Nov. 26 for 17 businesses.
- **Social photos (Nov. 26):** weekend carousels use the organizer's flyer (/photos/ev-* or /photos/event-*), else the venue's directory photo when it's the business's own or Wikimedia (news outlets' photos stay off social), else a typographic panel. The weekend cover is a collage of the picks' photos (3+ needed; otherwise the first pick's photo). A venue's own promo that uses a still from the movie its event is themed on (Lost Whale's Elf pop-up) is fine; set `"social_image": false` on an event to keep its image off social. make_og.py installs `brotli` if it's missing (fresh containers lack it, and fonts won't load without it).
- **Always source photos (Ben, Nov. 26):** every social slide gets a real photo. social_post.py prints `NEEDS PHOTO` for any slide that would fall back to a text panel; fix each by adding `"social_image": {src, credit, credit_url}` to that story, Buzz item, history item or event (the business's or agency's own photo, its directory photo, Wikimedia, or the Bulletin's own), then rerun. Agencies' own graphics (WisDOT, City of Milwaukee, Milwaukee County) count as first-hand. The closing card has a large logo, an "Inside today" panel (up to 4 lines, including the in-season guide), and a follow/tip line.
- **Social schedule (Ben, Nov. 27, after a best-practices review; standing plan in `content/social_schedule.json` "weekly"):** daily carousel at 7:00-7:15 a.m. (8 a.m. Sat/Sun) plus two Stories (`story-01.jpg` cover, `story-02.jpg` today's events; 1080x1920, posted as Facebook Stories through the API, which can't add link stickers, so the frames carry the site address); Tue `--history` "Bay View then" carousel (noon); Wed `--spotlight` carousel naming the business in plain text (noon); Thu `--weekend` (11 a.m.); Fri `--realestate` (noon, and only while a home or condo is live: the script exits otherwise, same rule as the homepage block); Sun `scripts/social_reel.py <date>` "This week in Bay View" Reel (6 p.m.; silent 9:16 MP4 from the week's social-safe photos; queued before the Sunday daily post since Dec. 7). Every post is queued for the Pages API (scripts/social_queue.py); nothing is posted from a browser or Ben's personal account (Ben, Nov. 28). The Sunday Reel was paused Nov. 28-Dec. 5 and is live again since Dec. 6. On Tuesdays the daily carousel leaves out the history slide and on Wednesdays the spotlight slide. **Facebook links:** Meta limits many Pages to 2 link posts a month. Since Dec. 2 `"facebook_links"` is `"plain"`: captions end with the address typed as plain text, plus up to 2 real link posts a month (see DEC. 2, 2026 FIXES). `"exempt"` would put the link in a first comment; `"unknown"` (the fallback if Meta flags links) leaves it out.
- **Social posts (v2, Nov. 25 evening):** `python3 scripts/social_post.py <date> [--weekend]` writes a 4:5 carousel, review/social/<date>[-weekend]/01.jpg ... NN.jpg (cover with the lead photo and headline, story slides, a Today in Bay View events table, the Buzz, history, and a closing "read the full Bulletin" slide), plus caption.txt (the Facebook caption). Photos go on social only when they come from the business itself, Wikimedia/public domain or the Bulletin; news outlets' photos get a typographic panel instead. Posting steps are in the daily task (BUILD & PUBLISH step 5). `scripts/make_social.py` makes the profile picture and Facebook cover in static/social/.
- **Homepage order (Ben, Nov. 26):** tiles → Bay View in 60 seconds → lead + side headlines → in-season guide tease → the day's news blocks (and "Earlier this week", full width when it's the only block) → Today in Bay View → Buzz bar → follow box (Facebook) → This weekend → Business spotlight (full-width band: photo left, intro and gallery right) → On the market (only when a home is listed) → tip prompt → Opened & closed → History → search box. Event cards without a flyer use the venue's directory `photo` only when it's the business's own or Wikimedia (`OWN_PHOTO`, same rule as social); news-outlet photos in the directory are skipped there.
- **Homepage polish (Nov. 26):** on phones "Bay View in 60 seconds" sits below the lead (desktop unchanged); event strips fade at the right edge with a → button while there's more to scroll; two cards in one strip never share a stand-in photo (`ALT_FALLBACKS`); the thin-day side column skips a Buzz item that's also an event card; "Earlier this week" lists Bay View top stories first and citywide ones last; the Top news ticker pauses 2.5 s before it starts moving.
- **Homepage spotlight (Nov. 26):** the spotlight block shows a large photo, the dek, the article's opening paragraph (up to 60 words) and three gallery photos, so it fills its column.
- **Small fixes:** weather tile reads "Now …" / "Today: …"; stock photos are captioned "Stock photo:"; event flyers have alt text; venue fallback photos are served from /photos/venues/ instead of Wikimedia; section label pages that duplicate a menu page (food-drink, city-hall, business-spotlight) redirect to it, and label pages underline the right menu item.

## REAL ESTATE (Nov. 25, 2026)

Ben's decisions: track new Bay View listings and feature them; residential and commercial; sources are agents' and brokers' own public posts and listing pages (never Zillow, Redfin, Realtor.com or Homes.com); photos only with the listing agent's OK (agents in realestate_sources.json photo_permission).

- `content/listings.json`: one entry per property. Fields: id, kind (home|condo|multi|land|commercial), deal (sale|lease|sale or lease), status (active|price_cut|pending|sold|off_market), address, price, price_num, beds, baths, sqft, note (our own words, 1-2 sentences), url (agent/broker post or listing page), listed_by (brokerage or agent), source, first_seen, last_checked, optional open_house [{date, time}], sold {date, price}, image {src, alt, credit} (credit like "Jane Doe, Shorewest, on Instagram"). Optional top-level "market": {median_list, homes_for_sale, median_days, as_of, source, url}. Update entries instead of duplicating; mark pending/sold when a listing changes; drop off_market items after 30 days.
- `content/realestate_sources.json`: where to look (brokerage pages, agents' social accounts to add as found, commercial brokers, public records).
- Site: `/real-estate.html` (menu item "Real Estate"), homepage "On the market" block (open houses this week, listings first seen in the last 7 days, price cuts; hidden when empty, and since Nov. 26 hidden until at least one home is for sale, so commercial-only lists don't show). The "Real Estate" menu item is hidden the same way (build.py `HOMES_LISTED`) and comes back on its own with the first live home or condo listing; the page itself stays up and linked from the footer and /submit-listing.html, search index. Notable sales: commercial and 4+ unit sales from scripts/records.py go in as status "sold"; never name private homeowners or buyers.
- Daily stories about real estate still go in sections.realestate (tag "Listings" keeps them off the ticker).
### Real estate tracking routine (Ben, Nov. 25: best practices)
- Weekly (the Monday weekly upkeep task since Dec. 5; daily before that): diff the M3 Realty Bay View listing reports (Metro MLS, refreshed nightly; homes, condos, single-family, multi-family) against content/listings.json to catch new listings, price changes, pending and back-on-market. **Lead list only (Ben, Nov. 26):** IDX data is for consumers' personal, non-commercial use, so publish a listing or change only after the listing agent or brokerage shows it on its own page or social post (or it comes through Submit your listing), and link that page, never the IDX page. If it can't be confirmed, skip it; then agents' and brokerages' Facebook/Instagram posts for open houses and "just listed" announcements.
- Weekly (Mondays): commercial brokers' pages; Wisconsin DOR property sales search (recorded sales in 53207, last 7 days); BizTimes real estate sales tracker; Urban Milwaukee's Plats and Parcels (Sundays); agent pages that post rarely (e.g. Andrew's Realty).
- Monthly: GMAR's housing report for the Milwaukee County context line.
- Dedupe by address + unit (use the MLS number as id when known). "Sold" only when the sale is recorded or the agent posts it.
- Fair housing: describe the property, never who should live there ("perfect for families", "ideal for singles", "walk to church" and similar are out).
- Photos: only from agents listed in realestate_sources.json "photo_permission" (Ben asks them); otherwise the OpenStreetMap locator map (never stock photos).
- Locator maps (Nov. 25): listing cards without a permitted photo show a small OpenStreetMap map with a pin (build.py `re_map`, `RE_MAPS = True` to turn on/off). Needs lat/lon: run `python3 scripts/geocode_listings.py` after adding listings (U.S. Census geocoder). Tiles load from tile.openstreetmap.org in the reader's browser, credited on each card and on the page.
- Interactive map (Ben, Nov. 26): the top of /real-estate.html has a Leaflet map of every live listing with lat/lon (build.py `re_bigmap`; blue = homes and condos, orange = commercial; pins at the same address are grouped into one popup). Ben is fine with maps on real estate; he only didn't want one for events.
- Submissions (Nov. 25): /submit-listing.html sends agents and sellers to the tip form prefilled with "Listing submission: ". Tip-sheet rows starting with that phrase are listing submissions: verify against the listing page or the M3 report, add to listings.json, and use attached photos only when the submitter chose the "Yes" photo option (that is the photo permission; credit "<agent>, <brokerage>" and add the agent to realestate_sources.json photo_permission).
- Social (Nov. 27): Fridays, `python3 scripts/social_post.py <date> --realestate` builds the "on the market" carousel (review/social/<date>-realestate/); schedule it for about noon. It runs only while a home or condo is live on the site (it exits otherwise) and when there's something new; if it exits, skip it.

## FACEBOOK POSTING THROUGH THE PAGES API (Ben, Nov. 27, 2026)
Goal: no browser acts in Ben's personal Facebook account to post. Meta's official Pages API does the posting from GitHub Actions.
- `scripts/social_queue.py <slides dir> <YYYY-MM-DDTHH:MM Central> [--stories]` copies the numbered slides (and story frames) to `static/fb/<folder>/` (served at /fb/<folder>/) and appends entries to `content/social_queue.json` with the FACEBOOK caption. Folders older than 14 days are pruned.
- `.github/workflows/facebook.yml` runs `scripts/fb_publish.py` on every push that changes the queue (after a 90-second wait for Pages to deploy) and every 15 minutes from about 5 a.m. to 2 p.m. Central. Feed posts are scheduled with `scheduled_publish_time` (or published at once if under 11 minutes away); Stories can't be scheduled, so each is published by the first run at or after its time. Status, post id or error are written back to the queue ("[skip ci]" commit) by `scripts/fb_queue_save.py` (Dec. 7, 2026; it replaced `git pull --rebase`, whose conflicts with the daily run lost the Dec. 4 and Dec. 5 Story statuses and re-posted them). An "error" entry is never retried by itself: set it back to "queued" and push only when it's still timely.
- Error "Cannot call API for app ... on behalf of user ..." (OAuthException code 200, Dec. 6, 2026) is not an expired token: Meta has stopped the app from acting for Ben's account. Ben checks the app dashboard (developers.facebook.com) and Facebook Settings > Business Integrations, then remakes the Page token.
- Secrets: `FB_PAGE_ID` and `FB_PAGE_TOKEN` (a long-lived Page token with pages_manage_posts and pages_read_engagement, from Ben's own Meta developer app). Until both exist the script does nothing, (set Nov. 28; "publisher" is "api").
- Live since Nov. 28, 2026 (app "Bay View Bulletin Poster", app id 1853317069125243, access to The Bay View Bulletin Page only; the Page token is meant to be made from a long-lived user token so it does not expire unless Ben changes his password or removes the app. On Dec. 3, 2026 the token saved Nov. 28 turned out to be short-lived: it expired Dec. 2 at 10 a.m. PT with OAuth error 190/463, and that morning's posts failed. Ben remade it Dec. 3 with the "Extend Access Token" step in the Access Token Debugger before the GET call. After any token change, paste the new Page token into the Access Token Debugger: "Expires" must say "Never"). Self-test: run the workflow by hand with "selftest" checked; it schedules a post 7 days out and deletes it.
- If a queue entry comes back "error", the daily run does NOT fall back to posting it through Business Suite: it reports the error at the top of the finish message and leaves it (no posting from a browser or Ben's personal account). If the error says the token is invalid or expired (e.g. after Ben changes his Facebook password or removes the app), the Page token has to be remade the same way (Graph API Explorer with the Bay View Bulletin Poster app, Bulletin Page only; long-lived user token; GET 1454123357784815?fields=access_token; me/accounts returns nothing for this Page because it sits in a business portfolio) and saved again as FB_PAGE_TOKEN.
- Reels: paused (Ben, Nov. 28: no posts from his personal account or any browser). They come back only once fb_publish.py publishes them through the Pages API and a private test passes. Business Suite posting is retired; `"browser_posting": "never"` in content/social_schedule.json. The API code is built and the private test passed (Dec. 3, below); Sunday Reels resume Dec. 6.

## REELS THROUGH THE PAGES API (built Dec. 3, 2026; private test passed Dec. 3; live from Sunday Dec. 6)
Ben, Dec. 3: the Sunday "This week in Bay View" Reel has **no music**: a silent video with large on-screen text. The private self-test passed on Dec. 3 (uploaded as a DRAFT, processed, copyright check clean, deleted), and Ben approved it, so weekly.sunday.how is `"queue for that time"` (6 p.m.). Only Ben pauses it again.
- **Build:** `python3 scripts/social_reel.py <Sunday date> --build` writes `review/social/<date>-reel/`: `reel.mp4` (1080x1920, H.264 High, yuv420p, 30 fps, closed 2-second GOPs, about 25-40 s, no audio stream at all), `poster.jpg` (the cover frame), `caption.txt` and the frames `f01.jpg` ... for review. Without `--build`, while paused, it prints the skip message (the daily run's Sunday step is unchanged). It needs ffmpeg (or installs `imageio-ffmpeg`).
- **What's in it:** a cover (a collage of the week's photos), then 4-6 items from the 7 day files ending that Sunday: up to 3 Bay View lead stories (not citywide), up to 2 confirmed Buzz items (no stock photos), 1 weekend pick and the week's spotlight, each 5 s with 0.6 s crossfades, then the closing card. Frames reuse social_post.py's `cover`, `story`, `cta` and `story_frame` (the Story look), with "THIS WEEK IN BAY VIEW" on top and "Read it free at bayviewbulletin.com" on every frame. Photos come only from the issue files' own image fields and only when `photo_ok` allows them on social; never news outlets' photos, never directory or outside photos. Fewer than 4 items: the script says skip.
- **Silent track fallback:** Meta's spec lists AAC audio settings but doesn't say audio is required. If the private test shows Meta rejects an audio-less Reel, rebuild with `--silent-track` (a silent 48 kHz stereo AAC track; still no music).
- **Queue:** `python3 scripts/social_queue.py --reel review/social/<date>-reel <YYYY-MM-DDTHH:MM>` copies `reel.mp4` and `poster.jpg` to `static/fb/<date>-reel/` (served at https://bayviewbulletin.com/fb/<date>-reel/reel.mp4) and adds a `"kind": "reel"` entry with a `video` field. It refuses while the Reel is paused unless `--even-if-paused` (only with Ben's OK). Each Reel is about 5-8 MB in git; the folder is pruned after 14 days like the slides.
- **Publish:** fb_publish.py runs Meta's three-phase Reels flow (developers.facebook.com/docs/video-api/guides/reels-publishing, checked Dec. 3): `POST /{page-id}/video_reels upload_phase=start` returns `video_id` and `upload_url`; `POST` to that rupload.facebook.com URL with headers `Authorization: OAuth <token>` and `file_url: <the MP4 on the site>` (Meta fetches it; the host must allow facebookexternalhit, and robots.txt allows /fb/); `POST /{page-id}/video_reels upload_phase=finish video_id=... description=<caption>` with `video_state=SCHEDULED` and `scheduled_publish_time` when publish_at is over 11 minutes away (Meta: 10 minutes to 29 days), else `PUBLISHED`. Status, `video_id` and `post_id` (Meta's post_id if returned, else the video id) go back to the queue. Same token and permissions as the photo posts (pages_manage_posts, pages_read_engagement; Meta also lists pages_show_list). Meta allows 30 API Reels per Page per 24 hours.
- **Private test (passed Dec. 3, 2026; rerun only with Ben's OK):** Actions > "Facebook posts (Pages API)" > Run workflow with "reel_selftest" checked (or `python3 scripts/fb_publish.py --reel-selftest` with the secrets set). It uploads the 6-second silent test clip `static/fb/selftest/reel.mp4` (https://bayviewbulletin.com/fb/selftest/reel.mp4; it must be live, so build and push first), finishes it as an unpublished **DRAFT** Reel (`--scheduled` instead schedules it 28 days out), reads the video's upload, processing and publishing status for up to 3 minutes (this is where a rejected format or missing audio shows up), then deletes the video. Nothing appears on the Page. It ends with "reel self-test: OK" or "NOT OK"; if the delete fails it says so, and the draft must be deleted by hand in Business Suite. After it passes, the next step (Ben's call) is one real Reel, then `weekly.sunday.how` back to "queue for that time".

## DEC. 16, 2026 PERSONA AUDIT FIXES (Ben approved the small fixes)
- **Calendar links:** `ev_end()` in build.py takes the end time from the listing's own range ("8 pm-12 am", "3-6 pm"); only a listing with no end gets 2 hours. Applies to the Google links and the .ics files.
- **Duplicate events:** build.py drops exact repeats in a day file (same day, time, place and title). site_check.py warns when two listings share a day, start time and place under different titles; keep the better one.
- **Winter parking explainer:** a Streets & parking tile about the winter or night rules, and a story about them with no `explainer` of its own, link `/explainer/winter-parking-and-snow.html`.
- **Archive:** a day with no edition gets a "No edition this day." line on /archive.html.
- **Buttons:** `.btn` text stays visible inside story bodies (the About page's tip button showed as a blank box).
- Tests: `tests/test_persona_fixes.py`.

## DEC. 16, 2026 PERSONA AUDIT: BIGGER CHANGES (Ben: "Do all 8")
- **Story threads:** a story about an ongoing project gets `"thread": "<key>"` (or a list of keys). Names live in `content/threads.json` (key: the plain-words name readers see). Every story in a thread with 2 or more stories shows a "Follow this story" list of all the steps, and older steps get a "Newer on this story" link at the top. Use an existing key when the story continues one; add a key to threads.json for a new project.
- **Results after previews (daily-run rule):** a story that previews a vote or hearing sets `"vote_on": "YYYY-MM-DD"` and a `thread`. After that date, report the result in a new story in the same thread. If the result isn't posted yet, put the thread in the newest day file's `"results_pending": {"<key>": "why"}` and look again the next morning. site_check.py warns for 14 days until a result story runs.
- **Repeats of a business:** check_repeats.py flags a business (from the directory, openings.json and spotlights) in today's headline that already led a story in the last 7 days. If the story is a real follow-up, add `"repeat_ok": "what's new"`.
- **Kids tags on events:** build.py tags listings "Kids OK" or "All ages" from the kind and wording; set `"kids": "Kids OK"`, `"All ages"` or `"no"` on an event to override. The events page has a "With kids" filter (`/events.html#kids`), the weekend page has a "With kids" row, and the homepage weekend teaser always includes one kid-friendly pick per weekend day when there is one.
- **Front page:** one "Bay View in 60 seconds" brief, right after the tiles, on every screen size. The "new since your last visit" box stays up for the whole edition and lists every new story.
- **Old editions:** /issues/<date>.html pages get a bar saying which edition you're reading, with links to today's front page and the archive, and no ticker.
- **Dates on stories:** every story page shows "Published in the Bulletin <date> · Source: <outlet>, <date>".
- **City Hall page:** /section/city.html also collects stories with civic tags, a `thread` or a `vote_on`, and links the explainer "How Milwaukee's Common Council works, and how to reach Bay View's alder".
- **Feed and bookmarks:** the site's RSS links go to /rss.html, a plain page that explains how to use the feed (an XSLT-styled feed.xml was tried first, but current Chrome no longer runs XSLT; feed.xml itself is unchanged). The homepage "Add to your home screen" link becomes "Bookmark us (Ctrl+D or ⌘D)" on computers.
- **New guide:** "Winter break with kids" (Dec. 19 to Jan. 3).
- Tests: `tests/test_persona_bigger.py`.

## DEC. 16, 2026 PERSONA AUDIT, PASS 2 (Ben: "go with your picks")
- **Start here:** /start.html for new neighbors, linked from the homepage's follow box, the footer and every story page. It points only to the site's own pages and explainers.
- **AI line in the footer:** every page says editions are put together with AI tools under the editor's rules, linking /about.html#how.
- **60 seconds fill-in:** if the day file's `briefing` leaves out a weather or snow story, or a top-section vote result in a `thread`, the build adds it at the front (5 items max). The lead story still stays out (Ben, Dec. 8).
- **Coming up:** a homepage list of dated items in the next 21 days: `vote_on` previews, MPS breaks, guide season starts, openings.json entries with `"expected": "YYYY-MM-DD"`, and any `"coming_up": [{"date", "text", "url"}]` in the day file.
- **Openings:** groups are Just opened (last 30 days), Closing soon, On the way, Recently opened, Recently closed, and "Announced, no news in six months" for `coming` entries older than 183 days. An entry can carry `"checked": "YYYY-MM-DD"` (shown as "Last checked") and `"expected"` (feeds Coming up). Homepage strip names link.
- **Guides:** a guide item can carry `"until": "YYYY-MM-DD"`; after that day it moves to an "Already happened" list at the end. Guides tease on the homepage from 7 days before their season, and each guide links the others in season (or starting within 14 days).
- **Schools:** multi-day breaks say when class starts again; month names follow AP style ("May 28", "June 15").
- **Kids tags:** an "all ages" listing starting 6 p.m. or later isn't tagged unless it says kids or families.
- **Weekend page:** sorted by day, then start time.
- **Venue photos:** an address shared by several directory businesses (the Lincoln Warehouse) no longer picks one of their photos; the venue name has to match.
- **City Hall pin:** once the week's preview has an update (`correction_type: "update"`), the pin shows the update, and the pinned story isn't listed twice.
- **Corrections page:** updates (new facts, like a vote result) are listed apart from corrections.
- **Archive:** each edition lists its top three headlines.
- **Captions:** an image whose alt text says rendering, drawing, illustration, site plan or map is captioned "Image:".
- **Weather tile:** says "This morning" (or `utilities.weather.as_of`) instead of "Now".
- **Snow emergency (daily-run field):** `utilities.snow_emergency` = `{"status": "declared" or "none", "text", "as_of", "href"}`. "declared" takes over the parking tile; "none" adds "No snow emergency as of ...".
- **Stop rule for the persona audit:** stop when every persona scores 9 or more two passes in a row with no major problems.
- Tests: `tests/test_persona_pass2.py`.

- Stylesheet version: every page links `/assets/v2.css?v=<hash>`, where the hash comes from the CSS itself (`CSS_VER` in build.py). Change the CSS and the address changes, so returning readers never see new sections unstyled from a cached copy.

## DEC. 16, 2026 PERSONA AUDIT, PASS 3
- **Homepage weekend line:** weekend chips run in time order. Wednesday to Friday, if "Bay View in 60 seconds" has room, it adds "This weekend with kids" naming the kids guide in season and linking it.
- **Later in the day:** today's event chips carry `data-end` (end time in minutes, from the listing's range; a listing with only a start counts 2 hours). After noon Chicago time on the edition's own date, the greeting reads "From this morning's edition:" and listings that have ended move to the end, dimmed and marked "ended".
- **Missed days:** when 1 to 6 days have no edition before today's, the homepage shows "Since our last edition" with the missed dates and up to 3 stories from the last edition (this replaces the thin-day "Earlier this week" box).
- **Openings strip:** entries dated after the last edition get a "New" tag; if none, the heading says "no changes since" that edition.
- **Events page:** each day's listings are sorted by start time, and a line under the filters says what is showing ("Showing: Friday · With kids (12 listings)").
- **Weekend page:** a box links the kids guide, naming the guide items dated that Saturday or Sunday.
- **Story updates the same day:** a story page's "Updated" shows the edition's `updated_at`; set it to the new time when you change the day file after publishing.
- Tests: `tests/test_persona_pass2.py` (the `test_pass3_*` tests).

### PASS 4 (Dec. 16, 2026 persona audit)

- Safety section page opens with a "Who to call" box (911, MPD non-emergency, District 6 station and meeting) and says the date of the newest safety story.
- Events page: no separate Family button (With kids covers it), a pointer to the kids guide when With kids is on, today's ended events fade and say "ended", and the "Showing" line sits above the list.
- Home page: the weather tile switches to the forecast after noon, the schools tile says when classes restart after a multi-day break, and a missed-day note links to the catch-up box.
- Story "More about" links are styled as links.

### PASS 5 (Dec. 16, 2026 persona audit)

- Home: a "basics" line right under the tiles (Start here, Who to call, Your alder, the city's garbage and recycling lookup); after 5 p.m. the weather tile leads with tonight's forecast.
- Events: today's ended events move to the end of today's list.
- The catch-up box and the City Hall page show a preview's result update; on the City page an updated preview sits below the results.
- Archive rows for quiet editions show the lead and spotlight, not the greeting. Buzz links say "visit their site" when they don't go to a social post.

### PASS 6
- Story pages say what the site is under the headline; link lists are titled "Links for this story"; a second or third "Follow this story" timeline folds up.
- Buzz links to a social page (not a post) say "visit their page".
- Weather tile: after 5 p.m. the line under tonight's forecast shows `utilities.weather.tonight` when the day file sets it.
- Safety box names the next District 6 meeting (D6_MEETINGS) and "Where things stand" lines (SAFETY_STATUS), each until its date.
- Archive and the home gap note give the reason in NO_EDITION_WHY. Openings rows show "Added" and "Not rechecked yet". Older editions don't show tracker notes checked after their date.
- Start page puts Safety and garbage day second and third; the home basics line adds "With kids this weekend" (/weekend.html#kids).
- Events: with Free only and With kids on, the kids-guide pointer names a guide item marked "free" (until its "until" date). Kids guides link Events with kids and School days off under the intro. Guide items with "tease": false stay out of the weekend teaser. "Everyone welcome" counts as all ages (daytime rule still applies).
- Updated previews can carry "update_url"; the story page and catch-up box link it.

## JAN. 1, 2027 AUDIT FIXES (Ben: "Fix everything, please")

- **Links in story text:** `[label](https://...)` and `[label](/story/...)` both work. Site check fails on any page where the raw code shows.
- **Recaps never lead:** a story with `"weekly"`, `"recap": true` or a "roundup" tag can't be the lead, whatever the day file says; the build takes the next Bay View story, and a citywide story only when everything else new that day is a recap. Editions before Jan. 1, 2027 keep the lead they ran with. Site check warns when the day file names a recap.
- **Kids' outings:** `content/family_outings.json` holds dated family outings a short drive away (`title`, `added`, `checked`, `dates` {"2027-01-02": "9:30 am-4:30 pm"}, `where`, `link`, `desc`, `price`, optional `image`, `image_credit`, `image_credit_url`). Each joins Events and the weekend page, tagged "Short drive" and "Kids OK", from its `added` date until it's over, up to 13 days ahead. From Thursday on, site check warns when fewer than 3 kids listings are left for the weekend.
- **Prices:** an event's `"price"` ("$12", "Free", "$10; kids free") shows on the listing; `"not posted"` shows "Price not posted". With neither a price field nor a price in the words, the listing says so. Site check lists weekend events without one.
- **Explainers and guides:** `"updates": [{"date", "text", "source", "url"}]` shows a "What's changed" box; set `"updated"` the same day. Explainers also list our latest stories that link them. Site check warns when a story links an explainer last updated before that day.
- **Where votes stand:** `content/civic.json`. `"status"` is keyed by story address (`name`, `state` "open" or "decided", `as_of`, `text`, `source`, `url`, `recheck`) and shows on that story as "Where it stands" and, while open, under "Still undecided" on the City Hall page. `"dates"` (`date`, `text`, `url`) fills "Dates ahead" there and the next ones in Coming up. Site check warns when `recheck` has passed.
- **Directory:** search box, type filters and a Closed list. Closures come from `content/openings.json`; when the tracker spells a shop differently, add `"directory": "<name in directory.json>"`, and `"directory_label"` ("Taproom closed") when only part of it closed.
- **Site search** also matches words inside stories.
- **Tests:** `tests/sample_content/` is a frozen copy of the Dec. 16, 2026 content. Tests about one day's front page use the `sample_site` fixture; tests of lasting behavior use `any_site` (today's content and the frozen copy). Don't update the frozen copy to match the news. New tests: `tests/test_january_audit.py`, `tests/test_md_links.py`.
- **Second round (same day, after re-scoring):** civic.json `"decided"` (`date`, `text`, `url`) fills "Just decided" on the City Hall page for 45 days. Explainers can carry `"short"`, a list shown on top as "The short version". Recaps are labeled "Weekly recap". Homes say "New" for two days. "Earlier this week" skips headlines that say tonight or today. Buzz says when today has none. Directory search treats KK as Kinnickinnic.
