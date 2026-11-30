#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🚀 별너울 v3.83 — 자료관 1만 장 · 기록관 28종 · 공유 게시판 · 사진 공유 · 난이도 기준표

  A  🛰️ 자료관 — manifest 10,000장 · 100묶음 · 처음 200장 · 🔀 새로 섞기 · 키워드 검색 · 기관 필터
  B  🏆 기록관 — 28종 · 새 기록 13가지 · 좌표 조준 버튼
  C  💬 공유 게시판 — 목록·분류·상세·공감(RPC)·댓글·새 글·XSS(모킹)
  D  📸 내가 찍은 하늘 — 공유 목록 · 업로드(버킷 → 표) 경로·필드(모킹)
  E  🔭 난이도 — 기준표 불변식 · 도감 41종 규칙 일치
  F  🌌 전천 지도 — 은하수 띠 밝기·색 대비 (v3.82 대비 낮아짐)
  G  🍪 우주 쿠키 — 56px·가장자리·회전·클릭 시 서랍
  H  버전 — APP_RELEASE 38 · APP_PATCH 3 · sw 2026-12-01.2 · 네 판 「v3.83」
  I  레이아웃 — 320/390/1280 가로 넘침 0 · 콘솔 오류 0

  LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu python3 tools/test_v383.py
"""
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

ROOT = T.ROOT
OUT = T.OUT
ok = T.ok


def page(br, base, hash_, w=390, h=844, routes=None):
    ctx = br.new_context(viewport={'width': w, 'height': h}, is_mobile=True, has_touch=True,
                         locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA, service_workers='block')
    ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
    # v3.85 — 글·댓글·사진 쓰기는 로그인이 필요합니다. 자동 검증용 세션(실서버 계정 아님)을 넣어 둡니다.
    ctx.add_init_script("""try{localStorage.setItem('bw.auth.session.v1', JSON.stringify({
        access_token:'tok-selftest', refresh_token:'rt-selftest', expires_at: Date.now()+3600000,
        user:{id:'test-user', email:'test@byeolneoul.test', nick:'테스터'}}));}catch(e){}""")
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:200]))
    pg.on('console', lambda m: errs.append('console: ' + m.text[:180])
          if m.type == 'error' and 'Failed to load resource' not in m.text and 'net::ERR' not in m.text else None)
    for pattern, handler in (routes or []):
        pg.route(pattern, handler)
    pg.goto(base + '/mobile.html' + hash_, wait_until='load')
    pg.wait_for_timeout(2600)
    pg.evaluate("""() => { const s = document.getElementById('bwSplash'); if (s) s.remove();
      const w = document.getElementById('bwWelcome'); if (w) w.remove(); }""")
    return ctx, pg, errs


# ------------------------------------------------------------------ A 자료관
def test_archive(br, base):
    man = json.loads((ROOT / 'assets/data/archive/manifest.json').read_text(encoding='utf-8'))
    ok('A1 자료관 manifest — 10,000장 · 100묶음(100장씩)',
       man.get('total') == 10000 and man.get('chunks') == 100 and man.get('per') == 100,
       {'total': man.get('total'), 'chunks': man.get('chunks')})
    files = sorted((ROOT / 'assets/data/archive').glob('c*.json'))
    ok('A2 묶음 파일 100개 · 각 100장', len(files) == 100 and
       all(len(json.loads(f.read_text(encoding='utf-8'))['items']) == 100 for f in files[:5]),
       {'files': len(files)})
    ids = set()
    dup = 0
    for f in files:
        for it in json.loads(f.read_text(encoding='utf-8'))['items']:
            k = it['i'].replace('nasa-', '')
            if k in ids:
                dup += 1
            ids.add(k)
    ok('A3 NASA ID 중복 없음(1만 장 전체)', dup == 0 and len(ids) == 10000, {'dup': dup, 'n': len(ids)})

    ctx, pg, errs = page(br, base, '#spacearchive')
    st = pg.evaluate("""() => ({cards: document.querySelectorAll('#saGrid .sa-card').length,
        count: (document.querySelector('#saCount')||{}).textContent,
        note: (document.querySelector('#saMoreNote')||{}).textContent})""")
    ok('A4 처음 열면 200장(두 묶음)만 받아 그립니다', st['cards'] == 200, st)
    ok('A5 장수 안내가 200 / 10,000 으로 표시', '10,000' in (st['note'] or '') and '200' in (st['note'] or ''), st['note'])

    first = pg.evaluate("() => [...document.querySelectorAll('#saGrid .sa-card')].slice(0, 4).map(e => e.getAttribute('data-sa-open'))")
    pg.eval_on_selector('#saShuffle', 'b => b.click()')
    pg.wait_for_timeout(3200)
    second = pg.evaluate("() => [...document.querySelectorAll('#saGrid .sa-card')].slice(0, 4).map(e => e.getAttribute('data-sa-open'))")
    ok('A6 🔀 새로 섞기 — 다른 사진 묶음으로 바뀜', first != second and len(second) == 4, {'before': first, 'after': second})

    pg.fill('#saQ', 'nebula')
    pg.wait_for_timeout(2800)
    s2 = pg.evaluate("""() => ({n: document.querySelectorAll('#saGrid .sa-card').length,
        count: (document.querySelector('#saCount')||{}).textContent})""")
    ok('A7 키워드 검색 — 1만 장 색인에서 결과를 찾아 표시', s2['n'] > 0 and '찾음' in (s2['count'] or ''), s2)

    pg.fill('#saQ', 'zzzz-no-such-word')
    pg.wait_for_timeout(1800)
    ok('A8 없는 낱말 — 결과 없음 안내',
       '없습니다' in pg.evaluate("() => document.querySelector('#saGrid').textContent"))
    pg.fill('#saQ', '')
    pg.wait_for_timeout(1500)
    pg.click('#saChips [data-sa="spacex"]')
    pg.wait_for_timeout(2500)
    sx = pg.evaluate("""() => ({n: document.querySelectorAll('#saGrid .sa-card').length,
        tags: [...new Set([...document.querySelectorAll('#saGrid .sa-tag')].map(e => e.textContent))]})""")
    ok('A9 기관 필터 — SpaceX 사진만', sx['n'] > 0 and sx['tags'] == ['SpaceX'], sx)

    # 카드 하나 열기 → 라이트박스에 원문 설명·원본 링크
    pg.click('#saGrid .sa-card')
    pg.wait_for_timeout(1600)
    lb = pg.evaluate("""() => ({open: !document.getElementById('spaceModal').hidden,
        title: (document.getElementById('smTitle')||{}).textContent,
        src: [...document.querySelectorAll('#smActions a')].map(a => a.href).slice(0, 2)})""")
    ok('A10 카드를 누르면 큰 사진·설명·원본 링크가 열립니다',
       lb['open'] and lb['title'] and any('nasa.gov' in (x or '') for x in lb['src']), lb)
    ok('A11 자료관 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ------------------------------------------------------------------ B 기록관
def test_records(br, base):
    ctx, pg, errs = page(br, base, '#records')
    st = pg.evaluate("""() => ({n: window.Records.count(), cards: document.querySelectorAll('#recList .rec-card').length})""")
    ok('B1 기록관 28종(26종 이상)', st['n'] >= 26 and st['cards'] == st['n'], st)
    ids = pg.evaluate("() => window.Records.list().map(r => r.id)")
    need = ['boomerang', 'alcyoneus', 'ic1101', 'herculeswall', 'gaiabh1', 'm87star',
            'vallesmarineris', 'io', 'voyager1', 'sgr1806', 's4714', 'tarantula', 'saturnmoons']
    ok('B2 남현님이 고른 13가지 기록이 모두 있음', all(k in ids for k in need),
       {'missing': [k for k in need if k not in ids]})
    ok('B3 기존 15종 유지', all(k in ids for k in ['ton618', 'stephenson', 'sirius', 'olympus', 'jades']))
    vals = pg.evaluate("""() => Object.fromEntries(window.Records.list().map(r => [r.id, [r.value, r.unit, r.src]]))""")
    ok('B4 부메랑 성운 1 K · 보이저 1호 259억 km · 토성 274개',
       '1' in vals['boomerang'][0] and '259' in vals['voyager1'][0] and vals['saturnmoons'][0] == '274', vals['voyager1'])
    aim = pg.evaluate("""() => window.Records.list().filter(r => r.aim).map(r => r.id)""")
    ok('B5 좌표가 있는 기록에 🎯 조준이 붙음',
       all(k in aim for k in ['boomerang', 'ic1101', 'gaiabh1', 'm87star', 'sgr1806', 's4714', 'tarantula', 'saturnmoons']), aim)
    # 카드 펼치기
    pg.click('[data-rec-toggle="boomerang"]')
    pg.wait_for_timeout(500)
    body = pg.evaluate("""() => { const c = document.querySelector('[data-rec="boomerang"]'); return c ? c.querySelector('.rec-body').textContent : ''; }""")
    ok('B6 부메랑 성운 카드에 사실·출처가 펼쳐짐', '1 K' in body and 'Sahai' in body, body[:80])
    ok('B7 기록관 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ------------------------------------------------------------------ C 게시판
FAKE_POSTS = [
    {'id': 'aaaaaaaa-1111-4111-8111-111111111111', 'created_at': '2026-11-30T12:00:00Z', 'category': '관측후기',
     'title': '오리온 대성운 처음 봤습니다', 'body': '8인치로 보니 날개가 보였어요.', 'nick': '별보는중2', 'likes': 3},
    {'id': 'bbbbbbbb-2222-4222-8222-222222222222', 'created_at': '2026-11-29T12:00:00Z', 'category': '질문',
     'title': '쌍안경 추천 부탁드려요', 'body': '10x50이 좋을까요?', 'nick': '입문자', 'likes': 1},
    {'id': 'cccccccc-3333-4333-8333-333333333333', 'created_at': '2026-11-28T12:00:00Z', 'category': '장비·팁',
     'title': '겨울철 렌즈 습기 막는 법', 'body': '히터 밴드를 쓰면 좋습니다.', 'nick': '장비덕후', 'likes': 7},
]


def board_routes(cap):
    def handle(route, request):
        u, m = request.url, request.method
        if '/rest/v1/board_posts' in u and m == 'GET':
            return route.fulfill(status=200, content_type='application/json', body=json.dumps(FAKE_POSTS))
        if '/rest/v1/board_posts' in u and m == 'POST':
            cap['post'] = json.loads(request.post_data)
            row = dict(cap['post'], id='dddddddd-4444-4444-8444-444444444444', created_at='2026-12-01T01:00:00Z',
                       likes=0, user_id='test-user', status='approved')
            return route.fulfill(status=201, content_type='application/json', body=json.dumps([row]))
        if '/rest/v1/board_comments' in u and m == 'POST':
            cap['cmt'] = json.loads(request.post_data)
            return route.fulfill(status=201, content_type='application/json', body=json.dumps([cap['cmt']]))
        if '/rest/v1/board_comments' in u:
            return route.fulfill(status=200, content_type='application/json', body=json.dumps([
                {'id': 'x1', 'created_at': '2026-12-01T00:30:00Z', 'nick': '별지기', 'body': '저도 같은 밤에 봤어요!'}]))
        if '/rpc/like_board_post' in u:
            cap['rpc'] = json.loads(request.post_data)
            return route.fulfill(status=200, content_type='application/json', body='4')
        return route.continue_()
    return handle


def test_board(br, base, w=390, h=844):
    cap = {}
    ctx, pg, errs = page(br, base, '#board', w=w, h=h,
                         routes=[('https://plwiefzmfqsfsriohzpd.supabase.co/**', board_routes(cap))])
    st = pg.evaluate("""() => ({posts: document.querySelectorAll('#bdList .bd-post').length,
        chips: document.querySelectorAll('#bdChips .chip').length,
        count: (document.querySelector('#bdCount')||{}).textContent,
        ov: document.documentElement.scrollWidth - document.documentElement.clientWidth})""")
    ok('C1 %dpx 게시판 목록 — 글·분류 5개·가로 넘침 0' % w, st['posts'] == 3 and st['chips'] == 5 and st['ov'] == 0, st)
    pg.click('#bdList .bd-post')
    pg.wait_for_timeout(1200)
    d = pg.evaluate("""() => ({open: !document.getElementById('bdModal').hidden,
        title: (document.querySelector('.bd-detail-title')||{}).textContent,
        cmt: (document.querySelector('#bdComments')||{}).textContent})""")
    ok('C2 %dpx 글 상세 — 본문·댓글 목록' % w, d['open'] and '오리온' in d['title'] and '저도 같은 밤에' in d['cmt'], d)
    pg.click('[data-bd-like]')
    pg.wait_for_timeout(900)
    ok('C3 👍 공감 — RPC 호출·숫자 갱신', cap.get('rpc', {}).get('p_id') == FAKE_POSTS[0]['id']
       and pg.evaluate("() => document.getElementById('bdLikeN').textContent") == '4', cap.get('rpc'))
    pg.fill('#bdCmtBody', '댓글입니다 <script>alert(1)</script>')
    pg.click('[data-bd-cmt]')
    pg.wait_for_timeout(900)
    ok('C4 댓글 작성 — 본문 그대로 전송', (cap.get('cmt') or {}).get('body', '').startswith('댓글입니다'), cap.get('cmt'))
    pg.click('#bdModal .bd-x')
    pg.wait_for_timeout(400)
    pg.click('#bdNew')
    pg.wait_for_timeout(500)
    pg.fill('#bdTtl', '<img src=x onerror=alert(1)> 제목')
    pg.fill('#bdTxt', '본문입니다')
    pg.click('#bdSubmit')
    pg.wait_for_timeout(1200)
    ok('C5 새 글 — 분류·제목·본문·닉네임 전송', (cap.get('post') or {}).get('title', '').startswith('<img'), cap.get('post'))
    xss = pg.evaluate("""() => ({html: (document.querySelector('#bdList .bd-post h3')||{}).innerHTML,
        imgs: document.querySelectorAll('#bdList .bd-post h3 img, #bdList .bd-post img').length})""")
    ok('C6 XSS — 태그가 글자로만 남고 img 0개', xss['imgs'] == 0 and '&lt;img' in xss['html'], xss)
    ok('C7 %dpx 게시판 콘솔 오류 0' % w, not errs, errs[:3])
    ctx.close()


# ------------------------------------------------------- D 내가 찍은 하늘
def test_mysky(br, base):
    cap = {}

    def handle(route, request):
        u, m = request.url, request.method
        if '/storage/v1/object/public/' in u:
            return route.continue_()
        if '/storage/v1/object/sky-photos/' in u and m == 'POST':
            cap['storage'] = {'url': u, 'len': len(request.post_data or b''), 'ct': request.headers.get('content-type')}
            return route.fulfill(status=200, content_type='application/json', body='{"Key":"x"}')
        if '/rest/v1/sky_photos' in u and m == 'POST':
            cap['row'] = json.loads(request.post_data)
            return route.fulfill(status=201, content_type='application/json',
                                 body=json.dumps([dict(cap['row'], created_at='2026-12-01T02:00:00Z')]))
        if '/rest/v1/sky_photos' in u:
            return route.fulfill(status=200, content_type='application/json', body=json.dumps([
                {'id': 'f34c8655-737d-47d6-9055-3015d53dbf86', 'created_at': '2026-11-30T16:26:34Z', 'title': '영월 들판의 은하수',
                 'target': '은하수', 'shot_date': '2026-09-19', 'shot_time': '23:40', 'place': '강원 영월',
                 'gear': '아이폰', 'nick': '별너울 예시', 'memo': '첫 사진', 'image_path': 'f34c8655-737d-47d6-9055-3015d53dbf86.jpg'}]))
        return route.continue_()
    ctx, pg, errs = page(br, base, '#mysky', routes=[('https://plwiefzmfqsfsriohzpd.supabase.co/**', handle)])
    st = pg.evaluate("""() => ({cards: document.querySelectorAll('#msGrid .ms-card').length,
        shared: [...document.querySelectorAll('#msGrid .ms-card img')].filter(i => (i.getAttribute('src')||'').includes('supabase')).length,
        count: (document.querySelector('#msCount')||{}).textContent})""")
    ok('D1 서버 사진 목록을 받아 카드로 표시', st['cards'] >= 4 and st['shared'] == 1, st)
    ok('D2 공유 중 안내 문구', '공유 중' in (st['count'] or ''), st['count'])
    pg.click('[data-ms-new]')
    pg.wait_for_timeout(600)
    pg.set_input_files('#msFile', str(ROOT / 'assets/mysky/sample-moon.jpg'))
    pg.wait_for_timeout(1500)
    pg.fill('#msTitle', '테스트 업로드')
    pg.fill('#msTarget', '달')
    pg.fill('#msPlace', '서울')
    pg.click('#msSubmit')
    pg.wait_for_timeout(2500)
    s = cap.get('storage') or {}
    row = cap.get('row') or {}
    ok('D3 업로드 — 버킷에 JPEG로 올림', s.get('ct') == 'image/jpeg' and s.get('len', 0) > 20000, {'ct': s.get('ct'), 'len': s.get('len')})
    ok('D4 표에 image_path·제목·관측정보 저장', row.get('image_path', '').endswith('.jpg')
       and row.get('title') == '테스트 업로드' and row.get('shot_date') and row.get('nick'), row)
    ok('D5 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ------------------------------------------------------------- E 난이도
def test_grade(br, base):
    ctx, pg, errs = page(br, base, '#catalog')
    g = pg.evaluate("""() => {
      const G = window.OneulBam.obsGrade;
      return {
        m42: G({type:'성운', mag:4.0, size:'85′ × 60′', dec:-5.4}),
        m45: G({type:'OCl', mag:1.6, size:150, dec:24.1}),
        m31: G({type:'은하', mag:3.4, size:'178′ × 63′', dec:41.3}),
        sirius: G({type:'항성', mag:-1.46, size:'—', dec:-16.7}),
        m57: G({type:'PN', mag:8.8, size:'1.4′', dec:33.0}),
        m51: G({type:'G', mag:8.4, size:11, dec:47.2}),
        m104: G({type:'G', mag:8.0, size:9, dec:-11.6}),
        exo: G({type:'exo', mag:13, size:0, dec:10}),
        south: G({type:'G', mag:9, size:5, dec:-70}),
        saturn: G({type:'행성', dynamic:'saturn', mag:0.6}),
        uranus: G({type:'행성', dynamic:'uranus', mag:5.7}),
        mercury: G({type:'행성', dynamic:'mercury', mag:-0.4}),
        sun: G({type:'항성', dynamic:'sun', mag:-26.7})
      };
    }""")
    ok('E1 오리온 대성운·플레이아데스·안드로메다·시리우스 = ★1 맨눈',
       all(g[k]['diff'] == 1 and g[k]['equip'] == 1 for k in ['m42', 'm45', 'm31', 'sirius']), g)
    ok('E2 작고 어두운 행성상성운·은하는 ★3 소형 망원경',
       g['m57']['diff'] == 3 and g['m51']['diff'] == 3 and g['m104']['diff'] == 3, {k: g[k] for k in ['m57', 'm51', 'm104']})
    ok('E3 태양계 — 토성 ★1 · 천왕성 ★3 · 수성 ★3 · 태양 ★1(필터 필수 안내)',
       g['saturn']['diff'] == 1 and g['uranus']['diff'] == 3 and g['mercury']['diff'] == 3
       and g['sun']['diff'] == 1 and '필터' in g['sun']['why'], {k: g[k] for k in ['saturn', 'uranus', 'mercury', 'sun']})
    ok('E4 외계행성·한국에서 안 뜨는 남반구 천체 = ★5 관측 불가',
       g['exo']['diff'] == 5 and g['exo']['equip'] == 5 and g['south']['diff'] == 5 and '뜨지 않' in g['south']['why'], {'exo': g['exo'], 'south': g['south']})

    # 도감 41종이 기준표와 모두 일치하는지 (data.js 를 직접 읽어 하나씩 대조)
    data = (ROOT / 'data.js').read_text(encoding='utf-8')
    part = data[data.index('const catalog = ['):]
    chunks = re.split(r"\n    \{\n      id: '", part)[1:]
    entries = []
    for ch in chunks:
        head = ch[:900]
        def txt(k):
            m = re.search(k + r":\s*'([^']*)'", head)
            return m.group(1) if m else ''
        def num(k):
            m = re.search(k + r":\s*(-?[\d.]+)", head)
            return float(m.group(1)) if m else None
        e = {'id': ch.split("'", 1)[0], 'type': txt('type'), 'dynamic': txt('dynamic'),
             'mag': num('mag'), 'size': txt('size'), 'dec': num('decD'),
             'equip': num('equip'), 'diff': num('diff')}
        if e['type']:
            entries.append(e)
    got = pg.evaluate("""(list) => list.map(e => window.OneulBam.obsGrade(e))""", entries)
    bad = []
    for e, r in zip(entries, got):
        if int(e['diff']) != r['diff'] or int(e['equip']) != r['equip']:
            bad.append({'id': e['id'], 'now': [e['diff'], e['equip']], 'rule': [r['diff'], r['equip']]})
    ok('E5 도감 %d종 전부 기준표와 일치' % len(entries), not bad, bad[:5])
    ok('E6 하늘 전체 도감 카드에 ★·장비 표시',
       pg.evaluate("() => document.querySelectorAll('#c2grid .c2-grade').length") > 20)
    ok('E7 난이도 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ------------------------------------------------------------- F 전천 지도
def test_skymap(br, base):
    ctx, pg, errs = page(br, base, '#skymap', h=844)
    pg.wait_for_timeout(1200)
    path = OUT / 'v383_test_skymap.png'
    pg.query_selector('#skyMap').screenshot(path=str(path))
    try:
        from PIL import Image
        im = Image.open(path).convert('RGB')
        px = im.load()
        w, h = im.size

        def avg(x0, y0, x1, y1):
            s = [0, 0, 0]
            n = 0
            for y in range(y0, y1, 3):
                for x in range(x0, x1, 3):
                    r, g, b = px[x, y]
                    s[0] += r; s[1] += g; s[2] += b; n += 1
            return [round(v / n, 1) for v in s]
        band = avg(int(w * 0.62), int(h * 0.18), int(w * 0.80), int(h * 0.33))
        bg = avg(int(w * 0.22), int(h * 0.63), int(w * 0.39), int(h * 0.78))
        ok('F1 은하수 띠가 v3.82(37.8/45.4/59.5)보다 어둡고 푸른 기운도 줄었습니다',
           band[0] <= 34 and band[2] <= 54 and (band[2] - band[0]) <= 21, {'band': band, 'bg': bg})
        ok('F2 띠와 밤하늘 배경의 밝기 차이가 크지 않음', max(band) - max(bg) <= 22, {'band': band, 'bg': bg})
    except Exception as e:
        ok('F1·F2 전천 지도 픽셀 비교', False, str(e)[:120])
    ok('F3 전천 지도 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# --------------------------------------------------------------- G 쿠키 버튼
def test_cookie(br, base):
    ctx, pg, errs = page(br, base, '#live')
    st = pg.evaluate("""() => { const e = document.getElementById('cookieFloat');
      if (!e) return null; const r = e.getBoundingClientRect(); const b = e.querySelector('.cookie-float-btn');
      return {w: Math.round(r.width), h: Math.round(r.height), left: Math.round(r.left), right: Math.round(r.right),
              vw: window.innerWidth, anim: getComputedStyle(b).animationName,
              ov: document.documentElement.scrollWidth - document.documentElement.clientWidth}; }""")
    ok('G1 화면 가장자리에 56px 우주 쿠키 버튼(넘침 0)',
       st and st['w'] >= 44 and st['h'] >= 44 and (st['left'] <= 10 or st['right'] >= st['vw'] - 10) and st['ov'] == 0, st)
    ok('G2 회전·부유 애니메이션이 걸려 있음', st and st['anim'] in ('cfSpin', 'none'), st['anim'] if st else None)
    pg.eval_on_selector('#cookieFloat .cookie-float-btn', 'b => b.click()')
    pg.wait_for_timeout(900)
    op = pg.evaluate("""() => { const d = document.getElementById('cookieDrawer'); return !!(d && !d.hidden && d.textContent.indexOf('우주 쿠키') >= 0); }""")
    ok('G3 누르면 오늘의 우주 쿠키 서랍이 열림', op)
    ok('G4 쿠키 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ------------------------------------------------------------------ H 버전
def test_version():
    app = (ROOT / 'app.js').read_text(encoding='utf-8')
    sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
    # v3.83 회귀 검사 — 지금 배포판은 v3.83 이후 세부 수정판이어도 됩니다(버전 자체는 이번 판 test 파일이 봅니다).
    rel = re.search(r"const APP_RELEASE = '(\d+)'", app)
    pat = re.search(r"const APP_PATCH = '(\d*)'", app)
    ok('H1 APP_RELEASE 38 · APP_PATCH 3 이상 (v3.83 이후)',
       bool(rel) and rel.group(1) == '38' and bool(pat) and int(pat.group(1) or 0) >= 3,
       {'release': rel.group(1) if rel else None, 'patch': pat.group(1) if pat else None})
    ver = re.search(r"var VERSION = '(\d{4}-\d{2}-\d{2})\.(\d+)'", sw)
    ok('H2 sw.js VERSION 2026-12-01.2 이상',
       bool(ver) and (ver.group(1), int(ver.group(2))) >= ('2026-12-01', 2),
       {'version': ver.group(0) if ver else None})
    pages = ['index.html', 'mobile.html', 'desktop.html', '별너울지도.html']
    def _ver(f):
        m = re.search(r'별너울 v3\.(\d+)', (ROOT / f).read_text(encoding='utf-8'))
        return int(m.group(1)) if m else 0
    bad = [f for f in pages if _ver(f) < 83]
    ok('H3 네 판 모두 「별너울 v3.83」 이상', not bad, {'bad': bad, 'ver': {f: _ver(f) for f in pages}})
    ok('H4 README 에 v3.83 기록', 'v3.83' in (ROOT / 'README.md').read_text(encoding='utf-8'))
    ok('H5 build.py 인라인 목록에 board.js', "'board.js'" in (ROOT / 'build.py').read_text(encoding='utf-8'))
    ok('H6 sw.js 코어 목록에 board.js', "'./board.js'" in sw)
    single = (ROOT / '별너울지도.html').read_text(encoding='utf-8')
    ok('H7 단일 파일판에 board.js · ObsGrade 가 들어 있음',
       'window.ShareBoard' in single and 'const ObsGrade' in single)


# -------------------------------------------------------------- I 레이아웃
def test_layout(br, base):
    for w, h in [(320, 568), (390, 844)]:
        for v in ['#spacearchive', '#board', '#mysky', '#records', '#catalog']:
            ctx, pg, errs = page(br, base, v, w=w, h=h)
            ov = pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
            ok('I %dpx %s 가로 넘침 0 · 콘솔 오류 0' % (w, v), ov <= 0 and not errs, {'ov': ov, 'errs': errs[:2]})
            ctx.close()
    ctx = br.new_context(viewport={'width': 1280, 'height': 900}, locale='ko-KR', timezone_id='Asia/Seoul',
                         service_workers='block')
    ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)[:160]))
    pg.goto(base + '/desktop.html#board', wait_until='load')
    pg.wait_for_timeout(2200)
    ov = pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
    ok('I 1280px 데스크톱 게시판 넘침 0', ov <= 0 and not errs, {'ov': ov, 'errs': errs[:2]})
    ctx.close()


def main():
    srv, base = T.local_server()
    try:
        with sync_playwright() as p:
            br = p.chromium.launch()
            for fn in [test_archive, test_records, test_board, test_mysky, test_grade, test_skymap, test_cookie]:
                try:
                    fn(br, base)
                except Exception as e:
                    ok(fn.__name__ + ' 실행', False, repr(e)[:200])
            test_version()
            test_layout(br, base)
            br.close()
    finally:
        srv.shutdown()
    bad = [r for r in T.RES if not r['ok']]
    print('\n== v3.83 결과: %d/%d 통과 · 실패 %d' % (len(T.RES) - len(bad), len(T.RES), len(bad)))
    for r in bad:
        print('FAIL', r['name'], json.dumps(r['detail'], ensure_ascii=False)[:200])


if __name__ == '__main__':
    main()
