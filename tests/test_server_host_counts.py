"""Host player counts: shared cafe list size and the host's own participants are both shown (dashboard, leaderboard, public page).
Run:  MIN_GAME_MINUTES=0 ADMIN_PASSWORD=TestAdmin-123 DATA_DIR=/tmp/wsdataX PORT=3100 node server/server.js
Checks run on the page's own copy of the data (nothing is saved).
"""
import random
from playwright.sync_api import sync_playwright
U = 'http://localhost:3100/'
P = []
R = random.randint(100, 999)
def chk(c, m):
    print(('  ok  ' if c else 'FAIL  ') + m)
    if not c: P.append(m)
SETUP = """(()=>{const B=window.__WSB,S=B.S;const me=S.hosts.find(x=>x.id===S.session.id);
  me.cafeId='C1';me.cafe='کافه تست';me.active=true;
  S.hosts.push({id:'HX1',uid:'Wing000001',cafeId:'C1',cafe:'کافه تست',city:'تهران',active:true,name:'گرداننده دوم',joined:Date.now()});
  for(let i=1;i<=6;i++)S.players.push({id:'Win000000000'+i,name:'بازیکن '+i,myCafe:'C1'});
  S.games.push({id:'G1',hostId:me.id,cafeId:'C1',scen:'bazpors',date:Date.now(),win:'city',players:[{pid:'Win0000000001'},{pid:'Win0000000002'}]});
  S.games.push({id:'G2',hostId:'HX1',cafeId:'C1',scen:'bazpors',date:Date.now(),win:'city',players:[{pid:'Win0000000003'},{pid:'Win0000000004'},{pid:'Win0000000005'}]});
  B.render()})()"""
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome')
    errs = []
    for wd, tag in [(1280, 'laptop'), (390, 'phone')]:
        c = b.new_context(viewport={'width': wd, 'height': 900}, device_scale_factor=2); hp = c.new_page(); hp.set_default_timeout(10000)
        hp.on('pageerror', lambda e: errs.append(str(e)))
        hp.goto(U + '#signup'); hp.wait_for_timeout(900); hp.click('[data-role=h]'); hp.wait_for_timeout(200)
        hp.fill('#g1', 'حسین نادری'); hp.fill('#g2', f'0912555{R}{1 if wd > 500 else 2}'); hp.fill('#g3', 'تهران'); hp.fill('#g6', 'pass1234'); hp.fill('#g7', 'pass1234'); hp.click('#fh button:not(.pkit)'); hp.wait_for_timeout(1500)
        hp.evaluate("window.wsSave=()=>{};window.__WSB.save=()=>{}")
        hp.goto(U + '#host'); hp.wait_for_timeout(1000); hp.evaluate(SETUP); hp.wait_for_timeout(500)
        t = hp.locator('.mini.m4').first.inner_text().replace('\n', ' ')
        chk('بازیکنان کافه' in t and 'بازیکن شرکت‌کننده' in t and '۶' in t and '۲' in t, f'[{tag}] dashboard shows cafe list (6) and own participants (2): {t!r}')
        hp.locator('.mini.m4').first.screenshot(path=f'/mnt/project-files/winclub/shots/host-counts-dashboard-{tag}.png')
        hp.goto(U + '#hosts'); hp.wait_for_timeout(600); hp.evaluate("window.__WSB.render()"); hp.wait_for_timeout(400)
        if wd > 500:
            r1 = hp.locator('tr', has_text='حسین نادری').first.inner_text(); r2 = hp.locator('tr', has_text='گرداننده دوم').first.inner_text()
            chk('۶' in r1 and '۲' in r1 and '۶' in r2 and '۳' in r2, f'leaderboard: same cafe list, different participants {r1!r} / {r2!r}')
            hp.locator('table.lb').first.screenshot(path='/mnt/project-files/winclub/shots/host-counts-leaderboard-laptop.png')
        hp.goto(U + '#g/Wing000001'); hp.wait_for_timeout(600); hp.evaluate("window.__WSB.render()"); hp.wait_for_timeout(400)
        t2 = hp.inner_text('#app')
        chk('بازیکنان کافه' in t2 and 'مشترک بین گردانندگان کافه' in t2 and 'در بازی‌های همین گرداننده' in t2, f'[{tag}] public host page shows both numbers')
        c.close()
    chk(not errs, f'no page errors {errs[:3]}')
    b.close()
print('PROBLEMS', P)
