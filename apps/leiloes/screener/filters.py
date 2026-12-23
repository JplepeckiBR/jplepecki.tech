from dataclasses import dataclass
from datetime import date

from .models import Listing
from .text import NEIGHBOURHOODS


@dataclass
class Criteria:
    neighbourhoods: tuple = NEIGHBOURHOODS
    kinds: tuple = ("apartamento", "casa")
    city: str = "Rio de Janeiro"
    min_price: float = 0
    max_price: float = float("inf")


def is_open(x: Listing, today: date) -> bool:
    last = x.date_2 or x.date_1
    return not last or last[:10] >= today.isoformat()


def is_candidate(x: Listing, c: Criteria, today: date) -> bool:
    """Everything except price."""
    return (x.city in (c.city, "") and x.neighbourhood in c.neighbourhoods and x.kind in c.kinds
            and x.occupancy != "ocupado" and is_open(x, today))


def in_price_range(x: Listing, c: Criteria) -> bool:
    """Lenient on purpose: appraisal or first-round price in range is enough."""
    values = [v for v in (x.appraisal, x.price_1) if v] or [v for v in (x.price_2,) if v]
    return any(c.min_price <= v <= c.max_price for v in values)


def has_price(x: Listing) -> bool:
    return bool(x.appraisal or x.price_1 or x.price_2)
