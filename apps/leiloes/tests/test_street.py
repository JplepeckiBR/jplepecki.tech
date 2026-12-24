import contextlib
import io
import json
import random
import time

import httpx
import pytest
from PIL import Image, ImageDraw

from screener import geocode, photos, street

DOOR = (-22.9, -43.2)
NOON = 1_700_060_400_000  # 15 Nov 2023, 12:00 in Rio


def scene(width=800, height=600, seed=1):
    """Coloured patches, busy enough to pass for a photo."""
    rnd = random.Random(seed)
    image = Image.new("RGB", (width, height), (90, 130, 170))
    draw = ImageDraw.Draw(image)
    for _ in range(600):
        x, y = rnd.randrange(width), rnd.randrange(height)
        draw.ellipse((x, y, x + 90, y + 70), fill=tuple(rnd.randrange(20, 225) for _ in range(3)))
    return image


def jpeg(image):
    out = io.BytesIO()
    image.save(out, "JPEG", quality=90)
    return out.getvalue()


def record(n, **more):
    return {"id": f"r{n}", "kind": "apartamento", "city": "Niterói", "address": f"Rua {n}, {n}",
            "edital_url": f"https://a.example/{n}.pdf", "sources": [{"name": "S", "url": f"https://a.example/{n}"}]} | more


class Web:
    def __init__(self, answer=None):
        self.asked, self.answer, self.http = [], answer, self

    @contextlib.contextmanager
    def stream(self, method, url, **kw):
        self.asked.append(url)
        value = self.answer(url)
        if isinstance(value, int):
            yield httpx.Response(value, request=httpx.Request("GET", url))
            return
        kind = {"content": value} if isinstance(value, bytes) else {"json": value}
        yield httpx.Response(200, request=httpx.Request("GET", url), **kind)


def image(n, lat, lon, angle, **more):
    return {"id": str(n), "computed_geometry": {"coordinates": [lon, lat]}, "computed_compass_angle": angle,
            "captured_at": NOON + n, "thumb_1024_url": f"https://m.example/{n}"} | more


def where(metres_south):
    return DOOR[0] - metres_south / 111_320


def test_the_camera_must_face_the_door():
    def best(*images, exact=True, second=DOOR, **more):
        found = street.rank(list(images), DOOR, exact, second=second, **more)
        return [(i["id"], label) for i, label in found]
    facing, away = image(1, where(15), DOOR[1], 5), image(2, where(15), DOOR[1], 180)
    assert best(facing, away, image(3, where(120), DOOR[1], 0), image(4, where(15), DOOR[1], 0, is_pano=True)) == [("1", "rua")]
    assert best(facing, exact=False) == [("1", "rua_proxima")]  # a position that is not the door proves no building
    assert best(facing, same_street=lambda camera: False) == [] == best()
    # The other register puts the door behind the camera, or does not have it.
    assert best(facing, second=(where(30), DOOR[1])) == best(facing, second=None) == [("1", "rua_proxima")]
    assert best(facing, second=(where(-60), DOOR[1])) == [("1", "rua_proxima")]  # both ahead, but another building
    assert best(image(9, where(5), DOOR[1], 90), facing, second=None)[0][0] == "1"  # facing the known door still comes first
    # From 45 m, or half turned: the same street, no more.
    assert best(image(5, where(45), DOOR[1], 0), image(6, where(15), DOOR[1], 70)) == [("5", "rua_proxima"), ("6", "rua_proxima")]
    # The phone's compass and Mapillary's reckoning disagree on where it looks.
    assert best(image(7, where(15), DOOR[1], 0, compass_angle=180)) == [("7", "rua_proxima")]
    # A wide lens still has the door in view at 40 degrees, a phone does not.
    assert best(image(8, where(15), DOOR[1], 40, camera_type="fisheye"))[0][1] == "rua"
    assert best(image(8, where(15), DOOR[1], 40, camera_type="perspective"))[0][1] == "rua_proxima"


def test_the_nearest_picture_wins_and_only_a_few_are_tried():
    found = street.rank([image(n, where(5 + 4 * n), DOOR[1], 0) for n in range(6)], DOOR, True)
    assert [i["id"] for i, _ in found] == ["0", "1", "2"]


def test_a_camera_round_the_corner_is_on_another_street(tmp_path):
    rows = [["COD_MUNICIPIO", "CEP", "DSC_LOCALIDADE", "NOM_TIPO_SEGLOGR", "NOM_TITULO_SEGLOGR", "NOM_SEGLOGR",
             "NUM_ENDERECO", "LATITUDE", "LONGITUDE", "NV_GEO_COORD"],
            *[["3303302", "", "CENTRO", "RUA", "", "UM", str(n), str(where(n)), str(DOOR[1]), "1"] for n in range(0, 100, 10)],
            *[["3303302", "", "CENTRO", "RUA", "", "DOIS", str(n), str(where(-30)), str(DOOR[1] + n / 1e5), "1"] for n in range(0, 100, 10)]]
    geocode.build(iter(rows), tmp_path / "index.sqlite")
    ways = street.Ways(tmp_path / "index.sqlite")
    r = record(1, address="Rua Um, 5", geo={"lat": DOOR[0], "lon": DOOR[1], "precision": "numero"})
    on_it = ways.tester(r)
    assert on_it((where(12), DOOR[1])) and not on_it((where(-29), DOOR[1] + 0.0002)) and not on_it((where(900), DOOR[1]))
    assert ways.tester(r | {"address": "Rua Um (antiga Rua Dois), 5"})((where(-29), DOOR[1] + 0.0002))
    # With no doors to tell, only a camera at the street's own point counts.
    line = street.Ways(None).tester(r | {"geo": r["geo"] | {"precision": "rua"}})
    assert line((where(5), DOOR[1])) and not line((where(30), DOOR[1]))


@pytest.fixture
def anywhere(monkeypatch):
    monkeypatch.setattr(street.Ways, "tester", lambda self, r: lambda camera: True)


def test_street_photos_come_after_the_ads_and_are_copied_once(tmp_path, anywhere):
    web = Web(lambda url: jpeg(scene()) if "m.example" in url else {"data": [image(7, where(15), DOOR[1], 0)]})
    geo = {"lat": DOOR[0], "lon": DOOR[1], "source": "cnefe", "precision": "numero", "door": list(DOOR)}
    ad = "https://a.example/ad.jpg"
    for _ in range(2):
        records = [record(1, geo=geo), record(1, geo=geo, photos=[ad]), record(1, geo=geo | {"source": "nominatim", "lat": where(1)}),
                   record(1, geo=geo | {"precision": "bairro"}), record(1)]
        street.from_the_street(records, web, tmp_path, soon(), "token")
    url = street.BASE + "mapillary-7.jpg"
    assert records[0]["photos"] == [url] and photos.stage(records[0]) == "rua" and records[0]["photo_dates"] == {url: "2023-11"}
    assert records[1]["photos"] == [ad, url] and photos.stage(records[1]) == "anuncio"
    assert records[2]["photo_sources"] == {url: "rua_proxima"}
    assert not any("photos" in r for r in records[3:]) and len(web.asked) == 4  # two places, each a question and a picture
    assert photos.pictures_of(records) == {"0": 2, "1": 0, "2+": 3}


def test_night_pictures_are_left_out():
    hours = [h for h in range(24) if street.daylight(NOON + h * 3_600_000)]
    assert hours == [*range(6), *range(18, 24)] and street.daylight(None)
    assert street.rank([image(1, where(15), DOOR[1], 0, captured_at=NOON + 9 * 3_600_000)], DOOR, True) == []


def test_a_dark_picture_gives_way_to_the_next(tmp_path, anywhere):
    night = jpeg(scene().point(lambda v: v // 8))
    web = Web(lambda url: night if url.endswith("/1") else jpeg(scene()) if "m.example" in url else
              {"data": [image(1, where(8), DOOR[1], 0), image(2, where(20), DOOR[1], 0)]})
    r = record(1, geo={"lat": DOOR[0], "lon": DOOR[1], "precision": "numero", "source": "cnefe"})
    street.from_the_street([r], web, tmp_path, soon(), "token")
    assert r["photos"] == [street.BASE + "mapillary-2.jpg"]


def test_no_token_no_question(tmp_path, monkeypatch):
    monkeypatch.delenv("MAPILLARY_TOKEN", raising=False)
    r = record(1, geo={"lat": DOOR[0], "lon": DOOR[1], "precision": "numero", "source": "cnefe"})
    web = Web()
    photos.attach([r], [], web, tmp_path, 60)
    assert r["photo"] == "aerea" and not web.asked


def soon():
    return time.monotonic() + 600


def test_one_door_that_fails_leaves_the_others_theirs(tmp_path, monkeypatch, anywhere):
    monkeypatch.setattr(street.time, "sleep", lambda s: None)
    broken = [False]

    def answer(url):
        if broken[0]:
            raise httpx.ReadTimeout("slow")
        return jpeg(scene()) if "m.example" in url else {
            "data": [image(7, DOOR[0] - 15 / 111_320, DOOR[1], 0, creator={"username": "ana", "id": "1"})]}

    def at(n, lat):
        return record(n, geo={"lat": lat, "lon": DOOR[1], "precision": "numero", "source": "cnefe"})
    web = Web(answer)
    street.from_the_street([at(2, DOOR[0])], web, tmp_path, soon(), "token")
    broken[0] = True
    for deadline in (soon(), time.monotonic() - 1):
        records = [at(1, DOOR[0] + 0.01), at(2, DOOR[0])]
        street.from_the_street(records, web, tmp_path, deadline, "token")
        assert "photos" not in records[0] and records[1]["photo_authors"] == {records[1]["photos"][0]: "ana"}
    street.publish(records, tmp_path, tmp_path / "out")
    assert "ana, https://www.mapillary.com/app/?pKey=7, CC BY-SA 4.0" in (tmp_path / "out/fotos/CREDITOS.txt").read_text()


def test_a_refused_thumbnail_stops_the_questions(tmp_path, monkeypatch, anywhere):
    monkeypatch.setattr(street, "WORKERS", 1)
    monkeypatch.setattr(street.time, "sleep", lambda s: None)
    web = Web(lambda url: 429 if "m.example" in url else
              {"data": [image(7, DOOR[0] - 15 / 111_320, DOOR[1], 0), image(8, DOOR[0] + 0.01 - 15 / 111_320, DOOR[1], 0)]})
    records = [record(n, geo={"lat": DOOR[0] + n / 100, "lon": DOOR[1], "precision": "numero", "source": "cnefe"}) for n in (0, 1)]
    street.from_the_street(records, web, tmp_path, soon(), "token")
    assert len(web.asked) == 2 and not any("photos" in r for r in records)


def test_a_failing_street_stage_leaves_the_other_photos(tmp_path, monkeypatch):
    monkeypatch.setenv("MAPILLARY_TOKEN", "x")
    monkeypatch.setattr(street, "from_the_street", lambda *a: (_ for _ in ()).throw(RuntimeError()))
    r = record(1, geo={"lat": DOOR[0], "lon": DOOR[1], "precision": "numero", "source": "cnefe"})
    photos.attach([r], [], Web(), tmp_path, 60)
    assert r["photo"] == "aerea"


def test_links_to_pictures_that_are_gone_leave_the_record(tmp_path):
    own, names = "https://a.example/own.jpg", ("mapillary-9.jpg", "abc.jpg", "../x.jpg")
    urls = [street.BASE + n for n in names]
    r = record(1, photos=[*urls, own], photo_sources=dict.fromkeys(urls, "rua"), photo="rua")
    assert street.publish([r], tmp_path, tmp_path / "out") == 0
    assert r["photos"] == [own] and "photo_sources" not in r and r["photo"] == "anuncio"
    assert not (tmp_path / "out").exists()


def test_without_the_index_no_picture_is_no_answer(tmp_path):
    web = Web(lambda url: {"data": [image(7, where(15), DOOR[1], 0, captured_at=None)]})
    r = record(1, geo={"lat": DOOR[0], "lon": DOOR[1], "precision": "numero", "source": "cnefe"})
    street.from_the_street([r], web, tmp_path, soon(), "token")
    assert "photos" not in r and json.loads((tmp_path / "mapillary.json").read_text()) == {}
