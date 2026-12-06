"""Tests for the admin search across passengers, drivers, cars and rides. Run: python -m pytest test_search.py"""
import pytest
import app as taxi_app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(taxi_app, "DB_PATH", str(tmp_path / "test_search.db"))
    taxi_app.app.config["TESTING"] = True
    taxi_app.init_db(force=True)
    with taxi_app.app.test_client() as c:
        yield c


def admin(client):
    return {"Authorization": "Bearer " + client.post("/api/login", json={"role": "admin", "password": "admin123"}).get_json()["token"]}


def search(client, q):
    r = client.get("/api/search", query_string={"q": q}, headers=admin(client))
    assert r.status_code == 200
    return r.get_json()


# TEST 1: a name finds the passenger, and the rides of that passenger
def test_passenger_name(client):
    d = search(client, "aigerim")
    assert [p["full_name"] for p in d["passengers"]] == ["Aigerim Seitova"]
    assert d["rides"] and all("Aigerim" in r["passenger_name"] for r in d["rides"])


# TEST 2: drivers by name, by phone digits and by license
def test_driver_name_phone_license(client):
    one = search(client, "Nursultan")["drivers"]
    assert one and one[0]["full_name"].startswith("Nursultan")
    phone = one[0]["phone"].replace(" ", "")[-7:]
    assert search(client, phone)["drivers"][0]["driver_id"] == one[0]["driver_id"]
    lic = one[0]["license_number"][-4:]
    assert any(x["driver_id"] == one[0]["driver_id"] for x in search(client, lic)["drivers"])


# TEST 3: cars by plate with or without spaces, and by model
def test_car_plate_and_model(client):
    plate = search(client, "Elantra")["cars"][0]["plate_number"]          # e.g. "087 BTR 02"
    squashed = plate.replace(" ", "")[:6].lower()
    assert any(c["plate_number"] == plate for c in search(client, squashed)["cars"])
    assert search(client, "elantra")["cars"]


# TEST 4: "#5" finds ride 5 first; a place name finds rides
def test_ride_id_and_place(client):
    assert search(client, "#5")["rides"][0]["ride_id"] == 5
    d = search(client, "airport")
    assert d["rides"] and all("Airport" in r["pickup_address"] + r["dropoff_address"] or "airport" in "" for r in d["rides"])


# TEST 5: short or empty query gives nothing; strange input is safe (parameters, no SQL injection)
def test_short_and_unsafe_queries(client):
    assert search(client, "a")["total"] == 0
    assert search(client, "")["total"] == 0
    assert search(client, "' OR 1=1 --")["total"] == 0
    assert search(client, "%%")["total"] == 0          # wildcards alone find nothing


# TEST 6: only the admin can search
def test_admin_only(client):
    assert client.get("/api/search?q=aigerim").status_code == 401
    p = client.post("/api/login", json={"role": "passenger", "login": "aigerim.s@mail.kz", "password": "demo123"}).get_json()["token"]
    assert client.get("/api/search?q=aigerim", headers={"Authorization": "Bearer " + p}).status_code == 403
