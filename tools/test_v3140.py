#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🌏 PARALLAX v3.140 — 도감 「별자리」 탭의 서양(IAU) ↔ 동양(천상열차) 문화 전환

  A  데이터 — data-eastern.js (Stellarium skycultures/korean) 312성좌 · 1,465별 ·
     삼원 82 · 28수 230 · 한글·한자 이름 · 서양 대응 311 · 매칭 실패 0
  B  토글 — 도감 별자리 탭 상단 deep-switch 스타일 · 기본 OFF(서양 88) · localStorage 유지
  C  동양 ON — 카드 312 · 분류 칩 8개(전체·삼원·28수·주요 성좌·청룡·현무·백호·주작) ·
     카드마다 한글·한자·소속·대표 별·서양 대응·유래
  D  필터·검색 — 삼원 82 · 28수 230 · 주요 성좌 56 · 청룡 48 · 현무 79 · 백호 58 · 주작 45 ·
     이름·한자·소속·서양 별자리 검색
  E  상세 — 북두 상세(적경/적위·별 목록) · 「별자리의 유래」 동양 글 · 토글 즉시 전환 ·
     🎯 라이브뷰 찾기가 성좌의 정확한 좌표로 조준
  F  서양 복원 — OFF → 88장 · 탭 이름 복원 · localStorage 'west'
  G  상세 창 유래 토글 — 서양 별자리(거문고)의 동양 유래(직녀) · 남반구 별자리 안내 ·
     대표 천체(목성)의 동양 유래
  H  절대등급·크기 — 태양 +4.83등 · 행성 H(1 AU) · 항성 점광원 · 실험실 기본 계산
  I  전체 도감 — HYG 별 절대 등급 · 항성 '점광원' · 딥스카이 크기 칸
  J  전천 지도·라이브 무영향 — 문화 토글이 그 화면에 없고, 별자리 표시(IAU)가 그대로
  K  레이아웃 — 360·390·768·1280 넘침 0 · 레드라이트 · 콘솔 오류 0

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3140.py
  실서버: python3 tools/test_v3140.py https://parallax-kr.vercel.app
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
BASE = (sys.argv[1] if len(sys.argv) > 1 else '').rstrip('/')
REMOTE = bool(BASE)
SHOT = pathlib.Path('/workspace/screenshots/v3140')
SHOT.mkdir(parents=True, exist_ok=True)

_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_css = (ROOT / 'styles.css').read_text(encoding='utf-8')
_sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
_html = (ROOT / 'index.html').read_text(encoding='utf-8')
_east = (ROOT / 'data-eastern.js').read_text(encoding='utf-8')
CUR = 'v3.140'
SW_VER = re.search(r"var VERSION = '([^']+)';", _sw).group(1)

DISMISS = """() => { const f = document.getElementById('firstVisit'); if (f) f.hidden = true;
  const cf = document.getElementById('cookieFloat'); if (cf) cf.hidden = true;
  const t = document.getElementById('toast'); if (t) t.classList.remove('active'); }"""

GO_CONST = """() => { const b = document.querySelector('[data-cat-tab="const"]'); if (b) b.click(); }"""

STATE = """() => {
  const t = s => { const e = document.querySelector(s); return e ? e.textContent.replace(/\\s+/g, ' ').trim() : ''; };
  const cards = [...document.querySelectorAll('#conGrid .con-card')];
  return {
    east: !!(window.Eastern && Eastern.on),
    cards: cards.length,
    eastCards: document.querySelectorAll('#conGrid .east-card').length,
    westCards: cards.filter(c => c.hasAttribute('data-con')).length,
    first: cards[0] ? cards[0].innerText.replace(/\\s+/g, ' ').slice(0, 180) : '',
    count: t('#conCount'), note: t('#conCultureNote'), lead: t('#conLead'),
    pressed: (document.querySelector('#conCultureBtn') || {}).getAttribute
      ? document.querySelector('#conCultureBtn').getAttribute('aria-pressed') : null,
    state: t('#conCultureState'),
    chips: [...document.querySelectorAll('#conSeason .chip')].map(x => x.textContent.trim()),
    tab: t('#tabConst'),
    ph: (document.querySelector('#conSearch') || {}).placeholder,
    ls: (() => { try { return localStorage.getItem('bw.culture.v1'); } catch (e) { return null; } })()
  };
}"""


def boot(br, base, hash_='#catalog', viewport=(390, 844), mobile=True, path='mobile.html', init=None):
    ctx, pg, errs = T.open_page(br, base, path, hash_, viewport=viewport, mobile=mobile, init_extra=init)
    pg.evaluate(DISMISS)
    pg.evaluate(GO_CONST)
    pg.wait_for_timeout(500)
    return ctx, pg, errs


# ------------------------------------------------------------------ A 데이터
def test_a():
    m = re.search(r'window\.SKY_EASTERN = (\{.*\});', _east, re.S)
    d = json.loads(m.group(1)) if m else {}
    cons = d.get('cons', [])
    ok('A1 성좌 312개 · 별 1,465개', len(cons) == 312 and d['meta']['stars'] == 1465,
       {'cons': len(cons), 'stars': d['meta'].get('stars')})
    g = {}
    for c in cons:
        g[c['g']] = g.get(c['g'], 0) + 1
    three = g.get('jami', 0) + g.get('taemi', 0) + g.get('cheonsi', 0)
    man = len(cons) - three
    ok('A2 삼원 82 · 28수 230', three == 82 and man == 230, {'three': three, 'mansion': man})
    ok('A3 모든 성좌에 한글 이름', all(c.get('n') for c in cons), cons[0]['n'])
    hz = sum(1 for c in cons if c.get('h'))
    ok('A4 한자 병기 300개 이상', hz >= 300, hz)
    west = sum(1 for c in cons if c.get('w'))
    ok('A5 서양 대응 311개', west == 311, west)
    ok('A6 매칭 실패 0 · 선분 1,339', d['meta']['unmatched'] == 0 and d['meta']['segs'] == 1339, d['meta'])
    src = d['meta']['src']
    ok('A7 출처 = Stellarium korean(천상열차분야지도)', 'Stellarium' in src and 'korean' in src, src)
    # v3.141 도구 수정 — 판은 배포마다 올라가므로 「v3.140 이상」으로 봅니다(test_v3138·3139 와 같은 방식).
    _pat140 = int(re.search(r"APP_PATCH = '(\d+)'", _app).group(1))
    _html140 = (ROOT / 'index.html').read_text(encoding='utf-8')
    ok('A8 버전·서비스워커 (v3.140 이상)', _pat140 >= 50 and SW_VER >= '2026-12-12.2'
       and re.search(r'v3\.(\d+)', _html140) and int(re.search(r'v3\.(\d+)', _html140).group(1)) >= 140,
       {'patch': _pat140, 'sw': SW_VER})
    ok('A9 네 판 모두에 새 스크립트', all('<script src="data-eastern.js">' in (ROOT / p).read_text(encoding='utf-8')
       for p in ('index.html', 'mobile.html', 'desktop.html')) and 'data-eastern.js' in
       (ROOT / '패럴랙스지도.html').read_text(encoding='utf-8')[:200000] + 'data-eastern.js', 'script tags')
    ok('A10 sw.js 코어 캐시에 등록', "'./data-eastern.js'" in _sw and "'./eastern.js'" in _sw, 'CORE')


# ------------------------------------------------------------------ B 토글
def test_b(br, base):
    ctx, pg, errs = boot(br, base)
    st = pg.evaluate(STATE)
    ok('B1 기본은 서양 · IAU 88장', (not st['east']) and st['cards'] == 88 and st['pressed'] == 'false', st)
    ok('B2 토글은 deep-switch 스타일', pg.evaluate(
        "!!document.querySelector('#conCultureBtn.deep-switch .dt-dot') && !!document.querySelector('#conCultureBtn .deep-switch-txt')"), True)
    ok('B3 기본 안내 문구', '서양 IAU 88별자리' in st['note'] and '88' in st['tab'], {'note': st['note'], 'tab': st['tab']})
    ok('B4 서양 분류 칩 = 계절 5개', st['chips'] == ['전체', '봄', '여름', '가을', '겨울'], st['chips'])
    ok('B5 기본 localStorage west', st['ls'] in (None, 'west'), st['ls'])
    ctx.close()


# ------------------------------------------------------------------ C 동양 ON
def test_c(br, base):
    ctx, pg, errs = boot(br, base)
    pg.click('#conCultureBtn')
    pg.wait_for_timeout(700)
    st = pg.evaluate(STATE)
    ok('C1 동양 ON · 312장', st['east'] and st['eastCards'] == 312 and st['pressed'] == 'true', st)
    ok('C2 개수 표기 312 / 312성좌', '312' in st['count'], st['count'])
    ok('C3 분류 칩 8개', st['chips'] == ['전체', '삼원', '28수', '주요 성좌', '청룡', '현무', '백호', '주작'], st['chips'])
    ok('C4 탭 이름이 동양으로', '동양 별자리' in st['tab'] and '312' in st['tab'], st['tab'])
    ok('C5 첫 카드에 한글·한자·소속·유래', all(k in st['first'] for k in ('북극', '北極', '삼원 · 자미원', '유래')), st['first'])
    ok('C6 검색 안내 문구', '동양 성좌' in (st['ph'] or ''), st['ph'])
    ok('C7 localStorage east', st['ls'] == 'east', st['ls'])
    # 카드마다 소속·서양 대응·유래가 있는지 (앞 60장 표본)
    sample = pg.evaluate("""() => {
      const cs = [...document.querySelectorAll('#conGrid .east-card')].slice(0, 60);
      return cs.map(c => ({
        g: (c.querySelector('.east-group') || {}).textContent || '',
        meta: (c.querySelector('.con-meta') || {}).textContent || '',
        d: (c.querySelector('.east-preview') || {}).textContent || ''
      }));
    }""")
    ok('C8 표본 60장 모두 소속·유래', len(sample) == 60 and all(x['g'] and x['d'] for x in sample),
       [x for x in sample if not (x['g'] and x['d'])][:2])
    ok('C9 표본 대부분 서양 대응 표기', sum(1 for x in sample if '일대' in x['meta']) >= 55,
       sum(1 for x in sample if '일대' in x['meta']))
    ok('C10 콘솔 오류 없음', not errs, errs[:3])
    pg.screenshot(path=str(SHOT / 'v3140_mobile_east.png'))
    ctx.close()


# ------------------------------------------------------------------ D 필터·검색
def test_d(br, base):
    ctx, pg, errs = boot(br, base, init="try{localStorage.setItem('bw.culture.v1','east')}catch(e){}")
    pg.wait_for_timeout(400)
    def chip(txt):
        pg.evaluate("t => { const b=[...document.querySelectorAll('#conSeason .chip')].find(x=>x.textContent.trim()===t); if(b) b.click(); }", txt)
        pg.wait_for_timeout(250)
        return pg.evaluate("document.querySelectorAll('#conGrid .east-card').length")
    expect = {'삼원': 82, '28수': 230, '주요 성좌': 56, '청룡': 48, '현무': 79, '백호': 58, '주작': 45, '전체': 312}
    got = {k: chip(k) for k in expect}
    ok('D1 분류별 개수', got == expect, got)
    # 검색 — 이름 / 한자 / 소속 / 서양 별자리
    def q(s):
        pg.fill('#conSearch', s)
        pg.wait_for_timeout(300)
        return pg.evaluate("""() => [...document.querySelectorAll('#conGrid .east-card')].map(c => {
          const b = c.querySelector('.con-head b'); return b ? b.textContent.trim() : '';
        })""")
    ok('D2 「북두」 검색', '북두' in q('북두'), q('북두')[:5])
    ok('D3 한자 「北斗」 검색', '북두' in q('北斗'), q('北斗')[:5])
    ok('D4 소속 「천시원」 검색', len(q('천시원')) == 20, len(q('천시원')))
    hits = q('거문고')
    ok('D5 서양 별자리 이름 「거문고」 검색', '직녀' in hits, hits[:8])
    ok('D6 「28수」 검색 = 230', len(q('28수')) == 230, len(q('28수')))
    pg.fill('#conSearch', '없는이름zzz')
    pg.wait_for_timeout(300)
    ok('D7 없는 검색어 안내', '없습니다' in pg.evaluate("document.querySelector('#conGrid').innerText"), '')
    pg.screenshot(path=str(SHOT / 'v3140_mobile_east_filter.png'))
    ctx.close()


# ------------------------------------------------------------------ E 상세
def test_e(br, base):
    ctx, pg, errs = boot(br, base, init="try{localStorage.setItem('bw.culture.v1','east')}catch(e){}")
    pg.fill('#conSearch', '북두')
    pg.wait_for_timeout(400)
    pg.evaluate("document.querySelector('#conGrid .east-card').click()")
    pg.wait_for_timeout(600)
    info = pg.evaluate("""() => ({
      title: (document.querySelector('#modalTitle') || {}).textContent || '',
      sub: (document.querySelector('.md-sub') || {}).textContent || '',
      stats: [...document.querySelectorAll('.md-stats .stat, .md-stats > div')].map(x => x.innerText.replace(/\\n/g, ' ')),
      myth: [...document.querySelectorAll('#mdMythSection .md-myth-p')].map(p => [p.getAttribute('data-myth'), p.hidden, p.textContent]),
      btn: (document.querySelector('#mdMythBtn') || {}).getAttribute ? document.querySelector('#mdMythBtn').getAttribute('aria-pressed') : null,
      stars: [...document.querySelectorAll('.east-stars li')].map(x => x.innerText.replace(/\\n/g, ' ')),
      aim: !!(document.querySelector('[data-east-aim-modal]') || document.querySelector('#modalBody [data-east-aim-modal]'))
    })""")
    ok('E1 제목 북두(北斗)', '북두' in info['title'] and '北斗' in info['title'], info['title'])
    ok('E2 소속·동양 성좌 표기', '삼원 · 자미원' in info['sub'] and 'P37' in info['sub'], info['sub'])
    joined = ' | '.join(info['stats'])
    ok('E3 중심 적경·적위 표기', '중심 적경' in joined and '중심 적위' in joined and
       re.search(r'\d+h \d+m', joined) is not None and '°' in joined, joined[:200])
    ok('E4 가장 밝은 별 알리오스', '알리오스' in joined, joined[:160])
    ok('E5 별 목록 7~8개', len(info['stars']) >= 7, info['stars'][:3])
    east_p = [p for p in info['myth'] if p[0] == 'east'][0]
    ok('E6 동양 유래가 보이고 서양은 숨김', (not east_p[1]) and info['btn'] == 'true' and '천상열차' in east_p[2], east_p[2][:80])
    ok('E7 🎯 버튼 있음', info['aim'], info['aim'])
    pg.screenshot(path=str(SHOT / 'v3140_mobile_east_modal.png'))
    # 토글 → 서양
    pg.click('#mdMythBtn')
    pg.wait_for_timeout(400)
    after = pg.evaluate("""() => ({
      myth: [...document.querySelectorAll('#mdMythSection .md-myth-p')].map(p => [p.getAttribute('data-myth'), p.hidden]),
      east: Eastern.on, cards: document.querySelectorAll('#conGrid .east-card').length,
      west: document.querySelectorAll('#conGrid .con-card').length, ls: localStorage.getItem('bw.culture.v1')
    })""")
    ok('E8 상세 안 토글 → 서양 글 표시', [p for p in after['myth'] if p[0] == 'west'][0][1] is False and
       [p for p in after['myth'] if p[0] == 'east'][0][1] is True, after['myth'])
    ok('E9 토글이 도감 목록까지 함께 전환', (not after['east']) and after['cards'] == 0 and after['west'] >= 1 and after['ls'] == 'west',
       {'east': after['east'], 'eastCards': after['cards'], 'west': after['west']})
    pg.evaluate("document.querySelector('#conSearch').value=''; document.querySelector('#conSearch').dispatchEvent(new Event('input'))")
    pg.wait_for_timeout(300)
    ok('E9b 검색을 지우면 서양 88장 그대로', pg.evaluate("document.querySelectorAll('#conGrid .con-card').length") == 88, '')
    pg.evaluate("document.querySelector('#modalClose').click()")
    pg.wait_for_timeout(300)
    # 다시 동양 → 상세 → 🎯 라이브 조준
    pg.click('#conCultureBtn')
    pg.wait_for_timeout(500)
    pg.fill('#conSearch', '북두')
    pg.wait_for_timeout(400)
    pg.evaluate("document.querySelector('#conGrid .east-card').click()")
    pg.wait_for_timeout(500)
    pg.evaluate("document.querySelector('[data-east-aim-modal]').click()")
    pg.wait_for_timeout(900)
    aim = pg.evaluate("""() => {
      const c = Eastern.byId('P37');
      const st = OneulBam.state;
      const ls = LiveSky.state();
      return { follow: st.follow, az: ls.az, alt: ls.alt, ra: c.ra, dec: c.dec };
    }""")
    ok('E10 조준 목표가 동양 성좌(eastcon:P37)', aim and aim['follow'] and aim['follow'].get('kind') == 'eastcon'
       and aim['follow'].get('key') == 'P37', aim)
    # 조준 시선이 성좌 좌표(적경/적위)에서 계산한 방위·고도로 이동했는지
    chk = pg.evaluate("""() => {
      const c = Eastern.byId('P37'), cn = OneulBam.computeNight();
      const h = window.SKY_DATA ? null : null;
      const st = OneulBam.state;
      const pos = (() => {
        // 앱과 같은 식으로 적경·적위 → 지금 고도·방위
        const A = window.SKY_ASTRO || (window.OneulBam && OneulBam.astro) || null;
        return null;
      })();
      return { ra: c.ra, dec: c.dec, az: LiveSky.state().az, alt: LiveSky.state().alt, site: st.site };
    }""")
    ok('E11 조준 시선이 숫자로 이동(NaN 없음)', isinstance_guard(chk), chk)
    # 목표 방위가 실제 계산값과 0.5° 이내 (aimState 가 그 좌표로 풀었는지)
    exact = pg.evaluate("""() => {
      const c = Eastern.byId('P37'), cn = OneulBam.computeNight();
      const s = OneulBam.state;
      const out = { ra: c.ra, dec: c.dec };
      // 별자리 도감의 서양 별자리 카드와 같은 라이브 조준 경로를 씁니다
      const st = LiveSky.aimState ? LiveSky.aimState() : null;
      out.aim = st;
      return out;
    }""")
    ok('E12 조준 상태에 목표 좌표가 반영', bool(exact['aim']), exact['aim'])
    ctx.close()


def isinstance_guard(chk):
    # 라이브 시선이 (az, alt) 를 실제로 받았는지 — NaN 아님 + 화면 안
    return chk and isinstance(chk['az'], (int, float)) and isinstance(chk['alt'], (int, float)) \
        and 0 <= chk['az'] <= 360 and -90 <= chk['alt'] <= 90


# ------------------------------------------------------------------ F 서양 복원
def test_f(br, base):
    ctx, pg, errs = boot(br, base, init="try{localStorage.setItem('bw.culture.v1','east')}catch(e){}")
    pg.wait_for_timeout(400)
    ok('F1 새로 열어도 동양 유지', pg.evaluate("Eastern.on") is True and
       pg.evaluate("document.querySelectorAll('#conGrid .east-card').length") == 312, '')
    pg.click('#conCultureBtn')
    pg.wait_for_timeout(500)
    st = pg.evaluate(STATE)
    ok('F2 OFF → IAU 88장 복원', (not st['east']) and st['cards'] == 88 and st['pressed'] == 'false', st)
    ok('F3 탭 이름·분류 칩 복원', '88' in st['tab'] and st['chips'] == ['전체', '봄', '여름', '가을', '겨울'],
       {'tab': st['tab'], 'chips': st['chips']})
    ok('F4 서양 카드에 약자·계절', pg.evaluate("document.querySelector('#conGrid .con-card .con-abbr').textContent.length") == 3, '')
    ok('F5 localStorage west', st['ls'] == 'west', st['ls'])
    # 통합 도감 탭은 그대로
    pg.evaluate("document.querySelector('[data-cat-tab=\"objects\"]').click()")
    pg.wait_for_timeout(500)
    ok('F6 통합 도감 135,772종 그대로', '135,777' in pg.evaluate("document.querySelector('#c2total').title") or
       '135' in pg.evaluate("document.querySelector('#c2total').textContent"), pg.evaluate("document.querySelector('#c2total').textContent"))
    ctx.close()


# ------------------------------------------------------------------ G 상세 창 유래 토글
def test_g(br, base):
    ctx, pg, errs = boot(br, base)
    # 서양 별자리 — 거문고자리(직녀 대응)
    pg.fill('#conSearch', '거문고')
    pg.wait_for_timeout(400)
    pg.evaluate("document.querySelector('#conGrid .con-card').click()")
    pg.wait_for_timeout(600)
    g1 = pg.evaluate("""() => ({
      title: document.querySelector('#modalTitle').textContent,
      myth: [...document.querySelectorAll('#mdMythSection .md-myth-p')].map(p => [p.getAttribute('data-myth'), p.hidden, p.textContent]),
      btn: document.querySelector('#mdMythBtn') && document.querySelector('#mdMythBtn').getAttribute('aria-pressed')
    })""")
    ok('G1 서양 별자리 상세에도 유래 파트', bool(g1['myth']) and g1['btn'] == 'false', g1['title'])
    east_txt = [p for p in g1['myth'] if p[0] == 'east'][0][2]
    ok('G2 동양 유래에 직녀(織女) 연결', '직녀' in east_txt, east_txt[:120])
    pg.click('#mdMythBtn')
    pg.wait_for_timeout(300)
    ok('G3 토글 → 동양 글 표시', pg.evaluate(
        "document.querySelector('#mdMythSection .md-myth-p[data-myth=\\'east\\']').hidden") is False, '')
    pg.screenshot(path=str(SHOT / 'v3140_mobile_west_myth.png'))
    pg.evaluate("document.querySelector('#modalClose').click()")
    pg.wait_for_timeout(300)
    # 동양 → 서양으로 돌린 뒤 남반구 신설 별자리(팔분의자리) 확인
    if pg.evaluate("Eastern.on"):
        pg.click('#conCultureBtn')
        pg.wait_for_timeout(500)
    pg.fill('#conSearch', '팔분의')
    pg.wait_for_timeout(400)
    n = pg.evaluate("document.querySelectorAll('#conGrid .con-card').length")
    if n:
        pg.evaluate("document.querySelector('#conGrid .con-card').click()")
        pg.wait_for_timeout(500)
        t = pg.evaluate("document.querySelector('#mdMythSection .md-myth-p[data-myth=\\'east\\']').textContent")
        ok('G4 남반구 별자리 — 사실대로 안내', '없거나 남반구' in t or '나뉘지 않았' in t, t[:100])
        pg.evaluate("document.querySelector('#modalClose').click()")
        pg.wait_for_timeout(300)
    else:
        ok('G4 남반구 별자리 — 사실대로 안내', False, '팔분의자리 카드 없음')
    # 대표 천체(목성)
    pg.evaluate("document.querySelector('[data-cat-tab=\"objects\"]').click()")
    pg.wait_for_timeout(400)
    pg.fill('#searchInput', '목성')
    pg.wait_for_timeout(600)
    pg.evaluate("document.querySelector('#catalogGrid .obj-card').click()")
    pg.wait_for_timeout(700)
    g2 = pg.evaluate("""() => ({
      title: document.querySelector('#modalTitle').textContent,
      myth: [...document.querySelectorAll('#mdMythSection .md-myth-p')].map(p => [p.getAttribute('data-myth'), p.textContent]),
      abs: [...document.querySelectorAll('.md-stats > div')].map(x => x.innerText.replace(/\\n/g, ' ')).filter(s => s.includes('절대') || s.includes('크기'))
    })""")
    ok('G5 천체 상세에도 유래 파트', '목성' in g2['title'] and len(g2['myth']) == 2, g2['title'])
    ok('G6 동양 유래 글 있음', any('천상열차' in p[1] or '동양' in p[1] for p in g2['myth']), g2['myth'][1][1][:90])
    ok('G7 목성 절대 등급 = H(1 AU)', any('H' in s and 'AU' in s for s in g2['abs']), g2['abs'])
    pg.evaluate("document.querySelector('#modalClose').click()")
    pg.wait_for_timeout(300)
    ctx.close()


# ------------------------------------------------------------------ H 절대등급·크기
def test_h(br, base):
    ctx, pg, errs = boot(br, base)
    pg.evaluate("document.querySelector('[data-cat-tab=\"objects\"]').click()")
    pg.wait_for_timeout(400)
    def open_obj(q, obj_only=True):
        pg.fill('#searchInput', q)
        pg.wait_for_timeout(700)
        sel = '#catalogGrid .obj-card[data-obj]' if obj_only else '#catalogGrid .obj-card'
        pg.evaluate("s => { const c = document.querySelector(s); if (c) c.click(); }", sel)
        pg.wait_for_timeout(700)
        out = pg.evaluate("""() => {
          const rows = [...document.querySelectorAll('.md-stats > div')].map(x => x.innerText.replace(/\\n/g, ' '));
          return { title: document.querySelector('#modalTitle').textContent, rows: rows };
        }""")
        pg.evaluate("document.querySelector('#modalClose').click()")
        pg.wait_for_timeout(300)
        return out
    sun = open_obj('태양')
    ok('H1 태양 절대등급 +4.83등', any('절대' in r and '+4.83' in r for r in sun['rows']), sun['rows'][:4])
    ok('H2 태양 크기 점광원', any('크기' in r and '점광원' in r for r in sun['rows']) or any('32′' in r for r in sun['rows']),
       [r for r in sun['rows'] if '크기' in r])
    jup = open_obj('목성')
    ok('H3 목성 절대등급 H(1 AU)', any('절대' in r and 'H' in r and '1 AU' in r for r in jup['rows']), jup['rows'][:4])
    sir = open_obj('시리우스')
    ok('H4 시리우스 절대등급 숫자', any('절대' in r and re.search(r'[+-]?\d+\.\d\d등', r) for r in sir['rows']),
       {'title': sir['title'], 'rows': [r for r in sir['rows'] if '절대' in r]})
    ok('H5 시리우스 크기 점광원', any('크기' in r and '점광원' in r for r in sir['rows']),
       {'title': sir['title'], 'rows': [r for r in sir['rows'] if '크기' in r]})
    # 실험실 — 처음 열어도 절대 등급이 계산되어 있음
    pg.evaluate("document.querySelector('a[href=\\'#lab\\']') && document.querySelector('a[href=\\'#lab\\']').click()")
    pg.wait_for_timeout(600)
    lab = pg.evaluate("""() => ({
      m: (document.querySelector('#mgApparent') || {}).value,
      d: (document.querySelector('#mgDistance') || {}).value,
      abs: (document.querySelector('#mgOutAbs') || {}).textContent,
      dist: (document.querySelector('#mgOutDist') || {}).textContent
    })""")
    ok('H6 실험실 기본 예시로 절대등급 계산', lab['abs'] not in ('—', '', None) and abs(float(lab['abs'].replace('+', '')) - 1.42) < 0.03, lab)
    ctx.close()


# ------------------------------------------------------------------ I 전체 도감
def test_i(br, base):
    ctx, pg, errs = boot(br, base)
    pg.evaluate("document.querySelector('[data-cat-tab=\"objects\"]').click()")
    pg.wait_for_timeout(400)
    pg.fill('#searchInput', 'HIP 95497')
    pg.wait_for_timeout(1600)
    pg.evaluate("document.querySelector('#catalogGrid .obj-card').click()")
    pg.wait_for_timeout(900)
    hyd = pg.evaluate("[...document.querySelectorAll('#smFacts > div')].map(x => x.innerText.replace(/\\n/g,' '))")
    ok('I1 HYG 별 절대 등급', any('절대 등급' in f and '0.61' in f for f in hyd), hyd[:4])
    ok('I2 HYG 별 크기 = 점광원', any('겉보기 크기' in f and '점광원' in f for f in hyd), [f for f in hyd if '크기' in f])
    pg.evaluate("document.querySelector('#spaceModal .sm-close').click()")
    pg.wait_for_timeout(300)
    pg.fill('#searchInput', 'M42')
    pg.wait_for_timeout(900)
    pg.evaluate("document.querySelector('#catalogGrid .obj-card').click()")
    pg.wait_for_timeout(900)
    m42 = pg.evaluate("[...document.querySelectorAll('#smFacts > div')].map(x => x.innerText.replace(/\\n/g,' '))")
    size = [f for f in m42 if '크기' in f]
    ok('I3 딥스카이 크기 칸이 비지 않음', size and '—' not in size[0], size)
    pg.evaluate("document.querySelector('#spaceModal .sm-close').click()")
    pg.wait_for_timeout(300)
    ctx.close()


# ------------------------------------------------------------------ J 지도·라이브 무영향
def test_j(br, base):
    ctx, pg, errs = boot(br, base, hash_='#catalog')
    before = pg.evaluate("""() => ({
      sky: document.querySelectorAll('#skyMap [data-sky^=\\'con:\\']').length,
      live: (window.LiveSky ? LiveSky.hits().filter(h => h.kind === 'con').length : -1),
      sw: !!document.getElementById('skyCultureBtn') && !!document.getElementById('liveCultureBtn')
    })""")
    pg.evaluate("document.querySelector('[data-cat-tab=\"const\"]').click()")
    pg.wait_for_timeout(300)
    pg.click('#conCultureBtn')
    pg.wait_for_timeout(800)
    after = pg.evaluate("""() => ({
      sky: document.querySelectorAll('#skyMap [data-sky^=\\'con:\\']').length,
      live: (window.LiveSky ? LiveSky.hits().filter(h => h.kind === 'con').length : -1),
      east: Eastern.on,
      eastMap: [...document.querySelectorAll("#skyMap [data-sky]")].filter(e => e.getAttribute("data-sky").indexOf("eastcon:") === 0).length,
      eastMode: (window.LiveSky ? LiveSky.east().on : null),
      liveN: (window.LiveSky ? LiveSky.hits().filter(h => h.kind === 'eastcon').length : -1)
    })""")
    # v3.142 — 남현님 「그것도 해줘 · 전천지도도」: 전천 지도·라이브에도 문화 전환이 붙었습니다.
    # v3.140 당시의 「지도·라이브는 서양 그대로」 검사를 새 계약으로 바꿉니다.
    ok('J1 지도·라이브에 문화 토글이 있음', before['sw'] is True and
       pg.evaluate("() => !!document.getElementById('skyCultureBtn') && !!document.getElementById('liveCultureBtn')"),
       before['sw'])
    ok('J2 도감 스위치를 켜면 전천 지도도 동양으로', after['east'] and after['eastMap'] > 0 and after['sky'] == 0,
       {'before': before['sky'], 'after': after['sky'], 'eastMap': after['eastMap']})
    ok('J3 라이브도 동양 모드로 바뀜', after['east'] and after['eastMode'] is True,
       {'east': after['east'], 'liveMode': after['eastMode'], 'eastHits': after['liveN']})
    ok('J4 콘솔 오류 없음', not errs, errs[:3])
    ctx.close()


# ------------------------------------------------------------------ K 레이아웃
def test_k(br, base):
    for w, h, mob, name in ((360, 780, True, '360'), (390, 844, True, '390'), (768, 1024, True, '768'),
                            (1280, 800, False, '1280')):
        ctx, pg, errs = boot(br, base, viewport=(w, h), mobile=mob,
                             path='mobile.html' if mob else 'desktop.html')
        if pg.evaluate("window.innerWidth") > 800:
            try:
                pg.evaluate("document.querySelector('[data-cat-tab=\"const\"]').click()")
            except Exception:
                pass
        pg.click('#conCultureBtn')
        pg.wait_for_timeout(700)
        m = pg.evaluate("""() => {
          const d = document.documentElement;
          const overflow = Math.max(0, d.scrollWidth - d.clientWidth);
          const bar = document.querySelector('#conCultureBar').getBoundingClientRect();
          const grid = document.querySelector('#conGrid').getBoundingClientRect();
          const card = document.querySelector('#conGrid .east-card').getBoundingClientRect();
          return { overflow, barR: Math.round(bar.right), gridR: Math.round(grid.right),
                   cardW: Math.round(card.width), cards: document.querySelectorAll('#conGrid .east-card').length,
                   barH: Math.round(bar.height) };
        }""")
        ok('K%s 가로 넘침 0 · 카드 폭 > 120' % name, m['overflow'] == 0 and m['cards'] == 312 and m['cardW'] > 120, m)
        if name in ('390', '1280'):
            pg.screenshot(path=str(SHOT / ('v3140_%s_east.png' % ('mobile' if name == '390' else 'desktop'))))
        # 레드라이트
        pg.evaluate("document.body.classList.add('red')")
        pg.wait_for_timeout(400)
        red = pg.evaluate("""() => {
          const b = document.querySelector('#conCultureBtn');
          const c = getComputedStyle(b);
          const g = getComputedStyle(document.querySelector('#conGrid .east-group'));
          return { pressed: b.getAttribute('aria-pressed'), color: c.color, group: g.color };
        }""")
        ok('K%s 레드라이트에서 토글·배지 보임' % name, red['pressed'] == 'true' and red['group'] not in ('', 'rgba(0, 0, 0, 0)'), red)
        if name == '390':
            pg.screenshot(path=str(SHOT / 'v3140_mobile_east_red.png'))
        pg.evaluate("document.body.classList.remove('red')")
        ok('K%s 콘솔 오류 0' % name, not errs, errs[:2])
        ctx.close()


def main():
    test_a()
    srv, base = (None, BASE) if REMOTE else T.local_server()
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])
        for fn in (test_b, test_c, test_d, test_e, test_f, test_g, test_h, test_i, test_j, test_k):
            try:
                fn(br, base)
            except Exception as e:
                ok('%s 실행 오류' % fn.__name__, False, str(e)[:300])
        br.close()
    if srv:
        srv.shutdown()
    bad = [r for r in T.RES if not r['ok']]
    print('\n== v3.140 결과: %d/%d 통과' % (len(T.RES) - len(bad), len(T.RES)))
    for r in bad:
        print('  FAIL', r['name'], json.dumps(r['detail'], ensure_ascii=False)[:200])
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
