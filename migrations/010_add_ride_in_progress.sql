-- Migration 010 (Student 2): the driver starts and finishes the ride.
-- New status 'in_progress' between 'requested' and 'completed', and two new columns:
--   trip_started_at  - driver pressed "Start ride" (passenger is in the car)
--   trip_finished_at - driver pressed "Finish ride"
-- SQLite can't change a CHECK with ALTER TABLE, so the RIDES table is rebuilt and the data is copied.
-- The app does the same automatically on start (migrate_ride_status in app.py).
-- This file is for the docs and for DB Browser: run it once on a database made before this change.

PRAGMA foreign_keys = OFF;
BEGIN;

CREATE TABLE rides_new (
    ride_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    passenger_id     INTEGER NOT NULL REFERENCES passengers(passenger_id),
    driver_id        INTEGER NOT NULL REFERENCES drivers(driver_id),
    car_id           INTEGER NOT NULL REFERENCES cars(car_id),
    pickup_address   TEXT    NOT NULL,
    dropoff_address  TEXT    NOT NULL,
    start_time       TEXT    NOT NULL,
    status           TEXT    NOT NULL DEFAULT 'requested'
                     CHECK (status IN ('requested','in_progress','completed','cancelled')),
    price            INTEGER NOT NULL CHECK (price > 0),
    ride_rating      INTEGER CHECK (ride_rating BETWEEN 1 AND 5),
    ride_comment     TEXT CHECK (ride_comment IS NULL OR length(ride_comment) <= 1000),
    feedback_tags    TEXT,
    rated_at         TEXT,
    trip_started_at  TEXT,
    trip_finished_at TEXT,
    CHECK (trip_finished_at IS NULL OR trip_started_at IS NULL OR trip_finished_at >= trip_started_at)
);

INSERT INTO rides_new (ride_id, passenger_id, driver_id, car_id, pickup_address, dropoff_address,
                       start_time, status, price, ride_rating, ride_comment, feedback_tags, rated_at)
SELECT ride_id, passenger_id, driver_id, car_id, pickup_address, dropoff_address,
       start_time, status, price, ride_rating, ride_comment, feedback_tags, rated_at
FROM rides;

DROP TABLE rides;
ALTER TABLE rides_new RENAME TO rides;
CREATE INDEX IF NOT EXISTS idx_rides_passenger ON rides(passenger_id);
CREATE INDEX IF NOT EXISTS idx_rides_driver    ON rides(driver_id);

COMMIT;
PRAGMA foreign_keys = ON;
