// The one thing a row says about a listing: does its minimum fit under the maximum bid? No DOM here.
import { short, type Lang } from './format.ts';
import { t } from './i18n.ts';
import type { Estimate, Flag, Listing } from './types';

/** 'room': fits. 'vacant': fits only if nobody lives there, which the listing does not say.
 * 'tight': fits by less than the usual error of the market value behind it. 'near': a little above. 'over': above. 'none': no estimate to judge by. */
export type Mark = 'room' | 'vacant' | 'tight' | 'near' | 'over' | 'none';

export interface Verdict {
  mark: Mark;
  /** Reais under (room, vacant, tight) or above (near, over) the maximum bid. */
  amount: number;
  /** The market value behind it is a rough guess: never drawn as good news. */
  weak: boolean;
}

/** Up to this share of the minimum above the maximum bid still reads as close. */
export const NEAR = 0.1;

export function verdict(l: Listing, est: Estimate | null): Verdict {
  if (!est || !l.price) return { mark: 'none', amount: 0, weak: false };
  const weak = est.confidence === 'baixa';
  if (est.room >= 0) {
    const vacantOnly = est.maxBidOccupied !== undefined && est.maxBidOccupied < l.price;
    // A weak value already says "uncertain", which is stronger than "small".
    const tight = !weak && est.room < (est.valuation.err / 100) * est.maxBid;
    return { mark: vacantOnly ? 'vacant' : tight ? 'tight' : 'room', amount: est.room, weak };
  }
  const amount = -est.room;
  return { mark: est.maxBid > 0 && amount <= NEAR * l.price ? 'near' : 'over', amount, weak };
}

/** Fits, at least if vacant and if the market value is right. */
export const fits = (v: Verdict): boolean => v.mark === 'room' || v.mark === 'vacant' || v.mark === 'tight';

export function verdictText(v: Verdict, lang: Lang): string {
  if (v.mark === 'none') return t(lang, 'v_none');
  const text = t(lang, `v_${v.mark}`, { v: short(v.amount, lang).replace(/ /g, '\u00a0') });
  // Over the maximum on a rough value is still over; only good news needs the warning.
  return v.weak && fits(v) ? t(lang, 'v_weak', { v: text }) : text;
}

/** What weighs most on a purchase comes first. */
const WORST_FIRST: Flag[] = ['outro_leilao', 'fracao', 'uso_e_posse', 'direitos', 'penhora_parcial', 'posse_disputada', 'recurso_pendente', 'inalienabilidade', 'indisponibilidade', 'acao_judicial', 'avaliacao_atualizada', 'sujeito_aprovacao', 'preco_divergente', 'area_divergente', 'data_divergente'];

/** The warnings of a listing in a few words, for a line of a list: the two worst, and how many more. '' when there is none. */
export function doubts(l: Listing, est: Estimate | null, lang: Lang): { text: string; serious: boolean } {
  const all = WORST_FIRST.filter((flag) => l.flags?.includes(flag)).map((flag) => t(lang, `short_${flag}`));
  const serious = all.length > 0;
  // Where the minimum fits, the verdict itself already says "uncertain".
  if (est?.confidence === 'baixa' && !fits(verdict(l, est))) all.push(t(lang, 'short_weak'));
  const text = [all.slice(0, 2).join(', '), all.length > 2 && `+${all.length - 2}`].filter(Boolean).join(' ');
  // A weak estimate alone is common: said, but not as an alarm, or the real warnings would drown.
  return { text: serious ? `${t(lang, 'attention')}: ${text}` : text, serious };
}
