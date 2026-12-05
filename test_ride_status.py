"""Tests for Start ride / Finish ride (Student 2, migration 010). Run: python -m pytest"""
import sqlite3

import pytest
import app as taxi_app

RIDE = {"pickup": "KBTU (59 Tole Bi St)", "dropoff": "Dostyk Plaza"}
DRIVER_PHONES = ["+7 701 555 20 11", "+7 707 412 87 30", "+7 775 300 64 92",
                 "+7 702 909 15 43", "+7 747 616 02 58", "+7 778 140 39 07"]


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(taxi_app, "DB_PATH", str(tmp_path / "test_taxi.db"))
    taxi_app.app.config["TESTING"] = True
    taxi_app.init_db(force=True)
    with taxi_app.app.test_client() as c:
        yield c


def login(client, role, phone):
    r = client.post("/api/login", json={"role": role, "phone": phone, "password": "demo123"})
    assert r.status_code == 200, r.get_json()
    return {"Authorization": "Bearer " + r.get_json()["token"]}


def passenger(client):
    return login(client, "passenger", "+7 701 214 55 10")


def book(client):
    """Book a ride and return (ride, headers of its driver)."""
    r = client.post("/api/rides", json=RIDE, headers=passenger(client))
    assert r.status_code == 201, r.get_json()
    ride = r.get_json()
    return ride, login(client, "driver", DRIVER_PHONES[ride["driver_id"] - 1])


def status_of(ride_id):
    con = sqlite3.connect(taxi_app.DB_PATH)
    row = con.execute("SELECT status, trip_started_at, trip_finished_at FROM rides WHERE ride_id=?",
                      (ride_id,)).fetchone()
    con.close()
    return row


# TEST 1: full flow requested -> in_progress -> completed, both times are saved
def test_start_then_finish(client):
    ride, drv = book(client)
    assert status_of(ride["ride_id"])[0] == "requested"
    r = client.post(f"/api/rides/{ride['ride_id']}/start", headers=drv)
    assert r.status_code == 200 and r.get_json()["status"] == "in_progress"
    status, started, finished = status_of(ride["ride_id"])
    assert status == "in_progress" and started and finished is None
    r = client.post(f"/api/rides/{ride['ride_id']}/complete", json={"method": "cash"}, headers=drv)
    assert r.status_code == 200
    status, started, finished = status_of(ride["ride_id"])
    assert status == "completed" and finished >= started


# TEST 2: the driver can't finish a ride before starting it
def test_finish_without_start_refused(client):
    ride, drv = book(client)
    r = client.post(f"/api/rides/{ride['ride_id']}/complete", json={"method": "cash"}, headers=drv)
    assert r.status_code == 409
    assert status_of(ride["ride_id"])[0] == "requested"


# TEST 3: a ride can be started only once
def test_start_twice_refused(client):
    ride, drv = book(client)
    assert client.post(f"/api/rides/{ride['ride_id']}/start", headers=drv).status_code == 200
    assert client.post(f"/api/rides/{ride['ride_id']}/start", headers=drv).status_code == 409


# TEST 4: another driver can't start someone else's ride
def test_other_driver_cannot_start(client):
    ride, _ = book(client)
    other = DRIVER_PHONES[ride["driver_id"] % 5]          # a different driver
    r = client.post(f"/api/rides/{ride['ride_id']}/start", headers=login(client, "driver", other))
    assert r.status_code == 403


# TEST 5: the passenger can't start the ride
def test_passenger_cannot_start(client):
    ride, _ = book(client)
    assert client.post(f"/api/rides/{ride['ride_id']}/start", headers=passenger(client)).status_code == 403


# TEST 6: after the start the passenger can't cancel, but the admin still can
def test_cancel_after_start(client):
    ride, drv = book(client)
    client.post(f"/api/rides/{ride['ride_id']}/start", headers=drv)
    r = client.post(f"/api/rides/{ride['ride_id']}/cancel", headers=passenger(client))
    assert r.status_code == 409
    admin = client.post("/api/login", json={"role": "admin", "password": "admin123"}).get_json()["token"]
    r = client.post(f"/api/rides/{ride['ride_id']}/cancel", headers={"Authorization": "Bearer " + admin})
    assert r.status_code == 200


# TEST 7: a ride in progress still counts as active (no second booking, driver busy, can't go offline)
def test_in_progress_is_active(client):
    ride, drv = book(client)
    client.post(f"/api/rides/{ride['ride_id']}/start", headers=drv)
    assert client.post("/api/rides", json=RIDE, headers=passenger(client)).status_code == 409
    assert client.post("/api/driver/offline", headers=drv).status_code == 409
    mine = client.get("/api/driver/rides", headers=drv).get_json()
    assert mine[0]["ride_id"] == ride["ride_id"] and mine[0]["passenger_phone"]


# TEST 8: the database itself refuses a wrong status and a finish time before the start
def test_constraints(client):
    ride, _ = book(client)
    con = sqlite3.connect(taxi_app.DB_PATH)
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("UPDATE rides SET status='driving' WHERE ride_id=?", (ride["ride_id"],))
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("UPDATE rides SET trip_started_at='2026-12-05 12:00', trip_finished_at='2026-12-05 11:00' "
                    "WHERE ride_id=?", (ride["ride_id"],))
    con.close()


# TEST 9: an old database (before migration 010) is upgraded and keeps all its rides
def test_old_database_upgrade(tmp_path, monkeypatch):
    path = str(tmp_path / "old.db")
    con = sqlite3.connect(path)
    con.executescript("""
        CREATE TABLE passengers (passenger_id INTEGER PRIMARY KEY, full_name TEXT, phone TEXT, registration_date TEXT);
        CREATE TABLE drivers (driver_id INTEGER PRIMARY KEY, full_name TEXT, phone TEXT, license_number TEXT, rating REAL);
        CREATE TABLE cars (car_id INTEGER PRIMARY KEY, driver_id INTEGER, plate_number TEXT, model TEXT, color TEXT);
        CREATE TABLE IF NOT EXISTS rides (
            ride_id INTEGER PRIMARY KEY AUTOINCREMENT,
            passenger_id INTEGER NOT NULL REFERENCES passengers(passenger_id),
            driver_id INTEGER NOT NULL REFERENCES drivers(driver_id),
            car_id INTEGER NOT NULL REFERENCES cars(car_id),
            pickup_address TEXT NOT NULL, dropoff_address TEXT NOT NULL, start_time TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'requested' CHECK (status IN ('requested','completed','cancelled')),
            price INTEGER NOT NULL CHECK (price > 0));
        CREATE TABLE payments (payment_id INTEGER PRIMARY KEY, ride_id INTEGER REFERENCES rides(ride_id), amount INTEGER);
        INSERT INTO passengers VALUES (1, 'A', '1', '2026-01-01');
        INSERT INTO drivers VALUES (1, 'B', '2', 'L1', 5);
        INSERT INTO cars VALUES (1, 1, 'P1', 'M', 'white');
        INSERT INTO rides (passenger_id, driver_id, car_id, pickup_address, dropoff_address, start_time, status, price)
        VALUES (1, 1, 1, 'a', 'b', '2026-01-01 10:00', 'completed', 900);
        INSERT INTO payments VALUES (1, 1, 900);
    """)
    taxi_app.migrate_ride_status(con)
    con.execute("UPDATE rides SET status='in_progress' WHERE ride_id=1")          # allowed now
    cols = [r[1] for r in con.execute("PRAGMA table_info(rides)")]
    assert "trip_started_at" in cols and "trip_finished_at" in cols
    assert con.execute("SELECT price FROM rides WHERE ride_id=1").fetchone()[0] == 900
    assert con.execute("SELECT COUNT(*) FROM payments").fetchone()[0] == 1
    assert con.execute("PRAGMA foreign_key_check").fetchall() == []
    taxi_app.migrate_ride_status(con)                                            # second run changes nothing
    con.close()

