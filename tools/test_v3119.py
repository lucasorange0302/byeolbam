#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🌙 PARALLAX v3.119 — 「밤 사이 보이는 시간」 띠 + 배지 줄바꿈 수정 검증

  A  파일 — 판 v3.119 이상 · sw 2026-12-09.10 이상 · astro nightSpan · app 띠 코드 · CSS · 설명서 · README
  B  천문 — nightSpan 이 1분 훑기와 같은 구간 · 북극성(밤새) · 안 뜨는 별(null) · 행성 경로
  C  화면 — TOP3 3개 · 추천 카드 10개 띠 · 글자 형식 · 5뷰포트 넘침 0 · state-tag 한 줄
  D  상세 창 — 띠·일몰/일출 끝표시 · 띠 시작/끝의 실제 고도(20° 경계) 1분 대조
  E  공유 문구 — 추천 줄에 보이는 시간
  F  낮은 고도(위도 −50) — 「지평선 위 …」 옅은 띠 · 20° 못 미침 안내
  G  실서버(주소를 주면) — 두 판 현재 판 · 현재 sw · HTTP 200

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3119.py
  실서버: python3 tools/test_v3119.py https://parallax-kr.vercel.app
"""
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
SHOT = pathlib.Path('/workspace/screenshots/v3119')
SHOT.mkdir(parents=True, exist_ok=True)

_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
_astro = (ROOT / 'astro.js').read_text(encoding='utf-8')
_css = (ROOT / 'styles.css').read_text(encoding='utf-8')
_cssm = (ROOT / 'layout-mobile.css').read_text(encoding='utf-8')
_html = (ROOT / 'index.html').read_text(encoding='utf-8')
_rd = (ROOT / 'README.md').read_text(encoding='utf-8')
_swv = re.search(r"var VERSION = '([^']+)'", _sw).group(1)
_n = int(re.search(r"const APP_RELEASE = '(\d+)'", _app).group(1))
_p = int(re.search(r"const APP_PATCH = '(\d*)'", _app).group(1) or 0)
VER = 'PARALLAX v%d.%d' % (_n // 10, (_n % 10) * 10 + _p)
VER_RD = 'v%d.%d' % (_n // 10, (_n % 10) * 10 + _p)

UA_IPHONE = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
             '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
UA_IPAD = ('Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
           '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')

DISMISS = """() => {
  ['bwSplash','bwWelcome'].forEach(id => { const e = document.getElementById(id); if (e && e.parentNode) e.remove(); });
  document.querySelectorAll('.bww-back').forEach(e => e.remove());
  const ck = document.querySelector('.cookie-float, #cookieFloat'); if (ck) ck.style.display = 'none';
}"""

TIME_RE = re.compile(r'^(\d{2}):(\d{2})–(\d{2}):(\d{2})$')


def hm(m):
    return int(m.group(1)) * 60 + int(m.group(2))


def open_ctx(br, page_name, hash_=None, w=390, h=844, mobile=True, ua=None, clip=False):
    ctx = br.new_context(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile,
                         locale='ko-KR', timezone_id='Asia/Seoul',
                         user_agent=ua or (UA_IPHONE if mobile else None),
                         service_workers='block', device_scale_factor=2 if mobile else 1)
    ctx.add_init_script(
        "try { localStorage.setItem('bw.welcome.seen','1'); } catch (e) {}"
        " try { localStorage.removeItem('bw.aim.hint.v1'); } catch (e) {}")
    if clip:
        ctx.add_init_script(
            "window.__copied = null;"
            "try { Object.defineProperty(navigator, 'clipboard', { value: {"
            "  writeText: (t) => { window.__copied = t; return Promise.resolve(); } }, configurable: true });"
            "} catch (e) {}")
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:200]))
    pg.on('console', lambda m: errs.append('console: ' + m.text[:200])
          if m.type == 'error' and 'Failed to load resource' not in m.text
          and 'net::ERR' not in m.text else None)
    state = {'visits': [], 'writes': []}
    V.mocks(pg, state)
    pg.goto(BASE + '/' + page_name + '.html' + (('#' + hash_) if hash_ else ''), wait_until='load')
    pg.wait_for_timeout(2200)
    pg.evaluate(DISMISS)
    return ctx, pg, errs


def bands(pg, sel):
    return pg.evaluate("""(sel) => [...document.querySelectorAll(sel)].map(e => ({
        cls: e.className,
        txt: (e.querySelector('.vb-txt') || {}).textContent || '',
        aria: (e.getAttribute('aria-label') || ''),
        w: Math.round(e.getBoundingClientRect().width),
        head: (e.querySelector('.vb-head') || {}).textContent || '',
        ends: [...e.querySelectorAll('.vb-ends span')].map(x => x.textContent),
        now: !!e.querySelector('.vb-now')
      }))""", sel)


def run():
    global BASE
    if not BASE:
        _srv, BASE = T.local_server()
        print('local', BASE)

    # ------------------------------------------------------------- A · 파일
    # v3.120 — 판 번호를 박아 두면 배포마다 깨집니다(형식 검사로).
    ok('A1 app.js — 판 %s (v3.119 이상)' % VER,
       re.fullmatch(r'PARALLAX v3\.\d+', VER) is not None
       and int(VER.split('.')[1]) >= 119, VER)
    ok('A2 sw.js — VERSION 2026-12-09.10 이상',
       re.fullmatch(r'\d{4}-\d{2}-\d{2}\.\d+', _swv) is not None and
       ((_swv.split('.')[0], int(_swv.split('.')[1])) >= ('2026-12-09', 10)), _swv)
    ok('A3 astro.js — nightSpan 구현·공개(5분 표본·가장 긴 구간)',
       'function nightSpan(' in _astro and 'nightSpan: nightSpan' in _astro
       and 'const step = 5 / 1440;' in _astro)
    ok('A4 app.js — 띠 캐시·렌더·짧은 문구·공유 문구에 사용',
       all(k in _app for k in ('function nightBandCache(', 'function nightBandHtml(',
                               'function nightBandShort(', 'nightBandHtml(c, r.obj, false)',
                               'nightBandHtml(c, o, true)', 'nightBandShort(c, r.obj)')))
    ok('A5 styles.css — .vb 막대·지금 표시·큰 판·상세 창 상자',
       all(k in _css for k in ('.vb-track', '.vb-fill', '.vb-now', '.vb-big', '.md-when')))
    ok('A6 state-tag 한 줄 — styles.css nowrap · layout-mobile 덮어쓰기 제거',
       'white-space: nowrap;' in _css.split('.state-tag {')[1].split('}')[0]
       and 'max-width: 44%' not in _cssm
       and 'white-space: nowrap' in _cssm.split('.top3-why {')[1].split('}')[0])
    ok('A7 index.html — 설명서 「밤 사이 보이는 시간」 · 추천 패널 안내',
       '밤 사이 보이는 시간' in _html and '막대는 오늘 밤 고도 20° 이상 시간' in _html)
    ok('A7b 전환 모션 — translateY(10px) · 220ms · reduced-motion 존중',
       'animation: viewIn .22s cubic-bezier(.22, 1, .36, 1)' in _css
       and 'translateY(10px)' in _css and 'prefers-reduced-motion: reduce' in _css
       and 'main > section[data-view].is-active { animation: none; }' in _css)
    ok('A8 README — %s 기록' % VER_RD, VER_RD in _rd and '밤 사이 보이는 시간' in _rd)
    for name in PAGES:
        txt = (ROOT / name).read_text(encoding='utf-8')
        ok('A9 %s — %s' % (name, VER), VER in txt)

    with sync_playwright() as pw:
        br = pw.chromium.launch()

        # --------------------------------------------------------- B · 천문 계산
        ctx, pg, errs = open_ctx(br, 'mobile', 'today')
        calc = pg.evaluate("""() => {
          const A = window.Astro, lat = 37.5665, lon = 126.978;
          const n = A.scanDay(lat, lon, '2026-12-09');
          function brute(raH, dec, minAlt) {
            let a = null, b = null, cur = null, peak = -99;
            const step = 1 / 1440;
            for (let jd = n.sunset; jd <= n.sunrise; jd += step) {
              const h = A.equatorialToHorizontal(raH, dec, lat, lon, jd).alt;
              if (h > peak) peak = h;
              if (h >= minAlt) { if (cur == null) cur = jd; }
              else if (cur != null) { const bb = jd - step; if (a == null || bb - cur > b - a) { a = cur; b = bb; } cur = null; }
            }
            if (cur != null) { const bb = n.sunrise; if (a == null || bb - cur > b - a) { a = cur; b = bb; } }
            return [a, b, peak];
          }
          const out = { sunset: n.sunset, sunrise: n.sunrise, cases: {} };
          [['M45', 3.79, 24.1], ['M42', 5.59, -5.4], ['Vega', 18.62, 38.78],
           ['polaris', 2.53, 89.26], ['south', 12, -80]].forEach(([k, ra, dec]) => {
            const s = A.nightSpan(null, ra, dec, lat, lon, n.sunset, n.sunrise, 20);
            const [ba, bb, pk] = brute(ra, dec, 20);
            out.cases[k] = { s: s, ba: ba, bb: bb, peak: pk };
          });
          // 행성 경로 — 그 시각 실제 위치(altitudeOf) 로 세는지 1분 훑기와 비교
          const startM = A.nightSpan('jupiter', 0, 0, lat, lon, n.sunset, n.sunrise, 20);
          let ba = null, bb = null, cur = null;
          for (let jd = n.sunset; jd <= n.sunrise; jd += 1 / 1440) {
            const h = A.altitudeOf('jupiter', jd, lat, lon);
            if (h >= 20) { if (cur == null) cur = jd; }
            else if (cur != null) { const x = jd - 1 / 1440; if (ba == null || x - cur > bb - ba) { ba = cur; bb = x; } cur = null; }
          }
          if (cur != null) { if (ba == null || n.sunrise - cur > bb - ba) { ba = cur; bb = n.sunrise; } }
          out.jupiter = { startJd: startM.startJd, endJd: startM.endJd, ba: ba, bb: bb };
          return out;
        }""")
        ok('B1 콘솔 오류 0 (오늘 밤 화면)', not errs, errs[:3])
        for key, label in (('M45', '플레이아데스'), ('M42', '오리온 대성운'), ('Vega', '베가')):
            c = calc['cases'][key]
            s = c['s']
            diff_a = abs(s['startJd'] - c['ba']) * 1440 if (s['startJd'] and c['ba']) else 99
            diff_b = abs(s['endJd'] - c['bb']) * 1440 if (s['endJd'] and c['bb']) else 99
            ok('B2 %s — 5분 표본 구간이 1분 훑기와 6분 이내 (%s · %s)' % (label, key, key),
               diff_a <= 6 and diff_b <= 6 and abs(s['peakAlt'] - c['peak']) < 0.6,
               {'startMin': round(diff_a, 1), 'endMin': round(diff_b, 1),
                'peak': round(s['peakAlt'], 1), 'brute': round(c['peak'], 1)})
        pol = calc['cases']['polaris']['s']
        ok('B3 북극성 — 밤새 20° 위(covered ≥ 0.96)', pol['covered'] >= 0.96, round(pol['covered'], 3))
        sth = calc['cases']['south']['s']
        ok('B4 남쪽 −80° 별 — 이 위도에서 한 번도 안 뜸(startJd null)', sth['startJd'] is None)
        jp = calc['jupiter']
        ok('B5 행성 — 그 시각 실제 위치(altitudeOf)로 세고 1분 훑기와 6분 이내',
           jp['startJd'] is not None and
           abs(jp['startJd'] - jp['ba']) * 1440 <= 6 and abs(jp['endJd'] - jp['bb']) * 1440 <= 6,
           {'startMin': round(abs(jp['startJd'] - jp['ba']) * 1440, 1),
            'endMin': round(abs(jp['endJd'] - jp['bb']) * 1440, 1)})
        ctx.close()

        # --------------------------------------------------------- C · 다중 뷰포트
        for tag, w, h, mob, ua in [('ph360', 360, 800, True, UA_IPHONE),
                                   ('ph390', 390, 844, True, UA_IPHONE),
                                   ('tab768', 768, 1024, True, UA_IPAD),
                                   ('tab1024', 1024, 768, True, UA_IPAD),
                                   ('desk1280', 1280, 800, False, None)]:
            page = 'mobile' if mob else 'desktop'
            ctx, pg, errs = open_ctx(br, page, 'today', w, h, mob, ua=ua)
            info = pg.evaluate("""() => ({
              ovf: Math.max(0, document.documentElement.scrollWidth - innerWidth),
              top3: document.querySelectorAll('#heroTop3 .top3-item').length,
              top3band: document.querySelectorAll('#heroTop3 .top3-band .vb').length,
              cards: document.querySelectorAll('#tonightTargets .target-item').length,
              cardband: document.querySelectorAll('#tonightTargets .t-when .vb').length,
              tagsH: [...document.querySelectorAll('#tonightTargets .state-tag, #tonightTargets .flag')]
                       .map(e => +e.getBoundingClientRect().height.toFixed(1))
                       .filter(x => x > 30).length,
              tagsBox: [...document.querySelectorAll('#tonightTargets .state-tag')]
                       .map(e => Math.round(e.getBoundingClientRect().width)).filter(x => x > 130).length,
              ver: (document.getElementById('appVer') || {}).textContent || ''
            })""")
            ok('C1 %s — TOP3 3개·띠 3개 · 카드 %d개·띠 %d개 · 넘침 %d' %
               (tag, info['cards'], info['cardband'], info['ovf']),
               info['top3'] == 3 and info['top3band'] == 3 and info['cards'] >= 8
               and info['cardband'] == info['cards'] and info['ovf'] == 0, info)
            ok('C2 %s — 배지가 두 줄로 쪼개지지 않음(state-tag·flag)' % tag,
               info['tagsH'] == 0 and info['tagsBox'] == 0, info)
            ok('C3 %s — %s · 콘솔 오류 0' % (tag, info['ver']), VER in info['ver'] and not errs, errs[:2])
            if tag in ('ph390', 'desk1280'):
                pg.evaluate("document.querySelector('#heroTop3').scrollIntoView({block:'center'})")
                pg.wait_for_timeout(350)
                pg.screenshot(path=str(SHOT / ('%s-top3.png' % tag)))
                pg.evaluate("document.querySelector('#tonightTargets').scrollIntoView({block:'start'})")
                pg.wait_for_timeout(350)
                pg.screenshot(path=str(SHOT / ('%s-targets.png' % tag)))
            ctx.close()

        # --------------------------------------------------------- D · 상세 창
        ctx, pg, errs = open_ctx(br, 'mobile', 'today', 390, 844, True)
        pg.evaluate("""() => { const it = [...document.querySelectorAll('#tonightTargets .target-item')]
            .find(e => e.textContent.includes('플레이아데스')); if (it) it.click(); }""")
        pg.wait_for_timeout(1000)
        det = pg.evaluate("""() => {
          const box = document.querySelector('#modalBody .md-when');
          if (!box) return null;
          const vb = box.querySelector('.vb');
          const stats = (document.querySelector('#modalBody .md-stats') || {}).innerText || '';
          const ra = stats.match(/적경\\s*(\\d{2})h\\s*(\\d{2})m/);
          const dec = stats.match(/적위\\s*([+\\-−])?(\\d{1,2})°\\s*(\\d{1,2})′/);
          const txt = (vb.querySelector('.vb-txt') || {}).textContent || '';
          const ends = [...box.querySelectorAll('.vb-ends span')].map(e => e.textContent);
          const head = (box.querySelector('.vb-head') || {}).textContent || '';
          const out = { txt: txt, ends: ends, head: head, aria: vb.getAttribute('aria-label'),
                        ra: ra && [Number(ra[1]), Number(ra[2])], dec: dec && [dec[1], Number(dec[2]), Number(dec[3])],
                        now: !!box.querySelector('.vb-now'),
                        boxW: Math.round(box.getBoundingClientRect().width),
                        trackW: Math.round(vb.querySelector('.vb-track').getBoundingClientRect().width) };
          // 띠 시작·끝의 실제 고도 — 20° 경계 확인(1분 훑기)
          if (ra && dec && txt.match(/^\\d{2}:\\d{2}–\\d{2}:\\d{2}$/)) {
            const A = window.Astro, lat = 37.5665, lon = 126.978;
            const n = A.scanDay(lat, lon, '2026-12-09');
            const raH = Number(ra[1]) + Number(ra[2]) / 60;
            const sign = (dec[1] === '-' || dec[1] === '−') ? -1 : 1;
            const decD = sign * (Number(dec[2]) + Number(dec[3]) / 60);
            const [a, b] = txt.split('–');
            const toJd = (s) => {
              const [hh, mm] = s.split(':').map(Number);
              let jd = A.jdFromDate(A.localToDate('2026-12-09', String(hh).padStart(2, '0') + ':' + String(mm).padStart(2, '0')));
              if (jd < n.sunset - 0.01) jd += 1;   // 자정 넘긴 시각
              return jd;
            };
            const ja = toJd(a), jb = toJd(b);
            out.edge = {
              before: A.equatorialToHorizontal(raH, decD, lat, lon, ja - 8 / 1440).alt,
              atStart: A.equatorialToHorizontal(raH, decD, lat, lon, ja + 2 / 1440).alt,
              atEnd: A.equatorialToHorizontal(raH, decD, lat, lon, jb - 2 / 1440).alt,
              after: A.equatorialToHorizontal(raH, decD, lat, lon, jb + 8 / 1440).alt
            };
          }
          return out;
        }""")
        ok('D1 상세 창 — 「오늘 밤 보이는 시간」 띠가 열린다', det is not None and '오늘 밤 보이는 시간' in det['head'],
           det and det['head'])
        ok('D2 상세 창 — 띠 글자 형식 HH:MM–HH:MM · 일몰/일출 끝표시',
           det and TIME_RE.match(det['txt']) and len(det['ends']) == 2
           and det['ends'][0].startswith('일몰') and det['ends'][1].startswith('일출'),
           det and {'txt': det['txt'], 'ends': det['ends']})
        ok('D3 상세 창 — 띠가 상자 폭을 채움(좁은 막대 아님)',
           det and det['trackW'] >= det['boxW'] - 40, det and [det['trackW'], det['boxW']])
        if det and det.get('edge'):
            e = det['edge']
            ok('D4 띠 시작·끝이 실제 고도 20° 경계 (앞 %s° · 시작 %s° · 끝 %s° · 뒤 %s°)' % (
                round(e['before'], 1), round(e['atStart'], 1), round(e['atEnd'], 1), round(e['after'], 1)),
               e['before'] < 20 and 19.8 <= e['atStart'] <= 21.5
               and 19.8 <= e['atEnd'] <= 21.5 and e['after'] < 20, e)
        pg.screenshot(path=str(SHOT / 'ph390-detail.png'))
        ok('D5 상세 창 — 콘솔 오류 0', not errs, errs[:2])
        ctx.close()

        # --------------------------------------------------------- E · 공유 문구
        ctx, pg, errs = open_ctx(br, 'mobile', 'today', 390, 844, True, clip=True)
        pg.evaluate("""() => { const b = document.getElementById('btnShareTop'); if (b) b.click(); }""")
        pg.wait_for_timeout(900)
        copied = pg.evaluate("() => (window.__copied || (window.navigator.clipboard && '')) + ''")
        line = next((l for l in copied.split('\n') if l.startswith('⭐ 추천')), '')
        ok('E1 공유 문구 — 추천 줄에 밤 사이 보이는 시간', bool(line) and ('보임' in line) and ('–' in line or '지평선' in line), line[:160])
        ctx.close()

        # --------------------------------------------------------- F · 낮은 고도
        ctx, pg, errs = open_ctx(br, 'mobile', 'today', 390, 844, True)
        pg.click('#btnCustom')
        pg.fill('#latInput', '-50')
        pg.fill('#lonInput', '126.978')
        pg.click('#btnApplyCoords')
        pg.wait_for_timeout(2200)
        low = pg.evaluate("""() => ({
          coord: (document.getElementById('coordNote') || {}).textContent || '',
          low: [...document.querySelectorAll('#tonightTargets .t-when .vb')].filter(e => e.classList.contains('is-low'))
                .map(e => [e.querySelector('.vb-txt').textContent, e.getAttribute('aria-label')]),
          none: [...document.querySelectorAll('#tonightTargets .t-when .vb')].filter(e => e.classList.contains('is-none')).length,
          ovf: Math.max(0, document.documentElement.scrollWidth - innerWidth)
        })""")
        ok('F1 위도 −50 — 「지평선 위 …」 옅은 띠가 나온다',
           len(low['low']) >= 1 and low['low'][0][0].startswith('지평선 위 ') and '지평선 위' in low['low'][0][1],
           low['low'][:2])
        ok('F2 위도 −50 — 넘침 0 · 콘솔 오류 0', low['ovf'] == 0 and not errs, {'ovf': low['ovf'], 'errs': errs[:2]})
        pg.evaluate("document.querySelector('#tonightTargets').scrollIntoView({block:'start'})")
        pg.wait_for_timeout(350)
        pg.screenshot(path=str(SHOT / 'ph390-low-lat.png'))
        ctx.close()

        # --------------------------------------------------------- G · 화면 전환 모션
        ctx, pg, errs = open_ctx(br, 'mobile', 'today', 390, 844, True)
        pg.evaluate("() => window.__views.go('catalog')")
        pg.wait_for_timeout(50)
        mo = pg.evaluate("""() => {
          const s = document.querySelector('main > section[data-view=\"catalog\"]');
          const c = getComputedStyle(s);
          return { name: c.animationName, dur: c.animationDuration, fn: c.animationTimingFunction,
                   ovf: Math.max(0, document.documentElement.scrollWidth - innerWidth),
                   active: s.classList.contains('is-active') };
        }""")
        ok('G1 화면 전환 — viewIn 슬라이드(0.22s · cubic-bezier) 적용',
           mo['name'] == 'viewIn' and mo['dur'] == '0.22s' and 'cubic-bezier' in mo['fn']
           and mo['active'] and mo['ovf'] == 0, mo)
        pg.wait_for_timeout(400)
        ok('G2 전환 뒤 — 넘침 0 · 콘솔 오류 0',
           pg.evaluate("() => document.documentElement.scrollWidth - innerWidth") == 0 and not errs, errs[:2])
        ctx.close()
        ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                             user_agent=UA_IPHONE, reduced_motion='reduce', service_workers='block')
        ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); } catch (e) {}")
        pg = ctx.new_page()
        V.mocks(pg, {'visits': [], 'writes': []})
        pg.goto(BASE + '/mobile.html#today', wait_until='load')
        pg.wait_for_timeout(2000)
        pg.evaluate("() => window.__views.go('sites')")
        pg.wait_for_timeout(80)
        rm = pg.evaluate("""() => {
          const s = document.querySelector('main > section[data-view=\"sites\"]');
          const c = getComputedStyle(s);
          return { name: c.animationName, dur: c.animationDuration };
        }""")
        ok('G3 prefers-reduced-motion — 전환 모션 끔(animation none)', rm['name'] == 'none', rm)
        ctx.close()

        br.close()

    # --------------------------------------------------------- 서버 판 확인
    if BASE.startswith('http'):
        for host in ('https://parallax-kr.vercel.app', 'https://lucasorange0302.github.io/parallax'):
            try:
                body = urllib.request.urlopen(host + '/mobile.html', timeout=25).read().decode('utf-8', 'ignore')
                code = 200
            except Exception as exc:  # noqa: BLE001
                body, code = '', str(exc)
            ok('H %s — HTTP 200 · %s' % (host, VER), code == 200 and VER in body, code)
            try:
                sw = urllib.request.urlopen(host + '/sw.js', timeout=25).read().decode('utf-8', 'ignore')
                got = re.search(r"var VERSION = '([^']+)'", sw).group(1)
            except Exception:  # noqa: BLE001
                got = ''
            ok('H %s — sw %s' % (host, _swv), got == _swv, got)


if __name__ == '__main__':
    run()
    print('\n=== %d/%d PASS ===' % (sum(1 for r in T.RES if r['ok']), len(T.RES)))
    fails = [r for r in T.RES if not r['ok']]
    if fails:
        print('FAIL:')
        for f in fails:
            print(' -', f['name'], '::', json.dumps(f['detail'], ensure_ascii=False)[:300])
    sys.exit(0 if not fails else 1)
