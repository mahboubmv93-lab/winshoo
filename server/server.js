'use strict';
/*
 * WinShoo server: serves the site and keeps one shared, server-side copy of all data.
 * No external dependencies. Data lives in DATA_DIR (a Liara disk in production).
 *
 * Env:
 *   PORT            default 3000
 *   DATA_DIR        default ./data   (mount a Liara disk here)
 *   ADMIN_PASSWORD  required in production; super-admin login password
 *   COOKIE_SECURE   "1" to mark the session cookie Secure (set when served over HTTPS)
 */
const http = require('http');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const zlib = require('zlib');
const rules = require('./rules');

const ROOT = path.resolve(__dirname, '..');
const PORT = +process.env.PORT || 3000;
// Cafe Bazaar in-app billing: RSA public key from the Bazaar panel (base64), and product ids for the 1/6/12-month plans.
// Public key of app ir.winshoo.app from pishkhan.cafebazaar.ir (not secret). BAZAAR_RSA env overrides it (tests use their own key).
const BAZAAR_RSA = process.env.BAZAAR_RSA || 'MIHNMA0GCSqGSIb3DQEBAQUAA4G7ADCBtwKBrwCoTPfire2aCz9hZC73pgCL01UlxFaiabs1b1YcqPCH5DbCp19KxF/oARkpo1dRR9KzsZ8Pnrp7d2uHf3Hqs2i98M52y0ozpnZAiI78aDr7dRjGWQLjxtTOFSCtb61WIpVskGr6H7XLjKPlitWk21gB2niFd+4fBJKgHG+wH/r6LEE1wWmFAPKf5zXNUy48st/2H61h9IlgXa14yWnJwcwo1dPGRhKsHPP2/azfZDECAwEAAQ==';
const BAZAAR_KEY = BAZAAR_RSA ? '-----BEGIN PUBLIC KEY-----\n' + BAZAAR_RSA.replace(/\s+/g, '').match(/.{1,64}/g).join('\n') + '\n-----END PUBLIC KEY-----\n' : null;
const BAZAAR_SKUS = ['sub_1m', 'sub_6m', 'sub_12m'];
// Sibapp (iOS) in-app purchase: app token from the Sibapp developer panel (secret, set on the host only).
// Package ids of the 1/6/12-month plans are set by the admin in settings (S.settings.sibapp.pkgs).
const SIBAPP_TOKEN = String(process.env.SIBAPP_TOKEN || '').trim();
const SIBAPP_API = process.env.SIBAPP_API || 'https://api.sibapp.net/api/v1';
const DATA_DIR = path.resolve(process.env.DATA_DIR || path.join(ROOT, 'data'));
const ADMIN_PASSWORD = process.env.ADMIN_PASSWORD || '';
const COOKIE_SECURE = process.env.COOKIE_SECURE === '1';
const SESSION_DAYS = 30;
// Secret path for the admin login page, e.g. ADMIN_PATH=panel-3f9c... (set on the host, never in the repo).
const ADMIN_PATH = String(process.env.ADMIN_PATH || '').replace(/[^\w-]/g, '');
const ADMIN_SESSION_HOURS = 12;
const MAX_BODY = 8 * 1024 * 1024;

fs.mkdirSync(DATA_DIR, { recursive: true });
fs.mkdirSync(path.join(DATA_DIR, 'backups'), { recursive: true });
fs.mkdirSync(path.join(DATA_DIR, 'uploads'), { recursive: true });
const STATE_FILE = path.join(DATA_DIR, 'state.json');
const SESS_FILE = path.join(DATA_DIR, 'sessions.json');

/* ---------------- storage ---------------- */
function readJson(f, fallback) {
  try { return JSON.parse(fs.readFileSync(f, 'utf8')); } catch (e) { return fallback; }
}
let S = readJson(STATE_FILE, null);
if (!S) {
  S = readJson(path.join(__dirname, 'initial-state.json'), null);
  if (!S) throw new Error('server/initial-state.json is missing');
  console.log('Starting with a fresh database');
}
rules.normalize(S);
let sessions = readJson(SESS_FILE, {});
let version = Date.now();
let dirty = false, sessDirty = false;

function atomicWrite(f, data) {
  const tmp = f + '.tmp';
  fs.writeFileSync(tmp, data);
  fs.renameSync(tmp, f);
}
function flush() {
  try {
    if (dirty) { atomicWrite(STATE_FILE, JSON.stringify(S)); dirty = false; }
    if (sessDirty) { atomicWrite(SESS_FILE, JSON.stringify(sessions)); sessDirty = false; }
  } catch (e) { console.error('save failed', e); }
}
function changed() { dirty = true; version++; }
setInterval(flush, 1000).unref();
function backup() {
  try {
    const d = new Date().toISOString().slice(0, 10);
    const f = path.join(DATA_DIR, 'backups', 'state-' + d + '.json.gz');
    if (!fs.existsSync(f)) fs.writeFileSync(f, zlib.gzipSync(JSON.stringify(S)));
    const all = fs.readdirSync(path.join(DATA_DIR, 'backups')).filter(x => x.startsWith('state-')).sort();
    while (all.length > 30) fs.unlinkSync(path.join(DATA_DIR, 'backups', all.shift()));
  } catch (e) { console.error('backup failed', e); }
}
backup(); setInterval(backup, 6 * 3600e3).unref();
for (const sig of ['SIGINT', 'SIGTERM']) process.on(sig, () => { flush(); process.exit(0); });
if (!S.players.length && !S.hosts.length) dirty = true;
flush();

/* ---------------- passwords & sessions ---------------- */
function hashPw(pw) {
  const salt = crypto.randomBytes(16).toString('hex');
  return 's1$' + salt + '$' + crypto.scryptSync(String(pw), salt, 32).toString('hex');
}
function legacyHp(x) { let h = 5381; for (const c of 'ws:' + x) h = ((h * 33) ^ c.charCodeAt(0)) >>> 0; return h.toString(36); }
function checkPw(stored, pw) {
  if (!stored) return false;
  if (stored.startsWith('s1$')) {
    const [, salt, hash] = stored.split('$');
    const a = Buffer.from(hash, 'hex'), b = crypto.scryptSync(String(pw), salt, 32);
    return a.length === b.length && crypto.timingSafeEqual(a, b);
  }
  return stored === legacyHp(pw); // accounts made by the admin form
}
function newSession(who) {
  const t = crypto.randomBytes(32).toString('hex');
  sessions[t] = { ...who, exp: Date.now() + SESSION_DAYS * 864e5 };
  sessDirty = true;
  return t;
}
function cookies(req) {
  const o = {};
  (req.headers.cookie || '').split(';').forEach(p => { const i = p.indexOf('='); if (i > 0) o[p.slice(0, i).trim()] = decodeURIComponent(p.slice(i + 1).trim()); });
  return o;
}
function sessionCookie(t, maxAge) {
  return `ws_sid=${t}; Path=/; HttpOnly; SameSite=Lax; Max-Age=${maxAge}` + (COOKIE_SECURE ? '; Secure' : '');
}
/** Who is calling, re-checked against current data so a ban takes effect at once. */
function whoami(req) {
  const t = cookies(req).ws_sid; const s = t && sessions[t];
  if (!s) return null;
  if (s.exp < Date.now()) { delete sessions[t]; sessDirty = true; return null; }
  if (s.type === 'admin') return { type: 'admin', id: 'admin', name: 'مدیر کل', token: t };
  const rec = rules.account(S, s.type, s.id);
  if (!rec || rec.banned || (s.type === 'host' && rec.active === false)) return null;
  return { type: s.type, id: s.id, name: rec.name, token: t, asAdmin: !!s.asAdmin, adm: s.adm };
}

/* ---------------- rate limit ---------------- */
const hits = new Map(), adminFails = [];
const ipOf = req => (req.headers['x-forwarded-for'] || req.socket.remoteAddress || '').split(',')[0].trim();
// count = false only checks; many players in one cafe share one Wi-Fi address, so logins count failures only
function limited(req, key, max, windowMs, count = true) {
  const k = key + '|' + ipOf(req), now = Date.now();
  const a = (hits.get(k) || []).filter(t => now - t < windowMs);
  if (count) a.push(now);
  hits.set(k, a);
  return a.length > max;
}
setInterval(() => { const now = Date.now(); for (const [k, a] of hits) if (!a.some(t => now - t < 3600e3)) hits.delete(k); }, 600e3).unref();

/* ---------------- http helpers ---------------- */
function send(req, res, code, body, type, extra) {
  let buf = Buffer.isBuffer(body) ? body : Buffer.from(typeof body === 'string' ? body : JSON.stringify(body));
  const h = {
    'Content-Type': type || 'application/json; charset=utf-8',
    'X-Content-Type-Options': 'nosniff',
    'Referrer-Policy': 'same-origin',
    'X-Frame-Options': 'SAMEORIGIN',
    ...(extra || {}),
  };
  if (buf.length > 1024 && /gzip/.test(req.headers['accept-encoding'] || '') && /json|html|javascript|css|svg/.test(h['Content-Type'])) {
    buf = zlib.gzipSync(buf); h['Content-Encoding'] = 'gzip'; h['Vary'] = 'Accept-Encoding';
  }
  h['Content-Length'] = buf.length;
  res.writeHead(code, h); res.end(req.method === 'HEAD' ? undefined : buf);
}
function readBody(req) {
  return new Promise((ok, no) => {
    let n = 0; const parts = [];
    req.on('data', c => { n += c.length; if (n > MAX_BODY) { no(Object.assign(new Error('too large'), { code: 413 })); req.destroy(); } else parts.push(c); });
    req.on('end', () => { try { ok(parts.length ? JSON.parse(Buffer.concat(parts).toString('utf8')) : {}); } catch (e) { no(Object.assign(new Error('bad json'), { code: 400 })); } });
    req.on('error', no);
  });
}

/* ---------------- page ---------------- */
let PAGE = null;
function page() {
  if (PAGE && process.env.NODE_ENV === 'production') return PAGE;
  let html = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8');
  const i = html.lastIndexOf('<script>');
  if (i < 0) throw new Error('main script not found');
  // Hold the main script until the shared data has loaded (ws-client.js starts it).
  html = html.slice(0, i) + '<script type="text/x-winshoo" id="wsmain">' + html.slice(i + 8);
  html = html.replace('</head>', '<script>window.__WS_API=1' + (ADMIN_PATH ? ';window.__WS_ADMIN_GATE=1' : '') + '</script><script src="/ws-client.js?v=' + clientVer + '" defer></script></head>');
  PAGE = html; return html;
}
const clientVer = (() => { try { return crypto.createHash('md5').update(fs.readFileSync(path.join(ROOT, 'ws-client.js'))).digest('hex').slice(0, 8); } catch (e) { return '1'; } })();
const MIME = { '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.svg': 'image/svg+xml', '.js': 'application/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.webp': 'image/webp', '.ico': 'image/x-icon', '.mp3': 'audio/mpeg', '.txt': 'text/plain; charset=utf-8', '.xml': 'application/xml; charset=utf-8', '.json': 'application/manifest+json; charset=utf-8', '.html': 'text/html; charset=utf-8', '.apk': 'application/vnd.android.package-archive' };
function serveStatic(req, res, rel) {
  const f = path.resolve(ROOT, rel);
  if (!f.startsWith(ROOT + path.sep)) return send(req, res, 404, 'not found', 'text/plain');
  fs.readFile(f, (e, b) => {
    if (e) return send(req, res, 404, 'not found', 'text/plain');
    send(req, res, 200, b, MIME[path.extname(f).toLowerCase()] || 'application/octet-stream', { 'Cache-Control': rel === 'ws-client.js' ? 'no-cache' : 'public, max-age=86400', ...(rel.startsWith('img/') ? { 'Access-Control-Allow-Origin': '*' } : {}) });
  });
}

/* ---------------- api ---------------- */
const FA_NAME = /^[؀-ۿ‌ ]+$/;
const digits = s => String(s || '').replace(/[۰-۹]/g, d => '۰۱۲۳۴۵۶۷۸۹'.indexOf(d)).replace(/[٠-٩]/g, d => '٠١٢٣٤٥٦٧٨٩'.indexOf(d)).replace(/\D/g, '');
const clean = (s, n = 120) => String(s || '').trim().replace(/\s+/g, ' ').slice(0, n);
function uniqueId(prefix, n, taken) { let v; do { v = prefix + String(crypto.randomInt(0, 10 ** n)).padStart(n, '0'); } while (taken(v)); return v; }
const allIds = v => S.players.some(p => p.id === v) || S.hosts.some(h => h.uid === v) || S.cafes.some(c => c.uid === v);

function sibappCall(method, p) {
  return new Promise((resolve, reject) => {
    const u = new URL(SIBAPP_API + p);
    const rq = require(u.protocol === 'http:' ? 'http' : 'https').request(u, { method, timeout: 15000, headers: { 'Content-Type': 'application/json', 'Accept': 'application/json', 'Secret-Key': SIBAPP_TOKEN } }, rs => {
      let d = ''; rs.setEncoding('utf8');
      rs.on('data', x => { if (d.length < 200000) d += x; });
      rs.on('end', () => { let j = null; try { j = JSON.parse(d); } catch (e) { j = null; } resolve({ code: rs.statusCode, json: j }); });
    });
    rq.on('timeout', () => rq.destroy(new Error('timeout')));
    rq.on('error', reject);
    if (method === 'POST') rq.end('{}'); else rq.end();
  });
}
// Reads a Sibapp validate answer without relying on one exact layout: package ids, developer payload and success/failure flags.
function sibappRead(j) {
  const r = { ok: false, failed: false, payload: '', pkgs: [] };
  const GOOD = ['success', 'successful', 'paid', 'done', 'valid', 'verified', 'completed', 'complete', 'ok', 'active', 'purchased'];
  const BAD = ['failed', 'failure', 'invalid', 'canceled', 'cancelled', 'refunded', 'reversed', 'pending', 'expired', 'error', 'unpaid', 'not_paid'];
  const walk = (o, key, depth) => {
    if (depth > 6 || o === null || o === undefined) return;
    if (Array.isArray(o)) { o.forEach(x => walk(x, key, depth + 1)); return; }
    if (typeof o === 'object') {
      for (const [k, v] of Object.entries(o)) {
        const kl = k.toLowerCase();
        if (/package/.test(kl) && (typeof v === 'string' || typeof v === 'number')) r.pkgs.push(String(v));
        if (/package/.test(kl) && v && typeof v === 'object' && !Array.isArray(v)) { for (const f of ['id', 'package_id', 'uuid', 'identifier']) if (v[f] !== undefined) r.pkgs.push(String(v[f])); }
        if (/payload/.test(kl) && typeof v === 'string') r.payload = v;
        walk(v, kl, depth + 1);
      }
      return;
    }
    if (!/^(status|state|result|is_valid|valid|is_paid|paid|success|is_success|verified|is_verified)$/.test(key || '')) return;
    if (o === true || o === 1) r.ok = true;
    else if (o === false || o === 0) r.failed = true;
    else if (typeof o === 'string') { const v = o.toLowerCase(); if (GOOD.includes(v)) r.ok = true; else if (BAD.includes(v)) r.failed = true; }
  };
  walk(j, '', 0);
  if (r.failed) r.ok = false;
  return r;
}

function stateFor(who) { return rules.sanitize(S, who); }

async function api(req, res, url) {
  const who = whoami(req);
  const route = req.method + ' ' + url.pathname;
  const out = (code, body, extra) => send(req, res, code, body, null, { 'Cache-Control': 'no-store', ...(extra || {}) });

  if (route === 'GET /api/state') {
    const v = String(version);
    if (url.searchParams.get('v') === v && url.searchParams.get('s') === (who ? who.type + who.id + (who.asAdmin ? '*' : '') : '')) return out(200, { v, same: 1 });
    return out(200, { v, state: stateFor(who), session: who ? { type: who.type, id: who.id, name: who.name, asAdmin: who.asAdmin || undefined } : null });
  }
  if (req.method !== 'POST') return out(404, { error: 'not found' });
  // Only same-origin browsers may change data (blocks cross-site form posts).
  const origin = req.headers.origin;
  if (origin && new URL(origin).host !== req.headers.host) return out(403, { error: 'bad origin' });
  if (!/application\/json/.test(req.headers['content-type'] || '')) return out(415, { error: 'json only' });
  const body = await readBody(req);

  if (route === 'POST /api/login') {
    const lkey = 'login:' + (body.role === 'admin' ? 'admin' : digits(body.phone));
    const tooMany = () => limited(req, lkey, 8, 15 * 60e3, false) || limited(req, 'loginip', 60, 15 * 60e3, false);
    const fail = (code, err) => { limited(req, lkey, 8, 15 * 60e3); limited(req, 'loginip', 60, 15 * 60e3); return out(code, err); };
    if (tooMany()) return out(429, { error: 'تعداد تلاش‌ها زیاد بود. چند دقیقه‌ی دیگر دوباره امتحان کنید.' });
    if (body.role === 'admin') {
      if (!ADMIN_PASSWORD) return out(503, { error: 'رمز مدیر روی سرور تنظیم نشده است.' });
      // stricter limits: 5 failures per address and 30 failures overall per hour
      const aFail = () => { limited(req, 'adminfail', 5, 15 * 60e3); adminFails.push(Date.now()); return out(401, { error: 'رمز اشتباه است' }); };
      while (adminFails.length && Date.now() - adminFails[0] > 3600e3) adminFails.shift();
      if (limited(req, 'adminfail', 5, 15 * 60e3, false) || adminFails.length >= 30) return out(429, { error: 'تعداد تلاش‌ها زیاد بود. بعداً دوباره امتحان کنید.' });
      if (ADMIN_PATH) { const k = Buffer.from(String(body.key || '')), p = Buffer.from(ADMIN_PATH); if (k.length !== p.length || !crypto.timingSafeEqual(k, p)) { limited(req, 'adminfail', 5, 15 * 60e3); return out(401, { error: 'رمز اشتباه است' }); } }
      const a = Buffer.from(String(body.password || '')), b = Buffer.from(ADMIN_PASSWORD);
      if (a.length !== b.length || !crypto.timingSafeEqual(a, b)) return aFail();
      const t = newSession({ type: 'admin', id: 'admin' });
      sessions[t].exp = Date.now() + ADMIN_SESSION_HOURS * 3600e3;
      return out(200, { ok: 1 }, { 'Set-Cookie': sessionCookie(t, ADMIN_SESSION_HOURS * 3600) });
    }
    const type = { p: 'player', h: 'host', c: 'cafe' }[body.role];
    if (!type) return out(400, { error: 'نوع حساب نامعتبر است' });
    const ph = digits(body.phone);
    const rec = rules.list(S, type).find(x => x.phone === ph);
    if (!rec) return fail(404, { error: type === 'host' ? 'گرداننده‌ای با این شماره پیدا نشد. ثبت‌نام گرداننده کنید.' : type === 'cafe' ? 'کافه‌ای با این شماره پیدا نشد. کافه‌ی خود را ثبت کنید.' : 'بازیکنی با این شماره پیدا نشد. ثبت‌نام کنید.' });
    if (!checkPw(rec.pw, body.password)) return fail(401, { error: 'رمز عبور اشتباه است' });
    if (rec.banned || (type === 'host' && rec.active === false)) return out(403, { error: 'حساب شما توسط مدیر سایت مسدود شده است. با پشتیبانی تماس بگیرید.' });
    if (!String(rec.pw).startsWith('s1$')) { rec.pw = hashPw(body.password); changed(); }
    const t = newSession({ type, id: rec.id });
    return out(200, { ok: 1, id: rec.id }, { 'Set-Cookie': sessionCookie(t, SESSION_DAYS * 86400) });
  }

  if (route === 'POST /api/logout') {
    if (who) { delete sessions[who.token]; sessDirty = true; }
    return out(200, { ok: 1 }, { 'Set-Cookie': sessionCookie('', 0) });
  }

  if (route === 'POST /api/signup') {
    if (limited(req, 'signup', 60, 60 * 60e3)) return out(429, { error: 'تعداد ثبت‌نام از این دستگاه زیاد بود. بعداً دوباره امتحان کنید.' });
    const r = body.role, pw = String(body.password || ''), ph = digits(body.phone), city = clean(body.city, 60);
    const bad = t => out(400, { error: t });
    if (!/^09\d{9}$/.test(ph)) return bad('شماره موبایل معتبر نیست. مثل ۰۹۱۲۳۴۵۶۷۸۹ وارد کنید.');
    if (pw.length < 6) return bad('رمز عبور باید حداقل ۶ کاراکتر باشد.');
    if (!city) return bad('اسم شهر را وارد کنید.');
    let rec, type;
    if (r === 'p') {
      const name = clean(body.name, 60), em = clean(body.email, 120);
      if (!FA_NAME.test(name) || name.split(' ').length < 2) return bad('نام و نام خانوادگی را کامل و با حروف فارسی بنویسید.');
      if (S.players.some(x => x.phone === ph) || S.hosts.some(x => x.phone === ph)) return bad('با این شماره قبلاً حساب ساخته شده. از بخش ورود وارد شوید.');
      if (em && !/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(em)) return bad('ایمیل معتبر نیست. اگر نمی‌خواهید، خالی بگذارید.');
      type = 'player';
      rec = { id: uniqueId('Win', 10, allIds), name, phone: ph, city, email: em, pw: hashPw(pw), consent: !!body.consent, joined: Date.now(), photo: '', bio: '' };
      S.players.push(rec);
    } else if (r === 'h') {
      const name = clean(body.name, 60);
      if (name.split(' ').length < 2) return bad('نام و نام خانوادگی را کامل بنویسید.');
      if (S.hosts.some(x => x.phone === ph)) return bad('با این شماره قبلاً حساب گرداننده ساخته شده. از بخش ورود وارد شوید.');
      type = 'host';
      // joining a cafe is a request from host settings that the cafe approves
      rec = { id: 'H' + Date.now() + crypto.randomInt(100, 999), uid: uniqueId('Wing', 6, allIds), name, phone: ph, cafe: 'گرداننده شخصی · ' + name, personal: true, city, addr: '', bio: '', tel: '', img: 'br3', photo: '', rating: 0, likes: 0, subEnd: Date.now(), freeUsed: 0, active: true, pw: hashPw(pw), joined: Date.now() };
      S.hosts.push(rec);
    } else if (r === 'c') {
      const owner = clean(body.owner, 60), name = clean(body.name, 60), addr = clean(body.addr, 200);
      if (owner.split(' ').length < 2) return bad('نام و نام خانوادگی صاحب کافه را کامل بنویسید.');
      if (!name) return bad('اسم کافه را وارد کنید.');
      if (S.cafes.some(x => x.name === name && x.city === city)) return bad('کافه‌ای با این اسم در این شهر قبلاً ثبت شده.');
      if (addr.length < 5) return bad('آدرس کافه را کامل وارد کنید.');
      if (S.cafes.some(x => x.phone === ph)) return bad('با این شماره قبلاً کافه ثبت شده. از بخش ورود وارد شوید.');
      type = 'cafe';
      rec = { id: 'C' + Date.now() + crypto.randomInt(100, 999), uid: uniqueId('Winc', 6, allIds), owner, name, city, addr, phone: ph, pw: hashPw(pw), img: '', photo: '', likes: 0, approved: false, joined: Date.now() };
      S.cafes.push(rec);
    } else return bad('نوع حساب نامعتبر است');
    changed();
    const t = newSession({ type, id: rec.id });
    return out(200, { ok: 1, id: rec.id, uid: rec.uid || rec.id }, { 'Set-Cookie': sessionCookie(t, SESSION_DAYS * 86400) });
  }

  if (route === 'POST /api/as') {
    // The site admin opens a player, host or cafe panel as that account.
    if (!who || who.type !== 'admin') return out(403, { error: 'فقط مدیر کل' });
    const type = body.type, rec = ['player', 'host', 'cafe'].includes(type) && rules.account(S, type, String(body.id || ''));
    if (!rec) return out(404, { error: 'حساب پیدا نشد' });
    const t = newSession({ type, id: rec.id, asAdmin: true, adm: who.token });
    return out(200, { ok: 1 }, { 'Set-Cookie': sessionCookie(t, SESSION_DAYS * 86400) });
  }
  if (route === 'POST /api/unas') {
    const cur = cookies(req).ws_sid, s = cur && sessions[cur];
    if (!s || !s.asAdmin) return out(400, { error: 'not impersonating' });
    const a = sessions[s.adm];
    delete sessions[cur]; sessDirty = true;
    if (!a || a.type !== 'admin' || a.exp < Date.now()) return out(200, { ok: 1 }, { 'Set-Cookie': sessionCookie('', 0) });
    return out(200, { ok: 1 }, { 'Set-Cookie': sessionCookie(s.adm, Math.floor((a.exp - Date.now()) / 1000)) });
  }

  if (route === 'POST /api/upload') {
    // Admin uploads a picture (scenario or role card); kept as a file, not inside the shared data.
    if (!who || who.type !== 'admin') return out(403, { error: 'فقط مدیر کل' });
    const m = /^data:image\/(jpeg|png|webp);base64,([A-Za-z0-9+/=]+)$/.exec(String(body.data || ''));
    if (!m) return out(400, { error: 'فرمت عکس درست نیست' });
    const buf = Buffer.from(m[2], 'base64');
    if (buf.length > 2 * 1024 * 1024) return out(413, { error: 'عکس خیلی بزرگ است' });
    const ext = m[1] === 'jpeg' ? 'jpg' : m[1], name = crypto.createHash('sha1').update(buf).digest('hex').slice(0, 24) + '.' + ext;
    fs.writeFileSync(path.join(DATA_DIR, 'uploads', name), buf);
    return out(200, { url: '/u/' + name });
  }

  if (route === 'POST /api/password') {
    // Logged-in user changes own password, or the admin sets anyone's.
    if (!who) return out(401, { error: 'ابتدا وارد شوید' });
    const np = String(body.password || '');
    if (np.length < 6) return out(400, { error: 'رمز باید حداقل ۶ کاراکتر باشد' });
    let rec;
    if (who.type === 'admin') rec = rules.account(S, body.type, body.id);
    else {
      rec = rules.account(S, who.type, who.id);
      if (!checkPw(rec && rec.pw, body.current)) return out(401, { error: 'رمز فعلی اشتباه است' });
    }
    if (!rec) return out(404, { error: 'حساب پیدا نشد' });
    rec.pw = hashPw(np); changed();
    // sign out the account's other devices
    for (const [t, s] of Object.entries(sessions)) if (s.id === rec.id && t !== who.token) delete sessions[t];
    sessDirty = true;
    return out(200, { ok: 1 });
  }

  if (route === 'POST /api/bazaar') {
    // Subscription bought with Cafe Bazaar in-app billing (Bazaar build of the Android app).
    if (!who || who.type !== 'host') return out(401, { error: 'ابتدا به‌عنوان گرداننده وارد شوید' });
    if (!BAZAAR_KEY) return out(503, { error: 'پرداخت بازار هنوز فعال نشده است' });
    if (limited(req, 'bazaar', 30, 3600e3)) return out(429, { error: 'too many requests' });
    const data = String(body.data || ''), sig = String(body.sig || '');
    let ok = false;
    try { ok = crypto.verify('RSA-SHA1', Buffer.from(data, 'utf8'), BAZAAR_KEY, Buffer.from(sig, 'base64')); } catch (e) { ok = false; }
    if (!ok) return out(400, { error: 'رسید پرداخت معتبر نیست' });
    let p; try { p = JSON.parse(data); } catch (e) { return out(400, { error: 'رسید پرداخت معتبر نیست' }); }
    const plan = BAZAAR_SKUS.indexOf(p.productId);
    if (p.packageName !== 'ir.winshoo.app' || plan < 0 || (p.purchaseState !== undefined && p.purchaseState !== 0)) return out(400, { error: 'رسید پرداخت معتبر نیست' });
    if (p.developerPayload && p.developerPayload !== who.id) return out(403, { error: 'این خرید برای حساب دیگری است' });
    const token = String(p.purchaseToken || p.orderId || '');
    if (!token) return out(400, { error: 'رسید پرداخت معتبر نیست' });
    S.bazaarOrders = S.bazaarOrders || [];
    if (S.bazaarOrders.some(o => o.token === token)) return out(200, { ok: 1, already: 1, token });
    const h = S.hosts.find(x => x.id === who.id);
    if (!h) return out(404, { error: 'حساب پیدا نشد' });
    const months = [1, 6, 12][plan], DAY = 864e5, t = ['یک‌ماهه', 'شش‌ماهه', 'یک‌ساله'][plan];
    h.subEnd = Math.max(Date.now(), h.subEnd || 0) + months * 30 * DAY; h.active = true;
    S.bazaarOrders.push({ token, orderId: String(p.orderId || ''), hostId: h.id, plan, date: Date.now() });
    S.subReq.push({ id: 'bz' + crypto.randomBytes(6).toString('hex'), hostId: h.id, plan, amount: 0, ref: 'بازار ' + String(p.orderId || token).slice(0, 40), card4: '', paidAt: '', receipt: '', status: 'ok', reason: 'پرداخت درون‌برنامه‌ای بازار', date: Date.now(), decided: Date.now(), via: 'bazaar' });
    S.notif.push({ to: h.id, date: Date.now(), text: `اشتراک ${t} شما با پرداخت بازار فعال شد.` });
    changed();
    return out(200, { ok: 1, token, subEnd: h.subEnd });
  }

  if (route === 'POST /api/sibapp') {
    // Subscription bought with Sibapp in-app purchase (iOS app). The app hands us the purchase id; Sibapp confirms it.
    if (!who || who.type !== 'host') return out(401, { error: 'ابتدا به‌عنوان گرداننده وارد شوید' });
    if (!SIBAPP_TOKEN) return out(503, { error: 'پرداخت سیب‌اپ هنوز فعال نشده است' });
    if (limited(req, 'sibapp', 30, 3600e3)) return out(429, { error: 'too many requests' });
    const pid = String(body.purchaseId || '').replace(/[^\w-]/g, '').slice(0, 80);
    if (!pid) return out(400, { error: 'شناسه‌ی خرید معتبر نیست' });
    S.sibappOrders = S.sibappOrders || [];
    const prev = S.sibappOrders.find(o => o.purchaseId === pid);
    if (prev) return prev.hostId === who.id ? out(200, { ok: 1, already: 1, pending: prev.pending ? 1 : undefined }) : out(403, { error: 'این خرید برای حساب دیگری است' });
    const h = S.hosts.find(x => x.id === who.id);
    if (!h) return out(404, { error: 'حساب پیدا نشد' });
    let r;
    try { r = await sibappCall('GET', '/purchase/' + encodeURIComponent(pid) + '/validate'); }
    catch (e) { return out(502, { error: 'ارتباط با سیب‌اپ برقرار نشد. چند دقیقه‌ی دیگر دوباره امتحان کنید.' }); }
    if (r.code === 404 || r.code === 400 || r.code === 422) return out(400, { error: 'خرید در سیب‌اپ پیدا نشد' });
    if (r.code < 200 || r.code >= 300 || !r.json) return out(502, { error: 'پاسخ سیب‌اپ نامعتبر بود. دوباره امتحان کنید.' });
    const v = sibappRead(r.json);
    if (v.failed) return out(400, { error: 'این خرید در سیب‌اپ تأیید نشده است' });
    if (v.payload && v.payload !== who.id) return out(403, { error: 'این خرید برای حساب دیگری است' });
    const pkgs = ((S.settings && S.settings.sibapp && S.settings.sibapp.pkgs) || []).map(x => String(x || '').trim());
    const plan = v.pkgs.map(x => pkgs.indexOf(x)).find(i => i >= 0);
    const DAY = 864e5, raw = JSON.stringify(r.json).slice(0, 2000);
    const sure = v.ok && plan !== undefined;
    S.sibappOrders.push({ purchaseId: pid, hostId: h.id, plan: plan === undefined ? null : plan, date: Date.now(), pending: !sure || undefined, raw });
    const reqId = 'sb' + crypto.randomBytes(6).toString('hex');
    if (!sure) {
      // Sibapp answered but we could not read the plan or status for sure: the admin checks it (approve/reject as usual).
      S.subReq.push({ id: reqId, hostId: h.id, plan: plan === undefined ? 0 : plan, amount: 0, ref: 'سیب‌اپ ' + pid, card4: '', paidAt: '', receipt: '', status: 'pending', date: Date.now(), via: 'sibapp', raw });
      changed();
      return out(200, { ok: 1, pending: 1 });
    }
    const months = [1, 6, 12][plan], t = ['یک‌ماهه', 'شش‌ماهه', 'یک‌ساله'][plan];
    h.subEnd = Math.max(Date.now(), h.subEnd || 0) + months * 30 * DAY; h.active = true;
    S.subReq.push({ id: reqId, hostId: h.id, plan, amount: 0, ref: 'سیب‌اپ ' + pid, card4: '', paidAt: '', receipt: '', status: 'ok', reason: 'پرداخت درون‌برنامه‌ای سیب‌اپ', date: Date.now(), decided: Date.now(), via: 'sibapp' });
    S.notif.push({ to: h.id, date: Date.now(), text: `اشتراک ${t} شما با پرداخت سیب‌اپ فعال شد.` });
    changed();
    // One-time packages must be consumed so the host can buy again later (needs the server IP on the token; errors ignored).
    sibappCall('POST', '/purchase/' + encodeURIComponent(pid) + '/consume').catch(() => {});
    return out(200, { ok: 1, subEnd: h.subEnd });
  }

  if (route === 'POST /api/sync') {
    if (!who) return out(401, { error: 'نشست شما تمام شده است. دوباره وارد شوید.' });
    if (limited(req, 'sync', 600, 60e3)) return out(429, { error: 'too many requests' });
    const ops = Array.isArray(body.ops) ? body.ops.slice(0, 500) : [];
    const result = rules.apply(S, who, ops, { hashPw });
    if (result.applied) changed();
    if (result.rejected.length) console.warn('rejected', who.type, who.id, JSON.stringify(result.rejected).slice(0, 600));
    return out(200, { v: String(version), applied: result.applied, rejected: result.rejected, corrected: result.corrected });
  }

  return out(404, { error: 'not found' });
}

/* ---------------- server ---------------- */
const server = http.createServer(async (req, res) => {
  let url;
  try { url = new URL(req.url, 'http://x'); } catch (e) { return send(req, res, 400, 'bad url', 'text/plain'); }
  try {
    if (url.pathname.startsWith('/api/')) return await api(req, res, url);
    if (req.method !== 'GET' && req.method !== 'HEAD') return send(req, res, 405, 'method not allowed', 'text/plain');
    if (/^\/u\/[a-f0-9]{24}\.(jpg|png|webp)$/.test(url.pathname)) {
      const f = path.join(DATA_DIR, 'uploads', url.pathname.slice(3));
      return fs.readFile(f, (e, b) => e ? send(req, res, 404, 'not found', 'text/plain') : send(req, res, 200, b, MIME[path.extname(f)], { 'Cache-Control': 'public, max-age=31536000, immutable' }));
    }
    if (url.pathname === '/healthz') return send(req, res, 200, { ok: 1, players: S.players.length, hosts: S.hosts.length, games: S.games.length });
    if (url.pathname === '/' || url.pathname === '/index.html') return send(req, res, 200, page(), 'text/html; charset=utf-8', { 'Cache-Control': 'no-cache' });
    if (ADMIN_PATH && url.pathname === '/' + ADMIN_PATH) {
      const html = page().replace('window.__WS_ADMIN_GATE=1', 'window.__WS_ADMIN_GATE=1;window.__WS_ADMIN_KEY=' + JSON.stringify(ADMIN_PATH) + ";if(!location.hash)location.hash='admin'").replace('<meta name="robots" content="index, follow, max-image-preview:large">', '<meta name="robots" content="noindex, nofollow">');
      return send(req, res, 200, html, 'text/html; charset=utf-8', { 'Cache-Control': 'no-store', 'Referrer-Policy': 'no-referrer', 'X-Frame-Options': 'DENY' });
    }
    const rel = decodeURIComponent(url.pathname.slice(1));
    if (rel === 'ws-client.js' || /^(img|lib)\/[\w.\-/]+$/.test(rel)) return serveStatic(req, res, rel);
    if (rel === 'app/winshoo.apk' || rel === 'app/winshoo-bazaar.apk') return fs.readFile(path.join(ROOT, rel), (e, b) => e ? send(req, res, 404, 'not found', 'text/plain') : send(req, res, 200, b, MIME['.apk'], { 'Cache-Control': 'no-cache', 'Content-Disposition': 'attachment; filename="' + rel.slice(4) + '"', 'Access-Control-Allow-Origin': '*' }));
    if (rel === 'sw.js') return send(req, res, 200, fs.readFileSync(path.join(ROOT, 'sw.js')), 'application/javascript; charset=utf-8', { 'Cache-Control': 'no-cache', 'Service-Worker-Allowed': '/' });
    if (rel === 'robots.txt' || rel === 'sitemap.xml' || rel === 'manifest.json' || /^google[\w]+\.html$/.test(rel)) return serveStatic(req, res, rel);
    return send(req, res, 404, 'not found', 'text/plain');
  } catch (e) {
    if (!e.code || typeof e.code !== 'number') console.error(e);
    return send(req, res, typeof e.code === 'number' ? e.code : 500, { error: 'خطای سرور' });
  }
});
server.listen(PORT, () => console.log(`WinShoo listening on :${PORT}, data in ${DATA_DIR}${ADMIN_PASSWORD ? '' : ' (ADMIN_PASSWORD not set: admin login disabled)'}`));
