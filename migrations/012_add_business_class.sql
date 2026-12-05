-- Migration 012 (Student 2): the Business class.
-- A new value in the CHECK of CARS.car_class. SQLite can't change a CHECK with ALTER TABLE, so if CARS
-- was made by migration 011 with only three classes, the table is rebuilt once and all cars are copied.
-- Business costs x2 (a new row in FARE_RULES) and only drivers with rating 4.8 or more get Business rides.
-- The app does all this automatically on start (migrate_business_class in app.py).
-- This file is for the docs and for DB Browser.

PRAGMA foreign_keys = OFF;
BEGIN;

CREATE TABLE cars_new (
    car_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    driver_id    INTEGER NOT NULL REFERENCES drivers(driver_id),
    plate_number TEXT    NOT NULL UNIQUE,
    model        TEXT    NOT NULL,
    color        TEXT,
    car_class    TEXT    NOT NULL DEFAULT 'economy'
                 CHECK (car_class IN ('economy','comfort','minivan','business'))
);
INSERT INTO cars_new (car_id, driver_id, plate_number, model, color, car_class)
SELECT car_id, driver_id, plate_number, model, color, car_class FROM cars;
DROP TABLE cars;
ALTER TABLE cars_new RENAME TO cars;

-- demo data: driver 4 (rating 4.9) gets a Lexus as a second car
INSERT OR IGNORE INTO cars (driver_id, plate_number, model, color, car_class)
VALUES (4, '100 LXS 02', 'Lexus ES 250', 'black', 'business');

INSERT OR IGNORE INTO fare_rules (rule_key, name, kind, amount, applies_to)
VALUES ('class_business', 'Business class', 'multiplier', 2.0, 'Business car (Lexus ES): leather seats, drivers rated 4.8+');

COMMIT;
PRAGMA foreign_keys = ON;
