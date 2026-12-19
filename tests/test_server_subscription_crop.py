"""Photo crop before upload, free games label, card-to-card subscription purchase and admin card settings.
Run:  MIN_GAME_MINUTES=0 ADMIN_PASSWORD=TestAdmin-123 DATA_DIR=/tmp/wsdata PORT=3100 node server/server.js
Needs two test images: /tmp/lt/wide.jpg (800x400) and /tmp/lt/receipt.jpg.
"""
import random
from playwright.sync_api import sync_playwright
U = 'http://localhost:3100/'
P = []
def chk(c, m):
    print(('  ok  ' if c else 'FAIL  ') + m)
    if not c: P.append(m)
def st(pg): return pg.evaluate("fetch('/api/state').then(r=>r.json())")
def dims(pg, url): return pg.evaluate("u=>new Promise(r=>{const i=new Image();i.onload=()=>r([i.width,i.height]);i.src=u})", url)
R = random.randint(1000, 8999)
ph = lambda a, i: f'09{a}{R:04d}{i:03d}'
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome')
    errs = []
    def ctx(w=1280, h=900):
        c = b.new_context(viewport={'width': w, 'height': h}); pg = c.new_page(); pg.set_default_timeout(8000)
        pg.on('pageerror', lambda e: errs.append(str(e))); return pg
    w = lambda pg, ms=600: pg.wait_for_timeout(ms)
    # ---- admin card settings ----
    ad = ctx(); ad.goto(U + '#admin'); w(ad, 900); ad.fill('#apw', 'TestAdmin-123'); ad.click('#adf button'); w(ad, 1200)
    ad.goto(U + '#admin-settings'); w(ad, 800); before = st(ad)['state']['settings'].get('pay')
    ad.fill('#sc1', '6037 9911 2233'); ad.fill('#sc2', 'محبوب تست'); ad.click('#stf button.btn.p'); w(ad, 900)
    chk(st(ad)['state']['settings'].get('pay') == before, 'short card number refused')
    ad.goto(U + '#admin-settings'); w(ad, 800)
    ad.fill('#sc1', '6037-9911-2233-4455'); ad.fill('#sc2', 'محبوب تست'); ad.fill('#sc3', 'ملی'); ad.click('#stf button.btn.p'); w(ad, 1200)
    pay = st(ad)['state']['settings'].get('pay') or {}
    chk(pay.get('card') == '6037991122334455' and pay.get('name') == 'محبوب تست', 'admin saved card number and name')
    # ---- new host: free games ----
    hp = ctx(); hp.goto(U + '#signup'); w(hp, 900); hp.click('[data-role=h]')
    hp.fill('#g1', 'گرداننده خرید'); hp.fill('#g2', ph(12, 7)); hp.fill('#g3', 'تهران'); hp.fill('#g4', 'شخصی'); hp.fill('#g6', 'pass1234'); hp.fill('#g7', 'pass1234')
    hp.click('#fh button:not(.pkit)'); w(hp, 1500)
    t = hp.inner_text('#app'); chk('۳ بازی رایگان' in t and 'منقضی' not in t, 'new host sees 3 free games, not expired')
    hid = st(hp)['session']['id']
    # ---- purchase ----
    hp.goto(U + '#host-sub'); w(hp, 800)
    hp.locator('.plan').nth(1).click(); w(hp, 200); hp.click('#pay'); w(hp, 600)
    t = hp.inner_text('#app'); chk('۶۰۳۷-۹۹۱۱-۲۲۳۳-۴۴۵۵' in t and '۱٬۷۰۴٬۳۰۰' in t.replace(',', '٬'), f'payment step shows card and 6-month price')
    hp.click('#spf button.btn.p'); w(hp, 300)
    hp.fill('#sp1', '123456789'); hp.fill('#sp2', '9876'); hp.fill('#sp3', 'امروز ساعت ۱۸')
    hp.set_input_files('#sp4', '/tmp/lt/receipt.jpg'); w(hp, 800)
    chk(hp.locator('.cropov').count() == 0 and hp.input_value('#sp1') == '123456789', 'receipt uploads without crop and keeps typed fields')
    hp.click('#spf button.btn.p'); w(hp, 1500)
    rq = [r for r in st(hp)['state']['subReq'] if r['hostId'] == hid]
    chk(len(rq) == 1 and rq[0]['amount'] == 1704300 and rq[0]['card4'] == '9876' and rq[0]['receipt'].startswith('data:image/jpeg'), 'request saved with amount, card digits and receipt')
    chk('در انتظار' in hp.inner_text('#app'), 'host sees pending notice')
    # forged amount from a second host
    h2 = ctx(); h2.goto(U + '#signup'); w(h2, 900); h2.click('[data-role=h]')
    h2.fill('#g1', 'گرداننده جعلی'); h2.fill('#g2', ph(12, 8)); h2.fill('#g3', 'تهران'); h2.fill('#g4', 'شخصی'); h2.fill('#g6', 'pass1234'); h2.fill('#g7', 'pass1234')
    h2.click('#fh button:not(.pkit)'); w(h2, 1500); h2id = st(h2)['session']['id']
    h2.evaluate("([id])=>fetch('/api/sync',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ops:[{c:'subReq',k:'Rf'+id,v:{id:'Rf'+id,hostId:id,plan:2,amount:1000,ref:'1111',status:'ok'}}]})})", [h2id]); w(h2, 500)
    fr = [r for r in st(ad)['state']['subReq'] if r['hostId'] == h2id]
    chk(fr and fr[0]['amount'] == 3229200 and fr[0]['status'] == 'pending', 'server sets real amount and pending status')
    # ---- admin approves ----
    ad.goto(U + '#admin-subs'); w(ad, 900)
    chk(ad.locator(f'[data-rcp="{rq[0]["id"]}"]').count() == 1, 'admin sees receipt button')
    ad.click(f'[data-rcp="{rq[0]["id"]}"]'); w(ad, 400); chk(ad.locator('#layer img').count() >= 1, 'receipt opens'); ad.keyboard.press('Escape'); w(ad, 300); chk(ad.locator('#layer .modal').count() == 0, 'Escape closes the receipt')
    ad.goto(U + '#admin-subs'); w(ad, 700); ad.click(f'[data-sok="{rq[0]["id"]}"]'); w(ad, 1200)
    hh = next(x for x in st(ad)['state']['hosts'] if x['id'] == hid)
    import time; chk(hh['subEnd'] > time.time() * 1000 + 170 * 864e5, 'approval adds 6 months')
    # ---- crop: player photo, desktop + mobile ----
    for W in (1280, 390):
        pl = ctx(W, 844); pl.goto(U + '#signup'); w(pl, 900); pl.click('[data-role=p]')
        pl.fill('#u1', 'کراپ تستی'); pl.fill('#u2', ph(14, W % 1000)); pl.fill('#u3', 'تهران'); pl.fill('#u4', 'pass1234'); pl.fill('#u5', 'pass1234'); pl.click('#fu button'); w(pl, 1300)
        pid = st(pl)['session']['id']
        pl.goto(U + '#me-settings'); w(pl, 900)
        pl.set_input_files('#pph', '/tmp/lt/wide.jpg'); w(pl, 600)
        chk(pl.locator('.cropov').count() == 1, f'{W}: crop window opens')
        px = pl.evaluate("()=>{const c=document.querySelector('.cropst canvas'),d=c.getContext('2d').getImageData(c.width/2,c.height/2,1,1).data;return [d[0],d[1],d[2]]}")
        chk(px[0] > 150 and px[2] < 100, f'{W}: photo is visible in the crop window (center pixel {px})')
        bb = pl.locator('.cropbox').bounding_box(); chk(bb['x'] >= 0 and bb['x'] + bb['width'] <= W, f'{W}: crop window fits screen')
        if W == 390: pl.screenshot(path='/tmp/lt/crop390.png')
        stg = pl.locator('.cropst').bounding_box()
        pl.mouse.move(stg['x'] + 100, stg['y'] + 100); pl.mouse.down(); pl.mouse.move(stg['x'] + 160, stg['y'] + 110, steps=5); pl.mouse.up()
        pl.locator('.cropz input').fill('2'); w(pl, 200)
        pl.click('.cropov [data-k=ok]'); w(pl, 1500)
        me = next(x for x in st(pl)['state']['players'] if x['id'] == pid)
        chk(me.get('photo', '').startswith('data:image/jpeg') and dims(pl, me['photo']) == [360, 360], f'{W}: cropped square photo saved')
        before = me['photo']
        pl.set_input_files('#pph', '/tmp/lt/wide.jpg'); w(pl, 600); pl.click('.cropov [data-k=no]'); w(pl, 1000)
        me = next(x for x in st(pl)['state']['players'] if x['id'] == pid)
        chk(me['photo'] == before and pl.locator('.cropov').count() == 0, f'{W}: cancel keeps old photo')
        pl.context.close()
    # host settings photo also crops
    hp.goto(U + '#host-settings'); w(hp, 800); hp.set_input_files('#hph', '/tmp/lt/wide.jpg'); w(hp, 600)
    chk(hp.locator('.cropov .cropring').count() == 1, 'host photo crop window'); hp.click('.cropov [data-k=ok]'); w(hp, 1300)
    hh = next(x for x in st(hp)['state']['hosts'] if x['id'] == hid); chk(dims(hp, hh.get('photo') or '') == [360, 360], 'host photo saved cropped')
    print('PROBLEMS', P); print('PAGE ERRORS', errs[:5])
    b.close()
