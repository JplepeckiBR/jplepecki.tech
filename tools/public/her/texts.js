// Every piece of text on her page, with its default. Her page, the admin editor and
// the server all read this list, so nothing she sees is hard-coded anywhere else.
//
// Saved values override the default. A saved empty value hides that text.
// Toggles default to on. `vars` lists placeholders that get filled in.

export const TEXT_GROUPS = [
  {
    title: 'Pink phone at the top',
    fields: [
      { key: 'show_villa', type: 'toggle', label: 'Show the pink phone', def: true },
      { key: 'villa_alert', label: 'Headline', def: "I've got a text!" },
      { key: 'villa_text', label: 'Message', def: "JP is in Brazil for a few weeks. One envelope a week until he's back.", multi: true },
      { key: 'recoupling_label', label: 'Countdown label (needs a date below)', def: '#recoupling' },
      { key: 'recoupling_in', label: 'Word before the countdown', def: 'in' },
      { key: 'recoupling_done', label: 'Shown when the countdown ends', def: 'is today' },
    ],
  },
  {
    title: 'Postcard',
    fields: [
      { key: 'show_flight', type: 'toggle', label: 'Show the flags and flight path', def: true },
      { key: 'flight_from', label: 'From', def: 'BOS' },
      { key: 'flight_to', label: 'To', def: 'RIO' },
      { key: 'title', label: 'Title', def: '' },
      { key: 'intro', label: 'Note', def: '', multi: true },
    ],
  },
  {
    title: 'Envelopes',
    fields: [
      { key: 'show_stamps', type: 'toggle', label: 'Show the stamp and postmark', def: true },
      { key: 'stamp_text', label: 'Stamp text', def: 'BRASIL' },
      { key: 'postmark_text', label: 'Postmark city', def: 'RIO' },
      { key: 'opens_in', label: 'Above the countdown', def: 'opens in' },
      { key: 'pw_placeholder', label: 'Password box hint', def: 'password' },
      { key: 'open_button', label: 'Open button', def: 'Open' },
      { key: 'ready_ribbon', label: 'Corner ribbon when ready', def: 'new text!' },
      { key: 'untitled', label: 'Envelope with no title', def: 'Untitled' },
    ],
  },
  {
    title: 'Replies (when an envelope has none of its own)',
    fields: [
      { key: 'early_1', label: '1st early try', def: 'Too early! This one opens in {countdown}.', vars: '{countdown} {attempt}' },
      { key: 'early_2', label: '2nd early try', def: 'Attempt #{attempt}. Nice try.', vars: '{countdown} {attempt}' },
      { key: 'early_3', label: '3rd try and after', def: 'Attempt #{attempt}. Still locked. {countdown} to go.', vars: '{countdown} {attempt}' },
      { key: 'wrong', label: 'Wrong password', def: 'Wrong password. Check the list I gave you.' },
      { key: 'attempt_meta', label: 'Small line under an early try', def: 'attempt #{attempt}', vars: '{attempt}' },
      { key: 'right_pw', label: 'Added when the password was right but early', def: 'right password, wrong time' },
    ],
  },
  {
    title: 'Bottom of the page',
    fields: [
      { key: 'show_couple', type: 'toggle', label: 'Show the two geckos', def: true },
      { key: 'coupled', label: 'Line under the geckos', def: 'coupled up · BOS ⇄ RIO' },
      { key: 'signoff', label: 'Sign-off', def: '', multi: true },
      { key: 'privacy_link', label: 'Link that reopens the privacy screen', def: 'privacy · what JP can see' },
    ],
  },
  {
    title: 'Privacy screen (first visit)',
    note: 'The list of what gets recorded and the "basics" explanation are fixed, so they always match what the page actually collects.',
    fields: [
      { key: 'consent_alert', label: 'Headline', def: "I've got a text!" },
      { key: 'consent_title', label: 'Title', def: 'Before you open anything' },
      { key: 'who_q', label: 'Who question', def: 'Who is this?' },
      { key: 'who_her', label: 'Answer 1', def: "I'm the girlfriend" },
      { key: 'who_friend', label: 'Answer 2', def: "I'm a friend, just visiting" },
      { key: 'consent_intro', label: 'Text before the list', def: 'Then choose how much this page records. JP sees it all in his admin page.', multi: true },
      { key: 'precise_label', label: 'Precise location checkbox', def: 'Also share my precise location (your phone will ask)' },
      { key: 'who_hint', label: 'Hint before choosing', def: 'pick who you are first ↑' },
      { key: 'btn_full', label: 'Full tracking button', def: "I'm in, track everything" },
      { key: 'btn_basic', label: 'Basics button', def: 'Just the basics' },
    ],
  },
  {
    title: 'Other',
    fields: [
      { key: 'page_title', label: 'Browser tab title', def: 'For you' },
      { key: 'loading', label: 'While loading', def: 'unsealing…' },
      { key: 'error', label: 'If it can’t load', def: "Couldn't reach the envelopes. Check your connection and pull to refresh.", multi: true },
    ],
  },
];

export const TEXT_FIELDS = TEXT_GROUPS.flatMap((g) => g.fields);
export const TEXT_KEYS = TEXT_FIELDS.map((f) => f.key);
const DEFAULTS = Object.fromEntries(TEXT_FIELDS.map((f) => [f.key, f.def]));

// Resolve a value from saved settings: missing → default, saved → as saved ('' hides).
export function textOf(settings, key) {
  const v = settings?.[key];
  const f = TEXT_FIELDS.find((x) => x.key === key);
  if (v === undefined || v === null) return DEFAULTS[key];
  if (f?.type === 'toggle') return v !== '0';
  return v;
}
