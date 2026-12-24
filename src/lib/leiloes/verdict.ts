// The one thing a row says about a listing: does its minimum fit under the maximum bid? No DOM here.
import { short, type Lang } from './format.ts';
import { t } from './i18n.ts';
import type { Estimate, Listing } from './types';

/** 'room': fits. 'near': a little above. 'over': above. 'none': no estimate to judge by. */
export type Mark = 'room' | 'near' | 'over' | 'none';

export interface Verdict {
  mark: Mark;
  /** Reais under (room) or above (near, over) the maximum bid. */
  amount: number;
  /** The market value behind it is a rough guess: never drawn as good news. */
  weak: boolean;
}

/** Up to this share of the minimum above the maximum bid still reads as close. */
export const NEAR = 0.1;

export function verdict(l: Listing, est: Estimate | null): Verdict {
  if (!est || !l.price) return { mark: 'none', amount: 0, weak: false };
  const weak = est.confidence === 'baixa';
  if (est.room >= 0) return { mark: 'room', amount: est.room, weak };
  const amount = -est.room;
  return { mark: est.maxBid > 0 && amount <= NEAR * l.price ? 'near' : 'over', amount, weak };
}

export function verdictText(v: Verdict, lang: Lang): string {
  if (v.mark === 'none') return t(lang, 'v_none');
  const text = t(lang, `v_${v.mark}`, { v: short(v.amount, lang) });
  // Over the maximum on a rough value is still over; only good news needs the warning.
  return v.weak && v.mark === 'room' ? t(lang, 'v_weak', { v: text }) : text;
}
