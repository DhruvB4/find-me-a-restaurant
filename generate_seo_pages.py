import json
import os
import re
import urllib.parse
from datetime import date

DOMAIN = "https://findmearestaurant.in"
INPUT_JSON = "pune-restaurants.json"
OUT_DIR = "pune"

CATEGORIES = [
    {
        "slug": "pure-veg-restaurants",
        "title_tpl": "Best 100% Pure Veg Restaurants in {area}, Pune (2026 Guide)",
        "h1_tpl": "Best 100% Pure Veg Restaurants in {area}, Pune",
        "desc_tpl": "Compare top-rated 100% Pure Veg restaurants, family thalis, and vegetarian cafes in {area}, Pune with cost for two, ambiance scores, and food ratings.",
        "filter_fn": lambda r: r["diet"] == "pure_veg",
        "intro_tpl": (
            "{area} is one of Pune's busiest dining corridors for vegetarian food lovers, offering everything from quick South Indian breakfasts to sit-down family dining halls. "
            "Below is our curated comparison of 100% Pure Veg spots in {area}, scored independently on food taste and seating ambiance so you can pick the right table without guesswork."
        ),
    },
    {
        "slug": "romantic-date-restaurants",
        "title_tpl": "Best Romantic & Date Night Restaurants in {area}, Pune (2026)",
        "h1_tpl": "Best Romantic & Date Night Restaurants in {area}, Pune",
        "desc_tpl": "Planning a date in {area}, Pune? Compare cozy cafes, rooftops, and sit-down bistros ranked by ambiance score, cost for two, and food quality.",
        "filter_fn": lambda r: "date" in r.get("best_for", []) or r["ambiance_score"] >= 8.5,
        "intro_tpl": (
            "Looking for a calm table, warm lighting, and great conversation in {area}? Whether you want an artisanal coffee date or a candlelit dinner, "
            "we ranked the highest-scoring ambiance spots in {area}, Pune along with realistic budget estimates for two."
        ),
    },
    {
        "slug": "budget-restaurants-under-500",
        "title_tpl": "Best Budget Restaurants & Cafes Under ₹500 in {area}, Pune",
        "h1_tpl": "Best Budget Restaurants & Cafes Under ₹500 in {area}, Pune",
        "desc_tpl": "Eat great on a budget in {area}, Pune. Compare affordable local joints, misal spots, and pocket-friendly cafes under ₹500 to ₹1,000 for two.",
        "filter_fn": lambda r: r["budget_two"] in ("under_500", "500_1200"),
        "intro_tpl": (
            "You do not need a luxury budget to eat exceptionally well in {area}. From iconic local snack institutions to casual student hangouts, "
            "these pocket-friendly eateries in {area}, Pune deliver maximum flavor and value for two people."
        ),
    },
]

def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")

def build_page_html(title, h1, desc, intro, area, restaurants, canonical_url):
    rows_html = ""
    cards_html = ""
    for r in restaurants:
        diet_label = (
            "100% Pure Veg" if r["diet"] == "pure_veg"
            else "Non-Veg & Grill" if r["diet"] == "non_veg_focus"
            else "Veg & Non-Veg"
        )
        query = urllib.parse.quote(f"{r['name']} {r['area']} Pune")
        maps_url = r.get("maps_url") or f"https://www.google.com/maps/search/?api=1&query={query}"

        rows_html += f"""
        <tr>
          <td><strong>{r['name']}</strong></td>
          <td>{diet_label}</td>
          <td>{r['cost_text']}</td>
          <td>{r['ambiance_score']}/10</td>
          <td>{r['food_score']}/10</td>
        </tr>"""

        cards_html += f"""
        <article class="card">
          <h3>{r['name']}</h3>
          <p class="meta">{r['area']} • {diet_label} • {r['cost_text']}</p>
          <p class="cuisine"><strong>Cuisine:</strong> {r['cuisine']}</p>
          <p class="note">{r['editorial_note']}</p>
          <div class="scores">Ambiance: <strong>{r['ambiance_score']}/10</strong> | Food Taste: <strong>{r['food_score']}/10</strong></div>
          <a class="btn-map" href="{maps_url}" target="_blank" rel="noopener noreferrer">📍 Open in Google Maps</a>
        </article>"""

    faq_json_ld = json.dumps({
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": f"Which are the highest-rated restaurants in {area}, Pune?",
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": f"Top picks in {area} include {', '.join(r['name'] for r in restaurants[:3])}, ranked by food taste, ambiance, and budget fit."
                }
            },
            {
                "@type": "Question",
                "name": f"What is the average cost for two at restaurants in {area}, Pune?",
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": f"Depending on whether you choose a casual snack spot or a sit-down bistro, dining for two in {area} typically ranges from ₹300 to ₹1,800."
                }
            }
        ]
    }, ensure_ascii=False)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{title}</title>
  <meta name="description" content="{desc}" />
  <link rel="canonical" href="{canonical_url}" />
  <link rel="icon" href="../favicon.svg" type="image/svg+xml" />
  <script type="application/ld+json">{faq_json_ld}</script>
  <style>
    :root {{ --bg:#faf9f6; --surface:#fff; --alt:#f3f1ec; --text:#1c1917; --muted:#57534e; --primary:#ea580c; --border:#e7e5e4; }}
    * {{ box-sizing:border-box; margin:0; padding:0; }}
    body {{ font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; background:var(--bg); color:var(--text); line-height:1.65; }}
    header, footer {{ background:var(--surface); border-bottom:1px solid var(--border); padding:15px 20px; }}
    footer {{ border-top:1px solid var(--border); border-bottom:none; text-align:center; font-size:0.86rem; color:var(--muted); margin-top:44px; }}
    .wrap {{ max-width:980px; margin:0 auto; }}
    .nav {{ display:flex; justify-content:space-between; align-items:center; gap:12px; }}
    .brand {{ font-weight:800; font-size:1.2rem; color:var(--text); text-decoration:none; }}
    .brand span {{ color:var(--primary); }}
    main {{ max-width:980px; margin:24px auto; padding:0 20px; }}
    .crumb {{ font-size:0.85rem; color:var(--muted); margin-bottom:10px; }}
    .box {{ background:var(--surface); border:1px solid var(--border); border-radius:14px; padding:24px; margin-bottom:24px; }}
    h1 {{ font-size:clamp(1.55rem,3.5vw,2.1rem); line-height:1.25; margin-bottom:12px; }}
    h2 {{ font-size:1.25rem; margin-bottom:12px; }}
    p {{ color:var(--muted); margin-bottom:12px; }}
    .cta-banner {{ background:#ffedd5; border:1px solid #fed7aa; border-radius:12px; padding:18px; display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; gap:12px; margin:18px 0; }}
    .btn-primary {{ background:var(--primary); color:#fff; padding:10px 18px; border-radius:9px; font-weight:700; text-decoration:none; display:inline-block; }}
    table {{ width:100%; border-collapse:collapse; font-size:0.9rem; }}
    th, td {{ text-align:left; padding:10px 12px; border-bottom:1px solid var(--border); }}
    th {{ background:var(--alt); }}
    .grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(280px,1fr)); gap:16px; }}
    .card {{ background:var(--surface); border:1px solid var(--border); border-radius:12px; padding:18px; display:flex; flex-direction:column; gap:8px; }}
    .meta {{ font-size:0.84rem; color:var(--primary); font-weight:600; margin:0; }}
    .cuisine, .note, .scores {{ font-size:0.88rem; margin:0; }}
    .btn-map {{ margin-top:auto; display:inline-block; text-align:center; padding:8px 12px; border:1px solid var(--border); border-radius:8px; font-weight:700; font-size:0.85rem; color:var(--text); text-decoration:none; }}
    a {{ color:var(--primary); text-decoration:none; }}
  </style>
</head>
<body>
<header>
  <div class="wrap nav">
    <a href="../index.html" class="brand">🍽️ Find Me A <span>Restaurant</span></a>
    <a href="../index.html#quiz-section" class="btn-primary">Take 15s Quiz →</a>
  </div>
</header>
<main>
  <div class="crumb"><a href="../index.html">Home</a> › <a href="./index.html">Pune Dining Guides</a> › {area}</div>
  <section class="box">
    <h1>{h1}</h1>
    <p>{intro}</p>
    <div class="cta-banner">
      <div><strong>Not sure which one fits your group?</strong><br><span style="font-size:0.9rem;color:#7c2d12;">Filter by companion, exact budget, and Spin the Wheel in 5 taps.</span></div>
      <a href="../index.html#quiz-section" class="btn-primary">Launch Interactive Matcher</a>
    </div>
  </section>

  <section class="box">
    <h2>Quick Comparison Table — {area}</h2>
    <div style="overflow-x:auto;">
      <table>
        <thead>
          <tr><th>Restaurant</th><th>Dietary Type</th><th>Cost for Two</th><th>Ambiance</th><th>Food Taste</th></tr>
        </thead>
        <tbody>{rows_html}</tbody>
      </table>
    </div>
  </section>

  <section style="margin-bottom:24px;">
    <h2 style="margin-bottom:14px;">Detailed Restaurant Breakdown</h2>
    <div class="grid">{cards_html}</div>
  </section>
</main>
<footer>
  <div class="wrap">
    <a href="../index.html">Home</a> • <a href="./index.html">All Pune Areas</a> • <a href="../about.html">About</a> • <a href="../privacy.html">Privacy Policy</a> • <a href="../disclaimer.html">Disclaimer</a> • <a href="../contact.html">Contact</a>
    <p style="margin-top:8px;">Base map &amp; venue coordinates © OpenStreetMap contributors (ODbL).</p>
  </div>
</footer>
</body>
</html>"""

def main():
    with open(INPUT_JSON, "r", encoding="utf-8") as f:
        data = json.load(f)

    os.makedirs(OUT_DIR, exist_ok=True)
    areas = sorted(set(r["area"] for r in data))
    generated_links = []

    for area in areas:
        area_slug = slugify(area)
        area_spots = [r for r in data if r["area"] == area]

        for cat in CATEGORIES:
            matched = [r for r in area_spots if cat["filter_fn"](r)]
            if len(matched) < 2:
                matched = area_spots
            matched.sort(key=lambda x: (x["food_score"] + x["ambiance_score"]), reverse=True)

            filename = f"{area_slug}-{cat['slug']}.html"
            filepath = os.path.join(OUT_DIR, filename)
            canonical = f"{DOMAIN}/{OUT_DIR}/{filename}"

            title = cat["title_tpl"].format(area=area)
            h1 = cat["h1_tpl"].format(area=area)
            desc = cat["desc_tpl"].format(area=area)
            intro = cat["intro_tpl"].format(area=area)

            html = build_page_html(title, h1, desc, intro, area, matched[:12], canonical)
            with open(filepath, "w", encoding="utf-8") as out:
                out.write(html)

            generated_links.append((area, h1, filename, canonical))

    hub_items = "".join(
        f'<li><a href="./{fn}">{h1}</a></li>' for _, h1, fn, _ in generated_links
    )
    hub_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>All {len(generated_links)} Pune Neighborhood Dining Guides (2026) — Find Me A Restaurant</title>
  <meta name="description" content="Browse {len(generated_links)} curated Pune dining guides across Koregaon Park, FC Road, Baner, Kalyani Nagar, Viman Nagar, Kothrud, PCMC, and Camp." />
  <link rel="icon" href="../favicon.svg" type="image/svg+xml" />
  <style>
    body {{ font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; background:#faf9f6; color:#1c1917; line-height:1.7; margin:0; }}
    header, footer {{ background:#fff; border-bottom:1px solid #e7e5e4; padding:16px 20px; }}
    footer {{ border-top:1px solid #e7e5e4; border-bottom:none; text-align:center; font-size:0.86rem; color:#57534e; margin-top:40px; }}
    main {{ max-width:860px; margin:28px auto; padding:0 20px; }}
    .card {{ background:#fff; border:1px solid #e7e5e4; border-radius:14px; padding:26px; }}
    ul {{ padding-left:20px; columns:2; column-gap:28px; }}
    li {{ margin-bottom:8px; }}
    a {{ color:#ea580c; text-decoration:none; }}
    @media(max-width:640px) {{ ul {{ columns:1; }} }}
  </style>
</head>
<body>
<header><div style="max-width:860px;margin:0 auto;display:flex;justify-content:space-between;"><a href="../index.html" style="font-weight:800;color:#1c1917;">🍽️ Find Me A <span style="color:#ea580c;">Restaurant</span></a><a href="../index.html">← Back to Quiz</a></div></header>
<main><div class="card"><h1>Pune Neighborhood Dining Guides ({len(generated_links)})</h1><p style="color:#57534e;margin-bottom:16px;">Select a neighborhood and dining style below:</p><ul>{hub_items}</ul></div></main>
<footer><a href="../index.html">Home</a> • <a href="../about.html">About</a> • <a href="../privacy.html">Privacy Policy</a> • <a href="../disclaimer.html">Disclaimer</a> • <a href="../contact.html">Contact</a></footer>
</body>
</html>"""
    with open(os.path.join(OUT_DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write(hub_html)

    today = date.today().isoformat()
    static_urls = [
        (f"{DOMAIN}/", "1.0", "weekly"),
        (f"{DOMAIN}/pune/index.html", "0.9", "weekly"),
        (f"{DOMAIN}/about.html", "0.5", "monthly"),
        (f"{DOMAIN}/privacy.html", "0.4", "monthly"),
        (f"{DOMAIN}/disclaimer.html", "0.4", "monthly"),
        (f"{DOMAIN}/contact.html", "0.5", "monthly"),
    ]
    for _, _, _, canonical in generated_links:
        static_urls.append((canonical, "0.8", "weekly"))

    url_entries = "\n".join(
        f"  <url>\n    <loc>{loc}</loc>\n    <lastmod>{today}</lastmod>\n    <changefreq>{freq}</changefreq>\n    <priority>{prio}</priority>\n  </url>"
        for loc, prio, freq in static_urls
    )
    sitemap_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{url_entries}
</urlset>
"""
    with open("sitemap.xml", "w", encoding="utf-8") as f:
        f.write(sitemap_xml)

    print(f"Generated {len(generated_links)} SEO pages in /{OUT_DIR}/ and updated sitemap.xml ({len(static_urls)} total URLs).")

if __name__ == "__main__":
    main()