"""Secret admin link, crop preview on desktop, app-download page, tutorial videos, mobile nav fit.
Run:  ADMIN_PATH=panel-test-7f3a ADMIN_PASSWORD=TestAdmin-123 DATA_DIR=/tmp/wsdata2 PORT=3101 node server/server.js
"""
from playwright.sync_api import sync_playwright
U = 'http://localhost:3101/'
P = []
def chk(c, m):
    print(('  ok  ' if c else 'FAIL  ') + m)
    if not c: P.append(m)
def st(pg): return pg.evaluate("fetch('/api/state').then(r=>r.json())")
def login(pg, body): return pg.evaluate("b=>fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)}).then(r=>r.status)", body)
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome')
    errs = []
    def ctx(w=1280, h=900):
        c = b.new_context(viewport={'width': w, 'height': h}); pg = c.new_page(); pg.set_default_timeout(8000)
        pg.on('pageerror', lambda e: errs.append(str(e))); return pg
    w = lambda pg, ms=600: pg.wait_for_timeout(ms)
    # ---- admin gate ----
    x = ctx(); x.goto(U + '#admin'); w(x, 900)
    chk(x.locator('#apw').count() == 0 and 'پیدا نشد' in x.inner_text('#app'), 'normal #admin shows not-found')
    chk('رمز نمایشی' not in x.inner_text('body'), 'no demo password hint on live site')
    chk(login(x, {'role': 'admin', 'password': 'TestAdmin-123'}) == 401, 'right password without secret link refused')
    chk(st(x)['session'] is None, 'no admin session from main page')
    x.context.close()
    a = ctx(); a.goto(U + 'panel-test-7f3a'); w(a, 1000)
    chk(a.locator('#apw').count() == 1, 'secret link shows admin login')
    chk('noindex' in a.content(), 'secret page not indexed by search engines')
    a.fill('#apw', 'TestAdmin-123'); a.click('#adf button'); w(a, 1500)
    s = st(a); chk(s['session'] and s['session']['type'] == 'admin', 'admin logs in from secret link')
    chk(a.url.endswith('/#admin'), f'address bar hides the secret path ({a.url})')
    a.goto(U + '#admin-hosts'); w(a, 800); chk(a.locator('table, .card').count() > 0 and 'پیدا نشد' not in a.inner_text('#app'), 'admin panel pages work after login')
    # ---- videos ----
    a.goto(U + '#admin-videos'); w(a, 800)
    a.fill('#vd1', 'آموزش اجرای بازی'); a.fill('#vd2', 'https://www.aparat.com/v/abc123'); a.click('#vdf button'); w(a, 900)
    a.fill('#vd1', 'ثبت‌نام بازیکن'); a.fill('#vd2', 'https://example.com/v.mp4'); a.fill('#vd3', 'خیلی کوتاه'); a.click('#vdf button'); w(a, 900)
    a.fill('#vd1', 'بد'); a.fill('#vd2', 'http://x'); a.click('#vdf button'); w(a, 500)
    chk(a.is_visible('#vderr'), 'non-https link refused')
    V = st(a)['state']['settings'].get('videos') or []
    chk([v['title'] for v in V] == ['آموزش اجرای بازی', 'ثبت‌نام بازیکن'], 'two videos saved in order')
    a.click('[data-vup="1"]'); w(a, 900)
    V = st(a)['state']['settings'].get('videos') or []; chk(V[0]['title'] == 'ثبت‌نام بازیکن', 'reorder works')
    v = ctx(); v.goto(U + '#videos'); w(v, 1000)
    chk(v.locator('.vcard iframe[src*="aparat.com/video/video/embed/videohash/abc123"]').count() == 1, 'aparat video embedded')
    chk(v.locator('.vcard video[src="https://example.com/v.mp4"]').count() == 1, 'mp4 video embedded')
    chk(v.locator('.vcard.soon').count() == 4, 'placeholder cards fill the page')
    a.goto(U + '#admin-videos'); w(a, 800); a.click('[data-vdel="0"]'); w(a, 900)
    chk(len(st(a)['state']['settings'].get('videos') or []) == 1, 'delete works')
    # ---- app page ----
    v.goto(U + '#app'); w(v, 800); t = v.inner_text('#app')
    chk('اندروید' in t and 'آیفون' in t and v.locator('.qrbox svg').count() == 1, 'app page shows Android, iPhone and QR')
    reg = v.evaluate("navigator.serviceWorker.getRegistration().then(r=>!!r)"); chk(reg, 'service worker registered')
    man = v.evaluate("fetch('/manifest.json').then(r=>r.json())"); chk(man.get('display') == 'standalone' and len(man.get('icons', [])) >= 2, 'manifest ready for install')
    # ---- crop preview on desktop with a big photo ----
    pl = ctx(1366, 768); pl.goto(U + '#signup'); w(pl, 900); pl.click('[data-role=p]')
    import random
    pl.fill('#u1', 'لپ تاپ تستی'); pl.fill('#u2', '0919%07d' % random.randint(0, 9999999)); pl.fill('#u3', 'تهران'); pl.fill('#u4', 'pass1234'); pl.fill('#u5', 'pass1234'); pl.click('#fu button'); w(pl, 1300)
    pl.goto(U + '#me-settings'); w(pl, 800); pl.set_input_files('#pph', '/tmp/lt/big.jpg'); w(pl, 1500)
    lum = pl.evaluate("()=>{const c=document.querySelector('.cropst canvas'),d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let s=0;for(let i=0;i<d.length;i+=40)s+=d[i]+d[i+1]+d[i+2];return s/(d.length/40)}")
    chk(lum > 40, f'desktop crop preview not black (avg {lum:.0f})')
    pl.click('.cropov [data-k=ok]'); w(pl, 1200)
    # ---- mobile nav fits ----
    for W in (390, 360):
        m = ctx(W, 800); m.goto(U + '#home'); w(m, 900)
        ow = m.evaluate("[document.documentElement.scrollWidth, innerWidth]")
        links = m.locator('.links a').count()
        chk(ow[0] <= ow[1] and links == 8, f'{W}: 8 tabs, no sideways scroll {ow}')
        m.screenshot(path=f'/tmp/lt/nav{W}.png', clip={'x': 0, 'y': 0, 'width': 390, 'height': 140})
        m.context.close()
    y = ctx(); y.goto(U + '#home'); w(y, 600)
    codes = [login(y, {'role': 'admin', 'password': 'bad', 'key': 'panel-test-7f3a'}) for _ in range(6)]
    chk(codes[-1] == 429, f'admin lockout after 5 failures {codes}')
    print('PROBLEMS', P); print('PAGE ERRORS', errs[:5])
    b.close()
