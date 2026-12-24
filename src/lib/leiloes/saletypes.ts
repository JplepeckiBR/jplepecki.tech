// What each way of selling means for a buyer, in plain words. Checked against the sources listed with each entry
// (December 2026). The edital of the property always wins, and the text says so where it matters.
import type { How, Who } from './classify.ts';
import type { Lang } from './format.ts';

export type Bi = Record<Lang, string>;
export interface Source { label: string; url: string }

export const POINTS = ['contestation', 'financing', 'commission', 'occupancy', 'debts'] as const;
export type Point = (typeof POINTS)[number];

export type SaleType = { name: Bi; summary: Bi; sources: Source[] } & Record<Point, Bi>;

export const POINT_LABELS: Record<Point, Bi> = {
  contestation: { pt: 'Risco de alguém contestar', en: 'Risk of a challenge' },
  financing: { pt: 'Financiamento e FGTS', en: 'Loan and FGTS (employee fund)' },
  commission: { pt: 'Comissão', en: 'Commission' },
  occupancy: { pt: 'Quem mora no imóvel', en: 'Occupants' },
  debts: { pt: 'Quem paga dívidas antigas', en: 'Who pays old debts' },
};

const bi = (pt: string, en: string): Bi => ({ pt, en });
const source = (label: string, url: string): Source => ({ label, url });

const CPC = source('CPC (Lei 13.105/2015), arts. 879–908', 'https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2015/lei/l13105compilada.htm');
const L9514 = source('Lei 9.514/1997, arts. 26–30', 'https://www.planalto.gov.br/ccivil_03/leis/l9514.htm');
const CTN = source('CTN, art. 130', 'https://www.planalto.gov.br/ccivil_03/leis/l5172compilado.htm');
const CC = source('Código Civil, art. 1.345', 'https://www.planalto.gov.br/ccivil_03/leis/2002/l10406compilada.htm');
const STJ = source('STJ, Tema 1134', 'https://www.stj.jus.br/sites/portalp/Paginas/Comunicacao/Noticias/2024/30102024-Mesmo-com-previsao-no-edital--arrematante-nao-responde-por-divida-tributaria-anterior-a-alienacao-do-imovel.aspx');
const CAIXA_SFI = source('Caixa: edital de Leilão SFI 0053/0226 (exemplo)', 'https://venda-imoveis.caixa.gov.br/editais/EL00530226CPARE.PDF');
const CAIXA_LICITACAO = source('Caixa: edital de Licitação Aberta 0075/0325 (exemplo)', 'https://venda-imoveis.caixa.gov.br/editais/EA00750325CPVERE.PDF');
const CAIXA_ONLINE = source('Caixa: regras da Venda Online e Compra Direta', 'https://venda-imoveis.caixa.gov.br/editais/regras-VOL/comocomprar.pdf?v=01');

export const HOW_TYPES: Record<How, SaleType> = {
  judicial: {
    name: bi('Leilão judicial', 'Court auction'),
    summary: bi('Um juiz manda vender o imóvel para pagar uma dívida cobrada na Justiça.', 'A judge orders the sale to pay a debt claimed in court.'),
    contestation: bi(
      'Assinado o auto (o registro da venda), a compra vale. Ainda pode ser anulada por preço baixo demais ou outra falha. Se houver um ônus registrado sobre o imóvel (como uma hipoteca) que o edital não citou, dá para desistir, provando em 10 dias.',
      'Once the record of sale is signed, the purchase stands. It can still be voided for a price that is too low or another flaw. If the property carries a registered charge (such as a mortgage) that the notice left out, you can withdraw by proving it within 10 days.'),
    financing: bi(
      'Em regra paga-se na hora. A lei permite propor por escrito, antes de o leilão começar, 25% à vista e o resto em até 30 meses, com o imóvel em garantia. Na 1ª data, a proposta não pode ficar abaixo da avaliação. FGTS e financiamento: não conte com eles sem o edital prever.',
      'As a rule you pay at once. The law lets you offer in writing, before the auction starts, 25% down and the rest within 30 months, secured on the property. On the first date the offer cannot be below the appraisal. Do not count on a loan or FGTS unless the notice provides for it.'),
    commission: bi('Do leiloeiro, por fora do lance. Em geral 5%; o edital diz.', 'To the auctioneer, on top of the bid. Usually 5%; the notice says.'),
    occupancy: bi(
      'Depois do pagamento, o juiz expede a ordem para você entrar na posse. Se houver alguém morando, a saída pode demorar.',
      'After payment the judge issues an order giving you possession. If someone lives there, getting them out can take time.'),
    debts: bi(
      'IPTU antigo sai do preço pago e não passa para você, mesmo que o edital diga o contrário (vale para editais publicados depois da decisão do STJ, de outubro de 2024). Condomínio antigo também deve sair do preço, mas leia o edital: pode sobrar para quem compra.',
      'Old property tax is paid out of your price and does not pass to you, even if the notice says otherwise (for notices published after the October 2024 ruling of Brazil’s higher court). Old building fees should also come out of the price, but read the notice: some may be left to the buyer.'),
    sources: [CPC, CTN, STJ, CC],
  },
  extrajudicial: {
    name: bi('Leilão extrajudicial', 'Out-of-court auction'),
    summary: bi('O credor, em geral um banco, vende sem juiz o imóvel de quem não pagou o financiamento.', 'The lender, usually a bank, sells without a judge the property of someone who did not pay the loan.'),
    contestation: bi(
      'O antigo dono pode ir à Justiça, por exemplo dizendo que não foi avisado. Ele também tem preferência para recomprar até o 2º leilão.',
      'The former owner can go to court, for example saying they were not notified. They also have first right to buy it back until the second round.'),
    financing: bi('Depende do edital. Muitos pedem pagamento à vista.', 'Depends on the notice. Many require full payment at once.'),
    commission: bi('Do leiloeiro, por fora do lance. Em geral 5%; o edital diz.', 'To the auctioneer, on top of the bid. Usually 5%; the notice says.'),
    occupancy: bi(
      'Muitas vezes há alguém morando. Você precisa pedir a saída; a lei prevê uma ordem rápida do juiz, com 60 dias para desocupar.',
      'Someone often lives there. You must ask for them to leave; the law provides a fast court order giving 60 days to move out.'),
    debts: bi(
      'Depende do edital. A lei cobra o antigo dono até o credor tomar posse, mas prefeitura e condomínio podem cobrar de quem compra.',
      'Depends on the notice. The law charges the former owner until the lender takes possession, but the city and the building can still bill the buyer.'),
    sources: [L9514, CTN, CC],
  },
  licitacao: {
    name: bi('Licitação aberta', 'Open tender'),
    summary: bi('O dono do imóvel recebe ofertas até uma data marcada. Vence a maior, acima do mínimo.', 'The owner takes offers until a set date. The highest one above the minimum wins.'),
    contestation: bi('Depende de como o vendedor obteve o imóvel. Confira a matrícula (a ficha do imóvel no cartório).', 'Depends on how the seller got the property. Check the registry record.'),
    financing: bi('Depende do edital.', 'Depends on the notice.'),
    commission: bi('Se um leiloeiro conduzir, em geral 5% por fora do lance. O edital diz.', 'If an auctioneer runs it, usually 5% on top of the offer. The notice says.'),
    occupancy: bi('Em geral vendido como está. Desocupar costuma ficar com quem compra.', 'Usually sold as it is. Clearing it tends to fall on the buyer.'),
    debts: bi('Depende do edital. Pela lei, quem compra pode ser cobrado pelo condomínio antigo.', 'Depends on the notice. By law a buyer can be billed for old building fees.'),
    sources: [CC, CTN],
  },
  online: {
    name: bi('Venda online', 'Online sale'),
    summary: bi('Ofertas pela internet com cronômetro. Vence a maior quando o tempo acaba.', 'Internet offers against a countdown. The highest when time runs out wins.'),
    contestation: bi('Depende de como o vendedor obteve o imóvel. Confira a matrícula (a ficha do imóvel no cartório).', 'Depends on how the seller got the property. Check the registry record.'),
    financing: bi('Depende das regras do vendedor e do anúncio.', 'Depends on the seller’s rules and the advert.'),
    commission: bi('Depende do vendedor. Confira as regras.', 'Depends on the seller. Check the rules.'),
    occupancy: bi('Confira antes de ofertar. Se houver alguém, desocupar costuma ficar com você.', 'Check before offering. If someone lives there, clearing it tends to fall on you.'),
    debts: bi('Depende das regras do vendedor. Pela lei, quem compra pode ser cobrado pelo condomínio antigo.', 'Depends on the seller’s rules. By law a buyer can be billed for old building fees.'),
    sources: [CC, CTN],
  },
  direta: {
    name: bi('Venda direta', 'Direct sale'),
    summary: bi('Preço anunciado, sem disputa de lances.', 'A listed price, with no bidding.'),
    contestation: bi('Depende de como o vendedor obteve o imóvel. Confira a matrícula (a ficha do imóvel no cartório).', 'Depends on how the seller got the property. Check the registry record.'),
    financing: bi('Depende do vendedor.', 'Depends on the seller.'),
    commission: bi('Depende do vendedor. Confira as regras.', 'Depends on the seller. Check the rules.'),
    occupancy: bi('Confira antes de propor. Se houver alguém, desocupar costuma ficar com você.', 'Check before offering. If someone lives there, clearing it tends to fall on you.'),
    debts: bi('Depende do contrato. Pela lei, quem compra pode ser cobrado pelo condomínio antigo.', 'Depends on the contract. By law a buyer can be billed for old building fees.'),
    sources: [CC, CTN],
  },
  desconhecido: {
    name: bi('Tipo não informado', 'Type not stated'),
    summary: bi('O anúncio não diz como é a venda. Leia o edital antes de qualquer coisa.', 'The advert does not say how it is sold. Read the notice before anything else.'),
    contestation: bi('Não dá para saber sem o edital.', 'Cannot be known without the notice.'),
    financing: bi('Não dá para saber sem o edital.', 'Cannot be known without the notice.'),
    commission: bi('Não dá para saber sem o edital.', 'Cannot be known without the notice.'),
    occupancy: bi('Trate como ocupado até provar o contrário.', 'Treat it as occupied until shown otherwise.'),
    debts: bi('Não dá para saber sem o edital.', 'Cannot be known without the notice.'),
    sources: [],
  },
};

const caixaContest = bi(
  'Se a Justiça anular a compra em decisão final, a Caixa devolve o que você pagou, com correção da poupança, mas sem indenização. Pode haver ações que o anúncio não cita.',
  'If a court voids the purchase with a final ruling, Caixa returns what you paid, adjusted at the savings rate, with no damages. There may be lawsuits the advert does not mention.');
const caixaOccupancy = bi('Vendido como está. Se houver alguém morando, desocupar é por sua conta.', 'Sold as it is. If someone lives there, clearing it is up to you.');
const caixaOnlineMoney = bi(
  'Só se o anúncio permitir, com aprovação antes de ofertar. Entrada de pelo menos 5% com dinheiro seu, paga em 2 dias úteis.',
  'Only if the advert allows it, approved before you offer. At least 5% down from your own money, paid within 2 business days.');
const caixaOnlineFee = bi('Sem comissão de leiloeiro. O corretor credenciado é pago pela Caixa.', 'No auctioneer’s commission. Caixa pays its accredited broker.');
const caixaOnlineDebts = bi(
  'O anúncio de cada imóvel diz. Se não falar do condomínio (nem na proposta), a Caixa paga o antigo. Há prazo para mandar os comprovantes: 60 dias após a proposta.',
  'Each advert says. If it says nothing about building fees (nor does the offer form), Caixa pays the old ones. Proof must be sent within 60 days of the offer.');

/** Caixa sells under its own names and rules, which differ from other sellers'. */
export const CAIXA_TYPES: Partial<Record<How, SaleType>> = {
  extrajudicial: {
    name: bi('Leilão SFI (Caixa)', 'SFI auction (Caixa)'),
    summary: bi('Leilão extrajudicial da Caixa: imóvel de quem não pagou o financiamento. Tem 1º e 2º leilão.', 'Caixa’s out-of-court auction of a property whose loan was not paid. It has two rounds.'),
    contestation: bi(
      'O antigo dono tem preferência para recomprar e pode ir à Justiça. Se a compra for anulada em decisão final, a Caixa devolve o que você pagou, sem indenização.',
      'The former owner has first right to buy it back and can go to court. If a final ruling voids the purchase, Caixa returns what you paid, with no damages.'),
    financing: bi(
      'Só se o anúncio do imóvel permitir, com crédito aprovado antes do leilão. Entrada de pelo menos 5% com dinheiro seu.',
      'Only if the property’s advert allows it, with credit approved before the auction. At least 5% down from your own money.'),
    commission: bi('5% ao leiloeiro, por fora do lance, pago no dia.', '5% to the auctioneer, on top of the bid, paid that day.'),
    occupancy: caixaOccupancy,
    debts: bi(
      'No edital conferido, quem compra levanta e paga todo o IPTU e condomínio atrasados. Confira o edital do seu leilão.',
      'In the notice checked, the buyer finds out and pays all overdue property tax and building fees. Check the notice for your auction.'),
    sources: [CAIXA_SFI, L9514],
  },
  licitacao: {
    name: bi('Licitação Aberta (Caixa)', 'Open tender (Caixa)'),
    summary: bi('Imóvel que já é da Caixa. Lances no site de um leiloeiro, em data marcada.', 'A property Caixa already owns. Bids on an auctioneer’s site on a set date.'),
    contestation: caixaContest,
    financing: bi(
      'Só se o anúncio permitir, com aprovação antes da disputa. Entrada de pelo menos 5% com dinheiro seu.',
      'Only if the advert allows it, approved before the bidding. At least 5% down from your own money.'),
    commission: bi('5% ao leiloeiro, por fora do lance, pago no dia.', '5% to the auctioneer, on top of the bid, paid that day.'),
    occupancy: caixaOccupancy,
    debts: bi(
      'Veja o anúncio e o edital. No edital conferido: quem compra paga todo o IPTU atrasado e o condomínio até 10% da avaliação; a Caixa paga o que passar disso.',
      'See the advert and the notice. In the notice checked, the buyer pays all overdue property tax and building fees up to 10% of the appraisal; Caixa pays the excess.'),
    sources: [CAIXA_LICITACAO],
  },
  online: {
    name: bi('Venda Online (Caixa)', 'Online sale (Caixa)'),
    summary: bi('Propostas no site da Caixa enquanto o cronômetro corre. Vence a maior.', 'Offers on Caixa’s site while the countdown runs. The highest wins.'),
    contestation: caixaContest,
    financing: caixaOnlineMoney,
    commission: caixaOnlineFee,
    occupancy: caixaOccupancy,
    debts: caixaOnlineDebts,
    sources: [CAIXA_ONLINE],
  },
  direta: {
    name: bi('Venda Direta (Caixa)', 'Direct sale (Caixa)'),
    summary: bi('A Caixa chama de Compra Direta: leva a primeira proposta igual ou acima do mínimo.', 'Caixa calls it Compra Direta: the first offer at or above the minimum gets it.'),
    contestation: caixaContest,
    financing: caixaOnlineMoney,
    commission: caixaOnlineFee,
    occupancy: caixaOccupancy,
    debts: caixaOnlineDebts,
    sources: [CAIXA_ONLINE],
  },
};

export const WHO_TYPES: Record<Who, { name: Bi; line: Bi }> = {
  caixa: { name: bi('Caixa', 'Caixa'), line: bi('O banco federal Caixa, com regras próprias.', 'The federal bank Caixa, which has its own rules.') },
  banco: { name: bi('Banco', 'Bank'), line: bi('Outro banco ou credor. As regras estão no edital dele.', 'Another bank or lender. Its rules are in its notice.') },
  justica: { name: bi('Justiça', 'Court'), line: bi('A venda é ordenada por um juiz.', 'A judge orders the sale.') },
  leiloeiro: {
    name: bi('Leiloeiro ou vendedor particular', 'Auctioneer or private seller'),
    line: bi('Um vendedor particular, ou um anúncio de leiloeiro que não diz quem vende.', 'A private seller, or an auctioneer’s advert that does not name the seller.'),
  },
  desconhecido: { name: bi('Vendedor não informado', 'Seller not stated'), line: bi('O anúncio não diz quem vende.', 'The advert does not say who sells.') },
};

export const saleType = (how: How, who: Who): SaleType => (who === 'caixa' && CAIXA_TYPES[how]) || HOW_TYPES[how];

/** The words behind the two icons, for a tooltip and the accessible name. */
export function iconLabel(how: How, who: Who, lang: Lang): string {
  const type = saleType(how, who);
  // Caixa's own names already say who.
  const named = who === 'caixa' && !!CAIXA_TYPES[how];
  return named || who === 'desconhecido' ? type.name[lang] : `${type.name[lang]} · ${WHO_TYPES[who].name[lang]}`;
}
