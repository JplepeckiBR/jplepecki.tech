// Mirrors apps/leiloes/docs/data-contract.md. An absent field means "not stated", never zero.
export type Kind = 'apartamento' | 'casa' | 'terreno' | 'comercial' | 'rural' | 'garagem' | 'outro';
export type Sale = 'leilao' | 'licitacao_aberta' | 'venda_online' | 'venda_direta';
export type DebtPayer = 'comprador' | 'vendedor' | 'parcial';
export type Flag = 'fracao' | 'uso_e_posse' | 'direitos' | 'acao_judicial' | 'area_divergente' | 'preco_divergente' | 'data_divergente';
export type Confidence = 'alta' | 'media' | 'baixa';

export interface Market {
  ppm2: number;
  /** Comparables behind ppm2. Absent when the source does not publish the count. */
  n?: number;
  level: 'bairro' | 'cidade' | 'regiao';
  source: string;
  /** Reference month of the figure, YYYY-MM. */
  ref: string;
  /** 'asking': advertised prices (estimate applies askingDiscount). 'transaction': prices actually paid. */
  basis: 'asking' | 'transaction';
  /** Page the figure comes from. */
  url?: string;
  area?: number; // typical m² in the reference sample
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
  share?: number;
  appraisal?: number;
  rounds?: { n: number; date?: string; min?: number }[];
  price?: number;
  price_round?: number;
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
  edital_url?: string;
  registry_url?: string;
  furnished?: boolean;
  luxury?: boolean;
  flags?: Flag[];
  market?: Market;
  origin?: Record<string, 'edital' | 'matricula' | 'calculado'>;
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
  unknownDebts: number; // reserve, percent of the bid, when nobody says who pays
  annualIptu: number; // percent of market value
  condoPerM2Month: number;
  sellingCost: number; // broker, percent of the sale price
  holdMonths: number;
  hurdleMonth: number;
  premiumPerFlag: number; // added to the total hurdle for each red flag
  evictionMonths: number; // extra hold when occupied
}

export interface CostLine {
  key: 'bid' | 'commission' | 'itbi' | 'registry' | 'debts' | 'renovation' | 'holding' | 'selling';
  amount: number;
  assumed: boolean; // true when it rests on a setting instead of something the listing states
}

export interface Estimate {
  marketValue: number;
  costs: CostLine[];
  totalCost: number;
  profit: number;
  returnPct: number; // over the whole hold
  returnMonthPct: number;
  holdMonths: number;
  hurdlePct: number;
  maxBid: number; // 0 when no bid beats the hurdle
  redFlags: string[];
  confidence: Confidence;
  confidenceReasons: string[];
}

// src/lib/leiloes/estimate.ts exports:
//   DEFAULTS: Settings
//   estimate(listing: Listing, settings: Settings): Estimate | null   (null when area, price or market is unknown)
