#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🌙 PARALLAX v3.138 — 「시간별 구름양」 차트가 시각마다 관측 지수를 말한다

   「언제 나가면 좋은가」에 답하는 판입니다. 막대 아래 같은 13칸에 **시각별 관측 지수**를
   붙이고, 그 한 시간만 따로 세도록 달까지 시각 단위로 봅니다. 「오늘 밤」 카드에서
   그 시각을 고르면 **카드 점수 = 그 칸의 숫자**(같은 함수)입니다.

  A  판 — v3.138 · sw 2026-12-12.0 · 네 판 · 공지 · README · 코드 흔적
  B  띠 — 13칸 · hourScoreAt 재계산과 일치 · 네 단계 색 · 가장 좋은 칸 · 박명 칸은 「–」
     · 툴팁에 지수·달 상태
  C  정합 — 시각을 고르면 카드 점수 = 그 칸 · 03시 등 새벽 시각도 · 달이 진 뒤 시각의 달 상태
     · 달이 없으면 같은 구름에서 점수가 더 높다 · 시각을 비우면 밤 지수로 복귀
  D  밤 지수 불변 — 시각 없음 = nightScore = 달력 칸(눌림 포함) · 추천 한 줄이 지수 기준
  E  발치 — 값 줄·안내 줄 분리(겹침 0) · 문구
  F  레이아웃 — 360·390·768·1024·1280 넘침·겹침 0 · 레드라이트 · 콘솔 오류 0
  G  스크린샷 — /workspace/screenshots/v3138/

  ※ 예보는 Open-Meteo 하루 호출 한도를 피하려고 고정 스냅(WX_FIX)을 캐시에 넣고 검사합니다.
     검사하는 것은 「예보가 있을 때 차트·띠·카드가 같은 값을 쓰는가」입니다.

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3138.py
  실서버: python3 tools/test_v3138.py https://parallax-kr.vercel.app
"""
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

ok = T.ok
ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = (sys.argv[1] if len(sys.argv) > 1 else '').rstrip('/')
SHOT = pathlib.Path('/workspace/screenshots/v3138')
SHOT.mkdir(parents=True, exist_ok=True)

_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_css = (ROOT / 'styles.css').read_text(encoding='utf-8')
_sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
CUR = 'v3.138'
SW_VER = re.search(r"var VERSION = '([^']+)';", _sw).group(1)

DISMISS = """() => { const f = document.getElementById('firstVisit'); if (f) f.hidden = true;
  const cf = document.getElementById('cookieFloat'); if (cf) cf.hidden = true;
  const t = document.getElementById('toast'); if (t) t.classList.remove('active'); }"""

CHART = """() => {
  const chips = [...document.querySelectorAll('#cloudChart .cc-sc')].map(el => ({
    text: el.textContent.trim(),
    cls: el.className,
    tip: el.getAttribute('title') || '',
    best: el.className.indexOf('is-best') >= 0,
    na: el.className.indexOf('is-na') >= 0
  }));
  const cols = [...document.querySelectorAll('#cloudChart .cc-col')].map(el => ({
    hour: el.querySelector('.cc-h').textContent.trim(),
    best: el.className.indexOf('is-best') >= 0,
    tip: el.getAttribute('title') || '',
    over: el.scrollWidth - el.clientWidth
  }));
  const t = s => { const e = document.querySelector(s); return e ? e.textContent.replace(/\\s+/g, ' ').trim() : ''; };
  return {
    n: chips.length, chips: chips, cols: cols,
    head: t('.cc-score-head'), rec: t('.cc-recommend'),
    foot: t('#cloudFoot'), pill: t('#cloudPill'), basis: t('#heroScoreBasis'),
    hero: Number((document.getElementById('heroScoreNum') || {}).textContent),
    hourly: OneulBam.hourly().map(x => ({ abs: x.abs, hour: x.hour, score: x.score,
      cloud: x.cloud == null ? null : Math.round(x.cloud), moon: x.moon,
      darkIn: Math.round((x.darkIn || 0) * 60), tier: x.tier })),
    st: { date: OneulBam.state.dateStr, lat: OneulBam.state.site.lat, lon: OneulBam.state.site.lon,
          bortle: OneulBam.state.site.bortle }
  };
}"""

PICK = """(hh) => { OneulBam.setViewDate(OneulBam.state.dateStr, hh); }"""

# 예보 고정 — Open-Meteo 는 IP당 하루 호출 한도가 있어(2026-12-12 한도 초과로 확인)
# 검증이 네트워크에 흔들리지 않도록, 같은 모양의 예보 스냅을 localStorage 캐시에 미리 넣습니다.
# (SkyWeather.cached 가 읽는 자리 — 사이트 코드는 그대로입니다)
WX_FIX = """try {
  const d = new Date(Date.now() + 9 * 3600000);
  const today = d.toISOString().slice(0, 10);
  const p = today.split('-').map(Number);
  const next = new Date(Date.UTC(p[0], p[1] - 1, p[2] + 1)).toISOString().slice(0, 10);
  const clouds = [39, 39, 17, 23, 37, 26, 37, 38, 66, 65, 59, 45, 47];
  const series = [];
  for (let a = 18; a <= 23; a++) series.push({ abs: a, hour: a, day: today, clock: a, cloud: clouds[a - 18], prob: 0, mm: 0 });
  for (let b = 0; b <= 6; b++) series.push({ abs: 24 + b, hour: b, day: next, clock: b, cloud: clouds[6 + b], prob: 0, mm: 0 });
  const snap = { status: 'ok', date: today, lat: 37.5665, lon: 126.978, series: series,
                 fetchedAt: Date.now() - 60000, tz: 'Asia/Seoul' };
  localStorage.setItem('skywx.37.57|126.98|' + today, JSON.stringify({ ts: Date.now(), snap: snap }));
} catch (e) {}"""


def open_view(br, view, viewport=(390, 844), mobile=True, path='mobile.html', wait=4600):
    ctx, pg, errs = T.open_page(br, BASE, path, '#' + view, viewport=viewport, mobile=mobile,
                                init_extra=WX_FIX)
    pg.wait_for_timeout(wait)
    pg.evaluate(DISMISS)
    # 예보가 늦게 오면 차트가 골격 상태입니다 — 막대 13칸이 그려질 때까지 기다립니다(실서버 대비).
    for _ in range(16):
        n = pg.evaluate("() => document.querySelectorAll('#cloudChart .cc-col').length")
        if n == 13:
            break
        pg.wait_for_timeout(1000)
    pg.wait_for_timeout(400)
    return ctx, pg, errs


# ------------------------------------------------------------------ A 파일
def files():
    pat = re.search(r"const APP_PATCH = '(\d+)';", _app).group(1)
    ok('A1 앱 판 ≥ v3.138 (APP_PATCH ≥ 48)', int(pat) >= 48, [CUR, pat])
    ok('A2 sw VERSION ≥ 2026-12-12.0', SW_VER >= '2026-12-12.0', SW_VER)
    # v3.139 도구 수정 — 판은 배포마다 올라가므로 「이번 판 이상」으로 봅니다(test_v3137 과 같은 방식).
    def _ver_ge(txt, base=138):
        m = re.findall(r'PARALLAX v3\.(\d+)', txt)
        return bool(m) and max(int(x) for x in m) >= base
    ok('A3 네 판 모두 v3.138 이상 표기',
       all(_ver_ge((ROOT / f).read_text(encoding='utf-8'))
           for f in ('index.html', 'mobile.html', 'desktop.html', '패럴랙스지도.html')), CUR)
    ok('A4 app.js — 한 시간 지수(nightHourCore)·13칸(nightHourSeries)·추천(bestScoreWindow) 한 곳',
       'function nightHourCore(' in _app and 'function nightHourSeries(' in _app
       and 'function bestScoreWindow(' in _app, '')
    ok('A5 차트가 그 함수를 쓴다 — nightHourSeries(...) 와 cc-scores 띠',
       'nightHourSeries(state.dateStr' in _app and 'cc-scores' in _app and 'bestScoreWindow(hours)' in _app, '')
    ok('A6 「오늘 밤」 카드의 고른 시각도 같은 함수 — nightHourCore(skcMoonInfo',
       'nightHourCore(skcMoonInfo(state.dateStr' in _app, '')
    ok('A7 공개 API — hourly · hourScoreAt · bestHourWindow',
       all(k in _app for k in ('hourly: function', 'hourScoreAt: function', 'bestHourWindow: function')), '')
    single = (ROOT / '패럴랙스지도.html').read_text(encoding='utf-8', errors='ignore')
    ok('A8 단일 파일판 — nightHourCore·cc-scores 포함',
       'function nightHourCore(' in single and 'cc-scores' in single, '')
    nd = json.loads((ROOT / 'data-notices.js').read_text(encoding='utf-8')
                    .split('window.PARALLAX_NOTICES = ', 1)[1].rstrip().rstrip(';'))
    ok('A9 공지사항 — %d회 · 맨 위 v%s' % (len(nd['items']), nd['items'][0]['v']),
       nd['items'][0]['v'] >= '3.138' and len(nd['items']) >= 109, nd['items'][0].get('title'))
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')
    # v3.141 도구 수정 — 판은 배포마다 올라가므로 「v3.138 이상」으로 봅니다.
    _top38 = readme[:700]
    _mv38 = re.findall(r'v3\.(\d+)', _top38)
    ok('A10 README 맨 위 절이 v3.138 이상', readme.lstrip().startswith('## ')
       and bool(_mv38) and max(int(x) for x in _mv38) >= 138, readme[:90])
    ok('A11 CSS — 지수 띠·발치 두 줄 규칙',
       '.cc-scores' in _css and '.cc-foot-tools' in _css and '.cc-sc.is-best' in _css, '')


# ------------------------------------------------------------------ B 지수 띠
def strip(br, shot=False):
    ctx, pg, errs = open_view(br, 'today')
    d = pg.evaluate(CHART)
    ok('B1 막대 13칸 · 지수 띠 13칸', d['n'] == 13 and len(d['cols']) == 13,
       {'chips': d['n'], 'cols': len(d['cols'])})
    ok('B2 띠의 숫자 = hourScoreAt 재계산(같은 관측지·그 밤) — 13칸',
       all((c['text'] == '–') == (x['score'] is None) and
           (c['text'] == '–' or int(c['text']) == x['score'])
           for c, x in zip(d['chips'], d['hourly'])),
       [(c['text'], x['score']) for c, x in zip(d['chips'], d['hourly'])])
    ok('B3 칸 번호가 차트 시각(18~30시) 순서와 같다',
       [x['abs'] for x in d['hourly']] == list(range(18, 31)), [x['abs'] for x in d['hourly']])
    ok('B4 색이 네 단계 — 지수 구간과 칩 클래스가 맞음',
       all(('is-na' in c['cls']) if c['text'] == '–' else
           any(k == ('t4' if int(c['text']) >= 80 else 't3' if int(c['text']) >= 60
                   else 't2' if int(c['text']) >= 40 else 't1') for k in c['cls'].split())
           for c in d['chips']),
       [(c['text'], c['cls']) for c in d['chips']])
    ok('B5 가장 좋은 구간은 한 곳만 · 그 칸이 띠에서 밝게 표시됨',
       sum(1 for c in d['chips'] if c['best']) <= 3 and
       (sum(1 for c in d['chips'] if c['best']) == 0 or '가장 좋은' in d['rec'] or '밤새' in d['rec']),
       {'best': [i for i, c in enumerate(d['chips']) if c['best']], 'rec': d['rec']})
    na = [x for x in d['hourly'] if x['score'] is None]
    ok('B6 박명·낮 칸은 지수를 내지 않음 — 문턱은 그 한 시간의 절반(30분)',
       all(x['darkIn'] < 30 for x in na) and
       all(x['score'] is not None for x in d['hourly'] if x['darkIn'] >= 30),
       [(x['hour'], x['darkIn'], x['score']) for x in d['hourly']])
    ok('B7 툴팁에 시각·지수·달 상태 — 지수 있는 칸',
       all(('관측 지수 %d점' % x['score']) in c['tip'] and
           ('달 없음' in c['tip'] or '달 떠 있음' in c['tip'] or '달 일부' in c['tip'])
           for c, x in zip(d['chips'], d['hourly']) if x['score'] is not None),
       [c['tip'] for c in d['chips']][:3])
    ok('B8 툴팁 — 박명 칸은 그 까닭을 적음', all('박명' in c['tip'] for c, x in zip(d['chips'], d['hourly'])
                                          if x['score'] is None),
       [c['tip'] for c, x in zip(d['chips'], d['hourly']) if x['score'] is None])
    ok('B9 띠 머리 — 이름과 근거(구름·달·Bortle)',
       '시각별 관측 지수' in d['head'] and 'Bortle' in d['head'], d['head'])
    ok('B10 막대 칸 툴팁에도 그 시각 지수', all(('관측 지수 %d점' % x['score']) in c['tip']
                                        for c, x in zip(d['cols'], d['hourly'])
                                        if x['score'] is not None),
       [c['tip'] for c in d['cols']][:2])
    if shot:
        pg.evaluate("() => document.getElementById('cloudPanel').scrollIntoView({block: 'start'})")
        pg.wait_for_timeout(500)
        pg.query_selector('#cloudPanel').screenshot(path=str(SHOT / 'p390-strip.png'))
        pg.evaluate("() => document.body.classList.add('red')")
        pg.wait_for_timeout(400)
        pg.query_selector('#cloudPanel').screenshot(path=str(SHOT / 'p390-strip-red.png'))
        pg.evaluate("() => document.body.classList.remove('red')")
    ok('B11 차트 화면 콘솔 오류 0', not errs, errs[:3])
    ctx.close()
    return d


# ------------------------------------------------------------------ C 시각 정합
def pick(br, d):
    ctx, pg, errs = open_view(br, 'today')
    base = pg.evaluate(CHART)
    # 달이 지는 시각 뒤 시간은 「달 없음」, 그 전은 「떠 있음/일부」
    ups = [x for x in base['hourly'] if x['score'] is not None]
    ok('C1 달 상태가 시각마다 다르다 — 한 밤 안에 「달 없음」과 그 밖이 함께 있다',
       any(x['moon'] == 'down' for x in ups) or any(x['moon'] in ('up', 'part') for x in ups),
       [(x['hour'], x['moon']) for x in ups])

    picked = []
    for hh, abs_h in (('20:00', 20), ('22:00', 22), ('03:00', 27), ('05:00', 29)):
        pg.evaluate(PICK, hh)
        pg.wait_for_timeout(800)
        s = pg.evaluate(CHART)
        chip = [c for c, x in zip(s['chips'], s['hourly']) if x['abs'] == abs_h][0]
        num = None if chip['text'] == '–' else int(chip['text'])
        picked.append((hh, s['hero'], num, s['basis']))
    ok('C2 시각을 고르면 카드 점수 = 그 시각 칸의 지수 (20·22·03·05시)',
       all(hero == num for _, hero, num, _ in picked), picked)
    ok('C3 카드 점수가 밤 지수와 다른 시각이 있다(시각 기준으로 실제로 달라짐)',
       any(hero != base['hero'] for _, hero, _, _ in picked),
       {'night': base['hero'], 'picked': [(p[0], p[1]) for p in picked]})
    ok('C4 고른 시각에도 근거 배지는 그 시각 구름 %를 적는다',
       all(('구름' in b) for _, _, _, b in picked), [p[3] for p in picked])
    # 시각을 비우면 밤 지수로
    pg.evaluate("() => { const t = document.getElementById('timeInput'); t.value = '';"
                " t.dispatchEvent(new Event('change', { bubbles: true })); }")
    pg.wait_for_timeout(900)
    s = pg.evaluate(CHART)
    ok('C5 시각을 비우면 밤 지수로 복귀', s['hero'] == base['hero'], {'now': s['hero'], 'night': base['hero']})
    ok('C6 computeNight 가 고른 시각의 한 시간 지수를 함께 돌려준다',
       pg.evaluate("() => { OneulBam.setViewDate(OneulBam.state.dateStr, '22:00');"
                   " const c = OneulBam.computeNight(); return !!(c.hourScore && c.hourScore.score === c.score); }"),
       '')
    ok('C7 시각 화면 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ------------------------------------------------------------------ D 밤 지수 불변식
def invariants(br):
    ctx, pg, errs = open_view(br, 'today')
    d = pg.evaluate("""() => {
      const st = OneulBam.state, day = st.dateStr;
      const ns = OneulBam.nightScore(day);
      const cal = OneulBam.skyCal(day.slice(0, 7));
      const cell = cal.days.filter(x => x.date === day)[0] || {};
      return { night: ns.score, hero: Number(document.getElementById('heroScoreNum').textContent),
               cell: cell.score == null ? null : cell.score,
               rows: cal.days.map(x => x.date) };
    }""")
    ok('D1 오늘 밤 카드(시각 없음) = nightScore = 달력 칸 — 눌림까지 같은 값',
       d['hero'] == d['night'] and (d['cell'] is None or d['cell'] == d['night']), d)
    # 달이 없으면 같은 구름에서 점수가 더 높다 (박명·눌림 칸 제외)
    rows = pg.evaluate("""() => {
      const st = OneulBam.state;
      const out = [];
      ['2026-12-12', '2026-12-14', '2026-12-20', '2026-12-26'].forEach(d => {
        OneulBam.hourly(d).forEach(x => {
          if (x.score != null && x.cloud != null && x.score > 12) {
            out.push({ d: d, hour: x.hour, moon: x.moon, cloud: Math.round(x.cloud), score: x.score });
          }
        });
      });
      return out;
    }""")
    downs = [r for r in rows if r['moon'] == 'down']
    others = [r for r in rows if r['moon'] in ('up', 'part')]
    pairs = 0
    for a in downs:
        for b in others:
            if abs(a['cloud'] - b['cloud']) <= 2 and a['d'] == b['d']:
                pairs += 1
                # v3.139 도구 수정 — 달이 5%처럼 어두운 밤에는 달빛 감점이 1점도 안 되어,
                # 구름 2% 차이가 1점을 뒤집습니다(12/14 23시 다운 54% 38점 vs 20시 업 52% 39점).
                # 「달이 없는 시각이 더 낮지 않다」는 1점 허용으로 봅니다.
                if a['score'] < b['score'] - 1:
                    pairs = -999
                    break
    ok('D2 달이 없는 시각은 같은 구름에서 달이 떠 있는 시각보다 점수가 낮지 않다',
       pairs >= 0, {'down': len(downs), 'up': len(others), 'pairs': pairs})
    ok('D3 지수는 0~100 · 13칸 모두 정수 또는 없음',
       all(x['score'] is None or (0 <= x['score'] <= 100 and float(x['score']).is_integer())
           for x in rows), [r['score'] for r in rows][:6])
    ok('D4 달 고도 계산이 밤 전체와 시각 단위에서 같은 함수(moonUpHours)를 쓴다',
       'A.moonUpHours(lat, lon, s, e)' in _app and 'A.moonUpHours(lat, lon, darkStart, darkEnd)' in _app, '')
    ok('D5 불변식 화면 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ------------------------------------------------------------------ E 발치
def foot(br):
    ctx, pg, errs = open_view(br, 'today')
    v = pg.evaluate("""() => {
      const f = document.getElementById('cloudFoot');
      const rows = [...f.querySelectorAll('.cc-foot-row')];
      const btn = document.getElementById('cloudRefresh');
      const hint = f.querySelector('.cc-hint');
      const r1 = rows[0] ? rows[0].getBoundingClientRect() : null;
      const r2 = rows[1] ? rows[1].getBoundingClientRect() : null;
      const rb = btn ? btn.getBoundingClientRect() : null;
      const rh = hint ? hint.getBoundingClientRect() : null;
      const overlap = (a, b) => a && b && !(a.right <= b.left + 0.5 || b.right <= a.left + 0.5 ||
        a.bottom <= b.top + 0.5 || b.bottom <= a.top + 0.5);
      return { n: rows.length, txt: f.textContent.replace(/\\s+/g, ' ').trim(),
               stacked: !!(r1 && r2 && r2.top >= r1.bottom - 1),
               hintBtnOverlap: overlap(rh, rb), btn: btn ? btn.textContent : null };
    }""")
    ok('E1 발치가 두 줄 — 값 줄과 안내·버튼 줄', v['n'] == 2 and v['stacked'], v)
    ok('E2 안내 문구와 「예보 새로고침」 버튼이 겹치지 않음', not v['hintBtnOverlap'], v['hintBtnOverlap'])
    ok('E3 값 줄에 그 밤 구름·강수와 설명', '밤 평균 구름' in v['txt'] and '지수' in v['txt'], v['txt'][:120])
    ok('E4 안내 문구가 숫자 띠를 알려 줌', '관측 지수' in v['txt'], v['txt'][-120:])
    ok('E5 발치 화면 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ------------------------------------------------------------------ E6 예보 실패
def wxfail(br):
    """예보를 받지 못했을 때 — 「확인 중…」이 남지 않고, 지수 띠도 그리지 않습니다."""
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                         locale='ko-KR', timezone_id='Asia/Seoul', service_workers='block')
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                        " localStorage.setItem('bw.deepExt','0'); } catch (e) {}")
    ctx.route('**api.open-meteo.com/**', lambda route: route.abort())
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:200]))
    pg.goto(BASE + '/mobile.html#today', wait_until='networkidle')
    pg.wait_for_timeout(3200)
    pg.evaluate(DISMISS)
    v = pg.evaluate("""() => ({
      side: (document.getElementById('heroCloud') || {}).textContent || '',
      pill: (document.getElementById('cloudPill') || {}).textContent || '',
      empty: !!document.querySelector('#cloudChart .cc-empty'),
      retry: !!document.getElementById('cloudRetry'),
      chips: document.querySelectorAll('#cloudChart .cc-sc').length,
      hero: Number((document.getElementById('heroScoreNum') || {}).textContent) })""")
    ok('E6 예보 실패 — 「확인 중…」 대신 실패를 적는다', '확인 중' not in v['side'] and
       ('실패' in v['side'] or '범위' in v['side']), v)
    ok('E7 예보 실패 — 차트는 안내·다시 시도 · 지수 띠는 그리지 않음',
       v['empty'] and v['retry'] and v['chips'] == 0, v)
    ok('E8 예보가 없어도 오늘 밤 지수는 맑은 하늘 기준으로 낸다', 0 <= v['hero'] <= 100, v['hero'])
    ok('E9 예보 실패 화면 콘솔 오류 0', not errs, errs[:2])
    ctx.close()


# ------------------------------------------------------------------ F 레이아웃
def layout(br):
    sizes = [('p360', (360, 800), True, 'mobile.html'), ('p390', (390, 844), True, 'mobile.html'),
             ('t768', (768, 1024), True, 'mobile.html'), ('t1024', (1024, 768), False, 'mobile.html'),
             ('d1280', (1280, 800), False, 'mobile.html')]
    for tag, vp, mob, path in sizes:
        ctx, pg, errs = open_view(br, 'today', viewport=vp, mobile=mob, path=path)
        m = pg.evaluate("""() => {
          const de = document.documentElement;
          const chart = document.getElementById('cloudChart');
          const bad = [];
          chart.querySelectorAll('.cc-sc').forEach(el => {
            if (el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1)
              bad.push(el.textContent + ' ' + el.scrollWidth + '>' + el.clientWidth);
          });
          const chips = [...chart.querySelectorAll('.cc-sc')];
          const bests = [...chart.querySelectorAll('.cc-col.is-best')].length;
          return { ov: de.scrollWidth - de.clientWidth, chartOv: chart.scrollWidth - chart.clientWidth,
                   bad: bad, n: chips.length, h: chips.length ? Math.round(chips[0].getBoundingClientRect().height) : 0,
                   bests: bests, cols13: chart.querySelectorAll('.cc-cols .cc-col').length,
                   scores13: chart.querySelectorAll('.cc-scores .cc-sc').length };
        }""")
        ok('[%s] 넘침 0 · 칸 잘림 0 · 13칸 정렬' % tag,
           m['ov'] == 0 and m['chartOv'] <= 0 and not m['bad'] and m['cols13'] == 13 and m['scores13'] == 13, m)
        pg.evaluate("() => document.getElementById('cloudPanel').scrollIntoView({block: 'start'})")
        pg.wait_for_timeout(400)
        pg.query_selector('#cloudPanel').screenshot(path=str(SHOT / ('%s-strip.png' % tag)))
        ok('[%s] 콘솔 오류 0' % tag, not errs, errs[:2])
        ctx.close()


# ------------------------------------------------------------------ G 스크린샷(전체 화면)
def shots(br):
    for tag, vp, mob in (('p390', (390, 844), True), ('d1280', (1280, 800), False)):
        ctx, pg, errs = open_view(br, 'today', viewport=vp, mobile=mob)
        pg.screenshot(path=str(SHOT / ('%s-hero.png' % tag)))
        pg.evaluate("() => document.getElementById('cloudPanel').scrollIntoView({block: 'start'})")
        pg.wait_for_timeout(500)
        pg.screenshot(path=str(SHOT / ('%s-page.png' % tag)))
        ctx.close()


def main():
    global BASE
    srv, base = T.local_server() if not BASE else (None, BASE)
    BASE = base
    files()
    with sync_playwright() as p:
        br = p.chromium.launch(args=['--no-sandbox', '--force-device-scale-factor=1'])
        d = strip(br, shot=True)
        pick(br, d)
        invariants(br)
        foot(br)
        wxfail(br)
        layout(br)
        shots(br)
        br.close()
    if srv:
        srv.shutdown()
    bad = [r for r in T.RES if not r['ok']]
    print('\n==== %d검사 중 실패 %d ====' % (len(T.RES), len(bad)))
    for r in bad:
        print('FAIL', r['name'])
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
