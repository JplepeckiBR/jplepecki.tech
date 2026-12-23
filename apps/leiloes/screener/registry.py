"""Find every scraper in screener/scrapers.

A module offers `SOURCES: dict[str, Callable[[Client], tuple[list[Listing], int, str]]]`, that is
name -> scrape(client) -> (listings, lots read, warning). Older modules with NAME (or SITES) and scrape() are
adapted here. A module with neither is a helper and is skipped.
"""
import importlib
import pkgutil

from . import scrapers


def _adapt(call):
    def run(client):
        listings, total, *warning = call(client)
        return listings, total, warning[0] if warning else ""
    return run


def from_module(module) -> dict:
    found = getattr(module, "SOURCES", None)
    if found is None:
        scrape = getattr(module, "scrape", None)
        if not scrape:
            return {}
        if sites := getattr(module, "SITES", None):
            found = {name: (lambda c, n=name: scrape(c, n)) for name in sites}
        elif name := getattr(module, "NAME", ""):
            found = {name: scrape}
        else:
            return {}
    return {name: _adapt(call) for name, call in found.items()}


def discover(package=scrapers) -> tuple[dict, dict]:
    """({source: scrape}, {module that could not be loaded: why})."""
    sources, broken = {}, {}
    for info in sorted(pkgutil.iter_modules(package.__path__), key=lambda i: i.name):
        if info.name.startswith("_"):
            continue
        try:
            sources.update(from_module(importlib.import_module(f"{package.__name__}.{info.name}")))
        except Exception as e:  # one broken scraper must not stop the run
            broken[info.name] = f"{type(e).__name__}: {e}"
    return sources, broken
