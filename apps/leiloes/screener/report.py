"""Portuguese output: Markdown (for the phone) and plain text (for the terminal)."""
import re
from collections import defaultdict
from datetime import datetime

from .models import Listing
from .text import norm

KIND = {"apartamento": "Apartamento", "casa": "Casa"}
OCCUPANCY = {"livre": "✅ Livre", "desconhecido": "❓ Verificar", "ocupado": "⛔ Ocupado"}


def brl(v) -> str:
    if not v:
        return "—"
    if v >= 1_000_000:
        return f"R$ {v / 1_000_000:.2f} mi".replace(".", ",")
    return f"R$ {v / 1000:.0f} mil"


def br_date(s: str) -> str:
    return f"{s[8:10]}/{s[5:7]}/{s[2:4]}" if s else ""


def price(x: Listing) -> str:
    parts = [f"{n}º {brl(v)}" for n, v in ((1, x.price_1), (2, x.price_2)) if v]
    return "<br>".join(parts) or "—"


def dates(x: Listing) -> str:
    if x.direct_sale:
        return f"Venda direta até {br_date(x.date_1)}" if x.date_1 else "Venda direta, sem data"
    parts = [f"{n}º {br_date(d)}" for n, d in ((1, x.date_1), (2, x.date_2)) if d]
    return "<br>".join(parts) or "—"


def links(x: Listing) -> str:
    out = [f"[anúncio]({x.url})"]
    if x.edital_url:
        out.append(f"[edital]({x.edital_url})")
    if x.registry_url:
        out.append(f"[matrícula]({x.registry_url})")
    return "<br>".join(out)


def _order(x: Listing):
    return (x.date_1 or x.date_2 or "9999", x.neighbourhood)


def building(x: Listing) -> str:
    """Street and number, to spot the same building listed by two sources."""
    m = re.search(r"([a-z]+)\s*,?\s*(?:n[o.°º]*\s*)?(\d+)", norm(x.address))
    return f"{x.city}|{x.neighbourhood}|{m.group(1)} {m.group(2)}" if m and x.neighbourhood else ""


def same_building(rows: list[Listing]) -> dict[str, str]:
    """url -> other sources listing the same street number."""
    groups = defaultdict(list)
    for x in rows:
        if building(x):
            groups[building(x)].append(x)
    return {x.url: ", ".join(sorted({y.source for y in g if y.source != x.source}))
            for g in groups.values() for x in g if any(y.source != x.source for y in g)}


def short_address(x: Listing) -> str:
    a = re.sub(r"[,.\s]*(Rio de Janeiro\s*[/,-]?\s*(RJ)?)\s*$", "", x.address or x.title, flags=re.I)
    if x.neighbourhood:
        a = re.sub(rf",?\s*{re.escape(x.neighbourhood)}\s*$", "", a, flags=re.I)
    a = a.strip(" ,.")
    return (a if len(a) <= 70 else a[:67].rstrip() + "…").replace("|", "/")


def _table(rows: list[Listing], twins: dict) -> list[str]:
    """Three stacked columns, so the table fits a phone without sideways scrolling."""
    if not rows:
        return ["_Nenhum no momento._", ""]
    out = ["| Imóvel | Valores | Leilão |", "|---|---|---|"]
    for x in sorted(rows, key=_order):
        home = (f"**{x.neighbourhood}**<br>{KIND[x.kind]}<br>{short_address(x)}<br>"
                f"{OCCUPANCY[x.occupancy]}<br><sub>{x.source}</sub>")
        if x.url in twins:
            home += f"<br>⚠️ <sub>mesmo endereço em {twins[x.url]}</sub>"
        values = f"{price(x)}<br><sub>Aval. {brl(x.appraisal)}</sub>"
        out.append(f"| {home} | {values} | {dates(x)}<br>{links(x)} |")
    return out + [""]


def markdown(main: list[Listing], unpriced: list[Listing], others: list[Listing],
             occupied: list[Listing], status: list[str]) -> str:
    out = ["# Leilões abertos: Barra da Tijuca, Leblon e Ipanema", "",
           f"Atualizado em {datetime.now():%d/%m/%Y %H:%M}. Apartamentos e casas; ocupados excluídos. "
           "❓ = o anúncio não diz se está ocupado, confira no edital.", "",
           f"## Na faixa de preço ({len(main)})", ""]
    twins = same_building(main + unpriced + others)
    out += _table(main, twins)
    if unpriced:
        out += [f"## Sem preço informado ({len(unpriced)})", ""] + _table(unpriced, twins)
    out += [f"## Fora da faixa de preço ({len(others)})", ""]
    out += _table(others, twins)
    if occupied:
        out += [f"## Excluídos por estarem ocupados ({len(occupied)})", ""]
        out += [f"- [{x.neighbourhood}: {x.address or x.title}]({x.url}) ({x.source})"
                for x in sorted(occupied, key=_order)] + [""]
    out += ["## Fontes consultadas", ""] + [f"- {s}" for s in status]
    out += ["", "Avaliação é o valor informado no anúncio, não o preço de mercado."]
    return "\n".join(out) + "\n"


def plain(main: list[Listing], unpriced: list[Listing], others: list[Listing], status: list[str]) -> str:
    out = []
    for heading, rows in (("NA FAIXA DE PREÇO", main), ("SEM PREÇO INFORMADO", unpriced), ("FORA DA FAIXA", others)):
        out.append(f"\n== {heading} ({len(rows)}) ==")
        for x in sorted(rows, key=_order):
            out += [f"\n{x.neighbourhood} · {KIND[x.kind]} · {OCCUPANCY[x.occupancy]} · {x.source}",
                    f"  {x.address or x.title}",
                    f"  Lance: {price(x).replace('<br>', ' | ')} · Avaliação: {brl(x.appraisal)}",
                    f"  Leilão: {dates(x).replace('<br>', ' | ')}",
                    f"  Anúncio: {x.url}", f"  Edital:  {x.edital_url or 'não publicado'}"]
    return "\n".join(out + ["", "== FONTES =="] + status)
