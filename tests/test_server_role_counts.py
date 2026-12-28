"""Admin sets which roles are dealt for each player count (8-15) per scenario; hosts deal with it.
Run:  MIN_GAME_MINUTES=0 ADMIN_PASSWORD=TestAdmin-123 DATA_DIR=/tmp/wsdataX PORT=3100 node server/server.js
"""
import random
from collections import Counter
from playwright.sync_api import sync_playwright
U = 'http://localhost:3100/'
P = []
R = random.randint(1000, 9999)
def chk(c, m):
    print(('  ok  ' if c else 'FAIL  ') + m)
    if not c: P.append(m)
def st(pg): return pg.evaluate("fetch('/api/state').then(r=>r.json())")
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome')
    errs = []
    def ctx(w=1280):
        c = b.new_context(viewport={'width': w, 'height': 900}); pg = c.new_page(); pg.set_default_timeout(8000)
        pg.on('pageerror', lambda e: errs.append(str(e))); return pg
    w = lambda pg, ms=600: pg.wait_for_timeout(ms)
    a = ctx(); a.goto(U + '#admin'); w(a, 900); a.fill('#apw', 'TestAdmin-123'); a.click('#adf button'); w(a, 1500)
    a.goto(U + '#admin-scen'); w(a, 900)
    sc = st(a)['state']['scen']; si = next(i for i, s in enumerate(sc) if s['id'] == 'bazpors')
    chk(a.locator(f'[data-cmp^="{si}:"]').count() == 8, 'bazpors shows player counts 8 to 15')
    # 10 players: built-in default is shown
    a.click(f'[data-cmp="{si}:10"]'); w(a, 400)
    names = a.evaluate("[...document.querySelectorAll('.cmpr')].map(r=>[r.querySelector('.sp b').textContent,r.querySelector('.cmpn').textContent])")
    on = {n: c for n, c in names if c != '۰'}
    chk(on.get('شهروند ساده') == '۲' and 'تک‌تیرانداز' not in on and on.get('رئیس مافیا') == '۱', f'10 players starts from the built-in list {on}')
    a.click('#cmpx'); w(a, 300)
    # 11 players: copy from 10, add one simple mafia, save
    a.click(f'[data-cmp="{si}:11"]'); w(a, 400); a.click('#cmpprev'); w(a, 300)
    chk(a.locator('#cmpok').is_disabled(), 'save is off while the total is 10 of 11')
    rl = a.evaluate("[...document.querySelectorAll('.cmpr .sp b')].map(b=>b.textContent)")
    mi = rl.index('مافیا ساده'); a.click(f'[data-cq="{mi}:1"]'); w(a, 300)
    chk(not a.locator('#cmpok').is_disabled(), 'save is on when the total is 11')
    a.click('#cmpok'); w(a, 2000)
    s2 = next(s for s in st(a)['state']['scen'] if s['id'] == 'bazpors')
    c11 = Counter(s2.get('comp', {}).get('11', []))
    chk(sum(c11.values()) == 11 and c11['مافیا ساده'] == 1 and c11['شهروند ساده'] == 2, f'11-player list saved on the server {dict(c11)}')
    chk(a.locator(f'[data-cmp="{si}:11"].admin').count() == 1, '11 is marked as set by admin')
    # 15 players: remove a role and add a sniper
    a.click(f'[data-cmp="{si}:15"]'); w(a, 400)
    rl = a.evaluate("[...document.querySelectorAll('.cmpr .sp b')].map(b=>b.textContent)")
    cur = dict(a.evaluate("[...document.querySelectorAll('.cmpr')].map(r=>[r.querySelector('.sp b').textContent,r.querySelector('.cmpn').textContent])"))
    ci = rl.index('شهروند ساده'); si_ = rl.index('تک‌تیرانداز')
    if cur['تک‌تیرانداز'] == '۰': a.click(f'[data-cq="{ci}:-1"]'); w(a, 200); a.click(f'[data-cq="{si_}:1"]'); w(a, 200)
    a.click('#cmpok'); w(a, 2000)
    # host deals: 11 and 15 follow the admin, 12 keeps the built-in default
    hp = ctx(); hp.goto(U + '#signup'); w(hp, 900); hp.click('[data-role=h]'); w(hp, 200)
    hp.fill('#g1', 'نیما شمارنده'); hp.fill('#g2', f'0912{R}{random.randint(100,999)}'); hp.fill('#g3', 'تهران'); hp.fill('#g6', 'pass1234'); hp.fill('#g7', 'pass1234')
    hp.click('#fh button:not(.pkit)'); w(hp, 1500)
    deal = lambda n: Counter(hp.evaluate("n=>{const sc=__WSB.S.scen.find(x=>x.id==='bazpors');return dealRoles(sc,Array.from({length:n},(_,i)=>({name:'p'+i}))).map(x=>x.role)}", n))
    for _ in range(3):
        chk(deal(11) == c11, 'host deals exactly the admin list for 11 players')
    s3 = next(s for s in st(hp)['state']['scen'] if s['id'] == 'bazpors')
    chk(deal(15) == Counter(s3['comp']['15']) and deal(15)['تک‌تیرانداز'] >= 1, 'host deals the admin list for 15 players')
    d12 = deal(12); chk(d12['تک‌تیرانداز'] == 1 and d12['مافیا ساده'] == 1 and sum(d12.values()) == 12, f'12 players still uses the built-in list {dict(d12)}')
    other = Counter(hp.evaluate("()=>{const sc=__WSB.S.scen.find(x=>x.id==='capo');return dealRoles(sc,Array.from({length:11},(_,i)=>({name:'p'+i}))).map(x=>x.role)}"))
    chk(sum(other.values()) == 11, 'other scenarios are not affected')
    # admin returns 11 to automatic
    a.click(f'[data-cmp="{si}:11"]'); w(a, 400); a.click('#cmpclr'); w(a, 2000)
    s4 = next(s for s in st(a)['state']['scen'] if s['id'] == 'bazpors')
    chk('11' not in (s4.get('comp') or {}) and '15' in (s4.get('comp') or {}), 'removing 11 keeps 15')
    a.screenshot(path='/tmp/rc_admin.png', full_page=False)
    print('PAGE ERRORS', errs); print('PROBLEMS', P)
