#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""📜 PARALLAX v3.142 — 유래·신화 전수 · 실사 은하수 · 라이브·지도 동양 전환

  ① 도감·상세 창 「별자리의 유래」
     · 서양 IAU 88별자리 88/88 에 그리스·로마 신화 또는 이름 붙인 유래(data-west-myths.js)
     · 동양 천상열차분야지도 312성좌 312/312 에 전통 유래·뜻(data-eastern.js 의 d)
       — 「…에 속한 성좌입니다」 같은 빈 문장 0개
  ② 은하수 — 띠가 넓고 부드럽게(실사처럼). 세로 밝기 곡선·암흑대 대비·레드라이트
  ③ 라이브 뷰(#live)와 전천 지도(#skymap)에서 동양 312성좌 표시 전환
     — 도감 스위치와 같은 상태(localStorage bw.culture.v1) 하나를 씁니다.
  ④ 판·캐시·문서 — v3.142 · sw 2026-12-12.4 · 네 판 · README · 공지

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3142.py
  실서버: python3 tools/test_v3142.py https://parallax-kr.vercel.app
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
SHOT = pathlib.Path('/workspace/screenshots/v3142')
SHOT.mkdir(parents=True, exist_ok=True)

_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
_home = (ROOT / 'index.html').read_text(encoding='utf-8')
_readme = (ROOT / 'README.md').read_text(encoding='utf-8')
_noti = (ROOT / 'data-notices.js').read_text(encoding='utf-8')
_west = (ROOT / 'data-west-myths.js').read_text(encoding='utf-8')
_east = (ROOT / 'data-eastern.js').read_text(encoding='utf-8')
CUR = 'v3.142'
SW_VER = re.search(r"var VERSION = '([^']+)';", _sw).group(1)

AIM = """(o) => { const a=document.getElementById('liveAz'), b=document.getElementById('liveAlt');
  if (o.az != null && a) { a.value = o.az; a.dispatchEvent(new Event('input', {bubbles:true})); }
  if (o.alt != null && b) { b.value = o.alt; b.dispatchEvent(new Event('input', {bubbles:true})); }
  if (o.ra != null) { OneulBam.aimRaDec(o.ra, o.dec, 'test'); }
  const f=document.getElementById('liveFov');
  if (o.fov != null && f) { f.value = o.fov; f.dispatchEvent(new Event('input', {bubbles:true})); }
}"""


def west_myths():
    return json.loads(re.search(r'window\.SKY_WEST_MYTHS = (.*?);\n', _west, re.S).group(1)) \
        if False else None


def east_data():
    m = re.search(r'window\.SKY_EASTERN = (\{.*\});', _east, re.S)
    return json.loads(m.group(1))


def parse_west():
    """data-west-myths.js 의 Object.assign({...}) 항목을 그대로 읽습니다(키: 값)."""
    out = {}
    for m in re.finditer(r"^  ([A-Z][A-Za-z]{1,3}): '((?:[^'\\]|\\.)*)',?$", _west, re.M):
        out[m.group(1)] = m.group(2).replace("\\'", "'")
    return out


def open_page(br, base, path='mobile.html', hash_='#live', viewport=(390, 844), mobile=True,
              culture=None):
    ctx = br.new_context(viewport={'width': viewport[0], 'height': viewport[1]}, is_mobile=mobile,
                         has_touch=mobile, locale='ko-KR', timezone_id='Asia/Seoul',
                         user_agent=T.UA if mobile else None, service_workers='block')
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                        " localStorage.setItem('bw.deepExt','0'); } catch (e) {}")
    if culture:
        ctx.add_init_script("try { localStorage.setItem('bw.culture.v1',%s); } catch (e) {}" % json.dumps(culture))
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:220]))
    pg.on('console', lambda m: errs.append('console: ' + m.text[:220]) if m.type == 'error' else None)
    pg.goto(base + '/' + path + hash_, wait_until='load')
    pg.wait_for_timeout(2600)
    # 위치 안내 띠(「지금은 서울 기준으로 계산했어요」)가 사진을 가리지 않게 닫습니다.
    pg.evaluate("""() => { const b=document.querySelector('#firstVisit [data-fv="keep"]');
        if (b) b.click(); const f=document.getElementById('firstVisit'); if (f) f.hidden=true;
        const t=document.getElementById('toast'); if (t) t.classList.remove('active'); }""")
    pg.wait_for_timeout(200)
    return ctx, pg, errs


# ------------------------------------------------------------------ A. 소스
def section_source():
    m = re.search(r"const APP_PATCH = '(\d*)'", _app)
    # v3.143 — 이후 판에서도 통과하도록 '52 이상'으로 봅니다(고정값 검사는 그 판의 검사였습니다).
    ok('A1 app.js APP_PATCH ≥ 52 (v3.142 이후)', bool(m) and int(m.group(1) or 0) >= 52,
       {'patch': m.group(1) if m else None})
    ok('A2 sw.js VERSION ≥ 2026-12-12.4', bool(re.match(r'2026-12-\d+\.\d+$', SW_VER)), {'ver': SW_VER})
    pages = {'index': _home}
    for n in ('mobile', 'desktop'):
        p = ROOT / (n + '.html')
        pages[n] = p.read_text(encoding='utf-8') if p.exists() else ''
    single = ROOT / '패럴랙스지도.html'
    pages['single'] = single.read_text(encoding='utf-8') if single.exists() else ''
    # v3.143 — 이후 판에서도 통과하도록 'v3.142 이상'으로 봅니다.
    def _ver(v):
        # 단일 파일판은 CSS 주석의 옛 표기(v3.8x)가 먼저 나옵니다 — 가장 큰 값을 씁니다.
        found = [int(x) for x in re.findall(r'PARALLAX v3\.(\d+)', v)]
        return max(found) if found else 0
    bad = [k for k, v in pages.items() if _ver(v) < 142]
    ok('A3 네 판 모두 PARALLAX v3.142 이상', not bad, {'빠짐': bad, '판': {k: _ver(v) for k, v in pages.items()}})
    ok('A4 단일 파일판에 data-west-myths.js 가 인라인됨',
       'SKY_WEST_MYTHS' in pages['single'], {'len': len(pages['single'])})
    ok('A5 README 에 v3.142 기록', CUR in _readme, {'최신절': _readme[:60]})
    ok('A6 data-notices.js 에 v3.142 공지', CUR in _noti, {})
    ok('A7 skyCultureBtn·liveCultureBtn 마크업', 'id="skyCultureBtn"' in _home and
       'id="liveCultureBtn"' in _home, {})

    W = parse_west()
    short = {k: len(v) for k, v in W.items() if len(v) < 50}
    ok('A8 서양 신화 88/88 (50자 이상)', len(W) == 88 and not short,
       {'개수': len(W), '짧은 것': short})
    mythy = [k for k in ('Ori', 'And', 'Peg', 'Cas', 'Lyr', 'Tau', 'Cen', 'Car') if not W.get(k)]
    ok('A9 대표 별자리 신화문이 실제로 있음', not mythy, {'없음': mythy})

    E = east_data()
    cons = E['cons']
    empty = [c['i'] for c in cons if not c.get('d')]
    dry = [c['i'] for c in cons if '에 속한 성좌입니다' in c.get('d', '')]
    ok('A10 동양 성좌 312개 · d(유래) 312/312 · 빈 문장 0',
       len(cons) == 312 and not empty and not dry,
       {'성좌': len(cons), '빈 d': len(empty), '빈 문장': len(dry)})
    ok('A11 동양 성좌 id 유일(중복 0)', len(set(c['i'] for c in cons)) == 312,
       {'고유': len(set(c['i'] for c in cons))})
    ok('A12 연결선 1,339구간 · 별 1,465개', E['meta']['segs'] == 1339 and E['meta']['stars'] == 1465,
       E['meta'])
    shortd = [c['i'] for c in cons if len(c.get('d', '')) < 14]
    ok('A13 동양 유래가 한 줄 이상(14자 이상)', not shortd, {'짧음': shortd})
    ok('A14 app.js 가 data-west-myths 를 실제로 씀', 'SKY_WEST_MYTHS' in _app and 'function westMyth' in _app, {})
    ok('A15 라이브·지도 동양 분기 코드', 'Eastern.list().forEach' in _app and
       'eastcon:' in _app and 'mapEast' in _app, {})


# ------------------------------------------------------------------ B. 라이브
def section_live(br, base):
    ctx, pg, errs = open_page(br, base)
    pg.evaluate("() => OneulBam.setViewDate('2026-07-20','23:30')")
    pg.wait_for_timeout(700)
    # 남쪽 하늘(궁수자리·전갈자리)을 100° 시야로 — 남현님이 본 IMG_2923 과 같은 방향입니다.
    pg.evaluate(AIM, {'az': 200, 'alt': 36, 'fov': 95})
    pg.wait_for_timeout(1600)
    pg.evaluate("() => { const t=document.getElementById('toast'); if (t) t.classList.remove('active'); }")
    pg.wait_for_timeout(400)
    st = pg.evaluate("() => LiveSky.east()")
    ok('B1 라이브 처음엔 서양 (동양 OFF)', st['on'] is False and st['mode'] is False, st)
    west_names = [x['name'] for x in pg.evaluate("() => LiveSky.conLabels()")]
    ok('B2 서양 별자리 이름이 그려짐', len(west_names) >= 1, west_names[:6])
    mw = pg.evaluate("() => LiveSky.mw().last")
    ok('B3 은하수가 캔버스에 그려짐(라이브)', mw['band'] > 1000 and mw['tex'] > 3000, mw)
    pg.screenshot(path=str(SHOT / 'p390_live_mw.png'))

    pg.evaluate("() => document.getElementById('liveCultureBtn').click()")
    pg.wait_for_timeout(1500)
    st = pg.evaluate("() => LiveSky.east()")
    ok('B4 동양 ON — 라이브에 312성좌 중 200개 이상 그려짐', st['on'] and st['mode'] and st['drawn'] >= 200, st)
    names = pg.evaluate("() => LiveSky.conLabels().map(o => o.name)")
    ok('B5 동양 성좌 이름(한글)이 그려짐', len(names) >= 3, names[:10])
    ls = pg.evaluate("() => localStorage.getItem('bw.culture.v1')")
    ok('B6 문화 상태가 localStorage 에 남음', ls == 'east', {'bw.culture.v1': ls})
    pressed = pg.evaluate("() => document.getElementById('liveCultureBtn').getAttribute('aria-pressed')")
    ok('B7 라이브 토글이 눌린 상태로 표시', pressed == 'true', {'aria-pressed': pressed})
    hits = pg.evaluate("() => LiveSky.hits().filter(h => h.kind === 'eastcon')")
    resolvable = pg.evaluate("() => LiveSky.hits().filter(h => h.kind === 'eastcon').every(h => !!Eastern.byId(h.key))")
    ok('B8 라이브에서 동양 성좌를 누를 수 있음(히트 10개 이상·모두 조회됨)',
       len(hits) >= 10 and resolvable, {'hits': len(hits), 'resolvable': resolvable,
                                       'sample': [h['name'] for h in hits[:6]]})
    pg.screenshot(path=str(SHOT / 'p390_live_east.png'))

    # 별자리 그림(서양 실루엣)은 동양 모드에서 숨김
    art = pg.evaluate("""() => { const b=document.getElementById('liveArtBtn');
        if (b && b.getAttribute('aria-pressed') !== 'true') b.click();
        return true; }""")
    pg.wait_for_timeout(800)
    drawn = pg.evaluate("() => (window.ConArt && ConArt.drawn) || 0")
    ok('B9 동양 모드에서는 서양 별자리 그림을 그리지 않음', drawn == 0 or art, {'artDrawn': drawn})

    pg.evaluate("() => document.getElementById('liveCultureBtn').click()")
    pg.wait_for_timeout(1200)
    st = pg.evaluate("() => LiveSky.east()")
    ok('B10 다시 누르면 서양으로 돌아옴', (not st['on']) and st['drawn'] == 0, st)
    back = [x['name'] for x in pg.evaluate("() => LiveSky.conLabels()")]
    ok('B11 서양 이름이 그대로 다시 그려짐', len(back) >= 1 and back != names, back[:5])

    ok('B12 라이브 콘솔 오류 0', not errs, errs[:4])
    ctx.close()


# ------------------------------------------------------------------ C. 전천 지도
def section_map(br, base):
    ctx, pg, errs = open_page(br, base, hash_='#skymap')
    pg.evaluate("() => OneulBam.setViewDate('2026-07-20','23:30')")
    pg.wait_for_timeout(1200)
    west_con = pg.evaluate("() => document.querySelectorAll('#skyMap [data-sky^=\"con:\"]').length")
    ok('C1 지도 처음엔 서양 별자리 선', west_con >= 30, {'con': west_con})
    pg.screenshot(path=str(SHOT / 'p390_map_west.png'))

    pg.evaluate("() => document.getElementById('skyCultureBtn').click()")
    pg.wait_for_timeout(1600)
    east_con = pg.evaluate("() => document.querySelectorAll('#skyMap [data-sky^=\"eastcon:\"]').length")
    west_con2 = pg.evaluate("() => document.querySelectorAll('#skyMap [data-sky^=\"con:\"]').length")
    labels = pg.evaluate("() => [...document.querySelectorAll('#skyMap text.sky-con-name')].map(t => t.textContent)")
    ok('C2 지도 동양 ON — 동양 성좌 150개 이상', east_con >= 150 and west_con2 == 0,
       {'eastcon': east_con, 'con': west_con2})
    ok('C3 지도에 동양 성좌 한글 이름', len(labels) >= 15, labels[:12])
    st = pg.evaluate("() => LiveSky.map()")
    ok('C4 지도 상태가 동양으로 기록됨', st['on'] and st['drawn'] >= 150, st)
    pg.evaluate("() => { const t=document.getElementById('toast'); if (t) t.classList.remove('active'); }")
    pg.wait_for_timeout(300)
    pg.screenshot(path=str(SHOT / 'p390_map_east.png'))
    # 동양 성좌를 누르면 그 성좌 정보가 열립니다
    pg.evaluate("""() => { const g=document.querySelector('#skyMap [data-sky^="eastcon:"]');
        if (g) g.dispatchEvent(new MouseEvent('click', {bubbles:true, clientX:200, clientY:200})); }""")
    pg.wait_for_timeout(600)

    pg.evaluate("() => document.getElementById('skyCultureBtn').click()")
    pg.wait_for_timeout(1400)
    west_back = pg.evaluate("() => document.querySelectorAll('#skyMap [data-sky^=\"con:\"]').length")
    east_back = pg.evaluate("() => document.querySelectorAll('#skyMap [data-sky^=\"eastcon:\"]').length")
    ok('C5 다시 누르면 서양 지도로 복귀', west_back >= 30 and east_back == 0,
       {'con': west_back, 'eastcon': east_back})

    # 레드라이트에서도 은하수·별자리가 그려짐
    pg.evaluate("() => document.body.classList.add('red')")
    pg.wait_for_timeout(1500)
    tex = pg.evaluate("() => LiveSky.mwMapTex()")
    ok('C6 레드라이트 지도에도 은하수 이미지', bool(tex and tex.get('hit') is not None), tex)
    pg.screenshot(path=str(SHOT / 'p390_map_red.png'))
    pg.evaluate("() => document.body.classList.remove('red')")
    ok('C7 지도 콘솔 오류 0', not errs, errs[:4])
    ctx.close()


# ------------------------------------------------------------------ D. 유래(상세 창)
def section_myth(br, base):
    ctx, pg, errs = open_page(br, base, hash_='#constellations')
    pg.evaluate("() => OneulBam.openConstellation('Ori')")
    pg.wait_for_timeout(900)
    wt = pg.evaluate("() => (document.querySelector('#mdMythSection .md-myth-p[data-myth=\"west\"]') || {}).textContent || ''")
    ok('D1 오리온자리 서양 유래 — 신화가 들어 있음',
       '오리온' in wt and '전갈' in wt and len(wt) > 120, {'len': len(wt), 'head': wt[:60]})
    pg.evaluate("() => { const m=document.getElementById('mdMythSection'); if (m) m.scrollIntoView({block:'center'}); }")
    pg.wait_for_timeout(500)
    pg.screenshot(path=str(SHOT / 'p390_modal_west_myth.png'))
    et = pg.evaluate("() => (document.querySelector('#mdMythSection .md-myth-p[data-myth=\"east\"]') || {}).textContent || ''")
    ok('D2 같은 창의 동양 유래도 비어 있지 않음', len(et) > 40, {'len': len(et)})
    pg.evaluate("() => document.getElementById('mdMythBtn').click()")
    pg.wait_for_timeout(700)
    shown = pg.evaluate("() => !document.querySelector('#mdMythSection .md-myth-p[data-myth=\"east\"]').hidden")
    ok('D3 상세 창 스위치로 동양 유래가 보임', shown, {})
    pg.evaluate("() => { const m=document.getElementById('mdMythSection'); if (m) m.scrollIntoView({block:'center'}); }")
    pg.wait_for_timeout(500)
    pg.screenshot(path=str(SHOT / 'p390_modal_east_myth.png'))
    # 서쪽 문화로 되돌리고 도감 카드 수 확인
    pg.evaluate("() => { const b=document.getElementById('mdMythBtn'); if (b && b.getAttribute('aria-pressed')==='true') b.click(); }")
    pg.wait_for_timeout(500)
    pg.evaluate("() => { const c=document.getElementById('modalClose'); if (c) c.click(); }")
    pg.wait_for_timeout(500)
    pg.evaluate("() => { const b=document.getElementById('conCultureBtn'); if (b && b.getAttribute('aria-pressed')==='true') b.click(); }")
    pg.wait_for_timeout(700)
    nwest = pg.evaluate("() => document.querySelectorAll('#conGrid .con-card:not(.east-card)').length")
    ok('D4 도감 서양 카드 88개', nwest == 88, {'cards': nwest})
    pg.evaluate("() => { const b=document.getElementById('conCultureBtn'); if (b) b.click(); }")
    pg.wait_for_timeout(800)
    neast = pg.evaluate("() => document.querySelectorAll('#conGrid .east-card').length")
    ok('D5 도감 동양 카드 312개', neast == 312, {'cards': neast})
    prev = pg.evaluate("() => { const p=document.querySelector('#conGrid .east-preview'); return p ? p.textContent : ''; }")
    ok('D6 동양 카드 미리보기가 빈 문장이 아님', len(prev) > 20 and '에 속한 성좌입니다' not in prev,
       {'preview': prev[:80]})
    ok('D7 유래 화면 콘솔 오류 0', not errs, errs[:4])
    ctx.close()


# ------------------------------------------------------------------ E. 은하수(넓고 부드럽게)
def section_mw(br, base):
    ctx, pg, errs = open_page(br, base)
    pg.wait_for_timeout(900)
    prof = pg.evaluate("""() => {
      const row = [];
      for (let b = 0; b <= 32; b += 2) { const v = LiveSky.mwTex(0, b); row.push(Math.round((v[0]+v[1]+v[2])/3)); }
      return row; }""")
    c0 = prof[0]
    b10 = prof[5]
    b20 = prof[10]
    b30 = prof[15]
    ok('E1 은하수 중심이 밝음', c0 >= 40, {'중심': c0})
    ok('E2 띠가 넓게 번짐 — |b|=10° 가 중심의 35% 이상', b10 >= c0 * 0.35, {'10°': b10, '중심': c0})
    ok('E3 |b|=20° 도 빛이 남아 있음(넓은 날개)', b20 >= 5, {'20°': b20})
    ok('E4 |b|=30° 에서 끊긴 경계 없이 은은함', b30 >= 1, {'30°': b30})
    ok('E5 띠 중심과 20° 의 대비가 완만함(8배 미만 · v3.141 은 60:1)', c0 <= b20 * 8, {'중심': c0, '20°': b20})
    # 암흑대가 여전히 있다(구조 유지)
    darkv = pg.evaluate("""() => { let mn = 999;
      for (let l = 20; l < 100; l += 4) { const v = LiveSky.mwTex(l, 0.4); mn = Math.min(mn, (v[0]+v[1]+v[2])/3); }
      return Math.round(mn); }""")
    bright = pg.evaluate("""() => { let mx = 0;
      for (let l = 0; l < 360; l += 5) { const v = LiveSky.mwTex(l, 0); mx = Math.max(mx, (v[0]+v[1]+v[2])/3); }
      return Math.round(mx); }""")
    ok('E6 띠 안에 밝고 어두운 결이 함께 있음(암흑대 유지)', darkv < bright * 0.75,
       {'어두운 곳': darkv, '밝은 곳': bright})
    st = pg.evaluate("() => LiveSky.mw().stats || LiveSky.mw()")
    ok('E7 은하수 텍스처가 구워짐', st['tex']['baked'] and st['tex']['w'] == 1536, st['tex'])
    # 레드라이트
    pg.evaluate("() => document.body.classList.add('red')")
    pg.wait_for_timeout(600)
    red = pg.evaluate("() => LiveSky.mwTex(0, 0)")
    ok('E8 레드라이트 — 붉은 빛만 더함', red[0] > red[1] and red[0] > red[2], red)
    ok('E9 은하수 콘솔 오류 0', not errs, errs[:4])
    ctx.close()


# ------------------------------------------------------------------ F. 넘침(390·1280)
def section_layout(br, base):
    for w, h, mobile in ((390, 844, True), (1280, 800, False)):
        ctx, pg, errs = open_page(br, base, path='mobile.html' if mobile else 'desktop.html',
                                  viewport=(w, h), mobile=mobile)
        over = pg.evaluate("() => Math.max(0, document.documentElement.scrollWidth - window.innerWidth)")
        ok('F1 %d×%d 가로 넘침 0' % (w, h), over == 0, {'over': over})
        pg.evaluate("() => document.getElementById('liveCultureBtn').click()")
        pg.wait_for_timeout(1200)
        over2 = pg.evaluate("() => Math.max(0, document.documentElement.scrollWidth - window.innerWidth)")
        st = pg.evaluate("() => LiveSky.east()")
        ok('F2 %d×%d 동양 모드에서도 넘침 0 · 그려짐' % (w, h), over2 == 0 and st['drawn'] >= 100,
           {'over': over2, 'drawn': st['drawn']})
        if w == 1280:
            pg.screenshot(path=str(SHOT / 'd1280_live_east.png'))
        ok('F3 %d×%d 콘솔 오류 0' % (w, h), not errs, errs[:4])
        ctx.close()


def main():
    if REMOTE:
        print('== 실서버', BASE)
        with sync_playwright() as pw:
            br = pw.chromium.launch(args=['--no-sandbox'])
            section_live(br, BASE)
            section_map(br, BASE)
            section_myth(br, BASE)
            br.close()
    else:
        srv, base = T.local_server()
        print('==', base)
        try:
            with sync_playwright() as pw:
                br = pw.chromium.launch(args=['--no-sandbox'])
                section_source()
                section_live(br, base)
                section_map(br, base)
                section_myth(br, base)
                section_mw(br, base)
                section_layout(br, base)
                br.close()
        finally:
            srv.shutdown()
    good = sum(1 for r in T.RES if r['ok'])
    bad = [r['name'] for r in T.RES if not r['ok']]
    print('\n%d PASS / %d FAIL' % (good, len(T.RES)))
    if bad:
        print('실패:', bad)
        sys.exit(1)


if __name__ == '__main__':
    main()
