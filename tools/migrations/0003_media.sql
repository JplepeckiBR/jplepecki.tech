-- Many photos and videos per envelope. entries.video_key and friends are no longer
-- read, but stay so that rolling the code back still finds the original video.
CREATE TABLE IF NOT EXISTS media (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  entry_id    INTEGER NOT NULL,
  key         TEXT    NOT NULL UNIQUE,
  type        TEXT    NOT NULL,
  size        INTEGER,
  width       INTEGER,
  height      INTEGER,
  position    INTEGER NOT NULL,
  created_at  INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS media_entry ON media (entry_id, position);
INSERT OR IGNORE INTO media (entry_id, key, type, size, position, created_at)
  SELECT id, video_key, COALESCE(NULLIF(video_type, ''), 'video/mp4'), video_size, 1, updated_at
  FROM entries WHERE video_key IS NOT NULL;
