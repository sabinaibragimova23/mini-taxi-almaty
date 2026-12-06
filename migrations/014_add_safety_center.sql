-- Migration 014 (Student 4): Safety Center.
-- Two new tables: trusted contacts of a passenger, and complaints / SOS alerts about a ride.
-- The app creates them automatically on start (schema.sql, CREATE TABLE IF NOT EXISTS), old taxi.db files included.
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
