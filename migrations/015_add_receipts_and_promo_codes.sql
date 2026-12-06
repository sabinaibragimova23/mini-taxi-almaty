-- Migration 015 (Student 4): electronic receipts and promo codes for students.
-- Three new tables. The app creates them on start (schema.sql, CREATE TABLE IF NOT EXISTS), old taxi.db files included,
-- and fills the starting promo codes (insert_default_promos in app.py).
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
