"""
Visit every link of the site for each kind of account on the real server and report
page errors or broken text (undefined, NaN, null). Accounts come from test_server_e2e.py.
Run: python3 tests/test_server_crawl.py http://localhost:3100 [--empty]
"""
import re, sys
from playwright.sync_api import sync_playwright
U = (sys.argv[1] if len(sys.argv) > 1 else 'http://localhost:3100').rstrip('/') + '/'
EMPTY = '--empty' in sys.argv
bad, errs = [], []
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome')
    def session(w=1280):
        c = b.new_context(viewport={'width': w, 'height': 900}); pg = c.new_page(); pg.set_default_timeout(8000)
        pg.on('pageerror', lambda e: errs.append(pg.url + ' ' + str(e)))
        return pg
    def crawl(pg, tag, start):
        seen = set(); q = [start]
        while q and len(seen) < 120:
            r = q.pop(0)
            if r in seen: continue
            seen.add(r); pg.goto(U + r); pg.wait_for_timeout(250)
            t = pg.inner_text('body')
            m = re.search(r'.{0,30}(undefined|NaN|\[object|\bnull\b).{0,20}', t)
            if m: bad.append(f'{tag} {r}: {m.group(0)}')
            for h in pg.eval_on_selector_all('a[href^="#"]', 'e=>e.map(a=>a.getAttribute("href"))'):
                if h and h != '#' and h not in seen and not h.startswith(('#mobile', '#demo')) and h not in ('#login', '#signup'): q.append(h)
        print(tag, 'pages', len(seen))
    def login(pg, role, phone):
        pg.goto(U + '#login'); pg.wait_for_timeout(700); pg.click(f'[data-role={role}]'); pg.fill('#ph', phone); pg.fill('#pw', 'pass1234'); pg.click('#fi button'); pg.wait_for_timeout(1200)
    for w in (1280, 390):
        pg = session(w); pg.goto(U + '#home'); pg.wait_for_timeout(900); crawl(pg, f'public{w}', '#home')
        if not EMPTY:
            pg = session(w); login(pg, 'p', '09125550001'); crawl(pg, f'player{w}', '#me')
            pg = session(w); login(pg, 'h', '09125559999'); crawl(pg, f'host{w}', '#host')
            pg = session(w); login(pg, 'c', '09135550000'); crawl(pg, f'cafe{w}', '#cafe')
        pg = session(w); pg.goto(U + '#admin'); pg.wait_for_timeout(800); pg.fill('#apw', 'TestAdmin-123'); pg.click('#adf button'); pg.wait_for_timeout(1200); crawl(pg, f'admin{w}', '#admin')
        ow = pg.evaluate('document.documentElement.scrollWidth')
        if ow > w + 2: bad.append(f'admin page wider than screen at {w}px: {ow}')
    print('BAD', bad[:20]); print('ERRORS', errs[:10])
    b.close()
