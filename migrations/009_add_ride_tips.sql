-- Optional passenger tips are stored separately from the ride fare.
CREATE TABLE IF NOT EXISTS ride_tips (
    tip_id INTEGER PRIMARY KEY AUTOINCREMENT,
    ride_id INTEGER NOT NULL UNIQUE REFERENCES rides(ride_id),
    amount INTEGER NOT NULL CHECK (amount BETWEEN 1 AND 100000),
    created_at TEXT NOT NULL
);
