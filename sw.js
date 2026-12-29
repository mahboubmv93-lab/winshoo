/* WinShoo service worker: makes the site installable as an app and lets a host keep working without internet.
   Pages and files come from the network first; the last good copy is kept so the site still opens offline.
   Data (/api/*) is never cached here: ws-client.js keeps the host's own copy and sends it when the internet is back. */
const C = 'winshoo-v2';
const OFFLINE = '<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>WinShoo</title><body style="margin:0;background:#070405;color:#f5eeee;font:16px Tahoma,sans-serif;display:grid;place-items:center;min-height:100vh;text-align:center"><div><h1 style="color:#e5192b">WinShoo</h1><p>اتصال اینترنت برقرار نیست.</p><button onclick="location.reload()" style="background:#e5192b;color:#fff;border:0;border-radius:10px;padding:10px 20px;font:inherit">تلاش دوباره</button></div></body></html>';
self.addEventListener('install', e => { e.waitUntil(caches.open(C).then(c => c.addAll(['/img/icon-192.png', '/img/icon-512.png']).catch(() => { }))); self.skipWaiting(); });
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(k => Promise.all(k.filter(x => x !== C).map(x => caches.delete(x)))).then(() => self.clients.claim())); });
const keep = (key, res) => { if (res && (res.ok || res.type === 'opaque')) { const copy = res.clone(); caches.open(C).then(c => c.put(key, copy)).catch(() => { }); } return res; };
self.addEventListener('fetch', e => {
  const r = e.request, u = new URL(r.url);
  if (r.method !== 'GET') return;
  const fonts = /^fonts\.(googleapis|gstatic)\.com$/.test(u.hostname);
  if (u.origin !== location.origin && !fonts) return;
  if (!fonts && (u.pathname.startsWith('/api/') || u.pathname.startsWith('/app/'))) return;
  if (r.mode === 'navigate') {
    const root = u.pathname === '/';
    e.respondWith(fetch(r).then(res => root ? keep('/', res) : res).catch(() => (root ? caches.match('/') : Promise.resolve(null)).then(m => m || new Response(OFFLINE, { headers: { 'Content-Type': 'text/html; charset=utf-8' } }))));
    return;
  }
  // ws-client.js carries a version in its address; one copy is kept under its plain path for offline use
  const key = u.pathname === '/ws-client.js' ? '/ws-client.js' : r;
  if (fonts || u.pathname === '/ws-client.js' || /^\/(img|lib|u)\//.test(u.pathname) || u.pathname === '/manifest.json')
    e.respondWith(fetch(r).then(res => keep(key, res)).catch(() => caches.match(key).then(m => m || Response.error())));
});
