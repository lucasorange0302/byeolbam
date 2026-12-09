#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🛡️ PARALLAX v3.115 — 개발자 전용 창(승인 · 접속 통계 · 회원 명단 · 상태·디버그)

무엇을 확인하나
  A  파일 — dev.js 가 네 판에 · v3.115 표기 · sw 판 · README · Supabase 계약 문서 · 게이트 코드
  B  비로그인 — ☰ 더보기에 항목 자체가 없음 · ParallaxDev.open() 거부 · #dev 해시로도 안 열림
  C  일반 회원 — 같은 거부(메뉴 없음 · open() false · isAdmin false)
  D  관리자 — 마이페이지 바로 밑에 항목 · 클릭하면 모달 · 탭 4개 · KPI 6칸
  E  승인 대기 — 글·댓글·사진 렌더 · ✅ 승인 PATCH · 🗑 삭제(Storage → 행) 순서
  F  접속 통계 — 차트 6종 · 7/14/30일 전환 재조회 · KPI 숫자
  G  회원 명단 — 총원·행·검색
  H  상태·디버그 — 판·SW·위치 소스 · API 점검 3개 응답 시간
  T  기록 — site_visits 1행/세션 · site_events(tab) · 개발자 계정은 기본 제외
  I  화면 — 390·768·1280 탭 4개 가로 넘침 0 · 콘솔 오류 0
  J  관리자 해제 — 메뉴·모달 즉시 정리

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3115.py
  실서버: python3 tools/test_v3115.py https://parallax-kr.vercel.app
"""
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T

from playwright.sync_api import sync_playwright

ok = T.ok
ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGES = ('index.html', 'mobile.html', 'desktop.html', '패럴랙스지도.html')

_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_sw = re.search(r"var VERSION = '([^']+)'", (ROOT / 'sw.js').read_text(encoding='utf-8')).group(1)
_rd = (ROOT / 'README.md').read_text(encoding='utf-8')
_dev = (ROOT / 'dev.js').read_text(encoding='utf-8')
_n = int(re.search(r"const APP_RELEASE = '(\d+)'", _app).group(1))
_p = int(re.search(r"const APP_PATCH = '(\d*)'", _app).group(1) or 0)
VER = 'PARALLAX v%d.%d' % (_n // 10, (_n % 10) * 10 + _p)

UA_IPHONE = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
             '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')

DISMISS = """() => {
  ['bwSplash','bwWelcome'].forEach(id => { const e = document.getElementById(id); if (e && e.parentNode) e.remove(); });
  document.querySelectorAll('.bww-back').forEach(e => e.remove());
  const ck = document.getElementById('cookieFloat'); if (ck) ck.style.display = 'none';
  const nv = document.getElementById('navNudge'); if (nv) nv.remove();
}"""

ADMIN = {'access_token': 'test-token', 'refresh_token': '',
         'user': {'id': '11111111-1111-4111-8111-111111111111', 'email': 'lucasorange@naver.com',
                  'nick': '남현', 'meta': {}}}
MEMBER = {'access_token': 'test-token', 'refresh_token': '',
          'user': {'id': '22222222-2222-4222-8222-222222222222', 'email': 'skyfan@example.com',
                   'nick': '별보는중학생', 'meta': {}}}

POST_ID = 'aaaaaaaa-1111-4111-8111-aaaaaaaaaaaa'
CMT_ID = 'bbbbbbbb-1111-4111-8111-bbbbbbbbbbbb'
PHOTO_ID = 'cccccccc-1111-4111-8111-cccccccccccc'

PENDING_POSTS = [{
    'id': POST_ID, 'created_at': '2026-12-09T05:10:00+00:00',
    'category': '관측후기', 'title': '오리온 대성운 처음 봤습니다', 'nick': '별보는중학생',
    'body': '10인치로 봤는데 날개가 보였어요.', 'user_id': MEMBER['user']['id'], 'status': 'pending'}]
PENDING_CMTS = [{
    'id': CMT_ID, 'created_at': '2026-12-09T05:20:00+00:00',
    'post_id': POST_ID, 'nick': '달사냥꾼', 'body': '부럽습니다!',
    'user_id': '33333333-3333-4333-8333-333333333333', 'status': 'pending'}]
PENDING_PHOTOS = [{
    'id': PHOTO_ID, 'created_at': '2026-12-09T05:30:00+00:00',
    'title': '영월 들판의 은하수', 'target': '은하수', 'nick': '별사진가',
    'memo': '새벽 3시', 'image_path': 'sample.jpg',
    'user_id': '44444444-4444-4444-8444-444444444444', 'status': 'pending'}]

STATS = {
    'total_v': 640, 'total_u': 210, 'today_v': 13, 'today_u': 6,
    'daily': [{'day': '2026-12-03', 'v': 9, 'u': 4},
              {'day': '2026-12-05', 'v': 15, 'u': 7},
              {'day': '2026-12-08', 'v': 27, 'u': 11},
              {'day': '2026-12-09', 'v': 13, 'u': 6}],
    'hourly': [{'hr': h, 'v': (h * 5) % 19} for h in range(24)],
    'devices': [{'k': 'mobile', 'c': 42}, {'k': 'desktop', 'c': 21}, {'k': 'tablet', 'c': 7}],
    'features': [{'k': 'live', 'c': 96}, {'k': 'today', 'c': 80}, {'k': 'catalog', 'c': 61},
                 {'k': 'learn', 'c': 44}, {'k': 'quiz', 'c': 33}, {'k': 'news', 'c': 26},
                 {'k': 'board', 'c': 18}, {'k': 'ai', 'c': 12}]
}

DIRECTORY = [
    {'id': MEMBER['user']['id'], 'email': 'skyfan@example.com', 'nick': '별보는중학생',
     'created_at': '2026-12-01T10:00:00+00:00', 'last_sign_in_at': '2026-12-09T05:10:00+00:00',
     'posts': 4, 'photos': 2},
    {'id': ADMIN['user']['id'], 'email': 'lucasorange@naver.com', 'nick': '남현',
     'created_at': '2026-11-26T01:00:00+00:00', 'last_sign_in_at': '2026-12-09T06:00:00+00:00',
     'posts': 1, 'photos': 1},
    {'id': '55555555-5555-4555-8555-555555555555', 'email': 'moon@example.com', 'nick': '달사냥꾼',
     'created_at': '2026-12-05T12:00:00+00:00', 'last_sign_in_at': '2026-12-08T13:00:00+00:00',
     'posts': 0, 'photos': 0}
]


def mocks(page, state):
    """Supabase · /api/* 를 가로채 화면이 실제 계약 모양으로 그려지는지 봅니다."""
    def handler(route, request):
        url = request.url
        m = request.method
        if '/rest/v1/rpc/' in url:
            name = url.split('/rest/v1/rpc/')[1].split('?')[0]
            if name == 'pending_moderation_count':
                return route.fulfill(status=200, content_type='application/json',
                                     body=json.dumps({'board_posts': 1, 'board_comments': 1, 'sky_photos': 1}))
            if name == 'dev_dashboard_stats':
                return route.fulfill(status=200, content_type='application/json', body=json.dumps(STATS))
            if name == 'dev_user_directory':
                return route.fulfill(status=200, content_type='application/json', body=json.dumps(DIRECTORY))
            return route.fulfill(status=400, content_type='application/json',
                                 body=json.dumps({'code': 'P0001', 'message': 'forbidden'}))
        if '/rest/v1/' in url:
            table = url.split('/rest/v1/')[1].split('?')[0]
            if m == 'GET':
                if table == 'board_posts':
                    if 'status=eq.pending' in url:
                        return route.fulfill(status=200, content_type='application/json', body=json.dumps(PENDING_POSTS))
                    if 'select=id,title' in url:
                        return route.fulfill(status=200, content_type='application/json',
                                             body=json.dumps([{'id': POST_ID, 'title': PENDING_POSTS[0]['title']}]))
                    return route.fulfill(status=200, content_type='application/json', body='[]')
                if table == 'board_comments':
                    if 'status=eq.pending' in url:
                        return route.fulfill(status=200, content_type='application/json', body=json.dumps(PENDING_CMTS))
                    return route.fulfill(status=200, content_type='application/json', body='[]')
                if table == 'sky_photos':
                    if 'status=eq.pending' in url:
                        return route.fulfill(status=200, content_type='application/json', body=json.dumps(PENDING_PHOTOS))
                    return route.fulfill(status=200, content_type='application/json', body='[]')
                return route.fulfill(status=200, content_type='application/json', body='[]')
            state['writes'].append({'table': table, 'method': m, 'url': url, 'body': request.post_data})
            return route.fulfill(status=201, body='')
        if '/storage/v1/object/' in url:
            state['writes'].append({'table': 'storage', 'method': m, 'url': url})
            return route.fulfill(status=200, content_type='application/json', body='{}')
        if '/api/gaia' in url:
            return route.fulfill(status=200, content_type='application/json',
                                 body=json.dumps({'v': 1, 'rel': 'DR4', 'n': 60, 'stars': []}))
        if '/api/sat' in url:
            return route.fulfill(status=200, content_type='application/json',
                                 body=json.dumps({'v': 1, 'sats': [{'norad': '25544'}]}))
        return route.fulfill(status=404, content_type='application/json', body='{}')
    page.route('https://plwiefzmfqsfsriohzpd.supabase.co/**', handler)
    page.route('**/api/gaia*', handler)
    page.route('**/api/sat*', handler)


def open_page(br, base, w, h, mobile, page_name, hash_, session=None, automate=False):
    ctx = br.new_context(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile,
                         locale='ko-KR', timezone_id='Asia/Seoul',
                         user_agent=UA_IPHONE if mobile else None,
                         service_workers='block', device_scale_factor=1)
    init = ("try { localStorage.setItem('bw.welcome.seen','1');"
            " localStorage.setItem('bw.deepExt','0'); } catch (e) {}")
    if automate:
        # 기록(T) 검사에서만 '사람처럼' 보이게 합니다 — 기본은 자동 검사로 남기지 않습니다.
        init += " try { Object.defineProperty(navigator, 'webdriver', { get: () => false }); } catch (e) {}"
    if session is not None:
        s = dict(session)
        s['expires_at'] = 4102444800000  # 2100 — 갱신 요청이 나가지 않게
        init += " try { localStorage.setItem('bw.auth.session.v1', %s); } catch (e) {}" % json.dumps(json.dumps(s))
    ctx.add_init_script(init)
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:200]))
    pg.on('console', lambda m: errs.append('console: ' + m.text[:200])
          if m.type == 'error' and 'Failed to load resource' not in m.text
          and 'net::ERR' not in m.text else None)
    state = {'visits': [], 'writes': []}
    mocks(pg, state)
    pg.goto(base + '/' + page_name + '.html' + hash_, wait_until='load')
    pg.wait_for_timeout(2600)
    pg.evaluate(DISMISS)
    pg.wait_for_timeout(150)
    return ctx, pg, errs, state


def overflow(pg):
    return pg.evaluate("() => Math.max(0, document.documentElement.scrollWidth - innerWidth)")


MENU_STATE = """() => {
  const d = document.getElementById('moreDevLink');
  const mp = document.getElementById('moreMypageLink');
  return {
    inDom: !!d,
    text: d ? d.textContent.replace(/\\s+/g, ' ').trim() : null,
    rightAfterMypage: !!(d && mp && mp.nextElementSibling === d),
    modal: !!document.getElementById('devModal'),
    modalOpen: !!(document.getElementById('devModal') && !document.getElementById('devModal').hidden)
  };
}"""


def open_dev(pg, mobile=True):
    pg.click('#tabMore' if mobile else '#btnMore')
    pg.wait_for_timeout(400)
    pg.click('#moreDevLink')
    pg.wait_for_timeout(800)


def open_more(pg, mobile=True):
    pg.click('#tabMore' if mobile else '#btnMore')
    pg.wait_for_timeout(400)


def run(base):
    # ------------------------------------------------------------------ A · 파일
    ok('A1 dev.js 가 네 판에 들어감', all(('dev.js' in (ROOT / p).read_text(encoding='utf-8')) for p in PAGES))
    ok('A2 네 판 표기 — %s' % VER, all(VER in (ROOT / p).read_text(encoding='utf-8') for p in PAGES))
    ok('A3 서비스 워커 — 날짜.번호 형식 · CORE 에 dev.js',
       bool(re.fullmatch(r'\d{4}-\d{2}-\d{2}\.\d+', _sw)) and "'./dev.js'" in (ROOT / 'sw.js').read_text(encoding='utf-8'), _sw)
    ok('A4 README 에 v3.115', 'v3.115' in _rd)
    ok('A5 게이트 — 열기 전 isAdmin 확인 · 메뉴는 관리자일 때만 생성',
       'if (!a.isAdmin())' in _dev and "if (!isAdminNow()) { if (old) old.remove(); return; }" in _dev)
    doc = ROOT / 'supabase' / 'dev_console_v3115.md'
    ok('A6 Supabase 계약 문서 — site_visits · site_events · dev_dashboard_stats · dev_user_directory',
       doc.exists() and all(k in doc.read_text(encoding='utf-8') for k in
                            ('site_visits', 'site_events', 'dev_dashboard_stats', 'dev_user_directory', 'visitor_key')))
    ok('A7 기록 — parallax:view 사건 · 자동검사 제외 · visitor_key(bw.vid.v1)',
       "parallax:view" in (ROOT / 'views.js').read_text(encoding='utf-8')
       and 'navigator.webdriver' in _dev and "bw.vid.v1" in _dev)

    with sync_playwright() as pw:
        br = pw.chromium.launch()

        # ------------------------------------------------------- B · 비로그인
        ctx, pg, errs, _ = open_page(br, base, 390, 844, True, 'mobile', '#today')
        open_more(pg, mobile=True)
        pg.wait_for_timeout(150)
        st = pg.evaluate(MENU_STATE)
        ok('B1 비로그인 — ☰ 더보기에 개발자 항목 없음(DOM 자체 없음)', st['inDom'] is False, st)
        r = pg.evaluate("() => window.ParallaxDev.open('pending')")
        pg.wait_for_timeout(250)
        st2 = pg.evaluate(MENU_STATE)
        ok('B2 비로그인 — ParallaxDev.open() 거부 · 모달 안 생김',
           r is False and st2['modal'] is False and st2['modalOpen'] is False, st2)
        pg.evaluate("() => { location.hash = '#dev'; }")
        pg.wait_for_timeout(500)
        st3 = pg.evaluate(MENU_STATE)
        ok('B3 비로그인 — #dev 해시로도 안 열림', st3['modalOpen'] is False, st3)
        ok('B4 비로그인 — 콘솔 오류 0', not errs, errs[:3])
        ctx.close()

        # ------------------------------------------------------- C · 일반 회원
        ctx, pg, errs, _ = open_page(br, base, 390, 844, True, 'mobile', '#today', session=MEMBER)
        open_more(pg, mobile=True)
        pg.wait_for_timeout(150)
        st = pg.evaluate(MENU_STATE)
        ok('C1 일반 회원 — 개발자 항목 없음', st['inDom'] is False, st)
        r = pg.evaluate("() => window.ParallaxDev.open('stats')")
        pg.wait_for_timeout(250)
        st2 = pg.evaluate(MENU_STATE)
        ok('C2 일반 회원 — open() 거부 · 모달 없음', r is False and st2['modalOpen'] is False, st2)
        r2 = pg.evaluate("() => window.SkyAuth.isAdmin()")
        ok('C3 일반 회원 — isAdmin() false', r2 is False, r2)
        ok('C4 일반 회원 — 콘솔 오류 0', not errs, errs[:3])
        ctx.close()

        # --------------------------------------------------------- D · 관리자
        ctx, pg, errs, state = open_page(br, base, 390, 844, True, 'mobile', '#today', session=ADMIN)
        open_more(pg, mobile=True)
        pg.wait_for_timeout(150)
        st = pg.evaluate(MENU_STATE)
        ok('D1 관리자 — 마이페이지 바로 밑에 「🛡️ 개발자 전용 창」',
           st['inDom'] and st['rightAfterMypage'] and '개발자 전용 창' in (st['text'] or ''), st)
        pg.click('#moreDevLink')
        pg.wait_for_timeout(800)
        d = pg.evaluate("""() => {
          const m = document.getElementById('devModal');
          return {open: !!(m && !m.hidden), title: (document.getElementById('devTitle')||{}).textContent,
                  tabs: [...document.querySelectorAll('.dev-tab')].map(b=>b.textContent.replace(/\\s+/g,' ').trim()),
                  kpis: document.querySelectorAll('.dev-kpi').length,
                  items: document.querySelectorAll('.dev-item').length,
                  badges: [...document.querySelectorAll('.dev-chip')].map(e=>e.textContent.trim()),
                  ovf: Math.max(0, document.documentElement.scrollWidth - innerWidth)};
        }""")
        ok('D2 클릭 — 모달 열림 · 탭 4개 · KPI 6칸',
           d['open'] and len(d['tabs']) == 4 and d['kpis'] == 6, d)
        ok('D3 탭 이름 — 승인 대기 · 접속 통계 · 회원 명단 · 상태·디버그',
           all(any(k in t for t in d['tabs']) for k in ('승인 대기', '접속 통계', '회원 명단', '상태')),
           d['tabs'])

        # --------------------------------------------------------- E · 승인 대기
        ok('E1 승인 대기 — 글·댓글·사진 3종 렌더(항목 3)', d['items'] == 3, d['items'])
        ok('E2 승인 대기 — 배지에 각 건수', any('글' in b and '1' in b for b in d['badges'])
           and any('댓글' in b for b in d['badges']) and any('사진' in b for b in d['badges']), d['badges'])
        pg.click('[data-dev-act^="comment:' + CMT_ID + ':approve"]')
        pg.wait_for_timeout(700)
        wr = state['writes']
        ok('E3 ✅ 승인 — board_comments PATCH status=approved',
           any(x['table'] == 'board_comments' and x['method'] == 'PATCH' and 'approved' in (x['body'] or '')
               for x in wr), wr)
        ok('E4 승인 뒤 목록에서 사라짐(항목 2)',
           pg.evaluate("() => document.querySelectorAll('.dev-item').length") == 2,
           pg.evaluate("() => document.querySelectorAll('.dev-item').length"))
        pg.on('dialog', lambda dlg: dlg.accept())
        state['writes'].clear()
        pg.click('[data-dev-act^="photo:' + PHOTO_ID + ':delete"]')
        pg.wait_for_timeout(900)
        wr2 = state['writes']
        ok('E5 🗑 삭제 — 사진은 Storage 파일 → sky_photos 행 순서로 지움',
           any(x['table'] == 'storage' for x in wr2) and
           any(x['table'] == 'sky_photos' and x['method'] == 'DELETE' for x in wr2), wr2)
        ok('E6 승인·삭제 흐름 콘솔 오류 0', not errs, errs[:3])

        # --------------------------------------------------------- F · 접속 통계
        pg.click('[data-dev-tab="stats"]')
        pg.wait_for_timeout(1100)
        s = pg.evaluate("""() => ({
          svgs: document.querySelectorAll('#devBody svg').length,
          kpi: [...document.querySelectorAll('#devBody .dev-mini-kpi b')].map(e=>e.textContent),
          bars: document.querySelectorAll('#devBody svg rect').length,
          kr: [...document.querySelectorAll('#devBody svg text')].filter(t=>t.textContent==='라이브 하늘').length,
          seg: [...document.querySelectorAll('.dev-seg-btn')].map(b=>b.textContent),
          ovf: Math.max(0, document.documentElement.scrollWidth - innerWidth)
        })""")
        ok('F1 통계 — 차트 6종(일별·시간대·요일·도넛·기능·커뮤니티)', s['svgs'] >= 6, s['svgs'])
        # v3.116 — 예전에는 오늘(12/9) 행이 날짜 밀림으로 빠져 기간 합계가 51 이었습니다.
        # 날짜가 바로잡힌 뒤에는 모의 자료의 합(64)이 그대로 나와야 합니다.
        f2sum = str(sum(x['v'] for x in STATS['daily']))
        ok('F2 통계 — KPI(기간 %s · 오늘 13 · 누적 640)' % f2sum,
           f2sum in s['kpi'] and '13' in s['kpi'] and '640' in s['kpi'], s['kpi'])
        ok('F3 통계 — 막대 사각형 다수(그래프 실제 그림)', s['bars'] > 40, s['bars'])
        ok('F4 통계 — 기능 이름이 한국어로(라이브 하늘)', s['kr'] >= 1, s['kr'])
        ok('F5 통계 — 7/14/30일 전환 · 넘침 0', s['seg'] == ['7일', '14일', '30일'] and s['ovf'] == 0, s)
        pg.click('[data-dev-days="30"]')
        pg.wait_for_timeout(900)
        s2 = pg.evaluate("""() => ({active: (document.querySelector('.dev-seg-btn.is-active')||{}).textContent,
                                    bars: document.querySelectorAll('#devBody svg rect').length})""")
        ok('F6 30일 전환 — 다시 조회해 30칸 막대', '30' in (s2['active'] or '') and s2['bars'] > 40, s2)

        # --------------------------------------------------------- G · 회원 명단
        pg.click('[data-dev-tab="members"]')
        pg.wait_for_timeout(800)
        mm = pg.evaluate("""() => ({
          total: [...document.querySelectorAll('.dev-chip')].map(e=>e.textContent.trim()).join(' '),
          rows: document.querySelectorAll('.dev-mem').length,
          first: (document.querySelector('.dev-mem')||{}).textContent,
          search: !!document.getElementById('devMemberQ'),
          ovf: Math.max(0, document.documentElement.scrollWidth - innerWidth)
        })""")
        ok('G1 회원 명단 — 총 3명 · 행 3개', '3' in mm['total'] and mm['rows'] == 3, mm)
        ok('G2 회원 명단 — 닉네임·이메일·글/사진 수·최근 로그인',
           '별보는중학생' in (mm['first'] or '') and 'skyfan@example.com' in (mm['first'] or '')
           and '글' in (mm['first'] or '') and '최근 로그인' in (mm['first'] or ''), (mm['first'] or '')[:140])
        pg.fill('#devMemberQ', '달사냥')
        pg.wait_for_timeout(700)
        rows_after = pg.evaluate("() => document.querySelectorAll('.dev-mem').length")
        ok('G3 회원 명단 — 검색 «달사냥» → 1명', rows_after == 1, rows_after)
        ok('G4 회원 명단 — 넘침 0', mm['ovf'] == 0, mm)

        # ------------------------------------------------------ H · 상태·디버그
        pg.click('[data-dev-tab="status"]')
        pg.wait_for_timeout(700)
        hh = pg.evaluate("""() => {
          const txt = document.getElementById('devBody').innerText;
          return {txt: txt, cards: document.querySelectorAll('#devBody .dev-card2').length};
        }""")
        ok('H1 상태 — 앱 판 · 서비스 워커 · 화면 모드 · 위치 소스',
           all(k in hh['txt'] for k in ('앱 판', '서비스 워커', '화면 모드', '위치 소스')), hh['txt'][:200])
        ok('H2 상태 — v3.115 표기', VER.replace('PARALLAX ', '') in hh['txt'], hh['txt'][:200])
        pg.click('#devApiRun')
        pg.wait_for_timeout(1800)
        api = pg.evaluate("""() => ({
          rows: document.querySelectorAll('#devBody svg rect').length,
          txt: document.getElementById('devBody').innerText
        })""")
        ok('H3 API 점검 — /api/gaia · /api/sat · Supabase 3줄 막대',
           api['rows'] >= 6 and all(k in api['txt'] for k in ('/api/gaia', '/api/sat', 'Supabase RPC', 'ms')),
           api['txt'][-320:])
        ok('H4 상태 탭 콘솔 오류 0', not errs, errs[:3])
        ctx.close()

        # --------------------------------------------------------- T · 기록
        # 개발자(ADMIN) + 사람처럼 → 방문을 남기지 않는다(기본값)
        ctx, pg, errs, st = open_page(br, base, 390, 844, True, 'mobile', '#today', session=ADMIN, automate=True)
        pg.wait_for_timeout(600)
        ok('T1 개발자 방문은 기본으로 기록하지 않음',
           not any(x['table'] in ('site_visits', 'site_events') for x in st['writes']), st['writes'])
        ctx.close()
        # 일반 회원 + 사람처럼 → site_visits 1행
        ctx, pg, errs, st = open_page(br, base, 390, 844, True, 'mobile', '#today', session=MEMBER, automate=True)
        pg.wait_for_timeout(600)
        visits = [x for x in st['writes'] if x['table'] == 'site_visits']
        body = json.loads(visits[0]['body']) if visits else {}
        ok('T2 일반 방문 — site_visits 1행(세션·방문자 키·기기·판)',
           len(visits) == 1 and all(k in body for k in ('session_id', 'visitor_key', 'device_type', 'screen_mode', 'tab')),
           body)
        ok('T3 방문자 키 — localStorage bw.vid.v1 과 같은 값',
           pg.evaluate("() => localStorage.getItem('bw.vid.v1')") == body.get('visitor_key'), body.get('visitor_key'))
        pg.evaluate("() => { location.hash = '#catalog'; }")
        pg.wait_for_timeout(900)
        evs = [json.loads(x['body']) for x in st['writes'] if x['table'] == 'site_events']
        ok('T4 화면 전환 — site_events(tab, catalog) 1행',
           any(e.get('event_type') == 'tab' and e.get('event_name') == 'catalog' for e in evs), evs)
        ok('T5 기록 흐름 콘솔 오류 0', not errs, errs[:3])
        ctx.close()

        # ------------------------------------------------------------ I · 화면
        for name, w, h, mob, page in [('폰 390', 390, 844, True, 'mobile'),
                                      ('태블릿 768', 768, 1024, True, 'mobile'),
                                      ('데스크톱 1280', 1280, 800, False, 'desktop')]:
            ctx, pg, errs, _ = open_page(br, base, w, h, mob, page, '#today', session=ADMIN)
            open_dev(pg, mobile=mob)
            ovfs = []
            for tab in ('pending', 'stats', 'members', 'status'):
                pg.click('[data-dev-tab="%s"]' % tab)
                pg.wait_for_timeout(600)
                ovfs.append(overflow(pg))
            ok('I %s — 탭 4개 모두 가로 넘침 0 (%s)' % (name, ovfs), max(ovfs) == 0, ovfs)
            ok('I %s — 콘솔 오류 0' % name, not errs, errs[:3])
            pg.screenshot(path=str(ROOT / 'tools' / 'out' / ('v3115-dev-%d.png' % w)), full_page=False)
            ctx.close()

        # ---------------------------------------------------- J · 관리자 해제
        ctx, pg, errs, _ = open_page(br, base, 390, 844, True, 'mobile', '#today', session=ADMIN)
        open_dev(pg)
        pg.evaluate("""() => new Promise(res => {
            const s = JSON.parse(localStorage.getItem('bw.auth.session.v1') || '{}');
            s.user.email = 'skyfan@example.com';
            localStorage.setItem('bw.auth.session.v1', JSON.stringify(s));
            window.dispatchEvent(new StorageEvent('storage', {key: 'bw.auth.session.v1'}));
            setTimeout(res, 400);
        })""")
        pg.wait_for_timeout(500)
        jj = pg.evaluate(MENU_STATE)
        ok('J1 관리자 세션이 아니게 되면 모달 닫힘 · 메뉴 제거',
           jj['inDom'] is False and jj['modalOpen'] is False, jj)
        ok('J2 해제 흐름 콘솔 오류 0', not errs, errs[:3])
        ctx.close()

        br.close()


if __name__ == '__main__':
    base = sys.argv[1].rstrip('/') if len(sys.argv) > 1 else None
    srv = None
    if not base:
        srv, base = T.local_server()
    try:
        run(base)
    finally:
        if srv:
            srv.shutdown()
    bad = [r for r in T.RES if not r['ok']]
    print('\n=== %d/%d PASS ===' % (len(T.RES) - len(bad), len(T.RES)))
    if bad:
        for r in bad:
            print('FAIL', r['name'], json.dumps(r['detail'], ensure_ascii=False)[:300])
    sys.exit(1 if bad else 0)
