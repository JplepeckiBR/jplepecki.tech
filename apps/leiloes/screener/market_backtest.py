"""Which reference price predicts a sale best? Run from apps/leiloes, with the ITBI file(s) of 2025 onwards:

    uv run --with openpyxl python -m screener.market_backtest data/cache/market/ITBI_*.xlsx

Each method is built only from sales before a 3-month test window and judged on the sales inside it. Choices are
made on the earlier window, on the cuts (c) and (d); the later window is the figure to report. See docs/market.md.

Cuts of the test sales: (a) all; (b) buildings with 5 sales or more, mostly new developments sold unit after unit;
(c) the other buildings; (d) all, with every building that has a test sale removed from the training data.
(c) and (d) are the ones that resemble an auctioned resale.
"""
import collections
import statistics
import sys
from pathlib import Path

from . import market, streets
from . import market_build as mb

HIGH = {market.key(n) for n in ("Leblon", "Ipanema", "Barra da Tijuca", "Lagoa", "Gávea", "São Conrado",
                                "Jardim Botânico", "Copacabana")}
BUSY = 5


def group_key(s: tuple) -> tuple:
    return market.key(mb.hood_name(s[1])), s[2]


def predictors(train: list[tuple], cap: int | None, min_buildings: int) -> dict:
    """{method name: sale -> predicted R$/m², or None without a neighbourhood figure}."""
    base = {(market.key(e["neighbourhood"]), e["kind"]): e["ppm2"] for e in mb.itbi_entries(train, "", cap)}
    narrow = mb.itbi_narrow(train, cap=cap, min_buildings=min_buildings)
    buildings = mb.itbi_buildings(train)

    def method(street: bool, building: bool):
        def predict(s):
            hood, kind = group_key(s)
            if (hood, kind) not in base:
                return None
            if building and kind in market.STREET_KINDS:
                own = market.own_building(buildings, hood, s[5], streets.door(s[6]), base[hood, kind])
                if own:
                    return own[0]
            found = market.narrowest(narrow.get(hood, {}).get(kind, {}), s[5] if street else "", s[4])
            return found[1][0] if found else base[hood, kind]
        return predict

    return {
        "bairro": lambda s: base.get(group_key(s)),
        "faixa > bairro": method(False, False),
        "rua > faixa > bairro": method(True, False),
        "prédio > rua > faixa > bairro": method(True, True),
    }


VARIANTS = (  # name, method, cap, street numbers a street needs
    ("bairro, sem limite", "bairro", None, 1),
    ("rua, sem limite", "rua > faixa > bairro", None, 1),
    ("bairro", "bairro", 3, 3),
    ("faixa", "faixa > bairro", 3, 3),
    ("rua, limite 1", "rua > faixa > bairro", 1, 3),
    ("rua, limite 3", "rua > faixa > bairro", 3, 3),
    ("rua, limite 5", "rua > faixa > bairro", 5, 3),
    ("rua, limite 10", "rua > faixa > bairro", 10, 3),
    ("rua, limite 3, 4 números", "rua > faixa > bairro", 3, 4),
    ("prédio, rua, limite 3 (adotado)", "prédio > rua > faixa > bairro", 3, 3),
)


def run(sales: list[tuple], end: int) -> None:
    """Test window: the three months up to `end`."""
    train = [s for s in sales if s[0] <= end - 3]
    test = [s for s in sales if end - 3 < s[0] <= end and s[2] in market.NARROW_KINDS]
    built = collections.Counter(mb.building(s) for s in sales if s[0] <= end and s[2] in market.NARROW_KINDS)
    tested = {mb.building(s) for s in test}
    unseen = [s for s in train if mb.building(s) not in tested]
    known = {(market.key(e["neighbourhood"]), e["kind"]) for e in mb.itbi_entries(unseen, "")}
    test = [s for s in test if group_key(s) in known]

    errors: dict = {}
    fitted: dict = {}
    for name, method, cap, numbers in VARIANTS:
        if (cap, numbers) not in fitted:
            fitted[cap, numbers] = [predictors(t, cap, numbers) for t in (train, unseen)]
        seen, blind = ([(s, p[method](s) / s[3] - 1) for s in test] for p in fitted[cap, numbers])
        errors[name] = {"a": seen, "b": [x for x in seen if built[mb.building(x[0])] >= BUSY],
                        "c": [x for x in seen if built[mb.building(x[0])] < BUSY], "d": blind}

    month = lambda m: f"{m // 12}-{m % 12 + 1:02d}"  # noqa: E731
    print(f"\nTest {month(end - 2)} to {month(end)}: median absolute error % / share within ±20%")
    cuts = {
        "todos": lambda s: True,
        "bairros caros": lambda s: group_key(s)[0] in HIGH,
        "apartamento": lambda s: s[2] == "apartamento",
        "casa": lambda s: s[2] == "casa",
    }
    for title, keep in cuts.items():
        first = errors[VARIANTS[0][0]]
        print(f"\n{title:34}" + "".join(f"{f'({c}) n={sum(keep(s) for s, _ in first[c])}':>18}" for c in "abcd"))
        for name, by_cut in errors.items():
            row = []
            for c in "abcd":
                e = [abs(r) for s, r in by_cut[c] if keep(s)]
                row.append(f"{100 * statistics.median(e):.1f} / {100 * sum(x <= .2 for x in e) / len(e):.1f}")
            print(f"{name:34}" + "".join(f"{v:>18}" for v in row))

    # Does the spread of the group say anything about the error? Cut (c), street or size-band groups.
    narrow = mb.itbi_narrow(train)
    pairs = []
    for s in test:
        hood, kind = group_key(s)
        if built[mb.building(s)] < BUSY and (found := market.narrowest(
                narrow.get(hood, {}).get(kind, {}), s[5] if kind in market.STREET_KINDS else "", s[4])):
            ppm2, _, _, p25, p75, *_ = found[1]
            pairs.append(((p75 - p25) / ppm2, abs(ppm2 / s[3] - 1)))
    pairs.sort()
    size = len(pairs) // 4
    print("(c) error by quarter of (p75-p25)/median:", "  ".join(
        f"spread {pairs[i * size][0]:.2f}+: {100 * statistics.median(e for _, e in pairs[i * size:(i + 1) * size]):.1f}%"
        for i in range(4)))


def main() -> None:
    sales = mb.itbi_sales(list(mb.itbi_rows([Path(p) for p in sys.argv[1:]])))
    last = max(s[0] for s in sales)
    for end in (last - 3, last):
        run(sales, end)


if __name__ == "__main__":
    main()
