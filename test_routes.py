"""Tests for road routes: GET /api/rides/<id>/route. Run: python -m pytest test_routes.py"""
import io
import json
import pytest
import app as taxi_app

PASS = "demo123"
DRIVER_EMAIL = "daniyar.abenov@gmail.com"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(taxi_app, "DB_PATH", str(tmp_path / "test_routes.db"))
    taxi_app.app.config["TESTING"] = True
    taxi_app.init_db(force=True)
    taxi_app._route_cache.clear()
    with taxi_app.app.test_client() as c:
        yield c


def login(client, **creds):
    r = client.post("/api/login", json=creds)
    return {"Authorization": "Bearer " + r.get_json()["token"]}


def passenger(client, email="aigerim.s@mail.kz"):
    return login(client, role="passenger", login=email, password=PASS)


def book(client, headers, pickup="KBTU", dropoff="Almaty Airport"):
    r = client.post("/api/rides", json={"pickup": pickup, "dropoff": dropoff}, headers=headers)
    assert r.status_code == 201, r.get_json()
    return r.get_json()


def places():
    return taxi_app.PLACE_BY_NAME


def names():
    return list(taxi_app.PLACE_BY_NAME)


def a_ride(client):
    h = passenger(client)
    n = names()
    return h, book(client, h, n[0], n[1])


# TEST 1: the route has two legs: driver -> pickup and pickup -> drop-off
def test_route_has_two_legs(client):
    h, ride = a_ride(client)
    d = client.get(f"/api/rides/{ride['ride_id']}/route", headers=h).get_json()
    assert d["to_passenger"]["to"] == ride["pickup_address"]
    assert d["trip"]["from"] == ride["pickup_address"] and d["trip"]["to"] == ride["dropoff_address"]
    assert d["driver_position"]["simulated"] is True
    assert d["to_passenger"]["from"] != ride["pickup_address"]


# TEST 2: routing service switched off -> straight line fallback, page still works
def test_straight_fallback(client):
    h, ride = a_ride(client)
    d = client.get(f"/api/rides/{ride['ride_id']}/route", headers=h).get_json()
    assert d["trip"]["source"] == "straight" and len(d["trip"]["points"]) == 2
    assert d["trip"]["km"] > 0 and d["trip"]["min"] >= 5


class FakeResp(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): return False


def fake_osrm(calls):
    def fake(req, timeout=0):
        calls.append(req.full_url)
        body = {"routes": [{"distance": 12345, "duration": 900,
                            "geometry": {"coordinates": [[76.9, 43.2], [76.91, 43.21], [76.92, 43.22]]}}]}
        return FakeResp(json.dumps(body).encode())
    return fake


# TEST 3: road route from OSRM: [lng, lat] becomes [lat, lng]; km and minutes come from the service
def test_road_route_from_osrm(client, monkeypatch):
    monkeypatch.setenv("ROUTING_AUTO", "1")
    calls = []
    monkeypatch.setattr(taxi_app.urllib.request, "urlopen", fake_osrm(calls))
    h, ride = a_ride(client)
    d = client.get(f"/api/rides/{ride['ride_id']}/route", headers=h).get_json()
    t = d["trip"]
    assert t["source"] == "road" and t["points"][0] == [43.2, 76.9] and t["km"] == 12.3 and t["min"] == 15


# TEST 4: the same route is asked from the service only once
def test_route_is_cached(client, monkeypatch):
    monkeypatch.setenv("ROUTING_AUTO", "1")
    calls = []
    monkeypatch.setattr(taxi_app.urllib.request, "urlopen", fake_osrm(calls))
    h, ride = a_ride(client)
    client.get(f"/api/rides/{ride['ride_id']}/route", headers=h)
    n = len(calls)
    client.get(f"/api/rides/{ride['ride_id']}/route", headers=h)
    assert len(calls) == n and n >= 2


# TEST 5: a failed request is not cached forever: it is retried after ROUTE_RETRY_SEC
def test_failed_request_is_retried(client, monkeypatch):
    monkeypatch.setenv("ROUTING_AUTO", "1")
    def boom(req, timeout=0):
        raise OSError("down")
    monkeypatch.setattr(taxi_app.urllib.request, "urlopen", boom)
    a, b = list(places().values())[:2]
    assert taxi_app.fetch_road_route(a, b)["source"] == "straight"
    calls = []
    monkeypatch.setattr(taxi_app.urllib.request, "urlopen", fake_osrm(calls))
    assert taxi_app.fetch_road_route(a, b)["source"] == "straight" and not calls   # still waiting
    taxi_app._route_cache[(a["name"], b["name"])]["at"] -= taxi_app.ROUTE_RETRY_SEC + 1
    assert taxi_app.fetch_road_route(a, b)["source"] == "road"


# TEST 6: access control
def test_route_access_control(client):
    h, ride = a_ride(client)
    url = f"/api/rides/{ride['ride_id']}/route"
    assert client.get(url).status_code == 401
    assert client.get(url, headers=passenger(client, "aigerim.s@mail.kz")).status_code == 200
    other = client.get("/api/demo-accounts").get_json()["passengers"]
    mail = next(a["email"] for a in other if a.get("email") and a["email"] != "aigerim.s@mail.kz")
    assert client.get(url, headers=passenger(client, mail)).status_code == 403
    assert client.get(url.replace(str(ride["ride_id"]), "99999"), headers=h).status_code == 404
    assert client.get(url, headers=login(client, role="admin", password="admin123")).status_code == 200


# TEST 7: the assigned driver sees the same route, another driver does not
def test_driver_sees_route(client):
    h, ride = a_ride(client)
    drivers = client.get("/api/demo-accounts").get_json()["drivers"]
    for acc in drivers:
        dh = login(client, role="driver", login=acc["email"], password=PASS)
        r = client.get(f"/api/rides/{ride['ride_id']}/route", headers=dh)
        mine = client.get("/api/driver/rides", headers=dh).get_json()
        assert r.status_code == (200 if any(x["ride_id"] == ride["ride_id"] for x in mine) else 403)


# TEST 8: driver position is the end of his last finished ride, or a fixed point for a new driver
def test_driver_start_place(client):
    db = taxi_app.sqlite3.connect(taxi_app.DB_PATH)
    db.row_factory = taxi_app.sqlite3.Row
    n = names()
    ride = {"driver_id": 9999, "ride_id": 0}
    p = taxi_app.driver_start_place(db, ride, places()[n[0]])
    assert p["name"] != n[0]
    done = db.execute("SELECT driver_id, dropoff_address FROM rides WHERE status='completed' LIMIT 1").fetchone()
    q = taxi_app.driver_start_place(db, {"driver_id": done["driver_id"], "ride_id": 0}, {"name": "nowhere"})
    assert q["name"] in names()
