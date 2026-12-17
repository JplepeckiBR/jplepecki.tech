// Her side of the countdown. Every call must carry the secret link key in `x-key`.
// The server is the only thing that decides whether an envelope is open; the
// countdown in the browser is decoration.
import { json, notFound, safeEqual, makeToken, deviceLabel, normalize, getConfig } from '../../../lib/core.js';

const DEFAULT_EARLY = [
  'Too early. This one opens in {countdown}. The villa has been notified.',
  'Attempt #{attempt}. Producers are reviewing the footage.',
  'Attempt #{attempt}. Keep this up and you will be dumped from the island. {countdown} to go.',
];
const DEFAULT_WRONG = "Wrong password. Not my type on paper.";

function countdown(ms) {
  const s = Math.max(0, Math.floor(ms / 1000));
  const d = Math.floor(s / 86400);
  const h = Math.floor((s % 86400) / 3600);
  const m = Math.floor((s % 3600) / 60);
  if (d > 0) return `${d}d ${h}h`;
  if (h > 0) return `${h}h ${m}m`;
  return `${Math.max(1, m)}m`;
}

const fill = (tpl, vars) => tpl.replace(/\{(\w+)\}/g, (_, k) => (k in vars ? String(vars[k]) : `{${k}}`));

async function settings(env) {
  const { results } = await env.DB.prepare('SELECT key, value FROM settings').all();
  const s = Object.fromEntries(results.map((r) => [r.key, r.value]));
  return {
    title: s.title || '',
    intro: s.intro || '',
    signoff: s.signoff || '',
    villa_text: s.villa_text || '',
    recoupling_at: Number(s.recoupling_at) || 0,
  };
}

async function log(env, request, entryId, kind, typed = null) {
  await env.DB.prepare('INSERT INTO events (entry_id, kind, typed, device, at) VALUES (?, ?, ?, ?, ?)')
    .bind(entryId, kind, typed ? String(typed).slice(0, 120) : null, deviceLabel(request.headers.get('user-agent') || ''), Date.now())
    .run();
}

export async function onRequest({ request, env, params }) {
  let cfg;
  try {
    cfg = await getConfig(env);
  } catch {
    return notFound();
  }
  const key = request.headers.get('x-key') || '';
  if (!(await safeEqual(key, cfg.secretPath))) return notFound();

  const route = (params.path || []).join('/');
  const now = Date.now();

  if (route === 'state' && request.method === 'GET') {
    const { results } = await env.DB.prepare(
      'SELECT id, title, unlock_at, password, video_key FROM entries ORDER BY unlock_at ASC, id ASC',
    ).all();
    return json({
      now,
      settings: await settings(env),
      entries: results.map((e) => ({
        id: e.id,
        title: e.title,
        unlock_at: e.unlock_at,
        unlocked: now >= e.unlock_at,
        needs_password: e.password !== '',
        has_video: Boolean(e.video_key),
      })),
    });
  }

  if (route === 'visit' && request.method === 'POST') {
    // One visit per 20 minutes is enough signal.
    const last = await env.DB.prepare("SELECT at FROM events WHERE kind = 'visit' ORDER BY at DESC LIMIT 1").first();
    if (!last || now - last.at > 20 * 60 * 1000) await log(env, request, null, 'visit');
    return json({ ok: true });
  }

  if (route === 'open' && request.method === 'POST') {
    let body;
    try {
      body = await request.json();
    } catch {
      return json({ error: 'bad request' }, 400);
    }
    const entry = await env.DB.prepare('SELECT * FROM entries WHERE id = ?').bind(Number(body.id)).first();
    if (!entry) return json({ error: 'not found' }, 404);

    const typed = String(body.password || '');
    const rightPassword = entry.password === '' || normalize(typed) === normalize(entry.password);

    if (now < entry.unlock_at) {
      if (body.auto) return json({ status: 'early', silent: true });
      await log(env, request, entry.id, 'early', typed);
      const { n } = await env.DB.prepare("SELECT COUNT(*) AS n FROM events WHERE entry_id = ? AND kind = 'early'")
        .bind(entry.id)
        .first();
      const tpl = entry.early_message || DEFAULT_EARLY[Math.min(n, DEFAULT_EARLY.length) - 1];
      return json({
        status: 'early',
        attempt: n,
        right_password: entry.password !== '' && rightPassword,
        message: fill(tpl, { countdown: countdown(entry.unlock_at - now), attempt: n }),
      });
    }

    if (!rightPassword) {
      if (!body.auto) await log(env, request, entry.id, 'wrong', typed);
      return json({ status: 'wrong', message: entry.wrong_message || DEFAULT_WRONG });
    }

    const opened = await env.DB.prepare("SELECT 1 FROM events WHERE entry_id = ? AND kind = 'open' LIMIT 1")
      .bind(entry.id)
      .first();
    if (!opened) await log(env, request, entry.id, 'open');

    let video = null;
    if (entry.video_key) {
      const t = await makeToken(cfg.sessionSecret, `media:${entry.video_key}`, 12 * 3600 * 1000);
      video = { url: `/media/${encodeURIComponent(entry.video_key)}?t=${encodeURIComponent(t)}`, type: entry.video_type };
    }
    return json({
      status: 'open',
      entry: { id: entry.id, title: entry.title, body: entry.body, unlock_at: entry.unlock_at, video },
    });
  }

  return notFound();
}
