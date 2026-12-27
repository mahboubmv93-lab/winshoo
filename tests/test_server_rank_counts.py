"""Country list = every registered player, cafe list = cafe members, member counts update live.
Run:  MIN_GAME_MINUTES=0 ADMIN_PASSWORD=TestAdmin-123 DATA_DIR=/tmp/wsdata PORT=3100 node server/server.js
"""
# 6 players: 4 join cafe A (1 never played), 2 not members; country list = all registered, cafe list = members
import random
from playwright.sync_api import sync_playwright
U='http://localhost:3100/';R=random.randint(1000,8999);P=[]
def chk(c,m):
    print(('  ok  ' if c else 'FAIL  ')+m)
    if not c:P.append(m)
def st(pg): return pg.evaluate("fetch('/api/state').then(r=>r.json())")
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome')
    def pg(w=1280):
        c=b.new_context(viewport={'width':w,'height':900});x=c.new_page();x.set_default_timeout(8000);return x
    w=lambda x,ms=700:x.wait_for_timeout(ms)
    cf=pg();cf.goto(U+'#signup');w(cf,800);cf.click('[data-role=c]')
    for k,v in [('#c1','حسن کافه‌دار'),('#c2',f'کافه شمارش {R}'),('#c3','تهران'),('#c4','خیابان'),('#c5',f'0913{R}101'),('#c6','pass1234'),('#c7','pass1234')]:cf.fill(k,v)
    cf.click('#fc button');w(cf,1200);cid=st(cf)['session']['id']
    ad=pg();ad.goto(U+'#admin');w(ad,800);ad.fill('#apw','TestAdmin-123');ad.click('#adf button');w(ad,1000);ad.goto(U+'#admin-cafes');w(ad,700);ad.click(f'[data-cok="{cid}"]');w(ad,1000)
    uid=next(c['uid'] for c in st(ad)['state']['cafes'] if c['id']==cid)
    pls=[]
    for i,n in enumerate(['آرش یک','بابک دو','پویا سه','تینا چهار','ژاله پنج','سینا شش']):
        x=pg(390);x.goto(U+'#signup');w(x,800);x.click('[data-role=p]')
        for k,v in [('#u1',n),('#u2',f'0914{R}{i:03d}'),('#u3','تهران'),('#u4','pass1234'),('#u5','pass1234')]:x.fill(k,v)
        x.click('#fu button');w(x,1200);pls.append(x)
    for x in pls[:4]:
        x.goto(U+'#me-settings');w(x,900);x.click('#myc');x.type('#myc',uid,delay=10);w(x,400)
        if x.locator('#mycs .pkit').count():x.locator('#mycs .pkit').first.dispatch_event('mousedown')
        w(x,1300)
    S=st(ad)['state'];tot=len(S['players']);mem=len([q for q in S['players'] if q.get('myCafe')==cid])
    chk(mem==4,f'4 members saved ({mem})')
    x=pls[0];x.reload();w(x,1200);x.goto(U+'#me-rank');w(x,900)
    rows_c=x.locator('table tbody tr').count();t1=x.inner_text('#app')
    x.goto(U+'#me-rank-cafe');w(x,900);rows_m=x.locator('table tbody tr').count();t2=x.inner_text('#app')
    print('total',tot,'country rows',rows_c,'cafe rows',rows_m)
    chk(rows_c==min(tot,100),'country list has every registered player')
    chk(rows_m==4,'cafe list has the 4 members')
    # live count: a 5th player joins; the cafe panel updates without reload
    cf.goto(U+'#cafe');w(cf,300);cf.reload();w(cf,1200)
    before=cf.inner_text('.ptiles')
    y=pls[4];y.goto(U+'#me-settings');w(y,900);y.click('#myc');y.type('#myc',uid,delay=10);w(y,400)
    if y.locator('#mycs .pkit').count():y.locator('#mycs .pkit').first.dispatch_event('mousedown')
    w(y,1500);cf.wait_for_timeout(10000);after=cf.inner_text('.ptiles')
    print(before.replace('\n',' | '));print(after.replace('\n',' | '))
    chk('۵' in after.split('بازیکنان عضو')[0][-6:] or ('۴' in before and '۵' in after),'cafe panel member count updated live')
    cf.goto(U+'#cafes');w(cf,900);chk('بازیکنان عضو' in cf.inner_text('#app'),'cafes page shows member column')
print('PROBLEMS',P)
