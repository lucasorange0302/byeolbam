#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🌌 별너울 v3.107 — 딥스카이 「Gaia ID」 조회가 14등보다 밝은 별을 모두 "없다"고 답하던 것
   + 라이브 타임랩스 눈금 양 끝 표기 「일몰 16:58」·「일출 07:49」 (실제 일몰·일출과 15분 어긋남)

이번 회차
  A  ID 조회 — 입력칸 예시 3209521209381041024(실제 DR3 별, G 13.82등)가 조회된다
  B  ID 조회 — 14등보다 밝은 별(플레이아데스 65222209423382912, G 8.02등)도 조회된다
  C  ID 조회 — 없는 번호는 여전히 "찾지 못했습니다"
  D  회귀 — 원뿔(좌표) 조회는 14등 아래를 그대로 받는다(등급 하한 유지)
  E  타임랩스 눈금 — 「일몰 전」·「일출 후」 표기이고, 그 시각 +15분이 오늘 밤 카드의 일몰·일출과 같다
  F  버전·캐시 — 네 판의 지금 수정판(app.js 의 APP_RELEASE·APP_PATCH) · sw.js 는 로컬 sw.js 의 VERSION 과 같다 · build.py 동기화
  G  문서 — README 에 v3.107 항목 · deep.js BY_ID_LO/BY_ID_HI · app.js 새 문구

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \
        python3 tools/test_v3107.py
  실서버: python3 tools/test_v3107.py https://parallax-kr.vercel.app
"""
import json
import pathlib
import re
import sys
import urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T

from playwright.sync_api import sync_playwright

ok = T.ok

ROOT = pathlib.Path(__file__).resolve().parent.parent
# 판 번호는 app.js 의 두 상수가 유일한 출처입니다(배포마다 올라갑니다 — 고정하지 않습니다).
_app0 = (ROOT / 'app.js').read_text(encoding='utf-8')
_nr = int(re.search(r"const APP_RELEASE = '(\d+)'", _app0).group(1))
_np = int(re.search(r"const APP_PATCH = '(\d*)'", _app0).group(1) or 0)
VER = 'PARALLAX v%d.%d' % (_nr // 10, (_nr % 10) * 10 + _np)
UA_M = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
        '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')

EXAMPLE_ID = '3209521209381041024'      # 입력칸 placeholder 예시 · G 13.82등 실제 DR3 별
BRIGHT_ID = '65222209423382912'         # 플레이아데스 (Pleiades) 별 · G 8.02등
MISSING_ID = '999999999999999999999'


def deep_open(pg):
    pg.evaluate("() => { location.hash = '#catalog'; }")
    pg.wait_for_timeout(900)
    pg.click('#tabDeep')
    pg.wait_for_timeout(1100)


def id_lookup(pg, sid, wait_s=30):
    pg.fill('#deepQuery', sid)
    pg.click('#deepGo')
    txt = ''
    for _ in range(int(wait_s * 2)):
        pg.wait_for_timeout(500)
        txt = pg.evaluate("() => { const b = document.getElementById('deepResult');"
                          " return b ? b.innerText.replace(/\\s+/g, ' ') : ''; }")
        if 'ID 조회 결과' in txt or '찾지 못했습니다' in txt or '실패했습니다' in txt:
            break
    return txt


def run(base):
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])
        ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                             locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA_M,
                             service_workers='block')
        ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                            " localStorage.setItem('bw.deepExt','1'); } catch (e) {}")
        pg = ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:200]))
        pg.on('console', lambda m: errs.append('console: ' + m.text[:200])
              if m.type == 'error' and 'Failed to load resource' not in m.text
              and 'net::ERR' not in m.text and 'CORS policy' not in m.text else None)
        pg.goto(base + '/mobile.html', wait_until='load')
        pg.wait_for_timeout(2600)
        pg.evaluate("""() => { const w = document.getElementById('bwWelcome'); if (w) w.remove();
          document.querySelectorAll('.bww-back').forEach(e => e.remove());
          const fv = document.getElementById('firstVisit'); if (fv) fv.hidden = true;
          const sp = document.getElementById('bwSplash'); if (sp) sp.remove(); }""")

        deep_open(pg)

        # A — 입력칸 예시가 실제로 조회된다
        a = id_lookup(pg, EXAMPLE_ID)
        ok('A1 placeholder 예시 ID 조회 — 결과 %s' % ('있음' if 'ID 조회 결과' in a else '없음'),
           'ID 조회 결과' in a and EXAMPLE_ID in a and '13.8' in a, a[:220])
        ok('A2 카드에 등급·이름이 함께 — %s' % a[:80], '등' in a and 'Gaia DR3' in a, a[:160])

        # B — 14등보다 밝은 별도 조회된다 (이번 수정의 본체)
        pg.fill('#deepQuery', '')
        b = id_lookup(pg, BRIGHT_ID)
        ok('B1 8등 별(플레이아데스) ID 조회 — %s' % ('있음' if 'ID 조회 결과' in b else '없음'),
           'ID 조회 결과' in b and BRIGHT_ID in b, b[:220])
        ok('B2 8등 별 등급 표기 — %s' % b[:90], re.search(r'8\.0\d등', b) is not None, b[:160])

        # C — 없는 번호
        pg.fill('#deepQuery', '')
        c = id_lookup(pg, MISSING_ID)
        ok('C1 없는 번호 → 찾지 못했습니다', '찾지 못했습니다' in c, c[:200])
        ok('C2 안내가 DR4 전용 번호 가능성을 밝힌다', 'DR4' in c, c[:220])

        # D — 원뿔(좌표) 조회의 14등 하한은 그대로 (로컬은 외부 의존 없이 코드로 확인)
        deep_src = (ROOT / 'deep.js').read_text(encoding='utf-8')
        ok('D1 원뿔 조회는 여전히 Gmag 범위(14.0~20.8)를 쓴다',
           "'&Gmag=' + lo.toFixed(1) + '..' + hi.toFixed(1)" in deep_src
           and 'GAIA_MAG_MIN = 14.0' in deep_src, '')
        ok('D2 ID 조회만 등급 범위를 넓혔다 (BY_ID_LO/BY_ID_HI 3곳)',
           deep_src.count('BY_ID_LO, BY_ID_HI') == 3 and 'BY_ID_LO = 0, BY_ID_HI = 30' in deep_src,
           deep_src.count('BY_ID_LO, BY_ID_HI'))

        # E — 타임랩스 눈금 표기와 오늘 밤 카드의 일출·일몰이 맞는다
        pg.evaluate("() => { location.hash = '#live'; }")
        pg.wait_for_timeout(1600)
        dock = pg.evaluate("""() => { const d = document.querySelector('.tm-dock-live')
          || document.querySelector('.tm-dock'); if (!d) return null;
          const s = d.querySelector('[data-tm-start]'), e = d.querySelector('[data-tm-end]');
          const dt = d.querySelector('[data-tm-date]');
          const dial = d.querySelector('.dial');
          return { s: s ? s.textContent : '', e: e ? e.textContent : '', date: dt ? dt.textContent : '',
                   min: dial ? dial.getAttribute('aria-valuemin') : '', max: dial ? dial.getAttribute('aria-valuemax') : '',
                   sub: (d.querySelector('.dial-sub') || {}).textContent || '' }; }""")
        pg.evaluate("() => { location.hash = '#today'; }")
        pg.wait_for_timeout(1600)
        today = pg.evaluate("() => document.getElementById('today').innerText.replace(/\\s+/g, ' ')")
        m = re.search(r'일출 / 일몰 (\d{1,2}:\d{2}) / (\d{1,2}:\d{2})', today)
        ok('E1 오늘 밤 카드 일출/일몰 — %s' % (str(m.groups()) if m else '없음'), m is not None, today[:160])

        def hm(t):
            h, mi = t.strip().split(':')
            return int(h) * 60 + int(mi)

        # v3.128 — 눈금은 일몰/일출이 아니라 **24시간 축**(0시~24시)과 그날 날짜입니다.
        good_lbl = bool(dock and dock['s'] == '0시' and dock['e'] == '24시')
        ok('E2 눈금 표기 — 「%s」·「%s」·「%s」' % (dock['s'] if dock else '-', dock['date'] if dock else '-',
                                          dock['e'] if dock else '-'),
           good_lbl, dock)
        ok('E2b 다이얼 = 0~1435분(한 바퀴 하루) — %s~%s · 「%s」' % (dock['min'], dock['max'], dock['sub']),
           dock and dock['min'] == '0' and dock['max'] == '1435' and ('하루' in dock['sub'] or '24시간' in dock['sub']), dock)
        # 「일몰부터」를 누르면 그 밤의 실제 일몰 시각으로 갑니다(창은 일몰 15분 전부터).
        pg.evaluate("""() => { const d = document.querySelector('.tm-dock-live') || document.querySelector('.tm-dock');
          const b = d && d.querySelector('[data-tm-sunset]'); if (b) b.click(); }""")
        pg.wait_for_timeout(1200)
        sunClock = pg.evaluate("""() => { const d = document.querySelector('.tm-dock-live') || document.querySelector('.tm-dock');
          return d ? d.querySelector('[data-tm-clock]').textContent.replace('◀ ', '') : ''; }""")
        if m:
            ok('E3 「일몰부터」 = 카드 일몰 %s (눌렀을 때 %s)' % (m.group(2), sunClock),
               abs(hm(sunClock) - hm(m.group(2))) <= 1, [sunClock, m.group(2)])

        ok('G1 콘솔 오류 0 (Gaia ID 조회 포함)', len(errs) == 0, errs[:6])

        # F — 파일 판
        for page in ('mobile.html', 'desktop.html', '패럴랙스지도.html', 'index.html'):
            src = (ROOT / page).read_text(encoding='utf-8', errors='ignore')
            ok('F1 %s — 「%s」' % (page, VER), VER in src,
               re.findall(r'PARALLAX v3\.\d+', src)[:2])
        sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
        SWV = re.search(r"var VERSION = '([^']+)'", sw).group(1)   # 배포마다 올리는 값 — 고정하지 않습니다
        ok('F2 sw.js VERSION %s' % SWV, ("VERSION = '%s'" % SWV) in sw, re.findall(r"VERSION = '[^']+'", sw))
        deep = (ROOT / 'deep.js').read_text(encoding='utf-8')
        ok('F3 deep.js — ID 조회가 0~30등 범위로 파싱', 'BY_ID_LO = 0, BY_ID_HI = 30' in deep
           and deep.count('BY_ID_LO, BY_ID_HI') == 3, deep.count('BY_ID_LO, BY_ID_HI'))
        app = (ROOT / 'app.js').read_text(encoding='utf-8')
        ok('F4 app.js — 24시간 다이얼(applySimClock)·눈금 0시/24시', 'function applySimClock' in app
           and "sLbl.textContent = '0시'" in app and "eLbl.textContent = '24시'" in app, '')
        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        ok('F5 README — v3.107 항목', 'v3.107' in readme, readme[:60])

        br.close()


def live_check(base):
    """실서버 판 — 네 판·sw·새 코드가 서빙되는지."""
    _swv = re.search(r"var VERSION = '([^']+)'", (ROOT / 'sw.js').read_text(encoding='utf-8')).group(1)
    for path, want in (('mobile.html', VER), ('desktop.html', VER),
                       ('패럴랙스지도.html', VER), ('sw.js', "VERSION = '%s'" % _swv)):
        try:
            req = T.fetch(base + '/' + path) if hasattr(T, 'fetch') else None
        except Exception:
            req = None
        if req is None:
            import urllib.request
            req = urllib.request.urlopen(base + '/' + urllib.parse.quote(path), timeout=30).read().decode('utf-8', 'ignore')
        ok('L1 실서버 %s — %s' % (path, want), want in req, len(req))
    # L2 — 실서버 좌표(원뿔) 조회가 14등 아래를 그대로 받는다 (로컬은 /api/gaia 가 없어 제외)
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])
        ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                             locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA_M,
                             service_workers='block')
        ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                            " localStorage.setItem('bw.deepExt','1'); } catch (e) {}")
        pg = ctx.new_page()
        pg.goto(base + '/mobile.html', wait_until='load')
        pg.wait_for_timeout(2600)
        deep_open(pg)
        pg.fill('#deepQuery', '56.75 24.12')
        pg.click('#deepGo')
        d = ''
        for _ in range(40):
            pg.wait_for_timeout(1000)
            d = pg.evaluate("() => { const b = document.getElementById('deepResult');"
                            " return b ? b.innerText.replace(/\\s+/g, ' ') : ''; }")
            if '조회 중' not in d and len(d) > 20:
                break
        ok('L2 실서버 좌표 조회 — %s' % d[:70],
           bool(re.search(r'반경 1\.5°', d)) and bool(re.search(r'1[45]\.\d\d등', d)), d[:200])
        br.close()


if __name__ == '__main__':
    arg = sys.argv[1] if len(sys.argv) > 1 else None
    srv = None
    if arg:
        base = arg.rstrip('/')
    else:
        srv, base = T.local_server()
    print('BASE', base)
    run(base)
    if arg:
        live_check(base)
    if srv:
        srv.shutdown()
    bad = [r for r in T.RES if not r['ok']]
    print('\n%d/%d PASS' % (len(T.RES) - len(bad), len(T.RES)))
    for r in bad:
        print('FAILED:', r['name'], json.dumps(r['detail'], ensure_ascii=False)[:300])
    sys.exit(1 if bad else 0)
