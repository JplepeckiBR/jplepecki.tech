"""Run every scraper, merge what they find and write the page's data files."""
import argparse
import copy
import importlib
import os
import re
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import dedupe, export, registry, text
from .http import Blocked, Client

CACHE = Path("data/cache")
RUN_SECONDS = 14_400  # env LEILOES_RUN_SECONDS
OVERRUN = 180  # seconds a stage may need to wind up after its time


def report_error(where: str, e: Exception) -> None:
    """The run's log is public, so the message is scrubbed; a parser error may quote the page."""
    frames = "".join(traceback.format_tb(e.__traceback__))
    print(f"{where}: {type(e).__name__}: {dedupe.scrub(str(e))}\n{frames}", flush=True)


def optional(name: str, call) -> None:
    """Run a step from a module that may not be there; its failure never stops the run."""
    try:
        module = importlib.import_module(f"screener.{name}")
    except ModuleNotFoundError as e:
        if e.name != f"screener.{name}":
            print(f"⚠️ {name}: {e}", flush=True)
        return
    except Exception as e:
        report_error(name, e)
        return
    started = time.monotonic()
    try:
        call(module)
    except Exception as e:
        report_error(name, e)
    print(f"{name}: {time.monotonic() - started:.0f} s", flush=True)


def extra(name: str, records: list, call, wanted, began: float) -> None:
    """Run a stage the data can do without. It works on copies in a thread of its own, so that one stuck server
    cannot hold up the publication: a stage that overruns is left behind and changes nothing."""
    copies: list = []

    def work(module) -> None:
        seconds = time_left(began, wanted(module))
        attempt = copy.deepcopy(records)
        failed: list = []

        def run() -> None:
            try:
                call(module, attempt, seconds)
            except Exception as e:
                failed.append(e)
        thread = threading.Thread(target=run, daemon=True)
        thread.start()
        thread.join(max(0.0, seconds) + OVERRUN)
        if thread.is_alive():
            raise TimeoutError("left behind")
        if failed:
            raise failed[0]
        copies.extend(attempt)

    optional(name, work)
    if copies:
        records[:] = copies


def time_left(began: float, wanted: float) -> float:
    """What a stage may use: its own limit, or what is left of the run's. Zero or less means no request at all."""
    return min(wanted, began + float(os.getenv("LEILOES_RUN_SECONDS") or RUN_SECONDS) - time.monotonic())


def select(sources: dict, wanted: str) -> dict:
    terms = [text.norm(t) for t in wanted.split(",") if t.strip()]
    return {n: s for n, s in sources.items() if not terms or any(t in text.norm(n) for t in terms)}


def run_source(name: str, scrape, client: Client) -> tuple[list, dict, str]:
    """(listings, status, warning)."""
    started = time.monotonic()
    warning = ""
    try:
        listings, total, warning = scrape(client)
        status = {"ok": True, "count": len(listings), "note": dedupe.scrub(warning)}
        line = f"✅ {name}: {total} lotes lidos, {len(listings)} no RJ" + (f" ({warning})" if warning else "")
    except Blocked as e:
        suspended = "suspend" in text.norm(str(e))  # the seller's own notice, not a refusal to be read
        note = str(e) if suspended else f"bloqueada: {e}"
        listings, status = [], {"ok": False, "count": 0, "note": dedupe.scrub(note), "suspended": suspended}
        line = f"⚠️ {name}: {status['note']}"
    except Exception as e:  # one broken site must not hide the others
        report_error(name, e)
        listings, status = [], {"ok": False, "count": 0, "note": dedupe.scrub(f"erro: {type(e).__name__}: {e}")}
        line = f"❌ {name}: {status['note']}"
    print(f"{line} [{time.monotonic() - started:.0f} s]", flush=True)
    return listings, status, warning


def caixa_date(warnings: dict[str, str]) -> str:
    for name, warning in warnings.items():
        if "caixa" in text.norm(name) and (m := re.search(r"(\d{2})/(\d{2})/(\d{4})", warning)):
            return f"{m[3]}-{m[2]}-{m[1]}"
        if "caixa" in text.norm(name) and (m := re.search(r"\d{4}-\d{2}-\d{2}", warning)):
            return m[0]
    return ""


def hold_older_caixa(results: dict, published: str) -> str:
    """Caixa's committed fallback file must not replace a newer list already published. Returns the list date."""
    today = caixa_date({n: w for n, (_, _, w) in results.items()})
    if not (today and published and today < published):
        return today or published
    for name, (_, status, _) in results.items():
        if "caixa" in text.norm(name) and status["ok"]:
            results[name] = ([], {"ok": False, "count": status["count"], "held": True,
                                  "note": f"lista de reserva de {today} é mais antiga; mantida a de {published}"}, "")
    return published


def table(report: dict) -> str:
    columns = list(export.FILL)
    lines = [f"{'fonte':32} {'ok':3} {'lotes':>6} {'abertos':>7}  " + " ".join(f"{c[:6]:>6}" for c in columns)]
    for s in report["sources"]:
        lines.append(f"{s['name'][:32]:32} {'sim' if s['ok'] else 'NÃO':3} {s['count']:6} {s['open']:7}  "
                     + " ".join(f"{s['fill'][c]:5.0f}%" for c in columns))
    lines.append(f"{'TOTAL':32} {'':3} {sum(s['count'] for s in report['sources']):6} {report['listings']:7}  "
                 + " ".join(f"{report['fill'][c]:5.0f}%" for c in columns))
    lines.append(f"duplicados unidos: {report['merged']} · encerrados: {report['past']} · "
                 f"pares ainda suspeitos: {report['possible_duplicates']} "
                 f"(+{report['possible_duplicates_in_catalogues']} dentro de um catálogo)")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Junta os leilões e vendas de imóveis no estado do Rio de Janeiro.")
    p.add_argument("--saida", type=Path, default=Path("output"), help="pasta dos arquivos gerados")
    p.add_argument("--anterior", type=Path, help="pasta da execução anterior (padrão: a de saída)")
    p.add_argument("--fontes", default="", help="só estas fontes, separadas por vírgula (parte do nome)")
    p.add_argument("--sem-documentos", action="store_true", help="não lê editais e matrículas")
    p.add_argument("--sem-fotos", action="store_true", help="não localiza endereços nem confere as fotos")
    p.add_argument("--atualizar", action="store_true", help="ignora o cache de páginas")
    args = p.parse_args(argv)
    began = time.monotonic()
    previous = args.anterior or args.saida

    def client() -> Client:
        return Client(CACHE, max_age_hours=0 if args.atualizar else 6)

    every, broken = registry.discover()
    chosen = select(every, args.fontes)
    with ThreadPoolExecutor(max_workers=max(len(chosen), 1)) as pool:  # the per-host delay is shared
        results = dict(zip(chosen, pool.map(lambda n: run_source(n, chosen[n], client()), chosen)))
    listed_on = hold_older_caixa(results, export.read(previous, export.OPEN).get("caixa_date", ""))
    listings = [x for found, _, _ in results.values() for x in found]
    status = {name: s for name, (_, s, _) in results.items()}
    for module, why in broken.items():
        status[module] = {"ok": False, "count": 0, "note": dedupe.scrub(why)}

    now = dedupe.now_sp()
    export.judge(status, export.read(previous, export.COVERAGE), now[:10])
    if not any(s["ok"] for s in status.values()):
        print("Nenhuma fonte funcionou; os arquivos anteriores foram mantidos.")
        return 1
    for name in set(every) - set(chosen):
        old = next((s for s in export.read(previous, export.COVERAGE).get("sources", []) if s["name"] == name), None)
        if old:
            status[name] = {"ok": False, "count": old["count"], "note": "não executada",
                            "last_ok": old.get("last_ok", ""), "last_ok_count": old.get("last_ok_count", 0)}

    listings, missing_ads = export.confirm_missing(listings, previous)
    unread = set()
    if not args.sem_documentos:
        optional("documents", lambda m: unread.update(m.enrich(listings, client(), CACHE / "documents")))
    opened, finished = dedupe.dedupe(listings, now)
    merged = sum(1 for x in listings if dedupe.link(x.url)) - len(opened) - len(finished)
    opened, past = export.assemble(opened, finished, previous, status, now, unread)
    optional("buildings", lambda m: print(f"ano do prédio, por outro anúncio: {m.attach(opened, past)} · "
                                              f"andares do prédio: {m.attach_storeys(opened)}"))
    optional("market", lambda m: m.attach(opened))
    pictures, guard = {}, []
    optional("guard", lambda m: guard.append(m.Guard(export.read(previous, export.OPEN).get("listings", []),
                                                     export.read(previous, export.COVERAGE).get("photos") or {})))
    if guard:
        optional("guard", lambda m: guard[0].restore(opened, past))
    if not args.sem_fotos:
        for record in opened:  # the register knows streets by the city's exact name
            export._check_city(record)
        # Extras: they stop in time for the data to be published, whatever the documents took.
        extra("geocode", opened, lambda m, records, seconds: m.attach(records, client(), CACHE / "geo", seconds),
              lambda m: m.limit(CACHE / "geo"), began)
        extra("photos", opened, lambda m, records, seconds: pictures.update(
            m.attach(records, copy.deepcopy(past), client(), CACHE / "photos", seconds)),
            lambda m: m.limit(CACHE / "photos"), began)
        optional("street", lambda m: m.publish([*opened, *past], CACHE / "photos", args.saida))
    if guard:
        answered = {name for name, s in status.items() if s.get("ok")}
        optional("guard", lambda m: guard[0].finish(opened, CACHE / "photos", pictures, answered))
    report = export.write(args.saida, previous, opened, past, status, merged, listed_on,
                          missing_ads=missing_ads, pictures=dict(pictures))
    print(table(report))
    print(f"Arquivos em {args.saida}")
    return 0
