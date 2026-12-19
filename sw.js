/* WinShoo service worker: makes the site installable as an app and shows a simple page when offline.
   Data (/api/*) is never cached; pages always come from the network first. */
const C = 'winshoo-v1';
const OFFLINE = '<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>WinShoo</title><body style="margin:0;background:#070405;color:#f5eeee;font:16px Tahoma,sans-serif;display:grid;place-items:center;min-height:100vh;text-align:center"><div><h1 style="color:#e5192b">WinShoo</h1><p>اتصال اینترنت برقرار نیست.</p><button onclick="location.reload()" style="background:#e5192b;color:#fff;border:0;border-radius:10px;padding:10px 20px;font:inherit">تلاش دوباره</button></div></body></html>';
self.addEventListener('install', e => { e.waitUntil(caches.open(C).then(c => c.addAll(['/img/icon-192.png', '/img/icon-512.png']))); self.skipWaiting(); });
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(k => Promise.all(k.filter(x => x !== C).map(x => caches.delete(x)))).then(() => self.clients.claim())); });
self.addEventListener('fetch', e => {
  const r = e.request, u = new URL(r.url);
  if (r.method !== 'GET' || u.origin !== location.origin || u.pathname.startsWith('/api/')) return;
  if (r.mode === 'navigate') { e.respondWith(fetch(r).catch(() => new Response(OFFLINE, { headers: { 'Content-Type': 'text/html; charset=utf-8' } }))); return; }
  if (u.pathname.startsWith('/img/')) e.respondWith(caches.match(r).then(m => m || fetch(r)));
});
