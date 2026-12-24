"""How far off is the reference price? Run from apps/leiloes, with the ITBI file(s) of 2025 onwards:

    uv run --with openpyxl --with numpy python -m screener.market_backtest data/cache/market/ITBI_*.xlsx [--listings leiloes.json ...]

The model is fitted only on sales before a 3-month window and judged on the sales inside it. Choices were made on the
earlier window; the later one is the figure to report. The results are in docs/market-value.md.

Cuts: (a) every sale; (c) sales in buildings with fewer than 5 sales, the ones most like an auctioned resale;
(d) every sale, with its building removed from the training data, as if it had never sold.

--listings compares, with the listings' own appraisals, what the estimate says of the same property.
"""
import argparse
import collections
import json
import statistics
from pathlib import Path

from . import market, market_model
from . import market_build as mb

HOODS = ("leblon", "ipanema", "lagoa", "gavea", "jardim botanico", "sao conrado", "joa", "copacabana", "leme", "urca",
         "botafogo", "flamengo", "barra da tijuca", "itanhanga", "recreio dos bandeirantes")
BUSY = 5


def line(name: str, errors: list[float]) -> str:
    e = sorted(errors)
    if len(e) < 10:
        return f"{name:34} n={len(e):5}  (poucas)"
    return (f"{name:34} n={len(e):5}  mediana {100 * statistics.median(e):5.1f}%  p80 {100 * e[int(0.8 * len(e))]:5.1f}%"
            f"  até 20% {100 * sum(x <= 0.2 for x in e) / len(e):5.1f}%")


def run(sales: list[tuple], end: int) -> None:
    """Test window: the three months up to `end`."""
    train = [s for s in sales if s[0] <= end - 3]
    test = [s for s in sales if end - 3 < s[0] <= end and s[5] and s[6]]
    sold = collections.Counter(market_model.place(s) for s in sales if s[0] <= end)
    tested = {market_model.place(s) for s in test}
    medians = collections.defaultdict(list)
    for s in train:
        medians[s[1], s[2]].append(s[3])
    fitted = {"visto": market_model.published(market_model.fit(train)),
              "nunca visto": market_model.published(market_model.fit([s for s in train if market_model.place(s) not in tested]))}

    cuts = {"(a) todas": ("visto", lambda s: True), "(c) prédios com < 5 vendas": ("visto", lambda s: sold[market_model.place(s)] < BUSY),
            "(d) prédio nunca visto": ("nunca visto", lambda s: True)}
    who = {"todos os bairros": lambda s: True, "15 bairros alto padrão": lambda s: s[1] in HOODS,
           "apartamentos": lambda s: s[2] == "apartamento", "casas": lambda s: s[2] == "casa"}
    predicted = {name: [(s, market.model_price(m, s[1], s[2], s[4], s[5], s[6])) for s in test] for name, m in fitted.items()}
    print(f"\n######## Vendas de {(end - 2) // 12}-{(end - 2) % 12 + 1:02d} a {end // 12}-{end % 12 + 1:02d}")
    for title, keep in who.items():
        print(f"\n== {title}")
        for cut, (which, inside) in cuts.items():
            chosen = [(s, p) for s, p in predicted[which] if p and keep(s) and inside(s)]
            print(line(f"{cut}: modelo", [abs(p["ppm2"] / s[3] - 1) for s, p in chosen]))
            print(line(f"{cut}: mediana do bairro", [abs(statistics.median(medians[s[1], s[2]]) / s[3] - 1) for s, _ in chosen]))

    print("\n== por classe de confiança (prédio visto; as demais com o prédio nunca visto)")
    classes = collections.defaultdict(list)
    for which, pairs in predicted.items():
        for s, p in pairs:
            if p and bool(p["n_building"]) == (which == "visto"):
                classes[market.error_class(s[2], p)].append(abs(p["ppm2"] / s[3] - 1))
    for name, errors in sorted(classes.items()):
        print(line(f"{name} (usado {market.ERRORS[name][0]}/{market.ERRORS[name][1]})", errors))

    # Does the error published for a listing hold? The neighbourhoods' own come from the window before this one.
    for which, seen in (("visto", True), ("nunca visto", False)):
        own = market_model.hood_errors(market_model.tested(sales, end - 3, seen))
        promised = []
        for s, p in predicted[which]:
            if p and bool(p["n_building"]) == seen:
                f = own.get((s[2], s[1]), 1)
                promised.append((market._error({}, {}, s[2], {**p, "f": f})[0], abs(p["ppm2"] / s[3] - 1)))
        promised.sort()
        print(f"\n== erro prometido e erro medido, em cinco partes iguais: prédio {which}")
        size = len(promised) // 5
        for i in range(5):
            part = promised[i * size:(i + 1) * size]
            print(line(f"prometido {statistics.mean(x for x, _ in part):.0f}%", [e for _, e in part]))

    print("\n== por bairro e tipo: mediana / p80 do erro, em %")
    print("| Bairro | Tipo | Vendas testadas | Só a mediana do bairro | Modelo | Modelo, prédio nunca visto |\n|---|---|--:|--:|--:|--:|")
    for hood in HOODS:
        for kind in market.MODEL_KINDS:
            def both(which, price):
                e = sorted(abs(price(s, p) / s[3] - 1) for s, p in predicted[which] if p and s[1] == hood and s[2] == kind)
                return len(e), f"{100 * statistics.median(e):.0f} / {100 * e[int(0.8 * len(e))]:.0f}" if len(e) >= 10 else "–"
            n, seen = both("visto", lambda s, p: p["ppm2"])
            if n:
                print(f"| {hood} | {kind} | {n} | {both('visto', lambda s, p: statistics.median(medians[s[1], s[2]]))[1]} | {seen} "
                      f"| {both('nunca visto', lambda s, p: p['ppm2'])[1]} |")


def appraisals(paths: list[str]) -> None:
    """The figure the page starts from against the seller's or court's appraisal of the same property."""
    rows = {}
    for path in paths:
        for r in json.loads(Path(path).read_text(encoding="utf-8"))["listings"]:
            rows[r["id"]] = r
    records = [r for r in rows.values() if r.get("appraisal") and (r.get("share") or 100) == 100]
    market.attach(records)
    by = collections.defaultdict(list)
    for r in records:
        m = r.get("market")
        area = (r.get("area_land") if r["kind"] == "terreno" else None) or r.get("area_private") or r.get("area_total")
        if not m or not area:
            continue
        value = m["ppm2"] * area * (0.9 if m["basis"] == "asking" else 1)
        seller = "Caixa" if "caixa" in (r.get("seller") or "").lower() else "outros"
        for group in {(r["city"], r["kind"], seller), *([("15 bairros", r["kind"], seller)] if market.key(m.get("hood") or r.get("neighbourhood", "")) in HOODS and r["city"] == "Rio de Janeiro" else [])}:
            by[group].append(value / r["appraisal"])
    print("\n######## Contra as avaliações dos anúncios")
    for group, ratios in sorted(by.items()):
        if len(ratios) >= 10:
            print(line(", ".join(group), [abs(x - 1) for x in ratios]), f" valor/avaliação {statistics.median(ratios):.2f}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--listings", nargs="*", default=[])
    args = ap.parse_args()
    sales = mb.model_sales(list(mb.itbi_rows([Path(p) for p in args.files])))
    last = max(s[0] for s in sales)
    for end in (last - 3, last):
        run(sales, end)
    if args.listings:
        appraisals(args.listings)


if __name__ == "__main__":
    main()
