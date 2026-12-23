import argparse
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from . import export, filters, report, store
from .http import Blocked, Client
from .scrapers import caixa, mega, sindicato, suporte, zuk


def sources() -> dict:
    found = {name: (lambda c, n=name: suporte.scrape(c, n)) for name in suporte.SITES}
    found[mega.NAME] = mega.scrape
    found[caixa.NAME] = caixa.scrape
    found[zuk.NAME] = zuk.scrape
    found[sindicato.NAME] = sindicato.scrape
    return found


def main() -> int:
    d = filters.Criteria()
    p = argparse.ArgumentParser(description="Lista leilões abertos na Barra, Leblon e Ipanema.")
    p.add_argument("--min", type=float, default=d.min_price, help="preço mínimo em reais")
    p.add_argument("--max", type=float, default=d.max_price, help="preço máximo em reais")
    p.add_argument("--bairro", action="append", help="bairro do Rio; repita para vários")
    p.add_argument("--saida", default="output/listings.md")
    p.add_argument("--atualizar", action="store_true", help="ignora o cache de páginas")
    args = p.parse_args()
    criteria = filters.Criteria(neighbourhoods=tuple(args.bairro or d.neighbourhoods),
                                min_price=args.min, max_price=args.max)

    def run(item):
        """One source per thread, each with its own client, so the per-site delay still holds."""
        name, scrape = item
        try:
            listings, total, *warning = scrape(Client(max_age_hours=0 if args.atualizar else 6))
        except Blocked as e:
            line = f"⚠️ {name}: não incluída ({e})"
        except Exception as e:  # one broken site must not hide the others
            line = f"❌ {name}: erro ({type(e).__name__}: {e})"
        else:
            line = f"✅ {name}: {total} lotes lidos, {len(listings)} no estado do RJ"
            if warning and warning[0] and name == caixa.NAME:
                line += f" ({warning[0]})"
            elif warning and warning[0]:
                line = f"⚠️ {name}: lista incompleta ({warning[0]}), {len(listings)} no estado do RJ"
            print(line, flush=True)
            return listings, line, True
        print(line, flush=True)
        return [], line, False

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(run, sources().items()))
    found = [x for listings, _, _ in results for x in listings]
    status = [line for _, line, _ in results]
    ok = sum(good for _, _, good in results)
    if not ok:
        print("Nenhuma fonte funcionou; a lista anterior foi mantida.")
        return 1

    store.save(store.connect(), found)
    candidates = [x for x in found if filters.is_candidate(x, criteria, date.today())]
    main_rows = [x for x in candidates if filters.in_price_range(x, criteria)]
    unpriced = [x for x in candidates if not filters.has_price(x)]
    others = [x for x in candidates if x not in main_rows and x not in unpriced]
    # Listed separately so a wrong "ocupado" can be caught by hand.
    occupied = [x for x in found if x.occupancy == "ocupado" and x.neighbourhood in criteria.neighbourhoods
                and x.city in (criteria.city, "")
                and x.kind in criteria.kinds and filters.is_open(x, date.today())]
    Path(args.saida).parent.mkdir(parents=True, exist_ok=True)
    Path(args.saida).write_text(report.markdown(main_rows, unpriced, others, occupied, status), encoding="utf-8")
    # The web page gets every open listing in the state and filters in the browser.
    statewide = [x for x in found if x.occupancy != "ocupado" and filters.is_open(x, date.today())]
    snapshot = re.search(r"arquivo da Caixa de (\d{2}/\d{2}/\d{4})", "\n".join(status))
    export.write(Path(args.saida).with_suffix(".json"), statewide, ok, len(status),
                 snapshot.group(1) if snapshot else "")
    print(report.plain(main_rows, unpriced, others, status))
    print(f"\nLista salva em {args.saida}")
    return 0 if all(s.startswith("✅") for s in status) else 2
