'use strict';
/*
 * Data rules for WinShoo: what each signed-in account may see and change.
 * The browser sends changes as small operations {c: collection, k: key, v: new value or null};
 * every operation is checked here against the server's own copy before it is kept.
 */
const ARR = ['players', 'hosts', 'cafes', 'games', 'subReq', 'rates', 'reports', 'invites', 'awards', 'notif', 'sms', 'scen', 'cafeReq'];
const ACCOUNTS = { player: 'players', host: 'hosts', cafe: 'cafes' };
const PRIVATE = ['pw', 'phone', 'email', 'consent'];        // never shown to other users
const PROTECTED = {                                          // only the admin may change these
  players: ['id', 'banned', 'joined'],
  hosts: ['id', 'uid', 'freeUsed', 'subEnd', 'active', 'banned', 'joined', 'likes', 'rating', 'xpBonus'],
  cafes: ['id', 'uid', 'banned', 'joined', 'likes', 'approved'],
};
const MIN_GAME_MS = (process.env.MIN_GAME_MINUTES != null ? +process.env.MIN_GAME_MINUTES : 30) * 60e3, MAX_MONTH = 300, FREE_GAMES = 3;

const keyOf = x => (x && (x.id != null ? String(x.id) : x._k != null ? String(x._k) : null));
const clone = x => JSON.parse(JSON.stringify(x));
const eq = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const rid = () => Math.random().toString(36).slice(2, 10);

function normalize(S) {
  for (const c of ARR) if (!Array.isArray(S[c])) S[c] = [];
  for (const c of ARR) for (const x of S[c]) if (x && x.id == null && x._k == null) x._k = rid();
  if (!S.live || typeof S.live !== 'object') S.live = {};
  if (!Array.isArray(S.masterNo)) S.masterNo = [];
  if (!S.settings) S.settings = {};
  delete S.session;
  return S;
}
const list = (S, type) => S[ACCOUNTS[type]] || [];
const account = (S, type, id) => list(S, type).find(x => x.id === id) || null;

const jMonth = d => { try { return new Intl.DateTimeFormat('en-u-ca-persian', { year: 'numeric', month: 'numeric' }).format(new Date(d)); } catch (e) { const x = new Date(d); return x.getFullYear() + '-' + x.getMonth(); } };

/** Copy of the data that a given viewer is allowed to see. */
function sanitize(S, who) {
  const admin = who && who.type === 'admin', me = who && who.id;
  const out = {};
  for (const c of ARR) out[c] = S[c];
  for (const c of ['players', 'hosts', 'cafes']) out[c] = S[c].map(x => {
    const y = { ...x }; delete y.pw;
    if (!admin && x.id !== me) for (const f of PRIVATE) delete y[f];
    return y;
  });
  if (!admin) {
    out.notif = S.notif.filter(n => n.to === me);
    out.reports = S.reports.filter(r => r.pid === me);
    out.subReq = S.subReq.filter(r => r.hostId === me);
    out.rates = S.rates.filter(r => r.pid === me || r.hostId === me);
    out.invites = S.invites.filter(v => v.pid === me || v.hostId === me);
    out.cafeReq = S.cafeReq.filter(r => r.hostId === me || r.cafeId === me);
    out.sms = [];
  }
  out.live = {};
  for (const [hid, g] of Object.entries(S.live)) {
    if (admin || hid === me) { const y = { ...g }; delete y._srvStart; out.live[hid] = y; }
    else out.live[hid] = { step: g.step, scen: g.scen, n: g.n, startedAt: g.startedAt, out: g.out || {}, dealt: (g.dealt || []).map(d => ({ pid: d.pid || null, name: d.name })) };
  }
  out.masterNo = S.masterNo; out.settings = S.settings;
  return out;
}

/* ---------- helpers for checks ---------- */
const FREE_AFTER_MS = 30 * 60e3;                            // players are free 30 minutes after a game starts
function busyElsewhere(S, pid, hostId) {
  for (const [hid, g] of Object.entries(S.live)) {
    if (hid === hostId || !(g.step >= 4)) continue;
    if (Date.now() - (g._srvStart || g.startedAt || 0) >= FREE_AFTER_MS) continue;
    const i = (g.dealt || []).findIndex(d => d.pid === pid);
    if (i < 0 || (g.out || {})[i]) continue;
    const p = S.players.find(x => x.id === pid);
    if (p && (p.blocked || []).includes(hid)) continue;
    return true;
  }
  return false;
}
const okCafe = c => c && !c.banned && c.approved !== false;
const subOk = h => h && h.subEnd > Date.now();
const canRun = h => subOk(h) || (h.freeUsed || 0) < FREE_GAMES;
function changedKeys(a, b) {
  const ks = new Set([...Object.keys(a || {}), ...Object.keys(b || {})]);
  return [...ks].filter(k => !eq((a || {})[k], (b || {})[k]));
}
// a host joins a cafe only after the cafe approves (or the cafe adds the host itself)
function linkCafe(S, h, cf) {
  h.cafeId = cf.id; h.cafe = cf.name; h.city = cf.city || h.city; h.personal = false;
  for (const r of S.cafeReq) if (r.hostId === h.id && r.status === 'pending' && r.cafeId !== cf.id) { r.status = 'cancelled'; r.answered = Date.now(); }
}
function keepPrivate(old, v) { if (old) for (const f of PRIVATE) if (v[f] === undefined && old[f] !== undefined) v[f] = old[f]; return v; }

/**
 * Apply a batch of operations for one signed-in viewer.
 * Returns {applied: count, rejected: [{c,k,why}]}.
 */
function apply(S, who, ops, tools) {
  const admin = who.type === 'admin', me = who.id;
  let applied = 0, corrected = false; const rejected = [];
  const no = (op, why) => rejected.push({ c: op.c, k: op.k, why });
  // ratings a player answers "yes" to in this batch (each lets the host/cafe get +1)
  const yesRates = new Set();
  for (const op of ops) if (op && op.c === 'rates' && op.v && op.v.status === 'yes') {
    const r = S.rates.find(x => keyOf(x) === String(op.k));
    if (r && r.pid === me && r.status === 'pending') yesRates.add(r.id);
  }
  const likeHost = new Map(), likeCafe = new Map();
  for (const id of yesRates) {
    const r = S.rates.find(x => x.id === id); likeHost.set(r.hostId, (likeHost.get(r.hostId) || 0) + 1);
    const g = S.games.find(x => x.id === r.gameId); if (g && g.cafeId) likeCafe.set(g.cafeId, (likeCafe.get(g.cafeId) || 0) + 1);
  }

  // games first, so a game is checked against the live game that the same batch closes;
  // cafe requests before accounts, so an approval in this batch lets the cafe update the host
  const rank = o => (o.c === 'games' ? 0 : o.c === 'cafeReq' ? 1 : 2);
  const order = ops.filter(o => o && typeof o === 'object').sort((a, b) => rank(a) - rank(b));
  for (const op of order) {
    const c = op.c, k = op.k == null ? null : String(op.k), v = op.v === undefined ? null : op.v;
    if (v !== null && (typeof v !== 'object' && c !== 'masterNo')) { no(op, 'bad value'); continue; }

    /* ----- single objects ----- */
    if (c === 'settings') { if (!admin) { no(op, 'admin only'); continue; } S.settings = v || {}; applied++; continue; }
    if (c === 'masterNo') {
      if (!admin) { no(op, 'admin only'); continue; }
      if (v) { if (!S.masterNo.includes(k)) S.masterNo.push(k); } else S.masterNo = S.masterNo.filter(x => x !== k);
      applied++; continue;
    }
    if (c === 'live') {
      const old = S.live[k];
      if (!admin && !(who.type === 'host' && k === me)) { no(op, 'not your game'); continue; }
      if (!v) { delete S.live[k]; applied++; continue; }
      if (!old && !admin) {
        const h = account(S, 'host', me);
        if (!canRun(h)) { no(op, 'subscription'); continue; }
        const busy = (v.dealt || []).filter(d => d.pid && busyElsewhere(S, d.pid, k));
        if (busy.length) { no(op, 'player busy'); continue; }
      }
      const y = clone(v);
      // the server's clock decides when a game started (30-minute rule)
      y._srvStart = old && old._srvStart ? old._srvStart : Date.now();
      y.startedAt = old && old.startedAt ? old.startedAt : (admin && v.startedAt) || y._srvStart;
      S.live[k] = y; applied++; continue;
    }

    /* ----- lists ----- */
    if (!ARR.includes(c) || k == null) { no(op, 'unknown'); continue; }
    const arr = S[c], i = arr.findIndex(x => keyOf(x) === k), old = i >= 0 ? arr[i] : null;
    if (v && keyOf(v) !== k) { no(op, 'key mismatch'); continue; }
    const put = y => {
      if (i >= 0) arr[i] = y; else arr.push(y); applied++;
      if (v) { const a = { ...y }, b = { ...v }; for (const f of PRIVATE) { delete a[f]; delete b[f]; } if (!eq(a, b)) corrected = true; }
    };
    const del = () => { if (i >= 0) { arr.splice(i, 1); applied++; } };

    if (admin) {
      if (!v) { del(); continue; }
      const y = keepPrivate(old, clone(v));
      if (old && old.pw) y.pw = old.pw;                    // passwords change only through /api/password
      if (!old && ['players', 'hosts', 'cafes'].includes(c) && !y.pw) y.pw = tools.hashPw('123456');
      put(y); continue;
    }

    if (c === 'players' || c === 'hosts' || c === 'cafes') {
      if (!old || !v) { no(op, 'accounts are created by sign-up'); continue; }
      const mine = ACCOUNTS[who.type] === c && k === me;
      if (mine) {
        const y = keepPrivate(old, clone(v));
        y.pw = old.pw;
        for (const f of PROTECTED[c]) { if (old[f] === undefined) delete y[f]; else y[f] = old[f]; }
        if (c === 'hosts') {
          // joining or leaving a cafe only goes through cafeReq, so an out-of-date page can't undo it
          y.cafeId = old.cafeId || null; y.personal = old.personal;
          if (old.cafeId) y.cafe = old.cafe;
        }
        if (c === 'players') {
          // a player may follow up to 4 hosts and belong to 1 cafe
          const hs = Array.isArray(y.myHosts) ? y.myHosts : [];
          y.myHosts = [...new Set(hs.map(String))].filter(id => S.hosts.some(h => h.id === id)).slice(0, 4);
          if (y.myCafe && y.myCafe !== old.myCafe && !S.cafes.some(x => x.id === y.myCafe && okCafe(x))) y.myCafe = old.myCafe || null;
        }
        if (y.phone !== old.phone) {
          const ph = String(y.phone || '');
          if (!/^09\d{9}$/.test(ph) || S[c].some(x => x !== old && x.phone === ph)) { y.phone = old.phone; }
        }
        put(y); continue;
      }
      // someone else's account: only the effects of answering a rating or a cafe invite
      const diff = changedKeys(old, keepPrivate(old, clone(v)));
      if (who.type === 'cafe' && c === 'hosts') {
        const cf = account(S, 'cafe', me);
        const fieldsOk = diff.every(f => ['cafeId', 'cafe', 'personal', 'city'].includes(f));
        const join = v.cafeId === me && S.cafeReq.some(r => r.hostId === k && r.cafeId === me && r.status === 'accepted');
        const leave = old.cafeId === me && !v.cafeId;
        if (!cf || !fieldsOk || !(join || leave)) { no(op, 'not your account'); continue; }
        const y = clone(old);
        if (leave) { y.cafeId = null; y.personal = true; y.cafe = 'گرداننده شخصی · ' + old.name; }
        else { y.cafeId = me; y.cafe = cf.name; y.personal = false; y.city = cf.city || old.city; }
        put(y); continue;
      }
      const okKeys = c === 'hosts' ? ['roster'] : [];   // player ratings of hosts were removed (Dec 28)
      if (who.type !== 'player' || diff.some(f => !okKeys.includes(f))) { no(op, 'not your account'); continue; }
      const y = clone(old);
      if (diff.includes('likes')) {
        const n = (c === 'hosts' ? likeHost : likeCafe).get(k) || 0;
        if (!n) { no(op, 'no rating'); continue; }
        y.likes = (old.likes || 0) + n;
        (c === 'hosts' ? likeHost : likeCafe).delete(k);
      }
      if (diff.includes('roster')) {
        const added = (v.roster || []).filter(x => !(old.roster || []).includes(x));
        const inv = S.invites.find(x => x.pid === me && x.hostId === k);
        if (added.some(x => x !== me) || !inv) { no(op, 'roster'); continue; }
        y.roster = [...new Set([...(old.roster || []), me])];
      }
      put(y); continue;
    }

    switch (c) {
      case 'games': {
        if (old || !v || who.type !== 'host' || v.hostId !== me) { no(op, 'games are recorded by their host'); continue; }
        const h = account(S, 'host', me), lv = S.live[me], now = Date.now();
        // a game run without internet: the server never saw it start, so it checks the times the host's device recorded
        const off = v.offline === true && !lv;
        let at = now;
        if (off) {
          const st = +v.startedAt, en = +v.endedAt;
          if (!(st > 0 && en > st)) { no(op, 'offline times'); continue; }
          if (en - st < MIN_GAME_MS - 60e3) { no(op, '30 minutes'); continue; }
          if (en > now + 5 * 60e3 || now - en > 14 * 864e5) { no(op, 'offline too old'); continue; }
          if (S.games.some(g => g.hostId === me && g.offline && g.startedAt < en && st < g.endedAt)) { no(op, 'offline overlap'); continue; }
          at = en;
        } else {
          if (!lv) { no(op, 'no live game'); continue; }
          if (now - (lv._srvStart || 0) < MIN_GAME_MS - 60e3) { no(op, '30 minutes'); continue; }
        }
        const m = jMonth(at);
        if (S.games.filter(g => g.hostId === me && jMonth(g.date) === m).length >= MAX_MONTH) { no(op, 'monthly cap'); continue; }
        if (!canRun(h)) { no(op, 'subscription'); continue; }
        const y = clone(v); y.date = at; y.cafeId = h.cafeId || null; y.cafe = h.cafe;
        if (off) { y.offline = true; y.startedAt = +v.startedAt; y.endedAt = +v.endedAt; y.syncedAt = now; } else { delete y.offline; delete y.startedAt; delete y.endedAt; }
        if (!subOk(h)) h.freeUsed = (h.freeUsed || 0) + 1;   // counted here so a client can't skip it
        put(y); continue;
      }
      case 'notif': {
        if (!old && v) { if (typeof v.text !== 'string' || v.text.length > 500) { no(op, 'text'); continue; } put(clone(v)); continue; }
        if (old && old.to === me) { if (v) put({ ...old, read: !!v.read }); else del(); continue; }
        no(op, 'not yours'); continue;
      }
      case 'invites': {
        if (!old && v && who.type === 'host' && v.hostId === me) { put({ ...clone(v), status: 'pending' }); continue; }
        if (old && v && old.pid === me && changedKeys(old, v).every(f => ['status', 'answered'].includes(f)) && ['accepted', 'declined'].includes(v.status)) { put({ ...old, status: v.status, answered: Date.now() }); continue; }
        no(op, 'invite'); continue;
      }
      case 'rates': {
        if (!old && v && who.type === 'host' && v.hostId === me) { put({ ...clone(v), status: 'pending' }); continue; }
        if (old && v && old.pid === me && old.status === 'pending' && changedKeys(old, v).every(f => f === 'status') && ['yes', 'no'].includes(v.status)) { put({ ...old, status: v.status }); continue; }
        no(op, 'rating'); continue;
      }
      case 'cafeReq': {
        if (!old && v && who.type === 'host' && v.hostId === me && v.from === 'host' && v.status !== 'left') {
          const cf = S.cafes.find(x => x.id === v.cafeId), h = account(S, 'host', me);
          if (!okCafe(cf) || !h || h.cafeId === cf.id) { no(op, 'cafe'); continue; }
          if (S.cafeReq.some(r => r.hostId === me && r.status === 'pending')) { no(op, 'pending exists'); continue; }
          put({ id: v.id, hostId: me, cafeId: cf.id, from: 'host', status: 'pending', date: Date.now() }); continue;
        }
        if (!old && v && who.type === 'cafe' && v.cafeId === me && v.from === 'cafe') {
          const h = account(S, 'host', String(v.hostId || '')), cf = account(S, 'cafe', me);
          if (!h || h.banned || h.cafeId === me || !okCafe(cf)) { no(op, 'host'); continue; }
          put({ id: v.id, hostId: h.id, cafeId: me, from: 'cafe', status: 'accepted', date: Date.now(), answered: Date.now() }); linkCafe(S, h, cf); continue;
        }
        if (old && v && who.type === 'cafe' && old.cafeId === me && old.status === 'pending' && ['accepted', 'declined'].includes(v.status) && changedKeys(old, v).every(f => ['status', 'answered'].includes(f))) {
          const h = account(S, 'host', old.hostId), cf = account(S, 'cafe', me);
          if (v.status === 'accepted' && !(h && okCafe(cf))) { no(op, 'host'); continue; }
          put({ ...old, status: v.status, answered: Date.now() });
          if (v.status === 'accepted') linkCafe(S, h, cf);
          continue;
        }
        if (old && !v && who.type === 'host' && old.hostId === me && old.status === 'pending') { del(); continue; }
        if (!old && v && who.type === 'host' && v.hostId === me && v.status === 'left') {
          const h = account(S, 'host', me);
          if (!h || !h.cafeId) { no(op, 'no cafe'); continue; }
          put({ id: v.id, hostId: me, cafeId: h.cafeId, from: 'host', status: 'left', date: Date.now() });
          h.cafeId = null; h.personal = true; h.cafe = 'گرداننده شخصی · ' + h.name; continue;
        }
        no(op, 'cafe request'); continue;
      }
      case 'reports': {
        if (!old && v && who.type === 'player' && v.pid === me) { put({ ...clone(v), status: 'open', date: Date.now() }); continue; }
        no(op, 'report'); continue;
      }
      case 'subReq': {
        if (!old && v && who.type === 'host' && v.hostId === me) {
          const PL = [[1, 0], [6, 5], [12, 10]], pl = PL[v.plan] ? v.plan : 0, [m, d] = PL[pl];
          if (S.subReq.some(r => r.hostId === me && r.status === 'pending')) { no(op, 'pending exists'); continue; }
          const ref = String(v.ref || '').slice(0, 30), rc = typeof v.receipt === 'string' && /^data:image\/(jpeg|png|webp);base64,/.test(v.receipt) && v.receipt.length < 600000 ? v.receipt : '';
          const price = +((S.settings || {}).price) || 299000;
          const pay = (S.settings || {}).pay || {}, to = { card4: String(pay.card || '').replace(/\D/g, '').slice(-4), name: String(pay.name || '').slice(0, 60), bank: String(pay.bank || '').slice(0, 40) };
          put({ id: v.id, hostId: me, plan: pl, amount: Math.round(price * m * (100 - d) / 100 / 100) * 100, ref, card4: String(v.card4 || '').replace(/\D/g, '').slice(0, 4), paidAt: String(v.paidAt || '').slice(0, 60), receipt: rc, via: 'card', to, status: 'pending', date: Date.now() });
          continue;
        }
        no(op, 'subscription request'); continue;
      }
      default: no(op, 'admin only');
    }
  }
  return { applied, rejected, corrected };
}

module.exports = { normalize, sanitize, apply, list, account, keyOf, ARR };
