"""Scheduled rides (migration 013) and Smart Fare Forecast (Student 2). Run: python -m pytest
The clock is replaced in the tests (now_local), so they don't depend on the real time."""
import sqlite3
from datetime import datetime, timedelta

import pytest
import app as taxi_app

RIDE = {"pickup": "KBTU (59 Tole Bi St)", "dropoff": "Dostyk Plaza"}
NOW = datetime(2026, 12, 9, 12, 0)          # a Wednesday at noon


@pytest.fixture
def clock(monkeypatch):
    """Fake Almaty time. clock.now = ... moves it."""
    class Clock:
        now = NOW
    c = Clock()
    monkeypatch.setattr(taxi_app, "now_local", lambda: c.now)
    return c


@pytest.fixture
def client(tmp_path, monkeypatch, clock):
    monkeypatch.setattr(taxi_app, "DB_PATH", str(tmp_path / "test_taxi.db"))
    taxi_app.app.config["TESTING"] = True
    taxi_app.init_db(force=True)
    con = sqlite3.connect(taxi_app.DB_PATH)
    con.execute("DELETE FROM scheduled_rides")      # start without the demo schedule
    con.commit()
    con.close()
    with taxi_app.app.test_client() as c:
        yield c


def login(client, role="passenger", phone="+7 701 214 55 10"):
    body = {"role": role, "password": "admin123"} if role == "admin" else {"role": role, "phone": phone, "password": "demo123"}
    return {"Authorization": "Bearer " + client.post("/api/login", json=body).get_json()["token"]}


def at(hours=0, minutes=0):
    return (NOW + timedelta(hours=hours, minutes=minutes)).strftime("%Y-%m-%dT%H:%M")


def schedule(client, when, headers=None, **extra):
    return client.post("/api/scheduled", json={**RIDE, "pickup_at": when, **extra}, headers=headers or login(client))


def db_row(sql, *args):
    con = sqlite3.connect(taxi_app.DB_PATH)
    row = con.execute(sql, args).fetchone()
    con.close()
    return row


# TEST 1: a scheduled ride is saved as waiting; the price uses the rules of the pickup time (night fare at 23:30)
def test_schedule_uses_pickup_time_price(client):
    r = schedule(client, at(11, 30))                 # 23:30
    assert r.status_code == 201, r.get_json()
    s = r.get_json()
    assert s["status"] == "waiting" and s["ride_id"] is None
    assert any(l["rule"] == "night" for l in s["quote"]["lines"])
    day = schedule(client, at(2)).get_json()          # 14:00, no night fare
    assert day["price"] < s["price"]


# TEST 2: too soon or too far is refused
def test_schedule_time_limits(client):
    assert schedule(client, at(0, 10)).status_code == 400          # 10 min ahead
    assert schedule(client, at(24 * 8)).status_code == 400         # 8 days ahead
    assert schedule(client, "tomorrow").status_code == 400


# TEST 3: 15 minutes before the pickup the schedule becomes a normal ride with a driver and the same price
def test_dispatch_before_pickup(client, clock):
    s = schedule(client, at(2)).get_json()
    clock.now = NOW + timedelta(hours=1, minutes=40)     # 20 min before: still waiting
    mine = client.get("/api/my/scheduled", headers=login(client)).get_json()
    assert mine[0]["status"] == "waiting"
    clock.now = NOW + timedelta(hours=1, minutes=50)     # 10 min before: dispatched
    mine = client.get("/api/my/scheduled", headers=login(client)).get_json()
    assert mine[0]["status"] == "dispatched" and mine[0]["ride_status"] == "requested"
    ride = db_row("SELECT price, status, driver_id FROM rides WHERE ride_id=?", mine[0]["ride_id"])
    assert ride[0] == s["price"] and ride[1] == "requested" and ride[2]


# TEST 4: if no driver is online the schedule waits, and 30 min after the pickup time it is missed
def test_no_driver_then_missed(client, clock):
    schedule(client, at(2))
    con = sqlite3.connect(taxi_app.DB_PATH)
    con.execute("UPDATE driver_shifts SET ended_at=? WHERE ended_at IS NULL", (NOW.strftime("%Y-%m-%d %H:%M"),))
    con.commit()
    con.close()
    clock.now = NOW + timedelta(hours=1, minutes=55)
    assert client.get("/api/my/scheduled", headers=login(client)).get_json()[0]["status"] == "waiting"
    clock.now = NOW + timedelta(hours=2, minutes=31)
    assert client.get("/api/my/scheduled", headers=login(client)).get_json()[0]["status"] == "missed"


# TEST 5: cancel: own waiting schedule yes; someone else's no; after dispatch no
def test_cancel_rules(client, clock):
    a = schedule(client, at(3)).get_json()
    other = login(client, phone="+7 705 330 12 87")
    assert client.post(f"/api/scheduled/{a['schedule_id']}/cancel", headers=other).status_code == 403
    assert client.post(f"/api/scheduled/{a['schedule_id']}/cancel", headers=login(client)).status_code == 200
    b = schedule(client, at(4)).get_json()
    clock.now = NOW + timedelta(hours=3, minutes=50)
    client.get("/api/my/scheduled", headers=login(client))           # dispatches b
    assert client.post(f"/api/scheduled/{b['schedule_id']}/cancel", headers=login(client)).status_code == 409


# TEST 6: at most 3 waiting schedules, and not two for the same minute
def test_limits(client):
    assert schedule(client, at(3)).status_code == 201
    assert schedule(client, at(3)).status_code == 409                # same minute
    assert schedule(client, at(4)).status_code == 201
    assert schedule(client, at(5)).status_code == 201
    assert schedule(client, at(6)).status_code == 409                # 4th one


# TEST 7: the database itself refuses wrong rows
def test_constraints(client):
    con = sqlite3.connect(taxi_app.DB_PATH)
    con.execute("PRAGMA foreign_keys = ON")
    ok = ("INSERT INTO scheduled_rides(passenger_id, pickup_address, dropoff_address, pickup_at, price, created_at, status, ride_id) "
          "VALUES (1, 'A', 'B', '2026-12-10 10:00', 900, '2026-12-09 12:00', ?, ?)")
    with pytest.raises(sqlite3.IntegrityError):
        con.execute(ok, ("dispatched", None))                         # dispatched needs a ride
    with pytest.raises(sqlite3.IntegrityError):
        con.execute(ok, ("waiting", 1))                               # waiting can't have a ride
    with pytest.raises(sqlite3.IntegrityError):
        con.execute(ok.replace("'2026-12-10 10:00'", "'2026-12-01 10:00'"), ("waiting", None))   # pickup before booking
    with pytest.raises(sqlite3.IntegrityError):
        con.execute(ok.replace("'B'", "'A'"), ("waiting", None))      # same pickup and drop-off
    con.close()


# TEST 8: forecast: 24 hours, night and rush hour cost more than noon, the cheapest future hour is suggested
def test_forecast_hours(client):
    f = client.post("/api/forecast", json=RIDE, headers=login(client)).get_json()
    by_hour = {h["hour"]: h for h in f["hours"]}
    assert len(by_hour) == 24
    assert by_hour[23]["price"] > by_hour[13]["price"] and "night" in by_hour[23]["extras"]
    assert by_hour[18]["price"] > by_hour[13]["price"] and "rush" in by_hour[18]["extras"]
    assert by_hour[12]["now"] and by_hour[8]["past"]
    assert f["cheapest"] == min(h["price"] for h in f["hours"] if not h["past"])
    assert all(by_hour[h]["price"] == f["cheapest"] for h in f["best_hours"])
    assert 8 not in f["best_hours"]                                    # past hours are not suggested


# TEST 9: forecast for Saturday has no rush hour; the class multiplies every hour; wrong date is refused
def test_forecast_weekend_and_class(client):
    sat = client.post("/api/forecast", json={**RIDE, "date": "2026-12-12"}, headers=login(client)).get_json()
    assert all("rush" not in h["extras"] for h in sat["hours"])
    van = client.post("/api/forecast", json={**RIDE, "date": "2026-12-12", "car_class": "minivan"},
                      headers=login(client)).get_json()
    assert all(v["price"] > e["price"] for v, e in zip(van["hours"], sat["hours"]))
    assert client.post("/api/forecast", json={**RIDE, "date": "2027-03-01"}, headers=login(client)).status_code == 400


# TEST 10: the admin sees all scheduled rides; a driver can't schedule
def test_roles(client):
    schedule(client, at(3))
    assert len(client.get("/api/scheduled_rides", headers=login(client, "admin")).get_json()) == 1
    drv = login(client, "driver", "+7 701 555 20 11")
    assert schedule(client, at(3), headers=drv).status_code == 403
