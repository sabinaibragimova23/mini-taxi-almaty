"""
Mini Taxi Service, Almaty: backend (Flask + SQLite)

Run:
    pip install flask
    python app.py
Open: http://127.0.0.1:5000

Database: taxi.db (created automatically from schema.sql + demo data).
Reset: delete taxi.db and run again (or the admin "Reset demo data" button).

Roles: passenger and driver log in by email (or phone) + password, admin by password
(ADMIN_PASSWORD env variable, default: admin123).
"""
import json
import math
import json
import os
import random
import re
import sqlite3
import time
import urllib.request
import urllib.parse
from datetime import datetime, timedelta, timezone

from flask import Flask, g, jsonify, request, send_from_directory
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "taxi.db")
SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")

DEMO_PASSWORD = "demo123"  # password of all demo passengers and drivers


POSITIVE_FEEDBACK_OPTIONS = {
    "Polite driver", "Clean car", "Safe driving",
    "Arrived on time", "Comfortable ride", "Friendly communication",
}
IMPROVEMENT_FEEDBACK_OPTIONS = {
    "Rude driver", "Dirty car", "Unsafe driving",
    "Driver was late", "Uncomfortable ride",
}
ALL_FEEDBACK_OPTIONS = POSITIVE_FEEDBACK_OPTIONS | IMPROVEMENT_FEEDBACK_OPTIONS
MIN_PASSWORD_LEN = 6
DEMO_DRIVER_EMAILS = {  # used only to upgrade an old taxi.db
    "+7 701 555 20 11": "bauyrzhan.t@taxi.kz", "+7 707 412 87 30": "nursultan.i@taxi.kz",
    "+7 775 300 64 92": "yerzhan.m@taxi.kz", "+7 702 909 15 43": "gulnara.a@taxi.kz",
    "+7 747 616 02 58": "ruslan.p@taxi.kz", "+7 778 140 39 07": "askhat.b@taxi.kz",
}

app = Flask(__name__, static_folder="static", static_url_path="/static")
app.json.ensure_ascii = False


PLACES = [
    {"id": "airport",   "name": "Almaty Airport",            "district": "Turksib",   "lat": 43.3521, "lng": 77.0405},
    {"id": "almaty1",   "name": "Almaty-1 Station",            "district": "Turksib",   "lat": 43.3405, "lng": 76.9495},
    {"id": "almaty2",   "name": "Almaty-2 Station",            "district": "Almaly",   "lat": 43.2711, "lng": 76.9407},
    {"id": "bazaar",    "name": "Green Bazaar",              "district": "Medeu",     "lat": 43.2627, "lng": 76.9537},
    {"id": "panfilov",  "name": "Panfilov Park",        "district": "Medeu",     "lat": 43.2587, "lng": 76.9549},
    {"id": "arbat",     "name": "Arbat (Zhibek Zholy St)",     "district": "Almaly",   "lat": 43.2614, "lng": 76.9449},
    {"id": "kbtu",      "name": "KBTU (59 Tole Bi St)",          "district": "Almaly",   "lat": 43.2552, "lng": 76.9440},
    {"id": "republic",  "name": "Republic Square",             "district": "Medeu",     "lat": 43.2382, "lng": 76.9456},
    {"id": "dostyk",    "name": "Dostyk Plaza",               "district": "Medeu",     "lat": 43.2330, "lng": 76.9568},
    {"id": "koktobe",   "name": "Kok-Tobe",                   "district": "Medeu",     "lat": 43.2337, "lng": 76.9762},
    {"id": "satbayev",  "name": "Satbayev University",        "district": "Bostandyk", "lat": 43.2366, "lng": 76.9300},
    {"id": "stadium",   "name": "Central Stadium",        "district": "Bostandyk", "lat": 43.2370, "lng": 76.9188},
    {"id": "kaznu",     "name": "Al-Farabi KazNU",       "district": "Bostandyk", "lat": 43.2243, "lng": 76.9229},
    {"id": "esentai",   "name": "Esentai Mall",               "district": "Bostandyk", "lat": 43.2185, "lng": 76.9279},
    {"id": "botanic",   "name": "Botanical Garden",           "district": "Bostandyk", "lat": 43.2207, "lng": 76.9122},
    {"id": "mega",      "name": "Mega Alma-Ata Mall",          "district": "Bostandyk", "lat": 43.2023, "lng": 76.8924},
    {"id": "sairan",    "name": "Sairan Lake",               "district": "Auezov",    "lat": 43.2392, "lng": 76.8690},
    {"id": "arena",     "name": "Almaty Arena",               "district": "Alatau",    "lat": 43.2646, "lng": 76.8292},
    {"id": "medeu",     "name": "Medeu",                      "district": "Medeu",     "lat": 43.1575, "lng": 77.0587},
    {"id": "shymbulak", "name": "Shymbulak",                   "district": "Medeu",     "lat": 43.1281, "lng": 77.0807},
]
PLACE_BY_NAME = {p["name"]: p for p in PLACES}

# Geocode free-form passenger addresses with OpenStreetMap Nominatim. Results are
# cached for the lifetime of the server; popular predefined places need no lookup.
_GEOCODE_CACHE = {}
_LAST_GEOCODE_AT = 0.0
def resolve_place(address):
    if not isinstance(address, str) or not address.strip() or len(address.strip()) > 200:
        return None
    address = address.strip()
    if address in PLACE_BY_NAME:
        return PLACE_BY_NAME[address]
    cache_key = address.casefold()
    if cache_key in _GEOCODE_CACHE:
        return _GEOCODE_CACHE[cache_key]
    params = urllib.parse.urlencode({
        "q": address + ", Almaty, Kazakhstan", "format": "jsonv2", "limit": 1,
        "countrycodes": "kz", "viewbox": "76.65,43.45,77.25,43.05", "bounded": 1
    })
    global _LAST_GEOCODE_AT
    try:
        # Nominatim usage policy: keep requests at or below one per second.
        wait = 1.05 - (time.time() - _LAST_GEOCODE_AT)
        if wait > 0:
            time.sleep(wait)
        req = urllib.request.Request(
            "https://nominatim.openstreetmap.org/search?" + params,
            headers={"User-Agent": "MiniTaxi-student-project/1.0 (address search)"})
        with urllib.request.urlopen(req, timeout=5) as response:
            results = json.loads(response.read().decode("utf-8"))
        _LAST_GEOCODE_AT = time.time()
        if not results:
            _GEOCODE_CACHE[cache_key] = None
            return None
        result = results[0]
        place = {"id": "custom", "name": address, "district": "Almaty",
                 "lat": float(result["lat"]), "lng": float(result["lon"])}
        _GEOCODE_CACHE[cache_key] = place
        return place
    except Exception:
        return None

# Fare (KZT)
ROAD_FACTOR = 1.35          # roads are longer than a straight line
# Driver earnings: platform commission
PLATFORM_COMMISSION_RATE = 0.10

# Prices live in the FARE_RULES table, so the admin can change them.
# These are the starting values for a new database (migration 005).
DEFAULT_FARE_RULES = [
    # rule_key, name, kind, amount, applies_to
    ("base", "Base fare", "fixed", 500, "Every ride"),
    ("per_km", "Price per km", "per_km", 140, "Every km of the route (straight line x 1.35)"),
    ("minimum", "Minimum fare", "minimum", 800, "If the ride costs less, the passenger pays this"),
    ("mountain", "Mountain surcharge", "surcharge", 600, "Pickup or drop-off at Medeu or Shymbulak"),
    ("airport", "Airport surcharge", "surcharge", 400, "Pickup or drop-off at Almaty Airport"),
    ("night", "Night fare", "multiplier", 1.2, "23:00 - 06:00"),
    ("rush", "Rush hour", "multiplier", 1.1, "07:00 - 10:00 and 17:00 - 20:00 on weekdays"),
    # live conditions (migration 007): see the CONDITIONS table below
    ("traffic_moderate", "Moderate traffic", "multiplier", 1.15, "Admin sets city traffic to Moderate"),
    ("traffic_heavy", "Heavy traffic", "multiplier", 1.3, "Admin sets city traffic to Heavy"),
    ("accident", "Accident in the area", "multiplier", 1.2, "Accident in the district of the pickup or drop-off"),
    ("rain", "Rain", "multiplier", 1.1, "It is raining in Almaty (live weather)"),
    ("snow", "Snow", "multiplier", 1.25, "It is snowing in Almaty (live weather)"),
    # car classes (migration 011): not an extra charge, so not part of the x2 limit
    ("class_comfort", "Comfort class", "multiplier", 1.3, "Comfort car (Camry, Sonata, K5): more space, newer car"),
    ("class_minivan", "Minivan class", "multiplier", 1.6, "Minivan for up to 6 people or a lot of luggage"),
    ("class_business", "Business class", "multiplier", 2.0, "Business car (Lexus ES): leather seats, drivers rated 4.8+"),
]
CORE_RULES = ("base", "per_km", "minimum", "class_comfort", "class_minivan", "class_business")   # always on: cannot be switched off

# Car classes (Student 2, migration 011). The class belongs to the car (CARS.car_class),
# a ride gets its class through car_id, so it is not stored twice.
CAR_CLASSES = {
    "economy": {"name": "Economy", "seats": 4, "rule": None},
    "comfort": {"name": "Comfort", "seats": 4, "rule": "class_comfort"},
    "minivan": {"name": "Minivan", "seats": 6, "rule": "class_minivan"},
    "business": {"name": "Business", "seats": 4, "rule": "class_business"},   # migration 012
}
COMFORT_MODELS = ("Toyota Camry 70", "Kia K5", "Hyundai Sonata")
DEMO_MINIVAN = (2, "455 MNV 02", "Hyundai Staria", "black", "minivan")   # driver 2 has a second car
DEMO_BUSINESS = (4, "100 LXS 02", "Lexus ES 250", "black", "business")   # driver 4 (rating 4.9) has a second car
BUSINESS_MIN_RATING = 4.8          # only top drivers may drive Business


def load_fare_rules(con):
    """All fare rules from the database as {rule_key: row}."""
    return {r["rule_key"]: dict(r) for r in con.execute("SELECT * FROM fare_rules")}


def insert_default_fares(con):
    con.executemany("""INSERT OR IGNORE INTO fare_rules(rule_key, name, kind, amount, applies_to)
                       VALUES (?,?,?,?,?)""", DEFAULT_FARE_RULES)


# ---------------------------------------------------------------------------
# Live conditions: traffic and accidents are set by the admin, the weather comes
# from the internet (Open-Meteo, free, no key) or is set by the admin. They are
# stored in the CONDITIONS table (migration 007). Each one has a multiplier in FARE_RULES.
# ---------------------------------------------------------------------------
TRAFFIC_LEVELS = ("free", "moderate", "heavy")
WEATHER_MODES = ("auto", "clear", "rain", "snow")
DISTRICTS = sorted({p["district"] for p in PLACES})
MAX_SURGE = 2.0                 # all multipliers together never raise a price more than x2
ALMATY_LAT, ALMATY_LNG = 43.2389, 76.8897
WEATHER_TTL = 600               # ask the weather service at most once per 10 minutes
_weather_cache = {"at": 0.0, "data": None}
DEFAULT_CONDITIONS = {"traffic": "free", "accident_district": "", "weather_mode": "auto"}


def insert_default_conditions(con):
    con.executemany("INSERT OR IGNORE INTO conditions(key, value) VALUES (?,?)", list(DEFAULT_CONDITIONS.items()))


def weather_kind(code, rain_mm, snow_cm):
    """WMO weather code from Open-Meteo -> 'snow', 'rain' or 'clear'."""
    if snow_cm > 0 or code in (71, 73, 75, 77, 85, 86):
        return "snow"
    if rain_mm > 0 or code in (51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82, 95, 96, 99):
        return "rain"
    return "clear"


def fetch_weather():
    """Real weather in Almaty. Never raises: if the service is not available the weather is 'clear'.
    Set WEATHER_AUTO=0 to switch this off (the tests do)."""
    if os.environ.get("WEATHER_AUTO", "1") != "1":
        return {"kind": "clear", "temp": None, "ok": False}
    now = time.time()
    if _weather_cache["data"] is not None and now - _weather_cache["at"] < WEATHER_TTL:
        return _weather_cache["data"]
    url = ("https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s"
           "&current=temperature_2m,rain,snowfall,weather_code" % (ALMATY_LAT, ALMATY_LNG))
    try:
        with urllib.request.urlopen(url, timeout=3) as r:
            cur = json.load(r)["current"]
        data = {"kind": weather_kind(cur.get("weather_code") or 0, cur.get("rain") or 0, cur.get("snowfall") or 0),
                "temp": cur.get("temperature_2m"), "ok": True}
        _weather_cache.update(at=now, data=data)
    except Exception:
        data = {"kind": "clear", "temp": None, "ok": False}
        _weather_cache.update(at=now - WEATHER_TTL + 60, data=data)   # try again in a minute
    return data


def current_conditions(con):
    """What prices are based on right now."""
    stored = dict(DEFAULT_CONDITIONS)
    stored.update({r[0]: r[1] for r in con.execute("SELECT key, value FROM conditions")})
    mode = stored["weather_mode"]
    if mode == "auto":
        w = fetch_weather()
        weather, source, temp = w["kind"], ("internet" if w["ok"] else "unavailable"), w["temp"]
    else:
        weather, source, temp = mode, "admin", None
    return {"traffic": stored["traffic"], "accident_district": stored["accident_district"],
            "weather": weather, "weather_mode": mode, "weather_source": source, "temp": temp}


OSRM_URL = "https://router.project-osrm.org/route/v1/driving/%s,%s;%s,%s?overview=full&geometries=geojson"
ROUTE_RETRY_SEC = 60        # after a failed request to the routing service, try again after this many seconds
_route_cache = {}           # (from name, to name) -> {"at", "ok", "data"}


def fetch_road_route(a, b):
    """Road route between two places (dicts with name/lat/lng).

    Uses the free OSRM service (OpenStreetMap data, no API key), so the line follows real streets like in Yandex Maps.
    The result is cached. If the service is down (or ROUTING_AUTO=0, as in the tests) we return a straight line,
    flagged source="straight", so the page still works."""
    key = (a["name"], b["name"])
    hit = _route_cache.get(key)
    if hit and (hit["ok"] or time.time() - hit["at"] < ROUTE_RETRY_SEC):
        return hit["data"]
    km = haversine_km(a, b) * ROAD_FACTOR
    data = {"points": [[a["lat"], a["lng"]], [b["lat"], b["lng"]]], "km": round(km, 1),
            "min": max(5, round(km / 28 * 60 + 4)), "source": "straight"}
    ok = False
    if os.environ.get("ROUTING_AUTO", "1") == "1":
        try:
            url = OSRM_URL % (a["lng"], a["lat"], b["lng"], b["lat"])
            req = urllib.request.Request(url, headers={"User-Agent": "MiniTaxi-student-project"})
            with urllib.request.urlopen(req, timeout=4) as resp:
                r = json.loads(resp.read().decode())["routes"][0]
            data = {"points": [[lat, lng] for lng, lat in r["geometry"]["coordinates"]],
                    "km": round(r["distance"] / 1000, 1), "min": max(1, round(r["duration"] / 60)),
                    "source": "road"}
            ok = True
        except Exception:
            ok = False
    _route_cache[key] = {"at": time.time(), "ok": ok, "data": data}
    return data


def driver_start_place(db, ride, pickup):
    """There is no GPS in this project, so the driver's position is simulated: where his last finished ride ended,
    or a fixed point of the city for a driver without history. It is never the pickup point itself."""
    row = db.execute("""SELECT dropoff_address FROM rides WHERE driver_id=? AND status='completed' AND ride_id<>?
                        ORDER BY ride_id DESC LIMIT 1""", (ride["driver_id"], ride["ride_id"])).fetchone()
    place = PLACE_BY_NAME.get(row["dropoff_address"]) if row else None
    if place is None:
        place = PLACES[(ride["driver_id"] * 5) % len(PLACES)]
    if place["name"] == pickup["name"]:
        place = PLACES[(PLACES.index(place) + 1) % len(PLACES)]
    return place


def haversine_km(a, b):
    r = 6371.0
    dlat = math.radians(b["lat"] - a["lat"])
    dlng = math.radians(b["lng"] - a["lng"])
    h = (math.sin(dlat / 2) ** 2
         + math.cos(math.radians(a["lat"])) * math.cos(math.radians(b["lat"])) * math.sin(dlng / 2) ** 2)
    return 2 * r * math.asin(math.sqrt(h))


def quote(pickup_name, dropoff_name, when=None, rules=None, conditions=None, car_class="economy", eco_only=False):
    """Price of a ride, calculated from the FARE_RULES table, with a line for every charge.
    conditions = current_conditions(...) adds traffic / accident / weather. Without it only the
    time-based rules apply (used for old demo rides and in tests).
    car_class: economy / comfort / minivan / business. Comfort and Minivan multiply the whole price,
    the minimum fare too, after the extra charges (the x2 limit is only for extra charges)."""
    if car_class not in CAR_CLASSES:
        raise ValueError("Car class must be Economy, Comfort, Minivan or Business")
    a, b = resolve_place(pickup_name), resolve_place(dropoff_name)
    if not a or not b:
        raise ValueError("Address not found. Enter a valid address in Almaty and try again.")
    if a is b:
        raise ValueError("Pickup and drop-off are the same place")
    when = when or now_local()
    rules = rules or load_fare_rules(get_db())
    on = lambda k: k in rules and rules[k]["active"]

    km = haversine_km(a, b) * ROAD_FACTOR
    lines = []   # what the passenger sees: every part of the price

    def add(key, label, kzt):
        lines.append({"rule": key, "label": label, "kzt": int(round(kzt))})

    add("base", rules["base"]["name"], rules["base"]["amount"])
    add("per_km", f"{round(km, 1)} km x {rules['per_km']['amount']:g} ₸", km * rules["per_km"]["amount"])
    price = rules["base"]["amount"] + km * rules["per_km"]["amount"]

    mountain = a["id"] in ("medeu", "shymbulak") or b["id"] in ("medeu", "shymbulak")
    airport = "airport" in (a["id"], b["id"])
    if mountain and on("mountain"):
        add("mountain", rules["mountain"]["name"], rules["mountain"]["amount"])
        price += rules["mountain"]["amount"]
    if airport and on("airport"):
        add("airport", rules["airport"]["name"], rules["airport"]["amount"])
        price += rules["airport"]["amount"]

    night = when.hour >= 23 or when.hour < 6
    rush = when.weekday() < 5 and (7 <= when.hour < 10 or 17 <= when.hour < 20)
    steps = [("night", night), ("rush", rush)]
    if conditions:
        acc = conditions.get("accident_district") or ""
        steps += [("traffic_moderate", conditions.get("traffic") == "moderate"),
                  ("traffic_heavy", conditions.get("traffic") == "heavy"),
                  ("accident", bool(acc) and acc in (a["district"], b["district"])),
                  ("rain", conditions.get("weather") == "rain"),
                  ("snow", conditions.get("weather") == "snow")]
    total_factor, applied = 1.0, []
    for key, applies in steps:
        if applies and on(key):
            factor = min(rules[key]["amount"], MAX_SURGE / total_factor)   # never more than x2 in total
            if factor <= 1.0:
                continue
            add(key, f"{rules[key]['name']} x{round(factor, 2):g}", price * (factor - 1))
            price *= factor
            total_factor *= factor
            applied.append(key)

    class_rule = CAR_CLASSES[car_class]["rule"]
    class_factor = rules[class_rule]["amount"] if class_rule and class_rule in rules else 1.0
    if class_factor > 1.0:
        add(class_rule, f"{rules[class_rule]['name']} x{class_factor:g}", price * (class_factor - 1))
        price *= class_factor

    # Эко-наценка 10% за выбор экологичного автомобиля (применяется для economy и comfort)
    if eco_only and car_class in ["economy", "comfort"]:
        eco_surcharge = price * 0.10
        add("eco_surcharge", "🌱 Eco surcharge (10% green contribution)", eco_surcharge)
        price += eco_surcharge

    rounded = int(round(price / 10.0)) * 10
    minimum = rules["minimum"]["amount"] * class_factor
    if rounded < minimum:
        add("minimum", f"{rules['minimum']['name']} {minimum:g} ₸", minimum - sum(l["kzt"] for l in lines))
        rounded = int(minimum)
    elif rounded != sum(l["kzt"] for l in lines):
        lines.append({"rule": None, "label": "Rounded to 10 ₸", "kzt": rounded - sum(l["kzt"] for l in lines)})

    # Travel time: ~28 km/h on free roads; traffic, an accident on the route and bad weather slow it down
    speed = 28.0
    if conditions:
        speed = {"moderate": 21.0, "heavy": 16.0}.get(conditions.get("traffic"), 28.0)
        if acc and acc in (a["district"], b["district"]):
            speed *= 0.85
        speed *= {"rain": 0.9, "snow": 0.75}.get(conditions.get("weather"), 1.0)
    minutes_free = max(5, int(round(km / 28 * 60 + 4)))
    minutes = max(5, int(round(km / speed * 60 + 4)))

    return {
        "distance_km": round(km, 1),
        "minutes": minutes,
        "minutes_free_roads": minutes_free,
        "traffic_delay_min": minutes - minutes_free,
        "price": rounded,
        "lines": lines,
        "night": night and on("night"),
        "rush": rush and on("rush"),
        "mountain": mountain and on("mountain"),
        "airport": airport and on("airport"),
        "extras": applied,
        "car_class": car_class,
        "eco_only": eco_only,
    }



ALMATY_TZ = timezone(timedelta(hours=5))   # Kazakhstan is UTC+5 all year


def now_local():
    """Current time in Almaty. The server (Render) runs in UTC, so a plain datetime.now() is 5 hours behind:
    rush hour and night fare would start at the wrong time."""
    return datetime.now(ALMATY_TZ).replace(tzinfo=None)


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def rows(cur):
    return [dict(r) for r in cur.fetchall()]


def migrate_eco_cars(con):
    """Migration for Eco cars (CO2 tracking)."""
    cols = [r[1] for r in con.execute("PRAGMA table_info(cars)")]
    if "is_eco" not in cols:
        con.execute("ALTER TABLE cars ADD COLUMN is_eco INTEGER NOT NULL DEFAULT 0")
        con.execute("UPDATE cars SET is_eco=1 WHERE model LIKE '%Elantra%' OR model LIKE '%Onix%'")
        con.commit()


def init_db(force=False):
    if force and os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    fresh = not os.path.exists(DB_PATH)
    con = sqlite3.connect(DB_PATH)
    con.execute("PRAGMA foreign_keys = ON")
    with open(SCHEMA_PATH, encoding="utf-8") as f:
        con.executescript(f.read())
    # Migration 007 compatibility: older schema.sql files may not define CONDITIONS.
    # Create it before seed()/insert_default_conditions() so existing databases upgrade safely.
    con.execute("""
        CREATE TABLE IF NOT EXISTS conditions (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TEXT
        )
    """)
    if fresh:
        seed(con)
        seed_trip_times(con)
        seed_car_classes(con)
        seed_business_car(con)
    else:
        migrate_auth(con)
        migrate_shifts(con)
        insert_default_fares(con)   # migration 005: fills fare_rules once (and the new condition prices)
        insert_default_conditions(con)   # migration 007
    migrate_review_timestamp(con)   # migration 008: original review submission time
    migrate_ride_tips(con)          # migration 009: optional passenger tips
    migrate_ride_status(con)        # migration 010: in_progress status, trip start and finish time
    migrate_car_class(con)          # migration 011: Economy / Comfort / Minivan
    migrate_business_class(con)     # migration 012: Business
    migrate_eco_cars(con)           # Eco cars migration (CO2 tracking)
    # migration 013 (scheduled_rides) is a new table: schema.sql creates it with CREATE TABLE IF NOT EXISTS
    seed_schedule(con)
    insert_default_fares(con)       # adds the class prices to an old database
    insert_default_promos(con)      # migration 015: starting promo codes (tables come from schema.sql)
    con.commit()
    con.close()


def migrate_auth(con):
    """Upgrade an existing taxi.db: password_hash / ride_rating columns (migration 001),
    drivers.email (migration 002), and give users without a password the demo password."""
    def cols(table):
        return [r[1] for r in con.execute(f"PRAGMA table_info({table})")]
    for table in ("passengers", "drivers"):
        if "password_hash" not in cols(table):
            con.execute(f"ALTER TABLE {table} ADD COLUMN password_hash TEXT")
        con.execute(f"UPDATE {table} SET password_hash=? WHERE password_hash IS NULL OR password_hash=''",
                    (generate_password_hash(DEMO_PASSWORD),))
    if "ride_rating" not in cols("rides"):
        con.execute("ALTER TABLE rides ADD COLUMN ride_rating INTEGER CHECK (ride_rating BETWEEN 1 AND 5)")
    if "ride_comment" not in cols("rides"):
        con.execute("""ALTER TABLE rides ADD COLUMN ride_comment TEXT CHECK (ride_comment IS NULL OR length(ride_comment) <= 1000) """)
    if "feedback_tags" not in cols("rides"):
        con.execute("ALTER TABLE rides ADD COLUMN feedback_tags TEXT")
    if "email" not in cols("drivers"):
        con.execute("ALTER TABLE drivers ADD COLUMN email TEXT")
        con.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_drivers_email ON drivers(email)")
        for phone, mail in DEMO_DRIVER_EMAILS.items():
            con.execute("UPDATE drivers SET email=? WHERE phone=?", (mail, phone))


def migrate_review_timestamp(con):
    """Migration 008: store the original submission time for each ride review."""
    cols = [r[1] for r in con.execute("PRAGMA table_info(rides)")]
    if "rated_at" not in cols:
        con.execute("ALTER TABLE rides ADD COLUMN rated_at TEXT")



def migrate_ride_tips(con):
    """Migration 009: store optional tips separately from the ride fare."""
    con.execute("""
        CREATE TABLE IF NOT EXISTS ride_tips (
            tip_id INTEGER PRIMARY KEY AUTOINCREMENT,
            ride_id INTEGER NOT NULL UNIQUE REFERENCES rides(ride_id),
            amount INTEGER NOT NULL CHECK (amount BETWEEN 1 AND 100000),
            created_at TEXT NOT NULL
        )
    """)


def seed_car_classes(con):
    """Migration 011 demo data: comfort models get the Comfort class, driver 2 gets a minivan as a second car."""
    con.execute(f"UPDATE cars SET car_class='comfort' WHERE model IN ({','.join('?' * len(COMFORT_MODELS))})",
                COMFORT_MODELS)
    if con.execute("SELECT 1 FROM drivers WHERE driver_id=?", (DEMO_MINIVAN[0],)).fetchone():
        con.execute("""INSERT OR IGNORE INTO cars(driver_id, plate_number, model, color, car_class)
                       VALUES (?,?,?,?,?)""", DEMO_MINIVAN)


def seed_schedule(con):
    """Migration 013 demo data: Aigerim has a ride to the airport tomorrow at 06:00 (only if the table is empty)."""
    if con.execute("SELECT COUNT(*) FROM scheduled_rides").fetchone()[0]:
        return
    if not con.execute("SELECT 1 FROM passengers WHERE passenger_id=1").fetchone():
        return
    now = now_local()
    when = (now + timedelta(days=1)).replace(hour=6, minute=0, second=0, microsecond=0)
    rules = {r[0]: {"name": r[1], "kind": r[2], "amount": r[3], "active": r[5]} for r in
             con.execute("SELECT rule_key, name, kind, amount, applies_to, active FROM fare_rules")}
    try:
        price = quote("KBTU (59 Tole Bi St)", "Almaty Airport", when=when, rules=rules or None)["price"]
    except Exception:
        return
    con.execute("""INSERT INTO scheduled_rides(passenger_id, pickup_address, dropoff_address, car_class,
                                               pickup_at, price, created_at)
                   VALUES (1, 'KBTU (59 Tole Bi St)', 'Almaty Airport', 'economy', ?, ?, ?)""",
                (when.strftime("%Y-%m-%d %H:%M"), price, now.strftime("%Y-%m-%d %H:%M")))


def seed_business_car(con):
    """Migration 012 demo data: driver 4 gets a Lexus for the Business class."""
    if con.execute("SELECT 1 FROM drivers WHERE driver_id=?", (DEMO_BUSINESS[0],)).fetchone():
        con.execute("""INSERT OR IGNORE INTO cars(driver_id, plate_number, model, color, car_class)
                       VALUES (?,?,?,?,?)""", DEMO_BUSINESS)


def migrate_car_class(con):
    """Migration 011 (Student 2): CARS.car_class with a CHECK. Old cars become Economy,
    then the demo comfort cars and the demo minivan are set like in a new database."""
    cols = [r[1] for r in con.execute("PRAGMA table_info(cars)")]
    if "car_class" not in cols:
        con.execute("""ALTER TABLE cars ADD COLUMN car_class TEXT NOT NULL DEFAULT 'economy'
                       CHECK (car_class IN ('economy','comfort','minivan','business'))""")
        seed_car_classes(con)


def migrate_business_class(con):
    """Migration 012 (Student 2): the Business class. If the CARS table was made by migration 011
    with only three classes in the CHECK, the table is rebuilt once (SQLite can't change a CHECK)
    and all cars are copied. Then driver 4 gets the demo Lexus."""
    sql = con.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='cars'").fetchone()[0]
    if "'business'" not in sql:
        new_sql = re.sub(r"'minivan'\s*\)", "'minivan','business')", sql, count=1)
        new_sql = re.sub(r"CREATE TABLE\s+(IF NOT EXISTS\s+)?\"?cars\"?", "CREATE TABLE cars_new", new_sql, count=1)
        cols = ", ".join(r[1] for r in con.execute("PRAGMA table_info(cars)"))
        con.commit()
        con.execute("PRAGMA foreign_keys = OFF")
        con.execute(new_sql)
        con.execute(f"INSERT INTO cars_new ({cols}) SELECT {cols} FROM cars")
        con.execute("DROP TABLE cars")
        con.execute("ALTER TABLE cars_new RENAME TO cars")
        con.commit()
        con.execute("PRAGMA foreign_keys = ON")
    seed_business_car(con)


def seed_trip_times(con):
    """Demo data for migration 010: completed demo rides get a start and finish time
    (pickup 3-7 min after booking, trip 10-34 min), so the trip-time query has data."""
    con.execute("""UPDATE rides SET
        trip_started_at  = strftime('%Y-%m-%d %H:%M', start_time, '+' || (3 + ride_id % 5) || ' minutes'),
        trip_finished_at = strftime('%Y-%m-%d %H:%M', start_time, '+' || (3 + ride_id % 5 + 10 + (ride_id * 7) % 25) || ' minutes')
        WHERE status = 'completed' AND trip_started_at IS NULL""")


def migrate_ride_status(con):
    """Migration 010 (Student 2): the driver starts and finishes the ride.
    Adds 'in_progress' to the CHECK on rides.status and two columns: trip_started_at, trip_finished_at.
    SQLite can't change a CHECK with ALTER TABLE, so the table is rebuilt once and the data is copied."""
    sql = con.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='rides'").fetchone()[0]
    if "'in_progress'" not in sql:
        new_sql = re.sub(r"CHECK\s*\(\s*status\s+IN\s*\(\s*'requested'\s*,\s*'completed'\s*,\s*'cancelled'\s*\)\s*\)",
                         "CHECK (status IN ('requested','in_progress','completed','cancelled'))", sql)
        new_sql = re.sub(r"CREATE TABLE\s+(IF NOT EXISTS\s+)?\"?rides\"?", "CREATE TABLE rides_new", new_sql, count=1)
        end = new_sql.rstrip().rfind(")")            # the last ")" closes the column list
        new_sql = new_sql[:end].rstrip() + """,
    trip_started_at  TEXT,
    trip_finished_at TEXT,
    CHECK (trip_finished_at IS NULL OR trip_started_at IS NULL OR trip_finished_at >= trip_started_at)
)"""
        cols = ", ".join(r[1] for r in con.execute("PRAGMA table_info(rides)"))
        con.commit()
        con.execute("PRAGMA foreign_keys = OFF")
        con.execute(new_sql)
        con.execute(f"INSERT INTO rides_new ({cols}) SELECT {cols} FROM rides")
        con.execute("DROP TABLE rides")
        con.execute("ALTER TABLE rides_new RENAME TO rides")
        con.execute("CREATE INDEX IF NOT EXISTS idx_rides_passenger ON rides(passenger_id)")
        con.execute("CREATE INDEX IF NOT EXISTS idx_rides_driver ON rides(driver_id)")
        con.commit()
        con.execute("PRAGMA foreign_keys = ON")
    cols = [r[1] for r in con.execute("PRAGMA table_info(rides)")]
    for col in ("trip_started_at", "trip_finished_at"):
        if col not in cols:
            con.execute(f"ALTER TABLE rides ADD COLUMN {col} TEXT")


def migrate_shifts(con):
    """Migration 004 on an existing taxi.db: schema.sql has just created driver_shifts.
    If it is still empty, put every driver online once, so booking keeps working."""
    if con.execute("SELECT COUNT(*) FROM driver_shifts").fetchone()[0] == 0:
        con.execute("""INSERT INTO driver_shifts(driver_id, started_at)
                       SELECT driver_id, ? FROM drivers""", (now_local().strftime("%Y-%m-%d %H:%M"),))


def seed(con):
    rnd = random.Random(2026)
    insert_default_fares(con)
    insert_default_conditions(con)
    con.row_factory = sqlite3.Row
    fare_rules = load_fare_rules(con)
    passengers = [
        ("Aigerim Seitova", "+7 701 214 55 10", "aigerim.s@mail.kz", "2026-03-02"),
        ("Daniyar Abenov", "+7 705 330 12 87", "daniyar.abenov@gmail.com", "2026-04-15"),
        ("Madina Zhumabayeva", "+7 747 902 44 31", "madina.zh@mail.ru", "2026-05-09"),
        ("Arman Kassymov", "+7 777 118 60 02", "arman.kassymov@gmail.com", "2026-06-21"),
        ("Aliya Nurlanova", "+7 708 645 73 19", "aliya.n@inbox.kz", "2026-07-03"),
        ("Timur Kim", "+7 702 581 09 66", "timur.kim@gmail.com", "2026-08-11"),
        ("Sabina Utegen", "+7 771 403 28 75", "sabina.u@mail.kz", "2026-09-01"),
        ("Yerlan Omarov", "+7 776 290 31 48", "yerlan.o@mail.kz", "2026-09-18"),
    ]
    demo_hash = generate_password_hash(DEMO_PASSWORD)
    con.executemany(
        "INSERT INTO passengers(full_name, phone, email, registration_date, password_hash) VALUES (?,?,?,?,?)",
        [p + (demo_hash,) for p in passengers])

    drivers = [
        ("Bauyrzhan Tulegenov", "+7 701 555 20 11", "bauyrzhan.t@taxi.kz", "AA 0412776", 4.9),
        ("Nursultan Issayev", "+7 707 412 87 30", "nursultan.i@taxi.kz", "AB 1180934", 4.8),
        ("Yerzhan Mussin", "+7 775 300 64 92", "yerzhan.m@taxi.kz", "AA 0938125", 4.7),
        ("Gulnara Akhmetova", "+7 702 909 15 43", "gulnara.a@taxi.kz", "AC 2203418", 4.9),
        ("Ruslan Pak", "+7 747 616 02 58", "ruslan.p@taxi.kz", "AB 0771260", 4.6),
        ("Askhat Baizhanov", "+7 778 140 39 07", "askhat.b@taxi.kz", "AA 1546603", 4.5),
    ]
    con.executemany(
        "INSERT INTO drivers(full_name, phone, email, license_number, rating, password_hash) VALUES (?,?,?,?,?,?)",
        [d + (demo_hash,) for d in drivers])

    # Driver 3 has two cars: the Section 3 example of why CARS is separate
    cars = [
        (1, "512 AKM 02", "Toyota Camry 70", "white"),
        (2, "087 BTR 02", "Hyundai Elantra", "silver"),
        (3, "730 ALM 02", "Chevrolet Cobalt", "white"),
        (3, "264 KZA 02", "Kia K5", "black"),
        (4, "901 MDS 02", "Hyundai Sonata", "blue"),
        (5, "345 NRT 02", "Toyota Corolla", "grey"),
        (6, "618 ZHA 02", "Chevrolet Onix", "white"),
    ]
    con.executemany(
        "INSERT INTO cars(driver_id, plate_number, model, color) VALUES (?,?,?,?)", cars)

    car_ids_by_driver = {}
    for i, c in enumerate(cars, start=1):
        car_ids_by_driver.setdefault(c[0], []).append(i)

    names = [p["name"] for p in PLACES]
    weights = [6 if p["id"] in ("airport", "mega", "esentai", "dostyk", "kbtu", "satbayev", "kaznu", "almaty2")
               else 2 for p in PLACES]
    now = now_local()
    start = now - timedelta(days=58)
    for _ in range(64):
        pickup = rnd.choices(names, weights)[0]
        dropoff = rnd.choices(names, weights)[0]
        while dropoff == pickup:
            dropoff = rnd.choices(names, weights)[0]
        when = start + timedelta(minutes=rnd.randint(0, 56 * 24 * 60))
        when = when.replace(hour=rnd.choice([7, 8, 9, 12, 13, 17, 18, 19, 20, 22]), second=0, microsecond=0)
        if when > now - timedelta(hours=2):
            when = now - timedelta(hours=rnd.randint(3, 48))
        driver_id = rnd.randint(1, 6)
        car_id = rnd.choice(car_ids_by_driver[driver_id])
        q = quote(pickup, dropoff, when, fare_rules)
        status = rnd.choices(["completed", "cancelled"], [10, 1])[0]
        cur = con.execute(
            """INSERT INTO rides(passenger_id, driver_id, car_id, pickup_address, dropoff_address,
                                 start_time, status, price) VALUES (?,?,?,?,?,?,?,?)""",
            (rnd.randint(1, 8), driver_id, car_id, pickup, dropoff,
             when.strftime("%Y-%m-%d %H:%M"), status, q["price"]))
        if status == "completed":
            ride_id = cur.lastrowid
            paid_at = (when + timedelta(minutes=q["minutes"])).strftime("%Y-%m-%d %H:%M")
            method = rnd.choices(["card", "cash"], [3, 2])[0]
            if method == "card" and rnd.random() < 0.08:
                # card failed → later paid in cash (that's why PAYMENTS is a separate table)
                con.execute("""INSERT INTO payments(ride_id, amount, method, payment_status, paid_at)
                               VALUES (?,?,?,?,?)""", (ride_id, q["price"], "card", "failed", paid_at))
                method = "cash"
            con.execute("""INSERT INTO payments(ride_id, amount, method, payment_status, paid_at)
                           VALUES (?,?,?,?,?)""", (ride_id, q["price"], method, "paid", paid_at))

    # Driver shifts: 14 days of history, then drivers 1-5 online now, driver 6 offline
    for driver_id in range(1, 7):
        for days_ago in range(14, 0, -1):
            if rnd.random() < 0.75:
                day = (now - timedelta(days=days_ago)).replace(minute=0, second=0, microsecond=0)
                started = day.replace(hour=rnd.choice([7, 8, 9, 10, 14]))
                ended = started + timedelta(hours=rnd.randint(4, 10))
                con.execute("INSERT INTO driver_shifts(driver_id, started_at, ended_at) VALUES (?,?,?)",
                            (driver_id, started.strftime("%Y-%m-%d %H:%M"), ended.strftime("%Y-%m-%d %H:%M")))
    for driver_id in range(1, 6):
        con.execute("INSERT INTO driver_shifts(driver_id, started_at) VALUES (?,?)",
                    (driver_id, (now - timedelta(hours=2)).strftime("%Y-%m-%d %H:%M")))

    # Saved places of the demo passenger Aigerim (passenger 1)
    con.executemany("""INSERT INTO saved_places(passenger_id, label, address, icon, created_at)
                       VALUES (1, ?, ?, ?, ?)""",
                    [("Home", "Sairan Lake", "home", "2026-09-01 10:00"),
                     ("University", "KBTU (59 Tole Bi St)", "study", "2026-09-01 10:01"),
                     ("Gym", "Esentai Mall", "heart", "2026-10-12 19:30")])


# ---------------------------------------------------------------------------
# Roles & access control (Section 9)
#
#   passenger: books rides, sees and cancels only their own rides
#   driver:    sees only rides assigned to them, completes them, records payment
#   admin:     sees all tables and reports, adds drivers and cars
#
# Login gives a signed token (no extra table needed, schema stays 5 tables).
# The browser keeps it per tab, so you can open a passenger tab and a driver
# tab side by side.
# ---------------------------------------------------------------------------
from functools import wraps

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

SECRET_PATH = os.path.join(BASE_DIR, ".secret")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")
TOKEN_MAX_AGE = 12 * 3600  # 12 hours


def _secret():
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    if not os.path.exists(SECRET_PATH):
        with open(SECRET_PATH, "w") as f:
            f.write(os.urandom(24).hex())
    with open(SECRET_PATH) as f:
        return f.read().strip()


signer = URLSafeTimedSerializer(_secret(), salt="minitaxi-auth")


def current_user():
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return None
    try:
        return signer.loads(header[7:], max_age=TOKEN_MAX_AGE)
    except (BadSignature, SignatureExpired):
        return None


def require(*roles):
    """Decorator: only these roles may call the endpoint."""
    def deco(fn):
        @wraps(fn)
        def wrapper(*a, **kw):
            user = current_user()
            if not user:
                return bad("Please log in", 401)
            if user["role"] not in roles:
                return bad("Access denied for role: " + user["role"], 403)
            g.user = user
            return fn(*a, **kw)
        return wrapper
    return deco


def digits(phone):
    return re.sub(r"\D", "", phone or "")



PHONE_RE = re.compile(r"^\+?7[\s\-]?\d{3}[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}$")
PLATE_RE = re.compile(r"^\d{3}\s?[A-Z]{3}\s?\d{2}$")


def bad(msg, code=400):
    return jsonify({"error": msg}), code


def body():
    return request.get_json(silent=True) or {}


def now_str():
    return now_local().strftime("%Y-%m-%d %H:%M")


ACTIVE_STATUSES = ("requested", "in_progress")   # a ride is active until it is completed or cancelled

RIDE_SELECT = """
SELECT r.*, p.full_name AS passenger_name, p.phone AS passenger_phone,
       d.full_name AS driver_name, d.phone AS driver_phone, d.rating AS driver_rating,
       c.model AS car_model, c.plate_number, c.color AS car_color, c.car_class, c.is_eco,
       (SELECT payment_status FROM payments x WHERE x.ride_id = r.ride_id
          ORDER BY x.payment_id DESC LIMIT 1) AS last_payment_status,
       (SELECT method FROM payments x WHERE x.ride_id = r.ride_id
          ORDER BY x.payment_id DESC LIMIT 1) AS last_payment_method
FROM rides r
JOIN passengers p ON p.passenger_id = r.passenger_id
JOIN drivers d    ON d.driver_id    = r.driver_id
JOIN cars c       ON c.car_id       = r.car_id
"""

def load_owned_ride(ride_id):
    """Return (ride, error). Passengers/drivers may touch only their own rides."""
    ride = get_db().execute("SELECT * FROM rides WHERE ride_id=?", (ride_id,)).fetchone()
    if not ride:
        return None, bad("Ride not found", 404)
    u = g.user
    if u["role"] == "passenger" and ride["passenger_id"] != u["id"]:
        return None, bad("This is not your ride", 403)
    if u["role"] == "driver" and ride["driver_id"] != u["id"]:
        return None, bad("This ride is not assigned to you", 403)
    return ride, None


def has_paid(ride_id):
    return get_db().execute(
        "SELECT 1 FROM payments WHERE ride_id=? AND payment_status='paid'", (ride_id,)).fetchone() is not None



def recalc_driver_rating(driver_id, commit=True):
    """drivers.rating = average of the driver's ride ratings (one decimal)."""
    db = get_db()
    db.execute("""
        UPDATE drivers
        SET rating = COALESCE(
            (SELECT ROUND(AVG(ride_rating), 1)
             FROM rides
             WHERE rides.driver_id = drivers.driver_id
               AND ride_rating IS NOT NULL),
            rating)
        WHERE driver_id = ?""", (driver_id,))
    if commit:
        db.commit()
    
@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.get("/api/places")
def api_places():
    return jsonify(PLACES)


@app.get("/api/address-search")
def api_address_search():
    """Search real OSM addresses/places in Almaty via Photon (Komoot).

    Called as the passenger types. Results are restricted to the Almaty area and
    cached so the selected label can be resolved by the fare calculation.
    """
    query = (request.args.get("q") or "").strip()
    if len(query) < 3 or len(query) > 160:
        return jsonify({"results": []})
    params = urllib.parse.urlencode({
        "q": query, "limit": 8, "lang": "ru",
        "lat": 43.2383, "lon": 76.945,
        "bbox": "76.6,43.0,77.4,43.5"
    })
    try:
        req = urllib.request.Request(
            "https://photon.komoot.io/api/?" + params,
            headers={"User-Agent": "MiniTaxi-student-project/1.0 (Almaty address search)"})
        with urllib.request.urlopen(req, timeout=8) as response:
            found = json.loads(response.read().decode("utf-8"))
        results = []
        for feature in found.get("features", []):
            props = feature.get("properties", {})
            coords = feature.get("geometry", {}).get("coordinates", [])
            if len(coords) < 2:
                continue
            # Build a readable address while retaining the provider's full label.
            parts = [props.get(k) for k in ("street", "housenumber", "name", "district", "city") if props.get(k)]
            label = ", ".join(dict.fromkeys(str(x) for x in parts)) or props.get("name")
            if not label:
                continue
            lat, lng = float(coords[1]), float(coords[0])
            place = {"id": "custom", "name": label, "district": props.get("district", "Almaty"), "lat": lat, "lng": lng}
            _GEOCODE_CACHE[label.casefold()] = place
            results.append({"name": label, "lat": lat, "lng": lng})
        return jsonify({"results": results})
    except Exception:
        return jsonify({"results": [], "error": "Address search is temporarily unavailable. Try again."}), 502


def free_cars(db, car_class):
    """Cars of this class whose driver is online and not on a ride right now."""
    return db.execute("""
        SELECT COUNT(*) FROM cars c JOIN drivers d ON d.driver_id = c.driver_id
        WHERE c.car_class = ?
          AND (c.car_class <> 'business' OR d.rating >= ?)
          AND EXISTS (SELECT 1 FROM driver_shifts s WHERE s.driver_id=c.driver_id AND s.ended_at IS NULL)
          AND NOT EXISTS (SELECT 1 FROM rides r WHERE r.driver_id=c.driver_id AND r.status IN ('requested','in_progress'))
    """, (car_class, BUSINESS_MIN_RATING)).fetchone()[0]


@app.post("/api/quote")
@require("passenger", "driver", "admin")
def api_quote():
    b = body()
    try:
        passenger_id = None
        if hasattr(g, 'user') and g.user:
            # В вашем приложении ID юзера хранится под ключом "id"
            passenger_id = g.user.get("id")

        completed_rides = 0
        if passenger_id:
            db_conn = get_db() if 'get_db' in globals() else db.get_db()
            res = db_conn.execute(
                "SELECT COUNT(*) FROM rides WHERE passenger_id = ? AND status = 'completed'", 
                (passenger_id,)
            ).fetchone()
            if res:
                completed_rides = res[0]

        print(f"DEBUG: passenger_id={passenger_id}, completed_rides={completed_rides}")

        has_discount = completed_rides > 0 and completed_rides % 10 == 0

        db_conn = get_db() if 'get_db' in globals() else db.get_db()
        car_class = b.get("car_class") or "economy"
        eco_only = bool(b.get("eco_only", False)) # Считываем флаг Eco Ride с фронтенда
        
        cond, rules = current_conditions(db_conn), load_fare_rules(db_conn)
        # a scheduled ride (Student 2): price of the pickup time, without live traffic/weather and discount
        when = parse_local(b.get("pickup_at")) if b.get("pickup_at") else None
        if when:
            cond, has_discount = None, False
            
        q = quote(b.get("pickup"), b.get("dropoff"), when=when, rules=rules, conditions=cond, car_class=car_class, eco_only=eco_only)
        
        # price of the same route in every class, and how many free cars of that class are online now
        q["classes"] = []
        for key, c in CAR_CLASSES.items():
            price = quote(b.get("pickup"), b.get("dropoff"), when=when, rules=rules, conditions=cond, car_class=key, eco_only=eco_only)["price"]
            if has_discount:
                price -= round(price * 0.05)
            q["classes"].append({"key": key, "name": c["name"], "seats": c["seats"], "price": price,
                                 "free_cars": None if when else free_cars(db_conn, key)})
        
        q["completed_rides"] = completed_rides
        q["has_discount"] = has_discount

        if has_discount:
            original_price = q.get("price", 0)
            discount_amount = round(original_price * 0.05)
            q["price"] = original_price - discount_amount
            q["discount_amount"] = discount_amount

        # promo code (Student 4): only for a ride now, and only for a passenger
        code = (b.get("promo_code") or "").strip()
        if code and not when and g.user["role"] == "passenger":
            try:
                promo, pd = promo_discount(db_conn, passenger_id, code, q["price"])
                q["price"] -= pd
                q["promo"] = {"code": promo["code"], "discount": pd, "label": promo_label(promo)}
            except ValueError as e:
                q["promo_error"] = str(e)
        elif code and when:
            q["promo_error"] = "Promo codes work for a ride now, not for a ride booked for later"

        return jsonify(q)
    except ValueError as e:
        return bad(str(e))


@app.get("/api/demo-accounts")
def demo_accounts():
    """Demo only: a few accounts to click on the login screen."""
    db = get_db()
    return jsonify({
        "passengers": rows(db.execute("SELECT full_name, phone, email FROM passengers ORDER BY passenger_id LIMIT 3")),
        "drivers": rows(db.execute("SELECT full_name, phone, email FROM drivers ORDER BY driver_id LIMIT 3")),
        "admin_hint": ADMIN_PASSWORD if ADMIN_PASSWORD == "admin123" else None,
        "demo_password": DEMO_PASSWORD,
    })


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------
def issue(role, uid, name):
    token = signer.dumps({"role": role, "id": uid, "name": name})
    return jsonify({"token": token, "role": role, "id": uid, "name": name})


@app.post("/api/login")
def login():
    b = body()
    role = b.get("role")
    db = get_db()
    if role == "admin":
        if b.get("password") != ADMIN_PASSWORD:
            return bad("Wrong admin password", 401)
        return issue("admin", 0, "Admin")
    if role not in ("passenger", "driver"):
        return bad("Unknown role")
    table, key = ("passengers", "passenger_id") if role == "passenger" else ("drivers", "driver_id")
    ident = (b.get("login") or b.get("phone") or "").strip()
    password = b.get("password") or ""
    if not ident:
        return bad("Enter your email or phone number")
    if not password:
        return bad("Enter your password")
    if "@" in ident:
        r = db.execute(f"SELECT {key} AS id, full_name, password_hash FROM {table} WHERE lower(email)=lower(?)",
                       (ident,)).fetchone()
    else:
        want, r = digits(ident), None
        if len(want) >= 10:
            for row in db.execute(f"SELECT {key} AS id, full_name, phone, password_hash FROM {table}"):
                if digits(row["phone"])[-10:] == want[-10:]:
                    r = row
                    break
    if r and r["password_hash"] and check_password_hash(r["password_hash"], password):
        return issue(role, r["id"], r["full_name"])
    # same message for "no such user" and "wrong password": do not reveal which accounts exist
    return bad("Wrong email/phone or password", 401)


@app.post("/api/signup")
def signup():
    """A new passenger registers (row in PASSENGERS) and is logged in."""
    b = body()
    err = validate_passenger(b)
    if err:
        return err
    try:
        cur = get_db().execute(
            "INSERT INTO passengers(full_name, phone, email, registration_date, password_hash) VALUES (?,?,?,date('now'),?)",
            (b["full_name"].strip(), b["phone"].strip(), (b.get("email") or "").strip() or None,
             generate_password_hash(b["password"])))
        get_db().commit()
    except sqlite3.IntegrityError:
        return bad("A passenger with this phone or email already exists", 409)
    return issue("passenger", cur.lastrowid, b["full_name"].strip())


@app.get("/api/me")
@require("passenger", "driver", "admin")
def me():
    u, db = g.user, get_db()
    out = dict(u)
    if u["role"] == "passenger":
        p = db.execute("SELECT * FROM passengers WHERE passenger_id=?", (u["id"],)).fetchone()
        if not p:
            return bad("Account no longer exists", 401)
        out["profile"] = {k: v for k, v in dict(p).items() if k != "password_hash"}
        
        # Основная статистика поездок и потраченных денег
        stats = dict(db.execute("""
            SELECT COUNT(*) AS rides,
                   COALESCE(SUM(CASE WHEN status='completed' THEN price END),0) AS spent
            FROM rides WHERE passenger_id=?""", (u["id"],)).fetchone())
            
        # Подсчет сэкономленного CO2 на эко-машинах (условно 2.5 кг за каждую завершенную поездку на эко-авто)
        eco_count = db.execute("""
            SELECT COUNT(*) 
            FROM rides r 
            JOIN cars c ON c.car_id = r.car_id 
            WHERE r.passenger_id = ? AND r.status = 'completed' AND c.is_eco = 1
        """, (u["id"],)).fetchone()[0]
        
        stats["eco_saved_kg"] = round(eco_count * 2.5, 1)
        out["stats"] = stats

    elif u["role"] == "driver":
        d = db.execute("SELECT * FROM drivers WHERE driver_id=?", (u["id"],)).fetchone()
        if not d:
            return bad("Account no longer exists", 401)
        out["profile"] = {k: v for k, v in dict(d).items() if k != "password_hash"}
        out["cars"] = rows(db.execute("SELECT * FROM cars WHERE driver_id=? ORDER BY car_id", (u["id"],)))
        shift = open_shift(u["id"])
        out["online"] = shift is not None
        out["online_since"] = shift["started_at"] if shift else None
    return jsonify(out)


def validate_review_payload(b):
    """Validate and normalize a review payload for both create and edit."""
    raw = b.get("rating")
    if isinstance(raw, bool) or not isinstance(raw, (int, str)) or not str(raw).strip().isdigit():
        return None, bad("Rating must be a whole number from 1 to 5")

    rating = int(raw)
    if not 1 <= rating <= 5:
        return None, bad("Rating must be a whole number from 1 to 5")

    comment = b.get("comment", "")
    if comment is None:
        comment = ""
    if not isinstance(comment, str):
        return None, bad("Comment must be text")
    comment = comment.strip()
    if len(comment) > 1000:
        return None, bad("Comment must not exceed 1000 characters")

    raw_tags = b.get("feedback_tags", [])
    if raw_tags is None:
        raw_tags = []
    if not isinstance(raw_tags, list) or any(not isinstance(tag, str) for tag in raw_tags):
        return None, bad("Feedback options must be a list of text values")
    tags = list(dict.fromkeys(tag.strip() for tag in raw_tags if tag.strip()))
    allowed_tags = IMPROVEMENT_FEEDBACK_OPTIONS if rating <= 3 else POSITIVE_FEEDBACK_OPTIONS
    if any(tag not in allowed_tags for tag in tags):
        return None, bad("One or more feedback options are not valid for this rating")
    if rating <= 3 and not tags and not comment:
        return None, bad("Select at least one feedback option or leave a comment")

    return {"rating": rating, "comment": comment, "tags": tags}, None


def review_response(ride_id, rating, comment, tags, driver_id):
    driver_rating = get_db().execute(
        "SELECT rating FROM drivers WHERE driver_id=?", (driver_id,)
    ).fetchone()[0]
    return jsonify({
        "ride_id": ride_id,
        "ride_rating": rating,
        "ride_comment": comment or None,
        "feedback_tags": tags,
        "driver_rating": driver_rating
    })


# ---------------------------------------------------------------------------
# PASSENGER
# ---------------------------------------------------------------------------
SAVED_ICONS = ("home", "work", "study", "heart", "pin")
MAX_SAVED_PLACES = 10


@app.get("/api/my/places")
@require("passenger")
def my_places():
    """The passenger's saved places. With ?from=<place> each one also gets the price and the
    travel time from there right now, including traffic, accidents and weather."""
    db, pid = get_db(), g.user["id"]
    places = rows(db.execute(
        "SELECT place_id, label, address, icon FROM saved_places WHERE passenger_id=? ORDER BY place_id", (pid,)))
    origin = request.args.get("from")
    if origin in PLACE_BY_NAME:
        cond = current_conditions(db)
        rules = load_fare_rules(db)
        for p in places:
            if p["address"] == origin:
                p["estimate"] = None          # the passenger is already there
                continue
            q = quote(origin, p["address"], rules=rules, conditions=cond)
            p["estimate"] = {"price": q["price"], "minutes": q["minutes"],
                             "traffic_delay_min": q["traffic_delay_min"], "extras": q["extras"]}
        return jsonify({"from": origin, "traffic": cond["traffic"], "places": places})
    return jsonify({"from": None, "places": places})


@app.post("/api/my/places")
@require("passenger")
def add_place():
    """Save a new favourite place. The database refuses a second place with the same name."""
    db, pid, b = get_db(), g.user["id"], body()
    label = (b.get("label") or "").strip()
    address, icon = b.get("address"), b.get("icon") or "pin"
    if not 1 <= len(label) <= 30:
        return bad("Give the place a name, up to 30 characters")
    if address not in PLACE_BY_NAME:
        return bad("Choose the address from the list")
    if icon not in SAVED_ICONS:
        return bad("Unknown icon")
    if db.execute("SELECT COUNT(*) FROM saved_places WHERE passenger_id=?", (pid,)).fetchone()[0] >= MAX_SAVED_PLACES:
        return bad(f"You can save up to {MAX_SAVED_PLACES} places", 409)
    try:
        cur = db.execute("""INSERT INTO saved_places(passenger_id, label, address, icon, created_at)
                            VALUES (?,?,?,?,?)""", (pid, label, address, icon, now_str()))
        db.commit()
    except sqlite3.IntegrityError:
        return bad(f'You already have a place called "{label}"', 409)
    return jsonify({"place_id": cur.lastrowid, "label": label, "address": address, "icon": icon}), 201


@app.delete("/api/my/places/<int:place_id>")
@require("passenger")
def delete_place(place_id):
    """Delete one of your own saved places (someone else's place: 404)."""
    db = get_db()
    cur = db.execute("DELETE FROM saved_places WHERE place_id=? AND passenger_id=?", (place_id, g.user["id"]))
    db.commit()
    if cur.rowcount == 0:
        return bad("Place not found", 404)
    return jsonify({"deleted": place_id})


# ---------------------------------------------------------------------------
# Safety Center (migration 014, Student 4)
#   trusted contacts, "share my trip" link with live tracking, driver & car check,
#   complaints about a ride and an SOS alert that the admin sees in the Safety tab.
# ---------------------------------------------------------------------------
MAX_TRUSTED_CONTACTS = 3
SHARE_MAX_AGE = 6 * 3600          # a shared trip link works for 6 hours
COMPLAINT_CATEGORIES = ("sos", "unsafe_driving", "behavior", "car", "route", "price", "other")
share_signer = URLSafeTimedSerializer(_secret(), salt="minitaxi-share-trip")


def first_name(full_name):
    return (full_name or "").split(" ")[0]


@app.get("/api/my/contacts")
@require("passenger")
def my_contacts():
    return jsonify(rows(get_db().execute(
        "SELECT contact_id, name, phone, created_at FROM trusted_contacts WHERE passenger_id=? ORDER BY contact_id",
        (g.user["id"],))))


@app.post("/api/my/contacts")
@require("passenger")
def add_contact():
    """Add a trusted contact (family or a friend). Up to 3, the same phone only once."""
    db, pid, b = get_db(), g.user["id"], body()
    name, phone = (b.get("name") or "").strip(), (b.get("phone") or "").strip()
    if not 1 <= len(name) <= 40:
        return bad("Write the contact's name, up to 40 characters")
    d = digits(phone)
    if not (len(d) == 11 and d[0] in "78" and d[1] == "7"):      # +7 7XX... or 8 7XX... (Kazakhstan mobile)
        return bad("Phone must look like +7 701 555 20 11")
    if phone_owner_is(db, pid, phone):
        return bad("This is your own number. Add someone else")
    if db.execute("SELECT COUNT(*) FROM trusted_contacts WHERE passenger_id=?", (pid,)).fetchone()[0] >= MAX_TRUSTED_CONTACTS:
        return bad(f"You can add up to {MAX_TRUSTED_CONTACTS} trusted contacts", 409)
    d = d[-10:]
    norm = f"+7 {d[:3]} {d[3:6]} {d[6:8]} {d[8:]}"      # one format, so the UNIQUE rule catches duplicates
    try:
        cur = db.execute("INSERT INTO trusted_contacts(passenger_id, name, phone, created_at) VALUES (?,?,?,?)",
                         (pid, name, norm, now_str()))
        db.commit()
    except sqlite3.IntegrityError:
        return bad("This number is already in your trusted contacts", 409)
    return jsonify({"contact_id": cur.lastrowid, "name": name, "phone": norm}), 201


def phone_owner_is(db, pid, phone):
    row = db.execute("SELECT phone FROM passengers WHERE passenger_id=?", (pid,)).fetchone()
    return bool(row) and digits(row["phone"])[-10:] == digits(phone)[-10:]


@app.delete("/api/my/contacts/<int:contact_id>")
@require("passenger")
def delete_contact(contact_id):
    db = get_db()
    cur = db.execute("DELETE FROM trusted_contacts WHERE contact_id=? AND passenger_id=?", (contact_id, g.user["id"]))
    db.commit()
    if cur.rowcount == 0:
        return bad("Contact not found", 404)
    return jsonify({"deleted": contact_id})


@app.post("/api/rides/<int:ride_id>/share")
@require("passenger")
def share_ride(ride_id):
    """A link for family or friends: they open it without logging in and follow the trip live.
    The link is signed (nobody can guess another ride's link) and works for 6 hours."""
    ride, err = load_owned_ride(ride_id)
    if err:
        return err
    if ride["status"] not in ACTIVE_STATUSES:
        return bad("Only an active ride can be shared", 409)
    token = share_signer.dumps({"ride": ride["ride_id"]})
    return jsonify({"token": token, "url": request.host_url.rstrip("/") + "/track/" + token,
                    "expires_in_hours": SHARE_MAX_AGE // 3600})


@app.get("/track/<token>")
def track_page(token):
    return send_from_directory(app.static_folder, "track.html")


@app.get("/api/share/<token>")
def shared_ride(token):
    """Public view of a shared ride: no login. Only what a trusted person needs to find the car:
    no phone numbers, no prices, only first names."""
    try:
        data = share_signer.loads(token, max_age=SHARE_MAX_AGE)
    except SignatureExpired:
        return bad("This trip link has expired", 410)
    except BadSignature:
        return bad("Trip link not found", 404)
    db = get_db()
    ride = db.execute(RIDE_SELECT + " WHERE r.ride_id=?", (data.get("ride"),)).fetchone()
    if not ride:
        return bad("Trip link not found", 404)
    out = {
        "ride_id": ride["ride_id"], "status": ride["status"], "start_time": ride["start_time"],
        "pickup": ride["pickup_address"], "dropoff": ride["dropoff_address"],
        "passenger": first_name(ride["passenger_name"]),
        "driver": {"name": first_name(ride["driver_name"]), "rating": ride["driver_rating"]},
        "car": {"model": ride["car_model"], "color": ride["car_color"], "plate": ride["plate_number"],
                "class": ride["car_class"]},
        "updated_at": now_local().strftime("%H:%M:%S"),
    }
    pickup, dropoff = PLACE_BY_NAME.get(ride["pickup_address"]), PLACE_BY_NAME.get(ride["dropoff_address"])
    if ride["status"] in ACTIVE_STATUSES and pickup and dropoff:
        start = driver_start_place(db, ride, pickup)
        out["route"] = {
            "driver_position": {"lat": start["lat"], "lng": start["lng"], "simulated": True},
            "to_passenger": fetch_road_route(start, pickup) if ride["status"] == "requested" else None,
            "trip": fetch_road_route(pickup, dropoff),
        }
    return jsonify(out)


COMPLAINT_SELECT = """
SELECT c.*, p.full_name AS passenger_name, p.phone AS passenger_phone,
       d.full_name AS driver_name, ca.plate_number, r.pickup_address, r.dropoff_address,
       r.status AS ride_status
FROM complaints c
JOIN passengers p ON p.passenger_id = c.passenger_id
JOIN rides r      ON r.ride_id      = c.ride_id
JOIN drivers d    ON d.driver_id    = r.driver_id
JOIN cars ca      ON ca.car_id      = r.car_id
"""


@app.get("/api/my/complaints")
@require("passenger")
def my_complaints():
    return jsonify(rows(get_db().execute(
        COMPLAINT_SELECT + " WHERE c.passenger_id=? ORDER BY c.complaint_id DESC LIMIT 20", (g.user["id"],))))


@app.post("/api/rides/<int:ride_id>/complaints")
@require("passenger")
def add_complaint(ride_id):
    """Report a problem with one of your rides. Category 'sos' is the emergency alert: only for an active
    ride, the text is optional, and a second press does not create a second alert."""
    ride, err = load_owned_ride(ride_id)
    if err:
        return err
    b, db = body(), get_db()
    category, message = b.get("category"), (b.get("message") or "").strip()
    if category not in COMPLAINT_CATEGORIES:
        return bad("Choose what the problem is")
    if len(message) > 1000:
        return bad("The text is too long (1000 characters at most)")
    if category == "sos":
        if ride["status"] not in ACTIVE_STATUSES:
            return bad("SOS works only during an active ride", 409)
        old = db.execute("SELECT complaint_id FROM complaints WHERE ride_id=? AND category='sos' AND status='open'",
                         (ride_id,)).fetchone()
        if old:
            return jsonify({"complaint_id": old["complaint_id"], "category": "sos", "status": "open", "repeated": True})
    elif len(message) < 5:
        return bad("Describe the problem in a few words")
    cur = db.execute("""INSERT INTO complaints(ride_id, passenger_id, category, message, created_at)
                        VALUES (?,?,?,?,?)""", (ride_id, g.user["id"], category, message, now_str()))
    db.commit()
    return jsonify({"complaint_id": cur.lastrowid, "category": category, "status": "open"}), 201


@app.get("/api/complaints")
@require("admin")
def list_complaints():
    """All complaints for the admin, open SOS alerts first. ?status=open shows only the open ones."""
    status = request.args.get("status")
    where, args = ("", ()) if status not in ("open", "resolved") else (" WHERE c.status=?", (status,))
    return jsonify(rows(get_db().execute(
        COMPLAINT_SELECT + where + """ ORDER BY (c.status='open') DESC, (c.category='sos') DESC,
                                       c.complaint_id DESC""", args)))


@app.post("/api/complaints/<int:complaint_id>/resolve")
@require("admin")
def resolve_complaint(complaint_id):
    db = get_db()
    cur = db.execute("UPDATE complaints SET status='resolved', resolved_at=? WHERE complaint_id=? AND status='open'",
                     (now_str(), complaint_id))
    db.commit()
    if cur.rowcount == 0:
        return bad("Complaint not found or already resolved", 404)
    return jsonify({"complaint_id": complaint_id, "status": "resolved"})


@app.get("/api/trusted_contacts")
@require("admin")
def list_trusted_contacts():
    """The TRUSTED_CONTACTS table, for the admin Database tab."""
    return jsonify(rows(get_db().execute("SELECT * FROM trusted_contacts ORDER BY contact_id DESC")))


# ---------------------------------------------------------------------------
# Electronic receipts and promo codes for students (migration 015, Student 4)
# ---------------------------------------------------------------------------
# A student code works only for a passenger whose email is a university email. Simplified check for the
# project: the email domain. (A real service would send a confirmation link to that email.)
STUDENT_DOMAINS = ("kbtu.kz", "edu.kz", "satbayev.university", "kaznu.kz", "enu.kz", "kimep.kz", "aues.kz", "narxoz.kz")
MIN_PRICE_AFTER_PROMO = 200      # a promo code never makes a ride cheaper than 200 ₸
DEFAULT_PROMOS = [
    # code, description, kind, amount, max_discount, students_only, uses_per_passenger, valid_until
    ("STUDENT20", "20% off for students, up to 1,000 ₸, 10 rides", "percent", 20, 1000, 1, 10, "2027-06-30"),
    ("STUDENTFIRST", "Half price on your first student ride, up to 1,500 ₸", "percent", 50, 1500, 1, 1, "2027-06-30"),
    ("WELCOME300", "300 ₸ off one ride for every new passenger", "fixed", 300, None, 0, 1, None),
]


def insert_default_promos(con):
    con.executemany("""INSERT OR IGNORE INTO promo_codes(code, description, kind, amount, max_discount, students_only,
                                                          uses_per_passenger, valid_until, created_at)
                       VALUES (?,?,?,?,?,?,?,?,?)""",
                    [p + (now_local().strftime("%Y-%m-%d %H:%M"),) for p in DEFAULT_PROMOS])


def is_student_email(email):
    domain = (email or "").strip().lower().rsplit("@", 1)[-1] if "@" in (email or "") else ""
    return any(domain == d or domain.endswith("." + d) for d in STUDENT_DOMAINS)


def promo_uses(db, pid, code):
    """Uses of a code by a passenger; a cancelled ride gives the use back."""
    return db.execute("""SELECT COUNT(*) FROM promo_redemptions p JOIN rides r ON r.ride_id = p.ride_id
                         WHERE p.passenger_id=? AND p.code=? AND r.status <> 'cancelled'""", (pid, code)).fetchone()[0]


def promo_discount(db, pid, code, price):
    """Check a promo code for this passenger and price. Returns (code row, discount in ₸) or raises ValueError."""
    code = (code or "").strip().upper()
    row = db.execute("SELECT * FROM promo_codes WHERE code=?", (code,)).fetchone()
    if not row or not row["active"]:
        raise ValueError(f'Promo code "{code}" does not exist or is switched off')
    if row["valid_until"] and now_local().strftime("%Y-%m-%d") > row["valid_until"]:
        raise ValueError(f'Promo code "{code}" has expired')
    if row["students_only"]:
        email = db.execute("SELECT email FROM passengers WHERE passenger_id=?", (pid,)).fetchone()["email"]
        if not is_student_email(email):
            raise ValueError("This code is for students: sign up with your university email (for example @kbtu.kz)")
    if promo_uses(db, pid, code) >= row["uses_per_passenger"]:
        raise ValueError(f'You have already used promo code "{code}"'
                         + (f' {row["uses_per_passenger"]} times' if row["uses_per_passenger"] > 1 else ""))
    if row["kind"] == "percent":
        d = price * row["amount"] / 100
        if row["max_discount"]:
            d = min(d, row["max_discount"])
    else:
        d = row["amount"]
    d = min(int(round(d / 10.0)) * 10, price - MIN_PRICE_AFTER_PROMO)
    if d <= 0:
        raise ValueError(f"This ride is too cheap for a promo code (the price stays at least {MIN_PRICE_AFTER_PROMO} ₸)")
    return row, d


def promo_label(row):
    off = f"-{row['amount']}%" if row["kind"] == "percent" else f"-{row['amount']} ₸"
    return f"Promo code {row['code']} ({off}{', student' if row['students_only'] else ''})"


def save_price_lines(db, ride_id, lines):
    db.executemany("INSERT INTO ride_price_lines(ride_id, position, rule, label, kzt) VALUES (?,?,?,?,?)",
                   [(ride_id, i, l.get("rule"), l["label"], int(l["kzt"])) for i, l in enumerate(lines, start=1)])


@app.get("/api/my/promos")
@require("passenger")
def my_promos():
    """Promo codes the passenger can see: active ones, with uses left and whether they work for this account."""
    db, pid = get_db(), g.user["id"]
    student = is_student_email(db.execute("SELECT email FROM passengers WHERE passenger_id=?", (pid,)).fetchone()["email"])
    today = now_local().strftime("%Y-%m-%d")
    out = []
    for r in rows(db.execute("SELECT * FROM promo_codes WHERE active=1 ORDER BY students_only DESC, code")):
        if r["valid_until"] and today > r["valid_until"]:
            continue
        left = r["uses_per_passenger"] - promo_uses(db, pid, r["code"])
        out.append({"code": r["code"], "description": r["description"], "students_only": bool(r["students_only"]),
                    "uses_left": max(0, left), "valid_until": r["valid_until"],
                    "available": left > 0 and (student or not r["students_only"])})
    return jsonify({"student": student, "promos": out})



@app.get("/api/rides/<int:ride_id>/receipt")
@require("passenger", "driver", "admin")
def ride_receipt(ride_id):
    """Electronic receipt of a finished ride: every line of the price saved at booking, discounts, payment, tip."""
    ride, err = load_owned_ride(ride_id)
    if err:
        return err
    if ride["status"] != "completed":
        return bad("A receipt is ready when the ride is completed", 409)
    db = get_db()
    r = db.execute(RIDE_SELECT + " WHERE r.ride_id=?", (ride_id,)).fetchone()
    lines = rows(db.execute("SELECT rule, label, kzt FROM ride_price_lines WHERE ride_id=? ORDER BY position", (ride_id,)))
    recalculated = False
    if not lines:
        # a ride booked before receipts existed: rebuild the breakdown with the rules of its time
        recalculated = True
        try:
            q = quote(r["pickup_address"], r["dropoff_address"], when=parse_local(r["start_time"]),
                      rules=load_fare_rules(db), car_class=r["car_class"] or "economy")
            lines = q["lines"]
        except ValueError:
            lines = []
        diff = r["price"] - sum(l["kzt"] for l in lines)
        if diff:
            lines.append({"rule": None, "label": "Traffic, weather and other charges at booking time", "kzt": diff})
    discounts = [l for l in lines if l.get("rule") in ("loyalty", "promo")]
    charges = [l for l in lines if l.get("rule") not in ("loyalty", "promo")]   # "Rounded to 10 ₸" can be negative
    pay = db.execute("SELECT method, payment_status, paid_at, amount FROM payments WHERE ride_id=? ORDER BY payment_id DESC LIMIT 1",
                     (ride_id,)).fetchone()
    tip = db.execute("SELECT amount FROM ride_tips WHERE ride_id=?", (ride_id,)).fetchone()
    promo = db.execute("SELECT code, discount FROM promo_redemptions WHERE ride_id=?", (ride_id,)).fetchone()
    pickup, dropoff = PLACE_BY_NAME.get(r["pickup_address"]), PLACE_BY_NAME.get(r["dropoff_address"])
    km = round(haversine_km(pickup, dropoff) * ROAD_FACTOR, 1) if pickup and dropoff else None
    minutes = None
    if r["trip_started_at"] and r["trip_finished_at"]:
        a, b = parse_local(r["trip_started_at"]), parse_local(r["trip_finished_at"])
        if a and b:
            minutes = max(1, int((b - a).total_seconds() // 60))
    return jsonify({
        "receipt_no": f"MT-{str(r['start_time'])[:4]}-{ride_id:06d}",
        "issued_at": (r["trip_finished_at"] or (pay["paid_at"] if pay else None) or r["start_time"]),
        "ride_id": ride_id, "pickup": r["pickup_address"], "dropoff": r["dropoff_address"],
        "booked_at": r["start_time"], "trip_started_at": r["trip_started_at"], "trip_finished_at": r["trip_finished_at"],
        "distance_km": km, "trip_minutes": minutes,
        "passenger": r["passenger_name"], "driver": r["driver_name"],
        "car": {"model": r["car_model"], "color": r["car_color"], "plate": r["plate_number"],
                "class": CAR_CLASSES.get(r["car_class"] or "economy", {}).get("name", r["car_class"])},
        "lines": charges, "discounts": discounts,
        "subtotal": sum(l["kzt"] for l in charges), "discount_total": -sum(l["kzt"] for l in discounts),
        "fare": r["price"], "promo_code": promo["code"] if promo else None,
        "tip": tip["amount"] if tip else 0,
        "total_paid": r["price"] + (tip["amount"] if tip else 0),
        "payment": {"method": pay["method"], "status": pay["payment_status"], "paid_at": pay["paid_at"]} if pay else None,
        "recalculated": recalculated,
        "company": "MiniTaxi Almaty (student project)", "currency": "KZT",
    })


# admin: promo codes
@app.get("/api/promo_codes")
@require("admin")
def list_promo_codes():
    return jsonify(rows(get_db().execute("""
        SELECT c.*, (SELECT COUNT(*) FROM promo_redemptions p JOIN rides r ON r.ride_id=p.ride_id
                     WHERE p.code=c.code AND r.status <> 'cancelled') AS used,
               (SELECT COALESCE(SUM(p.discount),0) FROM promo_redemptions p JOIN rides r ON r.ride_id=p.ride_id
                     WHERE p.code=c.code AND r.status <> 'cancelled') AS given_kzt
        FROM promo_codes c ORDER BY c.active DESC, c.code""")))


@app.post("/api/promo_codes")
@require("admin")
def add_promo_code():
    b, db = body(), get_db()
    code = (b.get("code") or "").strip().upper()
    kind = b.get("kind")
    try:
        amount = int(b.get("amount"))
        max_discount = int(b["max_discount"]) if b.get("max_discount") not in (None, "", 0, "0") else None
        uses = int(b.get("uses_per_passenger") or 1)
    except (TypeError, ValueError):
        return bad("Amount, cap and uses must be whole numbers")
    if not re.fullmatch(r"[A-Z0-9]{3,20}", code):
        return bad("Code: 3 to 20 Latin letters or digits, e.g. KBTU30")
    if kind not in ("percent", "fixed"):
        return bad("Kind must be percent or fixed")
    if amount <= 0 or (kind == "percent" and amount > 90):
        return bad("Percent must be 1 to 90, a fixed amount more than 0")
    if uses < 1 or (max_discount is not None and max_discount <= 0):
        return bad("Uses must be 1 or more, the cap more than 0")
    valid_until = (b.get("valid_until") or "").strip() or None
    if valid_until and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", valid_until):
        return bad("Valid until must be a date YYYY-MM-DD")
    desc = (b.get("description") or "").strip() or (f"{amount}% off" if kind == "percent" else f"{amount} ₸ off")
    try:
        db.execute("""INSERT INTO promo_codes(code, description, kind, amount, max_discount, students_only,
                                              uses_per_passenger, valid_until, created_at) VALUES (?,?,?,?,?,?,?,?,?)""",
                   (code, desc[:120], kind, amount, max_discount, 1 if b.get("students_only") else 0, uses, valid_until, now_str()))
        db.commit()
    except sqlite3.IntegrityError:
        return bad(f'Code "{code}" already exists', 409)
    return jsonify({"code": code}), 201


@app.post("/api/promo_codes/<code>/toggle")
@require("admin")
def toggle_promo_code(code):
    db = get_db()
    cur = db.execute("UPDATE promo_codes SET active = 1 - active WHERE code=?", (code.upper(),))
    db.commit()
    if cur.rowcount == 0:
        return bad("Promo code not found", 404)
    return jsonify(dict(db.execute("SELECT code, active FROM promo_codes WHERE code=?", (code.upper(),)).fetchone()))


@app.get("/api/promo_redemptions")
@require("admin")
def list_promo_redemptions():
    return jsonify(rows(get_db().execute("SELECT * FROM promo_redemptions ORDER BY redemption_id DESC")))


@app.get("/api/ride_price_lines")
@require("admin")
def list_ride_price_lines():
    return jsonify(rows(get_db().execute("SELECT * FROM ride_price_lines ORDER BY ride_id DESC, position LIMIT 400")))


# ---------------------------------------------------------------------------
# Admin search across passengers, drivers, cars and rides (Student 4)
# ---------------------------------------------------------------------------
SEARCH_LIMIT = 8


@app.get("/api/search")
@require("admin")
def admin_search():
    """One box, four kinds of data. Case-insensitive LIKE with parameters (no SQL injection).
    Plates match with or without spaces ("087BTR" finds "087 BTR 02"); "#65" or "65" finds ride 65."""
    q = re.sub(r"[%_\\]", "", (request.args.get("q") or "")).strip()     # % and _ are LIKE wildcards: remove them
    if len(q) < 2:
        return jsonify({"q": q, "passengers": [], "drivers": [], "cars": [], "rides": [], "total": 0})
    db, like = get_db(), "%" + q.lower() + "%"
    compact = "%" + re.sub(r"\s+", "", q).upper() + "%"
    num = re.sub(r"\D", "", q)
    phone_like = "%" + num + "%" if len(num) >= 3 else None
    passengers = rows(db.execute("""
        SELECT passenger_id, full_name, phone, email, registration_date FROM passengers
        WHERE LOWER(full_name) LIKE ? OR LOWER(COALESCE(email,'')) LIKE ?
           OR (? IS NOT NULL AND REPLACE(REPLACE(REPLACE(phone,' ',''),'-',''),'+','') LIKE ?)
        ORDER BY full_name LIMIT ?""", (like, like, phone_like, phone_like, SEARCH_LIMIT)))
    drivers = rows(db.execute("""
        SELECT driver_id, full_name, phone, email, license_number, rating FROM drivers
        WHERE LOWER(full_name) LIKE ? OR LOWER(COALESCE(email,'')) LIKE ? OR LOWER(license_number) LIKE ?
           OR (? IS NOT NULL AND REPLACE(REPLACE(REPLACE(phone,' ',''),'-',''),'+','') LIKE ?)
        ORDER BY rating DESC LIMIT ?""", (like, like, like, phone_like, phone_like, SEARCH_LIMIT)))
    cars = rows(db.execute("""
        SELECT c.car_id, c.plate_number, c.model, c.color, c.car_class, d.full_name AS driver_name
        FROM cars c JOIN drivers d ON d.driver_id = c.driver_id
        WHERE REPLACE(UPPER(c.plate_number),' ','') LIKE ? OR LOWER(c.model) LIKE ? OR LOWER(COALESCE(c.color,'')) LIKE ?
        ORDER BY c.plate_number LIMIT ?""", (compact, like, like, SEARCH_LIMIT)))
    ride_id = int(num) if num and len(num) <= 7 and (q.startswith("#") or q.isdigit()) else -1
    rides = rows(db.execute(RIDE_SELECT + """
        WHERE r.ride_id = ? OR LOWER(r.pickup_address) LIKE ? OR LOWER(r.dropoff_address) LIKE ?
           OR LOWER(p.full_name) LIKE ? OR LOWER(d.full_name) LIKE ? OR REPLACE(UPPER(c.plate_number),' ','') LIKE ?
        ORDER BY (r.ride_id = ?) DESC, r.start_time DESC LIMIT ?""",
        (ride_id, like, like, like, like, compact, ride_id, SEARCH_LIMIT)))
    rides = [{k: r[k] for k in ("ride_id", "start_time", "status", "price", "pickup_address", "dropoff_address",
                                "passenger_name", "driver_name", "plate_number")} for r in rides]
    return jsonify({"q": q, "passengers": passengers, "drivers": drivers, "cars": cars, "rides": rides,
                    "total": len(passengers) + len(drivers) + len(cars) + len(rides)})


@app.get("/api/my/rides")
@require("passenger")
def my_rides():
    return jsonify(rows(get_db().execute(
        RIDE_SELECT + " WHERE r.passenger_id=? ORDER BY (r.status IN ('requested','in_progress')) DESC, r.start_time DESC",
        (g.user["id"],))))


def pick_driver(db, car_class, eco_only=False):
    """An online, free driver with a car of the chosen class, highest rating first.
       If eco_only is True, prioritizes eco cars, with automatic fallback to regular cars."""
    if eco_only:
        # Сначала пробуем найти свободную эко-машину
        eco_driver = db.execute("""
            SELECT d.driver_id, c.car_id FROM drivers d
            JOIN cars c ON c.driver_id = d.driver_id AND c.car_class = ? AND c.is_eco = 1
            WHERE (c.car_class <> 'business' OR d.rating >= ?)
              AND NOT EXISTS (SELECT 1 FROM rides r WHERE r.driver_id=d.driver_id AND r.status IN ('requested','in_progress'))
              AND EXISTS (SELECT 1 FROM driver_shifts s WHERE s.driver_id=d.driver_id AND s.ended_at IS NULL)
            ORDER BY d.rating DESC, RANDOM() LIMIT 1""", (car_class, BUSINESS_MIN_RATING)).fetchone()
        if eco_driver:
            return eco_driver

    # Стандартный поиск (или фоллбэк, если эко-машин нет)
    return db.execute("""
        SELECT d.driver_id, c.car_id FROM drivers d
        JOIN cars c ON c.driver_id = d.driver_id AND c.car_class = ?
        WHERE (c.car_class <> 'business' OR d.rating >= ?)
          AND NOT EXISTS (SELECT 1 FROM rides r WHERE r.driver_id=d.driver_id AND r.status IN ('requested','in_progress'))
          AND EXISTS (SELECT 1 FROM driver_shifts s WHERE s.driver_id=d.driver_id AND s.ended_at IS NULL)
        ORDER BY d.rating DESC, RANDOM() LIMIT 1""", (car_class, BUSINESS_MIN_RATING)).fetchone()

# ---------- Scheduled rides (Student 2, migration 013) ----------
# The passenger books a ride for a later time (30 min to 7 days ahead). The price is fixed at booking with
# the rules of the pickup time (night, rush hour). Live traffic and weather can't be known in advance.
# DISPATCH_BEFORE minutes before the pickup the schedule becomes a normal ride with a driver.
# There is no background job: every API call first runs dispatch_due(), so a waiting schedule
# is sent as soon as anyone uses the site after that moment.
SCHEDULE_MIN_AHEAD = timedelta(minutes=30)
SCHEDULE_MAX_AHEAD = timedelta(days=7)
DISPATCH_BEFORE = timedelta(minutes=15)
MISSED_AFTER = timedelta(minutes=30)       # no free driver 30 min after the pickup time -> missed
MAX_WAITING_SCHEDULES = 3


def parse_local(value):
    """'2026-12-07T06:30' or '2026-12-07 06:30' -> datetime, or None."""
    try:
        return datetime.strptime(str(value).strip().replace("T", " ")[:16], "%Y-%m-%d %H:%M")
    except ValueError:
        return None


def dispatch_due(db):
    """Turn waiting schedules into rides when their time comes. Returns how many were sent."""
    now = now_local()
    soon = (now + DISPATCH_BEFORE).strftime("%Y-%m-%d %H:%M")
    late = (now - MISSED_AFTER).strftime("%Y-%m-%d %H:%M")
    sent = 0
    db.execute("UPDATE scheduled_rides SET status='missed' WHERE status='waiting' AND pickup_at < ?", (late,))
    due = db.execute("""SELECT * FROM scheduled_rides WHERE status='waiting' AND pickup_at <= ?
                        ORDER BY pickup_at""", (soon,)).fetchall()
    for sch in due:
        busy = db.execute("SELECT 1 FROM rides WHERE passenger_id=? AND status IN ('requested','in_progress')",
                          (sch["passenger_id"],)).fetchone()
        pick = None if busy else pick_driver(db, sch["car_class"])
        if not pick:
            continue                                   # try again on the next request
        cur = db.execute("""INSERT INTO rides(passenger_id, driver_id, car_id, pickup_address, dropoff_address,
                                              start_time, status, price)
                            VALUES (?,?,?,?,?,?, 'requested', ?)""",
                         (sch["passenger_id"], pick["driver_id"], pick["car_id"], sch["pickup_address"],
                          sch["dropoff_address"], now.strftime("%Y-%m-%d %H:%M"), sch["price"]))
        db.execute("UPDATE scheduled_rides SET status='dispatched', ride_id=? WHERE schedule_id=?",
                   (cur.lastrowid, sch["schedule_id"]))
        sent += 1
    db.commit()
    return sent


@app.before_request
def run_dispatch():
    if request.path.startswith("/api/") and request.path != "/api/reset":
        try:
            dispatch_due(get_db())
        except sqlite3.Error:
            pass                                       # never block a request because of the dispatcher


SCHEDULE_SELECT = """
    SELECT s.*, r.status AS ride_status, p.full_name AS passenger_name
    FROM scheduled_rides s
    JOIN passengers p ON p.passenger_id = s.passenger_id
    LEFT JOIN rides r ON r.ride_id = s.ride_id"""


@app.post("/api/scheduled")
@require("passenger")
def schedule_ride():
    b, db, pid = body(), get_db(), g.user["id"]
    when = parse_local(b.get("pickup_at"))
    now = now_local()
    if not when:
        return bad("Choose the date and time of the pickup")
    if when < now + SCHEDULE_MIN_AHEAD:
        return bad("Book at least 30 minutes ahead. For a ride now, use Book a taxi")
    if when > now + SCHEDULE_MAX_AHEAD:
        return bad("You can book at most 7 days ahead")
    car_class = b.get("car_class") or "economy"
    try:
        q = quote(b.get("pickup"), b.get("dropoff"), when=when, conditions=None, car_class=car_class)
    except ValueError as e:
        return bad(str(e))
    waiting = db.execute("SELECT COUNT(*) FROM scheduled_rides WHERE passenger_id=? AND status='waiting'",
                         (pid,)).fetchone()[0]
    if waiting >= MAX_WAITING_SCHEDULES:
        return bad(f"You can have at most {MAX_WAITING_SCHEDULES} scheduled rides at a time", 409)
    try:
        cur = db.execute("""INSERT INTO scheduled_rides(passenger_id, pickup_address, dropoff_address, car_class,
                                                        pickup_at, price, created_at)
                            VALUES (?,?,?,?,?,?,?)""",
                         (pid, b["pickup"], b["dropoff"], car_class, when.strftime("%Y-%m-%d %H:%M"), q["price"],
                          now.strftime("%Y-%m-%d %H:%M")))
        db.commit()
    except sqlite3.IntegrityError:
        return bad("You already have a ride scheduled for this time", 409)
    row = db.execute(SCHEDULE_SELECT + " WHERE s.schedule_id=?", (cur.lastrowid,)).fetchone()
    return jsonify({**dict(row), "quote": q}), 201


@app.get("/api/my/scheduled")
@require("passenger")
def my_scheduled():
    return jsonify(rows(get_db().execute(
        SCHEDULE_SELECT + " WHERE s.passenger_id=? ORDER BY (s.status='waiting') DESC, s.pickup_at DESC LIMIT 20",
        (g.user["id"],))))


@app.get("/api/scheduled_rides")
@require("admin")
def list_scheduled():
    return jsonify(rows(get_db().execute(SCHEDULE_SELECT + " ORDER BY s.pickup_at DESC")))


@app.post("/api/scheduled/<int:schedule_id>/cancel")
@require("passenger", "admin")
def cancel_scheduled(schedule_id):
    db = get_db()
    sch = db.execute("SELECT * FROM scheduled_rides WHERE schedule_id=?", (schedule_id,)).fetchone()
    if not sch:
        return bad("Scheduled ride not found", 404)
    if g.user["role"] == "passenger" and sch["passenger_id"] != g.user["id"]:
        return bad("This is not your scheduled ride", 403)
    if sch["status"] != "waiting":
        return bad("Only a waiting scheduled ride can be cancelled. If a driver is already on the way, "
                   "cancel the ride itself", 409)
    db.execute("UPDATE scheduled_rides SET status='cancelled' WHERE schedule_id=?", (schedule_id,))
    db.commit()
    return jsonify({"schedule_id": schedule_id, "status": "cancelled"})


# ---------- Smart Fare Forecast (Student 2) ----------
# The price of the same route for every hour of a day, from the same fare rules (night, rush hour, class).
# No machine learning: the rules are known, so the price for any hour can be counted exactly.
# Live traffic, accidents and weather are added only for the current hour, because nobody knows them ahead.

@app.post("/api/forecast")
@require("passenger", "driver", "admin")
def fare_forecast():
    b, db = body(), get_db()
    now = now_local()
    try:
        day = datetime.strptime(b.get("date") or now.strftime("%Y-%m-%d"), "%Y-%m-%d")
    except ValueError:
        return bad("Date format: YYYY-MM-DD")
    if not (now.date() <= day.date() <= (now + SCHEDULE_MAX_AHEAD).date()):
        return bad("Forecast is for today and the next 7 days")
    car_class = b.get("car_class") or "economy"
    rules = load_fare_rules(db)
    cond = current_conditions(db)
    hours = []
    try:
        for h in range(24):
            when = day.replace(hour=h, minute=30)
            is_now = day.date() == now.date() and h == now.hour
            q = quote(b.get("pickup"), b.get("dropoff"), when=when, rules=rules,
                      conditions=cond if is_now else None, car_class=car_class)
            hours.append({"hour": h, "price": q["price"], "now": is_now, "past": when < now - timedelta(minutes=30),
                          "extras": [l["rule"] for l in q["lines"] if l["rule"] in
                                     ("night", "rush", "traffic_moderate", "traffic_heavy", "accident", "rain", "snow")]})
    except ValueError as e:
        return bad(str(e))
    future = [x for x in hours if not x["past"]] or hours
    cheapest = min(x["price"] for x in future)
    best = [x["hour"] for x in future if x["price"] == cheapest]
    current = next((x["price"] for x in hours if x["now"]), None)
    return jsonify({"date": day.strftime("%Y-%m-%d"), "car_class": car_class, "hours": hours,
                    "cheapest": cheapest, "best_hours": best, "highest": max(x["price"] for x in future),
                    "now_price": current,
                    "saving": (current - cheapest) if current is not None else None})


@app.post("/api/rides")
@require("passenger")
def book_ride():
    """Main action of the system: a passenger books a ride."""
    b, db, pid = body(), get_db(), g.user["id"]
    if db.execute("SELECT 1 FROM rides WHERE passenger_id=? AND status IN ('requested','in_progress')", (pid,)).fetchone():
        return bad("You already have an active ride", 409)
    car_class = b.get("car_class") or "economy"
    eco_only = bool(b.get("eco_only", False))
    
    try:
        quote(b.get("pickup"), b.get("dropoff"), car_class=car_class)      # check the route first
    except ValueError as e:
        return bad(str(e))

    pick = pick_driver(db, car_class, eco_only=eco_only)
    if not pick:
        if car_class != "economy":
            return bad(f"No free {CAR_CLASSES[car_class]['name']} cars right now. Try another class "
                       "or try again in a few minutes.", 409)
        return bad("All drivers are busy or offline right now. Please try again in a few minutes.", 409)
    # the Eco surcharge is charged only when an eco car was really found (otherwise the fallback car is regular)
    eco_car = eco_only and bool(db.execute("SELECT is_eco FROM cars WHERE car_id=?", (pick["car_id"],)).fetchone()["is_eco"])
    q = quote(b.get("pickup"), b.get("dropoff"), conditions=current_conditions(db), car_class=car_class, eco_only=eco_car)
    lines = list(q["lines"])            # saved for the electronic receipt

    # 10th ride loyalty discount: the same 5% the passenger saw in the quote
    done = db.execute("SELECT COUNT(*) FROM rides WHERE passenger_id=? AND status='completed'", (pid,)).fetchone()[0]
    if done > 0 and done % 10 == 0:
        d = round(q["price"] * 0.05)
        q["price"] -= d
        lines.append({"rule": "loyalty", "label": "10th ride loyalty discount 5%", "kzt": -d})

    promo = None
    if (b.get("promo_code") or "").strip():
        try:
            promo, pd = promo_discount(db, pid, b["promo_code"], q["price"])
        except ValueError as e:
            return bad(str(e))
        q["price"] -= pd
        lines.append({"rule": "promo", "label": promo_label(promo), "kzt": -pd})
        q["promo"] = {"code": promo["code"], "discount": pd}

    cur = db.execute("""INSERT INTO rides(passenger_id, driver_id, car_id, pickup_address, dropoff_address,
                                          start_time, status, price)
                        VALUES (?,?,?,?,?,?, 'requested', ?)""",
                     (pid, pick["driver_id"], pick["car_id"], b["pickup"], b["dropoff"], now_str(), q["price"]))
    save_price_lines(db, cur.lastrowid, lines)
    if promo:
        db.execute("INSERT INTO promo_redemptions(code, passenger_id, ride_id, discount, created_at) VALUES (?,?,?,?,?)",
                   (promo["code"], pid, cur.lastrowid, q["promo"]["discount"], now_str()))
    db.commit()
    ride = db.execute(RIDE_SELECT + " WHERE r.ride_id=?", (cur.lastrowid,)).fetchone()
    return jsonify({**dict(ride), "quote": q}), 201


@app.get("/api/rides/<int:ride_id>/route")
@require("passenger", "driver", "admin")
def ride_route(ride_id):
    """Road route for a ride: driver -> passenger (pickup) and pickup -> drop-off. Same data for both sides."""
    ride, err = load_owned_ride(ride_id)
    if err:
        return err
    pickup = PLACE_BY_NAME.get(ride["pickup_address"])
    dropoff = PLACE_BY_NAME.get(ride["dropoff_address"])
    if not pickup or not dropoff:
        return bad("Route is not available for this ride", 404)
    start = driver_start_place(get_db(), ride, pickup)
    return jsonify({
        "ride_id": ride["ride_id"], "status": ride["status"],
        "driver_position": {"name": start["name"], "lat": start["lat"], "lng": start["lng"], "simulated": True},
        "to_passenger": {"from": start["name"], "to": pickup["name"], **fetch_road_route(start, pickup)},
        "trip": {"from": pickup["name"], "to": dropoff["name"], **fetch_road_route(pickup, dropoff)},
    })


@app.post("/api/rides/<int:ride_id>/cancel")
@require("passenger", "admin")
def cancel_ride(ride_id):
    ride, err = load_owned_ride(ride_id)
    if err:
        return err
    if ride["status"] == "in_progress" and g.user["role"] == "passenger":
        return bad("The trip has already started and can't be cancelled", 409)
    if ride["status"] not in ACTIVE_STATUSES:
        return bad("Only an active ride can be cancelled", 409)
    get_db().execute("UPDATE rides SET status='cancelled' WHERE ride_id=?", (ride_id,))
    get_db().commit()
    return jsonify({"ride_id": ride_id, "status": "cancelled"})

@app.post("/api/rides/<int:ride_id>/rate")
@require("passenger")
def rate_ride(ride_id):
    """Create the initial review for a completed ride."""
    request_body = body()
    payload, err = validate_review_payload(request_body)
    if err:
        return err

    raw_tip = request_body.get("tip_amount", 0)
    if isinstance(raw_tip, bool) or not isinstance(raw_tip, int) or raw_tip < 0 or raw_tip > 100000:
        return bad("Tip must be a whole amount from 0 to 100,000 KZT")

    ride, err = load_owned_ride(ride_id)
    if err:
        return err
    if ride["status"] != "completed":
        return bad("Only a completed ride can be rated", 409)
    if ride["ride_rating"] is not None:
        return bad("This ride is already rated", 409)

    db = get_db()
    # Use the app's Almaty-local clock, not the server's UTC clock.
    rated_at = now_local().isoformat(timespec="seconds")
    try:
        db.execute("BEGIN")
        cur = db.execute("""
            UPDATE rides
            SET ride_rating=?, ride_comment=?, feedback_tags=?, rated_at=?
            WHERE ride_id=? AND ride_rating IS NULL
        """, (
            payload["rating"], payload["comment"] or None,
            json.dumps(payload["tags"], ensure_ascii=False) if payload["tags"] else None,
            rated_at, ride_id
        ))
        if cur.rowcount != 1:
            db.rollback()
            return bad("This ride is already rated", 409)
        if raw_tip > 0:
            db.execute(
                "INSERT INTO ride_tips(ride_id, amount, created_at) VALUES (?,?,?)",
                (ride_id, raw_tip, rated_at)
            )
        recalc_driver_rating(ride["driver_id"], commit=False)
        db.commit()
    except sqlite3.Error:
        db.rollback()
        return bad("Transaction error, changes rolled back", 500)

    response = review_response(ride_id, payload["rating"], payload["comment"],
                               payload["tags"], ride["driver_id"])
    response_json = response.get_json()
    response_json["tip_amount"] = raw_tip
    return jsonify(response_json)


@app.put("/api/rides/<int:ride_id>/rate")
@require("passenger")
def edit_ride_review(ride_id):
    """Edit a review repeatedly, but only within one hour of its first submission."""
    payload, err = validate_review_payload(body())
    if err:
        return err

    ride, err = load_owned_ride(ride_id)
    if err:
        return err
    if ride["status"] != "completed":
        return bad("Only a completed ride can be reviewed", 409)
    if ride["ride_rating"] is None:
        return bad("This ride has not been rated yet", 409)
    if not ride["rated_at"]:
        return bad("This review cannot be edited because its original submission time is unavailable", 409)

    try:
        original_time = datetime.fromisoformat(ride["rated_at"])
    except (TypeError, ValueError):
        return bad("The original review timestamp is invalid", 409)

    if now_local() >= original_time + timedelta(hours=1):
        return bad("The one-hour review editing period has expired", 409)

    db = get_db()
    try:
        db.execute("BEGIN")
        cur = db.execute("""
            UPDATE rides
            SET ride_rating=?, ride_comment=?, feedback_tags=?
            WHERE ride_id=? AND ride_rating IS NOT NULL AND rated_at=?
        """, (
            payload["rating"], payload["comment"] or None,
            json.dumps(payload["tags"], ensure_ascii=False) if payload["tags"] else None,
            ride_id, ride["rated_at"]
        ))
        if cur.rowcount != 1:
            db.rollback()
            return bad("The review could not be updated", 409)
        recalc_driver_rating(ride["driver_id"], commit=False)
        db.commit()
    except sqlite3.Error:
        db.rollback()
        return bad("Transaction error, changes rolled back", 500)

    # Keep rated_at unchanged: editing never extends the original one-hour window.
    return review_response(ride_id, payload["rating"], payload["comment"],
                           payload["tags"], ride["driver_id"])


# ---------------------------------------------------------------------------
# DRIVER
# ---------------------------------------------------------------------------
def open_shift(driver_id):
    """The driver's current shift, or None if the driver is offline."""
    return get_db().execute(
        "SELECT * FROM driver_shifts WHERE driver_id=? AND ended_at IS NULL", (driver_id,)).fetchone()


@app.post("/api/driver/online")
@require("driver")
def go_online():
    """Driver starts a shift: a new row in DRIVER_SHIFTS with no ended_at."""
    did = g.user["id"]
    if open_shift(did):
        return bad("You are already online", 409)
    get_db().execute("INSERT INTO driver_shifts(driver_id, started_at) VALUES (?,?)", (did, now_str()))
    get_db().commit()
    return jsonify({"online": True})


@app.post("/api/driver/offline")
@require("driver")
def go_offline():
    """Driver ends the shift: ended_at gets the current time."""
    did, db = g.user["id"], get_db()
    shift = open_shift(did)
    if not shift:
        return bad("You are already offline", 409)
    if db.execute("SELECT 1 FROM rides WHERE driver_id=? AND status IN ('requested','in_progress')", (did,)).fetchone():
        return bad("Finish your current ride before going offline", 409)
    db.execute("UPDATE driver_shifts SET ended_at=? WHERE shift_id=?", (now_str(), shift["shift_id"]))
    db.commit()
    return jsonify({"online": False})


@app.get("/api/driver/rides")
@require("driver")
def driver_rides():
    data = rows(get_db().execute(
        RIDE_SELECT + " WHERE r.driver_id=? ORDER BY (r.status IN ('requested','in_progress')) DESC, r.start_time DESC LIMIT 200",
        (g.user["id"],)))
    for r in data:
        if r["status"] not in ACTIVE_STATUSES:      # passenger phone only while the ride is active
            r["passenger_phone"] = None
        r.pop("driver_phone", None)
    return jsonify(data)


@app.get("/api/driver/earnings")
@require("driver")

def driver_earnings():
    db, did = get_db(), g.user["id"]

    today = now_local().date()
    week_start = today - timedelta(days=today.weekday())
    tomorrow = today + timedelta(days=1)
    next_week = week_start + timedelta(days=7)
    month_start = today.replace(day=1)

    commission_rate = PLATFORM_COMMISSION_RATE

    def earnings_summary(start_date, end_date):
        row = db.execute("""
            SELECT
                COUNT(DISTINCT r.ride_id) AS rides,
                COALESCE(SUM(
                    p.amount - CAST(ROUND(p.amount * ?) AS INTEGER)
                ), 0) AS net_earnings
            FROM payments p
            JOIN rides r ON r.ride_id = p.ride_id
            WHERE p.payment_status = 'paid'
              AND r.driver_id = ?
              AND p.paid_at >= ?
              AND p.paid_at < ?
        """, (
            commission_rate,
            did,
            start_date.strftime("%Y-%m-%d"),
            end_date.strftime("%Y-%m-%d")
        )).fetchone()

        tip_row = db.execute("""
            SELECT COALESCE(SUM(t.amount), 0) AS tips_kzt
            FROM ride_tips t JOIN rides r ON r.ride_id = t.ride_id
            WHERE r.driver_id = ? AND t.created_at >= ? AND t.created_at < ?
        """, (did, start_date.strftime("%Y-%m-%d"), end_date.strftime("%Y-%m-%d"))).fetchone()
        ride_earnings = int(row["net_earnings"] or 0)
        tips = int(tip_row["tips_kzt"] or 0)
        return {"rides": row["rides"], "ride_earnings_kzt": ride_earnings,
                "tips_kzt": tips, "earnings_kzt": ride_earnings + tips}

    # Earnings for today, this week and this month
    today_stats = earnings_summary(today, tomorrow)
    week_stats = earnings_summary(week_start, next_week)
    previous_week_start = week_start - timedelta(days=7)
    previous_week_stats = earnings_summary(previous_week_start, week_start)

    month_end = (
        month_start.replace(year=month_start.year + 1, month=1)
        if month_start.month == 12
        else month_start.replace(month=month_start.month + 1)
    )
    month_stats = earnings_summary(month_start, month_end)

    # Monthly earnings history (net earnings after commission)
    monthly = rows(db.execute("""
        SELECT
            strftime('%Y-%m', p.paid_at) AS month,
            COUNT(DISTINCT r.ride_id) AS rides,
            SUM(
                p.amount - CAST(ROUND(p.amount * ?) AS INTEGER)
            ) AS earnings_kzt
        FROM payments p
        JOIN rides r ON r.ride_id = p.ride_id
        WHERE p.payment_status = 'paid'
          AND r.driver_id = ?
        GROUP BY month
        ORDER BY month DESC
    """, (commission_rate, did)))

    monthly_tips = rows(db.execute("""
        SELECT strftime('%Y-%m', t.created_at) AS month, SUM(t.amount) AS tips_kzt
        FROM ride_tips t JOIN rides r ON r.ride_id = t.ride_id
        WHERE r.driver_id = ? GROUP BY month
    """, (did,)))
    monthly_tip_map = {r["month"]: int(r["tips_kzt"] or 0) for r in monthly_tips}
    for item in monthly:
        item["ride_earnings_kzt"] = int(item.get("earnings_kzt") or 0)
        item["tips_kzt"] = monthly_tip_map.get(item["month"], 0)
        item["earnings_kzt"] = item["ride_earnings_kzt"] + item["tips_kzt"]

    # Daily earnings for the last 7 days
    daily = rows(db.execute("""
        SELECT
            date(p.paid_at) AS day,
            COUNT(DISTINCT r.ride_id) AS rides,
            SUM(
                p.amount - CAST(ROUND(p.amount * ?) AS INTEGER)
            ) AS earnings_kzt
        FROM payments p
        JOIN rides r ON r.ride_id = p.ride_id
        WHERE p.payment_status = 'paid'
          AND r.driver_id = ?
          AND p.paid_at >= ?
          AND p.paid_at < ?
        GROUP BY date(p.paid_at)
        ORDER BY day
    """, (
        commission_rate,
        did,
        (today - timedelta(days=6)).strftime("%Y-%m-%d"),
        tomorrow.strftime("%Y-%m-%d")
    )))

    daily_tips = rows(db.execute("""
        SELECT date(t.created_at) AS day, SUM(t.amount) AS tips_kzt
        FROM ride_tips t JOIN rides r ON r.ride_id = t.ride_id
        WHERE r.driver_id = ? AND t.created_at >= ? AND t.created_at < ?
        GROUP BY date(t.created_at)
    """, (did, (today - timedelta(days=6)).strftime("%Y-%m-%d"), tomorrow.strftime("%Y-%m-%d"))))
    daily_tip_map = {r["day"]: int(r["tips_kzt"] or 0) for r in daily_tips}
    for item in daily:
        item["ride_earnings_kzt"] = int(item.get("earnings_kzt") or 0)
        item["tips_kzt"] = daily_tip_map.get(item["day"], 0)
        item["earnings_kzt"] = item["ride_earnings_kzt"] + item["tips_kzt"]

    # Recent paid transactions
    transactions = rows(db.execute("""
        SELECT
            p.payment_id,
            p.ride_id,
            p.amount AS gross_amount,
            CAST(ROUND(p.amount * ?) AS INTEGER) AS commission_kzt,
            p.amount - CAST(ROUND(p.amount * ?) AS INTEGER) AS net_amount,
            COALESCE(t.amount, 0) AS tip_amount,
            p.amount - CAST(ROUND(p.amount * ?) AS INTEGER) + COALESCE(t.amount, 0) AS total_driver_earnings,
            p.method,
            p.paid_at,
            r.pickup_address,
            r.dropoff_address
        FROM payments p
        JOIN rides r ON r.ride_id = p.ride_id
        LEFT JOIN ride_tips t ON t.ride_id = r.ride_id
        WHERE p.payment_status = 'paid'
          AND r.driver_id = ?
        ORDER BY p.paid_at DESC, p.payment_id DESC
        LIMIT 20
    """, (commission_rate, commission_rate, commission_rate, did)))

    # Driver's monthly ranking based on net earnings
    month = now_local().strftime("%Y-%m")

    ranking = [
        r[0] for r in db.execute("""
            SELECT r.driver_id
            FROM payments p
            JOIN rides r ON r.ride_id = p.ride_id
            WHERE p.payment_status = 'paid'
              AND strftime('%Y-%m', p.paid_at) = ?
            GROUP BY r.driver_id
            ORDER BY SUM(
                p.amount - CAST(ROUND(p.amount * ?) AS INTEGER)
            ) DESC
        """, (month, commission_rate))
    ]

    place = ranking.index(did) + 1 if did in ranking else None
    total_drivers = db.execute(
        "SELECT COUNT(*) FROM drivers"
    ).fetchone()[0]

    return jsonify({
        "commission_rate": commission_rate,
        "today": today_stats,
        "week": week_stats,
        "previous_week": previous_week_stats,
        "driver_id": did,
        "month_stats": month_stats,
        "daily": daily,
        "monthly": monthly,
        "transactions": transactions,
        "month": month,
        "place": place,
        "total_drivers": total_drivers
    })


@app.post("/api/rides/<int:ride_id>/start")
@require("driver")
def start_ride(ride_id):
    """Driver picked up the passenger: requested -> in_progress (Student 2, migration 010)."""
    ride, err = load_owned_ride(ride_id)
    if err:
        return err
    if ride["status"] != "requested":
        return bad("Only a ride that is waiting for pickup can be started", 409)
    db = get_db()
    db.execute("UPDATE rides SET status='in_progress', trip_started_at=? WHERE ride_id=?", (now_str(), ride_id))
    db.commit()
    return jsonify({"ride_id": ride_id, "status": "in_progress"})


@app.post("/api/rides/<int:ride_id>/complete")
@require("driver")
def complete_ride(ride_id):
    """Complete the ride + payment in one transaction (Section 9)."""
    b = body()
    method = b.get("method")
    if method not in ("cash", "card"):
        return bad("Payment method must be cash or card")
    ride, err = load_owned_ride(ride_id)
    if err:
        return err
    if ride["status"] == "requested":
        return bad("Start the ride first: press Start ride when the passenger is in the car", 409)
    if ride["status"] != "in_progress":
        return bad("Only a ride in progress can be finished", 409)
    status = "failed" if (method == "card" and b.get("simulate_fail")) else "paid"
    db = get_db()
    try:
        db.execute("BEGIN")
        db.execute("UPDATE rides SET status='completed', trip_finished_at=? WHERE ride_id=?", (now_str(), ride_id))
        db.execute("""INSERT INTO payments(ride_id, amount, method, payment_status, paid_at)
                      VALUES (?,?,?,?,?)""", (ride_id, ride["price"], method, status, now_str()))
        db.commit()
    except sqlite3.Error:
        db.rollback()
        return bad("Transaction error, changes rolled back", 500)
    return jsonify({"ride_id": ride_id, "payment_status": status})


@app.post("/api/rides/<int:ride_id>/pay")
@require("passenger", "driver")
def retry_payment(ride_id):
    """Card failed earlier: passenger pays again by card, or driver takes cash."""
    ride, err = load_owned_ride(ride_id)
    if err:
        return err
    method = "card" if g.user["role"] == "passenger" else "cash"
    if ride["status"] != "completed":
        return bad("Only a completed ride can be paid", 409)
    if has_paid(ride_id):
        return bad("This ride is already paid", 409)
    get_db().execute("""INSERT INTO payments(ride_id, amount, method, payment_status, paid_at)
                        VALUES (?,?,?, 'paid', ?)""", (ride_id, ride["price"], method, now_str()))
    get_db().commit()
    return jsonify({"ride_id": ride_id, "payment_status": "paid", "method": method})


# ---------------------------------------------------------------------------
# ADMIN
# ---------------------------------------------------------------------------
@app.get("/api/stats")
@require("admin")
def api_stats():
    db = get_db()
    one = lambda sql: db.execute(sql).fetchone()[0]
    month = now_local().strftime("%Y-%m")
    return jsonify({
        "passengers": one("SELECT COUNT(*) FROM passengers"),
        "drivers": one("SELECT COUNT(*) FROM drivers"),
        "cars": one("SELECT COUNT(*) FROM cars"),
        "rides": one("SELECT COUNT(*) FROM rides"),
        "payments": one("SELECT COUNT(*) FROM payments"),
        "active_rides": one("SELECT COUNT(*) FROM rides WHERE status IN ('requested','in_progress')"),
        "free_drivers": one("""SELECT COUNT(*) FROM drivers d WHERE EXISTS (SELECT 1 FROM cars c WHERE c.driver_id=d.driver_id)
                               AND NOT EXISTS (SELECT 1 FROM rides r WHERE r.driver_id=d.driver_id AND r.status IN ('requested','in_progress'))
                               AND EXISTS (SELECT 1 FROM driver_shifts s WHERE s.driver_id=d.driver_id AND s.ended_at IS NULL)"""),
        "online_drivers": one("SELECT COUNT(*) FROM driver_shifts WHERE ended_at IS NULL"),
        "month_revenue": db.execute(
            "SELECT COALESCE(SUM(amount),0) FROM payments WHERE payment_status='paid' AND strftime('%Y-%m',paid_at)=?",
            (month,)).fetchone()[0],
        "month": month,
    })


def validate_passenger(b):
    name, phone, email = (b.get("full_name") or "").strip(), (b.get("phone") or "").strip(), (b.get("email") or "").strip()
    if len(name) < 2:
        return bad("Enter the passenger's name")
    if not PHONE_RE.match(phone):
        return bad("Phone format: +7 7XX XXX XX XX")
    if not email or "@" not in email:
        return bad("Enter a valid email")
    if len(b.get("password") or "") < MIN_PASSWORD_LEN:
        return bad(f"Password must be at least {MIN_PASSWORD_LEN} characters")
    return None


@app.get("/api/passengers")
@require("admin")
def list_passengers():
    return jsonify(rows(get_db().execute("""
        SELECT p.passenger_id, p.full_name, p.phone, p.email, p.registration_date,
               (p.password_hash IS NOT NULL AND p.password_hash != '') AS password_hash,
               (SELECT COUNT(*) FROM rides r WHERE r.passenger_id=p.passenger_id) AS rides_count
        FROM passengers p ORDER BY p.passenger_id""")))


@app.post("/api/passengers")
@require("admin")
def add_passenger():
    b = body()
    err = validate_passenger(b)
    if err:
        return err
    try:
        cur = get_db().execute(
            "INSERT INTO passengers(full_name, phone, email, registration_date, password_hash) VALUES (?,?,?,date('now'),?)",
            (b["full_name"].strip(), b["phone"].strip(), (b.get("email") or "").strip() or None,
             generate_password_hash(b["password"])))
        get_db().commit()
    except sqlite3.IntegrityError:
        return bad("A passenger with this phone or email already exists", 409)
    return jsonify({"passenger_id": cur.lastrowid}), 201


@app.get("/api/drivers")
@require("admin")
def list_drivers():
    return jsonify(rows(get_db().execute("""
        SELECT d.driver_id, d.full_name, d.phone, d.email, d.license_number, d.rating,
               (d.password_hash IS NOT NULL AND d.password_hash != '') AS password_hash,
          (SELECT COUNT(*) FROM cars c WHERE c.driver_id=d.driver_id) AS cars_count,
          (SELECT COUNT(*) FROM rides r WHERE r.driver_id=d.driver_id AND r.status='completed') AS rides_done,
          EXISTS (SELECT 1 FROM rides r WHERE r.driver_id=d.driver_id AND r.status IN ('requested','in_progress')) AS busy
        FROM drivers d ORDER BY d.driver_id""")))


@app.post("/api/drivers")
@require("admin")
def add_driver():
    b = body()
    name, phone, lic = (b.get("full_name") or "").strip(), (b.get("phone") or "").strip(), (b.get("license_number") or "").strip().upper()
    email = (b.get("email") or "").strip()
    try:
        rating = float(b.get("rating") or 5)
    except ValueError:
        return bad("Rating must be a number from 1 to 5")
    if len(name) < 2:
        return bad("Enter the driver's name")
    if not PHONE_RE.match(phone):
        return bad("Phone format: +7 7XX XXX XX XX")
    if not email or "@" not in email:
        return bad("Enter a valid email")
    if len(lic) < 5:
        return bad("Enter the driving license number")
    if not 1 <= rating <= 5:
        return bad("Rating must be a number from 1 to 5")
    if len(b.get("password") or "") < MIN_PASSWORD_LEN:
        return bad(f"Password must be at least {MIN_PASSWORD_LEN} characters")
    try:
        cur = get_db().execute(
            "INSERT INTO drivers(full_name, phone, email, license_number, rating, password_hash) VALUES (?,?,?,?,?,?)",
            (name, phone, email, lic, rating, generate_password_hash(b["password"])))
        get_db().commit()
    except sqlite3.IntegrityError:
        return bad("A driver with this phone, email or license already exists", 409)
    return jsonify({"driver_id": cur.lastrowid}), 201


@app.get("/api/cars")
@require("admin")
def list_cars():
    return jsonify(rows(get_db().execute("""
        SELECT c.*, d.full_name AS driver_name FROM cars c
        JOIN drivers d ON d.driver_id=c.driver_id ORDER BY c.car_id""")))


@app.post("/api/cars")
@require("admin")
def add_car():
    b = body()
    plate = re.sub(r"\s+", " ", (b.get("plate_number") or "").strip().upper())
    model, color = (b.get("model") or "").strip(), (b.get("color") or "").strip()
    if not PLATE_RE.match(plate):
        return bad("Plate format: 123 ABC 02")
    if len(model) < 2:
        return bad("Enter the car model")
    car_class = b.get("car_class") or "economy"
    if car_class not in CAR_CLASSES:
        return bad("Car class must be economy, comfort, minivan or business")
    try:
        cur = get_db().execute(
            "INSERT INTO cars(driver_id, plate_number, model, color, car_class) VALUES (?,?,?,?,?)",
            (b.get("driver_id"), plate, model, color or None, car_class))
        get_db().commit()
    except sqlite3.IntegrityError as e:
        if "FOREIGN KEY" in str(e) or "NOT NULL" in str(e):
            return bad("This driver does not exist (driver_id → DRIVERS)", 422)
        return bad("A car with this plate already exists", 409)
    return jsonify({"car_id": cur.lastrowid}), 201


# ---------- Admin CRUD: Update and Delete (Student 2) ----------
# Create is the POST endpoints above, Read is the GET lists. Here are Update (PUT) and Delete (DELETE).
# A record that other tables still point to can't be deleted: the API says what is linked to it,
# and the FOREIGN KEY in the database refuses it anyway (PRAGMA foreign_keys = ON).

def linked_counts(db, checks, record_id):
    """[(label, count)] for the tables that still point to this record."""
    out = []
    for label, sql in checks:
        n = db.execute(sql, (record_id,)).fetchone()[0]
        if n:
            out.append(f"{n} {label}")
    return out


def delete_record(table, pk, record_id, checks, name):
    db = get_db()
    if not db.execute(f"SELECT 1 FROM {table} WHERE {pk}=?", (record_id,)).fetchone():
        return bad(f"{name} #{record_id} not found", 404)
    linked = linked_counts(db, checks, record_id)
    if linked:
        return bad(f"Can't delete {name.lower()} #{record_id}: still linked to " + ", ".join(linked)
                   + ". The foreign key keeps the history safe.", 409)
    try:
        db.execute(f"DELETE FROM {table} WHERE {pk}=?", (record_id,))
        db.commit()
    except sqlite3.IntegrityError:
        db.rollback()
        return bad(f"Can't delete {name.lower()} #{record_id}: other records still point to it (FOREIGN KEY)", 409)
    return jsonify({"deleted": True, pk: record_id})


@app.put("/api/passengers/<int:passenger_id>")
@require("admin")
def update_passenger(passenger_id):
    b = body()
    if not b.get("password"):
        b["password"] = "x" * MIN_PASSWORD_LEN          # empty password = keep the old one
        keep_password = True
    else:
        keep_password = False
    err = validate_passenger(b)
    if err:
        return err
    db = get_db()
    if not db.execute("SELECT 1 FROM passengers WHERE passenger_id=?", (passenger_id,)).fetchone():
        return bad(f"Passenger #{passenger_id} not found", 404)
    try:
        db.execute("UPDATE passengers SET full_name=?, phone=?, email=? WHERE passenger_id=?",
                   (b["full_name"].strip(), b["phone"].strip(), b["email"].strip(), passenger_id))
        if not keep_password:
            db.execute("UPDATE passengers SET password_hash=? WHERE passenger_id=?",
                       (generate_password_hash(b["password"]), passenger_id))
        db.commit()
    except sqlite3.IntegrityError:
        db.rollback()
        return bad("Another passenger already has this phone or email", 409)
    return jsonify({"passenger_id": passenger_id, "updated": True})


@app.delete("/api/passengers/<int:passenger_id>")
@require("admin")
def delete_passenger(passenger_id):
    # saved places go with the passenger (ON DELETE CASCADE); rides must stay
    return delete_record("passengers", "passenger_id", passenger_id,
                         [("rides", "SELECT COUNT(*) FROM rides WHERE passenger_id=?")], "Passenger")


@app.put("/api/drivers/<int:driver_id>")
@require("admin")
def update_driver(driver_id):
    b = body()
    name, phone, lic = (b.get("full_name") or "").strip(), (b.get("phone") or "").strip(), (b.get("license_number") or "").strip().upper()
    email = (b.get("email") or "").strip()
    try:
        rating = float(b.get("rating") or 5)
    except ValueError:
        return bad("Rating must be a number from 1 to 5")
    if len(name) < 2:
        return bad("Enter the driver's name")
    if not PHONE_RE.match(phone):
        return bad("Phone format: +7 7XX XXX XX XX")
    if not email or "@" not in email:
        return bad("Enter a valid email")
    if len(lic) < 5:
        return bad("Enter the driving license number")
    if not 1 <= rating <= 5:
        return bad("Rating must be a number from 1 to 5")
    password = b.get("password") or ""
    if password and len(password) < MIN_PASSWORD_LEN:
        return bad(f"Password must be at least {MIN_PASSWORD_LEN} characters")
    db = get_db()
    if not db.execute("SELECT 1 FROM drivers WHERE driver_id=?", (driver_id,)).fetchone():
        return bad(f"Driver #{driver_id} not found", 404)
    try:
        db.execute("UPDATE drivers SET full_name=?, phone=?, email=?, license_number=?, rating=? WHERE driver_id=?",
                   (name, phone, email, lic, rating, driver_id))
        if password:
            db.execute("UPDATE drivers SET password_hash=? WHERE driver_id=?", (generate_password_hash(password), driver_id))
        db.commit()
    except sqlite3.IntegrityError:
        db.rollback()
        return bad("Another driver already has this phone, email or license", 409)
    return jsonify({"driver_id": driver_id, "updated": True})


@app.delete("/api/drivers/<int:driver_id>")
@require("admin")
def delete_driver(driver_id):
    return delete_record("drivers", "driver_id", driver_id, [
        ("rides", "SELECT COUNT(*) FROM rides WHERE driver_id=?"),
        ("cars", "SELECT COUNT(*) FROM cars WHERE driver_id=?"),
        ("shifts", "SELECT COUNT(*) FROM driver_shifts WHERE driver_id=?"),
    ], "Driver")


@app.put("/api/cars/<int:car_id>")
@require("admin")
def update_car(car_id):
    b = body()
    plate = re.sub(r"\s+", " ", (b.get("plate_number") or "").strip().upper())
    model, color = (b.get("model") or "").strip(), (b.get("color") or "").strip()
    car_class = b.get("car_class") or "economy"
    if not PLATE_RE.match(plate):
        return bad("Plate format: 123 ABC 02")
    if len(model) < 2:
        return bad("Enter the car model")
    if car_class not in CAR_CLASSES:
        return bad("Car class must be economy, comfort, minivan or business")
    db = get_db()
    if not db.execute("SELECT 1 FROM cars WHERE car_id=?", (car_id,)).fetchone():
        return bad(f"Car #{car_id} not found", 404)
    try:
        db.execute("UPDATE cars SET driver_id=?, plate_number=?, model=?, color=?, car_class=? WHERE car_id=?",
                   (b.get("driver_id"), plate, model, color or None, car_class, car_id))
        db.commit()
    except sqlite3.IntegrityError as e:
        db.rollback()
        if "FOREIGN KEY" in str(e) or "NOT NULL" in str(e):
            return bad("This driver does not exist (driver_id → DRIVERS)", 422)
        return bad("Another car already has this plate", 409)
    return jsonify({"car_id": car_id, "updated": True})


@app.delete("/api/cars/<int:car_id>")
@require("admin")
def delete_car(car_id):
    return delete_record("cars", "car_id", car_id,
                         [("rides", "SELECT COUNT(*) FROM rides WHERE car_id=?")], "Car")


@app.get("/api/rides")
@require("admin")
def list_rides():
    sql, args, where = RIDE_SELECT, [], []
    if request.args.get("status") == "active":
        where.append("r.status IN ('requested','in_progress')")
    elif request.args.get("status"):
        where.append("r.status = ?")
        args.append(request.args["status"])
    
    q = (request.args.get("q") or "").strip().lower()
    if q:
        where.append("(LOWER(p.full_name) LIKE ? OR LOWER(d.full_name) LIKE ?)")
        like_q = f"%{q}%"
        args.extend([like_q, like_q])

    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY (r.status IN ('requested','in_progress')) DESC, r.start_time DESC LIMIT ?"
    args.append(int(request.args.get("limit", 200)))
    return jsonify(rows(get_db().execute(sql, args)))

@app.get("/api/payments")
@require("admin")
def list_payments():
    return jsonify(rows(get_db().execute("""
        SELECT p.*, r.passenger_id, r.driver_id FROM payments p
        JOIN rides r ON r.ride_id=p.ride_id ORDER BY p.payment_id DESC LIMIT 300""")))


EARNINGS_SQL = """SELECT d.driver_id,
       d.full_name,
       strftime('%Y-%m', p.paid_at) AS month,
       COUNT(DISTINCT r.ride_id)    AS rides,
       SUM(p.amount)                AS earnings_kzt
FROM payments p
JOIN rides   r ON r.ride_id   = p.ride_id
JOIN drivers d ON d.driver_id = r.driver_id
WHERE p.payment_status = 'paid'
  AND strftime('%Y-%m', p.paid_at) = :month
GROUP BY d.driver_id
ORDER BY earnings_kzt DESC;"""


@app.get("/api/reports/driver-earnings")
@require("admin")
def report_earnings():
    db = get_db()
    months = [r[0] for r in db.execute(
        "SELECT DISTINCT strftime('%Y-%m', paid_at) m FROM payments WHERE payment_status='paid' ORDER BY m DESC")]
    month = request.args.get("month") or (months[0] if months else now_local().strftime("%Y-%m"))
    data = rows(db.execute(EARNINGS_SQL, {"month": month}))
    places = rows(db.execute("""SELECT pickup_address AS place, COUNT(*) AS rides FROM rides
                                GROUP BY pickup_address ORDER BY rides DESC LIMIT 6"""))
    methods = rows(db.execute("""SELECT method, COUNT(*) AS n, SUM(amount) AS total FROM payments
                                 WHERE payment_status='paid' GROUP BY method"""))
    unpaid = rows(db.execute("""SELECT r.ride_id, r.price FROM rides r WHERE r.status='completed'
                                AND NOT EXISTS (SELECT 1 FROM payments p WHERE p.ride_id=r.ride_id
                                                AND p.payment_status='paid')"""))
    return jsonify({"month": month, "months": months, "sql": EARNINGS_SQL, "rows": data,
                    "top_pickups": places, "methods": methods, "unpaid": unpaid})


@app.get("/api/driver_shifts")
@require("admin")
def list_shifts():
    return jsonify(rows(get_db().execute(
        "SELECT * FROM driver_shifts ORDER BY (ended_at IS NULL) DESC, started_at DESC LIMIT 300")))


HOURS_SQL = """SELECT d.driver_id,
       d.full_name,
       COUNT(s.shift_id) AS shifts,
       ROUND(SUM(julianday(COALESCE(s.ended_at, :now)) - julianday(s.started_at)) * 24, 1) AS hours
FROM driver_shifts s
JOIN drivers d ON d.driver_id = s.driver_id
WHERE s.started_at >= :since
GROUP BY d.driver_id
ORDER BY hours DESC;"""


@app.get("/api/reports/driver-hours")
@require("admin")
def report_hours():
    """Hours online per driver over the last 7 days (an open shift counts until now)."""
    since = (now_local() - timedelta(days=7)).strftime("%Y-%m-%d %H:%M")
    data = rows(get_db().execute(HOURS_SQL, {"now": now_str(), "since": since}))
    return jsonify({"since": since, "sql": HOURS_SQL, "rows": data})


@app.get("/api/conditions")
def get_conditions():
    """Traffic, accident and weather right now (public: the map shows them to everybody)."""
    db = get_db()
    c = current_conditions(db)
    c["districts"] = DISTRICTS
    c["rates"] = {r["rule_key"]: r["amount"] for r in db.execute(
        "SELECT rule_key, amount FROM fare_rules WHERE active=1 AND rule_key IN "
        "('traffic_moderate','traffic_heavy','accident','rain','snow')")}
    return jsonify(c)


@app.post("/api/conditions")
@require("admin")
def set_conditions():
    """Admin sets the traffic, the district with an accident and the weather mode."""
    db, b = get_db(), body()
    new = {}
    if "traffic" in b:
        if b["traffic"] not in TRAFFIC_LEVELS:
            return bad("Traffic must be free, moderate or heavy")
        new["traffic"] = b["traffic"]
    if "accident_district" in b:
        if b["accident_district"] not in ("",) + tuple(DISTRICTS):
            return bad("Unknown district")
        new["accident_district"] = b["accident_district"]
    if "weather_mode" in b:
        if b["weather_mode"] not in WEATHER_MODES:
            return bad("Weather must be auto, clear, rain or snow")
        new["weather_mode"] = b["weather_mode"]
    for k, v in new.items():
        db.execute("INSERT INTO conditions(key, value, updated_at) VALUES (?,?,?) "
                   "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
                   (k, v, now_str()))
    db.commit()
    return get_conditions()


@app.get("/api/conditions/rows")
@require("admin")
def list_condition_rows():
    """The CONDITIONS table as it is stored, for the admin Database tab."""
    return jsonify(rows(get_db().execute("SELECT key, value, updated_at FROM conditions ORDER BY key")))


@app.get("/api/ride_tips")
@require("admin")
def list_ride_tips():
    """The RIDE_TIPS table, for the admin Database tab."""
    return jsonify(rows(get_db().execute("SELECT tip_id, ride_id, amount, created_at FROM ride_tips ORDER BY tip_id DESC")))


@app.get("/api/saved_places")
@require("admin")
def list_saved_places():
    return jsonify(rows(get_db().execute("SELECT * FROM saved_places ORDER BY place_id")))


@app.get("/api/fares")
def public_fares():
    """All active prices, for the passenger's price panel (no login needed)."""
    return jsonify(rows(get_db().execute(
        "SELECT rule_key, name, kind, amount, applies_to FROM fare_rules WHERE active=1 ORDER BY rowid")))


@app.get("/api/fare_rules")
@require("admin")
def list_fare_rules():
    return jsonify(rows(get_db().execute("SELECT * FROM fare_rules ORDER BY rowid")))


@app.post("/api/fare_rules/<rule_key>")
@require("admin")
def update_fare_rule(rule_key):
    """Admin changes a price or switches an extra charge on/off. New bookings use it at once;
    rides already booked keep the price saved in rides.price."""
    db, b = get_db(), body()
    rule = db.execute("SELECT * FROM fare_rules WHERE rule_key=?", (rule_key,)).fetchone()
    if not rule:
        return bad("No such price rule", 404)
    try:
        amount = float(b.get("amount", rule["amount"]))
    except (TypeError, ValueError):
        return bad("The amount must be a number")
    active = 1 if b.get("active", rule["active"]) in (1, True, "1", "true") else 0
    if rule_key in CORE_RULES and not active:
        return bad("Base fare, price per km and minimum fare cannot be switched off")
    if rule["kind"] == "multiplier" and not 1 <= amount <= 3:
        return bad("A multiplier must be between 1 and 3")
    if amount <= 0:
        return bad("The amount must be more than 0")
    if rule["kind"] != "multiplier" and amount > 100000:
        return bad("The amount is too large")
    db.execute("UPDATE fare_rules SET amount=?, active=?, updated_at=? WHERE rule_key=?",
               (amount, active, now_str(), rule_key))
    db.commit()
    return jsonify(dict(db.execute("SELECT * FROM fare_rules WHERE rule_key=?", (rule_key,)).fetchone()))


@app.post("/api/reset")
@require("admin")
def api_reset():
    close_db(None)
    init_db(force=True)
    return jsonify({"ok": True})


init_db()

if __name__ == "__main__":
    # Local run: python app.py. On a server we use gunicorn instead (see README, "Deploy").
    app.run(debug=os.environ.get("FLASK_DEBUG", "1") == "1", port=int(os.environ.get("PORT", 5000)))
