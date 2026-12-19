# Login flows for player, host, cafe and admin at desktop and phone width.
# Run the server first (see test_server_e2e.py), then: python3 tests/test_server_login.py
from playwright.sync_api import sync_playwright
import time
U='http://localhost:3100/'
out=[]
def ok(c,m):
  out.append(('OK ' if c else 'FAIL ')+m);print(out[-1],flush=True)
with sync_playwright() as p:
  b=p.chromium.launch(executable_path='/usr/bin/google-chrome')
  for W in [1280,390]:
    ctx=b.new_context(viewport={'width':W,'height':800});pg=ctx.new_page();errs=[]
    pg.on('pageerror',lambda e:errs.append(str(e)))
    toast=lambda: pg.locator('#toast, .toast').all_inner_texts()
    import random;R=random.randint(1000000,9999999);ph={'p':'0912%07d'%R,'h':'0913%07d'%R,'c':'0914%07d'%R}
    # login page renders empty db
    pg.goto(U+'#login');pg.wait_for_timeout(1200)
    ok(pg.locator('#fi').count()==1,f'{W} login form shows')
    # signup player
    pg.goto(U+'#signup');pg.wait_for_timeout(600)
    pg.fill('#u1','مریم احمدی');pg.fill('#u2',ph['p']);pg.fill('#u3','تهران');pg.fill('#u4','pass123');pg.fill('#u5','pass123')
    pg.click('#fu button.btn.p');pg.wait_for_timeout(1500)
    ok(pg.evaluate('location.hash')=='#me',f'{W} player signup -> #me ({pg.evaluate("location.hash")})')
    # logout
    (pg.click('#lo') if pg.locator('#lo').count() else None);pg.wait_for_timeout(1200)
    ok(pg.locator('a[href="#login"]').count()>0,f'{W} logout shows ورود')
    # header ورود
    pg.locator('a[href="#login"]').first.click();pg.wait_for_timeout(800)
    ok(pg.locator('#fi').count()==1,f'{W} header ورود after signup shows login form')
    # persian digits login
    fa=ph['p'].translate(str.maketrans('0123456789','۰۱۲۳۴۵۶۷۸۹'))
    pg.fill('#ph',fa);pg.fill('#pw','pass123');pg.click('#fi button');pg.wait_for_timeout(1500)
    ok(pg.evaluate('location.hash')=='#me',f'{W} player login persian digits -> {pg.evaluate("location.hash")} toast={toast()}')
    pg.reload();pg.wait_for_timeout(1500)
    ok(pg.evaluate('location.hash')=='#me' and pg.locator('#lo').count()==1,f'{W} session kept after reload')
    pg.goto(U+'#login');pg.wait_for_timeout(1000)
    ok(pg.evaluate('location.hash')=='#me',f'{W} #login while logged in -> {pg.evaluate("location.hash")}')
    (pg.click('#lo') if pg.locator('#lo').count() else None);pg.wait_for_timeout(1000)
    # wrong password
    pg.goto(U+'#login');pg.wait_for_timeout(800)
    pg.fill('#ph',ph['p']);pg.fill('#pw','wrong99');pg.click('#fi button');pg.wait_for_timeout(1000)
    ok(pg.evaluate('location.hash')=='#login',f'{W} wrong pw stays, toast={toast()}')
    pg.fill('#ph','09999999999');pg.fill('#pw','x12345');pg.click('#fi button');pg.wait_for_timeout(1000)
    ok(True,f'{W} unknown phone toast={toast()}')
    # host signup & login via role switch
    pg.goto(U+'#signup');pg.wait_for_timeout(600);pg.click('[data-role="h"]');pg.wait_for_timeout(400)
    pg.fill('#g1','علی رضایی');pg.fill('#g2',ph['h']);pg.fill('#g3','اهواز');pg.check('#g5');pg.fill('#g6','pass123');pg.fill('#g7','pass123')
    pg.click('#fh button.btn.p');pg.wait_for_timeout(1500)
    ok(pg.evaluate('location.hash')=='#host',f'{W} host signup -> {pg.evaluate("location.hash")}')
    (pg.click('#lo') if pg.locator('#lo').count() else None);pg.wait_for_timeout(1000)
    pg.goto(U+'#login');pg.wait_for_timeout(800)
    pg.fill('#ph',ph['h']);pg.click('[data-role="h"]');pg.wait_for_timeout(400)
    ok(pg.input_value('#ph')==ph['h'],f'{W} phone kept after role switch ({pg.input_value("#ph")})')
    pg.fill('#ph',ph['h']);pg.fill('#pw','pass123');pg.click('#fi button');pg.wait_for_timeout(1500)
    ok(pg.evaluate('location.hash')=='#host',f'{W} host login -> {pg.evaluate("location.hash")} toast={toast()}')
    (pg.click('#lo') if pg.locator('#lo').count() else None);pg.wait_for_timeout(1000)
    # host phone on player tab
    pg.goto(U+'#login');pg.wait_for_timeout(800);pg.click('[data-role="p"]');pg.wait_for_timeout(300)
    pg.fill('#ph',ph['h']);pg.fill('#pw','pass123');pg.click('#fi button');pg.wait_for_timeout(1000)
    ok(True,f'{W} host phone on player tab toast={toast()} hash={pg.evaluate("location.hash")}')
    # cafe
    pg.goto(U+'#signup');pg.wait_for_timeout(600);pg.click('[data-role="c"]');pg.wait_for_timeout(400)
    for i,v in zip(range(1,8),['رضا محمدی','کافه تست'+str(R),'اهواز','خیابان یک',ph['c'],'pass123','pass123']):pg.fill(f'#c{i}',v)
    pg.click('#fc button.btn.p');pg.wait_for_timeout(1500)
    ok(pg.evaluate('location.hash')=='#cafe',f'{W} cafe signup -> {pg.evaluate("location.hash")}')
    (pg.click('#lo') if pg.locator('#lo').count() else None);pg.wait_for_timeout(1000)
    pg.goto(U+'#login');pg.wait_for_timeout(800);pg.click('[data-role="c"]');pg.wait_for_timeout(300)
    pg.fill('#ph',ph['c']);pg.fill('#pw','pass123');pg.click('#fi button');pg.wait_for_timeout(1500)
    ok(pg.evaluate('location.hash')=='#cafe',f'{W} cafe login -> {pg.evaluate("location.hash")} toast={toast()}')
    (pg.click('#lo') if pg.locator('#lo').count() else None);pg.wait_for_timeout(1000)
    # forgot password
    pg.goto(U+'#login');pg.wait_for_timeout(800);pg.click('[data-amd="fp"]');pg.wait_for_timeout(800)
    ok(True,f'{W} forgot pw: h2={pg.locator(".auth h2").all_inner_texts()} toast={toast()}')
    pg.screenshot(path=f'/tmp/lt/fp_{W}.png')
    # admin
    pg.goto(U+'#admin');pg.wait_for_timeout(1000)
    pg.fill('#apw','bad');pg.keyboard.press('Enter');pg.wait_for_timeout(800)
    ok(True,f'{W} admin wrong toast={toast()}')
    pg.fill('#apw','TestAdmin-123');pg.keyboard.press('Enter');pg.wait_for_timeout(1500)
    ok(pg.locator('#lo').count()==1,f'{W} admin login hash={pg.evaluate("location.hash")}')
    (pg.click('#lo') if pg.locator('#lo').count() else None);pg.wait_for_timeout(1000)
    pg.goto(U+'#login');pg.wait_for_timeout(800);pg.screenshot(path=f'/tmp/lt/login_{W}.png')
    ok(not errs,f'{W} page errors {errs}')
    ctx.close()
  b.close()

