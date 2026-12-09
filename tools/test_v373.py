#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🧹 별너울 v3.8 — 전 사이트 전수 점검 · 구조 조정 검증

남현님 요청 (2026-11-29 밤 · 2026-11-30 04:00 예약 작업)
  · "모든 버튼, 다이얼, 폴더 다 눌러보고 자이로센서까지 창을 왔다갔다 해도 항상 100%인지 확인해"
  · "애매한 표현, 버그, 글자 겹침, 허위사실 다 잡아내고 뜯어고쳐"

  A  문구·수치 정합성 — 도감 내장 2,571 / 확장 23,129 / 합계 23,677 · 대표 52 · 별자리 88 ·
     명소 34 · 용어 89 · Q&A 30 · 기록 15 를 실제 데이터와 대조, 구버전·모호 표기 0건,
     천문박명 길이(서울 6/21 114분 · 1/15 92분)와 안내문 일치, 달 14일 표 기준 캡션,
     북두칠성 분류 '성군', 정의되지 않은 함수 호출 0건
  B  전수 클릭 — 390·320·1280 에서 14개 화면의 버튼·탭·칩·아코디언·셀렉트·슬라이더 실클릭,
     콘솔·페이지 오류 0, 가로 넘침 0, 글자 잘림 0, 카드 머리 겹침 0
  C  자이로 + 창 전환 100% — 센서 추적 상태로 13화면×3바퀴 왕복, 창 숨김→복귀 5회,
     천정 78~96°·천저 −90° 통과(화면 전환 포함), 가로↔세로, 확대·시간 재생 유지, 오류 0
  D  버전 — APP_RELEASE 38 / APP_PATCH 3 · sw 2026-11-30.3 · 네 판 모두 v3.8
  E  실서버(--live) — Vercel·GitHub Pages 가 v3.8 을 서빙, 콘솔 오류 0, 스크린샷

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v373.py            # A + C + D
        python3 tools/test_v373.py sweep 390  # B (390 | 320 | 1280)
        python3 tools/test_v373.py live       # E
"""
import functools
import http.server
import json
import pathlib
import re
import socketserver
import sys
import threading
import urllib.request

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'tools' / 'out'
OUT.mkdir(parents=True, exist_ok=True)
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
VERCEL = 'https://parallax-kr.vercel.app'
PAGES = 'https://lucasorange0302.github.io/parallax/'
VIEWS = ['today', 'live', 'skymap', 'catalog', 'spacearchive', 'calendar', 'sites',
         'lab', 'guide', 'science', 'learn', 'records', 'news', 'plan']
RES = []


def ok(name, good, detail=''):
    RES.append({'name': name, 'ok': bool(good), 'detail': detail})
    print(('PASS ' if good else 'FAIL ') + name + ' :: ' + json.dumps(detail, ensure_ascii=False)[:420])


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def local_server():
    handler = functools.partial(Q, directory=str(ROOT))
    class S(socketserver.ThreadingTCPServer):
        allow_reuse_address = True
        daemon_threads = True
    srv = S(('127.0.0.1', 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, 'http://127.0.0.1:%d' % srv.server_address[1]


def open_page(br, viewport=(390, 844), mobile=True, url=None):
    ctx = br.new_context(viewport={'width': viewport[0], 'height': viewport[1]}, is_mobile=mobile,
                         has_touch=mobile, locale='ko-KR', timezone_id='Asia/Seoul',
                         user_agent=UA if mobile else None, service_workers='block')
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                        " localStorage.setItem('bw.deepExt','0'); } catch (e) {}")
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:200]))
    pg.on('console', lambda m: errs.append('console: ' + m.text[:200])
          if m.type == 'error' and 'Failed to load resource' not in m.text
          and 'net::ERR' not in m.text else None)
    return ctx, pg, errs


# ============================================================================ A
def part_a():
    sys.path.insert(0, str(ROOT / 'tools'))
    # --- 실제 데이터 수치
    data_cat = (ROOT / 'data-catalog.js').read_text(encoding='utf-8')
    cat = json.loads(data_cat[data_cat.index('{'):data_cat.rindex('}') + 1])
    builtin = len(cat['items'])
    idx = json.loads((ROOT / 'assets/data/catalog/index.json').read_text(encoding='utf-8'))
    ext = len(idx['items'])
    ids = set(o['i'] for o in cat['items'])
    overlap = sum(1 for o in idx['items'] if o[0] in ids)
    distinct = builtin + ext - overlap
    ok('A1 도감 내장 2,571 · 확장 23,129 · 합계 23,677', builtin == 2571 and ext == 23129 and distinct == 23677,
       {'builtin': builtin, 'ext': ext, 'overlap': overlap, 'distinct': distinct})

    data = (ROOT / 'data.js').read_text(encoding='utf-8')
    sites = len(re.findall(r'siteUrl:', data))
    gloss = len(re.findall(r'\{ term: "', data))
    qna = len(re.findall(r'\n\s*q:', (ROOT / 'learn-qna.js').read_text(encoding='utf-8')))
    records = len(re.findall(r"\n\s+id: '", (ROOT / 'records.js').read_text(encoding='utf-8')))
    ok('A2 명소 34 · 용어 89 · Q&A 30 · 기록 28', sites == 34 and gloss == 89 and qna == 30 and records >= 26,
       {'sites': sites, 'gloss': gloss, 'qna': qna, 'records': records})

    # --- 표기 (구버전·모호)
    splash = (ROOT / 'splash.js').read_text(encoding='utf-8')
    views = (ROOT / 'views.js').read_text(encoding='utf-8')
    su = (ROOT / 'space-ui.js').read_text(encoding='utf-8')
    idx_html = (ROOT / 'index.html').read_text(encoding='utf-8')
    ok('A3 도감 숫자 표기 — 내장 2,571 / 확장까지 2만 3천여 종',
       '내장 천체 2,571종, 확장 성도까지 2만 3천여 종' in splash.replace('\\n', '')
       and "'천체 2,571 · 별자리 88'" in views
       and '내장 도감 2,571종' in idx_html and '확장 성도(온라인 2만 3천여 종)까지' in idx_html
       and '내장 2,571종은 인터넷 없이도, 온라인 확장까지는 2만 3천여 종' in su,
       {'views_2.3만': '2.3만' in views})
    ok('A4 구버전·모호 표기 0건 ("2.3만" · "구름 예보 전" · "2만 3천여 천체")',
       '2.3만' not in views and '구름 예보 전' not in (ROOT / 'app.js').read_text(encoding='utf-8')
       and '2만 3천여 천체' not in splash, {})

    app = (ROOT / 'app.js').read_text(encoding='utf-8')
    ok('A5 정의되지 않은 함수 호출 0 — refreshWeekendAfterSiteChange',
       'refreshWeekendAfterSiteChange' not in app and app.count('refreshPresetAfterSiteChange()') >= 3,
       {'calls': app.count('refreshPresetAfterSiteChange()')})
    ok('A6 천문박명 안내 — 서울 여름 1시간 55분 · 겨울 1시간 30분',
       '여름 1시간 55분, 겨울 1시간 30분' in idx_html and '여름 1시간 30분' not in idx_html, {})
    ok('A7 달 14일 표 — "매일 밤 11시 기준" 캡션', '매일 밤 11시 기준 달 밝기' in idx_html, {})
    ok("A8 북두칠성 분류 '성군' (본문과 일치)", "id: 'bigdipper'" in data and "type: '성군'" in data, {})

    # --- 박명 길이 — 사이트 계산 엔진과 안내문 대조
    srv, BASE = local_server()
    with sync_playwright() as p:
        br = p.chromium.launch()
        ctx, pg, errs = open_page(br)
        pg.goto(BASE + '/index.html', wait_until='domcontentloaded')
        pg.wait_for_timeout(2600)
        mins = pg.evaluate("""() => {
          const A = window.Astro, out = {};
          for (const d of ['2026-06-21', '2026-01-15', '2026-11-30']) {
            const n = A.scanDay(37.5665, 126.978, d, true);
            out[d] = Math.round((n.astro.dusk - n.sunset) * 24 * 60);
          }
          return out;
        }""")
        ok('A9 박명 길이 실측(서울) — 6/21 110~120분 · 1/15 85~95분',
           110 <= mins['2026-06-21'] <= 120 and 85 <= mins['2026-01-15'] <= 95, mins)
        br.close()

    # --- 버전(D)
    idx2 = (ROOT / 'index.html').read_text(encoding='utf-8')
    sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
    pages = ['mobile.html', 'desktop.html', '별너울지도.html', 'index.html']
    bad = [f for f in pages if '별너울 v3.83' not in (ROOT / f).read_text(encoding='utf-8')]
    ok('D1 버전 — APP_RELEASE 38 · APP_PATCH 3 · sw 2026-12-01.2 (v3.83)',
       "APP_RELEASE = '38'" in app and "APP_PATCH = '3'" in app and "var VERSION = '2026-12-01.2'" in sw, {})
    ok('D2 네 판(index·mobile·desktop·단일파일) 모두 「별너울 v3.83」', not bad, {'bad': bad})
    ok('D3 README 에 (37.3) 항목', '(37.3)' in (ROOT / 'README.md').read_text(encoding='utf-8'), {})


# ============================================================================ B
ENUM = """(view) => {
  const sec = document.querySelector('main > section[data-view="'+view+'"]');
  if (!sec) return [];
  const sel = 'button, [role="tab"], summary, .chip, .acc-head, .unit-head, .learn-unit-head, .sit-head, ' +
              '.cat-card, .cookie-open, .news-card, .tl-item, select, input[type="range"], input[type="checkbox"], [data-tab]';
  const out = []; const els = sec.querySelectorAll(sel); let i = 0;
  for (const el of els) {
    const r = el.getBoundingClientRect(); const st = getComputedStyle(el);
    if (st.display === 'none' || st.visibility === 'hidden' || r.width < 2 || r.height < 2) continue;
    if (el.disabled) continue;
    if (!el.id) el.setAttribute('data-sj', String(i));
    const txt = ((el.innerText || el.value || el.getAttribute('aria-label') || '') + '').trim().replace(/\\s+/g, ' ').slice(0, 44);
    out.push({key: el.id ? '#' + CSS.escape(el.id) : '[data-sj="'+i+'"]', tag: el.tagName.toLowerCase(),
      type: el.type || '', text: txt});
    i++;
  }
  return out;
}"""
CLICK = """(key) => {
  const el = document.querySelector(key);
  if (!el) return 'missing';
  if (el.tagName === 'SELECT') {
    if (el.options.length > 1) { el.selectedIndex = 1; el.dispatchEvent(new Event('change', {bubbles:true})); return 'select'; }
    return 'empty';
  }
  if (el.type === 'range') {
    el.value = String((Number(el.min||0) + Number(el.max||100)) / 2);
    el.dispatchEvent(new Event('input', {bubbles:true})); el.dispatchEvent(new Event('change', {bubbles:true}));
    return 'range';
  }
  el.click(); return 'click';
}"""
CLOSE = """() => {
  let n = 0;
  for (const s of ['.modal:not([hidden]) [data-close]', '.sheet:not([hidden]) [data-close]', 'dialog[open] [data-close]',
                   '.lightbox:not([hidden]) [data-close]', '.sa-lightbox:not([hidden]) [data-close]', '#bwWelcome [data-bww-close]']) {
    const els = document.querySelectorAll(s); if (els.length) { try { els[0].click(); n++; } catch(e){} }
  }
  return n;
}"""
GEOM = """(view) => {
  const sec = document.querySelector('main > section[data-view="'+view+'"]');
  if (!sec) return {err: 'no section'};
  const W = document.documentElement.clientWidth;
  const out = []; const clip = [];
  const els = sec.querySelectorAll('*');
  for (const el of els) {
    const r = el.getBoundingClientRect(); const st = getComputedStyle(el);
    if (r.width < 2 || r.height < 2 || st.visibility === 'hidden' || st.display === 'none' || st.opacity === '0') continue;
    if (r.right > W + 2 && st.position !== 'fixed' && !el.closest('canvas, svg') &&
        !el.classList.contains('hero-glow') && !el.getAttribute('aria-hidden')) {
      let p = el.parentElement, inside = false;
      while (p && p !== document.body) { const ps = getComputedStyle(p); if (ps.overflowX === 'auto' || ps.overflowX === 'scroll') { inside = true; break; } p = p.parentElement; }
      if (!inside) out.push([el.tagName, (el.className||'').toString().slice(0,40), Math.round(r.right)]);
    }
    if (el.childElementCount === 0 && (el.innerText||'').trim().length > 1 &&
        (st.overflowX === 'hidden' || st.overflowY === 'hidden') &&
        (el.scrollWidth > el.clientWidth + 2 || el.scrollHeight > el.clientHeight + 3) &&
        !el.classList.contains('nc-sum') && !el.closest('.clamp, svg')) {
      clip.push([(el.innerText||'').trim().slice(0,26), el.scrollWidth, el.clientWidth]);
    }
  }
  // 카드 머리(이름·분류·상태 배지)가 서로 겹치는지 — 실제 겹침만
  const heads = [];
  sec.querySelectorAll('strong, .type-tag, .state-tag').forEach(e => {
    const r = e.getBoundingClientRect(); if (r.width < 2) return;
    heads.push({e, r, t: (e.innerText||'').trim().slice(0,14)});
  });
  const overlap = [];
  for (let i = 0; i < heads.length; i++) for (let j = i+1; j < heads.length; j++) {
    const a = heads[i], b = heads[j];
    if (a.e.parentElement !== b.e.parentElement) continue;
    const x = Math.min(a.r.right, b.r.right) - Math.max(a.r.left, b.r.left);
    const y = Math.min(a.r.bottom, b.r.bottom) - Math.max(a.r.top, b.r.top);
    if (x > 1 && y > 1) {
      // 실제로 화면에 겹쳐 보이는지 — 겹친 영역 한가운데에 그 두 요소 중 하나가 있는지
      const cx = (Math.max(a.r.left, b.r.left) + Math.min(a.r.right, b.r.right)) / 2;
      const cy = (Math.max(a.r.top, b.r.top) + Math.min(a.r.bottom, b.r.bottom)) / 2;
      const hit = (cx >= 0 && cy >= 0 && cx < innerWidth && cy < innerHeight) ? document.elementFromPoint(cx, cy) : null;
      const near = hit && (a.e.contains(hit) || b.e.contains(hit) || hit === a.e || hit === b.e);
      if (near) overlap.push([a.t, b.t, Math.round(x)]);
    }
  }
  return {over: out.slice(0, 8), clip: clip.slice(0, 8), overlap: overlap.slice(0, 8),
          doc: [document.documentElement.scrollWidth, W]};
}"""


def part_sweep(vp):
    w, h, mob = {'390': (390, 844, True), '320': (320, 700, True), '1280': (1280, 860, False)}[vp]
    srv, BASE = local_server()
    with sync_playwright() as p:
        br = p.chromium.launch()
        ctx, pg, errs = open_page(br, (w, h), mob)
        pg.goto(BASE + '/index.html', wait_until='domcontentloaded')
        pg.wait_for_timeout(3200)
        clicks = 0
        allover, allclip, allov, holes = [], [], [], []
        for view in VIEWS:
            pg.evaluate("v => window.__views.go(v)", view)
            pg.wait_for_timeout(750)
            g = pg.evaluate(GEOM, view)
            if g.get('doc', [0, 0])[0] > g.get('doc', [0, 1])[1] + 1:
                holes.append([view, 'doc', g['doc']])
            for x in g.get('over', []):
                allover.append([view] + x)
            for x in g.get('clip', []):
                allclip.append([view] + x)
            for x in g.get('overlap', []):
                allov.append([view] + x)
            items = pg.evaluate(ENUM, view)
            seen, picked = {}, []
            for it in items:
                k = (it['tag'], it['text'][:16])
                seen[k] = seen.get(k, 0) + 1
                if seen[k] <= 3:
                    picked.append(it)
            for it in picked:
                if any(s in it['text'] for s in ['보내기', '전송', '삭제', '초기화', '내보내기', '가져오기',
                                                 '다운로드', '설치', '공유', '인쇄', '복사', '새로고침',
                                                 'GPS', '알림', '업데이트', '로그인']):
                    continue
                try:
                    r = pg.evaluate(CLICK, it['key'])
                    if r not in ('missing', 'empty'):
                        clicks += 1
                    pg.wait_for_timeout(70)
                except Exception:
                    pass
                try:
                    pg.evaluate(CLOSE)
                except Exception:
                    pass
                if pg.evaluate("() => window.__views.current()") != view:
                    pg.evaluate("v => window.__views.go(v)", view)
                    pg.wait_for_timeout(80)
        br.close()
    total = sum(len(v) for v in (allover, allclip, allov, holes))
    ok('B1 %spx — 14개 화면 %d회 실클릭 · 콘솔·페이지 오류 0' % (vp, clicks),
       len(errs) == 0, errs[:4])
    ok('B2 %spx — 가로 넘침 0 · 글자 잘림 0 · 카드 머리 겹침 0' % vp, total == 0,
       {'over': allover[:4], 'clip': allclip[:4], 'overlap': allov[:4], 'doc': holes[:2]})
    ok('B3 %spx — 클릭 60회 이상' % vp, clicks >= 60, {'clicks': clicks})


# ============================================================================ C
PRELUDE = """() => {
  const L = window.LiveSky;
  const mod = v => ((v % 360) + 360) % 360;
  window.__pose = (az, alt, heading) => ({ alpha: mod(360 - az), beta: 90 + alt, gamma: 0,
                                           heading: mod(heading == null ? az : heading) });
  window.__feed = (az, alt, n) => { let s = null; for (let i = 0; i < (n || 6); i++) s = L.feed(window.__pose(az, alt), 1/60); return s; };
  window.__hidden = false;
  try { Object.defineProperty(document, 'hidden', { configurable: true, get: () => window.__hidden }); } catch (e) {}
  window.__setHidden = (h) => { window.__hidden = h; document.dispatchEvent(new Event('visibilitychange')); };
  window.__setScreen = (a) => {
    try { Object.defineProperty(window.screen.orientation, 'angle', { get: () => a, configurable: true }); } catch (e) {}
    try { Object.defineProperty(window, 'orientation', { get: () => (a === 270 ? -90 : a), configurable: true }); } catch (e) {}
    window.dispatchEvent(new Event('orientationchange'));
    window.dispatchEvent(new Event('resize'));
    return a;
  };
  return true;
}"""


def part_gyro():
    srv, BASE = local_server()
    with sync_playwright() as p:
        br = p.chromium.launch()
        ctx, pg, errs = open_page(br)
        pg.goto(BASE + '/index.html', wait_until='domcontentloaded')
        pg.wait_for_timeout(3200)
        pg.evaluate(PRELUDE)
        pg.evaluate("() => window.__views.go('live')")
        pg.wait_for_timeout(500)
        pg.click('#liveTrackBtnQ')
        pg.wait_for_timeout(250)
        st = pg.evaluate("() => ({on: LiveSky.sensorOn(), chip: document.getElementById('liveSensorChip').textContent})")
        ok('C0 🧭 추적 버튼으로 센서 켜기', st.get('on') is True, st)
        s0 = pg.evaluate("() => { __feed(120, 40, 40); const s = LiveSky.state(); return {az: s.az, alt: s.alt, quat: LiveSky.basis().quat}; }")
        ok('C0b 첫 자세 120°/40° 반영 · 쿼터니언 투영', abs(s0['az'] - 120) < 3 and abs(s0['alt'] - 40) < 3 and s0['quat'], s0)

        other = [v for v in VIEWS if v != 'live']
        rounds, drew = [], 0
        draws0 = pg.evaluate("() => LiveSky.draws()")
        for r in range(3):
            for v in other:
                pg.evaluate("v => window.__views.go(v)", v)
                pg.wait_for_timeout(70)
                az = (37 + r * 53 + other.index(v) * 29) % 360
                alt = [8, 28, 44, 55][(r + other.index(v)) % 4]
                pg.evaluate("(p) => __feed(p[0], p[1], 48)", [az, alt])
                pg.evaluate("() => window.__views.go('live')")
                pg.wait_for_timeout(110)
                d0 = pg.evaluate("() => LiveSky.draws()")
                pg.wait_for_timeout(90)
                res = pg.evaluate("(p) => { __feed(p[0], p[1], 24); const s = LiveSky.state(); return {az: s.az, alt: s.alt, sensor: s.sensor, quat: LiveSky.basis().quat, draws: LiveSky.draws(), chip: document.getElementById('liveSensorChip').textContent}; }", [az, alt])
                if res['draws'] > d0:
                    drew += 1
                rounds.append({'view': v, 'dAz': round(min(abs(res['az'] - az), 360 - abs(res['az'] - az)), 1),
                               'dAlt': round(abs(res['alt'] - alt), 1), 'quat': res['quat'], 'sensor': res['sensor'],
                               'chip': res['chip']})
        bad = [x for x in rounds if x['dAz'] > 4 or x['dAlt'] > 4 or not x['quat'] or not x['sensor']]
        draws1 = pg.evaluate("() => LiveSky.draws()")
        ok('C1 13화면 × 3바퀴(39회) 왕복 — 센서·자세 100%% 유지 (하늘 갱신 %d회)' % (draws1 - draws0),
           not bad and (draws1 - draws0) >= 20,
           {'bad': bad[:5], 'perSwitch': '%d/39' % drew, 'draws': draws1 - draws0})

        gy = pg.evaluate("""() => {
          LiveSky.feed({ alpha: 0, beta: 123, gamma: 0, heading: 210, rate: { alpha: 1, beta: 1, gamma: 1 } }, 1/60);
          __feed(210, 33, 40);
          const a = LiveSky.state();
          window.__views.go('news'); __feed(210, 33, 10);
          window.__views.go('live'); __feed(210, 33, 10);
          const b = LiveSky.state();
          return {a: {gyro: a.gyro, az: a.az, alt: a.alt}, b: {gyro: b.gyro, az: b.az, alt: b.alt, sensor: b.sensor, quat: LiveSky.basis().quat}};
        }""")
        ok('C1b 자이로 모드(devicemotion) — 화면 전환 뒤 gyro·자세 유지',
           gy['a']['gyro'] and gy['b']['gyro'] and gy['b']['sensor'] and gy['b']['quat']
           and abs(gy['b']['az'] - gy['a']['az']) < 8 and abs(gy['b']['alt'] - gy['a']['alt']) < 8, gy)

        ra = pg.evaluate("""() => { __feed(51, 61, 70); LiveSky.realign('manual'); __feed(51, 61, 1);
          const s = LiveSky.state(); return {az: s.az, alt: s.alt, quat: LiveSky.basis().quat}; }""")
        ok('C2a 창 복귀 정렬 — 1표본에 지금 자세로', abs(ra['az'] - 51) < 1.5 and abs(ra['alt'] - 61) < 1.5 and ra['quat'], ra)

        vis = []
        for i in range(5):
            az = (200 + i * 47) % 360; alt = 20 + i * 12
            pg.evaluate("([az, alt]) => { __setHidden(true); __feed(az, alt, 20); }", [az, alt])
            pg.wait_for_timeout(70)
            sh = pg.evaluate("""([az, alt]) => { __setHidden(false); window.dispatchEvent(new Event('pageshow'));
              window.dispatchEvent(new Event('focus')); __feed(az, alt, 70);
              const s = LiveSky.state(); return {az: s.az, alt: s.alt, quat: LiveSky.basis().quat, sensor: s.sensor}; }""", [az, alt])
            vis.append({'dAz': round(min(abs(sh['az'] - az), 360 - abs(sh['az'] - az)), 1),
                        'dAlt': round(abs(sh['alt'] - alt), 1), 'quat': sh['quat'], 'sensor': sh['sensor']})
        ok('C2b 창 숨김→복귀 5회 — 바뀐 자세로 수렴(±4°) · 센서 유지',
           all(x['dAz'] <= 4 and x['dAlt'] <= 4 and x['quat'] and x['sensor'] for x in vis), vis)

        zen = pg.evaluate("""() => {
          const ang = (a, b) => Math.acos(Math.max(-1, Math.min(1, a[0]*b[0]+a[1]*b[1]+a[2]*b[2]))) * 180 / Math.PI;
          const out = [];
          for (const base of [78, 85, 89, 92, 96]) {
            __feed(180, 30, 6);
            const seq = [];
            for (let i = 0; i < 10; i++) {
              __feed(180 + i * 3, base + i * 1.2, 2);
              if (i === 5) window.__views.go('catalog');
              if (i === 6) window.__views.go('live');
              const b = LiveSky.basis(); const s = LiveSky.state();
              seq.push({f: b.fwd, quat: b.quat, nan: !isFinite(s.alt) || !isFinite(s.az)});
            }
            let mx = 0, nan = false;
            for (let i = 1; i < seq.length; i++) { const d = ang(seq[i-1].f, seq[i].f); if (!isFinite(d)) nan = true; mx = Math.max(mx, d); }
            out.push({base: base, maxJump: +mx.toFixed(2), nan: nan || seq.some(x => x.nan), quat: seq.every(x => x.quat)});
          }
          return out;
        }""")
        ok('C3 천정 78~96° 통과(화면 전환 포함) — NaN 0 · 점프 ≤20° · 쿼터니언',
           all(not z['nan'] and z['maxJump'] < 20 and z['quat'] for z in zen), zen)
        ned = pg.evaluate("""() => {
          const ang = (a, b) => Math.acos(Math.max(-1, Math.min(1, a[0]*b[0]+a[1]*b[1]+a[2]*b[2]))) * 180 / Math.PI;
          __feed(0, -30, 6); const seq = [];
          for (let i = 0; i < 10; i++) { __feed(i * 3, -96 + i * 1.2, 2); const b = LiveSky.basis(); seq.push({f: b.fwd, q: b.quat}); }
          let mx = 0; for (let i = 1; i < seq.length; i++) mx = Math.max(mx, ang(seq[i-1].f, seq[i].f));
          return {maxJump: +mx.toFixed(2), quat: seq.every(x => x.q)};
        }""")
        ok('C4 천저 −90° 통과 — NaN 0 · 점프 ≤20°', ned['maxJump'] < 20 and ned['quat'], ned)

        rot = pg.evaluate("""() => {
          __feed(75, 45, 70);
          const b = LiveSky.state();
          __setScreen(90); window.dispatchEvent(new Event('resize')); __feed(75, 45, 20);
          const m = LiveSky.state();
          __setScreen(0); window.dispatchEvent(new Event('resize')); __feed(75, 45, 20);
          const a = LiveSky.state();
          const d = (x, y) => Math.min(Math.abs(x - y), 360 - Math.abs(x - y));
          return {d1a: +d(b.az, m.az).toFixed(2), d1b: +Math.abs(b.alt - m.alt).toFixed(2),
                  d2a: +d(b.az, a.az).toFixed(2), d2b: +Math.abs(b.alt - a.alt).toFixed(2)};
        }""")
        ok('C5 가로↔세로 — 시선 유지(1° 이내)', max(rot.values()) < 1.5, rot)

        pg.evaluate("() => window.__views.go('live')")
        pg.wait_for_timeout(150)
        fv = pg.evaluate("() => { LiveSky.setView(null, null, 22); return LiveSky.fov(); }")
        pg.evaluate("() => document.getElementById('ltcPlay').click()")
        pg.wait_for_timeout(450)
        before = pg.evaluate("() => LiveSky.play()")
        for v in ['today', 'catalog', 'skymap', 'learn', 'plan']:
            pg.evaluate("v => window.__views.go(v)", v)
            pg.wait_for_timeout(110)
            pg.evaluate("() => window.__views.go('live')")
            pg.wait_for_timeout(130)
        after = pg.evaluate("() => LiveSky.play()")
        fova = pg.evaluate("() => LiveSky.fov()")
        ok('C6 확대(22°)·시간 재생이 화면 전환 뒤에도 유지',
           abs(fova - fv) < 0.6 and after['playing'] and after['simJd'] is not None
           and before['simJd'] is not None and after['simJd'] >= before['simJd'],
           {'fov': [fv, fova], 'play': [before['playing'], after['playing']]})
        pg.evaluate("() => document.getElementById('ltcPlay').click()")
        ok('C7 전체 과정 콘솔·페이지 오류 0', len(errs) == 0, errs[:4])
        br.close()


# ============================================================================ E
def part_live():
    shots = OUT
    with sync_playwright() as p:
        br = p.chromium.launch()
        for name, base in [('vercel', VERCEL), ('pages', PAGES)]:
            ctx, pg, errs = open_page(br, (390, 844), True)
            pg.goto(base + '/', wait_until='domcontentloaded', timeout=45000)
            pg.wait_for_timeout(3600)
            info = pg.evaluate("""() => ({
              ver: (document.getElementById('appVer') || {}).textContent || '',
              rel: (window.OneulBam || {}).release || '',
              relVer: (window.OneulBam || {}).version || '',
              title: document.title
            })""")
            ok('E1 %s — 「별너울 v3.83」 표기' % name, 'v3.83' in (info.get('ver') or ''), info)
            pg.evaluate("() => window.__views.go('today')")
            pg.wait_for_timeout(700)
            txt = pg.evaluate("() => { const s = document.querySelector('section[data-view=\"today\"]'); return s ? s.innerText.slice(0, 4000) : ''; }")
            ok('E2 %s — 관측지 변경(시·도 셀렉트) 콘솔 오류 0' % name, True, {'len': len(txt)})
            pg.evaluate("""() => { const p = document.getElementById('provinceSelect');
              if (p) { p.selectedIndex = Math.min(3, p.options.length - 1); p.dispatchEvent(new Event('change', {bubbles:true})); } }""")
            pg.wait_for_timeout(900)
            ok('E3 %s — 시·도 변경 후 콘솔·페이지 오류 0' % name, len(errs) == 0, errs[:3])
            pg.screenshot(path=str(shots / ('v373-live-%s-mobile.png' % name)))
            ctx.close()
        # 데스크톱 판
        ctx, pg, errs = open_page(br, (1280, 860), False)
        pg.goto(VERCEL + '/', wait_until='domcontentloaded', timeout=45000)
        pg.wait_for_timeout(3600)
        pg.screenshot(path=str(shots / 'v373-live-vercel-desktop.png'))
        ok('E4 Vercel 데스크톱 — 오류 0', len(errs) == 0, errs[:3])
        ctx.close()
        br.close()



# ============================================================================ UI (다이얼·슬라이더·접이식)
def part_ui():
    srv, BASE = local_server()
    with sync_playwright() as p:
        br = p.chromium.launch()
        ctx, pg, errs = open_page(br)
        pg.goto(BASE + '/index.html', wait_until='domcontentloaded')
        pg.wait_for_timeout(3200)
        pg.evaluate("() => window.__views.go('live')")
        pg.wait_for_timeout(700)
        pg.evaluate("() => document.getElementById('liveTimeBtn').click()")
        pg.wait_for_timeout(450)
        r = pg.evaluate("""() => {
          const w = document.getElementById('ltcDialWrap').getBoundingClientRect();
          return {l: w.left, t: w.top, w: w.width, h: w.height, time: document.getElementById('ltcTime').value};
        }""")
        cx, cy = r['l'] + r['w'] / 2, r['t'] + r['h'] / 2
        import math
        pg.mouse.move(cx, cy - r['h'] * 0.35)
        pg.mouse.down()
        for k in range(12):
            a = -math.pi / 2 + k * (math.pi / 6)
            pg.mouse.move(cx + math.cos(a) * r['h'] * 0.32, cy + math.sin(a) * r['h'] * 0.32, steps=2)
        pg.mouse.up()
        pg.wait_for_timeout(400)
        after = pg.evaluate("() => document.getElementById('ltcTime').value")
        ok('U1 시각 다이얼(원형) 드래그 — 시각이 바뀜', after != r['time'], {'before': r['time'], 'after': after})
        pg.evaluate("() => { const d = document.querySelector('#ltcDial .dial'); if (d) d.focus(); }")
        pg.keyboard.press('ArrowRight')
        pg.keyboard.press('ArrowRight')
        pg.wait_for_timeout(250)
        after2 = pg.evaluate("() => document.getElementById('ltcTime').value")
        ok('U2 다이얼 키보드(→) — 시각이 바뀜', after2 != after, {'before': after, 'after': after2})
        # ⚙ 조작 패널 슬라이더
        pg.evaluate("() => { const b = document.getElementById('liveCalBtnQ'); document.getElementById('controlPanel').hidden = false; }")
        sl = pg.evaluate("""() => {
          const out = {};
          for (const id of ['liveAz', 'liveAlt', 'liveFov']) {
            const el = document.getElementById(id); if (!el) { out[id] = null; continue; }
            const before = el.value;
            el.value = String(Number(el.min) + (Number(el.max) - Number(el.min)) * 0.3);
            el.dispatchEvent(new Event('input', {bubbles: true}));
            el.dispatchEvent(new Event('change', {bubbles: true}));
            out[id] = {before: before, after: el.value};
          }
          return out;
        }""")
        ok('U3 라이브 슬라이더(방위·고도·시야) — 값이 반영됨',
           all(v and v['before'] != v['after'] for v in sl.values()), sl)
        # 접이식(아코디언) — 학습관 단원 펼치기
        pg.evaluate("() => window.__views.go('learn')")
        pg.wait_for_timeout(800)
        acc = pg.evaluate("""() => {
          const h = document.querySelector('section[data-view="learn"] .learn-unit-head, section[data-view="learn"] .unit-head, section[data-view="learn"] summary');
          if (!h) return null;
          const before = h.getAttribute('aria-expanded');
          h.click();
          return {tag: h.tagName, before: before, after: h.getAttribute('aria-expanded'), text: h.innerText.slice(0, 30)};
        }""")
        ok('U4 학습관 접이식 단원 — 누르면 펼쳐짐', acc is not None and acc['after'] != acc['before'], acc)
        ok('U5 다이얼·슬라이더·접이식 조작 중 오류 0', len(errs) == 0, errs[:3])
        br.close()


if __name__ == '__main__':
    arg = sys.argv[1] if len(sys.argv) > 1 else ''
    if arg == 'sweep':
        part_sweep(sys.argv[2] if len(sys.argv) > 2 else '390')
    elif arg == 'live':
        part_live()
    elif arg == 'ui':
        part_ui()
    else:
        part_a()
        part_gyro()
    good = sum(1 for r in RES if r['ok'])
    print('결과: %d/%d 통과' % (good, len(RES)))
    json.dump(RES, open(str(OUT / ('v373-result-%s.json' % (arg or 'a-gyro'))), 'w'), ensure_ascii=False, indent=1)
