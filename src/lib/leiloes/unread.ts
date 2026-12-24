/**
 * Sites that may have property for sale in RJ and that we do not read, because they refuse automatic
 * readers. We never work around that: the page links to them instead. See apps/leiloes/docs/sources.md.
 * Auctioneers' addresses come from JUCERJA's or the state court's official register (24 Dec 2026), except
 * Cravo, Fidalgo, NS, Portal Bayit and PW, found by search.
 */
export type Group = 'auctioneers' | 'platforms' | 'sellers' | 'searches';
export interface Unread { name: string; url: string; }

export const REGISTER_URL = 'https://www.jucerja.rj.gov.br/AuxiliaresComercio/Leiloeiros';

export const UNREAD: Record<Group, Unread[]> = {
  auctioneers: [
    { name: 'Brame Leilões', url: 'https://brameleiloes.com.br' },
    { name: 'Calil Leilões', url: 'https://www.calilleiloes.com.br' },
    { name: 'Cravo Leilões', url: 'https://cravoleiloes.com.br' },
    { name: 'Daniel Garcia Leilões', url: 'https://danielgarcialeiloes.com.br' },
    { name: 'Destak Leilões', url: 'https://www.destakleiloes.com.br' },
    { name: 'Elizabeth Amorim', url: 'https://leiloeiraelizabethamorim.com.br' },
    { name: 'Erika Maciel', url: 'https://www.leiloeiraerikamaciel.com.br' },
    { name: 'Fernando Leiloeiro', url: 'https://fernandoleiloeiro.com.br' },
    { name: 'Fidalgo Leilões', url: 'https://www.fidalgoleiloes.com.br' },
    { name: 'Foco Leilões', url: 'https://focoleiloes.com.br' },
    { name: 'João Emílio', url: 'https://joaoemilio.com.br' },
    { name: 'Jonas Leiloeiro', url: 'https://jonasleiloeiro.com.br' },
    { name: 'JV Leilões', url: 'https://jvleiloes.lel.br' },
    { name: 'Lance Já', url: 'https://www.lanceja.com.br' },
    { name: 'Leiloeiro Nacif', url: 'https://leiloeironacif.com' },
    { name: 'Leje', url: 'https://leje.com.br' },
    { name: 'Lucas Leiloeiro', url: 'https://www.lucasleiloeiro.com.br' },
    { name: 'Machado Leilões', url: 'https://machadoleiloes.com.br' },
    { name: 'Mauro Marcello', url: 'https://mauromarcello.lel.br' },
    { name: 'M. Lázaro Leilões', url: 'https://mlazaroleiloes.com.br' },
    { name: 'MV Leilões', url: 'https://mvleiloes.com.br' },
    { name: 'NS Leilões', url: 'https://www.nsleiloes.com.br/leilao/lotes/imoveis' },
    { name: 'Portal Bayit', url: 'https://www.portalbayit.com.br' },
    { name: 'PW Leilões', url: 'https://www.pwleiloes.com.br' },
    { name: 'Silva Leilões', url: 'https://www.silvaleiloes.com.br' },
    { name: 'Teles Leilões', url: 'https://www.telesleiloes.com.br' },
    { name: 'WMS Leilões', url: 'https://wmsleiloes.com.br' },
  ],
  platforms: [
    { name: 'Milan Leilões', url: 'https://milanleiloes.com.br' },
    { name: 'Pestana Leilões', url: 'https://pestanaleiloes.com.br' },
    { name: 'Sodré Santoro', url: 'https://sodresantoro.com.br' },
    { name: 'Superbid', url: 'https://superbid.net' },
  ],
  sellers: [
    { name: 'BRB', url: 'https://www.brb.com.br' },
    { name: 'Comprei (PGFN)', url: 'https://comprei.pgfn.gov.br' },
    { name: 'Pagimovel', url: 'https://www.pagimovel.com.br' },
    { name: 'Resale', url: 'https://www.resale.com.br' },
    { name: 'Rioprevidência', url: 'https://www.rioprevidencia.rj.gov.br' },
    { name: 'Santander Imóveis', url: 'https://santanderimoveis.com.br' },
    { name: 'TRT da 1ª Região', url: 'https://www.trt1.jus.br' },
    { name: 'Vitrine Bradesco', url: 'https://vitrinebradesco.com.br' },
  ],
  searches: [
    { name: 'Leilão Imóvel', url: 'https://leilaoimovel.com.br' },
    { name: 'Nexus Leilões', url: 'https://nexusleiloes.com.br/leilao-de-imoveis/rj' },
    { name: 'Spy Leilões', url: 'https://www.spyleiloes.com.br/imoveis-leilao/rj' },
  ],
};
