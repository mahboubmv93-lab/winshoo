"""Shared cafe player list, admin subscription labels and payment details, and offline games.
Run:  MIN_GAME_MINUTES=0 ADMIN_PASSWORD=TestAdmin-123 DATA_DIR=/tmp/wsdataX PORT=3100 node server/server.js
"""
import random
from playwright.sync_api import sync_playwright
U = 'http://localhost:3100/'
P = []
R = random.randint(100, 999)
def chk(c, m):
    print(('  ok  ' if c else 'FAIL  ') + m)
    if not c: P.append(m)
def st(pg): return pg.evaluate("fetch('/api/state').then(r=>r.json())")
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome')
    errs = []
    def ctx(w=1280):
        c = b.new_context(viewport={'width': w, 'height': 900}); pg = c.new_page(); pg.set_default_timeout(10000)
        pg.on('pageerror', lambda e: errs.append(str(e))); return c, pg
    w = lambda pg, ms=600: pg.wait_for_timeout(ms)
    def host(name, ph):
        c, hp = ctx(); hp.goto(U + '#signup'); w(hp, 900); hp.click('[data-role=h]'); w(hp, 200)
        hp.fill('#g1', name); hp.fill('#g2', ph); hp.fill('#g3', 'تهران'); hp.fill('#g6', 'pass1234'); hp.fill('#g7', 'pass1234'); hp.click('#fh button:not(.pkit)'); w(hp, 1500)
        return c, hp
    pc, pl = ctx(); pl.goto(U + '#signup'); w(pl, 900); pl.click('[data-role=p]'); w(pl, 200)
    pl.fill('#u1', 'رضا امینی'); pl.fill('#u2', f'0912444{R}1'); pl.fill('#u3', 'تهران'); pl.fill('#u4', 'pass1234'); pl.fill('#u5', 'pass1234'); pl.click('#fu button'); w(pl, 1200)
    pid = st(pl)['session']['id']
    hc, hp = host('حسین نادری', f'0912333{R}1')
    hid = st(hp)['session']['id']

    # 1. one list for every host of a cafe (checked on the page's own copy, nothing is saved)
    res = hp.evaluate("""(()=>{const B=window.__WSB,S=B.S;const keep=JSON.stringify({h:S.hosts,p:S.players,g:S.games});
      const me=S.hosts.find(x=>x.id===S.session.id);
      S.hosts.push({id:'HX1',cafeId:'C1',active:true,name:'x'},{id:'HX2',cafeId:'C1',active:true,name:'y'});
      S.players.push({id:'Win0000000001',name:'عضو کافه',myCafe:'C1'},{id:'Win0000000002',name:'بازیکن کافه قبلی'},{id:'Win0000000003',name:'عضو کافه دیگر',myCafe:'C2'},{id:'Win0000000004',name:'ثبت‌شده توسط گرداننده‌ی دیگر'});
      S.games.push({id:'GX',hostId:me.id,cafeId:'C0',players:[{pid:'Win0000000002'}]});
      S.hosts.find(x=>x.id==='HX2').rosterBy={C1:['Win0000000004']};
      me.cafeId='C1';
      const a=hostPlayerIds(me),b=hostPlayerIds(S.hosts.find(x=>x.id==='HX1'));
      const o=JSON.parse(keep);S.hosts=o.h;S.players=o.p;S.games=o.g;
      return {a:a.sort(),b:b.sort()}})()""")
    chk(res['a'] == res['b'], f"two hosts of the same cafe see the same list {res}")
    chk('Win0000000001' in res['a'] and 'Win0000000004' in res['a'], 'cafe members and players added by another host of the cafe are listed')
    chk('Win0000000002' not in res['a'] and 'Win0000000003' not in res['a'], 'players from the old cafe and from another cafe are not listed')

    # 2. admin: a new host is on free games, not "expired"
    ac, ad = ctx(); ad.goto(U + '#admin'); w(ad, 800); ad.fill('#apw', 'TestAdmin-123'); ad.click('#adf button'); w(ad, 1500)
    ad.goto(U + '#admin'); w(ad, 1000)
    chk('حسین نادری' not in ad.inner_text('#app'), 'new host is not in the "ending soon / expired" list')
    ad.goto(U + '#admin-hosts'); w(ad, 1000)
    row = ad.locator('tr', has_text='حسین نادری').first.inner_text()
    chk('بازی رایگان' in row and 'منقضی' not in row, f'admin hosts table shows free games {row!r}')

    # 3. admin sees how a subscription was paid
    ad.evaluate("(()=>{const B=window.__WSB,S=B.S;S.settings.pay={card:'6037991234567890',name:'حساب وین‌شو',bank:'ملی'};B.save()})()"); w(ad, 1500)
    hp.evaluate("(()=>{const B=window.__WSB,S=B.S;S.subReq=S.subReq||[];S.subReq.push({id:'R'+Date.now(),hostId:S.session.id,plan:0,amount:1,ref:'123456789',card4:'4321',paidAt:'امروز ساعت ۱۸',receipt:'',date:Date.now(),status:'pending'});B.save()})()"); w(hp, 1500)
    ad.goto(U + '#admin-subs'); w(ad, 1500); ad.reload(); w(ad, 1500)
    t = ad.inner_text('#app')
    chk('روش پرداخت' in t and 'کارت به کارت' in t and '۴۳۲۱' in t and '۷۸۹۰' in t, 'request shows card-to-card, from-card and to-card')
    ad.click('[data-rqd]'); w(ad, 400)
    m = ad.inner_text('#layer')
    chk('جزئیات پرداخت' in m and '۱۲۳۴۵۶۷۸۹' in m and 'ملی' in m, 'details window shows tracking code and bank')
    ad.screenshot(path='/tmp/t/co_admin_subs.png', full_page=True)

    # 4. offline game
    hp.goto(U + '#host'); w(hp, 2500); hp.reload(); w(hp, 2500)   # the second load is controlled by the service worker
    hc.set_offline(True); w(hp, 500)
    hp.reload(); w(hp, 3000)
    chk(hp.locator('#wsoff').count() == 1, 'site opens without internet and shows the offline bar')
    hp.click('[data-q=bazpors]'); hp.click('#qs'); w(hp, 500); hp.click('[data-n="10"]'); w(hp, 200)
    hp.fill('[data-r="0"]', pid); hp.click('#nx'); w(hp, 800)
    chk(hp.evaluate("!!(window.__WSB.W&&window.__WSB.W.offline)"), 'game started in offline mode')
    for _ in range(10):
        mk = hp.locator('[data-mk]')
        if not mk.count(): break
        mk.first.click(); w(hp, 150); hp.click('#mcl'); w(hp, 120)
    if hp.locator('#nx').count(): hp.click('#nx'); w(hp, 400)
    hp.evaluate("(()=>{const B=window.__WSB;B.W.startedAt-=31*60000;B.W.step=6;B.render()})()"); w(hp, 400)
    hp.click('[data-win=city]'); w(hp, 200); hp.click('#fin'); w(hp, 1500)
    hp.reload(); w(hp, 3000)
    chk(hp.evaluate(f"window.__WSB.S.games.some(g=>g.offline&&g.hostId==='{hid}')"), 'offline result survives a page reload on the device')
    hc.set_offline(False); w(hp, 12000)
    s = st(pl)['state']
    g = [x for x in s['games'] if x.get('hostId') == hid]
    chk(len(g) == 1 and g[0].get('offline') and any(x.get('pid') == pid for x in g[0]['players']), f'offline game synced to the server when internet came back {len(g)}')
    chk(hp.locator('#wsoff').count() == 0, 'offline bar gone')
    print('PAGE ERRORS', errs); print('PROBLEMS', P)
