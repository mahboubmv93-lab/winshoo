from playwright.sync_api import sync_playwright
import time
U=''+__import__('os').environ.get('WINSHOO_URL','file://'+__import__('os').path.abspath(__import__('os').path.join(__import__('os').path.dirname(__file__),'..','index.html')))+'';K='winclub-demo-v15'
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome')
    pg=b.new_page(viewport={'width':1280,'height':900});pg.set_default_timeout(5000);pg.clock.install()
    err=[];pg.on('pageerror',lambda e:err.append(str(e)))
    pg.goto(U+'#home');pg.wait_for_timeout(500)
    ed=lambda js:pg.evaluate(f"(()=>{{const S=JSON.parse(localStorage.getItem('{K}'));{js};localStorage.setItem('{K}',JSON.stringify(S))}})()")
    get=lambda js:pg.evaluate(f"(()=>{{const S=JSON.parse(localStorage.getItem('{K}'));return {js}}})()")
    ed("S.hosts[1].subEnd=Date.now()-1000;S.hosts[1].freeUsed=2");pg.reload();pg.wait_for_timeout(300)
    # new player signup -> will be invited
    pg.goto(U+'#signup');pg.wait_for_timeout(200);pg.fill('#u1','بازیکن تازه');pg.fill('#u2','09125550001');pg.fill('#u3','شیراز');pg.fill('#u4','abc123');pg.fill('#u5','abc123');pg.click('#fu button');pg.wait_for_timeout(400)
    nid=get("S.players[S.players.length-1].id");print('new player',nid,pg.evaluate('location.hash'))
    ed("S.session=null");pg.reload();pg.wait_for_timeout(200);pg.goto(U+'#login');pg.wait_for_timeout(300)
    pg.click('[data-role=h]');pg.fill('#ph','09120000002');pg.fill('#pw','123456');pg.click('#fi button');pg.wait_for_timeout(400)
    print('free card',pg.locator('.card',has_text='وضعیت اشتراک').first.inner_text().replace('\n',' ')[:90])
    pg.click('[data-q=capo]');pg.click('#qs');pg.wait_for_timeout(300);pg.click('[data-n="10"]');pg.wait_for_timeout(200)
    pg.fill('[data-r="0"]',nid)
    pg.click('#nx');pg.wait_for_timeout(300)
    for i in range(10):pg.locator('[data-mk]').first.click();pg.wait_for_timeout(200);pg.click('#mcl');pg.wait_for_timeout(120)
    pg.click('#nx');pg.wait_for_timeout(300)
    roles=get("S.live[S.hosts[1].id].dealt.map(d=>d.role).sort().join(',')");print('capo10',roles)
    pg.clock.fast_forward('31:00');pg.wait_for_timeout(300);pg.click('#nx');pg.wait_for_timeout(300)
    pg.click('[data-win=mafia]');pg.click('#fin');pg.wait_for_timeout(400)
    print('freeUsed',get("S.hosts[1].freeUsed"),'qs disabled',pg.goto(U+'#host') and pg.locator('#qs').is_disabled())
    pg.goto(U+'#host-new');pg.wait_for_timeout(300);print('new page',pg.locator('h2').first.inner_text())
    print('invite',get(f"(S.invites||[]).filter(i=>i.pid==='{nid}').map(i=>i.cafe||i.hostId).join(',')"))
    # ban player then try login
    ed(f"S.session=null;S.players.find(p=>p.id==='{nid}').banned=true");pg.reload();pg.wait_for_timeout(200);pg.goto(U+'#login');pg.wait_for_timeout(300)
    pg.click('[data-role=p]');pg.fill('#ph','09125550001');pg.fill('#pw','abc123');pg.click('#fi button');pg.wait_for_timeout(400)
    print('banned login hash',pg.evaluate('location.hash'))
    # back button
    ed("S.session={type:'admin',id:'admin',name:'مدیر کل'}");pg.reload();pg.wait_for_timeout(200);pg.goto(U+'#admin');pg.wait_for_timeout(300)
    pg.goto(U+'#admin-hosts');pg.wait_for_timeout(200);pg.goto(U+'#admin-games');pg.wait_for_timeout(200)
    print('bar',pg.inner_text('.backbar').replace('\n',' | '));pg.click('#bkb');pg.wait_for_timeout(300);print('after back',pg.evaluate('location.hash'))
    pg.goto(U+'#admin');pg.wait_for_timeout(200);print('overview bar',pg.inner_text('.backbar').replace('\n',' | '))
    pg.goto(U+'#u/'+nid);pg.wait_for_timeout(200);print('pub bar',pg.inner_text('.backbar').replace('\n',' | '))
    print('ERR',err)
