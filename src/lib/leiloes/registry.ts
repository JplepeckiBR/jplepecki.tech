// Ordering a matrícula on RI Digital (ONR). Sources and limits: apps/leiloes/docs/matricula.md.
import type { Listing } from './types';

/** Day every URL, price and time below was checked. */
export const CHECKED = '2026-12-23';

/** Image of the matrícula: quick and cheaper, not a certificate. The page asks for login. */
export const VIEW_URL = 'https://ridigital.org.br/VisualizarMatricula/DefaultVM.aspx?from=menu';
/** Certidão digital, signed by the registry office. The page asks for login. */
export const CERTIFICATE_URL = 'https://ridigital.org.br/CertidaoDigital/frmPedidosCertidao.aspx?from=menu&digital=1';
/** Current price of each service at each office. No login. */
export const PRICES_URL = 'https://ridigital.org.br/ConsultaTaxas/frmConsultaTaxas.aspx';
/** CNS, address and active services of each office. No login. */
export const OFFICES_URL = 'https://ridigital.org.br/CartorioNacional/CartorioNacional.aspx';
/** Which of the 12 offices of Rio city covers each neighbourhood. */
export const RIO_COVERAGE_URL = 'https://www.registrodeimoveis.org.br/paginas-geral-095';
/** ONR map of the registry areas, linked from RI Digital. */
export const MAP_URL = 'https://mapa.onr.org.br';

export interface Cost {
  /** Reais, lowest and highest total seen among the offices checked (it varies by city). */
  min: number;
  max: number;
  /** Total at the offices of Rio city. */
  rio: number;
  source: string;
  checked: string;
}

/** Visualização de matrícula. Offices checked: all listed for Rio, Niterói, Caxias, Nova Iguaçu and São Gonçalo. */
export const VIEW_COST: Cost = { min: 51.06, max: 52.18, rio: 52.18, source: PRICES_URL, checked: CHECKED };
/** Certidão de inteiro teor by matrícula number. One office checked in each of the five cities. */
export const CERTIFICATE_COST: Cost = { min: 189.41, max: 193.54, rio: 193.54, source: PRICES_URL, checked: CHECKED };

const MANUAL = 'https://ridigital.org.br/Downloads/SAEC_CertidaoDigital.pdf';

export const TIMES = {
  /** The image is available at once, then stays open this long. */
  viewAvailableHours: { value: 24, source: VIEW_URL, checked: CHECKED },
  /** The image may miss acts registered in these last business days. */
  viewLagBusinessDays: { value: 3, source: VIEW_URL, checked: CHECKED },
  /** Answer time of a certidão by matrícula number, in business hours. */
  certificateBusinessHours: { value: 4, source: PRICES_URL, checked: CHECKED },
  /** Handwritten matrículas and transcriptions (Código de Normas CGJ-RJ, art. 1.055, § 6º). */
  certificateOldRecordBusinessDays: {
    value: 5,
    source: 'https://www.tjrj.jus.br/documents/d/cgj/0_codigo_de_normas_extrajudicial_anotado_compilado_atializado_em_12-02-2026_com_sumario',
    checked: CHECKED,
  },
  /** Validity of the certidão for notarial acts. */
  certificateValidDays: { value: 30, source: CERTIFICATE_URL, checked: CHECKED },
  /** How long the answered certidão can be downloaded. */
  certificateDownloadDays: { value: 120, source: MANUAL, checked: CHECKED },
} as const;

/** A copy older than this may miss a later seizure or sale; a certidão itself is good for 30 days. */
export const FRESH_DAYS = 30;

export interface Copy { url: string; inEdital: boolean; issued?: string; days?: number; old: boolean }

/** The copy the seller publishes, free to open, and how old it is. `today` is YYYY-MM-DD. */
export function freeCopy(l: Listing, today: string): Copy | null {
  const url = l.registry_url;
  if (!url || !/^https?:\/\//i.test(url)) return null;
  const inEdital = !!l.edital_url && /#page=\d+$/.test(url) && url.startsWith(l.edital_url.split('#')[0]!);
  const issued = /^\d{4}-\d\d-\d\d$/.test(l.registry_issued ?? '') ? l.registry_issued : undefined;
  const days = issued ? Math.max(0, Math.round((Date.parse(today) - Date.parse(issued)) / 864e5)) : undefined;
  return { url, inEdital, issued, days, old: days !== undefined && days > FRESH_DAYS };
}

/** What goes to the clipboard when the portal opens: it fills in nothing by itself. */
export const orderText = (l: Listing): string => [`Matrícula ${l.matricula}`, l.cartorio, l.city].filter(Boolean).join(', ');

/**
 * Where to order the matrícula view of a listing, and what the listing does not say.
 * RI Digital documents no URL parameter for state, office or matrícula, so nothing is pre-filled:
 * show the number and the office with copy buttons.
 */
export function registryRequest(listing: Listing): { url: string; prefilled: boolean; missing: ('matricula' | 'cartorio')[] } {
  const missing = (['matricula', 'cartorio'] as const).filter((key) => !listing[key]?.trim());
  return { url: VIEW_URL, prefilled: false, missing };
}
