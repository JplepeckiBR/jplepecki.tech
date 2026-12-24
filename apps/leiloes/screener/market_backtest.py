"""Which reference price predicts a sale best? Run from apps/leiloes, with the ITBI file(s) of 2025 onwards:

    uv run --with openpyxl python -m screener.market_backtest data/cache/market/ITBI_*.xlsx

Each method is built only from sales before a 3-month test window and judged on the sales inside it.
The method was chosen on the earlier window; the later one is the figure to report. See docs/market.md.
"""
import collections
import statistics
import sys
from pathlib import Path

from . import market
from . import market_build as mb

HIGH = {market.key(n) for n in ("Leblon", "Ipanema", "Barra da Tijuca", "Lagoa", "Gávea", "São Conrado",
                                "Jardim Botânico", "Copacabana")}


def run(sales: list[tuple], end: int) -> None:
    """Test window: the three months up to `end`."""
    train = [s for s in sales if s[0] <= end - 3]
    test = [s for s in sales if end - 3 < s[0] <= end and s[2] in market.NARROW_KINDS]
    base = {(market.key(e["neighbourhood"]), e["kind"]): e for e in mb.itbi_entries(train, "")}
    narrow = mb.itbi_narrow(train)

    def groups_of(s):
        return narrow.get(market.key(mb.hood_name(s[1])), {}).get(s[2], {})

    def nb(s):
        return base[market.key(mb.hood_name(s[1])), s[2]]["ppm2"]

    def street(s, otherwise):
        v = groups_of(s).get(s[5], {}).get("") if s[5] else None
        return v[0] if v else otherwise(s)

    def size(s):
        v = groups_of(s).get("", {}).get(str(market.band(s[4])))
        return v[0] if v else nb(s)

    def shrunk(s, k=10):
        v = groups_of(s).get(s[5], {}).get("") if s[5] else None
        return (v[1] * v[0] + k * size(s)) / (v[1] + k) if v else size(s)

    def adopted(s):
        found = market.narrowest(groups_of(s), s[5], s[4])
        return found[1][0] if found else nb(s)

    methods = {
        "(a) bairro": nb,
        "(b) rua > bairro": lambda s: street(s, nb),
        "(c) faixa > bairro": size,
        "(d) rua > faixa > bairro": lambda s: street(s, size),
        "(d) mistura rua+faixa (k=10)": shrunk,
        "(e) rua+faixa > rua > faixa > bairro": adopted,
    }
    test = [s for s in test if (market.key(mb.hood_name(s[1])), s[2]) in base]
    cuts = {
        "todos": test,
        "apartamento": [s for s in test if s[2] == "apartamento"],
        "casa": [s for s in test if s[2] == "casa"],
        "bairros caros": [s for s in test if market.key(mb.hood_name(s[1])) in HIGH],
        ">150 m²": [s for s in test if s[4] > 150],
    }
    month = lambda m: f"{m // 12}-{m % 12 + 1:02d}"  # noqa: E731
    print(f"\nTest {month(end - 2)} to {month(end)}: median absolute error % / share within ±20% / "
          "median predicted÷paid")
    print(" " * 38 + "".join(f"{f'{c} ({len(v)})':>24}" for c, v in cuts.items()))
    for name, predict in methods.items():
        row = []
        for sample in cuts.values():
            ratio = [predict(s) / s[3] for s in sample]
            err = [abs(r - 1) for r in ratio]
            row.append(f"{100 * statistics.median(err):.1f} / {100 * sum(e <= .2 for e in err) / len(err):.1f} / "
                       f"{statistics.median(ratio):.2f}")
        print(f"{name:38}" + "".join(f"{v:>24}" for v in row))

    # Does the spread of the group, or its size, say anything about the error of the adopted method?
    quart = collections.defaultdict(list)
    groups = collections.defaultdict(list)
    for s in train:
        if s[2] in market.NARROW_KINDS and s[0] > end - 15:
            hood, b = market.key(mb.hood_name(s[1])), str(market.band(s[4]))
            for g in ((s[5], b), (s[5], ""), ("", b), ("", "")):
                groups[hood, s[2], *g].append(s[3])
    for s in test:
        hood, b = market.key(mb.hood_name(s[1])), str(market.band(s[4]))
        order = ([(s[5], b), (s[5], "")] if s[5] else []) + [("", b), ("", "")]
        values = next((v for g in order if len(v := groups.get((hood, s[2], *g), [])) >= mb.MIN_NARROW), None)
        if values:
            p25, median, p75 = statistics.quantiles(values, n=4)
            quart[(p75 - p25) / median].append((abs(median / s[3] - 1), len(values)))
    flat = sorted((spread, e, n) for spread, v in quart.items() for e, n in v)
    size4 = len(flat) // 4
    print("error by quarter of (p75-p25)/median:", "  ".join(
        f"spread {flat[i * size4][0]:.2f}+: {100 * statistics.median(x[1] for x in flat[i * size4:(i + 1) * size4]):.1f}%"
        for i in range(4)))
    print("error by number of sales:", "  ".join(
        f"{lo}+: {100 * statistics.median(x[1] for x in flat if lo <= x[2] < hi):.1f}%"
        for lo, hi in ((8, 15), (15, 30), (30, 100), (100, 10**9))))


def main() -> None:
    sales = mb.itbi_sales(list(mb.itbi_rows([Path(p) for p in sys.argv[1:]])))
    last = max(s[0] for s in sales)
    for end in (last - 3, last):
        run(sales, end)


if __name__ == "__main__":
    main()
