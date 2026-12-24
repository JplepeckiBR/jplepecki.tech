import io
import threading
import time

import httpx
import pytest
from PIL import Image

from screener import photos
from screener.http import Blocked, Client, Missing

CAIXA = "https://venda-imoveis.caixa.gov.br/fotos/F{}21.jpg"


def picture(width=640, height=480, seed=1, flat=False):
    image = Image.new("RGB", (width, height), (200, 200, 200))
    if not flat:
        for x in range(0, width, 8):
            image.paste(((x * seed) % 255, (x * 3) % 255, 90), (x, 0, x + 4, height))
    out = io.BytesIO()
    image.save(out, "JPEG")
    return out.getvalue()


class Web:
    def __init__(self, pages):
        self.pages, self.asked = pages, []

    def picture(self, url):
        self.asked.append(url)
        found = self.pages.get(url, Missing(url))
        if isinstance(found, Exception):
            raise found
        return found


def record(n, *links, address=None, **more):
    base = {"id": f"r{n}", "kind": "apartamento", "city": "Rio de Janeiro", "neighbourhood": "Tijuca",
            "address": address or f"Rua {n * 7}, {n}", "sources": [{"name": "Site", "url": f"https://a.example/{n}"}]}
    return base | ({"photos": list(links)} if links else {}) | more


def attach(records, web, folder, past=(), seconds=60):
    return photos.attach(records, list(past), web, folder, seconds)


@pytest.mark.parametrize("data, verdict", [
    (picture(), "ok"), (picture(150, 150), "ok"), (picture(150, 100), "bad"), (picture(1200, 200), "bad"), (picture(flat=True), "bad"),
    (b"", "bad"), (picture()[:300], "bad")])
def test_what_counts_as_a_picture(data, verdict):
    assert photos.judge(data) == verdict


def test_a_dead_link_gives_way_to_the_next_and_is_not_asked_again(tmp_path):
    web = Web({"https://a.example/2.jpg": picture()})
    r = record(1, "https://a.example/1.jpg", "https://a.example/2.jpg", "https://a.example/3.jpg")
    attach([r], web, tmp_path)
    assert r["photos"] == ["https://a.example/2.jpg", "https://a.example/3.jpg"] and r["photo"] == "anuncio"
    again = record(1, "https://a.example/1.jpg", "https://a.example/2.jpg")
    before = len(web.asked)
    attach([again], web, tmp_path)
    assert again["photos"] == ["https://a.example/2.jpg"] and len(web.asked) == before


@pytest.mark.parametrize("answer", [Blocked("403"), httpx.ReadTimeout("slow"), ValueError("a web page")])
def test_a_refusal_or_a_slow_server_does_not_condemn_the_photo(tmp_path, answer):
    r = record(1, "https://a.example/1.jpg")
    report = attach([r], Web({"https://a.example/1.jpg": answer}), tmp_path)
    assert r["photos"] == ["https://a.example/1.jpg"] and report["verified"] == 0


def test_a_site_that_refused_is_left_alone(tmp_path):
    web = Web({f"https://a.example/{n}.jpg": Blocked("403") for n in range(5)})
    attach([record(n, f"https://a.example/{n}.jpg") for n in range(5)], web, tmp_path)
    assert len(web.asked) == 1


def test_the_same_file_under_many_addresses_is_a_placeholder(tmp_path):
    links = [f"https://a.example/{n}.jpg" for n in range(4)]
    web = Web({u: picture() for u in links[:3]} | {links[3]: picture(seed=5)})
    records = [record(n, u) for n, u in enumerate(links, 1)]
    attach(records, web, tmp_path)
    assert ["photos" in r for r in records] == [False, False, False, True]


def test_rooms_of_one_building_may_share_a_photo(tmp_path):
    links = [f"https://a.example/{n}.jpg" for n in range(4)]
    records = [record(n, u, address=f"Rua da Quitanda, 199, Sala {n}") for n, u in enumerate(links, 1)]
    attach(records, Web({u: picture() for u in links}), tmp_path)
    assert all(r["photos"] for r in records)


def test_a_finished_ad_of_the_same_unit_lends_its_photos(tmp_path):
    where = "Rua Dona Maria, 71, Apto 302"
    old = record(9, "https://b.example/1.jpg", address=where)
    r, other_unit = record(1, address=where), record(2, address="Rua Dona Maria, 71, Apto 303")
    attach([r, other_unit], Web({"https://b.example/1.jpg": picture()}), tmp_path, [old])
    assert r["photos"] == ["https://b.example/1.jpg"] and r["photo"] == "outro_site"
    assert r["photo_sources"] == {"https://b.example/1.jpg": "outro_site"}
    assert "photos" not in other_unit  # an auctioneer's photos may show the rooms of 302


def test_the_same_matricula_counts_and_another_one_does_not(tmp_path):
    web = Web({"https://b.example/1.jpg": picture()})
    old = record(9, "https://b.example/1.jpg", address="Rua A", matricula="12345", cartorio="9º Ofício")
    same = record(1, address="Rua B", matricula="12345", cartorio="9º Ofício")
    another = record(2, address="Rua A", matricula="54321", cartorio="9º Ofício")
    attach([same, another], web, tmp_path, [old])
    assert same["photo"] == "outro_site" and another["photo"] == "nenhuma"


def test_the_building_is_shown_only_from_caixas_street_photo(tmp_path):
    neighbour = record(9, CAIXA.format(1), address="Rua Dona Maria, 71, Apto 101")
    r = record(1, address="Rua Dona Maria, 71, Apto 302")
    house = record(2, address="Rua Dona Maria, 71", kind="casa")
    elsewhere = record(3, address="Rua Dona Maria, 71, Apto 302", city="Niterói")
    attach([neighbour, r, house, elsewhere], Web({CAIXA.format(1): picture()}), tmp_path)
    assert r["photo"] == "predio" and r["photos"] == [CAIXA.format(1)]
    assert "photos" not in house and "photos" not in elsewhere


def test_an_illustrative_photo_is_said_and_never_lent(tmp_path):
    url, where = "https://b.example/1.jpg", "Rua Dona Maria, 71, Apto 302"
    old = record(9, url, address=where, photos_illustrative=[url])
    r = record(1, address=where)
    attach([r, old], Web({url: picture()}), tmp_path)
    assert old["photo"] == "ilustrativa" and "photos" not in r


def test_a_lent_photo_is_worked_out_again_on_the_next_run(tmp_path):
    url = "https://b.example/1.jpg"
    r = record(1, url, photo_sources={url: "outro_site"}, photo="outro_site")
    attach([r], Web({url: picture()}), tmp_path)
    assert "photos" not in r and "photo_sources" not in r and r["photo"] == "nenhuma"


def test_the_aerial_view_needs_better_than_the_neighbourhood(tmp_path):
    spot = {"lat": -22.9, "lon": -43.2, "source": "cnefe"}
    records = [record(n, geo=spot | {"precision": p}) for n, p in enumerate(("numero", "rua", "bairro"), 1)]
    report = attach(records, Web({}), tmp_path)
    assert [r["photo"] for r in records] == ["aerea", "aerea", "nenhuma"]
    assert report["stages"] == {"aerea": 2, "nenhuma": 1}


def test_out_of_time_keeps_the_links_unchecked(tmp_path):
    web = Web({})
    r = record(1, "https://a.example/1.jpg")
    attach([r], web, tmp_path, seconds=-1)
    assert r["photos"] and not web.asked


def test_an_old_verdict_is_checked_again(tmp_path):
    url = "https://a.example/1.jpg"
    checker = photos.Checker(Web({url: picture()}), tmp_path / "v.json", time.monotonic() + 60)
    checker.known[photos.key(url)] = ["dead", int(time.time()) - 4 * 86400, ""]
    r = record(1, url)
    photos.check_ads([r], checker)
    assert r["photos"] == [url] and checker.verdict(url) == "ok"


def test_a_parent_matricula_does_not_lend_photos_across_streets(tmp_path):
    url = "https://b.example/1.jpg"
    old = record(9, url, address="Rua Alfa, 10", matricula="2616", city="Tanguá")
    lot = record(1, address="Rua Beta, 20", matricula="2616", city="Tanguá")
    next_door = record(2, address="Rua Alfa, 12", matricula="2616", city="Tanguá")
    attach([lot, next_door], Web({url: picture()}), tmp_path, [old])
    assert "photos" not in lot and "photos" not in next_door


def test_a_placeholder_does_not_come_back_through_a_finished_ad(tmp_path):
    links = [f"https://a.example/{n}.jpg" for n in range(4)]
    records = [record(n, u) for n, u in enumerate(links[:3], 1)]
    old = record(9, links[3], address=records[0]["address"] + ", Apto 1", complement="Apto 1")
    records[0]["address"] = old["address"]
    attach(records, Web({u: picture() for u in links}), tmp_path, [old])
    assert not any("photos" in r for r in records)


def test_a_stuck_host_does_not_hold_up_the_rest(tmp_path, monkeypatch):
    monkeypatch.setattr(photos, "GRACE", 0.1)
    free = threading.Event()

    class Stuck(Web):
        def picture(self, url):
            if "stuck" in url:
                free.wait(20)
            return super().picture(url)
    web = Stuck({"https://stuck.example/1.jpg": picture(), "https://a.example/2.jpg": picture()})
    records = [record(1, "https://stuck.example/1.jpg"), record(2, "https://a.example/2.jpg")]
    started = time.monotonic()
    report = attach(records, web, tmp_path, seconds=0.5)
    free.set()
    assert time.monotonic() - started < 5 and report["verified"] == 1 and all(r["photos"] for r in records)


def served(monkeypatch, tmp_path, handler):
    client = Client(tmp_path / "http", delay=0)
    client.http = httpx.Client(transport=httpx.MockTransport(handler))
    return client


def test_a_bot_check_or_a_web_page_is_not_a_bad_photo(monkeypatch, tmp_path):
    pages = {"/1.jpg": b"<html><head><title>Radware Bot Manager</title>", "/2.jpg": b"\xef\xbb\xbf<!DOCTYPE html><html>login</html>"}
    asked = []

    def handler(request):
        asked.append(request.url.path)
        return httpx.Response(200, content=pages.get(request.url.path, b""))
    links = [f"https://photos.example/{n}.jpg" for n in (2, 1, 1)]
    records = [record(1, links[0]), record(2, links[1]), record(3, links[2] + "?again")]
    attach(records, served(monkeypatch, tmp_path, handler), tmp_path)
    assert all(r["photos"] for r in records)
    assert [p for p in asked if p != "/robots.txt"] == ["/2.jpg", "/1.jpg"]  # refused once, then left alone


def test_a_trickling_photo_is_cut_off(monkeypatch, tmp_path):
    size = [100]

    def drip():
        for _ in range(200):
            time.sleep(0.02)
            yield b"x" * size[0]

    def handler(request):
        return httpx.Response(404) if "robots" in request.url.path else httpx.Response(200, content=drip())
    client = served(monkeypatch, tmp_path, handler)
    started = time.monotonic()
    with pytest.raises(ValueError):
        client.picture("https://drip.example/1.jpg", seconds=0.3)
    size[0] = 70_000
    with pytest.raises(ValueError):
        client.picture("https://drip.example/2.jpg", max_bytes=100_000)
    assert time.monotonic() - started < 3


# ---------------------------------------------------------------- between two refreshes

AD = "https://a.example/foto1.jpg"


def refresh(folder, today, yesterday, pages):
    """What the second of two refreshes says about pictures that went away."""
    return photos.attach(today, [], Web(pages), folder, 60, before=yesterday)["lost"]


def test_a_photo_stays_when_the_ad_is_read_without_it(tmp_path):
    old = record(1, AD, photos_illustrative=[AD])
    r = record(1)
    assert refresh(tmp_path, [r], [old], {AD: picture()}) == {}
    assert r["photos"] == [AD] and r["photos_illustrative"] == [AD] and r["photo"] == "ilustrativa"


def test_a_site_that_does_not_answer_does_not_cost_the_photo(tmp_path):
    r = record(1)
    assert refresh(tmp_path, [r], [record(1, AD)], {AD: httpx.ReadTimeout("slow")}) == {}
    assert r["photos"] == [AD]


@pytest.mark.parametrize("answer, reason", [
    (Missing("404"), "link morto"), (picture(flat=True), "imagem recusada")])
def test_a_photo_that_goes_leaves_its_reason(tmp_path, answer, reason):
    for r in (record(1), record(1, AD)):  # whether the ad still names it or not
        assert refresh(tmp_path / str(len(r)), [r], [record(1, AD)], {AD: answer}) == {"r1": reason}
        assert "photos" not in r and r["photo"] == "nenhuma"


def test_a_file_that_became_a_placeholder_leaves_its_reason(tmp_path):
    links = [f"https://a.example/{n}.jpg" for n in range(3)]
    old = [record(n, u) for n, u in enumerate(links, 1)]
    today = [record(n, u) for n, u in enumerate(links, 1)]
    assert set(refresh(tmp_path, today, old, {u: picture() for u in links}).values()) == {"imagem recusada"}


def test_a_photo_of_an_ad_that_is_no_longer_a_source_does_not_come_back(tmp_path):
    r = record(1, sources=[{"name": "Outro", "url": "https://b.example/7"}])
    assert refresh(tmp_path, [r], [record(1, AD)], {AD: picture()}) == {"r1": "anúncio trocado"}
    assert "photos" not in r


def test_a_photo_our_own_rules_refuse_does_not_come_back(tmp_path):
    banned = "https://a.example/sem-foto.jpg"
    r = record(1)
    assert refresh(tmp_path, [r], [record(1, banned)], {banned: picture()}) == {"r1": "filtro"}


def test_the_ads_new_photos_replace_the_old_ones(tmp_path):
    new = "https://a.example/nova.jpg"
    r = record(1, new)
    assert refresh(tmp_path, [r], [record(1, AD)], {AD: picture(), new: picture()}) == {}
    assert r["photos"] == [new]


def test_falling_back_to_the_aerial_view_or_losing_it_is_logged_too(tmp_path):
    placed = {"geo": {"lat": -22.98, "lon": -43.21, "precision": "numero", "source": "cnefe"}}
    fell, blind, gained = record(1, AD, **placed), record(2), record(3, **placed)
    before = [record(1, AD, **placed), record(2, **placed), record(3)]
    assert refresh(tmp_path, [fell, blind, gained], before, {}) == {"r1": "link morto", "r2": "posição"}
    assert [r["photo"] for r in (fell, blind, gained)] == ["aerea", "nenhuma", "aerea"]


def test_a_lent_photo_that_is_no_longer_lent_is_logged(tmp_path):
    old = record(1, AD, photo_sources={AD: "outro_site"})
    r = record(1)
    assert refresh(tmp_path, [r], [old], {AD: picture()}) == {"r1": "emprestada"}


def test_after_a_scraper_stops_taking_wrong_photos_they_do_not_come_back(tmp_path, monkeypatch):
    refresh(tmp_path, [record(1, AD)], [], {AD: picture()})
    monkeypatch.setattr(photos, "READING", photos.READING + 1)
    r = record(1)
    assert refresh(tmp_path, [r], [record(1, AD)], {AD: picture()}) == {"r1": "leitura nova"}
    assert "photos" not in r
