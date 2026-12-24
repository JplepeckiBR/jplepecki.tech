import json

import httpx
import pytest

from screener import cli, export, guard, photos
from screener.http import Missing
from test_photos import Web, picture, record

AD = "https://a.example/foto1.jpg"
PLACED = {"geo": {"lat": -22.98, "lon": -43.21, "precision": "numero", "source": "cnefe"}}


def refresh(folder, today, yesterday, pages, report=None, past=(), answered=("Site",), stage=True):
    """The second of two refreshes. Returns what cobertura.json says of its photos."""
    g, pictures = guard.Guard(yesterday, report or {}), {}
    g.restore(today, list(past))
    if stage:
        pictures = photos.attach(today, list(past), Web(pages), folder, 60)
    g.finish(today, folder, pictures, set(answered))
    return pictures


def test_a_photo_stays_when_the_ad_is_read_without_it(tmp_path):
    r = record(1)
    report = refresh(tmp_path, [r], [record(1, AD, photos_illustrative=[AD])], {AD: picture()})
    assert report["lost"] == {} and report["restored"] == ["r1"] and report["stages"] == {"ilustrativa": 1}
    assert r["photos"] == [AD] and r["photos_illustrative"] == [AD] and r["photo"] == "ilustrativa"


def test_a_site_that_does_not_answer_does_not_cost_the_photo(tmp_path):
    r = record(1)
    assert refresh(tmp_path, [r], [record(1, AD)], {AD: httpx.ReadTimeout("slow")})["lost"] == {}
    assert r["photos"] == [AD]


def test_a_photo_stage_that_failed_neither_costs_the_photo_nor_hides_a_loss(tmp_path):
    kept, gone = record(1), record(2, sources=[{"name": "Site", "url": "https://a.example/other"}])
    report = refresh(tmp_path, [kept, gone], [record(1, AD), record(2, "https://a.example/2.jpg")], {}, stage=False)
    assert kept["photos"] == [AD] and kept["photo"] == "anuncio"
    assert report["lost"] == {"r2": "anúncio trocado"} and report["stages"] == {"anuncio": 1, "nenhuma": 1}


@pytest.mark.parametrize("answer, reason", [
    (Missing("404"), "link morto"), (picture(flat=True), "imagem recusada")])
def test_a_photo_that_goes_leaves_its_reason(tmp_path, answer, reason):
    for r in (record(1), record(1, AD)):  # whether the ad still names it or not
        report = refresh(tmp_path / str(len(r)), [r], [record(1, AD)], {AD: answer})
        assert report["lost"] == {"r1": reason} and report["restored"] == []
        assert "photos" not in r and r["photo"] == "nenhuma"


def test_a_file_that_became_a_placeholder_leaves_its_reason(tmp_path):
    links = [f"https://a.example/{n}.jpg" for n in range(3)]
    old, today = ([record(n, u) for n, u in enumerate(links, 1)] for _ in range(2))
    assert set(refresh(tmp_path, today, old, {u: picture() for u in links})["lost"].values()) == {"imagem recusada"}


@pytest.mark.parametrize("now", [["https://b.example/7"], ["https://a.example/1"]])
def test_no_photo_comes_back_once_one_of_its_ads_is_gone(tmp_path, now):
    """A wrong merge undone: the photo may be the other property's."""
    merged = record(1, AD, sources=[{"name": "Site", "url": "https://a.example/1"}, {"name": "Outro", "url": "https://c.example/9"}])
    r = record(1, sources=[{"name": "Site", "url": u} for u in now])
    # One dead link beside a good one does not hide the real reason.
    merged["photos"].append("https://a.example/dead.jpg")
    refresh(tmp_path, [record(5, "https://a.example/dead.jpg")], [], {})
    assert refresh(tmp_path, [r], [merged], {AD: picture()})["lost"] == {"r1": "anúncio trocado"}
    assert "photos" not in r


def test_a_photo_another_record_shows_does_not_come_back(tmp_path):
    r = record(1)
    assert refresh(tmp_path, [r, record(2, AD)], [record(1, AD)], {AD: picture()})["lost"] == {"r1": "de outro imóvel"}
    assert refresh(tmp_path, [r := record(1)], [record(1, AD)], {AD: picture()}, past=[record(3, AD)])["restored"] == []


def test_a_photo_our_own_rules_refuse_does_not_come_back(tmp_path):
    banned = "https://a.example/sem-foto.jpg"
    assert refresh(tmp_path, [record(1)], [record(1, banned)], {banned: picture()})["lost"] == {"r1": "filtro"}


def test_the_ads_new_photos_replace_the_old_ones(tmp_path):
    new = "https://a.example/nova.jpg"
    r = record(1, new)
    assert refresh(tmp_path, [r], [record(1, AD)], {AD: picture(), new: picture()})["lost"] == {}
    assert r["photos"] == [new]


def test_falling_back_to_the_aerial_view_or_losing_it_is_logged_too(tmp_path):
    fell, blind, gained = record(1, AD, **PLACED), record(2), record(3, **PLACED)
    before = [record(1, AD, **PLACED), record(2, **PLACED), record(3)]
    assert refresh(tmp_path, [fell, blind, gained], before, {})["lost"] == {"r1": "link morto", "r2": "posição"}
    assert [r["photo"] for r in (fell, blind, gained)] == ["aerea", "nenhuma", "aerea"]


@pytest.mark.parametrize("where, reason", [("outro_site", "emprestada"), ("rua", "rua")])
def test_a_photo_not_from_the_ad_that_goes_is_logged(tmp_path, where, reason):
    old = record(1, AD, photo_sources={AD: where})
    assert refresh(tmp_path, [record(1)], [old], {AD: picture()})["lost"] == {"r1": reason}


def test_after_a_scraper_stops_taking_wrong_photos_they_do_not_come_back(tmp_path, monkeypatch):
    first = refresh(tmp_path, [record(1, AD)], [], {AD: picture()})
    monkeypatch.setattr(guard, "READING", guard.READING + 1)
    for answered in ((), ("Site",)):  # the source is down on the first run after the change
        report = refresh(tmp_path, [record(1)], [record(1, AD)], {AD: picture()}, report=first, answered=answered)
        assert report["lost"] == {"r1": "leitura nova"}
        first = report
    r = record(1)
    assert refresh(tmp_path, [r], [record(1, AD)], {AD: picture()}, report=first)["restored"] == ["r1"]


def test_an_odd_old_record_does_not_stop_the_run(tmp_path):
    odd = record(1, AD, sources=[{"name": "Site"}], photo_sources=None, photos_illustrative=None, geo=None)
    assert refresh(tmp_path, [record(1), record(2)], [odd, {"photos": [AD]}], {})["lost"] == {"r1": "anúncio trocado"}


def test_a_listing_that_was_merged_or_finished_is_not_a_loss(tmp_path):
    assert refresh(tmp_path, [record(2)], [record(1, AD), record(2)], {})["lost"] == {}


def test_a_whole_run_keeps_the_photo_even_when_the_photo_stage_breaks(tmp_path, monkeypatch):
    from test_pipeline import A, lot, ok
    x = lot(A, 1)
    x.photos = [AD]
    monkeypatch.setattr(cli.registry, "discover", lambda: ({A: ok(x)}, {}))
    monkeypatch.setattr(export, "confirm_missing", lambda listings, previous: (listings, []))
    monkeypatch.setattr("screener.geocode.attach", lambda *a: None)
    monkeypatch.setattr(photos, "attach", lambda *a: 1 / 0)
    monkeypatch.chdir(tmp_path)
    for links in ([AD], []):
        x.photos = links
        assert cli.main(["--saida", str(tmp_path), "--sem-documentos"]) == 0
        (published,) = json.loads((tmp_path / export.OPEN).read_text())["listings"]
        assert published["photos"] == [AD] and published["photo"] == "anuncio"
    report = json.loads((tmp_path / export.COVERAGE).read_text())["photos"]
    assert report["restored"] == [published["id"]] and report["lost"] == {} and report["reading"] == {A: 1}
