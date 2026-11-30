import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright
srv, base = T.local_server()
captured = {'storage': None, 'row': None}
with sync_playwright() as p:
    br = p.chromium.launch(); ctx = br.new_context(viewport={'width':390,'height':844}, is_mobile=True, has_touch=True, locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA, service_workers='block')
    def handle(route, request):
        u = request.url
        if '/storage/v1/object/sky-photos/' in u and request.method == 'POST':
            captured['storage'] = {'url': u, 'len': len(request.post_data or b''), 'ct': request.headers.get('content-type')}
            route.fulfill(status=200, content_type='application/json', body='{"Key":"x"}')
        elif '/rest/v1/sky_photos' in u and request.method == 'POST':
            captured['row'] = json.loads(request.post_data)
            route.fulfill(status=201, content_type='application/json', body=json.dumps([{**captured['row'], 'created_at':'2026-12-01T00:00:00Z'}]))
        else:
            route.continue_()
    ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
    pg = ctx.new_page()
    pg.route('https://plwiefzmfqsfsriohzpd.supabase.co/**', handle)
    errs=[]
    pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
    pg.goto(base+'/mobile.html#mysky', wait_until='load'); pg.wait_for_timeout(3500)
    print('shared src', pg.evaluate("()=>[...document.querySelectorAll('#msGrid .ms-card img')].map(i=>i.getAttribute('src')).filter(s=>s.includes('supabase'))"))
    print('open form')
    pg.evaluate("()=>{const w=document.getElementById('bwWelcome'); if(w) w.remove(); const s=document.getElementById('bwSplash'); if(s) s.remove();}")
    pg.click('[data-ms-new]'); pg.wait_for_timeout(600)
    # 파일 선택 (실제 사진)
    pg.set_input_files('#msFile', str(pathlib.Path('/workspace/astronomy-site/assets/mysky/sample-moon.jpg')))
    pg.wait_for_timeout(1500)
    pg.fill('#msTitle','테스트 제목'); pg.fill('#msTarget','달'); pg.fill('#msPlace','서울')
    pg.click('#msSubmit'); pg.wait_for_timeout(2500)
    print('errs', errs[:3])
    print('captured', {k: (v if k!='storage' else v) for k,v in captured.items()})
    print('count', pg.evaluate("()=>(document.querySelector('#msCount')||{}).textContent"))
    ctx.close(); br.close()
srv.shutdown()
