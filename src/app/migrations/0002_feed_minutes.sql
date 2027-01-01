ALTER TABLE feeds ADD COLUMN minutes INTEGER
    CHECK (minutes IS NULL OR minutes BETWEEN 1 AND 180);

-- Feed-generated moods are owned by the feed that created them.
ALTER TABLE moods ADD COLUMN feed_id INTEGER REFERENCES feeds (id) ON DELETE CASCADE;
CREATE INDEX moods_feed ON moods (feed_id);
