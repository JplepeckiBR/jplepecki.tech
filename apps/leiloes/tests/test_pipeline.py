import json
import threading
import types

import httpx
import pytest

from screener import cli, export, registry
from screener.http import Blocked, Client, bans_ai
from screener.models import Listing

A, B = "Portella Leilões", "Rymer Leilões"


def lot(source, n, **kw):
    kw.setdefault("price_1", 100_000.0)
    kw.setdefault("date_1", "2099-01-10 12:00")
    return Listing(source, f"https://example.com/{source[0]}{n}", "t", address=f"Rua Um, {n}",
                   city="Rio de Janeiro", description="texto longo do anúncio", **kw)


def run(monkeypatch, folder, sources, *args):
    monkeypatch.setattr(cli.registry, "discover", lambda: (
        {n: (lambda c, v=v: v(c)) for n, v in sources.items()}, {}))
    monkeypatch.chdir(folder)
    return cli.main(["--saida", str(folder), "--sem-documentos", "--sem-fotos", *args])


def ok(*lots):
    return lambda client: (list(lots), len(lots), "")


def fail(client):
    raise RuntimeError("layout changed")


def load(folder, name=export.OPEN):
    return json.loads((folder / name).read_text(encoding="utf-8"))


def test_ids_survive_and_a_failing_source_keeps_its_open_listings(monkeypatch, tmp_path):
    assert run(monkeypatch, tmp_path, {A: ok(lot(A, 1), lot(A, 2)), B: ok(lot(B, 3))}) == 0
    first = load(tmp_path)
    assert "texto longo" not in (tmp_path / export.OPEN).read_text(encoding="utf-8")
    assert len((tmp_path / export.OPEN).read_text(encoding="utf-8").splitlines()) == 5  # head, one per listing, end
    ids = {r["address"]: r["id"] for r in first["listings"]}

    assert run(monkeypatch, tmp_path, {A: fail, B: ok(lot(B, 3))}) == 0
    second = load(tmp_path)
    assert {r["address"]: r["id"] for r in second["listings"]} == ids
    status = {s["name"]: s for s in second["sources"]}
    assert not status[A]["ok"] and status[A]["count"] == 2 and "layout" in status[A]["note"]


def test_zero_where_there_were_lots_is_a_failure_every_day(monkeypatch, tmp_path):
    run(monkeypatch, tmp_path, {A: ok(lot(A, 1)), B: ok(lot(B, 3))})
    for _ in range(2):
        run(monkeypatch, tmp_path, {A: ok(), B: ok(lot(B, 3))})
        assert len(load(tmp_path)["listings"]) == 2
        assert [s["ok"] for s in load(tmp_path)["sources"]] == [False, True]


def test_a_listing_that_disappears_moves_to_the_past_and_comes_back(monkeypatch, tmp_path):
    run(monkeypatch, tmp_path, {A: ok(lot(A, 1), lot(A, 2))})
    ids = {r["address"]: r["id"] for r in load(tmp_path)["listings"]}
    run(monkeypatch, tmp_path, {A: ok(lot(A, 1))})
    [gone] = load(tmp_path, export.PAST)["listings"]
    assert gone["id"] == ids["Rua Um, 2"] and gone["ended"]
    run(monkeypatch, tmp_path, {A: ok(lot(A, 1), lot(A, 2))})
    assert load(tmp_path, export.PAST)["listings"] == []
    assert {r["address"]: r["id"] for r in load(tmp_path)["listings"]} == ids


def test_a_source_left_out_with_fontes_is_kept(monkeypatch, tmp_path):
    run(monkeypatch, tmp_path, {A: ok(lot(A, 1)), B: ok(lot(B, 3))})
    run(monkeypatch, tmp_path, {A: ok(lot(A, 1)), B: fail}, "--fontes", "portella")
    assert len(load(tmp_path)["listings"]) == 2
    report = load(tmp_path, export.COVERAGE)
    assert len(report["history"]) == 2 and report["fill"]["price"] == 100.0


def test_every_source_failing_writes_nothing(monkeypatch, tmp_path):
    assert run(monkeypatch, tmp_path, {A: fail}) == 1
    assert not (tmp_path / export.OPEN).exists()


def test_registry_adapts_old_modules_and_takes_sources():
    two = types.SimpleNamespace(NAME="X", scrape=lambda c: ([], 0))
    many = types.SimpleNamespace(SITES={"Y": "", "Z": ""}, scrape=lambda c, n: ([], 1, n))
    new = types.SimpleNamespace(SOURCES={"W": lambda c: ([], 2, "")})
    assert registry.from_module(two)["X"](None) == ([], 0, "")
    assert registry.from_module(many)["Z"](None) == ([], 1, "Z")
    assert list(registry.from_module(new)) == ["W"]
    assert registry.from_module(types.SimpleNamespace()) == {}
    found, broken = registry.discover()
    assert "Caixa" in found and not broken


@pytest.mark.parametrize("robots,banned", [
    ("User-agent: ClaudeBot\nDisallow: /\n", "claudebot"),
    ("User-agent: GPTBot\nUser-agent: anthropic-ai\nDisallow: /\n\nUser-agent: *\nAllow: /", "anthropic-ai"),
    ("User-agent: *\nDisallow: /admin\n\nUser-agent: ClaudeBot\nDisallow: /private", ""),
    ("User-agent: ClaudeBot\nDisallow:\n\nUser-agent: BadBot\nDisallow: /", ""),
])
def test_ai_crawler_rules(robots, banned):
    assert bans_ai(robots) == banned


def fake_client(tmp_path, robots, body=b"%PDF-1.4"):
    client = Client(cache_dir=tmp_path, delay=0)
    client.http = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(
        200, content=robots if r.url.path == "/robots.txt" else body)))
    return client


def test_get_bytes_is_cached_and_respects_robots(tmp_path):
    client = fake_client(tmp_path, b"User-agent: *\nAllow: /")
    assert client.get_bytes("https://pdf.example/a.pdf") == b"%PDF-1.4"
    client.http = None  # a second read must come from the cache
    assert client.get_bytes("https://pdf.example/a.pdf") == b"%PDF-1.4"
    with pytest.raises(Blocked):
        fake_client(tmp_path, b"User-agent: *\nDisallow: /").get_bytes("https://no.example/a.pdf")


def test_rules_for_named_ai_crawlers_only_are_noted_and_others_still_hold(tmp_path):
    client = fake_client(tmp_path, b"User-agent: Claude-Web\nDisallow: /\n\nUser-agent: *\nDisallow: /private/")
    assert client.get_bytes("https://named.example/a.pdf") == b"%PDF-1.4"
    assert client.names_ai == {"named.example": "claude-web"}
    with pytest.raises(Blocked):
        client.get_bytes("https://named.example/private/a.pdf")


N = "Sindicato dos Leiloeiros RJ"


def test_an_undated_notice_does_not_stay_open_forever(monkeypatch, tmp_path):
    undated, direct = lot(N, 1, date_1=""), lot(A, 2, date_1="", direct_sale=1)
    catalogue = lot(A, 3, date_1="")  # still on the seller's own site: stays open
    run(monkeypatch, tmp_path, {N: ok(undated), A: ok(direct, catalogue)})
    assert len(load(tmp_path)["listings"]) == 3
    for name in (export.OPEN, export.PAST):  # as if first seen long ago
        path = tmp_path / name
        path.write_text(path.read_text(encoding="utf-8").replace(
            f'"first_seen":"{load(tmp_path)["listings"][0]["first_seen"]}"', '"first_seen":"2026-01-01"'),
            encoding="utf-8")
    for _ in range(2):
        run(monkeypatch, tmp_path, {N: ok(undated), A: ok(direct, catalogue)})
        assert sorted(r["sale"] for r in load(tmp_path)["listings"]) == ["leilao", "venda_direta"]
        [gone] = load(tmp_path, export.PAST)["listings"]
        assert gone["first_seen"] == "2026-01-01"


def test_occupied_listings_are_published(monkeypatch, tmp_path):
    run(monkeypatch, tmp_path, {A: ok(lot(A, 1, occupancy="ocupado"))})
    assert load(tmp_path)["listings"][0]["occupancy"] == "ocupado"


def caixa(made, *lots):
    return lambda client: (list(lots), len(lots), f"arquivo da Caixa de {made}")


def test_an_older_caixa_file_never_replaces_a_newer_list(monkeypatch, tmp_path):
    def today(made, n):
        run(monkeypatch, tmp_path, {A: ok(lot(A, 9)), "Caixa": caixa(made, lot("Caixa", n))})
        data = load(tmp_path)
        return data, sorted(r["address"] for r in data["listings"])

    today("23/12/2026", 1)
    data, addresses = today("21/12/2026", 2)
    assert data["caixa_date"] == "2026-12-23" and addresses == ["Rua Um, 1", "Rua Um, 9"]
    assert not {s["name"]: s for s in data["sources"]}["Caixa"]["ok"]
    assert today("24/12/2026", 2)[1] == ["Rua Um, 2", "Rua Um, 9"]


def test_suspended_sales_leave_the_open_list_with_a_note(monkeypatch, tmp_path):
    def suspended(client):
        raise Blocked("a Emgea suspendeu as ofertas")

    run(monkeypatch, tmp_path, {A: ok(lot(A, 1)), "Emgea": ok(lot("Emgea", 2))})
    assert run(monkeypatch, tmp_path, {A: ok(lot(A, 1)), "Emgea": suspended}) == 0
    assert len(load(tmp_path)["listings"]) == 1
    assert "suspendeu" in {s["name"]: s for s in load(tmp_path)["sources"]}["Emgea"]["note"]


def test_post_follows_robots_and_is_not_cached(tmp_path):
    client = fake_client(tmp_path, b"User-agent: *\nDisallow: /no", body=b"ok")
    assert client.post("https://form.example/yes", {"a": 1}) == "ok"
    assert client._allowed("https://form.example/yes") and not client._allowed("https://form.example/no")
    with pytest.raises(Blocked):
        client.post("https://form.example/no", {})
    assert not list(tmp_path.iterdir())


def test_a_record_absorbed_by_a_merge_does_not_show_as_finished(monkeypatch, tmp_path):
    a, b = lot(A, 1), lot(B, 1, price_1=90_000.0)
    run(monkeypatch, tmp_path, {A: ok(a), B: ok(b)})
    assert len(load(tmp_path)["listings"]) == 2  # nothing says they are one property
    a.area_private = b.area_private = 50
    a.appraisal = b.appraisal = 200_000
    run(monkeypatch, tmp_path, {A: ok(a), B: ok(b)})
    assert len(load(tmp_path)["listings"]) == 1 and load(tmp_path, export.PAST)["listings"] == []


@pytest.mark.parametrize("listed", [200_000.0, 199_999.63])  # the bank has cents, the auctioneer rounds to the real
def test_a_failing_auctioneer_keeps_its_rounds_on_the_bank_record(monkeypatch, tmp_path, listed):
    bank = {"bank_ref": "123", "price_1": listed, "date_1": ""}
    b = lot(B, 1, bank_ref="123", price_1=200_000.0, price_2=150_000.0, date_2="2099-01-20 12:00")
    run(monkeypatch, tmp_path, {A: ok(lot(A, 1, **bank)), B: ok(b)})
    (before,) = load(tmp_path)["listings"]
    for _ in range(2):  # the second day has only what the first one saved
        run(monkeypatch, tmp_path, {A: ok(lot(A, 1, **bank)), B: fail})
        (after,) = load(tmp_path)["listings"]
        assert (after["rounds"], after["price"], after["price_round"]) == (
            before["rounds"], 150_000.0, before["price_round"])
    # A new price at the bank may be another auction, so the old dates no longer hold.
    run(monkeypatch, tmp_path, {A: ok(lot(A, 1, **{**bank, "price_1": 120_000.0})), B: fail})
    (after,) = load(tmp_path)["listings"]
    assert after["price"] == 120_000.0 and not any(r.get("date") for r in after["rounds"])


def test_a_refused_robots_txt_is_said_so(tmp_path):
    client = Client(tmp_path, delay=0)
    client.http = httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(403)))
    with pytest.raises(Blocked, match="HTTP 403"):
        client.get("https://example.com/a")


def test_the_extras_share_what_is_left_of_the_run(monkeypatch):
    monkeypatch.setenv("LEILOES_RUN_SECONDS", "100")
    now = cli.time.monotonic()
    assert cli.time_left(now, 30) == 30
    assert 9 < cli.time_left(now - 90, 30) <= 10
    assert cli.time_left(now - 200, 30) < 0


def test_a_failing_extra_still_publishes(monkeypatch, tmp_path):
    from screener import geocode, photos

    def broken(*args):
        raise RuntimeError("no network")
    monkeypatch.setattr(geocode, "attach", broken)
    monkeypatch.setattr(photos, "attach", broken)
    monkeypatch.setattr(cli.registry, "discover", lambda: ({A: ok(lot(A, 1))}, {}))
    monkeypatch.chdir(tmp_path)
    assert cli.main(["--saida", str(tmp_path), "--sem-documentos"]) == 0
    assert len(load(tmp_path)["listings"]) == 1


def test_a_stage_that_never_ends_is_left_behind_and_changes_nothing(monkeypatch):
    monkeypatch.setattr(cli, "OVERRUN", 0.2)
    free, late = threading.Event(), []

    def stuck(module, records, seconds):
        records[0]["geo"] = "half done"
        free.wait(20)
        late.append(records)
    records, module = [{"id": "a"}], types.SimpleNamespace()
    monkeypatch.setattr(cli.importlib, "import_module", lambda name: module)
    cli.extra("geocode", records, stuck, lambda m: 0.1, cli.time.monotonic())
    free.set()
    assert records == [{"id": "a"}]
    cli.extra("geocode", records, lambda m, r, s: r[0].update(geo=1), lambda m: 5, cli.time.monotonic())
    assert records == [{"id": "a", "geo": 1}]


def test_photo_counts_and_missing_ads_each_reach_their_own_field(monkeypatch, tmp_path):
    from screener import geocode, photos
    cities = []
    monkeypatch.setattr(geocode, "attach", lambda records, *a: cities.extend(r["city"] for r in records))
    monkeypatch.setattr(photos, "attach", lambda *a: {"checked": {"ok": 1}})
    monkeypatch.setattr(export, "confirm_missing", lambda listings, previous: (listings, ["https://example.com/x"]))
    x = lot(A, 1)
    x.city = "RIO DE JANEIRO"
    monkeypatch.setattr(cli.registry, "discover", lambda: ({A: ok(x)}, {}))
    monkeypatch.chdir(tmp_path)
    assert cli.main(["--saida", str(tmp_path), "--sem-documentos"]) == 0
    report = json.loads((tmp_path / export.COVERAGE).read_text())
    assert report["photos"]["checked"] == {"ok": 1}
    assert report["photos"]["stages"] == report["history"][-1]["photos"] == {"nenhuma": 1}
    assert report["missing_ads"] == ["https://example.com/x"]
    assert cities == ["Rio de Janeiro"]  # put right before the addresses are looked up
