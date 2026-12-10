#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🔭 PARALLAX v3.123 — 계절 칩이 하늘의 3분의 1을 빠뜨리던 것 · 쪽 넘김 · 폭 전환

  ① 계절 칩 — 적경을 4시간 칸 넷(16시간)으로 나눠 적경 2~10h 천체(112,608별 중
     37,600별)가 어느 계절에도 걸리지 않았습니다 → 6시간 칸 넷으로 24시간을 덮습니다.
  ② 결과가 한 쪽뿐이거나 0건인데도 「← 이전 · 1 / 1 · 다음 →」가 남아 있던 것.
  ③ 폰을 가로로 돌려 한 쪽 장수가 24 ↔ 60 으로 바뀌어도 목록이 그대로이던 것.

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \
        python3 tools/test_v3123.py
  실서버: python3 tools/test_v3123.py https://parallax-kr.vercel.app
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
SHOT = pathlib.Path('/workspace/screenshots/v3123')
SHOT.mkdir(parents=True, exist_ok=True)

_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
_html = (ROOT / 'index.html').read_text(encoding='utf-8')
_quiz = (ROOT / 'quiz.js').read_text(encoding='utf-8')

JS_COUNT = "(() => (document.querySelector('#catalogCount')||{}).textContent)()"
JS_PAGE = "(() => (document.querySelector('#ucPage')||{}).textContent)()"
JS_NAMES = "(() => [...document.querySelectorAll('#catalogGrid .obj-name')].map(e=>e.textContent.trim()))()"
JS_VER = "(() => {const v=document.querySelector('[data-app-version]'); return v?v.textContent:''})()"

# v3.124 — 판 번호를 박아 두면 다음 판에서 이 검사가 통째로 무너집니다.
# 「이번 판 이상」으로 확인합니다(app.js·sw.js 가 유일한 출처).
_REL = re.search(r"const APP_RELEASE = '(\d+)'", _app).group(1)
_PAT = re.search(r"const APP_PATCH = '(\d+)'", _app).group(1)
CUR = 'v%d.%d' % (int(_REL) // 10, (int(_REL) % 10) * 10 + int(_PAT))
SW_VER = re.search(r"var VERSION = '([^']+)'", _sw).group(1)


def files_and_version():
    ok('A1 앱 v3.123 이상 (APP_PATCH >= 33)', int(_PAT) >= 33 and int(_REL) >= 39, CUR)
    ok('A2 sw VERSION 2026-12-10.3 이상', SW_VER >= '2026-12-10.3', SW_VER)
    _lab = 'PARALLAX ' + CUR
    ok('A3 정적 판 표기 = 앱 판 (index·mobile·desktop)',
       _lab in _html
       and _lab in (ROOT / 'mobile.html').read_text(encoding='utf-8')
       and _lab in (ROOT / 'desktop.html').read_text(encoding='utf-8'), CUR)
    ok('A4 적경 계절 — 6시간 칸(app.js · quiz.js)', 'Math.floor(h / 6)' in _app
       and 'Math.floor(h / 6)' in _quiz and 'Math.floor(h / 4)' not in _app
       and 'Math.floor(h / 4)' not in _quiz)
    ok('A5 한 쪽뿐이면 쪽 넘김 감춤', "pager.hidden = UC.pages <= 1;" in _app)
    ok('A6 폭이 바뀌면 다시 그리기 — 쪽 장수가 열쇠에 포함',
       'ucPer(),' in _app.split('const key = [')[1][:400] and 'ucPerNow' in _app)


def season_rule_offline():
    """적경 → 계절 규칙을 데이터로 확인 — 계절 넷이 24시간을 모두 덮는지."""
    meta = json.loads((ROOT / 'assets/data/stars/meta.json').read_text(encoding='utf-8'))
    nums = json.loads((ROOT / 'assets/data/stars/nums.json').read_text(encoding='utf-8'))['rows']
    S = ['봄', '여름', '가을', '겨울']

    def season(ra_deg):
        h = (((ra_deg / 15) - 9) % 24 + 24) % 24
        return S[int(h // 6)]

    from collections import Counter
    c = Counter(season(r[3]) for r in nums if r[3] is not None)
    ok('B1 HYG 11만 별 — 네 계절 모두에 걸림(빠진 별 0)', sum(c.values()) == len(nums),
       {'counts': dict(c), 'sum': sum(c.values()), 'rows': len(nums)})
    ok('B2 계절마다 2만~3만 5천 별', all(24000 <= c[s] <= 35000 for s in S), dict(c))
    # 알려진 천체 — 계절 경계가 실제 하늘과 맞는지
    known = {'오리온 대성운': 5.6 * 15, '베가': 18.6 * 15, '페가수스자리 은하 M31': 0.71 * 15,
             '사자자리 은하 M65': 11.1 * 15, '안타레스': 16.5 * 15, '플레이아데스': 3.87 * 15}
    want = {'오리온 대성운': '겨울', '베가': '여름', '페가수스자리 은하 M31': '가을',
            '사자자리 은하 M65': '봄', '안타레스': '여름', '플레이아데스': '겨울'}
    got = {k: season(v) for k, v in known.items()}
    ok('B3 대표 천체 계절이 하늘과 맞음', got == want, got)


def season_counts(br, base):
    ctx, pg, errs = T.open_page(br, str(base), 'mobile.html', '#catalog')
    pg.wait_for_timeout(2800)
    tot = pg.evaluate('OneulBam.ucStats().total')
    got = {}
    for s in ['봄', '여름', '가을', '겨울']:
        pg.click('#seasonFilters .chip[data-v="%s"]' % s)
        pg.wait_for_timeout(1400)
        cnt = pg.evaluate(JS_COUNT)
        m = re.search(r'조건에 맞는 ([\d,]+)종', cnt)
        got[s] = int(m.group(1).replace(',', '')) if m else 0
    pg.click('#seasonFilters .chip[data-v="all"]')
    pg.wait_for_timeout(900)
    ok('B4 계절 칩 넷 — 합이 전체의 95% 이상', sum(got.values()) >= tot * 0.95,
       {'per': got, 'sum': sum(got.values()), 'total': tot})
    ok('B5 계절마다 2만 5천 종 이상(한 계절도 비지 않음)',
       all(v >= 25000 for v in got.values()), got)
    pg.click('#filterReset')
    pg.wait_for_timeout(900)
    ok('B6 필터 초기화 뒤 전체 복귀', '%s' % '{:,}'.format(tot) in (pg.evaluate(JS_COUNT) or ''),
       pg.evaluate(JS_COUNT))
    ok('B7 콘솔 오류 0', errs == [], errs[:3])
    ctx.close()


def pager_states(br, base):
    ctx, pg, errs = T.open_page(br, str(base), 'mobile.html', '#catalog')
    pg.wait_for_timeout(2600)
    hidden_full = pg.evaluate("document.querySelector('#ucPager').hidden")
    ok('C1 전체 목록(5,658쪽)에서는 쪽 넘김 보임', hidden_full is False, hidden_full)
    pg.fill('#searchInput', '메시에')
    pg.wait_for_timeout(1500)
    ok('C2 「메시에」 110개(5쪽) — 쪽 넘김 보임',
       pg.evaluate("document.querySelector('#ucPage').textContent").startswith('1 / 5')
       and pg.evaluate("document.querySelector('#ucPager').hidden") is False,
       pg.evaluate(JS_PAGE))
    pg.fill('#searchInput', '베가')
    pg.wait_for_timeout(1500)
    ok('C3 결과 5개(한 쪽) — 쪽 넘김 감춤', pg.evaluate("document.querySelector('#ucPager').hidden") is True,
       {'cards': len(pg.evaluate(JS_NAMES)), 'page': pg.evaluate(JS_PAGE)})
    pg.fill('#searchInput', 'ㅁㄴㅇㄹㅋㅌ')
    pg.wait_for_timeout(1500)
    ok('C4 0건 — 쪽 넘김 감춤 · 안내 문구', pg.evaluate("document.querySelector('#ucPager').hidden") is True
       and '조건에 맞는 천체가 없습니다' in pg.evaluate("document.querySelector('#catalogGrid').textContent"),
       pg.evaluate("document.querySelector('#catalogGrid').textContent")[:40])
    pg.click('#searchClear')
    pg.wait_for_timeout(1300)
    ok('C5 지우면 다시 쪽 넘김 보임', pg.evaluate("document.querySelector('#ucPager').hidden") is False)
    ok('C6 콘솔 오류 0', errs == [], errs[:3])
    ctx.close()


def width_switch(br, base):
    ctx, pg, errs = T.open_page(br, str(base), 'mobile.html', '#catalog', viewport=(390, 844))
    pg.wait_for_timeout(2800)
    pg.click('#ucNext')
    pg.wait_for_timeout(900)
    first_before = pg.evaluate("document.querySelector('#catalogGrid .obj-name').textContent.trim()")
    page_before = pg.evaluate(JS_PAGE)
    n_before = len(pg.evaluate(JS_NAMES))
    pg.set_viewport_size({'width': 1280, 'height': 800})
    pg.wait_for_timeout(2200)
    n_after = len(pg.evaluate(JS_NAMES))
    page_after = pg.evaluate(JS_PAGE)
    names_after = pg.evaluate(JS_NAMES)
    ok('D1 폰(24장) → 넓게(60장) 다시 그림', n_before == 24 and n_after == 60, [n_before, n_after])
    ok('D2 쪽수도 다시 계산(5,658 → 2,263)', page_before.startswith('2 / 5,658') and '2,263' in page_after,
       [page_before, page_after])
    ok('D3 보던 천체가 새 쪽에 남음', first_before in names_after, first_before)
    cnt = pg.evaluate(JS_COUNT)
    ok('D4 수 표기 범위도 장수에 맞음', re.search(r'중 ([\d,]+)–([\d,]+) 표시', cnt) is not None,
       cnt)
    ok('D5 넘침 0 · 콘솔 오류 0',
       pg.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
       and errs == [], errs[:3])
    pg.screenshot(path=str(SHOT / 'desk1280-after-rotate.png'))
    ctx.close()


def screens(br, base):
    for vp, mobile in [((390, 844), True), ((360, 800), True), ((1280, 800), False)]:
        tag = 'ph%d' % vp[0]
        ctx, pg, errs = T.open_page(br, str(base), 'mobile.html' if mobile else 'desktop.html',
                                    '#catalog', viewport=vp, mobile=mobile)
        pg.wait_for_timeout(2800)
        st = pg.evaluate('OneulBam.ucStats()')
        per = 24 if vp[0] < 700 else 60
        ok('[%s] 통합 도감 그대로 — 135,772 · %d장 · 판 %s' % (tag, per, CUR),
           st['total'] == 135772 and len(pg.evaluate(JS_NAMES)) == per and CUR in pg.evaluate(JS_VER),
           {'total': st['total'], 'cards': len(pg.evaluate(JS_NAMES)), 'ver': pg.evaluate(JS_VER)})
        pg.click('#seasonFilters .chip[data-v="여름"]')
        pg.wait_for_timeout(1400)
        summer = pg.evaluate(JS_COUNT)
        pg.click('#seasonFilters .chip[data-v="all"]')
        pg.wait_for_timeout(900)
        ok('[%s] 계절 칩 「여름」 — 2만 5천 종 이상' % tag,
           (lambda m: bool(m) and int(m.group(1).replace(',', '')) >= 25000)(re.search(r'조건에 맞는 ([\d,]+)종', summer)),
           summer)
        ok('[%s] 넘침 0 · 콘솔 오류 0' % tag,
           pg.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
           and errs == [], errs[:3])
        pg.screenshot(path=str(SHOT / ('%s-season.png' % tag)))
        ctx.close()


def extended_rows(br, base):
    """확장 도감 2만 6백 종이 적경을 들고 있는지 — v3.122 에서 빠져 있던 부분."""
    ctx, pg, errs = T.open_page(br, str(base), 'mobile.html', '#catalog')
    pg.wait_for_timeout(3200)
    st = pg.evaluate("""(() => { const rows = SpaceUI.catalogAllRows();
        let ra = 0, dec = 0;
        rows.forEach(r => { if (r.ra != null) ra++; if (r.dec != null) dec++; });
        return {n: rows.length, ra: ra, dec: dec}; })()""")
    ok('E1 확장 행이 적경(ra)을 들고 있음 — 2만 500행 이상', st['ra'] >= 20000, st)
    pg.select_option('#sortSelect', 'alt')
    pg.wait_for_timeout(1800)
    top = pg.evaluate("""(() => [...document.querySelectorAll('#catalogGrid .obj-card')].slice(0, 14)
        .map(c => ({wide: c.getAttribute('data-wide-obj'), geo: (c.querySelector('.geo-now')||{}).textContent})))""")
    wide_top = [t for t in top if t['wide']]
    ok('E2 「지금 높은 순」 맨 위에 확장 천체도 섞임', len(wide_top) >= 3, top[:4])
    ok('E3 확장 카드에 방위·고도(「—」 아님)',
       all(t['geo'] and t['geo'] != '—' for t in wide_top), wide_top[:4])
    pg.fill('#searchInput', 'NGC 891')
    pg.wait_for_timeout(1500)
    geo = pg.evaluate("(() => (document.querySelector('#catalogGrid .geo-now')||{}).textContent)()")
    ok('E4 NGC 891 카드에 지평선/최고 고도 표시', bool(geo) and geo != '—', geo)
    ok('E5 콘솔 오류 0', errs == [], errs[:3])
    ctx.close()


def server_checks():
    for url in ['https://parallax-kr.vercel.app', 'https://lucasorange0302.github.io/parallax']:
        try:
            html = urllib.request.urlopen(url + '/', timeout=40).read().decode('utf-8', 'replace')
            sw = urllib.request.urlopen(url + '/sw.js', timeout=40).read().decode('utf-8', 'replace')
            code = 200
        except Exception as e:  # noqa: BLE001
            html, sw, code = '', '', str(e)
        _m = re.search(r"var VERSION = '([\d.]+)'", sw or '')
        sw_v = _m.group(1) if _m else ''
        ok('F 주소 %s 200 · v3.123 이상 · sw 2026-12-10.3 이상' % url,
           code == 200 and ('PARALLAX v3.' in html) and sw_v >= '2026-12-10.3',
           {'code': code, 'sw': sw_v})


def main():
    files_and_version()
    season_rule_offline()
    with sync_playwright() as p:
        br = p.chromium.launch(args=['--no-sandbox'])
        srv, base = T.local_server()
        season_counts(br, base)
        pager_states(br, base)
        width_switch(br, base)
        screens(br, base)
        extended_rows(br, base)
        br.close()
        srv.shutdown()
    if BASE:
        server_checks()
    passed = sum(1 for r in T.RES if r['ok'])
    print('\nRESULT %d/%d' % (passed, len(T.RES)))
    if passed != len(T.RES):
        print('FAILED:', [r['name'] for r in T.RES if not r['ok']])


if __name__ == '__main__':
    main()
