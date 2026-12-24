// Which listings the script can tell the truth about.

/**
 * How a listing's bidding rounds are to be told: `staged` when their minimums differ, `now` the round the current price
 * belongs to. Null when the minimums differ but the rounds cannot explain that price: such a listing is passed over.
 */
export function roundsOf(listing) {
  const rounds = listing.rounds ?? [];
  if (new Set(rounds.map((r) => r.min)).size <= 1) return { rounds, staged: false };
  // The script has words for three rounds, counted from the first.
  const complete = rounds.length <= 3 && rounds.every((r, i) => r.n === i + 1 && r.min && r.date);
  const now = rounds.find((r) => r.n === listing.price_round);
  return complete && now?.min === listing.price ? { rounds, staged: true, now } : null;
}

/** The example's next date is at least three weeks away, so the video does not look old within days. */
export function farEnough(listing, updated) {
  const dates = (listing.rounds ?? []).map((r) => r.date).filter(Boolean).sort();
  return !!dates.length && Date.parse(dates[0].slice(0, 10)) - Date.parse(updated.slice(0, 10)) >= 21 * 86_400_000;
}
