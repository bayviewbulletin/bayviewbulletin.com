"""Sunday "This week in Bay View" Reel: a silent 9:16 video of the week's best social-safe items.

    python3 scripts/social_reel.py 2026-12-06            # builds the Reel (skips only while it is paused)
    python3 scripts/social_reel.py 2026-12-06 --build    # builds it even while paused (private review / the API test)
    python3 scripts/social_reel.py 2026-11-29 --build --silent-track   # same, with a silent AAC track (see below)

Ben, Dec. 3, 2026: NO MUSIC. The Reel is a silent video with large on-screen text, built here and published
through Meta's Pages API (scripts/social_queue.py --reel, then scripts/fb_publish.py), never from a browser or
Ben's personal account.

What it reads: the 7 day files Monday-Sunday ending on <date>. It picks, in this order and with no photo twice:
up to 3 of the week's Bay View lead stories (not citywide), up to 2 Buzz items (confirmed, no stock photos),
1 weekend pick from the week's "weekend" field and the week's business spotlight, keeping 4-6 items.
Never held items, Safety stories or unconfirmed Buzz (social_post.stories / the Buzz filters). Photos come ONLY
from the issue files' own image fields (social_image / image / spotlight gallery), already rights-checked, and
only when social_post.photo_ok allows them on social (the business's own, Wikimedia/public domain, agencies or
the Bulletin). News outlets' photos are never used, and no directory or outside photos are added.

Frames (1080x1920, the same look as the daily Story frames): a cover (a collage of the week's photos), one frame
per item (photo, kicker, big headline), and the closing card, each on social_post.story_frame's lake-blue frame
with "THIS WEEK IN BAY VIEW" on top and the site address at the bottom. Cover and closing card 4 s, items 5 s,
0.6 s crossfades: about 25-40 s in all.

Video: H.264 High, yuv420p, 30 fps constant, closed 2-second GOPs, +faststart, NO audio stream at all.
Meta's Reels spec lists AAC audio settings but doesn't say audio is required; if the private test shows Meta
rejects an audio-less file, rebuild with --silent-track (a silent 48 kHz stereo AAC track, still no music).

Writes review/social/<date>-reel/: reel.mp4, poster.jpg (the cover frame), caption.txt (=== FACEBOOK ===) and
the frames f01.jpg ... for review. Queue it with:
    python3 scripts/social_queue.py --reel review/social/<date>-reel <YYYY-MM-DDTHH:MM>
PAUSE SWITCH: Reels were paused Nov. 28 and resumed Dec. 6, 2026 after the private API test passed (Dec. 3).
While content/social_schedule.json weekly.sunday.how is "paused" (only Ben pauses it), running without --build
prints a skip message and exits 0.
"""
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))  # social_post is imported lazily, so the paused check needs no fonts
SKIP_MSG = ("skip: Sunday Reels are paused until Pages API Reels pass a private test (Ben, Nov. 28; silent Reels "
            "built Dec. 3). No Reel today.")
COVER_SEC, ITEM_SEC, END_SEC, FADE = 4.0, 5.0, 4.0, 0.6
FPS = 30
MIN_ITEMS, MAX_ITEMS = 4, 6


def paused():
    f = ROOT / "content/social_schedule.json"
    sched = json.loads(f.read_text()) if f.exists() else {}
    return sched.get("weekly", {}).get("sunday", {}).get("how") == "paused"


def ffmpeg_exe():
    """The system ffmpeg, else the one bundled with imageio-ffmpeg (installed on first use)."""
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "imageio-ffmpeg", "--break-system-packages"], check=True)
        import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def probe(mp4):
    """What ffmpeg sees in the file: {width, height, fps, duration, vcodec, pix_fmt, audio} (works without ffprobe)."""
    r = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", str(mp4)], capture_output=True, text=True)
    err = r.stderr
    # Parse the video stream line piece by piece: ffmpeg versions differ in what they print between the fields.
    line = next((ln for ln in err.splitlines() if re.search(r"Stream #\S+.*?: Video:", ln)), "")
    codec = re.search(r"Video: (\w+)", line)
    pix = re.search(r", ([a-z]+\d*[a-z0-9]*)(?:\([^)]*\))?, \d+x\d+", line)
    size = re.search(r", (\d{2,5})x(\d{2,5})", line)
    fps = re.search(r"([\d.]+) fps", line)
    d = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err)
    return {"vcodec": codec and codec.group(1), "pix_fmt": pix and pix.group(1),
            "width": size and int(size.group(1)), "height": size and int(size.group(2)), "fps": fps and float(fps.group(1)),
            "duration": d and int(d.group(1)) * 3600 + int(d.group(2)) * 60 + float(d.group(3)),
            "audio": bool(re.search(r"Stream #\S+.*?: Audio:", err))}


# ---------- picking the week's items ----------
def week_items(end):
    """[(kind, item dict for social_post.story)] for the Reel, 4-6 of them (fewer means: skip the Reel)."""
    import social_post as sp
    news, buzz, events, spots = [], [], [], []
    weekend_file = None
    for i in range(6, -1, -1):
        day = end - dt.timedelta(days=i)
        f = ROOT / f"content/issues/{day.isoformat()}.json"
        if not f.exists():
            continue
        d = json.loads(f.read_text())
        dname = day.strftime("%A").upper()
        st = sp.stories(d)
        lead = next(((k, s) for k, s in st if k != "spotlight" and not s.get("citywide") and sp.photo_ok(sp.si(s))), None)
        if lead:
            k, s = lead
            kk, big, col, tint = sp.SEC_LABEL.get(k, sp.SEC_LABEL["top"])
            news.append({"title": s["title"], "image": sp.si(s), "kicker": f"{dname} · {kk}", "label_big": big,
                         "color": col, "tint": tint, "_rank": 0 if k == "top" else 1})
        bz = next((b for b in d.get("buzz", []) if not b.get("unconfirmed") and not b.get("hold")
                   and sp.photo_ok(sp.si(b)) and not sp.si(b).get("credit", "").lower().startswith("stock")), None)
        if bz:
            buzz.append({"title": bz["headline"], "image": sp.si(bz), "kicker": "THE BAY VIEW BUZZ", "label_big": "The Buzz",
                         "color": sp.HOT, "chip": sp.BUZZ, "tint": "#FFF6C2"})
        spot = next((s for k, s in st if k == "spotlight"), None)
        if spot:
            pic = spot["social_image"] if isinstance(spot.get("social_image"), dict) else next(
                (g for g in [spot.get("image")] + spot.get("gallery", []) if sp.photo_ok(g)), None)
            if sp.photo_ok(pic):
                spots.append({"title": spot["title"].replace("Spotlight: ", ""), "image": pic, "kicker": "BUSINESS SPOTLIGHT",
                              "label_big": "Spotlight", "color": sp.WARM, "tint": sp.WARM_SOFT, "_wed": day.weekday() == 2})
        if (d.get("weekend") or {}).get("picks"):
            weekend_file = d
    if weekend_file:
        evs = {e["title"].lower(): e for e in weekend_file.get("events", [])}
        for pk in weekend_file["weekend"]["picks"]:
            e = evs.get(pk["title"].lower())
            pic = e and sp.event_image(e, venue=False)
            if pic and sp.photo_ok(pic):
                events.append({"title": e["title"], "image": pic, "contain": True, "kicker": "WEEKEND PICK",
                               "dek": f'{e["day"].replace("Today, ", "")} · {e["when"]} · {e["where"].split(",")[0]}',
                               "label_big": "Weekend", "color": sp.WARM, "tint": sp.WARM_SOFT})
    news.sort(key=lambda x: x["_rank"])  # stable: Bay View "top" stories first, then other sections, in day order
    spots.sort(key=lambda x: not x["_wed"])  # Wednesday's spotlight (the week's featured one) first
    order = [("news", news[:3]), ("buzz", buzz[:2]), ("event", events[:1]), ("spotlight", spots[:1])]
    slots = [("news", 0), ("buzz", 0), ("news", 1), ("event", 0), ("news", 2), ("buzz", 1), ("spotlight", 0)]
    pools = dict(order)
    seen, out = set(), []
    for kind, n in slots:
        if n < len(pools[kind]) and pools[kind][n]["image"]["src"] not in seen:
            seen.add(pools[kind][n]["image"]["src"])
            out.append((kind, {k: v for k, v in pools[kind][n].items() if not k.startswith("_")}))
    return out[:MAX_ITEMS]


# ---------- frames ----------
def render(end, items, out):
    """Draw the frames with social_post's helpers. Returns [(path, seconds)]."""
    import social_post as sp
    mon = end - dt.timedelta(days=6)
    week = f"Week of {mon.strftime('%b. ')}{mon.day}"
    top, bottom = "THIS WEEK IN BAY VIEW", f"Read it free at {sp.SITE}"
    total = len(items) + 2
    frames = []

    def save(slide, n, sec):
        p = out / f"f{n:02d}.jpg"
        sp.story_frame(slide, top, bottom).save(p, quality=92)
        frames.append((p, sec))

    collage = [it["image"] for _, it in items if not it.get("contain")][:5]
    cov = {"title": f"This week in Bay View: {len(items)} things worth knowing", "image": items[0][1]["image"],
           "collage": collage if len(collage) >= 3 else None, "footer": "The week in review"}
    save(sp.cover(cov, week, "THIS WEEK IN BAY VIEW"), 1, COVER_SEC)
    for n, (_, it) in enumerate(items, 2):
        save(sp.story(dict(it, dek=it.get("dek"), more=sp.SITE), week, n, total), n, ITEM_SEC)
    inside = ["The week's news, Buzz and events", "Things to do today and this weekend", "Business spotlight · Bay View history"]
    save(sp.cta(inside, total), total, END_SEC)
    return frames


# ---------- video ----------
def encode(frames, mp4, silent_track=False):
    """Stills -> 1080x1920 H.264 MP4 with crossfades. No audio stream unless silent_track (silent AAC, never music)."""
    args = [ffmpeg_exe(), "-y", "-loglevel", "error"]
    filters = []
    for i, (f, sec) in enumerate(frames):
        length = sec + (FADE if i < len(frames) - 1 else 0)
        args += ["-loop", "1", "-framerate", str(FPS), "-t", f"{length:.2f}", "-i", str(f)]
        filters.append(f"[{i}:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,"
                       f"fps={FPS},setsar=1,format=yuv420p[v{i}]")
    last, off = "v0", 0.0
    for i in range(1, len(frames)):
        off += frames[i - 1][1]
        filters.append(f"[{last}][v{i}]xfade=transition=fade:duration={FADE}:offset={off:.2f}[x{i}]")
        last = f"x{i}"
    # JPEG frames decode as full-range yuvj420p; some ffmpeg builds keep that through format=yuv420p, so convert to
    # limited (TV) range explicitly: Meta's spec asks for plain yuv420p.
    filters.append(f"[{last}]scale=in_range=full:out_range=tv,format=yuv420p[vout]")
    last = "vout"
    total = sum(sec for _, sec in frames)
    if silent_track:
        args += ["-f", "lavfi", "-t", f"{total:.2f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]
    args += ["-filter_complex", ";".join(filters), "-map", f"[{last}]"]
    if silent_track:
        args += ["-map", f"{len(frames)}:a", "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2", "-shortest"]
    else:
        args += ["-an"]
    args += ["-c:v", "libx264", "-preset", "veryfast", "-profile:v", "high", "-crf", "21", "-maxrate", "8M", "-bufsize", "16M",
             "-r", str(FPS), "-g", str(FPS * 2), "-keyint_min", str(FPS * 2), "-sc_threshold", "0", "-flags", "+cgop",
             "-pix_fmt", "yuv420p", "-color_range", "tv", "-t", f"{total:.2f}", "-movflags", "+faststart", str(mp4)]
    subprocess.run(args, check=True)
    return total


def caption(end, items):
    import social_post as sp
    mon = end - dt.timedelta(days=6)
    labels = {"buzz": "Buzz: ", "event": "Weekend pick: ", "spotlight": "Spotlight: "}
    lines = "\n".join(f"→ {labels.get(k, '')}{it['title']}" for k, it in items)
    body = f"This week in Bay View, Milwaukee (week of {mon.strftime('%b.')} {mon.day}):\n{lines}"
    return body + "\n\n" + sp.fb_link_line("The Bulletin is free every morning.")[0]


def build(end, silent_track=False):
    items = week_items(end)
    if len(items) < MIN_ITEMS:
        sys.exit(f"Only {len(items)} social-safe items with photos this week (need {MIN_ITEMS}); skip the Reel.")
    out = ROOT / "review/social" / f"{end.isoformat()}-reel"
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*"):
        if old.is_file():
            old.unlink()
    frames = render(end, items, out)
    shutil.copy(frames[0][0], out / "poster.jpg")
    secs = encode(frames, out / "reel.mp4", silent_track)
    info = probe(out / "reel.mp4")
    if info["audio"] and not silent_track:
        sys.exit("reel.mp4 has an audio stream; it must be silent (Ben, Dec. 3). Not using it.")
    (out / "caption.txt").write_text("=== FACEBOOK ===\n" + caption(end, items) + "\n")
    mb = (out / "reel.mp4").stat().st_size / 1e6
    print(f"reel: {len(frames)} frames, {secs:.1f} s, {mb:.1f} MB, {info['width']}x{info['height']} {info['fps']:g} fps "
          f"{info['vcodec']} {info['pix_fmt']}, audio: {'silent AAC track' if info['audio'] else 'none'}")
    print("\n".join(str(p) for p in [out / "reel.mp4", out / "poster.jpg", out / "caption.txt"] + [f for f, _ in frames]))
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--build" not in sys.argv and paused():
        print(SKIP_MSG)
        return 0
    if not args:
        sys.exit(__doc__)
    end = dt.date.fromisoformat(args[0])
    if end.weekday() != 6:
        print(f"note: {end} is a {end.strftime('%A')}; the Reel covers the 7 days ending that day.")
    build(end, "--silent-track" in sys.argv)
    return 0


if __name__ == "__main__":
    sys.exit(main())
