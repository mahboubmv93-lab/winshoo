from playwright.sync_api import sync_playwright
U=''+__import__('os').environ.get('WINSHOO_URL','file://'+__import__('os').path.abspath(__import__('os').path.join(__import__('os').path.dirname(__file__),'..','index.html')))+'';K='winclub-demo-v15'
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome')
    for w,n in [(1280,'d'),(390,'m')]:
        pg=b.new_page(viewport={'width':w,'height':900},device_scale_factor=1 if w>500 else 2)
        err=[];pg.on('pageerror',lambda e:err.append(str(e)))
        pg.goto(U+'#admin');pg.wait_for_timeout(400);pg.fill('#apw','admin');pg.click('#adf button');pg.wait_for_timeout(400)
        if n=='d':pg.screenshot(path='/tmp/winshoo-admin-overview.jpg',type='jpeg',quality=80,full_page=True)
        for t in ['admin-subs','admin-hosts','admin-players','admin-cafes','admin-games','admin-scen','admin-medals','admin-reports','admin-sms','admin-settings']:
            pg.goto(U+'#'+t);pg.wait_for_timeout(250)
            sw=pg.evaluate('document.documentElement.scrollWidth')
            if sw>w+2:print('OVERFLOW',t,sw)
        if n=='d':
            pg.goto(U+'#admin-subs');pg.wait_for_timeout(300)
            pg.click('[data-sok="R1"]');pg.wait_for_timeout(300)
            pg.click('[data-sno="R2"]');pg.wait_for_timeout(200);pg.fill('#snr','کد پیگیری پیدا نشد');pg.click('#snf button');pg.wait_for_timeout(300)
            pg.screenshot(path='/tmp/winshoo-admin-subs.jpg',type='jpeg',quality=80,full_page=True)
            S=pg.evaluate("K=>{const S=JSON.parse(localStorage.getItem(K));return [S.subReq.map(r=>r.id+':'+r.status+':'+(r.reason||'')),Math.round((S.hosts[1].subEnd-Date.now())/864e5),S.notif.filter(x=>x.to==='H3').map(x=>x.text)]}",K);print(S)
            # host H3 side: login as H3 and view sub page
            pg.goto(U+'#admin-players');pg.wait_for_timeout(200);pg.locator('[data-pban]').first.click();pg.wait_for_timeout(200)
            print('banned',pg.evaluate("K=>JSON.parse(localStorage.getItem(K)).players[0].banned",K))
            pg.goto(U+'#admin-games');pg.wait_for_timeout(300);print('live rows',pg.locator('[data-lcan]').count())
        print(n,err)
    # host submits a request
    pg=b.new_page(viewport={'width':1280,'height':900});err=[];pg.on('pageerror',lambda e:err.append(str(e)))
    pg.goto(U+'#demo-host');pg.wait_for_timeout(500);pg.goto(U+'#host-sub');pg.wait_for_timeout(300)
    pg.locator('.plan').nth(1).click();pg.click('#pay');pg.wait_for_timeout(300)
    print('host pending',pg.locator('.demo').first.inner_text()[:90])
    pg.screenshot(path='/tmp/winshoo-host-sub-pending.jpg',type='jpeg',quality=80)
    print(err)
