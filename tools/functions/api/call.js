// Public endpoint behind the form on jplepecki.tech/call. It is a plain HTML form post:
// save the answers, then redirect the visitor to the booking calendar.
import { getConfig } from '../../lib/core.js';

// Keep in sync with CAL_URL in the main site's src/config/site.ts. It is fixed here, never read
// from the form, so this endpoint can't be used to redirect people to someone else's site.
const CAL_URL = 'https://calendar.notion.com/meet/joaolepecki/qb673yrq';

// Notion's booking page reads ?email= and fills in its email box, so nobody types it twice. It has no
// such parameter for the name, so the form doesn't ask for one: Notion does.
function calendarFor(email) {
  const url = new URL(CAL_URL);
  url.searchParams.set('email', email);
  return url.toString();
}

const NOT_SAVED_URL = 'https://jplepecki.tech/call/#not-saved';

const HOUR = 3600 * 1000;
const MAX_PER_HOUR = 30; // all visitors together: stops a bot from filling the database

// name: no longer on the form, still accepted from copies of the page cached before it was removed.
const LIMITS = { name: 120, email: 254, purpose: 80, details: 2000, visit_id: 64 };

// 303 makes the browser follow with a GET, so refreshing the calendar never re-sends the form.
const seeOther = (location) => new Response(null, { status: 303, headers: { location, 'cache-control': 'no-store' } });

export async function onRequestPost({ request, env }) {
  try {
    const form = await request.formData();

    // Hidden from people. Only bots fill it in, and they get no hint that it was dropped.
    if (form.get('website')) return seeOther(CAL_URL);

    const row = {};
    for (const [field, max] of Object.entries(LIMITS)) {
      row[field] = String(form.get(field) ?? '').trim().slice(0, max);
    }
    if (!row.purpose || !/^[^\s@]+@[^\s@]+$/.test(row.email)) return seeOther(NOT_SAVED_URL);

    await getConfig(env); // creates the table on the first request after a deploy
    const now = Date.now();
    const { n } = await env.DB.prepare('SELECT COUNT(*) AS n FROM call_requests WHERE at > ?').bind(now - HOUR).first();
    if (n >= MAX_PER_HOUR) return seeOther(NOT_SAVED_URL);

    await env.DB.prepare('INSERT INTO call_requests (name, email, purpose, details, visit_id, at) VALUES (?, ?, ?, ?, ?, ?)')
      .bind(row.name, row.email, row.purpose, row.details, row.visit_id || null, now)
      .run();
    return seeOther(calendarFor(row.email));
  } catch (e) {
    console.error('call request not saved:', e.message);
    return seeOther(NOT_SAVED_URL);
  }
}
