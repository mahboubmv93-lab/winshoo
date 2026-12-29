/*
 * WinShoo browser client for the real server.
 * Loads the shared data from /api/state, then starts the main page script (index.html, #wsmain).
 * The page keeps calling save() as before; here save() turns the changes into small operations
 * and sends them to /api/sync. Every 8 seconds the page checks for other people's changes.
 */
(function () {
  'use strict';
  const ARR = ['players', 'hosts', 'cafes', 'games', 'subReq', 'rates', 'reports', 'invites', 'awards', 'notif', 'sms', 'scen', 'cafeReq'];
  const keyOf = x => (x && (x.id != null ? String(x.id) : x._k != null ? String(x._k) : null));
  const rid = () => Math.random().toString(36).slice(2, 10);
  let base = null, ver = '', sid = '', timer = null, busy = false, pending = false, lastFail = 0;
  /* ---------- offline: a host's copy of the data and unsent changes are kept on the device ---------- */
  let OFF = false, dirty = false, sessKey = '';
  const LS = { get: k => { try { return JSON.parse(localStorage.getItem(k) || 'null'); } catch (e) { return null; } }, set: (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); return true; } catch (e) { return false; } }, del: k => { try { localStorage.removeItem(k); } catch (e) { } } };
  const serBase = b => ({ live: b.live, settings: b.settings, masterNo: [...b.masterNo], cols: Object.fromEntries(ARR.map(c => [c, [...b[c]]])) });
  const deserBase = o => { const b = { live: o.live || {}, settings: o.settings || '{}', masterNo: new Set(o.masterNo || []) }; for (const c of ARR) b[c] = new Map((o.cols || {})[c] || []); return b; };
  const keyFor = sess => sess && sess.type === 'host' ? sess.type + ':' + sess.id : '';
  function saveOut() { if (!sessKey) return; LS.set('ws-out', { k: sessKey, base: serBase(base), S: B().S, at: Date.now() }); }
  function bar() {
    let d = document.getElementById('wsoff');
    if (!OFF) { if (d) { d.remove(); document.body.style.paddingTop = ''; } return; }
    if (!d) { d = document.createElement('div'); d.id = 'wsoff'; d.setAttribute('role', 'status'); d.style.cssText = 'position:fixed;top:0;left:0;right:0;z-index:9998;background:#7a5a10;color:#fff;font-size:12px;line-height:1.5;font-family:inherit;text-align:center;padding:4px 10px'; document.body.appendChild(d); }
    d.textContent = sessKey ? 'آفلاین: بازی‌ها روی همین دستگاه ذخیره و بعد از وصل شدن اینترنت خودکار ثبت می‌شوند.' : 'اینترنت وصل نیست. اطلاعات بعد از وصل شدن به‌روز می‌شود.';
    document.body.style.paddingTop = d.offsetHeight + 'px';
  }
  function setOff(v) { if (OFF === v) return; OFF = v; bar(); try { B().render(); } catch (e) { } }
  window.wsOffline = () => OFF || navigator.onLine === false;

  function snapshot(st) {
    const b = { live: {}, settings: JSON.stringify(st.settings || {}), masterNo: new Set(st.masterNo || []) };
    for (const c of ARR) { b[c] = new Map(); for (const x of st[c] || []) { if (x && x.id == null && x._k == null) x._k = rid(); b[c].set(keyOf(x), JSON.stringify(x)); } }
    for (const [k, v] of Object.entries(st.live || {})) b.live[k] = JSON.stringify(v);
    return b;
  }
  /** Operations that turn `base` into the page's current data, and the old values to undo with. */
  function diff(st) {
    const ops = [], undo = [];
    for (const c of ARR) {
      const cur = new Map();
      for (const x of st[c] || []) { if (!x || typeof x !== 'object') continue; if (x.id == null && x._k == null) x._k = rid(); cur.set(keyOf(x), x); }
      for (const [k, x] of cur) { const j = JSON.stringify(x); if (base[c].get(k) !== j) { ops.push({ c, k, v: x }); undo.push([c, k, base[c].get(k)]); base[c].set(k, j); } }
      for (const k of [...base[c].keys()]) if (!cur.has(k)) { ops.push({ c, k, v: null }); undo.push([c, k, base[c].get(k)]); base[c].delete(k); }
    }
    const live = st.live || {};
    for (const [k, v] of Object.entries(live)) { const j = JSON.stringify(v); if (base.live[k] !== j) { ops.push({ c: 'live', k, v }); undo.push(['live', k, base.live[k]]); base.live[k] = j; } }
    for (const k of Object.keys(base.live)) if (!(k in live)) { ops.push({ c: 'live', k, v: null }); undo.push(['live', k, base.live[k]]); delete base.live[k]; }
    const sj = JSON.stringify(st.settings || {});
    if (sj !== base.settings) { ops.push({ c: 'settings', v: st.settings }); undo.push(['settings', null, base.settings]); base.settings = sj; }
    const mn = new Set(st.masterNo || []);
    for (const k of mn) if (!base.masterNo.has(k)) { ops.push({ c: 'masterNo', k, v: true }); base.masterNo.add(k); }
    for (const k of [...base.masterNo]) if (!mn.has(k)) { ops.push({ c: 'masterNo', k, v: null }); base.masterNo.delete(k); }
    return { ops, undo };
  }
  function revert(undo) {
    for (const [c, k, old] of undo) {
      if (c === 'settings') base.settings = old;
      else if (c === 'live') { if (old === undefined) delete base.live[k]; else base.live[k] = old; }
      else if (old === undefined) base[c].delete(k); else base[c].set(k, old);
    }
  }

  async function call(path, body) {
    const r = await fetch(path, { method: body ? 'POST' : 'GET', credentials: 'same-origin', headers: body ? { 'Content-Type': 'application/json' } : {}, body: body ? JSON.stringify(body) : undefined });
    let j = {}; try { j = await r.json(); } catch (e) { }
    if (!r.ok) throw Object.assign(new Error(j.error || 'خطا در ارتباط با سرور'), { status: r.status });
    return j;
  }
  const B = () => window.__WSB;
  const say = t => { try { B().toast(t); } catch (e) { alertBox(t); } };
  function alertBox(t) { const d = document.createElement('div'); d.textContent = t; d.style.cssText = 'position:fixed;bottom:20px;left:50%;transform:translateX(-50%);background:#c4202e;color:#fff;padding:10px 16px;border-radius:10px;z-index:9999;font-family:inherit'; document.body.appendChild(d); setTimeout(() => d.remove(), 4000); }

  /* ---------- loading and refreshing ---------- */
  async function fetchState(force) {
    const j = await call('/api/state' + (force ? '' : '?v=' + encodeURIComponent(ver) + '&s=' + encodeURIComponent(sid)));
    if (j.same) return null;
    ver = j.v; sid = j.session ? j.session.type + j.session.id + (j.session.asAdmin ? '*' : '') : '';
    sessKey = keyFor(j.session);
    if (sessKey && !j.session.asAdmin) LS.set('ws-state', j); else LS.del('ws-state');
    return j;
  }
  function safeToRender() {
    const a = document.activeElement;
    if (a && /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName) && a.type !== 'button') return false;
    const L = document.getElementById('layer'); if (L && L.innerHTML.trim()) return false;
    if (/^#host-(new|live)/.test(location.hash)) return false;
    return true;
  }
  /** Put fresh server data into the page's `S`, keeping a host's own running game. */
  function adopt(j, rerender) {
    const st = j.state; const sess = j.session;
    let myLive = null;
    const W = B().W, S = B().S;
    if (W && W.startedAt && sess && sess.type === 'host' && st.live[sess.id]) myLive = W;
    if (myLive) st.live[sess.id] = myLive;
    else if (W && W.startedAt && !W.offline && sess && sess.type === 'host' && !st.live[sess.id]) { B().W = null; say('بازی در حال اجرای شما بسته شد.'); rerender = true; }
    base = snapshot(st);
    // update objects in place, so code that is holding one (an open form) keeps working
    const same = (o, n) => { for (const k of Object.keys(o)) if (!(k in n)) delete o[k]; return Object.assign(o, n); };
    for (const k of Object.keys(S)) if (!(k in st) && k !== 'session') delete S[k];
    for (const [k, v] of Object.entries(st)) {
      const o = S[k];
      if (Array.isArray(v) && Array.isArray(o)) {
        const byKey = new Map(o.filter(x => x && typeof x === 'object').map(x => [keyOf(x), x]));
        S[k] = v.map(n => { const x = n && typeof n === 'object' && byKey.get(keyOf(n)); return x ? same(x, n) : n; });
      } else if (v && o && typeof v === 'object' && typeof o === 'object' && !Array.isArray(v)) {
        if (k === 'live') { for (const h of Object.keys(o)) if (!(h in v)) delete o[h]; for (const [h, g] of Object.entries(v)) o[h] = g === myLive ? g : (o[h] && o[h] !== myLive ? same(o[h], g) : g); }
        else same(o, v);
      } else S[k] = v;
    }
    S.session = sess;
    if (rerender) try { B().render(); } catch (e) { console.error(e); }
  }
  async function poll() {
    if (busy || pending) return;
    if (dirty) { schedule(); return; }   // unsent changes go first, so the server's copy never overwrites them
    if (document.hidden && !OFF) return;
    try { const j = await fetchState(OFF); setOff(false); if (j) adopt(j, safeToRender()); } catch (e) { if (!e.status) setOff(true); }
  }

  /* ---------- sending changes ---------- */
  function schedule() { pending = true; clearTimeout(timer); timer = setTimeout(flush, 120); }
  async function flush() {
    if (busy) { timer = setTimeout(flush, 150); return; }
    pending = false;
    const { ops, undo } = diff(B().S);
    if (!ops.length) return;
    busy = true;
    try {
      const r = await call('/api/sync', { ops });
      const wasOff = OFF; dirty = false; setOff(false); if (!pending) LS.del('ws-out');
      if (wasOff && !(r.rejected && r.rejected.length)) { say('اینترنت وصل شد و تغییرات آفلاین ثبت شد.'); const j = await fetchState(true); adopt(j, safeToRender()); }
      if (r.rejected && r.rejected.length) {
        console.warn('rejected', r.rejected);
        const why = r.rejected.map(x => x.why);
        say(why.includes('player busy') ? 'یکی از بازیکنان در بازی دیگری است.' : why.includes('30 minutes') ? 'ثبت نتیجه زودتر از ۳۰ دقیقه بعد از شروع بازی ممکن نیست.' : why.includes('subscription') ? 'اشتراک شما فعال نیست.' : why.includes('monthly cap') ? 'سقف بازی‌های این ماه پر شده است.' : 'بخشی از تغییرات ذخیره نشد. صفحه به‌روز شد.');
        // the server refused to start this host's game: go back to the players step instead of keeping a game that exists only here
        const sess = B().S.session;
        if (sess && r.rejected.some(x => x.c === 'live' && x.k === sess.id)) try { B().liveRejected(); } catch (e) { }
        const j = await fetchState(true); adopt(j, true);
      } else if (r.corrected) { const j = await fetchState(true); adopt(j, safeToRender()); }
    } catch (e) {
      revert(undo);
      if (e.status === 401) { say(e.message); const j = await fetchState(true).catch(() => null); if (j) adopt(j, true); location.hash = 'login'; }
      else if (e.status) { if (Date.now() - lastFail > 8000) say(e.message); lastFail = Date.now(); }
      else { dirty = true; saveOut(); if (!OFF && sessKey) say('اینترنت وصل نیست. تغییرات روی همین دستگاه نگه داشته می‌شود و بعداً ثبت می‌شود.'); else if (!OFF && Date.now() - lastFail > 8000) say('ارتباط با سرور برقرار نشد. دوباره تلاش می‌شود…'); lastFail = Date.now(); setOff(true); setTimeout(schedule, 5000); }
    } finally { busy = false; }
  }
  window.wsSave = schedule;
  window.wsFlush = async () => { clearTimeout(timer); await flush(); while (busy || pending) { await new Promise(r => setTimeout(r, 60)); if (pending && !busy) await flush(); } };

  /* ---------- accounts ---------- */
  const home = t => ({ host: 'host', player: 'me', cafe: 'cafe', admin: 'admin' }[t] || 'home');
  async function afterAuth(msg) {
    const j = await fetchState(true); adopt(j, false);
    B().auth = { mode: 'in', role: 'p', step: 1 };
    if (msg) say(msg);
    const h = home(j.session && j.session.type);
    if (location.hash.slice(1) === h) B().render(); else location.hash = h;
  }
  window.wsLogin = async (role, phone, password) => {
    try { await call('/api/login', { role, phone, password, key: role === 'admin' ? window.__WS_ADMIN_KEY || '' : undefined }); if (role === 'admin' && location.pathname !== '/') { history.replaceState(null, '', '/#admin'); } await afterAuth(); }
    catch (e) { say(e.message); }
  };
  window.wsSignup = async (data, errEl) => {
    try { const r = await call('/api/signup', data); await afterAuth(data.role === 'h' ? 'خوش آمدید! شناسه‌ی گرداننده‌ی شما: ' + r.uid : data.role === 'c' ? 'کافه ثبت شد! شناسه‌ی کافه: ' + r.uid : 'خوش آمدید! شناسه‌ی شما: ' + r.id); }
    catch (e) { if (errEl) { errEl.textContent = e.message; errEl.hidden = false; } else say(e.message); }
  };
  window.wsLogout = async () => {
    await window.wsFlush().catch(() => { });
    try { await call('/api/logout', {}); } catch (e) { }
    const j = await fetchState(true).catch(() => null); if (j) adopt(j, false);
    B().W = null;
    if (location.hash.slice(1) === 'home') B().render(); else location.hash = 'home';
  };
  window.wsAs = async (type, id) => {
    await window.wsFlush().catch(() => { });
    try { await call('/api/as', { type, id }); B().W = null; await afterAuth('وارد پنل این حساب شدید. هر تغییری بدهید به نام همین حساب ثبت می‌شود.'); }
    catch (e) { say(e.message); }
  };
  window.wsUnAs = async () => {
    await window.wsFlush().catch(() => { });
    try { await call('/api/unas', {}); } catch (e) { }
    B().W = null; await afterAuth();
  };
  /* ---------- Cafe Bazaar in-app billing (only inside the Bazaar build of the Android app) ---------- */
  if (window.WinShooBazaar) {
    const reg = async (data, sig, quiet) => {
      try {
        const r = await call('/api/bazaar', { data, sig });
        try { window.WinShooBazaar.consume(r.token); } catch (e) { }
        say(r.already ? 'این خرید قبلاً ثبت شده بود.' : 'پرداخت موفق بود و اشتراک شما فعال شد.'); poll();
      } catch (e) { if (!quiet) say(e.message); }
    };
    window.onBazaarPurchase = (data, sig) => reg(data, sig, false);
    window.onBazaarError = m => say(m || 'پرداخت انجام نشد');
    // a purchase paid but not registered (app closed, network lost) is sent again on the next start
    setTimeout(() => { try { JSON.parse(window.WinShooBazaar.pending() || '[]').forEach(x => reg(x.data, x.sig, true)); } catch (e) { } }, 4000);
  }
  /* ---------- Sibapp in-app purchase (only inside the iOS app) ---------- */
  if (window.WinShooSibapp) {
    // the app keeps the purchase id until the server has answered for good (paid but unsent purchases retry on next start)
    const done = id => { try { window.webkit.messageHandlers.sibapp.postMessage({ done: String(id) }); } catch (e) { } };
    window.wsSibappDone = async id => {
      try {
        const r = await call('/api/sibapp', { purchaseId: String(id || '') });
        done(id); say(r.pending ? 'پرداخت ثبت شد. اشتراک بعد از بررسی مدیر فعال می‌شود.' : r.already ? 'این خرید قبلاً ثبت شده بود.' : 'پرداخت موفق بود و اشتراک شما فعال شد.'); poll();
      } catch (e) { if (e.status >= 400 && e.status < 500 && e.status !== 401 && e.status !== 429) done(id); say(e.message); }
    };
    window.wsSibappMissing = () => say('برای پرداخت، برنامه‌ی سیب‌اپ باید روی گوشی نصب باشد.');
  }
  window.wsUpload = async (data) => { const r = await call('/api/upload', { data }); return r.url; };
  window.wsPassword = async (data) => { try { await call('/api/password', data); say('رمز عوض شد'); return true; } catch (e) { say(e.message); return false; } };

  /* ---------- password forms (no SMS service yet, so the admin can set a new password) ---------- */
  const esc = v => String(v == null ? '' : v).replace(/[&<>"']/g, ch => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]));
  function pwModal(title, needCurrent, done) {
    const L = document.getElementById('layer');
    L.innerHTML = `<div class="modal" role="dialog" aria-modal="true"><div class="card"><h2>${esc(title)}</h2><form id="wspwf" class="grid">${needCurrent ? '<input type="password" id="wspc" placeholder="رمز فعلی" autocomplete="current-password" required>' : ''}<input type="password" id="wspn" placeholder="رمز جدید (حداقل ۶ کاراکتر)" autocomplete="new-password" required minlength="6"><input type="password" id="wspn2" placeholder="تکرار رمز جدید" autocomplete="new-password" required><div class="row"><button class="btn p">ذخیره</button><button type="button" class="btn" id="wspx">انصراف</button></div></form></div></div>`;
    L.querySelector('#wspx').onclick = () => { L.innerHTML = ''; };
    L.querySelector('#wspwf').onsubmit = async e => {
      e.preventDefault(); const n = L.querySelector('#wspn').value;
      if (n !== L.querySelector('#wspn2').value) { say('رمز جدید و تکرار آن یکی نیستند'); return; }
      if (await done(n, needCurrent ? L.querySelector('#wspc').value : undefined)) L.innerHTML = '';
    };
  }
  window.wsAfterRender = route => {
    const sess = B().S.session; if (!sess) return;
    if (['host-settings', 'me-settings', 'cafe'].includes(route) && !document.getElementById('wspwc')) {
      const box = document.querySelector('#app section.grid') || document.querySelector('#app .wrap') || document.getElementById('app');
      const d = document.createElement('div'); d.className = 'card'; d.id = 'wspwc';
      d.innerHTML = '<h3>رمز عبور</h3><p class="small mut">برای امنیت حساب، رمز را به کسی ندهید.</p><button class="btn o s" type="button">تغییر رمز عبور</button>';
      d.querySelector('button').onclick = () => pwModal('تغییر رمز عبور', true, (password, current) => window.wsPassword({ password, current }));
      box.appendChild(d);
    }
    if (sess.type === 'admin') {
      const add = (sel, type, attr) => document.querySelectorAll(sel).forEach(b => {
        if (b.parentElement.querySelector('[data-wspw]')) return;
        const id = b.getAttribute(attr), x = document.createElement('button');
        x.className = 'btn s'; x.type = 'button'; x.textContent = 'رمز جدید'; x.dataset.wspw = id; x.style.marginInlineStart = '6px';
        x.onclick = () => pwModal('رمز جدید برای این حساب', false, password => window.wsPassword({ type, id, password }));
        b.after(x);
      });
      add('[data-pban]', 'player', 'data-pban'); add('[data-tog]', 'host', 'data-tog'); add('[data-cban]', 'cafe', 'data-cban');
    }
  };

  /* ---------- start ---------- */
  async function start() {
    let j, outBase = null;
    const out = LS.get('ws-out');
    for (let i = 0; ; i++) {
      try { j = await fetchState(true); break; }
      catch (e) {
        const cached = LS.get('ws-state');
        if (!e.status && (out || cached)) {   // no internet: open from this device's copy
          const sess = (cached && cached.session) || null;
          j = { state: out && sess && keyFor(sess) === out.k ? out.S : cached ? cached.state : out.S, session: sess, v: cached ? cached.v : '' };
          ver = j.v || ''; sessKey = keyFor(sess); OFF = true; break;
        }
        if (i === 0) alertBox('در حال اتصال به سرور…'); await new Promise(r => setTimeout(r, Math.min(8000, 1000 * (i + 1))));
      }
    }
    if (out && sessKey && out.k === sessKey) { outBase = deserBase(out.base); if (!OFF) j.state = out.S; dirty = true; }   // changes made offline, not yet sent
    else if (out) LS.del('ws-out');
    base = snapshot(j.state);
    window.__WS = { state: j.state, session: j.session };
    const src = document.getElementById('wsmain');
    const s = document.createElement('script'); s.textContent = src.textContent; src.remove();
    document.body.appendChild(s);
    base = outBase || snapshot(B().S);
    bar();
    if (dirty) setTimeout(schedule, OFF ? 3000 : 300);
    setInterval(poll, 8000);
    addEventListener('online', () => { if (dirty) schedule(); else poll(); });
    addEventListener('offline', () => setOff(true));
    document.addEventListener('visibilitychange', () => { if (!document.hidden) poll(); });
    addEventListener('beforeunload', () => { if (pending || dirty) { if (sessKey) { const { ops, undo } = diff(B().S); revert(undo); if (ops.length || dirty) saveOut(); } if (pending) { clearTimeout(timer); flush(); } } });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
