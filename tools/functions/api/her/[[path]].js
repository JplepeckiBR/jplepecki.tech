// Her side of the countdown. Every call must carry the secret link key in `x-key`.
// The server is the only thing that decides whether an envelope is open; the
// countdown in the browser is decoration.
import { json, notFound, safeEqual, makeToken, deviceLabel, normalize, getConfig, isAdmin, getCookie } from '../../../lib/core.js';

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

// `preview` is true for JP's own (admin-signed-in) browser, which is never logged.
// Device id: an HttpOnly first-party cookie set by the server (survives Safari's
// 7-day wipe of script storage), falling back to the id the page sends.
const DEVICE_COOKIE = 'jp_dev';
const DEVICE_ID_RE = /^[A-Za-z0-9-]{8,64}$/;
function deviceIdOf(request) {
  const fromCookie = getCookie(request, DEVICE_COOKIE);
  if (fromCookie && DEVICE_ID_RE.test(fromCookie)) return fromCookie;
  const fromHeader = String(request.headers.get('x-device') || '');
  return DEVICE_ID_RE.test(fromHeader) ? fromHeader : null;
}
function deviceCookie(id) {
  return `${DEVICE_COOKIE}=${id}; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=${400 * 86400}`;
}

// Remember every device that opens the page, so JP can name it in admin.
async function touchDevice(env, request, now, admin) {
  const id = deviceIdOf(request);
  if (!id) return;
  await env.DB.prepare(
    `INSERT INTO devices (device_id, label, first_seen, last_seen, is_admin) VALUES (?, ?, ?, ?, ?)
     ON CONFLICT(device_id) DO UPDATE SET last_seen = excluded.last_seen, label = excluded.label,
       is_admin = MAX(devices.is_admin, excluded.is_admin)`,
  )
    .bind(id, deviceLabel(request.headers.get('user-agent') || ''), now, now, admin ? 1 : 0)
    .run();
}

async function log(preview, env, request, entryId, kind, typed = null) {
  if (preview) return;
  await env.DB.prepare('INSERT INTO events (entry_id, kind, typed, device, device_id, at) VALUES (?, ?, ?, ?, ?, ?)')
    .bind(
      entryId,
      kind,
      typed ? String(typed).slice(0, 120) : null,
      deviceLabel(request.headers.get('user-agent') || ''),
      deviceIdOf(request),
      Date.now(),
    )
    .run();
}

export async function onRequest({ request, env, params }) {
  let cfg;
  try {
    cfg = await getConfig(env);
  } catch {
    return notFound();
  }
  const route = (params.path || []).join('/');
  const now = Date.now();
  const admin = await isAdmin(request, cfg);
  let previewMode = false;
  if (admin) {
    const t = await env.DB.prepare("SELECT value FROM settings WHERE key = 'log_admin'").first();
    previewMode = t?.value !== '1'; // testing mode logs JP's own visits like anyone else's
  }

  // sendBeacon can't set headers, so the tracking endpoint takes the key in the body.
  if (route === 'track' && request.method === 'POST') {
    let body;
    try {
      body = JSON.parse(await request.text());
    } catch {
      return json({ error: 'bad request' }, 400);
    }
    if (!(await safeEqual(String(body.key || ''), cfg.secretPath))) return notFound();
    return track(previewMode, env, request, body, now);
  }

  const key = request.headers.get('x-key') || '';
  if (!(await safeEqual(key, cfg.secretPath))) return notFound();
  // Every device is listed in admin, JP's own included (tagged), even when its activity isn't logged.
  await touchDevice(env, request, now, admin);

  if (route === 'state' && request.method === 'GET') {
    const { results } = await env.DB.prepare(
      'SELECT id, title, unlock_at, password, video_key FROM entries ORDER BY unlock_at ASC, id ASC',
    ).all();
    let deviceId = deviceIdOf(request);
    const headers = {};
    if (!getCookie(request, DEVICE_COOKIE)) {
      deviceId = deviceId || crypto.randomUUID();
      headers['set-cookie'] = deviceCookie(deviceId);
    }
    return json({
      now,
      device_id: deviceId,
      admin,
      preview: previewMode,
      settings: await settings(env),
      entries: results.map((e) => ({
        id: e.id,
        title: e.title,
        unlock_at: e.unlock_at,
        unlocked: now >= e.unlock_at,
        needs_password: e.password !== '',
        has_video: Boolean(e.video_key),
      })),
    }, 200, headers);
  }

  if (route === 'visit' && request.method === 'POST') {
    // One visit per 20 minutes is enough signal.
    const last = await env.DB.prepare(
      "SELECT at FROM events WHERE kind = 'visit' AND (device_id = ? OR (? IS NULL AND device_id IS NULL)) ORDER BY at DESC LIMIT 1",
    )
      .bind(deviceIdOf(request), deviceIdOf(request))
      .first();
    if (!last || now - last.at > 20 * 60 * 1000) await log(previewMode, env, request, null, 'visit');
    return json({ ok: true });
  }

  if (route === 'consent' && request.method === 'POST') {
    let body;
    try {
      body = await request.json();
    } catch {
      return json({ error: 'bad request' }, 400);
    }
    const deviceId = deviceIdOf(request) || String(body.device_id || '').slice(0, 64);
    const choice = body.choice === 'full' ? 'full' : 'basic';
    if (!deviceId) return json({ error: 'bad request' }, 400);
    if (!previewMode) {
      await env.DB.prepare(
        `INSERT INTO consents (device_id, choice, precise, device, at) VALUES (?, ?, ?, ?, ?)
         ON CONFLICT(device_id) DO UPDATE SET choice = excluded.choice, precise = excluded.precise, at = excluded.at`,
      )
        .bind(deviceId, choice, body.precise ? 1 : 0, deviceLabel(request.headers.get('user-agent') || ''), now)
        .run();
      const who = body.who === 'her' || body.who === 'friend' ? body.who : null;
      if (who) await env.DB.prepare('UPDATE devices SET who = ? WHERE device_id = ?').bind(who, deviceId).run();
      // Switching to basic deletes what full mode had collected on this device.
      if (choice === 'basic') await env.DB.prepare('DELETE FROM analytics WHERE device_id = ?').bind(deviceId).run();
    }
    return json({ ok: true, choice });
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
      await log(previewMode, env, request, entry.id, 'early', typed);
      const row = await env.DB.prepare("SELECT COUNT(*) AS n FROM events WHERE entry_id = ? AND kind = 'early'")
        .bind(entry.id)
        .first();
      // In preview nothing is logged, so count this try as #1.
      const n = Math.max(1, row.n);
      const tpl = entry.early_message || DEFAULT_EARLY[Math.min(n, DEFAULT_EARLY.length) - 1];
      return json({
        status: 'early',
        attempt: n,
        right_password: entry.password !== '' && rightPassword,
        message: fill(tpl, { countdown: countdown(entry.unlock_at - now), attempt: n }),
      });
    }

    if (!rightPassword) {
      if (!body.auto) await log(previewMode, env, request, entry.id, 'wrong', typed);
      return json({ status: 'wrong', message: entry.wrong_message || DEFAULT_WRONG });
    }

    const opened = await env.DB.prepare("SELECT 1 FROM events WHERE entry_id = ? AND kind = 'open' LIMIT 1")
      .bind(entry.id)
      .first();
    if (!opened) await log(previewMode, env, request, entry.id, 'open');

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

// ---- opt-in analytics -------------------------------------------------------
// Accepted only from devices whose stored consent is 'full'. The server adds
// what Cloudflare knows about the request (approximate city, network) to the
// first event of each session; nothing else is looked up.
const KINDS = new Set(['session', 'ping', 'video', 'geo']);

async function track(previewMode, env, request, body, now) {
  if (previewMode) return json({ ok: true, preview: true });
  const deviceId = deviceIdOf(request) || String(body.device_id || '').slice(0, 64);
  const sessionId = String(body.session_id || '').slice(0, 64);
  if (!deviceId || !sessionId) return json({ error: 'bad request' }, 400);
  const consent = await env.DB.prepare('SELECT choice, precise FROM consents WHERE device_id = ?').bind(deviceId).first();
  if (consent?.choice !== 'full') return json({ ok: false, reason: 'no consent' });

  const events = Array.isArray(body.events) ? body.events.slice(0, 100) : [];
  const stmts = [];
  for (const ev of events) {
    if (!KINDS.has(ev.kind)) continue;
    if (ev.kind === 'geo' && !consent.precise) continue;
    let data = ev.data && typeof ev.data === 'object' ? ev.data : {};
    if (ev.kind === 'session') {
      const cf = request.cf || {};
      data = {
        ...data,
        net: {
          city: cf.city || null,
          region: cf.region || null,
          country: cf.country || null,
          postal: cf.postalCode || null,
          tz: cf.timezone || null,
          lat: cf.latitude || null,
          lon: cf.longitude || null,
          isp: cf.asOrganization || null,
          colo: cf.colo || null,
          http: cf.httpProtocol || null,
        },
        ua_full: request.headers.get('user-agent') || '',
        device: deviceLabel(request.headers.get('user-agent') || ''),
      };
    }
    const text = JSON.stringify(data);
    if (text.length > 8000) continue;
    const at = Number.isFinite(ev.at) && Math.abs(ev.at - now) < 864e5 ? Math.round(ev.at) : now;
    stmts.push(
      env.DB.prepare('INSERT INTO analytics (device_id, session_id, kind, entry_id, data, at) VALUES (?, ?, ?, ?, ?, ?)').bind(
        deviceId,
        sessionId,
        ev.kind,
        Number.isFinite(ev.entry_id) ? ev.entry_id : null,
        text,
        at,
      ),
    );
  }
  if (stmts.length) await env.DB.batch(stmts);
  return json({ ok: true, stored: stmts.length });
}
