// The short chips that say why a listing is on a list. Only facts from the data: what nobody states is "check".
import { paysCondo } from './estimate.ts';
import { howSold, whoSells } from './classify.ts';
import { money, type Lang } from './format.ts';
import { t, type Key } from './i18n.ts';
import type { Item } from './filter.ts';
import type { PresetId } from './presets.ts';
import type { Estimate, Listing } from './types';

export interface Reason {
  key: Key;
  /** `money` is an amount in reais: print the chip with reasonText, which formats it. */
  params?: Record<string, string | number>;
  tone: 'good' | 'check';
}

export const MAX_REASONS = 5;
/** A smaller margin to market value is not worth a chip. */
const MARGIN_WORTH_SAYING = 10;

export const reasonText = (r: Reason, lang: Lang) =>
  t(lang, r.key, typeof r.params?.money === 'number' ? { ...r.params, money: money(r.params.money, lang) } : r.params);

const good = (key: Key, params?: Reason['params']): Reason => ({ key, tone: 'good', ...(params && { params }) });
const check = (key: Key, params?: Reason['params']): Reason => ({ key, tone: 'check', ...(params && { params }) });

function debtReason(l: Listing): Reason {
  const payers = (paysCondo(l) ? [l.debts?.iptu, l.debts?.condo] : [l.debts?.iptu]);
  if (payers.includes('comprador')) return check('why_buyerDebts');
  if (payers.includes('parcial')) return check('why_partDebts');
  return payers.every((p) => p === 'vendedor') ? good('why_noDebts') : check('why_debts');
}

export function reasons(item: Item, est: Estimate | null, preset: PresetId | null): Reason[] {
  const l = item.listing;
  const low = est?.confidence === 'baixa';

  // A weak estimate supports no claim about money.
  let margin: Reason | false = false;
  let room: Reason | false = false;
  if (est && !low && l.price) {
    const pct = Math.floor(((est.marketValue - l.price) / est.marketValue) * 100);
    margin = pct >= MARGIN_WORTH_SAYING && good('why_margin', { v: pct });
    room = est.room >= 0 && good('why_room', { money: Math.floor(est.room) });
  }

  const occupancy =
    l.occupancy === 'livre' ? good('why_vacant') : check(l.occupancy === 'ocupado' ? 'why_occupied' : 'why_occupancy');

  const n = l.market?.n;
  const confidence =
    est?.confidence === 'alta' && n !== undefined ? good('why_comps', { n })
    : est?.confidence === 'media' && check('why_confMid');

  const who = whoSells(l);
  // A bank named on a court auction is the creditor, not the seller.
  const court = howSold(l) === 'judicial';
  const seller = !court && (who === 'caixa' ? good('why_caixa') : who === 'banco' && good('why_bank'));

  const money_ = preset === 'flip' ? [margin, room] : [room, margin];
  const rest = preset === 'flip' ? [seller, confidence] : [confidence, seller];
  return [low && check('why_confLow'), ...money_, occupancy, debtReason(l), ...rest]
    .filter((r): r is Reason => !!r)
    .slice(0, MAX_REASONS);
}
