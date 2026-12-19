"""Cafe Bazaar in-app purchase registration (POST /api/bazaar) and the Bazaar pay button inside the app.
Run with a test key:  node -e (make RSA pair) ; BAZAAR_RSA=<base64 spki> ... PORT=3100 node server/server.js
Needs /tmp/bz_priv.pem (matching private key).
"""
import json, subprocess, random, base64
from playwright.sync_api import sync_playwright
U = 'http://localhost:3100/'
P = []
R = random.randint(100000, 999999)
def chk(c, m):
    print(('  ok  ' if c else 'FAIL  ') + m)
    if not c: P.append(m)
def sign(data):
    return subprocess.run(['node', '-e', "const c=require('crypto'),fs=require('fs');process.stdout.write(c.sign('RSA-SHA1',Buffer.from(process.argv[1]),fs.readFileSync('/tmp/bz_priv.pem')).toString('base64'))", data], capture_output=True, text=True).stdout
def st(pg): return pg.evaluate("fetch('/api/state').then(r=>r.json())")
def post(pg, body): return pg.evaluate("b=>fetch('/api/bazaar',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)}).then(async r=>[r.status,await r.json()])", body)
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome')
    errs = []
    c = b.new_context(viewport={'width': 390, 'height': 800}, user_agent='Mozilla/5.0 (Linux; Android 13) Chrome/120 Mobile WinShooApp/1.1.0 Bazaar')
    calls = []
    c.expose_binding('__bzcall', lambda src, a, b_: calls.append((a, b_)))
    c.add_init_script("window.WinShooBazaar={buy:(s,p)=>window.__bzcall('buy',s+'|'+p),consume:t=>window.__bzcall('consume',t),pending:()=>'[]',ready:()=>true}")
    hp = c.new_page(); hp.set_default_timeout(8000); hp.on('pageerror', lambda e: errs.append(str(e)))
    hp.goto(U + '#signup'); hp.wait_for_timeout(900); hp.click('[data-role=h]'); hp.wait_for_timeout(200)
    hp.fill('#g1', 'رضا بازاری'); hp.fill('#g2', f'0935{R}0'); hp.fill('#g3', 'تهران'); hp.fill('#g6', 'pass1234'); hp.fill('#g7', 'pass1234')
    hp.fill('#g4', 'شخصی'); hp.click('#fh button:not(.pkit)'); hp.wait_for_timeout(1300)
    hid = st(hp)['session']['id']
    hp.goto(U + '#host-sub'); hp.wait_for_timeout(900)
    chk('کافه‌بازار' in hp.inner_text('#pay'), 'pay button says Cafe Bazaar inside Bazaar app')
    hp.locator('.plan').nth(1).click(); hp.click('#pay'); hp.wait_for_timeout(400)
    chk(calls and calls[-1] == ('buy', f'sub_6m|{hid}'), f'buy called with 6-month sku and host id {calls[-1:]}')
    before = next(h for h in st(hp)['state']['hosts'] if h['id'] == hid).get('subEnd') or 0
    pd = json.dumps({'orderId': f'ORD{R}', 'packageName': 'ir.winshoo.app', 'productId': 'sub_6m', 'purchaseTime': 1, 'purchaseState': 0, 'developerPayload': hid, 'purchaseToken': f'tok{R}'})
    sig = sign(pd)
    chk(post(hp, {'data': pd, 'sig': 'AAAA'})[0] == 400, 'bad signature refused')
    hp.evaluate("([d,s])=>window.onBazaarPurchase(d,s)", [pd, sig]); hp.wait_for_timeout(1500)
    h = next(h for h in st(hp)['state']['hosts'] if h['id'] == hid)
    chk(h['subEnd'] - max(before, 0) > 170 * 864e5, '6-month subscription added')
    chk(('consume', f'tok{R}') in calls, 'purchase consumed after server registered it')
    hp.goto(U + '#host-sub'); hp.wait_for_timeout(800)
    chk('پرداخت کافه‌بازار' in hp.inner_text('#app'), 'history shows Bazaar payment')
    s2 = post(hp, {'data': pd, 'sig': sig})
    chk(s2[0] == 200 and s2[1].get('already'), 'same purchase cannot be used twice')
    h2 = next(x for x in st(hp)['state']['hosts'] if x['id'] == hid)
    chk(h2['subEnd'] == h['subEnd'], 'no extra days from replay')
    other = json.dumps({'orderId': f'X{R}', 'packageName': 'ir.winshoo.app', 'productId': 'sub_1m', 'purchaseState': 0, 'developerPayload': 'someone-else', 'purchaseToken': f'x{R}'})
    chk(post(hp, {'data': other, 'sig': sign(other)})[0] == 403, 'purchase for another account refused')
    wrongpkg = json.dumps({'orderId': f'Y{R}', 'packageName': 'com.fake', 'productId': 'sub_1m', 'purchaseState': 0, 'developerPayload': hid, 'purchaseToken': f'y{R}'})
    chk(post(hp, {'data': wrongpkg, 'sig': sign(wrongpkg)})[0] == 400, 'other app package refused')
    # site visitor / direct APK: card-to-card unchanged
    pl = b.new_context(viewport={'width': 390, 'height': 800}).new_page(); pl.goto(U); pl.wait_for_timeout(600)
    chk(post(pl, {'data': pd, 'sig': sig})[0] == 401, 'not logged in refused')
    c2 = b.new_context(viewport={'width': 1280, 'height': 800}); q = c2.new_page()
    q.goto(U + '#login'); q.wait_for_timeout(800)
    chk(q.evaluate("typeof window.WinShooBazaar") == 'undefined', 'no Bazaar bridge on normal site')
    chk(not errs, f'no page errors {errs[:3]}')
    b.close()
print('PROBLEMS', P)
