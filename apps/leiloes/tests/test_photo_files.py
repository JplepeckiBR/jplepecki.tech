import io
import json
import random
import shutil
import time

import httpx
import pytest
from PIL import Image, ImageDraw

from screener import photo_files, photos

DOOR = (-22.9, -43.2)
needs_tools = pytest.mark.skipif(not all(map(shutil.which, ("pdfimages", "pdfinfo", "tesseract"))), reason="no poppler")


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


def pdf(*pages):
    """Each page is a list of (image, width and height on paper in points); A4."""
    objects, kids = [b"", b""], []
    for page in pages:
        names, draw = [], b""
        for n, (image, w, h) in enumerate(page):
            data = jpeg(image)
            objects.append(b"<</Type/XObject/Subtype/Image/Width %d/Height %d/ColorSpace/DeviceRGB/BitsPerComponent 8"
                           b"/Filter/DCTDecode/Length %d>>stream\n%s\nendstream" % (*image.size, len(data), data))
            names.append(b"/I%d %d 0 R" % (n, len(objects)))
            draw += b"q %d 0 0 %d 20 %d cm /I%d Do Q\n" % (w, h, 20 + 260 * n, n)
        objects.append(b"<</Length %d>>stream\n%s\nendstream" % (len(draw), draw))
        objects.append(b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents %d 0 R/Resources<</XObject<<%s>>>>>>"
                       % (len(objects), b"".join(names)))
        kids.append(b"%d 0 R" % len(objects))
    objects[0] = b"<</Type/Catalog/Pages 2 0 R>>"
    objects[1] = b"<</Type/Pages/Count %d/Kids[%s]>>" % (len(kids), b" ".join(kids))
    out, at = b"%PDF-1.4\n", []
    for n, body in enumerate(objects, 1):
        at.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (n, body)
    table = b"".join(b"%010d 00000 n \n" % o for o in at)
    return out + b"xref\n0 %d\n0000000000 65535 f \n%strailer\n<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % (
        len(at) + 1, table, len(at) + 1, len(out))


def written(text="PENHORA CPF 123.456.789-00"):
    image = scene()
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 200, 800, 420), fill="white")
    for n in range(4):
        draw.text((20, 210 + 50 * n), text, fill="black", font_size=36)
    return image


@needs_tools
def test_a_photo_in_a_notice_is_a_candidate():
    (name, copy), = photo_files.candidates(pdf([(scene(), 300, 225)]))
    assert len(name) == 24 and photos.judge(copy) == "ok"


@needs_tools
@pytest.mark.parametrize("page", [
    [(scene(1240, 1754), 595, 842)],  # a scanned page
    [(written(), 300, 225)],  # names and numbers in the picture
    [(Image.new("RGB", (800, 600), "white"), 300, 225)],
    [(scene(300, 200), 100, 70)],  # a logo's size
    [(scene(1600, 400), 400, 100)],  # a banner
    [(scene().convert("L").convert("RGB"), 300, 225)],  # a grey copy
])
def test_what_never_becomes_a_candidate(page):
    assert photo_files.candidates(pdf(page)) == []


@needs_tools
def test_two_photos_on_a_page_are_told_apart():
    one, two = scene(seed=1), scene(700, 600, seed=2)
    found = photo_files.candidates(pdf([(Image.new("RGB", (50, 50), "red"), 20, 20), (one, 300, 225), (two, 260, 225)]))
    assert [Image.open(io.BytesIO(c)).size for _, c in found] == [(800, 600), (700, 600)]


def test_a_letterhead_and_a_page_cut_in_bands_are_dropped():
    def row(page, num, width=800, height=600, obj="9"):
        return {"page": page, "num": num, "type": "image", "width": width, "height": height, "parts": 3, "object": obj,
                "x_ppi": 200, "y_ppi": 200}
    assert len(photo_files.promising([row(1, 0)], 93)) == 1
    assert photo_files.promising([row(1, 0), row(2, 1)], 93) == []
    bands = [row(1, n, 1650, 300, str(n)) for n in range(6)] + [row(1, 7, 1000, 600, "p")]
    assert photo_files.promising(bands, 93) == []


def record(n, **more):
    return {"id": f"r{n}", "kind": "apartamento", "city": "Niterói", "address": f"Rua {n}, {n}",
            "edital_url": f"https://a.example/{n}.pdf", "sources": [{"name": "S", "url": f"https://a.example/{n}"}]} | more


class Web:
    def __init__(self, answer=None):
        self.asked, self.answer, self.http = [], answer, self

    def _response(self, url):
        self.asked.append(url)
        return httpx.Response(200, content=b"%PDF-1.4", request=httpx.Request("GET", url))

    def get(self, url, **kw):
        self.asked.append(url)
        value = self.answer(url)
        kind = {"content": value} if isinstance(value, bytes) else {"json": value}
        return httpx.Response(200, request=httpx.Request("GET", url), **kind)


def test_only_an_approved_picture_is_published(tmp_path, monkeypatch, capsys):
    copy = photo_files.clean(scene())
    monkeypatch.setattr(photo_files, "candidates", lambda data, deadline: [("aaa", copy), ("bbb", copy)])
    monkeypatch.setattr(photo_files, "APPROVED", tmp_path / "ok.json")
    web, r, soon = Web(), record(1), time.monotonic() + 60
    photo_files.from_documents([r], web, tmp_path, soon)
    assert "photos" not in r and "candidata aaa" in capsys.readouterr().out
    assert not (tmp_path / "fotos").exists()  # what nobody approved is not even kept
    photo_files.from_documents([r], web, tmp_path, soon)
    assert len(web.asked) == 1  # read once
    (tmp_path / "ok.json").write_text(json.dumps({"fotos": ["bbb"]}))
    photo_files.from_documents([r], web, tmp_path, soon)
    assert r["photos"] == [photo_files.BASE + "bbb.jpg"] and photos.stage(r) == "edital"
    assert photo_files.publish([r], tmp_path, tmp_path / "out") == 1
    assert [p.name for p in (tmp_path / "out/fotos").iterdir()] == ["bbb.jpg"]


def test_a_notice_of_several_lots_is_not_read(tmp_path):
    web, same = Web(), "https://a.example/all.pdf"
    photo_files.from_documents([record(1, edital_url=same), record(2, edital_url=same)], web, tmp_path, time.monotonic() + 60)
    assert not web.asked


def image(n, lat, lon, angle, **more):
    return {"id": str(n), "computed_geometry": {"coordinates": [lon, lat]}, "computed_compass_angle": angle,
            "captured_at": n, "thumb_1024_url": f"https://m.example/{n}"} | more


def test_the_camera_must_face_the_door():
    south = DOOR[0] - 15 / 111_320
    assert photo_files.pick([image(1, south, DOOR[1], 5), image(2, south, DOOR[1], 180),
                             image(3, south - 0.001, DOOR[1], 0), image(4, south, DOOR[1], 0, is_pano=True)], DOOR)["id"] == "1"
    assert photo_files.pick([], DOOR) is None


def test_street_photos_are_copied_once_and_only_for_the_exact_door(tmp_path):
    web = Web(lambda url: jpeg(scene()) if "m.example" in url else
              {"data": [image(7, DOOR[0] - 15 / 111_320, DOOR[1], 0)]})
    geo = {"lat": DOOR[0], "lon": DOOR[1], "source": "cnefe"}
    records = [record(1, geo=geo | {"precision": "numero"}), record(2, geo=geo | {"precision": "proximo"}),
               record(3, geo=geo | {"precision": "numero"}, kind="terreno")]
    for _ in range(2):
        for r in records:
            r.pop("photos", None)
        photo_files.from_the_street(records, web, tmp_path, time.monotonic() + 60, "token")
    assert records[0]["photos"] == [photo_files.BASE + "mapillary-7.jpg"] and photos.stage(records[0]) == "rua"
    assert "photos" not in records[1] and "photos" not in records[2] and len(web.asked) == 2


def test_no_token_no_question(tmp_path, monkeypatch):
    monkeypatch.delenv("MAPILLARY_TOKEN", raising=False)
    monkeypatch.setattr(photo_files, "from_documents", lambda *a: (_ for _ in ()).throw(RuntimeError()))
    r = record(1, geo={"lat": DOOR[0], "lon": DOOR[1], "precision": "numero", "source": "cnefe"})
    web = Web()
    photos.attach([r], [], web, tmp_path, 60)  # a stage that fails leaves the next ones their turn
    assert r["photo"] == "aerea" and not web.asked


@needs_tools
def test_a_long_document_stops_with_the_run():
    with pytest.raises(TimeoutError):
        photo_files.candidates(pdf([(scene(), 240, 180)]), time.monotonic() - 1)
