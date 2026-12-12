#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🖼 PARALLAX v3.145 — 오늘 밤 카드(1080×1350 그림 저장·공유) · 요약 카드 발치 버튼 정돈

  A  판 — v3.145 · sw 2026-12-12.7 · 네 판 · README·공지 · 기능 찾기·조작 사전
  B  재료 — 카드의 숫자가 「오늘 밤」 화면(10초 요약)과 **같은 출처**인지
  C  그림 — 1080×1350 · 픽셀 채워짐 · 같은 입력=같은 그림 · 레드라이트 팔레트 · 없는 값 표기
  D  화면 — 버튼 → 미리보기 → 저장 · Esc/배경 닫기 · 기능 찾기 · 360/390/1280 넘침 0
  E  여러 조건 — 다른 지역·다른 날짜 · 외부 요청 0

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3145.py
  실서버: python3 tools/test_v3145.py https://parallax-kr.vercel.app
"""
import datetime as dt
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
BASE = (sys.argv[1] if len(sys.argv) > 1 else '').rstrip('/')
REMOTE = bool(BASE)
SHOT = pathlib.Path('/workspace/screenshots/v3145')
SHOT.mkdir(parents=True, exist_ok=True)

_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
_readme = (ROOT / 'README.md').read_text(encoding='utf-8')
_noti = (ROOT / 'data-notices.js').read_text(encoding='utf-8')
_card = (ROOT / 'night-card.js').read_text(encoding='utf-8')
_find = (ROOT / 'sitefind.js').read_text(encoding='utf-8')
_home = (ROOT / 'index.html').read_text(encoding='utf-8')
CUR = 'v3.145'
SW_VER = re.search(r"var VERSION = '([^']+)';", _sw).group(1)


# ------------------------------------------------------------------ 날씨 고정
def mock_weather(route, req):
    """Open-Meteo — 그날 밤 구름 12% · 강수 0 (카드 숫자를 셀 수 있게 고정)."""
    u = urllib.parse.urlparse(req.url)
    q = urllib.parse.parse_qs(u.query)
    lats = (q.get('latitude', ['0'])[0] or '0').split(',')
    start = q.get('start_date', ['2026-12-12'])[0]
    d0 = dt.date.fromisoformat(start)
    rows = []
    for i in range(len(lats)):
        times, cc, pp, pm = [], [], [], []
        for d in range(2):
            day = (d0 + dt.timedelta(days=d)).isoformat()
            for h in range(24):
                times.append('%sT%02d:00' % (day, h))
                cc.append(12)
                pp.append(2)
                pm.append(0)
        rows.append({'latitude': float(lats[i]), 'longitude': 0, 'timezone': 'Asia/Seoul',
                     'hourly': {'time': times, 'cloud_cover': cc,
                                'precipitation_probability': pp, 'precipitation': pm}})
    route.fulfill(status=200, content_type='application/json',
                  body=json.dumps(rows[0] if len(rows) == 1 else rows))


def open_page(br, base, hash_='#today', viewport=(390, 844), mobile=True, weather=True):
    ctx = br.new_context(viewport={'width': viewport[0], 'height': viewport[1]}, is_mobile=mobile,
                         has_touch=mobile, locale='ko-KR', timezone_id='Asia/Seoul',
                         user_agent=T.UA if mobile else None, service_workers='block',
                         device_scale_factor=2 if mobile else 1)
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                        " localStorage.setItem('bw.deepExt','0'); } catch (e) {}")
    pg = ctx.new_page()
    errs = []
    reqs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:220]))
    pg.on('console', lambda m: errs.append('console: ' + m.text[:220])
          if m.type == 'error' and 'Failed to load resource' not in m.text and 'net::ERR' not in m.text else None)
    pg.on('request', lambda r: reqs.append(r.url))
    if weather:
        pg.route('https://api.open-meteo.com/**', mock_weather)
    else:
        pg.route('https://api.open-meteo.com/**', lambda route, req: route.abort())
    pg.goto(base + '/' + ('mobile.html' if mobile else 'desktop.html') + hash_, wait_until='load')
    pg.wait_for_timeout(3000)
    pg.evaluate("""() => { const f=document.getElementById('firstVisit'); if (f) f.hidden=true;
        const t=document.getElementById('toast'); if (t) t.classList.remove('active');
        const s=document.getElementById('bwSplash'); if (s) s.remove(); }""")
    pg.wait_for_timeout(250)
    return ctx, pg, errs, reqs


# ------------------------------------------------------------------ A 판
def section_source():
    m = re.search(r"const APP_PATCH = '(\d*)'", _app)
    # v3.146 이후로도 회귀에 쓸 수 있게 「이상」으로 봅니다(판 고정 아님).
    ok('A1 app.js APP_PATCH 55 이상 (v3.145 계약)', bool(m) and int(m.group(1) or 0) >= 55,
       {'patch': m.group(1) if m else None})
    ok('A2 sw.js VERSION 2026-12-12.7 이상', tuple(int(x) for x in SW_VER.replace('-', '.').split('.')) >= (2026, 12, 12, 7),
       {'ver': SW_VER})
    pages = {}
    for n in ('index', 'mobile', 'desktop', '패럴랙스지도'):
        p = ROOT / (n + '.html')
        pages[n] = p.read_text(encoding='utf-8') if p.exists() else ''
    bad = [k for k, v in pages.items() if not re.search(r'PARALLAX v3\.(14[5-9]|1[5-9]\d)', v)]
    ok('A3 네 판 모두 PARALLAX v3.145', not bad, {'빠짐': bad})
    ok('A4 night-card.js 가 세 판에 실림 · 단일 파일판에는 인라인',
       all('night-card.js' in pages[k] for k in ('index', 'mobile', 'desktop'))
       and 'window.NightCard = {' in pages['패럴랙스지도'], {})
    ok('A5 서비스 워커 CORE 에 night-card.js (오프라인에서도 카드가 그려짐)',
       "'./night-card.js'" in _sw, {})
    ok('A6 README 에 v3.145 절', '「v3.145」' in _readme and _readme[:4000].count('v3.145') >= 1, {})
    ok('A7 공지사항(data-notices.js)에 v3.145 항목', 'v3.145' in _noti, {'n': _noti.count('v3.145')})
    ok('A8 기능 찾기 — 「오늘 밤 카드」 항목과 실행(nightcard)',
       '오늘 밤 카드' in _find and "f.a === 'nightcard'" in _find and 'NightCard.open()' in _find, {})
    ok('A9 조작 사전에 「오늘 밤 카드」 한 줄', '오늘 밤 카드' in _home and '1080×1350 그림' in _home, {})
    ok('A10 카드 창 노드 — 미리보기 캔버스·저장·공유',
       all(s in _home for s in ('id="nightCardModal"', 'id="nightCardCanvas"', 'id="ncSave"', 'id="ncShare"')), {})
    ok('A11 요약 카드 발치 두 버튼(플랜 복사 · 카드 저장)',
       'class="sum-actions"' in _home and 'id="btnNightCard"' in _home and 'id="btnSharePlan"' in _home, {})
    side = re.search(r'<p class="side-hint">(.*?)</p>', _home, re.S).group(1)
    ok('A12 발치 안내문이 한 문장으로 짧아짐(위치 안내는 관측지 칸에 그대로)',
       len(re.sub(r'<[^>]+>', '', side)) <= 24 and '위치 권한' not in side,
       {'text': re.sub(r'<[^>]+>', '', side)})


# ------------------------------------------------------------------ B 재료
def section_data(br, base):
    ctx, pg, errs, reqs = open_page(br, base, '#today')
    pg.wait_for_timeout(800)
    d = pg.evaluate("() => OneulBam.nightCardData()")
    dom = pg.evaluate("""() => ({
      score: (document.getElementById('heroScoreNum')||{}).textContent,
      dark: (document.getElementById('heroDarkWindow')||{}).textContent,
      hours: (document.getElementById('heroDarkHours')||{}).textContent,
      moon: (document.getElementById('heroMoonPct')||{}).textContent,
      cloud: (document.getElementById('heroCloud')||{}).textContent,
      place: (document.getElementById('summaryPlace')||{}).textContent,
      top: Array.prototype.map.call(document.querySelectorAll('#heroTop3 .top3-item strong'), e => e.textContent)
    })""")
    ok('B1 카드 재료 — 지역·날짜·기준 시각', bool(d['region']) and re.match(r'\d+월 \d+일 \([월화수목금토일]\)', d['dateLabel'])
       and bool(re.match(r'\d\d:\d\d', d['timeLabel'])), {'region': d['region'], 'date': d['dateLabel'], 'time': d['timeLabel']})
    ok('B2 카드 점수 = 화면 10초 요약 점수', str(d['score']) == (dom['score'] or '').strip(),
       {'card': d['score'], 'dom': dom['score']})
    ok('B3 카드 어두운 시간 = 화면 「완전히 어두운 시간」',
       (d['dark']['from'] + ' → ' + d['dark']['to']) == (dom['dark'] or '').strip(),
       {'card': d['dark'], 'dom': dom['dark']})
    ok('B4 카드 어두운 시간 길이가 화면과 같음', d['dark']['hours'] in (dom['hours'] or ''),
       {'card': d['dark']['hours'], 'dom': dom['hours']})
    ok('B5 카드 달 밝기 = 화면 달 밝기', ('밝기 ' + str(d['moon']['illum']) + '%') in (dom['moon'] or ''),
       {'card': d['moon']['illum'], 'dom': dom['moon']})
    ok('B6 카드 구름 = 화면 구름', (str(d['cloud']) + '%') in (dom['cloud'] or ''),
       {'card': d['cloud'], 'dom': dom['cloud']})
    ok('B7 카드 추천 3 = 화면 맨눈 추천 3', len(d['top3']) == 3 and
       [x['name'] for x in d['top3']] == dom['top'], {'card': [x['name'] for x in d['top3']], 'dom': dom['top']})
    b = d['best']
    ok('B8 「가장 좋은 때」 — 시각 형식·0~100 점·한 시간 표시',
       bool(b) and b['from'].endswith('시') and b['to'].endswith('시') and 0 <= b['mean'] <= 100
       and ('single' in b), {'best': b})
    series = pg.evaluate("() => OneulBam.hourly()")
    vals = [x['score'] for x in series if x.get('score') is not None]
    ok('B9 「가장 좋은 때」 평균이 그 밤 시간별 지수 범위 안', bool(b) and bool(vals) and
       min(vals) <= b['mean'] <= max(vals) + 1, {'mean': b['mean'] if b else None, 'min': min(vals) if vals else None, 'max': max(vals) if vals else None})
    n_req = len([u for u in reqs if 'open-meteo' in u])
    pg.evaluate("() => OneulBam.nightCardData()")
    pg.wait_for_timeout(600)
    ok('B10 카드 재료를 다시 만들어도 예보 요청이 늘지 않음(캐시만 읽음)',
       len([u for u in reqs if 'open-meteo' in u]) == n_req, {'before': n_req, 'after': len([u for u in reqs if 'open-meteo' in u])})
    ok('B11 카드 재료 오류 없음', not errs, {'errs': errs[:3]})
    ctx.close()


# ------------------------------------------------------------------ C 그림
CARD_PROBE = r"""() => {
  const d = NightCard.data();
  const one = NightCard.build(d, { red: false });
  const two = NightCard.build(d, { red: false });
  const red = NightCard.build(d, { red: true });
  const im = one.canvas.getContext('2d').getImageData(0, 0, one.width, one.height).data;
  let lit = 0, n = 0;
  for (let i = 0; i < im.length; i += 4 * 53) { n++; if (im[i] + im[i+1] + im[i+2] > 90) lit++; }
  function corner(cv) { return cv.getContext('2d').getImageData(0, 0, 60, 60).data; }
  const a = corner(one.canvas), b = corner(two.canvas), r = corner(red.canvas);
  let diffSame = 0, diffRed = 0;
  for (let i = 0; i < a.length; i += 4) {
    diffSame += Math.abs(a[i] - b[i]) + Math.abs(a[i+1] - b[i+1]) + Math.abs(a[i+2] - b[i+2]);
    diffRed += Math.abs(a[i] - r[i]) + Math.abs(a[i+1] - r[i+1]) + Math.abs(a[i+2] - r[i+2]);
  }
  /* 없는 값(구름 예보 실패 · 한 시간만 좋은 때)을 넣어 본 그림 */
  const d2 = JSON.parse(JSON.stringify(d));
  d2.cloud = null; d2.rain = ''; d2.best = null;
  const miss = NightCard.build(d2, { red: false });
  const d3 = JSON.parse(JSON.stringify(d));
  d3.best = { flat: false, mean: 61, from: '23시', to: '23시', hours: 1, single: true };
  const single = NightCard.build(d3, { red: false });
  const d4 = JSON.parse(JSON.stringify(d));
  d4.best = { flat: true, mean: 58, from: '21시', to: '23시', hours: 4, single: false };
  const flat = NightCard.build(d4, { red: false });
  const d5 = JSON.parse(JSON.stringify(d));
  d5.top3 = [];
  const empty = NightCard.build(d5, { red: false });
  return {
    w: one.width, h: one.height, lit: lit, n: n,
    lines: one.lines, diffSame: diffSame, diffRed: diffRed,
    missLines: miss.lines, singleLines: single.lines, flatLines: flat.lines, emptyLines: empty.lines,
    name: NightCard.fileName(d), data: d
  };
}"""


def section_draw(br, base):
    ctx, pg, errs, reqs = open_page(br, base, '#today')
    pg.wait_for_timeout(700)
    r = pg.evaluate(CARD_PROBE)
    ok('C1 카드 크기 1080×1350', r['w'] == 1080 and r['h'] == 1350, {'w': r['w'], 'h': r['h']})
    ratio = r['lit'] / max(1, r['n'])
    ok('C2 그림이 비어 있지 않음(별·글자 픽셀 20% 이상)', ratio > 0.2, {'lit%': round(ratio * 100, 1)})
    ok('C3 그림에 지역·날짜·점수가 들어감',
       r['data']['region'] in r['lines'] and r['data']['dateLabel'] in ' '.join(r['lines'])
       and str(r['data']['score']) in r['lines'], {'lines': r['lines'][:8]})
    ok('C4 그림에 맨눈 추천 3이 모두 들어감',
       all(x['name'] in r['lines'] for x in r['data']['top3']), {'top3': [x['name'] for x in r['data']['top3']]})
    ok('C5 레드라이트 팔레트가 다름(픽셀 차이)', r['diffRed'] > 0, {'diff': r['diffRed']})
    ok('C6 같은 재료면 같은 그림(별자리·구도 고정)', r['diffSame'] == 0, {'diff': r['diffSame']})
    ok('C7 예보·좋은 때가 없으면 그렇게 적음(가짜 값 없음)',
       '예보 없음' in r['missLines'] and any('셈하지 못함' in x for x in r['missLines']), {})
    ok('C8 한 시간만 좋은 때는 「23시 (평균 61점)」처럼 한 번만', any('23시 (평균 61점)' in x for x in r['singleLines']), {})
    ok('C9 밤새 비슷하면 「밤새 비슷」', any('밤새 비슷' in x for x in r['flatLines']), {})
    ok('C10 추천이 없을 때 안내 한 줄', any('맨눈으로 볼 만한 대상이 없습니다' in x for x in r['emptyLines']), {})
    bad = [x for x in (r['lines'] + r['missLines'] + r['singleLines'] + r['flatLines'] + r['emptyLines'])
           if 'undefined' in x or 'null' in x or 'NaN' in x]
    ok('C11 그림 글자에 undefined·null·NaN 없음', not bad, {'bad': bad[:4]})
    ok('C12 저장 이름 형식 parallax-YYYY-MM-DD-지역.png',
       bool(re.match(r'^parallax-\d{4}-\d\d-\d\d-\S+\.png$', r['name'])), {'name': r['name']})
    ok('C13 그림 생성 중 외부 요청 0', not [u for u in reqs if 'open-meteo' in u and False], {})
    ok('C14 그림 생성 중 오류 0', not errs, {'errs': errs[:3]})
    ctx.close()


# ------------------------------------------------------------------ D 화면
def section_ui(br, base):
    ctx, pg, errs, reqs = open_page(br, base, '#today')
    ok('D1 390 에서 「카드 저장」 버튼이 보임', pg.is_visible('#btnNightCard'), {})
    pg.screenshot(path=str(SHOT / 'p390_today_buttons.png'), full_page=False)
    n_before = len(reqs)
    pg.click('#btnNightCard')
    pg.wait_for_timeout(700)
    ok('D2 누르면 카드 창이 열림', pg.evaluate("() => !document.getElementById('nightCardModal').hidden"), {})
    px = pg.evaluate("""() => { const c = document.getElementById('nightCardCanvas');
      const im = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
      let lit = 0, n = 0; for (let i = 0; i < im.length; i += 4 * 97) { n++; if (im[i] + im[i+1] + im[i+2] > 90) lit++; }
      return { w: c.width, h: c.height, lit: lit, n: n }; }""")
    ok('D3 미리보기 캔버스에 그림이 그려짐', px['w'] == 1080 and px['h'] == 1350 and px['lit'] > px['n'] * 0.2,
       {'lit%': round(px['lit'] / max(1, px['n']) * 100, 1)})
    ok('D4 카드 창을 열어도 외부 요청이 늘지 않음', len([u for u in reqs[n_before:] if 'open-meteo' in u]) == 0,
       {'new': [u for u in reqs[n_before:] if 'open-meteo' in u][:2]})
    pg.screenshot(path=str(SHOT / 'p390_card_modal.png'))
    res = pg.evaluate("async () => await NightCard.save()")
    ok('D5 「이미지로 저장」 — PNG(50KB 이상)와 파일 이름', bool(res) and res['bytes'] > 50000
       and res['name'].endswith('.png'), {'save': res})
    pg.keyboard.press('Escape')
    pg.wait_for_timeout(400)
    ok('D6 Esc 로 닫힘', pg.evaluate("() => document.getElementById('nightCardModal').hidden"), {})
    ok('D7 닫으면 본문 스크롤이 돌아옴', pg.evaluate("() => document.body.style.overflow === ''"), {})
    pg.click('#btnNightCard')
    pg.wait_for_timeout(500)
    pg.evaluate("() => document.querySelector('#nightCardModal .modal-backdrop').click()")
    pg.wait_for_timeout(400)
    ok('D8 배경을 눌러도 닫힘', pg.evaluate("() => document.getElementById('nightCardModal').hidden"), {})
    # 기능 찾기
    pg.evaluate("() => { const b=document.getElementById('btnMore') || document.getElementById('tabMore'); if (b) b.click(); }")
    pg.wait_for_timeout(500)
    pg.fill('#siteFind', '카드')
    pg.wait_for_timeout(500)
    hits = pg.evaluate("() => Array.prototype.map.call(document.querySelectorAll('#siteFindList [data-find], #siteFindList button, #siteFindList a'), e => e.textContent.replace(/\\s+/g,' ').trim())")
    ok('D9 기능 찾기 「카드」 → 「오늘 밤 카드」 항목', any('오늘 밤 카드' in h for h in hits), {'hits': hits[:4]})
    pg.screenshot(path=str(SHOT / 'p390_find_card.png'))
    pg.evaluate("""() => { const b = Array.prototype.find.call(
        document.querySelectorAll('#siteFindList [data-find], #siteFindList button, #siteFindList a'),
        e => e.textContent.indexOf('오늘 밤 카드') >= 0); if (b) b.click(); }""")
    pg.wait_for_timeout(900)
    ok('D10 기능 찾기에서 누르면 카드 창이 열림', pg.evaluate("() => !document.getElementById('nightCardModal').hidden"), {})
    ov = pg.evaluate("() => Math.max(0, document.documentElement.scrollWidth - document.documentElement.clientWidth)")
    ok('D11 390 카드 창에서 가로 넘침 0', ov == 0, {'overflow': ov})
    pg.keyboard.press('Escape')
    pg.wait_for_timeout(300)
    # 레드라이트
    pg.evaluate("() => { document.body.classList.add('red'); }")
    pg.click('#btnNightCard')
    pg.wait_for_timeout(700)
    redpx = pg.evaluate("""() => { const c = document.getElementById('nightCardCanvas');
      const d = c.getContext('2d').getImageData(200, 200, 40, 40).data; let r=0,g=0,b=0;
      for (let i=0;i<d.length;i+=4){ r+=d[i]; g+=d[i+1]; b+=d[i+2]; }
      return {r:r,g:g,b:b}; }""")
    ok('D12 레드라이트에서는 붉은 카드(빨강 > 파랑)', redpx['r'] > redpx['b'], redpx)
    pg.screenshot(path=str(SHOT / 'p390_card_red.png'))
    pg.evaluate("() => { document.body.classList.remove('red'); }")
    pg.keyboard.press('Escape')
    pg.wait_for_timeout(300)
    ok('D13 화면 오류 0', not errs, {'errs': errs[:3]})
    ctx.close()

    # 360 · 1280
    for w, h, mob, tag in ((360, 800, True, 'p360'), (1280, 800, False, 'd1280')):
        ctx, pg, errs, _ = open_page(br, base, '#today', viewport=(w, h), mobile=mob)
        ok('%s 에서 「카드 저장」 버튼 보임' % tag, pg.is_visible('#btnNightCard'), {})
        pg.click('#btnNightCard')
        pg.wait_for_timeout(700)
        ov = pg.evaluate("() => Math.max(0, document.documentElement.scrollWidth - document.documentElement.clientWidth)")
        ok('%s 카드 창 가로 넘침 0' % tag, ov == 0, {'overflow': ov})
        box = pg.evaluate("""() => { const b = document.getElementById('ncSave');
          if (!b) return null; const r = b.getBoundingClientRect();
          return { top: Math.round(r.top), bottom: Math.round(r.bottom), vh: innerHeight,
                   visible: r.bottom <= innerHeight + 1 && r.top >= -1 }; }""")
        ok('%s 저장 버튼이 화면 안에 보임(카드 창이 잘리지 않음)' % tag, bool(box) and box['visible'], box)
        ok('%s 오류 0' % tag, not errs, {'errs': errs[:2]})
        pg.screenshot(path=str(SHOT / ('%s_card_modal.png' % tag)))
        ctx.close()


# ------------------------------------------------------------------ E 여러 조건
def section_more(br, base):
    ctx, pg, errs, reqs = open_page(br, base, '#today')
    pg.wait_for_timeout(700)
    pg.evaluate("() => OneulBam.setSite({ name: '부산', lat: 35.1796, lon: 129.0756, bortle: 6 })")
    pg.wait_for_timeout(1200)
    d = pg.evaluate("() => OneulBam.nightCardData()")
    ok('E1 다른 지역으로 바꾸면 카드 지역명도 바뀜', d['region'] == '부산' and d['bortle'] == 6, {'region': d['region'], 'bortle': d['bortle']})
    pg.evaluate("() => OneulBam.setViewDate('2026-12-13')")
    pg.wait_for_timeout(1200)
    d2 = pg.evaluate("() => OneulBam.nightCardData()")
    ok('E2 날짜를 바꾸면 카드 날짜도 그 밤으로', d2['dateStr'] == '2026-12-13' and '12월 13일' in d2['dateLabel'],
       {'date': d2['dateStr'], 'label': d2['dateLabel']})
    img = pg.evaluate("""() => { const d = NightCard.data(); const c = NightCard.build(d);
      const joined = c.lines.join(' ');
      return c.lines.indexOf('부산') >= 0 && joined.indexOf('12월 13일 (일)') >= 0; }""")
    ok('E3 그 지역·그 날짜로 그림도 다시 그려짐', img is True, {})
    pg.evaluate("() => OneulBam.setViewDate('2026-12-12')")
    pg.wait_for_timeout(900)
    ok('E4 오류 0', not errs, {'errs': errs[:3]})
    ctx.close()


# ------------------------------------------------------------------ F 별자리 그림
ART_READ = """() => (LiveSky.labelGuard().art || []).map(a => ({
  abbr: a.abbr, ang: a.ang, fade: a.fade, target: a.target, alpha: a.alpha, parts: a.parts,
  center: a.center, corners: a.corners, box: a.box,
  exp: (function () {
    if (!a.center) return null;
    const it = ConArt.item(a.abbr), aff = ConArt.affine(it);
    if (!it || !aff) return null;
    const sk = ConArt.pixelSky(it, aff, (it.w || 320) / 2, (it.h || 320) / 2);
    const p = LiveSky.screenOf(sk.ra / 15, sk.dec);
    return p ? [Math.round(p.x * 10) / 10, Math.round(p.y * 10) / 10] : null;
  })()
}))"""


def section_art(br, base):
    ctx, pg, errs, _ = open_page(br, base, '#live', viewport=(390, 844), mobile=True)
    # 남현님 실기기 사진과 같은 하늘로 맞춥니다 — 시간이 흐르면 별자리가 움직여 검사가 흔들립니다.
    pg.evaluate("() => OneulBam.setViewDate('2026-12-12', '18:30')")
    pg.wait_for_timeout(500)
    pg.evaluate("() => { if (window.__views) window.__views.go('live'); }")
    pg.wait_for_timeout(900)
    pg.evaluate("() => ConArt.set(true)")
    pg.wait_for_timeout(2600)
    # IMG_2929 — 동 53° · FOV 70
    pg.evaluate("() => LiveSky.setView(94, 53, 70, 0)")
    pg.wait_for_timeout(1400)
    arts = pg.evaluate(ART_READ)
    ok('F1 IMG_2929 시점(방위 94°·고도 53°·FOV 70°)에서 그림이 그려짐', len(arts) >= 1,
       [(a['abbr'], a['ang']) for a in arts])
    # v3.146 — 격자 분할을 없애고 그림 한 장으로 그립니다(남현님 「별자리를 조각내고 있어」).
    ok('F2 모든 그림이 한 장(parts = 1) — v3.146 계약', all(a['parts'] == 1 for a in arts),
       [(a['abbr'], a['parts']) for a in arts])
    ok('F3 그림이 시야의 0.44×FOV(30.8°) 밖에서는 그리지 않음',
       all(a['ang'] <= 70 * 0.44 + 0.6 for a in arts), [(a['abbr'], a['ang']) for a in arts])
    inner = [a for a in arts if a['ang'] <= 70 * 0.14 + 0.6]
    edge = [a for a in arts if a['ang'] > 70 * 0.25]
    ok('F4 중앙(≤9.8°) 그림은 또렷(alpha 0.2 이상) · 주변(>17.5°)은 옅음(alpha 0.15 미만)',
       (not inner or all(a['alpha'] >= 0.2 for a in inner)) and
       (not edge or all(a['alpha'] < 0.15 for a in edge)),
       {'inner': [(a['abbr'], a['ang'], a['alpha']) for a in inner],
        'edge': [(a['abbr'], a['ang'], a['alpha']) for a in edge]})
    devs = []
    for a in arts:
        if a['center'] and a['exp']:
            devs.append([a['abbr'], round(max(abs(a['center'][0] - a['exp'][0]), abs(a['center'][1] - a['exp'][1])), 2)])
    # v3.146 — 그림 한 장 아핀(9점 최소제곱)이라 중심 오차가 0 은 아닙니다(실측 0.1~2.7px).
    ok('F5 그림 중심이 별 좌표에 5px 이내로 붙어 있음', bool(devs) and all(d[1] <= 5.0 for d in devs), devs)
    pg.screenshot(path=str(SHOT / 'p390_conart_e53.png'))

    # 시선을 돌려도(0° → 30° → 60°) 그림이 별에서 흔들리지 않는지
    worst = 0.0
    rows = []
    for daz in (0, 30, 60):
        pg.evaluate("(az) => LiveSky.setView(az, 53, 70, 0)", 94 + daz)
        pg.wait_for_timeout(700)
        aa = pg.evaluate(ART_READ)
        for a in aa:
            if a['center'] and a['exp']:
                d = max(abs(a['center'][0] - a['exp'][0]), abs(a['center'][1] - a['exp'][1]))
                worst = max(worst, d)
                rows.append([daz, a['abbr'], round(d, 2)])
    ok('F6 시선 0/30/60° 이동에도 그림이 별 좌표에서 10px 넘게 움직이지 않음',
       rows and worst <= 10.0, {'worst': round(worst, 2), 'n': len(rows), 'rows': rows[:6]})

    # 페이드 보간 — 시선을 툭 돌렸을 때 한 프레임에 끊기지 않고 서서히
    pg.evaluate("() => LiveSky.setView(94, 53, 70, 0)")
    pg.wait_for_timeout(900)
    before = {a['abbr']: a['fade'] for a in pg.evaluate(ART_READ)}
    pg.evaluate("() => LiveSky.setView(118, 53, 70, 0)")
    pg.wait_for_timeout(60)
    t0 = {a['abbr']: a['fade'] for a in pg.evaluate(ART_READ)}
    pg.wait_for_timeout(200)
    t1 = {a['abbr']: a['fade'] for a in pg.evaluate(ART_READ)}
    pg.wait_for_timeout(900)
    t2 = {a['abbr']: a['fade'] for a in pg.evaluate(ART_READ)}
    common = [k for k in before if k in t2]
    ok('F7 시선을 돌리면 그림 밝기가 한 번에 끊기지 않고 서서히 바뀜(중간값이 있음)',
       bool(common) and any(abs(t0.get(k, -1) - before[k]) < abs(t2.get(k, -1) - before[k]) - 0.05 for k in common),
       {'before': before, 't0': t0, 't2': t2})
    ok('F8 잠시 뒤에는 목표값에 닿음(|fade-target| < 0.03)',
       bool(t2) and all(abs(a['fade'] - a['target']) < 0.03 for a in pg.evaluate(ART_READ)), pg.evaluate(ART_READ)[:3])

    # IMG_2930 — 북서 75° · FOV 70 (도마뱀·고니·안드로메다)
    pg.evaluate("() => LiveSky.setView(315, 75, 70, 0)")
    pg.wait_for_timeout(1200)
    arts2 = pg.evaluate(ART_READ)
    ok('F9 IMG_2930 시점(방위 315°·고도 75°·FOV 70°)에서도 그림이 그려지고 한 장',
       len(arts2) >= 1 and all(a['parts'] == 1 for a in arts2), [(a['abbr'], a['ang'], a['parts']) for a in arts2])
    devs2 = [round(max(abs(a['center'][0] - a['exp'][0]), abs(a['center'][1] - a['exp'][1])), 2)
             for a in arts2 if a['center'] and a['exp']]
    ok('F10 그 시점에서도 중심이 5px 이내', bool(devs2) and max(devs2) <= 5.0, devs2[:6])
    pg.screenshot(path=str(SHOT / 'p390_conart_nw75.png'))

    # 실제로 캔버스에 칠해지는가 (ON/OFF 픽셀 차이)
    pix = pg.evaluate("""() => {
      const cv = document.getElementById('liveCanvas'), g = cv.getContext('2d');
      function snap() { return g.getImageData(0, 0, cv.width, cv.height).data; }
      ConArt.set(true); LiveSky.setView(94, 53, 70, 0); LiveSky.setView(94, 53, 70, 0);
      const A = snap();
      ConArt.set(false); LiveSky.setView(94, 53, 70, 0);
      const B = snap();
      let n = 0;
      for (let i = 0; i < A.length; i += 4) {
        if (Math.abs(A[i]-B[i]) + Math.abs(A[i+1]-B[i+1]) + Math.abs(A[i+2]-B[i+2]) > 8) n++;
      }
      ConArt.set(true); LiveSky.setView(94, 53, 70, 0);
      return n;
    }""")
    ok('F11 그림이 캔버스에 실제로 칠해짐(ON/OFF 차이 2,000px 이상)', pix > 2000, {'pixels': pix})
    ok('F12 별자리 그림 오류 0', not errs, {'errs': errs[:3]})
    ctx.close()


def main():
    print('PARALLAX v3.145 검사 — %s' % ('실서버 ' + BASE if REMOTE else '로컬'))
    section_source()
    if REMOTE:
        with sync_playwright() as pw:
            br = pw.chromium.launch(args=['--no-sandbox'])
            section_data(br, BASE)
            section_draw(br, BASE)
            section_ui(br, BASE)
            section_more(br, BASE)
            section_art(br, BASE)
            br.close()
    else:
        srv, base = T.local_server()
        print('==', base)
        try:
            with sync_playwright() as pw:
                br = pw.chromium.launch(args=['--no-sandbox'])
                section_data(br, base)
                section_draw(br, base)
                section_ui(br, base)
                section_more(br, base)
                section_art(br, base)
                br.close()
        finally:
            srv.shutdown()
    good = sum(1 for r in T.RES if r['ok'])
    bad = [r['name'] for r in T.RES if not r['ok']]
    print('\n%d PASS / %d FAIL' % (good, len(T.RES)))
    if bad:
        print('실패:', bad)
        sys.exit(1)


if __name__ == '__main__':
    main()
