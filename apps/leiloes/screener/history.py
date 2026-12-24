"""What changed since the previous run, for the page's daily and weekly recap.

    python -m screener.history PREVIOUS_FOLDER NEW_FOLDER

Compares the two leiloes.json and writes NEW_FOLDER/mudancas.json: {since, changes: [{id, date, kind, from?, to?}]},
the last KEEP days. One change a property and run, the most telling one:

preco    the minimum price fell by 1% or more (from, to)
segunda  its first date passed and a later one, already known, is next
rodada   it got a date later than every one it had

New listings are not here: `first_seen` in leiloes.json says it.
"""
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

NAME = "mudancas.json"
KEEP = 8  # days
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


def change(old: dict, new: dict, before: str, now: str) -> dict | None:
    if old.get("price") and new.get("price") and new["price"] < FALL * old["price"]:
        return {"kind": "preco", "from": old["price"], "to": new["price"]}
    had = [r["date"] for r in old.get("rounds", []) if r.get("date")]
    coming = [d for r in new.get("rounds", []) if (d := r.get("date")) and ahead(d, now)]
    if not coming:
        return None
    if min(coming) in had and any(ahead(d, before) and not ahead(d, now) for d in had):
        return {"kind": "segunda"}
    if max(coming)[:10] > max((d[:10] for d in had), default=""):
        return {"kind": "rodada"}
    return None


def update(old: dict, new: dict, log: dict) -> dict:
    now = local(new["updated"])
    today = now[:10]
    first = (date.fromisoformat(today) - timedelta(days=KEEP - 1)).isoformat()
    open_now = {r["id"]: r for r in new["listings"]}
    kept = [c for c in log.get("changes", []) if c["date"] >= first and c["id"] in open_now]
    # The first run only sets the starting point: until then the differences include corrections of our own.
    if log.get("since") and old.get("listings") and old.get("updated"):
        before = local(old["updated"])
        kept += [{"id": r["id"], "date": today, **c} for r in old["listings"]
                 if r["id"] in open_now and (c := change(r, open_now[r["id"]], before, now))]
    return {"since": log.get("since", today), "changes": kept}


def main(previous: str, folder: str) -> None:
    out = update(read(previous, "leiloes.json"), read(folder, "leiloes.json"), read(previous, NAME))
    (Path(folder) / NAME).write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"changes kept: {len(out['changes'])}")


if __name__ == "__main__":
    main(*sys.argv[1:])
