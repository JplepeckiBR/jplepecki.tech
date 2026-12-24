import contextlib
import io
import random
import time

import httpx
from PIL import Image, ImageDraw

from screener import photos, street

DOOR = (-22.9, -43.2)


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
            "captured_at": n, "thumb_1024_url": f"https://m.example/{n}"} | more


def test_the_camera_must_face_the_door():
    south = DOOR[0] - 15 / 111_320
    assert street.pick([image(1, south, DOOR[1], 5), image(2, south, DOOR[1], 180),
                             image(3, south - 0.001, DOOR[1], 0), image(4, south, DOOR[1], 0, is_pano=True)], DOOR)["id"] == "1"
    assert street.pick([], DOOR) is None


def test_street_photos_are_copied_once_and_only_for_the_exact_door(tmp_path):
    web = Web(lambda url: jpeg(scene()) if "m.example" in url else
              {"data": [image(7, DOOR[0] - 15 / 111_320, DOOR[1], 0)]})
    geo = {"lat": DOOR[0], "lon": DOOR[1], "source": "cnefe"}
    records = [record(1, geo=geo | {"precision": "numero"}), record(2, geo=geo | {"precision": "proximo"}),
               record(3, geo=geo | {"precision": "numero"}, kind="terreno")]
    for _ in range(2):
        for r in records:
            r.pop("photos", None)
        street.from_the_street(records, web, tmp_path, time.monotonic() + 600, "token")
    assert records[0]["photos"] == [street.BASE + "mapillary-7.jpg"] and photos.stage(records[0]) == "rua"
    assert "photos" not in records[1] and "photos" not in records[2] and len(web.asked) == 2


def test_no_token_no_question(tmp_path, monkeypatch):
    monkeypatch.delenv("MAPILLARY_TOKEN", raising=False)
    r = record(1, geo={"lat": DOOR[0], "lon": DOOR[1], "precision": "numero", "source": "cnefe"})
    web = Web()
    photos.attach([r], [], web, tmp_path, 60)
    assert r["photo"] == "aerea" and not web.asked


def soon():
    return time.monotonic() + 600


def test_one_door_that_fails_leaves_the_others_theirs(tmp_path, monkeypatch):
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


def test_a_refused_thumbnail_stops_the_questions(tmp_path, monkeypatch):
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
