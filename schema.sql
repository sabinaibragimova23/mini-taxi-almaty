-- Mini Taxi Service · Almaty
-- 5 tables from Task 9: PASSENGERS, DRIVERS, CARS, RIDES, PAYMENTS
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS passengers (
    passenger_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name         TEXT    NOT NULL,
    phone             TEXT    NOT NULL UNIQUE,
    email             TEXT    UNIQUE,
    registration_date TEXT    NOT NULL DEFAULT (date('now')),
    password_hash     TEXT
);

CREATE TABLE IF NOT EXISTS drivers (
    driver_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name      TEXT    NOT NULL,
    phone          TEXT    NOT NULL UNIQUE,
    email          TEXT    UNIQUE,
    license_number TEXT    NOT NULL UNIQUE,
    rating         REAL    NOT NULL DEFAULT 5.0 CHECK (rating BETWEEN 1 AND 5),
    password_hash  TEXT
);

CREATE TABLE IF NOT EXISTS cars (
    car_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    driver_id    INTEGER NOT NULL REFERENCES drivers(driver_id),
    plate_number TEXT    NOT NULL UNIQUE,
    model        TEXT    NOT NULL,
    color        TEXT,
    car_class    TEXT    NOT NULL DEFAULT 'economy'
                 CHECK (car_class IN ('economy','comfort','minivan','business'))   -- migrations 011, 012
);

CREATE TABLE IF NOT EXISTS rides (
    ride_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    passenger_id    INTEGER NOT NULL REFERENCES passengers(passenger_id),
    driver_id       INTEGER NOT NULL REFERENCES drivers(driver_id),
    car_id          INTEGER NOT NULL REFERENCES cars(car_id),
    pickup_address  TEXT    NOT NULL,
    dropoff_address TEXT    NOT NULL,
    start_time      TEXT    NOT NULL,
    status          TEXT    NOT NULL DEFAULT 'requested'
                    CHECK (status IN ('requested','in_progress','completed','cancelled')),
    price           INTEGER NOT NULL CHECK (price > 0),
    ride_rating     INTEGER CHECK (ride_rating BETWEEN 1 AND 5),
    ride_comment    TEXT CHECK (ride_comment IS NULL OR length(ride_comment) <= 1000),
    feedback_tags   TEXT,
    trip_started_at  TEXT,   -- driver pressed Start ride (passenger is in the car)
    trip_finished_at TEXT,   -- driver pressed Finish ride
    CHECK (trip_finished_at IS NULL OR trip_started_at IS NULL OR trip_finished_at >= trip_started_at)
);

CREATE TABLE IF NOT EXISTS payments (
    payment_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    ride_id        INTEGER NOT NULL REFERENCES rides(ride_id),
    amount         INTEGER NOT NULL CHECK (amount > 0),  -- KZT
    method         TEXT    NOT NULL CHECK (method IN ('cash','card')),
    payment_status TEXT    NOT NULL CHECK (payment_status IN ('paid','failed')),
    paid_at        TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS ride_tips (
    tip_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    ride_id     INTEGER NOT NULL UNIQUE REFERENCES rides(ride_id),
    amount      INTEGER NOT NULL CHECK (amount BETWEEN 1 AND 100000),
    created_at  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_rides_passenger ON rides(passenger_id);
CREATE INDEX IF NOT EXISTS idx_rides_driver    ON rides(driver_id);
CREATE INDEX IF NOT EXISTS idx_payments_ride   ON payments(ride_id);

-- Driver shifts: a driver is "online" while they have a shift with no ended_at
CREATE TABLE IF NOT EXISTS driver_shifts (
    shift_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    driver_id  INTEGER NOT NULL REFERENCES drivers(driver_id),
    started_at TEXT    NOT NULL,
    ended_at   TEXT,                                  -- empty while the driver is online
    CHECK (ended_at IS NULL OR ended_at >= started_at)
);

CREATE INDEX IF NOT EXISTS idx_shifts_driver ON driver_shifts(driver_id);
-- a driver can have only ONE open shift at a time
CREATE UNIQUE INDEX IF NOT EXISTS one_open_shift_per_driver ON driver_shifts(driver_id) WHERE ended_at IS NULL;

-- Fare rules: every price the passenger pays, editable by the admin
CREATE TABLE IF NOT EXISTS fare_rules (
    rule_key   TEXT    PRIMARY KEY,                    -- base, per_km, minimum, mountain, airport, night, rush
    name       TEXT    NOT NULL,
    kind       TEXT    NOT NULL CHECK (kind IN ('fixed', 'per_km', 'minimum', 'surcharge', 'multiplier')),
    amount     REAL    NOT NULL CHECK (amount > 0),    -- KZT, or a factor for multipliers
    applies_to TEXT    NOT NULL,                       -- when the rule is used, in words
    active     INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
    updated_at TEXT,
    CHECK (kind <> 'multiplier' OR amount BETWEEN 1 AND 3)
);

-- Live conditions that change the price (migration 007).
-- keys: traffic (free / moderate / heavy), accident_district ('' or a district name),
--       weather_mode (auto = from the internet, or clear / rain / snow set by the admin)
CREATE TABLE IF NOT EXISTS conditions (
    key        TEXT PRIMARY KEY,
    value      TEXT NOT NULL,
    updated_at TEXT
);

-- Saved places: a passenger's favourite addresses, e.g. "Home" or "University" (migration 008)
CREATE TABLE IF NOT EXISTS saved_places (
    place_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    passenger_id INTEGER NOT NULL REFERENCES passengers(passenger_id) ON DELETE CASCADE,
    label        TEXT    NOT NULL CHECK (length(trim(label)) BETWEEN 1 AND 30),
    address      TEXT    NOT NULL,                     -- one of the Almaty places on the map
    icon         TEXT    NOT NULL DEFAULT 'pin' CHECK (icon IN ('home', 'work', 'study', 'heart', 'pin')),
    created_at   TEXT    NOT NULL,
    UNIQUE (passenger_id, label COLLATE NOCASE)        -- no two "Home" places for one passenger
);

-- Migration 013 (Student 2): rides booked for a later time.
-- A waiting row becomes a normal ride (ride_id) 15 minutes before pickup_at.
CREATE TABLE IF NOT EXISTS scheduled_rides (
    schedule_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    passenger_id    INTEGER NOT NULL REFERENCES passengers(passenger_id) ON DELETE CASCADE,
    pickup_address  TEXT    NOT NULL,
    dropoff_address TEXT    NOT NULL CHECK (dropoff_address <> pickup_address),
    car_class       TEXT    NOT NULL DEFAULT 'economy'
                    CHECK (car_class IN ('economy','comfort','minivan','business')),
    pickup_at       TEXT    NOT NULL,                 -- Almaty time, 'YYYY-MM-DD HH:MM'
    price           INTEGER NOT NULL CHECK (price > 0),
    status          TEXT    NOT NULL DEFAULT 'waiting'
                    CHECK (status IN ('waiting','dispatched','cancelled','missed')),
    ride_id         INTEGER UNIQUE REFERENCES rides(ride_id),
    created_at      TEXT    NOT NULL,
    CHECK (pickup_at > created_at),
    CHECK ((status = 'dispatched') = (ride_id IS NOT NULL))   -- a ride exists exactly when it was dispatched
);
CREATE INDEX IF NOT EXISTS idx_scheduled_due ON scheduled_rides(status, pickup_at);
-- one passenger can't book two rides for the same minute
CREATE UNIQUE INDEX IF NOT EXISTS one_schedule_per_time
    ON scheduled_rides(passenger_id, pickup_at) WHERE status = 'waiting';

-- Safety Center (migration 014, Student 4): trusted people of a passenger.
-- They get the trip link (share / live tracking). At most 3 per passenger (checked in app.py).
CREATE TABLE IF NOT EXISTS trusted_contacts (
    contact_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    passenger_id INTEGER NOT NULL REFERENCES passengers(passenger_id) ON DELETE CASCADE,
    name         TEXT    NOT NULL CHECK (length(trim(name)) BETWEEN 1 AND 40),
    phone        TEXT    NOT NULL,                      -- +7 7XX XXX XX XX
    created_at   TEXT    NOT NULL,
    UNIQUE (passenger_id, phone)                        -- the same number only once
);

-- Safety Center (migration 014): complaints about a ride and SOS alerts. The admin sees them in the Safety tab.
CREATE TABLE IF NOT EXISTS complaints (
    complaint_id INTEGER PRIMARY KEY AUTOINCREMENT,
    ride_id      INTEGER NOT NULL REFERENCES rides(ride_id) ON DELETE CASCADE,
    passenger_id INTEGER NOT NULL REFERENCES passengers(passenger_id) ON DELETE CASCADE,
    category     TEXT    NOT NULL
                 CHECK (category IN ('sos','unsafe_driving','behavior','car','route','price','other')),
    message      TEXT    NOT NULL DEFAULT '' CHECK (length(message) <= 1000),
    status       TEXT    NOT NULL DEFAULT 'open' CHECK (status IN ('open','resolved')),
    created_at   TEXT    NOT NULL,
    resolved_at  TEXT,
    CHECK ((status = 'resolved') = (resolved_at IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS idx_complaints_status ON complaints(status, created_at);

CREATE TABLE IF NOT EXISTS cars (
    car_id INTEGER PRIMARY KEY AUTOINCREMENT,
    driver_id INTEGER NOT NULL REFERENCES drivers(driver_id),
    plate_number TEXT NOT NULL UNIQUE,
    model TEXT NOT NULL,
    color TEXT,
    car_class TEXT NOT NULL DEFAULT 'economy',
    is_eco INTEGER NOT NULL DEFAULT 0,
    CHECK (car_class IN ('economy','comfort','minivan','business'))
);

-- Receipts and promo codes (migration 015, Student 4)
-- Every part of the price, saved at booking: the electronic receipt shows exactly what the passenger was charged.
CREATE TABLE IF NOT EXISTS ride_price_lines (
    line_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    ride_id  INTEGER NOT NULL REFERENCES rides(ride_id) ON DELETE CASCADE,
    position INTEGER NOT NULL CHECK (position >= 1),
    rule     TEXT,                                  -- fare rule key (base, per_km, rush...), 'loyalty', 'promo' or NULL
    label    TEXT    NOT NULL,
    kzt      INTEGER NOT NULL,                      -- a discount is negative
    UNIQUE (ride_id, position)
);

-- Promo codes. students_only codes work only for a passenger with a university email (see STUDENT_DOMAINS in app.py).
CREATE TABLE IF NOT EXISTS promo_codes (
    code               TEXT PRIMARY KEY CHECK (code = upper(code) AND length(code) BETWEEN 3 AND 20),
    description        TEXT    NOT NULL,
    kind               TEXT    NOT NULL CHECK (kind IN ('percent', 'fixed')),
    amount             INTEGER NOT NULL CHECK (amount > 0),
    max_discount       INTEGER CHECK (max_discount IS NULL OR max_discount > 0),   -- cap for a percent code
    students_only      INTEGER NOT NULL DEFAULT 0 CHECK (students_only IN (0, 1)),
    uses_per_passenger INTEGER NOT NULL DEFAULT 1 CHECK (uses_per_passenger >= 1),
    valid_until        TEXT,                                                      -- 'YYYY-MM-DD', NULL = no end
    active             INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
    created_at         TEXT    NOT NULL,
    CHECK (kind <> 'percent' OR amount <= 90)
);

-- One promo code per ride. A use of a cancelled ride does not count (checked in app.py).
CREATE TABLE IF NOT EXISTS promo_redemptions (
    redemption_id INTEGER PRIMARY KEY AUTOINCREMENT,
    code          TEXT    NOT NULL REFERENCES promo_codes(code) ON UPDATE CASCADE,
    passenger_id  INTEGER NOT NULL REFERENCES passengers(passenger_id) ON DELETE CASCADE,
    ride_id       INTEGER NOT NULL UNIQUE REFERENCES rides(ride_id) ON DELETE CASCADE,
    discount      INTEGER NOT NULL CHECK (discount > 0),
    created_at    TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_promo_use ON promo_redemptions(passenger_id, code);
