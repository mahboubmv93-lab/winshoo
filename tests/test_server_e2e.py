"""
End-to-end test of the real server: several people at once, each in their own browser.
Run:  MIN_GAME_MINUTES=0 ADMIN_PASSWORD=TestAdmin-123 DATA_DIR=/tmp/wsdata PORT=3100 node server/server.js
      python3 tests/test_server_e2e.py http://localhost:3100
"""
import json, re, sys, urllib.request
from playwright.sync_api import sync_playwright

U = (sys.argv[1] if len(sys.argv) > 1 else 'http://localhost:3100').rstrip('/') + '/'
ADMIN = 'TestAdmin-123'
FA = str.maketrans('۰۱۲۳۴۵۶۷۸۹٬,', '0123456789  ')
problems = []
def chk(c, msg):
    print(('  ok  ' if c else '  FAIL ') + msg)
    if not c: problems.append(msg)

def api_state(page):
    return page.evaluate("fetch('/api/state',{credentials:'same-origin'}).then(r=>r.json())")

with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome')
    errs = []
    def ctx(w=1280, h=900):
        c = b.new_context(viewport={'width': w, 'height': h}); pg = c.new_page(); pg.set_default_timeout(8000)
        pg.on('pageerror', lambda e: errs.append(str(e)))
        return pg
    def wait(pg, ms=500): pg.wait_for_timeout(ms)

    # ---------- players sign up ----------
    names = ['علی رضایی', 'مریم احمدی', 'سارا کریمی', 'رضا محمدی']
    players = []
    for i, n in enumerate(names):
        pg = ctx(); pg.goto(U + '#signup'); wait(pg, 900)
        pg.click('[data-role=p]'); wait(pg, 200)
        pg.fill('#u1', n); pg.fill('#u2', f'0912555000{i}'); pg.fill('#u3', 'تهران'); pg.fill('#u4', 'pass1234'); pg.fill('#u5', 'pass1234')
        pg.click('#fu button'); wait(pg, 1200)
        st = api_state(pg)
        chk(st['session'] and st['session']['type'] == 'player', f'player {i} signed up and logged in')
        pid = st['session']['id']; chk(re.fullmatch(r'Win\d{10}', pid) is not None, f'player id format {pid}')
        chk('#me' in pg.url, 'player lands in own panel')
        players.append((pg, pid))
    # duplicate phone rejected
    pg = ctx(); pg.goto(U + '#signup'); wait(pg, 900); pg.click('[data-role=p]'); wait(pg, 200)
    pg.fill('#u1', 'تست تکراری'); pg.fill('#u2', '09125550000'); pg.fill('#u3', 'تهران'); pg.fill('#u4', 'pass1234'); pg.fill('#u5', 'pass1234')
    pg.click('#fu button'); wait(pg, 800)
    chk('قبلاً' in pg.inner_text('#uerr'), 'duplicate phone rejected by server')
    pg.context.close()

    # ---------- privacy: other users' phones and passwords never sent ----------
    st = api_state(players[0][0])
    other = next(x for x in st['state']['players'] if x['id'] == players[1][1])
    chk('phone' not in other and 'pw' not in other, 'other player phone/password hidden')
    mine = next(x for x in st['state']['players'] if x['id'] == players[0][1])
    chk('phone' in mine and 'pw' not in mine, 'own phone visible, password hash hidden')

    # ---------- cafe signs up ----------
    cf = ctx(); cf.goto(U + '#signup'); wait(cf, 900); cf.click('[data-role=c]'); wait(cf, 200)
    cf.fill('#c1', 'حسن کافه‌دار'); cf.fill('#c2', 'کافه تست'); cf.fill('#c3', 'تهران'); cf.fill('#c4', 'خیابان ولیعصر پلاک ۱۰'); cf.fill('#c5', '09135550000'); cf.fill('#c6', 'pass1234'); cf.fill('#c7', 'pass1234')
    cf.click('#fc button'); wait(cf, 1200)
    cst = api_state(cf); chk(cst['session'] and cst['session']['type'] == 'cafe', 'cafe signed up')
    cafe = next(x for x in cst['state']['cafes'] if x['id'] == cst['session']['id'])
    chk(re.fullmatch(r'Winc\d{6}', cafe['uid']) is not None, f"cafe id {cafe['uid']}")

    chk(cafe.get('approved') is False, 'new cafe waits for admin approval')
    # ---------- admin approves the cafe ----------
    a0 = ctx(); a0.goto(U + '#admin'); wait(a0, 900); a0.fill('#apw', 'TestAdmin-123'); a0.click('#adf button'); wait(a0, 1200)
    a0.goto(U + '#admin-cafes'); wait(a0, 800)
    a0.click(f'[data-cok="{cafe["id"]}"]'); wait(a0, 1200)
    cafe = next(x for x in api_state(cf)['state']['cafes'] if x['id'] == cafe['id'])
    chk(cafe.get('approved') is True, 'admin approved the cafe')
    a0.context.close()

    # ---------- host signs up and links the cafe ----------
    hp = ctx(); hp.goto(U + '#signup'); wait(hp, 900); hp.click('[data-role=h]'); wait(hp, 200)
    hp.fill('#g1', 'امیر گرداننده'); hp.fill('#g2', '09125559999'); hp.fill('#g3', 'تهران'); hp.fill('#g6', 'pass1234'); hp.fill('#g7', 'pass1234')
    hp.click('#fh button'); wait(hp, 1200)
    hst = api_state(hp); chk(hst['session'] and hst['session']['type'] == 'host', 'host signed up')
    hid = hst['session']['id']; host = next(x for x in hst['state']['hosts'] if x['id'] == hid)
    chk(re.fullmatch(r'Wing\d{6}', host['uid']) is not None, f"host id {host['uid']}")
    hp.goto(U + '#host-settings'); wait(hp, 600); hp.fill('#hcid', cafe['uid']); hp.click('#hcf button.btn.p'); wait(hp, 1200)
    hst = api_state(hp); host = next(x for x in hst['state']['hosts'] if x['id'] == hid)
    chk(not host.get('cafeId'), 'host request waits for the cafe')
    cf.goto(U + '#cafe'); wait(cf, 900); cf.locator('[data-cra]').first.click(); wait(cf, 1300)
    hst = api_state(hp); host = next(x for x in hst['state']['hosts'] if x['id'] == hid)
    chk(host.get('cafeId') == cafe['id'], 'host linked to cafe on server')

    # host cannot give itself a subscription (protected field)
    hp.evaluate("(()=>{const B=window.__WSB,S=B.S;const h=S.hosts.find(x=>x.id===S.session.id);h.subEnd=Date.now()+365*864e5;h.likes=999;B.save()})()"); wait(hp, 1500)
    hst = api_state(hp); host = next(x for x in hst['state']['hosts'] if x['id'] == hid)
    chk(host['subEnd'] < 1e13 and host['subEnd'] < __import__('time').time() * 1000 + 864e5 and host.get('likes', 0) == 0, 'host cannot change own subscription/likes')

    # player cannot edit another player
    pa = players[0][0]
    pa.evaluate(f"(()=>{{const B=window.__WSB,S=B.S;const p=S.players.find(x=>x.id==='{players[1][1]}');p.name='هک شده';B.save()}})()"); wait(pa, 1500)
    st = api_state(players[1][0]); chk(next(x for x in st['state']['players'] if x['id'] == players[1][1])['name'] == names[1], 'player cannot edit another player')

    # ---------- host runs a game ----------
    hp.goto(U + '#host'); wait(hp, 800)
    hp.click('[data-q=bazpors]'); hp.click('#qs'); wait(hp, 400); hp.click('[data-n="10"]'); wait(hp, 300)
    for i, (_, pid) in enumerate(players): hp.fill(f'[data-r="{i}"]', pid)
    hp.click('#nx'); wait(hp, 600)
    chk(hp.locator('[data-mk]').count() == 10, '10 masks shown')
    wait(hp, 1500)
    # other host sees players busy: player view shows live game
    st = api_state(players[0][0]); chk(hid in st['state']['live'], 'player sees the live game')
    lv = st['state']['live'][hid]; chk(all('role' not in d for d in lv['dealt']), 'roles of a live game are hidden from players')
    for i in range(10):
        hp.locator('[data-mk]').first.click(); wait(hp, 250); hp.click('#mcl'); wait(hp, 150)
    hp.click('#nx'); wait(hp, 500)
    hp.evaluate("window.__WSB.W.startedAt-=31*60000"); wait(hp, 300)
    hp.click('#nx'); wait(hp, 600)
    hp.click('[data-win=city]'); hp.click('[data-pk=best]');hp.click('[data-pv="best:0"]'); wait(hp, 200)
    hp.locator('[data-om=analyst]').click(); wait(hp, 200); hp.click('[data-pv="opl:1"]'); wait(hp, 200)
    hp.click('#fin'); wait(hp, 2000)
    hst = api_state(hp)
    games = [g for g in hst['state']['games'] if g['hostId'] == hid]
    chk(len(games) == 1, 'game stored on server')
    chk(hid not in hst['state']['live'], 'live game closed')
    g = games[0]
    chk(g.get('cafeId') == cafe['id'], 'game counted for the linked cafe')
    host = next(x for x in hst['state']['hosts'] if x['id'] == hid)
    chk(host.get('freeUsed') == 1, f"free games used = {host.get('freeUsed')}")

    # ---------- other people see it right away ----------
    p0 = g['players'][0]['pid']; p1 = g['players'][1]['pid']
    chk(g['medals'].get(p0) == ['best'] and g['medals'].get(p1) == ['analyst'], 'medals stored')
    viewer = ctx(); viewer.goto(U + '#u/' + p0); wait(viewer, 1200)
    tiles = viewer.locator('.ptiles .pt b').all_inner_texts()
    won = g['players'][0]['team'] == 'city'
    exp = (150 if won else 30) + 70
    xp = int(re.sub(r'\D', '', tiles[3].translate(FA)) or 0)
    chk(int(re.sub(r'\D', '', tiles[0].translate(FA))) == 1 and xp == exp, f'public page of best player shows 1 game, {exp} XP (got {xp})')
    chk('بهترین بازیکن' in viewer.inner_text('.pub'), 'best medal on public page')
    viewer.goto(U + '#players'); wait(viewer, 800)
    chk(viewer.locator(f'a[href="#u/{p0}"]').count() > 0, 'leaderboard lists the player')
    viewer.goto(U + '#cafes'); wait(viewer, 800)
    chk('کافه تست' in viewer.inner_text('#app'), 'cafe in cafes leaderboard')

    # player panel updates by polling without reload
    pg0 = next(pg for pg, pid in players if pid == p0)
    pg0.goto(U + '#me'); wait(pg0, 9500)
    chk(pg0.locator('[data-rate][data-ok="1"]').count() >= 1, 'player sees rating card (polling)')
    pg0.locator('[data-rate][data-ok="1"]').first.click(); wait(pg0, 1500)
    hst = api_state(hp); host = next(x for x in hst['state']['hosts'] if x['id'] == hid)
    chk(host.get('likes') == 1, f"host got 1 like (got {host.get('likes')})")
    cst = api_state(cf); cafe2 = next(x for x in cst['state']['cafes'] if x['id'] == cafe['id'])
    chk(cafe2.get('likes') == 1, f"cafe got 1 like (got {cafe2.get('likes')})")
    # same rating cannot be used twice
    pg0.evaluate(f"(()=>{{const B=window.__WSB,S=B.S;const h=S.hosts.find(x=>x.id==='{hid}');h.likes=(h.likes||0)+5;B.save()}})()"); wait(pg0, 1500)
    hst = api_state(hp); chk(next(x for x in hst['state']['hosts'] if x['id'] == hid).get('likes') == 1, 'extra likes rejected')

    # cafe invite: answer yes -> player joins the host's cafe
    n_inv = pg0.locator('[data-inv][data-ans="1"]').count()
    if n_inv:
        pg0.locator('[data-inv][data-ans="1"]').first.click(); wait(pg0, 1500)
        hst = api_state(hp); chk(next(x for x in hst['state']['players'] if x['id'] == p0).get('myCafe') == cafe['id'], 'invite accepted: player joined the cafe')
    else: chk(False, 'invite card shown')

    # ---------- admin ----------
    ad = ctx(); ad.goto(U + '#admin'); wait(ad, 900); ad.fill('#apw', 'wrong'); ad.click('#adf button'); wait(ad, 800)
    chk(api_state(ad)['session'] is None, 'wrong admin password refused')
    ad.fill('#apw', ADMIN); ad.click('#adf button'); wait(ad, 1200)
    st = api_state(ad); chk(st['session'] and st['session']['type'] == 'admin', 'admin logged in')
    chk(all('pw' not in x for x in st['state']['players']), 'admin never receives password hashes')
    # host asks for subscription, admin approves
    ad.goto(U + '#admin-settings'); wait(ad, 800); ad.fill('#sc1', '6037991122334455'); ad.fill('#sc2', 'مدیر تست'); ad.click('#stf button.btn.p'); wait(ad, 1200)
    hp.goto(U + '#host-sub'); wait(hp, 1500)
    hp.click('#pay'); wait(hp, 600); hp.fill('#sp1', '55667788'); hp.fill('#sp2', '1234'); hp.click('#spf button.btn.p'); wait(hp, 1500)
    st = api_state(ad); req = [r for r in st['state']['subReq'] if r['hostId'] == hid]
    chk(len(req) == 1 and req[0]['status'] == 'pending', 'subscription request reached admin')
    ad.goto(U + '#admin-subs'); wait(ad, 9500)
    ad.locator(f'[data-sok="{req[0]["id"]}"]').click(); wait(ad, 1500)
    hst = api_state(hp); host = next(x for x in hst['state']['hosts'] if x['id'] == hid)
    import time
    chk(host['subEnd'] > time.time() * 1000 + 20 * 864e5, 'admin approval extended the subscription')
    # admin bans a player -> they are signed out
    ad.goto(U + '#admin-players'); wait(ad, 800)
    ad.locator(f'[data-pban="{players[3][1]}"]').click(); wait(ad, 1500)
    st = api_state(players[3][0]); chk(st['session'] is None, 'banned player signed out')
    # login with password after logout
    p1pg = players[1][0]; p1pg.click('#lo'); wait(p1pg, 1200)
    chk(api_state(p1pg)['session'] is None, 'logout works')
    p1pg.goto(U + '#login'); wait(p1pg, 500); p1pg.click('[data-role=p]'); p1pg.fill('#ph', '09125550001'); p1pg.fill('#pw', 'bad-pass'); p1pg.click('#fi button'); wait(p1pg, 800)
    chk(api_state(p1pg)['session'] is None, 'wrong password refused')
    p1pg.fill('#pw', 'pass1234'); p1pg.click('#fi button'); wait(p1pg, 1200)
    chk((api_state(p1pg)['session'] or {}).get('id') == players[1][1], 'login with phone + password')

    # direct API abuse
    r = hp.evaluate("fetch('/api/sync',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ops:[{c:'settings',v:{price:1}},{c:'games',k:'Gx',v:{id:'Gx',hostId:'%s',players:[],winner:'city'}}]})}).then(r=>r.json())" % hid)
    chk(len(r['rejected']) == 2, f"forged settings/game rejected: {r['rejected']}")
    print('PROBLEMS', problems); print('PAGE ERRORS', errs[:5])
    b.close()
