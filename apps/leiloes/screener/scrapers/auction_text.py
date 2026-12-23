"""Small helpers shared by the auctioneer scrapers added after the Suporte ones."""
import re

from .. import fields

# Boundary descriptions in registry text often name the neighbouring owners.
_NEIGHBOURS = re.compile(r"confin|confront|divis[ao]|divid|limita|de quem de direito|pertencente", re.I)


def drop_neighbours(description: str) -> str:
    """Remove every sentence that describes a boundary, before anything is kept from the ad."""
    parts = fields._BREAK.split(" ".join((description or "").split()))
    return ". ".join(p.strip() for p in parts if p and p.strip() and not _NEIGHBOURS.search(p))


def split_labels(description: str) -> str:
    """"360,00m² Área construída: 398,00 m²": end the first statement, or its figure takes the next label."""
    return re.sub(r"(m²|m2)(\s*\([^)]{0,60}\))?\s+(?=[ÁáAa]rea\b[^.;:\d]{0,30}:)", r"\1\2; ", description or "")


def amount(s: str) -> float | None:
    m = re.search(r"R\$\s*([\d.]+(?:,\d{1,2})?)", s or "")
    return (float(m.group(1).replace(".", "").replace(",", ".")) or None) if m else None
