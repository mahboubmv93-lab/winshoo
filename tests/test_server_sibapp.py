"""Sibapp (iOS) in-app purchase: pay button inside the iOS app, POST /api/sibapp with a mock Sibapp API, admin package ids.
Run:  python3 tests/sibapp_mock.py &   (port 3998)
      SIBAPP_TOKEN=test-token SIBAPP_API=http://127.0.0.1:3998/api/v1 ADMIN_PASSWORD=TestAdmin-123 PORT=3100 node server/server.js
"""
import random
from playwright.sync_api import sync_playwright
U = 'http://localhost:3100/'
P = []
R = random.randint(100000, 999999)
def chk(c, m):
    print(('  ok  ' if c else 'FAIL  ') + m)
    if not c: P.append(m)
def st(pg): return pg.evaluate("fetch('/api/state').then(r=>r.json())")
def post(pg, pid): return pg.evaluate("b=>fetch('/api/sibapp',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({purchaseId:b})}).then(async r=>[r.status,await r.json()])", pid)
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome')
    errs = []
    # admin sets the package ids
    ac = b.new_context(viewport={'width': 1280, 'height': 900}); ap = ac.new_page(); ap.set_default_timeout(8000)
    ap.goto(U + '#admin'); ap.wait_for_timeout(800); ap.fill('#apw', 'TestAdmin-123'); ap.click('#adf button'); ap.wait_for_timeout(1200)
    ap.goto(U + '#admin-settings'); ap.wait_for_timeout(800)
    for i, v in enumerate(['pkg-1m', 'pkg-6m', 'pkg-12m']): ap.fill(f'[data-sbp="{i}"]', v)
    ap.click('#stf button.p'); ap.wait_for_timeout(1500)
    chk(st(ap)['state']['settings'].get('sibapp', {}).get('pkgs') == ['pkg-1m', 'pkg-6m', 'pkg-12m'], 'admin saved Sibapp package ids')
    # host inside the iOS app
    c = b.new_context(viewport={'width': 390, 'height': 800}, user_agent='Mozilla/5.0 (iPhone) AppleWebKit Mobile WinShooApp/1.0.0 iOS Sibapp')
    calls = []
    c.expose_binding('__sbcall', lambda src, a: calls.append(a))
    c.add_init_script("window.webkit={messageHandlers:{sibapp:{postMessage:m=>window.__sbcall(JSON.stringify(m))}}};window.WinShooSibapp={buy:function(p,h){window.webkit.messageHandlers.sibapp.postMessage({pkg:String(p),payload:String(h||'')})}};")
    hp = c.new_page(); hp.set_default_timeout(8000); hp.on('pageerror', lambda e: errs.append(str(e)))
    hp.goto(U + '#signup'); hp.wait_for_timeout(900); hp.click('[data-role=h]'); hp.wait_for_timeout(200)
    hp.fill('#g1', 'سارا سیبی'); hp.fill('#g2', f'0936{R}0'); hp.fill('#g3', 'تهران'); hp.fill('#g6', 'pass1234'); hp.fill('#g7', 'pass1234')
    hp.click('#fh button:not(.pkit)'); hp.wait_for_timeout(1300)
    hid = st(hp)['session']['id']
    hp.goto(U + '#host-sub'); hp.wait_for_timeout(900)
    chk('سیب‌اپ' in hp.inner_text('#pay'), 'pay button says Sibapp inside the iOS app')
    hp.locator('.plan').nth(1).click(); hp.click('#pay'); hp.wait_for_timeout(400)
    chk(calls and '"pkg":"pkg-6m"' in calls[-1] and hid in calls[-1], f'buy called with 6-month package and host id {calls[-1:]}')
    before = next(h for h in st(hp)['state']['hosts'] if h['id'] == hid).get('subEnd') or 0
    # Sibapp sends the buyer back; the app calls wsSibappDone
    hp.evaluate(f"wsSibappDone('ok6-{hid}')"); hp.wait_for_timeout(1500)
    h = next(h for h in st(hp)['state']['hosts'] if h['id'] == hid)
    chk((h.get('subEnd') or 0) - max(before, 0) > 170 * 864e5, '6-month subscription added after Sibapp confirmed')
    chk(any('"done":"ok6-' in x for x in calls), 'app told to forget the purchase id after it was registered')
    hp.goto(U + '#host-sub'); hp.wait_for_timeout(800)
    chk('پرداخت سیب‌اپ' in hp.inner_text('#app'), 'history shows Sibapp payment')
    s2 = post(hp, f'ok6-{hid}')
    chk(s2[0] == 200 and s2[1].get('already'), 'same purchase cannot be used twice')
    chk(next(x for x in st(hp)['state']['hosts'] if x['id'] == hid)['subEnd'] == h['subEnd'], 'no extra days from replay')
    chk(post(hp, f'ok1-someone-else')[0] == 403, 'purchase made for another account refused')
    chk(post(hp, 'failed-1')[0] == 400, 'failed purchase refused')
    chk(post(hp, 'missing-1')[0] == 400, 'unknown purchase refused')
    u = post(hp, f'odd-{hid}')
    chk(u[0] == 200 and u[1].get('pending'), 'unclear Sibapp answer goes to admin review')
    # admin sees it as a Sibapp request with the review note
    ap.goto(U + '#admin-subs'); ap.reload(); ap.wait_for_timeout(1800)
    t = ap.inner_text('#app')
    chk('پرداخت درون‌برنامه‌ای سیب‌اپ' in t and 'در پنل سیب‌اپ چک کنید' in t, 'admin sees Sibapp payment and review note')
    # normal site: no Sibapp bridge, card-to-card button
    q = b.new_context(viewport={'width': 1280, 'height': 800}).new_page(); q.goto(U + '#login'); q.wait_for_timeout(800)
    chk(q.evaluate("typeof window.wsSibappDone") == 'undefined', 'no Sibapp handler on the normal site')
    chk(post(q, 'ok1-x')[0] == 401, 'not logged in refused')
    chk(not errs, f'no page errors {errs[:3]}')
    b.close()
print('PROBLEMS', P)
