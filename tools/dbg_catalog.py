import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright
srv, base = T.local_server()
with sync_playwright() as p:
    br = p.chromium.launch(); ctx = br.new_context(viewport={'width':390,'height':844}, is_mobile=True, has_touch=True, locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA, service_workers='block')
    ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
    pg = ctx.new_page(); errs=[]
    pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
    pg.on('console', lambda m: errs.append('c:'+m.text[:150]) if m.type=='error' else None)
    pg.goto(base+'/mobile.html#catalog', wait_until='load'); pg.wait_for_timeout(3000)
    print('errs', errs[:3])
    print(pg.evaluate("""()=>{
      const cards=[...document.querySelectorAll('#c2grid .c2-card')];
      const grades=[...document.querySelectorAll('#c2grid .c2-grade')];
      return {cards:cards.length, grades:grades.length, sample: grades.slice(0,4).map(g=>g.textContent)};
    }"""))
    # 검색으로 외계행성/남반구 확인
    print(pg.evaluate("""()=>{
      const G=window.OneulBam.obsGrade;
      return {
        m45: G({t:'OCl',m:1.2,s:150,dec:24.1}),
        m57: G({t:'PN',m:8.8,s:1.4,dec:33}),
        m51: G({t:'G',m:8.4,s:11,dec:47.2}),
        south: G({t:'G',m:9,s:5,dec:-70}),
        exo: G({t:'exo',m:13,s:0,dec:10})
      };
    }"""))
    ctx.close(); br.close()
srv.shutdown()
