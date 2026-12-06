# MiniTaxi Almaty

| | |
|---|---|
| Lecture | Monday, 16:00–19:00 |
| Group | 2 — Mini Taxi Service |
| Team number | 5 |
| Project name | MiniTaxi Almaty (taxi booking web application) |

A taxi booking website for Almaty with fair, fixed prices that the passenger sees before booking.
Three roles: passenger, driver and admin. Backend on Flask + SQLite, frontend on HTML/CSS/JavaScript.

Live site: https://mini-taxi-almaty.onrender.com

## Diagrams

| Diagram | File |
|---|---|
| Use-case diagram (3 actors, 12 use cases) | [docs/use-case diagram.pdf](docs/use-case%20diagram.pdf) · source [docs/use_case.puml](docs/use_case.puml) |
| ER diagram (11 tables with PK and FK) | [docs/erd.png](docs/erd.png) · source [docs/erd.dbml](docs/erd.dbml) |
| Architecture (frontend, backend, database) | [docs/architecture.png](docs/architecture.png) · source [docs/architecture.mmd](docs/architecture.mmd) |

![Architecture](docs/architecture.png)

## Team

| # | Student ID | Full name | GitHub username | Contribution |
|---|---|---|---|---|
| 1 | 24B031835 | Kelgenbayeva Sandugash | sleepiingatlast | ride cancellation and cancellation penalty, ride tips |
| 2 | 24B031809 | Sabina Ibragimova | sabinaibragimova23 | project base and 5 main tables, password and rating columns, ERD, driver shifts, fare rules and price popup, saved places, footer, Start/Finish ride, car classes, admin CRUD, scheduled rides, price forecast |
| 3 | 24B031589 | Nazerke Abdykhalyk | errkoon | ride rating with stars, comments, ready feedback options, tips and driver earnings dashboard |
| 4 | 24B031984 | Alinur Sagynbek | Asagynbek0 | login with password and hashing, deploy on Render, map home page, traffic and weather in prices, road routes, dark theme, Almaty time |
| 5 | 24B031592 | Alina Ten | linnnn21 | booking tests, QA tests, ride history and security tests, review editing within one hour |

## Database

16 tables: PASSENGERS, DRIVERS, CARS, RIDES, PAYMENTS (the 5 main ones), RIDE_TIPS, DRIVER_SHIFTS, SCHEDULED_RIDES,
FARE_RULES, CONDITIONS, SAVED_PLACES, TRUSTED_CONTACTS, COMPLAINTS, RIDE_PRICE_LINES, PROMO_CODES, PROMO_REDEMPTIONS. All tables are in `schema.sql`. Changes to an existing `taxi.db` are in `migrations/`
(001 to 015) and are applied automatically when the app starts. `docs/constraints_demo.sql` has 24 checks
that show the constraints working (run them in DB Browser for SQLite).

## Tests

```bash
pip install pytest
python -m pytest
```

152 tests in `test_*.py` (booking, login and roles, ratings, cancellation, start and finish of a ride, car classes, admin CRUD, scheduled rides, price forecast, shifts, prices, saved places,
traffic and weather, routes, security). All of them pass.

## AI usage

We used Claude (Anthropic) to help write code. The ideas, the design decisions, the fixes and the testing
are ours. Details: [AI_USAGE.md](AI_USAGE.md).

## Run

```bash
git clone https://github.com/sabinaibragimova23/mini-taxi-almaty.git
cd mini-taxi-almaty
pip install -r requirements.txt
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
| Passenger | email or phone + password, or "Create an account" | book a taxi on the map, current ride (driver, car, plate), cancel, trip history, pay again if the card failed |
| Driver | email or phone + password | own profile and cars, the assigned ride with the passenger's phone, Start ride when the passenger is in the car, Finish with cash or card, own earnings by month |
| Admin | admin password (set it with the `ADMIN_PASSWORD` environment variable) | all rides, the 5 tables, reports, access table for Section 9 |

To try the demo, click one of the demo account buttons on the login screen: it logs in without typing anything.

To show it in the presentation, log in as a passenger in one tab and book a ride. Then log in as
the assigned driver in another tab, press Start ride and then Finish. Each tab keeps its own login, and the
passenger's tab picks up the change within about 5 seconds.

Passengers and drivers log in with email (or phone) + password. Passwords are stored only as hashes
(`password_hash`, werkzeug `generate_password_hash`), minimum 6 characters.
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
| POST | /api/rides | passenger | book `{pickup, dropoff, car_class}` (economy by default) |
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
| POST | /api/quote | passenger / driver / admin | price of a route `{pickup, dropoff, car_class, pickup_at?}` with the price in every class |
| POST | /api/forecast | passenger / driver / admin | price of the route for every hour of a day `{pickup, dropoff, car_class, date?}` |
| POST | /api/scheduled | passenger | book a ride for later `{pickup, dropoff, car_class, pickup_at}` (30 min – 7 days ahead) |
| GET | /api/my/scheduled | passenger | own scheduled rides |
| POST | /api/scheduled/:id/cancel | passenger (own) / admin | cancel a waiting scheduled ride |
| GET | /api/scheduled_rides | admin | all scheduled rides |
| PUT | /api/passengers/:id, /api/drivers/:id, /api/cars/:id | admin | edit a record |
| DELETE | /api/passengers/:id, /api/drivers/:id, /api/cars/:id | admin | delete a record (409 if other records point to it) |
| POST | /api/rides/:id/start | driver (own) | passenger is in the car: `requested` → `in_progress`, saves `trip_started_at` |
| POST | /api/rides/:id/complete | driver (own) | finish a ride in progress + payment `{method}` in one transaction, saves `trip_finished_at` |
| POST | /api/rides/:id/pay | passenger / driver (own) | pay again by card / record cash |
| GET/POST | /api/passengers, /api/drivers, /api/cars | admin | list / add |
| GET | /api/rides, /api/payments, /api/stats | admin | all rides, payments, numbers |
| GET / POST | /api/my/contacts, DELETE /api/my/contacts/:id | passenger | Safety Center: own trusted contacts (up to 3) |
| POST | /api/rides/:id/share | passenger (own, active ride) | signed trip link `/track/<token>` for family, works 6 hours |
| GET | /api/share/:token, /track/:token | everyone (no login) | shared trip: status, driver first name, car, plate, route. No phones, no price |
| GET | /api/my/complaints, POST /api/rides/:id/complaints | passenger (own) | report a problem `{category, message}`; `category: "sos"` = SOS alert (active ride only, once) |
| GET | /api/complaints?status=open, /api/trusted_contacts | admin | all complaints (open SOS first), all trusted contacts |
| POST | /api/complaints/:id/resolve | admin | mark a complaint resolved |
| GET | /api/search?q=... | admin | search passengers (name, phone, email), drivers (name, phone, license), cars (plate with or without spaces, model, colour) and rides (#id, place, names, plate), up to 8 of each |
| GET | /api/rides/:id/receipt | passenger / driver (own), admin | electronic receipt of a completed ride: every price line, discounts, payment, tip |
| GET | /api/my/promos | passenger | promo codes with uses left and whether they work for this account |
| POST | /api/quote, /api/rides with `promo_code` | passenger | price with the promo code / book with it (ride now only) |
| GET / POST | /api/promo_codes, POST /api/promo_codes/:code/toggle | admin | list (uses, ₸ given) / add a code / switch it on or off |
| GET | /api/promo_redemptions, /api/ride_price_lines | admin | the two tables for the Database tab |
| GET | /api/reports/driver-earnings?month=YYYY-MM | admin | earnings report |

## Search and languages

- **Search everything (admin, Dispatch tab).** One box finds passengers, drivers, cars and rides at once: a name, a phone
  number (any part of the digits), an email, a driver's license, a plate (`087BTR` finds `087 BTR 02`), a car model, a place
  or `#12` for ride 12. Matches are highlighted; a click opens the row in the Database tab. The SQL uses `LIKE ?` with
  parameters, and `%` / `_` are removed from the input. Tests: `test_search.py`.
- **EN / RU / KZ.** `static/i18n.js` holds the dictionaries (the English text is the key) and patterns for texts with
  numbers or names inside (`"3 paid rides"`, `"Where to, Aigerim?"`). Every screen of the three roles is translated;
  people's names, places, car models, plates, promo codes and database column names stay as they are.

## Electronic receipts and student promo codes (migration 015)

- **Receipt after every ride.** When a passenger books, every part of the price is saved in RIDE_PRICE_LINES (base fare,
  km, airport / mountain, night, rush hour, traffic, weather, car class, Eco, rounding, loyalty and promo discounts as
  negative lines). The lines always add up to `rides.price`. When the driver finishes the ride the receipt opens by itself;
  later it is in *My rides → Receipt*. It shows the receipt number (`MT-2026-000065`), times, distance, driver, car and plate,
  the breakdown, the discounts, the tip, the payment and *Print / Save as PDF*. Rides booked before this change get a
  breakdown recalculated with the prices of their time (marked on the receipt).
- **Promo codes.** Type a code or tap a chip under the price; the discount appears as a green line before booking and the
  ride is booked for exactly that price. Starting codes: `STUDENT20` (20%, up to 1,000 ₸, 10 rides), `STUDENTFIRST` (50%,
  up to 1,500 ₸, once), `WELCOME300` (300 ₸, everyone, once). Student codes need a **university email**
  (`@kbtu.kz`, any `….edu.kz`, `@stud.satbayev.university`, `@kaznu.kz`…), checked by the email domain (simplified: no
  confirmation email in this project). A code never makes a ride cheaper than 200 ₸; a cancelled ride gives the use back;
  codes work for rides now, not for rides booked for later. The admin adds codes and switches them on/off in *Prices → Promo codes*.
- Also fixed on the way: the booking form subtracted the 5% loyalty discount twice in the price shown, and the Eco
  surcharge is now charged only when an eco car was really assigned. Tests: `test_receipts.py`.
- Demo: sign up as a passenger with an email like `dana@kbtu.kz` to try the student codes.

## Safety Center and Almaty clock (migration 014)

The passenger has a **Safety** tab (and a *Safety Center* button on the active ride):

- **SOS / Emergency call**: first tap arms the button, the second tap (within 4 s) calls 112. During a ride it also
  creates an SOS alert, which the admin sees first in the **Safety** tab (red row, counter on the tab, a message on any admin page).
- **Share trip** and **real-time trip tracking**: a signed link `/track/<token>` (itsdangerous, 6 hours). Family opens it
  without an account and sees the status, the car, the plate and the route; the page updates every 10 seconds.
  Phone numbers and the price are never shown there. Send it by WhatsApp / SMS to a trusted contact in one tap.
- **Emergency contacts**: up to 3 per passenger (table TRUSTED_CONTACTS, the same number only once).
- **Driver and car**: name, rating, car, colour, class and the KZ plate to check before getting in.
- **Report a problem**: category + text about any of your rides (table COMPLAINTS). The admin marks it resolved.

The header shows the **current Almaty time**, taken from the `Asia/Almaty` time zone in the browser, so it is right from
any country. The server uses the same Almaty time (UTC+5, `now_local()`) for rush hour, night fare and ride times.
Tests: `test_safety.py`.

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

## Ride status: Start and Finish (migration 010)

A ride goes through these steps:

| Status | What happens | Who changes it |
|---|---|---|
| `requested` | the ride is booked, the driver goes to the passenger | passenger books |
| `in_progress` | the passenger is in the car, `trip_started_at` is saved | driver presses **Start ride** |
| `completed` | the ride is paid (cash or card), `trip_finished_at` is saved | driver presses **Finish** |
| `cancelled` | the ride is cancelled | passenger (only before the start) or admin |

SQLite can't change a CHECK with `ALTER TABLE`, so migration 010 rebuilds the RIDES table once and copies
all rows (`migrate_ride_status` in `app.py`, the same steps in `migrations/010_add_ride_in_progress.sql`).
A CHECK makes sure a trip can't finish before it started. Query 13 in `queries.sql` shows how long trips
really take per driver. Tests: `test_ride_status.py`.

## Scheduled rides (migration 013)

On the Book page the passenger chooses **Now** or **Later**. With Later they pick a date and time
(30 minutes to 7 days ahead) and press **Schedule ride**.

- The booking goes to a new table SCHEDULED_RIDES with status `waiting`. It has no driver yet.
- The price is fixed at booking with the rules of the pickup time (a ride at 23:30 gets the night fare).
  Live traffic and weather can't be known in advance, so they are not added.
- **15 minutes before** the pickup time the app makes a normal ride from it: the best free driver of that
  class gets it, `status` becomes `dispatched` and `ride_id` points to the new ride. If no driver is free,
  it tries again on the next request; 30 minutes after the pickup time it becomes `missed`.
- There is no background job: every API call first runs `dispatch_due()` (`@app.before_request`),
  so the schedule is sent as soon as anyone uses the site.
- Rules: at most 3 waiting schedules per passenger, not two for the same minute (partial UNIQUE index),
  `CHECK ((status = 'dispatched') = (ride_id IS NOT NULL))`, `CHECK (pickup_at > created_at)`.
- Demo: Aigerim has a ride to the airport tomorrow at 06:00.
- Tests: `test_scheduled.py`. Queries 16–17, checks 22–24.

## Smart Fare Forecast

Next to Now / Later there is a small **Best time** button (green with the saving, like "Best time −17%", when a cheaper hour exists). It opens **Price during the day**: the price of the same route and class for
every hour of today or tomorrow, and the cheapest time ("Now: 4 100 ₸. Cheapest: 3 410 ₸ (−17%) at 10:00–17:00").
A tap on an hour switches the form to Later with that time.

- No machine learning: the price comes from the same fare rules (night 23:00–06:00, rush hour on weekdays
  07–10 and 17–20, car class), so it can be counted exactly for any hour.
- Traffic, accidents and weather are known only for now, so they are added only to the current hour.
- Endpoint: `POST /api/forecast`. Tests: `test_scheduled.py`.

## Admin panel: CRUD

In the Database tab the admin can **add, read, edit and delete** passengers, drivers and cars
(Edit fills the form on the right, Delete asks "Sure?" on the same button). Only the admin can do it.

- A record that other tables still point to can't be deleted: a passenger or a car with rides, a driver
  with cars, rides or shifts. The admin sees what is linked, and the FOREIGN KEY refuses it anyway,
  so the ride history stays correct. Delete the car first, then the driver.
- Deleting a passenger also deletes their saved places (`ON DELETE CASCADE`).
- An empty password in the edit form keeps the old one; a new one is saved as a hash.
- Tests: `test_admin_crud.py`.

## Car classes: Economy, Comfort, Minivan, Business (migrations 011, 012)

| Class | Price | Cars in the demo |
|---|---|---|
| Economy | the main fare | Elantra, Cobalt, Corolla, Onix |
| Comfort | x1.3 | Camry 70, Sonata, K5 |
| Minivan | x1.6, up to 6 people | Hyundai Staria (driver 2's second car) |
| Business | x2, only drivers with rating 4.8+ | Lexus ES 250 (driver 4's second car) |

- The class is a column of CARS (`car_class`, CHECK economy / comfort / minivan / business). A ride gets its class
  through `car_id`, so it is not stored twice.
- The class prices are two rows in FARE_RULES (`class_comfort`, `class_minivan`, `class_business`). The admin can change them
  in the Prices tab, but can't switch them off.
- The class multiplies the whole price, the minimum fare too, after the extra charges. It is not an
  extra charge, so it is not part of the x2 limit.
- Business rides go only to drivers with rating 4.8 or more. Migration 012 adds `business` to the CHECK
  (SQLite can't change a CHECK, so CARS is rebuilt once if it was made with three classes).
- When booking, the passenger sees four cards with the price of the same route in every class and how
  many free cars of that class are online. The ride goes to the best online driver who has a free car of
  that class. If there is none, booking is refused with a clear message.
- Queries 14 and 15 in `queries.sql`, checks 20 and 21 in `docs/constraints_demo.sql`, tests in `test_car_class.py`.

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

- Ride status: `requested` (driver goes to the passenger) → `in_progress` (driver pressed Start ride) → `completed`, or `cancelled`. A ride is active while it is `requested` or `in_progress` (migration 010).
- A driver has only one active ride at a time.
- A passenger has only one active ride at a time.
- A passenger can save up to 10 places; two places with the same name are refused by the database (UNIQUE, case-insensitive).
- Travel time depends on traffic, an accident on the route and the weather (moderate traffic ~21 km/h, heavy ~16 km/h, free roads ~28 km/h).
- Only drivers who are online (an open shift in DRIVER_SHIFTS) get new orders. A driver cannot go offline during a ride.
- If all drivers are busy, the ride is not created (error 409).
- A ride can be finished only after it was started. The passenger can cancel only before the start; after that only the admin can cancel it.
- Only an active ride can be finished or cancelled.
- You can't create a car for a driver that doesn't exist (FK), or a ride for a passenger that doesn't exist.
- Phone: +7 7XX XXX XX XX, plate: 123 ABC 02.
