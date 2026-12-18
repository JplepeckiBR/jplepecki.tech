-- Countdown gift: time-locked "envelopes" with a message and an optional video.
CREATE TABLE IF NOT EXISTS entries (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  title         TEXT    NOT NULL DEFAULT '',   -- shown on the sealed envelope
  unlock_at     INTEGER NOT NULL,              -- UTC milliseconds
  password      TEXT    NOT NULL DEFAULT '',   -- empty = no password, opens on time
  body          TEXT    NOT NULL DEFAULT '',   -- revealed message
  early_message TEXT    NOT NULL DEFAULT '',   -- joke shown when she tries too early
  wrong_message TEXT    NOT NULL DEFAULT '',   -- shown on a wrong password after unlock
  video_key     TEXT,                          -- R2 object key
  video_type    TEXT,
  video_size    INTEGER,
  created_at    INTEGER NOT NULL,
  updated_at    INTEGER NOT NULL
);

-- Everything she does on the page: visits, early tries, wrong passwords, first opens.
CREATE TABLE IF NOT EXISTS events (
  id        INTEGER PRIMARY KEY AUTOINCREMENT,
  entry_id  INTEGER,
  kind      TEXT    NOT NULL,   -- visit | early | wrong | open
  typed     TEXT,
  device    TEXT,
  at        INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS events_at ON events (at DESC);
CREATE INDEX IF NOT EXISTS events_entry ON events (entry_id, kind);

CREATE TABLE IF NOT EXISTS settings (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
);

-- Failed admin logins, for a simple lockout.
CREATE TABLE IF NOT EXISTS login_failures (
  at INTEGER NOT NULL
);

-- Opt-in analytics. Only written for devices whose consent choice is 'full'.
CREATE TABLE IF NOT EXISTS consents (
  device_id  TEXT PRIMARY KEY,
  choice     TEXT NOT NULL,          -- full | basic
  precise    INTEGER NOT NULL DEFAULT 0,
  device     TEXT,
  at         INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS analytics (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  device_id  TEXT NOT NULL,
  session_id TEXT NOT NULL,
  kind       TEXT NOT NULL,          -- session | ping | video | geo
  entry_id   INTEGER,
  data       TEXT,                   -- JSON
  at         INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS analytics_session ON analytics (session_id, kind);
CREATE INDEX IF NOT EXISTS analytics_at ON analytics (at DESC)
;

-- Every device that has opened her page, with the name JP gives it and who it says it is.
CREATE TABLE IF NOT EXISTS devices (
  device_id  TEXT PRIMARY KEY,
  label      TEXT,                   -- "iPhone · Safari"
  who        TEXT,                   -- self-reported on the consent screen: her | friend
  nickname   TEXT,                   -- set by JP in admin
  first_seen INTEGER NOT NULL,
  last_seen  INTEGER NOT NULL
)
