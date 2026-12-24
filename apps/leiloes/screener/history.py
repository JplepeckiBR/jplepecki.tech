"""What changed since the previous run, for the page's daily and weekly recap.

    python -m screener.history PREVIOUS_FOLDER NEW_FOLDER

Compares the two leiloes.json and writes NEW_FOLDER/mudancas.json: {since, reading, changes: [{id, date, kind, from?, to?}]},
the last KEEP days. One change a property and run, the most telling one:

preco    the minimum of the same round fell by 1% or more (from, to), told by the same sites, which agree on it
segunda  its first date passed and a later one, already known, is next
rodada   it got a date later than every one it had, the last of which is over or gone; its sites agree on the dates

New listings are not here: `first_seen` in leiloes.json says it.
"""
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

NAME = "mudancas.json"
KEEP = 8  # days
# Raise it in the same PR that changes how prices or dates are read: the first run after that compares nothing,
# because its differences are corrections of ours, not news.
READING = 1
FALL = 0.99
RIO = timezone(timedelta(hours=-3))


def read(folder: str | Path, name: str) -> dict:
    try:
        data = json.loads((Path(folder) / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def local(updated: str) -> str:
    """The instant of a run as the listings write dates: YYYY-MM-DD HH:MM in São Paulo."""
    when = datetime.fromisoformat(updated.replace("Z", "+00:00"))
    return (when if when.tzinfo else when.replace(tzinfo=timezone.utc)).astimezone(RIO).strftime("%Y-%m-%d %H:%M")


def ahead(day: str, now: str) -> bool:
    """A date without a time lasts the whole day."""
    return day > now if len(day) > 10 else day >= now[:10]


def minimum(record: dict, n: int | None) -> float | None:
    """The minimum of round `n`; without rounds to tell apart, the price."""
    rounds = (record.get("rounds") or [])
    if len(rounds) < 2:
        return record.get("price")
    return next((r.get("min") for r in rounds if r.get("n") == n), None)


def drop(old: dict, new: dict) -> tuple[float, float] | None:
    """A second round we only learn about today is cheaper, but nothing fell. Nor when other sites say other prices."""
    if any("preco_divergente" in (r.get("flags") or []) for r in (old, new)) or sites(old) != sites(new):
        return None
    if (len((old.get("rounds") or [])) > 1) != (len((new.get("rounds") or [])) > 1):
        return None
    n = new.get("price_round")
    before, after = minimum(old, n), minimum(new, n)
    return (before, after) if before and after and after < FALL * before else None


def sites(record: dict) -> set[str]:
    return {s.get("name", "") for s in (record.get("sources") or [])}


def change(old: dict, new: dict, before: str, now: str) -> dict | None:
    if fell := drop(old, new):
        return {"kind": "preco", "from": fell[0], "to": fell[1]}
    had = [r["date"] for r in (old.get("rounds") or []) if r.get("date")]
    coming = [d for r in (new.get("rounds") or []) if (d := r.get("date")) and ahead(d, now)]
    if not coming:
        return None
    if min(coming) in had and any(ahead(d, before) and not ahead(d, now) for d in had):
        return {"kind": "segunda"}
    # Sites that disagree on the date, or a later round we had not read yet: learned today, not new.
    if "data_divergente" in (old.get("flags") or []) + (new.get("flags") or []) or (had and max(had) in coming):
        return None
    if max(coming)[:10] > max((d[:10] for d in had), default=""):
        return {"kind": "rodada"}
    return None


def update(old: dict, new: dict, log: dict) -> dict:
    now = local(new["updated"])
    today = now[:10]
    first = (date.fromisoformat(today) - timedelta(days=KEEP - 1)).isoformat()
    open_now = {r["id"]: r for r in new["listings"]}
    # A damaged log starts over; failing here would leave it in place and fail every day after.
    try:
        since = min(date.fromisoformat(log.get("since", today)).isoformat(), today)
    except (TypeError, ValueError):
        since = today
    told = log.get("changes")
    # The first day only sets the starting point: its differences include corrections of our own.
    kept = [c for c in (told if isinstance(told, list) else []) if isinstance(c, dict) and str(c.get("date", "")) >= first
            and str(c.get("date", "")) > since and c.get("id") in open_now]
    if today > since and log.get("reading", 1) == READING and old.get("listings") and old.get("updated"):
        before = local(old["updated"])
        kept += [{"id": r["id"], "date": today, **c} for r in old["listings"]
                 if r["id"] in open_now and (c := change(r, open_now[r["id"]], before, now))]
    return {"since": since, "reading": READING, "changes": kept}


def main(previous: str, folder: str) -> None:
    out = update(read(previous, "leiloes.json"), read(folder, "leiloes.json"), read(previous, NAME))
    (Path(folder) / NAME).write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"changes kept: {len(out['changes'])}")


if __name__ == "__main__":
    main(*sys.argv[1:])
