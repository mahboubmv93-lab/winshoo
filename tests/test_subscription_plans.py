from playwright.sync_api import sync_playwright
import json
U=''+__import__('os').environ.get('WINSHOO_URL','file://'+__import__('os').path.abspath(__import__('os').path.join(__import__('os').path.dirname(__file__),'..','index.html')))+'';K='winclub-demo-v15'
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome');pg=b.new_page(viewport={'width':1280,'height':900})
    err=[];pg.on('pageerror',lambda e:err.append(str(e)))
    pg.goto(U+'#demo-host');pg.wait_for_timeout(600)
    def setH(**kw):
        pg.evaluate("([K,kw])=>{const S=JSON.parse(localStorage.getItem(K));Object.assign(S.hosts[0],kw);localStorage.setItem(K,JSON.stringify(S))}",[K,kw])
    import time
    now=int(time.time()*1000)
    setH(subEnd=now-1000,freeUsed=1);pg.goto(U+'#host');pg.reload();pg.wait_for_timeout(500)
    print('free',pg.locator('.card',has_text='وضعیت اشتراک').first.inner_text().replace('\n',' | ')[:200],'qs disabled',pg.locator('#qs').is_disabled())
    setH(freeUsed=3);pg.reload();pg.wait_for_timeout(500)
    print('used',pg.locator('#qs').is_disabled())
    pg.goto(U+'#host-new');pg.wait_for_timeout(400);print('new',pg.locator('h2').first.inner_text())
    pg.goto(U+'#host-sub');pg.wait_for_timeout(400)
    print('plans',pg.locator('.plans').inner_text().replace('\n',' | '))
    pg.locator('.plan').nth(2).click();pg.click('#pay');pg.wait_for_timeout(400)
    end=pg.evaluate("K=>JSON.parse(localStorage.getItem(K)).hosts[0].subEnd",K);print('days',round((end-now)/86400000))
    pg.screenshot(path='/tmp/winshoo-host-plans.jpg',type='jpeg',quality=80)
    m=b.new_page(viewport={'width':390,'height':844},device_scale_factor=2);m.goto(U+'#demo-host');m.wait_for_timeout(500);m.goto(U+'#host-sub');m.wait_for_timeout(500);m.screenshot(path='/tmp/winshoo-host-plans-mobile.jpg',type='jpeg',quality=80,full_page=True);print('mw',m.evaluate('document.documentElement.scrollWidth'))
    print(err)
