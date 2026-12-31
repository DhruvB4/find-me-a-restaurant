import html
import json
import os
import re
import urllib.parse
from datetime import date

DOMAIN = "https://findmearestaurant.in"
INPUT_JSON = "pune-restaurants.json"
OUT_DIR = "pune"
MIN_SPOTS_PER_PAGE = 5

INDIAN_CUISINE_KEYWORDS = (
    "indian", "north indian", "south indian", "maharashtrian", "marathi",
    "biryani", "mughlai", "punjabi", "thali", "tandoori", "kebab", "misal",
    "dosa", "idli", "udupi", "konkani", "malvani", "hyderabadi", "awadhi", "chaat",
)

AREA_GUIDES = {
    "Koregaon Park": "Tree-lined lanes in eastern Pune known for courtyard cafes, garden restaurants, and evening dining spots ranging from casual coffee counters to sit-down bistros.",
    "Kalyani Nagar": "Residential and corporate hub beside Koregaon Park featuring rooftop dining, family-friendly restaurants, bakeries, and multi-cuisine venues near Central Avenue.",
    "Viman Nagar & Lohegaon": "Student and airport-corridor neighborhood combining mall dining, quick-service cafes, bakeries, and late-evening eateries extending toward Lohegaon.",
    "Kharadi & Wagholi": "Fast-growing eastern IT and residential belt around EON IT Park and Nagar Road with casual team-lunch spots, cafes, and neighborhood family restaurants.",
    "FC & JM Road": "Central Pune college corridor stretching across Fergusson College Road and Jangli Maharaj Road, packed with classic South Indian snacks, regional thalis, and coffee houses.",
    "Sadashiv Peth & Deccan": "Old-Pune cultural heart around Tilak Road, Prabhat Road, and Deccan Gymkhana, mixing heritage thali dining halls and misal joints with modern bistros.",
    "Kothrud & Karve Nagar": "Large western residential zone popular for family-friendly restaurants, breakfast counters, bakeries, and pocket-friendly student eats along Paud Road.",
    "Bavdhan & Paud Road": "Hilly western edge near Chandni Chowk offering neighborhood cafes, casual dining restaurants, and highway-accessible family eateries.",
    "Baner & Balewadi": "Major western dining destination anchored by Balewadi High Street and Baner Road, known for modern Indian restaurants, microbreweries, cafes, and group-friendly seating.",
    "Aundh": "Established western neighborhood around ITI Road and Parihar Chowk with relaxed coffee shops, dessert parlors, and reliable family dining spots.",
    "Wakad & Hinjawadi": "Northwest IT corridor spanning Wakad and Hinjawadi Phases 1–3, serving weekday office lunches, quick bites, bakeries, and weekend group hangouts.",
    "Pimpri-Chinchwad (PCMC)": "Twin industrial and residential city north of Pune covering areas such as Pimple Saudagar, Akurdi, and Nigdi with broad options across regional, casual, and family dining.",
    "Camp & MG Road": "Historic cantonment district around East Street and MG Road, home to legacy Irani cafes, Parsi eateries, bakeries, and classic sizzler and biryani spots.",
    "Hadapsar & Magarpatta": "Southeast township and business district covering Magarpatta City and Amanora, featuring food courts, chain restaurants, cafes, and residential neighborhood kitchens.",
    "Kondhwa & NIBM": "South-central residential corridor around NIBM Road and Salunkhe Vihar with neighborhood cafes, bakeries, grill spots, and casual family eateries.",
    "Wanowrie & Fatima Nagar": "Quiet residential stretch linking Camp to Hadapsar, offering casual dining restaurants, tea houses, bakeries, and takeaway-focused kitchens.",
    "Bibwewadi & Satara Road": "Southern transit and Market Yard belt featuring practical family dining halls, sweet shops, South Indian breakfasts, and local snack counters.",
    "Sinhagad Road": "Long southwest corridor through Hingne, Anand Nagar, and Dhayari lined with bakeries, local family restaurants, and snack counters.",
}


def has_indian_cuisine(r):
    c = (r.get("cuisine") or "").lower()
    if not c:
        return False
    return any(re.search(rf"(^|[^a-z0-9]){re.escape(kw)}([^a-z0-9]|$)", c) for kw in INDIAN_CUISINE_KEYWORDS)


CATEGORIES = [
    {
        "slug": "indian-and-local-food",
        "label": "Indian & Local Food",
        "title_tpl": "Indian, South Indian & Regional Dining in {area}, Pune ({year})",
        "h1_tpl": "Indian, South Indian & Regional Dining in {area}, Pune",
        "desc_tpl": "Explore {count} restaurants tagged with Indian, North Indian, South Indian, Maharashtrian, biryani, or thali cuisines in {area}, Pune.",
        "filter_fn": has_indian_cuisine,
        "intro_tpl": (
            "Listings on this page include venues tagged with Indian or regional cuisines—such as North Indian, "
            "South Indian, Maharashtrian, thali, biryani, or kebabs—in open map data. Confirm current dishes and "
            "dietary rules directly via each venue's official menu or Google Maps."
        ),
    },
    {
        "slug": "cafes-and-bistros",
        "label": "Cafes & Coffee",
        "title_tpl": "Cafes & Coffee Spots in {area}, Pune ({year} Directory)",
        "h1_tpl": "Cafes & Coffee Spots in {area}, Pune",
        "desc_tpl": "Explore {count} cafes, tea houses, and coffee spots in {area}, Pune with opening hours, Wi-Fi, seating, and menu links where mapped.",
        "filter_fn": lambda r: r.get("venue_type") == "Cafe",
        "intro_tpl": (
            "Explore cafes, coffee houses, and tea spots mapped in {area}. Entries showing opening hours, outdoor seating, "
            "Wi-Fi, power sockets, or menu links are surfaced first to help you pick a spot that fits your plans."
        ),
    },
    {
        "slug": "bakeries-and-sweet-shops",
        "label": "Bakeries & Sweets",
        "title_tpl": "Bakeries, Sweet Shops & Desserts in {area}, Pune ({year})",
        "h1_tpl": "Bakeries, Sweet Shops & Desserts in {area}, Pune",
        "desc_tpl": "Compare {count} bakeries, patisseries, sweet shops, and ice cream spots mapped in {area}, Pune.",
        "filter_fn": lambda r: r.get("venue_type") in ("Bakery", "Sweet Shop", "Ice Cream & Desserts"),
        "intro_tpl": (
            "From morning breads and cakes to mithai and ice cream parlors, this list gathers mapped bakeries, "
            "sweet shops, and dessert counters in {area} with direct Google Maps links for current hours and photos."
        ),
    },
    {
        "slug": "dining-guide",
        "label": "Area Dining Guide",
        "title_tpl": "{area}, Pune Restaurant Directory & Fit Guide ({year})",
        "h1_tpl": "{area}, Pune Restaurant Directory & Fit Guide",
        "desc_tpl": "Browse the most detailed restaurants, cafes, quick bites, and bakeries mapped in {area}, Pune ({count} total places).",
        "filter_fn": lambda r: True,
        "intro_tpl": (
            "Below are the most completely documented open-data listings in {area}—showing confirmed hours, cuisine labels, "
            "seating, takeaway, delivery, and official links where available. Open Google Maps from any card for live diner photos and reviews."
        ),
    },
]

DETAIL_FIELDS = (
    "opening_hours", "address", "phone", "website", "menu_url", "social", "brand",
    "outdoor_seating", "takeaway", "delivery", "wheelchair", "air_conditioning",
    "wifi", "laptop_ok", "sockets", "reservation", "upi", "microbrewery",
)


def esc(val):
    return html.escape(str(val or ""), quote=True)


def safe_url(val):
    if isinstance(val, str) and val.startswith(("http://", "https://")):
        return val
    return None


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def item_completeness(r):
    return sum(1 for f in DETAIL_FIELDS if r.get(f)) + (
        1 if r.get("cuisine") and r["cuisine"] != r.get("venue_type") else 0
    )


def fit_badges_summary(r):
    tags = []
    if r.get("curated"):
        tags.append("Editor-Verified")
    if r.get("outdoor_seating"):
        tags.append("Outdoor")
    if r.get("air_conditioning"):
        tags.append("AC")
    if r.get("wifi"):
        tags.append("Wi-Fi")
    if r.get("laptop_ok"):
        tags.append("Laptop-friendly")
    if r.get("sockets"):
        tags.append("Sockets")
    if r.get("reservation"):
        tags.append("Reservations")
    if r.get("upi"):
        tags.append("UPI")
    if r.get("takeaway"):
        tags.append("Takeaway")
    if r.get("delivery"):
        tags.append("Delivery")
    if r.get("wheelchair"):
        tags.append("Wheelchair")
    if r.get("microbrewery"):
        tags.append("Microbrewery")
    return ", ".join(tags) if tags else "Basic listing"


def social_label(url):
    if "instagram.com" in url.lower():
        return "Instagram"
    if "facebook.com" in url.lower():
        return "Facebook"
    return "Social"


def json_ld_script(obj):
    raw = json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")
    return f'<script type="application/ld+json">{raw}</script>'


def shared_header(home_prefix):
    return f"""<header>
  <div class="nav-wrap">
    <a href="{home_prefix}index.html" class="brand">Find Me A <span>Restaurant</span></a>
    <nav class="nav-links">
      <a href="{home_prefix}index.html#quiz-section">Fit Matcher</a>
      <a href="{home_prefix}index.html#explorer-section">All Pune Spots</a>
      <a href="{home_prefix}pune/index.html">Pune Guides</a>
      <a href="{home_prefix}index.html#faq-section">FAQs</a>
    </nav>
  </div>
</header>"""


def shared_footer(home_prefix, today_str):
    return f"""<footer>
  <div class="footer-links">
    <a href="{home_prefix}index.html">Home</a>
    <a href="{home_prefix}pune/index.html">Pune Guides</a>
    <a href="{home_prefix}about.html">About &amp; Methodology</a>
    <a href="{home_prefix}privacy.html">Privacy Policy</a>
    <a href="{home_prefix}disclaimer.html">Disclaimer &amp; Attribution</a>
    <a href="{home_prefix}contact.html">Contact</a>
  </div>
  <p>Last updated: {today_str} • Map &amp; venue data: © OpenStreetMap contributors, Overture Maps Foundation.</p>
</footer>"""


BASE_CSS = """
:root {
  --bg:#faf9f6; --surface:#fff; --alt:#f3f1ec; --text:#1c1917; --muted:#57534e;
  --primary:#ea580c; --primary-dark:#c2410c; --primary-soft:#ffedd5;
  --border:#e7e5e4;
}
* { box-sizing:border-box; margin:0; padding:0; }
body { font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; background:var(--bg); color:var(--text); line-height:1.65; }
a { color:var(--primary); text-decoration:none; }
header { background:var(--surface); border-bottom:1px solid var(--border); position:sticky; top:0; z-index:40; }
.nav-wrap { max-width:1040px; margin:0 auto; padding:14px 20px; display:flex; justify-content:space-between; align-items:center; gap:12px; flex-wrap:wrap; }
.brand { font-weight:800; font-size:1.2rem; color:var(--text); }
.brand span { color:var(--primary); }
.nav-links { display:flex; gap:16px; font-size:0.92rem; font-weight:600; flex-wrap:wrap; }
.nav-links a { color:var(--muted); }
.nav-links a:hover { color:var(--primary); }
main { max-width:1040px; margin:24px auto; padding:0 20px; }
.crumb { font-size:0.85rem; color:var(--muted); margin-bottom:12px; }
.box { background:var(--surface); border:1px solid var(--border); border-radius:14px; padding:24px; margin-bottom:24px; }
h1 { font-size:clamp(1.55rem,3.5vw,2.15rem); line-height:1.25; margin-bottom:10px; }
h2 { font-size:1.25rem; margin-bottom:12px; }
p { color:var(--muted); margin-bottom:12px; }
.cta-banner { background:var(--primary-soft); border:1px solid #fed7aa; border-radius:12px; padding:16px 18px; display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; gap:12px; margin-top:14px; }
.btn-primary { background:var(--primary); color:#fff; padding:10px 18px; border-radius:9px; font-weight:700; display:inline-block; }
.btn-primary:hover { background:var(--primary-dark); }
table { width:100%; border-collapse:collapse; font-size:0.9rem; }
th, td { text-align:left; padding:10px 12px; border-bottom:1px solid var(--border); vertical-align:top; }
th { background:var(--alt); }
.grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr)); gap:16px; }
.card { background:var(--surface); border:1px solid var(--border); border-radius:12px; padding:18px; display:flex; flex-direction:column; gap:8px; overflow-wrap:anywhere; }
.card h3 { font-size:1.08rem; }
.meta { font-size:0.83rem; color:var(--muted); margin:0; overflow-wrap:anywhere; }
.chips { display:flex; flex-wrap:wrap; gap:6px; margin:2px 0; }
.chip { font-size:0.75rem; font-weight:600; padding:3px 8px; border-radius:6px; background:var(--alt); color:var(--text); }
.chip-editor { background:var(--primary-soft); color:var(--primary-dark); }
.note { font-size:0.87rem; color:var(--text); background:var(--alt); padding:9px 11px; border-radius:8px; margin:0; }
.card-links { display:flex; flex-wrap:wrap; gap:8px; margin-top:auto; padding-top:8px; }
.btn-sm { padding:7px 11px; border:1px solid var(--border); border-radius:8px; font-weight:700; font-size:0.82rem; color:var(--text); background:var(--surface); }
details { border-bottom:1px solid var(--border); padding:11px 0; }
summary { font-weight:700; cursor:pointer; }
details p { margin-top:7px; font-size:0.92rem; margin-bottom:0; }
footer { background:var(--surface); border-top:1px solid var(--border); padding:26px 20px; text-align:center; font-size:0.85rem; color:var(--muted); margin-top:44px; }
.footer-links { display:flex; justify-content:center; flex-wrap:wrap; gap:14px; margin-bottom:8px; }
@media (max-width:520px) {
  header { position:static; }
  .nav-wrap { padding:10px 14px; }
  main { padding:0 12px; margin:16px auto; }
  .box, .card { padding:16px; }
  .btn-sm { padding:10px 12px; }
}
"""


def build_category_page(area, area_intro, cat, matched, total_area_count, canonical_url, today_str, year):
    title = cat["title_tpl"].format(area=area, year=year)
    h1 = cat["h1_tpl"].format(area=area)
    desc = cat["desc_tpl"].format(area=area, count=len(matched))
    cat_intro = cat["intro_tpl"].format(area=area)

    display_spots = matched[:15]
    rows_html = []
    cards_html = []

    for r in display_spots:
        v_type = r.get("venue_type") or "Restaurant"
        c_label = r.get("cuisine") or v_type
        detail_bits = []
        if r.get("opening_hours"):
            detail_bits.append(f"Hours: {r['opening_hours']}")
        if r.get("address"):
            detail_bits.append(r["address"])
        detail_text = " • ".join(detail_bits) if detail_bits else "Open Maps for live hours & photos"

        rows_html.append(f"""
        <tr>
          <td><strong>{esc(r['name'])}</strong></td>
          <td>{esc(v_type)}</td>
          <td>{esc(c_label)}</td>
          <td>{esc(fit_badges_summary(r))}</td>
          <td>{esc(detail_text)}</td>
        </tr>""")

        maps_query = urllib.parse.quote(f"{r['name']} {r['area']} Pune")
        maps_url = f"https://www.google.com/maps/search/?api=1&query={maps_query}"

        chips = [f'<span class="chip">{esc(v_type)}</span>']
        if r.get("curated"):
            chips.insert(0, '<span class="chip chip-editor">Editor-Verified</span>')
        if r.get("brand"):
            chips.append(f'<span class="chip">Chain: {esc(r["brand"])}</span>')
        for key, label in (
            ("outdoor_seating", "Outdoor seating"),
            ("air_conditioning", "AC"),
            ("wifi", "Wi-Fi"),
            ("laptop_ok", "Laptop-friendly"),
            ("sockets", "Power sockets"),
            ("reservation", "Reservations"),
            ("upi", "UPI"),
            ("takeaway", "Takeaway"),
            ("delivery", "Delivery"),
            ("wheelchair", "Wheelchair"),
            ("microbrewery", "Microbrewery"),
        ):
            if r.get(key):
                chips.append(f'<span class="chip">{label}</span>')

        extra_lines = []
        if r.get("cuisine") and r["cuisine"] != v_type:
            extra_lines.append(f'<p class="meta"><strong>Cuisine / Category:</strong> {esc(r["cuisine"])}</p>')
        if r.get("opening_hours"):
            extra_lines.append(f'<p class="meta"><strong>Hours:</strong> {esc(r["opening_hours"])}</p>')
        if r.get("address"):
            extra_lines.append(f'<p class="meta"><strong>Street / Locality:</strong> {esc(r["address"])}</p>')
        if r.get("phone"):
            extra_lines.append(f'<p class="meta"><strong>Phone:</strong> {esc(r["phone"])}</p>')

        note_html = ""
        if r.get("curated") and r.get("editorial_note"):
            cost_bit = f" ({esc(r['cost_text'])})" if r.get("cost_text") else ""
            note_html = f'<p class="note">{esc(r["editorial_note"])}{cost_bit}</p>'

        action_btns = [f'<a class="btn-sm" href="{esc(maps_url)}" target="_blank" rel="noopener noreferrer">Google Maps</a>']
        menu_u = safe_url(r.get("menu_url"))
        if menu_u:
            action_btns.append(f'<a class="btn-sm" href="{esc(menu_u)}" target="_blank" rel="noopener noreferrer nofollow">Menu</a>')
        soc_u = safe_url(r.get("social"))
        if soc_u:
            action_btns.append(f'<a class="btn-sm" href="{esc(soc_u)}" target="_blank" rel="noopener noreferrer nofollow">{social_label(soc_u)}</a>')
        ws = safe_url(r.get("website"))
        if ws:
            action_btns.append(f'<a class="btn-sm" href="{esc(ws)}" target="_blank" rel="noopener noreferrer nofollow">Website</a>')

        cards_html.append(f"""
        <article class="card">
          <h3>{esc(r['name'])}</h3>
          <p class="meta">{esc(r['area'])}</p>
          <div class="chips">{''.join(chips)}</div>
          {''.join(extra_lines)}
          {note_html}
          <div class="card-links">{''.join(action_btns)}</div>
        </article>""")

    hours_count = sum(1 for r in matched if r.get("opening_hours"))
    cuisine_count = sum(1 for r in matched if r.get("cuisine") and r["cuisine"] != r.get("venue_type"))
    breadcrumb_ld = json_ld_script({
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{DOMAIN}/"},
            {"@type": "ListItem", "position": 2, "name": "Pune Guides", "item": f"{DOMAIN}/{OUT_DIR}/index.html"},
            {"@type": "ListItem", "position": 3, "name": h1, "item": canonical_url},
        ],
    })

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(desc)}" />
  <link rel="canonical" href="{esc(canonical_url)}" />
  <meta property="og:type" content="website" />
  <meta property="og:title" content="{esc(title)}" />
  <meta property="og:description" content="{esc(desc)}" />
  <meta property="og:url" content="{esc(canonical_url)}" />
  <link rel="icon" href="../favicon.svg" type="image/svg+xml" />
  {breadcrumb_ld}
  <style>{BASE_CSS}</style>
</head>
<body>
{shared_header("../")}
<main>
  <div class="crumb"><a href="../index.html">Home</a> › <a href="./index.html">Pune Guides</a> › {esc(area)}</div>
  <section class="box">
    <h1>{esc(h1)}</h1>
    <p>{esc(area_intro)}</p>
    <p>{esc(cat_intro)}</p>
    <p style="font-size:0.86rem;margin-bottom:0;">
      <strong>{len(matched)}</strong> matching places ({total_area_count} mapped across {esc(area)} • {hours_count} with opening hours • {cuisine_count} with cuisine details).
      Updated {today_str}.
    </p>
    <div class="cta-banner">
      <div><strong>Need a practical shortlist?</strong><br><span style="font-size:0.88rem;color:#7c2d12;">Match by venue type, cuisine, Open Now, Wi-Fi, AC, or outdoor seating.</span></div>
      <a href="../index.html#quiz-section" class="btn-primary">Launch Fit Matcher</a>
    </div>
  </section>

  <section class="box">
    <h2>Quick Comparison Table — {esc(area)}</h2>
    <div style="overflow-x:auto;">
      <table>
        <thead>
          <tr><th>Name</th><th>Type</th><th>Cuisine / Category</th><th>Confirmed Attributes</th><th>Hours &amp; Street</th></tr>
        </thead>
        <tbody>{''.join(rows_html)}</tbody>
      </table>
    </div>
  </section>

  <section style="margin-bottom:24px;">
    <h2 style="margin-bottom:14px;">Showing Top {len(display_spots)} Listings in {esc(area)}</h2>
    <div class="grid">{''.join(cards_html)}</div>
  </section>

  <section class="box">
    <h2>Notes About This {esc(area)} Guide</h2>
    <details>
      <summary>Why are there no star ratings, veg/non-veg labels, or guessed costs here?</summary>
      <p>Open-data sources (OpenStreetMap and Overture Maps) do not publish diner ratings or menu prices, and crowdsourced dietary flags are frequently missing or inaccurate. We organize spots by venue type and cuisine instead and link directly to Google Maps, official menus, and social pages.</p>
    </details>
    <details>
      <summary>How should I check veg, Jain, or allergy rules?</summary>
      <p>Always confirm kitchen rules and ingredients directly on the restaurant's official menu, social page, or phone line before visiting if strict dietary separation matters to you.</p>
    </details>
  </section>
</main>
{shared_footer("../", today_str)}
</body>
</html>"""


def main():
    with open(INPUT_JSON, "r", encoding="utf-8") as f:
        data = json.load(f)

    os.makedirs(OUT_DIR, exist_ok=True)
    for existing_fn in os.listdir(OUT_DIR):
        if existing_fn.endswith(".html"):
            os.remove(os.path.join(OUT_DIR, existing_fn))

    today = date.today().isoformat()
    year = date.today().year
    areas = sorted(set(r["area"] for r in data))
    generated_urls = []
    hub_cards = []

    for area in areas:
        area_slug = slugify(area)
        area_spots = [r for r in data if r["area"] == area]
        area_intro = AREA_GUIDES.get(
            area,
            f"Neighborhood dining directory covering mapped restaurants, cafes, and bakeries across {area}, Pune.",
        )

        area_links = []
        for cat in CATEGORIES:
            matched = [r for r in area_spots if cat["filter_fn"](r)]
            if len(matched) < MIN_SPOTS_PER_PAGE:
                continue

            matched.sort(
                key=lambda x: (
                    0 if x.get("curated") else 1,
                    -item_completeness(x),
                    x["name"].lower(),
                )
            )

            filename = f"{area_slug}-{cat['slug']}.html"
            filepath = os.path.join(OUT_DIR, filename)
            canonical = f"{DOMAIN}/{OUT_DIR}/{filename}"

            page_html = build_category_page(
                area, area_intro, cat, matched, len(area_spots), canonical, today, year
            )
            with open(filepath, "w", encoding="utf-8") as out:
                out.write(page_html)

            generated_urls.append(canonical)
            area_links.append(f'<a class="btn-sm" href="./{esc(filename)}">{esc(cat["label"])} ({len(matched)})</a>')

        if area_links:
            rest_cnt = sum(1 for r in area_spots if r.get("venue_type") == "Restaurant")
            cafe_cnt = sum(1 for r in area_spots if r.get("venue_type") == "Cafe")
            hub_cards.append(f"""
            <article class="card" id="{esc(area_slug)}">
              <h3>{esc(area)}</h3>
              <p class="meta">{len(area_spots)} mapped spots • {rest_cnt} restaurants • {cafe_cnt} cafes</p>
              <p style="font-size:0.89rem;margin-bottom:4px;">{esc(area_intro)}</p>
              <div class="card-links">{''.join(area_links)}</div>
            </article>""")

    hub_title = f"Pune Neighborhood Dining Guides ({year}) — Find Me A Restaurant"
    hub_desc = (
        f"Browse {len(generated_urls)} Pune and PCMC dining guides organized by neighborhood, "
        "Indian and regional cuisines, cafes, bakeries, and confirmed venue details."
    )
    hub_canonical = f"{DOMAIN}/{OUT_DIR}/index.html"
    hub_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{esc(hub_title)}</title>
  <meta name="description" content="{esc(hub_desc)}" />
  <link rel="canonical" href="{esc(hub_canonical)}" />
  <meta property="og:type" content="website" />
  <meta property="og:title" content="{esc(hub_title)}" />
  <meta property="og:description" content="{esc(hub_desc)}" />
  <meta property="og:url" content="{esc(hub_canonical)}" />
  <link rel="icon" href="../favicon.svg" type="image/svg+xml" />
  <style>{BASE_CSS}</style>
</head>
<body>
{shared_header("../")}
<main>
  <div class="crumb"><a href="../index.html">Home</a> › Pune Guides</div>
  <section class="box">
    <h1>Pune &amp; PCMC Neighborhood Dining Guides</h1>
    <p>{esc(hub_desc)} Category pages are generated only when at least {MIN_SPOTS_PER_PAGE} qualifying places exist in a neighborhood.</p>
    <div class="cta-banner">
      <div><strong>Want faster filtering?</strong><br><span style="font-size:0.88rem;color:#7c2d12;">Run the 4-step Fit Matcher across all {len(data)} Pune entries.</span></div>
      <a href="../index.html#quiz-section" class="btn-primary">Launch Fit Matcher</a>
    </div>
  </section>
  <div class="grid">{''.join(hub_cards)}</div>
</main>
{shared_footer("../", today)}
</body>
</html>"""

    with open(os.path.join(OUT_DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write(hub_html)

    static_urls = [
        (f"{DOMAIN}/", "1.0", "weekly"),
        (hub_canonical, "0.9", "weekly"),
        (f"{DOMAIN}/about.html", "0.5", "monthly"),
        (f"{DOMAIN}/privacy.html", "0.4", "monthly"),
        (f"{DOMAIN}/disclaimer.html", "0.4", "monthly"),
        (f"{DOMAIN}/contact.html", "0.5", "monthly"),
    ]
    for canonical in generated_urls:
        static_urls.append((canonical, "0.8", "weekly"))

    url_entries = "\n".join(
        f"  <url>\n    <loc>{esc(loc)}</loc>\n    <lastmod>{today}</lastmod>\n    <changefreq>{freq}</changefreq>\n    <priority>{prio}</priority>\n  </url>"
        for loc, prio, freq in static_urls
    )
    sitemap_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{url_entries}
</urlset>
"""
    with open("sitemap.xml", "w", encoding="utf-8") as f:
        f.write(sitemap_xml)

    print(
        f"Generated {len(generated_urls)} category pages across {len(hub_cards)} Pune hubs "
        f"and updated sitemap.xml ({len(static_urls)} total URLs)."
    )


if __name__ == "__main__":
    main()