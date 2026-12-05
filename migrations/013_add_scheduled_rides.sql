-- Migration 013 (Student 2): rides booked for a later time.
-- A new table. A waiting row has no driver yet. 15 minutes before pickup_at the app makes a normal ride
-- from it (dispatch_due in app.py) and sets ride_id. The price is fixed at booking, with the rules of the
-- pickup time (night fare, rush hour); live traffic and weather can't be known in advance.
-- The app creates this table automatically on start (schema.sql, CREATE TABLE IF NOT EXISTS).

CREATE TABLE IF NOT EXISTS scheduled_rides (
    schedule_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    passenger_id    INTEGER NOT NULL REFERENCES passengers(passenger_id) ON DELETE CASCADE,
    pickup_address  TEXT    NOT NULL,
    dropoff_address TEXT    NOT NULL CHECK (dropoff_address <> pickup_address),
    car_class       TEXT    NOT NULL DEFAULT 'economy'
                    CHECK (car_class IN ('economy','comfort','minivan','business')),
    pickup_at       TEXT    NOT NULL,
    price           INTEGER NOT NULL CHECK (price > 0),
    status          TEXT    NOT NULL DEFAULT 'waiting'
                    CHECK (status IN ('waiting','dispatched','cancelled','missed')),
    ride_id         INTEGER UNIQUE REFERENCES rides(ride_id),
    created_at      TEXT    NOT NULL,
    CHECK (pickup_at > created_at),
    CHECK ((status = 'dispatched') = (ride_id IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS idx_scheduled_due ON scheduled_rides(status, pickup_at);
CREATE UNIQUE INDEX IF NOT EXISTS one_schedule_per_time
    ON scheduled_rides(passenger_id, pickup_at) WHERE status = 'waiting';
