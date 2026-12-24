"""Rebuild data/market.json from public sources. Run from apps/leiloes:

    uv run --with openpyxl --with pdfplumber python -m screener.market_build

Only medians and counts are stored. See docs/market.md.
"""
import argparse
import collections
import datetime
import json
import re
import statistics
from pathlib import Path

from . import geo, market, streets
from .http import USER_AGENT, Blocked, Client

MIN_N = 5

# 1. City of Rio: ITBI declarations (prices paid), one row per transfer.
ITBI_PAGE = "https://fazenda.prefeitura.rio/itbi-valores-medios-por-m2-de-transacoes-imobiliarias-por-trecho-de-logradouro/"
ITBI_NAME = "ITBI, Prefeitura do Rio (vendas registradas)"
ITBI_KINDS = {
    "APARTAMENTO": "apartamento", "PROLETARIO APARTAMENTO": "apartamento",
    "CASA": "casa", "PROLETARIO CASA": "casa",
    "TERRENO": "terreno",
    "SALA": "comercial", "LOJA": "comercial", "SOBRELOJA": "comercial", "LOJA SHOPPING": "comercial",
    "VAGA DE GARAGEM": "garagem",
}
# Plausible R$/m²; anything outside is a typing error or a sale of a fraction.
BOUNDS = {"apartamento": (800, 150_000), "casa": (500, 150_000), "terreno": (100, 60_000),
          "comercial": (500, 150_000), "garagem": (300, 60_000)}

# Below this, a street or size-band median is neither published nor used (see docs/market.md, backtest).
MIN_NARROW = 8

# 2. Asking-price medians by neighbourhood and type, published under CC BY 4.0.
ACB = "https://acorridadosbairros.com.br/rj/{}/"
ACB_NAME = "A Corrida dos Bairros (anúncios, CC BY 4.0)"
ACB_CITIES = {
    "rio-de-janeiro": "Rio de Janeiro", "niteroi": "Niterói", "sao-goncalo": "São Gonçalo",
    "nova-iguacu": "Nova Iguaçu", "duque-de-caxias": "Duque de Caxias", "belford-roxo": "Belford Roxo",
    "mesquita": "Mesquita", "marica": "Maricá",
}
ACB_KINDS = {"apartamento": "apartamento", "casa": "casa", "terreno": "terreno", "sala": "comercial"}
MONTHS = "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split()

# 3. FipeZap monthly report: apartments only, asking prices, no sample size. Kept as a second source.
FIPEZAP = "https://downloads.fipe.org.br/indices/fipezap/fipezap-{}-residencial-venda.pdf"
FIPEZAP_NAME = "Índice FipeZAP (anúncios)"


def download(client: Client, url: str, folder: Path) -> Path:
    path = folder / url.rsplit("/", 1)[-1]
    if not path.exists():
        if not client._allowed(url):
            raise Blocked(f"robots.txt disallows {url}")
        r = client.http.get(url, headers={"User-Agent": USER_AGENT}, timeout=300)
        r.raise_for_status()
        path.write_bytes(r.content)
    return path


def entry(city, neighbourhood, kind, ppm2, n, basis, source, ref, url, **extra) -> dict:
    e = {"city": city, "neighbourhood": neighbourhood, "kind": kind, "ppm2": round(ppm2),
         "n": n, "level": "bairro" if neighbourhood else "cidade", "basis": basis,
         "source": source, "ref": ref, "url": url, **extra}
    return {k: v for k, v in e.items() if v not in (None, "")}


def itbi_rows(paths: list[Path]):
    import openpyxl

    def decode(v):
        return re.sub(r"_x([0-9A-Fa-f]{4})_", lambda m: chr(int(m[1], 16)), v) if isinstance(v, str) else v

    for path in paths:
        rows = openpyxl.load_workbook(path, read_only=True).active.iter_rows(values_only=True)
        head = next(rows)
        for row in rows:
            yield dict(zip(head, map(decode, row)))


def hood_name(bairro: str) -> str:
    """Neighbourhood as published, from the ITBI file's spelling."""
    if market.key(bairro) == "freguesia ilha":
        return "Freguesia Ilha"
    return geo.canonical_bairro(market.key(bairro))


def itbi_sales(rows: list[dict]) -> list[tuple]:
    """(month number, neighbourhood, kind, R$/m², m², street key) of each usable transfer."""
    sales = []
    plots = collections.Counter()
    for r in rows:
        kind = ITBI_KINDS.get(r["ds_imovel_tipologia"])
        whole = re.fullmatch(r"0?100([,.]0*)?", str(r["parte_transferida"]).strip())
        if not kind or not whole or not r["bairro"] or not r["vl_declarado"] or not r["area"]:
            continue
        month = int(r["ano"]) * 12 + int(r["mes"]) - 1
        ppm2 = float(r["vl_declarado"]) / float(r["area"])
        plot = (r["logradouro"], r["numero"], r["area"])
        if kind == "terreno":
            plots[plot] += 1
        low, high = BOUNDS[kind]
        if low <= ppm2 <= high:
            sales.append((month, r["bairro"], kind, ppm2, float(r["area"]), streets.key(r["logradouro"] or ""), plot))
    # One plot sold many times is a building being sold off in fractions, not land.
    return [s[:6] for s in sales if not (s[2] == "terreno" and plots[s[6]] > 1)]


def recent(values: list[tuple], last: int, first: int, min_n: int) -> tuple[int, list[tuple]]:
    """Latest 12 months of a group, or all of it when that is fewer than `min_n` sales; and how many months."""
    sample = [v for v in values if v[0] > last - 12]
    if len(sample) >= min_n:
        return 12, sample
    return last - first + 1, values


def itbi_entries(sales: list[tuple], url: str) -> list[dict]:
    """Median R$/m² per neighbourhood and type over the latest 12 months (all months when that is too few)."""
    first, last = min(s[0] for s in sales), max(s[0] for s in sales)
    ref = f"{last // 12}-{last % 12 + 1:02d}"
    groups = collections.defaultdict(list)
    for s in sales:
        groups[s[1], s[2]].append(s)
    out = []
    for (bairro, kind), values in sorted(groups.items()):
        months, sample = recent(values, last, first, MIN_N)
        picked = [v[3] for v in sample]
        if len(picked) < MIN_N:
            continue
        p25, median, p75 = statistics.quantiles(picked, n=4)
        if kind == "terreno" and p75 > 4 * p25:  # too scattered to mean anything
            continue
        out.append(entry("Rio de Janeiro", hood_name(bairro), kind, median, len(picked), "transaction", ITBI_NAME, ref,
                         url, area=round(statistics.median(v[4] for v in sample)), months=months, p25=round(p25),
                         p75=round(p75)))
    return out


def itbi_narrow(sales: list[tuple], min_n: int = MIN_NARROW) -> dict:
    """Medians narrower than the neighbourhood, for flats and houses: by street, by size band, and by both.

    {neighbourhood key: {kind: {street key or "": {band number or "": [ppm2, n, median m², p25, p75]}}}}
    Street "" is the whole neighbourhood, band "" every size. Groups under `min_n` sales are left out.
    """
    first, last = min(s[0] for s in sales), max(s[0] for s in sales)
    groups = collections.defaultdict(list)
    for s in sales:
        _, bairro, kind, _, area, street = s
        if kind not in market.NARROW_KINDS:
            continue
        hood, band = market.key(hood_name(bairro)), str(market.band(area))
        for group in ((street, ""), (street, band), ("", band)):
            if group != ("", "") and (group[0] or group == ("", band)):
                groups[(hood, kind) + group].append(s)
    out: dict = {}
    for (hood, kind, street, band), values in sorted(groups.items()):
        _, sample = recent(values, last, first, min_n)
        if len(sample) >= min_n:
            p25, median, p75 = statistics.quantiles([v[3] for v in sample], n=4)
            stats = [round(median), len(sample), round(statistics.median(v[4] for v in sample)), round(p25), round(p75)]
            out.setdefault(hood, {}).setdefault(kind, {}).setdefault(street, {})[band] = stats
    return out


def write(path: Path, built: str, entries: list[dict], narrow: dict) -> None:
    """One entry per line, and one line per street, so that a monthly rebuild has a readable diff."""
    def dump(v):
        return json.dumps(v, ensure_ascii=False, separators=(",", ":"))

    lines = ",\n".join(json.dumps(e, ensure_ascii=False) for e in entries)
    hoods = ",\n".join(
        dump(hood) + ":{" + ",".join(
            dump(kind) + ":{\n" + ",\n".join(f"{dump(s)}:{dump(v)}" for s, v in by_street.items()) + "}"
            for kind, by_street in kinds.items()) + "}"
        for hood, kinds in narrow.items())
    path.write_text(f'{{"built": "{built}", "bands": {dump(list(market.BANDS))}, "entries": [\n{lines}\n],\n'
                    f'"narrow": {{\n{hoods}\n}}}}\n', encoding="utf-8")


# The aggregator's neighbourhood list includes addresses and other cities taken from badly filled ads.
_NOT_A_BAIRRO = re.compile(r"^(Rua|Avenida|Praça|Ladeira|Estrada|Praia d)| - ")


def median_area(bands: list[dict] | None) -> float | None:
    """Median m² of a sample known only as counts per area band."""
    if not bands:
        return None
    half, seen = sum(b["n"] for b in bands) / 2, 0
    for b in bands:
        if b["n"] and seen + b["n"] >= half:
            return b["min"] + (b["max"] - b["min"]) * (half - seen) / b["n"]
        seen += b["n"]
    return None


def acb_entries(city: str, slug: str, data: dict) -> list[dict]:
    month, year = data["coleta"].split("/")
    ref = f"{year}-{MONTHS.index(month) + 1:02d}"
    url = ACB.format(slug)
    out = []
    for segment, kind in ACB_KINDS.items():
        seg = data["segmentos"].get(segment) or {}
        groups = dict(seg.get("bairros") or {})
        # Houses and land come without a typical size per neighbourhood: use the city's.
        citywide = median_area(((seg.get("geral") or {}).get("faixas_area") or {}).get("venda"))
        if city != geo.RIO:
            groups[""] = seg.get("geral") or {}
        for bairro, g in groups.items():
            if bairro and (_NOT_A_BAIRRO.search(bairro) or geo.canonical_city(bairro) in geo._CIDADES.values()):
                continue
            v = g.get("venda") or {}
            if v.get("mediana") and v.get("n", 0) >= MIN_N:
                typical = ((g.get("tipico") or {}).get("venda") or {}).get("area_m2") or citywide
                out.append(entry(city, bairro, kind, v["mediana"], v["n"], "asking", ACB_NAME, ref, url,
                                 area=round(typical) if typical else None, p25=round(v["p25"]), p75=round(v["p75"])))
    return out


def fipezap_entries(report: str, yyyymm: str, url: str) -> list[dict]:
    ref = f"{yyyymm[:4]}-{yyyymm[4:]}"
    out = []
    for city, label in (("Rio de Janeiro", "Rio de Janeiro"), ("Niterói", "Niterói")):
        row = re.search(rf"^{label} RJ .* ([\d.]+)$", report, re.M)
        if row and city != geo.RIO:
            out.append(entry(city, "", "apartamento", float(row[1].replace(".", "")), None, "asking",
                             FIPEZAP_NAME, ref, url))
    page = report.split("\nRIO DE JANEIRO (RJ)\n", 1)[-1].split("a Fipe não divulga", 1)[0]
    for name, value in re.findall(r"([A-ZÀ-Ü][A-ZÀ-Ü ]+?) R\$ ([\d.]+) /m²", page):
        name = name.split("  ")[-1].removeprefix("Sem informação ").strip()
        out.append(entry("Rio de Janeiro", geo.canonical_bairro(name), "apartamento", float(value.replace(".", "")),
                         None, "asking", FIPEZAP_NAME, ref, url))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache", default="data/cache/market")
    ap.add_argument("--out", default=str(market.TABLE))
    ap.add_argument("--fipezap-month", help="YYYYMM; default: last month")
    args = ap.parse_args()
    folder = Path(args.cache)
    folder.mkdir(parents=True, exist_ok=True)
    client = Client(cache_dir=folder, max_age_hours=24)

    page = client.get(ITBI_PAGE)
    links = sorted(set(re.findall(r'href="([^"]*ITBI_TRANSACOES[^"]*\.xlsx)"', page)))
    links = [u for u in links if "2025_diante" in u]  # earlier years are too old to price today
    sales = itbi_sales(list(itbi_rows([download(client, u, folder) for u in links])))
    entries = itbi_entries(sales, ITBI_PAGE)

    for slug, city in ACB_CITIES.items():
        data = json.loads(client.get(ACB.format(slug) + "dados.json", encoding="utf-8"))
        entries += acb_entries(city, slug, data)

    import pdfplumber

    previous = datetime.date.today().replace(day=1) - datetime.timedelta(days=1)
    yyyymm = args.fipezap_month or previous.strftime("%Y%m")
    url = FIPEZAP.format(yyyymm)
    with pdfplumber.open(download(client, url, folder)) as pdf:
        report = "\n".join(p.extract_text() or "" for p in pdf.pages)
    entries += fipezap_entries(report, yyyymm, url)

    narrow = itbi_narrow(sales)
    write(Path(args.out), datetime.date.today().isoformat(), entries, narrow)
    print(len(entries), "entries", dict(collections.Counter((e["source"], e["kind"]) for e in entries)))


if __name__ == "__main__":
    main()
