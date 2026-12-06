"""Tests for the Safety Center: trusted contacts, shared trip link, complaints and SOS.
Run: python -m pytest test_safety.py"""
import pytest
import app as taxi_app

PASS = "demo123"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(taxi_app, "DB_PATH", str(tmp_path / "test_safety.db"))
    taxi_app.app.config["TESTING"] = True
    taxi_app.init_db(force=True)
    with taxi_app.app.test_client() as c:
        yield c


def login(client, **creds):
    r = client.post("/api/login", json=creds)
    return {"Authorization": "Bearer " + r.get_json()["token"]}


def passenger(client, email="aigerim.s@mail.kz"):
    return login(client, role="passenger", login=email, password=PASS)


def admin(client):
    return login(client, role="admin", password="admin123")


def other_passenger(client):
    accs = client.get("/api/demo-accounts").get_json()["passengers"]
    return passenger(client, next(a["email"] for a in accs if a.get("email") and a["email"] != "aigerim.s@mail.kz"))


def book(client, h):
    names = list(taxi_app.PLACE_BY_NAME)
    r = client.post("/api/rides", json={"pickup": names[0], "dropoff": names[1]}, headers=h)
    assert r.status_code == 201, r.get_json()
    return r.get_json()


def finished_ride(client, h):
    rides = client.get("/api/my/rides", headers=h).get_json()
    return next(r for r in rides if r["status"] == "completed")


# ---------- trusted contacts ----------
def test_add_list_delete_contact(client):
    h = passenger(client)
    r = client.post("/api/my/contacts", json={"name": "Mama", "phone": "87015552011"}, headers=h)
    assert r.status_code == 201 and r.get_json()["phone"] == "+7 701 555 20 11"
    assert [c["name"] for c in client.get("/api/my/contacts", headers=h).get_json()] == ["Mama"]
    cid = r.get_json()["contact_id"]
    assert client.delete(f"/api/my/contacts/{cid}", headers=h).status_code == 200
    assert client.get("/api/my/contacts", headers=h).get_json() == []


def test_contact_rules(client):
    h = passenger(client)
    add = lambda name, phone: client.post("/api/my/contacts", json={"name": name, "phone": phone}, headers=h)
    assert add("", "+7 701 555 20 11").status_code == 400                  # no name
    assert add("Mama", "12345").status_code == 400                         # bad phone
    assert add("Me", "+7 701 214 55 10").status_code == 400                # own number
    assert add("Mama", "+7 701 555 20 11").status_code == 201
    assert add("Mom again", "8 701 555 2011").status_code == 409            # same number, other format
    assert add("Dad", "+7 702 555 20 12").status_code == 201
    assert add("Sister", "+7 705 555 20 13").status_code == 201
    assert add("Friend", "+7 707 555 20 14").status_code == 409             # only 3


def test_contacts_are_private(client):
    h = passenger(client)
    cid = client.post("/api/my/contacts", json={"name": "Mama", "phone": "+7 701 555 20 11"}, headers=h).get_json()["contact_id"]
    o = other_passenger(client)
    assert client.get("/api/my/contacts", headers=o).get_json() == []
    assert client.delete(f"/api/my/contacts/{cid}", headers=o).status_code == 404
    assert client.get("/api/my/contacts").status_code == 401


# ---------- share trip / live tracking ----------
def test_share_link_shows_trip_without_login(client):
    h = passenger(client)
    ride = book(client, h)
    s = client.post(f"/api/rides/{ride['ride_id']}/share", headers=h).get_json()
    assert s["url"].endswith("/track/" + s["token"]) and s["expires_in_hours"] == 6
    d = client.get("/api/share/" + s["token"]).get_json()            # no Authorization header
    assert d["ride_id"] == ride["ride_id"] and d["status"] == "requested"
    assert d["car"]["plate"] and d["driver"]["name"] and " " not in d["driver"]["name"]
    assert d["route"]["trip"]["points"] and d["route"]["to_passenger"]
    text = str(d)
    assert "+7" not in text and "price" not in d                     # no phone numbers, no price
    assert client.get("/track/" + s["token"]).status_code == 200      # the tracking page itself


def test_share_rules(client):
    h = passenger(client)
    done = finished_ride(client, h)
    assert client.post(f"/api/rides/{done['ride_id']}/share", headers=h).status_code == 409   # not active
    ride = book(client, h)
    assert client.post(f"/api/rides/{ride['ride_id']}/share", headers=other_passenger(client)).status_code == 403
    assert client.get("/api/share/not-a-real-token").status_code == 404


def test_share_link_expires(client, monkeypatch):
    h = passenger(client)
    ride = book(client, h)
    token = client.post(f"/api/rides/{ride['ride_id']}/share", headers=h).get_json()["token"]
    monkeypatch.setattr(taxi_app, "SHARE_MAX_AGE", -1)
    assert client.get("/api/share/" + token).status_code == 410


def test_shared_link_after_trip_has_no_route(client):
    h = passenger(client)
    ride = book(client, h)
    token = client.post(f"/api/rides/{ride['ride_id']}/share", headers=h).get_json()["token"]
    client.post(f"/api/rides/{ride['ride_id']}/cancel", headers=h)
    d = client.get("/api/share/" + token).get_json()
    assert d["status"] == "cancelled" and "route" not in d


# ---------- complaints and SOS ----------
def test_complaint_on_finished_ride_and_admin_resolves(client):
    h = passenger(client)
    done = finished_ride(client, h)
    r = client.post(f"/api/rides/{done['ride_id']}/complaints",
                    json={"category": "unsafe_driving", "message": "Driver was speeding"}, headers=h)
    assert r.status_code == 201
    mine = client.get("/api/my/complaints", headers=h).get_json()
    assert mine[0]["category"] == "unsafe_driving" and mine[0]["status"] == "open"
    a = admin(client)
    cid = r.get_json()["complaint_id"]
    assert client.post(f"/api/complaints/{cid}/resolve", headers=a).status_code == 200
    assert client.post(f"/api/complaints/{cid}/resolve", headers=a).status_code == 404
    assert client.get("/api/complaints?status=open", headers=a).get_json() == []


def test_complaint_rules(client):
    h = passenger(client)
    done = finished_ride(client, h)
    url = f"/api/rides/{done['ride_id']}/complaints"
    assert client.post(url, json={"category": "weird", "message": "hello there"}, headers=h).status_code == 400
    assert client.post(url, json={"category": "car", "message": ""}, headers=h).status_code == 400
    assert client.post(url, json={"category": "car", "message": "x" * 1001}, headers=h).status_code == 400
    assert client.post(url, json={"category": "car", "message": "Dirty seats"}, headers=other_passenger(client)).status_code == 403
    assert client.post(url, json={"category": "sos"}, headers=h).status_code == 409        # SOS only in an active ride


def test_sos_once_per_ride_and_first_for_admin(client):
    h = passenger(client)
    done = finished_ride(client, h)
    client.post(f"/api/rides/{done['ride_id']}/complaints", json={"category": "price", "message": "Too expensive"}, headers=h)
    ride = book(client, h)
    url = f"/api/rides/{ride['ride_id']}/complaints"
    first = client.post(url, json={"category": "sos"}, headers=h)
    again = client.post(url, json={"category": "sos"}, headers=h)
    assert first.status_code == 201 and again.status_code == 200 and again.get_json()["repeated"]
    lst = client.get("/api/complaints", headers=admin(client)).get_json()
    assert len(lst) == 2 and lst[0]["category"] == "sos" and lst[0]["passenger_phone"]


def test_admin_only_endpoints(client):
    h = passenger(client)
    for url in ("/api/complaints", "/api/trusted_contacts"):
        assert client.get(url).status_code == 401
        assert client.get(url, headers=h).status_code == 403
        assert client.get(url, headers=admin(client)).status_code == 200
    assert client.post("/api/complaints/1/resolve", headers=h).status_code == 403


def test_database_check_rules():
    """The database itself refuses bad rows, not only the API."""
    import sqlite3
    con = sqlite3.connect(":memory:")
    con.executescript(open(taxi_app.SCHEMA_PATH, encoding="utf-8").read())
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("INSERT INTO complaints(ride_id, passenger_id, category, created_at) VALUES (1,1,'nonsense','x')")
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("INSERT INTO complaints(ride_id, passenger_id, category, status, created_at) VALUES (1,1,'car','resolved','x')")
