from playwright.sync_api import sync_playwright
import sys
U=''+__import__('os').environ.get('WINSHOO_URL','file://'+__import__('os').path.abspath(__import__('os').path.join(__import__('os').path.dirname(__file__),'..','index.html')))+''
R=['home','scenarios','players','hosts','cafes','contact','news','login','demo-host','host-new','host-scen','host-players','host-history','host-medals','host-cafe','host-sub','host-settings','host-support','demo-player','me','me-games','me-medals','me-settings','admin','admin-hosts','admin-players','admin-scen','admin-sms','admin-medals','admin-settings','admin-subs','admin-cafes','admin-games','admin-reports','cafe','ranks','g/'+'x','u/x']
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome')
    pg=b.new_page(viewport={'width':390,'height':844},device_scale_factor=1);err=[];pg.on('pageerror',lambda e:err.append(str(e)))
    pg.goto(U+'#home');pg.wait_for_timeout(300)
    for r in R:
        if r=='admin':
            pg.goto(U+'#admin');pg.wait_for_timeout(200)
            if pg.locator('#apw').count():pg.fill('#apw','admin');pg.click('#adf button');pg.wait_for_timeout(300)
        else:
            pg.goto(U+'#'+r);pg.wait_for_timeout(350)
        sw=pg.evaluate('document.documentElement.scrollWidth')
        wide=pg.evaluate("""[...document.querySelectorAll('#app *')].filter(e=>{const b=e.getBoundingClientRect();if(b.width==0)return false;let p=e.parentElement;while(p){const o=getComputedStyle(p).overflowX;if(o=='auto'||o=='scroll'||o=='hidden')return false;p=p.parentElement}return b.right>392||b.left<-2}).slice(0,3).map(e=>e.tagName+'.'+e.className.toString().slice(0,30))""")
        print(r,sw,wide)
        if len(sys.argv)>1:pg.screenshot(path=f'au_{r}.png',full_page=True)
    print('ERR',err)
