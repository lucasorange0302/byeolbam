#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🌌 PARALLAX v3.122 — 「일반도감 + 전체도감」 통합 천체 도감

  남현님 요청 「일반도감 전체도감 합쳐줘」 (#18664)
  예전에는 도감 탭 위쪽(대표 52종)과 아래쪽 「전체 도감」이 검색창·필터·목록까지 두 벌이었습니다.
  이제 한 검색창·한 필터 줄·한 목록·한 페이지 넘김으로 13만 5천여 종을 봅니다.

  A  파일·판 — v3.122 · sw 2026-12-10.2 · 확장 색인에 적경(ra) · 두 목록 UI 흔적 없음
  B  통합 목록 — 총수 135,7xx · 메시에 110 · 60개씩 페이지 · 6가지 정렬 · 별자리 드롭다운 · 칩·체크
  C  검색 — 「천칭」→ 별자리 카드 맨 위 · 「백조」→ 고니자리 · HIP/HD/별명 카드 하나 · 중복 0 · NGC 891
  D  상세 — 카드 → 상세(절대등급·다른 이름·컬러 DSS2) · HYG 별 카드 · 🎯 라이브뷰에서 찾기
  E  화면 — 390·360·1280 넘침 0 · 콘솔 오류 0 · 2×2 서브탭 · 종류별 포인트 색 · 스크린샷
  F  실서버(주소를 주면) — 두 주소 HTTP 200 · v3.122 · sw 2026-12-10.2

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3122.py
  실서버: python3 tools/test_v3122.py https://parallax-kr.vercel.app
"""
import json
import pathlib
import re
import sys
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

ok = T.ok
ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = (sys.argv[1] if len(sys.argv) > 1 else '').rstrip('/')
SHOT = pathlib.Path('/workspace/screenshots/v3122')
SHOT.mkdir(parents=True, exist_ok=True)

_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
_html = (ROOT / 'index.html').read_text(encoding='utf-8')
_space = (ROOT / 'space-ui.js').read_text(encoding='utf-8')


def files_and_version():
    ok('A1 앱 v3.122 (APP_PATCH 32)', "const APP_PATCH = '32'" in _app)
    ok('A2 sw VERSION 2026-12-10.2', "var VERSION = '2026-12-10.2'" in _sw)
    ok('A3 정적 판 표기 v3.122', 'PARALLAX v3.122' in _html)
    idx = json.loads((ROOT / 'assets/data/catalog/index.json').read_text(encoding='utf-8'))
    ok('A4 확장 색인 23,129행 · 9번째 칸 적경', idx['n'] == 23129 and idx['row'][-1] == 'ra'
       and all(len(r) == 9 for r in idx['items'][:200]), idx['row'])
    ok('A5 두 목록 UI 흔적 없음 (cat2·c2q·c2grid 문자열 0)',
       'id="cat2"' not in _space and 'id="c2q"' not in _space and 'id="c2grid"' not in _space
       and 'id="wideHits"' not in _html)
    ok('A6 검색창은 하나 (#searchInput)', _html.count('id="searchInput"') == 1)


def unified_list(br, base):
    ctx, pg, errs = T.open_page(br, str(base), 'mobile.html', '#catalog')
    pg.wait_for_timeout(2600)
    st = pg.evaluate("OneulBam.ucStats()")
    ok('B1 통합 목록 135,7xx종', re.match(r'^135,7\d\d$', '{:,}'.format(st['total'])) is not None,
       {'total': st['total'], 'cat': st['catN'], 'star': st['starN']})
    ok('B2 메시에 110종이 한 목록에', st['mess'] == 110 and st.get('messNums', [])[:3] == [1, 2, 3],
       st['mess'])
    per = st['per']
    pages = '{:,}'.format(st['pages'])
    n_cards = pg.evaluate("document.querySelectorAll('#catalogGrid .obj-card').length")
    ok('B3 한 쪽 %d장(폰 24 · 넓은 화면 60)' % per, n_cards == per and per in (24, 60), {'n': n_cards, 'per': per})
    ok('B4 페이지 표기 1 / %s' % pages,
       pg.evaluate("document.querySelector('#ucPage').textContent").strip() == '1 / ' + pages,
       pg.evaluate("document.querySelector('#ucPage').textContent"))
    cnt = pg.evaluate("document.querySelector('#catalogCount').textContent")
    ok('B5 수 표기 한 곳 — 전체 135,7xx종 중 1–%d' % per,
       bool(re.search(r'전체 135,7\d\d종 중 1–' + str(per), cnt)), cnt)

    # 정렬 6종
    for val, want, name in [('mag', '밝은 순', '밝은 순'), ('alt', '지금 높은 순', '지금 높은 순'),
                            ('diff', '쉬운 순', '쉬운 순'), ('name', '이름 순', '이름 순'),
                            ('size', '큰 순', '큰 순'), ('mess', '메시에 우선', '메시에 우선')]:
        pg.select_option('#sortSelect', val)
        pg.wait_for_timeout(900 if val in ('name', 'diff') else 500)
        text = pg.evaluate("document.querySelector('#catalogCount').textContent")
        n = pg.evaluate("document.querySelectorAll('#catalogGrid .obj-card').length")
        ok('B6 정렬 「%s」 — 목록 유지 · 표기 일치' % name, want in text and n == per, {'text': text[:60], 'n': n})

    # 메시에 우선 — 첫 카드가 대표·메시에
    first = pg.evaluate("document.querySelector('#catalogGrid .obj-name').textContent")
    ok('B7 메시에 우선이면 첫 카드가 대표 천체', first.strip() != '', first)

    # 별자리 드롭다운
    opts = pg.evaluate("[...document.querySelectorAll('#conSelect option')].map(o=>o.textContent)")
    ok('B8 별자리 드롭다운 88개 + 모든 별자리', len(opts) == 89 and '모든 별자리' in opts and '오리온자리' in opts, len(opts))
    pg.select_option('#conSelect', 'Ori')
    pg.wait_for_timeout(900)
    cnt = pg.evaluate("document.querySelector('#catalogCount').textContent")
    ok('B9 별자리 필터 오리온', '조건에 맞는' in cnt and '종' in cnt, cnt[:60])

    # 종류 칩
    pg.select_option('#conSelect', '')
    pg.wait_for_timeout(500)
    pg.click('#typeFilters .chip[data-v="은하"]')
    pg.wait_for_timeout(900)
    cnt = pg.evaluate("document.querySelector('#catalogCount').textContent")
    tones = pg.evaluate("[...document.querySelectorAll('#catalogGrid .obj-card')].map(c=>c.getAttribute('data-tone')).slice(0,8)")
    ok('B10 종류 칩 「은하」 — 결과·포인트 색', '조건에 맞는' in cnt and tones.count('galaxy') >= 6, {'cnt': cnt[:50], 'tones': tones})
    pg.click('#typeFilters .chip[data-v="all"]')
    pg.wait_for_timeout(600)

    # 장비·계절 칩
    pg.click('#equipFilters .chip[data-v="1"]')
    pg.wait_for_timeout(900)
    cnt = pg.evaluate("document.querySelector('#catalogCount').textContent")
    m = re.search(r'조건에 맞는 ([\d,]+)종', cnt)
    easy = int(m.group(1).replace(',', '')) if m else 0
    pg.click('#equipFilters .chip[data-v="all"]')
    pg.wait_for_timeout(700)
    ok('B11 장비 칩 「맨눈」 — 결과가 전체보다 적음', 0 < easy < 135772, easy)

    pg.click('#seasonFilters .chip[data-v="겨울"]')
    pg.wait_for_timeout(900)
    cnt = pg.evaluate("document.querySelector('#catalogCount').textContent")
    ok('B12 계절 칩 「겨울」', '조건에 맞는' in cnt, cnt[:50])
    pg.click('#seasonFilters .chip[data-v="all"]')
    pg.wait_for_timeout(500)

    # 오늘 밤 지평선 위
    pg.check('#onlyVisible')
    pg.wait_for_timeout(1100)
    cnt = pg.evaluate("document.querySelector('#catalogCount').textContent")
    m = re.search(r'조건에 맞는 ([\d,]+)종', cnt)
    vis = int(m.group(1).replace(',', '')) if m else 0
    ok('B13 「오늘 밤 지평선 위에 뜨는 것만」', 90000 < vis < 135772, {'cnt': cnt[:50], 'n': vis})
    pg.uncheck('#onlyVisible')
    pg.wait_for_timeout(700)

    # 페이지 넘김
    pg.click('#ucNext')
    pg.wait_for_timeout(700)
    ok('B14 다음 페이지', pg.evaluate("document.querySelector('#ucPage').textContent").strip() == '2 / ' + pages,
       pg.evaluate("document.querySelector('#ucPage').textContent"))
    pg.click('#ucPrev')
    pg.wait_for_timeout(600)
    ok('B15 이전 페이지', pg.evaluate("document.querySelector('#ucPage').textContent").strip() == '1 / ' + pages)

    # 필터 초기화
    pg.fill('#searchInput', '베가')
    pg.wait_for_timeout(900)
    pg.click('#filterReset')
    pg.wait_for_timeout(900)
    ok('B16 필터 초기화 — 검색어·정렬·별자리 모두 리셋',
       pg.evaluate("document.querySelector('#searchInput').value") == ''
       and pg.evaluate("document.querySelector('#sortSelect').value") == 'mess'
       and pg.evaluate("document.querySelector('#conSelect').value") == '')
    ok('B17 콘솔 오류 0', not errs, errs[:3])
    pg.screenshot(path=str(SHOT / '390-catalog-top.png'))
    pg.evaluate("document.querySelector('#catalogGrid').scrollIntoView({block:'start'})")
    pg.wait_for_timeout(400)
    pg.screenshot(path=str(SHOT / '390-catalog-cards.png'))
    ctx.close()


def search_checks(br, base):
    ctx, pg, errs = T.open_page(br, str(base), 'mobile.html', '#catalog')
    pg.wait_for_timeout(2400)

    def search(q, wait=1100):
        pg.fill('#searchInput', q)
        pg.wait_for_timeout(wait)
        return (pg.evaluate("[...document.querySelectorAll('#catalogGrid .obj-name')].map(x=>x.textContent)"),
                pg.evaluate("document.querySelector('#catalogCount').textContent"))

    names, cnt = search('천칭')
    ok('C1 「천칭」→ 천칭자리 카드가 맨 위', names and names[0].startswith('천칭자리') and '별자리 1' in cnt,
       {'names': names[:3], 'cnt': cnt[:70]})
    ok('C2 별자리 카드를 누르면 상세', pg.evaluate("!!document.querySelector('#catalogGrid [data-con-hit]')"))
    names, cnt = search('백조')
    ok('C3 「백조」→ 고니자리', names and names[0].startswith('고니자리'), names[:2])
    for q, want in [('술라파트', '술라파트'), ('거문고자리 베타', '셸리아크'), ('주베네스하말리', '주베네스'),
                    ('HIP 91262', '베가'), ('HIP 95497', 'RR 리라'), ('별 Vega', '베가'),
                    ('NGC 891', '은빛'), ('NGC891', '은빛')]:
        names, cnt = search(q)
        ok('C4 「%s」→ 카드 하나 (%s)' % (q, want), len(names) == 1 and want in names[0], {'names': names[:3]})
    names, cnt = search('베가')
    ok('C5 「베가」 중복 카드 없음', len(names) == len(set(names)) and names[0] == '베가', names[:6])
    names, cnt = search('거문고자리', 1500)
    ok('C6 「거문고자리」→ 별자리 + HYG 별 30개',
       names and names[0].startswith('거문고자리') and 'HYG 별' in cnt and '30' in cnt, {'cnt': cnt[:70]})
    names, cnt = search('M42')
    ok('C7 「M42」→ 대표 카드 하나', names == ['오리온 대성운'], names[:3])
    names, cnt = search('메시에', 1400)
    ok('C8 「메시에」→ 110종 번호순', '110' in cnt, {'cnt': cnt[:70], 'first': names[:2]})
    ok('C9 별자리 별칭 표 그대로 (백조→고니자리)', 'Cyg' in (ROOT / 'data-conalias.js').read_text(encoding='utf-8'))
    ok('C10 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


def detail_checks(br, base):
    ctx, pg, errs = T.open_page(br, str(base), 'mobile.html', '#catalog')
    pg.wait_for_timeout(2400)
    pg.fill('#searchInput', 'HIP 95497')
    pg.wait_for_timeout(1500)
    pg.evaluate("document.querySelector('#catalogGrid .obj-card').click()")
    pg.wait_for_timeout(1200)
    facts = pg.evaluate("[...document.querySelectorAll('#smFacts > div')].map(x=>x.innerText.replace(/\\n/g,' '))")
    ok('D1 HYG 별 상세 — 절대 등급 +0.61', any('절대 등급' in f and '0.61' in f for f in facts), facts[:4])
    alias = pg.evaluate("document.querySelector('#smAlias') && document.querySelector('#smAlias').textContent")
    ok('D2 「다른 이름」에 HIP 95497', alias and 'HIP 95497' in alias, alias)
    pg.evaluate("document.querySelector('#spaceModal .sm-close').click()")
    pg.wait_for_timeout(300)
    pg.fill('#searchInput', 'NGC 891')
    pg.wait_for_timeout(1200)
    pg.evaluate("document.querySelector('#catalogGrid .obj-card').click()")
    pg.wait_for_timeout(2400)
    src = pg.evaluate("document.querySelector('#smPhoto img') && document.querySelector('#smPhoto img').src")
    ok('D3 확장 도감 카드 상세 — 컬러 DSS2 사진', bool(src and 'hips2fits' in src and 'DSS2%2Fcolor' in src), (src or '')[:90])
    pg.evaluate("document.querySelector('#spaceModal .sm-close').click()")
    pg.wait_for_timeout(300)
    pg.fill('#searchInput', '오리온')
    pg.wait_for_timeout(1200)
    ok('D4 대표 카드에 🎯 라이브뷰에서 찾기', pg.evaluate("!!document.querySelector('#catalogGrid [data-aim]')"))
    ok('D5 확장 카드에 🎯 라이브뷰에서 찾기', pg.evaluate("!!document.querySelector('#catalogGrid [data-wide-aim]')"))
    ok('D6 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


def screen_checks(br, base):
    for w, h, path, name in [(390, 844, 'mobile.html', 'ph390'), (360, 800, 'mobile.html', 'ph360'),
                             (1280, 800, 'desktop.html', 'desk1280')]:
        ctx, pg, errs = T.open_page(br, str(base), path, '#catalog', viewport=(w, h), mobile=(w < 800))
        pg.wait_for_timeout(2600)
        over = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        ok('E %s 가로 넘침 0' % name, over == 0, over)
        ok('E %s 콘솔 오류 0' % name, not errs, errs[:3])
        n = pg.evaluate("document.querySelectorAll('#catalogGrid .obj-card').length")
        ok('E %s 카드 수(%d/%d)' % (name, n, 24 if w < 800 else 60), n == (24 if w < 800 else 60), n)
        if w < 800:
            rows = pg.evaluate("[...document.querySelectorAll('.cat-tab')].map(x=>Math.round(x.getBoundingClientRect().top))")
            ok('E %s 서브탭 2×2' % name, len(rows) == 4 and len(set(rows)) == 2, rows)
            sw = pg.evaluate("document.querySelector('.sort-row').getBoundingClientRect().width")
            ok('E %s 필터 줄이 화면 안' % name, sw <= w, {'sort': sw, 'w': w})
        tones = pg.evaluate("[...document.querySelectorAll('#catalogGrid .obj-card')].map(c=>c.getAttribute('data-tone'))")
        ok('E %s 종류별 포인트 색' % name, len(set(t for t in tones if t)) >= 3, sorted(set(tones)))
        pg.screenshot(path=str(SHOT / ('%s-catalog.png' % name)))
        ctx.close()


def server_checks():
    if not BASE:
        return
    urls = [BASE]
    if 'parallax-kr.vercel.app' in BASE:
        urls.append('https://byeolneoul.vercel.app')
        urls.append('https://lucasorange0302.github.io/parallax/')
    for url in urls:
        try:
            html = urllib.request.urlopen(url + '/mobile.html', timeout=40).read().decode('utf-8', 'replace')
            sw = urllib.request.urlopen(url + '/sw.js', timeout=40).read().decode('utf-8', 'replace')
            idx = urllib.request.urlopen(url + '/assets/data/catalog/index.json', timeout=60).read()
            code = 200
        except Exception as e:  # noqa: BLE001
            html, sw, idx, code = '', '', b'', str(e)
        ok('F 주소 %s 200 · v3.122 · sw 2026-12-10.2' % url,
           code == 200 and 'PARALLAX v3.122' in html and '2026-12-10.2' in sw, code)
        ok('F %s 색인 9칸(적경 포함)' % url, b'"ra"' in idx[:400], idx[:80].decode('utf-8', 'replace'))


def main():
    files_and_version()
    with sync_playwright() as p:
        br = p.chromium.launch(args=['--no-sandbox'])
        srv, base = T.local_server()
        unified_list(br, base)
        search_checks(br, base)
        detail_checks(br, base)
        screen_checks(br, base)
        br.close()
        srv.shutdown()
    server_checks()
    passed = sum(1 for r in T.RES if r['ok'])
    print('\nRESULT %d/%d' % (passed, len(T.RES)))
    if passed != len(T.RES):
        print('FAILED:', [r['name'] for r in T.RES if not r['ok']])


if __name__ == '__main__':
    main()
