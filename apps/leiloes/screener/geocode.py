"""Coordinates for a listing's address, from open data (docs/photos.md).

The IBGE's address register of the 2022 census (CNEFE) is downloaded once, reduced to a local index and matched by
street and number, so a normal run asks nobody anything. An address it lacks goes to the city of Rio's own map of door
numbers, many addresses to a question, and the rest to the documented Nominatim API, one request a second at most.
Every answer is kept.

Every position says how good it is: "numero" (that door), "proximo" (a door at most NEAR numbers away), "rua" (a short
street), "bairro" (the middle of the neighbourhood, never good enough for a picture). A street name that exists in
several places gives nothing unless the CEP or the neighbourhood settles which one it is.
"""
import csv
import difflib
import hashlib
import io
import json
import math
import os
import re
import sqlite3
import statistics
import time
import zipfile
from pathlib import Path
from urllib.parse import urlencode

import httpx

from . import streets, text
from .http import USER_AGENT, Blocked

CNEFE = ("https://ftp.ibge.gov.br/Cadastro_Nacional_de_Enderecos_para_Fins_Estatisticos/Censo_Demografico_2022/"
         "Arquivos_CNEFE/CSV/UF/33_RJ.zip")
NOMINATIM = "https://nominatim.openstreetmap.org/search"
RIO_MAP = "https://pgeo3.rio.rj.gov.br/arcgis/rest/services/CadLog/{}/FeatureServer/0/query"
RIO = "Rio de Janeiro"
VERSION = 1  # bump when the index changes, here and in the cache key of leiloes-refresh.yml
INDEX = f"cnefe-rj-v{VERSION}.sqlite"
CONFLICT = "conflito"  # a source contradicts itself or the other: not "unknown", but a reason to give no position
PRECISE = ("numero", "proximo", "rua")  # good enough for an aerial view
NEAR = 30  # doors are numbered roughly by the metre
GAP = 100  # the same, for a number between two known doors that are close to each other
COMPACT = 150  # metres: one door's points further apart than this are two places
AROUND = 2500  # metres from the middle of a neighbourhood that still count as beside it
BESIDE = 300  # an answer further than this from the doors of the stated CEP or neighbourhood is another place
SHORT_STREET = 250  # metres from the middle to nearly every door
RETRY_DAYS = 30  # before asking again about an address nobody knew
DOUBTFUL = Path(__file__).parents[1] / "data" / "posicoes-em-duvida.json"
RULES = 1  # bump when the rules for the kept answers change, so that they are asked again
RIO_RULES = 3  # the same, for addresses in the city of Rio
STREETS_DAYS = 90  # how long the city's list of streets is kept
SECONDS = 1500  # env LEILOES_GEO_SECONDS
FIRST_SECONDS = 3600  # when the register still has to be downloaded

# The register names towns by code (IBGE).
MUNICIPIOS = {
    "3300100": "Angra dos Reis", "3300159": "Aperibé", "3300209": "Araruama", "3300225": "Areal",
    "3300233": "Armação dos Búzios", "3300258": "Arraial do Cabo", "3300308": "Barra do Piraí",
    "3300407": "Barra Mansa", "3300456": "Belford Roxo", "3300506": "Bom Jardim",
    "3300605": "Bom Jesus do Itabapoana", "3300704": "Cabo Frio", "3300803": "Cachoeiras de Macacu",
    "3300902": "Cambuci", "3300936": "Carapebus", "3300951": "Comendador Levy Gasparian",
    "3301009": "Campos dos Goytacazes", "3301108": "Cantagalo", "3301157": "Cardoso Moreira", "3301207": "Carmo",
    "3301306": "Casimiro de Abreu", "3301405": "Conceição de Macabu", "3301504": "Cordeiro",
    "3301603": "Duas Barras", "3301702": "Duque de Caxias", "3301801": "Engenheiro Paulo de Frontin",
    "3301850": "Guapimirim", "3301876": "Iguaba Grande", "3301900": "Itaboraí", "3302007": "Itaguaí",
    "3302056": "Italva", "3302106": "Itaocara", "3302205": "Itaperuna", "3302254": "Itatiaia", "3302270": "Japeri",
    "3302304": "Laje do Muriaé", "3302403": "Macaé", "3302452": "Macuco", "3302502": "Magé",
    "3302601": "Mangaratiba", "3302700": "Maricá", "3302809": "Mendes", "3302858": "Mesquita",
    "3302908": "Miguel Pereira", "3303005": "Miracema", "3303104": "Natividade", "3303203": "Nilópolis",
    "3303302": "Niterói", "3303401": "Nova Friburgo", "3303500": "Nova Iguaçu", "3303609": "Paracambi",
    "3303708": "Paraíba do Sul", "3303807": "Paraty", "3303856": "Paty do Alferes", "3303906": "Petrópolis",
    "3303955": "Pinheiral", "3304003": "Piraí", "3304102": "Porciúncula", "3304110": "Porto Real",
    "3304128": "Quatis", "3304144": "Queimados", "3304151": "Quissamã", "3304201": "Resende",
    "3304300": "Rio Bonito", "3304409": "Rio Claro", "3304508": "Rio das Flores", "3304524": "Rio das Ostras",
    "3304557": "Rio de Janeiro", "3304607": "Santa Maria Madalena", "3304706": "Santo Antônio de Pádua",
    "3304755": "São Francisco de Itabapoana", "3304805": "São Fidélis", "3304904": "São Gonçalo",
    "3305000": "São João da Barra", "3305109": "São João de Meriti", "3305133": "São José de Ubá",
    "3305158": "São José do Vale do Rio Preto", "3305208": "São Pedro da Aldeia",
    "3305307": "São Sebastião do Alto", "3305406": "Sapucaia", "3305505": "Saquarema", "3305554": "Seropédica",
    "3305604": "Silva Jardim", "3305703": "Sumidouro", "3305752": "Tanguá", "3305802": "Teresópolis",
    "3305901": "Trajano de Moraes", "3306008": "Três Rios", "3306107": "Valença", "3306156": "Varre-Sai",
    "3306206": "Vassouras", "3306305": "Volta Redonda",
}


def metres(a: tuple[float, float], b: tuple[float, float]) -> float:
    dy = (a[0] - b[0]) * 111_320
    return math.hypot(dy, (a[1] - b[1]) * 111_320 * math.cos(math.radians(a[0])))


# ---------------------------------------------------------------- the index

def build(rows, path: Path) -> int:
    """Index an open CNEFE CSV (an iterator of rows, header first). Returns the number of doors kept."""
    header = next(rows)
    at = {name: i for i, name in enumerate(header)}
    town, cep, place, kind, title, name, door, lat, lon, level = (at[c] for c in (
        "COD_MUNICIPIO", "CEP", "DSC_LOCALIDADE", "NOM_TIPO_SEGLOGR", "NOM_TITULO_SEGLOGR", "NOM_SEGLOGR",
        "NUM_ENDERECO", "LATITUDE", "LONGITUDE", "NV_GEO_COORD"))
    keys: dict[tuple, str] = {}
    doors: dict[tuple, list] = {}
    for r in rows:
        if r[level] not in "1234" or not r[lat]:  # 5 and 6 are the middle of a district
            continue
        spelled = (r[kind], r[title], r[name])
        street = keys.get(spelled)
        if street is None:
            street = keys[spelled] = streets.key(" ".join(spelled))
        if not street:
            continue
        n = int(r[door]) if r[door].isdigit() and r[level] in "123" else 0
        y, x = float(r[lat]), float(r[lon])
        # Flats of one building are averaged; the same number further than about 100 m away stays another spot.
        spot = doors.setdefault((r[town], street, n, r[place], r[cep], round(y * 1000), round(x * 1000)), [0, 0.0, 0.0])
        spot[0] += 1
        spot[1] += y
        spot[2] += x
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.unlink(missing_ok=True)
    db = sqlite3.connect(temp)
    db.execute("CREATE TABLE street (id INTEGER PRIMARY KEY, city TEXT, name TEXT)")
    db.execute("CREATE TABLE place (id INTEGER PRIMARY KEY, city TEXT, name TEXT, lat REAL, lon REAL)")
    db.execute("CREATE TABLE door (street INTEGER, number INTEGER, place INTEGER, cep TEXT, lat REAL, lon REAL)")
    ids: dict[tuple, int] = {}
    places: dict[tuple, list] = {}
    names: dict[str, str] = {}
    out = []
    for (code, street, n, spelled, post, *_), (count, y, x) in doors.items():
        city = MUNICIPIOS.get(code, "")
        where = names.setdefault(spelled, text.norm(spelled))
        spot = places.setdefault((city, where), [len(places) + 1, [], []])
        y, x = round(y / count, 6), round(x / count, 6)
        spot[1].append(y)
        spot[2].append(x)
        out.append((ids.setdefault((city, street), len(ids) + 1), n, spot[0], post, y, x))
    db.executemany("INSERT INTO street VALUES (?,?,?)", ((i, c, s) for (c, s), i in ids.items()))
    db.executemany("INSERT INTO place VALUES (?,?,?,?,?)", (
        (i, c, p, statistics.median(ys), statistics.median(xs)) for (c, p), (i, ys, xs) in places.items()))
    db.executemany("INSERT INTO door VALUES (?,?,?,?,?,?)", out)
    db.execute("CREATE TABLE near (place INTEGER, street INTEGER)")  # the streets of each neighbourhood
    db.execute("INSERT INTO near SELECT DISTINCT place, street FROM door")
    db.execute("CREATE INDEX by_near ON near (place)")
    db.execute("CREATE UNIQUE INDEX by_street ON street (city, name)")
    db.execute("CREATE INDEX by_place ON place (city, name)")
    db.execute("CREATE INDEX by_door ON door (street)")
    db.commit()
    db.close()
    temp.replace(path)
    return len(out)


class OutOfTime(Exception):
    """The run's time is up; the next one goes on from here."""


def download(client, folder: Path, expired=lambda: False) -> Path:
    """The index, made from the IBGE's file when it is not here yet (a few minutes, once). A run that stops half-way
    leaves nothing behind: the index appears only when it is complete."""
    path = Path(folder) / INDEX
    if path.exists():
        return path
    client._check(CNEFE)  # robots.txt
    path.parent.mkdir(parents=True, exist_ok=True)
    for old in path.parent.iterdir():  # another version, or what a killed run left
        old.unlink()
    raw = path.with_suffix(".zip")
    try:
        with httpx.stream("GET", CNEFE, headers={"User-Agent": USER_AGENT}, timeout=60, follow_redirects=True) as r:
            r.raise_for_status()
            with raw.open("wb") as f:
                for block in r.iter_bytes(1 << 20):
                    if expired():
                        raise OutOfTime("CNEFE download")
                    f.write(block)
        started = time.monotonic()
        with zipfile.ZipFile(raw) as z, z.open(z.namelist()[0]) as f:
            rows = csv.reader(io.TextIOWrapper(f, encoding="utf-8", errors="replace"), delimiter=";")
            count = build(_until(rows, expired), path)
        print(f"geocode: {count} portas do CNEFE indexadas em {time.monotonic() - started:.0f} s", flush=True)
    finally:
        raw.unlink(missing_ok=True)
        path.with_suffix(".tmp").unlink(missing_ok=True)
    return path


def _until(rows, expired):
    for n, row in enumerate(rows):
        if n % 100_000 == 0 and expired():
            raise OutOfTime("CNEFE index")
        yield row


# ---------------------------------------------------------------- the lookup

def _middle(spots) -> tuple[float, float]:
    return statistics.median(s[-2] for s in spots), statistics.median(s[-1] for s in spots)


def _together(spots, limit: float) -> bool:
    middle = _middle(spots)
    return all(metres(middle, s[-2:]) <= limit for s in spots)


class Register:
    def __init__(self, path: Path):
        self.db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        self._streets: dict[tuple, list] = {}
        self._towns: dict[str, dict] = {}
        self._around: dict[tuple, list] = {}

    def _street(self, city: str, name: str) -> list[tuple]:
        """[(number, neighbourhood, cep, lat, lon)]"""
        if (city, name) not in self._streets:
            self._streets[city, name] = self.db.execute(
                "SELECT d.number, p.name, d.cep, d.lat, d.lon FROM street s JOIN door d ON d.street = s.id "
                "JOIN place p ON p.id = d.place WHERE s.city = ? AND s.name = ?", (city, name)).fetchall()
        return self._streets[city, name]

    def _places(self, city: str) -> dict[str, tuple]:
        """{neighbourhood: (id, lat, lon)}"""
        if city not in self._towns:
            self._towns[city] = {n: (i, y, x) for i, n, y, x in self.db.execute(
                "SELECT id, name, lat, lon FROM place WHERE city = ?", (city,))}
        return self._towns[city]

    def _names_around(self, city: str, where: str) -> list[str]:
        """The streets of a neighbourhood and of those beside it."""
        if (city, where) not in self._around:
            places = self._places(city)
            ids = [p[0] for p in places.values() if metres(p[1:], places[where][1:]) <= AROUND] if where in places else []
            marks = ",".join("?" * len(ids))
            self._around[city, where] = [n for n, in self.db.execute(
                f"SELECT DISTINCT s.name FROM near n JOIN street s ON s.id = n.street WHERE n.place IN ({marks})", ids)]
        return self._around[city, where]

    def _respelled(self, city: str, where: str, name: str) -> str:
        """The one street around the neighbourhood that this can be a misspelling or a short form of, or ""."""
        words = name.split()[1:]
        full = "".join(words)
        if len(full) < 6 or any(w.isdigit() or len(w) == 1 for w in words):
            return ""  # "Rua 5" and "Rua A" have no near misses
        found = set()
        for other in self._names_around(city, where):
            theirs = other.split()[1:]
            joined = "".join(theirs)
            same = joined == full  # another type of way, or other spaces
            short = len(words) >= 2 and len(theirs) > len(words) and _within(words, theirs)
            typo = abs(len(joined) - len(full)) <= 2 and len(full) >= 8 and other[0] == name[0] and (
                re.sub(r"\D", "", joined) == re.sub(r"\D", "", full)
                and difflib.SequenceMatcher(None, joined, full, autojunk=False).ratio() >= 0.92)
            if same or short or typo:
                found.add((0 if same else 1, other))
        best = [n for rank, n in found if rank == min(r for r, _ in found)]
        return best[0] if len(best) == 1 else ""

    def _groups(self, record: dict) -> tuple[list, list, list, list, tuple | None]:
        """The street's doors: with the listing's CEP, in its neighbourhood, around it, and in the whole town.
        Last, the middle of the neighbourhood."""
        city, where = record.get("city", ""), text.norm(record.get("neighbourhood", ""))
        name = streets.of_address(record.get("address", ""))
        spots = [s for n in _spellings(name) for s in self._street(city, n)] if name else []
        if name and not spots and where:
            if other := self._respelled(city, where, name):
                spots = self._street(city, other)
        centre = self._places(city).get(where)
        cep = "".join(c for c in str(record.get("cep", "")) if c.isdigit())
        by_cep = [s for s in spots if len(cep) == 8 and s[2] == cep] if not cep.endswith("000") else []
        here = [s for s in spots if where and s[1] == where]
        around = [s for s in spots if centre and metres(s[-2:], centre[1:]) <= AROUND]
        return by_cep, here, around, spots, centre

    def find(self, record: dict) -> dict | None:
        by_cep, here, around, spots, centre = self._groups(record)
        number = int(streets.number_of(record.get("address", "")) or 0)
        return self._place(record, number, by_cep, here, around, spots, centre) or (
            _position(centre[1:], "bairro", "cnefe") if centre else None)

    def _place(self, record, number, by_cep, here, around, spots, centre) -> dict | None:
        """A stated CEP or neighbourhood that has the street decides; the rest of the town only fills in when
        neither does, and only when the name is one street."""
        name = streets.of_address(record.get("address", ""))
        if generic(name):  # "Rua B" and "Rua Projetada 1" exist many times over, even inside one neighbourhood
            own = by_cep or ([] if "projetada" in name else here)
            return self._on(own, number) if own and _together(own, 2 * COMPACT) else None
        if by_cep or here:
            found = [a for g in (by_cep, here) if g and (a := self._on(g, number))]
            if len(found) == 2 and _apart(*found) > COMPACT:
                return None
            if found:
                return min(found, key=lambda a: PRECISE.index(a["precision"]))
            found = self._on(around or spots, number)  # a road that goes on into the next neighbourhood
            return found if found and _beside(by_cep + here, found) else None
        if centre:
            return self._on(around, number) if around else None
        if record.get("neighbourhood"):  # stated, but the register does not know it
            return self._on(spots, number) if spots and _together(spots, 1000) else None
        return self._on(spots, number) if spots and _one_piece(spots) else None

    def along(self, record: dict) -> dict | None:
        """The number on the whole street, for an ad whose neighbourhood has the street but not the number, or has it
        twice. The street must run unbroken from the stated place to the door, and the close numbers must stand there."""
        number = int(streets.number_of(record.get("address", "")) or 0)
        if not number or generic(streets.of_address(record.get("address", ""))):
            return None
        by_cep, here, _, spots, _ = self._groups(record)
        own = by_cep or here
        if not own:
            return None
        piece = _piece(spots, own[0][-2:])
        inside = {id(s) for s in piece}
        if not all(id(s) in inside for s in own):
            return None  # the stated place itself has two streets of this name
        place = _confirmed(piece, number)
        # Two streets of one name in the town: only a door near the stated place is surely on this one.
        if place and len(piece) < len(spots) and not _beside(own, place):
            return None
        return place if place and (not by_cep or _beside(by_cep, place)) else None

    def long(self, record: dict, place: dict) -> bool:
        """The street runs far from the place: a map's "street" there is one piece of a longer road."""
        spots = self._groups(record)[3]
        if not spots:
            return False
        spot = place["lat"], place["lon"]
        away = sorted(metres(spot, s[-2:]) for s in _piece(spots, spot))
        return away[int(0.95 * (len(away) - 1))] > SHORT_STREET

    def knows(self, record: dict) -> bool:
        """The town has a street of this name."""
        name = streets.of_address(record.get("address", ""))
        return any(self._street(record.get("city", ""), n) for n in _spellings(name)) if name else False

    def rough(self, record: dict) -> dict | None:
        """The middle of the neighbourhood."""
        centre = self._places(record.get("city", "")).get(text.norm(record.get("neighbourhood", "")))
        return _position(centre[1:], "bairro", "cnefe") if centre else None

    def better_door(self, record: dict, place: dict) -> dict | None:
        """Neighbourhood borders cut streets. When the very number stands elsewhere on the street, a neighbour's
        door or the middle of a piece of it is wrong: take that door if it is near, or else no position."""
        number = int(streets.number_of(record.get("address", "")) or 0)
        if place["precision"] not in ("proximo", "rua") or not number or generic(streets.of_address(record["address"])):
            return place
        by_cep, _, around, spots, centre = self._groups(record)
        spot = place["lat"], place["lon"]
        exact = [s for s in spots if s[0] == number]
        if any(metres(s[-2:], spot) <= COMPACT for s in exact):
            return place
        if not exact:
            if place["precision"] == "rua" and _beside(spots, place):  # do close numbers stand somewhere else on it?
                close = [s for s in _piece(spots, spot) if s[0] and abs(s[0] - number) <= NEAR]
                if close and not any(metres(s[-2:], spot) <= COMPACT for s in close):
                    return self.rough(record)
            return place
        same = {id(s) for s in _piece(spots, spot)}
        near = {id(s) for s in around} if centre else same
        rivals = [s for s in exact if id(s) in same or id(s) in near]
        if not rivals:
            return place  # a namesake far away
        if all(id(s) in same and id(s) in near for s in rivals) and _together(rivals, COMPACT):
            if not any(metres(s[-2:], spot) <= COMPACT for s in by_cep):  # else the ad's own CEP speaks for the guess
                return _position(_middle(rivals), "numero", "cnefe")
        return self.rough(record)

    def fits(self, record: dict, place: dict) -> bool:
        """An answer from elsewhere agrees with the stated CEP and neighbourhood."""
        if generic(streets.of_address(record.get("address", ""))):
            return False
        by_cep, here, _, _, centre = self._groups(record)
        if place.get("source") == "rio":  # the city's code says which street it is, so a long one may go far
            if by_cep:
                return _beside(by_cep, place)
            return bool(place.get("here")) or not centre or metres((place["lat"], place["lon"]), centre[1:]) <= AROUND
        if by_cep or here:
            return _beside(by_cep or here, place)
        return not centre or metres((place["lat"], place["lon"]), centre[1:]) <= AROUND

    @staticmethod
    def _on(spots: list[tuple], number: int) -> dict | None:
        if number:
            exact = [s for s in spots if s[0] == number]
            if exact:
                return _position(_middle(exact), "numero", "cnefe") if _together(exact, COMPACT) else None
            below = max((s[0] for s in spots if 0 < s[0] < number), default=0)
            above = min((s[0] for s in spots if s[0] > number), default=0)
            beside = [s for s in spots if s[0] and s[0] in (below, above)]
            # Between two doors that are close to each other, or a few numbers from the last one.
            if beside and _together(beside, COMPACT):
                gap = min(abs(s[0] - number) for s in beside)
                if gap <= (GAP if below and above else NEAR):
                    return _position(_middle([s for s in beside if abs(s[0] - number) == gap]), "proximo", "cnefe")
            if beside and not above:
                return None  # past the last door: this may be another street of the same name
        if len(spots) >= 2:
            middle = _middle(spots)
            reach = sorted(metres(middle, s[-2:]) for s in spots)
            if reach[int(0.95 * (len(reach) - 1))] <= SHORT_STREET and reach[-1] <= 4 * SHORT_STREET:
                return _position(middle, "rua", "cnefe")
        return None


_NUMBERS = ("um dois tres quatro cinco seis sete oito nove dez onze doze treze quatorze quinze dezesseis dezessete dezoito "
            "dezenove vinte trinta quarenta cinquenta").split()
_GENERIC = {*_NUMBERS, "uma", "duas", "catorze", "primeira", "segunda", "terceira", "e", "projetada", "projetado",
            "particular", "interna", "interno", "sem", "nome", "acesso", "servidao",
            *"ii iii iv vi vii viii ix xi xii xiii xiv xv xvi xvii xviii xix xx".split()}


def generic(name: str) -> bool:
    """A street key that is no name at all: a number, a letter, "projetada"."""
    words = name.split()[1:]
    return bool(words) and all(w in _GENERIC or len(w) == 1 or re.fullmatch(r"\d+[a-z]?", w) for w in words)


def _spellings(name: str) -> list[str]:
    """ "rua 2" and "rua dois" are one name."""
    if re.search(r"\bbra[sz]\b", name):  # Brás Cubas, Brás de Pina
        return [name, re.sub(r"\bbra[sz]\b", lambda m: "bras" if m[0] == "braz" else "braz", name)]
    kind, _, rest = name.partition(" ")
    if rest.isdigit() and 0 < int(rest) <= 20:
        return [name, f"{kind} {_NUMBERS[int(rest) - 1]}"]
    if rest in _NUMBERS[:20]:
        return [name, f"{kind} {_NUMBERS.index(rest) + 1}"]
    return [name]


def _apart(a: dict, b: dict) -> float:
    return metres((a["lat"], a["lon"]), (b["lat"], b["lon"]))


def _beside(spots, place: dict) -> bool:
    return any(metres(s[-2:], (place["lat"], place["lon"])) <= BESIDE for s in spots)


def _piece(spots, start) -> list:
    """The doors joined to the one nearest to start by a line unbroken for more than some 400 to 900 m."""
    def cell(s) -> tuple[int, int]:
        return math.floor(s[-2] / 0.004), math.floor(s[-1] / 0.004)
    cells = {cell(s) for s in spots}
    waiting = [cell(min(spots, key=lambda s: metres(s[-2:], start)))]
    joined = set(waiting)
    while waiting:
        y, x = waiting.pop()
        for near in [(y + i, x + j) for i in (-1, 0, 1) for j in (-1, 0, 1)]:
            if near in cells and near not in joined:
                joined.add(near)
                waiting.append(near)
    return [s for s in spots if cell(s) in joined]


def _one_piece(spots) -> bool:
    return len(_piece(spots, spots[0][-2:])) == len(spots)


def _confirmed(spots: list[tuple], number: int) -> dict | None:
    """The one place on the street where the number and nearly all the close numbers stand: a street numbered twice, or a
    door the register put in the wrong place, gives nothing."""
    close = [s for s in spots if s[0] and s[0] != number and abs(s[0] - number) <= NEAR]
    groups: list[list] = []
    for s in (s for s in spots if s[0] == number):
        group = next((g for g in groups if metres(_middle(g), s[-2:]) <= COMPACT), None)
        if group is None:
            groups.append([s])
        else:
            group.append(s)
    good = []
    for group in groups:
        near = [s for s in close if metres(_middle(group), s[-2:]) <= BESIDE]
        if len({s[0] for s in near}) >= 2 and len(near) >= 0.8 * len(close) and _together(group, COMPACT):
            good.append(group)
    return _position(_middle(good[0]), "numero", "cnefe") if len(good) == 1 else None


def _within(words: list[str], longer: list[str]) -> bool:
    """The words appear in the longer name, in order, ending the same way ("amaral peixoto", "ernani amaral peixoto")."""
    rest = iter(longer)
    return longer[-1] == words[-1] and all(w in rest for w in words)


def _position(spot, precision: str, source: str) -> dict:
    return {"lat": round(spot[0], 6), "lon": round(spot[1], 6), "precision": precision, "source": source}


# ---------------------------------------------------------------- the city's door numbers

class CityMap:
    """Rio's open register of streets and doors (Instituto Pereira Passos)."""

    def __init__(self, client, folder: Path):
        self.client, self.path = client, Path(folder) / "rio-ruas.json"
        self._names: dict[str, list] | None = None

    def _ask(self, layer: str, **params) -> list[dict]:
        url = RIO_MAP.format(layer) + "?" + urlencode({"f": "json", "outSR": 4326, **params})
        r = self.client._response(url)  # no copy on disk: the answers are kept in a smaller form
        r.raise_for_status()
        answer = r.json()
        if "features" not in answer:
            raise ValueError(f"Rio map: {str(answer.get('error'))[:200]}")
        return answer["features"]

    def names(self, expired=lambda: False) -> dict[str, list]:
        """{street key: [[street code, neighbourhood], ...]}"""
        if self._names is None:
            if self.path.exists() and time.time() - self.path.stat().st_mtime < STREETS_DAYS * 86400:
                self._names = json.loads(self.path.read_text(encoding="utf-8"))
                return self._names
            found: dict[str, set] = {}
            last = 0
            while True:
                if expired():
                    raise OutOfTime("list of streets")
                page = self._ask("Trechos_Logradouros", where=f"cod_trecho > {last}", returnGeometry="false",
                                 outFields="cod_trecho,cl,completo,bairro", orderByFields="cod_trecho",
                                 resultRecordCount=2000)
                if not page:
                    break
                for a in (f["attributes"] for f in page):
                    if (key := streets.key(a["completo"] or "")) and a["cl"]:
                        found.setdefault(key, set()).add((a["cl"], text.norm(a["bairro"] or "")))
                last = max(f["attributes"]["cod_trecho"] for f in page)
            self._names = {k: sorted(map(list, v)) for k, v in found.items()}
            _save(self.path, self._names)
        return self._names

    def code(self, record: dict) -> tuple[str, bool]:
        """The code of the listing's street and whether the city has it in the stated neighbourhood; "" when the name is
        unknown or used by several streets."""
        spelled = self.names().get(streets.of_address(record.get("address", "")), [])
        where = text.norm(record.get("neighbourhood", ""))
        here = {code for code, place in spelled if place == where}
        every = {code for code, _ in spelled}
        chosen = here if len(here) == 1 else every if len(every) == 1 else ()
        return next(iter(chosen), ""), bool(here)

    def _lines(self, codes: list[str]) -> dict[str, list]:
        """{street code: the points of its middle line}"""
        among = ",".join(f"'{c}'" for c in codes)
        lines: dict[str, list] = {}
        last = 0
        while True:
            page = self._ask("Trechos_Logradouros", where=f"cl IN ({among}) AND cod_trecho > {last}",
                             outFields="cod_trecho,cl", orderByFields="cod_trecho", resultRecordCount=1000)
            if not page:
                return lines
            for f in page:
                last = max(last, f["attributes"]["cod_trecho"])
                for path in (f.get("geometry") or {}).get("paths", []):
                    lines.setdefault(f["attributes"]["cl"], []).extend((y, x) for x, y, *_ in path)

    def find(self, records: list[dict], expired) -> dict[int, dict | None]:
        """{position in records: place, or None when the city does not know it}. What it could not ask is left out."""
        wanted, found = [], {}
        self.names(expired)
        for i, record in enumerate(records):
            number = int(streets.number_of(record.get("address", "")) or 0)
            code, here = self.code(record)
            if code and number < 32000:  # the field is a 16-bit number
                wanted.append((i, code, number, here))
            else:
                found[i] = None
        for start in range(0, len(wanted), 20):
            if expired():
                break
            batch = wanted[start:start + 20]
            try:
                doors = self._doors([(code, n) for _, code, n, _ in batch if n], GAP)
                placed = {i: _nearest(doors.get(code, []), n) if n else None for i, code, n, _ in batch}
                # A new street has a line on the map before it has doors. Where it has doors, they rule the number out.
                bare = sorted({code for i, code, _, _ in batch if not placed[i]})
                numbered = self._numbered(bare) if bare else set()
                lines = self._lines(bare) if bare else {}
            except Exception as e:  # what was answered so far counts; the rest waits for the next run
                print(f"geocode: mapa do Rio: {type(e).__name__}", flush=True)
                break
            for i, code, n, here in batch:
                place = placed[i] or (None if n and code in numbered else _short(lines.get(code, [])))
                found[i] = place | {"here": here} if place else None
        return found

    def _doors(self, wanted: list[tuple[str, int]], reach: int) -> dict[str, list]:
        """{street code: [(number, lat, lon)]} of the doors at most `reach` numbers away."""
        where = " OR ".join(sorted({f"(cl='{c}' AND np_int BETWEEN {max(1, n - reach)} AND {n + reach})" for c, n in wanted}))
        doors: dict[str, list] = {}
        for f in self._ask("Numero_de_porta", where=where, outFields="cl,np_int", resultRecordCount=2000) if where else []:
            if f.get("geometry"):
                doors.setdefault(f["attributes"]["cl"], []).append(
                    (f["attributes"]["np_int"], f["geometry"]["y"], f["geometry"]["x"]))
        return doors

    def _numbered(self, codes: list[str]) -> set[str]:
        """The streets that have any door number."""
        among = ",".join(f"'{c}'" for c in codes)
        count = [{"statisticType": "count", "onStatisticField": "objectid", "outStatisticFieldName": "n"}]
        return {f["attributes"]["cl"] for f in self._ask(
            "Numero_de_porta", where=f"cl IN ({among}) AND np_int > 0", outFields="cl",
            groupByFieldsForStatistics="cl", outStatistics=json.dumps(count))}

    def second(self, records: list[dict], expired) -> dict[int, list | None]:
        """{position in records: the city's own point for that very number, or None}, to compare with the register's.
        What could not be asked is left out."""
        if not records:
            return {}
        try:
            self.names(expired)
        except Exception as e:
            print(f"geocode: portas do Rio: {type(e).__name__}", flush=True)
            return {}
        wanted = [(i, self.code(r)[0], int(streets.number_of(r["address"]))) for i, r in enumerate(records)]
        found: dict[int, list | None] = {i: None for i, code, _ in wanted if not code}
        wanted = [w for w in wanted if w[1] and w[2] < 32000]
        for start in range(0, len(wanted), 60):
            if expired():
                break
            batch = wanted[start:start + 60]
            try:
                doors = self._doors([(code, n) for _, code, n in batch], 0)
            except Exception as e:  # what was answered so far counts; the rest waits for the next run
                print(f"geocode: portas do Rio: {type(e).__name__}", flush=True)
                break
            for i, code, n in batch:
                spots = doors.get(code, [])
                exact = [d for d in spots if d[0] == n]
                found[i] = list(_middle(exact)) if exact and _together(exact, COMPACT) else None
        return found


def _nearest(doors: list[tuple], number: int) -> dict | None:
    if not doors:
        return None
    gap = min(abs(d[0] - number) for d in doors)
    closest = [d for d in doors if abs(d[0] - number) == gap]
    if not _together(closest, COMPACT):
        return None
    middle = _middle(closest)
    close = [d for d in doors if 0 < abs(d[0] - number) <= NEAR and d[0] != closest[0][0]]
    if close and not any(metres(middle, d[-2:]) <= BESIDE for d in close):
        return _position(middle, CONFLICT, "rio")  # the close numbers stand somewhere else on the street
    if gap > NEAR:
        below = max((d[0] for d in doors if d[0] < number), default=0)
        above = min((d[0] for d in doors if d[0] > number), default=0)
        if gap > GAP or not (below and above) or not _together([d for d in doors if d[0] in (below, above)], COMPACT):
            return None
    return _position(middle, "proximo" if gap else "numero", "rio")


def _short(points: list[tuple]) -> dict | None:
    """The middle of a street's line, when all of it is near."""
    if not points:
        return None
    ys, xs = [p[0] for p in points], [p[1] for p in points]
    middle = (min(ys) + max(ys)) / 2, (min(xs) + max(xs)) / 2  # bends have more points than straight stretches
    if any(metres(middle, p) > SHORT_STREET for p in points):
        return None
    return _position(min(points, key=lambda p: metres(middle, p)) if len(points) > 2 else middle, "rua", "rio")


# ---------------------------------------------------------------- the address as it is asked about

_FORMER = re.compile(r"\(?\s*\b(?:antig[ao]|ant|atual|anteriormente(?:\s+denominad[ao])?|ex)\b\.?\s*(?=(?:r|rua|av|avenida|"
                     r"est|estrada|tv|travessa|via|canal|proj)\b)", re.I)
_EXTRA = re.compile(r"\s+(?:quadra|qd|lote|lt|p\.?a\.?a|p\.?a\.?l|apto?|bloco|bl)\b\.?.*$", re.I)


def names_in(address: str) -> list[str]:
    """The address with each street name it gives: "Rua A (antiga Rua B), 5" is "Rua A , 5" and "Rua B, 5"."""
    address = str(address or "")
    m = _FORMER.search(address)
    number = streets.number_of(address)
    first = address
    if m:
        first = address[:m.start()].rstrip(" (,-") + (f", {number}" if number else "")
    head, sign, tail = first.partition(",")
    found = [_EXTRA.sub("", head).rstrip(" -–—") + sign + tail]
    if m and (other := re.split(r"[,);]|\bn[.º°]", address[m.end():], flags=re.I)[0].strip()):
        found.append(other + (f", {number}" if number else ""))
    return [a for a in found if streets.of_address(a)] or [address]


# ---------------------------------------------------------------- Nominatim

def question(record: dict) -> str:
    """The address as Nominatim reads it, "" when there is no street and number to ask about."""
    address, number = record.get("address", ""), streets.number_of(record.get("address", ""))
    if not (streets.of_address(address) and number and record.get("city")):
        return ""
    street = re.split(r",|;|\s[-–—]\s|\bn[.º°]", address, maxsplit=1, flags=re.I)[0].strip()
    street = re.sub(rf"\s+{number}$", "", street)
    return NOMINATIM + "?" + urlencode({"street": f"{number} {street}", "city": record["city"],
                                        "state": RIO, "country": "Brasil", "format": "jsonv2",
                                        "addressdetails": 1, "limit": 5})


def read_answer(answer: list[dict], record: dict) -> dict | None:
    """Only a hit on the same street, town and, when the ad names one, neighbourhood counts."""
    street, number = streets.of_address(record["address"]), streets.number_of(record["address"])
    where = text.norm(record.get("neighbourhood", ""))
    doors, lines = [], []
    for hit in answer:
        a = hit.get("address", {})
        towns = {text.norm(a.get(k, "")) for k in ("city", "town", "municipality", "village")}
        places = {text.norm(a.get(k, "")) for k in ("suburb", "neighbourhood", "city_district", "quarter", "village")}
        if streets.key(a.get("road", "")) != street or text.norm(record["city"]) not in towns:
            continue
        if where and where not in places:
            continue
        spot = float(hit["lat"]), float(hit["lon"])
        if streets.door(a.get("house_number", "")) == number:
            doors.append(spot)
        else:
            south, north, west, east = map(float, hit.get("boundingbox", (0, 1, 0, 1)))
            lines.append((spot, metres((south, west), (north, east))))
    if doors:
        return _position(_middle(doors), "numero", "nominatim") if _together(doors, COMPACT) else None
    if len(lines) == 1 and lines[0][1] <= 2 * SHORT_STREET:
        return _position(lines[0][0], "rua", "nominatim")
    return None


class Nominatim:
    def __init__(self, client):
        self.http, self.last = client.http, 0.0

    def ask(self, record: dict) -> dict | None:
        """The API's usage policy asks for one request a second at most, a named client and kept answers. Its
        robots.txt is for crawlers of its pages (the owner's decision, 24 Dec 2026)."""
        time.sleep(max(0.0, self.last + 1.2 - time.monotonic()))
        try:
            r = self.http.get(question(record))
        finally:
            self.last = time.monotonic()
        if r.status_code in (401, 403, 429):
            raise Blocked(f"Nominatim: HTTP {r.status_code}")
        r.raise_for_status()
        return read_answer(r.json(), record)


# ---------------------------------------------------------------- the run

def _save(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    temp.replace(path)


def _load(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def _address_key(record: dict) -> str:
    """Units of one building share an answer."""
    parts = (record.get("city", ""), streets.of_address(record.get("address", "")),
             streets.number_of(record.get("address", "")), text.norm(record.get("neighbourhood", "")),
             str(record.get("cep", "")))
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:20]


def limit(folder: Path) -> float:
    """Seconds this stage may take."""
    if not (Path(folder) / "cnefe" / INDEX).exists():
        return FIRST_SECONDS
    return float(os.getenv("LEILOES_GEO_SECONDS") or SECONDS)


def _settle(records: list[dict], register: Register) -> None:
    """One address, two positions a walk apart: one is wrong and nothing says which, so neither is used."""
    same: dict[tuple, list[dict]] = {}
    for r in records:
        if r.get("geo", {}).get("precision") in PRECISE:
            address = r.get("address", "")
            if number := streets.number_of(address):
                same.setdefault((r.get("city"), streets.of_address(address), number), []).append(r)
    for group in same.values():
        doubtful = [r for r in group if any(COMPACT < _apart(r["geo"], o["geo"]) <= 4000 for o in group)]
        for r in doubtful:
            _put(r, register.rough(r))


def _compare(records: list[dict], register: Register, city: CityMap, kept: dict, now: float, expired) -> None:
    """Rio has two registers of doors. Where both have the number, "door" keeps the city's point beside the IBGE's, and two
    points more than COMPACT apart are no position."""
    groups: dict[str, list[dict]] = {}
    for r in records:
        geo = r.get("geo") or {}
        if r.get("city") == RIO and geo.get("precision") == "numero" and geo.get("source") == "cnefe":
            groups.setdefault("porta" + _address_key(r), []).append(r)
    ask = [k for k in groups if kept.get(k, {}).get("v") != RIO_RULES or now - kept[k]["asked"] > 6 * RETRY_DAYS * 86400]
    for i, spot in city.second([groups[k][0] for k in ask], expired).items():
        kept[ask[i]] = {"asked": now, "v": RIO_RULES, "door": spot}
    for key, group in groups.items():
        if spot := kept.get(key, {}).get("door"):
            for r in group:
                if metres(tuple(spot), (r["geo"]["lat"], r["geo"]["lon"])) > COMPACT:
                    _put(r, register.rough(r))
                else:
                    r["geo"] = r["geo"] | {"door": [round(v, 6) for v in spot]}


def _place_of(city: str, neighbourhood: str, address: str) -> tuple:
    return text.norm(city), text.norm(neighbourhood), streets.of_address(address), streets.number_of(address)


def _withhold(records: list[dict], register: Register) -> None:
    """Addresses a review could not settle, listed by hand: no precise position until their line is removed."""
    doubtful = {_place_of(d["cidade"], d["bairro"], d["endereco"]) for d in _load(DOUBTFUL).get("enderecos", [])}
    for r in records:
        if "geo" in r and _place_of(r.get("city", ""), r.get("neighbourhood", ""), r.get("address", "")) in doubtful:
            _put(r, register.rough(r))


def attach(records: list[dict], client, folder: Path, seconds: float | None = None) -> dict:
    """Give each record its "geo". Returns how many got each precision."""
    folder = Path(folder)
    deadline = time.monotonic() + (limit(folder) if seconds is None else seconds)

    def expired() -> bool:
        return time.monotonic() > deadline

    kept, now = _load(folder / "respostas.json"), time.time()
    register = Register(download(client, folder / "cnefe", expired))
    ask: dict[str, list[dict]] = {}
    originals = records
    records = []  # copies, whose address has one street name
    for original in originals:
        original.pop("geo", None)  # always worked out again, so a better rule reaches old records
        named = [original | {"address": a} for a in names_in(original.get("address", ""))]
        records.append(next((r for r in named if register.knows(r)), named[0]))
    for record in records:
        place = register.find(record)
        if not place or place["precision"] not in PRECISE:
            place = register.along(record) or place
        if place:
            record["geo"] = place
        level = place["precision"] if place else ""
        number, name = streets.number_of(record.get("address", "")), streets.of_address(record.get("address", ""))
        # In Rio the city's own door is better than the register's neighbour.
        in_rio = record.get("city") == RIO
        if not name or generic(name) or level == "numero" or (not in_rio and (level in PRECISE or not number)):
            continue
        key = _address_key(record)
        entry = kept.get(key)
        if entry and entry.get("v") == (RIO_RULES if in_rio else RULES) and (entry.get("geo") or now - entry["asked"] <= RETRY_DAYS * 86400):
            _improve(record, entry.get("geo"), register)
        else:
            ask.setdefault(key, []).append(record)

    def answer(key: str, place: dict | None) -> None:
        rules = RIO_RULES if ask[key][0].get("city") == RIO else RULES
        kept[key] = {"asked": now, "v": rules} | ({"geo": place} if place else {})
        for record in ask[key]:
            _improve(record, place, register)

    in_rio = [k for k, group in ask.items() if group[0].get("city") == RIO]
    unknown = [k for k in ask if k not in set(in_rio)]
    try:
        found = CityMap(client, folder).find([ask[k][0] for k in in_rio], expired) if in_rio else {}
        for i, place in found.items():
            placed = ask[in_rio[i]][0].get("geo", {}).get("precision") in PRECISE
            if placed or (place and (place["precision"] == CONFLICT or register.fits(ask[in_rio[i]][0], place))):
                answer(in_rio[i], place)
            else:
                unknown.append(in_rio[i])
    except Exception as e:
        print(f"geocode: mapa do Rio: {type(e).__name__}: {str(e)[:200]}", flush=True)
    _save(folder / "respostas.json", kept)

    nominatim, failures = Nominatim(client), 0
    for key in unknown:
        if expired() or failures >= 3:
            break
        if not question(ask[key][0]):
            answer(key, None)
            continue
        try:
            answer(key, nominatim.ask(ask[key][0]))
            failures = 0
        except Blocked as e:
            print(f"geocode: {e}", flush=True)
            break
        except Exception as e:
            failures += 1
            print(f"geocode: Nominatim: {type(e).__name__}", flush=True)
    _save(folder / "respostas.json", kept)
    for record in records:
        if "geo" in record:
            _put(record, register.better_door(record, record["geo"]))
    try:
        _compare(records, register, CityMap(client, folder), kept, now, expired)
    except Exception as e:
        print(f"geocode: portas do Rio: {type(e).__name__}", flush=True)
    _save(folder / "respostas.json", kept)
    _settle(records, register)
    for original, record in zip(originals, records):
        _put(original, record.get("geo"))
        original.get("geo", {}).pop("here", None)
    records = originals
    _withhold(records, register)
    count: dict[str, int] = {}
    for record in records:
        level = record.get("geo", {}).get("precision", "sem")
        count[level] = count.get(level, 0) + 1
    print(f"geocode: {count}", flush=True)
    return count


def _put(record: dict, place: dict | None) -> None:
    if place:
        record["geo"] = place
    else:
        record.pop("geo", None)


def _improve(record: dict, place: dict | None, register: Register) -> None:
    """Take an answer from outside the register when it is more precise and agrees with what the ad says."""
    old = (record.get("geo") or {}).get("precision")
    if place and place["precision"] == CONFLICT:
        if old != "numero":
            _put(record, register.rough(record))
        return
    if not place or not register.fits(record, place):
        return
    if place["source"] == "nominatim" and place["precision"] == "rua" and register.long(record, place):
        return
    if old not in PRECISE or PRECISE.index(place["precision"]) < PRECISE.index(old):
        record["geo"] = place
    elif old == place["precision"] != "numero" and _apart(record["geo"], place) > BESIDE:
        _put(record, register.rough(record))  # two guesses far apart
