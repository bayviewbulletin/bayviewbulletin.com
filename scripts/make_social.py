"""Make the Bulletin's social profile images: static/social/profile.png (1080x1080, circle-safe)
and static/social/fb-cover.png (1640x924, Facebook Page cover; key content in the desktop center band).
Run after a branding change: python3 scripts/make_social.py
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_og import font, mark, fit, PAPER, INK, MUTED, LAKE, WARM, ROOT
from PIL import Image, ImageDraw

out = ROOT / "static/social"
out.mkdir(parents=True, exist_ok=True)

# Profile (Ben, Nov. 25: less blue, art fills the circle): static/mark-profile.svg is the same bridge, sun and waves
# scaled to the circle crop with heavier strokes for small avatars. Edit that SVG, not this script, to change it.
import subprocess, io
p = Image.open(io.BytesIO(subprocess.run(["rsvg-convert", "-w", "1080", "-h", "1080", str(ROOT / "static/mark-profile.svg")],
                                         capture_output=True, check=True).stdout)).convert("RGBA")
p.convert("RGB").save(out / "profile.png")

# Facebook cover (Ben, Nov. 28: the old one was off-center with too much dead space). 1640x924, Meta's size that
# shows whole on phones; desktop shows the center band (y 150-774). Scene art: static/social/cover-scene.svg (sky,
# sunrise, the Hoan's tied arch from the logo mark, waves). Text sits left of the bridge and above the bottom-left
# corner, where Facebook overlaps the profile picture.
W, H = 1640, 924
c = Image.open(io.BytesIO(subprocess.run(["rsvg-convert", "-w", str(W), "-h", str(H), str(out / "cover-scene.svg")],
                                         capture_output=True, check=True).stdout)).convert("RGBA")
d = ImageDraw.Draw(c)
X = 110
d.text((X + 2, 262), "M I L W A U K E E   \u00b7   B A Y   V I E W", font=font("sans_b", 24), fill="#F29A55", anchor="ls")
plate = fit(d, "The Bay View Bulletin", "plate", 104, 760)
tw = d.textlength("The Bay View Bulletin", font=plate)
d.text((X, 362), "The Bay View Bulletin", font=plate, fill="#FFFFFF", anchor="ls")
d.line([(X, 388), (X + tw, 388)], fill="#FFFFFF", width=4)
d.line([(X, 398), (X + tw, 398)], fill="#FFFFFF", width=2)
d.text((X, 456), "Bay View's morning paper", font=font("serif_i", 46), fill="#E8EFF6", anchor="ls")
d.text((X, 516), "Free daily news, events and neighborhood talk,", font=font("sans_b", 30), fill="#FFFFFF", anchor="ls")
d.text((X, 556), "every morning by 6:30", font=font("sans_b", 30), fill="#FFFFFF", anchor="ls")
d.text((X, 618), "bayviewbulletin.com", font=font("serif_b", 40), fill="#F29A55", anchor="ls")
c.convert("RGB").save(out / "fb-cover.png")
print("wrote", out / "profile.png", out / "fb-cover.png")
