// What is known of a home besides its size: rooms on the card, the rest on the property screen.
import { money, number, type Lang } from './format.ts';
import type { Listing } from './types';

const COUNTS = {
  bedrooms: { pt: ['quarto', 'quartos'], en: ['bedroom', 'bedrooms'] },
  bathrooms: { pt: ['banheiro', 'banheiros'], en: ['bathroom', 'bathrooms'] },
  parking: { pt: ['vaga', 'vagas'], en: ['parking space', 'parking spaces'] },
} as const;
export type Count = keyof typeof COUNTS;

/** The counts a card shows, in this order; what is not known is left out. */
export function counts(l: Listing, lang: Lang): { key: Count; n: number; label: string }[] {
  return (Object.keys(COUNTS) as Count[]).flatMap((key) => {
    const n = l[key];
    return typeof n === 'number' && n > 0 ? [{ key, n, label: `${n} ${COUNTS[key][lang][n === 1 ? 0 : 1]}` }] : [];
  });
}

/** Own drawings on a 24×24 grid, strokes only: a bed, a bathtub, a car. */
export const COUNT_ICONS: Record<Count, string[]> = {
  bedrooms: ['M3 19v-7h18v7', 'M3 16.500h18', 'M5 12V6.500h14V12', 'M8 12V9.500h8V12'],
  bathrooms: ['M2.500 12.500h19v1.500a5 5 0 0 1-5 5h-9a5 5 0 0 1-5-5Z', 'M5.500 12.500V6a2.500 2.500 0 0 1 5 0', 'M7 19v2.500M17 19v2.500'],
  parking: ['M3 17.500v-5l2.500-6h13l2.500 6v5Z', 'M3 12.500h18', 'M5.500 17.500V20M18.500 17.500V20', 'M6.500 15h1.500M16 15h1.500'],
};

export const FACT_LABELS: Record<'bathrooms' | 'floor' | 'storeys' | 'built' | 'apparent_age' | 'condo_fee' | 'iptu', Record<Lang, string>> = {
  bathrooms: { pt: 'Banheiros', en: 'Bathrooms' },
  floor: { pt: 'Andar', en: 'Floor' },
  storeys: { pt: 'Andares do prédio', en: 'Storeys in the building' },
  built: { pt: 'Ano de construção', en: 'Year built' },
  apparent_age: { pt: 'Idade aparente', en: 'Age by its looks' },
  condo_fee: { pt: 'Taxa de condomínio', en: 'Condo fee' },
  iptu: { pt: 'IPTU', en: 'Property tax (IPTU)' },
};

/** "3º andar" and "4º pavimento" are the source's words: the 4th pavimento is often the 3rd andar. */
export function floorText(floor: string | undefined, lang: Lang): string {
  if (!floor || lang === 'pt') return floor ?? '';
  if (floor === 'térreo') return 'ground floor';
  const m = /^(\d+)º (andar|pavimento)$/.exec(floor);
  return m ? `${m[2] === 'andar' ? 'floor' : 'level'} ${m[1]}` : '';
}

/** [field, words, label] of each fact that is known, for the property screen. */
export function facts(l: Listing, lang: Lang): [keyof typeof FACT_LABELS, string, string][] {
  const a = (unit: Record<Lang, string>, v?: number) => (v ? `${money(v, lang)} ${unit[lang]}` : '');
  const age = l.apparent_age;
  const text: Record<keyof typeof FACT_LABELS, string> = {
    bathrooms: l.bathrooms ? number(l.bathrooms, lang) : '',
    floor: floorText(l.floor, lang),
    storeys: l.storeys ? number(l.storeys, lang) : '',
    built: l.built ? String(l.built) : '', // a year takes no thousands separator
    apparent_age: age ? { pt: `${age} ${age === 1 ? 'ano' : 'anos'}`, en: `${age} ${age === 1 ? 'year' : 'years'}` }[lang] : '',
    condo_fee: a({ pt: 'por mês', en: 'a month' }, l.condo_fee),
    iptu: a({ pt: 'por ano', en: 'a year' }, l.iptu),
  };
  return (Object.keys(FACT_LABELS) as (keyof typeof FACT_LABELS)[]).filter((k) => text[k]).map((k) => [k, text[k], FACT_LABELS[k][lang]]);
}
