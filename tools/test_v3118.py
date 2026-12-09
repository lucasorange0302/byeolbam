#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🧹 PARALLAX v3.118 — 대청소 + 업그레이드 검증

  A  파일 — sw 캐시 이름(parallax-)·옛 접두사 정리 · app v3.118 · deep 조회 순서 ·
             api/gaia diag·빈 결과 캐시 · dev 표본 필터 · README · 설명서
  B  네 판 — v3.118 표기 · 콘솔 오류 0
  C  사용 설명서 — 비밀번호 보기·찾기 · 라이브뷰에서 찾기 항목 · 개수(14·6·9)
  D  툴팁·첫 사용 안내 — 🎯 버튼 title · 한 번만 뜨는 안내 토스트 · 용어 통일
  E  검사 표본 — 합계에서 빠짐 · 안내 문구 · 지우기(DELETE) 요청
  F  기록 가드 — webdriver · Playwright UA · ?probe=1 은 남기지 않음, 보통 방문은 1행
  G  서비스 워커 — parallax- 캐시 생성 · 옛 byeolneoul- 캐시 삭제
  H  /api/gaia (실서버) — 200 · rel · diag 흔적 · 좌표 오류 400 field
  I  화면 — 360·390·768·1024·1280 넘침 0 · 스크린샷 2장

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3118.py
  실서버: python3 tools/test_v3118.py https://parallax-kr.vercel.app
"""
import json
import pathlib
import re
import sys
import urllib.error
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
import test_v3115 as V

from playwright.sync_api import sync_playwright

ok = T.ok
ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGES = ('index.html', 'mobile.html', 'desktop.html', '패럴랙스지도.html')
BASE = (sys.argv[1] if len(sys.argv) > 1 else '').rstrip('/')
LOCAL = (not BASE) or BASE.startswith('http://127.0.0.1') or BASE.startswith('http://localhost')
SHOT = pathlib.Path('/workspace/screenshots/v3118')
SHOT.mkdir(parents=True, exist_ok=True)

_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
_dev = (ROOT / 'dev.js').read_text(encoding='utf-8')
_deep = (ROOT / 'deep.js').read_text(encoding='utf-8')
_gaia = (ROOT / 'api' / 'gaia.js').read_text(encoding='utf-8')
_html = (ROOT / 'index.html').read_text(encoding='utf-8')
_rd = (ROOT / 'README.md').read_text(encoding='utf-8')
_swv = re.search(r"var VERSION = '([^']+)'", _sw).group(1)
_n = int(re.search(r"const APP_RELEASE = '(\d+)'", _app).group(1))
_p = int(re.search(r"const APP_PATCH = '(\d*)'", _app).group(1) or 0)
VER = 'PARALLAX v%d.%d' % (_n // 10, (_n % 10) * 10 + _p)
VER_RD = 'v%d.%d' % (_n // 10, (_n % 10) * 10 + _p)

UA_IPHONE = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
             '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
UA_IPAD = ('Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
           '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')

DISMISS = """() => {
  ['bwSplash','bwWelcome'].forEach(id => { const e = document.getElementById(id); if (e && e.parentNode) e.remove(); });
  document.querySelectorAll('.bww-back').forEach(e => e.remove());
  const ck = document.getElementById('cookieFloat'); if (ck) ck.style.display = 'none';
}"""

# 표본 행 — 관리자 SELECT 가 돌려줄 모양(오늘 12/9 KST 두 건 + 기능 한 건)
SAMPLE_VISITS = [
    {'created_at': '2026-12-09T11:02:00+00:00', 'device_type': 'mobile',
     'visitor_key': 'probe-v3115', 'session_id': 'probe-v3115-a'},
    {'created_at': '2026-12-09T11:03:00+00:00', 'device_type': 'desktop',
     'visitor_key': 'probe-v3116', 'session_id': 'probe-v3116-a'},
]
SAMPLE_EVENTS = [
    {'created_at': '2026-12-09T11:02:30+00:00', 'event_name': 'live', 'session_id': 'probe-v3115-a'},
]


def open_ctx(br, page_name, hash_=None, w=390, h=844, mobile=True, session=None,
             automate=False, ua=None, sw='block', query=''):
    ctx = br.new_context(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile,
                         locale='ko-KR', timezone_id='Asia/Seoul',
                         user_agent=ua or (UA_IPHONE if mobile else None),
                         service_workers=sw, device_scale_factor=1)
    init = ("try { localStorage.setItem('bw.welcome.seen','1');"
            " localStorage.setItem('bw.deepExt','0'); } catch (e) {}")
    if automate:
        init += " try { Object.defineProperty(navigator, 'webdriver', { get: () => false }); } catch (e) {}"
    if session is not None:
        s = dict(session)
        s['expires_at'] = 4102444800000
        init += " try { localStorage.setItem('bw.auth.session.v1', %s); } catch (e) {}" % json.dumps(json.dumps(s))
    ctx.add_init_script(init)
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:200]))
    pg.on('console', lambda m: errs.append('console: ' + m.text[:200])
          if m.type == 'error' and 'Failed to load resource' not in m.text
          and 'net::ERR' not in m.text else None)
    state = {'visits': [], 'writes': []}
    V.mocks(pg, state)
    pg.goto(BASE + '/' + page_name + '.html' + query + (('#' + hash_) if hash_ else ''), wait_until='load')
    pg.wait_for_timeout(1500)
    return ctx, pg, errs, state


def add_sample_routes(pg, hit):
    def h(route, request):
        url = request.url
        m = request.method
        if m == 'DELETE':
            hit['deleted'].append(url)
            return route.fulfill(status=200, content_type='application/json',
                                 body=json.dumps(SAMPLE_VISITS if 'site_visits' in url else SAMPLE_EVENTS))
        if 'or=' in url:
            hit['reads'].append(url)
            rows = SAMPLE_VISITS if 'site_visits' in url else SAMPLE_EVENTS
            return route.fulfill(status=200, content_type='application/json', body=json.dumps(rows))
        return route.fulfill(status=200, content_type='application/json', body='[]')
    pg.route('https://plwiefzmfqsfsriohzpd.supabase.co/rest/v1/site_visits*', h)
    pg.route('https://plwiefzmfqsfsriohzpd.supabase.co/rest/v1/site_events*', h)


def dev_open(pg, mobile=True):
    if mobile:
        pg.evaluate("() => { const b = document.getElementById('moreBtn') || document.querySelector('[data-open=\"more\"]'); if (b) b.click(); }")
        pg.wait_for_timeout(500)
        pg.evaluate("() => { const a = document.getElementById('moreDevLink'); if (a) a.click(); }")
    else:
        pg.evaluate("() => { const a = document.getElementById('moreDevLink'); if (a) a.click(); }")
    pg.wait_for_timeout(900)


def clean_txt(t):
    return re.sub(r'\s+', ' ', t or '')


_srv = _base = None


def run():
    global BASE, _srv
    if not BASE:
        _srv, BASE = T.local_server()
        print('local', BASE)
    # ------------------------------------------------------------------ A · 파일
    ok('A1 sw.js — 캐시 접두사 parallax- · VERSION 날짜.번호',
       "var CACHE_NS = 'parallax-'" in _sw and re.fullmatch(r'\d{4}-\d{2}-\d{2}\.\d+', _swv) is not None,
       _swv)
    ok('A2 sw.js — 옛 byeolneoul- 캐시도 activate 에서 삭제 · 코어에 mypage·hist·live-fav·live-find',
       'byeolneoul-' in _sw and 'LEGACY_PREFIX' in _sw and
       all("'./%s'" % f in _sw for f in ('mypage.js', 'hist.js', 'live-fav.js', 'live-find.js')))
    ok('A3 app.js — 판 표기 형식(배포마다 번호가 올라감)', bool(re.fullmatch(r'PARALLAX v3\.\d{2,3}', VER)), VER)

    # deep.js — 예전의 1.2초 병렬 VizieR 이 사라지고 실패 시에만 directCone
    ok('A4 deep.js — 조회 순서: 서버 우선 · directCone 은 실패 뒤에만',
       'function directCone(' in _deep and 'timer = setTimeout(startViz' not in _deep
       and 'apiCone(raDeg, decDeg, rDeg, max, sig, magMin, magMax).then' in _deep
       and 'if (res) return res;' in _deep)
    ok('A5 deep.js — rv 판 3118 · 별너울 캐시는 호환 때문에 유지(주석)',
       "GAIA_API_VER = '3118'" in _deep and "DISK_CACHE = 'byeolneoul-gaia-v1'" in _deep)

    ok('A6 api/gaia.js — diag · 빈 결과 1시간 캐시 · 400 field · Retry-After',
       'CACHE_EMPTY' in _gaia and 'diag' in _gaia and "field: badField" in _gaia
       and "'Retry-After': '20'" in _gaia and 'X-Gaia-Error' in _gaia)

    ok('A7 dev.js — 표본 접두사 · 필터 · 조정 · 지우기 · 기록 가드(UA·probe·스위치)',
       'SAMPLE_PREFIX' in _dev and 'function adjustStats' in _dev and 'function purgeSamples' in _dev
       and 'HeadlessChrome' in _dev and 'bw.dev.noTelemetry' in _dev and "'bw.dev.noTelemetry'" in _dev)

    ok('A8 README — %s 기록 · 검증 항목' % VER_RD, VER_RD in _rd and '검사 표본' in _rd)

    ok('A9 index.html — 설명서 비밀번호 보기·찾기 + 라이브뷰에서 찾기 항목 + 개수 14·6·9',
       '비밀번호 보기 · 찾기' in _html and '도감·기록관의 「라이브뷰에서 찾기」' in _html
       and '라이브 14 · 지도 6 · 공통 9' in _html, )
    ok('A10 설명서에 개발자 전용 창은 없음(관리자 전용 유지)',
       '개발자 전용 창' not in _html)
    for name in PAGES:
        txt = (ROOT / name).read_text(encoding='utf-8')
        ok('A11 %s — %s' % (name, VER), VER in txt)

    with sync_playwright() as pw:
        br = pw.chromium.launch()

        # ------------------------------------------------------------- B · 네 판
        for name, w, h, mob, ua in [('mobile.html', 390, 844, True, UA_IPHONE),
                                    ('desktop.html', 1280, 800, False, None)]:
            ctx, pg, errs, _ = open_ctx(br, name.replace('.html', ''), 'today', w, h, mob, ua=ua)
            ver = pg.evaluate("() => (document.getElementById('appVer')||{}).textContent || ''")
            ok('B %s — 앱 판 %s · 콘솔 오류 0' % (name, ver), VER in ver and not errs, {'ver': ver, 'errs': errs[:2]})
            ctx.close()

        # --------------------------------------------------------- C · 설명서
        ctx, pg, errs, _ = open_ctx(br, 'mobile', 'manual', 390, 844, True)
        man = pg.evaluate("""() => ({
          txt: (document.querySelector('#manual') || document.body).innerText.replace(/\\s+/g,' '),
          cats: [...document.querySelectorAll('#manual .op-cat-n')].map(e => e.textContent.trim()),
          ovf: Math.max(0, document.documentElement.scrollWidth - innerWidth)
        })""")
        ok('C1 설명서 — 비밀번호 보기·찾기 · 라이브뷰에서 찾기 · 로그인 안내',
           all(k in man['txt'] for k in ('비밀번호 보기 · 찾기', '라이브뷰에서 찾기', '로그인 · 마이페이지')), man['txt'][:160])
        ok('C2 설명서 — 조작 사전 개수 14 · 6 · 9', man['cats'] == ['14', '6', '9'], man['cats'])
        ok('C3 설명서 — 390 가로 넘침 0 · 콘솔 오류 0', man['ovf'] == 0 and not errs, {'ovf': man['ovf'], 'errs': errs[:2]})
        ctx.close()

        # ------------------------------------------------- D · 툴팁 · 첫 안내
        ctx, pg, errs, _ = open_ctx(br, 'mobile', 'catalog', 390, 844, True)
        pg.fill('#searchInput', 'M42')
        pg.wait_for_timeout(900)
        pg.evaluate("() => { const c = document.querySelector('#catalogGrid .obj-card'); if (c) c.click(); }")
        pg.wait_for_timeout(900)
        tip = pg.evaluate("""() => {
          const m = document.getElementById('modal');
          const b = m && [...m.querySelectorAll('[data-obj-aim],[data-card-aim],[data-aim]')].find(x => /라이브뷰에서 찾기/.test(x.textContent));
          return b ? { title: b.getAttribute('title') || '', text: b.textContent.trim() } : null; }""")
        ok('D1 도감 상세 — 「🎯 라이브뷰에서 찾기」 title 설명',
           bool(tip and '화살표' in tip['title'] and '찾기' in tip['text']), tip)
        pg.evaluate("""() => { const m = document.getElementById('modal');
          const b = m && [...m.querySelectorAll('[data-obj-aim],[data-card-aim],[data-aim]')].find(x => /라이브뷰에서 찾기/.test(x.textContent));
          if (b) b.click(); }""")
        pg.wait_for_timeout(3000)
        toast1 = pg.evaluate("() => (document.getElementById('toast')||{}).textContent || ''")
        ok('D2 첫 「찾기」 — 화살표 안내를 한 번 알려 줌',
           '화살표를 따라' in toast1 and '✕' in toast1, toast1)
        pg.evaluate("() => { const x = document.getElementById('liveGuideX'); if (x) x.click(); }")
        pg.wait_for_timeout(500)
        pg.evaluate("() => { const t = document.getElementById('toast'); if (t) t.textContent = ''; }")
        pg.evaluate("() => { try { OneulBam.aimRaDec(83.82, -5.39, 'M42'); } catch (e) {} }")
        pg.wait_for_timeout(3000)
        toast2 = pg.evaluate("() => (document.getElementById('toast')||{}).textContent || ''")
        hintFlag = pg.evaluate("() => localStorage.getItem('bw.aim.hint.v1')")
        ok('D3 두 번째부터는 같은 안내를 반복하지 않음(첫 안내 1회 표시 기록)',
           hintFlag == '1' and '화살표를 따라' not in toast2, {'toast': toast2, 'flag': hintFlag})
        ok('D4 툴팁 흐름 콘솔 오류 0', not errs, errs[:2])
        ctx.close()

        # ------------------------------------------------------- E · 검사 표본
        ctx, pg, errs, st = open_ctx(br, 'mobile', 'today', 390, 844, True,
                                     session=V.ADMIN, automate=True)
        hit = {'reads': [], 'deleted': []}
        add_sample_routes(pg, hit)
        dev_open(pg)
        pg.click('[data-dev-tab="stats"]')
        pg.wait_for_timeout(1600)
        smp = pg.evaluate("""() => { const b = document.getElementById('devBody');
          const t = b ? b.innerText.replace(/\\s+/g,' ') : '';
          const k = [...(b ? b.querySelectorAll('.dev-mini-kpi b') : [])].map(x => x.textContent.trim());
          return { txt: t, kpi: k, note: (b && b.querySelector('.dev-sample')) ? b.querySelector('.dev-sample').innerText.replace(/\\s+/g,' ') : '',
                   purge: !!(b && b.querySelector('#devSamplePurge')) }; }""")
        ok('E1 표본 2건을 합계에서 뺌 — 기간 64→62 · 오늘 13→11 · 누적 640→638',
           smp['kpi'][0] == '62' and smp['kpi'][2] == '11' and smp['kpi'][3] == '638', smp['kpi'])
        ok('E2 안내 — 「검사 표본 3건(방문 2 · 기능 1)」', '검사 표본 3건' in smp['note'] and '방문 2' in smp['note'], smp['note'])
        ok('E3 「표본 지우기」 버튼이 관리자에게만 보임', smp['purge'], smp)
        ok('E4 표본 행을 관리자 SELECT 로 읽음(or= 필터)', any('or=' in u for u in hit['reads']), hit['reads'][:1])
        pg.evaluate("() => { window.confirm = () => true; const b = document.getElementById('devSamplePurge'); if (b) b.click(); }")
        pg.wait_for_timeout(1200)
        ok('E5 「지우기」 — DELETE 요청 2표(site_visits·site_events)', len(hit['deleted']) == 2, hit['deleted'])
        ok('E6 표본 흐름 콘솔 오류 0', not errs, errs[:2])
        ctx.close()

        # ------------------------------------------------------ F · 기록 가드
        def visit_rows(state):
            return [x for x in state['writes'] if x['table'] == 'site_visits']

        ctx, pg, errs, st1 = open_ctx(br, 'mobile', 'today', 390, 844, True, session=V.MEMBER)
        pg.wait_for_timeout(700)
        ok('F1 Playwright(webdriver) — 방문을 남기지 않음', not visit_rows(st1), st1['writes'])
        ctx.close()

        ctx, pg, errs, st2 = open_ctx(br, 'mobile', 'today', 390, 844, True, session=V.MEMBER,
                                      automate=True, ua='Mozilla/5.0 AppleWebKit/537.36 Chrome/120 Playwright/1.4')
        pg.wait_for_timeout(700)
        ok('F2 Playwright UA(webdriver 지움) — 방문을 남기지 않음', not visit_rows(st2), st2['writes'])
        ctx.close()

        ctx, pg, errs, st3 = open_ctx(br, 'mobile', 'today', 390, 844, True, session=V.MEMBER,
                                      automate=True, query='?probe=1')
        pg.wait_for_timeout(700)
        ok('F3 ?probe=1 표식 — 방문을 남기지 않음', not visit_rows(st3), st3['writes'])
        ctx.close()

        ctx, pg, errs, st4 = open_ctx(br, 'mobile', 'today', 390, 844, True, session=V.MEMBER, automate=True)
        pg.wait_for_timeout(700)
        ok('F4 보통 방문 — site_visits 1행은 그대로', len(visit_rows(st4)) == 1, st4['writes'])
        ctx.close()

        # --------------------------------------------------- G · 서비스 워커
        ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                             user_agent=UA_IPHONE, service_workers='allow', locale='ko-KR',
                             timezone_id='Asia/Seoul')
        pg = ctx.new_page()
        pg.goto(BASE + '/index.html', wait_until='load')
        pg.wait_for_timeout(1200)
        cache = pg.evaluate("async () => await caches.keys()")
        ok('G1 서비스 워커 — 첫 방문에 parallax-core-%s 캐시 생성' % _swv,
           any(n == 'parallax-core-' + _swv for n in cache),
           cache)
        ok('G2 첫 방문 캐시에 옛 접두사(byeolneoul-)가 없음',
           not any(n.startswith('byeolneoul-core') for n in cache), cache)
        # 옛 캐시 정리 — 새 스크립트 주소(?v=)로 등록하면 install→activate 가 다시 돌아
        # KEEP 밖 캐시(옛 byeolneoul-*)를 지웁니다.
        pg.evaluate("""async () => {
          await caches.open('byeolneoul-legacy-test');
          await caches.open('byeolneoul-gaia-v1');
          await navigator.serviceWorker.register('sw.js?v=' + Date.now(), { scope: './' });
        }""")
        for _ in range(25):
            pg.wait_for_timeout(400)
            cache = pg.evaluate("async () => await caches.keys()")
            if 'byeolneoul-legacy-test' not in cache and any(n.startswith('parallax-core-') for n in cache):
                break
        ok('G3 옛 byeolneoul- 캐시는 activate 에서 삭제', 'byeolneoul-legacy-test' not in cache, cache)
        ok('G4 사용자가 받아 둔 Gaia 구역 캐시(byeolneoul-gaia-v1)는 남김',
           'byeolneoul-gaia-v1' in cache, cache)
        ctx.close()

        # ---------------------------------------------------- H · /api/gaia 실서버
        if not LOCAL and 'github.io' not in BASE:   # GitHub Pages 에는 /api/* 가 없습니다
            try:
                import ssl
                req = urllib.request.Request(BASE + '/api/gaia?ra=83.8221&dec=-5.3911&r=0.35&max=60&lo=14&hi=20.8&diag=1')
                with urllib.request.urlopen(req, timeout=25) as r:
                    body = json.loads(r.read().decode('utf-8'))
                    hdr = dict(r.headers)
                ok('H1 /api/gaia — 200 · rel DR4/DR3 · 별 %s개 · src' % body.get('n'),
                   body.get('rel') in ('DR4', 'DR3') and isinstance(body.get('stars'), list)
                   and hdr.get('X-Gaia-Release') == body.get('rel'), {'rel': body.get('rel'), 'src': body.get('src'), 'n': body.get('n')})
                ok('H2 diag=1 — 상류별 흔적(ms·ok) · 캐시 no-store',
                   isinstance(body.get('diag'), dict) and len(body['diag'].get('trace') or []) >= 1
                   and 'no-store' in (hdr.get('Cache-Control') or ''), body.get('diag'))
                req2 = urllib.request.Request(BASE + '/api/gaia?ra=999&dec=0')
                try:
                    urllib.request.urlopen(req2, timeout=15)
                    bad = {}
                except urllib.error.HTTPError as he:
                    bad = json.loads(he.read().decode('utf-8'))
                ok('H3 좌표 오류 — 400 · field=ra 안내', bad.get('field') == 'ra' and '적경' in bad.get('detail', ''), bad)
            except Exception as e:
                ok('H /api/gaia 점검', False, str(e)[:200])

        # --------------------------------------------------- K · AI 한도 안내(사실)
        # 무료 AI(Pollinations)가 429 로 거절할 때: 헤더 Retry-After(42초)를 그대로 보여 주고,
        # 이 브라우저는 그동안 보내지 않으며 남은 초가 줄어드는지 봅니다.
        ctx, pg, errs, st_ai = open_ctx(br, 'mobile', 'live', 390, 844, True, session=V.MEMBER, automate=True)
        calls = {'direct': 0, 'server': 0}

        def ai_direct(route):
            calls['direct'] += 1
            route.fulfill(status=429, headers={'Retry-After': '42', 'Access-Control-Allow-Origin': '*',
                                                'Access-Control-Expose-Headers': 'Retry-After'},
                          content_type='application/json', body='{"error":"rate_limit"}')

        mode = {'server': '503'}

        def ai_server(route):
            calls['server'] += 1
            if mode['server'] == '429':
                route.fulfill(status=429, headers={'Retry-After': '3600'},
                              content_type='application/json',
                              body=json.dumps({'error': 'limit', 'scope': 'ip', 'retry_after': 3600}))
            else:
                route.fulfill(status=503, content_type='application/json', body='{"error":"upstream"}')

        pg.route('https://text.pollinations.ai/**', ai_direct)
        pg.route('**/api/ask', ai_server)
        pg.evaluate("""() => { try { localStorage.removeItem('ob.ai.cool'); localStorage.removeItem('ob.ai.usage'); } catch (e) {} }""")
        pg.evaluate("() => { const b = document.querySelector('[data-open=\"ai\"]'); if (b) b.click(); }")
        pg.wait_for_timeout(500)
        pg.fill('#aiInput', '오늘 밤 뭐 보면 좋아?')
        pg.click('#aiSend')
        pg.wait_for_timeout(1800)
        k1 = pg.evaluate("""() => ({
          meta: (document.querySelectorAll('#aiDrawer .ai-meta.is-fallback').length ? [...document.querySelectorAll('#aiDrawer .ai-meta.is-fallback')].pop().textContent : ''),
          cool: (document.getElementById('aiCool') || {}).textContent || '',
          coolShown: !!(document.getElementById('aiCool') && !document.getElementById('aiCool').hidden),
          sendDisabled: !!(document.getElementById('aiSend') || {}).disabled,
          sendText: (document.getElementById('aiSend') || {}).textContent || '',
          all: (document.getElementById('aiDrawer') || document.body).innerText
        })""")
        ok('K1 429 + Retry-After:42 — 안내에 「42초」와 HTTP 429 를 사실대로',
           'HTTP 429' in k1['meta'] and '42초' in k1['meta'] and '붐벼서' not in k1['all'], k1['meta'])
        ok('K2 쉬는 동안 남은 초를 계속 표시(버튼 잠금 · aiCool 줄)',
           k1['coolShown'] and '초' in k1['cool'] and k1['sendDisabled'], k1['cool'])
        n1, n2 = calls['direct'], calls['server']
        pg.wait_for_timeout(3000)
        k2 = pg.evaluate("() => (document.getElementById('aiCool') || {}).textContent || ''")
        ok('K3 남은 초가 줄어듦(3초 뒤 42→약 39초)', ('39초' in k2 or '40초' in k2 or '38초' in k2), k2)
        ok('K4 쉬는 동안에는 제공자에게 다시 보내지 않음', calls['direct'] == n1 and calls['server'] == n2, calls)

        # Retry-After 가 없으면: 이 브라우저가 정한 30초를 그 사실과 함께 표시(숫자를 지어내지 않음)
        pg.evaluate("""() => { try { localStorage.removeItem('ob.ai.cool'); } catch (e) {} }""")
        pg.unroute('https://text.pollinations.ai/**')
        pg.route('https://text.pollinations.ai/**', lambda route: route.fulfill(
            status=429, content_type='application/json', body='{"error":"rate_limit"}'))
        pg.wait_for_timeout(1200)   # 쿨다운 타이머가 버튼을 다시 열 때까지
        pg.fill('#aiInput', '달은 언제 떠?')
        pg.click('#aiSend')
        pg.wait_for_timeout(1500)
        k5 = pg.evaluate("() => (document.querySelectorAll('#aiDrawer .ai-meta.is-fallback').length ? [...document.querySelectorAll('#aiDrawer .ai-meta.is-fallback')].pop().textContent : '')")
        ok('K5 Retry-After 없음 — 「안내되지 않아 30초간」을 사실대로',
           '안내되지 않아' in k5 and '30초' in k5 and '붐벼서' not in k5, k5)

        # 서버 429 — IP 하루 한도, 서버가 준 3600초를 「1시간」으로
        mode['server'] = '429'
        pg.evaluate("""() => { try { localStorage.removeItem('ob.ai.cool'); } catch (e) {} }""")
        pg.unroute('https://text.pollinations.ai/**')
        pg.route('https://text.pollinations.ai/**', lambda route: route.fulfill(
            status=503, content_type='application/json', body='{"error":"upstream"}'))
        pg.wait_for_timeout(1200)   # 쿨다운 타이머가 버튼을 다시 열 때까지
        pg.fill('#aiInput', 'M42는 어디에 있어?')
        pg.click('#aiSend')
        pg.wait_for_timeout(1600)
        k6 = pg.evaluate("() => (document.querySelectorAll('#aiDrawer .ai-meta.is-fallback').length ? [...document.querySelectorAll('#aiDrawer .ai-meta.is-fallback')].pop().textContent : '')")
        ok('K6 서버 429(IP) — 남은 시간 3600초를 「1시간」으로 · 0시 초기화 안내',
           'IP' in k6 and ('1시간' in k6) and '0시' in k6, k6)

        # 이 기기 15회를 다 쓴 경우 — 0시까지 남은 시간을 계산해 표시
        pg.evaluate("""() => { const d = new Date(Date.now() + 9 * 3600000).toISOString().slice(0, 10);
          localStorage.setItem('ob.ai.usage', JSON.stringify({ day: d, n: 15 }));
          localStorage.removeItem('ob.ai.cool'); }""")
        pg.wait_for_timeout(1200)   # 쿨다운 타이머가 버튼을 다시 열 때까지
        pg.fill('#aiInput', '안드로메다 어떻게 찾아?')
        pg.click('#aiSend')
        pg.wait_for_timeout(1200)
        k7 = pg.evaluate("() => (document.querySelectorAll('#aiDrawer .ai-meta.is-fallback').length ? [...document.querySelectorAll('#aiDrawer .ai-meta.is-fallback')].pop().textContent : '')")
        ok('K7 이 기기 15회 한도 — 「0시(KST)까지 남은 시간」을 계산해 표시',
           '이 기기' in k7 and '15회' in k7 and '0시' in k7 and ('시간' in k7 or '분' in k7), k7)
        ok('K8 「붐벼서」 같은 두루뭉술한 표현이 화면 어디에도 없음',
           '붐벼서' not in pg.evaluate("() => document.body.innerText"), '')
        ok('K9 AI 한도 흐름 콘솔 오류 0', not errs, errs[:2])
        ctx.close()

        # --------------------------------------------------------- I · 화면
        for name, w, h, mob, ua in [('ph360', 360, 800, True, UA_IPHONE), ('ph390', 390, 844, True, UA_IPHONE),
                                    ('tab768', 768, 1024, True, UA_IPAD), ('tab1024', 1024, 768, True, UA_IPAD),
                                    ('desk1280', 1280, 800, False, None)]:
            ctx, pg, errs, _ = open_ctx(br, 'mobile' if mob else 'desktop', 'manual', w, h, mob, ua=ua)
            ovf = pg.evaluate("() => Math.max(0, document.documentElement.scrollWidth - innerWidth)")
            ok('I %s — 설명서 가로 넘침 0 · 콘솔 오류 0' % name, ovf == 0 and not errs, {'ovf': ovf, 'errs': errs[:2]})
            if name in ('ph390', 'desk1280'):
                pg.evaluate(DISMISS)
                pg.wait_for_timeout(300)
                path = SHOT / ('v3118-%s-manual.png' % name)
                pg.screenshot(path=str(path))
                ok('I %s — 스크린샷 %s' % (name, path.name), path.exists() and path.stat().st_size > 10000, str(path))
            ctx.close()

        br.close()

    print('\n=== %d/%d PASS ===' % (sum(1 for r in T.RES if r['ok']), len(T.RES)))
    fails = [r for r in T.RES if not r['ok']]
    if fails:
        print('FAIL:')
        for f in fails:
            print(' -', f['name'], '::', json.dumps(f['detail'], ensure_ascii=False)[:300])


if __name__ == '__main__':
    run()
