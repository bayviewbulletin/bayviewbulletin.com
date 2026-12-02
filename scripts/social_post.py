"""Make the day's Facebook post (Facebook only since Nov. 27, 2026): a branded 4:5 carousel (1080x1350 slides) and two captions.

    python3 scripts/social_post.py 2026-11-25            # morning post (every day)
    python3 scripts/social_post.py 2026-11-26 --weekend  # Thursday weekend-guide post
    python3 scripts/social_post.py 2026-11-28 --realestate  # Friday "On the market in Bay View" post (only with a home listed)
    python3 scripts/social_post.py 2026-12-01 --history     # Tuesday "Bay View then" post
    python3 scripts/social_post.py 2026-12-02 --spotlight   # Wednesday business spotlight post
Every run also writes story-01.jpg (cover) and story-02.jpg (today's events) as 1080x1920 Facebook Stories.
Weekly Reel (Sundays): scripts/social_reel.py.
Weekly plan (Ben, Nov. 27, 2026): daily carousel 7:00-7:15 a.m. (8 a.m. Sat/Sun) + Stories; Tue history; Wed spotlight;
Thu weekend (about 11 a.m.); Fri real estate (about noon, only while a home or condo is live on the site); Sun Reel (6 p.m.).

Writes review/social/<stem>/01.jpg, 02.jpg, ... (upload them in order as one post) and review/social/<stem>/caption.txt
(the FACEBOOK caption). <stem> is the date, plus "-weekend".
review/ is git-ignored.

Design (Ben, Nov. 25 v2; see claude/bay-view-bulletin-brand.md):
- Slide 1 (cover): the lead story's photo full-bleed with the headline; it's what stops the scroll and is the grid thumbnail.
- Story slides: photo on top, section label, headline, one-line dek, credit. Events slide: a time/title/venue table.
- Last slide: where to read the rest (bayviewbulletin.com).
- 4:5 portrait; text stays 72 px in from the edges, inside Instagram's 3:4 grid crop.
Content rules (Ben, Nov. 25): post only what's on the site. Never held items, Safety stories, unconfirmed Buzz or private
people's names. Photos are used on social only when they come from the business/organizer itself (its Instagram or
website), Wikimedia Commons / public domain, or the Bulletin's own; news outlets' photos are left off social
(the slide gets a typographic panel instead), and every photo carries its credit.
"""
import datetime as dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_og  # noqa: E402
from make_og import font, mark, ROOT  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter, ImageOps  # noqa: E402

make_og.FONTS.setdefault("serif_r", "source-serif-4/files/source-serif-4-latin-400-normal")
make_og.FONTS.setdefault("sans_r", "source-sans-3/files/source-sans-3-latin-400-normal")
make_og.FONTS.setdefault("sans_sb", "source-sans-3/files/source-sans-3-latin-600-normal")

W, H, M = 1080, 1350, 72
PAPER, INK, MUTED, RULE, SOFT = "#FFFFFF", "#121212", "#5C6066", "#E3E1DC", "#F6F4EF"
LAKE, WARM, LAKE_SOFT, WARM_SOFT, BUZZ, HOT = "#1F4E79", "#C9541F", "#E8EFF6", "#FBEDE3", "#FFE14D", "#D7261E"
SITE = "bayviewbulletin.com"
OK_PHOTO = re.compile(r"instagram|website|wikimedia|commons|cc by|cc0|public domain|bay view bulletin|department of transportation|city of milwaukee|milwaukee county", re.I)


# ---------- helpers ----------
def wrap(draw, text, fnt, maxw):
    """Wrap by measured pixel width; keeps 'Dec. 15'-style pairs together."""
    text = re.sub(r"\b([A-Z][a-z]{2,4}\.) (\d)", "\\1\u00a0\\2", text)
    lines, cur = [], ""
    for w in text.split(" "):
        t = (cur + " " + w).strip()
        if draw.textlength(t.replace("\u00a0", " "), font=fnt) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return [l.replace("\u00a0", " ") for l in lines]


def fit_block(draw, text, key, sizes, maxw, maxlines):
    for s in sizes:
        f = font(key, s)
        ls = wrap(draw, text, f, maxw)
        if len(ls) <= maxlines:
            return f, s, ls
    f = font(key, sizes[-1])
    ls = wrap(draw, text, f, maxw)[:maxlines]
    ls[-1] = ls[-1].rstrip(" ,;:") + "…"
    return f, sizes[-1], ls


def text_lines(draw, xy, lines, fnt, size, fill, lead=1.22):
    """Draw lines on a baseline grid; returns the y just below the block."""
    x, y = xy
    step = round(size * lead)
    for i, ln in enumerate(lines):
        draw.text((x, y + size + i * step), ln, font=fnt, fill=fill, anchor="ls")
    return y + size + (len(lines) - 1) * step + round(size * 0.32)


def tracked(draw, xy, text, fnt, fill, track=2, anchor="ls"):
    """Letter-spaced label."""
    x, y = xy
    if anchor == "rs":
        x -= sum(draw.textlength(c, font=fnt) + track for c in text) - track
    for c in text:
        draw.text((x, y), c, font=fnt, fill=fill, anchor="ls")
        x += draw.textlength(c, font=fnt) + track
    return x


def photo_ok(img):
    return bool(img and img.get("src") and OK_PHOTO.search(img.get("credit", "")))


def load_photo(src):
    for base in ("static", "docs"):
        p = ROOT / base / src.lstrip("/")
        if p.exists():
            return Image.open(p).convert("RGB")
    return None


def place_collage(im, srcs, box, gap=8):
    """Weekend cover (Ben, Nov. 26): a collage of the picks' photos. 2-5 images: a top row of 2 and a bottom row of the rest."""
    phs = [p for p in (load_photo(s) for s in srcs) if p is not None][:5]
    if len(phs) < 2:
        return False
    x0, y0, x1, y1 = box
    rows = [phs[:2], phs[2:]] if len(phs) > 2 else [phs]
    rh = ((y1 - y0) - gap * (len(rows) - 1)) // len(rows)
    im.paste(Image.new("RGB", (x1 - x0, y1 - y0), "#FFFFFF"), (x0, y0))
    for r, row in enumerate(rows):
        cw = ((x1 - x0) - gap * (len(row) - 1)) // len(row)
        for c, ph in enumerate(row):
            cell = ImageOps.fit(ph, (cw, rh), centering=(0.5, 0.35))
            im.paste(cell, (x0 + c * (cw + gap), y0 + r * (rh + gap)))
    return True


def place_photo(im, src, box, contain=False):
    x0, y0, x1, y1 = box
    ph = load_photo(src)
    if ph is None:
        return False
    bw, bh = x1 - x0, y1 - y0
    if contain:  # flyers: show the whole flyer on a darkened, blurred bed of itself
        bed = ImageOps.fit(ph, (bw, bh)).filter(ImageFilter.GaussianBlur(28))
        bed = Image.blend(bed, Image.new("RGB", (bw, bh), "#000000"), 0.35)
        ph.thumbnail((bw - 40, bh - 40))
        bed.paste(ph, ((bw - ph.width) // 2, (bh - ph.height) // 2))
        im.paste(bed, (x0, y0))
    else:
        im.paste(ImageOps.fit(ph, (bw, bh), centering=(0.5, 0.45)), (x0, y0))
    return True


def credit_on_photo(im, draw, box, text, prefix="Photo: "):
    x0, y0, x1, y1 = box
    f = font("sans_r", 20)
    t = prefix + text
    while draw.textlength(t, font=f) > (x1 - x0) - 2 * M and len(t) > 20:
        t = t[:-2].rstrip() + "…"
    grad = Image.linear_gradient("L").resize((x1 - x0, 90)).point(lambda v: int(v * 0.6))
    im.paste(Image.new("RGBA", (x1 - x0, 90), "#000000"), (x0, y1 - 90), grad)
    draw.text((x1 - M, y1 - 22), t, font=f, fill="#FFFFFF", anchor="rs")


def header(draw, im, date_label):
    draw.rectangle([0, 0, W // 2, 12], fill=LAKE)
    draw.rectangle([W // 2, 0, W, 12], fill=WARM)
    im.alpha_composite(mark(56), (M, 40))
    draw.text((M + 72, 82), "The Bay View Bulletin", font=font("plate", 38), fill=INK, anchor="ls")
    tracked(draw, (W - M, 80), date_label.upper(), font("sans_b", 20), MUTED, 2, anchor="rs")
    draw.line([(M, 116), (W - M, 116)], fill=INK, width=2)
    draw.line([(M, 122), (W - M, 122)], fill=INK, width=1)


def footer(draw, left, right, arrow=False):
    draw.line([(M, H - 92), (W - M, H - 92)], fill=RULE, width=2)
    draw.text((M, H - 48), left, font=font("sans_sb", 24), fill=MUTED, anchor="ls")
    x = W - M
    if arrow:  # a drawn arrow: the brand fonts have no arrow glyph
        y = H - 56
        draw.line([(x - 30, y), (x - 2, y)], fill=LAKE, width=4)
        draw.polygon([(x, y), (x - 12, y - 9), (x - 12, y + 9)], fill=LAKE)
        x -= 44
    draw.text((x, H - 48), right, font=font("sans_b", 24), fill=LAKE, anchor="rs")


def text_height(draw, item, key, sizes, maxlines, dek_lines=3):
    """Height of the kicker + headline (+ dek) block, used to size the photo above it."""
    f, s, ls = fit_block(draw, item["title"], key, sizes, W - 2 * M, maxlines)
    h = 22 + s + (len(ls) - 1) * round(s * 1.16) + round(s * 0.32)
    if item.get("dek"):
        f2, s2, l2 = fit_block(draw, item["dek"], "serif_r", [34, 32, 30], W - 2 * M, dek_lines)
        h += 6 + s2 + (len(l2) - 1) * round(s2 * 1.3) + round(s2 * 0.32)
    return h


def kicker(draw, xy, label, color, chip=None):
    f = font("sans_b", 24)
    x, y = xy
    if chip:  # Buzz: red label on yellow, as on the site
        w = sum(draw.textlength(c, font=f) + 2 for c in label) + 22
        draw.rectangle([x, y - 27, x + w, y + 9], fill=chip)
        tracked(draw, (x + 12, y), label, f, color, 2)
        return
    draw.rectangle([x, y - 19, x + 8, y + 1], fill=color)
    tracked(draw, (x + 20, y), label, f, color, 2)


def new():
    im = Image.new("RGBA", (W, H), PAPER)
    return im, ImageDraw.Draw(im)


# ---------- slides ----------
def cover(item, date_label, kick):
    im, dr = new()
    header(dr, im, date_label)
    th = text_height(dr, item, "serif_b", [62, 58, 54, 50, 46], 4, 0)
    bottom = max(700, min(940, H - 92 - 56 - th - 66))
    box = (0, 146, W, bottom)
    if item.get("collage") and place_collage(im, [c["src"] for c in item["collage"]], box):
        names = list(dict.fromkeys(re.sub(r" (website|on Instagram)$", "", c["credit"].split(" (")[0]) for c in item["collage"]))
        credit_on_photo(im, dr, box, ", ".join(names), "Photos: ")
    elif photo_ok(item.get("image")) and place_photo(im, item["image"]["src"], box, item.get("contain")):
        credit_on_photo(im, dr, box, item["image"]["credit"])
    else:  # typographic cover
        dr.rectangle(box, fill=LAKE)
        dr.text((M, 430), "Bay View", font=font("plate", 104), fill="#FFFFFF", anchor="ls")
        dr.text((M, 540), item.get("sub", "in 60 seconds"), font=font("serif_i", 78), fill="#DCE7F2", anchor="ls")
        tracked(dr, (M, 640), date_label.upper(), font("sans_b", 30), BUZZ, 3)
    y = bottom + 64
    kicker(dr, (M, y), kick, WARM)
    f, s, ls = fit_block(dr, item["title"], "serif_b", [62, 58, 54, 50, 46], W - 2 * M, 4)
    text_lines(dr, (M, y + 22), ls, f, s, INK, 1.16)
    # Dec. 2, 2026: the site's address on the cover, not just the closing slide. Facebook has sent
    # almost no visitors (captions carry no link), and most people never swipe to the last slide.
    footer(dr, f"Free every morning: {SITE}", item.get("footer", "Swipe for more"), arrow=item.get("footer") is None)
    return im


def story(item, date_label, n, total):
    im, dr = new()
    header(dr, im, date_label)
    th = text_height(dr, item, "serif_b", [56, 52, 48, 44], 3)
    bottom = max(660, min(900, H - 92 - 56 - th - 66))
    box = (0, 146, W, bottom)
    has = photo_ok(item.get("image")) and place_photo(im, item["image"]["src"], box, item.get("contain"))
    if has:
        credit_on_photo(im, dr, box, item["image"]["credit"])
        y = bottom + 64
    else:  # no usable photo: a tinted panel with the section name set large, and bigger type below it
        bottom = 560
        dr.rectangle((0, 146, W, bottom), fill=item.get("tint", LAKE_SOFT))
        col = item.get("color", LAKE)
        f0, s0, l0 = fit_block(dr, item["label_big"], "plate", [110, 96, 84], W - 2 * M, 1)
        dr.text((M, bottom - 64), l0[0], font=f0, fill=col, anchor="ls")
        dr.line([(M, bottom - 34), (M + 120, bottom - 34)], fill=col, width=6)
        im.alpha_composite(mark(96), (W - M - 96, 146 + 48))
        y = bottom + 70
    kicker(dr, (M, y), item["kicker"], item.get("color", LAKE), item.get("chip"))
    hs, ds = ([56, 52, 48, 44], [34, 32, 30]) if has else ([68, 62, 56, 50], [40, 38, 36, 34])
    f, s, ls = fit_block(dr, item["title"], "serif_b", hs, W - 2 * M, 3 if has else 4)
    y = text_lines(dr, (M, y + 22), ls, f, s, INK, 1.16)
    if item.get("dek"):
        f2, s2, l2 = fit_block(dr, item["dek"], "serif_r", ds, W - 2 * M, 3 if has else 6)
        text_lines(dr, (M, y + 10), l2, f2, s2, MUTED, 1.32)
    footer(dr, f"{n} / {total}", item.get("more", SITE))
    return im


def events_slide(evs, date_label, n, total):
    im, dr = new()
    header(dr, im, date_label)
    dr.rectangle((0, 146, W, 346), fill=WARM_SOFT)
    dr.text((M, 262), "Today in Bay View", font=font("plate", 70), fill=WARM, anchor="ls")
    tracked(dr, (M, 312), f"{len(evs['all'])} THINGS TO DO · HIGHLIGHTS", font("sans_b", 22), MUTED, 2)
    y, tcol = 392, 210
    fw = font("sans_b", 28)
    # first pass: measure rows, then spread the spare height between them
    heights = []
    for ev in evs["rows"]:
        wl = wrap(dr, ev["when"], fw, tcol - 28)[:2]
        ft, st, lt = fit_block(dr, ev["title"], "serif_b", [36, 34, 32], W - 2 * M - tcol, 2)
        heights.append(max(st + (len(lt) - 1) * round(st * 1.15) + round(st * 0.32) + 40, st + (len(wl) - 1) * 32 + 12) + 48)
    spare = (H - 92 - 40 - y) - sum(heights)
    pad = max(0, min(36, spare // max(1, 2 * len(heights))))
    for ev in evs["rows"]:
        y += pad
        wl = wrap(dr, ev["when"], fw, tcol - 28)[:2]
        ft, st, lt = fit_block(dr, ev["title"], "serif_b", [36, 34, 32], W - 2 * M - tcol, 2)
        # time and title share the first baseline, so every row lines up
        base = y + st
        for i, l in enumerate(wl):
            dr.text((M, base + i * 32), l, font=fw, fill=WARM, anchor="ls")
        yy = text_lines(dr, (M + tcol, y), lt, ft, st, INK, 1.15)
        dr.text((M + tcol, yy + 24), ev["where"].split(",")[0], font=font("sans_r", 26), fill=MUTED, anchor="ls")
        y = max(yy + 40, base + (len(wl) - 1) * 32 + 12) + 22 + pad
        dr.line([(M, y), (W - M, y)], fill=RULE, width=1)
        y += 26
        if y > H - 300:
            break
    footer(dr, f"{n} / {total}", f"Every event: {SITE}/events")
    return im


def cta(inside, total):
    """Closing card (Ben, Nov. 26: less empty space, bigger logo)."""
    im, dr = new()
    dr.rectangle((0, 0, W, H), fill=LAKE)
    dr.rectangle([0, 0, W // 2, 12], fill="#8DBDE3")
    dr.rectangle([W // 2, 0, W, 12], fill=WARM)
    im.alpha_composite(mark(280), ((W - 280) // 2, 96))
    dr.text((W / 2, 492), "Read the full Bulletin", font=font("plate", 76), fill="#FFFFFF", anchor="ms")
    dr.text((W / 2, 572), SITE, font=font("serif_b", 54), fill=BUZZ, anchor="ms")
    dr.text((W / 2, 628), "Link on our Facebook Page", font=font("sans_sb", 30), fill="#DCE7F2", anchor="ms")
    # "Inside today" panel
    px0, py0, px1 = M, 684, W - M
    rows = inside[:4]
    py1 = py0 + 92 + 66 * len(rows)
    dr.rounded_rectangle((px0, py0, px1, py1), radius=18, fill="#2B5C8C")
    lab, f = "INSIDE TODAY", font("sans_b", 24)
    tracked(dr, (px0 + 44, py0 + 58), lab, f, "#DCE7F2", 3)
    y = py0 + 92
    for line in rows:
        dr.ellipse((px0 + 46, y + 22, px0 + 60, y + 36), fill=BUZZ)
        f2, s2, l2 = fit_block(dr, line, "serif_r", [36, 34, 32, 30], px1 - px0 - 130, 1)
        dr.text((px0 + 82, y + 42), l2[0], font=f2, fill="#FFFFFF", anchor="ls")
        y += 66
    # follow + tips line
    yb = py1 + max(92, (H - 150 - py1) // 2)
    dr.text((W / 2, yb), "Follow The Bay View Bulletin on Facebook", font=font("sans_sb", 30), fill="#FFFFFF", anchor="ms")
    dr.text((W / 2, yb + 48), "Got a tip? Send it at bayviewbulletin.com", font=font("sans_r", 28), fill="#DCE7F2", anchor="ms")
    dr.text((W / 2, H - 96), "Free every morning by 6:30. No ads, no paywall.", font=font("sans_sb", 26), fill="#8DBDE3", anchor="ms")
    dr.text((W / 2, H - 52), f"{total} / {total}", font=font("sans_sb", 22), fill="#8DBDE3", anchor="ms")
    return im


# ---------- content ----------
SEC_LABEL = {"top": ("NEWS", "News", LAKE, LAKE_SOFT), "openings": ("FOOD & DRINK", "Food & Drink", WARM, WARM_SOFT),
             "development": ("CITY HALL", "City Hall", LAKE, LAKE_SOFT), "streets": ("STREETS", "Streets", LAKE, LAKE_SOFT),
             "schools": ("SCHOOLS", "Schools", LAKE, LAKE_SOFT), "parks": ("PARKS", "Parks", WARM, WARM_SOFT),
             "help": ("WAYS TO HELP", "Ways to help", WARM, WARM_SOFT), "realestate": ("REAL ESTATE", "Real estate", LAKE, LAKE_SOFT),
             "fishfry": ("FISH FRY", "Fish fry", WARM, WARM_SOFT), "pets": ("PETS", "Pets", WARM, WARM_SOFT),
             "sports": ("SPORTS", "Sports", LAKE, LAKE_SOFT), "remembrances": ("REMEMBRANCE", "Remembrance", MUTED, SOFT),
             "protests": ("COMMUNITY", "Community", LAKE, LAKE_SOFT)}


def stories(d):
    return [(k, s) for k, sec in d["sections"].items() for s in sec
            if not s.get("hold") and k != "safety" and s.get("tag") != "Safety"]


def ev_hour(e):
    m = re.search(r"(\d{1,2})(?::(\d\d))?\s*(am|pm)", e["when"], re.I)
    if not m:
        return 99
    return int(m.group(1)) % 12 + (12 if m.group(3).lower() == "pm" else 0) + int(m.group(2) or 0) / 60


def si(x):
    """Slide photo (Ben, Nov. 26: always source photos): an item's "social_image" override (the business's own,
    Wikimedia or the Bulletin's photo, for items whose site photo is a news outlet's), else its site image."""
    return x.get("social_image") or x.get("image")


def daily(d):
    st = stories(d)
    news = [(k, s) for k, s in st if k != "spotlight"]
    spot = next((s for k, s in st if k == "spotlight"), None)
    wd = dt.date.fromisoformat(d["date"]).weekday()  # Nov. 27: Tue history and Wed spotlight get their own posts
    spot_slide = spot if wd != 2 else None
    lead = next(((k, s) for k, s in news if photo_ok(s.get("image")) and not s.get("citywide")), news[0] if news else None)
    slides = []
    if lead:
        kick = "TODAY'S TOP STORY" if lead[0] == "top" else SEC_LABEL.get(lead[0], SEC_LABEL["top"])[0]
        slides.append(("cover", {"title": lead[1]["title"], "image": si(lead[1])}, kick))
    for k, s in [x for x in news if not lead or x[1] is not lead[1]][:2]:
        kk, big, col, tint = SEC_LABEL.get(k, SEC_LABEL["top"])
        slides.append(("story", {"title": s["title"], "dek": s.get("dek"), "image": si(s),
                                 "kicker": ("CITYWIDE · " if s.get("citywide") else "") + kk, "label_big": big, "color": col, "tint": tint}))
    if spot_slide:
        img = spot["social_image"] if isinstance(spot.get("social_image"), dict) else next(
            (g for g in [spot.get("image")] + spot.get("gallery", []) if photo_ok(g)), spot.get("image"))
        slides.append(("story", {"title": spot["title"].replace("Spotlight: ", ""), "dek": spot.get("dek"), "image": img,
                                 "kicker": "BUSINESS SPOTLIGHT", "label_big": "Spotlight", "color": WARM, "tint": WARM_SOFT, "more": f"{SITE}/spotlight"}))
    today = [e for e in d.get("events", []) if e["day"].startswith("Today")]
    if today:
        timed = sorted([e for e in today if ev_hour(e) < 99], key=ev_hour)
        slides.append(("events", {"rows": (timed or today)[:5], "all": today}))
    bz = next((b for b in d.get("buzz", []) if not b.get("unconfirmed") and not b.get("hold")), None)
    if bz:
        slides.append(("story", {"title": bz["headline"], "dek": None, "image": si(bz), "kicker": "THE BAY VIEW BUZZ",
                                 "label_big": "The Buzz", "color": HOT, "chip": BUZZ, "tint": "#FFF6C2", "more": f"{SITE}/buzz"}))
    h = d.get("history") if wd != 1 else None
    if h and len(slides) < 7:
        slides.append(("story", {"title": h["title"], "dek": h.get("text") or f'From {h.get("year", "the archives")}.',
                                 "image": si(h), "kicker": "BAY VIEW HISTORY", "label_big": "History", "color": LAKE,
                                 "tint": LAKE_SOFT, "more": f"{SITE}/history"}))
    n = len(news)
    inside = [f"{n} news stor{'y' if n == 1 else 'ies'}" + (f" · {len(today)} things to do today" if today else ""),
              f"Spotlight: {spot['title'].replace('Spotlight: ', '')}" if spot else "",
              "The Bay View Buzz · Bay View history"]
    return slides[:7], inside_extra(d, [x for x in inside if x])


def venue_photo(e):
    """The venue's own photo from content/directory.json ("photo"), matched by address or name (Nov. 26)."""
    import re as _re
    where = e.get("where", "")
    w_addr = _re.sub(r"\W", "", where.lower())
    venue = where.split(",")[0].strip().lower()
    for b in json.loads((ROOT / "content/directory.json").read_text()):
        ph = b.get("photo") or {}
        if not ph.get("src"):
            continue
        cr = ph.get("credit", "").lower()
        if not any(k in cr for k in ("on instagram", "website", "wikimedia", "public domain", "bulletin")):
            continue  # news outlets' photos stay off social (Nov. 25 rule)
        addr = _re.sub(r"\W", "", b.get("address", "").lower())
        name = b["name"].lower()
        if (addr and addr in w_addr) or (venue and (venue == name or (len(name) > 5 and (venue in name or name in venue)))):
            return ph
    return None


def weekend_count(d):
    """Events on the coming (or current) Friday-Sunday only."""
    day = dt.date.fromisoformat(d["date"])
    fri = day + dt.timedelta(days=(4 - day.weekday()) % 7) if day.weekday() < 4 else day - dt.timedelta(days=day.weekday() - 4)
    labels = {(fri + dt.timedelta(days=i)).strftime("%a. %b. ") + str((fri + dt.timedelta(days=i)).day) for i in range(3)}
    return sum(1 for e in d.get("events", []) if e.get("day", "").replace("Today, ", "") in labels)


def inside_extra(d, lines):
    """Closing-card list (Nov. 26): what's on the site today, plus the in-season guide."""
    gf = ROOT / "content/guides.json"
    if gf.exists():
        gs = json.loads(gf.read_text())
        gs = gs.get("guides", gs) if isinstance(gs, dict) else gs
        for g in gs:
            se = g.get("season") or {}
            if g.get("status") != "planned" and se.get("start", "9") <= d["date"] <= se.get("end", "0"):
                lines.append(g.get("short") or g["title"].replace("Bay View holiday guide", "Holiday guide"))
                break
    if not any("Buzz" in x for x in lines):
        lines.append("The Bay View Buzz · Bay View history")
    return lines[:4]


def weekend(d):
    w = d.get("weekend") or {}
    evs = {e["title"].lower(): e for e in d.get("events", [])}
    picks = [(pk, evs.get(pk["title"].lower())) for pk in w.get("picks", [])]
    picks = [(pk, e) for pk, e in picks if e][:5]
    if not picks:
        sys.exit("No weekend picks in the day file; write the 'weekend' field first.")

    def img(e):
        # Social photos (Ben, Nov. 26): the organizer's own flyer or promo (saved as ev-*/event-*; a venue's own promo that
        # uses a still from the movie its event is themed on is fine), else the venue's own photo from the directory.
        # News photos (news-*, n-*) and events flagged "social_image": false get a typographic panel.
        if isinstance(e.get("social_image"), dict):
            return e["social_image"]
        src = e.get("image") or ""
        base = src.rsplit("/", 1)[-1]
        if src and e.get("social_image") is not False and base.startswith(("ev-", "event-")):
            return {"src": src, "credit": e["where"].split(",")[0] + " (organizer's flyer) on Instagram"}
        if not src or base.startswith(("news-", "n-")):
            ph = venue_photo(e)
            if ph:
                return {"src": ph["src"], "credit": ph.get("credit", e["where"].split(",")[0])}
        return None
    cov_e = next((e for _, e in picks if img(e)), None)
    imgs = [img(e) for _, e in picks if img(e)]
    cov = {"title": f"{len(picks)} picks for the weekend in Bay View",
           "image": img(cov_e) if cov_e else None, "contain": True,
           "collage": imgs if len(imgs) >= 3 else None}
    slides = [("cover", cov, "WEEKEND PICKS")]
    for pk, e in picks:
        im = img(e)
        slides.append(("story", {"title": e["title"], "dek": f'{e["day"].replace("Today, ", "")} · {e["when"]} · {e["where"].split(",")[0]}. {pk.get("why", "")}'.strip(),
                                 "image": im, "contain": True, "kicker": e.get("kind", "Event").upper(), "label_big": e.get("kind", "Event"),
                                 "color": WARM, "tint": WARM_SOFT, "more": f"{SITE}/weekend"}))
    return slides[:7], inside_extra(d, [f"Every event this weekend ({weekend_count(d)})" if weekend_count(d) else "Every event this weekend"])


def first_sentence(text, limit=125):
    t = re.sub(r"\s+", " ", text or "").strip()
    m = re.match(r"(.+?[.!?])(\s|$)", t)
    t = m.group(1) if m else t
    return t if len(t) <= limit else t[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def paras(body):
    return [p.strip() for p in re.split(r"\n\s*\n", body or "") if p.strip()]


def dir_entry(name):
    name = (name or "").lower().replace("spotlight: ", "").strip()
    for b in json.loads((ROOT / "content/directory.json").read_text()):
        if b["name"].lower() == name:
            return b
    return None


def history_post(d):
    """Tuesday "Bay View then" carousel (Ben, Nov. 27): cover with the history photo, a slide per extra photo with a
    line from the story, and a "Now" slide with the directory business's own photo when the address is a business."""
    h = d.get("history")
    if not h:
        sys.exit("No history item in the day file; skip the history post.")
    pics = [g for g in [si(h)] + h.get("gallery", []) if photo_ok(g)]
    slides = [("cover", {"title": h["title"], "image": pics[0] if pics else si(h), "sub": "then"}, f'BAY VIEW HISTORY · {h.get("year", "")}'.strip(" ·"))]
    ps = paras(h.get("body"))
    for i, g in enumerate(pics[1:3]):
        slides.append(("story", {"title": first_sentence(ps[i + 1] if i + 1 < len(ps) else h.get("text", "")), "dek": None, "image": g,
                                 "kicker": f'THEN · {h.get("year", "")}'.strip(" ·"), "label_big": "History", "color": LAKE, "tint": LAKE_SOFT, "more": f"{SITE}/history"}))
    now = h.get("now") or {}
    b = dir_entry(now.get("name")) if now.get("name") else None
    ph = (b or {}).get("photo")
    if ph and OK_PHOTO.search(ph.get("credit", "")):
        slides.append(("story", {"title": f'Now: {b["name"]}', "dek": b.get("address"), "image": ph, "kicker": "NOW",
                                 "label_big": "Now", "color": WARM, "tint": WARM_SOFT, "more": f"{SITE}/directory"}))
    return slides[:6], ["The whole story on our History page", f"{SITE}/history"]


def spotlight_post(d):
    """Wednesday business spotlight carousel (Ben, Nov. 27): the spotlight's own photos, one line each, business tagged in the caption."""
    spot = next((s for k, s in stories(d) if k == "spotlight"), None)
    if not spot:
        sys.exit("No spotlight in the day file; skip the spotlight post.")
    pics = [g for g in [spot.get("image")] + spot.get("gallery", []) if photo_ok(g)]
    name = spot["title"].replace("Spotlight: ", "")
    slides = [("cover", {"title": name, "image": pics[0] if pics else spot.get("image"), "sub": "spotlight"}, "BUSINESS SPOTLIGHT")]
    ps = paras(spot.get("body"))
    for i, g in enumerate(pics[1:5]):
        slides.append(("story", {"title": first_sentence(ps[i + 1] if i + 1 < len(ps) else spot.get("dek", "")), "dek": None, "image": g,
                                 "kicker": "BUSINESS SPOTLIGHT", "label_big": "Spotlight", "color": WARM, "tint": WARM_SOFT, "more": f"{SITE}/spotlight"}))
    return slides[:6], [f"The full spotlight on {name}", f"{SITE}/spotlight"]


def homes_live():
    """Mirror of the site rule (Ben, Nov. 26-27): real estate shows (and gets a social post) only while a home or condo is live."""
    L = json.loads((ROOT / "content/listings.json").read_text())
    return any(it.get("kind") != "commercial" and it.get("status") not in ("sold", "off_market") for it in L.get("items", []))


def story_frame(slide, top_line, bottom_line):
    """9:16 Story (1080x1920): the 4:5 slide on a lake-blue frame, with room at the bottom for a link sticker."""
    fr = Image.new("RGB", (W, 1920), LAKE)
    dr = ImageDraw.Draw(fr)
    dr.text((W // 2, 120), top_line, font=font("sans_b", 40), fill="#FFFFFF", anchor="ms")
    fr.paste(slide.convert("RGB"), (0, 170))
    dr.text((W // 2, 1600), bottom_line, font=font("serif_b", 44), fill=BUZZ, anchor="ms")
    return fr


def re_items(date):
    """Saturday real estate carousel: open houses in the next 8 days, then listings first seen in the last 7 days, then price cuts."""
    L = json.loads((ROOT / "content/listings.json").read_text())
    day = dt.date.fromisoformat(date)
    end = (day + dt.timedelta(days=8)).isoformat()
    live = [it for it in L.get("items", []) if it.get("status") not in ("sold", "off_market")]
    oh = [it for it in live if any(date <= o.get("date", "") <= end for o in it.get("open_house") or [])]
    new = [it for it in live if it not in oh and 0 <= (day - dt.date.fromisoformat(it.get("first_seen", date))).days <= 7]
    cut = [it for it in live if it not in oh + new and it.get("status") == "price_cut"]
    homes = [it for it in oh + new + cut if it.get("kind") != "commercial"]
    comm = [it for it in oh + new + cut if it.get("kind") == "commercial"]
    return (homes[:4] + comm[:2])[:6], L.get("market")


def re_facts(it):
    bits = [it.get("price") or "Price on request"]
    bits += [f'{it["beds"]} bd'] if it.get("beds") else []
    bits += [f'{it["baths"]} ba'] if it.get("baths") else []
    if it.get("sqft"):
        bits.append(f'{int(it["sqft"]):,} sq. ft.' if str(it["sqft"]).isdigit() else str(it["sqft"]))
    return " · ".join(bits)


def realestate(d):
    if not homes_live():
        sys.exit("No home or condo is live on the site yet (the Real Estate menu item and homepage block are hidden); skip the real estate post.")
    items, mk = re_items(d["date"])
    if not items:
        sys.exit("No new listings, open houses or price cuts this week; skip the real estate post.")
    first_img = next((it["image"] for it in items if photo_ok(it.get("image"))), None)
    slides = [("cover", {"title": f"{len(items)} Bay View listings to see this week", "image": first_img, "sub": "on the market"}, "REAL ESTATE")]
    for it in items:
        oh = next((o for o in it.get("open_house") or [] if o.get("date", "") >= d["date"]), None)
        kick = ("OPEN HOUSE " + dt.date.fromisoformat(oh["date"]).strftime("%a. %b. %-d").upper()) if oh else \
               ("FOR LEASE" if it.get("deal") == "lease" else "PRICE CUT" if it.get("status") == "price_cut" else "COMMERCIAL" if it.get("kind") == "commercial" else "NEW LISTING")
        slides.append(("story", {"title": it["address"], "dek": f'{re_facts(it).rstrip(".")}. {it.get("note", "")} Listing: {it.get("listed_by", "").rstrip(".")}.',
                                 "image": it.get("image") if photo_ok(it.get("image")) else None, "kicker": kick, "label_big": "Real estate",
                                 "color": LAKE, "tint": LAKE_SOFT, "more": f"{SITE}/real-estate"}))
    inside = ["Every Bay View listing we track", f"{SITE}/real-estate"]
    return slides[:7], inside


def fb_link_line(lead_in="The full Bulletin is free every morning."):
    """Facebook links (Ben, Nov. 27): Meta limits many Pages to 2 link posts a month. content/social_schedule.json
    "facebook_links": "exempt" puts the link in the first comment (written to first_comment.txt); "plain" (Ben, Dec. 2) types
    the address as plain text in the caption; otherwise no link at all,
    and readers use the website link in the Page's intro (and the URL on the closing slide)."""
    sf = ROOT / "content/social_schedule.json"
    mode = (json.loads(sf.read_text()).get("facebook_links") if sf.exists() else None) or "unknown"
    if mode == "exempt":
        return f"{lead_in} Link in the first comment.", mode
    if mode == "plain":  # Ben, Dec. 2, 2026: type the address as plain text (no link attachment)
        return f"{lead_in} Read it at {SITE}.", mode
    return f"{lead_in} The link is in our Page's intro.", mode


def captions(d, weekend_mode, re_mode=False, mode=None):
    fbl, _ = fb_link_line()
    if mode == "history":
        h = d["history"]
        body = f'Bay View then: {h["title"]}\n\n{h.get("text", "").strip()}'
        return (body + "\n\n" + fb_link_line("The whole story is on our History page.")[0],
                body + "\n\nThe whole story is on our History page at bayviewbulletin.com.\n\n#BayView #BayViewMKE #MilwaukeeHistory #MKE")
    if mode == "spotlight":
        spot = next(s for k, s in stories(d) if k == "spotlight")
        name = spot["title"].replace("Spotlight: ", "")
        b = dir_entry(name) or {}
        tag = ""  # Ben, Nov. 27: no Bulletin Instagram, so the business is named in plain text
        body = f'Business spotlight: {name}{tag}, {b.get("address", "Bay View").rstrip(".")}.\n\n{(spot.get("dek") or "").strip()}'
        return (body + "\n\n" + fb_link_line("The full spotlight is on our site.")[0],
                body + "\n\nThe full spotlight is at bayviewbulletin.com.\n\n#BayView #BayViewMKE #ShopLocalMKE #MKE")
    if re_mode:
        items, _ = re_items(d["date"])
        lines = [f'{it["address"]}: {re_facts(it)} (listing: {it.get("listed_by", "")})' for it in items]
        body = "On the market in Bay View this week:\n\n" + "\n".join(f"{i}. {x}" for i, x in enumerate(lines, 1))
        return (body + "\n\n" + fb_link_line("Details and links to each listing agent are on our Real Estate page.")[0] + "\nAgents: send us your Bay View listings and open houses.",
                body + "\n\nDetails and links to each listing agent are at bayviewbulletin.com.\n\n#BayView #BayViewMKE #MilwaukeeRealEstate #MKE")
    if weekend_mode:
        w = d.get("weekend") or {}
        evs = {e["title"].lower(): e for e in d.get("events", [])}
        lines = [f'{e["day"].replace("Today, ", "")}, {e["when"]}: {e["title"]} ({e["where"].split(",")[0]})'
                 for pk in w.get("picks", [])[:5] if (e := evs.get(pk["title"].lower()))]
        body = (w.get("intro") or "Our picks for the weekend in Bay View.").strip() + "\n\n" + "\n".join(f"{i}. {x}" for i, x in enumerate(lines, 1))
        return (body + "\n\n" + fb_link_line("Every event this weekend is on our site.")[0],
                body + "\n\nEvery event this weekend is at bayviewbulletin.com.\n\n#BayView #BayViewMKE #MilwaukeeEvents #MKE")
    held = {s["title"] for sec in d["sections"].values() for s in sec if s.get("hold")}
    safety = {s["title"] for k, sec in d["sections"].items() for s in sec if k == "safety" or s.get("tag") == "Safety"}
    unconf = {b["headline"] for b in d.get("buzz", []) if b.get("unconfirmed") or b.get("hold")}
    items = [b["text"] for b in d.get("briefing") or [] if not any(x and x.lower()[:40] in b["text"].lower() for x in held | safety | unconf)]
    lead = next((s["title"] for k, s in stories(d) if k != "spotlight"), None)
    body = ((lead + "\n\n") if lead else "") + f"Bay View in 60 seconds, {d['display_date'].split(',')[0]} (news for Milwaukee's Bay View neighborhood):\n" + "\n".join(f"→ {x}" for x in items[:5])
    return (body + "\n\n" + fbl,
            body + "\n\nSwipe for the details. The full Bulletin is free every morning at bayviewbulletin.com.\n\n#BayView #BayViewMKE #Milwaukee #MKE")


def main():
    date = sys.argv[1]
    weekend_mode = "--weekend" in sys.argv
    re_mode = "--realestate" in sys.argv
    mode = "history" if "--history" in sys.argv else "spotlight" if "--spotlight" in sys.argv else None
    # One-off overrides (content/social_schedule.json): skip days and swapped posts
    sched_f = ROOT / "content/social_schedule.json"
    sched = json.loads(sched_f.read_text()) if sched_f.exists() else {}
    if date in sched.get("skip", {}):
        print(f"DO NOT POST TODAY ({date}). {sched['skip'][date]}")
        return
    ov = sched.get("override", {}).get(date)
    d = json.loads((ROOT / f"content/issues/{date}.json").read_text())
    if ov and not re_mode and not mode:
        if weekend_mode:
            print(f"DO NOT POST a second weekend carousel today ({date}): {ov.get('note', '')}")
            return
        if ov.get("mode") == "weekend" and (d.get("weekend") or {}).get("picks"):
            weekend_mode = True
        print(f"SCHEDULE NOTE for {date}: post no earlier than {ov.get('not_before', 'the usual time')} Central. {ov.get('note', '')}")
    out = ROOT / "review/social" / (date + ("-weekend" if "--weekend" in sys.argv else "-realestate" if re_mode else f"-{mode}" if mode else ""))  # an override still writes to the day's usual folder
    out.mkdir(parents=True, exist_ok=True)
    for old in list(out.glob("*.png")) + list(out.glob("*.jpg")):
        old.unlink()
    day = dt.date.fromisoformat(date)
    date_label = day.strftime("%a., %b. ") + str(day.day)
    slides, inside = (history_post(d) if mode == "history" else spotlight_post(d) if mode == "spotlight" else
                      realestate(d) if re_mode else weekend(d) if weekend_mode else daily(d))
    total = len(slides) + 1
    paths, rendered = [], {}
    for i, sl in enumerate(slides, 1):
        im = cover(sl[1], date_label, sl[2]) if sl[0] == "cover" else events_slide(sl[1], date_label, i, total) if sl[0] == "events" else story(sl[1], date_label, i, total)
        rendered.setdefault(sl[0], im)
        paths.append(out / f"{i:02d}.jpg")
        im.convert("RGB").save(paths[-1], quality=92, subsampling=0, optimize=True)
    paths.append(out / f"{total:02d}.jpg")
    cta(inside, total).convert("RGB").save(paths[-1], quality=92, subsampling=0, optimize=True)
    # Stories (Ben, Nov. 27): the cover, plus today's events on the daily post; post them to both Stories with a link sticker
    if "cover" in rendered:
        top = "TODAY IN BAY VIEW" if not (mode or re_mode or weekend_mode) else "NEW ON THE BULLETIN"
        story_frame(rendered["cover"], top, f"Read it free at {SITE}").save(out / "story-01.jpg", quality=90)
        paths.append(out / "story-01.jpg")
    if "events" in rendered and not (mode or re_mode or weekend_mode):
        story_frame(rendered["events"], "THINGS TO DO TODAY", f"Every event at {SITE}/events").save(out / "story-02.jpg", quality=90)
        paths.append(out / "story-02.jpg")
    missing = [sl[1].get("title") for sl in slides if sl[0] in ("cover", "story") and not sl[1].get("collage")
               and not photo_ok(sl[1].get("image"))]
    if missing and not re_mode:  # (history and spotlight slides use the same rule)
        print("NEEDS PHOTO (Ben, Nov. 26: always source photos; add a \"social_image\" {src, credit, credit_url} from the business's own"
              " Instagram/website, its directory photo or Wikimedia, then rerun):\n  - " + "\n  - ".join(missing))
    fb, ig = captions(d, weekend_mode, re_mode, mode)
    (out / "caption.txt").write_text("=== FACEBOOK ===\n" + fb + "\n")  # Facebook only since Nov. 27, 2026
    if fb_link_line()[1] == "exempt":
        page = {"history": "history.html", "spotlight": "spotlight.html"}.get(mode) or ("real-estate.html" if re_mode else "weekend.html" if weekend_mode else "")
        (out / "first_comment.txt").write_text(f"https://{SITE}/{page}\n")
    print("\n".join(str(p) for p in paths + [out / "caption.txt"]))


if __name__ == "__main__":
    main()
