#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🎯 PARALLAX v3.139 — 「몇 시에 나갈까」를 누르면 그 시각으로

   v3.138이 차트 아래에 시각별 관측 지수를 붙였지만 그 띠는 읽기만 했습니다.
   이번 판은 띠·막대를 **누를 수 있는 버튼**으로 바꿔, 같은 밤 안에서 시각을 옮겨 보게 합니다.
   · 누르면 카드·하늘·구름 칸·플랜이 모두 그 한 시간 기준(setViewDate 한 경로)
   · 「밤 전체로」로 그 밤 평균 복귀 · 키보드 ←→ · 지금 보는 시각은 흰 테두리
   · 함께 고친 것: 시각 칸에서 12시 이전을 고르면 하늘은 그 전날 새벽, 지수는 다음 날 새벽으로
     서로 다른 밤을 가리키던 것 — 이제 둘 다 그 밤의 다음 날 새벽입니다(nightDateFor).
   · 복사하는 플랜에도 「가장 좋은 시간」을 적습니다.

  A  판 — v3.139 · sw 2026-12-12.1 · 네 판 · 공지 · README · 코드 흔적
  B  띠 — 13칸 · 지수 있는 칸은 버튼 · 로빙 탭(tabindex 한 곳) · aria-pressed · 툴팁
  C  누르기 — 카드 점수 = 그 칸 · 날짜·시각 칸 · 선택 표시 · 발치 값 · 새벽은 다음 날
  D  밤 전체로 — 밤 지수 복귀 · 선택 표시 사라짐
  E  새벽 시각 규칙 — 12시 이전은 다음 날, 12시 이후는 그날 (시간 칸·setViewDate)
  F  막대·키보드 — 막대를 눌러도 같은 경로 · ←→ 이동
  G  플랜 — 「가장 좋은 시간」 · 고른 시각 기준 · 개인 위치 없음
  H  레이아웃 — 360·390·768·1024·1280 넘침·겹침·잘림 0 · 레드라이트 · 콘솔 오류 0

  ※ 예보는 Open-Meteo 하루 호출 한도를 피해 고정 스냅(WX_FIX)을 캐시에 넣고 검사합니다.

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \
        python3 tools/test_v3139.py
  실서버: python3 tools/test_v3139.py https://parallax-kr.vercel.app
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
SHOT = pathlib.Path('/workspace/screenshots/v3139')
SHOT.mkdir(parents=True, exist_ok=True)

_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_css = (ROOT / 'styles.css').read_text(encoding='utf-8')
_sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
CUR = 'v3.139'
SW_VER = re.search(r"var VERSION = '([^']+)';", _sw).group(1)

DISMISS = """() => { const f = document.getElementById('firstVisit'); if (f) f.hidden = true;
  const cf = document.getElementById('cookieFloat'); if (cf) cf.hidden = true;
  const t = document.getElementById('toast'); if (t) t.classList.remove('active'); }"""

# 예보 고정 — 같은 모양의 스냅을 localStorage 캐시에 미리 넣습니다(v3.138 과 같은 값).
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

STATE = """() => {
  const t = s => { const e = document.querySelector(s); return e ? e.textContent.replace(/\\s+/g, ' ').trim() : ''; };
  const chips = [...document.querySelectorAll('#cloudChart .cc-sc')];
  const cols = [...document.querySelectorAll('#cloudChart .cc-col')];
  return {
    n: chips.length, buttons: chips.filter(e => e.tagName === 'BUTTON').length,
    na: chips.filter(e => e.classList.contains('is-na')).length,
    abs: chips.filter(e => e.tagName === 'BUTTON').map(e => Number(e.getAttribute('data-abs'))),
    tabs: chips.filter(e => e.tabIndex === 0).map(e => e.getAttribute('data-abs')),
    pressed: chips.filter(e => e.getAttribute('aria-pressed') === 'true').map(e => e.getAttribute('data-abs')),
    picked: chips.filter(e => e.classList.contains('is-picked')).map(e => e.getAttribute('data-abs')),
    colPicked: cols.filter(e => e.classList.contains('is-picked')).map(e => e.getAttribute('data-abs')),
    colAbs: cols.map(e => Number(e.getAttribute('data-abs'))),
    tipOk: chips.filter(e => e.tagName === 'BUTTON').every(e => (e.getAttribute('title') || '').indexOf('누르면 이 시각') >= 0),
    head: t('.cc-score-head'), note: t('.cc-score-note'),
    reset: !!document.getElementById('ccAllNight'),
    hero: Number((document.getElementById('heroScoreNum') || {}).textContent),
    date: t('#summaryDate'), time: (document.getElementById('timeInput') || {}).value,
    basis: t('#heroScoreBasis'), foot: t('#cloudFoot'), rec: t('.cc-recommend'),
    cell: Object.fromEntries(chips.map(e => [e.getAttribute('data-abs') || 'na' + chips.indexOf(e), e.textContent.trim()])),
    jdDate: (() => { const c = OneulBam.computeNight();
      return new Date((c.jd - 2440587.5) * 86400000 + 9 * 3600000).toISOString().slice(0, 16); })(),
    night: OneulBam.nightScore(OneulBam.state.dateStr).score,
    state: { date: OneulBam.state.dateStr, time: OneulBam.state.timeStr }
  };
}"""


def open_view(br, viewport=(390, 844), mobile=True, path='mobile.html', wait=4200):
    ctx, pg, errs = T.open_page(br, BASE, path, '#today', viewport=viewport, mobile=mobile,
                                init_extra=WX_FIX)
    pg.wait_for_timeout(wait)
    pg.evaluate(DISMISS)
    for _ in range(16):
        if pg.evaluate("() => document.querySelectorAll('#cloudChart .cc-col').length") == 13:
            break
        pg.wait_for_timeout(1000)
    pg.wait_for_timeout(400)
    return ctx, pg, errs


# ------------------------------------------------------------------ A 파일
def files():
    pat = re.search(r"const APP_PATCH = '(\d+)';", _app).group(1)
    ok('A1 앱 판 ≥ v3.139 (APP_PATCH ≥ 49)', int(pat) >= 49, [CUR, pat])
    ok('A2 sw VERSION ≥ 2026-12-12.1', SW_VER >= '2026-12-12.1', SW_VER)
    ok('A3 네 판 모두 v3.139 이상 표기',
       all((lambda vs: vs and max(vs) >= (3, 139))(
           [(int(a), int(b)) for a, b in re.findall(r'PARALLAX v(\d+)\.(\d+)',
                                                    (ROOT / f).read_text(encoding='utf-8'))])
           for f in ('index.html', 'mobile.html', 'desktop.html', '패럴랙스지도.html')), CUR)
    ok('A4 「밤의 날짜」 규칙 한 곳 — nightDateFor 를 selectedJD 가 쓴다',
       'function nightDateFor(' in _app and 'A.localToDate(nightDateFor(state.dateStr, state.timeStr)' in _app, '')
    ok('A5 띠가 버튼 — data-abs·aria-pressed·로빙 탭·「밤 전체로」',
       'class="cc-sc score-tier ' in _app and 'data-abs="' in _app and 'ccAllNight' in _app
       and 'aria-pressed=' in _app and 'tabindex=' in _app, '')
    ok('A6 카드 날짜도 같은 규칙 — summaryDate 가 nightDateFor 를 쓴다',
       'state.timeStr ? nightDateFor(state.dateStr, state.timeStr) : state.dateStr' in _app, '')
    ok('A7 복사 플랜에 「가장 좋은 시간」 — bestScoreWindow + planText 공개',
       "'🎯 가장 좋은 시간: '" in _app and 'planText: function' in _app, '')
    ok('A8 키보드 ←→ 와 막대 클릭이 같은 경로(pickHour·setViewDate)',
       'chart.querySelectorAll(\'.cc-col[data-abs]\')' in _app and 'ArrowRight' in _app
       and 'const pickHour = function (abs)' in _app, '')
    nd = json.loads((ROOT / 'data-notices.js').read_text(encoding='utf-8')
                    .split('window.PARALLAX_NOTICES = ', 1)[1].rstrip().rstrip(';'))
    ok('A9 공지사항 — %d회 · 맨 위 v%s' % (len(nd['items']), nd['items'][0]['v']),
       nd['items'][0]['v'] >= '3.139' and len(nd['items']) >= 110, nd['items'][0].get('title'))
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')
    # v3.140 도구 수정 — 판은 배포마다 올라가므로 「이번 판 이상」으로 봅니다(test_v3138 과 같은 방식).
    _top = readme[:800]
    _mv = re.findall(r'v3\.(\d+)', _top)
    ok('A10 README 맨 위 절이 v3.139 이상', readme.lstrip().startswith('## ')
       and bool(_mv) and max(int(x) for x in _mv) >= 139, readme[:90])
    ok('A11 CSS — 버튼·선택 테두리·「밤 전체로」·막대 커서',
       'button.cc-sc' in _css and '.cc-sc.is-picked' in _css and '.cc-sc-all' in _css
       and '.cc-col[data-abs]' in _css, '')
    single = (ROOT / '패럴랙스지도.html').read_text(encoding='utf-8', errors='ignore')
    ok('A12 단일 파일판 — nightDateFor·ccAllNight 포함',
       'function nightDateFor(' in single and 'ccAllNight' in single, '')


# ------------------------------------------------------------------ B 띠
def strip(br):
    ctx, pg, errs = open_view(br)
    d = pg.evaluate(STATE)
    ok('B1 막대 13칸 · 지수 띠 13칸', len(d['colAbs']) == 13 and d['n'] == 13,
       {'cols': len(d['colAbs']), 'chips': d['n']})
    ok('B2 지수가 있는 칸은 버튼, 박명 칸은 글자', d['buttons'] + d['na'] == 13 and d['na'] >= 1,
       {'buttons': d['buttons'], 'na': d['na']})
    ok('B3 버튼의 data-abs 가 밤 순서(18~30시)와 같다',
       d['abs'] == sorted(d['abs']) and set(d['abs']).issubset(set(range(18, 31))), d['abs'])
    ok('B4 로빙 탭 — 탭으로 잡히는 칸은 한 곳뿐', len(d['tabs']) == 1, d['tabs'])
    ok('B5 밤 전체 상태 — 눌린 칸(aria-pressed) 없음 · 선택 테두리 없음',
       d['pressed'] == [] and d['picked'] == [], {'pressed': d['pressed']})
    ok('B6 툴팁이 「누르면 이 시각」을 알려 준다', d['tipOk'], '')
    ok('B7 띠 머리 — 이름·안내·근거(Bortle)', '시각별 관측 지수' in d['head']
       and '누르면 그 시각 기준' in d['note'] and 'Bortle' in d['note'], d['note'])
    ok('B8 밤 전체일 때 「밤 전체로」 버튼은 숨김', not d['reset'], d['reset'])
    cell = {str(k): v for k, v in d['cell'].items() if k.isdigit()}
    ok('B9 칸 숫자 = hourly 지수', all(
       (str(x['abs']) not in cell) == (x['score'] is None) and
       (x['score'] is None or int(cell[str(x['abs'])]) == x['score'])
       for x in pg.evaluate("() => OneulBam.hourly()")), cell)
    ok('B10 띠 화면 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ------------------------------------------------------------------ C 누르기
def click(br):
    ctx, pg, errs = open_view(br)
    base = pg.evaluate(STATE)
    pg.click('#cloudChart button.cc-sc[data-abs="20"]')
    pg.wait_for_timeout(900)
    a = pg.evaluate(STATE)
    hero20 = int(a['cell']['20'])
    ok('C1 20시 칸을 누르면 카드 점수 = 그 칸', a['hero'] == hero20, {'hero': a['hero'], 'cell': hero20})
    ok('C2 카드 시각이 20:00 · 날짜는 그날 밤', '20:00' in a['date'] and a['date'].startswith(
        str(int(base['state']['date'][5:7])) + '월 ' + str(int(base['state']['date'][8:10])) + '일'), a['date'])
    ok('C3 시각 칸도 20:00', a['time'] == '20:00', a['time'])
    ok('C4 선택 표시 — 그 칸만 is-picked · aria-pressed true', a['picked'] == ['20'] and a['pressed'] == ['20'],
       {'picked': a['picked'], 'pressed': a['pressed']})
    ok('C5 막대 칸도 같은 선택 표시', a['colPicked'] == ['20'], a['colPicked'])
    ok('C6 띠 머리·「밤 전체로」가 보인다', '20시 기준' in a['note'] and a['reset'], a['note'])
    ok('C7 발치 값도 그 시각 기준(20시 구름)', '20시 구름' in a['foot'], a['foot'][:80])
    ok('C8 근거 배지도 20시 기준', '20시 구름' in a['basis'], a['basis'])
    ok('C9 카드 점수가 밤 지수와 실제로 다르다(시각 기준으로 셈)', a['hero'] != base['hero'],
       {'night': base['hero'], 'at20': a['hero']})

    # 새벽 시각 — 그 밤의 다음 날
    pg.click('#cloudChart button.cc-sc[data-abs="27"]')
    pg.wait_for_timeout(900)
    b = pg.evaluate(STATE)
    nd = pg.evaluate("""() => { const s = OneulBam.state; const p = s.dateStr.split('-').map(Number);
      return new Date(Date.UTC(p[0], p[1] - 1, p[2] + 1)).toISOString().slice(0, 10); }""")
    ok('C10 03시 칸을 누르면 카드 점수 = 그 칸', b['hero'] == int(b['cell']['27']),
       {'hero': b['hero'], 'cell': b['cell']['27']})
    ok('C11 03시는 그 밤의 다음 날 새벽 — 카드 날짜', b['jdDate'][:10] == nd, {'jd': b['jdDate'], 'next': nd})
    ok('C12 03시 카드 머리 날짜도 다음 날', b['date'].startswith(str(int(nd[5:7])) + '월 ' + str(int(nd[8:10])) + '일'), b['date'])
    ok('C13 선택은 한 칸만 — 22시 선택이 03시로 옮겨감', b['picked'] == ['27'], b['picked'])
    ok('C14 누르기 화면 콘솔 오류 0', not errs, errs[:3])
    ctx.close()
    return base


# ------------------------------------------------------------------ D 밤 전체로
def reset(br, base):
    ctx, pg, errs = open_view(br)
    pg.click('#cloudChart button.cc-sc[data-abs="22"]')
    pg.wait_for_timeout(800)
    pg.click('#ccAllNight')
    pg.wait_for_timeout(900)
    d = pg.evaluate(STATE)
    ok('D1 「밤 전체로」 → 카드가 그 밤 지수로 복귀', d['hero'] == d['night'],
       {'hero': d['hero'], 'night': d['night']})
    ok('D2 선택 표시·버튼이 사라진다', d['picked'] == [] and not d['reset'],
       {'picked': d['picked'], 'reset': d['reset']})
    ok('D3 안내가 「누르면 그 시각 기준」으로 돌아온다', '누르면 그 시각 기준' in d['note'], d['note'])
    ok('D4 aria-pressed 모두 false', d['pressed'] == [], d['pressed'])
    ok('D5 밤 전체로 화면 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ------------------------------------------------------------------ E 새벽 시각 규칙
def early(br):
    ctx, pg, errs = open_view(br)
    nd = pg.evaluate("""() => { const p = OneulBam.state.dateStr.split('-').map(Number);
      return new Date(Date.UTC(p[0], p[1] - 1, p[2] + 1)).toISOString().slice(0, 10); }""")
    day = pg.evaluate("() => OneulBam.state.dateStr")
    pg.evaluate("""() => { const t = document.getElementById('timeInput'); t.value = '03:00';
      t.dispatchEvent(new Event('change', { bubbles: true })); }""")
    pg.wait_for_timeout(900)
    a = pg.evaluate(STATE)
    ok('E1 시각 칸 03:00 → 하늘·카드가 다음 날 새벽', a['jdDate'][:10] == nd and a['hero'] == int(a['cell']['27']),
       {'jd': a['jdDate'], 'next': nd, 'hero': a['hero']})
    ok('E2 카드 머리 날짜 = 다음 날', a['date'].startswith(str(int(nd[5:7])) + '월 ' + str(int(nd[8:10])) + '일'), a['date'])
    pg.evaluate("""() => { const t = document.getElementById('timeInput'); t.value = '12:00';
      t.dispatchEvent(new Event('change', { bubbles: true })); }""")
    pg.wait_for_timeout(900)
    b = pg.evaluate(STATE)
    ok('E3 12:00 은 그날(밤 전 낮) — 날짜가 넘어가지 않는다', b['jdDate'][:10] == day, {'jd': b['jdDate'], 'day': day})
    pg.evaluate("() => OneulBam.setViewDate(OneulBam.state.dateStr, '05:00')")
    pg.wait_for_timeout(800)
    c = pg.evaluate(STATE)
    ok('E4 setViewDate 05:00 → 다음 날 새벽', c['jdDate'][:10] == nd, c['jdDate'])
    pg.evaluate("() => OneulBam.setViewDate(OneulBam.state.dateStr, '06:00')")
    pg.wait_for_timeout(800)
    d = pg.evaluate(STATE)
    ok('E5 06:00 도 다음 날(밤이 끝나는 새벽)', d['jdDate'][:10] == nd, d['jdDate'])
    pg.evaluate("() => OneulBam.setViewDate(OneulBam.state.dateStr, '22:00')")
    pg.wait_for_timeout(800)
    e = pg.evaluate(STATE)
    ok('E6 22:00 은 그날 밤', e['jdDate'][:10] == day, e['jdDate'])

    # E7~E9 — 새벽 시각을 쓰는 다른 입구도 같은 밤을 가리키는가
    pg.click('[data-preset="qua"]')
    pg.wait_for_timeout(1000)
    q = pg.evaluate(STATE)
    ok('E7 빠른 선택 「1/4 사분의자리」 — 화면은 1월 4일 03:00',
       q['date'].startswith('1월 4일') and '03:00' in q['date'] and q['jdDate'][:10] == '2027-01-04', q['date'])
    ok('E8 그 카드 점수 = 1/3 밤 지수(새벽 시각의 밤 날짜)',
       q['hero'] == pg.evaluate("() => OneulBam.nightScore('2027-01-03').score"),
       {'hero': q['hero'], 'night13': pg.evaluate("() => OneulBam.nightScore('2027-01-03').score")})
    hit = pg.evaluate("""() => { const b = [...document.querySelectorAll('#ddayRail .dd-card')]
      .filter(x => x.textContent.indexOf('동지') >= 0)[0]; if (!b) return null; b.click(); return b.getAttribute('data-dd'); }""")
    if hit is not None:
        pg.wait_for_timeout(1200)
        dd = pg.evaluate(STATE)
        five = pg.evaluate("""() => (OneulBam.hourly('2026-12-21').filter(x => x.abs === 29)[0] || {}).score""")
        ok('E9 D-Day 「동지 05:50」 — 화면 12/22 05:50 · 밤 날짜 12/21 · 점수는 그 밤 05시 칸',
           '12월 22일' in dd['date'] and '05:50' in dd['date']
           and dd['state']['date'] == '2026-12-21' and dd['hero'] == five,
           {'date': dd['date'], 'nightDate': dd['state']['date'], 'hero': dd['hero'], 'cell05': five})
    else:
        ok('E9 D-Day 「동지 05:50」 카드가 목록에 없어 건너뜀(16일 밖)', True, '')
    ok('E10 새벽 규칙 화면 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ------------------------------------------------------------------ F 막대·키보드
def bars_keys(br):
    ctx, pg, errs = open_view(br)
    d = pg.evaluate(STATE)
    ok('F1 막대 13칸 모두 data-abs', d['colAbs'] == list(range(18, 31)), d['colAbs'])
    pg.click('#cloudChart .cc-col[data-abs="21"]')
    pg.wait_for_timeout(900)
    a = pg.evaluate(STATE)
    ok('F2 막대를 눌러도 같은 결과 — 카드 = 21시 칸', a['hero'] == int(a['cell']['21']), {'hero': a['hero']})
    pg.focus('#cloudChart button.cc-sc[data-abs="21"]')
    pg.keyboard.press('ArrowRight')
    pg.wait_for_timeout(900)
    b = pg.evaluate(STATE)
    ok('F3 → 키로 옆 시각(22시)으로', b['time'] == '22:00' and b['picked'] == ['22'],
       {'time': b['time'], 'picked': b['picked']})
    ok('F4 → 뒤 초점도 그 칸으로 간다',
       pg.evaluate("() => document.activeElement.getAttribute('data-abs')") == '22', '')
    pg.keyboard.press('ArrowLeft')
    pg.wait_for_timeout(900)
    c = pg.evaluate(STATE)
    ok('F5 ← 키로 21시로 되돌아온다', c['time'] == '21:00', c['time'])
    before = c['hero']
    pg.click('#cloudChart .cc-sc.is-na')
    pg.wait_for_timeout(700)
    e = pg.evaluate(STATE)
    ok('F6 박명 칸은 눌러도 바뀌지 않는다(버튼 아님)', e['hero'] == before and e['time'] == '21:00',
       {'hero': e['hero'], 'time': e['time']})
    ok('F7 막대·키보드 화면 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ------------------------------------------------------------------ G 플랜
def plan(br):
    ctx, pg, errs = open_view(br)
    n = pg.evaluate("() => OneulBam.planText()")
    ok('G1 밤 전체 플랜에 「가장 좋은 시간」(또는 밤새 비슷)', ('🎯 가장 좋은 시간: ' in n) or
       ('🎯 밤새 관측 지수가 비슷합니다' in n), [l for l in n.split('\n') if '🎯' in l])
    ok('G2 밤 전체 플랜에 관측 지수 줄', '📊 관측 지수 ' in n, [l for l in n.split('\n') if '📊' in l])
    pg.evaluate("() => OneulBam.setViewDate(OneulBam.state.dateStr, '22:00')")
    pg.wait_for_timeout(800)
    p = pg.evaluate("() => OneulBam.planText()")
    ok('G3 고른 시각 플랜 — 「(22시 기준)」을 적는다', '(22시 기준)' in p, [l for l in p.split('\n') if '📊' in l])
    ok('G4 고른 시각 플랜에는 추천 줄을 넣지 않는다(그 시각을 이미 적음)', '🎯 가장 좋은 시간' not in p, '')
    ok('G5 플랜 글에 개인 위치(오산·세마동·좌표)가 없다',
       not any(k in n + p for k in ('오산', '세마동', '37.19', '127.03')), '')
    ok('G6 플랜 화면 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ------------------------------------------------------------------ H 레이아웃
def layout(br):
    sizes = [('p360', (360, 800), True, 'mobile.html'), ('p390', (390, 844), True, 'mobile.html'),
             ('t768', (768, 1024), True, 'mobile.html'), ('t1024', (1024, 768), False, 'mobile.html'),
             ('d1280', (1280, 800), False, 'mobile.html')]
    for tag, vp, mob, path in sizes:
        ctx, pg, errs = open_view(br, viewport=vp, mobile=mob, path=path)
        pg.query_selector('#cloudPanel').screenshot(path=str(SHOT / ('%s-strip.png' % tag)))
        pg.click('#cloudChart button.cc-sc[data-abs="22"]')
        pg.wait_for_timeout(800)
        pg.query_selector('#cloudPanel').screenshot(path=str(SHOT / ('%s-picked.png' % tag)))
        m = pg.evaluate("""() => {
          const de = document.documentElement;
          const chart = document.getElementById('cloudChart');
          const head = document.querySelector('.cc-score-head');
          const ti = head.querySelector('.cc-score-title').getBoundingClientRect();
          const no = head.querySelector('.cc-score-note').getBoundingClientRect();
          const bt = document.getElementById('ccAllNight');
          const rb = bt ? bt.getBoundingClientRect() : null;
          const ovl = (a, b) => a && b && !(a.right <= b.left + 0.5 || b.right <= a.left + 0.5 ||
            a.bottom <= b.top + 0.5 || b.bottom <= a.top + 0.5);
          const bad = [...chart.querySelectorAll('.cc-sc')].filter(el =>
            el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1)
            .map(el => el.textContent + ' ' + el.scrollWidth + '>' + el.clientWidth);
          return { ov: de.scrollWidth - de.clientWidth, chartOv: chart.scrollWidth - chart.clientWidth,
                   bad: bad, headH: Math.round(head.getBoundingClientRect().height),
                   ov1: ovl(ti, no), ov2: ovl(no, rb), btn: rb ? Math.round(rb.width) : 0,
                   n13: chart.querySelectorAll('.cc-scores .cc-sc').length };
        }""")
        ok('[%s] 넘침 0 · 칸 잘림 0 · 머리 한 줄 · 겹침 0' % tag,
           m['ov'] == 0 and m['chartOv'] <= 0 and not m['bad'] and m['headH'] <= 26
           and not m['ov1'] and not m['ov2'] and m['n13'] == 13 and m['btn'] >= 40, m)
        ok('[%s] 콘솔 오류 0' % tag, not errs, errs[:2])
        pg.evaluate("() => document.body.classList.add('red')")
        pg.wait_for_timeout(400)
        pg.query_selector('#cloudPanel').screenshot(path=str(SHOT / ('%s-picked-red.png' % tag)))
        ctx.close()


# ------------------------------------------------------------------ 스크린샷(카드 전체)
def shots(br):
    for tag, vp, mob in (('p390', (390, 844), True), ('d1280', (1280, 800), False)):
        ctx, pg, errs = open_view(br, viewport=vp, mobile=mob)
        pg.screenshot(path=str(SHOT / ('%s-hero.png' % tag)))
        pg.click('#cloudChart button.cc-sc[data-abs="20"]')
        pg.wait_for_timeout(800)
        pg.evaluate("() => window.scrollTo(0, 0)")
        pg.wait_for_timeout(300)
        pg.screenshot(path=str(SHOT / ('%s-picked-hero.png' % tag)))
        ctx.close()


def main():
    global BASE
    srv, base = T.local_server() if not BASE else (None, BASE)
    BASE = base
    files()
    with sync_playwright() as p:
        br = p.chromium.launch(args=['--no-sandbox', '--force-device-scale-factor=1'])
        strip(br)
        base = click(br)
        reset(br, base)
        early(br)
        bars_keys(br)
        plan(br)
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
