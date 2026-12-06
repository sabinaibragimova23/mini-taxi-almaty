"""Tests for electronic receipts and promo codes for students (migration 015).
Run: python -m pytest test_receipts.py"""
import sqlite3
import pytest
import app as taxi_app

RIDE = {"pickup": "KBTU (59 Tole Bi St)", "dropoff": "Almaty Airport"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(taxi_app, "DB_PATH", str(tmp_path / "test_receipts.db"))
    taxi_app.app.config["TESTING"] = True
    taxi_app.init_db(force=True)
    with taxi_app.app.test_client() as c:
        yield c


def auth(r):
    assert r.status_code in (200, 201), r.get_json()
    return {"Authorization": "Bearer " + r.get_json()["token"]}


def aigerim(client):          # demo passenger with a @mail.kz email: not a student
    return auth(client.post("/api/login", json={"role": "passenger", "login": "aigerim.s@mail.kz", "password": "demo123"}))


def student(client, email="dana.student@kbtu.kz", phone="+7 777 123 45 67"):
    return auth(client.post("/api/signup", json={"full_name": "Dana Student", "phone": phone,
                                                 "email": email, "password": "secret123"}))


def admin(client):
    return auth(client.post("/api/login", json={"role": "admin", "password": "admin123"}))


def driver_of(client, ride):
    con = sqlite3.connect(taxi_app.DB_PATH)
    email = con.execute("SELECT email FROM drivers WHERE driver_id=?", (ride["driver_id"],)).fetchone()[0]
    con.close()
    return auth(client.post("/api/login", json={"role": "driver", "login": email, "password": "demo123"}))


def book(client, h, **extra):
    r = client.post("/api/rides", json={**RIDE, **extra}, headers=h)
    assert r.status_code == 201, r.get_json()
    return r.get_json()


def finish(client, ride, method="card"):
    d = driver_of(client, ride)
    assert client.post(f"/api/rides/{ride['ride_id']}/start", headers=d).status_code == 200
    assert client.post(f"/api/rides/{ride['ride_id']}/complete", json={"method": method}, headers=d).status_code == 200
    return d


def lines_of(ride_id):
    con = sqlite3.connect(taxi_app.DB_PATH)
    out = con.execute("SELECT rule, kzt FROM ride_price_lines WHERE ride_id=? ORDER BY position", (ride_id,)).fetchall()
    con.close()
    return out


# ---------- receipts ----------
def test_booking_saves_every_price_line(client):
    ride = book(client, aigerim(client))
    lines = lines_of(ride["ride_id"])
    assert lines[0][0] == "base" and lines[1][0] == "per_km"
    assert sum(k for _, k in lines) == ride["price"]          # the lines add up to the price charged
    assert any(r == "airport" for r, _ in lines)              # the airport surcharge is a line of its own


def test_receipt_after_ride(client):
    h = aigerim(client)
    ride = book(client, h)
    assert client.get(f"/api/rides/{ride['ride_id']}/receipt", headers=h).status_code == 409   # not finished yet
    d = finish(client, ride)
    r = client.get(f"/api/rides/{ride['ride_id']}/receipt", headers=h).get_json()
    assert r["receipt_no"].endswith(f"{ride['ride_id']:06d}") and r["fare"] == ride["price"]
    assert r["subtotal"] - r["discount_total"] == r["fare"] == r["total_paid"]
    assert r["payment"]["method"] == "card" and r["car"]["plate"] and r["trip_finished_at"]
    assert not r["recalculated"]
    assert client.get(f"/api/rides/{ride['ride_id']}/receipt", headers=d).status_code == 200            # its driver
    assert client.get(f"/api/rides/{ride['ride_id']}/receipt", headers=admin(client)).status_code == 200
    assert client.get(f"/api/rides/{ride['ride_id']}/receipt", headers=student(client)).status_code == 403  # someone else


def test_receipt_includes_tip(client):
    h = aigerim(client)
    ride = book(client, h)
    finish(client, ride)
    con = sqlite3.connect(taxi_app.DB_PATH)
    con.execute("INSERT INTO ride_tips(ride_id, amount, created_at) VALUES (?, 500, '2026-12-06 12:00')", (ride["ride_id"],))
    con.commit(); con.close()
    r = client.get(f"/api/rides/{ride['ride_id']}/receipt", headers=h).get_json()
    assert r["tip"] == 500 and r["total_paid"] == ride["price"] + 500


def test_old_ride_gets_a_recalculated_receipt(client):
    h = aigerim(client)
    old = next(x for x in client.get("/api/my/rides", headers=h).get_json() if x["status"] == "completed")
    r = client.get(f"/api/rides/{old['ride_id']}/receipt", headers=h).get_json()
    assert r["recalculated"] and r["subtotal"] - r["discount_total"] == old["price"]


# ---------- promo codes ----------
def test_student_code_for_student_email(client):
    h = student(client)
    q = client.post("/api/quote", json={**RIDE, "promo_code": "student20"}, headers=h).get_json()
    assert q["promo"]["code"] == "STUDENT20" and q["promo"]["discount"] > 0
    ride = book(client, h, promo_code="student20")
    assert ride["price"] == q["price"]                                  # booked for the price the passenger saw
    assert ("promo", -q["promo"]["discount"]) in lines_of(ride["ride_id"])
    finish(client, ride)
    r = client.get(f"/api/rides/{ride['ride_id']}/receipt", headers=h).get_json()
    assert r["promo_code"] == "STUDENT20" and r["discount_total"] == q["promo"]["discount"]


def test_student_code_refused_for_non_student(client):
    h = aigerim(client)
    q = client.post("/api/quote", json={**RIDE, "promo_code": "STUDENT20"}, headers=h).get_json()
    assert "student" in q["promo_error"] and "promo" not in q
    r = client.post("/api/rides", json={**RIDE, "promo_code": "STUDENT20"}, headers=h)
    assert r.status_code == 400
    assert client.post("/api/rides", json={**RIDE, "promo_code": "WELCOME300"}, headers=h).status_code == 201   # open to everyone


def test_percent_cap_and_one_time_code(client):
    h = student(client)
    q = client.post("/api/quote", json={**RIDE, "promo_code": "STUDENTFIRST"}, headers=h).get_json()
    assert q["promo"]["discount"] <= 1500                                # 50% but at most 1,500 ₸
    ride = book(client, h, promo_code="STUDENTFIRST")
    finish(client, ride)
    q2 = client.post("/api/quote", json={**RIDE, "promo_code": "STUDENTFIRST"}, headers=h).get_json()
    assert "already used" in q2["promo_error"]


def test_cancelled_ride_gives_the_use_back(client):
    h = student(client)
    ride = book(client, h, promo_code="STUDENTFIRST")
    client.post(f"/api/rides/{ride['ride_id']}/cancel", headers=h)
    q = client.post("/api/quote", json={**RIDE, "promo_code": "STUDENTFIRST"}, headers=h).get_json()
    assert "promo" in q


def test_unknown_expired_and_switched_off_codes(client):
    h, a = student(client), admin(client)
    assert "does not exist" in client.post("/api/quote", json={**RIDE, "promo_code": "NOPE"}, headers=h).get_json()["promo_error"]
    client.post("/api/promo_codes", json={"code": "OLD10", "kind": "percent", "amount": 10, "valid_until": "2020-01-01"}, headers=a)
    assert "expired" in client.post("/api/quote", json={**RIDE, "promo_code": "OLD10"}, headers=h).get_json()["promo_error"]
    client.post("/api/promo_codes/WELCOME300/toggle", headers=a)
    assert "switched off" in client.post("/api/quote", json={**RIDE, "promo_code": "WELCOME300"}, headers=h).get_json()["promo_error"]


def test_price_never_below_minimum(client):
    h, a = student(client), admin(client)
    client.post("/api/promo_codes", json={"code": "HUGE", "kind": "fixed", "amount": 100000}, headers=a)
    q = client.post("/api/quote", json={**RIDE, "promo_code": "HUGE"}, headers=h).get_json()
    assert q["price"] == taxi_app.MIN_PRICE_AFTER_PROMO


def test_my_promos_list(client):
    s = client.get("/api/my/promos", headers=student(client)).get_json()
    assert s["student"] and all(p["available"] for p in s["promos"])
    n = client.get("/api/my/promos", headers=aigerim(client)).get_json()
    avail = {p["code"]: p["available"] for p in n["promos"]}
    assert not n["student"] and avail["WELCOME300"] and not avail["STUDENT20"]


def test_student_email_rule():
    ok = ["a@kbtu.kz", "b@stud.kbtu.kz", "c@stu.sdu.edu.kz", "d@nu.edu.kz", "e@stud.satbayev.university"]
    no = ["a@mail.kz", "b@gmail.com", "c@kbtu.kz.evil.com", "", None, "x@notkbtu.kz"]
    assert all(taxi_app.is_student_email(e) for e in ok)
    assert not any(taxi_app.is_student_email(e) for e in no)


def test_admin_promo_endpoints(client):
    a, h = admin(client), aigerim(client)
    assert client.post("/api/promo_codes", json={"code": "kbtu30", "kind": "percent", "amount": 30, "students_only": True}, headers=a).status_code == 201
    assert client.post("/api/promo_codes", json={"code": "KBTU30", "kind": "percent", "amount": 30}, headers=a).status_code == 409
    assert client.post("/api/promo_codes", json={"code": "BAD", "kind": "percent", "amount": 95}, headers=a).status_code == 400
    assert client.post("/api/promo_codes", json={"code": "a b", "kind": "fixed", "amount": 5}, headers=a).status_code == 400
    codes = {c["code"]: c for c in client.get("/api/promo_codes", headers=a).get_json()}
    assert codes["KBTU30"]["students_only"] == 1 and "used" in codes["KBTU30"]
    for url in ("/api/promo_codes", "/api/promo_redemptions", "/api/ride_price_lines"):
        assert client.get(url, headers=h).status_code == 403 and client.get(url, headers=a).status_code == 200
    assert client.post("/api/promo_codes/STUDENT20/toggle", headers=h).status_code == 403


def test_database_rules():
    con = sqlite3.connect(":memory:")
    con.executescript(open(taxi_app.SCHEMA_PATH, encoding="utf-8").read())
    with pytest.raises(sqlite3.IntegrityError):     # lower-case code
        con.execute("INSERT INTO promo_codes(code, description, kind, amount, created_at) VALUES ('abc','x','fixed',10,'t')")
    with pytest.raises(sqlite3.IntegrityError):     # more than 90%
        con.execute("INSERT INTO promo_codes(code, description, kind, amount, created_at) VALUES ('ABC','x','percent',95,'t')")
