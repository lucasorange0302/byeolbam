import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright
srv, base = T.local_server()
with sync_playwright() as p:
    br = p.chromium.launch(); ctx = br.new_context(viewport={'width':390,'height':844}, is_mobile=True, has_touch=True, locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA, service_workers='block')
    ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
    pg = ctx.new_page(); msgs=[]
    pg.on('console', lambda m: msgs.append(m.type+':'+m.text[:200]))
    pg.on('pageerror', lambda e: msgs.append('pageerror:'+str(e)[:200]))
    pg.goto(base+'/mobile.html#board', wait_until='load'); pg.wait_for_timeout(3000)
    print([m for m in msgs if 'error' in m or 'warn' in m][:5])
    print(pg.evaluate("""async()=>{
      const u='https://plwiefzmfqsfsriohzpd.supabase.co/rest/v1/board_posts?select=id,created_at,category,title,body,nick,likes&order=created_at.desc&limit=20&offset=0';
      try{ const r=await fetch(u,{headers:{apikey:'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InBsd2llZnptZnFzZnNyaW9oenBkIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTU4NzIzMDEsImV4cCI6MjExMTQ0ODMwMX0.YAIBoLDJXtyMeLP_m1EaoSkPgBakinksFDrDEL1mIJM',Authorization:'Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InBsd2llZnptZnFzZnNyaW9oenBkIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTU4NzIzMDEsImV4cCI6MjExMTQ0ODMwMX0.YAIBoLDJXtyMeLP_m1EaoSkPgBakinksFDrDEL1mIJM'}});
        const t=await r.text(); return r.status+' '+t.slice(0,200); }catch(e){ return 'ERR '+e.message; }
    }"""))
    print('rows', pg.evaluate("()=>window.ShareBoard.rows().length"))
    ctx.close(); br.close()
srv.shutdown()
