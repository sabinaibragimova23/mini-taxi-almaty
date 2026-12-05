"""Admin CRUD: Update and Delete for passengers, drivers and cars (Student 2). Run: python -m pytest"""
import sqlite3

import pytest
import app as taxi_app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(taxi_app, "DB_PATH", str(tmp_path / "test_taxi.db"))
    taxi_app.app.config["TESTING"] = True
    taxi_app.init_db(force=True)
    with taxi_app.app.test_client() as c:
        yield c


@pytest.fixture
def admin(client):
    r = client.post("/api/login", json={"role": "admin", "password": "admin123"})
    return {"Authorization": "Bearer " + r.get_json()["token"]}


def one(sql, *args):
    con = sqlite3.connect(taxi_app.DB_PATH)
    row = con.execute(sql, args).fetchone()
    con.close()
    return row


NEW_PASSENGER = {"full_name": "Test Person", "phone": "+7 701 000 00 01", "email": "test@mail.kz", "password": "secret1"}
NEW_DRIVER = {"full_name": "Test Driver", "phone": "+7 701 000 00 02", "email": "drv@taxi.kz",
              "license_number": "TT 1234567", "rating": 4.5, "password": "secret1"}


# TEST 1: full CRUD on a passenger: create, read, update, delete
def test_passenger_crud(client, admin):
    pid = client.post("/api/passengers", json=NEW_PASSENGER, headers=admin).get_json()["passenger_id"]
    assert any(p["passenger_id"] == pid for p in client.get("/api/passengers", headers=admin).get_json())
    r = client.put(f"/api/passengers/{pid}", json={**NEW_PASSENGER, "full_name": "Renamed Person", "password": ""},
                   headers=admin)
    assert r.status_code == 200
    assert one("SELECT full_name FROM passengers WHERE passenger_id=?", pid)[0] == "Renamed Person"
    # empty password keeps the old one: logging in with it still works
    ok = client.post("/api/login", json={"role": "passenger", "phone": NEW_PASSENGER["phone"], "password": "secret1"})
    assert ok.status_code == 200
    assert client.delete(f"/api/passengers/{pid}", headers=admin).status_code == 200
    assert one("SELECT COUNT(*) FROM passengers WHERE passenger_id=?", pid)[0] == 0


# TEST 2: a new password in the edit form replaces the old one (stored as a hash)
def test_passenger_new_password(client, admin):
    pid = client.post("/api/passengers", json=NEW_PASSENGER, headers=admin).get_json()["passenger_id"]
    client.put(f"/api/passengers/{pid}", json={**NEW_PASSENGER, "password": "newpass9"}, headers=admin)
    assert client.post("/api/login", json={"role": "passenger", "phone": NEW_PASSENGER["phone"],
                                           "password": "newpass9"}).status_code == 200
    assert "newpass9" not in one("SELECT password_hash FROM passengers WHERE passenger_id=?", pid)[0]


# TEST 3: a passenger with rides can't be deleted (FOREIGN KEY), the message says why
def test_cannot_delete_passenger_with_rides(client, admin):
    r = client.delete("/api/passengers/1", headers=admin)
    assert r.status_code == 409 and "rides" in r.get_json()["error"]
    assert one("SELECT COUNT(*) FROM passengers WHERE passenger_id=1")[0] == 1


# TEST 4: deleting a passenger also deletes their saved places (ON DELETE CASCADE)
def test_delete_passenger_cascades_saved_places(client, admin):
    pid = client.post("/api/passengers", json=NEW_PASSENGER, headers=admin).get_json()["passenger_id"]
    con = sqlite3.connect(taxi_app.DB_PATH)
    con.execute("INSERT INTO saved_places(passenger_id, label, address, created_at) VALUES (?, 'Home', 'Dostyk Plaza', '2026-12-05')", (pid,))
    con.commit()
    con.close()
    assert client.delete(f"/api/passengers/{pid}", headers=admin).status_code == 200
    assert one("SELECT COUNT(*) FROM saved_places WHERE passenger_id=?", pid)[0] == 0


# TEST 5: update a driver; a phone that belongs to another driver is refused (UNIQUE)
def test_driver_update(client, admin):
    did = client.post("/api/drivers", json=NEW_DRIVER, headers=admin).get_json()["driver_id"]
    r = client.put(f"/api/drivers/{did}", json={**NEW_DRIVER, "rating": 4.9, "password": ""}, headers=admin)
    assert r.status_code == 200 and one("SELECT rating FROM drivers WHERE driver_id=?", did)[0] == 4.9
    taken = one("SELECT phone FROM drivers WHERE driver_id=1")[0]
    r = client.put(f"/api/drivers/{did}", json={**NEW_DRIVER, "phone": taken, "password": ""}, headers=admin)
    assert r.status_code == 409


# TEST 6: a driver with cars can't be deleted; after the car is deleted, the driver can be
def test_driver_delete_order(client, admin):
    did = client.post("/api/drivers", json=NEW_DRIVER, headers=admin).get_json()["driver_id"]
    cid = client.post("/api/cars", json={"driver_id": did, "plate_number": "999 TST 02", "model": "Kia Rio"},
                      headers=admin).get_json()["car_id"]
    r = client.delete(f"/api/drivers/{did}", headers=admin)
    assert r.status_code == 409 and "cars" in r.get_json()["error"]
    assert client.delete(f"/api/cars/{cid}", headers=admin).status_code == 200
    assert client.delete(f"/api/drivers/{did}", headers=admin).status_code == 200


# TEST 7: update a car: class and plate change, a wrong driver_id is refused (FOREIGN KEY)
def test_car_update(client, admin):
    r = client.put("/api/cars/2", json={"driver_id": 2, "plate_number": "088 btr 02", "model": "Hyundai Elantra",
                                        "color": "silver", "car_class": "comfort"}, headers=admin)
    assert r.status_code == 200
    assert one("SELECT plate_number, car_class FROM cars WHERE car_id=2") == ("088 BTR 02", "comfort")
    r = client.put("/api/cars/2", json={"driver_id": 999, "plate_number": "088 BTR 02", "model": "Hyundai Elantra"},
                   headers=admin)
    assert r.status_code == 422


# TEST 8: a car that was used in rides can't be deleted
def test_cannot_delete_car_with_rides(client, admin):
    r = client.delete("/api/cars/1", headers=admin)
    assert r.status_code == 409 and "rides" in r.get_json()["error"]


# TEST 9: only the admin can edit or delete; a missing record gives 404
def test_only_admin(client, admin):
    p = client.post("/api/login", json={"role": "passenger", "phone": "+7 701 214 55 10", "password": "demo123"})
    h = {"Authorization": "Bearer " + p.get_json()["token"]}
    assert client.delete("/api/cars/1", headers=h).status_code == 403
    assert client.put("/api/passengers/1", json=NEW_PASSENGER, headers=h).status_code == 403
    assert client.delete("/api/cars/12345", headers=admin).status_code == 404
