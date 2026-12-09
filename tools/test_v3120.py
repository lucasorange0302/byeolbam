#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""📱 PARALLAX v3.120 — 홈 화면 앱(standalone) 상단 여백·상태바 · 「중앙까지」 · 날씨 반영 배지

  A  파일 — 판 v3.120 · sw 2026-12-09.11 · 상단 여백 1회 · 상태바 그늘 · --sat-top · 문구 · README · 네 판
  B  화면(390·360 · data-standalone=1 · --sat-top:59px) — 전천 지도·오늘 밤 첫 내용 y=72 · 여백 낭비 0 · 넘침 0
  C  라이브 — 무대 y=0 유지 · HUD 칩 inset 아래(69px) · 상태바 그늘 존재 · 넘침 0
  D  찾기 안내 — 「시야 안 · 중앙까지 N°」 · 「남은 」 없음
  E  날씨 배지 — 흐림/비/맑음/예보 없음 네 경우 (open-meteo 모의)
  F  실서버(주소를 주면) — 두 판 v3.120 · sw 2026-12-09.11 · HTTP 200

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3120.py
  실서버: python3 tools/test_v3120.py https://parallax-kr.vercel.app
"""
import datetime
import json
import pathlib
import re
import sys
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
import test_v3115 as V

from playwright.sync_api import sync_playwright

ok = T.ok
ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGES = ('index.html', 'mobile.html', 'desktop.html', '패럴랙스지도.html')
BASE = (sys.argv[1] if len(sys.argv) > 1 else '').rstrip('/')
SHOT = pathlib.Path('/workspace/screenshots/v3120')
SHOT.mkdir(parents=True, exist_ok=True)

_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
_css = (ROOT / 'styles.css').read_text(encoding='utf-8')
_cssm = (ROOT / 'layout-mobile.css').read_text(encoding='utf-8')
_html = (ROOT / 'index.html').read_text(encoding='utf-8')
_rd = (ROOT / 'README.md').read_text(encoding='utf-8')
_swv = re.search(r"var VERSION = '([^']+)'", _sw).group(1)
_n = int(re.search(r"const APP_RELEASE = '(\d+)'", _app).group(1))
_p = int(re.search(r"const APP_PATCH = '(\d*)'", _app).group(1) or 0)
VER = 'PARALLAX v%d.%d' % (_n // 10, (_n % 10) * 10 + _p)
VER_RD = 'v%d.%d' % (_n // 10, (_n % 10) * 10 + _p)

UA_IPHONE = ('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 '
             '(KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1')

SAT = 59   # iPhone 16 Pro 상태바 높이(모의)

DISMISS = """() => {
  ['bwSplash','bwWelcome'].forEach(id => { const e = document.getElementById(id); if (e && e.parentNode) e.remove(); });
  document.querySelectorAll('.bww-back').forEach(e => e.remove());
  const ck = document.querySelector('.cookie-float, #cookieFloat'); if (ck) ck.style.display = 'none';
  const fv = document.querySelector('.first-visit-wrap'); if (fv) fv.remove();
  document.documentElement.setAttribute('data-standalone', '1');
  document.documentElement.style.setProperty('--sat-top', '59px');
}"""

SCROLL_TOP = "() => { window.scrollTo(0, 0); return window.scrollY; }"

MEASURE = """() => {
  const q = s => document.querySelector(s);
  const view = document.querySelector('main > section[data-view].is-active');
  const top = el => el ? +el.getBoundingClientRect().top.toFixed(1) : null;
  const before = getComputedStyle(document.body, '::before');
  const head = view && view.querySelector('.eyebrow, .hero-head, .section-head');
  return {
    view: view && view.id,
    viewTop: top(view),
    sectionPad: view ? getComputedStyle(view).paddingTop : null,
    firstTop: top(head),
    scrimH: before.height, scrimContent: before.content, scrimBg: before.backgroundImage,
    scrimZ: +before.zIndex || 0,
    stageTop: top(q('#liveStage')), stageH: q('#liveStage') ? +q('#liveStage').getBoundingClientRect().height.toFixed(1) : null,
    chipTop: top(q('#liveAzChip')),
    ovf: document.documentElement.scrollWidth - document.documentElement.clientWidth,
  };
}"""


def open_ctx(br, view, w=390, h=844, wx=None):
    ctx = br.new_context(viewport={'width': w, 'height': h}, is_mobile=True, has_touch=True,
                         locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA_IPHONE,
                         service_workers='block', device_scale_factor=3)
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); } catch (e) {}"
                        " try { localStorage.removeItem('bw.aim.hint.v1'); } catch (e) {}")
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:200]))
    pg.on('console', lambda m: errs.append('console: ' + m.text[:200])
          if m.type == 'error' and 'Failed to load resource' not in m.text
          and 'net::ERR' not in m.text else None)
    state = {'visits': [], 'writes': []}
    V.mocks(pg, state)
    if wx is not None:
        if wx == 'ERR':
            pg.route('**api.open-meteo.com/**', lambda route: route.fulfill(
                status=502, content_type='application/json', body=json.dumps({'reason': 'upstream'})))
        else:
            pg.route('**api.open-meteo.com/**', lambda route: route.fulfill(
                status=200, content_type='application/json', body=json.dumps(wx)))
    cdp = ctx.new_cdp_session(pg)
    cdp.send('Emulation.setEmulatedMedia', {'features': [{'name': 'display-mode', 'value': 'standalone'}]})
    pg.goto(BASE + '/mobile.html#' + view, wait_until='load')
    pg.wait_for_timeout(2400)
    pg.evaluate(DISMISS)
    pg.wait_for_timeout(200)
    pg.evaluate(SCROLL_TOP)
    pg.wait_for_timeout(400)
    return ctx, pg, errs


def wx_json(cloud, mm=0.0, prob=0):
    """오늘(KST) 18~23시 + 내일 0~6시 구름/강수 — 앱이 요청하는 모양 그대로."""
    kst = datetime.datetime.utcnow() + datetime.timedelta(hours=9)
    d0 = kst.date()
    d1 = d0 + datetime.timedelta(days=1)
    times, cc, pm, pp = [], [], [], []
    for hh in range(18, 24):
        times.append('%sT%02d:00' % (d0.isoformat(), hh))
        cc.append(cloud); pm.append(mm if hh == 23 else 0.0); pp.append(prob)
    for hh in range(0, 7):
        times.append('%sT%02d:00' % (d1.isoformat(), hh))
        cc.append(cloud); pm.append(mm); pp.append(prob)
    return {'timezone': 'Asia/Seoul',
            'hourly': {'time': times, 'cloud_cover': cc,
                       'precipitation': pm, 'precipitation_probability': pp}}


def run():
    global BASE
    if not BASE:
        _srv, BASE = T.local_server()
        print('local', BASE)

    # ------------------------------------------------------------- A · 파일
    _mm = re.match(r'PARALLAX v(\d+)\.(\d+)$', VER)
    _vnum = (int(_mm.group(1)), int(_mm.group(2))) if _mm else (0, 0)
    ok('A1 app.js — 판 %s (v3.120 이상)' % VER, _vnum >= (3, 120), VER)
    ok('A2 sw.js — VERSION 2026-12-09.11 이상',
       re.fullmatch(r'\d{4}-\d{2}-\d{2}\.\d+', _swv) is not None and
       ((_swv.split('.')[0], int(_swv.split('.')[1])) >= ('2026-12-09', 11)), _swv)
    ok('A3 layout-mobile — 상단 여백 1회(12px + var(--sat-top)) · hero 중복 inset 제거',
       _cssm.count('padding-top: calc(12px + var(--sat-top, 0px));') == 2
       and '.section-hero {\n  padding-top: 0;\n}' in _cssm
       and 'padding-top: calc(34px +' not in _cssm
       and 'padding-top: calc(14px +' not in _cssm)
    ok('A4 body::before — 단색 띠 제거 · 아래로 사라지는 그늘 · inset+12px',
       'background: #070b14; z-index' not in _cssm
       and _cssm.count('height: calc(var(--sat-top, 0px) + 12px);') == 2
       and _cssm.count('linear-gradient(180deg, #05070f 0%, #05070f 56%, rgba(5, 7, 15, 0) 100%)') == 2)
    ok('A5 라이브에서도 같은 그늘 — display:none 제거',
       'body::before { display: none;' not in _cssm)
    ok('A6 :root --sat-top 토큰 · layout-mobile 도 같은 변수',
       '--sat-top: env(safe-area-inset-top, 0px);' in _css.split(':root {')[1].split('}')[0]
       and '--sat-top: env(safe-area-inset-top, 0px);' in _cssm)
    ok('A7 찾기 안내 「중앙까지」 — app.js 문구 · 「남은 」 없음',
       "'시야 안 · 중앙까지 '" in _app and "'시야 밖 · 중앙까지 '" in _app
       and "'시야 안 · 남은 '" not in _app and "'시야 밖 · 남은 '" not in _app)
    ok('A7b 설명서 문구도 「중앙까지 몇 도」', '중앙까지 몇 도' in _html)
    ok('A8 날씨 배지 — nowSkyLabel(구름 85%↑ 흐림 · 50%↑ 구름 많음 · 비)',
       'function nowSkyLabel(' in _app and "return '흐림';" in _app
       and "return '구름 많음';" in _app and "return '비';" in _app
       and "'고도 좋음 · ' + skyNow" in _app)
    ok('A9 README — %s 기록' % VER_RD, VER_RD in _rd and _rd.lstrip().startswith('##') )
    for name in PAGES:
        txt = (ROOT / name).read_text(encoding='utf-8')
        ok('A10 %s — %s' % (name, VER), VER in txt)

    with sync_playwright() as pw:
        br = pw.chromium.launch()

        # ------------------------------------------- B · 일반 화면 상단 여백
        for w, h in ((390, 844), (360, 780)):
            for view in ('skymap', 'today', 'catalog'):
                ctx, pg, errs = open_ctx(br, view, w, h)
                m = pg.evaluate(MEASURE)
                ok('B %dx%d %s — 첫 내용 y=%.1f (inset 59 + 12)' % (w, h, view, m['firstTop'] or -1),
                   71 <= (m['firstTop'] or 0) <= 76 and m['viewTop'] == 0 and m['sectionPad'] == '71px', m)
                ok('B %dx%d %s — 가로 넘침 0 · 콘솔 오류 0' % (w, h, view),
                   m['ovf'] == 0 and not errs, {'ovf': m['ovf'], 'errs': errs[:2]})
                ok('B %dx%d %s — 상태바 그늘 inset+12px · 내용 위·모달(100) 아래(z 90)' % (w, h, view),
                   m['scrimH'] == '71px' and 90 <= m['scrimZ'] < 100 and 'gradient' in m['scrimBg'], m['scrimH'])
                if view == 'skymap':
                    pg.screenshot(path=str(SHOT / ('%d-skymap-top.png' % w)),
                                  clip={'x': 0, 'y': 0, 'width': w, 'height': h})
                ctx.close()

        # ------------------------------------------------------------- C · 라이브
        ctx, pg, errs = open_ctx(br, 'live')
        m = pg.evaluate(MEASURE)
        ok('C1 라이브 — 무대가 화면 맨 위(y=0)부터', m['stageTop'] == 0 and (m['stageH'] or 0) > 600, m)
        ok('C2 라이브 — HUD 칩은 상태바 아래(%.1f ≥ 59+10)' % (m['chipTop'] or -1), (m['chipTop'] or 0) >= 69)
        ok('C3 라이브 — 상태바 그늘이 캔버스 위에 있음(단색 아님)',
           m['scrimH'] == '71px' and 'gradient' in m['scrimBg'])
        ok('C4 라이브 — 가로 넘침 0 · 콘솔 오류 0', m['ovf'] == 0 and not errs, errs[:2])
        pg.screenshot(path=str(SHOT / '390-live-top.png'), clip={'x': 0, 'y': 0, 'width': 390, 'height': 844})
        ctx.close()

        # ------------------------------------------------------- D · 찾기 안내 문구
        ctx, pg, errs = open_ctx(br, 'catalog')
        pg.wait_for_selector('#catalogGrid .obj-card .aim-btn[data-aim]', timeout=8000)
        aim_name = pg.evaluate("() => document.querySelector('#catalogGrid .obj-card .obj-name').textContent.trim()")
        pg.click('#catalogGrid .obj-card .aim-btn[data-aim]')
        pg.wait_for_timeout(1000)
        # 시선을 목표에서 45° 비켜 돌려 「시야 밖 · 중앙까지 N°」 문구를 실제로 만듭니다.
        st = pg.evaluate("""() => {
          const L = window.LiveSky;
          const s0 = L.aimState();
          L.setView((s0.az + 45) % 360, Math.min(80, Math.max(10, s0.alt)), 70);
          L.aimTick();
          return { bar: (document.getElementById('liveGuideState') || {}).textContent || '',
                   aim: L.aimState(),
                   view: document.querySelector('main > section[data-view].is-active').id };
        }""")
        ok('D1 「%s」 조준 안내 = 「%s」' % (aim_name, st['bar']),
           st['view'] == 'live' and ('중앙까지' in st['bar'] or '찾았어요' in st['bar']
                                     or '방향 도착' in st['bar'])
           and '남은 ' not in st['bar'], st['bar'])
        ok('D2 시선을 비키면 「시야 밖 · 중앙까지 N°」',
           bool(re.search(r'시야 밖 · 중앙까지 \d+°', st['bar'])), st['bar'])
        pg.screenshot(path=str(SHOT / '390-live-guide.png'), clip={'x': 0, 'y': 0, 'width': 390, 'height': 420})
        ctx.close()

        # --------------------------------------------------------- E · 날씨 배지
        def badges(wx, label):
            ctx, pg, errs = open_ctx(br, 'today', wx=wx)
            pg.wait_for_timeout(1800)
            tags = pg.evaluate("""() => [...document.querySelectorAll('#tonightTargets .state-tag')]
                .map(e => e.textContent.trim())""")
            top3 = pg.evaluate("() => [...document.querySelectorAll('#heroTop3 strong')].map(e => e.textContent.trim())")
            if wx is not None:
                pg.screenshot(path=str(SHOT / ('390-badge-%s.png' % label)),
                              clip={'x': 0, 'y': 380, 'width': 390, 'height': 420})
            ctx.close()
            return tags, top3, errs

        tags_cloud, top3, errs = badges(wx_json(96, 0.0, 10), 'cloud')
        say = [t for t in tags_cloud if t == '지금 좋음']
        ok('E1 구름 96%% — 추천 카드가 「고도 좋음 · 흐림」(「지금 좋음」 0개)',
           len([t for t in tags_cloud if t == '고도 좋음 · 흐림']) >= 6 and not say, tags_cloud)
        tags_rain, _, _ = badges(wx_json(70, 0.6, 85), 'rain')
        ok('E2 비(0.6mm·확률 85%%) — 「고도 좋음 · 비」',
           len([t for t in tags_rain if t == '고도 좋음 · 비']) >= 6
           and '지금 좋음' not in tags_rain, tags_rain)
        tags_mid, _, _ = badges(wx_json(65, 0.0, 5), 'mid')
        ok('E3 구름 65%% — 「고도 좋음 · 구름 많음」',
           len([t for t in tags_mid if t == '고도 좋음 · 구름 많음']) >= 6
           and '지금 좋음' not in tags_mid, tags_mid)
        tags_clear, top3c, errs2 = badges(wx_json(12, 0.0, 0), 'clear')
        ok('E4 구름 12%% — 예전처럼 「지금 좋음」', tags_clear and '지금 좋음' in tags_clear,
           tags_clear)
        tags_none, _, errs3 = badges('ERR', 'none')
        ok('E5 예보 없음(HTTP 502) — 「지금 좋음」 유지 · 콘솔 오류 0',
           tags_none and '지금 좋음' in tags_none and not errs3, tags_none[:4])
        ok('E6 TOP 3 는 날씨와 무관하게 그대로 3개', len(top3c) == 3, top3c)

        br.close()

    # ------------------------------------------------------------- F · 실서버
    if BASE.startswith('http') and '127.0.0.1' not in BASE:
        for name, url in (('Vercel', 'https://parallax-kr.vercel.app/'),
                          ('GitHub Pages', 'https://lucasorange0302.github.io/parallax/')):
            try:
                with urllib.request.urlopen(url, timeout=25) as r:
                    body = r.read().decode('utf-8', 'replace')
                ok('F %s — HTTP 200 · %s' % (name, VER), r.status == 200 and VER in body)
            except Exception as e:
                ok('F %s — HTTP 200 · %s' % (name, VER), False, str(e)[:120])
            try:
                with urllib.request.urlopen(url.rstrip('/') + '/sw.js', timeout=25) as r:
                    sw = r.read().decode('utf-8', 'replace')
                v = re.search(r"var VERSION = '([^']+)'", sw)
                ok('F %s — sw %s' % (name, v.group(1) if v else '?'), bool(v) and v.group(1) == '2026-12-09.11')
            except Exception as e:
                ok('F %s — sw' % name, False, str(e)[:120])

    print()
    bad = [r for r in T.RES if not r['ok']]
    print('총 %d개 · PASS %d · FAIL %d' % (len(T.RES), len(T.RES) - len(bad), len(bad)))
    for r in bad:
        print('  FAIL', r['name'], json.dumps(r['detail'], ensure_ascii=False)[:200])
    return 0 if not bad else 1


if __name__ == '__main__':
    sys.exit(run())
