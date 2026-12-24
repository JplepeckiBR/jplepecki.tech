// Mirrors apps/leiloes/docs/data-contract.md. An absent field means "not stated", never zero.
export type Kind = 'apartamento' | 'casa' | 'terreno' | 'comercial' | 'rural' | 'garagem' | 'outro';
export type Sale = 'leilao' | 'licitacao_aberta' | 'venda_online' | 'venda_direta';
export type DebtPayer = 'comprador' | 'vendedor' | 'parcial';
export type Flag = 'fracao' | 'uso_e_posse' | 'direitos' | 'acao_judicial' | 'recurso_pendente' | 'inalienabilidade' | 'indisponibilidade' | 'sujeito_aprovacao' | 'posse_disputada' | 'outro_leilao' | 'penhora_parcial' | 'avaliacao_atualizada' | 'area_divergente' | 'preco_divergente' | 'data_divergente';
export type Confidence = 'alta' | 'media' | 'baixa';

export interface Market {
  ppm2: number;
  /** Comparables behind ppm2. Absent when the source does not publish the count. */
  n?: number;
  /** 'predio': its own building. 'rua': its street (at its size when there are enough sales). 'faixa': its
   *  neighbourhood and size. */
  level: 'predio' | 'rua' | 'faixa' | 'bairro' | 'cidade' | 'regiao';
  source: string;
  /** Reference month of the figure, YYYY-MM. */
  ref: string;
  /** 'asking': advertised prices (estimate applies askingDiscount). 'transaction': prices actually paid. */
  basis: 'asking' | 'transaction';
  /** Page the figure comes from. */
  url?: string;
  area?: number; // typical m² in the neighbourhood
  ppm2_hood?: number; // the neighbourhood's price at this size, before the street and the building
  x_street?: number; // what the street multiplies it by
  x_building?: number; // what the building multiplies it by
  hood?: string; // the neighbourhood priced, when the registry places the address in another one
  err?: number; // median error of figures like this one, in %, measured on sales they had not seen
  err80?: number; // 4 in 5 stay within this
  units?: number; // lots on sale at the same street number
}

export interface Listing {
  id: string;
  kind: Kind;
  sources: { name: string; url: string; price_1?: number; price_2?: number; date_1?: string; date_2?: string }[];
  address?: string;
  complement?: string;
  condo?: string;
  neighbourhood?: string;
  city?: string;
  cep?: string;
  area_private?: number;
  area_total?: number;
  area_land?: number;
  bedrooms?: number;
  suites?: number;
  parking?: number;
  bathrooms?: number;
  /** In the source's words: "3º andar", "4º pavimento", "térreo". */
  floor?: string;
  /** Year of construction. `origin.built` is 'predio' when another listing in the building told it. */
  built?: number;
  /** Of the building, from the city's survey. */
  storeys?: number;
  /** Years, as a valuation judged by looks. */
  apparent_age?: number;
  /** Reais a month. */
  condo_fee?: number;
  /** Reais a year. */
  iptu?: number;
  share?: number;
  appraisal?: number;
  /** For a direct sale in phases, `date` is when the phase ends and `start` when it opens, if published. */
  rounds?: { n: number; date?: string; start?: string; min?: number }[];
  price?: number;
  price_round?: number;
  price_suggested?: number; // the suggested value, when offers are accepted from the lower `price`
  sale?: Sale;
  modality?: 'judicial' | 'extrajudicial';
  seller?: string;
  auctioneer?: string;
  occupancy?: 'livre' | 'ocupado';
  debts?: { iptu?: DebtPayer; condo?: DebtPayer; iptu_amount?: number; condo_amount?: number };
  commission?: number;
  financing?: boolean;
  fgts?: boolean;
  matricula?: string;
  cartorio?: string;
  case_number?: string;
  photos?: string[];
  photos_illustrative?: string[];
  /** Photo URL to stage ('edital', 'outro_site', 'predio', 'rua', 'rua_proxima') for those not from the ad. Newer data may name others. */
  photo_sources?: Record<string, string>;
  /** Photo URL to the name of who took it, for street photos. */
  photo_authors?: Record<string, string>;
  /** 'YYYY-MM' a street photo was taken. */
  photo_dates?: Record<string, string>;
  /** 'numero': that door. 'proximo': a nearby one. 'rua': the middle of a short street. 'bairro': too rough to show. */
  geo?: { lat: number; lon: number; precision: 'numero' | 'proximo' | 'rua' | 'bairro'; source: string };
  edital_url?: string;
  registry_url?: string; // a copy the seller publishes: its own file, or the edital at the page where the copy starts
  registry_issued?: string; // the day that copy was issued
  registry_acts?: { act: string; kind: string }[]; // burdens the edital cites
  furnished?: boolean;
  luxury?: boolean;
  flags?: Flag[];
  market?: Market;
  origin?: Record<string, 'edital' | 'matricula' | 'laudo' | 'predio' | 'calculado'>;
  first_seen?: string;
}

export interface DataFile {
  updated: string;
  caixa_date?: string;
  sources: { name: string; ok: boolean; count: number; note?: string }[];
  listings: Listing[];
}

/** Every assumption of the estimate. Percentages are plain numbers: 5 means 5%. */
export interface Settings {
  askingDiscount: number; // sale price vs asking price
  commission: number; // used when the edital does not say
  itbi: number | null; // null: use the rate of the listing's city
  registry: number;
  renovationPerM2: number;
  unknownDebts: number; // reserve, percent of the current minimum bid, when nobody says who pays
  annualIptu: number; // percent of market value
  condoPerM2Month: number;
  sellingCost: number; // broker, percent of the sale price
  holdMonths: number;
  hurdleMonth: number;
  flagPremiumMonth: number; // points added to the monthly hurdle for each red flag
  evictionMonths: number; // extra hold when occupied
}

export interface CostLine {
  key: 'bid' | 'commission' | 'itbi' | 'registry' | 'debts' | 'renovation' | 'holding' | 'selling';
  amount: number;
  assumed: boolean; // true when it rests on a setting instead of something the listing states
}

/** Every number of the maximum bid, in the order the sum is done. Percentages are plain numbers. */
export interface MaxBidParts {
  sellingPct: number;
  saleNet: number; // market value less the selling cost
  months: number; // X = baseMonths + evictionMonths
  baseMonths: number;
  evictionMonths: number; // 0 when not occupied
  baseHurdleMonthPct: number;
  flagCount: number;
  premiumMonthPct: number; // per flag
  hurdleMonthPct: number; // h = baseHurdleMonthPct + flagCount × premiumMonthPct
  factor: number; // (1 + h)^X
  presentValue: number; // saleNet / factor
  debts: number; // fixed: stated amounts plus the reserve on the current minimum bid
  renovation: number;
  holding: number; // IPTU and condominium over X months
  fixedCosts: number;
  commissionPct: number;
  itbiPct: number;
  registryPct: number;
  divisor: number; // 1 + commission + ITBI + registry
  /** true: that number rests on a setting instead of something the listing states. */
  assumed: Record<'sale' | 'months' | 'hurdle' | 'debts' | 'renovation' | 'holding' | 'commission' | 'itbi' | 'registry', boolean>;
}

export interface Estimate {
  marketValue: number;
  /** Where marketValue comes from. low to high holds the price paid 4 times in 5. */
  valuation: { reference: number; appraisalWeight: number; gap: number; err: number; err80: number; low: number; high: number };
  costs: CostLine[];
  totalCost: number;
  profit: number;
  returnPct: number; // over the whole hold
  returnMonthPct: number;
  holdMonths: number;
  hurdlePct: number; // required return over the whole hold: factor − 1
  /** returnMonthPct less the required monthly rate, flag premiums included. */
  excessMonthPct: number;
  /** 0 when no bid beats the hurdle. As trustworthy as the market value: read it with `confidence`. */
  maxBid: number;
  maxBidParts: MaxBidParts;
  room: number; // maxBid − price
  /** The maximum bid if someone lives there. Only when the listing does not say and the minimum fits. */
  maxBidOccupied?: number;
  redFlags: string[];
  confidence: Confidence;
  confidenceReasons: string[];
}

// src/lib/leiloes/estimate.ts exports:
//   DEFAULTS: Settings
//   estimate(listing: Listing, settings: Settings): Estimate | null   (null when area, price or market is unknown)
