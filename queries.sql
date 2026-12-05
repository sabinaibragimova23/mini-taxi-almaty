-- Useful queries for the presentation (Section 8)

-- 1) Each driver's earnings per month (business information from Section 3)
SELECT d.driver_id,
       d.full_name,
       strftime('%Y-%m', p.paid_at) AS month,
       COUNT(DISTINCT r.ride_id)    AS rides,
       SUM(p.amount)                AS earnings_kzt
FROM payments p
JOIN rides   r ON r.ride_id   = p.ride_id
JOIN drivers d ON d.driver_id = r.driver_id
WHERE p.payment_status = 'paid'
GROUP BY d.driver_id, month
ORDER BY month DESC, earnings_kzt DESC;

-- 2) All rides of one passenger with car and driver
SELECT r.ride_id, r.start_time, r.pickup_address, r.dropoff_address, r.status, r.price,
       d.full_name AS driver, c.model, c.plate_number
FROM rides r
JOIN drivers d ON d.driver_id = r.driver_id
JOIN cars    c ON c.car_id    = r.car_id
WHERE r.passenger_id = 1
ORDER BY r.start_time DESC;

-- 3) Completed rides with no successful payment (a business problem)
SELECT r.ride_id, r.price
FROM rides r
WHERE r.status = 'completed'
  AND NOT EXISTS (SELECT 1 FROM payments p
                  WHERE p.ride_id = r.ride_id AND p.payment_status = 'paid');

-- 4) Most popular pickup points
SELECT pickup_address, COUNT(*) AS rides
FROM rides GROUP BY pickup_address ORDER BY rides DESC LIMIT 5;



-- 5) Recalculate a driver's rating as the average of their ride ratings
UPDATE drivers
SET rating = COALESCE(
    (SELECT ROUND(AVG(ride_rating), 1)
     FROM rides
     WHERE rides.driver_id = drivers.driver_id
       AND ride_rating IS NOT NULL),
    rating)
WHERE driver_id = 1;
-- 6) Who is online right now, and since when
SELECT d.driver_id, d.full_name, s.started_at AS online_since
FROM driver_shifts s
JOIN drivers d ON d.driver_id = s.driver_id
WHERE s.ended_at IS NULL
ORDER BY s.started_at;

-- 7) Hours online per driver over the last 7 days (an open shift counts until now)
SELECT d.driver_id,
       d.full_name,
       COUNT(s.shift_id) AS shifts,
       ROUND(SUM(julianday(COALESCE(s.ended_at, strftime('%Y-%m-%d %H:%M', 'now', 'localtime')))
                 - julianday(s.started_at)) * 24, 1) AS hours
FROM driver_shifts s
JOIN drivers d ON d.driver_id = s.driver_id
WHERE s.started_at >= strftime('%Y-%m-%d %H:%M', 'now', 'localtime', '-7 days')
GROUP BY d.driver_id
ORDER BY hours DESC;

-- 8) All prices the passenger can see right now (the price panel)
SELECT name, kind, amount, applies_to
FROM fare_rules
WHERE active = 1
ORDER BY rowid;

-- 9) How many rides started or ended at the airport (they pay the airport surcharge)
SELECT COUNT(*) AS airport_rides, SUM(price) AS total_kzt
FROM rides
WHERE pickup_address = 'Almaty Airport' OR dropoff_address = 'Almaty Airport';

-- 10) Saved places of one passenger
SELECT label, address, icon FROM saved_places WHERE passenger_id = 1 ORDER BY place_id;

-- 11) Most popular saved addresses (where passengers go often)
SELECT address, COUNT(*) AS saved_by
FROM saved_places
GROUP BY address
ORDER BY saved_by DESC;

-- 12) Rides going on right now: the driver has started them but not finished yet
SELECT r.ride_id, d.full_name AS driver, r.pickup_address, r.dropoff_address, r.trip_started_at
FROM rides r JOIN drivers d ON d.driver_id = r.driver_id
WHERE r.status = 'in_progress'
ORDER BY r.trip_started_at;

-- 13) How long finished trips really took (minutes from Start ride to Finish), per driver
SELECT d.full_name AS driver,
       COUNT(*) AS trips,
       ROUND(AVG((julianday(r.trip_finished_at) - julianday(r.trip_started_at)) * 24 * 60), 1) AS avg_minutes
FROM rides r JOIN drivers d ON d.driver_id = r.driver_id
WHERE r.trip_started_at IS NOT NULL AND r.trip_finished_at IS NOT NULL
GROUP BY d.driver_id
ORDER BY avg_minutes;

-- 14) Rides and money by car class (the class comes from CARS through car_id)
SELECT c.car_class,
       COUNT(*)            AS rides,
       SUM(r.price)        AS total_kzt,
       ROUND(AVG(r.price)) AS avg_price_kzt
FROM rides r JOIN cars c ON c.car_id = r.car_id
WHERE r.status = 'completed'
GROUP BY c.car_class
ORDER BY total_kzt DESC;

-- 15) Free cars of each class right now (driver online and not on a ride)
SELECT c.car_class, COUNT(*) AS free_cars
FROM cars c
WHERE EXISTS (SELECT 1 FROM driver_shifts s WHERE s.driver_id = c.driver_id AND s.ended_at IS NULL)
  AND NOT EXISTS (SELECT 1 FROM rides r WHERE r.driver_id = c.driver_id AND r.status IN ('requested','in_progress'))
GROUP BY c.car_class;

-- 16) Scheduled rides that a driver will get soon (in the next 2 hours), with the passenger
SELECT s.schedule_id, p.full_name AS passenger, s.pickup_at, s.pickup_address, s.dropoff_address,
       s.car_class, s.price
FROM scheduled_rides s JOIN passengers p ON p.passenger_id = s.passenger_id
WHERE s.status = 'waiting'
  AND s.pickup_at <= strftime('%Y-%m-%d %H:%M', 'now', '+5 hours', '+2 hours')   -- Almaty is UTC+5
ORDER BY s.pickup_at;

-- 17) How scheduled rides ended: how many got a driver, were cancelled or missed
SELECT status, COUNT(*) AS schedules, SUM(price) AS total_kzt
FROM scheduled_rides
GROUP BY status
ORDER BY schedules DESC;
