-- What people write on jplepecki.tech/call before they pick a time.
CREATE TABLE IF NOT EXISTS call_requests (
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  name     TEXT    NOT NULL,
  email    TEXT    NOT NULL,
  purpose  TEXT    NOT NULL,
  details  TEXT    NOT NULL DEFAULT '',
  at       INTEGER NOT NULL               -- UTC milliseconds
);
CREATE INDEX IF NOT EXISTS call_requests_at ON call_requests (at DESC);
