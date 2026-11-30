# MiniTaxi · Almaty

Student project "Mini Taxi Service" (Task 9): a website + backend built on our 5 tables
PASSENGERS, DRIVERS, CARS, RIDES, PAYMENTS.

## Run (2 commands)

```bash
pip install flask
python app.py
```

Open in the browser: http://127.0.0.1:5000

The `taxi.db` database (SQLite) is created automatically from `schema.sql` and filled with demo data
(8 passengers, 6 drivers, 7 cars, ~64 rides over 2 months).
To reset: log in as admin and press "Reset demo data" at the bottom, or delete `taxi.db`.

## Roles and login

Guests see the map first. The top menu has the three roles (Passenger, Driver, Admin) and Sign up.


On the login screen you pick a role. The server checks the role on every request: a wrong
role or someone else's ride gets a 403.

| Role | Login | Screens |
|---|---|---|
| Passenger | email or phone + password (demo: `demo123`), or "Create an account" | book a taxi on the map, current ride (driver, car, plate), cancel, trip history, pay again if the card failed |
| Driver | email or phone + password (demo: `demo123`) | own profile and cars, the assigned ride with the passenger's phone, complete with cash or card, own earnings by month |
| Admin | password `admin123` (set `ADMIN_PASSWORD` to change it) | all rides, the 5 tables, reports, access table for Section 9 |

The login screen has buttons for a few demo accounts.

To show it in the presentation, log in as a passenger in one tab and book a ride. Then log in as
the assigned driver in another tab and complete it. Each tab keeps its own login, and the
passenger's tab picks up the change within about 5 seconds.

Passengers and drivers log in with email (or phone) + password. Passwords are stored only as hashes
(`password_hash`, werkzeug `generate_password_hash`), minimum 6 characters. All demo accounts use `demo123`.
An existing `taxi.db` is upgraded automatically on start (see `migrations/`).

## Files

- `app.py`: backend (Flask, REST API, fare, demo data)
- `schema.sql`: tables, PK, FK, CHECK constraints
- `queries.sql`: SQL queries for the presentation (Section 8)
- `static/`: frontend: `index.html`, `style.css`, `app.js` (the map is Leaflet + OpenStreetMap, loaded from a CDN, no API key)

## API

| Method | Path | Who | Description |
|---|---|---|---|
| GET | /api/places, POST /api/quote | everyone | Almaty places, route price |
| POST | /api/login, /api/signup | everyone | log in / passenger sign-up → token |
| GET | /api/me | any role | current user |
| GET | /api/my/rides | passenger | own rides |
| POST | /api/rides | passenger | book `{pickup, dropoff}` |
| GET | /api/rides/:id/route | passenger / driver (own), admin | road route: driver → pickup and pickup → drop-off (points, km, minutes) |
| POST | /api/rides/:id/cancel | passenger (own), admin | cancel an active ride |
| GET | /api/driver/rides, /api/driver/earnings | driver | own rides, own earnings |
| POST | /api/driver/online, /api/driver/offline | driver | start / end a shift |
| GET | /api/fares | everyone | active prices for the price panel |
| GET / POST | /api/my/places | passenger | own saved places (with ?from=: price and time to each, with traffic) / save a place |
| DELETE | /api/my/places/:id | passenger | delete own saved place |
| GET | /api/saved_places | admin | all saved places |
| GET | /api/conditions | everyone | traffic, accident district and weather right now |
| POST | /api/conditions | admin | set `{traffic, accident_district, weather_mode}` |
| GET / POST | /api/fare_rules, /api/fare_rules/:key | admin | all prices / change a price or switch it on/off |
| GET | /api/driver_shifts, /api/reports/driver-hours | admin | all shifts, hours online per driver (7 days) |
| POST | /api/rides/:id/complete | driver (own) | complete + payment `{method}` in one transaction |
| POST | /api/rides/:id/pay | passenger / driver (own) | pay again by card / record cash |
| GET/POST | /api/passengers, /api/drivers, /api/cars | admin | list / add |
| GET | /api/rides, /api/payments, /api/stats | admin | all rides, payments, numbers |
| GET | /api/reports/driver-earnings?month=YYYY-MM | admin | earnings report |

## Fare

All prices are stored in the `fare_rules` table (migration 005). The admin changes them in the **Prices** tab,
and passengers see them in the price panel under the booking form.

| Price | Default | When |
|---|---|---|
| Base fare | 500 ₸ | every ride |
| Price per km | 140 ₸ | distance = straight line × 1.35 |
| Minimum fare | 800 ₸ | if the ride costs less |
| Mountain surcharge | +600 ₸ | Medeu or Shymbulak |
| Airport surcharge | +400 ₸ | Almaty Airport |
| Night fare | ×1.2 | 23:00–06:00 |
| Rush hour | ×1.1 | 07:00–10:00 and 17:00–20:00 on weekdays |

### Traffic, accidents and weather (migration 007)

The price also depends on live conditions. They are stored in the `conditions` table, each has its own
multiplier in `fare_rules`, and the admin can change or switch off every one in the **Prices** tab.

| Condition | Who sets it | Multiplier |
|---|---|---|
| Moderate traffic / Heavy traffic | admin (Prices tab, "Traffic") | ×1.15 / ×1.3 |
| Accident in the area | admin (Prices tab, "Accident in district"): applies if the pickup or the drop-off is in that district | ×1.2 |
| Rain / Snow | automatic from the internet ([Open-Meteo](https://open-meteo.com), free, no key, checked every 10 minutes); the admin can set it by hand | ×1.1 / ×1.25 |

All multipliers together (night, rush hour and the conditions) never raise a price more than ×2.
If the weather service is not available, the weather counts as clear and prices still work.
Set `WEATHER_AUTO=0` to switch the internet weather off (the tests do this in `conftest.py`).

The map on the home page and on the booking page shows the weather, the traffic and the district with an accident.

The passenger sees every line of the price before booking. A booked ride keeps its price in `rides.price`,
so a later price change does not touch it.

## Road routes and dark theme

When a ride is active, the **driver** (Orders page) and the **passenger** (Book page) see the same map with two road routes:
blue = driver to the passenger, orange = the trip itself. The line follows real streets (not a straight line, like in Yandex Maps).

- The geometry comes from the free [OSRM](https://project-osrm.org) service (OpenStreetMap data, no API key). The server asks it,
  caches the answer, and the browser draws it with Leaflet. See `fetch_road_route()` and `GET /api/rides/:id/route` in `app.py`.
- If the service is down, the server sends a straight line and the map draws it dashed with a note. Retry after 60 seconds.
- There is no GPS in this project, so the driver position is simulated: the end of his last finished ride (or a fixed point of the city).
- Set `ROUTING_AUTO=0` to switch the internet routing off (the tests do this in `conftest.py`). No database change, no migration.

The moon / sun button in the header switches the **dark theme**. The choice is saved in the browser (`localStorage`); the first time the
site follows the system setting. Colors are CSS variables, dark values are in `[data-theme="dark"]` in `style.css`; map tiles are darkened with a CSS filter.

## Business rules

- A driver has only one active ride at a time (status = requested).
- A passenger has only one active ride at a time.
- A passenger can save up to 10 places; two places with the same name are refused by the database (UNIQUE, case-insensitive).
- Travel time depends on traffic, an accident on the route and the weather (moderate traffic ~21 km/h, heavy ~16 km/h, free roads ~28 km/h).
- Only drivers who are online (an open shift in DRIVER_SHIFTS) get new orders. A driver cannot go offline during a ride.
- If all drivers are busy, the ride is not created (error 409).
- Only an active ride can be completed or cancelled.
- You can't create a car for a driver that doesn't exist (FK), or a ride for a passenger that doesn't exist.
- Phone: +7 7XX XXX XX XX, plate: 123 ABC 02.
