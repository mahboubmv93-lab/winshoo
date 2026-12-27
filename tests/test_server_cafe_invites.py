"""Cafe membership invite after each game, back step before the first mask, cafe members for every host,
and consistent country / cafe ranks.
Run:  MIN_GAME_MINUTES=0 ADMIN_PASSWORD=TestAdmin-123 DATA_DIR=/tmp/wsdata PORT=3100 node server/server.js
"""
import random
from playwright.sync_api import sync_playwright
U = 'http://localhost:3100/'
P = []
def chk(c, m):
    print(('  ok  ' if c else 'FAIL  ') + m)
    if not c: P.append(m)
def st(pg): return pg.evaluate("fetch('/api/state',{credentials:'same-origin'}).then(r=>r.json())")
R = random.randint(1000, 8999)
ph = lambda a, i: f'09{a}{R:04d}{i:03d}'
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome')
    errs = []
    def ctx(w=1280):
        c = b.new_context(viewport={'width': w, 'height': 900}); pg = c.new_page(); pg.set_default_timeout(8000)
        pg.on('pageerror', lambda e: errs.append(str(e))); return pg
    w = lambda pg, ms=600: pg.wait_for_timeout(ms)
    def cafe_signup(name, i):
        cf = ctx(); cf.goto(U + '#signup'); w(cf, 900); cf.click('[data-role=c]'); w(cf, 200)
        for k, v in [('#c1', 'حسن کافه‌دار'), ('#c2', name), ('#c3', 'تهران'), ('#c4', 'خیابان یک'), ('#c5', ph(13, i)), ('#c6', 'pass1234'), ('#c7', 'pass1234')]: cf.fill(k, v)
        cf.click('#fc button'); w(cf, 1200)
        return cf, st(cf)['session']['id']
    def host_signup(name, i):
        hp = ctx(); hp.goto(U + '#signup'); w(hp, 900); hp.click('[data-role=h]'); w(hp, 200)
        for k, v in [('#g1', name), ('#g2', ph(12, i)), ('#g3', 'تهران'), ('#g6', 'pass1234'), ('#g7', 'pass1234')]: hp.fill(k, v)
        hp.click('#fh button.btn.p'); w(hp, 1300); return hp, st(hp)['session']['id']
    def player_signup(name, i):
        pl = ctx(390); pl.goto(U + '#signup'); w(pl, 900); pl.click('[data-role=p]'); w(pl, 200)
        for k, v in [('#u1', name), ('#u2', ph(14, i)), ('#u3', 'تهران'), ('#u4', 'pass1234'), ('#u5', 'pass1234')]: pl.fill(k, v)
        pl.click('#fu button'); w(pl, 1300); return pl, st(pl)['session']['id']
    def link(hp, cf, uid):
        hp.goto(U + '#host-settings'); w(hp, 800); hp.fill('#hcid', uid); hp.click('#hcf button.btn.p'); w(hp, 1200)
        cf.goto(U + '#cafe'); w(cf, 300); cf.reload(); w(cf, 1200); cf.locator('[data-cra]').first.click(); w(cf, 1500)
        hp.reload(); w(hp, 1200)
    def run_game(hp, pids, back=False):
        hp.goto(U + '#host'); w(hp, 300); hp.reload(); w(hp, 1300)
        hp.click('[data-q=bazpors]'); hp.click('#qs'); w(hp, 400); hp.click('[data-n="10"]'); w(hp, 300)
        for i, pid in enumerate(pids): hp.fill(f'[data-r="{i}"]', pid)
        hp.click('#nx'); w(hp, 900)
        if not hp.locator('[data-mk]').count():
            hp.screenshot(path='/tmp/lt/nomask.png'); print('NO MASKS', hp.inner_text('#app')[:300], hp.inner_text('#layer')[:300])
        if back:
            chk(hp.locator('#bk').count() == 1, 'back button shown before first mask')
            hp.click('#bk'); w(hp, 900)
            chk(hp.locator('[data-r="0"]').count() == 1, 'back to players step')
            hid = st(hp)['session']['id']
            chk(hid not in st(hp)['state']['live'], 'going back frees the players (no live game)')
            hp.fill(f'[data-r="{len(pids)-1}"]', ''); w(hp, 200)   # remove last player
            hp.click('#nx'); w(hp, 900)
        hp.locator('[data-mk]').first.click(); w(hp, 250); hp.click('#mcl'); w(hp, 200)
        chk(hp.locator('#bk').count() == 0, 'no back button after the first mask')
        for _ in range(9): hp.locator('[data-mk]').first.click(); w(hp, 200); hp.click('#mcl'); w(hp, 150)
        hp.click('#nx'); w(hp, 500)
        hp.evaluate("window.__WSB.W.startedAt-=31*60000"); w(hp, 300)
        hp.click('[data-t5=pl]') if hp.locator('[data-t5=pl]').count() else None; w(hp, 300)
        if back: chk(hp.locator('[data-out]').count() == 0, 'no "left the game" buttons after 30 minutes')
        hp.click('#nx'); w(hp, 600)
        hp.click('[data-win=city]'); hp.click('#fin'); w(hp, 2000)

    cname = f'کافه دعوت {R}'
    cf, cid = cafe_signup(cname, 1)
    cf2, cid2 = cafe_signup(f'کافه دوم {R}', 2)
    ad = ctx(); ad.goto(U + '#admin'); w(ad, 900); ad.fill('#apw', 'TestAdmin-123'); ad.click('#adf button'); w(ad, 1200)
    for c in (cid, cid2): ad.goto(U + '#admin-cafes'); w(ad, 700); ad.click(f'[data-cok="{c}"]'); w(ad, 1000)
    S = st(ad)['state']; uid = next(c['uid'] for c in S['cafes'] if c['id'] == cid); uid2 = next(c['uid'] for c in S['cafes'] if c['id'] == cid2)
    h1, hid1 = host_signup('امیر یکم', 1); link(h1, cf, uid)
    h2, hid2 = host_signup('بهرام دوم', 2); link(h2, cf, uid)
    h3, hid3 = host_signup('کاوه سوم', 3); link(h3, cf2, uid2)
    chk(all(next(h for h in st(ad)['state']['hosts'] if h['id'] == x).get('cafeId') == c for x, c in [(hid1, cid), (hid2, cid), (hid3, cid2)]), 'three hosts linked to their cafes')
    pls = [player_signup(n, i) for i, n in enumerate(['سارا اول', 'نیما دوم', 'لیلا سوم'], 1)]
    pids = [x[1] for x in pls]

    # game 1 at cafe 1 (with back step) -> invites
    run_game(h1, pids, back=True)
    g1 = [g for g in st(h1)['state']['games'] if g['hostId'] == hid1]
    chk(len(g1) == 1 and len([x for x in g1[0]['players'] if x.get('pid')]) == 2, 'game saved with the edited player list (2 registered)')
    pl0, pl1 = pls[0][0], pls[1][0]
    inv0 = [v for v in st(pl0)['state']['invites'] if v['status'] == 'pending']
    chk(len(inv0) == 1 and inv0[0].get('cafeId') == cid, 'player 1 got a membership invite for cafe 1')
    pl0.goto(U + '#me'); w(pl0, 300); pl0.reload(); w(pl0, 1300)
    chk('آیا می‌خواهید عضو این کافه شوید' in pl0.inner_text('#app'), 'invite card shown in player panel')
    pl0.locator('[data-inv][data-ans="1"]').first.click(); w(pl0, 1500)
    me0 = next(x for x in st(pl0)['state']['players'] if x['id'] == pids[0])
    chk(me0.get('myCafe') == cid, 'player joined cafe 1 after yes')
    # player 2 says no
    pl1.goto(U + '#me'); w(pl1, 300); pl1.reload(); w(pl1, 1300); pl1.locator('[data-inv][data-ans="0"]').first.click(); w(pl1, 1200)
    # every host of the cafe sees the member
    h2.goto(U + '#host-players'); w(h2, 300); h2.reload(); w(h2, 1300)
    chk('سارا اول' in h2.inner_text('#app'), 'second host of the cafe lists the new member')
    # game 2 at cafe 1 -> no invite for the member, a new one for player 2 (declined before)
    run_game(h2, pids[:2])
    chk(not [v for v in st(pl0)['state']['invites'] if v['status'] == 'pending'], 'member of the cafe gets no new invite')
    chk(len([v for v in st(pl1)['state']['invites'] if v['status'] == 'pending' and v.get('cafeId') == cid]) == 1, 'non-member asked again after the next game')
    # game 3 at cafe 2 -> member of cafe 1 is invited, accepts and moves
    run_game(h3, pids[:1])
    inv = [v for v in st(pl0)['state']['invites'] if v['status'] == 'pending']
    chk(len(inv) == 1 and inv[0].get('cafeId') == cid2, 'invite for the other cafe')
    pl0.reload(); w(pl0, 1300); chk('منتقل می‌شوید' in pl0.inner_text('#app'), 'invite says the player will move')
    pl0.locator('[data-inv][data-ans="1"]').first.click(); w(pl0, 1500)
    chk(next(x for x in st(pl0)['state']['players'] if x['id'] == pids[0]).get('myCafe') == cid2, 'player moved to cafe 2')

    # ranks: cafe rank never above the country rank, pages differ
    r = pl0.evaluate("(()=>{const B=window.__WSB;return B.S.players.map(p=>{const D=pData(p.id);return [D.nat,D.cafeRank,D.home]})})()") if pl0.evaluate("typeof pData") == 'function' else None
    if r is None:
        r = pl0.evaluate("(()=>{const S=window.__WSB.S;return null})()")
    pl0.goto(U + '#me-rank'); w(pl0, 900); t1 = pl0.inner_text('#app')
    pl0.goto(U + '#me-rank-cafe'); w(pl0, 900); t2 = pl0.inner_text('#app')
    chk('رتبه‌بندی کشور' in t1 and t1 != t2 and 'XP کل؛ همان ترتیبی' in t2, 'country and cafe ranking pages are different')
    chk(pl0.locator('.side a.on[href="#me-rank"]').count() == 1, 'rank tab stays highlighted on cafe ranking')
    print('ranks', r)
    if r: chk(all((c or 0) <= (n or 0) for n, c, _ in r if c), 'cafe rank never higher than country rank')
    chk(not errs, 'no page errors ' + str(errs[:2]))
print('PROBLEMS', P)
