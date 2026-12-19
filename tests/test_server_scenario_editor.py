"""Admin scenario/role editor with image upload, host points in home strip, no demo footer.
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
    # host to show in strip
    hp = ctx(); hp.goto(U + '#signup'); w(hp, 900); hp.click('[data-role=h]'); w(hp, 200)
    hp.fill('#g1', 'رضا امتیازدار'); hp.fill('#g2', f'0912{R}{random.randint(100,999)}'); hp.fill('#g3', 'تهران'); hp.fill('#g6', 'pass1234'); hp.fill('#g7', 'pass1234')
    hp.fill('#g4', 'شخصی'); hp.click('#fh button:not(.pkit)'); w(hp, 1300)
    hid = st(hp)['session']['id']
    a = ctx(); a.goto(U + '#admin'); w(a, 900); a.fill('#apw', 'TestAdmin-123'); a.click('#adf button'); w(a, 1500)
    chk(st(a)['session']['type'] == 'admin', 'admin logged in')
    a.evaluate("id=>{const h=window.__WSB.S.hosts.find(x=>x.id===id);h.likes=7;window.__WSB.save()}", hid); w(a, 1200)
    # ---- scenario editor ----
    a.goto(U + '#admin-scen'); w(a, 900)
    a.locator('[data-sed]').first.click(); w(a, 400)
    a.fill('#se1', f'بازپرس ویرایش {R}'); a.fill('#se2', 'توضیح کوتاه تازه'); a.fill('#se3', 'متن کامل درباره‌ی سناریو')
    a.set_input_files('#sei', '/tmp/lt/red.jpg'); w(a, 900)
    chk(a.locator('.cropov').count() == 1, 'scenario image opens crop window')
    a.click('.cropov [data-k=ok]'); w(a, 1500)
    src = a.get_attribute('#sep', 'src') or ''
    chk(src.startswith('/u/'), f'main image uploaded to server ({src[:40]})')
    a.click('#sef button.p'); w(a, 1500)
    sc = st(a)['state']['scen'][0]
    chk(sc['name'] == f'بازپرس ویرایش {R}' and sc['desc'] == 'توضیح کوتاه تازه' and sc['about'] == 'متن کامل درباره‌ی سناریو', 'name/desc/about saved')
    chk(sc.get('img') == src and sc.get('thumb') == src, 'main image saved')
    ok = a.evaluate("u=>fetch(u).then(r=>r.status+' '+r.headers.get('content-type'))", src)
    chk(ok.startswith('200 image/'), f'uploaded image served ({ok})')
    # ---- role editor ----
    a.locator('[data-red]').first.click(); w(a, 400)
    a.fill('#re1', f'نقش تازه {R}'); a.select_option('#re2', 'mafia'); a.fill('#re3', 'توضیح نقش تازه')
    a.set_input_files('#rei', '/tmp/lt/blue.jpg'); w(a, 900); a.click('.cropov [data-k=ok]'); w(a, 1500)
    rsrc = a.get_attribute('#rep', 'src') or ''
    a.click('#ref button.p'); w(a, 1500)
    r0 = st(a)['state']['scen'][0]['roles'][0]
    chk(r0['name'] == f'نقش تازه {R}' and r0['team'] == 'mafia' and r0['desc'] == 'توضیح نقش تازه', 'role name/team/desc saved')
    chk(r0.get('img', '').startswith('/u/') and r0['img'] == rsrc, 'role card image saved')
    # non-admin upload refused
    pl = ctx(); pl.goto(U); w(pl, 800)
    code = pl.evaluate("fetch('/api/upload',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({data:'data:image/jpeg;base64,AAAA'})}).then(r=>r.status)")
    chk(code in (401, 403), f'upload refused without admin ({code})')
    # ---- public pages ----
    pl.goto(U + '#scenarios'); w(pl, 900)
    chk(f'بازپرس ویرایش {R}' in pl.inner_text('#app'), 'edited scenario name shown on site')
    chk(pl.locator(f'img[src="{src}"]').count() > 0, 'edited scenario image shown on site')
    pl.goto(U); w(pl, 1000)
    body = pl.inner_text('body')
    chk('نسخه‌ی نمایشی' not in body and 'نسخه نمایشی' not in body, 'no demo-version text on home')
    strip = pl.inner_text('body')
    chk('۷ امتیاز' in strip, 'host points shown in best hosts strip')
    chk(not errs, f'no page errors {errs[:3]}')
    b.close()
print('PROBLEMS', P)
