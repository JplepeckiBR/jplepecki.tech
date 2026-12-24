"""A photo does not vanish between two refreshes without a logged reason (docs/photos.md).

It asks nothing of any site and runs outside the photo stage, so a stage that fails or overruns costs no photo and
hides no loss.
"""
from collections import Counter
from pathlib import Path

from .dedupe import link
from .photos import STAGES, Checker, stage
from .scrapers import common

READING = 1  # raise it when a scraper stops taking photos that were wrong, or restore() brings them back


def _links(record: dict) -> set[str]:
    return {u for source in record.get("sources") or [] if (u := link(source.get("url", "")))}


class Guard:
    """Compares a run with what the last one published: its open records, and "photos" of its cobertura.json."""

    def __init__(self, before: list[dict], report: dict):
        self.before = {r["id"]: r for r in before if r.get("id")}
        # {source: READING when it last answered}: a source that was down when READING was raised still counts as old.
        self.readings = report.get("reading") or {}
        self.owned: dict[str, set[str]] = {}
        self.restored: list[str] = []

    def _obstacle(self, record: dict, old: dict) -> str:
        """Why the old photos may not be put back, or ""."""
        if any(self.readings.get(source.get("name"), 1) != READING for source in old.get("sources") or []):
            return "leitura nova"
        # Photos do not say which ad they came from: with one ad gone, they may be of the property it was split from.
        if not _links(old) or not _links(old) <= _links(record):
            return "anúncio trocado"
        return ""

    def _others(self, record: dict, url: str) -> bool:
        return bool(self.owned.get(url, set()) - {record["id"]})

    def restore(self, records: list[dict], past: list[dict]) -> None:
        """An ad read without photos keeps the ones it had. attach() then checks them like any other."""
        for r in (*records, *past):
            for url in r.get("photos") or []:
                self.owned.setdefault(url, set()).add(r["id"])
        for record in records:
            old = self.before.get(record["id"], {})
            if record.get("photos") or not old.get("photos") or self._obstacle(record, old):
                continue
            kept = [u for u in self._own(old) if not self._others(record, u)]
            if kept:
                record["photos"] = kept
                if doubtful := [u for u in old.get("photos_illustrative") or [] if u in kept]:
                    record["photos_illustrative"] = doubtful
                self.restored.append(record["id"])

    @staticmethod
    def _own(old: dict) -> list[str]:
        lent = old.get("photo_sources") or {}
        return [u for u in common.photos(old.get("photos") or []) if u not in lent and link(u)]

    def _reason(self, record: dict, old: dict, checker: Checker) -> str:
        if not old.get("photos"):
            return "posição"  # the aerial view went with the position
        lent = old.get("photo_sources") or {}
        if all(u in lent for u in old["photos"]):
            return "rua" if {"rua", "rua_proxima"} & set(lent.values()) else "emprestada"
        own = self._own(old)
        if not own:
            return "filtro"  # a rule of ours now refuses the file by its name
        verdicts = [checker.verdict(u) for u in own]
        if all(v in ("dead", "bad") for v in verdicts):
            return "link morto" if "dead" in verdicts else "imagem recusada"
        if why := self._obstacle(record, old):
            return why
        if all(self._others(record, u) for u, v in zip(own, verdicts) if v not in ("dead", "bad")):
            return "de outro imóvel"
        return "imagem recusada"  # it loads, but turned out to be a placeholder

    def finish(self, records: list[dict], folder: Path, pictures: dict, answered: set[str]) -> None:
        """Set photo as published and complete the report: photos restored, pictures lost, readings."""
        checker = Checker(None, Path(folder) / "verdicts.json", 0)
        lost = {}
        for record in records:
            now = record["photo"] = stage(record)
            old = self.before.get(record["id"])
            had = stage(old) if old else "nenhuma"
            if had != now and (now == "nenhuma" or (now == "aerea" and had != "nenhuma")):
                lost[record["id"]] = self._reason(record, old, checker)
        counts = Counter(r["photo"] for r in records)
        pictures["stages"] = {s: counts[s] for s in STAGES if counts[s]}
        have = {r["id"] for r in records if r.get("photos")}
        pictures["restored"] = [i for i in self.restored if i in have]
        pictures["lost"] = lost
        pictures["reading"] = self.readings | dict.fromkeys(sorted(answered), READING)
        print(f"photos: restored {pictures['restored']}, lost {lost}", flush=True)
