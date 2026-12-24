// Each preset is only a saved filter. The user can change anything afterwards.
import { filters, fromParams, toParams, PARAM_KEYS, type Filters } from './filter.ts';

export type PresetId = 'top' | 'flip' | 'alto' | 'terrenos' | 'retorno2' | 'luxo' | 'tudo';

/** Neighbourhoods with their own one-tap chip. */
export const CHIP_HOODS = [
  'Barra da Tijuca', 'Recreio', 'Joá', 'São Conrado', 'Itanhangá', 'Leblon', 'Ipanema', 'Lagoa', 'Gávea',
  'Jardim Botânico', 'Copacabana', 'Botafogo', 'Flamengo', 'Tijuca', 'Icaraí',
];

export const HIGH_END_HOODS = [
  'Barra da Tijuca', 'Recreio', 'Joá', 'São Conrado', 'Itanhangá', 'Leblon', 'Ipanema', 'Lagoa', 'Gávea',
  'Jardim Botânico', 'Copacabana', 'Leme', 'Urca', 'Botafogo', 'Flamengo',
];

/** What Hoje and Resumo look for: the minimum bid's range, in reais. The person changes it in Ajustes. */
export interface Budget { min: number; max: number }
export const BUDGET: Readonly<Budget> = Object.freeze({ min: 4_000_000, max: 15_000_000 });

export const profileSearch = (budget: Budget): Filters =>
  filters({ hoods: HIGH_END_HOODS, kinds: ['apartamento', 'casa', 'terreno'], priceMin: budget.min, priceMax: budget.max, sort: 'ajustado' });

export const PRESETS: Record<PresetId, Filters> = {
  // The minimum fits under the maximum bid. Low confidence is held back, as in every search about the estimate.
  top: filters({ room: true, sort: 'ajustado' }),
  // Most sources do not say whether anyone lives there: only the stated occupied ones are left out.
  flip: filters({ marginMin: 30, returnMin: 0, occupancy: ['livre', 'desconhecido'], fewDebts: true, quick: true, sort: 'ajustado' }),
  alto: filters({ hoods: HIGH_END_HOODS, kinds: ['apartamento', 'casa'], sort: 'ajustado' }),
  terrenos: filters({ kinds: ['terreno'] }),
  retorno2: filters({ returnMin: 30, horizon: 24, sort: 'retorno' }),
  luxo: filters({ luxury: true }),
  tudo: filters(),
};

export const PRESET_IDS = Object.keys(PRESETS) as PresetId[];
export const DEFAULT_PRESET: PresetId = 'alto';

/** What makes two searches the same one. Sorting and "show the unknown ones" are not part of it. */
export function signature(f: Filters): string {
  const p = toParams({ ...f, show: [], includeLow: false, sort: 'data' });
  for (const key of ['b', 'c', 't', 'como', 'quem', 'o']) {
    const value = p.get(key);
    if (value) p.set(key, value.split('|').sort().join('|'));
  }
  p.sort();
  return p.toString();
}

export function presetOf(f: Filters): PresetId | null {
  const mine = signature(f);
  return PRESET_IDS.find((id) => signature(PRESETS[id]) === mine) ?? null;
}

/** The query string that reproduces a search, short when it is a built-in preset. */
export function toQuery(f: Filters): string {
  const mine = toParams(f).toString();
  const id = PRESET_IDS.find((key) => toParams(PRESETS[key]).toString() === mine);
  if (id) return `p=${id}`;
  return mine || 'p=tudo';
}

/** null when the address carries no search. */
export function fromQuery(search: string): Filters | null {
  const params = new URLSearchParams(search);
  if (!PARAM_KEYS.some((key) => params.has(key))) return null;
  const preset = params.get('p');
  if (preset && Object.hasOwn(PRESETS, preset)) {
    const base = toParams(PRESETS[preset as PresetId]);
    for (const [key, value] of params) if (key !== 'p') base.set(key, value);
    return fromParams(base);
  }
  return fromParams(params);
}
