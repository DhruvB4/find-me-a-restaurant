import json
import math
import os
import re
import time
import requests

OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
]

HEADERS = {
    "User-Agent": "FindMeARestaurant-PuneStaticBuilder/3.1 (https://findmearestaurant.in)"
}

# Greater Pune, PCMC & Suburbs bounding box: (South, West, North, East)
OVERPASS_QUERY = """
[out:json][timeout:150];
(
  nwr["amenity"~"^(restaurant|cafe|fast_food|food_court|ice_cream|pub|bar|biergarten|juice_bar)$"](18.35,73.65,18.75,74.08);
  nwr["craft"="brewery"](18.35,73.65,18.75,74.08);
  nwr["shop"~"^(bakery|confectionery|pastry|tea|coffee|deli|ice_cream)$"](18.35,73.65,18.75,74.08);
);
out center tags;
"""

PUNE_HUBS = [
    ("Koregaon Park", 18.5362, 73.8940),
    ("Kalyani Nagar", 18.5463, 73.9033),
    ("Viman Nagar & Lohegaon", 18.5679, 73.9143),
    ("Kharadi & Wagholi", 18.5515, 73.9477),
    ("FC & JM Road", 18.5227, 73.8415),
    ("Sadashiv Peth & Deccan", 18.5112, 73.8442),
    ("Kothrud & Karve Nagar", 18.5074, 73.8077),
    ("Bavdhan & Paud Road", 18.5135, 73.7798),
    ("Baner & Balewadi", 18.5642, 73.7769),
    ("Aundh", 18.5580, 73.8075),
    ("Wakad & Hinjawadi", 18.5913, 73.7389),
    ("Pimpri-Chinchwad (PCMC)", 18.6298, 73.7997),
    ("Camp & MG Road", 18.5167, 73.8791),
    ("Hadapsar & Magarpatta", 18.5158, 73.9272),
    ("Kondhwa & NIBM", 18.4771, 73.8907),
    ("Wanowrie & Fatima Nagar", 18.4946, 73.9012),
    ("Bibwewadi & Satara Road", 18.4718, 73.8634),
    ("Sinhagad Road", 18.4754, 73.8225),
]

OSM_VENUE_TYPE_MAP = {
    "restaurant": "Restaurant",
    "cafe": "Cafe",
    "tea": "Cafe",
    "coffee": "Cafe",
    "fast_food": "Quick Bite",
    "juice_bar": "Quick Bite",
    "deli": "Quick Bite",
    "food_court": "Food Court",
    "ice_cream": "Ice Cream & Desserts",
    "pub": "Pub & Bar",
    "bar": "Pub & Bar",
    "biergarten": "Pub & Bar",
    "brewery": "Pub & Bar",
    "bakery": "Bakery",
    "pastry": "Bakery",
    "confectionery": "Sweet Shop",
}

# Kept purely so Overture eateries categorized by diet still enter the directory
OVERTURE_FOOD_TOKENS = {
    "restaurant", "eatery", "cafe", "coffee", "espresso", "tea", "teahouse", "chai",
    "bakery", "patisserie", "pastry", "bread", "dessert", "gelato", "bar", "pub",
    "brewery", "brewpub", "biergarten", "lounge", "nightclub", "pizza", "burger",
    "juice", "smoothie", "sweet", "confectionery", "mithai", "candy", "chocolate",
    "diner", "bistro", "biryani", "noodle", "ramen", "dhaba", "tiffin", "steakhouse",
    "sushi", "shawarma", "kebab", "sandwich", "bagel", "donut", "waffle", "deli",
    "buffet", "brasserie", "gastropub", "pancake", "creperie", "salad", "seafood",
    "vegetarian", "vegan", "indian", "chinese", "italian", "mexican", "thai", "korean",
}

OVERTURE_FOOD_PHRASES = (
    "fast_food", "food_court", "food_truck", "food_stand", "ice_cream",
    "frozen_yogurt", "tea_house", "tea_room", "coffee_shop", "street_food",
    "casual_eatery", "fine_dining", "juice_bar", "sweet_shop", "bubble_tea",
    "fried_chicken", "dim_sum", "chaat",
)

OVERTURE_EXCLUDE_SUBSTRINGS = (
    "grocery", "supermarket", "convenience", "liquor_store", "wine_store",
    "wholesale", "pet_store", "pet_food", "food_bank", "vending_machine",
    "butcher", "greengrocer", "fishmonger", "spice_store", "equipment",
    "supply", "delivery_service", "cooking_school",
)

OVERTURE_EXCLUDE_EXACT = {
    "hotel", "motel", "hostel", "guest_house", "resort", "caterer",
    "lodging", "accommodation", "event_venue",
}

BOOL_FIELDS = (
    "outdoor_seating", "takeaway", "delivery", "wheelchair",
    "air_conditioning", "wifi", "laptop_ok", "sockets",
    "reservation", "upi", "microbrewery",
)

STR_OPTIONAL_FIELDS = ("opening_hours", "address", "phone", "website", "menu_url", "social", "brand")


def norm_text(s):
    return re.sub(r"\s+", " ", (s or "").strip().lower())


def dedupe_name(s):
    cleaned = re.sub(r"[^a-z0-9]+", "", (s or "").lower())
    return cleaned if cleaned else norm_text(s)


def clean_str(val, max_len=120):
    if not isinstance(val, str):
        return None
    s = re.sub(r"\s+", " ", val).strip()
    if not s:
        return None
    return s[:max_len]


def clean_url(val):
    s = clean_str(val, 260)
    if s and s.startswith(("http://", "https://")):
        return s
    return None


def parse_field(val):
    if isinstance(val, str):
        s = val.strip()
        if s.startswith(("{", "[")):
            try:
                return json.loads(s)
            except Exception:
                return val
    return val


def nearest_area(lat, lng):
    best_area = "FC & JM Road"
    best_dist = float("inf")
    for name, h_lat, h_lng in PUNE_HUBS:
        dist = math.hypot(lat - h_lat, lng - h_lng)
        if dist < best_dist:
            best_dist = dist
            best_area = name
    return best_area


def map_osm_cuisine(tags, venue_type, raw_kind):
    raw = tags.get("cuisine")
    if raw:
        parts = [p.strip().replace("_", " ").title() for p in re.split(r"[;,]", raw) if p.strip()]
        if parts:
            return ", ".join(dict.fromkeys(parts))[:90]
    if raw_kind == "juice_bar":
        return "Juice & Shakes"
    if raw_kind == "tea":
        return "Tea & Chai"
    if raw_kind == "coffee":
        return "Coffee"
    if raw_kind == "pastry":
        return "Pastry & Cakes"
    if raw_kind == "deli":
        return "Deli & Snacks"
    if raw_kind in ("brewery", "biergarten"):
        return "Brewery & Bar"
    return venue_type


def extract_osm_address(tags):
    parts = [
        clean_str(tags.get("addr:housenumber"), 30),
        clean_str(tags.get("addr:street"), 80),
        clean_str(tags.get("addr:suburb"), 50),
    ]
    clean_parts = [p for p in parts if p]
    if not clean_parts:
        return None
    return ", ".join(dict.fromkeys(clean_parts))[:110]


def extract_osm_social(tags):
    for key in ("contact:instagram", "instagram", "contact:facebook", "facebook"):
        raw = clean_str(tags.get(key), 240)
        if not raw:
            continue
        url = clean_url(raw)
        if url:
            return url
        handle = raw.lstrip("@").strip("/")
        if re.fullmatch(r"[A-Za-z0-9._]{1,30}", handle):
            host = "instagram.com" if "instagram" in key else "facebook.com"
            return f"https://www.{host}/{handle}/"
    return None


def has_power_sockets(tags):
    # Check general/wall socket keys; ignore EV charger keys (socket:type2*)
    val = (tags.get("socket") or "").strip().lower()
    if val and val != "no":
        return True
    for key in ("socket:type_d", "socket:indian", "socket:type_m", "socket:schuko", "socket:type_c"):
        v = (tags.get(key) or "").strip().lower()
        if v and v not in ("no", "0"):
            return True
    return (tags.get("power_supply") or "").strip().lower() == "yes"


def load_geojson_features(path):
    with open(path, "r", encoding="utf-8") as f:
        raw = f.read().strip()
    if not raw:
        return []
    try:
        obj = json.loads(raw)
        if isinstance(obj, dict):
            if obj.get("type") == "FeatureCollection":
                return obj.get("features", [])
            if obj.get("type") == "Feature":
                return [obj]
    except json.JSONDecodeError:
        pass
    # Fallback for GeoJSONSeq / NDJSON (one Feature JSON per line)
    features = []
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
            if isinstance(item, dict) and item.get("type") == "Feature":
                features.append(item)
        except json.JSONDecodeError:
            continue
    return features


def extract_overture_category(props):
    # Supports post-Sep 2026 Overture schema (taxonomy + basic_category) and legacy categories
    taxonomy = parse_field(props.get("taxonomy"))
    basic_cat = norm_text(props.get("basic_category"))
    primary = ""
    hierarchy = []
    alternates = []

    if isinstance(taxonomy, dict):
        primary = norm_text(taxonomy.get("primary"))
        hierarchy = [norm_text(h) for h in (taxonomy.get("hierarchy") or []) if isinstance(h, str)]
        alternates = [norm_text(a) for a in (taxonomy.get("alternates") or []) if isinstance(a, str)]
    if not primary:
        cats = parse_field(props.get("categories"))
        if isinstance(cats, dict):
            primary = norm_text(cats.get("primary"))

    raw_cat = primary or basic_cat
    if not raw_cat:
        return None, None
    if raw_cat in OVERTURE_EXCLUDE_EXACT or any(ex in raw_cat for ex in OVERTURE_EXCLUDE_SUBSTRINGS):
        return None, None

    tokens = set(re.split(r"[^a-z0-9]+", raw_cat))
    is_food = (
        any(p in raw_cat for p in OVERTURE_FOOD_PHRASES)
        or bool(tokens & OVERTURE_FOOD_TOKENS)
        or any(h in ("food_and_drink", "restaurant", "eat_and_drink") for h in hierarchy)
    )
    if not is_food:
        return None, None

    if any(w in raw_cat for w in ("cafe", "coffee", "tea_house", "tea_room", "bubble_tea", "espresso", "chai")):
        venue_type = "Cafe"
    elif any(w in raw_cat for w in ("bakery", "patisserie", "pastry", "bread", "donut")):
        venue_type = "Bakery"
    elif any(w in raw_cat for w in ("sweet", "confectionery", "candy", "chocolate", "mithai")):
        venue_type = "Sweet Shop"
    elif any(w in raw_cat for w in ("ice_cream", "gelato", "frozen_yogurt", "dessert", "waffle")):
        venue_type = "Ice Cream & Desserts"
    elif any(w in raw_cat for w in ("fast_food", "food_truck", "food_stand", "snack", "sandwich", "burger", "shawarma", "juice", "chaat", "deli")):
        venue_type = "Quick Bite"
    elif "food_court" in raw_cat:
        venue_type = "Food Court"
    elif any(w in raw_cat for w in ("pub", "bar", "brewery", "brewpub", "biergarten", "lounge", "nightclub", "gastropub")):
        venue_type = "Pub & Bar"
    else:
        venue_type = "Restaurant"

    # Combine primary + up to 2 useful alternate tags for stronger cuisine filtering
    label_parts = [raw_cat.replace("_", " ").title()]
    for alt in alternates:
        if len(label_parts) >= 3:
            break
        if (
            alt
            and alt != raw_cat
            and alt not in OVERTURE_EXCLUDE_EXACT
            and not any(ex in alt for ex in OVERTURE_EXCLUDE_SUBSTRINGS)
        ):
            label_parts.append(alt.replace("_", " ").title())
    display_cuisine = ", ".join(dict.fromkeys(label_parts))[:90] or venue_type
    return venue_type, display_cuisine


def extract_overture_address(props):
    addrs = parse_field(props.get("addresses"))
    if isinstance(addrs, list) and addrs and isinstance(addrs[0], dict):
        freeform = clean_str(addrs[0].get("freeform"), 100)
        locality = clean_str(addrs[0].get("locality"), 50)
        if freeform:
            return freeform
        if locality:
            return locality
    return None


def extract_overture_brand(props):
    brand = parse_field(props.get("brand"))
    if isinstance(brand, dict):
        names = parse_field(brand.get("names"))
        if isinstance(names, dict):
            return clean_str(names.get("primary"), 60)
        return clean_str(names, 60)
    return clean_str(brand, 60)


def extract_overture_first(props, key, is_url=False):
    items = parse_field(props.get(key))
    if isinstance(items, list):
        for item in items:
            val = clean_url(item) if is_url else clean_str(item, 40)
            if val:
                return val
    return None


def merge_record(existing, incoming):
    for field in STR_OPTIONAL_FIELDS + BOOL_FIELDS:
        if not existing.get(field) and incoming.get(field):
            existing[field] = incoming[field]
    if existing.get("cuisine") == existing.get("venue_type") and incoming.get("cuisine") != incoming.get("venue_type"):
        existing["cuisine"] = incoming["cuisine"]


def compact_record(r):
    out = {
        "name": r["name"],
        "area": r["area"],
        "venue_type": r["venue_type"],
        "cuisine": r["cuisine"],
    }
    for k in STR_OPTIONAL_FIELDS + BOOL_FIELDS:
        val = r.get(k)
        if val:
            out[k] = val
    if r.get("curated"):
        out["curated"] = True
        for k in ("editorial_note", "cost_text"):
            if r.get(k):
                out[k] = r[k]
    return out


def completeness_score(r):
    score = sum(1 for f in STR_OPTIONAL_FIELDS + BOOL_FIELDS if r.get(f))
    if r.get("cuisine") and r["cuisine"] != r.get("venue_type"):
        score += 1
    return score


def fetch_osm():
    for endpoint in OVERPASS_ENDPOINTS:
        try:
            print(f"Querying {endpoint}...")
            resp = requests.post(endpoint, data={"data": OVERPASS_QUERY}, headers=HEADERS, timeout=160)
            resp.raise_for_status()
            elements = resp.json().get("elements", [])
            if elements:
                print(f"Received {len(elements)} raw OpenStreetMap records.")
                return elements
        except Exception as err:
            print(f"Mirror failed ({err}), trying next...")
            time.sleep(2)
    return []


def main():
    by_geo_key = {}
    records = []

    # 1. OpenStreetMap records
    for el in fetch_osm():
        tags = el.get("tags") or {}
        name = clean_str(tags.get("name:en") or tags.get("name"), 90)
        if not name or len(name) < 2:
            continue

        center = el.get("center") or {}
        lat = el.get("lat") if el.get("lat") is not None else center.get("lat")
        lng = el.get("lon") if el.get("lon") is not None else center.get("lon")
        if lat is None or lng is None:
            continue

        raw_kind = (tags.get("amenity") or tags.get("shop") or tags.get("craft") or "restaurant").lower()
        venue_type = OSM_VENUE_TYPE_MAP.get(raw_kind, "Restaurant")
        cuisine = map_osm_cuisine(tags, venue_type, raw_kind)

        ac_val = (tags.get("air_conditioning") or tags.get("airconditioned") or "").strip().lower()
        ia_val = (tags.get("internet_access") or "").strip().lower()
        laptop_val = (tags.get("laptop") or "").strip().lower()
        res_val = (tags.get("reservation") or "").strip().lower()

        rec = {
            "name": name,
            "area": nearest_area(lat, lng),
            "venue_type": venue_type,
            "cuisine": cuisine,
            "opening_hours": clean_str(tags.get("opening_hours"), 100),
            "address": extract_osm_address(tags),
            "phone": clean_str(tags.get("phone") or tags.get("contact:phone"), 40),
            "website": clean_url(tags.get("website") or tags.get("contact:website")),
            "menu_url": clean_url(tags.get("website:menu") or tags.get("menu:url")),
            "social": extract_osm_social(tags),
            "brand": clean_str(tags.get("brand"), 60),
            "outdoor_seating": (tags.get("outdoor_seating") or "").strip().lower() in ("yes", "garden", "patio", "veranda", "sidewalk", "street"),
            "takeaway": (tags.get("takeaway") or "").strip().lower() in ("yes", "only"),
            "delivery": (tags.get("delivery") or "").strip().lower() in ("yes", "only"),
            "wheelchair": (tags.get("wheelchair") or "").strip().lower() == "yes",
            "air_conditioning": ac_val == "yes",
            "wifi": ia_val in ("wlan", "wifi", "yes"),
            "laptop_ok": laptop_val == "yes",
            "sockets": has_power_sockets(tags),
            "reservation": res_val in ("yes", "required", "recommended"),
            "upi": (tags.get("payment:upi") or "").strip().lower() == "yes",
            "microbrewery": raw_kind == "brewery" or (tags.get("microbrewery") or "").strip().lower() == "yes",
        }

        key = (dedupe_name(name), round(lat, 3), round(lng, 3))
        if key in by_geo_key:
            merge_record(by_geo_key[key], rec)
        else:
            by_geo_key[key] = rec
            records.append(rec)

    osm_count = len(records)
    print(f"Loaded {osm_count} unique OpenStreetMap eateries.")

    # 2. Merge Overture Maps GeoJSON / GeoJSONSeq if present
    overture_added = 0
    if os.path.exists("pune_overture.geojson"):
        feats = load_geojson_features("pune_overture.geojson")
        print(f"Scanning {len(feats)} Overture Maps POIs...")

        for feat in feats:
            props = feat.get("properties") or {}
            coords = (feat.get("geometry") or {}).get("coordinates") or []
            if len(coords) < 2 or not isinstance(coords[0], (int, float)):
                continue

            lng, lat = coords[0], coords[1]
            if props.get("operating_status") in ("permanently_closed", "temporarily_closed"):
                continue

            venue_type, cuisine = extract_overture_category(props)
            if not venue_type:
                continue

            address = extract_overture_address(props)
            phone = extract_overture_first(props, "phones", is_url=False)
            website = extract_overture_first(props, "websites", is_url=True)
            social = extract_overture_first(props, "socials", is_url=True)
            brand = extract_overture_brand(props)

            conf = props.get("confidence")
            if conf is not None:
                try:
                    c_val = float(conf)
                except (TypeError, ValueError):
                    c_val = None
                if c_val is not None:
                    has_details = bool(address or phone or website or social)
                    if c_val < 0.50 or (c_val < 0.60 and not has_details):
                        continue

            names = parse_field(props.get("names")) or {}
            name = clean_str(names.get("primary") if isinstance(names, dict) else names, 90)
            if not name or len(name) < 2:
                continue

            rec = {
                "name": name,
                "area": nearest_area(lat, lng),
                "venue_type": venue_type,
                "cuisine": cuisine,
                "address": address,
                "phone": phone,
                "website": website,
                "social": social,
                "brand": brand,
            }

            key = (dedupe_name(name), round(lat, 3), round(lng, 3))
            if key in by_geo_key:
                merge_record(by_geo_key[key], rec)
            else:
                by_geo_key[key] = rec
                records.append(rec)
                overture_added += 1

    # 3. Apply optional hand-curated Editor-Verified notes from curated_pune.json
    curated_count = 0
    if os.path.exists("curated_pune.json"):
        with open("curated_pune.json", "r", encoding="utf-8") as f:
            curated_items = json.load(f)

        by_name_area = {}
        for r in records:
            by_name_area.setdefault((dedupe_name(r["name"]), norm_text(r["area"])), r)

        allowed_fields = (
            ("venue_type", "cuisine", "editorial_note", "cost_text")
            + STR_OPTIONAL_FIELDS + BOOL_FIELDS
        )
        for item in curated_items:
            name = clean_str(item.get("name"), 90)
            area = clean_str(item.get("area"), 60)
            if not name or not area:
                continue
            curated_count += 1
            k = (dedupe_name(name), norm_text(area))
            target = by_name_area.get(k)
            if target:
                target["curated"] = True
                for field in allowed_fields:
                    if item.get(field) is not None:
                        target[field] = item[field]
            else:
                new_rec = {f: item[f] for f in allowed_fields if item.get(f) is not None}
                new_rec["name"] = name
                new_rec["area"] = area
                new_rec["curated"] = True
                new_rec.setdefault("venue_type", "Restaurant")
                new_rec.setdefault("cuisine", new_rec["venue_type"])
                records.append(new_rec)
                by_name_area[k] = new_rec

    # Sort: Editor-Verified notes first, then factual completeness, then A–Z
    records.sort(
        key=lambda r: (
            0 if r.get("curated") else 1,
            -completeness_score(r),
            norm_text(r["name"]),
        )
    )

    output = [compact_record(r) for r in records]
    with open("pune-restaurants.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, separators=(",", ":"))

    size_kb = os.path.getsize("pune-restaurants.json") / 1024
    specific_cuisine = sum(1 for r in output if r.get("cuisine") and r["cuisine"] != r.get("venue_type"))
    print(
        f"Done! Total: {len(output)} ({osm_count} OSM, +{overture_added} new Overture, "
        f"{curated_count} curated overrides). Minified size: {size_kb:.1f} KB"
    )
    print("Tag coverage snapshot:")
    print(f"  {'specific_cuisine':18s}: {specific_cuisine}")
    for tag in ("opening_hours", "menu_url", "social", "brand",
                "outdoor_seating", "air_conditioning", "wifi", "laptop_ok", "sockets",
                "reservation", "upi", "takeaway", "delivery", "wheelchair", "microbrewery"):
        print(f"  {tag:18s}: {sum(1 for r in output if r.get(tag))}")


if __name__ == "__main__":
    main()