from dataclasses import dataclass, field


@dataclass
class Listing:
    source: str
    url: str
    title: str
    address: str = ""
    city: str = ""
    neighbourhood: str = ""
    kind: str = ""  # apartamento | casa | terreno | comercial | rural | garagem | outro
    description: str = ""
    appraisal: float | None = None
    price_1: float | None = None
    price_2: float | None = None
    date_1: str = ""  # ISO, "YYYY-MM-DD HH:MM"
    date_2: str = ""
    occupancy: str = "desconhecido"  # livre | ocupado | desconhecido
    edital_url: str = ""
    registry_url: str = ""  # matrícula / RGI, when the site publishes it
    modality: str = ""  # judicial | extrajudicial | ""
    direct_sale: int = 0  # 1 = proposals accepted until date_1, not a bidding round
    # Added in v2. None, "" and empty containers all mean "not stated". See docs/data-contract.md.
    sale: str = ""  # leilao | licitacao_aberta | venda_online | venda_direta
    closed: bool = False  # finished, sold, cancelled or suspended
    complement: str = ""  # unit, block, lot
    condo: str = ""
    cep: str = ""  # 8 digits
    current_price: bool = False  # price_1 is the minimum asked today, as the sales platform has it; not exported
    opens: str = ""  # the day proposals open, when a source states only that; used to flag, not exported
    bank_ref: str = ""  # the bank's own property number (Caixa's hdnimovel); used to merge, not exported
    area_private: float | None = None
    area_total: float | None = None
    area_land: float | None = None
    bedrooms: int | None = None
    suites: int | None = None
    parking: int | None = None
    share: float | None = None  # percent on sale, when below 100
    price_suggested: float | None = None  # the suggested or buy-now value above the minimum offer the site accepts
    seller: str = ""
    auctioneer: str = ""
    debt_iptu: str = ""  # comprador | vendedor | parcial
    debt_condo: str = ""
    debt_iptu_amount: float | None = None
    debt_condo_amount: float | None = None
    commission: float | None = None  # percent
    financing: bool | None = None
    fgts: bool | None = None
    matricula: str = ""
    cartorio: str = ""
    case_number: str = ""
    registry_page: int | None = None  # where the notice's file carries a copy of the matrícula; exported in registry_url
    registry_issued: str = ""  # the day that copy was issued, ISO
    registry_acts: list[dict] = field(default_factory=list)  # burdens the notice cites: [{"act": "R-5", "kind": "hipoteca"}]
    photos: list[str] = field(default_factory=list)
    photos_illustrative: bool = False  # the site says its pictures may not be of this property
    furnished: bool = False
    luxury: bool = False
    flags: list[str] = field(default_factory=list)
    start_1: str = ""  # the day and hour a phase opens, only when the source states it
    start_2: str = ""
    rolling: str = ""  # the day of Comprei's "Até", which moves forward: no copy of it is a deadline
    comprei: bool = False  # offered on the federal debt office's platform, which sells by proposal
    report_url: str = ""  # the valuation report, read like the notice and never exported
    ad_missing: bool = False  # the partner's page it points to answered "not found" this run; never exported
    # What facts.py reads. floor keeps the source's word: "3º andar", "4º pavimento", "térreo".
    bathrooms: int | None = None
    floor: str = ""
    condo_fee: float | None = None  # reais a month
    iptu: float | None = None  # reais a year
    built: int | None = None  # year of construction
    apparent_age: int | None = None  # years, by the looks of it, from a valuation
    origin: dict[str, str] = field(default_factory=dict)  # field -> anuncio | edital | matricula | calculado
