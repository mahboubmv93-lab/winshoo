"""Host XP/level, «بازی در جریان» menu item, and «ثبت اسامی بعد از پخش نقش».
Run:  MIN_GAME_MINUTES=0 ADMIN_PASSWORD=TestAdmin-123 DATA_DIR=/tmp/wsdataX PORT=3100 node server/server.js
Screenshots go to /tmp/t/hx_*.png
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
    def ctx(w=1280, mob=False):
        o = {'viewport': {'width': w, 'height': 900 if not mob else 800}}
        if mob: o.update(is_mobile=True, has_touch=True)
        c = b.new_context(**o); pg = c.new_page(); pg.set_default_timeout(8000)
        pg.on('pageerror', lambda e: errs.append(str(e))); return pg
    w = lambda pg, ms=600: pg.wait_for_timeout(ms)
    pl = ctx(); pl.goto(U + '#signup'); w(pl, 900); pl.click('[data-role=p]'); w(pl, 200)
    pl.fill('#u1', 'نیما رستمی'); pl.fill('#u2', f'0912555{R}1'); pl.fill('#u3', 'تهران'); pl.fill('#u4', 'pass1234'); pl.fill('#u5', 'pass1234'); pl.click('#fu button'); w(pl, 1200)
    pid = st(pl)['session']['id']
    hp = ctx(); hp.goto(U + '#signup'); w(hp, 900); hp.click('[data-role=h]'); w(hp, 200)
    hp.fill('#g1', 'سارا کریمی'); hp.fill('#g2', f'0912666{R}1'); hp.fill('#g3', 'تهران'); hp.fill('#g6', 'pass1234'); hp.fill('#g7', 'pass1234'); hp.click('#fh button:not(.pkit)'); w(hp, 1500)
    hid = st(hp)['session']['id']
    # menu: no live game
    hp.goto(U + '#host-live'); w(hp, 700)
    chk('بازی در جریانی ندارید' in hp.inner_text('#app'), 'menu item shows "no live game"')
    chk(hp.locator('.side a[href="#host-live"]').count() == 1, 'sidebar has «بازی در جریان»')
    # wizard with names later
    hp.goto(U + '#host'); w(hp, 800); hp.click('[data-q=bazpors]'); hp.click('#qs'); w(hp, 500); hp.click('[data-n="10"]'); w(hp, 300)
    chk(hp.locator('[data-nm]').count() == 2, 'step 2 offers names now / later')
    hp.click('[data-nm=later]'); w(hp, 300)
    chk(hp.locator('[data-r]').count() == 0, 'no name rows when "later" is chosen')
    hp.screenshot(path='/tmp/t/hx_step2_laptop.png', full_page=True)
    hp.click('#nx'); w(hp, 1500)
    chk(st(hp)['state']['live'].get(hid) is not None, 'game started on server')
    # deal all masks
    for _ in range(10):
        m = hp.locator('[data-mk]')
        if m.count() == 0: break
        m.first.click(); w(hp, 250)
        c = hp.locator('#mcl')
        if c.count(): c.first.click(); w(hp, 200)
    w(hp, 400)
    W = hp.evaluate("(()=>{const W=window.__WSB.W;return {step:W.step,n:W.dealt.length}})()")
    if W['step'] == 4 and hp.locator('#nx').count(): hp.click('#nx'); w(hp, 500)
    W = hp.evaluate("(()=>{const W=window.__WSB.W;return {step:W.step,n:W.dealt.length}})()")
    chk(W['step'] == 5, f'all masks dealt, game flow reached {W}')
    if W['step'] != 5:
        hp.evaluate("(()=>{const B=window.__WSB;B.W.step=5;B.render()})()"); w(hp, 400)
    # live item now shows the game
    hp.goto(U + '#host-live'); w(hp, 900)
    chk(hp.locator('.side a[href="#host-live"] .ldot').count() == 1, 'green dot on «بازی در جریان»')
    chk('جریان بازی' in hp.inner_text('#app'), '«بازی در جریان» opens the running game')
    hp.click('[data-t5=pl]'); w(hp, 400)
    chk(hp.locator('[data-an]').count() == 10, 'players tab has a name/ID box in front of every role')
    hp.fill('[data-an="0"]', pid); hp.locator('[data-an="0"]').dispatch_event('change'); w(hp, 600)
    hp.fill('[data-an="1"]', 'مهمان یک'); hp.locator('[data-an="1"]').dispatch_event('change'); w(hp, 600)
    hp.fill('[data-an="2"]', pid); hp.locator('[data-an="2"]').dispatch_event('change'); w(hp, 600)
    d = hp.evaluate("window.__WSB.W.dealt.map(x=>({pid:x.pid,name:x.name}))")
    chk(d[0]['pid'] == pid, 'player ID assigned to role 1')
    chk(d[1]['name'] == 'مهمان یک' and not d[1]['pid'], 'guest name saved for role 2')
    chk(not d[2]['pid'], 'same player cannot be assigned twice')
    hp.screenshot(path='/tmp/t/hx_roles_laptop.png', full_page=True)
    chk(hp.locator('[data-pt]').count() == 0 and hp.locator('[data-w]').count() == 0, 'no points / warnings buttons')
    hp.click('[data-out="3"]'); w(hp, 500)
    chk(hp.locator('[data-out="3"].off').count() == 1 and hp.evaluate("!!window.__WSB.W.out[3]"), 'out toggle turns red (player out)')
    hp.click('[data-out="3"]'); w(hp, 500)
    chk(hp.locator('[data-out="3"].off').count() == 0 and hp.evaluate("!window.__WSB.W.out[3]"), 'second tap turns it green again (back in game)')
    w(hp, 1500)
    lv = st(hp)['state']['live'][hid]
    chk(lv['dealt'][0]['pid'] == pid, 'assignment saved to server live game')
    # finish
    hp.evaluate("(()=>{const B=window.__WSB;B.W.startedAt-=31*60000;B.W.step=6;B.render()})()"); w(hp, 500)
    hp.click('[data-win=city]'); w(hp, 300)
    fin = hp.locator('#fin')
    hp.evaluate("window.__T=[];new MutationObserver(()=>document.querySelectorAll('[class*=toast]').forEach(t=>t.textContent&&window.__T.push(t.textContent))).observe(document.body,{subtree:true,childList:true,characterData:true})")
    print('fin buttons', fin.count())
    if fin.count(): fin.click(); w(hp, 2500)
    print('toasts', hp.evaluate("window.__T.join('|')"))
    s = st(hp)['state']
    g = [x for x in s['games'] if x['hostId'] == hid]
    chk(len(g) == 1 and any(x.get('pid') == pid for x in g[0]['players']), 'game saved with the late-assigned player')
    chk(not any(r.get('hostId') == hid for r in (s.get('rates') or [])), 'no rating request created')
    # host XP shown
    hp.goto(U + '#host'); w(hp, 900)
    chk('سطح ۱' in hp.inner_text('#app') and '۱۵۰ XP' in hp.inner_text('#app'), 'dashboard shows level 1 / 150 XP')
    pl.goto(U + '#me'); w(pl, 1200)
    chk(pl.locator('[data-rate]').count() == 0, 'player panel has no rating card')
    v = ctx(); v.goto(U + '#home'); w(v, 1200)
    chk('سطح ۱' in v.inner_text('#app'), 'home best hosts shows level')
    v.goto(U + '#hosts'); w(v, 900)
    chk('سطح' in v.inner_text('#app') and 'امتیاز بازیکنان' not in v.inner_text('#app'), 'hosts leaderboard by level, no rating column')
    v.goto(U + f'#g/{hid}'); w(v, 900)
    chk('امتیاز بازیکنان' not in v.inner_text('#app') and 'سطح' in v.inner_text('#app'), 'public host page shows level')
    # host cannot give itself XP
    hp.evaluate("(()=>{const B=window.__WSB,S=B.S;const h=S.hosts.find(x=>x.id===S.session.id);h.xpBonus=99999;B.save()})()"); w(hp, 1500)
    chk(not next(x for x in st(hp)['state']['hosts'] if x['id'] == hid).get('xpBonus'), 'host cannot set own XP bonus')
    # phone screenshots
    m = ctx(390, True)
    m.goto(U + '#login'); w(m, 800)
    m.evaluate("(()=>{})()")
    print('PAGE ERRORS', errs); print('PROBLEMS', P)
