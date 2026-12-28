// Visits to jplepecki.tech/call, sent by the page's own script.
//   { count: 'view' | 'start' }          one anonymous daily total, for everyone
//   { visit_id, visitor_id, data }       details, only after the visitor ticks the box
//   { forget: visitor_id }               they unticked it: delete what was stored
import { getConfig, deviceLabel } from '../../lib/core.js';

const ORIGINS = new Set(['https://jplepecki.tech', 'https://www.jplepecki.tech']);
const LOCAL = /^http:\/\/localhost(:\d+)?$/;
const ID = /^[A-Za-z0-9-]{16,64}$/;
const DAY = 86400 * 1000;
export const KEEP_DAYS = 90; // promised on the call page; keep both in sync
const MAX_NEW_PER_HOUR = 200;

// Anyone can post here, so keep only known fields of the right type. The admin page relies on it.
const str = (v, max = 120) => (typeof v === 'string' ? v.slice(0, max) : null);
const num = (v) => (Number.isFinite(v) && v >= 0 ? Math.round(v * 100) / 100 : null);
function clean(d) {
  const i = d.info && typeof d.info === 'object' ? d.info : {};
  const list = (v, ok) => (Array.isArray(v) ? v.filter(ok).slice(0, 8) : []);
  return {
    active_ms: num(d.active_ms),
    wall_ms: num(d.wall_ms),
    scroll_max: num(d.scroll_max) ?? 0,
    fields: list(d.fields, (f) => ['email', 'purpose', 'details'].includes(f)),
    referrer: str(d.referrer, 300),
    local_time: str(d.local_time, 80),
    info: {
      screen: i.screen ? { w: num(i.screen.w), h: num(i.screen.h), dpr: num(i.screen.dpr) } : null,
      dark: typeof i.dark === 'boolean' ? i.dark : undefined,
      languages: list(i.languages, (l) => typeof l === 'string' && l.length < 20),
      tz: str(i.tz, 60),
      battery: i.battery ? { level: num(i.battery.level), charging: i.battery.charging === true } : null,
      connection: i.connection ? { type: str(i.connection.type, 20), effective: str(i.connection.effective, 20) } : null,
      ua_hints: i.ua_hints
        ? { model: str(i.ua_hints.model, 60), platform: str(i.ua_hints.platform, 40), platformVersion: str(i.ua_hints.platformVersion, 40) }
        : null,
    },
  };
}

const done = (status = 204) => new Response(null, { status, headers: { 'cache-control': 'no-store' } });

export async function onRequestPost({ request, env }) {
  const origin = request.headers.get('origin') || '';
  const local = LOCAL.test(origin) && new URL(request.url).hostname === 'localhost';
  if (!ORIGINS.has(origin) && !local) return done(403);
  const text = await request.text();
  if (text.length > 6000) return done(413);
  let body;
  try {
    body = JSON.parse(text);
  } catch {
    return done(400);
  }
  await getConfig(env); // creates the tables on the first request after a deploy
  const now = Date.now();
  // Every page view sends a count, so old visits go even when nobody new shares theirs.
  await env.DB.prepare('DELETE FROM call_visits WHERE last_at < ?').bind(now - KEEP_DAYS * DAY).run();

  if (body?.count === 'view' || body?.count === 'start') {
    await env.DB.prepare('INSERT INTO call_counts (day, kind, n) VALUES (?, ?, 1) ON CONFLICT(day, kind) DO UPDATE SET n = n + 1')
      .bind(new Date(now).toISOString().slice(0, 10), body.count)
      .run();
    return done();
  }

  if (ID.test(body?.forget || '')) {
    await env.DB.batch([
      env.DB.prepare('UPDATE call_requests SET visit_id = NULL WHERE visit_id IN (SELECT visit_id FROM call_visits WHERE visitor_id = ?)').bind(body.forget),
      env.DB.prepare('DELETE FROM call_visits WHERE visitor_id = ?').bind(body.forget),
    ]);
    return done();
  }

  if (!ID.test(body?.visit_id || '') || !ID.test(body?.visitor_id || '') || typeof body.data !== 'object' || !body.data) return done(400);
  const known = await env.DB.prepare('SELECT visitor_id FROM call_visits WHERE visit_id = ?').bind(body.visit_id).first();
  if (known && known.visitor_id !== body.visitor_id) return done(400);
  if (!known) {
    const { n } = await env.DB.prepare('SELECT COUNT(*) AS n FROM call_visits WHERE first_at > ?').bind(now - 3600 * 1000).first();
    if (n >= MAX_NEW_PER_HOUR) return done(429);
  }
  const cf = request.cf || {};
  const ua = request.headers.get('user-agent') || '';
  const net = { city: cf.city, region: cf.region, country: cf.country, tz: cf.timezone, isp: cf.asOrganization, device: deviceLabel(ua), ua_full: ua.slice(0, 400) };
  await env.DB.batch([
    env.DB.prepare(
      `INSERT INTO call_visits (visit_id, visitor_id, data, net, first_at, last_at) VALUES (?1, ?2, ?3, ?4, ?5, ?5)
       ON CONFLICT(visit_id) DO UPDATE SET data = excluded.data, last_at = excluded.last_at`,
    ).bind(body.visit_id, body.visitor_id, JSON.stringify(clean(body.data)), JSON.stringify(net), now),
  ]);
  return done();
}
