-- Visits to jplepecki.tech/call. call_visits only holds people who ticked "share how I use this page";
-- call_counts holds plain daily totals with nothing about who it was.
CREATE TABLE IF NOT EXISTS call_visits (
  visit_id    TEXT PRIMARY KEY,
  visitor_id  TEXT NOT NULL,
  data        TEXT NOT NULL,
  net         TEXT NOT NULL,
  first_at    INTEGER NOT NULL,
  last_at     INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS call_visits_last ON call_visits (last_at DESC);
CREATE TABLE IF NOT EXISTS call_counts (
  day   TEXT NOT NULL,
  kind  TEXT NOT NULL,
  n     INTEGER NOT NULL,
  PRIMARY KEY (day, kind)
);
ALTER TABLE call_requests ADD COLUMN visit_id TEXT;
