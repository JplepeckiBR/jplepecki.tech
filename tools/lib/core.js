// Shared helpers for the tools Functions. Plain JS, no dependencies.
import { SCHEMA, ALTERS } from './schema.js';

const enc = new TextEncoder();

export function json(data, status = 200, headers = {}) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      'content-type': 'application/json; charset=utf-8',
      'cache-control': 'no-store',
      ...headers,
    },
  });
}

export const notFound = () =>
  new Response('Not found', { status: 404, headers: { 'cache-control': 'no-store' } });

async function hmacKey(secret) {
  return crypto.subtle.importKey('raw', enc.encode(secret), { name: 'HMAC', hash: 'SHA-256' }, false, [
    'sign',
  ]);
}

function b64url(buf) {
  let s = '';
  for (const b of new Uint8Array(buf)) s += String.fromCharCode(b);
  return btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

export async function sign(secret, message) {
  const key = await hmacKey(secret);
  return b64url(await crypto.subtle.sign('HMAC', key, enc.encode(message)));
}

// Constant-time string compare. Hashing both sides first makes lengths equal.
export async function safeEqual(a, b) {
  const [ha, hb] = await Promise.all([
    crypto.subtle.digest('SHA-256', enc.encode(String(a))),
    crypto.subtle.digest('SHA-256', enc.encode(String(b))),
  ]);
  const x = new Uint8Array(ha);
  const y = new Uint8Array(hb);
  let diff = 0;
  for (let i = 0; i < x.length; i++) diff |= x[i] ^ y[i];
  return diff === 0;
}

// Signed, expiring token: "<exp>.<sig>" over "<scope>|<exp>".
export async function makeToken(secret, scope, ttlMs) {
  const exp = Date.now() + ttlMs;
  return `${exp}.${await sign(secret, `${scope}|${exp}`)}`;
}

// Signed link to a file in R2, valid for 12 to 24 hours. The expiry is rounded to a 12-hour
// step so the same file keeps the same URL for a while and the browser can cache it;
// otherwise every page load would download all the photos again.
const HALF_DAY = 12 * 3600 * 1000;
export async function mediaUrl(secret, key) {
  const exp = (Math.floor(Date.now() / HALF_DAY) + 2) * HALF_DAY;
  const t = `${exp}.${await sign(secret, `media:${key}|${exp}`)}`;
  return `/media/${encodeURIComponent(key)}?t=${encodeURIComponent(t)}`;
}

export async function checkToken(secret, scope, token) {
  if (!token || !token.includes('.')) return false;
  const [exp, sig] = token.split('.');
  if (!/^\d+$/.test(exp) || Number(exp) < Date.now()) return false;
  return safeEqual(sig, await sign(secret, `${scope}|${exp}`));
}

export function getCookie(request, name) {
  const header = request.headers.get('cookie') || '';
  for (const part of header.split(';')) {
    const [k, ...v] = part.trim().split('=');
    if (k === name) return decodeURIComponent(v.join('='));
  }
  return null;
}

// ---- self-configuration -------------------------------------------------------
// The app needs no hand-typed secrets: on first request it creates its tables and
// generates the secret link key and the signing secret, stored in D1 (keys starting
// with "_" are internal and never sent to the browser). Env vars of the same name,
// if set in Cloudflare, take priority.

let cached = null;

function randomKey(bytes = 16) {
  return b64url(crypto.getRandomValues(new Uint8Array(bytes)));
}

export async function getConfig(env) {
  if (!env.DB || !env.MEDIA) throw new Error('Missing DB or MEDIA binding');
  if (cached) return cached;
  await env.DB.batch(SCHEMA.map((sql) => env.DB.prepare(sql)));
  for (const sql of ALTERS) {
    try {
      await env.DB.prepare(sql).run();
    } catch (e) {
      if (!/duplicate column/i.test(String(e.message))) throw e;
    }
  }
  // INSERT OR IGNORE then re-read: if two first requests race, both end up with the same values.
  await env.DB.batch([
    env.DB.prepare("INSERT OR IGNORE INTO settings (key, value) VALUES ('_secret_path', ?)").bind(randomKey(16)),
    env.DB.prepare("INSERT OR IGNORE INTO settings (key, value) VALUES ('_session_secret', ?)").bind(randomKey(32)),
  ]);
  const mig = await env.DB.prepare("SELECT 1 FROM settings WHERE key = '_mig_texts_v1'").first();
  if (!mig) {
    await env.DB.batch([
      env.DB.prepare("DELETE FROM settings WHERE key = 'villa_text' AND value = ''"),
      env.DB.prepare("INSERT OR IGNORE INTO settings (key, value) VALUES ('_mig_texts_v1', '1')"),
    ]);
  }
  // Each envelope used to hold one video in its own row. Copy those into the media table once.
  const migMedia = await env.DB.prepare("SELECT 1 FROM settings WHERE key = '_mig_media_v1'").first();
  if (!migMedia) {
    await env.DB.batch([
      env.DB.prepare(
        `INSERT OR IGNORE INTO media (entry_id, key, type, size, position, created_at)
         SELECT id, video_key, COALESCE(NULLIF(video_type, ''), 'video/mp4'), video_size, 1, updated_at
         FROM entries WHERE video_key IS NOT NULL`,
      ),
      env.DB.prepare("INSERT OR IGNORE INTO settings (key, value) VALUES ('_mig_media_v1', '1')"),
    ]);
  }
  const { results } = await env.DB.prepare(
    "SELECT key, value FROM settings WHERE key IN ('_secret_path', '_session_secret')",
  ).all();
  const row = Object.fromEntries(results.map((r) => [r.key, r.value]));
  cached = {
    secretPath: env.SECRET_PATH || row._secret_path,
    sessionSecret: env.SESSION_SECRET || row._session_secret,
  };
  return cached;
}

export async function isAdmin(request, cfg) {
  return checkToken(cfg.sessionSecret, 'admin', getCookie(request, 'jp_admin'));
}

// ---- admin password (PBKDF2, stored in D1 unless ADMIN_PASSWORD env is set) -----

const ITER = 100000; // Workers' PBKDF2 maximum

async function pbkdf2(password, salt, iter) {
  const key = await crypto.subtle.importKey('raw', enc.encode(password), 'PBKDF2', false, ['deriveBits']);
  const bits = await crypto.subtle.deriveBits({ name: 'PBKDF2', hash: 'SHA-256', salt: enc.encode(salt), iterations: iter }, key, 256);
  return b64url(bits);
}

export async function hashPassword(password) {
  const salt = randomKey(16);
  return `pbkdf2$${ITER}$${salt}$${await pbkdf2(password, salt, ITER)}`;
}

export async function getAdminHash(env) {
  const r = await env.DB.prepare("SELECT value FROM settings WHERE key = '_admin_hash'").first();
  return r?.value || null;
}

export async function verifyAdminPassword(env, password) {
  if (env.ADMIN_PASSWORD) return safeEqual(password, env.ADMIN_PASSWORD);
  const stored = await getAdminHash(env);
  if (!stored) return false;
  const [, iter, salt, hash] = stored.split('$');
  return safeEqual(await pbkdf2(password, salt, Number(iter)), hash);
}

// Rough device label for the activity log. Not fingerprinting, just "iPhone · Safari".
export function deviceLabel(ua = '') {
  const os = /iPhone/.test(ua)
    ? 'iPhone'
    : /iPad/.test(ua)
      ? 'iPad'
      : /Android/.test(ua)
        ? 'Android'
        : /Mac OS X/.test(ua)
          ? 'Mac'
          : /Windows/.test(ua)
            ? 'Windows'
            : 'Other';
  const browser = /Instagram/.test(ua)
    ? 'Instagram'
    : /CriOS|Chrome/.test(ua) && !/Edg/.test(ua)
      ? 'Chrome'
      : /Edg/.test(ua)
        ? 'Edge'
        : /Firefox|FxiOS/.test(ua)
          ? 'Firefox'
          : /Safari/.test(ua)
            ? 'Safari'
            : 'Browser';
  return `${os} · ${browser}`;
}

export const normalize = (s) => String(s || '').trim().toLowerCase().replace(/\s+/g, ' ');
