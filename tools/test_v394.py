#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🌌 별너울 v3.94 — 320px 검색 돋보기 아이콘(폭 0) 수정 + 검사 도구 정리

2026-12-02 12:00 정기 점검에서 발견
  ① 320px 화면에서 도감·용어사전 검색칸의 돋보기 <svg> 가 flex 에 눌려 폭 0이 되어
     아이콘이 아예 보이지 않았습니다(360·390·1280 은 정상). `.search-box > svg { flex: 0 0 auto }`
     + 입력칸 `min-width: 0`.
  ② test_v393 의 C2 는 손으로 고른 별자리 이름 7개만 봐서, 하늘에 따라(12:00 실행에서 2개)
     코드는 그대로인데 실패했습니다 → 데이터의 rank 3 전체와 견주도록 바꿈.
  ③ sweep_v385_live 는 「별너울 v3.8x」만 받아 v3.9x 에서 빨간 줄, 기상 API(Open-Meteo)가
     막힌 실행 환경에서 구름칸 0을 무조건 실패로 봤습니다 → 버전 정규식 완화 + 예보 없음일 때
     「예보를 받지 못했어요 + 다시 시도」 대체 안내가 떠 있는지로 판정.

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \
        python3 tools/test_v394.py
  실서버: python3 tools/test_v394.py https://parallax-kr.vercel.app
"""
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T

from playwright.sync_api import sync_playwright

ROOT = T.ROOT
ok = T.ok
SHOTS = pathlib.Path('/workspace/screenshots/v394')
SHOTS.mkdir(parents=True, exist_ok=True)

SVG_JS = """(sel) => {
  const [svgSel, inpSel] = sel;
  const svg = document.querySelector(svgSel), inp = document.querySelector(inpSel);
  if (!svg || !inp || svg.closest('[hidden]')) return JSON.stringify({missing: true});
  const r = svg.getBoundingClientRect(), ri = inp.getBoundingClientRect();
  return JSON.stringify({w: +r.width.toFixed(1), h: +r.height.toFixed(1),
    inputW: +ri.width.toFixed(1), sw: document.documentElement.scrollWidth,
    cw: document.documentElement.clientWidth});
}"""


VIEWS = [('catalog', ['#catalog .search-box > svg', '#searchInput']),
         ('guide', ['#guide .search-box > svg', '#glossSearch'])]


def measure_boxes(pg, w, page):
    """화면을 보이게 한 상태에서 재야 bounding rect 가 0 이 되지 않는다."""
    for name, sel in VIEWS:
        if page != '#catalog' and name == 'catalog':
            pg.evaluate("() => { location.hash = '#catalog'; }")
            pg.wait_for_timeout(900)
        if page != '#guide' and name == 'guide':
            pg.evaluate("() => { location.hash = '#guide'; }")
            pg.wait_for_timeout(900)
        row = json.loads(pg.evaluate(SVG_JS, sel))
        ok('A %dpx — %s 돋보기 %sx%s · 입력칸 %s · 넘침 %d'
           % (w, name, row.get('w'), row.get('h'), row.get('inputW'),
              max(0, row.get('sw', 0) - row.get('cw', 0))),
           (not row.get('missing')) and row['w'] >= 14 and row['h'] >= 14
           and row['inputW'] >= 120 and row['sw'] <= row['cw'] + 1, row)


def part_a(br, base):
    """320·360·390 — 돋보기 아이콘이 줄지 않고, 넘침도 없다."""
    for w in (320, 360, 390):
        ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#catalog', viewport=(w, 844))
        measure_boxes(pg, w, '#catalog')
        ok('A %dpx — 콘솔 오류 0' % w, not errs, errs[:3])
        pg.screenshot(path=str(SHOTS / ('search-%d.png' % w)))
        ctx.close()


def part_b(br, base):
    """1280 — 넓은 화면에서는 원래대로(회귀 없음)."""
    ctx, pg, errs = T.open_page(br, base, 'desktop.html', '#catalog', viewport=(1280, 800), mobile=False)
    measure_boxes(pg, 1280, '#catalog')
    ok('B 1280px — 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


def part_c():
    """검사 도구가 실제로 고쳐졌는지(다음 회차가 같은 빨간 줄을 다시 만들지 않게)."""
    css = (ROOT / 'styles.css').read_text(encoding='utf-8')
    ok('C1 styles.css — 검색칸 아이콘 flex 고정', '.search-box > svg { flex: 0 0 auto; }' in css, '')
    ok('C2 styles.css — 입력칸 min-width:0', 'flex: 1; min-width: 0;' in css, '')

    t393 = (ROOT / 'tools' / 'test_v393.py').read_text(encoding='utf-8')
    ok('C3 test_v393 C2 — 손으로 고른 이름 목록 대신 데이터의 rank 3 전체와 비교',
       'SKY_DATA.constellations' in t393 and "const rank3 = ['사냥개자리'" not in t393, '')

    swp = (ROOT / 'tools' / 'sweep_v385_live.py').read_text(encoding='utf-8')
    ok('C4 sweep — 버전 정규식 v3.\\d{2}', r"re.match(r'^별너울 v3\.\d{2}$', ver)" in swp, '')
    ok('C5 sweep — 기상 API 차단 환경에서 예보 없음 대체 안내로 판정',
       'cc-empty' in swp and 'cloudRetry' in swp and '연결 실패' in swp, '')


def part_d():
    """버전 — 앱·네 판·서비스 워커·README."""
    app = (ROOT / 'app.js').read_text(encoding='utf-8')
    sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
    rd = (ROOT / 'README.md').read_text(encoding='utf-8')
    pm = re.search(r"const APP_PATCH = '(\d*)'", app)
    ok('D1 APP_RELEASE 39 · APP_PATCH 8 (v3.98)', "const APP_RELEASE = '39'" in app
       and bool(pm) and pm.group(1) == '8', {'patch': pm.group(1) if pm else None})
    for name in ('index.html', 'mobile.html', 'desktop.html', '별너울지도.html'):
        html = (ROOT / name).read_text(encoding='utf-8')
        ok('D2 %s — 「별너울 v3.98」 · v3.95 없음' % name,
           '별너울 v3.98' in html and '별너울 v3.97' not in html, '')
    ok('D3 sw.js 캐시 2026-12-03.2', "var VERSION = '2026-12-03.2'" in sw, '')
    ok('D4 README 39.4 절', '## 2026-12-02 업데이트 (39.4)' in rd, '')
    ok('D5 단일 파일판 — 외부 script/link 0',
       '<script src=' not in (ROOT / '별너울지도.html').read_text(encoding='utf-8'), '')


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else None
    if base is None:
        srv, base = T.local_server()
    else:
        srv = None
    with sync_playwright() as p:
        br = p.chromium.launch(args=['--no-sandbox', '--disable-dev-shm-usage'])
        part_a(br, base)
        part_b(br, base)
        br.close()
    if srv:
        srv.shutdown()
    part_c()
    part_d()
    print()
    print('== v3.94 %d/%d 통과 ==' % (sum(1 for r in T.RES if r['ok']), len(T.RES)))
    bad = [r['name'] for r in T.RES if not r['ok']]
    for b in bad:
        print('FAILED:', b)
    sys.exit(0 if not bad else 1)


if __name__ == '__main__':
    main()
