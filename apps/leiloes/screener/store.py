import sqlite3
from dataclasses import asdict, fields
from datetime import datetime
from pathlib import Path

from .models import Listing

COLUMNS = [f.name for f in fields(Listing)]


def connect(path="data/screener.db") -> sqlite3.Connection:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    cols = ", ".join(f"{c} TEXT" if c not in ("appraisal", "price_1", "price_2") else f"{c} REAL"
                     for c in COLUMNS if c != "url")
    db.execute(f"CREATE TABLE IF NOT EXISTS listings (url TEXT PRIMARY KEY, {cols}, "
               "first_seen TEXT, last_seen TEXT)")
    have = {row[1] for row in db.execute("PRAGMA table_info(listings)")}
    for column in COLUMNS:
        if column not in have:  # a database from an older version
            db.execute(f"ALTER TABLE listings ADD COLUMN {column} TEXT")
    return db


def save(db: sqlite3.Connection, listings: list[Listing]) -> None:
    now = datetime.now().isoformat(timespec="seconds")
    names = COLUMNS + ["first_seen", "last_seen"]
    updates = ", ".join(f"{c}=excluded.{c}" for c in names if c not in ("url", "first_seen"))
    sql = (f"INSERT INTO listings ({', '.join(names)}) VALUES ({', '.join('?' * len(names))}) "
           f"ON CONFLICT(url) DO UPDATE SET {updates}")
    with db:
        for x in listings:
            d = asdict(x)
            db.execute(sql, [d[c] for c in COLUMNS] + [now, now])
