// Auction words, in both languages, with one line each.
export interface Term { id: string; pt: string; en: string; defPt: string; defEn: string }

const term = (id: string, pt: string, en: string, defPt: string, defEn: string): Term => ({ id, pt, en, defPt, defEn });

export const GLOSSARY: Term[] = [
  term('alienacao', 'Alienação fiduciária', 'Fiduciary lien', 'O imóvel fica em nome do banco até a dívida ser paga. Se não for, vai a leilão.', 'The bank holds title until the debt is paid. If it is not, the property is auctioned.'),
  term('area_privativa', 'Área privativa', 'Private area', 'A área só do imóvel, sem as partes comuns do prédio.', 'The area of the unit alone, without the building’s common parts.'),
  term('area_total', 'Área total', 'Total area', 'A área privativa mais a parte que cabe ao imóvel nas áreas comuns.', 'Private area plus the unit’s share of common areas.'),
  term('avaliacao', 'Avaliação', 'Appraisal', 'O valor que o banco ou o juiz atribuiu ao imóvel. Pode estar longe do preço de mercado.', 'The value the bank or court set. It can be far from the market price.'),
  term('cartorio', 'Cartório de imóveis (RGI)', 'Land registry office', 'Onde fica a matrícula e onde a compra é registrada.', 'Where the property record is kept and the purchase is registered.'),
  term('comissao', 'Comissão do leiloeiro', 'Auctioneer’s commission', 'Paga pelo comprador por cima do lance, em geral 5%.', 'Paid by the buyer on top of the bid, usually 5%.'),
  term('condominio', 'Condomínio', 'Building or estate fee', 'Taxa mensal do prédio. Atrasos podem passar para quem compra.', 'Monthly building fee. Arrears can pass to the buyer.'),
  term('confianca', 'Confiança', 'Confidence', 'Quanto dá para acreditar na estimativa, pela qualidade dos dados.', 'How far the estimate can be trusted, given the data behind it.'),
  term('desconto', 'Desconto', 'Discount', 'Quanto o preço pedido está abaixo da avaliação. Não é lucro.', 'How far the asking price is below the appraisal. It is not profit.'),
  term('desocupacao', 'Ocupação e desocupação', 'Occupancy and eviction', 'Imóvel ocupado pode exigir ação na Justiça para a saída de quem mora, o que leva meses.', 'An occupied property may need a court action to clear it, which takes months.'),
  term('direitos', 'Direitos aquisitivos', 'Purchase rights', 'Vende-se o direito sobre o imóvel, não a propriedade registrada.', 'What is sold is a right over the property, not registered ownership.'),
  term('edital', 'Edital', 'Auction notice', 'O documento oficial com as regras do leilão. Vale mais que o anúncio.', 'The official document with the auction rules. It overrides the advert.'),
  term('extrajudicial', 'Leilão extrajudicial', 'Extrajudicial auction', 'Leilão feito pelo credor, em geral um banco, sem processo na Justiça.', 'Auction run by the creditor, usually a bank, without a court case.'),
  term('fgts', 'FGTS', 'FGTS fund', 'Fundo do trabalhador que pode entrar na compra em alguns casos.', 'A Brazilian employee fund that can go towards a purchase in some cases.'),
  term('fracao', 'Fração ideal', 'Undivided share', 'Uma parte do imóvel inteiro. Quem compra vira sócio dos outros donos.', 'A part of the whole property. The buyer becomes co-owner with the others.'),
  term('iptu', 'IPTU', 'Property tax', 'Imposto anual da prefeitura sobre o imóvel.', 'The city’s yearly property tax.'),
  term('itbi', 'ITBI', 'Transfer tax', 'Imposto da prefeitura sobre a compra. No Rio, cerca de 3%.', 'City tax on the purchase. About 3% in Rio.'),
  term('judicial', 'Leilão judicial', 'Court auction', 'Leilão ordenado por um juiz para pagar uma dívida de um processo.', 'Auction ordered by a judge to pay a debt in a court case.'),
  term('lance_maximo', 'Lance máximo', 'Maximum bid', 'O maior lance que ainda dá o retorno exigido nas premissas.', 'The highest bid that still gives the required return.'),
  term('lance_minimo', 'Lance mínimo', 'Minimum bid', 'O menor valor aceito naquela data.', 'The lowest amount accepted on that date.'),
  term('licitacao', 'Licitação aberta', 'Open tender', 'Venda da Caixa em que se envia proposta até um prazo.', 'A Caixa sale where offers are sent before a deadline.'),
  term('matricula', 'Matrícula', 'Registry record', 'A ficha do imóvel no cartório: dono, área, dívidas e penhoras.', 'The property’s file at the registry: owner, area, debts and seizures.'),
  term('onus', 'Ônus', 'Encumbrance', 'Qualquer dívida ou restrição registrada sobre o imóvel, como penhora.', 'Any debt or restriction recorded on the property, such as a seizure.'),
  term('pracas', '1º e 2º leilão (praça)', 'First and second round', 'Se ninguém compra no 1º, há um 2º, em geral com mínimo menor.', 'If nobody buys in the first round there is a second, usually with a lower minimum.'),
  term('registro', 'Registro', 'Registration', 'Passar o imóvel para o seu nome no cartório. Custa cerca de 1%.', 'Putting the property in your name at the registry. About 1%.'),
  term('retorno', 'Retorno estimado', 'Estimated return', 'Lucro previsto dividido pelo dinheiro investido, no prazo das premissas.', 'Expected profit divided by the money put in, over the assumed period.'),
  term('uso_posse', 'Uso e posse', 'Use and possession', 'Vende-se o direito de usar o imóvel, sem a propriedade.', 'The right to use the property is sold, without ownership.'),
  term('venda_direta', 'Venda direta', 'Direct sale', 'O banco vende pelo preço anunciado, sem disputa de lances.', 'The bank sells at the listed price, with no bidding.'),
  term('venda_online', 'Venda online', 'Online sale', 'Venda da Caixa pela internet, com cronômetro. Vence a maior proposta quando o tempo acaba.', 'A Caixa internet sale with a countdown. The highest offer when it ends wins.'),
];

export const byId = new Map(GLOSSARY.map((entry) => [entry.id, entry]));
