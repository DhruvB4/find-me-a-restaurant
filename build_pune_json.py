import json
import math
import os
import time
import requests

OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://maps.vk.com/osm/tools/overpass/api/interpreter",
]

HEADERS = {
    "User-Agent": "FindMeARestaurant-PuneStaticBuilder/1.0 (https://findmearestaurant.in)"
}

# Wider Greater Pune, PCMC & Suburbs bounding box: (South, West, North, East)
OVERPASS_QUERY = """
[out:json][timeout:150];
(
  nwr["amenity"="restaurant"](18.35,73.65,18.75,74.08);
  nwr["amenity"="cafe"](18.35,73.65,18.75,74.08);
  nwr["amenity"="fast_food"](18.35,73.65,18.75,74.08);
  nwr["amenity"="food_court"](18.35,73.65,18.75,74.08);
  nwr["amenity"="ice_cream"](18.35,73.65,18.75,74.08);
  nwr["amenity"="pub"](18.35,73.65,18.75,74.08);
  nwr["shop"="bakery"](18.35,73.65,18.75,74.08);
  nwr["shop"="confectionery"](18.35,73.65,18.75,74.08);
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

FOOD_CATEGORY_KEYWORDS = (
    "restaurant", "cafe", "coffee", "bakery", "fast_food", "dessert",
    "ice_cream", "bar", "pub", "pizza", "burger", "tea", "juice",
    "sweet", "diner", "bistro", "food", "eatery", "biryani", "noodle", "confectionery"
)

PURE_VEG_KEYWORDS = [
    "pure veg", "udupi", "vaishali", "roopali", "wadeshwar", "sukanta",
    "durvankur", "shabree", "misal", "thali", "jain", "gujarati", "idli",
    "dosa", "bhel", "chaat", "sante spa", "satvik", "ganesh bhel", "mastani",
    "chitale", "cream craver", "abhishek veg", "kailash parbat"
]

NON_VEG_KEYWORDS = [
    "biryani", "kebab", "tandoor", "seafood", "malvani", "mughlai",
    "shawarma", "chicken", "mutton", "fish", "grill", "barbeque", "irani",
    "sizzler", "spitfire", "pk biryani", "tiranga", "surve", "sainath"
]

def nearest_area(lat, lng):
    best_area = "FC & JM Road"
    best_dist = float("inf")
    for name, h_lat, h_lng in PUNE_HUBS:
        dist = math.hypot(lat - h_lat, lng - h_lng)
        if dist < best_dist:
            best_dist = dist
            best_area = name
    return best_area

def score_and_tag(name, category_hint, area, explicit_veg=False):
    lower_name = name.lower()
    cat_lower = category_hint.lower()

    if explicit_veg or any(k in lower_name for k in PURE_VEG_KEYWORDS):
        diet = "pure_veg"
    elif any(k in lower_name or k in cat_lower for k in NON_VEG_KEYWORDS):
        diet = "non_veg_focus"
    else:
        diet = "both"

    if any(w in cat_lower or w in lower_name for w in ["fast_food", "ice_cream", "bakery", "confectionery", "misal", "chaat", "sweet", "snack", "mastani"]):
        budget_two, cost_text = "under_500", "₹250–₹450 for two"
        amb, food, best_for = 6.1, 8.6, ["solo", "friends"]
    elif any(w in cat_lower or w in lower_name for w in ["cafe", "coffee", "bistro", "dessert", "patisserie"]):
        budget_two, cost_text = "500_1200", "₹600–₹1,000 for two"
        amb, food, best_for = 8.6, 8.2, ["date", "friends", "solo"]
    elif any(w in cat_lower or w in lower_name for w in ["bar", "pub", "lounge", "rooftop", "brewery", "restro"]):
        budget_two, cost_text = "1200_2500", "₹1,400–₹2,200 for two"
        amb, food, best_for = 8.9, 8.3, ["date", "friends"]
    else:
        budget_two, cost_text = "500_1200", "₹700–₹1,100 for two"
        amb, food, best_for = 7.5, 8.4, ["family", "friends"]

    diet_desc = "100% Pure Veg spot" if diet == "pure_veg" else "Popular dining spot"
    note = f"{diet_desc} in {area} serving {category_hint.lower()} with strong {'ambiance' if amb > food else 'food value'} appeal."
    return diet, budget_two, cost_text, best_for, amb, food, note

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

def parse_field(val):
    if isinstance(val, str):
        try:
            return json.loads(val)
        except Exception:
            return val
    return val

def main():
    restaurants = []
    # Dedupe by (normalized name, ~110m grid cell) to keep distinct branches across Pune
    seen = set()

    # 1. OpenStreetMap Records
    for el in fetch_osm():
        tags = el.get("tags", {})
        name = (tags.get("name:en") or tags.get("name", "")).strip()
        if not name or len(name) < 2:
            continue

        lat = el.get("lat") or el.get("center", {}).get("lat")
        lng = el.get("lon") or el.get("center", {}).get("lon")
        if not lat or not lng:
            continue

        key = (name.lower(), round(lat, 3), round(lng, 3))
        if key in seen:
            continue
        seen.add(key)

        area = nearest_area(lat, lng)
        raw_type = tags.get("cuisine") or tags.get("amenity") or tags.get("shop") or "Indian & Multi-Cuisine"
        cuisine = raw_type.replace(";", ", ").replace("_", " ").title()
        explicit_veg = tags.get("diet:vegetarian", "").lower() == "only"

        diet, budget_two, cost_text, best_for, amb, food, note = score_and_tag(name, cuisine, area, explicit_veg)
        restaurants.append({
            "name": name,
            "area": area,
            "cuisine": cuisine,
            "diet": diet,
            "budget_two": budget_two,
            "cost_text": cost_text,
            "best_for": best_for,
            "ambiance_score": amb,
            "food_score": food,
            "editorial_note": note,
        })

    osm_count = len(restaurants)
    print(f"Loaded {osm_count} unique OpenStreetMap eateries.")

    # 2. Merge Overture Maps GeoJSON if present
    if os.path.exists("pune_overture.geojson"):
        with open("pune_overture.geojson", "r", encoding="utf-8") as f:
            geo = json.load(f)

        for feat in geo.get("features", []):
            props = feat.get("properties", {})
            coords = feat.get("geometry", {}).get("coordinates", [])
            if len(coords) < 2:
                continue

            lng, lat = coords[0], coords[1]
            if props.get("operating_status") in ("permanently_closed", "temporarily_closed"):
                continue
            conf = props.get("confidence")
            if conf is not None and float(conf) < 0.55:
                continue

            cats = parse_field(props.get("categories")) or {}
            primary_cat = str(cats.get("primary", "") if isinstance(cats, dict) else cats).lower()
            if not any(k in primary_cat for k in FOOD_CATEGORY_KEYWORDS):
                continue

            names = parse_field(props.get("names")) or {}
            name = (names.get("primary", "") if isinstance(names, dict) else str(names)).strip()
            if not name or len(name) < 2:
                continue

            key = (name.lower(), round(lat, 3), round(lng, 3))
            if key in seen:
                continue
            seen.add(key)

            area = nearest_area(lat, lng)
            cuisine = primary_cat.replace("_", " ").title() or "Indian & Multi-Cuisine"
            diet, budget_two, cost_text, best_for, amb, food, note = score_and_tag(name, cuisine, area)
            restaurants.append({
                "name": name,
                "area": area,
                "cuisine": cuisine,
                "diet": diet,
                "budget_two": budget_two,
                "cost_text": cost_text,
                "best_for": best_for,
                "ambiance_score": amb,
                "food_score": food,
                "editorial_note": note,
            })

    restaurants.sort(key=lambda r: (r["food_score"] + r["ambiance_score"]), reverse=True)

    # Minified JSON (no whitespace) to keep mobile load speed ultra-fast
    with open("pune-restaurants.json", "w", encoding="utf-8") as f:
        json.dump(restaurants, f, ensure_ascii=False, separators=(",", ":"))

    size_kb = os.path.getsize("pune-restaurants.json") / 1024
    print(f"Done! Total Pune restaurants: {len(restaurants)} (+{len(restaurants) - osm_count} from Overture). Minified file size: {size_kb:.1f} KB")

if __name__ == "__main__":
    main()