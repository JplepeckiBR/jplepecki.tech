// What may be shown of an address: the street, never a house, unit, block or lot number.
// Both functions are injected into the recorded page, so each one is self-contained.

/** "Rua 24 de Maio, nº 30, apto 2" → "Rua 24 de Maio". Empty when no street can be told apart. */
export function streetName(address) {
  const text = (address ?? '').replace(/\([^)]*\)?/g, ' ').replace(/\s+/g, ' ');
  const type = /(?<!\p{L})(?:rua|r\.|avenida|av\.?|estrada|estr\.|praça|praca|alameda|al\.|travessa|rodovia|rod\.|largo|boulevard|ladeira|beco|caminho|servidão)(?=[\s.])/iu.exec(text);
  if (!type) return '';
  let street = text.slice(type.index).split(/[,;|]|\s[-–—]|[-–—]\s|\s(?:n[º°]|n\.|núm\.|n[úu]mero)|\sn\s(?=\d)|\ss\/?n\b|\s(?:apto?|apartamento|bloco|bl|lote|lt|quadra|qd|unidade|cobertura|sala|loja|casa|km)\b\.?(?=\s*(?:\d|[a-z]\b|$))/i)[0];
  // Numbers that are part of a name: "Rua 10", "Rua 24 de Maio", "Rodovia RJ-104".
  const named = street
    .replace(/^(\p{L}+\.?\s+)(\d+)(?![\d.])/u, (all, before, number) => before + '_'.repeat(number.length))
    .replace(/\d+[º°]?(?=\s+de\s+(?:janeiro|fevereiro|março|marco|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro)\b)/gi, (all) => '_'.repeat(all.length))
    .replace(/\b(?:RJ|BR)[- ]?\d{3}\b/gi, (all) => '_'.repeat(all.length))
    .replace(/(?<=\s(?:dos|das|do|da|de)\s+)\d+(?=\s+(?!(?:apto?|apartamento|bloco|bl|casa|lote|quadra|sala|loja|km|unidade|cobertura|fundos)\b)\p{L}{2})/giu, (all) => '_'.repeat(all.length));
  const number = named.search(/\d/);
  if (number >= 0) street = street.slice(0, number);
  return street.replace(/(?:[\s.,:º°–-]|\s(?:n|nr|no)(?=[\s.º°]*$))+$/i, '').trim();
}

/**
 * The check, written apart from the cleaning: the text from its street name on, if a number follows the name.
 * `whole` marks an address field, where any other number is wrong too.
 */
export function strayNumber(text, whole = false) {
  const type = /(?<!\p{L})(?:rua|r\.|avenida|av\.|estrada|estr\.|praça|alameda|travessa|rodovia|largo|ladeira|beco)(?=\.?\s+['"]?[\p{L}\d])/iu.exec(text);
  if (!type && !whole) return null;
  const from = type ? text.slice(type.index) : text;
  const rest = from
    .replace(/^\p{L}+\.?\s+\d+/u, '')
    .replace(/\d+[º°]?\s+de\s+(?:janeiro|fevereiro|março|marco|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro)/gi, '')
    .replace(/\b(?:RJ|BR)[- ]?\d{3}\b/gi, '')
    .replace(/(?<=\s(?:dos|das|do|da|de)\s+)\d+(?=\s+(?!(?:apto?|apartamento|bloco|bl|casa|lote|quadra|sala|loja|km|unidade|cobertura|fundos)\b)\p{L}{2})/giu, '');
  return /\d/.test(rest) ? from : null;
}
