"""Public JSON for the web page.

Holds listing facts and links only: no descriptions, and nothing about who is buying or their budget.
"""
import json
from datetime import datetime, timezone
from pathlib import Path

from .models import Listing
from .report import same_building, short_address

FIELDS = ("source", "url", "city", "neighbourhood", "kind", "appraisal", "price_1", "price_2", "date_1", "date_2",
          "occupancy", "edital_url", "registry_url", "direct_sale")


def write(path: Path, listings: list[Listing], sources_ok: int, sources_total: int, caixa_date: str = "") -> None:
    twins = same_building(listings)
    rows = []
    for x in sorted(listings, key=lambda x: (x.date_1 or x.date_2 or "9999", x.url)):
        row = {f: getattr(x, f) for f in FIELDS}
        for key in ("url", "edital_url", "registry_url"):  # links are scraped input
            if not row[key].startswith(("https://", "http://")):
                row[key] = ""
        row |= {"address": short_address(x), "also_in": twins.get(x.url, "")}
        rows.append({k: v for k, v in row.items() if v})  # empty fields are left out to keep it small
    path.write_text(json.dumps({
        "updated": datetime.now(timezone.utc).isoformat(timespec="minutes"),
        "sources_ok": sources_ok, "sources_total": sources_total, "caixa_date": caixa_date, "listings": rows,
    }, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
