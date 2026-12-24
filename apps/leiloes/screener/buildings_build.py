"""Rebuild data/predios.json: how many storeys the city of Rio's survey gives each building. Run from apps/leiloes:

    uv run python -m screener.buildings_build

Source: "Número de porta", Instituto Pereira Passos (data.rio, CC BY 4.0), about 48,000 numbers with buildings. The
survey rests on aerial photographs of 2013 and visits, so it changes rarely; run this by hand. See docs/fields.md.
"""
import collections
import json
from pathlib import Path
from urllib.parse import urlencode

from . import buildings, streets
from .http import Client

BASE = "https://pgeo3.rio.rj.gov.br/arcgis/rest/services/CadLog/"
PAGE = 2000
TALLEST = 60  # more is a typing error


def rows(client, layer: str, where: str, fields: str) -> list[dict]:
    out: list[dict] = []
    while True:
        query = {"f": "json", "where": where, "outFields": fields, "returnGeometry": "false", "orderByFields": "objectid",
                 "resultOffset": len(out), "resultRecordCount": PAGE}
        answer = json.loads(client.get(f"{BASE}{layer}/MapServer/0/query?{urlencode(query)}", max_age_hours=24 * 30))
        if "error" in answer:
            raise RuntimeError(f"{layer}: {answer['error']}")
        found = [f["attributes"] for f in answer["features"]]
        out += found
        if len(found) < PAGE and not answer.get("exceededTransferLimit"):
            return out


def table(names: list[dict], doors: list[dict]) -> dict:
    """{street: {number: storeys}}. A number whose blocks differ is left out. A name that two streets share gets null:
    the address alone does not say which one it is."""
    street = {r["cl"]: streets.key(r["completo"] or "") for r in names}
    shared = {name for name, n in collections.Counter(street.values()).items() if n > 1}
    found = collections.defaultdict(set)
    for r in doors:
        name, number = street.get(r["cl"]), streets.door(r["np"])
        if name and name not in shared and number and 0 < (r["num_pavimentos"] or 0) <= TALLEST:
            found[name, number].add(r["num_pavimentos"])
    out: dict = collections.defaultdict(dict)
    for (name, number), storeys in sorted(found.items()):
        if len(storeys) == 1:
            out[name][number] = storeys.pop()
    return dict(sorted((dict(out) | {name: None for name in shared if name}).items()))


def main() -> None:
    client = Client("data/cache/predios")
    names = rows(client, "Trechos_Logradouros", "1=1", "cl,completo")
    doors = rows(client, "Numero_de_porta", "cod_tipologia IN (3,6) AND num_pavimentos>0", "cl,np,num_pavimentos")
    found = table(names, doors)
    lines = ",\n".join(json.dumps(s, ensure_ascii=False) + ":" + json.dumps(n, separators=(",", ":")) for s, n in found.items())
    Path(buildings.STOREYS).write_text("{\n" + lines + "\n}\n", encoding="utf-8")
    print(len(names), "stretches,", len(doors), "numbers read,", sum(len(n) for n in found.values() if n), "kept")


if __name__ == "__main__":
    main()
