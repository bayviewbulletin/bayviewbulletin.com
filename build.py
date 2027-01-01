#!/usr/bin/env python3
"""The Bay View Bulletin site builder (layout v2, live since Nov. 12, 2026).
Reads content/issues/*.json and the other content/*.json files and writes the whole site to docs/
(published by GitHub Pages). `python3 build.py --preview` writes preview_v2/ instead (git-ignored)."""
import html, json, re, shutil, math, datetime as dt
from pathlib import Path

ROOT = Path(__file__).parent
import sys
OUT = ROOT / ("preview_v2" if "--preview" in sys.argv else "docs")
SITE = "https://bayviewbulletin.com"
# Ben, Nov. 28: a plain contact email for corrections, legal notices and photo takedowns. Empty = not shown yet.
CONTACT_EMAIL = "editor@bayviewbulletin.com"  # Dec. 3, 2026 (Ben): a Squarespace forward to his Gmail; shows on About, Privacy and in the footer
TIPS = "https://docs.google.com/forms/d/e/1FAIpQLSfXNc2RsIhvMPCfcZ9CYb6QIx78RZSr2Ar3YzT5ik9xyPhi7Q/viewform"
ASK = TIPS + "?usp=pp_url&entry.1019545553=Ask%20the%20Bulletin%3A%20"  # tip form prefilled for reader questions
LISTING = TIPS + "?usp=pp_url&entry.1019545553=Listing%20submission%3A%20"  # Nov. 25: agents submit Bay View listings
EXPLAINERS = []  # evergreen explainers from content/explainers.json
e = lambda s: html.escape(str(s or ""), quote=True)
NAV = [("Home", "/"), ("Events", "/events.html"), ("Buzz", "/buzz.html"), ("Spotlight", "/spotlight.html"), ("Food & Drink", "/section/food.html"), ("Real Estate", "/real-estate.html"), ("City Hall", "/section/city.html"),
       ("Safety", "/section/safety.html"), ("History", "/history.html"), ("All sections", "/section/more.html")]
SEARCH_ICON = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5 21 21"/></svg>'
SECTION_OF = {"top": "Bay View", "openings": "Food & Drink", "development": "City Hall", "streets": "Streets", "schools": "Schools",
              "parks": "Parks", "protests": "Protests", "safety": "Safety", "realestate": "Real estate", "help": "Ways to help",
              "fishfry": "Fish fry", "pets": "Pets", "sports": "Sports", "remembrances": "Remembrances", "spotlight": "Business spotlight"}


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60]


def dek(it):
    """One-line summary under a headline. Dec. 8, 2026 (Ben): always ends like a full sentence, so a
    summary that wraps onto a second line doesn't read as cut off mid-sentence."""
    t = _dek_text(it).strip()
    if t and t[-1] not in ".!?…:\"'”’)":
        t += "."
    return t


def _dek_text(it):
    if it.get("dek"):
        return it["dek"]
    b = it.get("body", "")
    abbr = r"(?<!\bSt)(?<!\bS)(?<!\bN)(?<!\bE)(?<!\bW)(?<!\bAve)(?<!\bDec)(?<!\bNov)(?<!\bJan)(?<!\bFeb)(?<!\bOct)(?<!\bSept)(?<!\bMr)(?<!\bMs)(?<!\bDr)(?<!\bAld)(?<!\bp\.m)(?<!\ba\.m)"
    m = re.match(r"(.+?" + abbr + r"[.!?])(\s+[A-Z\"']|$)", b)
    return (m.group(1) if m else b)[:200]


WARM = {"Business spotlight", "Food & Drink", "Ways to help", "Parks", "Fish fry", "Pets"}
# Nov. 25: topic labels that have a combined menu page link there, and every label page underlines the right menu item.
LABEL_PAGE = {"Real estate": "/real-estate.html", "Food & Drink": "/section/food.html", "City Hall": "/section/city.html", "Safety": "/section/safety.html", "Business spotlight": "/spotlight.html"}
LABEL_ACTIVE = {"Real estate": "Real Estate", "Food & Drink": "Food & Drink", "Fish fry": "Food & Drink", "City Hall": "City Hall", "Streets": "City Hall", "Safety": "Safety", "Protests": "Safety", "Business spotlight": "Spotlight"}
CIVIC = {}  # content/civic.json: where each open vote or plan stands, and civic dates ahead (Jan. 1, 2027)
OUTINGS = []  # content/family_outings.json: dated family outings a short drive away (Jan. 1, 2027)
GUIDES = []  # seasonal guides from content/guides.json (Nov. 25)
OPENINGS = []  # opened / closed / coming soon tracker from content/openings.json (Nov. 25)
LISTINGS = {}  # Bay View real estate from content/listings.json (Nov. 25)
HOMES_LISTED = False  # set in main(): any live non-commercial listing (Nov. 26: gates the Real Estate menu item)


def money(it):
    return it.get("price") or ("$" + format(it["price_num"], ",") if it.get("price_num") else "Price on request")


def listing_facts(it):
    bits = [money(it) + (" / mo" if it.get("deal") == "lease" and it.get("price_num") and it["price_num"] < 20000 else "")]
    if it.get("beds"):
        bits.append(f'{it["beds"]} bd')
    if it.get("baths"):
        bits.append(f'{it["baths"]} ba')
    if it.get("sqft"):
        bits.append(str(it["sqft"]) if not str(it["sqft"]).isdigit() else f'{int(it["sqft"]):,} sq. ft.')
    return " · ".join(bits)


RE_STATUS = {"new": "New", "active": "For sale", "price_cut": "Price cut", "pending": "Pending", "sold": "Sold", "off_market": "Off market", "open_house": "Open house"}
RE_KIND = {"home": "Home", "condo": "Condo", "multi": "Multi-family", "land": "Land", "commercial": "Commercial"}


def re_badge(it, today):
    st = it.get("status", "active")
    if it.get("deal") in ("lease", "sale or lease") and st == "active":
        lab = "For lease" if it["deal"] == "lease" else "Sale / lease"
    elif st == "active" and it.get("first_seen") and (dt.date.fromisoformat(today) - dt.date.fromisoformat(it["first_seen"])).days <= 2 and it.get("kind") != "commercial":
        lab = "New"  # Jan. 1, 2027: two days, so a daily reader doesn't see the same "New" homes all week
    else:
        lab = RE_STATUS.get(st, st.title())
    return f'<b class="rb {e(st)}">{e(lab)}</b>'


RE_MAPS = True  # Ben, Nov. 25: small locator map on listing cards without a photo (set False to turn off)


def re_map(lat, lon, label):
    """Locator thumbnail: 2x2 OpenStreetMap tiles at zoom 16 in an SVG, window clamped around the pin. Credited per OSM's tile policy."""
    import math
    z = 16
    n = 2 ** z
    fx = (lon + 180) / 360 * n
    fy = (1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * n
    tx, ty = int(fx), int(fy)
    ox = tx - (1 if fx - tx < .5 else 0)
    oy = ty - (1 if fy - ty < .5 else 0)
    px, py = (fx - ox) * 256, (fy - oy) * 256
    W, H = 400, 300
    vx, vy = min(max(px - W / 2, 0), 512 - W), min(max(py - H / 2, 0), 512 - H)
    tiles = "".join(f'<image href="https://tile.openstreetmap.org/{z}/{ox + i}/{oy + j}.png" x="{i * 256}" y="{j * 256}" width="256" height="256"/>' for i in (0, 1) for j in (0, 1))
    pin = (f'<g transform="translate({px:.1f} {py:.1f})"><path d="M0 0 C-14 -18 -14 -34 0 -34 C14 -34 14 -18 0 0Z" fill="#C4511D" stroke="#fff" stroke-width="3"/>'
           f'<circle cx="0" cy="-23" r="5" fill="#fff"/></g>')
    return (f'<div class="rpic map"><svg viewBox="{vx:.0f} {vy:.0f} {W} {H}" preserveAspectRatio="xMidYMid slice" role="img" aria-label="Map: {e(label)}">{tiles}{pin}</svg>'
            f'<span class="rosm">© OpenStreetMap</span></div>')


def re_bigmap(items):
    """Ben, Nov. 26: interactive map of every live listing on the Real Estate page (Leaflet + OpenStreetMap tiles, loaded only on this page)."""
    pts = [{"a": it["address"], "f": listing_facts(it), "k": "c" if it.get("kind") == "commercial" else "r", "u": it["url"],
            "b": it.get("listed_by", ""), "lat": it["lat"], "lon": it["lon"]} for it in items if it.get("lat")]
    if not pts:
        return ""
    data = json.dumps(pts).replace("</", "<\\/")
    return ('<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">'
            '<div class="remap-wrap"><div id="remap" role="region" aria-label="Map of Bay View listings"></div>'
            '<div class="remap-key"><span><i class="dot r"></i>Homes and condos</span><span><i class="dot c"></i>Commercial</span><span>Tap a pin for details</span></div></div>'
            '<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>'
            f'<script>(function(){{var P={data};if(!window.L)return;var m=L.map("remap",{{scrollWheelZoom:false}});'
            'L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png",{maxZoom:19,attribution:"&copy; <a href=\\"https://www.openstreetmap.org/copyright\\">OpenStreetMap</a> contributors"}).addTo(m);'
            'var g={},b=[];P.forEach(function(p){var k=p.lat.toFixed(5)+","+p.lon.toFixed(5);(g[k]=g[k]||[]).push(p);});'
            'Object.keys(g).forEach(function(k){var ps=g[k],p=ps[0];var c=ps.some(function(x){return x.k=="r"})?"#1F4E79":"#C4511D";'
            'var h="<b>"+p.a.replace(/\\s*\\(.*\\)/,"")+"</b>"+(ps.length>1?"<br>"+ps.length+" listings":"")+ps.map(function(x){return "<div style=\\"margin-top:6px\\">"+x.f+"<br><a href=\\""+x.u+"\\" target=\\"_blank\\" rel=\\"noopener\\">Listing: "+x.b+"</a></div>"}).join("");'
            'L.circleMarker([p.lat,p.lon],{radius:ps.length>1?10:8,color:"#fff",weight:2,fillColor:c,fillOpacity:.95}).addTo(m).bindPopup(h);b.push([p.lat,p.lon]);});'
            'm.fitBounds(b,{padding:[30,30],maxZoom:15});})();</script>')


def re_card(it, today, small=False):
    img = it.get("image")
    pic = (f'<div class="rpic"><img src="{e(img["src"])}" alt="{e(img.get("alt") or it["address"])}" loading="lazy"><span class="rcred">{cap_label(img)}{e(img.get("credit", ""))}</span></div>' if img
           else re_map(it["lat"], it["lon"], it["address"]) if RE_MAPS and it.get("lat")
           else f'<div class="rpic none"><span>{e(RE_KIND.get(it.get("kind"), "Property"))}</span><b>{e(money(it))}</b></div>')
    oh = ""
    for o in it.get("open_house") or []:
        if o.get("date", "") >= today:
            oh = f'<div class="roh">Open house {e(dt.date.fromisoformat(o["date"]).strftime("%a. %b. %-d"))}{(", " + e(o["time"])) if o.get("time") else ""}</div>'
            break
    sold = f' · Sold {e(it["sold"]["date"])}' if it.get("sold") else ""
    return (f'<a class="rcard{" small" if small else ""}" href="{e(it["url"])}">{pic}<div class="rtxt">{re_badge(it, today)}<span class="rk">{e(RE_KIND.get(it.get("kind"), ""))}</span>'
            f'<h3>{e(it["address"])}</h3><div class="rf">{e(listing_facts(it))}{sold}</div>{oh}'
            + ("" if small else f'<p>{e(it.get("note", ""))}</p>')
            + f'<div class="rsrc">Listing: {e(it.get("listed_by") or it.get("source", ""))}</div></div></a>')


# Last real change of pages that rarely change (sitemap lastmod); update a date here when you change that page.
STATIC_LASTMOD = {"/about.html": "2026-12-16", "/start.html": "2026-12-16", "/privacy.html": "2026-12-03", "/ask.html": "2026-11-17", "/submit-listing.html": "2026-11-25",
                  "/corrections.html": "2026-11-22", "/explainers.html": "2026-12-07", "/search.html": "2026-12-02"}


# Jan. 1, 2027 (January audit item 7): 200-odd business types fold into a few filters; a business can be in more than one.
DIR_GROUPS = [
    ("Food & coffee", r"restaurant|pizza|caf[eé]|coffee|bakery|brunch|breakfast|diner|\bdeli\b|grocery|chicken|burger|taqueria|mexican|\bpie\b|dessert|donut|ice cream|ice pops|juice|smoothie|gyros|sausage|meat market|chocolat|tea (?:house|company)|spring rolls|spice|farmers market|seafood|& grill"),
    ("Bars & breweries", r"tavern|\bbar\b|\bpub\b|brewery|cidery|cocktail|beer|\bwine\b|distillery|lounge"),
    ("Shops", r"\bshop\b(?! & cafe)|store|boutique|vintage|antiques|clothing|jewelry|books|records?\b|gift|dispensary|goods|outdoor gear|farmers market|optometrist|wine shop|chocolat"),
    ("Hair, beauty & tattoo", r"salon|barber|\bspa\b|tattoo|piercing|beauty"),
    ("Health & fitness", r"massage|chiropract|dentist|gym|fitness|yoga|pilates|barre|therapy|counsel|acupuncture|wellness|optometrist|martial|combat"),
    ("Arts & fun", r"gallery|\bart\b|cinema|music|bowling|arcade|makerspace|historic|recording|listening|dance|beer garden|yacht"),
    ("Services & trades", r"auto|tires|laundromat|print|real estate|\blaw\b|credit union|\bbank\b|funeral|design|veterinar|\bdog\b|\bpet\b|hotel|bed & breakfast|photography|manufactur|metal|forge|pigment|distributor|terminal|ferry|port authority|water reclamation|day care|dry clean|stables"),
    ("Schools, churches & community", r"school|library|community|nonprofit|church|religious|historic site|stables|adult day care"),
]


def dir_groups(b):
    gs = [n for n, r in DIR_GROUPS if re.search(r, b.get("type", ""), re.I)]
    return gs or ["Services & trades"]


def dir_status(b):
    """The newest closing, move or seasonal break our openings tracker has for a directory business, or None. A tracker entry
    names a differently spelled directory business in "directory"; "directory_label" replaces "Closed" (a taproom only)."""
    key = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())
    hits = [o for o in OPENINGS if key(o.get("directory") or o["name"]) == key(b["name"])]
    o = max(hits, key=lambda o: o["date"], default=None)
    return o if o and o["status"] in ("closed", "closing", "seasonal", "moved") else None


def directory_page(dirs, socials):
    def row(b):
        o = dir_status(b)
        lab = ""
        if o:
            when = dt.date.fromisoformat(o["date"]).strftime("%b. %-d, %Y")
            word = o.get("directory_label") or {"closed": "Closed", "closing": "Closing soon", "seasonal": "Closed for the season", "moved": "Moved"}[o["status"]]
            lab = f'<div class="dclosed"><b>{e(word)}{"" if o["status"] in ("seasonal", "closing") else ", " + e(when)}.</b> {e(o.get("note", ""))} <a href="/openings.html">Opened &amp; closed →</a></div>'
        gs = dir_groups(b)
        words = " ".join([b["name"], b["type"], b["address"], b.get("note", ""), b.get("search", "")]).lower()
        words += " kk" if "kinnickinnic" in words else ""
        words += " thrift secondhand used" if re.search(r"vintage|antiques|resale", words) else ""
        words += " bookstore book store" if re.search(r"\bbooks?\b", words) else ""
        return (f'<div class="ev drow" data-g="{e("|".join(gs))}" data-s="{e(words)}" style="grid-template-columns:minmax(0,1fr) auto"><div><span class="n">{e(b["name"])}</span>'
                f'<div class="w">{e(b["address"])}{" (verifying)" if b.get("verify") else ""}{"" if gone(b) else socials(b)}</div>{lab}</div><span class="pill">{e(b["type"])}</span></div>')
    def gone(b):
        o = dir_status(b)
        return bool(o) and o["status"] == "closed" and not o.get("directory_label")
    al = sorted(dirs, key=lambda b: b["name"].lower())
    here, closed = [b for b in al if not gone(b)], [b for b in al if gone(b)]
    counts = {n: sum(1 for b in here if n in dir_groups(b)) for n, _ in DIR_GROUPS}
    btns = ('<button type="button" class="on" data-g="" aria-pressed="true">All</button>'
            + "".join(f'<button type="button" data-g="{e(n)}" aria-pressed="false">{e(n)} <small>{counts[n]}</small></button>' for n, _ in DIR_GROUPS if counts[n]))
    js = """<script>(function(){var q=document.getElementById('dq'),n=document.getElementById('dn'),bs=[].slice.call(document.querySelectorAll('.dirf button')),rs=[].slice.call(document.querySelectorAll('.drow')),cl=document.getElementById('dclosed'),g='';
function go(){var w=q.value.toLowerCase().split(/[^a-z0-9&']+/).filter(function(t){return t&&['on','in','the','near','at','and','bay','view'].indexOf(t)<0}).filter(function(t,i,a){return a.length<2||['store','stores','shop','shops','place','places'].indexOf(t)<0}),k=0,c=0;rs.forEach(function(r){var ok=(!g||r.dataset.g.split('|').indexOf(g)>=0)&&w.every(function(t){return r.dataset.s.indexOf(t)>=0});r.hidden=!ok;if(ok){if(cl&&cl.contains(r))c++;else k++}});
if(cl)cl.hidden=!c;n.textContent=(w.length||g)?(k+(k==1?' business':' businesses')+(c?', plus '+c+' that closed':'')+(k+c?'':'. Try a shorter word, like "pizza" or "Howell".')):'';
bs.forEach(function(b){var on=b.dataset.g===g;b.classList.toggle('on',on);b.setAttribute('aria-pressed',on)});try{var h=[];if(g)h.push('type='+encodeURIComponent(g));if(q.value)h.push('q='+encodeURIComponent(q.value));history.replaceState(null,'',h.length?'#'+h.join('&'):location.pathname)}catch(e){}}
q.addEventListener('input',go);bs.forEach(function(b){b.addEventListener('click',function(){g=b.dataset.g;go()})});
location.hash.slice(1).split('&').forEach(function(p){var i=p.indexOf('='),v=decodeURIComponent(p.slice(i+1));if(p.slice(0,i)==='type')g=v;if(p.slice(0,i)==='q')q.value=v});go()})();</script>"""
    return (f'<h1 class="pagehead">Bay View business directory</h1><p class="pagedek">{len(here)} shops, restaurants, bars, services and institutions we watch. Missing one? <a href="{TIPS}" style="color:var(--lake)">Tell us</a>.</p>'
            '<label class="sr" for="dq">Search the directory</label><input id="dq" type="search" placeholder="Search by name, type or street" style="width:100%;font:400 18px var(--sans);padding:11px 13px;border:2px solid var(--ink);border-radius:4px;background:var(--paper);color:var(--ink)">'
            f'<div class="filters dirf" role="group" aria-label="Filter by type">{btns}</div><p id="dn" class="pagedek" role="status" style="margin:6px 0 0"></p>'
            + "".join(row(b) for b in here)
            + (f'<section id="dclosed"><h2 class="kicker" style="margin:28px 0 4px">Closed</h2>{"".join(row(b) for b in closed)}</section>' if closed else "") + js)


def redirect_page(to):
    return f'<!DOCTYPE html><meta charset="utf-8"><title>The Bay View Bulletin</title><link rel="canonical" href="{to}"><meta http-equiv="refresh" content="0; url={to}"><a href="{to}">The Bay View Bulletin</a>'


def cap_label(img):
    """Caption prefix: stock photos say so (Nov. 25)."""
    t = ((img or {}).get("alt", "") + (img or {}).get("credit", "")).lower()
    if (img or {}).get("credit", "").lower().startswith("stock photo"):
        return ""  # the credit already says it
    if "stock photo" in t:
        return "Stock photo: "
    # Dec. 16, 2026 (persona pass 2): a drawing of a building or room that isn't built yet isn't a photo.
    if re.search(r"\b(rendering|renderings|illustration|site plan|drawing|map)\b", (img or {}).get("alt", ""), re.I):
        return "Image: "
    return "Photo: "


RECAP_RULE_FROM = "2027-01-01"  # editions before this keep the lead they were published with


def is_recap(s):
    """A weekly roundup or a story that mostly repeats items we already ran (day file: "weekly", "recap": true or a "roundup" tag)."""
    return bool(s.get("weekly") or s.get("recap") or re.search(r"roundup|recap", s.get("tag") or "", re.I))


PARKING_RE = re.compile(r"snow emergency|winter parking|night parking|overnight parking|alternate.side", re.I)


def explainer_for(s):
    """The explainer a story links: the one it names, else (Dec. 16, 2026) the winter parking one for a parking-rules story."""
    if s.get("explainer"):
        return next((x for x in EXPLAINERS if x["slug"] == s["explainer"]), None)
    if PARKING_RE.search(f'{s.get("title", "")} {s.get("body", "")}'):
        return next((x for x in EXPLAINERS if x["slug"] == "winter-parking-and-snow"), None)
    return None


def updates_html(x, label="What's changed"):
    """Jan. 1, 2027 (January audit item 4): dated lines at the top of an explainer or guide, newest first, each with its source."""
    ups = sorted(x.get("updates") or [], key=lambda u: u["date"], reverse=True)[:5]
    if not ups:
        return ""
    return (f'<section class="stand"><h2>{e(label)}</h2><ul>' + "".join(
        f'<li><b>{e(short_date(dt.date.fromisoformat(u["date"])))}:</b> {paras(u["text"])[3:-4]}' + (f' <a href="{e(u["url"])}">{e(u.get("source") or "Read more")} →</a>' if u.get("url") else "") + '</li>' for u in ups) + '</ul></section>')


def short_html(x):
    """Jan. 1, 2027: an explainer's "short" list ("The short version"), above everything else."""
    return ('<section class="stand"><h2>The short version</h2><ul>' + "".join(f"<li>{paras(t)[3:-4]}</li>" for t in x["short"]) + '</ul></section>') if x.get("short") else ""


def civic_dates(d, days):
    """Jan. 1, 2027 (January audit item 5): public meetings, votes and election deadlines after this edition's date, from
    content/civic.json "dates" plus the day file's own "coming_up" items and "vote_on" dates. [(date, text, url, civic)]"""
    day = dt.date.fromisoformat(d["date"])
    end = (day + dt.timedelta(days=days)).isoformat()
    out = [(c["date"], c["text"], c.get("url") or "", True) for c in CIVIC.get("dates", []) if d["date"] < c["date"] <= end and c.get("added", "") <= d["date"]]
    w = lambda t: set(re.findall(r"[a-z]{4,}", t.lower())) - {"city", "hall", "council", "committee", "with", "from", "that"}
    for c in d.get("coming_up") or []:
        if d["date"] < c.get("date", "") <= end and not any(o[0] == c["date"] and len(w(o[1]) & w(c["text"])) >= 2 for o in out):
            out.append((c["date"], c["text"], c.get("url") or "", bool(c.get("civic", re.search(r"committee|council|board of|hearing|election|nomination|primary|town hall|office hours|zoning|signatures|permit fees", c["text"], re.I)))))
    for x in ALL_STORIES:
        v_ = x.get("vote_on")
        if v_ and d["date"] < v_ <= end and x.get("issue_date", "") <= d["date"] and not any(o[0] == v_ and len(w(o[1]) & w(x["title"])) >= 2 for o in out):
            out.append((v_, (f'Council or committee vote: {x["title"]}' if re.search(r"council|committee|commission|board|vote", x["title"], re.I) else f'Council or committee vote related to: {x["title"]}'), x["url"], True))
    return sorted(out, key=lambda t: t[0])


def is_weather(s):
    return bool(s.get("weather")) or bool(re.search(r"\b(forecast|weather)\b", s.get("title", ""), re.I))


CM = lambda f: "/photos/venues/" + re.sub(r"[^a-z0-9]+", "-", f.lower().rsplit(".", 1)[0]).strip("-") + ".jpg"  # local copies of Wikimedia Commons photos (Nov. 25)
VENUES = [("Cactus Club", CM("Milwaukee January 2025 04 (Cactus Club).jpg")), ("Puddler", CM("2024 08 07 Puddler's Hall 1.jpg")),
          ("Library", CM("Bay View Branch.jpg")), ("Garibaldi", CM("Milwaukee January 2025 16 (S. Kinnickinnic Avenue).jpg")),
          ("Kinnickinnic", CM("Milwaukee January 2025 16 (S. Kinnickinnic Avenue).jpg")), ("Methodist", CM("SouthShore Park 1.jpg")),
          ("", CM("Milwaukee January 2025 16 (S. Kinnickinnic Avenue).jpg"))]


_DIR_PHOTOS = None
OWN_PHOTO = re.compile(r"instagram|website|wikimedia|commons|public domain|bay view bulletin", re.I)  # business's own, Wikimedia or ours


def dir_photo(ev):
    """The venue's own photo from content/directory.json ("photo": {src, credit, credit_url}), matched by
    street address or business name (Ben, Nov. 26: events without a flyer show the business, inside or out)."""
    global _DIR_PHOTOS
    if _DIR_PHOTOS is None:
        _DIR_PHOTOS = []
        _all = json.loads((ROOT / "content/directory.json").read_text())
        # Dec. 16, 2026 (persona pass 2): several businesses share one building (the Lincoln Warehouse), so an address
        # only picks a photo when one business in the directory has it; otherwise the venue's name has to match.
        _n = {}
        for b in _all:
            a = re.sub(r"\W", "", b.get("address", "").lower())
            _n[a] = _n.get(a, 0) + 1
        for b in _all:
            if b.get("photo", {}).get("src") and OWN_PHOTO.search(b["photo"].get("credit", "")):  # Nov. 26: same rule as social
                a = re.sub(r"\W", "", b.get("address", "").lower())
                _DIR_PHOTOS.append((a if _n.get(a) == 1 else "", b["name"].lower(), b["photo"]))
    where = ev.get("where", "")
    w_addr = re.sub(r"\W", "", where.lower())
    venue = where.split(",")[0].strip().lower()
    for addr, name, ph in _DIR_PHOTOS:
        if venue and (venue == name or (len(name) > 5 and (venue in name or name in venue))):
            return ph
    for addr, name, ph in _DIR_PHOTOS:
        if addr and addr in w_addr:
            return ph
    return None


def venue_img(ev):
    """The event's own flyer/photo, else a photo of its venue (Ben, Nov. 17: always show a photo, never a text tile)."""
    if ev.get("image"):
        return ev["image"]
    ph = dir_photo(ev)
    if ph:
        return ph["src"]
    for k, u in VENUES:
        if k in ev["where"] or k in ev["title"]:
            return u


ALT_FALLBACKS = ["/photos/venues/milwaukee-january-2025-16-s-kinnickinnic-avenue.jpg", "/photos/venues/southshore-park-1.jpg",
                 "/photos/venues/bay-view-branch.jpg"]  # Bay View scenes used when a venue has no photo of its own


def ev_thumb(ev, today, cls="", used=None):
    """used: a set of photos already shown in the same row (Nov. 26: two cards side by side never share a stand-in photo)."""
    alt = (("Photo: " if ev.get("image_credit") else "Flyer: ") + ev["title"]) if ev.get("image") else ""
    src = venue_img(ev)
    if used is not None:
        if src in used and not ev.get("image"):
            src = next((u for u in ALT_FALLBACKS if u not in used), src)
        used.add(src)
    return f'<img src="{e(src)}" alt="{e(alt)}" loading="lazy" sizes="(max-width: 700px) 110px, 200px"{(" class=" + chr(34) + cls + chr(34)) if cls else ""}>'



MONTHS = {m: i for i, m in enumerate(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}


def ev_date(ev, today):
    """Calendar date of an event from its day label ("Today, Tue. Nov. 17" / "Sat. Nov. 21"), relative to the issue date."""
    m = re.search(r"([A-Z][a-z]{2})[a-z]*\.? (\d{1,2})\b", ev["day"].split(",")[-1])
    if not m or m.group(1) not in MONTHS:
        return today
    y = today.year + (1 if MONTHS[m.group(1)] < today.month - 6 else 0)
    try:
        return dt.date(y, MONTHS[m.group(1)], int(m.group(2)))
    except ValueError:
        return today


def ev_when_tags(dd, today):
    """Date buckets for the Events page tabs: today, tomorrow, weekend (the coming Fri-Sun, or the current one), week (next 7 days)."""
    tags = []
    if dd == today: tags.append("today")
    if dd == today + dt.timedelta(days=1): tags.append("tomorrow")
    wd = today.weekday()  # Mon=0
    fri = today + dt.timedelta(days=(4 - wd) % 7) if wd <= 4 else today - dt.timedelta(days=wd - 4)
    if fri <= dd <= fri + dt.timedelta(days=2) and dd >= today: tags.append("weekend")
    if today <= dd <= today + dt.timedelta(days=6): tags.append("week")
    return " ".join(tags)


# Dec. 16, 2026 (persona audit): families planning a weekend couldn't tell which listings take kids. An event is
# "Kids OK" when its own wording says it's for kids or families, and "All ages" when the listing says all ages.
# A day file can set "kids": "Kids OK", "All ages" or "no" on an event to override the wording.
KIDS_RE = re.compile(r"\b(kids?|children|child's|family|families|toddlers?|story ?time|storytime|tweens?|preschool|santa|ages \d+ ?(and|to|-) ?(up|\d+)|grades? k)\b", re.I)
ALLAGES_RE = re.compile(r"\ball[- ]ages\b|\beveryone (?:is )?welcome\b", re.I)
ADULT_RE = re.compile(r"(\b21\+|\b18\+|21 and (over|up)|18 and (over|up)|adults? only|for adults|\bburlesque\b|drag brunch|bar crawl)", re.I)


def ev_kids(ev):
    k = (ev.get("kids") or "").strip()
    if k:
        return "" if k.lower() == "no" else "Kids OK" if k.lower() in ("yes", "true", "kids") else k  # Jan. 1, 2027: a day file's "yes" showed as a tag reading "yes"
    t = " ".join([ev.get("title", ""), ev.get("desc", ""), ev.get("kind", "")])
    if ADULT_RE.search(t):
        return ""
    if ev.get("kind") == "Family" or KIDS_RE.search(t):
        return "Kids OK"
    if ALLAGES_RE.search(t):
        # Dec. 16, 2026 (persona pass 2): an "all ages" bar show at 7 p.m. isn't a family outing, so evening
        # listings (6 p.m. or later) only get the tag when they say kids or families, handled above.
        m = re.match(r"\s*(\d{1,2})(?::\d{2})?\s*(am|pm|a\.m\.|p\.m\.)?", ev.get("when", ""), re.I)
        ap = re.search(r"(am|pm|a\.m\.|p\.m\.)", ev.get("when", ""), re.I)
        if m and ap and ap.group(1).lower().startswith("p") and 6 <= int(m.group(1)) <= 11:
            return ""
        return "All ages"
    return ""


# Dec. 16, 2026 (persona pass 6): days with no edition say why when we know.
NO_EDITION_WHY = {"2026-12-12": "a technical problem stopped our publishing",
                  "2026-12-15": "a technical problem stopped our publishing"}


NEARBY = '<span class="kid near">Short drive</span>'


def add_outings(iss):
    """Jan. 1, 2027 (January audit item 3): the kids' weekend list was empty because Bay View venues post few kids' events.
    content/family_outings.json holds dated family outings a short drive away; each one joins that day's Events list,
    tagged "Short drive", from the day it was added until it's over, whatever the day file holds."""
    day = dt.date.fromisoformat(iss["date"])
    evs = iss.setdefault("events", [])
    added = False
    for o in OUTINGS:
        for day_s, when in sorted(o["dates"].items()):
            od = dt.date.fromisoformat(day_s)
            if not (o.get("added", "") <= iss["date"] <= day_s and (od - day).days <= 13):
                continue
            lab = ("Today, " if od == day else "") + od.strftime("%a. %b. ") + str(od.day)
            if any(x["title"].lower() == o["title"].lower() and x["day"] == lab for x in evs):
                continue
            added = True
            evs.append({"day": lab, "when": when, "title": o["title"], "where": o["where"], "link": o["link"], "kind": "Family", "kids": "Kids OK", "nearby": True,
                        "desc": o["desc"], "price": o.get("price", ""), **{k: o[k] for k in ("image", "image_credit", "image_credit_url") if o.get(k)}})
    if added:
        evs.sort(key=lambda ev: (ev_date(ev, day), ev_start(ev, ev_date(ev, day))))


PRICE_RE = re.compile(r"\$\s?\d|\bfree\b|no cover|sliding scale|included (?:with|in)|donation", re.I)


def ev_price(ev):
    """Jan. 1, 2027 (January audit item 3): every listing says what it costs. "price" in the day file wins ("$12", "Free",
    "not posted"); a listing whose own words give no price says so."""
    p = (ev.get("price") or "").strip()
    if p.lower() in ("not posted", "unknown"):
        return "Price not posted"
    if p:
        return p
    return "" if PRICE_RE.search(f'{ev.get("title", "")} {ev.get("desc", "")}') or ev.get("kind") in ("Civic", "Give") else "No price listed; check the link"


def ev_price_html(ev):
    p = ev_price(ev)
    return f'<div class="w price">{e(p)}</div>' if p else ""


def ev_credit(ev):
    """Jan. 1, 2027: an event photo that needs a credit (a Creative Commons photo) carries "image_credit" and "image_credit_url"."""
    if not ev.get("image_credit"):
        return ""
    return f'<div class="w" style="font-size:12px">Photo: <a href="{e(ev.get("image_credit_url") or "#")}" rel="noopener">{e(ev["image_credit"])}</a></div>'


def ev_free(ev):
    if re.match(r"free(?! for)\s*(?:$|[;.,(]|all ages|admission|entry|to )", ev.get("price") or "", re.I):
        return True
    return bool(re.search(r"\bfree\b", (ev.get("desc", "") + " " + ev.get("title", "")), re.I)) and not re.search(r"free (?:with|for members|pickle|shots?)\b", ev.get("desc", ""), re.I)


def ctoff(dstr):
    """UTC offset for Milwaukee on that date ("-06:00" in winter, "-05:00" in summer)."""
    import zoneinfo
    o = dt.datetime.fromisoformat(dstr[:10] + "T12:00").replace(tzinfo=zoneinfo.ZoneInfo("America/Chicago")).strftime("%z")
    return o[:3] + ":" + o[3:]


def ld(obj):
    return '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False).replace("</", "<\\/") + "</script>"


def abs_url(u):
    return u if not u or u.startswith("http") else SITE + u


_OG_CARDS = {"spotlight": "spotlight", "safety": "safety", "food": "food", "drink": "food", "city hall": "city", "school": "schools", "history": "history", "event": "events", "buzz": "buzz"}


def og_img(src, section=""):
    """Link-preview image. Dec. 3, 2026 (Ben): a photo under 1000 px wide makes Facebook show a small square,
    so the preview uses the 1200x630 section card (or the default card) instead; the page keeps its photo."""
    if src and src.startswith("/photos/"):
        try:
            from PIL import Image as _I
            with _I.open(ROOT / "static" / src.lstrip("/")) as _im:
                if _im.width < 1000:
                    sec = (section or "").lower()
                    card = next((v for k, v in _OG_CARDS.items() if k in sec), "")
                    return SITE + (f"/og/{card}.png" if card else "/og-default.png")
        except Exception:
            pass
    return abs_url(src)


FB_URL = "https://www.facebook.com/thebayviewbulletin"  # the Bulletin's own Page (username set Nov. 27; was profile.php?id=61596882362012)
PUBLISHER = {"@type": "NewsMediaOrganization", "name": "The Bay View Bulletin", "url": SITE + "/", "logo": {"@type": "ImageObject", "url": SITE + "/apple-touch-icon.png"}, "sameAs": [FB_URL]}


def story_ld(s, d):
    obj = {"@context": "https://schema.org", "@type": "NewsArticle", "headline": s["title"][:110], "description": dek(s),
           "datePublished": d["date"] + "T06:00:00" + ctoff(d["date"]), "dateModified": (s.get("updated") or d["date"]) + "T06:00:00" + ctoff(s.get("updated") or d["date"]),
           "mainEntityOfPage": SITE + s["url"], "author": PUBLISHER, "publisher": PUBLISHER, "articleSection": s["section"],
           "contentLocation": {"@type": "Place", "name": "Bay View, Milwaukee, Wisconsin"}}
    if s.get("image"):
        obj["image"] = [abs_url(s["image"]["src"])]
    if s.get("source_url"):
        obj["isBasedOn"] = s["source_url"]
    return ld(obj)


def ev_start(ev, dd):
    m = re.match(r"\s*(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)?", ev.get("when", ""), re.I)
    ap = re.search(r"(am|pm|a\.m\.|p\.m\.)", ev.get("when", ""), re.I)
    if not m or not ap:
        return dd.isoformat()
    h = int(m.group(1)) % 12 + (12 if ap.group(1).lower().startswith("p") else 0)
    return f"{dd.isoformat()}T{h:02d}:{int(m.group(2) or 0):02d}:00" + ctoff(dd.isoformat())


def ev_end_min(ev):
    """Dec. 16, 2026 (persona pass 3): when a listing ends, in minutes after midnight, so a page can dim it once it's over.
    "12-1 pm" ends at 13:00; a single start time counts as two hours long. None when there's no time to read."""
    w = ev.get("when", "")
    m = re.search(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)?\s*[-\u2013]\s*(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.|midnight)", w, re.I)
    if m:
        if m.group(6).lower() == "midnight":
            return 24 * 60
        h = int(m.group(4)) % 12 + (12 if m.group(6).lower().startswith("p") else 0)
        end = h * 60 + int(m.group(5) or 0)
        sap = (m.group(3) or m.group(6)).lower()
        start = (int(m.group(1)) % 12 + (12 if sap.startswith("p") else 0)) * 60 + int(m.group(2) or 0)
        return end + 24 * 60 if end <= start else end  # "8 pm-12 am" runs past midnight
    m = re.match(r"\s*(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)", w, re.I)
    if m:
        h = int(m.group(1)) % 12 + (12 if m.group(3).lower().startswith("p") else 0)
        return min(24 * 60, h * 60 + int(m.group(2) or 0) + 120)
    return None


def events_ld(events, today):
    out = []
    for ev in events:
        dd = ev_date(ev, today)
        where = ev["where"].split(" · ")[0]
        name, _, addr = where.partition(", ")
        x = {"@type": "Event", "name": ev["title"], "startDate": ev_start(ev, dd), "eventStatus": "https://schema.org/EventScheduled",
             "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
             "location": {"@type": "Place", "name": name, "address": {"@type": "PostalAddress", "streetAddress": addr or name, "addressLocality": "Milwaukee", "addressRegion": "WI", "addressCountry": "US"}},
             "url": ev.get("link") or SITE + "/events.html"}
        if ev.get("desc"): x["description"] = ev["desc"]
        if ev.get("image"): x["image"] = [abs_url(ev["image"])]
        if ev_free(ev): x["isAccessibleForFree"] = True
        out.append(x)
    return ld({"@context": "https://schema.org", "@graph": out})


VTZ = ("BEGIN:VTIMEZONE\r\nTZID:America/Chicago\r\nBEGIN:DAYLIGHT\r\nTZOFFSETFROM:-0600\r\nTZOFFSETTO:-0500\r\nTZNAME:CDT\r\nDTSTART:19700308T020000\r\n"
       "RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=2SU\r\nEND:DAYLIGHT\r\nBEGIN:STANDARD\r\nTZOFFSETFROM:-0500\r\nTZOFFSETTO:-0600\r\nTZNAME:CST\r\n"
       "DTSTART:19701101T020000\r\nRRULE:FREQ=YEARLY;BYMONTH=11;BYDAY=1SU\r\nEND:STANDARD\r\nEND:VTIMEZONE\r\n")


def ics_text(t):
    return str(t).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def ev_end(ev, t0):
    """Dec. 16, 2026 (persona audit): the end time from a listing's own range ("8 pm-12 am", "3-6 pm", "10:30-11:30 am");
    2 hours after the start when the listing gives no end. An end at or before the start runs past midnight."""
    m = re.search(r"(?:-|\u2013|\u2014|\bto\b)\s*(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.|noon|midnight)?", ev.get("when", ""), re.I)
    if not m:
        return t0 + dt.timedelta(hours=2)
    h, mi, ap = int(m.group(1)), int(m.group(2) or 0), (m.group(3) or "").lower()
    if ap.startswith("p") or ap == "noon":
        h = h % 12 + 12
    elif ap.startswith("a") or ap == "midnight":
        h = h % 12
    elif h < 12 and t0.hour >= 12:
        h += 12
    if h > 23 or mi > 59:
        return t0 + dt.timedelta(hours=2)
    t1 = t0.replace(hour=h, minute=mi)
    if t1 <= t0:
        t1 += dt.timedelta(days=1)
    return t1 if t1 - t0 <= dt.timedelta(hours=18) else t0 + dt.timedelta(hours=2)


def ev_ics(ev, today, stamp):
    """One VEVENT (and the Google Calendar link) for an event; it ends at the listing's own end time, or 2 hours after
    the start when none is given; all day when there's no start time."""
    dd = ev_date(ev, today)
    st = ev_start(ev, dd)
    uid = f"{dd.isoformat()}-{slug(ev['title'])[:40]}@bayviewbulletin.com"
    if "T" in st:
        t0 = dt.datetime.fromisoformat(st[:19])
        t1 = ev_end(ev, t0)
        when = f"DTSTART;TZID=America/Chicago:{t0:%Y%m%dT%H%M%S}\r\nDTEND;TZID=America/Chicago:{t1:%Y%m%dT%H%M%S}\r\n"
        gdates = f"{t0:%Y%m%dT%H%M%S}/{t1:%Y%m%dT%H%M%S}"
    else:
        when = f"DTSTART;VALUE=DATE:{dd:%Y%m%d}\r\nDTEND;VALUE=DATE:{dd + dt.timedelta(days=1):%Y%m%d}\r\n"
        gdates = f"{dd:%Y%m%d}/{dd + dt.timedelta(days=1):%Y%m%d}"
    where = ev["where"].split(" · ")[0] + ", Milwaukee, WI"
    desc = (ev.get("desc", "") + " " + (ev.get("link") or "")).strip() + " (via The Bay View Bulletin)"
    vevent = (f"BEGIN:VEVENT\r\nUID:{uid}\r\nDTSTAMP:{stamp}\r\n{when}SUMMARY:{ics_text(ev['title'])}\r\nLOCATION:{ics_text(where)}\r\n"
              f"DESCRIPTION:{ics_text(desc)}\r\n" + (f"URL:{ev['link']}\r\n" if ev.get("link") else "") + "END:VEVENT\r\n")
    import urllib.parse as _u
    gurl = "https://calendar.google.com/calendar/render?" + _u.urlencode({"action": "TEMPLATE", "text": ev["title"], "dates": gdates, "ctz": "America/Chicago", "details": desc, "location": where})
    return uid.split("@")[0], vevent, gurl


def ics_wrap(body, name="The Bay View Bulletin: Bay View events"):
    return ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//The Bay View Bulletin//Events//EN\r\nCALSCALE:GREGORIAN\r\nMETHOD:PUBLISH\r\n"
            f"X-WR-CALNAME:{name}\r\nX-WR-TIMEZONE:America/Chicago\r\n" + VTZ + body + "END:VCALENDAR\r\n")


def sunrise_sunset(day, lat=42.99, lon=-87.89, tz=-6):
    n = day.timetuple().tm_yday
    g = 2 * math.pi / 365 * (n - 1)
    decl = 0.006918 - 0.399912*math.cos(g) + 0.070257*math.sin(g) - 0.006758*math.cos(2*g) + 0.000907*math.sin(2*g) - 0.002697*math.cos(3*g) + 0.00148*math.sin(3*g)
    eqt = 229.18*(0.000075 + 0.001868*math.cos(g) - 0.032077*math.sin(g) - 0.014615*math.cos(2*g) - 0.040849*math.sin(2*g))
    ha = math.degrees(math.acos(math.cos(math.radians(90.833))/(math.cos(math.radians(lat))*math.cos(decl)) - math.tan(math.radians(lat))*math.tan(decl)))
    fmt = lambda mins: (dt.datetime(2000, 1, 1) + dt.timedelta(minutes=mins + tz*60)).strftime("%-I:%M")
    return fmt(720 - 4*(lon + ha) - eqt), fmt(720 - 4*(lon - ha) - eqt)


CSS = """
.stand{margin:14px 0 18px;padding:12px 16px;background:var(--soft);border-left:4px solid var(--lake)}.stand h2{font:700 15px/1.3 var(--sans);letter-spacing:.03em;margin:0 0 6px}.stand ul{margin:0;padding:0 0 0 18px}.stand li{margin:0 0 6px;font:16px/1.5 var(--sans)}.stand a,.stand1 a,.dclosed a,.comingup .basics a{color:var(--lake);text-decoration:underline;text-underline-offset:2px}.stand .asof{color:var(--muted);font-size:14px;white-space:nowrap}
.corr.stand1{border-left-color:var(--lake);margin:0 0 16px}.price{font-weight:600}.kid.near{color:var(--warm-ink);border-color:var(--warm-ink)}.dclosed{font:15px/1.45 var(--sans);margin:4px 0 0;color:var(--muted)}.dclosed b{color:var(--warm-ink)}.dirf small{font-weight:400}.drow[hidden]{display:none}
:root{--paper:#FFFFFF;--ink:#121212;--muted:#5C6066;--rule:#E3E1DC;--soft:#F6F4EF;--lake:#1F4E79;--lake-soft:#E8EFF6;--warm:#C4511D;--warm-ink:#B04718;--warm-soft:#FBEDE3;--buzz:#FFE14D;--buzz-ink:#111111;--buzz-muted:#4A4A4A;--hot:#D7261E;--on-color:#FFFFFF;
--serif:"Source Serif 4",Georgia,serif;--plate:"Playfair Display",Georgia,serif;--sans:"Source Sans 3","Helvetica Neue",Arial,sans-serif;color-scheme:light}
@media (prefers-color-scheme:dark){:root{--paper:#111315;--ink:#ECEAE4;--muted:#A1A6AD;--rule:#2A2E33;--soft:#1A1D21;--lake:#8DBDE3;--lake-soft:#17232F;--warm:#F29A55;--warm-ink:#F29A55;--warm-soft:#2B1E16;color-scheme:dark}}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:400 17px/1.5 var(--sans)}
a{color:inherit;text-decoration:none}a:hover h2,a:hover h3,a:hover .hl{text-decoration:underline;text-underline-offset:3px}
a:focus-visible{outline:3px solid var(--lake);outline-offset:2px}img{display:block;max-width:100%}
.wrap{max-width:1140px;margin:0 auto;padding:0 20px}
.skip{position:absolute;left:-9999px;top:0;background:var(--ink);color:var(--paper);padding:8px 12px;z-index:100}.skip:focus{left:8px;top:8px}
.sections .find a{display:inline-flex;align-items:center;justify-content:center;min-width:44px;min-height:44px}
.story .body p a,.story .body li a,.pagedek a,footer a,.bznote a{color:var(--lake);text-decoration:underline;text-underline-offset:2px}
.plate{text-align:center;padding:18px 0 10px}.dateline{font-size:13px;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);display:flex;justify-content:center;gap:14px;flex-wrap:wrap}@media(max-width:420px){.dateline{font-size:11px;gap:8px;letter-spacing:.03em}}
.plate .rule{border-top:3px double var(--ink);margin:10px 0 0}.plate h1{font:900 clamp(28px,8.6vw,68px)/1.05 var(--plate);margin:8px 0 2px;letter-spacing:-.01em}
.plate .tag{font:italic 400 16px var(--serif);color:var(--muted);margin:0 0 10px}
nav.sections{border-top:1px solid var(--ink);border-bottom:1px solid var(--rule);white-space:nowrap}nav.sections ul{overflow-x:auto;scrollbar-width:none}nav.sections ul::-webkit-scrollbar{display:none}
nav.sections ul{list-style:none;margin:0 auto;padding:0 20px;max-width:1140px;display:flex;gap:26px;justify-content:center;align-items:stretch}
nav.sections a{display:inline-flex;align-items:center;height:100%;padding:11px 0;font:600 15px var(--sans)}nav.sections a.on{box-shadow:inset 0 -3px var(--lake)}
nav.sections li.find{border-left:1px solid var(--rule);padding-left:22px;margin-left:-4px}@media(max-width:700px){nav.sections li.find{order:-1;border-left:0;margin-left:0;padding-left:0;border-right:1px solid var(--rule);padding-right:12px}}nav.sections li.find a{color:var(--muted)}nav.sections li.find a:hover,nav.sections li.find a.on{color:var(--ink)}
@media(max-width:700px){nav.sections ul{justify-content:flex-start;gap:22px;padding-right:20px}
nav.sections ul{-webkit-mask-image:linear-gradient(90deg,#000 calc(100% - 48px),transparent);mask-image:linear-gradient(90deg,#000 calc(100% - 48px),transparent)}
nav.sections ul.end{-webkit-mask-image:none;mask-image:none}}
.utils{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));border-bottom:1px solid var(--rule);margin-bottom:22px}
.util{padding:12px 14px;border-right:1px solid var(--rule);display:grid;gap:2px;align-content:start}.util:last-child{border-right:0}
.util .k{font:700 11px var(--sans);letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}.util .v{font:700 17px var(--serif)}.util .s{font-size:13px;color:var(--muted)}
.util.alert .v{color:var(--warm)}.util .k::before{content:"";display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--lake);margin-right:6px;vertical-align:1px}.util.warm .k::before{background:var(--warm)}
@media(max-width:900px){.utils{grid-template-columns:repeat(2,minmax(0,1fr))}.util:nth-child(2n){border-right:0}.util:nth-child(-n+2){border-bottom:1px solid var(--rule)}}
.school{border-top:1px solid var(--rule);padding:14px 0}.school h2{font:700 22px/1.2 var(--serif);margin:0 0 4px}.school ul{margin:8px 0;padding-left:18px;font:15px/1.6 var(--sans)}.school .src{font:13px var(--sans);color:var(--muted)}
.buzz{margin:26px 0;background:var(--buzz);color:var(--buzz-ink);border:3px solid var(--buzz-ink);box-shadow:6px 6px 0 var(--buzz-ink);padding:16px 18px 18px}
.buzz header{display:flex;align-items:baseline;gap:14px;flex-wrap:wrap;border-bottom:3px solid var(--buzz-ink);padding-bottom:8px;margin-bottom:14px}
.buzz header h2{font:900 italic 34px/1 var(--sans);text-transform:uppercase;letter-spacing:-.01em;margin:0}
.buzz header h2 span{background:var(--hot);color:var(--on-color);padding:0 8px;transform:skew(-6deg);display:inline-block}
.buzz header p{margin:0;font:700 13px var(--sans);text-transform:uppercase;letter-spacing:.06em}
.buzz header a{margin-left:auto;color:var(--buzz-ink);font:800 14px var(--sans);text-decoration:underline}
.bzgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:14px}
.bz{position:relative;background:var(--on-color);border:2px solid var(--buzz-ink);padding:12px 14px 12px}
.bz.hot{background:#FFF4F3}
.bzimg{margin:-12px -14px 10px}.bzimg img{display:block;width:100%;aspect-ratio:4/3;object-fit:cover;border-bottom:2px solid var(--buzz-ink);filter:contrast(1.08) saturate(1.15)}.bzimg figcaption{font:11px var(--sans);color:var(--buzz-muted);padding:3px 14px 0}.bzimg figcaption a{color:var(--buzz-muted)}
.bz .bk{display:inline-block;background:var(--buzz-ink);color:var(--buzz);font:900 11px var(--sans);text-transform:uppercase;letter-spacing:.1em;padding:3px 7px;margin-bottom:6px}
.bz.hot .bk{background:var(--hot);color:var(--on-color)}
.bz h3{font:900 21px/1.12 var(--sans);margin:2px 0 6px;text-transform:none}
.bz p{font:15px/1.45 var(--serif);margin:0 0 8px}
.bz .via{display:block;font:700 12px/1.4 var(--sans);color:var(--buzz-muted);text-decoration:none}.bz .via:hover{text-decoration:underline}
.stamp{position:absolute;z-index:2;top:8px;right:-6px;transform:rotate(8deg);border:2px solid var(--hot);color:var(--hot);font:900 11px var(--sans);letter-spacing:.12em;text-transform:uppercase;padding:2px 6px;background:var(--on-color)}
.buzz.page{margin-top:10px}.bzday{font:900 15px var(--sans);text-transform:uppercase;letter-spacing:.08em;margin:18px 0 10px}
.bznote{font:13px/1.5 var(--sans);margin:18px 0 0;color:var(--buzz-muted)}.bznote a{color:var(--buzz-ink)}
.bztease{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin:22px 0;padding:10px 14px;background:var(--buzz);color:var(--buzz-ink);border:2px solid var(--buzz-ink);box-shadow:4px 4px 0 var(--buzz-ink);text-decoration:none}
.bztease:hover .bzh{text-decoration:underline}
.bzlogo{font:900 italic 18px/1 var(--sans);text-transform:uppercase}.bzlogo span{background:var(--hot);color:var(--on-color);padding:0 5px;display:inline-block;transform:skew(-6deg)}
.bzk{background:var(--buzz-ink);color:var(--buzz);font:900 11px var(--sans);text-transform:uppercase;letter-spacing:.1em;padding:3px 7px}
.bzh{font:900 18px/1.2 var(--sans);flex:1;min-width:200px}
.bzgo{font:800 14px var(--sans);text-decoration:underline}
@media (prefers-color-scheme:dark){.buzz,.bz,.bz h3,.bz p{color:var(--buzz-ink)}.bz .via{color:var(--buzz-muted)}}
@media(max-width:520px){.utils{grid-template-columns:repeat(2,minmax(0,1fr))}.util{border-right:0!important;border-bottom:1px solid var(--rule)!important;padding:10px 10px 10px 0}.util:nth-child(odd){border-right:1px solid var(--rule)!important;padding-right:10px}.util:nth-child(even){padding-left:12px}.util:nth-last-child(-n+2){border-bottom:0!important}.util .v{font-size:17px}}
.ticker{display:flex;gap:12px;align-items:center;font-size:15px;border-bottom:1px solid var(--rule);padding:10px 0;margin:0 0 18px;overflow:hidden;white-space:nowrap}.ticker b{flex:0 0 auto;font:700 11px var(--sans);letter-spacing:.08em;text-transform:uppercase;color:var(--on-color);background:var(--warm);padding:3px 7px;border-radius:2px;position:relative;z-index:1}.ticker .vp{flex:1;overflow:hidden;-webkit-mask-image:linear-gradient(90deg,transparent,#000 24px,#000 calc(100% - 40px),transparent);mask-image:linear-gradient(90deg,transparent,#000 24px,#000 calc(100% - 40px),transparent)}.ticker .track{display:inline-flex;animation:tick var(--dur,40s) linear infinite}.ticker:hover .track,.ticker:focus-within .track{animation-play-state:paused}.ticker .set{display:inline-flex}.ticker .set a{padding-right:14px;color:inherit;text-decoration:none;font-weight:600}.ticker .set a:hover{text-decoration:underline}.ticker .set a::after{content:"\\00B7";margin-left:14px;color:var(--muted);font-weight:400}@keyframes tick{from{transform:translateX(0)}to{transform:translateX(-50%)}}@media(prefers-reduced-motion:reduce){.ticker .vp{overflow-x:auto}.ticker .track{animation:none}.ticker .set+.set{display:none}}
.front{display:grid;grid-template-columns:minmax(0,2fr) minmax(0,1fr);gap:28px;padding-bottom:24px;border-bottom:1px solid var(--ink)}
@media(max-width:820px){.front{grid-template-columns:1fr}}
.feature{display:block;margin:6px 0 26px;padding-bottom:22px;border-bottom:1px solid var(--ink);max-width:860px}.feature h2{font:700 34px/1.12 var(--serif);margin:6px 0 8px}.feature p{font:18px/1.5 var(--serif);margin:0 0 8px}.feature .cap{font:12px var(--sans);color:var(--muted);margin:-6px 0 10px}
.lead figure{margin:0 0 12px}.lead img{width:100%;aspect-ratio:16/9;object-fit:cover;background:var(--soft)}
.kicker{font:700 12px var(--sans);letter-spacing:.08em;text-transform:uppercase;color:var(--lake)}.kicker.w{color:var(--warm)}
.lead h2{font:700 clamp(28px,3.4vw,40px)/1.12 var(--serif);margin:4px 0 8px;text-wrap:balance}.lead p{margin:0;font-size:18px;color:var(--muted);max-width:60ch}
.meta{font-size:13px;color:var(--muted);margin-top:6px}
.side{display:grid;align-content:start}.side a{padding:12px 0;border-bottom:1px solid var(--rule);display:block}.side a:first-child{padding-top:0}
.side h3{font:700 19px/1.25 var(--serif);margin:2px 0 4px;text-wrap:balance}.side p{margin:0;font-size:15px;color:var(--muted)}.lead p,.side p,.row p,.list p,.brief li,.greet{text-wrap:pretty}
.spotband{margin:26px 0;padding-top:10px;border-top:4px solid var(--warm)}.spotband>h2{font:800 20px var(--serif);margin:0 0 6px;display:flex;justify-content:space-between;align-items:baseline}.spotband>h2 a{font:600 14px var(--sans);color:var(--warm)}@media(min-width:821px){.spotband .spotc{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);gap:28px;align-items:start}.spotband .spotc h3{margin-top:0}}.greet{font:17px/1.5 var(--serif);margin:16px 0 14px;max-width:820px}.newstrip{position:relative;margin:0 0 16px;padding:10px 40px 10px 14px;background:var(--lake-soft);border-left:4px solid var(--lake);font:600 15px var(--sans)}.newstrip ul{margin:6px 0 0;padding-left:18px;font:400 16px/1.4 var(--serif)}.newstrip li{margin:3px 0}.newstrip li a{color:var(--ink);text-decoration:underline;text-decoration-color:var(--rule);text-underline-offset:2px}.newstrip button{position:absolute;top:4px;right:4px;width:36px;height:36px;border:0;background:none;font:400 22px var(--sans);color:var(--muted);cursor:pointer}.greet .upd{font:600 13px var(--sans);color:var(--muted);white-space:nowrap}.greet .gapnote{display:block;margin-top:4px;font:600 13px/1.4 var(--sans);color:var(--muted);white-space:normal;overflow-wrap:anywhere}.followbox.fb-low{display:none}@media(max-width:700px){.followbox.fb-low{display:flex;margin:14px 0 18px}.followbox.fb-top{display:none}.greet{font-size:14px;line-height:1.4;margin:10px 0}}.followbox{margin:-8px 0 22px;padding:10px 14px;border:1px solid var(--rule);font:600 15px var(--sans);display:flex;flex-wrap:wrap;gap:6px 14px;align-items:center}.followbox span{color:var(--muted);font-weight:500}.followbox a{color:var(--lake);padding:6px 0}.tipstrip{display:block;margin:22px 0 0;padding:12px 16px;background:var(--warm-soft);border-left:4px solid var(--warm);color:var(--ink);text-decoration:none;font:16px/1.45 var(--serif)}.tipstrip b{font-family:var(--sans)}.tipstrip span{color:var(--warm-ink);font:700 15px var(--sans)}.homesearch{margin:26px 0 6px;padding-top:14px;border-top:1px solid var(--rule)}.homesearch label{display:block;font:700 13px var(--sans);letter-spacing:.08em;text-transform:uppercase;margin-bottom:8px}.homesearch div{display:flex;gap:8px;max-width:560px}.homesearch input{flex:1;min-width:0;font:400 17px var(--sans);padding:10px 12px;border:2px solid var(--ink);border-radius:4px;background:var(--paper);color:var(--ink)}.homesearch button{font:700 15px var(--sans);padding:0 16px;border:0;border-radius:4px;background:var(--ink);color:var(--paper);cursor:pointer}@media(min-width:821px){.topics>.topic:only-child{grid-column:1/-1;display:grid;grid-template-columns:1fr 1fr;column-gap:36px}.topics>.topic:only-child>h2{grid-column:1/-1}.topics>.topic:only-child .row:nth-last-child(2){border-bottom:0}}.brief.b-low{display:none}.publine{font:500 14px/1.4 var(--sans);color:var(--muted);margin:-4px 0 14px}.archbar{margin:0 0 16px;padding:10px 14px;background:var(--soft);border-left:4px solid var(--ink);font:600 15px/1.4 var(--sans)}.archbar a{color:var(--lake);margin-left:6px}.fwd{display:block;margin:0 0 16px;padding:10px 14px;background:var(--lake-soft);border-left:4px solid var(--lake);color:var(--ink);text-decoration:none}.fwd b{display:block;font:700 17px/1.35 var(--serif)}.follow{margin:26px 0;padding:14px 16px;border:1px solid var(--rule);border-radius:4px}.follow h2{font:700 13px var(--sans);letter-spacing:.06em;text-transform:uppercase;color:var(--lake);margin:0 0 8px}.follow ol{margin:0;padding-left:20px}.follow li{font:16px/1.4 var(--serif);margin:5px 0}.follow li span{font:600 13px var(--sans);color:var(--muted);margin-right:4px}.follow li.here{color:var(--muted)}.kid{display:inline-block;margin-left:6px;font:700 11px var(--sans);letter-spacing:.05em;text-transform:uppercase;color:var(--lake);border:1px solid var(--lake);border-radius:99px;padding:1px 6px;vertical-align:2px}.chip .kid{display:block;width:max-content;margin:4px 0 0}.filters .kids{border-color:var(--lake)!important}.filters button.on.kids{background:var(--lake)!important;color:var(--paper)!important}.hs-desk{display:none}@media(hover:hover) and (pointer:fine) and (min-width:900px){.hs-desk{display:inline}.hs-phone{display:none}}.chipwrap{position:relative}.chips{-webkit-mask-image:linear-gradient(90deg,#000 calc(100% - 56px),transparent);mask-image:linear-gradient(90deg,#000 calc(100% - 56px),transparent)}.chips.end,.chips.fits{-webkit-mask-image:none;mask-image:none}.chipnext{position:absolute;right:4px;top:50%;transform:translateY(-50%);width:36px;height:36px;border-radius:50%;border:1px solid var(--rule);background:var(--paper);color:var(--ink);font:700 18px var(--sans);cursor:pointer;box-shadow:0 1px 4px rgba(0,0,0,.15)}.chips.end+.chipnext,.chips.fits+.chipnext{display:none}.ticker .track{animation-delay:2.5s}.brief{margin:0 0 22px;padding:12px 16px 10px;border-left:4px solid var(--lake);background:var(--lake-soft)}.brief h2{font:700 13px var(--sans);letter-spacing:.08em;text-transform:uppercase;margin:0 0 6px;color:var(--lake)}.brief ul{margin:0;padding-left:18px}.brief li{font:16px/1.45 var(--serif);margin:3px 0}.brief li a{color:inherit;text-decoration:underline;text-decoration-color:var(--rule);text-underline-offset:2px}.brief li a:hover{text-decoration-color:var(--lake)}
.lead.textlead figure{float:right;width:40%;margin:6px 0 10px 18px}.lead.textlead img{aspect-ratio:4/3}.lead.textlead::after{content:"";display:block;clear:both}@media(max-width:520px){.lead.textlead figure{width:42%;margin-left:12px}.lead.textlead h2{font-size:26px}}
.tonight.weekend{border-top-color:var(--lake);background:var(--lake-soft)}.tonight.weekend h2 a{color:var(--lake)}.chip .d{display:block;font:700 12px var(--sans);color:var(--muted);text-transform:uppercase;letter-spacing:.05em}
.tonight{margin:22px 0;padding:14px 16px;background:var(--warm-soft);border-top:4px solid var(--warm);border-radius:0 0 4px 4px}
.tonight h2{font:700 13px var(--sans);letter-spacing:.08em;text-transform:uppercase;margin:0 0 10px;display:flex;justify-content:space-between}
.tonight h2 a{color:var(--warm-ink);font-weight:600;letter-spacing:0;text-transform:none;font-size:14px}
.chips{display:flex;gap:10px;overflow-x:auto;padding-bottom:2px}.chip{flex:0 0 auto;background:var(--paper);border:1px solid var(--rule);border-radius:4px;width:200px;overflow:hidden}.chip img{width:100%;height:110px;object-fit:cover;background:var(--soft)}.chip .in{padding:8px 12px 10px;display:grid;gap:2px}
.chip .t{font:700 13px var(--sans);color:var(--warm)}.chip .n{font:700 15px/1.25 var(--serif);display:block}.chip .w{font-size:13px;color:var(--muted)}
.block{padding:22px 0;border-top:1px solid var(--ink)}.block>h2{font:800 22px var(--serif);margin:0 0 14px;display:flex;justify-content:space-between;align-items:baseline}
.block>h2 a{font:600 14px var(--sans);color:var(--lake)}
.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:22px 28px}@media(max-width:820px){.grid{grid-template-columns:1fr}}
.spotc{display:block;color:var(--ink);text-decoration:none;padding:12px 0}.spotc .hero{width:100%;aspect-ratio:16/10;object-fit:cover;background:var(--soft);display:block}.spotc h3{font:700 24px/1.2 var(--serif);margin:12px 0 4px}.spotc .dk{margin:0 0 8px;font-size:16px;color:var(--muted)}.spotc .ex{margin:0 0 10px;font:16px/1.55 var(--serif)}.spotc .gal{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin:4px 0 10px}.spotc .gal img{width:100%;aspect-ratio:1;object-fit:cover;background:var(--soft)}.spotc .go{font:700 14px var(--sans);color:var(--warm)}.spotc .meta{margin-top:4px}.row{display:grid;grid-template-columns:96px minmax(0,1fr);gap:14px;align-items:start}.row.noimg{grid-template-columns:1fr}
.row img{width:96px;height:96px;object-fit:cover;background:var(--soft)}.row h3{font:700 18px/1.25 var(--serif);margin:2px 0 4px;text-wrap:balance}.row p{margin:0;font-size:15px;color:var(--muted)}
.mke{display:flex;justify-content:space-between;align-items:center;gap:16px;padding:16px;border:1px solid var(--ink);border-left:6px solid var(--lake);margin:22px 0}
.mke .k{font:700 12px var(--sans);letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}.mke .hl{font:700 20px var(--serif)}
.mke .go{font:700 15px var(--sans);color:var(--lake);white-space:nowrap}
.hist{display:grid;grid-template-columns:200px minmax(0,1fr);gap:18px;align-items:start}@media(max-width:600px){.hist{grid-template-columns:1fr}}
.hist img{width:100%;aspect-ratio:4/3;object-fit:cover}.hist .yr{font:900 34px var(--plate);color:var(--lake)}
.cap{font-size:12px;color:var(--muted);margin-top:4px}
footer{border-top:3px double var(--ink);margin-top:30px;padding:18px 0 40px;font-size:14px;color:var(--muted);text-align:center}
footer a{color:var(--lake);display:inline-block;padding:3px 0}.evcal a{display:inline-block;padding:4px 2px;min-height:24px}.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.story{max-width:700px;margin:26px auto 0}.story h1{font:700 clamp(30px,4vw,42px)/1.12 var(--serif);margin:6px 0 12px;text-wrap:balance}
.story .body{font:400 19px/1.6 var(--serif)}.story .body p{margin:0 0 1em}
.gallery{display:grid;grid-template-columns:repeat(2,1fr);gap:12px;margin:22px 0}.gallery figure{margin:0}.gallery img{width:100%;aspect-ratio:1/1;object-fit:cover}.gallery figcaption{font:12px/1.4 var(--sans);color:var(--muted);margin-top:4px}.gallery figcaption a{color:var(--muted)}
.morelinks{border-top:1px solid var(--rule);margin:22px 0;padding-top:12px}.morelinks h2{font:700 13px var(--sans);text-transform:uppercase;letter-spacing:.08em;margin:0 0 8px}.morelinks ul{margin:0;padding-left:18px;font:16px/1.7 var(--sans)}
.spot-past{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:16px}.spot-past a{color:inherit;text-decoration:none}.spot-past img{width:100%;aspect-ratio:4/3;object-fit:cover}.spot-past h3{font:700 18px/1.2 var(--serif);margin:6px 0 2px}.story figure{margin:16px 0}.story img{width:100%;aspect-ratio:16/9;object-fit:cover}
.btn{display:inline-block;margin:18px 0;padding:12px 18px;background:var(--lake);color:var(--paper);font:700 16px var(--sans);border-radius:4px}
.story .body a.btn{color:var(--paper);text-decoration:none}
.more h2{font:800 20px var(--serif);border-top:1px solid var(--ink);padding-top:16px;margin-top:30px}
.cal-day{font:700 13px var(--sans);letter-spacing:.08em;text-transform:uppercase;border-bottom:1px solid var(--ink);padding:18px 0 6px}
.ev{display:grid;grid-template-columns:72px 90px minmax(0,1fr) auto;gap:14px;padding:10px 0;border-bottom:1px solid var(--rule);align-items:center}
.ev img{width:72px;height:54px;object-fit:cover;background:var(--soft)}.ev .t{font:700 15px var(--sans);color:var(--warm)}.ev .n{font:700 17px var(--serif)}.ev .w{font-size:14px;color:var(--muted)}.ev .d{font:15px/1.45 var(--serif);color:var(--ink);margin-top:3px;max-width:62ch}
.pill{font:700 11px var(--sans);letter-spacing:.06em;text-transform:uppercase;border:1px solid var(--rule);padding:3px 7px;border-radius:99px;color:var(--muted)}
.filters{display:flex;gap:8px;flex-wrap:wrap;margin:16px 0 4px}.filters button{border:1px solid var(--ink);padding:6px 12px;border-radius:99px;font:600 14px var(--sans);background:var(--paper);color:var(--ink);cursor:pointer}.filters button:hover{background:var(--soft)}.filters button.on{background:var(--ink);color:var(--paper)}.filters button:focus-visible{outline:2px solid var(--lake);outline-offset:2px}[hidden]{display:none!important}
.list a{display:block;padding:16px 0;border-bottom:1px solid var(--rule)}.list h3{font:700 21px/1.25 var(--serif);margin:2px 0 4px}.list p{margin:0;color:var(--muted)}
.pagehead{font:800 34px var(--serif);margin:24px 0 2px}.topics{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px 36px;padding-top:6px}.topics>.catchup{grid-column:1/-1;order:-1}@media(max-width:820px){.topics{grid-template-columns:1fr}}.topic{padding:18px 0 6px}.topic>h2{font:800 20px var(--serif);margin:0 0 4px;padding-top:10px;border-top:4px solid var(--lake);display:flex;justify-content:space-between;align-items:baseline}.topic.w>h2{border-top-color:var(--warm)}.topic>h2 a{font:600 14px var(--sans);color:var(--lake)}.topic.w>h2 a{color:var(--warm)}.topic .row{padding:12px 0;border-bottom:1px solid var(--rule)}.topic .row:last-child{border-bottom:0}.pagedek{color:var(--muted);margin:0 0 10px}.xbox{display:block;margin:18px 0;padding:12px 16px;border:1px solid var(--rule);border-left:4px solid var(--lake);background:var(--lake-soft);color:var(--ink);text-decoration:none}.xbox b{display:block;font:700 18px/1.3 var(--serif);margin-top:2px}.picks{display:grid;gap:12px;margin:14px 0 6px}.pick{display:grid;grid-template-columns:120px minmax(0,1fr);gap:14px;padding:12px;border:1px solid var(--rule);border-top:4px solid var(--warm);background:var(--paper);color:var(--ink);text-decoration:none}.pick img,.pick .evtile{width:120px;height:90px;object-fit:cover}.pick .evtile i{font-size:30px}.pick h3{font:700 19px/1.25 var(--serif);margin:2px 0 4px}.pick p{margin:0;font:15px/1.45 var(--serif)}.pick .t{font:700 13px var(--sans);color:var(--warm)}@media(max-width:520px){.pick{grid-template-columns:84px minmax(0,1fr)}.pick img,.pick .evtile{width:84px;height:66px}}.askbox{padding:16px 18px;background:var(--warm-soft);border-top:4px solid var(--warm);margin:14px 0 22px}.askbox p{margin:0 0 10px}.bzarch{font:600 15px/1.6 var(--sans);margin:18px 0 0;color:var(--buzz-ink)}.bzarch h3{font:800 18px var(--sans);margin:0 0 4px}.bzarch a{color:var(--buzz-ink);text-decoration:underline}.evtile{display:flex;flex-direction:column;align-items:center;justify-content:center;background:var(--lake);color:var(--on-color);font-family:var(--sans);line-height:1;text-align:center}.evtile b{font:700 10px var(--sans);letter-spacing:.1em;opacity:.85}.evtile i{font:800 22px var(--serif);font-style:normal;margin:2px 0}.evtile small{display:none;font:600 10px var(--sans);letter-spacing:.06em;text-transform:uppercase;opacity:.85}.evtile.k2{background:var(--ink);color:var(--paper)}.evtile.k3{background:var(--warm)}.evtile.k4{background:var(--warm-soft);color:var(--warm)}.evtile.k5{background:var(--lake-soft);color:var(--lake)}.ev .evtile{width:72px;height:54px}.chip .evtile{width:100%;height:110px}.chip .evtile i{font-size:40px}.chip .evtile b{font-size:12px}.chip .evtile small{display:block;margin-top:4px}@media(max-width:600px){.ev .evtile{grid-row:1/span 2;width:64px;height:48px}}.evcal{font:600 13px var(--sans);color:var(--muted);margin-top:4px}.evcal a{color:var(--lake)}@media(max-width:600px){.ev{grid-template-columns:64px minmax(0,1fr);gap:2px 12px;align-items:start}.ev img{grid-row:1/span 2;width:64px;height:48px}.ev .t{grid-column:2;font-size:14px}.ev>div{grid-column:2}.ev .pill{display:none}.ev[style*="grid-template-columns"]{grid-template-columns:minmax(0,1fr) auto!important}.ev[style*="grid-template-columns"]>div{grid-column:1}.ev[style*="grid-template-columns"] .pill{display:inline-block}}.filters.when{margin-bottom:0}.filters.kinds{margin-top:8px}.filters .free{border-color:var(--warm)!important}.filters button.on.free{background:var(--warm)!important;color:var(--on-color)!important;border-color:var(--warm)!important}@media(max-width:520px){.filters{flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none;padding-bottom:2px}.filters::-webkit-scrollbar{display:none}.filters button{flex:0 0 auto}}.corr{font:15px/1.5 var(--sans);background:var(--soft);border-left:4px solid var(--warm);padding:10px 14px;margin:18px 0}.story .body h2{font:800 20px var(--serif);margin:26px 0 6px}
/* Nov. 25: real estate */
.onmkt{margin:18px 0 0;padding:14px 16px;border:1px solid var(--rule);border-top:4px solid var(--lake)}.onmkt h2{display:flex;justify-content:space-between;align-items:baseline;margin:0 0 10px;font:800 18px var(--serif)}.onmkt h2 a{font:600 14px var(--sans);color:var(--lake)}
.rgrid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px}.rgrid.big{grid-template-columns:repeat(3,minmax(0,1fr));gap:18px;margin:8px 0 6px}@media(max-width:900px){.rgrid,.rgrid.big{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(max-width:520px){.rgrid,.rgrid.big{grid-template-columns:1fr}}
.rcard{display:flex;flex-direction:column;color:var(--ink);text-decoration:none;border:1px solid var(--rule);background:var(--paper)}.rcard:hover h3{color:var(--lake)}
.rpic{position:relative;aspect-ratio:4/3;overflow:hidden;background:var(--soft)}.rpic img{width:100%;height:100%;object-fit:cover;display:block}.rcred{position:absolute;right:6px;bottom:4px;font:11px var(--sans);color:#fff;text-shadow:0 1px 2px #000}
.rpic.map svg{width:100%;height:100%;display:block}.rosm{position:absolute;right:4px;bottom:2px;font:10px var(--sans);background:rgba(255,255,255,.8);padding:0 3px;color:#333}.rosm a{color:#333}
.rpic.none{display:flex;flex-direction:column;justify-content:flex-end;padding:12px 14px;background:var(--lake-soft)}.rpic.none span{font:700 11px var(--sans);letter-spacing:.08em;text-transform:uppercase;color:var(--lake)}.rpic.none b{font:900 26px/1.1 var(--plate);color:var(--lake)}
.rtxt{padding:10px 12px 12px}.rtxt h3{font:700 18px/1.25 var(--serif);margin:4px 0 2px}.rcard.small .rtxt h3{font-size:16px}.rf{font:600 14px var(--sans);color:var(--ink)}.rtxt p{margin:6px 0 0;font-size:15px;line-height:1.45;color:var(--muted)}
.rk{font:700 11px var(--sans);letter-spacing:.06em;text-transform:uppercase;color:var(--muted);margin-left:6px}.rsrc{font:12px var(--sans);color:var(--muted);margin-top:6px}.roh{font:700 13px var(--sans);color:var(--warm);margin-top:4px}
.rb{display:inline-block;font:700 11px var(--sans);letter-spacing:.06em;text-transform:uppercase;padding:2px 6px;border-radius:2px;color:var(--on-color);background:var(--lake)}.rb.new,.rb.price_cut{background:var(--warm)}.rb.pending,.rb.sold,.rb.off_market{background:var(--muted)}
.rsum{margin:10px 0 0;font:14px var(--sans);color:var(--muted)}.rsec{font:800 22px var(--serif);margin:28px 0 8px;padding-top:10px;border-top:4px solid var(--lake)}.rsec span{font:700 14px var(--sans);color:var(--muted);margin-left:6px}
.rmkt{display:flex;flex-wrap:wrap;gap:12px 28px;padding:14px 16px;margin:10px 0;background:var(--lake-soft);border-left:4px solid var(--lake)}.rmkt div{display:flex;flex-direction:column}.rmkt b{font:900 26px var(--plate);color:var(--lake)}.rmkt span{font:600 13px var(--sans);color:var(--muted)}.rmkt p{flex-basis:100%;margin:0;font:13px var(--sans);color:var(--muted)}
.remap-wrap{margin:14px 0 4px}#remap{height:380px;border:1px solid var(--rule);z-index:0}@media(max-width:600px){#remap{height:300px}}.remap-key{display:flex;flex-wrap:wrap;gap:6px 18px;margin-top:6px;font:13px var(--sans);color:var(--muted)}.remap-key .dot{display:inline-block;width:11px;height:11px;border-radius:50%;margin-right:5px;vertical-align:-1px;border:2px solid #fff;box-shadow:0 0 0 1px var(--rule)}.dot.r{background:#1F4E79}.dot.c{background:#C4511D}.leaflet-popup-content{font:14px/1.4 var(--sans)}
/* Nov. 25: guides, openings tracker, City Hall this week */
.picks .pick.noimg{display:block}@media(max-width:520px){.filters.when{flex-wrap:wrap;overflow:visible}}.guidetease{display:flex;flex-wrap:wrap;gap:4px 12px;align-items:baseline;margin:14px 0 4px;padding:12px 16px;border:1px solid var(--rule);border-left:4px solid var(--warm);background:var(--warm-soft);color:var(--ink);text-decoration:none}.guidetease .k{font:700 11px var(--sans);letter-spacing:.08em;text-transform:uppercase;color:var(--on-color);background:var(--warm);padding:3px 7px;border-radius:2px}.guidetease b{font:700 19px/1.3 var(--serif)}.guidetease .go{font:600 14px var(--sans);color:var(--warm-ink);margin-left:auto}.ocstrip{margin:18px 0 0;padding:14px 16px;border:1px solid var(--rule);border-top:4px solid var(--lake)}.ocstrip h2{display:flex;justify-content:space-between;align-items:baseline;margin:0 0 6px;font:800 18px var(--serif)}.ocstrip h2 a{font:600 14px var(--sans);color:var(--lake)}.ocstrip ul{list-style:none;margin:0;padding:0}.ocstrip li{padding:5px 0;font:16px/1.4 var(--serif)}.ocstrip li span{color:var(--muted);font-size:15px}.ocstrip b,.ocrow b{display:inline-block;font:700 11px var(--sans);letter-spacing:.06em;text-transform:uppercase;padding:2px 6px;border-radius:2px;margin-right:6px;color:var(--on-color);background:var(--lake)}.ocstrip b.closed,.ocrow b.closed,.ocstrip b.seasonal,.ocrow b.seasonal{background:var(--muted)}.ocstrip b.coming,.ocrow b.coming,.ocstrip b.closing,.ocrow b.closing{background:var(--warm)}.ocrow{display:grid;grid-template-columns:150px minmax(0,1fr);gap:12px;padding:12px 0;border-bottom:1px solid var(--rule)}.ocrow b{justify-self:start;height:fit-content}.ocrow h3{font:700 19px/1.3 var(--serif);margin:0}.ocrow h3 a{color:inherit}.ocrow .w{font:600 13px var(--sans);color:var(--muted);margin:2px 0}.ocrow p{margin:2px 0 0}.ocrow .src{color:var(--muted);font-size:14px}@media(max-width:520px){.ocrow{grid-template-columns:1fr;gap:4px}}.chw{display:block;margin:14px 0 20px;padding:14px 16px;border:1px solid var(--rule);border-left:4px solid var(--lake);background:var(--lake-soft);color:var(--ink);text-decoration:none}.chw h3{font:700 21px/1.25 var(--serif);margin:2px 0 4px}.chw p{margin:0;color:var(--muted)}.story .body ul{margin:0 0 14px;padding-left:22px}.story .body li{margin:0 0 6px}.gsec{margin:26px 0 0}.gsec>h2{font:800 22px var(--serif);margin:0 0 6px;padding-top:10px;border-top:4px solid var(--warm)}.gitem{padding:12px 0;border-bottom:1px solid var(--rule)}.gitem h3{font:700 19px/1.3 var(--serif);margin:0}.gitem h3 a{color:inherit}.gitem .gwhen{font:700 13px var(--sans);color:var(--warm);margin:3px 0}.gitem p{margin:2px 0 0}.gitem .meta{font:13px var(--sans);color:var(--muted);margin-top:4px}.gitem .meta a{color:var(--lake)}.comingup{margin:26px 0 0;padding:14px 16px;border:1px solid var(--rule);border-top:4px solid var(--ink)}.comingup h2{font:800 18px var(--serif);margin:0 0 6px}.comingup ul{list-style:none;margin:0;padding:0}.comingup li{padding:5px 0;font:16px/1.4 var(--serif);border-bottom:1px solid var(--rule)}.comingup li:last-child{border-bottom:0}.comingup li span{display:inline-block;min-width:110px;font:700 13px var(--sans);color:var(--muted)}.comingup li a{color:var(--ink)}.startgrid{display:grid;gap:10px;margin:14px 0}.startgrid a{display:block;padding:12px 14px;border:1px solid var(--rule);border-left:4px solid var(--lake);color:var(--ink);text-decoration:none}.startgrid a b{display:block;font:700 18px/1.3 var(--serif)}.startgrid a span{font:15px/1.4 var(--sans);color:var(--muted)}.newtag{display:inline-block;font:700 10px var(--sans);letter-spacing:.06em;text-transform:uppercase;color:var(--warm-ink);border:1px solid var(--warm);padding:1px 5px;border-radius:2px;margin-left:4px;vertical-align:2px}.ev.over{opacity:.5}.ev.over:not([hidden]) .t::after{content:" · ended"}.ev[hidden]{display:none!important}.chip.over{opacity:.45}.chip.over .t::after{content:" · ended"}.aboutline{margin:22px 0 0;padding:12px 14px;border:1px solid var(--rule);font:15px/1.45 var(--sans);color:var(--muted)}.aboutline a{color:var(--lake);font-weight:600}.gsec.past>h2{border-top-color:var(--rule);color:var(--muted)}.gsec.past ul{margin:0;padding-left:20px;color:var(--muted)}.gsec.past li{margin:0 0 4px}.basics{margin:10px 0 4px;font:600 14px/1.6 var(--sans);color:var(--muted)}.basics a{color:var(--lake)}.sbox{margin:14px 0 22px;padding:14px 16px;border:1px solid var(--rule);border-top:4px solid var(--lake)}.sbox h2{font:800 18px var(--serif);margin:0 0 6px}.sbox ul{margin:0 0 8px;padding-left:20px}.sbox li{margin:0 0 4px;font:16px/1.4 var(--serif)}.sbox a{color:var(--lake);font-weight:600}.sbox p{margin:4px 0 0;font:15px/1.45 var(--sans)}.sbox .sbnote{color:var(--muted)}.morelinks a{color:var(--lake);text-decoration:underline;font-weight:600}.sitetag{margin:4px 0 10px;font:14px/1.45 var(--sans);color:var(--muted)}.sitetag a{color:var(--lake);font-weight:600}details.follow>summary{cursor:pointer;font:700 15px var(--sans);color:var(--lake);margin:18px 0 0}
.dateline .mk{width:26px;height:26px;display:block}.foot-brand{display:flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:4px 10px;margin-bottom:8px;font:700 15px var(--sans);color:var(--ink)}.foot-brand img{width:28px;height:28px}.foot-brand em{font:italic 400 15px var(--serif);color:var(--muted)}
"""
# Dec. 3, 2026 (Ben): fonts are self-hosted from static/fonts/ (OFL, from Fontsource), so there's no render-blocking Google Fonts request.
FONTS = '<link rel="preload" href="/fonts/playfair-display-latin-900-normal.woff2" as="font" type="font/woff2" crossorigin>'
_UR = "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD"
FONT_FACES = (
    f'@font-face{{font-family:"Playfair Display";font-style:normal;font-weight:900;font-display:swap;src:url(/fonts/playfair-display-latin-900-normal.woff2) format("woff2");unicode-range:{_UR}}}'
    f'@font-face{{font-family:"Source Serif 4";font-style:normal;font-weight:200 900;font-display:swap;src:url(/fonts/source-serif-4-latin-opsz-normal.woff2) format("woff2");unicode-range:{_UR}}}'
    f'@font-face{{font-family:"Source Serif 4";font-style:italic;font-weight:200 900;font-display:swap;src:url(/fonts/source-serif-4-latin-opsz-italic.woff2) format("woff2");unicode-range:{_UR}}}'
    + "".join(f'@font-face{{font-family:"Source Sans 3";font-style:normal;font-weight:{w};font-display:swap;src:url(/fonts/source-sans-3-latin-{w}-normal.woff2) format("woff2");unicode-range:{_UR}}}' for w in (400, 600, 700)))
# Dec. 16, 2026 (persona pass 3): the stylesheet's address carries a short hash of its contents, so a returning reader's
# phone fetches the new file the moment the styles change instead of showing new sections unstyled from a cached copy.
import hashlib as _hashlib
CSS_VER = _hashlib.sha1((FONT_FACES + CSS).encode()).hexdigest()[:8]




def ext_links(html):
    """External links open in a new tab; internal links stay in the same tab."""
    def fix(m):
        tag, url = m.group(0), m.group(1)
        if url.startswith(SITE) or "target=" in tag:
            return tag
        return tag[:-1].replace(' rel="noopener"', '') + ' target="_blank" rel="noopener">'
    return re.sub(r'<a\b[^>]*?href="(https?://[^"]+)"[^>]*>', fix, html)



TICKER = ""  # "Top news" strip shown under the menu on every page (built from the newest day)


def make_ticker(d):
    """Day's most important headlines in story order (top section first), spotlight excluded, each linking to its story."""
    items = []
    for key, sec in d["sections"].items():
        if key == "spotlight":
            continue
        for it in sec:
            if it.get("hold") or it.get("tag") == "Listings":
                continue
            items.append((it["title"], f"/story/{d['date']}-{slug(it['title'])}.html"))
    seen = set()
    items = [x for x in items if not (x[0] in seen or seen.add(x[0]))][:8]
    if len(items) < 3:  # Nov. 25 (Ben): hide the ticker on thin days instead of scrolling one headline
        return ""
    _set = "".join(f'<a href="{u}">{e(t)}</a>' for t, u in items)
    _set2 = _set.replace("<a ", '<a tabindex="-1" ')  # Dec. 16, 2026 (persona pass 7): the repeat copy is for the scroll only
    _dur = max(30, sum(len(t) for t, _ in items) // 5)
    return (f'<div class="wrap"><div class="ticker" aria-label="Today&rsquo;s top headlines"><b>Top news</b><div class="vp"><div class="track" style="--dur:{_dur}s">'
            f'<div class="set">{_set}</div><div class="set" aria-hidden="true">{_set2}</div></div></div></div></div>')


def shell(title, body, d, active="Home", og=None, path="/", head=""):
    og = og or {}
    ogt, ogd = og.get("title", title), og.get("desc", "Bay View's morning paper: news, events and neighborhood talk for Milwaukee's Bay View, every morning by 6:30.")
    ogi = og.get("image") or SITE + "/og-default.png"
    meta = (f'<meta name="description" content="{e(ogd)}"><link rel="canonical" href="{SITE}{e(path)}">'
            f'<meta property="og:site_name" content="The Bay View Bulletin"><meta property="og:type" content="{og.get("type", "website")}">'
            f'<meta property="og:title" content="{e(ogt)}"><meta property="og:description" content="{e(ogd)}"><meta property="og:image" content="{e(ogi)}">'
            f'<meta property="og:url" content="{SITE}{e(path)}"><meta name="twitter:card" content="summary_large_image">'
            '<link rel="icon" href="/favicon.svg" type="image/svg+xml"><link rel="icon" href="/favicon-32.png" sizes="32x32"><link rel="apple-touch-icon" href="/apple-touch-icon.png"><link rel="manifest" href="/site.webmanifest">'
            '<meta name="theme-color" content="#1F4E79"><link rel="alternate" type="application/rss+xml" title="The Bay View Bulletin" href="/feed.xml">' + head)
    nav = "".join(f'<li><a href="{h}"{" class=on" if n == active else ""}>{n}</a></li>' for n, h in NAV
                  if not (n == "Real Estate" and not HOMES_LISTED))  # Ben, Nov. 26: menu item hidden until a home is for sale
    nav += f'<li class="find"><a href="/search.html" aria-label="Search" title="Search"{" class=on" if active == "Search" else ""}>{SEARCH_ICON}</a></li>'
    return ext_links(f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title>{meta}{FONTS}<link rel="stylesheet" href="/assets/v2.css?v={CSS_VER}"><script data-goatcounter="https://bayviewbulletin.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script></head><body>
<a class="skip" href="#main">Skip to content</a>
<header class="plate wrap"><div class="dateline"><span>{e(d['display_date'])}</span><a href="/" aria-label="The Bay View Bulletin home"><img class="mk" src="/mark.svg" alt="" width="26" height="26"></a><span>Bay View, Milwaukee</span></div>
<div class="rule"></div><h1><a href="/">The Bay View Bulletin</a></h1><p class="tag">Bay View's morning paper</p></header>
<nav class="sections" aria-label="Sections"><ul>{nav}</ul></nav>
{TICKER}<main id="main" class="wrap">{body}</main>
<footer><div class="wrap"><div class="foot-brand"><img src="/mark.svg" alt="" width="28" height="28"><span>The Bay View Bulletin</span><em>Bay View's morning paper</em></div>News, events and neighborhood talk, every morning by 6:30. No ads, no paywall.<br>Follow us on <a href="{FB_URL}">Facebook</a><br>{("Email the editor: <a href=" + chr(34) + "mailto:" + CONTACT_EMAIL + chr(34) + ">" + CONTACT_EMAIL + "</a><br>") if CONTACT_EMAIL else ""}Covering Bay View from the harbor and Jones Island to Holt and Morgan avenues, I-43 to the lake.<br>
Every item links to the original reporting. Each edition is put together with the help of AI tools that follow the editor&rsquo;s written rules (<a href="/about.html#how">how we work</a>). Photos belong to their credited owners. <a href="{TIPS}">Send a tip</a> · <a href="/ask.html">Ask the Bulletin</a> · <a href="/explainers.html">Explainers</a> · <a href="/guides.html">Guides</a> · <a href="/real-estate.html">Real estate</a> · <a href="/openings.html">Opened &amp; closed</a> · <a href="/start.html">Start here</a> · <a href="/about.html">About</a> · <a href="/corrections.html">Corrections</a> · <a href="/privacy.html">Privacy</a> · <a href="/schools.html">School days off</a> · <a href="/history.html">History</a> · <a href="/archive.html">Archive</a> · <a href="/rss.html">RSS feed</a></div></footer>
<script>(function(){{var n=document.querySelector('nav.sections ul');if(!n)return;function f(){{n.classList.toggle('end',n.scrollLeft+n.clientWidth>=n.scrollWidth-4)}}n.addEventListener('scroll',f,{{passive:true}});f();var o=n.querySelector('a.on');if(o&&o.offsetLeft+o.offsetWidth>n.clientWidth)n.scrollLeft=o.offsetLeft-20}})();</script><script>document.querySelectorAll('.chipwrap').forEach(function(w){{var c=w.querySelector('.chips'),b=w.querySelector('.chipnext');function f(){{c.classList.toggle('fits',c.scrollWidth<=c.clientWidth+4);c.classList.toggle('end',c.scrollLeft+c.clientWidth>=c.scrollWidth-4)}}c.addEventListener('scroll',f,{{passive:true}});window.addEventListener('resize',f);f();if(b)b.addEventListener('click',function(){{c.scrollBy({{left:c.clientWidth*0.8,behavior:'smooth'}})}})}});</script><script>document.addEventListener('click',function(ev){{var a=ev.target.closest&&ev.target.closest('a[href]');if(a&&a.host&&a.host!==location.host){{a.target='_blank';a.rel='noopener'}}}},true);</script></body></html>""")


ALL_STORIES = []
# Dec. 16, 2026 (persona audit, Ben: "Do all 8"): stories that follow one project (a council file, a development, a
# road rebuild) share a "thread" key (a string or a list). THREADS holds every story in each thread, from every issue,
# so a story page can link back to earlier steps and forward to newer ones. Thread names are in content/threads.json.
THREADS = {}
THREAD_NAMES = {}
# Dec. 16, 2026 (persona audit): civic stories land on City Hall by their tag too, not only by section; safety stories
# land on Safety by tag.
CIVIC_TAGS = {"Parking", "City services", "City Hall", "Development", "Government", "On the agenda", "Hoan Bridge / I-794", "Transportation", "Elections", "Taxes"}
SOCIAL_POST_RE = re.compile(r"/posts?/|/p/|/reels?/|/status/|/videos?/|/events/|/permalink|/photos?/|story_fbid|/comments/|/share/")
SOCIAL_RE = re.compile(r"facebook\.com|instagram\.com|fb\.com|threads\.net|(?<![a-z])x\.com|twitter\.com|reddit\.com")
SAFETY_TAGS = {"Safety", "Public safety", "Crime", "Fire"}


def threads_of(s):
    t = s.get("thread") or []
    return [t] if isinstance(t, str) else list(t)


ALL_BUZZ = []  # tabloid items from every day, newest day last
BRIEFS = []  # older headlines (launch catch-up) that link straight to the source


def srcmeta(s):
    """Source line under a headline; citywide stories that affect Bay View get a Citywide label."""
    return ("Citywide · " if s.get("citywide") else "") + (s.get("source_name") or "")


SCHOOLS = json.loads((ROOT / "content/school_calendar.json").read_text())["schools"]


def school_off(sch, day):
    """Label if students at this school have no class on `day` (weekends excluded), else None."""
    iso = day.isoformat()
    for a, b, lab in sch["off"]:
        if a <= iso <= b:
            return lab
    if sch.get("last_day") and iso > sch["last_day"]:
        return "Summer break"
    if sch.get("first_day") and iso < sch["first_day"]:
        return "Summer break"
    return None


def next_off(sch, day):
    for a, b, lab in sorted(sch["off"]):
        if a > day.isoformat():
            return dt.date.fromisoformat(a), dt.date.fromisoformat(b), lab
    return None


def short_date(d0):
    # Dec. 16, 2026 (persona pass 2): AP style, so "May 28" and "June 15" without a stray period, "Sept." for September.
    mon = {5: "May", 6: "June", 7: "July", 3: "March", 4: "April", 9: "Sept."}.get(d0.month, d0.strftime("%b."))
    return d0.strftime("%a. ") + mon + " " + str(d0.day)


def schools_tile(day):
    mps = SCHOOLS[0]
    if day.weekday() >= 5:
        v = "No school (weekend)"
    else:
        lab = school_off(mps, day)
        v = f"No school: {lab}" if lab else "MPS in session"
    # other Bay View schools that differ from MPS today, else next MPS day off
    diff = [x["short"] for x in SCHOOLS[1:] if day.weekday() < 5 and bool(school_off(x, day)) != bool(school_off(mps, day))]
    nxt = day + dt.timedelta(days=1)
    while nxt.weekday() >= 5:
        nxt += dt.timedelta(days=1)
    tom = [x["short"] for x in SCHOOLS if school_off(x, nxt) and school_off(x, nxt) != "Summer break" and not (school_off(x, day) and day.weekday() < 5)]
    when = "Tomorrow" if (nxt - day).days == 1 else nxt.strftime("%A")
    if diff and not school_off(mps, day):
        s_ = "Off today: " + ", ".join(diff)
    elif tom:
        s_ = f"{when}, no school: " + ("all Bay View schools" if len(tom) == len(SCHOOLS) else ", ".join(tom))
    elif day.weekday() < 5 and school_off(mps, day) and school_off(mps, day) != "Summer break":
        back = day + dt.timedelta(days=1)
        while back.weekday() >= 5 or school_off(mps, back):
            back += dt.timedelta(days=1)
        s_ = f"Classes resume {short_date(back)}"
    else:
        n = next_off(mps, day)
        s_ = (f"Next day off: {short_date(n[0])}" + ("" if n[0] == n[1] else f"–{n[1].day}" if n[0].month == n[1].month else f" – {short_date(n[1])}")) if n else ""
        # Dec. 16, 2026 (persona pass 4): a break of a few days says when classes start again.
        if n and (n[1] - n[0]).days >= 2:
            back = n[1] + dt.timedelta(days=1)
            while back.weekday() >= 5 or school_off(mps, back):
                back += dt.timedelta(days=1)
            s_ += f"; back {short_date(back)}"
    # Dec. 17, 2026 (persona pass 12 leftover): in winter, say that snow days aren't on the calendar.
    if day.month in (12, 1, 2, 3) and s_.startswith("Next day off"):
        s_ += " (snow days aren't listed)"
    return v, s_


def schools_page(d):
    day = dt.date.fromisoformat(d["date"])
    rows = []
    for x in SCHOOLS:
        up = []
        for a, b, lab in sorted(x["off"]):
            if b < day.isoformat():
                continue
            A, B = dt.date.fromisoformat(a), dt.date.fromisoformat(b)
            when = short_date(A) if A == B else f"{short_date(A)} – {short_date(B)}"
            back = ""
            if B > A:  # a break of several days: say when class starts again (next weekday that isn't another day off)
                nxt = B + dt.timedelta(days=1)
                while (nxt.weekday() >= 5 or school_off(x, nxt)) and (nxt - B).days < 30:
                    nxt += dt.timedelta(days=1)
                back = f" (back in class {short_date(nxt)})"
            up.append(f"<li><b>{e(when)}</b> · {e(lab)}{e(back)}</li>")
        today_lab = school_off(x, day) if day.weekday() < 5 else "Weekend"
        status = (f"No school {e(short_date(day))} ({e(today_lab)})" if today_lab else f"In session {e(short_date(day))}")  # pass 8: dated, so it reads right in the evening
        # Dec. 16, 2026 (persona pass 9): name the next school day, so the line also answers "is there school tomorrow?"
        _nx = day + dt.timedelta(days=1)
        while (_nx.weekday() >= 5 or school_off(x, _nx)) and (_nx - day).days < 30:
            _nx += dt.timedelta(days=1)
        status += f" · Next school day {e(short_date(_nx))}, unless a snow day is called"
        addr = f' · {e(x["address"])}' if x.get("address") else ""
        note = f'<p class="pagedek">{e(x["note"])}</p>' if x.get("note") else ""
        last = f'<li><b>{e(short_date(dt.date.fromisoformat(x["last_day"])))}</b> · Last day of school</li>' if x.get("last_day") and x["last_day"] >= day.isoformat() else ""
        rows.append(f'<section class="school"><h2>{e(x["name"])}</h2><p class="kicker">{status}{addr}</p>{note}<ul>{"".join(up)}{last}</ul>'
                    f'<p class="src">Source: <a href="{e(x["source_url"])}" rel="noopener">{e(x["source_name"])}</a></p></section>')
    return (f'<h1 class="pagehead">School days off</h1><p class="pagedek">When Bay View kids are out of school this year. Snow days and emergency closures are posted on the front page the morning they happen. '
            f'Schools can change dates, so check with yours.</p>'
            + ('<a class="guidetease" href="/guide/winter-break-with-kids.html"><span class="k">Guide</span><b>Winter break with kids</b><span class="go">Skating, sledding, museums and holiday hours →</span></a>'
               if any(g["slug"] == "winter-break-with-kids" and g.get("status") != "planned" and d["date"] <= g["season"]["end"] for g in GUIDES) else "")
            + "".join(rows))



def buzz_card(b, big=False):
    stamp = '<span class="stamp">Unconfirmed</span>' if b.get("unconfirmed") else ""
    who = e(b.get("who") or "A neighbor") + ("" if (b.get("who") or "") == (b.get("where") or "") else f' in {e(b.get("where") or "the group")}')
    im = b.get("image")
    pic = (f'<figure class="bzimg"><img src="{e(im["src"])}" alt="{e(im.get("alt", ""))}" loading="lazy">'
           f'<figcaption>{cap_label(im)}<a href="{e(im.get("credit_url") or "#")}" rel="noopener">{e(im.get("credit", ""))}</a></figcaption></figure>') if im else ""
    return (f'<article class="bz{" hot" if b.get("tone") == "hot" else ""}">{stamp}{pic}<span class="bk">{e(b["kicker"])}</span>'
            f'<h3>{e(b["headline"])}</h3><p>{e(b["body"])}</p>'
            f'<a class="via" href="{e(b["source_url"])}" rel="noopener">— {who} · {("see the post" if SOCIAL_POST_RE.search(b["source_url"]) else "visit their page") if SOCIAL_RE.search(b["source_url"]) else "visit their site"} →</a></article>')


BUZZ_NOTE = ("The Bay View Buzz rounds up what neighbors are posting about local businesses, events and oddities in public groups and on social media "
             "(the Bay View Town Hall and Bay View Events &amp; Other Shenanigans groups on Facebook, Reddit, Instagram). It's chatter, not reporting: items marked Unconfirmed haven't been verified. "
             "Want something corrected or removed? <a href=\"{TIPS}\">Tell us</a>.")


def feature_html(url, img, kicker, title, dk, meta, internal=True):
    """Big featured story at the top of a section page."""
    rel = "" if internal else ' rel="noopener"'
    pic = (f'<figure><img src="{e(img["src"])}" alt="{e(img.get("alt", ""))}"></figure>'
           f'<div class="cap">Photo: {e(img.get("credit", ""))}</div>') if img else ""
    return (f'<a class="lead feature" href="{e(url)}"{rel}>{pic}<span class="kicker">{e(kicker)}</span><h2>{e(title)}</h2>'
            + (f'<p>{e(dk)}</p>' if dk else "") + f'<div class="meta">{e(meta)}{"" if internal else " · Read the story →"}</div></a>')


def paras(text):
    # Dec. 22, 2026: story bodies write links as [label](https://...); they showed as raw text, so turn them into links
    import html as _h, re as _re
    # Jan. 1, 2027: links to our own pages ([label](/story/...)) count too; they printed as raw code in six stories.
    _md = _re.compile(r"\[([^\]\n]+)\]\(((?:https?://|/(?!/))[^)\s]+)\)")
    e = lambda t: _md.sub(lambda m: f'<a href="{m.group(2)}" rel="noopener">{m.group(1)}</a>', _h.escape(str(t or ""), quote=True))
    out = []
    for p in (text or "").split("\n\n"):
        p = p.strip()
        if not p:
            continue
        lines = [l.strip() for l in p.split("\n") if l.strip()]
        if lines and any(l.startswith("- ") for l in lines):
            # Dec. 2, 2026 audit: a lead-in line followed by "- " bullets used to render as one run-on paragraph
            buf, items = [], []
            for l in lines:
                if l.startswith("- "):
                    if buf:
                        out.append(f"<p>{e(' '.join(buf))}</p>"); buf = []
                    items.append(l[2:])
                else:
                    if items:
                        out.append("<ul>" + "".join(f"<li>{e(i)}</li>" for i in items) + "</ul>"); items = []
                    buf.append(l)
            if buf:
                out.append(f"<p>{e(' '.join(buf))}</p>")
            if items:
                out.append("<ul>" + "".join(f"<li>{e(i)}</li>" for i in items) + "</ul>")
        else:
            out.append(f"<p>{e(p)}</p>")
    return "".join(out)


def gallery_html(s):
    g = s.get("gallery") or []
    if not g:
        return ""
    return ('<div class="gallery">' + "".join(
        f'<figure><a href="{e(i["src"])}"><img src="{e(i["src"])}" alt="{e(i.get("alt", ""))}" loading="lazy"></a>'
        f'<figcaption>{e(i.get("alt", ""))} · Photo: <a href="{e(i.get("credit_url") or "#")}" rel="noopener">{e(i.get("credit", ""))}</a></figcaption></figure>'
        for i in g) + "</div>")


def links_html(s):
    ls = s.get("links") or []
    if not ls:
        return ""
    # Dec. 16, 2026 (persona pass 6): spotlights keep the business name; other stories get a short heading, not the headline again.
    name = s["title"].replace("Spotlight: ", "") if s["title"].startswith("Spotlight: ") else ""
    return (f'<section class="morelinks"><h2>{"More about " + e(name) if name else "Links for this story"}</h2><ul>'
            + "".join(f'<li><a href="{e(l["url"])}" rel="noopener">{e(l["label"])}</a></li>' for l in ls) + "</ul></section>")

ALL_HISTORY = []  # one Bay View history item per day (Ben, Nov. 13)


def history_title(h):
    if h.get("title"):
        return h["title"]
    t = h.get("text", "").split(". ")[0]
    return (t[:90] + "…") if len(t) > 90 else t


def history_page(d):
    """Write the day's history item to its own story page; return its URL."""
    h = d["history"]
    title = history_title(h)
    url = f"/history/{d['date']}-{slug(title)}.html"
    img = h.get("image") or {}
    fig = (f'<figure><img src="{e(img["src"])}" alt="{e(img.get("alt", ""))}"><div class="cap">Photo: <a href="{e(img.get("credit_url") or h.get("source_url") or "#")}">{e(img.get("credit", ""))}</a></div></figure>') if img else ""
    when = {"on this day": "On this day", "this week": "This week in history", "this month": "This month in history"}.get(h.get("match"), "")
    now = h.get("now")
    nowh = f'<p class="pagedek" style="margin:14px 0"><strong>Now:</strong> <a href="{e(now["url"])}" style="color:var(--lake)">{e(now["name"])}</a></p>' if now else ""
    src = f'<a class="btn" href="{e(h["source_url"])}">Source: {e(h["source_name"])} →</a>' if h.get("source_url") else ""
    body = (f'<article class="story"><span class="kicker">{" · ".join(e(str(x)) for x in ["Bay View history", when, h.get("year") or ""] if x)}</span><h1>{e(title)}</h1>{fig}'
            f'<div class="body">{paras(h.get("body") or h.get("text"))}</div>{nowh}{gallery_html(h)}{links_html(dict(h, title=title))}{src}'
            f'<p class="pagedek" style="margin-top:22px"><a href="/history.html" style="color:var(--lake)">More Bay View history →</a></p></article>')
    (OUT / "history").mkdir(exist_ok=True)
    (OUT / url.lstrip("/")).write_text(shell(title + " · Bay View history · The Bay View Bulletin", body, d, "", {"title": title, "desc": h.get("text", "")[:200], "image": og_img(img.get("src"), "history"), "type": "article"}, url,
        ld({"@context": "https://schema.org", "@type": "Article", "headline": title, "datePublished": d["date"], "dateModified": d["date"], "articleSection": "History",
            **({"image": [abs_url(img["src"])]} if img.get("src") else {}), "author": PUBLISHER, "publisher": PUBLISHER, "mainEntityOfPage": SITE + url})))
    ALL_HISTORY.append(dict(h, title=title, url=url, issue_date=d["date"], display_date=d["display_date"]))
    return url


def build_one(d, newest):
    day = dt.date.fromisoformat(d["date"])

    stories = []
    for key, items in d["sections"].items():
        for it in items:
            if it.get("hold") or it.get("tag") == "Listings":
                continue
            it = dict(it, section=SECTION_OF.get(key, key), key=key, url=f"/story/{d['date']}-{slug(it['title'])}.html", _order=len(stories))
            stories.append(it)
            ALL_STORIES.append(dict(it, issue_date=d["date"], display_date=d["display_date"]))
    buzz = [b for b in d.get("buzz", []) if not b.get("hold")]
    ALL_BUZZ.append((d, buzz))
    for c in d.get("catching_up", []):
        if c.get("section"):
            BRIEFS.append(dict(c, label=SECTION_OF.get(c["section"], "Bay View")))
    # The daily business spotlight always gets its own block and is never the lead or a side headline.
    news = [s for s in stories if s["key"] != "spotlight"] or stories
    # Lead (Nov. 25, Ben): weather leads only when people must act (the day file marks that story "urgent": true, e.g. a
    # snow emergency or storm warning). On thin days with no Bay View news story to lead with, lead with the best Bay View
    # item of any kind: the day file's "lead" pick ({"kind": "buzz" | "spotlight" | "event" | "story", "title": ...}),
    # else the first photo Buzz item that is confirmed and not a stock photo, else the spotlight, else today's event with a flyer.
    def _story_ok(x):
        return x["key"] != "spotlight" and not (is_weather(x) and not x.get("urgent")) and not x.get("citywide")
    pick = d.get("lead") or {}
    # Jan. 1, 2027 (Ben: "Fix everything", January audit item 2): a recap (New on KK, City Hall this week) never leads, even
    # when the day file picks it. The day's local story does; when the only new story is a citywide one, that one leads.
    _recaps = [x for x in stories if is_recap(x)] if d["date"] >= RECAP_RULE_FROM else []
    if _recaps and pick.get("kind") == "story" and any(x["title"] == pick.get("title") for x in _recaps):
        pick = {}
    lead = None
    if pick.get("kind") in ("story", "spotlight"):
        lead = next((x for x in stories if x["title"] == pick.get("title") or (pick["kind"] == "spotlight" and x["key"] == "spotlight")), None)
    if lead is None and not pick:
        cands = [x for x in stories if _story_ok(x) and x not in _recaps]
        if not cands and _recaps:
            cands = [x for x in stories if x["key"] != "spotlight" and x not in _recaps and not (is_weather(x) and not x.get("urgent"))]
        lead = next((x for x in cands if x.get("image")), cands[0] if cands else None)
    lead_buzz = None
    if lead is None:
        _bz = [b for b in buzz if b.get("image") and not b.get("unconfirmed") and "stock photo" not in b["image"].get("alt", "").lower()]
        _ev = [ev for ev in d["events"] if ev["day"].startswith("Today") and ev.get("image")]
        _sp = next((x for x in stories if x["key"] == "spotlight"), None)
        if pick.get("kind") == "buzz":
            lead_buzz = next((b for b in buzz if b["headline"] == pick.get("title")), None)
        elif pick.get("kind") == "event":
            _ev = [ev for ev in d["events"] if ev["title"] == pick.get("title")] or _ev
        if lead_buzz is None and pick.get("kind") in (None, "buzz") and _bz:
            lead_buzz = _bz[0]
        if lead_buzz:
            _first = dek({"body": lead_buzz["body"].strip()})
            lead = {"key": "alt", "url": "/buzz.html", "section": "The Bay View Buzz · " + lead_buzz["kicker"], "title": lead_buzz["headline"],
                    "dek": _first, "image": lead_buzz["image"], "meta": (lead_buzz.get("who") or "A neighbor") + ("" if (lead_buzz.get("who") or "") == (lead_buzz.get("where") or "") else " in " + (lead_buzz.get("where") or "the group"))}
        elif _sp and pick.get("kind") in (None, "spotlight"):
            lead = _sp
        elif _ev:
            ev0 = _ev[0]
            lead = {"key": "alt", "url": ev0["link"], "section": "Today in Bay View · " + ev0["when"], "title": ev0["title"], "dek": ev0.get("desc", ""),
                    "image": {"src": venue_img(ev0), "alt": "Flyer: " + ev0["title"], "credit": ev0["where"].split(",")[0]}, "meta": ev0["where"]}
        else:
            lead = next((x for x in news if x.get("image")), news[0])
    rest = [s for s in stories if s is not lead]

    # story pages
    for s in stories:
        others = "".join(f'<a href="{o["url"]}"><span class="kicker">{e(o["section"])}</span><h3>{e(o["title"])}</h3><p>{e(dek(o))}</p></a>' for o in stories if o is not s)[:6000]
        img = (f'<figure><img src="{e(s["image"]["src"])}" alt="{e(s["image"]["alt"])}"><div class="cap">{cap_label(s["image"])}<a href="{e(s["image"]["credit_url"])}">{e(s["image"]["credit"])}</a></div></figure>') if s.get("image") else ""
        src = f'<a class="btn" href="{e(s["source_url"])}">Read the full story at {e(s["source_name"])} →</a>' if s.get("source_url") and not is_recap(s) else ""
        _x = explainer_for(s)
        _xbox = f'<a class="xbox" href="/explainer/{_x["slug"]}.html"><span class="kicker">Background · Explainer</span><b>{e(_x["title"])} →</b></a>' if _x else ""
        # Dec. 16, 2026 (persona audit): every story says when it ran here and when its source published it.
        _pub = f'Published in the Bulletin {e(d["display_date"])}'
        if s.get("source_name"):
            _sd = s.get("date") or ""
            try:
                _sd = dt.date.fromisoformat(_sd).strftime("%B %-d, %Y")
            except ValueError:
                pass
            _pub += f' · Source: {e(s["source_name"])}' + (f', {e(_sd)}' if _sd else "")
        if s.get("updated") and s.get("updated") != d["date"]:
            try:
                _pub += f' · Updated {dt.date.fromisoformat(s["updated"]).strftime("%B %-d, %Y")}'
            except ValueError:
                pass
        elif s.get("updated"):
            # Dec. 16, 2026 (persona pass 3): a same-day update shows the edition's update time, not a bare "Updated".
            _pub += f' · Updated {e(d["updated_at"])}' if d.get("updated_at") else " · Updated today"
        _pub = f'<p class="publine">{_pub}</p>'
        # Dec. 16, 2026 (persona audit): stories in a thread link to the newer steps at the top, and list every step at the bottom.
        _fwd, _follow = "", ""
        for _t in threads_of(s):
            _steps = THREADS.get(_t, [])
            if len(_steps) < 2:
                continue
            _newer = [x for x in _steps if (x["issue_date"], x["order"]) > (d["date"], s.get("_order", 0)) and x["url"] != s["url"]]
            if _newer and not _fwd:
                _n = _newer[-1]
                _fwd = (f'<a class="fwd" href="{_n["url"]}"><span class="kicker">Newer on this story · {e(_n["display_date"])}</span>'
                        f'<b>{e(_n["title"])} →</b></a>')
            _li = "".join((f'<li class="here"><span>{e(x["display_date"].split(",", 1)[-1].strip())}</span> {e(x["title"])} <em>(this story)</em></li>' if x["url"] == s["url"]
                           else f'<li><span>{e(x["display_date"].split(",", 1)[-1].strip())}</span> <a href="{x["url"]}">{e(x["title"])}</a></li>') for x in _steps)
            # Dec. 16, 2026 (persona pass 6): a story in several threads shows the first timeline open and folds the rest.
            if _follow:
                _follow += f'<details class="follow"><summary>Also follow: {e(THREAD_NAMES.get(_t, _t))} ({len(_steps)} stories)</summary><section class="follow"><ol>{_li}</ol></section></details>'
            else:
                _follow += f'<section class="follow"><h2>Follow this story: {e(THREAD_NAMES.get(_t, _t))}</h2><ol>{_li}</ol></section>'
        # Jan. 1, 2027 (January audit item 5): a preview whose result we don't have as a story says where it stands, as of a date.
        _st = CIVIC.get("status", {}).get(s["url"])
        if _st:
            _fwd += (f'<p class="corr stand1"><strong>{"Result" if _st.get("state") == "done" else "Where it stands"} (checked {e(short_date(dt.date.fromisoformat(_st["as_of"])))}):</strong> {paras(_st["text"])[3:-4]}'
                     + (f' <a href="{e(_st["url"])}">{e(_st.get("source") or "Source")} →</a>' if _st.get("url") else "") + '</p>')
        body = (f'<article class="story"><span class="kicker">{"Ask the Bulletin · " if s.get("ask") else ""}{e(s["section"])}{" · Citywide" if s.get("citywide") else ""}{" · Weekly recap" if is_recap(s) else ""} · {e(d["display_date"])}</span><h1>{e(s["title"])}</h1><p class="sitetag">From The Bay View Bulletin, free daily news for Milwaukee&rsquo;s Bay View neighborhood. <a href="/">Today&rsquo;s edition</a> · <a href="/start.html">New here?</a></p>{_pub}{_fwd}{img}'
                f'<div class="body">{paras(s.get("body"))}</div>{_xbox}' + (f'<p class="corr"><strong>{"Update" if s.get("correction_type") == "update" else "Correction"}:</strong> {e(s["correction"])}' + (f' <a href="{e(s["update_url"])}">Read it &rarr;</a>' if s.get("update_url") else "") + '</p>' if s.get("correction") else "") + f'{_follow}{gallery_html(s)}{links_html(s)}{src}<p class="aboutline">The Bay View Bulletin is a free daily roundup of news from Bay View, Milwaukee, with every item linked to its source. <a href="/">Today&rsquo;s front page →</a> · <a href="/start.html">New to Bay View? Start here</a> · <a href="/about.html">About us</a></p><section class="more side"><h2>More from Bay View today</h2>{others}</section></article>')
        (OUT / s["url"].lstrip("/")).write_text(shell(s["title"] + " · The Bay View Bulletin", body, d, "", {"title": s["title"], "desc": dek(s), "image": og_img((s.get("image") or {}).get("src"), s.get("section", "")), "type": "article"}, s["url"], story_ld(s, d)))

    # utilities
    rise, sset = sunrise_sunset(day)
    today_events = [ev for ev in d["events"] if ev["day"].startswith("Today")]
    days_to_winter = (dt.date(day.year, 12, 1) - day).days
    U = d.get("utilities", {})
    def ut(key, label, fallback_v, fallback_s, href=""):
        x = U.get(key) or {}
        return (label, x.get("v") or fallback_v, x.get("s") or fallback_s, x.get("class", ""), x.get("href") or href)
    # Nov. 17 (Ben): four tiles. "Today" was dropped (events are already on the page) and Parking folded into the street tile.
    winter = (f"Winter parking rules in {days_to_winter} days" if days_to_winter > 0 else "Winter parking rules in effect", "Dec. 1 to March 1")
    st = U.get("pickup") or {}
    # Dec. 16, 2026 (persona pass 2, Ben: "go with your picks"): the daily run can add utilities.snow_emergency
    # {"status": "declared" or "none", "text": what the city said, "as_of": "5:10 a.m.", "href": the city's page}.
    # A declared emergency takes over the parking tile; "none" adds a short line so readers know someone checked.
    _se = U.get("snow_emergency") or {}
    if _se.get("status") == "declared":
        st = {"v": "Snow emergency declared", "s": _se.get("text") or "Check the city's rules for which side to park on", "class": "warm",
              "href": _se.get("href") or "https://city.milwaukee.gov/Snow"}
    elif _se.get("status") == "none" and st:
        st = dict(st, s=(st.get("s") or "") + f' · No snow emergency{" as of " + _se["as_of"] if _se.get("as_of") else ""}')
    # Dec. 16, 2026 (persona audit): a parking tile about the winter or night rules opens the Bulletin's own explainer,
    # which sums up the rules and links the city's pages (the city PDF stays linked from there).
    _park_x = next((x for x in EXPLAINERS if x["slug"] == "winter-parking-and-snow"), None)
    if _park_x and re.search(r"winter parking|night parking|overnight parking|snow emergency", f'{st.get("v", "") or winter[0]} {st.get("s", "")}', re.I):
        st = dict(st, href=f'/explainer/{_park_x["slug"]}.html')
    utils = [
        ut("weather", "Weather", "Today's forecast →", "National Weather Service", "https://forecast.weather.gov/MapClick.php?lat=42.99&lon=-87.89"),
        ("Streets & parking", st.get("v") or winter[0], st.get("s") or winter[1], st.get("class", "warm" if 0 < days_to_winter <= 7 else ""), st.get("href") or "https://city.milwaukee.gov/mpw/parking/meter"),
        ut("schools", "Schools", *schools_tile(day), "/schools.html"),
        ("Sun over the lake", f"↑ {rise} · ↓ {sset}", "Bay View shoreline", "", ""),
    ]
    _w = list(utils[0])
    if re.match(r"^-?\d+°", str(_w[1])):
        # Dec. 16, 2026 (persona pass 2): the reading is from when the issue was made, so it doesn't say "Now" all day.
        _w[1] = ((U.get("weather") or {}).get("as_of") or "This morning") + " " + _w[1]
        if _w[2] and not str(_w[2]).lower().startswith(("today", "tonight")):
            _w[2] = "Today: " + _w[2][0].lower() + _w[2][1:]
    _w[3] = (str(_w[3]) + " wx").strip()
    utils[0] = tuple(_w)
    util_html = "".join((f'<a class="util {c}" href="{e(h)}">' if h else f'<div class="util {c}">') + f'<span class="k">{k}</span><span class="v">{e(v)}</span><span class="s">{e(s_)}</span>' + ("</a>" if h else "</div>") for k, v, s_, c, h in utils)
    # Dec. 16, 2026 (persona pass 6): an optional utilities.weather.tonight line ("Tonight: low near 22, snow after midnight")
    # replaces the morning reading on the tile after 5 p.m.
    _tn = (U.get("weather") or {}).get("tonight")
    if _tn:
        util_html = util_html.replace('class="util wx"', f'class="util wx" data-tonight="{e(_tn)}"', 1)
    # Headline ticker: the day's most important news, in story order (top section first), each linking to its story.

    tops = [s for s in rest if s["key"] == "top"]; side_items = (tops + [s for s in rest if s["key"] not in ("top", "spotlight")])[:max(3, len(tops))]
    side = "".join(f'<a href="{s["url"]}"><span class="kicker">{e(s["section"])}{" · Weekly recap" if is_recap(s) and s.get("weekly") != "cityhall" else ""}</span><h3>{e(s["title"])}</h3><p>{e(dek(s))}</p></a>' for s in side_items)
    # Nov. 25 (Ben): on thin days the right column fills with a Buzz item and today's events instead of sitting empty.
    tease_buzz = next((b for b in buzz if b is not lead_buzz), None)
    _fill = 3 - len(side_items)
    if _fill > 0:
        _evlinks = {ev.get("link") for ev in d["events"]}  # Nov. 26: no Buzz item that's also an event card below
        for b in [b for b in buzz if b is not lead_buzz and b is not tease_buzz and b.get("source_url") not in _evlinks][:1]:
            side += f'<a href="/buzz.html"><span class="kicker">The Buzz · {e(b["kicker"])}</span><h3>{e(b["headline"])}</h3><p>{e(dek({"body": b["body"].strip()}))}</p></a>'
            _fill -= 1
        # Nov. 27 (Ben): never repeat the lead as a "Today" card (Acme's Black Friday post led as Buzz and also showed as
        # an event): skip events with the lead's title, the lead Buzz item's link, or the lead's venue in the lead headline.
        _lead_links = {x for x in ((lead_buzz or {}).get("source_url"), lead.get("source_url"), lead.get("link")) if x}
        _lead_t = (lead.get("title") or "").lower()
        _eve = sorted([ev for ev in today_events if not (ev["title"] == lead.get("title") or ev.get("link") in _lead_links
                       or (len(ev["where"].split(",")[0]) > 4 and ev["where"].split(",")[0].lower() in _lead_t))],
                      key=lambda ev: not re.search(r"\b([5-9]|1[01])(:\d\d)?(-\d+)?\s*(pm|p\.m\.)", ev["when"], re.I))
        for ev in _eve[:max(0, _fill)]:
            side += f'<a href="/events.html#today"><span class="kicker">Today · {e(ev["when"])}</span><h3>{e(ev["title"])}</h3><p>{e(ev["where"].split(",")[0])}' + (f' · {e(ev["desc"])}' if ev.get("desc") else "") + '</p></a>'
    lead_img = f'<figure><img fetchpriority="high" src="{e(lead["image"]["src"])}" alt="{e(lead["image"]["alt"])}"><div class="cap">{cap_label(lead["image"])}{e(lead["image"]["credit"])}</div></figure>' if lead.get("image") else ""
    # Nov. 17: a crime or safety lead gets a smaller photo, so the front page doesn't open on a grim full-width image.
    lead_cls = "lead textlead" if (lead["key"] == "safety" or "safety" in (lead.get("also") or []) or lead.get("tag") == "Safety") else "lead"
    # "Bay View in 60 seconds": the day's "briefing" bullets, or an automatic version.
    brief_items = d.get("briefing") or []
    if not brief_items:
        w = (U.get("weather") or {})
        if w.get("v"):
            brief_items.append({"text": f'Weather: {w["v"]}' + (f', {w["s"]}' if w.get("s") else "") + "."})
        brief_items.append({"text": "Top story: " + lead["title"] + ".", "url": lead["url"]})
        eve = [ev for ev in today_events if re.search(r"\b([5-9]|1[01])(:\d\d)?\s*(pm|p\.m\.)", ev["when"], re.I)] or today_events
        if eve:
            _n = len(today_events)
            brief_items.append({"text": (f'Today: {_n} things to do, including {eve[0]["title"]} at {eve[0]["where"].split(",")[0]} ({eve[0]["when"]}).' if _n > 1
                                         else f'Today: {eve[0]["title"]} at {eve[0]["where"].split(",")[0]} ({eve[0]["when"]}).'), "url": "/events.html#today"})
        if buzz:
            brief_items.append({"text": "Buzz: " + buzz[0]["headline"] + ".", "url": "/buzz.html"})
        sp_ = next((x for x in stories if x["key"] == "spotlight"), None)
        if sp_:
            brief_items.append({"text": "Spotlight: " + sp_["title"].replace("Spotlight: ", "") + ". " + dek(sp_).rstrip(".") + ".", "url": "/spotlight.html"})
    # Dec. 8, 2026 (Ben): no repeats at the top of the homepage. "60 seconds" never repeats the weather
    # (the Weather tile shows it) or the lead story (it sits right beside the box), and a bullet that
    # points at "/" links to its own story page when one matches.
    def _words(t):
        return set(re.findall(r"[a-z0-9]{4,}", (t or "").lower()))

    def _same_story(t, words):
        return bool(words) and len(_words(t) & words) >= max(3, len(words) // 2)

    _lead_w = _words(lead.get("title"))
    _kept = []
    for _bitem in brief_items:
        _bt, _bu = _bitem.get("text", ""), _bitem.get("url") or ""
        if _bu.startswith("https://forecast.weather.gov") or _bt.startswith("Weather:"):
            continue
        if _bu == lead.get("url") or _same_story(_bt, _lead_w):
            continue
        if _bu in ("", "/") and "url" in _bitem:
            _m = next((s["url"] for s in stories if _same_story(_bt, _words(s.get("title")))), None)
            _bitem = dict(_bitem, url=_m) if _m else {k: x for k, x in _bitem.items() if k != "url"}
        _kept.append(_bitem)
    # Dec. 16, 2026 (persona pass 2, Ben: "go with your picks"): if the morning run's box leaves out a story from the top
    # section, a weather or snow warning, or a vote result, the build adds it at the front. The lead story still stays out
    # (Ben, Dec. 8: it sits right beside the box).
    def _must(s_):
        t_ = s_.get("title", "")
        return (is_weather(s_) or bool(re.search(r"\b(snow|winter storm|blizzard|ice storm|wind chill|boil water)\b", t_, re.I))
                or (s_["key"] == "top" and bool(threads_of(s_)) and bool(re.search(r"\b\d{1,2}-\d{1,2}\b|\b(passes|passed|approves|approved|OKs|rejects|rejected|votes?)\b", t_))))
    _have = " ".join(b.get("url") or "" for b in _kept)
    _add = []
    for s_ in stories:
        if s_ is lead or s_["url"] in _have or not _must(s_) or any(_same_story(b.get("text"), _words(s_["title"])) for b in _kept):
            continue
        _add.append({"text": s_["title"] + ".", "url": s_["url"]})
    brief_items = (_add + _kept)[:5] if _add else _kept
    # Dec. 16, 2026 (persona pass 3): from Wednesday to Friday, a parent planning the weekend gets one line on the first
    # screen: the weekend listings that are for kids, and a seasonal kids guide if one is on. Only when the box has room
    # and the morning run didn't already write a weekend line.
    if 2 <= day.weekday() <= 4 and len(brief_items) < 5 and not any(re.search(r"\bweekend\b", b.get("text", ""), re.I) for b in brief_items):
        _wkk = [ev for ev in d["events"] if "weekend" in ev_when_tags(ev_date(ev, day), day) and not ev["day"].startswith("Today") and ev_kids(ev)]  # pass 7: all-ages daytime listings count too
        # Jan. 1, 2027: Bay View listings first, then a free outing, then the others.
        _wkk.sort(key=lambda x: (ev_kids(x) != "Kids OK", bool(x.get("nearby")), bool(x.get("nearby")) and not ev_free(x), ev_date(x, day), ev_start(x, ev_date(x, day))))
        _kg = next((g for g in GUIDES if g.get("status") != "planned" and g.get("season") and re.search(r"kids|family", g["slug"]) and g["season"]["start"] <= (day + dt.timedelta(days=14)).isoformat() and g["season"]["end"] >= day.isoformat()), None)
        if _wkk or _kg:
            _wkk = [ev for i, ev in enumerate(_wkk) if ev["title"].lower() not in {x["title"].lower() for x in _wkk[:i]}]  # one line per outing, even when it runs both days
            _parts = [f'{ev["title"]} ({ev_date(ev, day).strftime("%a.")} {ev["when"]})' for ev in _wkk[:3]]
            # Dec. 16, 2026 (persona pass 8): a free kids item from the season guide that runs this weekend (the free swim)
            # takes the third slot, because it's often the best free option and isn't an Events listing.
            _fri = (day + dt.timedelta(days=(4 - day.weekday()) % 7)).isoformat()
            _gfree = [it for s_ in (_kg or {}).get("sections", []) for it in s_.get("items", []) if it.get("free") and it.get("until", "") >= _fri]
            if _gfree:
                _parts = _parts[:2] + [f'{_gfree[0]["name"][:1].lower() + _gfree[0]["name"][1:] if _parts else _gfree[0]["name"]} ({_gfree[0]["when"]})']
            _txt = ("This weekend with kids: " + (", ".join(_parts[:-1]) + " and " + _parts[-1] if len(_parts) > 1 else "".join(_parts)) + "." if _parts else "Planning the weekend with kids?" + (f' Our guide: {_kg["title"].split(":")[0]}.' if _kg else ""))
            brief_items.insert(1 if day.weekday() == 4 else len(brief_items), {"text": _txt, "url": "/weekend.html#kids" if _parts else (f'/guide/{_kg["slug"]}.html' if _kg else "/weekend.html")})  # pass 8: the picks live on the weekend page
    brief_html = ('<section class="brief" aria-label="Bay View in 60 seconds"><h2>Bay View in 60 seconds</h2><ul>'
                  + "".join(f'<li>{("<a href=" + chr(34) + e(b["url"]) + chr(34) + ">" + e(b["text"]) + "</a>") if b.get("url") else e(b["text"])}</li>' for b in brief_items[:5]) + "</ul></section>") if brief_items else ""
    # This weekend: up to 6 weekend events (not today's), mixing types, photos first.
    wk = [ev for ev in d["events"] if "weekend" in ev_when_tags(ev_date(ev, day), day) and not ev["day"].startswith("Today")]
    wk = [ev for i, ev in enumerate(wk) if ev["title"].lower() not in {x["title"].lower() for x in wk[:i]}]  # Jan. 1, 2027: one card per outing
    pick, seen = [], set()
    # Dec. 16, 2026 (persona audit): one listing per weekend day that takes kids comes first (family listings before all-ages shows).
    for _wd in dict.fromkeys(ev["day"] for ev in wk):
        _kd = sorted([ev for ev in wk if ev["day"] == _wd and ev_kids(ev)], key=lambda x: (ev_kids(x) != "Kids OK", not ev_free(x), not x.get("image")))
        if _kd and len(pick) < 6:
            pick.append(_kd[0]); seen.add(_kd[0]["kind"])
    for ev in sorted(wk, key=lambda x: (not x.get("image"),)):
        if ev["kind"] not in seen and ev not in pick and len(pick) < 6:
            pick.append(ev); seen.add(ev["kind"])
    for ev in wk:
        if len(pick) >= 6: break
        if ev not in pick: pick.append(ev)
    # Dec. 16, 2026 (persona pass 3): in day and start-time order, the same as the weekend page.
    pick = sorted(pick[:6], key=lambda x: (ev_date(x, day), ev_start(x, ev_date(x, day)), d["events"].index(x)))
    wk_label = "This weekend in Bay View" if day.weekday() >= 4 else "Coming up this weekend"
    _used2 = set()
    wk_chips = "".join(f'<a class="chip" href="/events.html#weekend">{ev_thumb(ev, day, "", _used2)}<span class="in"><span class="d">{e(ev["day"].replace("Today, ", ""))}</span><span class="t">{e(ev["when"])}</span><span class="n">{e(ev["title"])}</span><span class="w">{e(ev["where"].split(",")[0].split(" · ")[0])}</span>' + (f'<span class="kid">{e(ev_kids(ev))}</span>' if ev_kids(ev) else "") + '</span></a>' for ev in pick)
    weekend_html = f'<section class="tonight weekend"><h2><span>{wk_label}</span><a href="/weekend.html">The weekend guide →</a></h2><div class="chipwrap"><div class="chips">{wk_chips}</div><button class="chipnext" type="button" aria-label="More">→</button></div></section>' if pick else ""
    # Earlier this week: on thin days (fewer than 6 news stories), recent stories from the previous 3 days.
    earlier_html = ""
    # Dec. 16, 2026 (persona pass 3): after a day with no edition, say so and offer the stories from the last edition.
    _eds = sorted({x["issue_date"] for x in ALL_STORIES if x.get("issue_date")})
    _prev_ed = max((x for x in _eds if x < d["date"]), default="")
    _gap = [(dt.date.fromisoformat(_prev_ed) + dt.timedelta(days=i)) for i in range(1, (day - dt.date.fromisoformat(_prev_ed)).days)] if _prev_ed else []
    _gap_note = ""
    if _gap and len(_gap) <= 6:
        _gl = " and ".join(short_date(g_) for g_ in _gap) if len(_gap) <= 2 else f"{short_date(_gap[0])} to {short_date(_gap[-1])}"
        _pl = [x for x in reversed(ALL_STORIES) if x["issue_date"] == _prev_ed and x["key"] != "spotlight" and not x.get("hold")][:3]
        # Dec. 16, 2026 (persona pass 4): the box sits low on the page, so the greeting carries a one-line pointer to it.
        _whys = {NO_EDITION_WHY.get(g_.isoformat()) for g_ in _gap}
        _why1 = f" ({next(iter(_whys))})" if len(_whys) == 1 and None not in _whys else ""
        _gap_note = f' <span class="gapnote">No edition {e(_gl)}{e(_why1)}. <a href="#catchup" style="color:var(--lake)">What you missed &darr;</a></span>'
        earlier_html = (f'<section class="topic catchup" id="catchup"><h2>Since our last edition<a href="/issues/{_prev_ed}.html">{e(short_date(dt.date.fromisoformat(_prev_ed)))} edition →</a></h2>'
                        f'<p class="pagedek" style="margin:2px 0 6px">There was no edition on {e(_gl)}. Today&rsquo;s stories cover what happened; here&rsquo;s what led the last one.</p>'
                        + "".join(f'<a class="row noimg" href="{(x.get("update_url") if x.get("correction_type") == "update" else None) or x["url"]}"><div><span class="kicker">{e(x["section"])} · {e(x["display_date"].split(",")[0])}</span><h3>{e(x["title"])}</h3><p>{("<b>Update:</b> " + e(x["correction"])) if x.get("correction_type") == "update" and x.get("correction") else e(dek(x))}</p></div></a>' for x in _pl) + "</section>")
    if len(news) < 6 and not earlier_html:
        prev = [x for x in reversed(ALL_STORIES) if x["issue_date"] < d["date"] and x["issue_date"] >= (day - dt.timedelta(days=3)).isoformat() and x["key"] != "spotlight"
                and not re.search(r"\b(?:tonight|today|tomorrow|this (?:morning|afternoon|evening))\b", x["title"], re.I)
                and not x.get("until", "9999") < d["date"]]  # Jan. 1, 2027: an old "tonight" headline misleads, and so does a holiday story once its "until" date has passed
        prev = sorted(prev, key=lambda x: (bool(x.get("citywide")), x["key"] != "top"))  # Nov. 26: local first (stable: newest first within each group)
        if prev:
            earlier_html = ('<section class="topic"><h2>Earlier this week<a href="/archive.html">Archive →</a></h2>'
                            + "".join(f'<a class="row noimg" href="{x["url"]}"><div><span class="kicker">{e(x["section"])} · {e(x["display_date"].split(",")[0])}</span><h3>{e(x["title"])}</h3><p>{e(dek(x))}</p></div></a>' for x in prev[:4]) + "</section>")
    _used = set()
    chips = "".join(f'<a class="chip"{(" data-end=" + chr(34) + str(ev_end_min(ev)) + chr(34)) if ev_end_min(ev) else ""} href="/events.html#today">{ev_thumb(ev, day, "", _used)}<span class="in"><span class="t">{e(ev["when"])}</span><span class="n">{e(ev["title"])}</span><span class="w">{e(ev["where"].split(",")[0].split(" · ")[0])}</span></span></a>' for ev in today_events)

    def row(s, kicker=True):
        img = f'<img src="{e(s["image"]["src"])}" alt="">' if s.get("image") else ""
        return f'<a class="row{"" if img else " noimg"}" href="{s["url"]}">{img}<div>{('<span class="kicker">' + e(s["section"]) + '</span>') if kicker else ""}<h3>{e(s["title"])}</h3><p>{e(dek(s))}</p><div class="meta">{e(srcmeta(s))}</div></div></a>'
    groups = {}
    for s_ in rest:
        if s_ in side_items:
            continue
        groups.setdefault(s_["section"], []).append(s_)
    if "Business spotlight" in groups:  # spotlight block comes first among the topic blocks
        groups = {"Business spotlight": groups.pop("Business spotlight"), **groups}
    def spot_card(s):
        """Homepage spotlight (Ben, Nov. 26: no empty space under it): big photo, dek, the opening paragraph, gallery strip."""
        img = s.get("image") or {}
        paras = [p_.strip() for p_ in (s.get("body") or "").split("\n\n") if p_.strip()]
        words = paras[0].split() if paras else []
        ex = " ".join(words[:60]) + ("…" if len(words) > 60 else "")
        gal = (s.get("gallery") or [])[:3]
        return (f'<a class="spotc" href="{s["url"]}">' + (f'<img class="hero" src="{e(img["src"])}" alt="{e(img.get("alt", ""))}">' if img.get("src") else "")
                + f'<div class="tx"><h3>{e(s["title"])}</h3><p class="dk">{e(dek(s))}</p>' + (f'<p class="ex">{e(ex)}</p>' if ex else "")
                + (f'<div class="gal">{"".join(chr(60) + "img src=" + chr(34) + e(g["src"]) + chr(34) + " alt=" + chr(34) + e(g.get("alt", "")) + chr(34) + ' sizes="(max-width: 700px) 30vw, 200px" loading="lazy">' for g in gal)}</div>' if gal else "")
                + f'<span class="go">Read the full spotlight →</span><div class="meta">{e(srcmeta(s))}</div></div></a>')
    _spot = groups.pop("Business spotlight", None)
    # Ben, Nov. 26: the spotlight is its own full-width band mid-page; the news blocks follow the lead.
    spot_html = (f'<section class="spotband"><h2><span>Business spotlight</span><a href="/spotlight.html">Read the spotlight →</a></h2>{spot_card(_spot[0])}</section>') if _spot else ""
    # Dec. 16, 2026 (persona pass 10): a section whose only stories are weather or snow stories already linked in the
    # 60-second box doesn't get a second teaser lower on the page (the weather card, the box and Coming up cover it).
    _bu_ = {b.get("url") for b in brief_items if b.get("url")}
    groups = {k_: v_ for k_, v_ in groups.items() if not (v_ and all(x_["url"] in _bu_ and (is_weather(x_) or re.search(r"\bsnow\b", x_.get("title", ""), re.I)) for x_ in v_))}
    topics = "".join(f'<section class="topic{" w" if sec in WARM else ""}"><h2>{e(sec)}<a href="{LABEL_PAGE.get(sec, "/section/" + slug(sec) + ".html")}">More →</a></h2>{"".join(row(x, False) for x in xs[:3])}</section>' for sec, xs in groups.items())
    # Nov. 25: in-season guides get a tease under the lead; the openings tracker gets a strip of its latest entries.
    # Dec. 16, 2026 (persona pass 2): a guide shows up on the front page up to a week before its season starts, so families can plan.
    _in = [g for g in GUIDES if g.get("status") != "planned" and g.get("season") and (dt.date.fromisoformat(g["season"]["start"]) - dt.timedelta(days=7)).isoformat() <= d["date"] <= g["season"]["end"]]
    _in.sort(key=lambda g: g["season"]["start"], reverse=True)
    guide_html = "".join(f'<a class="guidetease" href="/guide/{g["slug"]}.html"><span class="k">Guide</span><b>{e(g["title"])}</b><span class="go">{e(g.get("tease") or "Open the guide")} →</span></a>' for g in _in[:2])
    _oc = [o for o in sorted(OPENINGS, key=lambda o: o["date"], reverse=True) if o["date"] <= d["date"]][:3]
    # Dec. 16, 2026 (persona pass 6): an older edition shouldn't show news from after its date, so when an entry was
    # rechecked later, the old edition shows its "note_before" (if the tracker kept one) and links the tracker.
    _oc = [o if not o.get("checked") or o["checked"] <= d["date"] else dict(o, note=o.get("note_before") or "Newer details on our tracker.", url="/openings.html") for o in _oc]
    # Dec. 17, 2026 (persona pass 12 leftover): an older edition never links a story published after it; the tracker stands in.
    _oc = [dict(o, url="/openings.html") if (o.get("url") or "").startswith("/story/") and o["url"][7:17] > d["date"] else o for o in _oc]
    _ocl = {"opened": "Opened", "closed": "Closed", "coming": "Coming", "seasonal": "Season over", "moved": "Moved", "renamed": "Renamed", "closing": "Closing"}
    # Dec. 16, 2026 (persona pass 3): entries added since the last edition say "New"; when none are, the heading says since when.
    _eds_oc = sorted({x["issue_date"] for x in ALL_STORIES if x.get("issue_date") and x["issue_date"] < d["date"]})
    _since = _eds_oc[-1] if _eds_oc else ""
    _oc_new = any(o["date"] > _since for o in _oc) if _since else True
    oc_html = ('<section class="ocstrip"><h2><span>Opened &amp; closed' + ("" if _oc_new or not _oc else f' <small style="font:600 13px var(--sans);color:var(--muted)">last change {e(short_date(dt.date.fromisoformat(_oc[0]["date"])))}</small>') + '</span><a href="/openings.html">The tracker →</a></h2><ul>'
               + "".join(f'<li><b class="{e(o["status"])}">{_ocl.get(o["status"], o["status"].title())}</b> <a href="{e(o.get("url") or "/openings.html")}" style="color:inherit;font-weight:700">{e(o["name"])}</a>' + (' <span class="newtag">New</span>' if _since and o["date"] > _since else "") + f'<span> · {e(o.get("note", ""))}</span></li>' for o in _oc)
               + '</ul></section>') if _oc else ""
    # Nov. 25: "On the market" homepage block: new listings (last 7 days), this week's open houses, then price cuts
    _items = LISTINGS.get("items", [])
    def _age(it):
        return (dt.date.fromisoformat(d["date"]) - dt.date.fromisoformat(it.get("first_seen", d["date"]))).days
    _wk = (dt.date.fromisoformat(d["date"]) + dt.timedelta(days=7)).isoformat()
    _oh = [it for it in _items if it.get("status") not in ("sold", "off_market") and any(d["date"] <= o.get("date", "") <= _wk for o in it.get("open_house") or [])]
    _new = [it for it in _items if it.get("status") in ("active", "new", "price_cut") and 0 <= _age(it) <= 7 and it not in _oh]
    _cut = [it for it in _items if it.get("status") == "price_cut" and it not in _oh + _new]
    _show = (sorted(_oh, key=lambda it: min(o["date"] for o in it["open_house"])) + sorted(_new, key=_age) + _cut)[:4]
    _n_active = sum(1 for it in _items if it.get("status") in ("active", "new", "price_cut") and it.get("kind") != "commercial")
    _n_comm = sum(1 for it in _items if it.get("status") in ("active", "new", "price_cut") and it.get("kind") == "commercial")
    re_html = (f'<section class="onmkt"><h2><span>On the market</span><a href="/real-estate.html">All Bay View listings →</a></h2>'
               f'<div class="rgrid">{"".join(re_card(it, d["date"], True) for it in _show)}</div>'
               f'<p class="rsum">{_n_active} home{"s" if _n_active != 1 else ""} for sale and {_n_comm} commercial space{"s" if _n_comm != 1 else ""} on our list. Listings link to the listing agent or broker. <a href="/submit-listing.html">Agents: submit a listing</a>.</p></section>') if (_show and _n_active > 0) else ""  # Ben, Nov. 26: hidden until there's at least one home for sale
    h = d.get("history")
    hurl = history_page(d) if h else ""
    hist = (f'<section class="block"><h2>Bay View history<a href="/history.html" style="float:right;font:600 14px var(--sans);color:var(--lake)">All history →</a></h2><div class="hist"><div><a href="{hurl}"><img src="{e(h["image"]["src"])}" alt="{e(h["image"]["alt"])}"></a><div class="cap">{e(h["image"]["credit"])}</div></div>'
            f'<div><div class="yr">{e(h["year"])}</div>' + (f'<h3 style="font:700 21px/1.25 var(--serif);margin:2px 0 6px"><a href="{hurl}" style="color:inherit">{e(h["title"])}</a></h3>' if h.get("title") else "")
            + f'<p>{e(h["text"])}</p><a class="kicker" href="{hurl}">Read the story →</a></div></div></section>') if h else ""
    # Ben, Nov. 26: follow box near the Buzz, a tip prompt above Opened & closed, and a search box at the end of the page.
    # Dec. 2, 2026 (audit, Ben approved): ways to come back every morning, not just Facebook.
    _hooks = (' <a href="/start.html">New here? Start here</a>'
              f' <a href="{FB_URL}">Follow us on Facebook</a>'
              ' <a href="https://www.google.com/preferences/favorites?q=bayviewbulletin.com">Add us to your Google favorites (needs a Google sign-in)</a>'
              ' <a href="/rss.html">RSS</a>'
              ' <a class="hs-phone" href="/about.html#home-screen">Add to your home screen</a>'
              ' <span class="hs-desk">Bookmark us: press Ctrl+D (⌘D on a Mac)</span>')
    # Dec. 16, 2026 (persona pass 5): the neighborhood basics sit right under the tiles, not three screens down.
    basics_html = ('<p class="basics"><a href="/start.html">New here? Start here</a> · <a href="/section/safety.html">Who to call</a> · '
                   '<a href="/explainer/common-council-and-your-alder.html">Your alder</a> · <a href="https://city.milwaukee.gov/sanitation/GarbageRecyclingSchedules" rel="noopener">Garbage day (city site)</a> · <a href="/directory.html">Shops &amp; services</a>' + (' · <a href="/weekend.html#kids">With kids this weekend</a>' if newest else "") + '</p>')  # Dec. 16, 2026 (pass 7): old editions don't point at this weekend
    follow_html = (f'<div class="followbox fb-top"><span>Make the Bulletin a morning habit:</span>{_hooks}</div>')  # no Instagram (Nov. 27)
    follow_low = f'<div class="followbox fb-low"><span>Get Bay View news every morning:</span>{_hooks}</div>' 
    tip_html = (f'<a class="tipstrip" href="{TIPS}"><b>Seen something new in Bay View?</b> A new sign on KK, an empty storefront, a road closure: '
                f'<span>send us a tip →</span></a>')
    search_html = ('<form class="homesearch" action="/search.html" role="search"><label for="hs">Search the Bulletin</label>'
                   '<div><input id="hs" name="q" type="search" placeholder="Try: pizza, Cactus Club, parking, MPS"><button type="submit">Search</button></div></form>')
    # Dec. 3, 2026 (Ben): "Updated" is the edition's publish time, written by the daily run as "updated_at"
    # (e.g. "5:20 a.m."; changed only for a later content fix), never the build time.
    _upd = f'Updated {d["updated_at"]}' if d.get("updated_at") else ""
    greet_html = (f'<p class="greet">{e(d.get("greeting", ""))}' + (f' <span class="upd">{_upd}</span>' if _upd else "") + _gap_note + '</p>') if d.get("greeting") else ""
    # Dec. 16, 2026 (persona pass 3): the page is built once in the morning, so a small script fixes what reads stale later in
    # the day, in the reader's own browser and only on the edition's own date (Central time): after noon "Good morning,
    # Bay View." becomes "From this morning's edition:", and today's listings that have ended move to the end, dimmed.
    later_js = ('<script>(function(){try{var T=' + json.dumps(d["date"]) + ',n=new Date(),f=new Intl.DateTimeFormat("en-CA",{timeZone:"America/Chicago",year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",hourCycle:"h23"}).formatToParts(n),o={};'
                'f.forEach(function(x){o[x.type]=x.value});if(o.year+"-"+o.month+"-"+o.day!==T)return;var m=+o.hour*60+(+o.minute);'
                'var g=document.querySelector(".greet");if(g&&m>=720&&g.firstChild&&g.firstChild.nodeType===3){g.firstChild.nodeValue=g.firstChild.nodeValue.replace(/^Good morning, Bay View[.!]\\s*/,"From this morning\u2019s edition: ")}'
                'var wx=document.querySelector(".util.wx");if(wx&&m>=720){var wv=wx.querySelector(".v"),ws=wx.querySelector(".s");if(wv&&ws&&/^Today: /.test(ws.textContent)){var r=wv.textContent.replace(/^This morning /,"");var t=ws.textContent.replace(/^Today: /,"");if(m>=1020){var pt=t.split(" \u00b7 ").filter(function(x){return /tonight|overnight/i.test(x)});if(pt.length)t=pt.join(" \u00b7 ")}wv.textContent=t.charAt(0).toUpperCase()+t.slice(1);ws.textContent=m>=1020?(wx.dataset.tonight||"Tonight\u2019s details from the Weather Service \u2192"):"This morning: "+r}}'
                '[].slice.call(document.querySelectorAll(".chip[data-end]")).forEach(function(c){if(+c.dataset.end<=m){c.classList.add("over");c.parentNode.appendChild(c)}})}catch(e){}})();</script>')

    # Dec. 3, 2026 (Ben): "New since your last visit" strip under the greeting. The last edition a reader saw is kept
    # only in their own browser (localStorage); nothing is sent anywhere.
    _recent = [{"d": x["issue_date"], "t": x["title"], "u": x["url"]} for x in ALL_STORIES
               if x.get("url") and x.get("issue_date") and x["issue_date"] <= d["date"]][-60:]
    # Dec. 16, 2026 (persona audit): the box stays up for the whole edition (reloads included) and lists every new story.
    # "bvb_cur" is the edition the reader last opened and "bvb_prev" the one before it; × closes it until the next edition.
    new_html = ('<div class="newstrip" id="newstrip" hidden></div><script>(function(){try{var T=' + json.dumps(d["date"]) + ',S=' + json.dumps(_recent).replace("</", "<\\/")
                + ',G=function(k){try{return localStorage.getItem(k)}catch(e){return null}},P=function(k,v){try{localStorage.setItem(k,v)}catch(e){}};'
                + 'var C=G("bvb_cur"),L;if(C===T){L=G("bvb_prev")}else{L=C||G("bvb_last_edition");if(L&&L>T)return;P("bvb_prev",L||T);P("bvb_cur",T)}'
                + 'P("bvb_last_edition",T);if(!L||L>=T)return;var n=S.filter(function(x){return x.d>L});n.sort(function(a,b){return a.d<b.d?1:a.d>b.d?-1:0});if(!n.length)return;'
                + 'var dt=new Date(L+"T12:00:00"),dd=(new Date(T+"T12:00:00")-dt)/864e5,'
                + 'lab=dd<7?dt.toLocaleDateString("en-US",{weekday:"long"}):dt.toLocaleDateString("en-US",{month:"short",day:"numeric"});'
                + 'var b=document.getElementById("newstrip"),h="<b>New since "+lab+":</b> "+n.length+(n.length==1?" story":" stories");'
                + 'h+="<ul>"+n.map(function(x){var a=document.createElement("a");a.href=x.u;a.textContent=x.t;return "<li>"+a.outerHTML+"</li>"}).join("")+"</ul>";'
                + 'h+="<button type=\\"button\\" aria-label=\\"Close\\">×</button>";b.innerHTML=h;b.hidden=false;'
                + 'b.querySelector("button").onclick=function(){b.hidden=true;P("bvb_prev",T)}}catch(e){}})();</script>')
    # Dec. 16, 2026 (persona audit): an old edition says so at the top and links to today's front page.
    _arch_bar = (f'<div class="archbar">You&rsquo;re reading the {e(d["display_date"])} edition. <a href="/">Today&rsquo;s front page →</a> '
                 f'<a href="/archive.html">All editions</a></div>')
    # Dec. 16, 2026 (persona pass 2, Ben: "go with your picks"): "Coming up" lists known dates in the next three weeks:
    # council votes our stories previewed, school breaks, guides that start, openings and closings with a set date, and
    # any "coming_up" items the day file adds ({"date": "YYYY-MM-DD", "text": ..., "url": ...}).
    _cu, _end = [], (day + dt.timedelta(days=21)).isoformat()
    _cu += [(a_, b_, c_) for a_, b_, c_, _ in civic_dates(d, 21)]  # votes, hearings, deadlines and the day file's own dates
    _mps = SCHOOLS[0] if SCHOOLS else None
    for a_, b_, lab_ in (_mps or {}).get("off", []):
        if d["date"] < a_ <= _end:
            A_, B_ = dt.date.fromisoformat(a_), dt.date.fromisoformat(b_)
            _cu.append((a_, f'No MPS classes: {lab_}' + (f' through {short_date(B_)}' if B_ > A_ else ""), "/schools.html"))
    for g_ in GUIDES:
        if g_.get("status") != "planned" and g_.get("season") and d["date"] < g_["season"]["start"] <= _end:
            _cu.append((g_["season"]["start"], f'Our guide starts: {g_["title"]}', f'/guide/{g_["slug"]}.html'))
    for o_ in OPENINGS:
        x_ = o_.get("expected")
        if x_ and d["date"] < x_ <= _end and o_["status"] in ("coming", "closing"):
            _cu.append((x_, f'{o_["name"]} {"opens" if o_["status"] == "coming" else "closes"}', o_.get("url") or "/openings.html"))
    _cu.sort(key=lambda t: t[0])
    coming_html = ('<section class="comingup"><h2>Coming up</h2><ul>' + "".join(
        f'<li><span>{e(short_date(dt.date.fromisoformat(dd_)))}</span> ' + (f'<a href="{e(u_)}">{e(t_)}</a>' if u_ else e(t_)) + '</li>' for dd_, t_, u_ in _cu[:10])
        + '</ul><p class="basics" style="margin:8px 0 0"><a href="/section/city.html#dates">More votes, hearings and deadlines ahead →</a></p></section>') if _cu else ""
    home = (f'{greet_html}{new_html}<div class="utils">{util_html}</div>{basics_html}{brief_html.replace(chr(60) + "section class=" + chr(34) + "brief" + chr(34), chr(60) + "section class=" + chr(34) + "brief b-top" + chr(34), 1)}'
            f'<section class="front"><a class="{lead_cls}" href="{lead["url"]}">{lead_img}<span class="kicker">{e(lead["section"])}</span><h2>{e(lead["title"])}</h2><p>{e(dek(lead))}</p><div class="meta">{e(lead.get("meta") or srcmeta(lead))}</div></a>'
            f'<div class="side">{side}</div></section>{follow_low}'
            f'{guide_html}'
            + (f'<div class="topics">{topics}{earlier_html}</div>' if (topics or earlier_html) else "") +
            f'<section class="tonight"><h2><span>Today in Bay View</span><a href="/events.html">All events →</a></h2><div class="chipwrap"><div class="chips">{chips}</div><button class="chipnext" type="button" aria-label="More">→</button></div></section>'
            + (f'<a class="bztease" href="/buzz.html"><span class="bzlogo">The Bay View <span>Buzz</span></span>'
               f'<span class="bzk">{e(tease_buzz["kicker"])}</span><span class="bzh">{e(tease_buzz["headline"])}</span><span class="bzgo">Read the Buzz →</span></a>' if tease_buzz else "") +
            f'{follow_html}{weekend_html}{spot_html}{re_html}{tip_html}{oc_html}'
            f'{coming_html}{hist}{search_html}{later_js}')
    (OUT / "issues").mkdir(exist_ok=True)
    _old = home.replace(new_html, "", 1)
    if not newest:
        _old = _arch_bar + _old
    _ih = shell("The Bay View Bulletin · " + d["display_date"], _old, d)
    if not newest and TICKER:
        _ih = _ih.replace(TICKER, "", 1)
    (OUT / "issues" / f'{d["date"]}.html').write_text(_ih)
    if not newest:
        return
    _home_ld = ld({"@context": "https://schema.org", "@graph": [  # Dec. 2 audit: homepage structured data
        {"@type": "WebSite", "name": "The Bay View Bulletin", "url": SITE + "/",
         "potentialAction": {"@type": "SearchAction", "target": SITE + "/search.html?q={search_term_string}", "query-input": "required name=search_term_string"}},
        dict(PUBLISHER)]})
    (OUT / "index.html").write_text(shell("The Bay View Bulletin · Bay View's morning paper", home, d, "Home", {"title": "The Bay View Bulletin · " + d["display_date"], "desc": lead["title"]}, "/", _home_ld))

    # events
    cal, cur = [], None
    (OUT / "ics").mkdir(exist_ok=True)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    all_vevents = []
    # Dec. 16, 2026 (persona pass 3): listings in day and start-time order, like the weekend page.
    for ev in sorted(d["events"], key=lambda x: (ev_date(x, day), ev_start(x, ev_date(x, day)), d["events"].index(x))):
        _id, _vev, _g = ev_ics(ev, day, stamp)
        all_vevents.append(_vev)
        (OUT / "ics" / f"{_id}.ics").write_text(ics_wrap(_vev, ev["title"]))
        ev = dict(ev, _ics=f"/ics/{_id}.ics", _g=_g)
        if ev["day"] != cur:
            cur = ev["day"]
            cal.append(f'<div class="cal-day" data-day="{e(cur)}">{e(cur)}</div>')
        _dd = ev_date(ev, day)
        _kid = ev_kids(ev)
        cal.append(f'<div class="ev" data-day="{e(ev["day"])}" data-kind="{e(ev["kind"])}" data-when="{ev_when_tags(_dd, day)}"{(" data-end=" + chr(34) + str(ev_end_min(ev)) + chr(34)) if _dd == day and ev_end_min(ev) else ""} data-free="{1 if ev_free(ev) else 0}" data-kids="{1 if _kid else 0}">{ev_thumb(ev, day)}<span class="t">{e(ev["when"])}</span><div><a href="{e(ev["link"])}" class="n">{e(ev["title"])}</a>{(" <span class=" + chr(34) + "kid" + chr(34) + ">" + e(_kid) + "</span>") if _kid else ""}{NEARBY if ev.get("nearby") else ""}<div class="w">{e(ev["where"])}</div>{('<div class="d">' + e(ev["desc"]) + '</div>') if ev.get("desc") else ""}{ev_price_html(ev)}{ev_credit(ev)}<div class="evcal">Add to calendar: <a href="{ev["_ics"]}" download>Apple / Outlook</a> · <a href="{e(ev["_g"])}">Google</a></div></div><span class="pill">{e(ev["kind"])}</span></div>')
    (OUT / "events.ics").write_text(ics_wrap("".join(all_vevents)))
    # Dec. 16, 2026 (persona pass 4): "Family" listings are covered by the "With kids" button, so there's no second Family button.
    kinds = sorted({ev["kind"] for ev in d["events"]} - {"Family"})
    _evkg = next((g for g in GUIDES if g.get("status") != "planned" and g.get("season") and re.search(r"kids|family", g["slug"]) and g["season"]["start"] <= (day + dt.timedelta(days=14)).isoformat() and g["season"]["end"] >= day.isoformat()), None)
    # Dec. 16, 2026 (persona pass 6): a guide item marked "free": true (and not past its "until") is named when Free only is on.
    _evfree = next((it for sec in (_evkg or {}).get("sections", []) for it in sec["items"] if it.get("free") and it.get("until", "9999") >= day.isoformat()), None)
    filt_top = ('<p class="pagedek" id="evstat" hidden></p><p class="pagedek" id="evnone" hidden>No events match. Try another day or type.</p>'
                # Dec. 16, 2026 (persona pass 7): the dated free item shows whenever With kids is on, not only with Free only.
                + (f'<p class="pagedek" id="evkg" hidden>' + (f'<span class="kgf">Free for kids and not on this list: {e(_evfree["name"])}, {e(_evfree["when"].rstrip("."))}. More, like sledding and museums, in </span>' if _evfree else '<span class="kgn">More for kids that isn&rsquo;t on this list, like sledding: </span>')
                   + f'<a href="/guide/{_evkg["slug"]}.html" style="color:var(--lake);font-weight:600">{e(_evkg["title"].split(":")[0])} &rarr;</a></p>' if _evkg else ""))
    whens = [("", "Any day"), ("today", "Today"), ("tomorrow", "Tomorrow"), ("weekend", "This weekend"), ("week", "Next 7 days")]
    filt = ('<div class="filters when" role="group" aria-label="Filter events by date">'
            '<button type="button" class="kids" data-kids="1" aria-pressed="false">With kids</button>'
            '<button type="button" class="free" data-free="1" aria-pressed="false">Free only</button>'
            + "".join(f'<button type="button" data-w="{w}"{" class=on" if not w else ""} aria-pressed="{"true" if not w else "false"}">{lab}</button>' for w, lab in whens)
            + '</div>'
            '<div class="filters kinds" role="group" aria-label="Filter events by type"><button type="button" class="on" data-k="" aria-pressed="true">All types</button>'
            + "".join(f'<button type="button" data-k="{e(k)}" aria-pressed="false">{e(k)}</button>' for k in kinds) + "</div>")
    filt_js = """<script>
(function(){var kb=[].slice.call(document.querySelectorAll('.filters.kinds button')),wb=[].slice.call(document.querySelectorAll('.filters.when button[data-w]')),fb=document.querySelector('.filters.when .free'),
kd=document.querySelector('.filters.when .kids'),evs=[].slice.call(document.querySelectorAll('.ev[data-kind]')),days=[].slice.call(document.querySelectorAll('.cal-day')),S={k:'',w:'',f:false,c:false};
function press(list,attr,val){list.forEach(function(b){var on=b.dataset[attr]===val;b.classList.toggle('on',on);b.setAttribute('aria-pressed',on)})}
function apply(){press(kb,'k',S.k);press(wb,'w',S.w);fb.classList.toggle('on',S.f);fb.setAttribute('aria-pressed',S.f);kd.classList.toggle('on',S.c);kd.setAttribute('aria-pressed',S.c);
var n=0;evs.forEach(function(x){var v=(!S.k||x.dataset.kind===S.k)&&(!S.w||(' '+x.dataset.when+' ').indexOf(' '+S.w+' ')>=0)&&(!S.f||x.dataset.free==='1')&&(!S.c||x.dataset.kids==='1')&&!(x.classList.contains('over')&&(S.c||S.f||S.w==='weekend'));x.hidden=!v;if(v)n++});
days.forEach(function(h){h.hidden=!evs.some(function(x){return !x.hidden&&x.dataset.day===h.dataset.day})});
document.getElementById('evnone').hidden=n>0;var kg=document.getElementById('evkg');if(kg){kg.hidden=!S.c;var kf=kg.querySelector('.kgf'),kn=kg.querySelector('.kgn');if(kf&&kn){kf.hidden=!S.f;kn.hidden=S.f}}
var on=[].slice.call(document.querySelectorAll('.filters button.on')).filter(function(b){return b.dataset.w!==''&&b.dataset.k!==''}),st=document.getElementById('evstat');
st.hidden=!on.length;st.textContent=on.length?'Showing: '+on.map(function(b){return b.textContent}).join(' \u00b7 ')+' ('+n+(n==1?' listing)':' listings)'):'';
[].slice.call(document.querySelectorAll('.filters button.on')).forEach(function(b){try{var p=b.parentNode,r=b.getBoundingClientRect(),q=p.getBoundingClientRect();if(r.left<q.left)p.scrollLeft+=r.left-q.left-12;else if(r.right>q.right)p.scrollLeft+=r.right-q.right+12}catch(e){}});
var parts=[];if(S.w)parts.push(S.w);if(S.k)parts.push(encodeURIComponent(S.k));if(S.f)parts.push('free');if(S.c)parts.push('kids');
try{history.replaceState(null,'',parts.length?'#'+parts.join('/'):location.pathname)}catch(e){}}
kb.forEach(function(b){b.addEventListener('click',function(){S.k=b.dataset.k;apply()})});
wb.forEach(function(b){b.addEventListener('click',function(){S.w=b.dataset.w;apply()})});
fb.addEventListener('click',function(){S.f=!S.f;apply()});kd.addEventListener('click',function(){S.c=!S.c;apply()});
function fromHash(){S={k:'',w:'',f:false,c:false};decodeURIComponent(location.hash.slice(1)).split('/').forEach(function(p){if(!p)return;if(p==='free')S.f=true;else if(p==='kids')S.c=true;else if(wb.some(function(b){return b.dataset.w===p}))S.w=p;else if(kb.some(function(b){return b.dataset.k===p}))S.k=p});apply()}
window.addEventListener('hashchange',fromHash);if(location.hash)fromHash();
try{var f=new Intl.DateTimeFormat("en-CA",{timeZone:"America/Chicago",year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",hourCycle:"h23"}).formatToParts(new Date()),o={};f.forEach(function(x){o[x.type]=x.value});
if(o.year+"-"+o.month+"-"+o.day===TODAY){var m=+o.hour*60+(+o.minute);evs.forEach(function(x){if(x.dataset.end&&+x.dataset.end<=m){x.classList.add('over');var l=x;while(l.nextElementSibling&&l.nextElementSibling.dataset&&l.nextElementSibling.dataset.day===x.dataset.day)l=l.nextElementSibling;if(l!==x)l.parentNode.insertBefore(x,l.nextSibling)}});apply()}}catch(e){}})();
</script>"""
    (OUT / "events.html").write_text(shell("Events · The Bay View Bulletin", f'<h1 class="pagehead">Events in Bay View</h1><p class="pagedek">Shows, family time, markets and meetings, today and ahead. <a href="/weekend.html" style="color:var(--lake);font-weight:600">This weekend&rsquo;s guide</a> · <a href="webcal://bayviewbulletin.com/events.ics" style="color:var(--lake);font-weight:600">Subscribe to this calendar</a> (or add <a href="/events.ics" style="color:var(--lake)">bayviewbulletin.com/events.ics</a> to Google Calendar under "From URL").</p>{filt}{filt_top}{"".join(cal)}{filt_js.replace("TODAY", json.dumps(d["date"]))}', d, "Events", {"desc": "Shows, markets, family time and public meetings in Milwaukee's Bay View, today and the next two weeks."}, "/events.html", events_ld(d["events"], day)))

    # milwaukee
    # The Milwaukee section was retired Nov. 12, 2026 (citywide news that affects Bay View now runs in the topic blocks).
    # Dec. 7, 2026: noindex (not a robots.txt block) so Google can read the redirect and drop the page.
    (OUT / "milwaukee.html").write_text('<!DOCTYPE html><meta charset="utf-8"><title>The Bay View Bulletin</title><meta name="robots" content="noindex"><link rel="canonical" href="/"><meta http-equiv="refresh" content="0; url=/"><a href="/">The Bay View Bulletin</a>')


SECTION_PAGES = {"food": ("Food & Drink", {"Food & Drink", "Fish fry"}), "city": ("City Hall", {"City Hall", "Streets"}),
                 "safety": ("Safety", {"Safety", "Protests"}), "more": ("More from Bay View", None)}


def build():
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "story").mkdir(parents=True)
    (OUT / "section").mkdir()
    (OUT / "assets").mkdir()
    (OUT / "assets/v2.css").write_text(FONT_FACES + CSS)
    (OUT / "CNAME").write_text("bayviewbulletin.com\n")
    (OUT / ".nojekyll").write_text("")
    for f in (ROOT / "static").iterdir():
        (shutil.copytree if f.is_dir() else shutil.copy)(f, OUT / f.name)
    xf = ROOT / "content/explainers.json"
    EXPLAINERS[:] = json.loads(xf.read_text()) if xf.exists() else []
    gf, of = ROOT / "content/guides.json", ROOT / "content/openings.json"
    GUIDES[:] = json.loads(gf.read_text()) if gf.exists() else []
    OPENINGS[:] = json.loads(of.read_text()) if of.exists() else []
    cf, fo = ROOT / "content/civic.json", ROOT / "content/family_outings.json"
    CIVIC.clear()
    CIVIC.update(json.loads(cf.read_text()) if cf.exists() else {})
    OUTINGS[:] = json.loads(fo.read_text()) if fo.exists() else []
    lf = ROOT / "content/listings.json"
    LISTINGS.clear()
    LISTINGS.update(json.loads(lf.read_text()) if lf.exists() else {})
    global HOMES_LISTED
    HOMES_LISTED = any(it.get("kind") != "commercial" and it.get("status") in ("active", "new", "price_cut", "pending")
                       for it in LISTINGS.get("items", []))
    files = sorted((ROOT / "content/issues").glob("*.json"))
    issues = [json.loads(f.read_text()) for f in files]
    for _iss in issues:
        add_outings(_iss)
    # Dec. 16, 2026 (persona audit): drop exact repeats of an event within one day file (same day, time, place and title).
    for _iss in issues:
        _seen, _evs = set(), []
        for _ev in _iss.get("events") or []:
            _k = (_ev.get("day", ""), _ev.get("when", "").strip().lower(), _ev.get("where", "").split(",")[0].strip().lower(), slug(_ev.get("title", "")))
            if _k not in _seen:
                _seen.add(_k)
                _evs.append(_ev)
        if "events" in _iss:
            _iss["events"] = _evs
    # Dec. 16, 2026 (persona audit): collect every story in each thread first, so older stories can link forward.
    tf = ROOT / "content/threads.json"
    THREAD_NAMES.clear()
    THREAD_NAMES.update({k: v.get("name", k) for k, v in (json.loads(tf.read_text()) if tf.exists() else {}).items()})
    THREADS.clear()
    for _iss in issues:
        _o = 0
        for _key, _items in _iss["sections"].items():
            for _it in _items:
                if _it.get("hold") or _it.get("tag") == "Listings":
                    continue
                for _t in threads_of(_it):
                    THREADS.setdefault(_t, []).append({"issue_date": _iss["date"], "display_date": _iss["display_date"], "order": _o, "title": _it["title"],
                                                       "url": f"/story/{_iss['date']}-{slug(_it['title'])}.html"})
                _o += 1
    global TICKER
    TICKER = make_ticker(issues[-1])
    for i, d in enumerate(issues):
        build_one(d, i == len(issues) - 1)
    d = issues[-1]
    recent = [s for s in reversed(ALL_STORIES)][:400]

    def listing(items):
        return '<div class="list">' + "".join(f'<a href="{s["url"]}"><span class="kicker">{e(s["section"])} · {e(s["display_date"])}</span><h3>{e(s["title"])}</h3><p>{e(dek(s))}</p></a>' for s in items) + "</div>"
    labels = sorted({s["section"] for s in recent})
    for lab in labels:
        items = [s for s in recent if s["section"] == lab]
        if lab in LABEL_PAGE and LABEL_PAGE[lab] != f"/section/{slug(lab)}.html":
            (OUT / "section" / f"{slug(lab)}.html").write_text(redirect_page(LABEL_PAGE[lab]))  # Nov. 25: one page per menu section
            continue
        (OUT / "section" / f"{slug(lab)}.html").write_text(shell(lab + " · The Bay View Bulletin", f'<h1 class="pagehead">{e(lab)}</h1><p class="pagedek">Recent {e(lab.lower())} news from Bay View.</p>' + (listing(items) or "<p>Nothing yet.</p>"), d, LABEL_ACTIVE.get(lab, "More"), None, f"/section/{slug(lab)}.html"))
    # Nov. 25: "City Hall this week" (Mondays) is pinned at the top of the City Hall page until the next one.
    _chw = next((x for x in reversed(ALL_STORIES) if x.get("weekly") == "cityhall"), None)
    # Dec. 16, 2026 (persona pass 2): once the week's votes have an update, the pin says so instead of reading as upcoming,
    # and the pinned story isn't listed a second time below it.
    _chw_upd = (_chw or {}).get("correction") if (_chw or {}).get("correction_type") == "update" else ""
    chw_box = (f'<a class="chw" href="{_chw["url"]}"><span class="kicker">City Hall this week · {e(_chw["display_date"])}{" · Updated" if _chw_upd else ""}</span><h3>{e(_chw["title"])}</h3>'
               + (f'<p><b>Update:</b> {e(_chw_upd)}</p>' if _chw_upd else f'<p>{e(dek(_chw))}</p>') + '</a>') if _chw else ""
    # Dec. 16, 2026 (persona pass 6): MPD's 2026 District 6 schedule (mkepdpio.org) lists the meetings; the city's
    # District 6 page still says "first Tuesday", which the schedule doesn't follow, so the box names the next date we
    # checked and falls back to the schedule link once it passes. SAFETY_STATUS lines show until their "until" date.
    D6_MEETINGS = [("2026-12-21", "Mon., Dec. 21, 6-7 p.m., at MKE Urban Stables, 143 E. Lincoln Ave.",
                    "https://mkepdpio.org/mc-events/district-6-crime-and-safety-meeting-3/?mc_id=2703")]
    SAFETY_STATUS = [("2027-01-15", "License-plate cameras: the Fire and Police Commission put off its vote on asking police to stop using them on Nov. 19, WISN reported. As of Dec. 14, no new date had been set, <a href='https://mediamilwaukee.com/home/alpr-milwaukee-cameras/' rel='noopener'>Media Milwaukee reported</a>; we last checked Dec. 29.",
                      "https://www.wisn.com/article/milwaukee-license-plate-reader-ban-decision-delayed-after-lengthy-commission-debate/74484793")]
    def _safety_box(onpage):
        _sl = [s for s in ALL_STORIES if onpage(s)]
        _newest = max(_sl, key=lambda s: s["issue_date"]) if _sl else None
        _note = (f'<p class="sbnote">The newest safety story here is from {e(_newest["display_date"])}. We post police and fire news when police or the city share it for Bay View; quiet weeks mean no public reports, not that nothing happened.</p>') if _newest else ""
        return ('<div class="sbox"><h2>Who to call</h2><ul>'
                '<li><b>Emergency:</b> 911</li>'
                '<li><b>Police non-emergency:</b> <a href="tel:4149334444">414-933-4444</a> (they send an officer)</li>'
                '<li><b>City services</b> (missed garbage, potholes, sidewalks, streetlights): <a href="tel:4142862489">414-286-CITY</a> (2489)</li>'
                '<li><b>District 6 station:</b> 3006 S. 27th St. Front desk <a href="tel:4149357262">414-935-7262</a> (not for sending an officer)</li>'
                + next((f'<li><b>Next District 6 Crime &amp; Safety meeting:</b> <a href="{e(u_)}" rel="noopener">{e(t_)}</a></li>' for d_, t_, u_ in D6_MEETINGS if d_ >= d["date"]),
                       '<li><b>District 6 Crime &amp; Safety meetings:</b> <a href="https://mkepdpio.org/mc-events/" rel="noopener">MPD&rsquo;s meeting calendar</a></li>')
                + '</ul><p><a href="https://city.milwaukee.gov/police/districts/District-6" rel="noopener">District 6 page →</a> · '
                '<a href="https://city.milwaukee.gov/Directory/police/Crime-Maps-and-Statistics.htm" rel="noopener">Crime maps and statistics →</a></p>'
                + "".join(f'<p><b>Where things stand.</b> {t_} <a href="{e(u_)}" rel="noopener">WISN&rsquo;s report →</a></p>' for d_, t_, u_ in SAFETY_STATUS if d_ >= d["date"])
                + _note + '</div>')
    # Jan. 1, 2027 (January audit item 5): the City Hall page lists what's still undecided and the civic dates ahead.
    _by_url = {x["url"]: x for x in ALL_STORIES}
    _open = sorted([(u_, v_) for u_, v_ in CIVIC.get("status", {}).items() if v_.get("state") != "done" and u_ in _by_url], key=lambda t: t[0], reverse=True)
    _dates = [x for x in civic_dates(d, 120) if x[3]][:14]
    civic_box = ((f'<section class="stand" id="dates"><h2>Dates ahead</h2><ul>' + "".join(f'<li><b>{e(short_date(dt.date.fromisoformat(a_)))}:</b> ' + (f'<a href="{e(c_)}">{e(b_)}</a>' if c_ else e(b_)) + '</li>' for a_, b_, c_, _ in _dates) + '</ul></section>') if _dates else "")
    # Jan. 1, 2027: what was decided in the last 45 days, newest first (civic.json "decided": date, text, url).
    _done = sorted([x for x in CIVIC.get("decided", []) if (dt.date.fromisoformat(d["date"]) - dt.timedelta(days=45)).isoformat() <= x["date"] <= d["date"]], key=lambda x: x["date"], reverse=True)[:8]
    civic_box += ((f'<section class="stand" id="decided"><h2>Just decided</h2><ul>' + "".join(f'<li><b>{e(short_date(dt.date.fromisoformat(x["date"])))}:</b> <a href="{e(x["url"])}">{e(x["text"])}</a></li>' for x in _done) + '</ul></section>') if _done else "")
    civic_box += ((f'<section class="stand" id="open"><h2>Still undecided</h2><p class="pagedek" style="margin:0 0 6px">Votes and plans we previewed that don&rsquo;t have a final answer yet.</p><ul>' + "".join(
        f'<li><a href="{u_}"><b>{e(v_.get("name") or _by_url[u_]["title"])}</b></a>: {paras(v_["text"])[3:-4]}{(" <a href=" + chr(34) + e(v_["url"]) + chr(34) + ">" + e(v_.get("source") or "Source") + "</a>.") if v_.get("url") else ""} <span class="asof">Checked {e(short_date(dt.date.fromisoformat(v_["as_of"])))}</span></li>' for u_, v_ in _open) + '</ul></section>') if _open else "")
    for key, (title, labs) in SECTION_PAGES.items():
        onpage = lambda s: (labs is None or s["section"] in labs or key in (s.get("also") or [])
                            or (key == "city" and (s.get("tag") in CIVIC_TAGS or bool(threads_of(s)) or bool(s.get("vote_on"))))
                            or (key == "safety" and s.get("tag") in SAFETY_TAGS))
        items = [s for s in recent if onpage(s) and not (key == "city" and _chw and s["url"] == _chw["url"])]
        active = {"food": "Food & Drink", "city": "City Hall", "safety": "Safety", "more": "All sections"}[key]
        briefs = [b for b in BRIEFS if labs is None or b["label"] in labs]
        empty = f'<p class="pagedek">No new {e(title.lower())} news in the last day. New stories land here every morning.</p>'
        # Featured: the most important story from the newest day (story order = importance), preferring one with a photo;
        # if this section had no stories, the newest earlier headline.
        feat = None
        if labs is not None and items:
            newest = max(s["issue_date"] for s in items)
            day_items = [s for s in ALL_STORIES if s["issue_date"] == newest and onpage(s)]
            feat = next((s for s in day_items if s.get("image")), day_items[0] if day_items else None)
            if feat:
                items = [s for s in items if s["url"] != feat["url"]]
                body_feat = feature_html(feat["url"], feat.get("image"), f'{feat["section"]} · {feat["display_date"]}', feat["title"], dek(feat), srcmeta(feat), internal=True)
        elif labs is not None and briefs:
            feat = next((b for b in briefs if b.get("image")), briefs[0])
            briefs = [b for b in briefs if b is not feat]
            body_feat = feature_html(feat["source_url"], feat.get("image"), f'{feat["label"]} · {feat["date"]}', feat["title"], "", feat["source_name"], internal=False)
        body = f'<h1 class="pagehead">{e(title)}</h1>' + ('<p class="pagedek"><a href="/history.html" style="color:var(--lake);font-weight:600">Bay View history →</a> · <a href="/schools.html" style="color:var(--lake);font-weight:600">School days off →</a> · <a href="/directory.html" style="color:var(--lake);font-weight:600">Business directory →</a> · <a href="/explainers.html" style="color:var(--lake);font-weight:600">Explainers →</a> · <a href="/ask.html" style="color:var(--lake);font-weight:600">Ask the Bulletin →</a> · <a href="/weekend.html" style="color:var(--lake);font-weight:600">This weekend →</a> · <a href="/openings.html" style="color:var(--lake);font-weight:600">Opened &amp; closed →</a> · <a href="/guides.html" style="color:var(--lake);font-weight:600">Seasonal guides →</a></p>' if key == "more" else "") + (_safety_box(onpage) if key == "safety" else "") + ('<p class="pagedek"><a href="/explainer/common-council-and-your-alder.html" style="color:var(--lake);font-weight:600">How the council works and how to reach your alder →</a> · <a href="/explainers.html" style="color:var(--lake);font-weight:600">All explainers →</a> · <a href="/openings.html" style="color:var(--lake);font-weight:600">Opened &amp; closed →</a></p>' + ("" if _chw_upd else chw_box) if key == "city" else "") + (body_feat if feat else "") + (civic_box if key == "city" else "") + (chw_box if key == "city" and _chw_upd else "") + (listing(items) if items else ("" if feat else empty))
        if feat and not [s for s in recent if onpage(s)]:
            body = body.replace(body_feat, f'<p class="pagedek">No new {e(title.lower())} news in the last day. Here&rsquo;s the latest:</p>' + body_feat)
        if briefs:
            body += '<h2 class="kicker" style="margin:32px 0 6px;font-size:13px;color:var(--muted)">Earlier this fall</h2><div class="list">' + "".join(
                f'<a href="{e(b["source_url"])}" rel="noopener"><span class="kicker">{e(b["label"])} · {e(b["date"])} · {e(b["source_name"])}</span><h3>{e(b["title"])}</h3></a>' for b in briefs) + "</div>"
        (OUT / "section" / f"{key}.html").write_text(shell(title + " · The Bay View Bulletin", body, d, active))
    # Dec. 16, 2026 (persona audit): a day with no edition gets a short line in the archive, so a gap doesn't look like
    # a broken page.
    _arch = []
    for _i, x in enumerate(issues):
        if _i:
            _gap = dt.date.fromisoformat(issues[_i - 1]["date"]) + dt.timedelta(days=1)
            while _gap < dt.date.fromisoformat(x["date"]):
                _gap_why = (": " + NO_EDITION_WHY[_gap.isoformat()]) if _gap.isoformat() in NO_EDITION_WHY else ""
                _arch.append(f'<div style="padding:12px 0;border-bottom:1px solid var(--rule);color:var(--muted)"><h3 style="margin:2px 0">{_gap:%A, %B %-d, %Y}</h3><p style="margin:0">No edition this day{e(_gap_why)}.</p></div>')
                _gap += dt.timedelta(days=1)
        # Dec. 16, 2026 (persona pass 2): each edition lists its top headlines, so readers can find a story by day.
        _heads = [st.get("title", "") for k_, v_ in (x.get("sections") or {}).items() if k_ not in ("spotlight",) for st in (v_ or []) if isinstance(st, dict) and st.get("title")][:3]
        if not _heads:
            # Dec. 16, 2026 (persona pass 5): quiet holiday editions led with a Buzz item; show it and the spotlight, not the greeting.
            _heads = [h_ for h_ in [((x.get("lead") or {}).get("title") or "")] + [st.get("title", "") for st in ((x.get("sections") or {}).get("spotlight") or []) if isinstance(st, dict)] if h_][:3]
        _arch.append(f'<a href="/issues/{x["date"]}.html"><h3>{e(x["display_date"])}</h3><p>'
                     + (" · ".join(e(h_) for h_ in _heads) if _heads else e(x["greeting"][:160]) + "…") + '</p></a>')
    arch = "".join(reversed(_arch))
    (OUT / "archive.html").write_text(shell("Archive · The Bay View Bulletin", f'<h1 class="pagehead">Archive</h1><p class="pagedek">Every day&rsquo;s front page, newest first.</p><div class="list">{arch}</div>', d, ""))
    dirs = json.loads((ROOT / "content/directory.json").read_text())
    def socials(b):
        links = []
        if b.get("instagram"): links.append(f'<a href="https://www.instagram.com/{e(b["instagram"])}/" rel="noopener">Instagram</a>')
        if b.get("facebook"): links.append(f'<a href="https://www.facebook.com/{e(b["facebook"])}" rel="noopener">Facebook</a>')
        if b.get("x"): links.append(f'<a href="https://x.com/{e(b["x"])}" rel="noopener">X</a>')
        if b.get("website"): links.append(f'<a href="{e(b["website"])}" rel="noopener">Website</a>')
        return (' · ' + ' · '.join(links)) if links else ''
    (OUT / "directory.html").write_text(shell("Directory · The Bay View Bulletin", directory_page(dirs, socials), d, "", {"title": "Bay View business directory", "desc": f"{len(dirs)} Bay View shops, restaurants, bars, services and institutions: search by name or street, or filter by type."}, "/directory.html"))
    # Dec. 16, 2026 (persona pass 2): updates (new facts, like a vote result) are listed apart from corrections (mistakes we fixed).
    corr_items = [x for x in reversed(ALL_STORIES) if x.get("correction") and x.get("correction_type") != "update"]
    upd_items = [x for x in reversed(ALL_STORIES) if x.get("correction") and x.get("correction_type") == "update"]
    corr_list = "".join(f'<a href="{x["url"]}"><span class="kicker">{e(x["display_date"])}</span><h3>{e(x["title"])}</h3><p>{e(x["correction"])}</p></a>' for x in corr_items)
    upd_list = "".join(f'<a href="{x["url"]}"><span class="kicker">{e(x["display_date"])} · Update</span><h3>{e(x["title"])}</h3><p>{e(x["correction"])}</p></a>' for x in upd_items)
    (OUT / "corrections.html").write_text(shell("Corrections · The Bay View Bulletin",
        f'<h1 class="pagehead">Corrections</h1><p class="pagedek">When we get something wrong, we fix it on the story and note what changed. Every correction is listed here, newest first. Spot a mistake? <a href="{TIPS}" style="color:var(--lake)">Tell us</a>.</p>'
        + (f'<h2 class="kicker" style="margin:18px 0 0">Corrections</h2><div class="list">{corr_list}</div>' if corr_list else '<p class="pagedek">No corrections so far.</p>')
        + (f'<h2 class="kicker" style="margin:26px 0 0">Updates</h2><p class="pagedek" style="margin:4px 0 0">New facts added to a story after it ran, like a vote result. These weren&rsquo;t mistakes.</p><div class="list">{upd_list}</div>' if upd_list else ""), d, "", {"desc": "Every correction and update The Bay View Bulletin has made, newest first, with what changed."}, "/corrections.html"))
    about = f"""<article class="story"><h1>Bay View's morning paper</h1><div class="body">
<p>The Bay View Bulletin is a free daily guide to what's happening in Milwaukee's Bay View neighborhood, updated every morning by 6:30. It's a neighborhood project, not a company: no ads, no paywall and no paid placements.</p>
<h2>Who's behind it</h2>
<p>The Bulletin is an independent project run by a Bay View resident who serves as its editor: setting what we cover and how, deciding anything sensitive, and answering for every mistake. The easiest way to reach the editor is the tip form below.</p>
<h2 id="how">How it's made</h2>
<p>We don't have reporters at meetings or crime scenes. Each morning's edition is put together with the help of AI tools, which follow the editor's written rules. They read local news outlets, city and school sources, elected officials' announcements, public records, and the public social media posts of Bay View businesses and neighbors. Then they summarize what's new in our own words, link every item to its original source and credit every photo. Anything sensitive, uncertain or that could hurt someone is held back for the editor to review before it runs. If something here matters to you, follow the link and read the original reporting, and please support the outlets that do that work.</p>
<h2>Where we cover</h2>
<p>Bay View as neighbors know it, from the harbor and Jones Island south to Holt and Morgan avenues, and from I-43 east to Lake Michigan. Citywide news runs only when it directly affects Bay View.</p>
<h2>Our standards</h2>
<p>We run news from the last 24 hours plus what's coming up, and we don't repeat stories. Safety coverage sticks to notable incidents, and we never name private individuals in crime stories. The Buzz credits neighbors' public posts by first name and last initial or public handle. Protests and rallies are listed neutrally, for any cause. Elected officials are covered for what they do for Bay View, never for campaigns. The daily business spotlight is never paid for and is limited to independent, locally owned businesses. The Bay View Buzz rounds up public posts and labels rumors as unconfirmed; unconfirmed claims that could hurt a business or a person are held back until we can check them.</p>
<h2>Corrections</h2>
<p>If we get something wrong, we fix it on the story with a note saying what changed, and list it on our <a href="/corrections.html">corrections page</a>. Photos come from the original source or free-licensed collections, always credited. If you own a photo and want it removed, tell us and it comes down the same day.{(' Email <a href="mailto:' + CONTACT_EMAIL + '">' + CONTACT_EMAIL + '</a> for corrections, photo takedowns and legal notices.') if CONTACT_EMAIL else ''}</p>
<p>How we handle the little information we collect is on our <a href="/privacy.html">privacy page</a>.</p>
<p>Follow the Bulletin on <a href="{FB_URL}">Facebook</a> for the day's top stories every morning.</p>
<h2 id="home-screen">Make it a morning habit</h2>
<ul><li><b>iPhone or iPad:</b> open bayviewbulletin.com in Safari, tap the Share button, then "Add to Home Screen".</li>
<li><b>Android:</b> open bayviewbulletin.com in Chrome, tap the three-dot menu, then "Add to Home screen" (or "Install").</li>
<li><b>Computer:</b> press Ctrl+D (Windows) or ⌘D (Mac) to bookmark the Bulletin, or drag the address into your bookmarks bar.</li>
<li><b>Google:</b> <a href="https://www.google.com/preferences/favorites?q=bayviewbulletin.com">add the Bulletin to your Google favorites</a> so our stories show up first in Google's Top Stories.</li>
<li><b>Feed readers:</b> copy bayviewbulletin.com/feed.xml into a feed reader such as Feedly, Inoreader or NetNewsWire (<a href="/rss.html">how feeds work</a>).</li></ul>
<p><a class="btn" href="{TIPS}">Send a tip or a correction</a></p></div></article>"""
    # Nov. 17: the Buzz page shows the last 7 days; every day also gets its own archive page at /buzz/<date>.html.
    (OUT / "buzz").mkdir(exist_ok=True)
    bz_days = [(dd, items) for dd, items in reversed(ALL_BUZZ) if items]
    cutoff = (dt.date.fromisoformat(d["date"]) - dt.timedelta(days=6)).isoformat()
    def bz_section(dd, items):
        return f'<h2 class="bzday"><a href="/buzz/{dd["date"]}.html" style="color:inherit">{e(dd["display_date"])}</a></h2><div class="bzgrid">{"".join(buzz_card(b) for b in items)}</div>'
    def bz_page(inner, extra=""):
        return (f'<section class="buzz page"><header><h2>The Bay View <span>Buzz</span></h2><p>What the neighborhood is posting about</p></header>{inner}{extra}'
                f'<p class="bznote">{BUZZ_NOTE.replace("{TIPS}", TIPS)}</p></section>')
    older = [(dd, items) for dd, items in bz_days if dd["date"] < cutoff]
    arch_links = ('<div class="bzarch"><h3>Earlier Buzz</h3><p>' + " · ".join(f'<a href="/buzz/{dd["date"]}.html">{e(dd["display_date"].split(",", 1)[1].strip() if "," in dd["display_date"] else dd["display_date"])}</a>' for dd, _ in older) + "</p></div>") if older else ""
    bz_html = "".join(bz_section(dd, items) for dd, items in bz_days if dd["date"] >= cutoff)
    for k, (dd, items) in enumerate(bz_days):
        nav_ = []
        if k + 1 < len(bz_days): nav_.append(f'<a href="/buzz/{bz_days[k + 1][0]["date"]}.html">← {e(bz_days[k + 1][0]["display_date"])}</a>')
        nav_.append('<a href="/buzz.html">Latest Buzz</a>')
        if k > 0: nav_.append(f'<a href="/buzz/{bz_days[k - 1][0]["date"]}.html">{e(bz_days[k - 1][0]["display_date"])} →</a>')
        (OUT / "buzz" / f'{dd["date"]}.html').write_text(shell(f'The Bay View Buzz, {dd["display_date"]} · The Bay View Bulletin',
            bz_page(bz_section(dd, items), '<p class="bzarch">' + " · ".join(nav_) + "</p>"), d, "Buzz", {"title": "The Bay View Buzz · " + dd["display_date"], "desc": items[0]["headline"]}))
    (OUT / "buzz.html").write_text(shell("The Bay View Buzz · The Bay View Bulletin",
        bz_page((f'<p style="margin:0 0 10px">No new Buzz in today&rsquo;s edition. Here&rsquo;s the latest, from {e(bz_days[0][0]["display_date"].rsplit(",", 1)[0])}.</p>' if bz_days and bz_days[0][0]["date"] < d["date"] else "") + (bz_html or "<p>Quiet out there. Check back tomorrow.</p>"), arch_links), d, "Buzz",
        {"desc": "The Bay View Buzz: what neighbors are posting about Bay View businesses, events and oddities."}, "/buzz.html"))
    spots = [x for x in reversed(ALL_STORIES) if x["key"] == "spotlight"]
    if spots:
        cur, past = spots[0], spots[1:]
        img = cur.get("image") or {}
        sp = (f'<h1 class="pagehead">Business spotlight</h1><p class="pagedek">Every day we feature one independent, locally owned Bay View business.</p>'
              f'<article class="story" style="margin-top:8px"><span class="kicker">{e(cur["display_date"])}</span><h1>{e(cur["title"].replace("Spotlight: ", ""))}</h1>'
              f'<p class="dek" style="font:20px/1.45 var(--serif);color:var(--muted);margin:0 0 12px">{e(cur.get("dek", ""))}</p>'
              + (f'<figure><img src="{e(img["src"])}" alt="{e(img.get("alt", ""))}"><div class="cap">Photo: <a href="{e(img.get("credit_url") or "#")}">{e(img.get("credit", ""))}</a></div></figure>' if img else "")
              + f'<div class="body">{paras(cur.get("body"))}</div>{gallery_html(cur)}{links_html(cur)}</article>')
        if past:
            sp += '<h2 class="kicker" style="margin:36px 0 12px">Past spotlights</h2><div class="spot-past">' + "".join(
                f'<a href="{x["url"]}">' + (f'<img src="{e(x["image"]["src"])}" alt="" loading="lazy">' if x.get("image") else "")
                + f'<span class="kicker">{e(x["display_date"])}</span><h3>{e(x["title"].replace("Spotlight: ", ""))}</h3></a>' for x in past) + "</div>"
    else:
        sp = '<h1 class="pagehead">Business spotlight</h1><p class="pagedek">The first spotlight lands tomorrow morning.</p>'
    (OUT / "spotlight.html").write_text(shell("Business spotlight · The Bay View Bulletin", sp, d, "Spotlight", {"desc": "A different independent Bay View business every day: who runs it, what's there and what's new."}, "/spotlight.html"))
    hist_items = "".join(f'<a href="{x["url"]}">' + (f'<img src="{e(x["image"]["src"])}" alt="" loading="lazy" sizes="120px" style="float:right;width:120px;height:90px;object-fit:cover;margin:0 0 8px 14px">' if x.get("image") else "")
                         + f'<span class="kicker">{e(x.get("year"))} · Posted {e(x["display_date"])}</span><h3>{e(x["title"])}</h3><p>{e(x.get("text", ""))}</p><div style="clear:both"></div></a>' for x in reversed(ALL_HISTORY))
    (OUT / "history.html").write_text(shell("Bay View history · The Bay View Bulletin",
        f'<h1 class="pagehead">Bay View history</h1><p class="pagedek">One story from Bay View&rsquo;s past every day: the shops, taverns, factories, people and places that made the neighborhood. Newest first.</p><h2 class="sr">All history stories</h2><div class="list">{hist_items or "<p>The first history story lands tomorrow morning.</p>"}</div>', d, "History", {"desc": "One story from Bay View's past every day: the shops, taverns, factories, people and places that made the neighborhood."}, "/history.html"))
    (OUT / "schools.html").write_text(shell("School days off · The Bay View Bulletin", schools_page(d), d, ""))
    # Dec. 16, 2026 (persona pass 2, Ben: "go with your picks"): a Start here page for new neighbors. It only points to
    # the site's own pages and explainers, which carry their sources, so it needs no upkeep of its own.
    _tiles = [("/", "Today&rsquo;s front page", "Every morning by 6:30. Start with &ldquo;Bay View in 60 seconds&rdquo; for the short version."),
              ("/section/safety.html", "Safety and who to call", "The numbers for emergencies, non-emergencies and the District 6 station, plus police and fire news when there is some."),
              ("https://city.milwaukee.gov/sanitation/GarbageRecyclingSchedules", "Garbage and recycling day", "The city&rsquo;s own lookup for your pickup schedule (city website)."),
              ("/explainer/winter-parking-and-snow.html", "Overnight and winter parking", "When you need a night permit, where you can&rsquo;t park and what a snow emergency changes."),
              ("/weekend.html", "This weekend", "Every show, market and class Friday through Sunday, with a row for kids."),
              ("/events.html", "All events", "Filter by today, the weekend or listings that take kids, and add any event to your calendar."),
              ("/section/city.html", "City Hall", "Votes and plans that touch Bay View, previewed on Mondays and followed to the result."),
              ("/schools.html", "School days off", "Breaks and days off for MPS and Bay View&rsquo;s private schools, with when class starts again."),
              ("/directory.html", "Shops and services", "Every Bay View business we watch: search by name or street, or filter by type."),
              ("/openings.html", "Opened &amp; closed", "New shops and restaurants, what&rsquo;s on the way and what has closed."),
              ("/guides.html", "Seasonal guides", "Where to go this season, from holiday markets to winter break with kids."),
              ]
    _start_x = "".join(f'<a href="/explainer/{x["slug"]}.html"><b>{e(x["title"])}</b><span>{e(x.get("dek", ""))}</span></a>' for x in sorted(EXPLAINERS, key=lambda x: x["updated"], reverse=True) if x["slug"] != "winter-parking-and-snow")
    start = (f'<article class="story"><h1>New to Bay View? Start here</h1><div class="body">'
             f'<p>The Bay View Bulletin is a free morning roundup of what&rsquo;s happening in Milwaukee&rsquo;s Bay View neighborhood, put together by a Bay View resident with the help of AI tools: news, events, new businesses and City Hall, '
             f'with every item linked to where it came from. There are no ads and no paywall. Here&rsquo;s how to find your way around.</p></div>'
             f'<div class="startgrid">' + "".join(f'<a href="{u}"><b>{t}</b><span>{x}</span></a>' for u, t, x in _tiles) + '</div>'
             + (f'<h2 class="kicker" style="margin:22px 0 0">How things work here</h2><p class="pagedek" style="margin:4px 0 0">Short explainers on the rules and who to call, kept up to date.</p><div class="startgrid">{_start_x}</div>' if _start_x else "")
             + f'<div class="body"><h2>Get it every morning</h2><p>Follow us on <a href="{FB_URL}">Facebook</a>, add the site to your phone&rsquo;s home screen or bookmarks (<a href="/about.html#home-screen">how</a>), or use our <a href="/rss.html">RSS feed</a>.</p>'
             f'<h2>Tell us what we&rsquo;re missing</h2><p>See a new sign on KK or a road closure? <a href="{TIPS}">Send a tip</a>. Have a question about the neighborhood? <a href="/ask.html">Ask the Bulletin</a>. '
             f'Read <a href="/about.html#how">how the Bulletin is made</a>, including how we use AI tools.</p></div></article>')
    (OUT / "start.html").write_text(shell("Start here · The Bay View Bulletin", start, d, "", {"desc": "New to Bay View? How to use The Bay View Bulletin: the morning edition, events, City Hall, schools, new businesses and explainers."}, "/start.html"))
    (OUT / "about.html").write_text(shell("About · The Bay View Bulletin", about, d, "", {"desc": "What The Bay View Bulletin is, how it's made, what it covers and how to reach the editor."}, "/about.html"))
    privacy = f"""<article class="story"><h1>Privacy</h1><div class="body">
<p>The Bay View Bulletin collects as little as it can. Here is all of it.</p>
<h2>Visiting the site</h2>
<p>We count visits with <a href="https://www.goatcounter.com/">GoatCounter</a>, a privacy-friendly counter that uses no cookies and doesn't track you across other sites. It records the page you viewed, the site that sent you, your browser and screen size, and your approximate country or region. We see only totals, never who you are. We have no ads, no ad trackers and no social media tracking pixels.</p>
<p>The Real Estate page's map loads map tiles from OpenStreetMap and the map code from unpkg.com, so those services see your IP address when you open that page, like any website you visit.</p>
<h2>Tips, questions and listing submissions</h2>
<p>Tips, "Ask the Bulletin" questions and listing submissions go through a Google Form, so Google's privacy policy also applies to them. Anything you type there, including your name or email if you give them, is seen only by the editor and the tools that help put the Bulletin together. We use it to check and report the tip. We never publish a tipster's name, email or phone number, never sell or share them, and never add you to a mailing list. We use a photo you send only if you chose the "yes" photo option.</p>
<h2>People in the news</h2>
<p>We report on public posts, public records and public events. We never name private individuals in crime stories, and in the Buzz we credit posters by first name and last initial or their public handle. If you're mentioned and want something reviewed, tell us{(' at <a href="mailto:' + CONTACT_EMAIL + '">' + CONTACT_EMAIL + '</a>') if CONTACT_EMAIL else ' through the <a href="' + TIPS + '">tip form</a>'} and the editor will look at it promptly.</p>
<h2>Facebook</h2>
<p>Our Facebook Page is run under Facebook's own rules and privacy policy. We don't collect anything about people who follow or view it beyond the totals Facebook shows every Page.</p>
<h2>Changes</h2>
<p>If this changes, we'll update this page. Last updated Nov. 28, 2026.</p>
<p><a class="btn" href="{TIPS}">Contact the editor</a></p></div></article>"""
    (OUT / "privacy.html").write_text(shell("Privacy · The Bay View Bulletin", privacy, d, "", None, "/privacy.html"))
    # search index + page
    def _bodywords(s):
        """Jan. 1, 2027: words from the story's text that its headline and summary lack, so "Semolina" finds the roundup that mentions it."""
        have = set(re.findall(r"[\w'’]+", (s["title"] + " " + dek(s)).lower()))
        txt = re.sub(r"\]\([^)]*\)", " ", s.get("body") or "").lower()
        return " ".join(dict.fromkeys(w for w in re.findall(r"[\w'’]{4,}", txt) if w not in have))
    idx = [{"t": s["title"], "d": dek(s), "u": s["url"], "k": s["section"], "dt": s["display_date"], "b": _bodywords(s)} for s in recent]
    idx += [{"t": x["title"], "d": x.get("text", ""), "u": x["url"], "k": "History", "dt": str(x.get("year", ""))} for x in reversed(ALL_HISTORY)]
    idx += [{"t": x["title"], "d": x.get("dek", ""), "u": f'/explainer/{x["slug"]}.html', "k": "Explainer", "dt": x["updated"]} for x in EXPLAINERS]
    idx += [{"t": g["title"], "d": g.get("dek", ""), "u": f'/guide/{g["slug"]}.html', "k": "Guide", "dt": g["updated"]} for g in GUIDES if g.get("status") != "planned"]
    idx += [{"t": it["address"], "d": f'{listing_facts(it)}. {it.get("note", "")}', "u": "/real-estate.html", "k": "Real estate", "dt": it.get("first_seen", "")} for it in LISTINGS.get("items", []) if it.get("status") not in ("off_market",)]
    idx += [{"t": b["name"], "d": b["type"] + " · " + b["address"], "u": "/directory.html", "k": "Directory", "dt": ""} for b in dirs]
    idx += [{"t": ev["title"], "d": ev["when"] + " · " + ev["where"], "u": "/events.html", "k": "Event", "dt": ev["day"]} for ev in d["events"]]
    (OUT / "search.json").write_text(json.dumps(idx, ensure_ascii=False))
    search = f"""<h1 class="pagehead">Search</h1><p class="pagedek">Stories, events and Bay View businesses.</p>
<input id="q" type="search" placeholder="Try: pizza, Cactus Club, parking, MPS" autofocus style="width:100%;font:400 20px var(--sans);padding:12px 14px;border:2px solid var(--ink);border-radius:4px;background:var(--paper);color:var(--ink)">
<p id="n" class="pagedek" style="margin-top:10px"></p><h2 class="sr">Results</h2><div class="list" id="r"></div>
<script>
let I=[];fetch('/search.json').then(r=>r.json()).then(j=>{{I=j;go()}});
const q=document.getElementById('q'),r=document.getElementById('r'),n=document.getElementById('n');
const esc=s=>String(s).replace(/[&<>"]/g,c=>({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}})[c]);
function go(){{const w=q.value.toLowerCase().split(' ').filter(Boolean);
 const hits=w.length?I.filter(x=>w.every(t=>(x.t+' '+x.d+' '+x.k+' '+(x.b||'')).toLowerCase().includes(t))):[];
 n.textContent=w.length?hits.length+' result'+(hits.length==1?'':'s'):'';
 r.innerHTML=hits.slice(0,60).map(x=>'<a href="'+esc(x.u)+'"><span class="kicker">'+esc(x.k)+(x.dt?' · '+esc(x.dt):'')+'</span><h3>'+esc(x.t)+'</h3><p>'+esc(x.d)+'</p></a>').join('');}}
q.addEventListener('input',go);const p=new URLSearchParams(location.search).get('q');if(p){{q.value=p}}
</script>"""
    (OUT / "search.html").write_text(shell("Search · The Bay View Bulletin", search, d, "Search", {"desc": "Search every story, event and history item in The Bay View Bulletin."}, "/search.html"))
    # Ben, Nov. 12: the map is no longer a feature of the site; old links go to the front page.
    # Dec. 7, 2026: noindex (not a robots.txt block) so Google can read the redirect and drop the page.
    (OUT / "map.html").write_text('<!doctype html><meta charset="utf-8"><meta name="robots" content="noindex"><meta http-equiv="refresh" content="0; url=/"><link rel="canonical" href="/"><title>The Bay View Bulletin</title><a href="/">The Bay View Bulletin</a>')
    # Nov. 25: seasonal guides (content/guides.json) and the openings-and-closings tracker (content/openings.json).
    (OUT / "guide").mkdir(exist_ok=True)
    live_guides = [g for g in GUIDES if g.get("status") != "planned"]
    for g in live_guides:
        secs = ""
        # Dec. 16, 2026 (persona pass 2): a guide item with "until" (YYYY-MM-DD) drops to an "Already happened" list once that day has passed.
        _past = []
        def _gitem(it):
            return (f'<div class="gitem"><h3>' + (f'<a href="{e(it["url"])}">{e(it["name"])}</a>' if it.get("url") else e(it["name"])) + '</h3>'
                    + (f'<div class="gwhen">{e(it["when"])}' + (f' · {e(it["where"])}' if it.get("where") else "") + '</div>' if it.get("when") or it.get("where") else "")
                    + f'<p>{e(it.get("text", ""))}</p>' + (f'<div class="meta">Source: <a href="{e(it["url"])}">{e(it["source"])}</a></div>' if it.get("source") and it.get("url") else "") + '</div>')
        for sec in g.get("sections", []):
            _now = [it for it in sec.get("items", []) if not (it.get("until") and it["until"] < d["date"])]
            _past += [it for it in sec.get("items", []) if it not in _now]
            if not _now:
                continue
            its = "".join(_gitem(it) for it in _now)
            secs += f'<section class="gsec"><h2>{e(sec["heading"])}</h2>{("<p class=" + chr(34) + "pagedek" + chr(34) + ">" + e(sec["intro"]) + "</p>") if sec.get("intro") else ""}{its}</section>'
        if _past:
            secs += ('<section class="gsec past"><h2>Already happened</h2><p class="pagedek">Kept here for reference. These dates have passed.</p><ul>'
                     + "".join(f'<li><b>{e(it["name"])}</b>, {e(it.get("when", ""))}</li>' for it in sorted(_past, key=lambda it: it["until"], reverse=True)) + '</ul></section>')
        _other = [o for o in live_guides if o is not g and o.get("season") and (dt.date.fromisoformat(o["season"]["start"]) - dt.timedelta(days=14)).isoformat() <= d["date"] <= o["season"]["end"]]
        secs += "".join(f'<a class="guidetease" href="/guide/{o["slug"]}.html"><span class="k">Also</span><b>{e(o["title"])}</b><span class="go">{e(o.get("tease") or "Open the guide")} →</span></a>' for o in _other)
        img = g.get("image")
        pic = f'<figure><img src="{e(img["src"])}" alt="{e(img["alt"])}"><div class="cap">{cap_label(img)}<a href="{e(img.get("credit_url", "#"))}">{e(img["credit"])}</a></div></figure>' if img else ""
        gbody = (f'<article class="story guide"><span class="kicker">Guide · Updated {e(dt.date.fromisoformat(g["updated"]).strftime("%b. %-d, %Y"))}</span><h1>{e(g["title"])}</h1>{pic}'
                 f'{updates_html(g)}<div class="body">{paras(g.get("intro"))}</div>'
                 # Dec. 16, 2026 (persona pass 6): guide intros are plain text, so a kids guide gets its two most-used links here.
                 + ('<p class="basics"><a href="/events.html#kids">Events that take kids →</a> · <a href="/schools.html">School days off →</a></p>' if re.search(r"kids|family", g["slug"]) else "")
                 + f'{secs}<div class="body">{paras(g.get("outro"))}</div>'
                 f'<p class="pagedek" style="margin-top:22px">We update this guide as plans are announced. Know something we missed? <a href="{TIPS}" style="color:var(--lake)">Tell us</a>. <a href="/guides.html" style="color:var(--lake)">All guides →</a> · <a href="/events.html" style="color:var(--lake)">All events →</a></p></article>')
        (OUT / "guide" / f'{g["slug"]}.html').write_text(shell(g["title"] + " · The Bay View Bulletin", gbody, d, "", {"title": g["title"], "desc": g.get("dek", ""), "image": abs_url((img or {}).get("src"))}, f'/guide/{g["slug"]}.html'))
    gl = "".join(f'<a href="/guide/{g["slug"]}.html"><span class="kicker">{"In season · " if g.get("season") and g["season"]["start"] <= d["date"] <= g["season"]["end"] else ""}Updated {e(dt.date.fromisoformat(g["updated"]).strftime("%b. %-d, %Y"))}</span><h3>{e(g["title"])}</h3><p>{e(g.get("dek", ""))}</p></a>' for g in sorted(live_guides, key=lambda g: g["updated"], reverse=True))
    coming_g = [g for g in GUIDES if g.get("status") == "planned"]
    (OUT / "guides.html").write_text(shell("Seasonal guides · The Bay View Bulletin",
        '<h1 class="pagehead">Seasonal guides</h1><p class="pagedek">Where to go in Bay View this season, updated as plans are announced.</p>' + (f'<div class="list">{gl}</div>' if gl else "")
        + ('<p class="pagedek" style="margin-top:18px">Coming later: ' + " · ".join(f'{e(g["title"])} (by {e(dt.date.fromisoformat(g["publish_by"]).strftime("%B %-d"))})' for g in coming_g) + '</p>' if coming_g else ""), d, "", None, "/guides.html"))
    _ocl = {"opened": "Opened", "closed": "Closed", "coming": "Coming soon", "seasonal": "Closed for the season", "moved": "Moved", "renamed": "Renamed", "closing": "Closing soon"}
    def _ocrow(o):
        # Dec. 16, 2026 (persona pass 2): a "checked" date (YYYY-MM-DD) shows when we last confirmed the entry.
        _chk = f' · Last checked {dt.date.fromisoformat(o["checked"]).strftime("%b. %-d")}' if o.get("checked") else (" · Not rechecked yet" if o["status"] in ("coming", "closing") else "")
        return (f'<div class="ocrow"><b class="{e(o["status"])}">{_ocl.get(o["status"], o["status"].title())}</b><div><h3>' + (f'<a href="{e(o["url"])}">{e(o["name"])}</a>' if o.get("url") else e(o["name"]))
                + f'</h3><div class="w">{e(o.get("address", ""))}' + (" · " if o.get("address") else "") + f'{"Added " if o["status"] in ("coming", "closing") else ""}{e(dt.date.fromisoformat(o["date"]).strftime("%b. %-d, %Y"))}{e(_chk)}</div><p>{e(o.get("note", ""))}' + (f' <span class="src">({e(o["source"])})</span>' if o.get("source") else "") + '</p></div></div>')
    oc_sorted = sorted(OPENINGS, key=lambda o: o["date"], reverse=True)
    # Dec. 16, 2026 (persona pass 2): closings no longer sit under "Coming soon", and plans with no news in six months get their own group.
    _stale = (dt.date.fromisoformat(d["date"]) - dt.timedelta(days=183)).isoformat()
    oc_groups = [("Just opened", [o for o in oc_sorted if o["status"] in ("opened", "moved", "renamed") and o["date"] >= (dt.date.fromisoformat(d["date"]) - dt.timedelta(days=30)).isoformat()]),
                 ("Closing soon", [o for o in oc_sorted if o["status"] == "closing"]),
                 ("On the way", [o for o in oc_sorted if o["status"] == "coming" and o["date"] >= _stale]),
                 ("Recently opened", [o for o in oc_sorted if o["status"] in ("opened", "moved", "renamed") and o["date"] < (dt.date.fromisoformat(d["date"]) - dt.timedelta(days=30)).isoformat()]),
                 ("Recently closed", [o for o in oc_sorted if o["status"] in ("closed", "seasonal")]),
                 ("Announced, no news in six months", [o for o in oc_sorted if o["status"] == "coming" and o["date"] < _stale])]
    ocbody = ('<h1 class="pagehead">Opened &amp; closed</h1><p class="pagedek">Bay View businesses that just opened, are on the way, or have closed, newest first. Every entry links to its source. '
              f'Spotted a new sign or an empty storefront? <a href="{TIPS}" style="color:var(--lake);font-weight:600">Send a tip</a>.</p>'
              + "".join(f'<h2 class="kicker" style="margin:26px 0 4px">{h}</h2>' + "".join(_ocrow(o) for o in xs) for h, xs in oc_groups if xs))
    (OUT / "openings.html").write_text(shell("Opened & closed · The Bay View Bulletin", ocbody, d, "", {"title": "Opened & closed in Bay View", "desc": "New Bay View businesses, what's coming soon, and what has closed."}, "/openings.html"))
    # Nov. 25: Real Estate page (menu item) from content/listings.json plus the "realestate" stories
    items = LISTINGS.get("items", [])
    live = [it for it in items if it.get("status") not in ("sold", "off_market")]
    today = d["date"]
    wk = (dt.date.fromisoformat(today) + dt.timedelta(days=7)).isoformat()
    ohs = sorted([it for it in live if any(today <= o.get("date", "") <= wk for o in it.get("open_house") or [])], key=lambda it: min(o["date"] for o in it["open_house"] if o.get("date", "") >= today))
    homes = sorted([it for it in live if it.get("kind") != "commercial"], key=lambda it: it.get("first_seen", ""), reverse=True)
    comm = sorted([it for it in live if it.get("kind") == "commercial"], key=lambda it: it.get("first_seen", ""), reverse=True)
    sold = sorted([it for it in items if it.get("status") == "sold"], key=lambda it: (it.get("sold") or {}).get("date", it.get("last_checked", "")), reverse=True)[:12]
    mk = LISTINGS.get("market")
    mk_html = (f'<div class="rmkt"><div><b>{e(mk["median_list"])}</b><span>median list price</span></div><div><b>{e(str(mk["homes_for_sale"]))}</b><span>homes for sale</span></div>'
               + (f'<div><b>{e(str(mk["median_days"]))}</b><span>median days on market</span></div>' if mk.get("median_days") else "")
               + f'<p>As of {e(mk["as_of"])}. Source: <a href="{e(mk["url"])}">{e(mk["source"])}</a></p></div>') if mk else ""
    re_stories = [x for x in reversed(ALL_STORIES) if x.get("section") == "Real estate"][:6]
    def grid(xs):
        return f'<div class="rgrid big">{"".join(re_card(it, today) for it in xs)}</div>'
    rebody = ('<h1 class="pagehead">Real estate</h1><p class="pagedek">Bay View homes and commercial spaces for sale and lease, open houses and notable sales. '
              'Each listing is in our own words and links to the listing agent or broker, who has the photos and details. '
              f'Agents and sellers: <a href="/submit-listing.html" style="color:var(--lake);font-weight:600">submit your Bay View listing</a>. Maps &copy; <a href="https://www.openstreetmap.org/copyright" style="color:var(--lake)">OpenStreetMap contributors</a>.</p>'
              + mk_html + re_bigmap(live)
              + (f'<h2 class="rsec">Open houses this week</h2>{grid(ohs)}' if ohs else "")
              + (f'<h2 class="rsec">Homes for sale <span>{len(homes)}</span></h2>{grid(homes)}' if homes else '<h2 class="rsec">Homes for sale</h2><p class="pagedek">New listings show up here as we confirm them.</p>')
              + (f'<h2 class="rsec">Commercial for sale and lease <span>{len(comm)}</span></h2>{grid(comm)}' if comm else "")
              + (f'<h2 class="rsec">Recently sold</h2><p class="pagedek">Notable sales from city property records: commercial buildings and properties with four or more units. Prices from records are estimates.</p>{grid(sold)}' if sold else "")
              + (f'<h2 class="rsec">Real estate news</h2>{listing(re_stories)}' if re_stories else ""))
    (OUT / "real-estate.html").write_text(shell("Real estate · The Bay View Bulletin", rebody, d, "Real Estate",
        {"title": "Bay View real estate", "desc": "Homes and commercial spaces for sale and lease in Bay View, open houses and notable sales."}, "/real-estate.html"))
    # Nov. 25: agents and sellers submit listings (photo rights granted on the form)
    sbody = ('<h1 class="pagehead">Submit your Bay View listing</h1><div class="askbox">'
             '<p>Listing a home, condo, duplex or commercial space in Bay View? Send it to us and we&rsquo;ll feature it on our <a href="/real-estate.html">Real Estate page</a>, on the homepage and in our Saturday &ldquo;On the market&rdquo; post on Facebook and Instagram. It&rsquo;s free.</p>'
             '<p><b>Include:</b> the address, price, beds and baths, square footage, open house dates and times, and a link to the listing. '
             'To include photos, attach them and choose the &ldquo;Yes&rdquo; photo option on the form: that confirms you own the photos or have the photographer&rsquo;s permission, and lets us use them with credit to you and your brokerage.</p>'
             '<p>We describe each listing in our own words, link to your listing page, and credit your brokerage. We check every submission against the listing before it runs, and we don&rsquo;t run listings outside Bay View (the harbor south to Holt and Morgan, I-43 east to the lake).</p>'
             f'<a class="btn" href="{LISTING}">Submit a listing</a></div>')
    (OUT / "submit-listing.html").write_text(shell("Submit your listing · The Bay View Bulletin", sbody, d, "Real Estate",
        {"title": "Submit your Bay View listing", "desc": "Agents and sellers: send The Bay View Bulletin your Bay View listing to be featured free."}, "/submit-listing.html"))
    # Nov. 17: evergreen explainers, the weekend guide and Ask the Bulletin.
    (OUT / "explainer").mkdir(exist_ok=True)
    def _latest_on(x):
        """The newest stories that link this explainer, so it points at the news even before its own text is updated."""
        ss = [s_ for s_ in reversed(ALL_STORIES) if (explainer_for(s_) or {}).get("slug") == x["slug"] and not s_.get("weekly") and not re.search(r"weather|forecast", f'{s_.get("tag", "")} {s_["title"]} {dek(s_)}', re.I)][:4]
        return ('<section class="morelinks"><h2>Our latest stories on this</h2><ul>' + "".join(f'<li>{e(short_date(dt.date.fromisoformat(s_["issue_date"])))}: <a href="{s_["url"]}">{e(s_["title"])}</a></li>' for s_ in ss) + '</ul></section>') if ss else ""
    for x in EXPLAINERS:
        img = x.get("image") or {}
        fig = (f'<figure><img src="{e(img["src"])}" alt="{e(img.get("alt", ""))}"><div class="cap">Photo: <a href="{e(img.get("credit_url") or "#")}">{e(img.get("credit", ""))}</a></div></figure>') if img else ""
        upd = dt.date.fromisoformat(x["updated"]).strftime("%B %-d, %Y")
        body = (f'<article class="story"><span class="kicker">Explainer · {e(x.get("topic", "Bay View"))} · Updated {e(upd)}</span><h1>{e(x["title"])}</h1>'
                f'<p class="dek" style="font:20px/1.45 var(--serif);color:var(--muted);margin:0 0 12px">{e(x.get("dek", ""))}</p>{short_html(x)}{updates_html(x)}{fig}<div class="body">{paras(x["body"])}</div>{_latest_on(x)}{links_html(x)}'
                f'<p class="pagedek" style="margin-top:22px">Explainers are updated when the facts change. Something out of date? <a href="{TIPS}" style="color:var(--lake)">Tell us</a>. <a href="/explainers.html" style="color:var(--lake)">All explainers →</a></p></article>')
        xo = {"title": x["title"], "desc": x.get("dek", ""), "image": abs_url(img.get("src")) or SITE + "/og/city.png", "type": "article"}
        (OUT / "explainer" / f'{x["slug"]}.html').write_text(shell(x["title"] + " · Explainer · The Bay View Bulletin", body, d, "", xo, f'/explainer/{x["slug"]}.html'))
    xl = "".join(f'<a href="/explainer/{x["slug"]}.html"><span class="kicker">{e(x.get("topic", "Bay View"))} · Updated {e(dt.date.fromisoformat(x["updated"]).strftime("%b. %-d, %Y"))}</span><h3>{e(x["title"])}</h3><p>{e(x.get("dek", ""))}</p></a>' for x in sorted(EXPLAINERS, key=lambda x: x["updated"], reverse=True))
    (OUT / "explainers.html").write_text(shell("Explainers · The Bay View Bulletin",
        f'<h1 class="pagehead">Explainers</h1><p class="pagedek">How things work in Bay View and at City Hall, in plain language: the rules, who decides and how to weigh in. Kept up to date as things change.</p>'
        + (f'<div class="list">{xl}</div>' if xl else '<p class="pagedek">The first explainer is on its way.</p>'), d, "", None, "/explainers.html"))
    # weekend guide: this weekend's events by day, with the editor's picks when the day file has a "weekend" field
    today_ = dt.date.fromisoformat(d["date"])
    wk_ev = [ev for ev in d["events"] if "weekend" in ev_when_tags(ev_date(ev, today_), today_)]
    # Dec. 16, 2026 (persona pass 2): list the weekend by day, then start time, so Saturday morning comes before Saturday night.
    wk_ev.sort(key=lambda ev: (ev_date(ev, today_), ev_start(ev, ev_date(ev, today_))))
    wk_meta = next((x.get("weekend") for x in reversed(issues) if x.get("weekend") and (today_ - dt.date.fromisoformat(x["date"])).days <= 3), None) or {}
    _wend = lambda ev: f' data-end="{ev_end_min(ev)}"' if ev_date(ev, today_) == today_ and ev_end_min(ev) else ""
    picks_html = ""
    for pk in wk_meta.get("picks", []):
        ev = next((v for v in wk_ev if v["title"].lower() == pk.get("title", "").lower()), None)
        if not ev:
            continue
        picks_html += (f'<a class="pick"{_wend(ev)} href="{e(ev.get("link") or "/events.html")}">{ev_thumb(ev, today_)}<div><span class="t">{e(ev["day"].replace("Today, ", ""))} · {e(ev["when"])}</span>'
                       f'<h3>{e(ev["title"])}</h3><p><b>{e(ev["where"].split(" · ")[0].rstrip("."))}.</b> {e(pk.get("why") or ev.get("desc", ""))}{(" " + e(ev_price(ev)).rstrip(".") + ".") if ev_price(ev) and ev.get("price") else ""}</p></div></a>')
    by_day, cur_ = [], None
    for ev in wk_ev:
        if ev["day"] != cur_:
            cur_ = ev["day"]; by_day.append(f'<div class="cal-day">{e(cur_)}</div>')
        by_day.append(f'<div class="ev" data-kind="{e(ev["kind"])}"{_wend(ev)}>{ev_thumb(ev, today_)}<span class="t">{e(ev["when"])}</span><div><a href="{e(ev.get("link") or "#")}" class="n">{e(ev["title"])}</a>{(" <span class=" + chr(34) + "kid" + chr(34) + ">" + e(ev_kids(ev)) + "</span>") if ev_kids(ev) else ""}{NEARBY if ev.get("nearby") else ""}<div class="w">{e(ev["where"])}</div>{("<div class=" + chr(34) + "d" + chr(34) + ">" + e(ev["desc"]) + "</div>") if ev.get("desc") else ""}{ev_price_html(ev)}{ev_credit(ev)}</div><span class="pill">{e(ev["kind"])}</span></div>')
    # Dec. 16, 2026 (persona audit): a "With kids" row of weekend listings that say they take kids or all ages.
    _wk_kids = [ev for ev in wk_ev if ev_kids(ev)]
    # Dec. 16, 2026 (persona pass 7): keep the row in day-and-time order; each pick already shows its own label.
    # Jan. 1, 2027 (January audit item 3): a day's Bay View listings come before the short drives, and up to 12 show.
    # An outing open both days is one pick with both days' hours.
    _merged = {}
    for ev in _wk_kids:
        k_ = ev["title"] if ev.get("nearby") and ev_date(ev, today_) > today_ else id(ev)
        if k_ in _merged:
            _merged[k_]["_more"] += f' · {ev["day"]} · {ev["when"]}'
        else:
            _merged[k_] = dict(ev, _more="")
    _wk_kids = list(_merged.values())
    _wk_kids.sort(key=lambda ev: (ev_date(ev, today_), ev_kids(ev) != "Kids OK", not ev_free(ev), ev_start(ev, ev_date(ev, today_))))
    kids_html = ("".join(f'<a class="pick{" noimg" if ev.get("nearby") and not ev.get("image") else ""}" href="{e(ev.get("link") or "/events.html")}"{_wend(ev)}>{"" if ev.get("nearby") and not ev.get("image") else ev_thumb(ev, today_)}<div><span class="t">{e(ev["day"].replace("Today, ", ""))} · {e(ev["when"])}{e(ev["_more"])} <span class="kid">{e(ev_kids(ev))}</span>{NEARBY if ev.get("nearby") else ""}</span>'
                         f'<h3>{e(ev["title"])}</h3><p><b>{e(ev["where"].split(" · ")[0].rstrip("."))}.</b> {e(ev.get("desc", ""))}{(" " + e(ev_price(ev)).rstrip(".") + ".") if ev_price(ev) else ""}</p></div></a>' for ev in _wk_kids[:12]))
    # Dec. 16, 2026 (persona pass 3): when a kids guide is in season (or starts within two weeks), the "With kids" row links it
    # and names the guide items dated this weekend, since the guide often has the better family picks.
    _sat = today_ + dt.timedelta(days=(5 - today_.weekday()) % 7)
    _wkg = next((g for g in GUIDES if g.get("status") != "planned" and g.get("season") and re.search(r"kids|family", g["slug"])
                 and g["season"]["start"] <= (today_ + dt.timedelta(days=14)).isoformat() and g["season"]["end"] >= today_.isoformat()), None)
    kids_tease = ""
    if _wkg:
        _pat = re.compile(r"\b(?:Dec|Jan|Feb|Mar|Apr|May|June|July|Aug|Sept|Oct|Nov)\.? (?:%d|%d)\b" % (_sat.day, (_sat + dt.timedelta(days=1)).day))
        # Dec. 16, 2026 (persona pass 10): the teaser gives each pick's day and time when they're short, and skips the
        # free item already named above it.
        _gn = [it["name"] + (f' ({it["tease_when"]})' if it.get("tease_when") and it.get("tease_until", "") >= today_.isoformat() else f' ({it["when"]})' if len(it.get("when", "")) <= 32 else "") for sec in _wkg["sections"] for it in sec["items"] if _pat.search(it.get("when", "")) and not it.get("until", "9999") < today_.isoformat() and it.get("tease", True) and not it.get("free")]
        # Dec. 16, 2026 (persona pass 9): the free guide item the home kids line names (the free swim) shows here too.
        _fri_ = (_sat - dt.timedelta(days=1)).isoformat()
        _gf = [it for sec in _wkg["sections"] for it in sec["items"] if it.get("free") and it.get("until", "") >= max(_fri_, today_.isoformat())]
        _gfree_html = "".join(f'<p class="pagedek" style="margin:12px 0 0"><b>Free, and not an Events listing:</b> {e(it["name"])}, {e(it["when"])}{("" if not it.get("where") or it["where"] in it["name"] else ", " + e(it["where"]))}{"" if it["when"].endswith(".") else "."} <a href="/guide/{_wkg["slug"]}.html" style="color:var(--lake)">Details in the guide →</a></p>' for it in _gf[:2])
        kids_tease = _gfree_html + (f'<a class="guidetease" href="/guide/{_wkg["slug"]}.html"><span class="k">Guide</span><b>{e(_wkg["title"])}</b>'
                      f'<span class="go">{("This weekend: " + e("; ".join(_gn[:3])) + " and more") if _gn else e(_wkg.get("tease") or "Open the guide")} →</span></a>')
    label = "This weekend in Bay View" if today_.weekday() >= 4 else "Coming up this weekend in Bay View"
    wbody = (f'<h1 class="pagehead">{label}</h1><p class="pagedek">{e(wk_meta.get("intro") or "Every show, market, class and gathering in Bay View from Friday through Sunday, in one place.")}</p>'
             + (f'<h2 class="kicker" style="margin:18px 0 0">Our picks</h2><div class="picks">{picks_html}</div>' if picks_html else "")
             + (f'<h2 class="kicker" id="kids" style="margin:22px 0 0;scroll-margin-top:90px">With kids</h2><p class="pagedek" style="margin:4px 0 0">Listings that say they&rsquo;re for kids and families, daytime listings open to all ages, and a few outings a short drive away. <a href="/events.html#kids" style="color:var(--lake)">Every upcoming listing that takes kids →</a></p><div class="picks">{kids_html}</div>{kids_tease}' if kids_html else kids_tease)
             + (f'<h2 class="kicker" style="margin:26px 0 0">Everything this weekend ({len(wk_ev)})</h2>' + "".join(by_day) if wk_ev else '<p class="pagedek">No weekend events listed yet.</p>')
             + '<p class="pagedek" style="margin-top:18px"><a href="/events.html" style="color:var(--lake)">All upcoming events →</a> · <a href="webcal://bayviewbulletin.com/events.ics" style="color:var(--lake)">Subscribe to the calendar</a></p>'
             # listings that are over drop out of the picks and fade in the list, in the reader's browser, on the edition's own date
             + '<script>(function(){try{var T=' + json.dumps(d["date"]) + ',f=new Intl.DateTimeFormat("en-CA",{timeZone:"America/Chicago",year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",hourCycle:"h23"}).formatToParts(new Date()),o={};f.forEach(function(x){o[x.type]=x.value});if(o.year+"-"+o.month+"-"+o.day!==T)return;var m=+o.hour*60+(+o.minute);[].slice.call(document.querySelectorAll(".pick[data-end],.ev[data-end]")).forEach(function(c){if(+c.dataset.end<=m){if(c.classList.contains("pick"))c.style.display="none";else c.classList.add("over")}})}catch(e){}})();</script>')
    (OUT / "weekend.html").write_text(shell(label + " · The Bay View Bulletin", wbody, d, "Events", {"title": label, "desc": wk_meta.get("intro") or "Every Bay View event this weekend, Friday through Sunday."}, "/weekend.html"))
    # Ask the Bulletin
    asked = [x for x in reversed(ALL_STORIES) if x.get("ask")]
    abody = (f'<h1 class="pagehead">Ask the Bulletin</h1><div class="askbox"><p>Wondering what&rsquo;s going up on that empty lot, why your street got new signs, or when a shop is opening? Ask us. We&rsquo;ll look into the questions that matter to the most neighbors and publish what we find here.</p>'
             f'<a class="btn" href="{ASK}">Ask a question</a></div>'
             + ('<h2 class="kicker" style="margin:20px 0 0">Questions we&rsquo;ve answered</h2><div class="list">' + "".join(f'<a href="{x["url"]}"><span class="kicker">{e(x["display_date"])}</span><h3>{e(x["title"])}</h3><p>{e(dek(x))}</p></a>' for x in asked) + "</div>" if asked
                else '<p class="pagedek">Answers will appear here. We don&rsquo;t publish your name or email.</p>'))
    (OUT / "ask.html").write_text(shell("Ask the Bulletin · The Bay View Bulletin", abody, d, "", {"title": "Ask the Bulletin", "desc": "Send The Bay View Bulletin your question about Bay View. We look into it and publish the answer."}, "/ask.html"))
    # Nov. 17: every page gets its own canonical URL and og:url, and section pages get their own link-preview image.
    og_for = {"/events.html": "events", "/weekend.html": "events", "/explainers.html": "city", "/buzz.html": "buzz", "/spotlight.html": "spotlight", "/history.html": "history", "/section/food.html": "food",
              "/section/food-drink.html": "food", "/section/fish-fry.html": "food", "/section/city.html": "city", "/section/city-hall.html": "city",
              "/section/streets.html": "city", "/section/safety.html": "safety", "/schools.html": "schools", "/section/schools.html": "schools",
              "/directory.html": "directory", "/section/business-spotlight.html": "spotlight", "/openings.html": "food", "/guides.html": "events", "/real-estate.html": "city"}
    for f in OUT.rglob("*.html"):
        rel = "/" + str(f.relative_to(OUT))
        if rel.endswith("/index.html"):
            rel = rel[:-len("index.html")]
        h = f.read_text()
        if 'rel="canonical"' not in h or "http-equiv=\"refresh\"" in h:
            continue
        if rel == "/404.html":
            h = re.sub(r'<link rel="canonical" href="[^"]*">', '<meta name="robots" content="noindex">', h, count=1)
        else:
            h = re.sub(r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{SITE}{rel}">', h, count=1)
            h = re.sub(r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{SITE}{rel}">', h, count=1)
        ogk = og_for.get(rel) or ("buzz" if rel.startswith("/buzz/") else None)
        if ogk:
            h = h.replace(f'<meta property="og:image" content="{SITE}/og-default.png">', f'<meta property="og:image" content="{SITE}/og/{ogk}.png">', 1)
        f.write_text(h)
    (OUT / "site.webmanifest").write_text(json.dumps({"name": "The Bay View Bulletin", "short_name": "Bulletin", "description": "Bay View's morning paper",
        "start_url": "/", "display": "browser", "background_color": "#FFFFFF", "theme_color": "#1F4E79",
        "icons": [{"src": "/mark-192.png", "sizes": "192x192", "type": "image/png"}, {"src": "/mark-512.png", "sizes": "512x512", "type": "image/png"}]}, indent=1))
    # Nov. 17: phone-sized copies of every photo (640 px) and srcset on <img> tags, so phones download far less.
    sm = OUT / "photos" / "sm"
    sm.mkdir(exist_ok=True)
    from PIL import Image as _Img
    have_sm = {}
    # Dec. 3, 2026 (Ben): a 360 px tier in photos/th/ for 64-128 px thumbnails (event rows, lists, galleries; 3x phones).
    th = OUT / "photos" / "th"
    th.mkdir(exist_ok=True)
    have_th = {}
    def _small(f):
        try:
            im = _Img.open(f)
            w0 = im.width
            if w0 > 480:
                im.convert("RGB").resize((360, round(im.height * 360 / w0)), _Img.LANCZOS).save(th / f.name, "JPEG", quality=72, optimize=True, progressive=True)
                have_th[f.name] = w0
            if w0 <= 700:
                return
            im = im.convert("RGB").resize((640, round(im.height * 640 / im.width)), _Img.LANCZOS)
            im.save(sm / f.name, "JPEG", quality=74, optimize=True, progressive=True)
            have_sm[f.name] = w0
        except Exception:
            pass
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(4) as _pool:  # Jan. 1, 2027: same files, about three times faster
        list(_pool.map(_small, sorted((OUT / "photos").glob("*.jpg"))))
    def _srcset(m):
        tag, name = m.group(0), m.group(1)
        if "srcset=" in tag or (name not in have_sm and name not in have_th):
            return tag
        parts = ([f"/photos/th/{name} 360w"] if name in have_th else []) + ([f"/photos/sm/{name} 640w"] if name in have_sm else []) + [f"/photos/{name} {have_sm.get(name) or have_th[name]}w"]
        if "sizes=" in tag:  # Dec. 2 audit: thumbnails say how small they are, so phones fetch a small copy
            return tag[:-1] + f' srcset="{", ".join(parts)}">'
        if name not in have_sm:  # 480-700 px photos shown large: the original is already small enough
            return tag
        return tag[:-1] + f' srcset="{", ".join(parts)}" sizes="(max-width: 700px) 100vw, 700px">'
    for f in OUT.rglob("*.html"):
        h = f.read_text()
        h2 = re.sub(r'<img\b[^>]*?src="/photos/([^"/]+\.jpg)"[^>]*>', _srcset, h)
        if h2 != h:
            f.write_text(h2)
    # site basics (Nov. 17): 404 page, RSS feed, sitemap, robots.txt
    nf = (f'<h1 class="pagehead">Page not found</h1><p class="pagedek">That page isn&rsquo;t here. It may have moved, or the link may be mistyped.</p>'
          '<form action="/search.html" style="margin:18px 0"><input name="q" type="search" placeholder="Search the Bulletin" style="width:100%;max-width:520px;font:400 18px var(--sans);padding:10px 12px;border:2px solid var(--ink);border-radius:4px;background:var(--paper);color:var(--ink)"></form>'
          '<p><a class="btn" href="/">Today&rsquo;s front page</a></p><p class="pagedek" style="margin-top:14px"><a href="/events.html" style="color:var(--lake)">Events</a> · <a href="/buzz.html" style="color:var(--lake)">Buzz</a> · <a href="/spotlight.html" style="color:var(--lake)">Spotlight</a> · <a href="/archive.html" style="color:var(--lake)">Archive</a></p>')
    (OUT / "404.html").write_text(re.sub(r'<link rel="canonical" href="[^"]*">', '<meta name="robots" content="noindex">', shell("Page not found · The Bay View Bulletin", nf, d, ""), count=1))
    from email.utils import format_datetime
    def rfc(dstr):
        return format_datetime(dt.datetime.fromisoformat(dstr + "T06:00:00" + ctoff(dstr)))
    feed_items = sorted(ALL_STORIES, key=lambda x: x["issue_date"], reverse=True)[:60]
    hist_feed = [dict(x, _hist=True) for x in ALL_HISTORY]
    rows_xml = []
    for x in feed_items:
        img = (x.get("image") or {}).get("src")
        rows_xml.append(f'<item><title>{e(x["title"])}</title><link>{SITE}{e(x["url"])}</link><guid isPermaLink="true">{SITE}{e(x["url"])}</guid>'
                        f'<pubDate>{rfc(x["issue_date"])}</pubDate><category>{e(x["section"])}</category><description>{e(dek(x))}</description>'
                        + (f'<enclosure url="{e(abs_url(img))}" type="image/jpeg" length="0"/>' if img else "") + '</item>')
    for x in hist_feed[-14:]:
        if x.get("url") and x.get("issue_date"):
            rows_xml.append(f'<item><title>History: {e(x["title"])}</title><link>{SITE}{e(x["url"])}</link><guid isPermaLink="true">{SITE}{e(x["url"])}</guid><pubDate>{rfc(x["issue_date"])}</pubDate><category>History</category><description>{e(x.get("text", ""))}</description></item>')
    feed = ('<?xml version="1.0" encoding="UTF-8"?><rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel><title>The Bay View Bulletin</title>'
            f'<link>{SITE}/</link><description>Bay View&apos;s morning paper: daily news for Milwaukee&apos;s Bay View neighborhood.</description><language>en-us</language>'
            f'<atom:link href="{SITE}/feed.xml" rel="self" type="application/rss+xml"/><lastBuildDate>{rfc(d["date"])}</lastBuildDate>' + "".join(rows_xml) + '</channel></rss>')
    (OUT / "feed.xml").write_text(feed)
    # Dec. 16, 2026 (persona audit): the site's RSS links go to /rss.html, a plain page that explains feeds, instead of
    # raw XML. (An XSLT-styled feed.xml was tried first; current Chrome no longer supports XSLT.)
    rss_body = ('<article class="story"><h1>Follow the Bulletin in a feed reader</h1><div class="body">'
                '<p>A news feed lets a feed reader app show every new Bulletin story as it&#8217;s published, with no account and no algorithm.</p>'
                '<p>To follow the Bulletin this way, copy this address into a feed reader such as Feedly, Inoreader or NetNewsWire:</p>'
                '<p><b>https://bayviewbulletin.com/feed.xml</b></p>'
                '<p>Most readers also find the feed if you just paste in bayviewbulletin.com. Clicking the feed address in a browser shows raw code; '
                'that&#8217;s normal, and it&#8217;s meant for the reader app.</p>'
                '<p>Other ways to get the Bulletin every morning are on the <a href="/about.html#home-screen">About page</a>.</p></div>'
                '<p class="pagedek" style="margin-top:18px"><a href="/" style="color:var(--lake)">Today&#8217;s front page →</a></p></article>')
    (OUT / "rss.html").write_text(shell("RSS feed · The Bay View Bulletin", rss_body, d, "", {"desc": "How to follow The Bay View Bulletin in a feed reader app."}, "/rss.html"))
    urls = []
    for f in sorted(OUT.rglob("*.html")):
        rel = "/" + str(f.relative_to(OUT)).replace("index.html", "")
        if rel in ("/404.html", "/map.html", "/milwaukee.html") or "http-equiv=\"refresh\"" in f.read_text()[:600]:
            continue
        _m = re.search(r"(\d{4}-\d\d-\d\d)", rel)  # Dec. 2 audit: lastmod for every URL
        # Dec. 3 (Ben): pages that rarely change keep their own last-change date instead of "today"
        _lm = _m.group(1) if _m else STATIC_LASTMOD.get(rel, d["date"])
        urls.append(f"<url><loc>{SITE}{e(rel)}</loc><lastmod>{_lm}</lastmod></url>")
    (OUT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(urls) + "</urlset>")
    # Dec. 7, 2026: no Disallow lines. Blocking the two retired redirect pages (map.html, milwaukee.html) made
    # Search Console report "Blocked by robots.txt"; they carry noindex instead, which Google can only see if
    # it may crawl them.
    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n")
    print("built", OUT, len(issues), "issue(s)")


if __name__ == "__main__":
    build()

