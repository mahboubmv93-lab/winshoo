from playwright.sync_api import sync_playwright
import json,re
U=''+__import__('os').environ.get('WINSHOO_URL','file://'+__import__('os').path.abspath(__import__('os').path.join(__import__('os').path.dirname(__file__),'..','index.html')))+'';K='winclub-demo-v15'
FA=str.maketrans('۰۱۲۳۴۵۶۷۸۹٬,','0123456789  ')
num=lambda t:int(re.sub(r'\D','',t.translate(FA)) or 0)
MX={'best':70,'analyst':40,'plan':40,'fact':40,'team':30,'pop':30,'good':30,'active':30,'doctor':20,'sniper':20,'detective':20,'bazpors':20}
def calc(S):
    st={p['id']:{'games':0,'wins':0,'pts':0,'cafes':{}} for p in S['players']}
    for g in S['games']:
        for pl in g['players']:
            s=st.get(pl['pid'])
            if not s:continue
            won=pl['team']==g['winner'];d=150 if won else 30
            for k in (g.get('medals') or {}).get(pl['pid'],[]):d+=MX.get(k,0)
            s['games']+=1;s['wins']+=won;s['pts']+=d
            c=s['cafes'].setdefault(g['cafe'],{'games':0,'pts':0});c['games']+=1;c['pts']+=d
    for a in S.get('awards',[]):pass
    return st
problems=[]
def chk(c,msg):
    if not c:problems.append(msg);print('  FAIL',msg)
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome')
    pg=b.new_page(viewport={'width':1280,'height':900});pg.set_default_timeout(6000);pg.clock.install()
    err=[];pg.on('pageerror',lambda e:err.append(str(e)))
    pg.goto(U+'#home');pg.wait_for_timeout(800)
    S0=pg.evaluate(f"JSON.parse(localStorage.getItem('{K}'))")
    busy={d.get('pid') for g in (S0.get('live') or {}).values() for d in g.get('dealt',[])}
    ids=[x['id'] for x in S0['players'] if x['id'] not in busy][:10]
    h1=S0['hosts'][0];cafe0=next((c for c in S0['cafes'] if c['id']==h1.get('cafeId')),None)
    print('host',h1['name'],h1.get('cafeId'),'likes',h1.get('likes',0),'cafe likes',cafe0 and cafe0.get('likes',0))
    # login host
    pg.goto(U+'#login');pg.wait_for_timeout(200);pg.click('[data-role=h]');pg.fill('#ph','09120000001');pg.fill('#pw','123456');pg.click('#fi button');pg.wait_for_timeout(400)
    pg.click('[data-q=bazpors]');pg.click('#qs');pg.wait_for_timeout(300);pg.click('[data-n="10"]');pg.wait_for_timeout(200)
    for i,pid in enumerate(ids):pg.fill(f'[data-r="{i}"]',pid)
    pg.click('#nx');pg.wait_for_timeout(300)
    chk(pg.locator('[data-mk]').count()==10,'10 masks')
    for i in range(10):pg.locator('[data-mk]').first.click();pg.wait_for_timeout(250);pg.click('#mcl');pg.wait_for_timeout(150)
    pg.click('#nx');pg.wait_for_timeout(300)
    live=pg.evaluate(f"JSON.parse(localStorage.getItem('{K}')).live")
    chk(h1['id'] in live,'live game saved')
    dealt=live[h1['id']]['dealt']
    roles=sorted(d['role'] for d in dealt);print('roles10',roles)
    chk('تک‌تیرانداز' not in roles,'bazpors 10 has no sniper')
    pg.clock.fast_forward('31:00');pg.wait_for_timeout(300);pg.click('#nx');pg.wait_for_timeout(300)
    pg.click('[data-win=city]');pg.click('[data-pk=best]');pg.click('[data-pv="best:0"]');pg.wait_for_timeout(150)
    pg.locator('[data-om=analyst]').click();pg.wait_for_timeout(150);pg.click('[data-pv="opl:1"]');pg.wait_for_timeout(150)
    pg.click('#fin');pg.wait_for_timeout(500)
    S1=pg.evaluate(f"JSON.parse(localStorage.getItem('{K}'))")
    g=S1['games'][-1]
    chk(len(S1['games'])==len(S0['games'])+1,'game saved')
    chk(h1['id'] not in (S1.get('live') or {}),'live cleared')
    chk(g['cafeId']==h1.get('cafeId'),'game cafeId')
    p0,p1=g['players'][0]['pid'],g['players'][1]['pid']
    chk(g['medals'].get(p0)==['best'],'best medal stored');chk(g['medals'].get(p1)==['analyst'],'analyst stored')
    E0,E1=calc(S0),calc(S1)
    for pl in g['players']:
        d=E1[pl['pid']]['pts']-E0[pl['pid']]['pts'];exp=(150 if pl['team']=='city' else 30)+(70 if pl['pid']==p0 else 0)+(40 if pl['pid']==p1 else 0)
        chk(d==exp,f"xp delta {pl['name']} {d}!={exp}")
    # notifications / rate cards
    chk(all(any(n['to']==pid for n in S1['notif'][-20:]) for pid in ids),'notifs for all players')
    chk(sum(1 for r in S1['rates'] if r.get('gameId')==g['id'] or r.get('g')==g['id'])>=1 or len(S1['rates'])>len(S0['rates']),'rate requests created')
    pg.click('#lo')
    # public pages & leaderboards vs calc
    order=sorted(E1.keys(),key=lambda k:(-E1[k]['pts'],-E1[k]['wins'],E1[k]['games']));pts=[(E1[k]['pts'],k) for k in order]
    for pid in [p0,p1,ids[5]]:
        pg.goto(U+'#u/'+pid);pg.wait_for_timeout(300)
        tiles=pg.locator('.ptiles .pt b').all_inner_texts()
        e=E1[pid];nat=[k for _,k in pts].index(pid)+1
        chk(num(tiles[0])==e['games'],f'pub games {pid}');chk(num(tiles[1])==e['wins'],f'pub wins {pid}');chk(num(tiles[3])==e['pts'],f'pub xp {pid} {num(tiles[3])} vs {e["pts"]}')
        chk(num(tiles[4])==nat,f'pub nat rank {pid} {num(tiles[4])} vs {nat}')
        home=max(e['cafes'].items(),key=lambda x:x[1]['games'])[0]
        cr=sorted(((v['cafes'][home]['pts'],k) for k,v in E1.items() if home in v['cafes']),reverse=True);cr=[k for _,k in cr].index(pid)+1
        chk(num(tiles[5])==cr,f'pub cafe rank {pid} {num(tiles[5])} vs {cr}')
        pub=pg.inner_text('.pub')
        if pid==p0:chk('بهترین بازیکن' in pub,'best medal on public page')
        if pid==p1:chk('تحلیل' in pub,'analyst medal on public page')
    pg.goto(U+'#players');pg.wait_for_timeout(400)
    row=pg.locator(f'tr:has(a[href="#u/{p0}"])').first.inner_text()
    chk(str(E1[p0]['pts']) in row.translate(FA).replace(' ',''),f'leaderboard xp p0: {row}')
    first=pg.locator('table tbody tr').first.locator('a').first.get_attribute('href')
    chk(first=='#u/'+pts[0][1],f'leaderboard #1 {first} vs {pts[0][1]}')
    # hosts & cafes counts
    hg=sum(1 for x in S1['games'] if x['hostId']==h1['id'])
    pg.goto(U+'#g/'+h1['uid']);pg.wait_for_timeout(300);t=pg.inner_text('#app')
    chk(f'{hg}' in t.translate(FA),f'host page games {hg}')
    cg=sum(1 for x in S1['games'] if x.get('cafeId')==h1.get('cafeId'))
    pg.goto(U+'#cafes');pg.wait_for_timeout(300)
    if cafe0:
        row=pg.locator('tr',has_text=cafe0['name']).first.inner_text().translate(FA)
        chk(str(cg) in row,f'cafes table games {cg}: {row[:120]}')
    # player rates host -> likes
    pl=next(x for x in S1['players'] if x['id']==ids[0])
    pg.goto(U+'#login');pg.wait_for_timeout(200);pg.click('[data-role=p]');pg.fill('#ph',pl['phone']);pg.fill('#pw','123456');pg.click('#fi button');pg.wait_for_timeout(400)
    n=pg.locator('[data-rate][data-ok="1"]').count();print('rate cards',n)
    if n:pg.locator('[data-rate][data-ok="1"]').first.click();pg.wait_for_timeout(300)
    S2=pg.evaluate(f"JSON.parse(localStorage.getItem('{K}'))")
    print('likes',[(h['name'],h.get('likes',0)) for h in S2['hosts'][:3]],'cafe',[(c['name'],c.get('likes',0)) for c in S2['cafes'] if c['id']==h1.get('cafeId')])
    pg.click('#lo')
    # link crawl per role
    def out():
        pg.evaluate(f"(()=>{{const S=JSON.parse(localStorage.getItem('{K}'));S.session=null;localStorage.setItem('{K}',JSON.stringify(S))}})()");pg.goto(U+'#home');pg.reload();pg.wait_for_timeout(300)
    def crawl(tag,start):
        seen=set();q=[start];bad=[]
        while q and len(seen)<120:
            r=q.pop(0)
            if r in seen:continue
            seen.add(r);pg.goto(U+r);pg.wait_for_timeout(180)
            t=pg.inner_text('body')
            if re.search(r'undefined|NaN|\[object|null\b',t):bad.append(r+':'+re.search(r'.{0,30}(undefined|NaN|\[object|null\b).{0,20}',t).group(0))
            for h in pg.eval_on_selector_all('a[href^="#"]','e=>e.map(a=>a.getAttribute("href"))'):
                if h and h!='#' and h not in seen and not h.startswith('#mobile') and not h.startswith('#demo') and h not in('#login','#signup'):q.append(h)
        print(tag,'visited',len(seen),'bad',bad[:8]);return bad
    bad=crawl('public','#home')
    pg.goto(U+'#demo-player');pg.wait_for_timeout(400);bad+=crawl('player','#me');out()
    pg.goto(U+'#demo-host');pg.wait_for_timeout(400);bad+=crawl('host','#host');out()
    pg.goto(U+'#login');pg.wait_for_timeout(200);pg.click('[data-role=c]');pg.fill('#ph','09130000001');pg.fill('#pw','123456');pg.click('#fi button');pg.wait_for_timeout(400);bad+=crawl('cafe','#cafe');out()
    pg.goto(U+'#admin');pg.fill('#apw','admin');pg.click('#adf button');pg.wait_for_timeout(300);bad+=crawl('admin','#admin')
    for x in bad:problems.append('bad text '+x)
    print('PROBLEMS',problems);print('ERR',err)
