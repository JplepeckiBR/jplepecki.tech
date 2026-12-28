// Generated from the files in migrations/. Applied automatically on first request,
// so a fresh D1 database needs no manual migration step.
export const SCHEMA = [
  `CREATE TABLE IF NOT EXISTS entries (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  title         TEXT    NOT NULL DEFAULT '',
  unlock_at     INTEGER NOT NULL,
  password      TEXT    NOT NULL DEFAULT '',
  body          TEXT    NOT NULL DEFAULT '',
  early_message TEXT    NOT NULL DEFAULT '',
  wrong_message TEXT    NOT NULL DEFAULT '',
  video_key     TEXT,
  video_type    TEXT,
  video_size    INTEGER,
  created_at    INTEGER NOT NULL,
  updated_at    INTEGER NOT NULL
)`,
  `CREATE TABLE IF NOT EXISTS events (
  id        INTEGER PRIMARY KEY AUTOINCREMENT,
  entry_id  INTEGER,
  kind      TEXT    NOT NULL,
  typed     TEXT,
  device    TEXT,
  at        INTEGER NOT NULL
)`,
  `CREATE INDEX IF NOT EXISTS events_at ON events (at DESC)`,
  `CREATE INDEX IF NOT EXISTS events_entry ON events (entry_id, kind)`,
  `CREATE TABLE IF NOT EXISTS settings (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
)`,
  `CREATE TABLE IF NOT EXISTS login_failures (
  at INTEGER NOT NULL
)`,
  `CREATE TABLE IF NOT EXISTS consents (
  device_id  TEXT PRIMARY KEY,
  choice     TEXT NOT NULL,
  precise    INTEGER NOT NULL DEFAULT 0,
  device     TEXT,
  at         INTEGER NOT NULL
)`,
  `CREATE TABLE IF NOT EXISTS analytics (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  device_id  TEXT NOT NULL,
  session_id TEXT NOT NULL,
  kind       TEXT NOT NULL,
  entry_id   INTEGER,
  data       TEXT,
  at         INTEGER NOT NULL
)`,
  `CREATE INDEX IF NOT EXISTS analytics_session ON analytics (session_id, kind)`,
  `CREATE INDEX IF NOT EXISTS analytics_at ON analytics (at DESC)`,
  `CREATE TABLE IF NOT EXISTS devices (
  device_id  TEXT PRIMARY KEY,
  label      TEXT,
  who        TEXT,
  nickname   TEXT,
  first_seen INTEGER NOT NULL,
  last_seen  INTEGER NOT NULL
)`,
  `CREATE TABLE IF NOT EXISTS call_requests (
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  name     TEXT    NOT NULL,
  email    TEXT    NOT NULL,
  purpose  TEXT    NOT NULL,
  details  TEXT    NOT NULL DEFAULT '',
  at       INTEGER NOT NULL
)`,
  `CREATE INDEX IF NOT EXISTS call_requests_at ON call_requests (at DESC)`,
  `CREATE TABLE IF NOT EXISTS media (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  entry_id    INTEGER NOT NULL,
  key         TEXT    NOT NULL UNIQUE,
  type        TEXT    NOT NULL,
  size        INTEGER,
  width       INTEGER,
  height      INTEGER,
  position    INTEGER NOT NULL,
  created_at  INTEGER NOT NULL
)`,
  `CREATE INDEX IF NOT EXISTS media_entry ON media (entry_id, position)`,
  `CREATE TABLE IF NOT EXISTS call_visits (
  visit_id    TEXT PRIMARY KEY,
  visitor_id  TEXT NOT NULL,
  data        TEXT NOT NULL,
  net         TEXT NOT NULL,
  first_at    INTEGER NOT NULL,
  last_at     INTEGER NOT NULL
)`,
  `CREATE INDEX IF NOT EXISTS call_visits_last ON call_visits (last_at DESC)`,
  `CREATE TABLE IF NOT EXISTS call_counts (
  day   TEXT NOT NULL,
  kind  TEXT NOT NULL,
  n     INTEGER NOT NULL,
  PRIMARY KEY (day, kind)
)`,
];

// Column additions for databases created before the column existed. Each runs once;
// a 'duplicate column' error means it already ran and is ignored.
export const ALTERS = [
  'ALTER TABLE events ADD COLUMN device_id TEXT',
  'ALTER TABLE devices ADD COLUMN is_admin INTEGER NOT NULL DEFAULT 0',
  'ALTER TABLE call_requests ADD COLUMN visit_id TEXT',
];
