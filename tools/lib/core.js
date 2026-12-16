// Shared helpers for the tools Functions. Plain JS, no dependencies.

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

export async function isAdmin(request, env) {
  return checkToken(env.SESSION_SECRET, 'admin', getCookie(request, 'jp_admin'));
}

export function requireEnv(env) {
  const missing = ['SECRET_PATH', 'ADMIN_PASSWORD', 'SESSION_SECRET'].filter(
    (k) => !env[k] || String(env[k]).length < 12,
  );
  if (!env.DB) missing.push('DB binding');
  if (!env.MEDIA) missing.push('MEDIA binding');
  return missing;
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
