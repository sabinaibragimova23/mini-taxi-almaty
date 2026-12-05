-- Migration 011 (Student 2): car classes Economy / Comfort / Minivan.
-- The class belongs to the car, so it is a column in CARS. A ride gets its class through car_id
-- (RIDES.car_id -> CARS), so the class is not stored twice.
-- The prices of the classes are two new rows in FARE_RULES (multipliers the admin can change).
-- The app does all this automatically on start (migrate_car_class in app.py).
-- This file is for the docs and for DB Browser.

ALTER TABLE cars ADD COLUMN car_class TEXT NOT NULL DEFAULT 'economy'
    CHECK (car_class IN ('economy','comfort','minivan','business'));   -- 'business' came with migration 012

-- demo data: the comfort models, and a minivan as a second car of driver 2
UPDATE cars SET car_class = 'comfort' WHERE model IN ('Toyota Camry 70', 'Kia K5', 'Hyundai Sonata');
INSERT OR IGNORE INTO cars (driver_id, plate_number, model, color, car_class)
VALUES (2, '455 MNV 02', 'Hyundai Staria', 'black', 'minivan');

INSERT OR IGNORE INTO fare_rules (rule_key, name, kind, amount, applies_to) VALUES
    ('class_comfort', 'Comfort class', 'multiplier', 1.3, 'Comfort car (Camry, Sonata, K5): more space, newer car'),
    ('class_minivan', 'Minivan class', 'multiplier', 1.6, 'Minivan for up to 6 people or a lot of luggage');
