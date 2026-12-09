#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🔭 PARALLAX v3.110 — 도감 메시에 110종·유명 천체 전수 보강 · 통합 검색 · 라이브뷰 천체 찾기

이번 회차
  A  데이터 — 메시에 110종 모두 한국어 이름·거리·설명 · 유명 NGC/IC · 밝은 별 이름
  B  파일 — space-ui.js(한국어 이름표·청크 병합 보호·검색 API) · app.js(통합 검색·aimWide) ·
     live-find.js · index.html(찾기 버튼·카드) · build.py
  C  통합 검색 — 상단 「천체 검색」이 대표 52종 + 전체 도감을 한 목록으로:
     「메시에」 110 · 「M4」 1 · 「말머리 성운」 · 「솜브레로 은하」 · 「M42」 대표 우선
  D  전체 도감 — 「메시에」 110종 · 별자리 필터·카드 한글화 · 상세 모달의 M 번호·한글 별자리·거리
  E  라이브뷰 — 🔍 천체 찾기 카드 · 「메시에」 110 · M4·말머리 성운 선택 → 찾기 안내(시선 이동)
  F  조작키 문구 — 「조준」·「방향 맞추기」가 화면에서 사라지고 「라이브뷰에서 찾기」·「나침반 맞추기」로
  G  버전 — 네 판 PARALLAX v3.110 · sw.js 2026-12-08.2 · README
  H  화면 — 390·1280 가로 넘침 0 · 콘솔 오류 0 · 찾기 카드가 화면 안

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3110.py
  실서버: python3 tools/test_v3110.py https://parallax-kr.vercel.app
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
_su = (ROOT / 'space-ui.js').read_text(encoding='utf-8')
_lf = (ROOT / 'live-find.js').read_text(encoding='utf-8') if (ROOT / 'live-find.js').exists() else ''
_idx = (ROOT / 'index.html').read_text(encoding='utf-8')
_sw = re.search(r"var VERSION = '([^']+)'", (ROOT / 'sw.js').read_text(encoding='utf-8')).group(1)
_n = int(re.search(r"const APP_RELEASE = '(\d+)'", _app).group(1))
_p = int(re.search(r"const APP_PATCH = '(\d*)'", _app).group(1) or 0)
VER = 'PARALLAX v%d.%d' % (_n // 10, (_n % 10) * 10 + _p)

_cat_src = (ROOT / 'data-catalog.js').read_text(encoding='utf-8')
CAT = json.loads(_cat_src[_cat_src.index('{'):].rstrip().rstrip(';'))
ITEMS = CAT['items']
BY = {o['i']: o for o in ITEMS}
HAS_KO = re.compile(r'[가-힣]')


def messier(n):
    return BY.get('M%d' % n)


def unified(pg, q, wait=520):
    pg.fill('#searchInput', q)
    pg.wait_for_timeout(wait)
    return pg.evaluate("""() => {
        const g = document.getElementById('catalogGrid');
        const cards = [...g.querySelectorAll('.obj-card')];
        return {
            count: document.getElementById('catalogCount').textContent,
            cards: cards.length,
            wide: g.querySelectorAll('.obj-card-wide').length,
            names: [...g.querySelectorAll('.obj-name')].map(e => e.textContent.trim()),
            badges: [...g.querySelectorAll('.obj-card-wide .obj-mbadge')].map(e => e.textContent.trim()),
            note: document.getElementById('wideHits').hidden ? '' : document.getElementById('wideHits').textContent,
            nsBody: document.getElementById('catalogGrid').innerHTML.length
        };
    }""")


def c2(pg, q, wait=520):
    pg.fill('#c2q', q)
    pg.wait_for_timeout(wait)
    return pg.evaluate("""() => {
        const g = document.getElementById('c2grid');
        return {
            count: document.getElementById('c2count').textContent,
            names: [...g.querySelectorAll('.c2-name')].map(e => e.textContent.trim()),
            metas: [...g.querySelectorAll('.c2-meta')].map(e => e.textContent.trim())
        };
    }""")


def live_find(pg, q, wait=520):
    pg.fill('#liveFindQ', q)
    pg.wait_for_timeout(wait)
    return pg.evaluate("""() => {
        const b = document.getElementById('liveFindBody');
        return {
            cnt: document.getElementById('liveFindCount').textContent,
            rows: b.querySelectorAll('.lf-find-row').length,
            names: [...b.querySelectorAll('.lf-find-row b')].map(e => e.textContent.trim())
        };
    }""")


def run(base):
    # ------------------------------------------------------------------ A · 데이터
    ms = [messier(i) for i in range(1, 111)]
    ok('A1 메시에 M1~M110 모두 있음', all(ms) and len(ms) == 110, sum(1 for m in ms if m))
    named = [m for m in ms if m and HAS_KO.search(m.get('ko') or '') and m['ko'] != m['i']]
    ok('A2 메시에 110종 모두 한국어 이름', len(named) == 110, [m['i'] for m in ms if m not in named][:5])
    dist = [m for m in ms if isinstance(m.get('d'), (int, float)) and m['d'] > 0]
    ok('A3 메시에 110종 모두 거리(광년)', len(dist) == 110, [m['i'] for m in ms if m not in dist][:5])
    desc = [m for m in ms if len(m.get('x') or '') >= 20]
    ok('A4 메시에 110종 모두 설명', len(desc) == 110, [m['i'] for m in ms if m not in desc][:5])
    ok('A5 메시에 번호(M 필드) 110', sum(1 for o in ITEMS if o.get('M')) == 110,
       sum(1 for o in ITEMS if o.get('M')))
    ok('A6 잘못된 종류 바로잡음 — M40 이중성 · M73 성협 · M102 은하',
       BY['M40']['t'] == 'dstar' and BY['M73']['t'] == '*Ass' and BY['M102']['t'] == 'G',
       (BY['M40']['t'], BY['M73']['t'], BY['M102']['t']))
    ok('A7 별자리 빈 값 없음 — M40 큰곰 · M45 황소 · M102 용',
       BY['M40']['c'] == 'UMa' and BY['M45']['c'] == 'Tau' and BY['M102']['c'] == 'Dra',
       (BY['M40']['c'], BY['M45']['c'], BY['M102']['c']))

    famous = {
        'IC0434': '말머리 성운', 'NGC2237': '장미 성운', 'NGC2024': '불꽃 성운',
        'NGC6543': '고양이 눈 성운', 'NGC6960': '베일 성운 (서쪽)', 'NGC6992': '베일 성운 (동쪽)',
        'NGC5139': '오메가 센타우리', 'NGC3372': '에타 카리나 성운', 'NGC7293': '나선 성운',
        'NGC0253': '조각가자리 은하', 'NGC0891': '은빛 조각 은하', 'NGC4565': '바늘 은하',
        'NGC7635': '거품 성운', 'NGC1499': '캘리포니아 성운', 'NGC6888': '초승달 성운',
        'NGC4755': '보석상자 성단', 'NGC2392': '에스키모 성운', 'NGC6302': '나비 성운',
        'NGC5128': '센타우루스자리 A', 'NGC7000': '북아메리카 성운', 'NGC2070': '타란툴라 성운',
    }
    bad = [(k, v) for k, v in famous.items() if k not in BY or BY[k].get('ko') != v]
    ok('A8 유명 NGC/IC 천체 21종 이름', not bad, bad[:4])
    ok('A9 내장 목록에 없던 유명 천체 추가 — 불꽃·장미·보석상자 등',
       all(k in BY for k in ('NGC2024', 'NGC2237', 'NGC4755', 'NGC0869', 'NGC0884', 'IC1396')),
       [k for k in ('NGC2024', 'NGC2237', 'NGC4755', 'NGC0869', 'NGC0884', 'IC1396') if k not in BY])

    stars = {'Sirius': '시리우스', 'Alnitak': '알니탁', 'Alnilam': '알닐람', 'Mintaka': '민타카',
             'Mira': '미라', 'Algol': '알골', 'Denebola': '데네볼라', 'Arcturus': '아크투루스',
             'Spica': '스피카', 'Antares': '안타레스', 'Fomalhaut': '포말하우트', 'Vega': '베가'}
    bad = [(k, v) for k, v in stars.items() if k not in BY or BY[k].get('ko') != v]
    ok('A10 밝은 별 한국어 이름 12종', not bad, bad[:4])
    stars_all = [o for o in ITEMS if o.get('t') in ('star', 'var')]
    unnamed = [o for o in stars_all if not HAS_KO.search(o.get('ko') or '')]
    ok('A11 별·변광성 한국어 이름 채움', len(unnamed) <= 5, {'total': len(stars_all), 'unnamed': [o['i'] for o in unnamed][:6]})
    ok('A12 설명 없는 항목 0', not [o for o in ITEMS if not o.get('x')], len([o for o in ITEMS if not o.get('x')]))
    ok('A13 meta.count == 실제 개수', CAT['meta']['count'] == len(ITEMS), (CAT['meta']['count'], len(ITEMS)))
    ok('A14 개인 위치(오산·세마동) 없음', '세마동' not in _cat_src and '오산' not in _cat_src)

    # ------------------------------------------------------------------ B · 파일
    ok('B1 space-ui — 한국어 이름표(CON_KO·displayId·conName) 노출',
       'window.SPACE_LABELS' in _su and 'Se1:' in _su and 'function displayId' in _su)
    ok('B2 space-ui — 청크 병합이 빈 값으로 덮어쓰지 않음', 'function mergeItem' in _su and 'mergeItem(row.o, o)' in _su)
    ok('B3 space-ui — 검색·찾기 API(searchCatalog·aimCatalogId·loadIndex)',
       'searchCatalog:' in _su and 'aimCatalogId:' in _su and 'loadIndex:' in _su)
    ok('B4 app.js — 통합 검색(searchWide·wideCardHtml·aimWide)',
       'function searchWide' in _app and 'function wideCardHtml' in _app and 'function aimWide' in _app)
    ok('B5 app.js — 하늘 전체 도감 항목 위치 추적(skyInfo wide)',
       "if (kind === 'wide') return wideInfo(key);" in _app and "state.follow = { kind: 'wide'" in _app)
    ok('B6 live-find.js — 찾기 카드', 'window.SkyLiveFind' in _lf and 'aimWide' in _lf)
    ok('B7 index.html — 🔍 버튼·카드·스크립트',
       'id="liveFindBtn"' in _idx and 'id="liveFindCard"' in _idx and 'live-find.js' in _idx)
    ok('B8 build.py — live-find.js 포함', "'live-find.js'" in (ROOT / 'build.py').read_text(encoding='utf-8'))

    # ------------------------------------------------------------------ F · 문구(정적)
    body_ui = _idx
    ok('F1 화면 문구에 「조준」 없음', body_ui.count('조준') == 0, body_ui.count('조준'))
    ok('F2 「방향 맞추기」 대신 「나침반 맞추기」', '방향 맞추기' not in body_ui and '나침반 맞추기' in body_ui)
    ok('F3 도감 카드 버튼 「라이브뷰에서 찾기」', '🎯 라이브뷰에서 찾기' in _app and '🎯 라이브뷰에서 찾기' in _su)
    ok('F4 조작 사전에 🔍 천체 찾기 항목', '<kbd>🔍</kbd>' in body_ui and '<b>천체 찾기</b>' in body_ui)
    ok('F5 조작 사전 항목 수 표기(라이브 13)', '라이브 13' in body_ui)

    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])
        srv = None
        if not base:
            srv, base = T.local_server()

        # --------------------------------------------------------- C · 통합 검색
        ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#catalog')
        pg.evaluate("""() => { ['bwSplash','bwWelcome'].forEach(id => { const e = document.getElementById(id); if (e) e.remove(); });
            const f = document.getElementById('firstVisit'); if (f) f.hidden = true; }""")
        r = unified(pg, '메시에', 700)
        ok('C1 「메시에」 → 110개(대표+전체 합계)', '모두 110개' in r['count'] or '110' in r['count'], r['count'])
        ok('C2 메시에 결과가 M1부터 번호순', r['names'][0].startswith('게성운') and 'M1' in r['badges'][0], r['names'][:3] + r['badges'][:3])
        ok('C3 메시에 카드에 M 배지', len(r['badges']) >= 40 and r['badges'][0] == 'M1', len(r['badges']))
        ok('C4 「메시에」 결과가 60장으로 잘리고 이어보기 안내', r['cards'] == 60 and '하늘 전체 도감' in r['note'], r['cards'])
        r = unified(pg, 'M4')
        ok('C5 「M4」 → 전갈자리 구상성단 1건', len(r['names']) == 1 and r['names'][0].startswith('전갈자리 구상성단'), r['names'])
        r = unified(pg, '말머리 성운')
        ok('C6 「말머리 성운」 → 전체 도감에서 1건', len(r['names']) == 1 and r['names'][0] == '말머리 성운', r['names'])
        r = unified(pg, '솜브레로 은하')
        ok('C7 「솜브레로 은하」 → 대표+작은 솜브레로', len(r['names']) == 2 and '솜브레로 은하' in r['names'][0], r['names'])
        r = unified(pg, 'M42')
        ok('C8 「M42」 → 대표 도감 카드(오리온 대성운)', r['names'][0].startswith('오리온 대성운'), r['names'][:3])
        r = unified(pg, '장미 성운')
        ok('C9 「장미 성운」 검색', len(r['names']) >= 1 and '장미 성운' in r['names'][0], r['names'])
        r = unified(pg, '베가')
        ok('C10 「베가」 → 항성 베가가 첫 결과', r['names'][0] == '베가', r['names'][:3])
        pg.fill('#searchInput', '')
        pg.wait_for_timeout(450)
        r = pg.evaluate("""() => ({ cards: document.querySelectorAll('#catalogGrid .obj-card').length,
            note: document.getElementById('wideHits').hidden,
            count: document.getElementById('catalogCount').textContent })""")
        ok('C11 검색어 없으면 대표 52종 그대로', r['cards'] == 52 and r['note'] is True, r)

        # --------------------------------------------------------- D · 전체 도감
        r = c2(pg, '메시에')
        ok('D1 전체 도감 「메시에」 → 110종', r['count'].startswith('110종'), r['count'])
        ok('D2 카드에 한글 별자리', '전갈자리' in r['metas'][3] or '황소자리' in r['metas'][0], r['metas'][:3])
        opts = pg.evaluate("() => [...document.querySelectorAll('#c2con option')].map(o => o.textContent)")
        ok('D3 별자리 필터가 한글', '전갈자리' in opts and '오리온자리' in opts and 'Sco' not in opts, opts[:5])
        r = c2(pg, 'M4')
        pg.click('#c2grid .c2-card')
        pg.wait_for_timeout(700)
        m = pg.evaluate("""() => ({ title: document.getElementById('smTitle').textContent,
            kind: document.getElementById('smKind').textContent,
            facts: document.getElementById('smFacts').textContent,
            actions: document.getElementById('smActions').textContent })""")
        ok('D4 상세 모달 제목에 메시에 번호', '(M4)' in m['title'], m['title'])
        ok('D5 상세 모달 별자리 한글·거리 값', '전갈자리' in m['facts'] and '7,200광년' in m['facts'], m['facts'][:120])
        ok('D6 상세 모달 버튼 「라이브뷰에서 찾기」', '라이브뷰에서 찾기' in m['actions'], m['actions'])
        pg.click('.sm-close')
        pg.wait_for_timeout(250)

        # --------------------------------------------------------- E · 라이브뷰
        pg.goto(base + '/mobile.html#live', wait_until='load')
        pg.wait_for_timeout(2200)
        pg.evaluate("""() => { ['bwSplash','bwWelcome'].forEach(id => { const e = document.getElementById(id); if (e) e.remove(); });
            const f = document.getElementById('firstVisit'); if (f) f.hidden = true; }""")
        pg.click('#liveFindBtn')
        pg.wait_for_timeout(500)
        st = pg.evaluate("""() => { const c = document.getElementById('liveFindCard'); const r = c.getBoundingClientRect();
            return { hidden: c.hidden, w: Math.round(r.width), x: Math.round(r.x), y: Math.round(r.y) }; }""")
        ok('E1 🔍 버튼 → 찾기 카드 열림', not st['hidden'] and st['w'] > 200, st)
        r = live_find(pg, '메시에', 700)
        ok('E2 라이브뷰 「메시에」 → 110개', r['cnt'].startswith('110'), r)
        ok('E3 라이브뷰 결과에 M 번호·한글 이름', 'M1' in r['names'][0] and '게성운' in r['names'][0], r['names'][:2])
        live_find(pg, 'M4')
        pg.click('#liveFindBody .lf-find-row')
        pg.wait_for_timeout(1000)
        a = pg.evaluate("""() => ({ card: document.getElementById('liveFindCard').hidden,
            guide: !document.getElementById('liveGuide').hidden,
            name: document.getElementById('liveGuideName').textContent,
            state: document.getElementById('liveGuideState').textContent })""")
        ok('E4 M4 선택 → 카드 닫히고 찾기 안내(시선 이동)', a['card'] and a['guide'] and '전갈자리 구상성단' in a['name'], a)
        pg.click('#liveGuideX') if pg.evaluate("() => !document.getElementById('liveGuide').hidden") else None
        pg.click('#liveFindBtn')
        pg.wait_for_timeout(400)
        live_find(pg, '말머리 성운')
        pg.click('#liveFindBody .lf-find-row')
        pg.wait_for_timeout(1200)
        a = pg.evaluate("""() => ({ name: document.getElementById('liveGuideName').textContent,
            guide: !document.getElementById('liveGuide').hidden })""")
        ok('E5 말머리 성운(전체 도감)도 시선 이동', a['guide'] and '말머리 성운' in a['name'], a)
        ok('E6 라이브 라벨 이름 원본 — IC434 한국어', pg.evaluate("() => (window.SPACE_CATALOG.items.find(x => x.i === 'IC0434') || {}).ko") == '말머리 성운')
        insp = pg.evaluate("""() => { OneulBam.showInspector('wide', 'IC0434');
            const b = document.getElementById('skyInspector'); return b ? b.textContent.slice(0, 160) : ''; }""")
        ok('E7 전체 도감 항목 정보 창에 한국어 이름(말머리 성운)', '말머리 성운' in insp, insp[:80])

        # --------------------------------------------------------- H · 화면
        ov = pg.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
        ok('H1 모바일 390 가로 넘침 0', ov <= 0, ov)
        ok('H2 모바일 콘솔 오류 0', not [e for e in errs if 'ERR_' not in e and 'Failed to load' not in e and 'net::' not in e], errs[:4])
        ctx.close()

        ctxd, pgd, errsd = T.open_page(br, base, 'desktop.html', '#live', viewport=(1280, 900), mobile=False)
        pgd.click('#liveFindBtn')
        pgd.wait_for_timeout(400)
        st = pgd.evaluate("""() => { const c = document.getElementById('liveFindCard'); const r = c.getBoundingClientRect();
            return { hidden: c.hidden, w: Math.round(r.width), x: Math.round(r.x), y: Math.round(r.y),
                     vw: window.innerWidth, vh: window.innerHeight }; }""")
        ok('H3 데스크톱 1280 찾기 카드가 화면 안', (not st['hidden']) and st['x'] >= 0 and st['x'] + st['w'] <= st['vw'] and st['y'] >= 0 and st['y'] < st['vh'], st)
        r = live_find(pgd, '솜브레로 은하')
        ok('H4 데스크톱 라이브뷰 검색', r['rows'] >= 2 and '솜브레로 은하' in r['names'][0], r)
        ov = pgd.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
        ok('H5 데스크톱 1280 가로 넘침 0', ov <= 0, ov)
        ok('H6 데스크톱 콘솔 오류 0', not [e for e in errsd if 'ERR_' not in e and 'Failed to load' not in e and 'net::' not in e], errsd[:4])
        ctxd.close()
        br.close()
        if srv:
            srv.shutdown()

    # ------------------------------------------------------------- G · 버전·문서
    for f in PAGES:
        s = (ROOT / f).read_text(encoding='utf-8')
        ok('G1 %s — %s' % (f, VER), VER in s, VER)
    # 배포마다 캐시 판이 오르므로 값은 박지 않고 형식만 봅니다(2026-12-09).
    ok('G2 sw.js VERSION 형식', bool(re.fullmatch(r'\d{4}-\d{2}-\d{2}\.\d+', _sw)), _sw)
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')
    ok('G3 README v3.110 항목', 'v3.110' in readme, readme[:60])

    bad = [r for r in T.RES if not r['ok']]
    print('\n=== %d/%d PASS%s ===' % (len(T.RES) - len(bad), len(T.RES), ('' if not bad else ' · FAIL ' + ', '.join(b['name'] for b in bad))))
    return 0 if not bad else 1


if __name__ == '__main__':
    sys.exit(run(sys.argv[1] if len(sys.argv) > 1 else None))
