-- Run each statement one by one in DB Browser for SQLite (tab "Execute SQL")
-- on taxi.db. Every one must FAIL: that is the proof the database protects its data.
-- (DB Browser turns foreign keys on by default; the line below makes sure.)
PRAGMA foreign_keys = ON;

-- 1. Foreign key: a car for a driver that does not exist
INSERT INTO cars (driver_id, plate_number, model) VALUES (99, '111 AAA 02', 'Kia Rio');
-- expected: FOREIGN KEY constraint failed

-- 2. UNIQUE: the same phone twice
INSERT INTO drivers (full_name, phone, license_number) VALUES ('Test', '+7 701 555 20 11', 'ZZ 0000001');
-- expected: UNIQUE constraint failed: drivers.phone

-- 3. CHECK: rating outside 1..5
INSERT INTO drivers (full_name, phone, license_number, rating) VALUES ('Test', '+7 700 111 11 11', 'ZZ 0000002', 7);
-- expected: CHECK constraint failed: rating BETWEEN 1 AND 5

-- 4. CHECK: unknown ride status
UPDATE rides SET status = 'flying' WHERE ride_id = 1;
-- expected: CHECK constraint failed

-- 5. CHECK: unknown payment method
INSERT INTO payments (ride_id, amount, method, payment_status, paid_at) VALUES (1, 1000, 'bitcoin', 'paid', '2026-11-02 10:00');
-- expected: CHECK constraint failed

-- 6. NOT NULL: passenger without a name
INSERT INTO passengers (phone) VALUES ('+7 700 222 22 22');
-- expected: NOT NULL constraint failed: passengers.full_name

-- Useful SELECT to show how the tables connect (one ride with everything joined):
SELECT r.ride_id, p.full_name AS passenger, d.full_name AS driver, c.plate_number,
       r.pickup_address, r.dropoff_address, r.status, r.price,
       pay.method, pay.payment_status
FROM rides r
JOIN passengers p ON p.passenger_id = r.passenger_id
JOIN drivers d    ON d.driver_id    = r.driver_id
JOIN cars c       ON c.car_id       = r.car_id
LEFT JOIN payments pay ON pay.ride_id = r.ride_id
WHERE r.ride_id = 1;

-- 7. CHECK on the new column: ride rating must be 1..5
UPDATE rides SET ride_rating = 6 WHERE ride_id = 1;
-- expected: CHECK constraint failed

-- 8. A correct rating is accepted
UPDATE rides SET ride_rating = 5 WHERE ride_id = 1;
-- expected: no error, 1 row changed

-- 9. UNIQUE (partial index): a driver cannot have two open shifts at once
--    (driver 1 is online in the demo data)
INSERT INTO driver_shifts (driver_id, started_at) VALUES (1, '2026-11-14 12:00');
-- expected: UNIQUE constraint failed: driver_shifts.driver_id

-- 10. CHECK: a shift cannot end before it starts
INSERT INTO driver_shifts (driver_id, started_at, ended_at) VALUES (6, '2026-11-14 12:00', '2026-11-14 09:00');
-- expected: CHECK constraint failed

-- 11. FOREIGN KEY: a shift for a driver that does not exist
INSERT INTO driver_shifts (driver_id, started_at) VALUES (99, '2026-11-14 12:00');
-- expected: FOREIGN KEY constraint failed

-- 12. CHECK: a price must be more than 0
UPDATE fare_rules SET amount = -100 WHERE rule_key = 'airport';
-- expected: CHECK constraint failed

-- 13. CHECK: a multiplier must be between 1 and 3
UPDATE fare_rules SET amount = 5 WHERE rule_key = 'night';
-- expected: CHECK constraint failed

-- 14. CHECK: only known kinds of price
INSERT INTO fare_rules (rule_key, name, kind, amount, applies_to) VALUES ('tips', 'Tips', 'bonus', 100, 'Always');
-- expected: CHECK constraint failed

-- 15. UNIQUE: a passenger cannot have two places with the same name
--     (Aigerim already has "Home"; the check ignores upper/lower case)
INSERT INTO saved_places (passenger_id, label, address, icon, created_at) VALUES (1, 'home', 'Mega Alma-Ata Mall', 'home', '2026-11-27 12:00');
-- expected: UNIQUE constraint failed

-- 16. CHECK: only known icons
INSERT INTO saved_places (passenger_id, label, address, icon, created_at) VALUES (1, 'Mom', 'Mega Alma-Ata Mall', 'car', '2026-11-27 12:00');
-- expected: CHECK constraint failed

-- 17. FOREIGN KEY: a place for a passenger that does not exist
INSERT INTO saved_places (passenger_id, label, address, icon, created_at) VALUES (99, 'Home', 'Mega Alma-Ata Mall', 'home', '2026-11-27 12:00');
-- expected: FOREIGN KEY constraint failed

-- 18. CHECK: a ride can't finish before it started
UPDATE rides SET trip_started_at = '2026-12-05 12:00', trip_finished_at = '2026-12-05 11:00' WHERE ride_id = 1;
-- expected: CHECK constraint failed

-- 19. CHECK: 'in_progress' is a valid status now
UPDATE rides SET status = 'in_progress', trip_started_at = '2026-12-05 12:00' WHERE ride_id = 1;
-- expected: works (1 row changed). Undo it with:
UPDATE rides SET status = 'completed', trip_started_at = NULL WHERE ride_id = 1;

-- 20. CHECK: only four car classes (economy, comfort, minivan, business)
UPDATE cars SET car_class = 'vip' WHERE car_id = 1;
-- expected: CHECK constraint failed

-- 21. NOT NULL: a car must have a class
UPDATE cars SET car_class = NULL WHERE car_id = 1;
-- expected: NOT NULL constraint failed

-- 22. CHECK: a scheduled ride can't be dispatched without a ride (and a waiting one can't have a ride)
INSERT INTO scheduled_rides (passenger_id, pickup_address, dropoff_address, pickup_at, price, created_at, status, ride_id)
VALUES (1, 'KBTU (59 Tole Bi St)', 'Almaty Airport', '2026-12-20 06:00', 3410, '2026-12-06 12:00', 'dispatched', NULL);
-- expected: CHECK constraint failed

-- 23. CHECK: the pickup time must be after the booking time
INSERT INTO scheduled_rides (passenger_id, pickup_address, dropoff_address, pickup_at, price, created_at)
VALUES (1, 'KBTU (59 Tole Bi St)', 'Almaty Airport', '2026-12-01 06:00', 3410, '2026-12-06 12:00');
-- expected: CHECK constraint failed

-- 24. UNIQUE (partial index): two waiting rides for the same passenger and the same minute
INSERT INTO scheduled_rides (passenger_id, pickup_address, dropoff_address, pickup_at, price, created_at)
VALUES (1, 'KBTU (59 Tole Bi St)', 'Dostyk Plaza', '2026-12-20 09:00', 1500, '2026-12-06 12:00');
INSERT INTO scheduled_rides (passenger_id, pickup_address, dropoff_address, pickup_at, price, created_at)
VALUES (1, 'KBTU (59 Tole Bi St)', 'Mega Park', '2026-12-20 09:00', 1500, '2026-12-06 12:00');
-- expected: the first works, the second fails with UNIQUE constraint failed. Undo with:
DELETE FROM scheduled_rides WHERE pickup_at = '2026-12-20 09:00';
