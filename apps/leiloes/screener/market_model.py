"""Price model of the city of Rio's registered flat and house sales (ITBI). Needs numpy; used only by market_build
and market_backtest. The daily run reads the published effects with market.model_price.

log(R$/m²) = type + neighbourhood + size + street + stretch of the street + building + month.

Every effect is shrunk towards zero by how few sales it has (a building with 3 sales moves the price less than one
with 30), so there is no jump between "building", "street" and "neighbourhood" figures. Sales far from their
prediction weigh less, because the registry holds transfers well under the market. See docs/market-value.md.
"""
import collections

import numpy as np

from . import market

# "This many sales of doubt" of each effect: with n sales it keeps n / (n + this) of what they say.
SHRINK = {"hood": 1, "kind_band": 5, "band": 12, "street": 2, "stretch": 2, "building": 1.5}
SLOPE_SHRINK = 20
# A sale this far from its prediction (in log) starts to weigh less.
ROBUST = 0.25
ROUNDS = 60
# Streets, stretches and buildings with fewer sales are not used, so that no single sale is ever published.
MIN_SALES = 3


def groups(s: tuple) -> dict:
    """Name of each group a sale (as in market_build.itbi_sales) belongs to; None where it has none."""
    _, bairro, kind, _, area, street, number = s
    hood = kind, bairro
    band = market.band(area)
    return {
        "hood": hood, "kind_band": (kind, band), "band": (*hood, band),
        "street": (*hood, street) if street else None,
        "stretch": (*hood, street, market.stretch(number)) if street and number else None,
        "building": (*hood, street, number) if street and number else None,
    }


def fit(sales: list[tuple]) -> dict:
    """Effects by group, fitted by going round the groups until they settle. Prices are at the last month's level."""
    end = max(s[0] for s in sales)
    y = np.log([s[3] for s in sales])
    size = np.log(np.clip([s[4] for s in sales], *market.SIZE_RANGE) / market.SIZE_ORIGIN)
    years = (np.array([s[0] for s in sales]) - end) / 12
    named = [groups(s) for s in sales]
    counts = {g: collections.Counter(x[g] for x in named if x[g] is not None) for g in SHRINK}
    index, codes = {}, {}
    for g in SHRINK:
        floor = MIN_SALES if g in ("street", "stretch", "building") else 1
        index[g] = {name: i + 1 for i, name in enumerate(k for k, n in counts[g].items() if n >= floor)}
        codes[g] = np.array([index[g].get(x[g], 0) for x in named])  # 0: no effect

    kinds = sorted({s[2] for s in sales})
    kind = np.array([kinds.index(s[2]) for s in sales])
    level = np.array([np.median(y[kind == i]) for i in range(len(kinds))])
    effect = {g: np.zeros(len(index[g]) + 1) for g in SHRINK}
    hood = codes["hood"]
    kind_of_hood = np.zeros(len(index["hood"]) + 1, int)
    kind_of_hood[hood] = kind
    slope = np.zeros(len(index["hood"]) + 1)
    trend = 0.0
    for _ in range(ROUNDS):
        r = y - level[kind] - sum(effect[g][codes[g]] for g in SHRINK) - slope[hood] * size - trend * years
        w = np.minimum(1, ROBUST / np.maximum(np.abs(r), 1e-9))
        for g in SHRINK:
            c = codes[g]
            r = r + effect[g][c]
            effect[g] = np.bincount(c, w * r, len(effect[g])) / (np.bincount(c, w, len(effect[g])) + SHRINK[g])
            effect[g][0] = 0
            r = r - effect[g][c]
        r = r + slope[hood] * size
        common = np.array([np.sum((w * r * size)[kind == i]) / np.sum((w * size * size)[kind == i])
                           for i in range(len(kinds))])
        slope = ((np.bincount(hood, w * r * size, len(slope)) + SLOPE_SHRINK * common[kind_of_hood])
                 / (np.bincount(hood, w * size * size, len(slope)) + SLOPE_SHRINK))
        r = r - slope[hood] * size + trend * years
        if np.any(years):
            trend = float(np.sum(w * r * years) / np.sum(w * years * years))

    left = np.abs(y - level[kind] - sum(effect[g][codes[g]] for g in SHRINK) - slope[hood] * size - trend * years)
    return {
        "level": {k: float(level[i]) for i, k in enumerate(kinds)}, "trend": trend,
        "effect": {g: {name: float(effect[g][i]) for name, i in index[g].items()} for g in SHRINK},
        "slope": {name: float(slope[i]) for name, i in index["hood"].items()},
        "count": counts,
        # What the model leaves unexplained, by neighbourhood: where it is large, the prices make no single market.
        "spread": {name: float(np.median(left[hood == i])) for name, i in index["hood"].items()},
        "size": {name: float(np.median(np.exp(size[hood == i]))) * market.SIZE_ORIGIN for name, i in index["hood"].items()},
    }


def published(model: dict, min_hood: int = 5) -> dict:
    """The effects as data/market.json holds them; see market.model_price for how they are read."""
    r3 = lambda v: round(v, 3)  # noqa: E731
    eff, count = model["effect"], model["count"]
    out: dict = {
        "level": {k: round(v, 4) for k, v in model["level"].items()},
        "hoods": {},
    }
    for (kind, hood), n in sorted(count["hood"].items()):
        if n < min_hood:
            continue
        name = kind, hood
        bands = [r3(eff["kind_band"].get((kind, b), 0) + eff["band"].get((kind, hood, b), 0))
                 for b in range(len(market.BANDS) + 1)]
        out["hoods"].setdefault(hood, {})[kind] = {
            "e": r3(eff["hood"][name]), "slope": r3(model["slope"][name]), "bands": bands, "n": n,
            "area": round(model["size"][name]), "spread": r3(model["spread"][name]), "streets": {}}
    for (kind, hood, street), e in sorted(eff["street"].items()):
        if kind in out["hoods"].get(hood, {}):
            out["hoods"][hood][kind]["streets"][street] = [r3(e), count["street"][kind, hood, street], {}, {}]
    for g, place in (("stretch", 2), ("building", 3)):
        for (kind, hood, street, part), e in sorted(eff[g].items()):
            v = out["hoods"].get(hood, {}).get(kind, {}).get("streets", {}).get(street)
            if v:
                v[place][str(part)] = r3(e) if g == "stretch" else [r3(e), count[g][kind, hood, street, part]]
    # Where a street has sales too few to publish: that they exist, and nothing about them.
    for (kind, hood, street, part) in sorted(count["stretch"]):
        v = out["hoods"].get(hood, {}).get(kind, {}).get("streets", {}).get(street)
        if v:
            v[2].setdefault(str(part), None)
    return out


def place(s: tuple) -> tuple:
    """The building of a sale; one without a street number is a building of its own."""
    return (s[1], s[5], s[6]) if s[5] and s[6] else (id(s),)


def tested(sales: list[tuple], end: int, seen: bool) -> list[tuple]:
    """(sale, price of the model) for the three months up to `end`, by a model that saw none of them.

    seen=True: only sales in buildings that had sold before. seen=False: every sale, as if its building never had.
    """
    test = [s for s in sales if end - 3 < s[0] <= end and s[5] and s[6]]
    hidden = set() if seen else {place(s) for s in test}
    model = published(fit([s for s in sales if s[0] <= end - 3 and place(s) not in hidden]))
    pairs = [(s, market.model_price(model, s[1], s[2], s[4], s[5], s[6])) for s in test]
    return [(s, p) for s, p in pairs if p and bool(p["n_building"]) == seen]


# A neighbourhood's own error counts as much as the general one from this many test sales on.
ERROR_SHRINK = 30


def hood_errors(pairs: list[tuple]) -> dict:
    """{(kind, neighbourhood): how many times the usual error of its class the model makes there}."""
    ratios = collections.defaultdict(list)
    for s, p in pairs:
        usual = market.ERRORS[market.error_class(s[2], p)][0] / 100
        ratios[s[2], s[1]].append(abs(p["ppm2"] / s[3] - 1) / usual)
    return {name: round((len(r) * float(np.median(r)) + ERROR_SHRINK) / (len(r) + ERROR_SHRINK), 2)
            for name, r in ratios.items()}


def build(sales: list[tuple]) -> dict:
    """What goes in data/market.json: the effects from every sale, and each neighbourhood's error over the last six months."""
    out = published(fit(sales))
    last = max(s[0] for s in sales)
    for field, seen in (("f", False), ("f_building", True)):
        for (kind, hood), f in hood_errors(tested(sales, last - 3, seen) + tested(sales, last, seen)).items():
            if kind in out["hoods"].get(hood, {}):
                out["hoods"][hood][kind][field] = f
    return out
