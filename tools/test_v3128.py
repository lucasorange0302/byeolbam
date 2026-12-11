#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🚀 PARALLAX v3.128 — 2026-12-10 22시 야간 대규모 업데이트

  A  판·캐시 — v3.128 · sw 2026-12-10.8 · 네 판 + 단일 파일판
  B  관측 명소 「오늘 밤 구름」 — 34곳 한 번의 예보 요청 · 배지 값 vs 원본 API 평균 ·
     등급 색 · 목록 위 한 줄 · 「오늘 밤 맑은 순」 정렬 · 예보 실패/날짜 변경
  C  Bortle 등급 표 접기(모바일 기본 접힘) · 「암천」→「암흑 하늘」 문구
  D  전천 지도 시간 다이얼 = 24시간(지도창에서 한 바퀴 넘겨 계속) · 재생이 일출·날짜를 넘어
     다음 날 낮까지 이어짐 · 낮에는 성도에 낮 하늘 막과 태양 · 「일몰부터」= 실제 일몰
  E  넘침·콘솔 오류 (360·390·768·1280 · 명소·전천 지도) · 레드라이트

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3128.py
  실서버: python3 tools/test_v3128.py https://parallax-kr.vercel.app
"""
import json
import math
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
_srv = None
if not BASE:
    _srv, BASE = T.local_server()
SHOT = pathlib.Path('/workspace/screenshots/v3128')
SHOT.mkdir(parents=True, exist_ok=True)

SITES_JS = """() => SKY_DATA.sites.map(s => ({ name: s.name, lat: s.lat, lon: s.lon, bortle: s.bortle }))"""

CARDS_JS = """() => {
  const cards = [...document.querySelectorAll('#siteGrid .site-card')];
  return cards.map(c => ({
    name: c.querySelector('h3').textContent.trim(),
    cloud: c.querySelector('.site-cloud') ? c.querySelector('.site-cloud').textContent.trim() : null,
    cls: c.querySelector('.site-cloud') ? c.querySelector('.site-cloud').className : null,
    dist: c.querySelector('.site-dist') ? c.querySelector('.site-dist').textContent.trim() : null
  }));
}"""

NOTE_JS = """() => { const n = document.getElementById('siteWxNote');
  return n ? { text: n.textContent.trim(), cls: n.className, hidden: n.hidden } : null; }"""


def cloud_num(txt):
    m = re.search(r'(\d+)%', txt or '')
    return int(m.group(1)) if m else None


def raw_night_cloud(lat, lon, date):
    """Open-Meteo 원본에서 그 지점·그 날 밤(18~06시) 평균 구름양(%)"""
    import datetime
    y, m, d = [int(x) for x in date.split('-')]
    end = (datetime.date(y, m, d) + datetime.timedelta(days=1)).isoformat()
    url = ('https://api.open-meteo.com/v1/forecast?latitude=%.4f&longitude=%.4f'
           '&hourly=cloud_cover&timezone=Asia%%2FSeoul&start_date=%s&end_date=%s' % (lat, lon, date, end))
    with urllib.request.urlopen(url, timeout=20) as r:
        j = json.loads(r.read().decode('utf-8'))
    h = j['hourly']
    vals = []
    for t, v in zip(h['time'], h['cloud_cover']):
        day, hh = t.split('T')
        hour = int(hh[:2])
        if (day == date and hour >= 18) or (day == end and hour <= 6):
            if v is not None:
                vals.append(v)
    return sum(vals) / len(vals) if vals else None


def run(base):
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox', '--force-device-scale-factor=1'])

        # ---------------------------------------------------------------- A 판
        app = (ROOT / 'app.js').read_text(encoding='utf-8')
        rel = int(re.search(r"const APP_RELEASE = '(\d+)'", app).group(1))
        pat = int(re.search(r"const APP_PATCH = '(\d*)'", app).group(1) or 0)
        ok('A1 app.js 판 — v%d.%d (v3.128 이상)' % (rel // 10, (rel % 10) * 10 + pat),
           rel == 39 and pat >= 38, [rel, pat])
        sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
        ok('A2 sw.js 캐시 — 2026-12-10.8 이후(이번 판 이상)',
           (lambda m: m is not None and (int(m.group(2)) > 10 or (int(m.group(2)) == 10 and int(m.group(3)) >= 8)))(
               re.search(r"VERSION = '(?:\d{4})-(\d{2})-(\d{2})\.\d+'", sw)),
           re.findall(r"VERSION = '[^']+'", sw))
        for page in ('index.html', 'mobile.html', 'desktop.html', '패럴랙스지도.html'):
            src = (ROOT / page).read_text(encoding='utf-8', errors='ignore')
            ok('A3 %s — v3.128 이상 표기' % page,
               max([int(x) for x in re.findall(r'PARALLAX v3\.(\d+)', src)] or [0]) >= 128,
               re.findall(r'PARALLAX v3\.\d+', src)[:2])

        # -------------------------------------------------- B 오늘 밤 구름 (배지)
        reqs = []
        ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                             locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA, service_workers='block')
        ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                            " localStorage.setItem('bw.deepExt','0'); } catch (e) {}")
        pg = ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:200]))
        pg.on('console', lambda m: errs.append('console: ' + m.text[:200])
              if m.type == 'error' and 'Failed to load resource' not in m.text and 'net::ERR' not in m.text else None)
        pg.on('request', lambda r: reqs.append(r.url) if 'open-meteo' in r.url else None)
        pg.goto(base + '/mobile.html#sites', wait_until='networkidle')
        pg.wait_for_timeout(4500)
        sites = pg.evaluate(SITES_JS)
        batch = [u for u in reqs if u.count(',') >= 20 and 'latitude=' in u]
        ok('B1 관측 명소 34곳 — 한 번의 예보 요청(좌표 %d개)' % (batch[0].count(',') + 1 if batch else 0),
           len(batch) == 1 and batch[0].count(',') >= 33, {'batch': len(batch), 'all': len(reqs)})

        cards = pg.evaluate(CARDS_JS)
        ok('B2 카드 34장 모두에 구름 배지', len(cards) == 34 and all(c['cloud'] for c in cards),
           {'cards': len(cards), 'with': sum(1 for c in cards if c['cloud'])})
        ok('B2b 카드마다 거리 표시(정렬 없이도)', all(c['dist'] and c['dist'].endswith('km') for c in cards),
           [c['dist'] for c in cards[:3]])

        # B3 배지 값 = 원본 API 밤 평균(±1%) — 표본 3곳
        today = pg.evaluate("() => document.getElementById('dateInput').value")
        samples = [sites[0], sites[9], sites[17]]
        bad = []
        for s in samples:
            want = raw_night_cloud(s['lat'], s['lon'], today)
            got = cloud_num([c for c in cards if c['name'] == s['name']][0]['cloud'])
            # v3.137 — 배지는 이제 **그 명소의 박명 경계**(17시쯤~새벽)로 잰 평균이라,
            #          원본 18~06시 평균과 위도에 따라 2~3%p 차이가 납니다(±3 허용).
            if want is None or got is None or abs(got - want) > 3.0:
                bad.append({'site': s['name'], 'api': want, 'badge': got})
        ok('B3 배지 값 = Open-Meteo 원본 밤 평균(±3%%) — %s' % ', '.join(s['name'] for s in samples),
           not bad, bad)

        # B4 등급 색 — 문턱(25/50/85)과 맞는가
        wrong = []
        for c in cards:
            v = cloud_num(c['cloud'])
            k = 'clear' if v <= 25 else 'few' if v <= 50 else 'many' if v <= 85 else 'overcast'
            if ('is-' + k) not in (c['cls'] or ''):
                wrong.append([c['name'], v, c['cls']])
        ok('B4 구름 등급 색(25/50/85%) — 어긋난 카드 0', not wrong, wrong[:4])

        note = pg.evaluate(NOTE_JS)
        clear = sum(1 for c in cards if cloud_num(c['cloud']) <= 25)
        # v3.139 도구 수정 — 구름이 같은 곳이 여럿이면(2026-12-12: 세 곳 38%) 「가장 맑은 곳」은
        # 그중 하나만 적습니다. 카드 순서의 첫 최소값 하나만 요구하지 않고, 최소값인 이름이면 봅니다.
        minv = min(cloud_num(c['cloud']) for c in cards)
        best_names = [c['name'] for c in cards if cloud_num(c['cloud']) == minv]
        best = min(cards, key=lambda c: cloud_num(c['cloud']))
        ok('B5 목록 위 한 줄 — 「%s」' % note['text'][:80],
           '곳이 맑음' in note['text'] and ('%d곳이 맑음' % clear) in note['text']
           and any(n in note['text'] for n in best_names)
           and ('12월' in note['text'] or '오늘 밤' in note['text']), note)

        # B6 「오늘 밤 맑은 순」 정렬
        pg.evaluate("() => document.getElementById('btnSortWx').click()")
        pg.wait_for_timeout(700)
        sorted_cards = pg.evaluate(CARDS_JS)
        vals = [cloud_num(c['cloud']) for c in sorted_cards]
        # v3.139 도구 수정 — 같은 값이 여럿이면 정렬 순서에서 어느 이름이 먼저 올지 정해지지 않으므로,
        # 이름 대신 「첫 카드가 최소값」을 봅니다.
        ok('B6 %s「오늘 밤 맑은 순」 — 오름차순' % ('[실서버] ' if base else '[로컬] '),
           all(vals[i] >= vals[i - 1] for i in range(1, len(vals))) and vals[0] == minv,
           {'first': sorted_cards[0]['name'], 'vals': vals[:6], 'min': minv})
        ok('B6b 정렬 버튼 상태 — aria-pressed true · 「%s」' % pg.evaluate(
            "() => document.getElementById('btnSortWx').textContent"),
           pg.evaluate("() => document.getElementById('btnSortWx').getAttribute('aria-pressed')") == 'true', '')

        # B7 두 정렬은 하나만
        pg.evaluate("() => document.getElementById('btnSortSites').click()")
        pg.wait_for_timeout(500)
        ok('B7 「가까운 순」을 누르면 「맑은 순」이 꺼짐',
           pg.evaluate("() => document.getElementById('btnSortWx').getAttribute('aria-pressed')") == 'false'
           and pg.evaluate("() => document.getElementById('btnSortSites').getAttribute('aria-pressed')") == 'true', '')

        # B8 날짜를 바꾸면 그 밤 예보로 다시
        pg.evaluate("""() => { const d = document.getElementById('dateInput'); d.value = '2026-12-13';
          d.dispatchEvent(new Event('change', {bubbles: true})); }""")
        pg.wait_for_timeout(6000)
        note2 = pg.evaluate(NOTE_JS)
        ok('B8 날짜 변경 → 「12월 13일 밤」 예보로 갱신', '12월 13일 밤' in note2['text'], note2)

        pg.evaluate("""() => { const d = document.getElementById('dateInput'); d.value = '2026-12-10';
          d.dispatchEvent(new Event('change', {bubbles: true})); }""")
        pg.wait_for_timeout(1500)
        pg.screenshot(path=str(SHOT / 'p390-sites-cloud.png'))
        ok('B9 명소 화면 콘솔 오류 0', not errs, errs[:3])
        ctx.close()

        # B10 예보를 못 받을 때 — 배지 없음 · 안내 · 정렬 잠금
        ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                             locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA, service_workers='block')
        ctx.add_init_script("window.fetch = function () { return Promise.reject(new Error('offline')); };")
        pg = ctx.new_page()
        pg.goto(base + '/mobile.html#sites', wait_until='domcontentloaded')
        pg.wait_for_timeout(3300)
        cards = pg.evaluate(CARDS_JS)
        note = pg.evaluate(NOTE_JS)
        ok('B10 예보 실패 — 배지 0 · 안내 문구 · 정렬 잠금',
           all(c['cloud'] is None for c in cards) and 'is-fail' in note['cls']
           and pg.evaluate("() => document.getElementById('btnSortWx').disabled") is True, note)
        ctx.close()

        # ------------------------------------------------- C Bortle 표 접기
        for (w, h, path, mob, tag, want_closed) in [(390, 844, 'mobile.html', True, 'p390', True),
                                                    (1280, 800, 'desktop.html', False, 'd1280', False)]:
            ctx, pg, errs = T.open_page(br, base, path, '#sites', viewport=(w, h), mobile=mob)
            pg.wait_for_timeout(2500)
            st = pg.evaluate("""() => { const p = document.getElementById('bortlePanel'), b = document.getElementById('bortleToggle');
              return { closed: p.classList.contains('is-collapsed'), exp: b.getAttribute('aria-expanded'),
                       h: Math.round(document.getElementById('bortleGrid').getBoundingClientRect().height),
                       label: b.textContent }; }""")
            ok('C1 [%s] Bortle 표 기본 상태 = %s' % (tag, '접힘' if want_closed else '펼침'),
               st['closed'] == want_closed and (st['h'] == 0) == want_closed, st)
            pg.evaluate("() => document.getElementById('bortleToggle').click()")
            pg.wait_for_timeout(400)
            st2 = pg.evaluate("""() => ({ closed: document.getElementById('bortlePanel').classList.contains('is-collapsed'),
              h: Math.round(document.getElementById('bortleGrid').getBoundingClientRect().height),
              label: document.getElementById('bortleToggle').textContent })""")
            ok('C2 [%s] 눌러서 %s — 표 높이 %dpx' % (tag, '펼침' if want_closed else '접힘', st2['h']),
               st2['closed'] == (not want_closed) and (st2['h'] == 0) == st2['closed'], st2)
            ctx.close()

        # C3 문구 — 「암천」이 남아 있지 않고 Bortle 1·2 이름이 바른 한국어
        whole = ' '.join((ROOT / p).read_text(encoding='utf-8', errors='ignore')
                         for p in ('mobile.html', 'desktop.html', 'data.js'))
        ok('C3 「암천」 0곳 · 「완전한 암흑 하늘」·「전형적인 암흑 하늘」',
           '암천' not in whole and '완전한 암흑 하늘' in whole and '전형적인 암흑 하늘' in whole, '')

        # ------------------------------------------- D 전천 지도 다이얼 · 재생
        ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#skymap', viewport=(390, 844), mobile=True)
        pg.wait_for_timeout(2500)
        DOCK = "([...document.querySelectorAll('[data-tm]')].filter(e => e.offsetParent)[0])"
        st = pg.evaluate("""() => { const d = %s; const dial = d.querySelector('.dial');
          return { min: dial.getAttribute('aria-valuemin'), max: dial.getAttribute('aria-valuemax'),
                   sub: d.querySelector('.dial-sub').textContent,
                   dialVal: d.querySelector('.dial-val').textContent,
                   clock: d.querySelector('[data-tm-clock]').textContent,
                   scale: [...d.querySelectorAll('.tm-scale span')].map(s => s.textContent) }; }""" % DOCK)
        ok('D1 다이얼 0~1435분 · 「한 바퀴 = 하루」 · 눈금 0시/24시 — %s' % st['sub'],
           st['min'] == '0' and st['max'] == '1435' and '하루' in st['sub']
           and st['scale'][0] == '0시' and st['scale'][2] == '24시', st)
        def mins_of(t):
            t = t.replace('◀ ', '')
            return int(t[:2]) * 60 + int(t[3:])

        ok('D2 시뮬레이션이 아닐 때도 다이얼 = 지금 시각 (%s / 시계 %s)' % (st['dialVal'], st['clock']),
           min(abs(mins_of(st['dialVal']) - mins_of(st['clock'])),
               1440 - abs(mins_of(st['dialVal']) - mins_of(st['clock']))) <= 3, st)

        # D3 자정을 넘겨 계속 돌리기
        pg.evaluate("() => { %s.querySelector('.dial').focus(); }" % DOCK)
        before = pg.evaluate("""() => ({ date: %s.querySelector('[data-tm-date]').textContent,
          clock: %s.querySelector('[data-tm-clock]').textContent,
          appDate: document.getElementById('dateInput').value })""" % (DOCK, DOCK))
        for _ in range(14):                      # 23시대 → 자정 → 새벽
            pg.keyboard.press('PageUp')
            pg.wait_for_timeout(70)
        mid = pg.evaluate("""() => { const d = %s; return { clock: d.querySelector('[data-tm-clock]').textContent,
          date: d.querySelector('[data-tm-date]').textContent, sim: d.querySelector('[data-tm-sim]').textContent }; }""" % DOCK)
        ok('D3 자정을 넘겨도 멈추지 않음 — %s (%s)' % (mid['clock'], mid['date']),
           mid['sim'] == '시뮬레이션' and mid['clock'] != before.get('clock', ''), {'before': before, 'mid': mid})

        # D4 다이얼을 실제로 **1바퀴 넘게 끌어서** 다음 날로 이어지는가 (제보 그대로)
        box = pg.evaluate("() => { const r = %s.querySelector('.dial').getBoundingClientRect();"
                          " return { x: r.left + r.width / 2, y: r.top + r.height / 2, r: r.width / 2 - 7 }; }" % DOCK)
        pg.mouse.move(box['x'], box['y'] - box['r'])
        pg.mouse.down()
        total = 1.45                                  # 한 바퀴 + 0.45바퀴
        step = 72                                     # 5°씩
        for i in range(1, int(total * 360 / 5) + 1):
            ang = math.radians(-90 + i * 5)
            pg.mouse.move(box['x'] + box['r'] * math.cos(ang), box['y'] + box['r'] * math.sin(ang))
            if i % 12 == 0:
                pg.wait_for_timeout(12)
        pg.mouse.up()
        pg.wait_for_timeout(700)
        far = pg.evaluate("""() => { const d = %s; return { clock: d.querySelector('[data-tm-clock]').textContent,
          date: d.querySelector('[data-tm-date]').textContent, dial: d.querySelector('.dial-val').textContent,
          appDate: document.getElementById('dateInput').value } }""" % DOCK)
        ok('D4 다이얼 1.45바퀴 드래그 → 다음 날로 이어짐 — %s / %s' % (far['clock'], far['date']),
           far['date'] != before['date'] and far['appDate'] != before['appDate'], {'before': before, 'far': far})

        # D5 낮에는 성도에 낮 하늘 막 + 태양 (D4 뒤가 다음 날 낮)
        # v3.133 도구 수정 — D4 의 1.45바퀴는 시작 시각에 따라 05시대에 떨어져 해가 뜨기 전일
        #   수 있습니다(2026-12-11 16:0x 실행에서 05:03 → 실서버 v3.132 에서도 실패). 검사
        #   취지는 「낮에 성도가 낮 막·태양을 그리는가」이므로 그날 12:00 으로 맞춰 봅니다.
        pg.evaluate("() => { OneulBam.setViewDate(document.getElementById('dateInput').value, '12:00'); }")
        pg.wait_for_timeout(1000)
        day = pg.evaluate("""() => { const svg = document.getElementById('skyMap');
          const txt = svg.textContent || '';
          return { note: document.getElementById('skyMapNote').textContent,
                   sun: /태양\s*-?\d+°/.test(txt), sunLabel: (txt.match(/태양\s*-?\d+°/) || [''])[0] }; }""")
        ok('D5 낮 시뮬레이션 — 성도에 태양 표시 · 「· 낮」 안내 (%s / %s)' % (day['sunLabel'], day['note']),
           day['sun'] and '낮' in day['note'], day)
        pg.screenshot(path=str(SHOT / 'p390-skymap-day.png'))

        # D6 재생이 일출을 넘어 계속되는가 — 일몰(17:14)에서 30분/초로 32초(약 16시간)
        def mins(t):
            t = t.replace('◀ ', '')
            return int(t[:2]) * 60 + int(t[3:])

        pg.evaluate("() => { %s.querySelector('[data-tm-sunset]').click(); }" % DOCK)
        pg.wait_for_timeout(500)
        pg.evaluate("() => { const s = %s.querySelector('[data-tm-dial]'); s.focus(); }" % DOCK)
        pg.keyboard.press('End')                       # 30분/초
        pg.wait_for_timeout(200)
        pg.evaluate("() => { %s.querySelector('[data-tm-play]').click(); }" % DOCK)
        pg.wait_for_timeout(800)
        p0 = pg.evaluate("""() => { const d = %s; return { playing: d.querySelector('[data-tm-play]').getAttribute('aria-pressed'),
          clock: d.querySelector('[data-tm-clock]').textContent, date: d.querySelector('[data-tm-date]').textContent }; }""" % DOCK)
        pg.wait_for_timeout(32000)                     # 30분/초 × 32초 ≈ 16시간 → 일출·정오를 넘김
        p1 = pg.evaluate("""() => { const d = %s; return { playing: d.querySelector('[data-tm-play]').getAttribute('aria-pressed'),
          clock: d.querySelector('[data-tm-clock]').textContent, date: d.querySelector('[data-tm-date]').textContent,
          note: document.getElementById('skyMapNote').textContent }; }""" % DOCK)
        ok('D6 재생이 일출을 넘어 계속 (%s %s → %s %s)' % (p0['date'], p0['clock'], p1['date'], p1['clock']),
           p0['playing'] == 'true' and p1['playing'] == 'true'
           and (mins(p1['clock']) > mins('07:36') or p1['date'] != p0['date']), {'p0': p0, 'p1': p1})
        pg.evaluate("() => { %s.querySelector('[data-tm-play]').click(); }" % DOCK)
        pg.screenshot(path=str(SHOT / 'p390-skymap-play-next-day.png'))

        # D7 「일몰부터」 = 오늘 밤 카드의 일몰
        pg.evaluate("() => { %s.querySelector('[data-tm-sunset]').click(); }" % DOCK)
        pg.wait_for_timeout(700)
        sunClock = pg.evaluate("() => %s.querySelector('[data-tm-clock]').textContent.replace('◀ ', '')" % DOCK)
        pg.evaluate("() => { location.hash = '#today'; }")
        pg.wait_for_timeout(1500)
        today_txt = pg.evaluate("() => document.getElementById('today').innerText.replace(/\\s+/g, ' ')")
        m = re.search(r'일출 / 일몰 (\d{1,2}:\d{2}) / (\d{1,2}:\d{2})', today_txt)
        ok('D7 「일몰부터」 = 카드 일몰 %s (눌렀을 때 %s)' % (m.group(2) if m else '?', sunClock),
           m is not None and abs(int(sunClock[:2]) * 60 + int(sunClock[3:]) -
                                 (int(m.group(2)[:2]) * 60 + int(m.group(2)[3:]))) <= 1, sunClock)
        pg.evaluate("() => { location.hash = '#skymap'; }")
        pg.wait_for_timeout(800)
        pg.evaluate("() => { %s.querySelector('[data-tm-now]').click(); }" % DOCK)
        pg.wait_for_timeout(900)
        now_st = pg.evaluate("""() => { const d = %s; return { sim: d.querySelector('[data-tm-sim]').hidden,
          date: document.getElementById('dateInput').value }; }""" % DOCK)
        ok('D8 「지금」 — 시뮬레이션 꺼짐 · 오늘로 복귀', now_st['sim'] is True, now_st)
        ok('D9 전천 지도 콘솔 오류 0', not errs, errs[:3])
        ctx.close()

        # ------------------------------------------------------ E 레이아웃·레드
        for (w, h, path, mob, tag) in [(360, 800, 'mobile.html', True, 'p360'),
                                       (390, 844, 'mobile.html', True, 'p390'),
                                       (768, 1024, 'mobile.html', True, 't768'),
                                       (1280, 800, 'desktop.html', False, 'd1280')]:
            ctx, pg, errs = T.open_page(br, base, path, '#sites', viewport=(w, h), mobile=mob)
            pg.wait_for_timeout(4000)
            pg.evaluate("""() => { const f = document.getElementById('firstVisit'); if (f) f.hidden = true;
              const c = document.querySelector('#cookieFloat'); if (c) c.style.display = 'none'; }""")
            m = pg.evaluate("""() => ({ ov: document.documentElement.scrollWidth - document.documentElement.clientWidth,
              badges: document.querySelectorAll('#siteGrid .site-cloud').length,
              note: !document.getElementById('siteWxNote').hidden })""")
            ok('E1 [%s] 명소 — 넘침 %d · 배지 %d장 · 안내 %s' % (tag, m['ov'], m['badges'], m['note']),
               m['ov'] == 0 and m['badges'] == 34 and m['note'], m)
            ok('E1b [%s] 콘솔 오류 0' % tag, not errs, errs[:2])
            if tag in ('p390', 'd1280'):
                pg.evaluate("() => document.querySelector('.site-tools').scrollIntoView({block: 'start'})")
                pg.wait_for_timeout(300)
                pg.screenshot(path=str(SHOT / ('%s-sites-tools.png' % tag)))
                pg.evaluate("() => document.getElementById('siteWxNote').scrollIntoView({block: 'center'})")
                pg.wait_for_timeout(300)
                pg.screenshot(path=str(SHOT / ('%s-sites-cards.png' % tag)))
                pg.evaluate("() => { const b = document.getElementById('btnRed'); if (b && !document.body.classList.contains('red')) b.click(); }")
                pg.wait_for_timeout(400)
                red = pg.evaluate("""() => { const el = document.querySelector('#siteGrid .site-cloud');
                  const cs = getComputedStyle(el); return cs.color; }""")
                rgb = [int(x) for x in re.findall(r'\d+', red)[:3]]
                ok('E2 [%s] 레드라이트 — 구름 배지가 붉은 계열 (%s)' % (tag, red),
                   len(rgb) == 3 and rgb[0] > rgb[2], red)
                pg.screenshot(path=str(SHOT / ('%s-sites-red.png' % tag)))
                pg.evaluate("() => { const b = document.getElementById('btnRed'); if (b) b.click(); location.hash = '#skymap'; }")
                pg.wait_for_timeout(1200)
                m2 = pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
                ok('E3 [%s] 전천 지도 넘침 %d' % (tag, m2), m2 == 0, m2)
                pg.screenshot(path=str(SHOT / ('%s-skymap-dock.png' % tag)))
            ctx.close()

        br.close()


run(BASE)
if _srv:
    _srv.shutdown()
print('\n==== %d 검사 중 실패 %d ====' % (len(T.RES), sum(1 for r in T.RES if not r['ok'])))
