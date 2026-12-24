import json

from screener import documents, export

from test_documents import SINGLE, Fake, listing

URL = "https://example.com/m.pdf"
PAGE = "https://example.com/1"
OLD = {"id": "a" * 12, "first_seen": "2027-01-01", "kind": "apartamento", "address": "Rua das Amostras, 1",
       "city": "Rio de Janeiro", "sale": "leilao", "registry_url": URL, "cartorio": "9º Ofício", "matricula": "100",
       "debts": {"iptu": "vendedor"}, "sources": [{"name": "Franco Leilões", "url": PAGE}],
       "origin": {"cartorio": "matricula", "matricula": "matricula", "debts": "matricula"}}


def today(tmp_path, unread, rules=documents.VERSION, **new):
    (tmp_path / export.COVERAGE).write_text(json.dumps({"rules": rules}), encoding="utf-8")
    (tmp_path / export.OPEN).write_text(json.dumps({"listings": [OLD]}), encoding="utf-8")
    record = {"kind": "apartamento", "address": "Rua das Amostras, 1", "city": "Rio de Janeiro", "sale": "leilao",
              "registry_url": URL, "sources": [{"name": "Franco Leilões", "url": PAGE}]} | new
    [out], _ = export.assemble([record], [], tmp_path, {"Franco Leilões": {"ok": True}}, "2027-01-02 10:00", unread)
    return out


def test_an_unread_document_keeps_what_it_said_before(tmp_path):
    out = today(tmp_path, {(URL, PAGE)})
    assert (out["cartorio"], out["matricula"], out["debts"]) == ("9º Ofício", "100", {"iptu": "vendedor"})
    assert out["origin"] == OLD["origin"]


def test_debts_read_under_older_rules_are_not_kept(tmp_path):
    out = today(tmp_path, {(URL, PAGE)}, rules=documents.VERSION - 1)
    assert "debts" not in out and out["matricula"] == "100"


def test_a_read_document_or_a_new_one_replaces_it(tmp_path):
    assert "cartorio" not in today(tmp_path, set())
    assert "cartorio" not in today(tmp_path, {(URL, PAGE)}, registry_url="https://example.com/other.pdf")
    assert today(tmp_path, {(URL, PAGE)}, cartorio="2º Ofício")["cartorio"] == "2º Ofício"


def test_enrich_names_the_documents_it_could_not_read(tmp_path):
    class Broken(Fake):
        def get_bytes(self, url):
            if url.endswith("bad"):
                raise ValueError("boom")
            return super().get_bytes(url)

    bad = listing(edital_url="https://example.com/bad")
    good = listing(url="https://example.com/2", edital_url="https://example.com/good")
    client = Broken(f"<body>{SINGLE}</body>")
    assert documents.enrich([bad, good], client, tmp_path) == {("https://example.com/bad", bad.url)}
    # still unread on the next run, when the failure is remembered and not retried
    assert documents.enrich([bad, good], client, tmp_path) == {("https://example.com/bad", bad.url)}


def test_a_record_that_joins_two_keeps_the_older_id():
    old = [{"id": "new0", "first_seen": "2027-01-02", "sources": [{"name": "A", "url": "https://a.example/1"}]},
           {"id": "old0", "first_seen": "2027-01-01", "sources": [{"name": "B", "url": "https://b.example/2"}]}]
    record = {"sources": old[0]["sources"] + old[1]["sources"]}
    export.identify([record], old, "2027-01-03")
    assert record["id"] == "old0"


def test_an_open_record_keeps_its_id_over_an_older_finished_one():
    old = [{"id": "open", "first_seen": "2027-01-02", "matricula": "5", "city": "Rio de Janeiro",
            "sources": [{"name": "A", "url": "https://a.example/1"}]},
           {"id": "done", "first_seen": "2027-01-01", "ended": "2027-01-01", "matricula": "5",
            "city": "Rio de Janeiro", "sources": [{"name": "B", "url": "https://b.example/2"}]}]
    record = {"matricula": "5", "city": "Rio de Janeiro", "sources": [{"name": "A", "url": "https://a.example/1"},
                                                                      {"name": "B", "url": "https://b.example/2"}]}
    export.identify([record], old, "2027-01-03")
    assert record["id"] == "open"


def test_a_kept_value_records_when_it_was_read_and_expires(tmp_path):
    assert today(tmp_path, {(URL, PAGE)})["kept"] == {"matricula": "2027-01-02"}
    for read_on, kept in (("2026-12-03", True), ("2026-12-02", False)):
        (tmp_path / export.OPEN).write_text(json.dumps({"listings": [OLD | {"kept": {"matricula": read_on}}]}),
                                            encoding="utf-8")
        record = {"registry_url": URL, "sources": OLD["sources"], "city": "Rio de Janeiro", "sale": "leilao",
                  "kind": "apartamento", "address": "Rua das Amostras, 1"}
        [out], _ = export.assemble([record], [], tmp_path, {"Franco Leilões": {"ok": True}}, "2027-01-02 10:00",
                                   {(URL, PAGE)})
        assert ("cartorio" in out) == kept


def test_a_document_that_is_gone_keeps_nothing(tmp_path):
    class Gone(Fake):
        def get_bytes(self, url):
            raise documents.Missing(url)

    x = listing(edital_url="https://example.com/e")
    assert documents.enrich([x], Gone(""), tmp_path) == set()
    assert documents.enrich([x], Gone(""), tmp_path) == set()
