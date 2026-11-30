import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright
srv, base = T.local_server()
cap = {'post': None, 'cmt': None, 'rpc': None}
FAKE = [
    {'id':'aaaaaaaa-1111-4111-8111-111111111111','created_at':'2026-11-30T12:00:00Z','category':'관측후기','title':'오리온 대성운 처음 봤습니다','body':'8인치로 보니 날개가 보였어요.','nick':'별보는중2','likes':3},
    {'id':'bbbbbbbb-2222-4222-8222-222222222222','created_at':'2026-11-29T12:00:00Z','category':'질문','title':'쌍안경 추천 부탁드려요','body':'10x50이 좋을까요?','nick':'입문자','likes':1},
    {'id':'cccccccc-3333-4333-8333-333333333333','created_at':'2026-11-28T12:00:00Z','category':'장비·팁','title':'겨울철 렌즈 습기 막는 법','body':'히터 밴드를 쓰면 좋습니다.','nick':'장비덕후','likes':7},
]
def handle(route, request):
    u, m = request.url, request.method
    if '/rest/v1/board_posts' in u and m == 'GET':
        route.fulfill(status=200, content_type='application/json', body=json.dumps(FAKE)); return
    if '/rest/v1/board_posts' in u and m == 'POST':
        cap['post'] = json.loads(request.post_data)
        route.fulfill(status=201, content_type='application/json', body=json.dumps([{**cap['post'], 'id':'11111111-1111-4111-8111-111111111111','created_at':'2026-12-01T01:00:00Z','likes':0}]))
    elif '/rest/v1/board_comments' in u and m == 'POST':
        cap['cmt'] = json.loads(request.post_data)
        route.fulfill(status=201, content_type='application/json', body=json.dumps([{**cap['cmt'],'id':'c1','created_at':'2026-12-01T01:01:00Z'}]))
    elif '/rpc/like_board_post' in u:
        cap['rpc'] = json.loads(request.post_data)
        route.fulfill(status=200, content_type='application/json', body='5')
    else:
        route.continue_()
with sync_playwright() as p:
    br = p.chromium.launch()
    for w,h in [(390,844),(320,568)]:
        ctx = br.new_context(viewport={'width':w,'height':h}, is_mobile=True, has_touch=True, locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA, service_workers='block')
        ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
        pg = ctx.new_page(); errs=[]
        pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
        pg.on('console', lambda m: errs.append('c:'+m.text[:160]) if m.type=='error' else None)
        pg.route('https://plwiefzmfqsfsriohzpd.supabase.co/**', handle)
        pg.goto(base+'/mobile.html#board', wait_until='load'); pg.wait_for_timeout(3200)
        pg.evaluate("()=>{const s=document.getElementById('bwSplash');if(s)s.remove();const w=document.getElementById('bwWelcome');if(w)w.remove();}")
        print(w, 'errs', errs[:3])
        print(w, pg.evaluate("()=>({posts:document.querySelectorAll('#bdList .bd-post').length, count:(document.querySelector('#bdCount')||{}).textContent, chips:document.querySelectorAll('#bdChips .chip').length, overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth})"))
        # 상세 열기
        pg.click('#bdList .bd-post'); pg.wait_for_timeout(1500)
        print(w, 'modal', pg.evaluate("()=>({open:!document.getElementById('bdModal').hidden, title:(document.querySelector('.bd-detail-title')||{}).textContent, cmts:(document.querySelector('#bdComments')||{}).textContent.slice(0,40)})"))
        pg.click('[data-bd-like]'); pg.wait_for_timeout(800)
        print(w, 'like ->', pg.evaluate("()=>(document.getElementById('bdLikeN')||{}).textContent"), cap['rpc'])
        pg.fill('#bdCmtBody','테스트 댓글 <script>'); pg.click('[data-bd-cmt]'); pg.wait_for_timeout(900)
        print(w, 'cmt', cap['cmt'])
        pg.click('#bdModal .bd-x'); pg.wait_for_timeout(400)
        # 새 글
        pg.click('#bdNew'); pg.wait_for_timeout(500)
        pg.fill('#bdTtl','새 글 제목 <img src=x onerror=alert(1)>'); pg.fill('#bdTxt','본문입니다'); pg.click('#bdSubmit'); pg.wait_for_timeout(1200)
        print(w, 'post', cap['post'])
        print(w, 'xss', pg.evaluate("()=>({html:document.querySelector('#bdList .bd-post h3').innerHTML.slice(0,80), imgs:document.querySelectorAll('#bdList .bd-post h3 img').length})"))
        ctx.close()
    br.close()
srv.shutdown()
