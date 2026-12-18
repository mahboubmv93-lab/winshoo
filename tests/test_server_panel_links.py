from playwright.sync_api import sync_playwright
U='http://localhost:3100/'
def signup(pg,role,ph):
  pg.goto(U+'#signup');pg.wait_for_timeout(700);pg.click(f'[data-role="{role}"]');pg.wait_for_timeout(300)
  if role=='p':
    pg.fill('#u1','مریم احمدی');pg.fill('#u2',ph);pg.fill('#u3','تهران');pg.fill('#u4','pass123');pg.fill('#u5','pass123');pg.click('#fu button.btn.p')
  elif role=='h':
    pg.fill('#g1','علی رضایی');pg.fill('#g2',ph);pg.fill('#g3','اهواز');pg.check('#g5');pg.fill('#g6','pass123');pg.fill('#g7','pass123');pg.click('#fh button.btn.p')
  else:
    for i,v in zip(range(1,8),['رضا محمدی','کافه '+ph[-4:],'اهواز','خیابان یک',ph,'pass123','pass123']):pg.fill(f'#c{i}',v)
    pg.click('#fc button.btn.p')
  pg.wait_for_timeout(1500)
with sync_playwright() as p:
  b=p.chromium.launch(executable_path='/usr/bin/google-chrome')
  for W in [1280,390]:
    for role,ph,start in [('p','0912000%04d'%W,'me'),('h','0913000%04d'%W,'host'),('c','0914000%04d'%W,'cafe'),('a',None,'admin')]:
      ctx=b.new_context(viewport={'width':W,'height':800});pg=ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
      if role=='a':
        pg.goto(U+'#admin');pg.wait_for_timeout(800);pg.fill('#apw','TestAdmin-123');pg.keyboard.press('Enter');pg.wait_for_timeout(1500)
      else: signup(pg,role,ph)
      pg.goto(U+'#'+start);pg.wait_for_timeout(1000)
      # avatar
      a=pg.locator('header a.me, #hd a.me, a.me')
      if a.count():
        a.first.click();pg.wait_for_timeout(800)
        print(W,role,'avatar ->',pg.evaluate('location.hash'),'logged',pg.locator('#lo').count()>0)
      else: print(W,role,'no avatar link')
      # collect hrefs in header + sidebar
      pg.goto(U+'#'+start);pg.wait_for_timeout(800)
      hrefs=pg.evaluate("[...document.querySelectorAll('header a[href^=\"#\"], aside a[href^=\"#\"], .side a[href^=\"#\"]')].map(a=>a.getAttribute('href'))")
      hrefs=list(dict.fromkeys(hrefs))
      bad=[]
      for h in hrefs:
        pg.goto(U+'#'+start);pg.wait_for_timeout(300);pg.evaluate("document.getElementById('layer').innerHTML=''")
        loc=pg.locator(f'a[href="{h}"]:visible')
        if not loc.count():continue
        try: loc.first.click(timeout=4000)
        except Exception as e: bad.append((h,'noclick'));continue
        pg.wait_for_timeout(500)
        txt=pg.evaluate("document.querySelector('#app')?.innerText.slice(0,60)||''")
        if pg.locator('#lo').count()==0 or 'ابتدا وارد شوید' in txt: bad.append((h,pg.evaluate('location.hash')))
      print(W,role,'links',len(hrefs),'bad',bad,'errs',errs[:2])
      ctx.close()
  b.close()
