"""Cafe pick at host signup, player memberships (4 hosts + 1 cafe), cafe approval,
admin XP / medal / host points and admin opening other panels.
Run:  MIN_GAME_MINUTES=0 ADMIN_PASSWORD=TestAdmin-123 DATA_DIR=/tmp/wsdata PORT=3100 node server/server.js
"""
import json, random, re, sys
from playwright.sync_api import sync_playwright
U = 'http://localhost:3100/'
P = []
def chk(c, m):
    print(('  ok  ' if c else 'FAIL  ') + m)
    if not c: P.append(m)
def st(pg): return pg.evaluate("fetch('/api/state',{credentials:'same-origin'}).then(r=>r.json())")
def post(pg, path, body): return pg.evaluate("([p,b])=>fetch(p,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)}).then(async r=>({s:r.status,j:await r.json()}))", [path, body])
R = random.randint(1000, 8999)
ph = lambda a, i: f'09{a}{R:04d}{i:03d}'
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome')
    errs = []
    def ctx(w=1280):
        c = b.new_context(viewport={'width': w, 'height': 900}); pg = c.new_page(); pg.set_default_timeout(8000)
        pg.on('pageerror', lambda e: errs.append(str(e))); return pg
    w = lambda pg, ms=600: pg.wait_for_timeout(ms)
    cname = f'کافه نمونه {R}'
    cf = ctx(); cf.goto(U + '#signup'); w(cf, 900); cf.click('[data-role=c]'); w(cf, 200)
    cf.fill('#c1', 'حسن کافه‌دار'); cf.fill('#c2', cname); cf.fill('#c3', 'تهران'); cf.fill('#c4', 'خیابان انقلاب پلاک ۲'); cf.fill('#c5', ph(13, 1)); cf.fill('#c6', 'pass1234'); cf.fill('#c7', 'pass1234')
    cf.click('#fc button'); w(cf, 1200)
    s = st(cf); cafe = next(x for x in s['state']['cafes'] if x['id'] == s['session']['id'])
    chk(cafe.get('approved') is False, 'new cafe is pending')
    cf.goto(U + '#cafe'); w(cf, 700); chk('تأیید' in cf.inner_text('#app'), 'cafe panel shows pending notice')

    def host_signup(name, phone, cafe_text, pick=False):
        hp = ctx(); hp.goto(U + '#signup'); w(hp, 900); hp.click('[data-role=h]'); w(hp, 200)
        hp.fill('#g1', name); hp.fill('#g2', phone); hp.fill('#g3', 'تهران'); hp.fill('#g6', 'pass1234'); hp.fill('#g7', 'pass1234')
        hp.click('#g4'); hp.type('#g4', cafe_text, delay=20); w(hp, 400)
        sug = hp.locator('#g4s .pkit').count()
        if pick and sug: hp.locator('#g4s .pkit').first.dispatch_event('mousedown'); w(hp, 200)
        hp.click('#fh button:not(.pkit)'); w(hp, 1300)
        return hp, sug
    # pending cafe is not offered
    h0, sug = host_signup('نیما پیش‌تأیید', ph(12, 100), f'نمونه {R}')
    chk(sug == 0, 'pending cafe not offered at host signup')
    s = st(h0); me = next(x for x in s['state']['hosts'] if x['id'] == s['session']['id'])
    chk(not me.get('cafeId'), 'host not linked to pending cafe')
    # code of pending cafe refused by server
    r = post(h0, '/api/signup', {'role': 'h', 'name': 'تست کد', 'phone': ph(12, 101), 'city': 'تهران', 'cafe': cafe['uid'], 'password': 'pass1234'})
    chk(r['s'] == 400, 'pending cafe code refused by server')

    ad = ctx(); ad.goto(U + '#admin'); w(ad, 900); ad.fill('#apw', 'TestAdmin-123'); ad.click('#adf button'); w(ad, 1200)
    ad.goto(U + '#admin-cafes'); w(ad, 700); ad.click(f'[data-cok="{cafe["id"]}"]'); w(ad, 1200)
    cafe = next(x for x in st(ad)['state']['cafes'] if x['id'] == cafe['id']); chk(cafe.get('approved') is True, 'admin approved cafe')

    hosts = []
    h1, sug = host_signup('امیر اول', ph(12, 1), f'نمونه {R}', pick=True)
    chk(sug >= 1, 'approved cafe offered by name')
    s = st(h1); hh = next(x for x in s['state']['hosts'] if x['id'] == s['session']['id']); hosts.append(hh)
    chk(hh.get('cafeId') == cafe['id'] and hh.get('cafe') == cname, 'host linked by picking the name')
    h2, _ = host_signup('بهرام دوم', ph(12, 2), cafe['uid'])
    s = st(h2); hh = next(x for x in s['state']['hosts'] if x['id'] == s['session']['id']); hosts.append(hh)
    chk(hh.get('cafeId') == cafe['id'], 'host linked by typing the Winc code')
    for i in range(3, 6):
        hx, _ = host_signup(f'گرداننده شماره {i}', ph(12, i), 'شخصی تست ' + str(i))
        s = st(hx); hosts.append(next(x for x in s['state']['hosts'] if x['id'] == s['session']['id'])); hx.context.close()
    chk(len({h['id'] for h in hosts}) == 5, 'five hosts created (same cafe name allowed)')

    # ---------- player memberships ----------
    pl = ctx(); pl.goto(U + '#signup'); w(pl, 900); pl.click('[data-role=p]'); w(pl, 200)
    pl.fill('#u1', 'سارا عضو'); pl.fill('#u2', ph(14, 1)); pl.fill('#u3', 'تهران'); pl.fill('#u4', 'pass1234'); pl.fill('#u5', 'pass1234'); pl.click('#fu button'); w(pl, 1300)
    pid = st(pl)['session']['id']
    pl.goto(U + '#me-settings'); w(pl, 900)
    for h in hosts[:5]:
        if not pl.locator('#mh').count(): break
        pl.fill('#mh', ''); pl.click('#mh'); pl.type('#mh', h['uid'], delay=10); w(pl, 300)
        if pl.locator('#mhs .pkit').count(): pl.locator('#mhs .pkit').first.dispatch_event('mousedown')
        w(pl, 900)
    pl.fill('#myc', '') if pl.locator('#myc').count() else None
    if pl.locator('#myc').count():
        pl.click('#myc'); pl.type('#myc', cafe['uid'], delay=10); w(pl, 300)
        if pl.locator('#mycs .pkit').count(): pl.locator('#mycs .pkit').first.dispatch_event('mousedown')
    w(pl, 1500)
    me = next(x for x in st(pl)['state']['players'] if x['id'] == pid)
    chk(len(me.get('myHosts') or []) == 4, f"player follows 4 hosts (got {len(me.get('myHosts') or [])})")
    chk(me.get('myCafe') == cafe['id'], 'player joined cafe by code')
    chk(pl.locator('[data-rmh]').count() == 4 and pl.locator('#mh').count() == 0, '4 chips and no more host picker')
    # forged: 6 hosts and a fake cafe
    forged = dict(me); forged['myHosts'] = [h['id'] for h in hosts] + ['Hfake']; forged['myCafe'] = 'Cnope'
    r = post(pl, '/api/sync', {'ops': [{'c': 'players', 'k': pid, 'v': forged}]})
    me = next(x for x in st(pl)['state']['players'] if x['id'] == pid)
    chk(len(me['myHosts']) == 4 and 'Hfake' not in me['myHosts'] and me['myCafe'] == cafe['id'], 'server trims forged memberships')
    # host sees the player in «بازیکنان من»
    h3 = ctx(); h3.goto(U + '#login'); w(h3, 800); h3.click('[data-role=h]'); h3.fill('#lph', ph(12, 1)) if h3.locator('#lph').count() else None
    h3.context.close()
    chk(post(pl, '/api/as', {'type': 'host', 'id': hosts[0]['id']})['s'] == 403, 'player cannot open other panels')

    # ---------- admin gives XP, medal, host points ----------
    ad.goto(U + '#admin-players'); w(ad, 800)
    ad.click(f'[data-pxp="{pid}"]'); w(ad, 300); ad.fill('#xp1', '500'); ad.fill('#xp2', 'جایزه'); ad.click('#xpf button'); w(ad, 1200)
    ad.goto(U + '#admin-players'); w(ad, 800)
    ad.click(f'[data-pmd="{pid}"]'); w(ad, 300); ad.select_option('#pm1', 'best'); ad.click('#pmf button'); w(ad, 1200)
    aw = [a for a in st(ad)['state']['awards'] if a.get('pid') == pid]
    chk(any(a.get('key') == 'xp' and a.get('xp') == 500 for a in aw), 'admin XP award saved')
    chk(any(a.get('key') == 'best' for a in aw), 'admin medal saved')
    pv = ctx(); pv.goto(U + '#u/' + pid); w(pv, 1000); t = pv.inner_text('#app')
    chk('۵۷۰' in t or '570' in t, 'public profile shows 500 + 70 XP')
    pv.context.close()
    ad.goto(U + '#admin-hosts'); w(ad, 800)
    ad.click(f'[data-hlk="{hosts[0]["id"]}"]'); w(ad, 300); ad.fill('#hl1', '3'); ad.click('#hlf button'); w(ad, 1200)
    hh = next(x for x in st(ad)['state']['hosts'] if x['id'] == hosts[0]['id']); chk(hh.get('likes') == 3, 'admin gave host 3 points')
    # ---------- admin opens other panels ----------
    for t_, id_, home in [('player', pid, '#me'), ('host', hosts[0]['id'], '#host'), ('cafe', cafe['id'], '#cafe')]:
        page = {'player': '#admin-players', 'host': '#admin-hosts', 'cafe': '#admin-cafes'}[t_]
        ad.goto(U + page); w(ad, 800)
        ad.click(f'[data-as="{t_}:{id_}"]'); w(ad, 1500)
        s = st(ad)
        chk(s['session'] and s['session']['type'] == t_ and s['session'].get('asAdmin'), f'admin inside {t_} panel')
        chk(home in ad.url and ad.locator('#asback').count() == 1, f'{t_} panel with return bar')
        if t_ == 'player':
            ad.goto(U + '#me-settings'); w(ad, 800); ad.fill('#p1', 'سارا ویرایش‌شده'); ad.click('#psf button[type=submit], #psf .btn.p'); w(ad, 1400)
            me = next(x for x in st(ad)['state']['players'] if x['id'] == pid); chk(me['name'] == 'سارا ویرایش‌شده', 'admin edited player inside panel')
        ad.click('#asback'); w(ad, 1500)
        s = st(ad); chk(s['session'] and s['session']['type'] == 'admin', f'back to admin from {t_}')
    print('PROBLEMS', P); print('PAGE ERRORS', errs[:5])
    b.close()
