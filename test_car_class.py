"""Tests for car classes Economy / Comfort / Minivan / Business (Student 2, migrations 011-012). Run: python -m pytest"""
import sqlite3
from datetime import datetime

import pytest
import app as taxi_app

RIDE = {"pickup": "KBTU (59 Tole Bi St)", "dropoff": "Dostyk Plaza"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(taxi_app, "DB_PATH", str(tmp_path / "test_taxi.db"))
    taxi_app.app.config["TESTING"] = True
    taxi_app.init_db(force=True)
    with taxi_app.app.test_client() as c:
        yield c


def passenger(client, phone="+7 701 214 55 10"):
    r = client.post("/api/login", json={"role": "passenger", "phone": phone, "password": "demo123"})
    return {"Authorization": "Bearer " + r.get_json()["token"]}


def admin(client):
    r = client.post("/api/login", json={"role": "admin", "password": "admin123"})
    return {"Authorization": "Bearer " + r.get_json()["token"]}


def car_class_of(car_id):
    con = sqlite3.connect(taxi_app.DB_PATH)
    row = con.execute("SELECT car_class FROM cars WHERE car_id=?", (car_id,)).fetchone()
    con.close()
    return row[0]


# TEST 1: the quote shows the same route in all four classes, Economy < Comfort < Minivan < Business
def test_quote_has_four_classes(client):
    q = client.post("/api/quote", json=RIDE, headers=passenger(client)).get_json()
    prices = {c["key"]: c["price"] for c in q["classes"]}
    assert set(prices) == {"economy", "comfort", "minivan", "business"}
    assert prices["economy"] < prices["comfort"] < prices["minivan"] < prices["business"]
    assert q["car_class"] == "economy" and q["price"] == prices["economy"]


# TEST 2: the class line is in the breakdown and the lines still add up to the price
def test_class_line_in_breakdown(client):
    q = client.post("/api/quote", json={**RIDE, "car_class": "comfort"}, headers=passenger(client)).get_json()
    assert any(l["rule"] == "class_comfort" for l in q["lines"])
    assert sum(l["kzt"] for l in q["lines"]) == q["price"]


# TEST 3: the minimum fare grows with the class too (a short Minivan ride is not as cheap as Economy)
def test_minimum_depends_on_class(client):
    noon = datetime(2026, 12, 2, 12, 0)          # a Wednesday at noon: no night or rush hour
    with taxi_app.app.app_context():
        eco = taxi_app.quote("Al-Farabi KazNU", "Botanical Garden", noon)
        van = taxi_app.quote("Al-Farabi KazNU", "Botanical Garden", noon, car_class="minivan")
    assert eco["price"] == 800
    assert van["price"] == 1280            # 800 x 1.6
    assert sum(l["kzt"] for l in van["lines"]) == van["price"]


# TEST 4: booking Comfort gives a Comfort car, booking Minivan gives the minivan
@pytest.mark.parametrize("car_class", ["comfort", "minivan", "business"])
def test_booking_gets_car_of_that_class(client, car_class):
    r = client.post("/api/rides", json={**RIDE, "car_class": car_class}, headers=passenger(client))
    assert r.status_code == 201, r.get_json()
    ride = r.get_json()
    assert car_class_of(ride["car_id"]) == car_class and ride["car_class"] == car_class
    assert ride["price"] == ride["quote"]["price"]


# TEST 5: when the only minivan is busy, a second Minivan booking is refused with a clear message
def test_no_free_minivan(client):
    assert client.post("/api/rides", json={**RIDE, "car_class": "minivan"}, headers=passenger(client)).status_code == 201
    r = client.post("/api/rides", json={**RIDE, "car_class": "minivan"},
                    headers=passenger(client, "+7 705 330 12 87"))
    assert r.status_code == 409 and "Minivan" in r.get_json()["error"]


# TEST 6: an unknown class is refused by the API and by the database
def test_wrong_class_refused(client):
    r = client.post("/api/rides", json={**RIDE, "car_class": "vip"}, headers=passenger(client))
    assert r.status_code == 400
    con = sqlite3.connect(taxi_app.DB_PATH)
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("UPDATE cars SET car_class='vip' WHERE car_id=1")
    con.close()


# TEST 7: the admin adds a car with a class; class prices can't be switched off
def test_admin_car_class_and_rules(client):
    h = admin(client)
    r = client.post("/api/cars", json={"driver_id": 6, "plate_number": "777 VAN 02", "model": "Kia Carnival",
                                       "color": "white", "car_class": "minivan"}, headers=h)
    assert r.status_code == 201 and car_class_of(r.get_json()["car_id"]) == "minivan"
    r = client.post("/api/fare_rules/class_comfort", json={"amount": 1.3, "active": False}, headers=h)
    assert r.status_code in (400, 409)
    r = client.post("/api/fare_rules/class_comfort", json={"amount": 1.4, "active": True}, headers=h)
    assert r.status_code == 200


# TEST 8: an old database gets the column, old cars become Economy, demo comfort cars and the minivan appear
def test_old_database_upgrade(tmp_path):
    con = sqlite3.connect(str(tmp_path / "old.db"))
    con.executescript("""
        CREATE TABLE drivers (driver_id INTEGER PRIMARY KEY, full_name TEXT);
        CREATE TABLE cars (car_id INTEGER PRIMARY KEY AUTOINCREMENT, driver_id INTEGER NOT NULL,
                           plate_number TEXT NOT NULL UNIQUE, model TEXT NOT NULL, color TEXT);
        INSERT INTO drivers VALUES (1, 'A'), (2, 'B');
        INSERT INTO cars (driver_id, plate_number, model) VALUES (1, '512 AKM 02', 'Toyota Camry 70'),
                                                                 (2, '087 BTR 02', 'Hyundai Elantra');
    """)
    taxi_app.migrate_car_class(con)
    classes = dict(con.execute("SELECT model, car_class FROM cars").fetchall())
    assert classes == {"Toyota Camry 70": "comfort", "Hyundai Elantra": "economy", "Hyundai Staria": "minivan"}
    con.execute("UPDATE cars SET car_class='business' WHERE car_id=1")      # the new CHECK allows Business
    taxi_app.migrate_car_class(con)        # a second run changes nothing
    assert con.execute("SELECT COUNT(*) FROM cars").fetchone()[0] == 3
    con.close()


# TEST 9: Business costs x2 and goes only to a driver with rating 4.8 or more
def test_business_only_for_top_drivers(client):
    con = sqlite3.connect(taxi_app.DB_PATH)
    con.execute("UPDATE drivers SET rating=4.5 WHERE driver_id=4")         # the Lexus driver drops below 4.8
    con.commit()
    con.close()
    q = client.post("/api/quote", json=RIDE, headers=passenger(client)).get_json()
    business = next(c for c in q["classes"] if c["key"] == "business")
    assert business["free_cars"] == 0
    r = client.post("/api/rides", json={**RIDE, "car_class": "business"}, headers=passenger(client))
    assert r.status_code == 409 and "Business" in r.get_json()["error"]


# TEST 10: migration 012 rebuilds a CARS table made with only three classes and keeps the rides linked
def test_migration_012_rebuilds_cars(tmp_path):
    con = sqlite3.connect(str(tmp_path / "old.db"))
    con.executescript("""
        CREATE TABLE drivers (driver_id INTEGER PRIMARY KEY, full_name TEXT);
        CREATE TABLE cars (car_id INTEGER PRIMARY KEY AUTOINCREMENT, driver_id INTEGER NOT NULL REFERENCES drivers(driver_id),
                           plate_number TEXT NOT NULL UNIQUE, model TEXT NOT NULL, color TEXT,
                           car_class TEXT NOT NULL DEFAULT 'economy' CHECK (car_class IN ('economy','comfort','minivan')));
        CREATE TABLE rides (ride_id INTEGER PRIMARY KEY, car_id INTEGER REFERENCES cars(car_id));
        INSERT INTO drivers VALUES (1, 'A'), (4, 'D');
        INSERT INTO cars (driver_id, plate_number, model, car_class) VALUES (1, '512 AKM 02', 'Toyota Camry 70', 'comfort');
        INSERT INTO rides VALUES (1, 1);
    """)
    taxi_app.migrate_business_class(con)
    assert con.execute("SELECT model, car_class FROM cars ORDER BY car_id").fetchall() == [
        ("Toyota Camry 70", "comfort"), ("Lexus ES 250", "business")]
    assert con.execute("PRAGMA foreign_key_check").fetchall() == []
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("UPDATE cars SET car_class='vip' WHERE car_id=1")      # the CHECK is still there
    taxi_app.migrate_business_class(con)                                     # a second run changes nothing
    assert con.execute("SELECT COUNT(*) FROM cars").fetchone()[0] == 2
    con.close()
