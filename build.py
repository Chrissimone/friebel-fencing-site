#!/usr/bin/env python3
"""Builds the Friebel Fencing site into ./site from the files in ./content.
The owner edits content/*.json and photos/ through Pages CMS (see .pages.yml).
Vercel runs `python3 build.py` on every change and serves ./site.
Run it locally the same way to preview: python3 build.py, then open site/index.html."""
import json, os, re, shutil, html, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "site")
E = html.escape
DOMAIN = "https://www.friebelfencing.com"

def load(name):
    with open(os.path.join(HERE, "content", name + ".json"), encoding="utf-8") as f:
        return _clean(json.load(f))

def _clean(v):
    """Editors can leave fields empty (null). Treat those as blank text so the build never breaks."""
    if v is None: return ""
    if isinstance(v, dict): return {k: _clean(x) for k, x in v.items()}
    if isinstance(v, list): return [_clean(x) for x in v if x is not None]
    return v

def slug(s): return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
def paras(s): return [p.strip() for p in re.split(r"\n\s*\n", s or "") if p.strip()]
def num(v):
    try: return int(float(v or 0))
    except (TypeError, ValueError): return 0

_b = load("business")
_digits = re.sub(r"\D", "", _b.get("phone", ""))
if len(_digits) == 10: _digits = "1" + _digits
BIZ = {"name": _b.get("name") or "Friebel Fencing", "domain": DOMAIN, "phone": _b.get("phone", ""), "phone_raw": "+" + _digits,
       "email": _b.get("email", ""), "hours": _b.get("hours", ""), "form_action": (_b.get("quote_form_endpoint") or "").strip(),
       "form_key": (_b.get("quote_form_key") or "").strip(), "footer_blurb": _b.get("footer_blurb", ""),
       "licensed": _b.get("show_licensed_insured", True)}

# Web3Forms needs both the address and the key; until the key is pasted in, the form shows a "not hooked up" note instead of failing.
if "web3forms" in BIZ["form_action"] and not BIZ["form_key"]: BIZ["form_action"] = ""

_f = load("fences")
PRICE_NOTE = _f.get("price_note", "")
TYPES, SPEC = [], {}
for t in _f.get("fences", []):
    if not t.get("name"): continue
    short = t.get("short") or t["name"]
    tid = t.get("id") or slug(short)
    TYPES.append(dict(id=tid, name=t["name"], short=short, lo=num(t.get("price_low")), hi=num(t.get("price_high")),
                      blurb=t.get("blurb", ""), best=t.get("good_for", ""), points=[p for p in t.get("points", []) if p],
                      photo=t.get("photo", "")))
    SPEC[tid] = (t.get("heights", ""), t.get("lasts", ""), t.get("upkeep", ""))

COUNTIES, CITY_NOTES, CITY_PHOTOS = [], {}, {}
for c in load("areas").get("counties", []):
    towns = []
    for t in c.get("towns", []):
        n = (t.get("name") or "").strip()
        if not n: continue
        towns.append(n)
        if (t.get("page_text") or "").strip(): CITY_NOTES[n] = t["page_text"].strip()
        if t.get("photo"): CITY_PHOTOS[n] = t["photo"]
    if c.get("county"): COUNTIES.append((c["county"], towns))
CITY_PAGES = list(CITY_NOTES)
def county_of(city):
    for c, towns in COUNTIES:
        if city in towns: return c, towns
    return None, []

FAQ = [(q["question"], q["answer"]) for q in load("faq").get("questions", []) if q.get("question") and q.get("answer")]
WORK = load("work")
ABOUT = load("about")

def photo_path(p):
    """Pages CMS saves '/photos/x.jpg'; pages live at the site root, so a relative path works both live and locally."""
    if not p: return None
    p = p.strip().lstrip("/")
    return p if os.path.exists(os.path.join(HERE, p)) else None

def img(path, alt):
    p = photo_path(path)
    return f'<figure class="photo"><img src="{p}" alt="{E(alt)}" loading="lazy"></figure>' if p else ""

def r100(n): return int(round(n / 100.0) * 100)
def typical(t):
    if not t["hi"]: return "Priced per visit"
    return f'${r100(150*t["lo"]+350):,} to ${r100(150*t["hi"]+700):,}'
def per_ft(t): return f'${t["lo"]} to ${t["hi"]}' if t["hi"] else "Quoted on site"

# ---- service area map ------------------------------------------------------------
GRID = [("Boone", 0, 0), ("Hamilton", 1, 0), ("Madison", 2, 0), ("Hendricks", 0, 1), ("Marion", 1, 1), ("Hancock", 2, 1),
        ("Morgan", 0, 2), ("Johnson", 1, 2), ("Shelby", 2, 2)]
TOWNS = {"Carmel": (1.24, .76), "Fishers": (1.6, .7), "Noblesville": (1.38, .36), "Westfield": (1.2, .52), "Zionsville": (.5, .8),
         "Lebanon": (.4, .42), "Brownsburg": (.4, 1.24), "Avon": (.5, 1.52), "Plainfield": (.4, 1.8), "Greenwood": (1.34, 2.22),
         "Franklin": (1.34, 2.62), "Greenfield": (2.3, 1.56), "Mooresville": (.4, 2.3), "Martinsville": (.42, 2.66), "Shelbyville": (2.3, 2.56)}

def county_map(hl=None, caption=None):
    S, P = 180, 6
    o = [f'<svg viewBox="0 0 {3*S+2*P} {3*S+2*P}" role="img" aria-label="Map of the nine counties around Indianapolis; eight are in the Friebel Fencing service area">',
         '<style>.tn{font-size:14px;fill:currentColor}.cn{font-size:19px;font-weight:700}@media(max-width:600px){.tn{display:none}.cn{font-size:24px}}</style>']
    for name, cx, cy in GRID:
        x, y = P + cx * S, P + cy * S
        served = name != "Madison"
        on = hl is None or hl == name + " County"
        fill = "var(--red)" if served else "transparent"
        o.append(f'<rect x="{x}" y="{y}" width="{S}" height="{S}" fill="{fill}" fill-opacity="{".9" if hl and on and served else (".13" if served else "0")}" stroke="currentColor" stroke-width="1.5"/>')
        col = "#fff" if hl and on and served else "currentColor"
        o.append(f'<text class="cn" x="{x+14}" y="{y+30}" fill="{col}" opacity="{1 if served else .45}">{name}</text>')
        if not served: o.append(f'<text class="tn" x="{x+14}" y="{y+52}" opacity=".45">Not served</text>')
    c = P + 1.5 * S
    o.append(f'<ellipse cx="{c}" cy="{c+12}" rx="64" ry="62" fill="none" stroke="currentColor" stroke-width="3.5"/>')
    o.append(f'<text class="tn" x="{c}" y="{c+17}" text-anchor="middle" font-weight="700">Indianapolis</text><text class="tn" x="{c+46}" y="{c-52}" opacity=".7">I-465</text>')
    for t, (tx, ty) in TOWNS.items():
        x, y = P + tx * S, P + ty * S
        o.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="4" fill="currentColor"/><text class="tn" x="{x+8:.0f}" y="{y+5:.0f}">{t}</text>')
    o.append("</svg>")
    cap = caption or "Where we work: Marion County and the seven counties that border it to the north, west, south and east, plus Shelby."
    return f'<figure class="map">{"".join(o)}<figcaption>{cap}</figcaption></figure>'

# ---- shared pieces ---------------------------------------------------------------
GALLERY = [g for g in WORK.get("gallery", []) if photo_path(g.get("photo"))]
PAIRS = [p for p in WORK.get("before_after", []) if photo_path(p.get("before")) and photo_path(p.get("after"))]
HAS_GALLERY = bool(GALLERY or PAIRS)
NAV = [("services.html", "Fences and prices"), ("service-areas.html", "Where we work")] + ([("gallery.html", "Our work")] if HAS_GALLERY else []) + \
      [("about.html", "About"), ("faq.html", "Questions"), ("contact.html", "Contact")]
TEL = f'<a href="tel:{BIZ["phone_raw"]}">{BIZ["phone"]}</a>'

def page(fname, title, desc, body, schema=None):
    nav = "".join(f'<a href="{h}"{" aria-current=page" if h == fname else ""}>{t}</a>' for h, t in NAV)
    ld_json = json.dumps(schema).replace("</", "<\\/")  # kept out of the f-string so Python before 3.12 can run this
    ld = f'<script type="application/ld+json">{ld_json}</script>' if schema else ""
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title>
<meta name="claude:search" content="Website for Friebel Fencing, a fence installation company in Indianapolis and the surrounding Indiana counties. Visitors read fence prices in a rate table, see the service-area county map, and request a free estimate. Plain black-and-white contractor design with a red phone bar, like a printed rate sheet.">
<meta name="description" content="{E(desc)}">
<link rel="canonical" href="{BIZ['domain']}/{'' if fname == 'index.html' else fname}">
<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}"><meta property="og:type" content="website">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,700..800&family=Public+Sans:wght@400;500;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="style.css">{ld}
</head><body>
<div class="util"><div class="wrap"><span>Fence installation in Indianapolis and 7 surrounding counties</span><span>Call or text {TEL}</span></div></div>
<header class="top" id="top"><div class="wrap">
<a class="logo" href="index.html"><img src="logo.png" alt="Friebel Fencing LLC" width="104" height="71"></a>
<nav class="nav" id="nav" aria-label="Main">{nav}</nav>
<a class="btn" href="quote.html">Free estimate</a>
<button class="btn out menu" aria-expanded="false" aria-controls="nav" onclick="const t=document.getElementById('top');t.classList.toggle('open');this.setAttribute('aria-expanded',t.classList.contains('open'))">Menu</button>
</div></header>
<main>{body}</main>
<footer><div class="wrap"><div class="cols">
<div><img src="logo.png" alt="Friebel Fencing LLC" width="150" height="102" style="border-radius:4px"><p class="small soft" style="margin-top:8px">{E(BIZ['footer_blurb'])}</p>
<p class="small">{TEL}<br>{E(BIZ['email'])}{'<br>' + E(BIZ['hours']) if BIZ['hours'] else ''}</p></div>
<div><h4>Fences</h4><ul>{"".join(f'<li><a href="services.html#{t["id"]}">{E(t["short"])}</a></li>' for t in TYPES)}</ul></div>
<div><h4>Towns</h4><ul>{"".join(f'<li><a href="fence-company-{slug(c)}-in.html">{E(c)}</a></li>' for c in CITY_PAGES[:8])}</ul></div>
<div><h4>Company</h4><ul>{"".join(f'<li><a href="{h}">{t}</a></li>' for h, t in NAV[2:])}<li><a href="quote.html">Free estimate</a></li></ul></div>
</div><div class="legal"><span>&copy; {datetime.date.today().year} Friebel Fencing, LLC, Indianapolis, Indiana</span>{'<span>Licensed and insured</span>' if BIZ['licensed'] else ''}</div></div></footer>
</body></html>"""

def schema_biz(area=None):
    areas = area or [t for _, ts in COUNTIES for t in ts]
    return {"@context": "https://schema.org", "@type": "HomeAndConstructionBusiness", "name": BIZ["name"], "url": BIZ["domain"],
            "telephone": BIZ["phone"], "email": BIZ["email"], "priceRange": "$$",
            "address": {"@type": "PostalAddress", "addressLocality": "Indianapolis", "addressRegion": "IN", "addressCountry": "US"},
            "areaServed": [{"@type": "City", "name": a + ", IN"} for a in areas],
            "makesOffer": [{"@type": "Offer", "itemOffered": {"@type": "Service", "name": t["name"]}} for t in TYPES]}

def rate_table():
    rows = "".join(f'<tr><td><a href="services.html#{t["id"]}">{E(t["short"])}</a></td><td class="n" data-l="Per foot">{per_ft(t)}</td><td class="n" data-l="150 ft, 1 gate">{typical(t)}</td><td data-l="Lasts">{E(SPEC[t["id"]][1] or "Depends on the fence")}</td><td data-l="Upkeep">{E(SPEC[t["id"]][2] or "None")}</td></tr>' for t in TYPES)
    return f"""<div class="scroll"><table class="stack"><thead><tr><th>Fence</th><th class="n">Per foot, installed</th><th class="n">150 ft with 1 gate</th><th>How long it lasts</th><th>Upkeep</th></tr></thead><tbody>{rows}</tbody></table></div>
<p class="small soft" style="margin-top:14px">{E(PRICE_NOTE)}</p>"""

def callbox(label="Call or text for a free estimate"):
    return f"""<div class="callbox"><span class="small">{label}</span><a class="num" href="tel:{BIZ['phone_raw']}">{BIZ['phone']}</a>
<p class="small soft" style="margin:0">We come out, measure, and leave you a written price.</p></div>"""

HOW = '<div class="how">' + "".join(f'<p><b>{E(x.get("title", ""))}</b> {E(x.get("text", ""))}</p>' for x in ABOUT.get("steps", [])) + "</div>"
PROMISES = "".join(f'<p><b>{E(x.get("title", ""))}</b> {E(x.get("text", ""))}</p>' for x in ABOUT.get("promises", []))

def _note():
    ps = paras(ABOUT.get("owner_note", ""))
    inner = "".join(f'<p{" style=margin:0" if i == len(ps) - 1 else ""}>{E(x)}</p>' for i, x in enumerate(ps))
    return f'<div class="note">{inner}<div class="sig">{E(ABOUT.get("owner_signature", ""))}</div></div>'
NOTE = _note()

def areas():
    out = []
    for c, towns in COUNTIES:
        li = ", ".join(f'<a href="fence-company-{slug(x)}-in.html">{E(x)}</a>' if x in CITY_NOTES else E(x) for x in towns)
        out.append(f'<div class="county"><h3>{E(c)}</h3><p>{li}</p></div>')
    return '<div class="areas">' + "".join(out) + "</div>"

def faq_html(n=None):
    return "".join(f"<details><summary>{E(q)}</summary><p>{E(a)}</p></details>" for q, a in (FAQ if n is None else FAQ[:n]))

def close(q="Want a price on your fence?"):
    return f"""<section class="close"><div class="wrap"><h2>{q}</h2><div><a class="num" href="tel:{BIZ['phone_raw']}">{BIZ['phone']}</a><p>Call or text, or <a href="quote.html" style="color:inherit">request an estimate online</a>.</p></div></div></section>"""

def crumbs(*parts):
    return '<p class="crumbs"><a href="index.html">Home</a> / ' + " / ".join(f'<a href="{h}">{t}</a>' if h else t for t, h in parts) + "</p>"

def before_after():
    out = []
    for p in PAIRS:
        t = p.get("title", "")
        out.append(f'''<div class="ba"><div class="pair"><figure><img src="{photo_path(p['before'])}" alt="{E(t)}, before" loading="lazy"><figcaption>Before</figcaption></figure><figure><img src="{photo_path(p['after'])}" alt="{E(t)}, after" loading="lazy"><figcaption>After</figcaption></figure></div><h3>{E(t)}</h3><p class="soft">{E(p.get("text", ""))}</p></div>''')
    return "".join(out)

# ---- pages ----------------------------------------------------------------------------------
def home():
    hero_right = img(WORK.get("home_photo"), "A finished Friebel Fencing project") or county_map()
    body = f"""<section class="hero"><div class="wrap">
<h1>Fence installation around <em>Indianapolis</em></h1>
<div class="split"><div><p class="lede">{E(ABOUT.get("home_intro", ""))}</p>
{callbox()}<div class="actions"><a class="btn" href="quote.html">Request an estimate online</a><a class="btn out" href="#prices">See prices</a></div></div>
<div>{hero_right}</div></div></div></section>
{('<section class="ruled"><div class="wrap"><div class="split" style="align-items:end;margin-bottom:28px"><h2 style="margin:0">Recent work, before and after</h2><p class="soft" style="margin:0">' + E(WORK.get("home_work_note", "")) + ' <a href="gallery.html">See more of our work</a></p></div><div class="bas">' + before_after() + '</div></div></section>') if PAIRS else ''}
<section class="ruled" id="prices"><div class="wrap"><div class="split" style="align-items:end;margin-bottom:28px"><h2 style="margin:0">What a fence costs here</h2>
<p class="soft" style="margin:0">A 150-foot backyard with one walk gate is one of the most common jobs we see, so we worked that out for every fence type.</p></div>{rate_table()}</div></section>
<section class="tint"><div class="wrap split flip"><div><h2>How a job goes</h2><p class="soft">Start to finish. Nothing gets dug until you've signed off on the price.</p></div><div style="margin-top:-28px">{HOW}</div></div></section>
<section><div class="wrap split even"><div><h2>Who you're dealing with</h2>{img(WORK.get("about_photo"), "The Friebel Fencing owner and crew")}</div><div>{NOTE}</div></div></section>
<section class="ruled"><div class="wrap"><div class="split" style="align-items:end;margin-bottom:20px"><h2 style="margin:0">Where we work</h2><p class="soft" style="margin:0">Indianapolis and the towns around it. Near the edge? Call anyway.</p></div>{areas()}</div></section>
<section class="tint"><div class="wrap split flip"><div><h2>Questions people ask first</h2><p><a href="faq.html">More questions</a></p></div><div>{faq_html(4)}</div></div></section>
{close()}"""
    return page("index.html", "Friebel Fencing | Fence Installation in Indianapolis, IN", "Fence installation in Indianapolis and surrounding counties: wood, vinyl, aluminum, chain link and farm fence with written, itemized prices. Free estimates.", body, schema_biz())

def services():
    secs = []
    for t in TYPES:
        h, life, keep = SPEC[t["id"]]
        spec = f'<tr><th>Price</th><td>{per_ft(t)}{" per foot installed" if t["hi"] else ""}</td></tr><tr><th>150 ft, 1 gate</th><td>{typical(t)}</td></tr><tr><th>Heights</th><td>{E(h)}</td></tr>'
        if life: spec += f'<tr><th>Lasts</th><td>{E(life)}</td></tr><tr><th>Upkeep</th><td>{E(keep)}</td></tr>'
        secs.append(f"""<div class="type" id="{t['id']}"><div class="split"><div><h2>{E(t['name'])}</h2>{img(t['photo'], t['name'])}<p class="lede">{E(t['blurb'])}</p>{f"<p><b>Good for:</b> {E(t['best'])}</p>" if t['best'] else ""}</div>
<div><table class="spec">{spec}</table><ul>{''.join(f'<li>{E(x)}</li>' for x in t['points'])}</ul><a class="btn" href="quote.html#{t['id']}">Get an estimate</a></div></div></div>""")
    jump = "".join(f'<a href="#{t["id"]}">{E(t["short"])}</a>' for t in TYPES)
    body = f"""<section class="hero" style="padding-bottom:24px"><div class="wrap">{crumbs(("Fences and prices", ""))}<h1>Fences and prices</h1>
<p class="lede">Everything we install, what it costs around Indianapolis, and how long it lasts.</p><div class="jump">{jump}</div></div></section>
<section class="ruled"><div class="wrap">{''.join(secs)}<p class="small soft">{E(PRICE_NOTE)}</p></div></section>{close()}"""
    return page("services.html", "Fence Types and Prices | Friebel Fencing Indianapolis", "Wood, vinyl, aluminum, chain link, farm, pool and commercial fence installed around Indianapolis, with 2026 prices per foot.", body, schema_biz())

def service_areas():
    body = f"""<section class="hero"><div class="wrap">{crumbs(("Where we work", ""))}<div class="split"><div><h1>Where we work</h1>
<p class="lede">We're based in Indianapolis and install fence across Marion County and the seven counties around it. If you're just past the edge, call anyway; we can often make it work.</p>{callbox()}</div><div>{county_map()}</div></div></div></section>
<section class="ruled"><div class="wrap">{areas()}</div></section>{close()}"""
    return page("service-areas.html", "Where We Work | Fence Installation Around Indianapolis", "Friebel Fencing installs fences in Marion, Hamilton, Hendricks, Boone, Johnson, Hancock, Morgan and Shelby counties, including Carmel, Fishers, Greenwood, Avon and Zionsville.", body, schema_biz())

def city(c):
    county, towns = county_of(c)
    near = [t for t in towns if t != c]
    body = f"""<section class="hero"><div class="wrap">{crumbs(("Where we work", "service-areas.html"), (c, ""))}<h1>Fence installation in <em>{c}</em></h1>
<div class="split"><div>{"".join(f'<p class="lede">{E(x)}</p>' for x in paras(CITY_NOTES[c]))}{callbox(f"Free fence estimates in {c}")}<div class="actions"><a class="btn" href="quote.html">Request an estimate online</a></div></div>
<div>{img(CITY_PHOTOS.get(c), f'A fence in {c}') or county_map(county, f"{c} is in {county}, part of our regular service area.")}</div></div></div></section>
<section class="ruled"><div class="wrap"><h2>Fence prices in {c}</h2>{rate_table()}</div></section>
<section class="tint"><div class="wrap split flip"><div><h2>Before your fence goes in</h2></div><div>
<p><b>HOA and permits.</b> Ask whether your HOA has rules on fence height, style or color, and whether {c} requires a permit for your project. We'll look it up for your address and help with the forms.</p>
<p><b>Your property line.</b> Survey pins or a plat survey are the best guide. If you don't have one, we'll recommend a surveyor before we set posts.</p>
<p><b>Buried utilities.</b> We call Indiana 811 before every job so gas, electric and cable lines are marked before we dig.</p>
{f'<p class="soft">We also work in {", ".join(near)} and the rest of {county}.</p>' if near else ''}</div></div></section>
{close(f"Want a price on a fence in {c}?")}"""
    return page(f"fence-company-{slug(c)}-in.html", f"Fence Installation in {c}, IN | Friebel Fencing", f"Fence installation in {c}, Indiana: wood, vinyl, aluminum and chain link with written, itemized prices and free estimates.", body, schema_biz([c]))

def gallery():
    figs = "".join(f'<figure class="photo"><img src="{photo_path(g["photo"])}" alt="{E(g.get("caption") or "Fence installed by Friebel Fencing")}" loading="lazy">{"<figcaption>" + E(g["caption"]) + "</figcaption>" if g.get("caption") else ""}</figure>' for g in GALLERY)
    body = f"""<section class="hero"><div class="wrap">{crumbs(("Our work", ""))}<h1>Our work</h1><p class="lede">Before and after photos from recent jobs. New photos go up as jobs finish.</p></div></section><section class="ruled"><div class="wrap"><div class="bas">{before_after()}</div>{'<h2 style="margin-top:56px">More of our work</h2><div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,340px),1fr));gap:20px">' + figs + '</div>' if figs else ''}</div></section>{close()}"""
    return page("gallery.html", "Our Work | Friebel Fencing Indianapolis", "Fences installed by Friebel Fencing around Indianapolis.", body)

def about():
    body = f"""<section class="hero"><div class="wrap">{crumbs(("About", ""))}<h1>About Friebel Fencing</h1>
<div class="split"><div><p class="lede">{E(ABOUT.get("about_intro", ""))}</p>{NOTE}</div><div>{img(WORK.get("about_photo"), 'The Friebel Fencing owner and crew') or callbox()}</div></div></div></section>
<section class="ruled"><div class="wrap split flip"><div><h2>What you can hold us to</h2></div><div>
{PROMISES}</div></div></section>
<section class="tint"><div class="wrap split flip"><div><h2>How a job goes</h2></div><div style="margin-top:-28px">{HOW}</div></div></section>{close()}"""
    return page("about.html", "About | Friebel Fencing, Indianapolis Fence Contractor", "Friebel Fencing is a small, locally owned Indianapolis fence company: written prices, deep posts, and the owner on every job.", body, schema_biz())

def quote():
    opts = "".join(f'<label><input type="radio" name="type" value="{t["id"]}" data-lo="{t["lo"]}" data-hi="{t["hi"]}"{" checked" if i == 0 else ""}><span>{E(t["short"])}</span></label>' for i, t in enumerate(TYPES))
    counties = "".join(f"<option>{E(c)}</option>" for c, _ in COUNTIES) + "<option>Other</option>"
    body = f"""<section class="hero" style="padding-bottom:28px"><div class="wrap">{crumbs(("Free estimate", ""))}<h1>Request a free estimate</h1>
<p class="lede">Tell us a little about the job. We'll call you back within one business day to set a time to come out and measure. Rather talk now? Call or text {TEL}.</p></div></section>
<section class="ruled" style="padding-top:36px"><div class="wrap split">
<form id="q" action="{E(BIZ['form_action'] or 'NOT_CONNECTED')}" method="POST" novalidate>{f'<input type="hidden" name="access_key" value="{E(BIZ["form_key"])}">' if BIZ['form_key'] else ''}<input type="hidden" name="subject" value="New fence estimate request from the website"><input type="checkbox" name="botcheck" style="display:none" tabindex="-1" autocomplete="off">
<fieldset><legend>What kind of fence?</legend><div class="chips">{opts}</div></fieldset>
<div class="row"><label>About how many feet?<input id="len" name="length_ft" type="number" inputmode="numeric" min="10" max="5000" value="150"></label>
<label>Height<select name="height"><option>4 ft</option><option selected>6 ft</option><option>8 ft</option><option>Not sure</option></select></label></div>
<div class="row"><label>Walk gates<input id="wg" name="walk_gates" type="number" min="0" max="10" value="1"></label><label>Drive gates<input id="dg" name="drive_gates" type="number" min="0" max="10" value="0"></label></div>
<label class="check"><input type="checkbox" name="remove_old" id="rm">There's an old fence to tear out</label>
<div class="row"><label>Name<input name="name" autocomplete="name"></label><label>Phone<input name="phone" type="tel" autocomplete="tel"></label></div>
<div class="row"><label>Email (optional)<input name="email" type="email" autocomplete="email"></label><label>ZIP code of the job<input name="zip" inputmode="numeric" maxlength="5" autocomplete="postal-code"></label></div>
<label>County<select name="county">{counties}</select></label>
<label>Anything we should know? HOA rules, a slope, dogs, a deadline<textarea name="notes"></textarea></label>
<p class="err" id="err" hidden>We need your name, phone number and ZIP code to call you back.</p>
<button class="btn" type="submit" style="width:100%">Send my request</button><div class="ok" id="ok" role="status"></div></form>
<aside class="est" aria-live="polite"><b>Rough price for what you've entered</b><div class="big" id="est">$0</div><p class="soft small" id="estd"></p>
<p class="small soft">This is a ballpark from typical 2026 Indianapolis prices, not a quote. We'll give you an exact written price after we measure.</p></aside></div></section>
<script>{{
const f=document.getElementById('q'),est=document.getElementById('est'),estd=document.getElementById('estd');
const fmt=n=>'$'+(Math.round(n/50)*50).toLocaleString('en-US');
const h=location.hash.slice(1);if(h){{const r=f.querySelector('input[name=type][value="'+CSS.escape(h)+'"]');if(r)r.checked=true}}
function calc(){{const r=f.querySelector('input[name=type]:checked'),L=Math.max(0,+document.getElementById('len').value||0),wg=+document.getElementById('wg').value||0,dg=+document.getElementById('dg').value||0,rm=document.getElementById('rm').checked;
const lo=+r.dataset.lo,hi=+r.dataset.hi;if(!hi){{est.textContent='Priced on site';estd.textContent='Repairs and gate work are priced once we see the damage. Most small repairs take one visit.';return}}
const g=[wg*350+dg*800,wg*700+dg*1800],o=rm?[L*3,L*6]:[0,0],n=wg+dg;
est.textContent=fmt(L*lo+g[0]+o[0])+' to '+fmt(L*hi+g[1]+o[1]);
estd.textContent=L+' ft at $'+lo+' to $'+hi+' a foot'+(n?', '+n+' gate'+(n>1?'s':''):'')+(rm?', and tear-out of the old fence':'')+'.'}}
f.addEventListener('input',calc);f.addEventListener('change',calc);calc();
f.addEventListener('submit',async e=>{{e.preventDefault();const d=new FormData(f),err=document.getElementById('err'),ok=document.getElementById('ok');
if(!d.get('name')||!d.get('phone')||!d.get('zip')){{err.hidden=false;return}}err.hidden=true;ok.style.display='block';
if(f.action.includes('NOT_CONNECTED')){{ok.textContent='Preview only: this form is not hooked up yet, so nothing was sent.';return}}
try{{const r=await fetch(f.action,{{method:'POST',body:d,headers:{{Accept:'application/json'}}}});ok.textContent=r.ok?'Got it. We will call you within one business day.':'That did not go through. Please call {BIZ['phone']}.';if(r.ok)f.reset()}}catch(x){{ok.textContent='That did not go through. Please call {BIZ['phone']}.'}}}});
}}</script>"""
    return page("quote.html", "Free Fence Estimate | Friebel Fencing Indianapolis", "Request a free fence estimate in Indianapolis and the surrounding counties, and see a rough price for wood, vinyl, aluminum or chain link.", body)

def contact():
    body = f"""<section class="hero"><div class="wrap">{crumbs(("Contact", ""))}<h1>Contact</h1>
<div class="split"><div>{callbox("Call or text")}<p class="lede" style="margin-top:28px">Email <b style="overflow-wrap:anywhere">{E(BIZ['email'])}</b>.{(' Hours: ' + E(BIZ['hours']) + '.') if BIZ['hours'] else ''} Send a few photos of the yard or the old fence and we can usually give you a rough idea before we come out.</p>
<div class="actions"><a class="btn" href="quote.html">Request an estimate online</a></div></div><div>{county_map()}</div></div></div></section>"""
    return page("contact.html", "Contact | Friebel Fencing Indianapolis", "Call, text or email Friebel Fencing for fence installation and repair around Indianapolis.", body, schema_biz())

def faq():
    schema = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in FAQ]}
    body = f"""<section class="hero" style="padding-bottom:28px"><div class="wrap">{crumbs(("Questions", ""))}<h1>Questions</h1><p class="lede">What people around Indianapolis ask before they put in a fence.</p></div></section>
<section style="padding-top:0"><div class="wrap" style="max-width:900px">{faq_html()}</div></section>{close()}"""
    return page("faq.html", "Fence Questions | Cost, Permits and Installation in Indianapolis", "Fence cost, permits, property lines, 811 locates and install time around Indianapolis.", body, schema)

def main():
    if os.path.isdir(OUT): shutil.rmtree(OUT)
    os.makedirs(OUT)
    pages = {"index.html": home(), "services.html": services(), "service-areas.html": service_areas(), "about.html": about(),
             "quote.html": quote(), "contact.html": contact(), "faq.html": faq()}
    if HAS_GALLERY: pages["gallery.html"] = gallery()
    for c in CITY_PAGES: pages[f"fence-company-{slug(c)}-in.html"] = city(c)
    for n, h in pages.items(): open(os.path.join(OUT, n), "w").write(h)
    shutil.copy(os.path.join(HERE, "style.css"), OUT); shutil.copy(os.path.join(HERE, "logo.png"), OUT)
    ph = os.path.join(HERE, "photos")
    if os.path.isdir(ph): shutil.copytree(ph, os.path.join(OUT, "photos"))
    open(os.path.join(OUT, "robots.txt"), "w").write(f"User-agent: *\nAllow: /\nSitemap: {BIZ['domain']}/sitemap.xml\n")
    urls = "".join(f"<url><loc>{BIZ['domain']}/{'' if n == 'index.html' else n}</loc></url>" for n in pages)
    open(os.path.join(OUT, "sitemap.xml"), "w").write(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>')
    print(len(pages), "pages built")

if __name__ == "__main__":
    main()
