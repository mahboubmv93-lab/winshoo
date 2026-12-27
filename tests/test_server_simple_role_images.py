"""Admin sets per-scenario images for «شهروند ساده» and «مافیا ساده»; dealt cards use them.
Run:  MIN_GAME_MINUTES=0 ADMIN_PASSWORD=TestAdmin-123 DATA_DIR=/tmp/wsdataX PORT=3100 node server/server.js
Needs /tmp/lt/red.jpg and /tmp/lt/blue.jpg (any photos).
"""
import random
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
    chk(a.locator(f'[data-sred="{si}:C"]').count() == 1 and a.locator(f'[data-sred="{si}:M"]').count() == 1, 'simple citizen and simple mafia are rows in the bazpors role table')
    rows = a.evaluate("__WSB.S.scen.map((s,i)=>[s.id,document.querySelectorAll(`[data-sred^='${i}:']`).length])"); print('rows per scenario', rows)
    def edit(k, img):
        a.click(f'[data-sred="{si}:{k}"]'); w(a, 500); a.set_input_files('#srei', img); w(a, 900); a.click('.cropov [data-k=ok]'); w(a, 1500); a.click('#sref button.p'); w(a, 2000)
    edit('C', '/tmp/lt/red.jpg'); edit('M', '/tmp/lt/blue.jpg')
    s2 = next(s for s in st(a)['state']['scen'] if s['id'] == 'bazpors')
    chk(str(s2.get('imgC', '')).startswith('/u/') and str(s2.get('imgM', '')).startswith('/u/') and s2['imgC'] != s2['imgM'], 'both images saved on the server')
    a.reload(); w(a, 1200); a.goto(U + '#admin-scen'); w(a, 900)
    chk(s2['imgC'] in a.locator(f'tr:has([data-sred="{si}:C"]) img').get_attribute('src'), 'saved image shows in the role row after reload')
    # host deals bazpors for 10 and 15 players: simple roles carry the images
    hp = ctx(); hp.goto(U + '#signup'); w(hp, 900); hp.click('[data-role=h]'); w(hp, 200)
    hp.fill('#g1', 'سارا کارت‌بین'); hp.fill('#g2', f'0912{R}{random.randint(100,999)}'); hp.fill('#g3', 'تهران'); hp.fill('#g6', 'pass1234'); hp.fill('#g7', 'pass1234')
    hp.click('#fh button:not(.pkit)'); w(hp, 1500)
    for n in (10, 15):
        r = hp.evaluate("""n=>{const sc=__WSB.S.scen.find(x=>x.id==='bazpors');const d=dealRoles(sc,Array.from({length:n},(_,i)=>({name:'p'+i})));return d.map(x=>[x.role,x.team,x.img||''])}""", n)
        sc_ = [x for x in r if x[0] == 'شهروند ساده']; sm = [x for x in r if x[0] == 'مافیا ساده']
        print(n, 'simple citizens', len(sc_), 'simple mafia', len(sm))
        chk(all(x[2] == s2['imgC'] for x in sc_), f'{n} players: every simple citizen uses the citizen image')
        chk(all(x[2] == s2['imgM'] for x in sm), f'{n} players: every simple mafia uses the mafia image')
        chk(all(x[2] != s2['imgC'] and x[2] != s2['imgM'] for x in r if x[0] not in ('شهروند ساده', 'مافیا ساده')), f'{n} players: special roles keep their own images')
    # other scenario unaffected
    o = hp.evaluate("""()=>{const sc=__WSB.S.scen.find(x=>x.id==='capo');return dealRoles(sc,Array.from({length:12},(_,i)=>({name:'p'+i}))).map(x=>x.img||'')}""")
    chk(s2['imgC'] not in o and s2['imgM'] not in o, 'other scenarios keep default images')
    # remove
    a.click(f'[data-sred="{si}:M"]'); w(a, 500); a.click('#srec'); a.click('#sref button.p'); w(a, 2500)
    s3 = next(s for s in st(a)['state']['scen'] if s['id'] == 'bazpors')
    chk(not s3.get('imgM') and s3.get('imgC'), 'remove brings back the default mafia image only')
    print('PAGE ERRORS', errs)
    b.close()
print('PROBLEMS', P)
