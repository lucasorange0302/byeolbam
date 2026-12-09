#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""📍 별너울 v3.100 — 위치 한 번 허용하면 계속(내 위치 · 자동)

이번 회차
  A  버튼 — #btnGeo 성공 → ob.gpsAuto=true · 관측지 gps=true · aria-pressed=true · 라벨 「내 위치 · 자동」
  B  앱 시작 — 권한 granted + gpsAuto → 팝업 없이(getCurrentPosition 1회, maximumAge 180000) 새 좌표 반영
  C  권한 prompt — gpsAuto 여도 앱 시작 시 getCurrentPosition 자동 호출 0회(팝업 방지) · 라벨은 평소
  D  수동 선택 — 시·도/시·군·구를 고르면 gpsAuto=false · 라벨 「내 위치」로 복귀
  E  직접 좌표 — #btnApplyCoords 로 넣으면 gpsAuto=false
  F  재활성화 — 3분 안에는 호출 없음 · 3분이 지나면 1회 추가 호출
  G  권한 차단(denied) — 앱 시작 시 gpsAuto=false · 버튼에 차단 안내
  J  아이폰 — permissions.query 가 늘 prompt(WebKit 버그 275268)여도 지난 위치 기록이 있으면 1회 조용히 시도
  H  버전·캐시 — 네 판 「별너울 v3.100」 · sw.js 2026-12-03.4
  I  회귀 — 주요 화면 6곳 콘솔 오류 0 · 320/390/1280 가로 넘침 0 · 버튼 글자 잘림 0

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3100.py
  실서버: python3 tools/test_v3100.py https://parallax-kr.vercel.app
"""
import json
import pathlib
import re
import sys
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T

from playwright.sync_api import sync_playwright

ROOT = T.ROOT
ok = T.ok
SHOTS = pathlib.Path('/workspace/screenshots/v3100')
SHOTS.mkdir(parents=True, exist_ok=True)

UA = T.UA
SEOUL = (37.5665, 126.9780)
BUSAN = (35.1796, 129.0756)

TRACK = """
window.__geo = { calls: 0, opts: [] };
(function () {
  var g = navigator.geolocation;
  if (!g) return;
  var orig = g.getCurrentPosition.bind(g);
  g.getCurrentPosition = function (s, e, o) {
    window.__geo.calls++; window.__geo.opts.push(o || null);
    return orig(s, e, o);
  };
})();
"""

INIT = """
try {
  localStorage.setItem('bw.welcome.seen', '1');
  localStorage.setItem('bw.deepExt', '0');
} catch (e) {}
"""

HIDE = """() => {
  const w = document.getElementById('bwWelcome'); if (w) w.remove();
  document.querySelectorAll('.bww-back').forEach(e => e.remove());
  const sp = document.getElementById('bwSplash'); if (sp) sp.remove();
  const fv = document.getElementById('firstVisit'); if (fv && fv.closest('.first-visit-wrap')) fv.closest('.first-visit-wrap').style.display = 'none';
}"""


def ctx_for(br, perm='granted', geo=SEOUL, site=None, auto=None, mock_perm=None, viewport=(390, 844)):
    kw = dict(viewport={'width': viewport[0], 'height': viewport[1]}, is_mobile=viewport[0] < 800,
              has_touch=viewport[0] < 800, locale='ko-KR', timezone_id='Asia/Seoul',
              service_workers='block')
    if viewport[0] < 800:
        kw['user_agent'] = UA
    if geo:
        kw['geolocation'] = {'latitude': geo[0], 'longitude': geo[1], 'accuracy': 20}
    if perm:
        kw['permissions'] = ['geolocation']
    ctx = br.new_context(**kw)
    ctx.add_init_script(INIT)
    ctx.add_init_script(TRACK)
    if mock_perm:
        ctx.add_init_script("""
Object.defineProperty(navigator, 'permissions', { value: { query: function () {
  return Promise.resolve({ state: '%s', onchange: null });
} } });
""" % mock_perm)
    if site is not None or auto is not None:
        script = 'try {'
        if site is not None:
            script += " localStorage.setItem('ob.site', %s);" % json.dumps(json.dumps(site))
        if auto is not None:
            script += " localStorage.setItem('ob.gpsAuto', %s);" % json.dumps(json.dumps(auto))
        script += ' } catch (e) {}'
        ctx.add_init_script(script)
    return ctx


def open_page(ctx, base, path='mobile.html', hash_='#today'):
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:220]))
    pg.on('console', lambda m: errs.append('console: ' + m.text[:220])
          if m.type == 'error' and 'Failed to load resource' not in m.text and 'net::ERR' not in m.text else None)
    pg.goto(base + '/' + path + hash_, wait_until='load')
    pg.wait_for_timeout(2200)
    try:
        pg.evaluate(HIDE)
    except Exception:
        pass
    return pg, errs


def state_of(pg):
    return pg.evaluate("""() => {
      const b = document.getElementById('btnGeo');
      let site = null;
      try { site = JSON.parse(localStorage.getItem('ob.site') || 'null'); } catch (e) {}
      let auto = null;
      try { auto = JSON.parse(localStorage.getItem('ob.gpsAuto') || 'null'); } catch (e) {}
      return {
        auto: auto, site: site,
        pressed: b ? b.getAttribute('aria-pressed') : null,
        cls: b ? b.className : null,
        label: b ? b.querySelector('#geoLabel').textContent : null,
        title: b ? b.getAttribute('title') : null,
        geo: window.__geo || null
      };
    }""")


def run(base):
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])

        # ---------------- A. 버튼으로 허용 → 자동 켜짐
        ctx = ctx_for(br, 'granted', SEOUL)
        pg, errs = open_page(ctx, base)
        pg.click('#btnGeo')
        pg.wait_for_timeout(1800)
        st = state_of(pg)
        ok('A-1 버튼 성공 → ob.gpsAuto=true', st['auto'] is True, {'auto': st['auto']})
        ok('A-2 관측지 gps=true · 서울 좌표', bool(st['site'] and st['site'].get('gps')), st['site'])
        ok('A-3 aria-pressed=true · is-on · 라벨 「내 위치 · 자동」',
           st['pressed'] == 'true' and 'is-on' in (st['cls'] or '') and st['label'] == '내 위치 · 자동',
           {'pressed': st['pressed'], 'cls': st['cls'], 'label': st['label']})
        ok('A-4 콘솔 오류 0', not errs, errs[:3])
        pg.screenshot(path=str(SHOTS / 'a-mobile-auto.png'))
        try:
            pg.locator('#btnGeo').screenshot(path=str(SHOTS / 'a-btngeo-auto.png'))
        except Exception:
            pass
        ctx.close()

        # ---------------- B. 앱 시작 — granted 면 조용히 부산 좌표로
        site_seoul = {'name': '서울 강남구', 'lat': SEOUL[0], 'lon': SEOUL[1], 'bortle': 8,
                      'region': 'seoul', 'district': '강남구', 'gps': True}
        ctx = ctx_for(br, 'granted', BUSAN, site=site_seoul, auto=True)
        pg, errs = open_page(ctx, base)
        st = state_of(pg)
        ok('B-1 앱 시작 자동 갱신 1회 · 옵션 maximumAge 180000 · 저정밀',
           st['geo'] and st['geo']['calls'] == 1
           and st['geo']['opts'][0] and st['geo']['opts'][0].get('maximumAge') == 180000
           and st['geo']['opts'][0].get('enableHighAccuracy') is False,
           st['geo'])
        ok('B-2 새 좌표 반영(부산)', bool(st['site']) and abs(st['site']['lat'] - BUSAN[0]) < 0.01
           and abs(st['site']['lon'] - BUSAN[1]) < 0.01 and st['site'].get('gps') is True, st['site'])
        ok('B-3 자동 표시 유지', st['label'] == '내 위치 · 자동' and st['pressed'] == 'true',
           {'label': st['label'], 'pressed': st['pressed']})
        ok('B-4 콘솔 오류 0', not errs, errs[:3])
        pg.screenshot(path=str(SHOTS / 'b-mobile-start-auto.png'))
        ctx.close()

        # ---------------- C. prompt — 자동 호출 금지
        ctx = ctx_for(br, None, SEOUL, site=site_seoul, auto=True)
        pg, errs = open_page(ctx, base)
        st = state_of(pg)
        calls = st['geo']['calls'] if st['geo'] else -1
        ok('C-1 권한 prompt → 앱 시작 자동 호출 0회(팝업 방지)', calls == 0, {'calls': calls})
        ok('C-2 라벨은 평소 「내 위치」 · aria-pressed=false',
           st['label'] == '내 위치' and st['pressed'] == 'false', {'label': st['label'], 'pressed': st['pressed']})
        ok('C-3 콘솔 오류 0', not errs, errs[:3])
        ctx.close()

        # ---------------- D. 수동(시·도/시·군·구) → 자동 꺼짐
        ctx = ctx_for(br, 'granted', SEOUL)
        pg, errs = open_page(ctx, base)
        pg.click('#btnGeo')
        pg.wait_for_timeout(1500)
        before = state_of(pg)
        pg.select_option('#provinceSelect', 'p:gyeonggi')
        pg.wait_for_timeout(600)
        dist = pg.evaluate("""() => { const s = document.getElementById('districtSelect');
          const o = [...s.options].find(x => x.value.indexOf('d:') === 0); if (!o) return null;
          s.value = o.value; s.dispatchEvent(new Event('change', { bubbles: true })); return o.textContent; }""")
        pg.wait_for_timeout(900)
        st = state_of(pg)
        ok('D-1 시·도를 고르면 gpsAuto=false', st['auto'] is False, {'before': before['auto'], 'after': st['auto'], 'district': dist})
        ok('D-2 라벨 「내 위치」 · aria-pressed=false · is-on 없음',
           st['label'] == '내 위치' and st['pressed'] == 'false' and 'is-on' not in (st['cls'] or ''),
           {'label': st['label'], 'pressed': st['pressed'], 'cls': st['cls']})
        pg.screenshot(path=str(SHOTS / 'd-mobile-manual.png'))
        ok('D-3 콘솔 오류 0', not errs, errs[:3])
        ctx.close()

        # ---------------- E. 직접 좌표 → 자동 꺼짐
        ctx = ctx_for(br, 'granted', SEOUL)
        pg, errs = open_page(ctx, base)
        pg.click('#btnGeo')
        pg.wait_for_timeout(1500)
        pg.click('#btnCustom')
        pg.fill('#latInput', '36.5')
        pg.fill('#lonInput', '127.5')
        pg.click('#btnApplyCoords')
        pg.wait_for_timeout(800)
        st = state_of(pg)
        ok('E-1 직접 좌표 → gpsAuto=false · 관측지 「사용자 지정」',
           st['auto'] is False and st['site'] and st['site']['name'] == '사용자 지정', {'auto': st['auto'], 'site': st['site']})
        ok('E-2 라벨 복귀', st['label'] == '내 위치' and st['pressed'] == 'false', {'label': st['label']})
        ok('E-3 콘솔 오류 0', not errs, errs[:3])
        ctx.close()

        # ---------------- F. 재활성화 3분 게이트
        ctx = ctx_for(br, 'granted', BUSAN, site=dict(site_seoul), auto=True)
        pg, errs = open_page(ctx, base)
        base_calls = pg.evaluate('() => window.__geo.calls')
        pg.evaluate("""() => { const d = Object.getOwnPropertyDescriptor(Document.prototype, 'hidden');
          Object.defineProperty(document, 'hidden', { configurable: true, get: () => false });
          document.dispatchEvent(new Event('visibilitychange')); }""")
        pg.wait_for_timeout(700)
        c1 = pg.evaluate('() => window.__geo.calls')
        pg.evaluate("""() => { const t = Date.now(); Date.now = () => t + 200000;
          document.dispatchEvent(new Event('visibilitychange')); }""")
        pg.wait_for_timeout(900)
        c2 = pg.evaluate('() => window.__geo.calls')
        ok('F-1 3분 안 재활성화 → 추가 호출 없음', base_calls == 1 and c1 == base_calls,
           {'boot': base_calls, 'after_visible': c1})
        ok('F-2 3분 지난 재활성화 → 1회 추가 호출', c2 == base_calls + 1, {'before': c1, 'after': c2})
        ok('F-3 콘솔 오류 0', not errs, errs[:3])
        ctx.close()

        # ---------------- G. denied
        ctx = ctx_for(br, None, SEOUL, site=site_seoul, auto=True, mock_perm='denied')
        pg, errs = open_page(ctx, base)
        st = state_of(pg)
        ok('G-1 권한 차단 → gpsAuto=false · 자동 호출 0회',
           st['auto'] is False and st['geo']['calls'] == 0, {'auto': st['auto'], 'calls': st['geo']['calls']})
        ok('G-2 버튼에 차단 안내', bool(st['title'] and '막고' in st['title']), st['title'])
        ok('G-3 콘솔 오류 0', not errs, errs[:3])
        ctx.close()

        # ---------------- J. iOS — permissions.query 가 늘 'prompt'(WebKit 버그)여도 한 번은 조용히 시도
        ctx = ctx_for(br, None, BUSAN, site=dict(site_seoul), auto=True)
        ctx.add_init_script("try { localStorage.setItem('ob.gpsFix', String(Date.now())); } catch (e) {}")
        ctx.add_init_script("""
window.__geo = { calls: 0, opts: [] };
navigator.geolocation.getCurrentPosition = function (s, e, o) {
  window.__geo.calls++; window.__geo.opts.push(o || null);
  setTimeout(function () { s({ coords: { latitude: 35.1796, longitude: 129.0756, accuracy: 20 } }); }, 30);
};
""")
        pg, errs = open_page(ctx, base)
        st = state_of(pg)
        ok('J-1 아이폰(prompt 고정) — 지난번 위치 기록 있으면 앱 시작 때 1회 시도',
           st['geo']['calls'] == 1, {'calls': st['geo']['calls'], 'ua': UA[:40]})
        ok('J-2 조용히 새 좌표 반영(부산) · 자동 표시 유지',
           bool(st['site']) and abs(st['site']['lat'] - BUSAN[0]) < 0.01 and st['label'] == '내 위치 · 자동',
           {'site': st['site'], 'label': st['label']})
        ok('J-3 콘솔 오류 0', not errs, errs[:3])
        ctx.close()

        # ---------------- H. 버전·캐시
        ctx = ctx_for(br, 'granted', SEOUL)
        pg, errs = open_page(ctx, base)
        ver = pg.evaluate("""() => { const l = document.querySelectorAll('[data-app-version]');
          return l.length ? [...l].map(x => x.textContent) : []; }""")
        _app = (ROOT / 'app.js').read_text(encoding='utf-8')
        _n = int(re.search(r"const APP_RELEASE = '(\d+)'", _app).group(1))
        _p = int(re.search(r"const APP_PATCH = '(\d*)'", _app).group(1) or 0)
        want = 'PARALLAX v%d.%d' % (_n // 10, (_n % 10) * 10 + _p)
        ok('H-1 네 판 버전 표기 %s' % want, bool(ver) and all(v == want for v in ver), ver[:4])
        if base.startswith('http://127.0.0.1') or 'localhost' in base:
            sw = urllib.request.urlopen(base + '/sw.js', timeout=10).read().decode('utf-8')
            m = re.search(r"var VERSION = '([^']+)'", sw)
            src_sw = re.search(r"var VERSION = '([^']+)'", (ROOT / 'sw.js').read_text(encoding='utf-8'))
            ok('H-2 sw.js 캐시 %s' % (src_sw.group(1) if src_sw else '?'),
               bool(m and src_sw and m.group(1) == src_sw.group(1)), m.group(1) if m else None)
            for path in ('index.html', 'mobile.html', 'desktop.html'):
                body = urllib.request.urlopen(base + '/' + path, timeout=10).read().decode('utf-8')
                assert 'id="geoLabel"' in body, path
            ok('H-3 네 판에 geoLabel 마크업', True, 'index/mobile/desktop')
        ctx.close()

        # ---------------- I. 회귀 — 화면·넘침
        ctx = ctx_for(br, 'granted', SEOUL)
        pg, errs = open_page(ctx, base)
        hashes = ['', '#catalog', '#learn', '#records', '#sites', '#live', '#gallery']
        for h in hashes:
            pg.evaluate("(h) => { location.hash = h; }", h)
            pg.wait_for_timeout(900)
            bad = pg.evaluate("""() => {
              const de = document.documentElement;
              return { over: de.scrollWidth - de.clientWidth } }""")
            ok('I-1 %s 가로 넘침 0' % (h or '#top'), bad['over'] <= 1, bad)
        ok('I-2 콘솔 오류 0', not errs, errs[:4])
        pg.screenshot(path=str(SHOTS / 'i-mobile-top.png'), full_page=False)
        ctx.close()

        # 좁은 화면(320) — 버튼 글자 잘림 없음
        ctx = ctx_for(br, 'granted', SEOUL, viewport=(320, 720))
        pg, errs = open_page(ctx, base)
        pg.click('#btnGeo')
        pg.wait_for_timeout(1500)
        box = pg.evaluate("""() => { const b = document.getElementById('btnGeo');
          const l = document.getElementById('geoLabel');
          return { bw: b.clientWidth, sw: b.scrollWidth, lw: l.getBoundingClientRect().width,
                   txt: l.textContent, h: b.getBoundingClientRect().height,
                   over: document.documentElement.scrollWidth - document.documentElement.clientWidth }; }""")
        ok('I-3 320px — 「내 위치 · 자동」 잘리지 않음 · 넘침 0',
           box['sw'] <= box['bw'] + 1 and box['over'] <= 1 and box['txt'] == '내 위치 · 자동', box)
        pg.screenshot(path=str(SHOTS / 'i-320-auto.png'))
        ctx.close()

        # 데스크톱 1280
        ctx = ctx_for(br, 'granted', SEOUL, viewport=(1280, 900))
        pg, errs = open_page(ctx, base, path='desktop.html')
        pg.click('#btnGeo')
        pg.wait_for_timeout(1500)
        st = state_of(pg)
        over = pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        ok('I-4 데스크톱 1280 — 자동 표시 · 넘침 0',
           st['label'] == '내 위치 · 자동' and over <= 1, {'label': st['label'], 'over': over})
        pg.screenshot(path=str(SHOTS / 'i-desktop-auto.png'))
        ok('I-5 데스크톱 콘솔 오류 0', not errs, errs[:3])
        ctx.close()

        br.close()


def live_check(base):
    """실서버 — 배포된 판이 v3.100 이고 위치 버튼이 자동 표시로 바뀌는지."""
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])
        ctx = ctx_for(br, 'granted', SEOUL)
        pg, errs = open_page(ctx, base)
        pg.click('#btnGeo')
        pg.wait_for_timeout(2200)
        st = state_of(pg)
        ok('L-1 실서버 — 「내 위치 · 자동」', st['label'] == '내 위치 · 자동' and st['pressed'] == 'true',
           {'label': st['label'], 'pressed': st['pressed']})
        ok('L-2 실서버 — ob.gpsAuto=true', st['auto'] is True, st['auto'])
        ver = pg.evaluate("() => [...document.querySelectorAll('[data-app-version]')].map(x => x.textContent).slice(0,1)")
        _app = (ROOT / 'app.js').read_text(encoding='utf-8')
        _n = int(re.search(r"const APP_RELEASE = '(\d+)'", _app).group(1))
        _p = int(re.search(r"const APP_PATCH = '(\d*)'", _app).group(1) or 0)
        want = 'PARALLAX v%d.%d' % (_n // 10, (_n % 10) * 10 + _p)
        ok('L-3 실서버 — 버전 %s' % want, bool(ver) and ver[0] == want, ver)
        ok('L-4 실서버 — 콘솔 오류 0', not errs, errs[:3])
        ctx.close()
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
