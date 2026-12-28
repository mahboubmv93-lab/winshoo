"""A host whose game start is refused by the server (player busy) is not left with a game that exists only in the browser.
Run:  MIN_GAME_MINUTES=0 ADMIN_PASSWORD=TestAdmin-123 DATA_DIR=/tmp/wsdataX PORT=3100 node server/server.js
"""
import random
from playwright.sync_api import sync_playwright
U = 'http://localhost:3100/'
P = []
R = random.randint(100, 999)
def chk(c, m):
    print(('  ok  ' if c else 'FAIL  ') + m)
    if not c: P.append(m)
def st(pg): return pg.evaluate("fetch('/api/state').then(r=>r.json())")
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome')
    errs = []
    def ctx(w=1280):
        c = b.new_context(viewport={'width': w, 'height': 900}); pg = c.new_page(); pg.set_default_timeout(8000)
        pg.on('pageerror', lambda e: errs.append(str(e))); return pg
    w = lambda pg, ms=600: pg.wait_for_timeout(ms)
    pl = ctx(); pl.goto(U + '#signup'); w(pl, 900); pl.click('[data-role=p]'); w(pl, 200)
    pl.fill('#u1', 'کیان مشغول'); pl.fill('#u2', f'0912777{R}1'); pl.fill('#u3', 'تهران'); pl.fill('#u4', 'pass1234'); pl.fill('#u5', 'pass1234'); pl.click('#fu button'); w(pl, 1200)
    pid = st(pl)['session']['id']
    def host(name, ph):
        hp = ctx(); hp.goto(U + '#signup'); w(hp, 900); hp.click('[data-role=h]'); w(hp, 200)
        hp.fill('#g1', name); hp.fill('#g2', ph); hp.fill('#g3', 'تهران'); hp.fill('#g6', 'pass1234'); hp.fill('#g7', 'pass1234'); hp.click('#fh button:not(.pkit)'); w(hp, 1500)
        return hp
    ha = host('گرداننده اول', f'0912888{R}1'); hb = host('گرداننده دوم', f'0912888{R}2')
    # host A starts a game with the player
    ha.goto(U + '#host'); w(ha, 800); ha.click('[data-q=bazpors]'); ha.click('#qs'); w(ha, 400); ha.click('[data-n="10"]'); w(ha, 300)
    ha.fill('[data-r="0"]', pid); ha.click('#nx'); w(ha, 2000)
    chk(st(ha)['state']['live'].get(st(ha)['session']['id']) is not None, 'host A game is live on the server')
    # host B's page does not know yet and starts with the same player: the server refuses
    hb.goto(U + '#host'); w(hb, 800); hb.click('[data-q=bazpors]'); hb.click('#qs'); w(hb, 400); hb.click('[data-n="10"]'); w(hb, 300)
    hb.fill('[data-r="0"]', pid); w(hb, 200)
    hb.evaluate("""()=>{const B=window.__WSB,S=B.S,W=B.W,hid=S.session.id;
      W.dealt=dealRoles(S.scen.find(x=>x.id==='bazpors'),Array.from({length:10},(_,i)=>i?{pid:null,name:'بازیکن '+i}:{pid:'%s',name:'کیان'}));
      W.step=4;W.startedAt=Date.now();W.picked=[];W.masks=W.dealt.map(d=>({role:d.role,team:d.team}));S.live[hid]=W;B.save();B.render()}""" % pid)
    w(hb, 3000)
    hid_b = st(hb)['session']['id']
    chk(st(hb)['state']['live'].get(hid_b) is None, 'server refused host B game')
    wb = hb.evaluate("(()=>{const W=window.__WSB.W;return W?{step:W.step,started:!!W.startedAt}:null})()")
    chk(not wb or (wb['step'] == 2 and not wb['started']) , f'host B is back on the players step, not a fake running game {wb}')
    chk(hb.evaluate("!window.__WSB.S.live[window.__WSB.S.session.id]"), 'host B browser has no live game')
    hb.goto(U + '#host'); w(hb, 800); hb.evaluate("window.__T=[];new MutationObserver(()=>document.querySelectorAll('[class*=toast]').forEach(t=>t.textContent&&window.__T.push(t.textContent))).observe(document.body,{subtree:true,childList:true,characterData:true})")
    hb.click('[data-q=bazpors]'); hb.click('#qs'); w(hb, 600)
    T = hb.evaluate("window.__T.join('|')")
    chk('در جریان' not in T and hb.locator('[data-n="10"]').count() > 0, f'host B can start a new game {T!r}')
    # an unstarted leftover entry never blocks
    hb.goto(U + '#host'); w(hb, 600)
    hb.evaluate("(()=>{const B=window.__WSB,S=B.S;S.live[S.session.id]={step:2,scen:'bazpors',n:10,rows:[]}})()")
    hb.click('[data-q=bazpors]'); hb.click('#qs'); w(hb, 600)
    chk(hb.locator('[data-n="10"]').count() > 0 and hb.evaluate("window.__WSB.W.step") == 2, 'a leftover unstarted game does not block quick start')
    # host A can still cancel and finish normally
    ha.click('#cg'); w(ha, 300); ha.click('#cgy'); w(ha, 1500)
    chk(st(ha)['state']['live'].get(st(ha)['session']['id']) is None, 'host A cancels the game')
    print('PAGE ERRORS', errs); print('PROBLEMS', P)
