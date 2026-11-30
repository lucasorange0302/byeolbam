import pathlib, json, time
from playwright.sync_api import sync_playwright
URL = pathlib.Path('/workspace/astronomy-site/별밤지도.html').as_uri()
OUT = pathlib.Path('/workspace/work')
errors=[]
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport={'width':1280,'height':900})
    pg.on('console', lambda m: errors.append(m.text) if m.type=='error' else None)
    pg.on('pageerror', lambda e: errors.append('pageerror: '+str(e)))
    pg.goto(URL); pg.wait_for_timeout(2200)
    for code in ['NGC4565','M101']:
        pg.evaluate("""(c) => { const i=document.getElementById('c2q'); i.value=c; i.dispatchEvent(new Event('input',{bubbles:true})); }""", code)
        pg.wait_for_timeout(700)
        pg.evaluate("""(c) => { const e=document.querySelector('#c2grid [data-c2="'+c+'"]'); if(e) e.click(); }""", code)
        t0=time.time(); st={}
        for _ in range(25):
            pg.wait_for_timeout(1000)
            st=pg.evaluate("""() => { const f=document.querySelector('#smPhoto .catphoto'); const img=document.querySelector('#smPhoto img');
              return {s:f&&f.getAttribute('data-state'), w:img?img.naturalWidth:0, title:document.querySelector('#smPhoto .cp-title')?.textContent,
                      credit:document.querySelector('#smPhoto .cp-credit')?.textContent}; }""")
            if st.get('s') in ('ready','fallback'): break
        print(code, json.dumps(st, ensure_ascii=False), round(time.time()-t0,1),'s')
        if code=='NGC4565': pg.screenshot(path=str(OUT/'modal-ngc4565.png'))
        pg.evaluate("document.querySelector('#spaceModal .sm-close').click()")
        pg.wait_for_timeout(300)
    b.close()
print('errors:', errors)
