-- Instants are UTC epoch seconds, truncated to the minute.
CREATE TABLE feeds (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at INTEGER NOT NULL,
    ml INTEGER NOT NULL CHECK (ml BETWEEN 1 AND 999)
);
CREATE INDEX feeds_at ON feeds (at);

-- Only starts are stored: a mood lasts until the next row, so moods can never overlap.
-- 'none' marks "stopped".
CREATE TABLE moods (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at INTEGER NOT NULL UNIQUE,
    mood TEXT NOT NULL CHECK (mood IN
        ('sleeping', 'happy', 'restless', 'crying', 'inconsolable', 'feeding', 'none'))
);
