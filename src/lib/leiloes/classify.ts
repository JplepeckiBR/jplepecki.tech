// How a property is sold and who sells it: the two things the card icons say. Unknown is never guessed.
import type { Listing } from './types';

export const HOWS = ['judicial', 'extrajudicial', 'licitacao', 'online', 'direta', 'desconhecido'] as const;
export type How = (typeof HOWS)[number];

/** 'leiloeiro': a private seller, or an auctioneer's listing that does not name the seller. */
export const WHOS = ['caixa', 'banco', 'justica', 'leiloeiro', 'desconhecido'] as const;
export type Who = (typeof WHOS)[number];

// Matched on accent-free text: \b does not see a word end after "ú".
const BANK = /\b(itau|bradesco|santander|banco|bb|brb|safra|inter|daycoval|pan|emgea|sicoob|sicredi|banrisul|btg)\b/i;

export function howSold(l: Listing): How {
  if (l.sale === 'licitacao_aberta') return 'licitacao';
  if (l.sale === 'venda_online') return 'online';
  if (l.sale === 'venda_direta') return 'direta';
  // An auction whose page does not say whether a court ordered it stays unknown.
  return l.sale === 'leilao' && l.modality ? l.modality : 'desconhecido';
}

export function whoSells(l: Listing): Who {
  if (/caixa/i.test(l.seller ?? '')) return 'caixa';
  if (l.modality === 'judicial') return 'justica';
  if (l.seller && BANK.test(l.seller.normalize('NFD').replace(/[\u0300-\u036f]/g, ''))) return 'banco';
  return l.seller || l.auctioneer ? 'leiloeiro' : 'desconhecido';
}
