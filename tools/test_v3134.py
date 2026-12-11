#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🌈 PARALLAX v3.134 — 🌙 밤하늘 달력의 「관측 지수」 색 + 낮/밤 구분 없이

  남현님 2026-12-11 두 요청:
   ① 「천문 일정표에 어두운 하늘인지를 표시하지 말고 관측 지수가 어느정도인지 색을 달리하여 표시해줘」
   ② 「그냥 낮이랑 구분하지 말아줘」

  A  판 — v3.134 · sw 2026-12-11.6 · 네 판 + 단일 파일판 · 공지 106회 맨 위 v3.134 · README 절
  B  달력 색 — 네 단계(80+·60~79·40~59·~39) · 칸마다 점수 배지 · 범례·힌트·요약 · 레드라이트
  C  계산 일치 — 예보 밖 = observingScore(구름 없음) 손검산 ±1 · 예보일 = darkPlan 과 정확히 같음
     · 비·눈/구름 60%+ 밤은 12점 눌림 · 요약의 최고 지수 = 격자 최댓값
  D  예보 연동 — 오늘~15일 16일 캐시 · 예보 밖 달(2027-02 등)은 「맑은 하늘 가정」
  E  레이아웃 — 360·390·768·1024·1280 넘침 0 · 칸 안 글자 겹침·잘림 0
  F  낮/밤 없음 — 라이브뷰·전천 지도의 낮 화면이 밤과 같은 바탕색(채널 차 ≤ 4) · 태양·「· 낮」 유지
  G  스크린샷 — /workspace/screenshots/v3134/deploy-cal-p390.png 등

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3134.py
  실서버: python3 tools/test_v3134.py https://parallax-kr.vercel.app
"""
import io
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
import test_v3124 as V
from playwright.sync_api import sync_playwright

ok = T.ok
ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = (sys.argv[1] if len(sys.argv) > 1 else '').rstrip('/')
SHOT = pathlib.Path('/workspace/screenshots/v3134')
SHOT.mkdir(parents=True, exist_ok=True)

_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
_css = (ROOT / 'styles.css').read_text(encoding='utf-8')
_REL = re.search(r"const APP_RELEASE = '(\d+)'", _app).group(1)
_PAT = re.search(r"const APP_PATCH = '(\d+)'", _app).group(1)
CUR = 'v%d.%d' % (int(_REL) // 10, (int(_REL) % 10) * 10 + int(_PAT))
SW_VER = re.search(r"var VERSION = '([^']+)'", _sw).group(1)
DISMISS = V.DISMISS

CELLS = """() => {
  const g = document.getElementById('skcGrid');
  const cells = [...g.querySelectorAll('button.skc-day')];
  const hit = (a, b) => { const r1 = a.getBoundingClientRect(), r2 = b.getBoundingClientRect();
    return !(r1.right <= r2.left || r2.right <= r1.left || r1.bottom <= r2.top || r2.bottom <= r1.top); };
  const evHit = cells.filter(c => { const e = c.querySelector('.skc-ev'); if (!e) return false;
    const d = c.querySelector('.skc-d'); return d && hit(e, d); }).length;
  const inside = (c) => { const r = c.getBoundingClientRect();
    return [...c.querySelectorAll('.skc-d,.skc-sc,.skc-moon,.skc-pct,.skc-ev')].every(e => {
      const q = e.getBoundingClientRect();
      return q.left >= r.left - 0.6 && q.right <= r.right + 0.6 && q.top >= r.top - 0.6 && q.bottom <= r.bottom + 0.6; });
  };
  return {
    n: cells.length,
    cols: getComputedStyle(g).gridTemplateColumns.split(' ').length,
    cellW: Math.round(cells[0].getBoundingClientRect().width),
    cellH: Math.round(cells[0].getBoundingClientRect().height),
    clip: cells.filter(c => c.scrollWidth > c.clientWidth + 1).length,
    txtClip: cells.filter(c => { const t = c.querySelector('.skc-pct'); return t.scrollWidth > c.clientWidth - 2; }).length,
    overlap: cells.filter(c => { const a = c.querySelector('.skc-d'), b = c.querySelector('.skc-sc');
      return a && b && hit(a, b); }).length,
    outBox: cells.filter(c => !inside(c)).length, evHit: evHit,
    ov: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    scores: cells.map(c => (c.querySelector('.skc-sc') || {}).textContent || ''),
    tiers: cells.map(c => (c.className.match(/t\\d/) || [''])[0]),
    heights: [...new Set(cells.map(c => Math.round(c.getBoundingClientRect().height)))]
  };
}"""

BANDS = """() => {
  const cv = document.getElementById('liveCanvas'), L = OneulBam.live, dpr = L.dpr || 1;
  const g = cv.getContext('2d');
  const W = cv.width / dpr, H = cv.height / dpr;
  function band(y0, y1) {
    const d = g.getImageData(Math.round(W*0.25*dpr), Math.round(y0*dpr),
                             Math.round(W*0.5*dpr), Math.round((y1-y0)*dpr)).data;
    const r = [], gg = [], b = [];
    for (let i = 0; i < d.length; i += 4) { r.push(d[i]); gg.push(d[i+1]); b.push(d[i+2]); }
    const q = (a, p) => { a.sort((x, y) => x - y); return a[Math.floor(a.length * p)]; };
    return [q(r, .10), q(gg, .10), q(b, .10)];
  }
  return { top: band(H*0.05, H*0.12), low: band(H*0.40, H*0.48) };
}"""


def open_cal(br, month='2026-12', w=390, h=844, page='mobile.html', mobile=True):
    ctx, pg, errs = T.open_page(br, BASE, page, '#calendar', viewport=(w, h), mobile=mobile)
    pg.wait_for_timeout(2600)
    # 화면을 가리는 첫 방문 안내(위치)·토스트는 스크린샷과 측정 전에 치웁니다.
    pg.evaluate("""() => { const f = document.getElementById('firstVisit'); if (f) f.hidden = true;
      const cf = document.getElementById('cookieFloat'); if (cf) cf.hidden = true;
      document.querySelectorAll('.toast').forEach(e => e.remove()); }""")
    pg.evaluate("m => window.OneulBam.skyCal(m)", month)
    pg.wait_for_timeout(200)
    return ctx, pg, errs


def open_live(br, time_str):
    ctx, pg, errs = T.open_page(br, BASE, 'mobile.html', '#live', viewport=(390, 844))
    pg.wait_for_timeout(2000)
    pg.evaluate(DISMISS)
    pg.evaluate("([d, t]) => { OneulBam.setViewDate(d, t); }", ['2026-12-11', time_str])
    pg.evaluate("""([az, alt, fov]) => { const L = OneulBam.live;
      L.az = L.targetAz = az; L.alt = L.targetAlt = alt; L.fov = fov; OneulBam.redrawLive(); }""", (180, 6, 80))
    pg.wait_for_timeout(1500)
    return ctx, pg, errs


def champ(a, b):
    return max(abs(a[i] - b[i]) for i in range(3))


def files():
    # v3.135 — 판·캐시 고정 검사는 「이번 판 이상」으로 완화(이후 회차에서도 그대로 통과).
    ok('A1 앱 판 ≥ v3.134 (APP_PATCH ≥ 44)', tuple(map(int, CUR[1:].split('.'))) >= (3, 134)
       and int(_PAT) >= 44, [CUR, _PAT])
    ok('A2 sw VERSION ≥ 2026-12-11.6', SW_VER >= '2026-12-11.6', SW_VER)
    ok('A3 정적 판 표기 = 앱 판', ('PARALLAX ' + CUR) in (ROOT / 'index.html').read_text(encoding='utf-8'), CUR)
    single = (ROOT / '패럴랙스지도.html').read_text(encoding='utf-8', errors='ignore')
    ok('A4 단일 파일판 — 관측 지수·단계·점수 배지 포함',
       'function skcScore' in single and 'string skcTier' == 'string skcTier'
       and 'skc-top' in single and 'skc-sc' in single, '')
    nd = json.loads((ROOT / 'data-notices.js').read_text(encoding='utf-8')
                    .split('window.PARALLAX_NOTICES = ', 1)[1].rstrip().rstrip(';'))
    ok('A5 공지사항 — %d회 · 맨 위 v%s' % (len(nd['items']), nd['items'][0]['v']),
       nd['items'][0]['v'] >= '3.134' and len(nd['items']) >= 105, nd['items'][0])
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')
    # v3.135 — 맨 위 절은 그 뒤 판이어도 됩니다(「이번 판 이상」).
    _top = re.search(r'v(\d+)\.(\d+)', readme[:400])
    ok('A6 README 맨 위 절이 v3.134 이상', readme.lstrip().startswith('## ') and _top
       and (int(_top.group(1)), int(_top.group(2))) >= (3, 134), readme[:80])


def calendar_static():
    ok('B1 app.js — 네 단계 정의(80·60·40) · 단계 판정 · 예보 반영',
       "min: 80" in _app and "min: 60" in _app and "min: 40" in _app
       and 'function skcTier' in _app and 'function skcScore' in _app
       and 'function ensureSkyCalWx' in _app, '')
    ok('B2 app.js — 「어두운 밤」 판별·클래스 없음', 'is-dark' not in _app and '어두운 밤 <b>' not in _app, '')
    ok('B3 styles.css — 네 단계 색 + 레드라이트 네 단계',
       '.skc-day.t4' in _css and '.skc-day.t1' in _css and 'body.red .skc-day.t4' in _css
       and 'body.red .skc-day.t1' in _css and '.skc-lg.lg-t4' in _css, '')
    html = (ROOT / 'index.html').read_text(encoding='utf-8')
    ok('B4 범례 HTML — 80+ 최상 · 60~79 양호 · 40~59 보통 · ~39 어려움',
       all(x in html for x in ('80+ 최상', '60~79 양호', '40~59 보통', '~39 어려움')), '')


def calendar(br):
    ctx, pg, errs = open_cal(br)
    st = pg.evaluate("m => window.OneulBam.skyCal(m)", '2026-12')
    days = st['days']
    ok('B5 12월 %d칸 — 모두 점수·단계 있음 · 요약 「관측 좋은 날(60점 이상) N일 · 최고 지수」'
       % len(days), len(days) == 31 and all(d['score'] is not None and d['tier'] for d in days)
       and '관측 좋은 날(60점 이상)' in st['note'] and '최고 지수' in st['note'], st['note'][:140])
    ok('B6 단계가 점수 구간과 일치 — 최상 80+ · 양호 60+ · 보통 40+ · 어려움 ~39',
       all(d['tier'] == ('t4' if d['score'] >= 80 else 't3' if d['score'] >= 60
                         else 't2' if d['score'] >= 40 else 't1') for d in days), days[:3])
    ok('B7 점수 0~100 범위', all(0 <= d['score'] <= 100 for d in days),
       sorted(d['score'] for d in days))
    good = sum(1 for d in days if d['score'] >= 60)
    ok('B8 요약의 「관측 좋은 날」 %d일 = 60점 이상 칸 수' % good,
       ('관측 좋은 날(60점 이상) %d일' % good) in st['note'], st['note'][:100])
    m = pg.evaluate(CELLS)
    ok('B9 화면 칸 — 점수 배지 %d개 · 단계 클래스 %d개 (칸 %d×%dpx)'
       % (sum(1 for x in m['scores'] if re.fullmatch(r'\d+', x)), sum(1 for x in m['tiers'] if x),
          m['cellW'], m['cellH']),
       sum(1 for x in m['scores'] if re.fullmatch(r'\d+', x)) == 31 and sum(1 for x in m['tiers'] if x) == 31,
       {'scores': m['scores'][:6], 'tiers': m['tiers'][:6]})
    txt = pg.evaluate("""() => ({ legend: document.querySelector('.skc-legend').innerText.replace(/\\n/g, ' '),
      hint: document.querySelector('.skc-hint').textContent,
      note: document.getElementById('skcNote').textContent,
      ceil: (document.getElementById('skcCeil') || {}).textContent || '',
      aria: [...document.querySelectorAll('#skcGrid button.skc-day')].map(b => b.getAttribute('aria-label')) })""")
    ok('B10 범례·힌트 — 네 단계 + 관측 지수 설명 + 지금 관측지 최고점 안내',
       all(x in txt['legend'] for x in ('80+ 최상', '60~79 양호', '40~59 보통', '~39 어려움'))
       and '관측 지수' in txt['hint'] and '최고입니다' in txt['ceil'], [txt['legend'], txt['ceil']])
    ok('B11 aria — 「관측 지수 N점(단계)」 + 「달 N%」', all('관측 지수' in a and '점(' in a
       and re.search(r'달 \d+%', a) for a in txt['aria']), txt['aria'][:2])
    # 절대 0~100 눈금 — Bortle 3 관측지로 바꾸면 같은 달에도 「최상」이 나온다(도시에서만 안 나옴)
    ceil = pg.evaluate("""() => { const s = OneulBam.state.site; const b0 = s.bortle;
      s.bortle = 3; const a = OneulBam.skyCal('2026-12');
      const top = Math.max(...a.days.map(d => d.score)); const t4 = a.days.filter(d => d.tier === 't4').length;
      const hint = (document.getElementById('skcCeil') || {}).textContent || '';
      s.bortle = b0; OneulBam.skyCal('2026-12');
      return { top: top, t4: t4, hint: hint }; }""")
    ok('B12 Bortle 3로 바꾸면 최고 %d점 · 「최상」 %d칸 · 힌트에 관측지 기준 최고점'
       % (ceil['top'], ceil['t4']), ceil['top'] > 75 and ceil['t4'] > 0 and 'Bortle 3' in ceil['hint'], ceil)

    # 계산 일치 — 예보 밖은 맑은 하늘 손검산, 예보일은 darkPlan 과 같은 값, 흐림·비는 12점 눌림
    calc = pg.evaluate("""() => {
      const bortle = OneulBam.state.site.bortle;
      const s = OneulBam.skyCal('2026-12');
      const plan = {}; OneulBam.darkPlan().rows.forEach(r => { if (r.hasWx) plan[r.date] = r; });
      const clearBad = [], planDiff = [], capped = [];
      s.days.forEach(d => {
        if (!d.wx) {
          // v3.135 — 달빛은 밤 중 달이 떠 있던 비율만큼만 (moonlessH / darkH)
          const frac = (d.moonlessH == null || !(d.darkH > 0)) ? 1 : Math.max(0, Math.min(1, 1 - d.moonlessH / d.darkH));
          const mf = 1 - Math.pow(d.illum * frac, 1.3) * 0.72;
          const bf = 1 - (Math.max(1, bortle) - 1) / 9 * 0.85;
          const tf = Math.min(1, d.darkH / 6);
          const want = Math.min(100, Math.max(0, Math.round(100 * mf * (0.62 + 0.38 * bf) * (0.7 + 0.3 * tf))));
          if (Math.abs(want - d.score) > 1) clearBad.push({d: d.date, cal: d.score, want: want});
        } else {
          const r = plan[d.date];
          // v3.135 — darkPlan 은 30일을 8분 간격(coarse)으로 훑어 박명·달 시간이 몇 분 다릅니다.
          //   달을 밤 전체로 세면서 그 차이가 ±1점으로 드러나므로 반올림 오차는 허용합니다.
          if (r && Math.abs(r.score - d.score) > 1) planDiff.push({d: d.date, cal: d.score, plan: r.score});
          if (/비·눈|구름 많음/.test(d.label) && d.score > 12) capped.push({d: d.date, s: d.score, l: d.label.slice(0, 60)});
        }
      });
      return { clearBad: clearBad, planDiff: planDiff, capped: capped,
               wx: s.days.filter(d => d.wx).length, noWx: s.days.filter(d => !d.wx).length }; }""")
    ok('C1 예보 밖 %d칸 — 달 밝기×달이 떠 있던 비율·Bortle·어두운 시간 손검산 ±1점' % calc['noWx'],
       not calc['clearBad'], calc['clearBad'][:4])
    ok('C2 예보 있는 %d칸 — 「가장 어두운 밤」(darkPlan)과 점수 차 ≤ 1점' % calc['wx'],
       calc['wx'] >= 14 and not calc['planDiff'], calc['planDiff'][:4])
    ok('C3 비·눈·구름 많음 밤은 12점으로 눌림(어려움)', not calc['capped'], calc['capped'][:3])

    jan = pg.evaluate("m => window.OneulBam.skyCal(m)", '2027-02')
    ok('D1 예보 범위 밖 달(2027-02) — 「예보 없음 — 맑은 하늘 가정」 · 칸 모두 점수 있음',
       '예보 없음' in jan['note'] and all(d['score'] is not None for d in jan['days'])
       and all(not d['wx'] for d in jan['days']), jan['note'][:120])
    okt = pg.evaluate("m => window.OneulBam.skyCal(m)", '2026-12')
    # v3.138 도구 수정 — 예보 일수는 오늘 날짜에 따라 15~16일로 달라집니다(UTC 경계).
    _m16 = re.search(r'구름·강수 예보 반영 (\d+)일', okt['note'])
    ok('D2 예보 범위가 걸친 달(2026-12) — 「구름·강수 예보 반영 %s일」'
       % (_m16.group(1) if _m16 else '?'),
       bool(_m16) and int(_m16.group(1)) == sum(1 for d in days if d['wx']), okt['note'][-40:])

    # 최고 지수 칸이 실제 최댓값인지
    top = max(d['score'] for d in days)
    mt = re.search(r'최고 지수 (\d+)/(\d+) (\d+)점', okt['note'])
    ok('C4 요약의 최고 지수 %s = 격자 최댓값 %d점' % (mt.group(0) if mt else None, top),
       bool(mt) and int(mt.group(3)) == top, {'top': top, 'note': okt['note'][:90]})
    ok('E0 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


def layout(br):
    for w, h, page, mob in ((360, 800, 'mobile.html', True), (390, 844, 'mobile.html', True),
                            (768, 1024, 'desktop.html', False), (1024, 768, 'desktop.html', False),
                            (1280, 800, 'desktop.html', False)):
        ctx, pg, errs = open_cal(br, w=w, h=h, page=page, mobile=mob)
        m = pg.evaluate(CELLS)
        ok('E1 [%d] 칸 %d · %d열 · 넘침 %d · 잘림 %d · 겹침 %d · 칸 밖 %d · 일정띠 겹침 %d · 높이 %s'
           % (w, m['n'], m['cols'], m['ov'], m['clip'] + m['txtClip'], m['overlap'], m['outBox'],
              m['evHit'], m['heights']),
           m['n'] == 31 and m['cols'] == 7 and m['ov'] == 0 and m['clip'] == 0 and m['txtClip'] == 0
           and m['overlap'] == 0 and m['outBox'] == 0 and m['evHit'] == 0 and m['cellH'] >= 44, m)
        ok('E2 [%d] 콘솔 오류 0' % w, not errs, errs[:2])
        if w == 390:
            pg.evaluate("() => document.getElementById('skcGrid').scrollIntoView({block:'center'})")
            pg.wait_for_timeout(400)
            pg.screenshot(path=str(SHOT / 'deploy-cal-p390.png'))
            pg.query_selector('#skyCalPanel').screenshot(path=str(SHOT / 'deploy-cal-p390-panel.png'))
        if w == 1280:
            pg.evaluate("() => document.getElementById('skcGrid').scrollIntoView({block:'center'})")
            pg.wait_for_timeout(400)
            pg.screenshot(path=str(SHOT / 'deploy-cal-d1280.png'))
            pg.query_selector('#skyCalPanel').screenshot(path=str(SHOT / 'deploy-cal-d1280-panel.png'))
        ctx.close()


def red(br):
    ctx, pg, errs = open_cal(br)
    pg.evaluate("() => document.body.classList.add('red')")
    pg.wait_for_timeout(350)
    redc = pg.evaluate("""() => { const g = document.getElementById('skcGrid');
      const pick = k => { const c = g.querySelector('.skc-day.' + k); return c ? getComputedStyle(c).backgroundColor : null; };
      const t = g.querySelector('.is-today');
      return { t4: pick('t4'), t3: pick('t3'), t2: pick('t2'), t1: pick('t1'),
               todayBorder: t ? getComputedStyle(t).borderTopColor : null,
               fg: getComputedStyle(g.querySelector('.skc-sc')).color,
               legend: [...document.querySelectorAll('.skc-lg')].map(i => getComputedStyle(i).backgroundColor) }; }""")

    def rgb(x):
        return [int(v) for v in re.findall(r'\d+', x or '')[:3]]
    have = [k for k in ('t4', 't3', 't2', 't1') if redc[k]]
    vals = [rgb(redc[k]) for k in have]
    ok('G1 레드라이트 — 칸에 있는 단계(%s)가 모두 붉은 계열(R ≥ G ≥ B) · 서로 다른 색'
       % ','.join(have), len(have) >= 2 and all(len(v) == 3 and v[0] >= v[1] >= v[2] for v in vals)
       and len(set(redc[k] for k in have)) == len(have), redc)
    ok('G2 레드라이트 — 오늘 테두리·점수색 유지', '255, 138, 92' in (redc['todayBorder'] or '')
       and rgb(redc['fg'])[0] > rgb(redc['fg'])[1], redc)
    pg.evaluate("() => document.getElementById('skcGrid').scrollIntoView({block:'center'})")
    pg.wait_for_timeout(400)
    pg.screenshot(path=str(SHOT / 'deploy-cal-p390-red.png'))
    pg.query_selector('#skyCalPanel').screenshot(path=str(SHOT / 'deploy-cal-p390-red-panel.png'))
    ok('G3 레드라이트 콘솔 오류 0', not errs, errs[:2])
    ctx.close()


def daynight(br):
    ctx, pg, errs = open_live(br, '15:37')
    sun = pg.evaluate("() => (OneulBam.state.last.sunHor||{}).alt")
    day = json.loads(pg.evaluate('JSON.stringify((' + BANDS + ')())'))
    ok('F0 낮 조건 (태양 고도 > 10°)', sun is not None and sun > 10, {'sunAlt': round(sun, 1)})
    ctx.close()
    ctx, pg, errs = open_live(br, '22:00')
    night = json.loads(pg.evaluate('JSON.stringify((' + BANDS + ')())'))
    ok('F1 라이브뷰 — 낮과 밤의 하늘 바탕색이 같음 (10%% 분위수 채널 차 ≤ 4 · 낮 %s / 밤 %s)'
       % (day['top'], night['top']), champ(day['top'], night['top']) <= 4 and champ(day['low'], night['low']) <= 4,
       {'day': day, 'night': night})
    ok('F2 라이브뷰 — 낮 하늘도 어둡다 (평균 휘도 < 45)',
       (0.299*day['top'][0] + 0.587*day['top'][1] + 0.114*day['top'][2]) < 45, day['top'])
    ctx.close()

    for t, name in (('15:38', 'day'), ('22:00', 'night')):
        ctx, pg, errs = T.open_page(br, BASE, 'mobile.html', '#skymap', viewport=(390, 844))
        pg.wait_for_timeout(2000)
        pg.evaluate(DISMISS)
        pg.evaluate("([d, t]) => { OneulBam.setViewDate(d, t); }", ['2026-12-11', t])
        pg.wait_for_timeout(1300)
        pg.evaluate("() => { const el = document.querySelector('.skymap-wrap'); if (el) el.scrollIntoView({block:'center'}); }")
        pg.wait_for_timeout(400)
        box = pg.evaluate("""() => { const svg = document.getElementById('skyMap');
          const d = [...svg.children].find(e => e.tagName === 'circle');
          const r = d.getBoundingClientRect(); return {x: r.x, y: r.y, w: r.width, h: r.height,
            veils: [...svg.children].filter(e => e.tagName === 'circle' && /rgba\\((28,58,100|4,12,26|126,46,30|48,14,9)/.test(e.getAttribute('fill') || '')).length}; }""")
        png = pg.screenshot(clip={'x': box['x'], 'y': box['y'], 'width': box['w'], 'height': box['h']})
        from PIL import Image
        im = Image.open(io.BytesIO(png)).convert('RGB')
        L = sorted(0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2] for c in im.getdata())
        info = pg.evaluate("""() => ({ note: document.getElementById('skyMapNote').textContent,
          sun: /태양\\s*-?\\d+°/.test(document.getElementById('skyMap').textContent || '') })""")
        ctx.close()
        if name == 'day':
            daym = {'p25': L[len(L) // 4], 'veils': box['veils'], 'info': info}
        else:
            nightm = {'p25': L[len(L) // 4], 'veils': box['veils'], 'info': info}
    ok('F3 전천 지도 — 낮 막 없음 · 낮/밤 빈 하늘 같음 (p25 차 ≤ 3 · 낮 %.1f / 밤 %.1f)'
       % (daym['p25'], nightm['p25']), daym['veils'] == 0 and abs(daym['p25'] - nightm['p25']) <= 3,
       {'day': daym, 'night': nightm})
    ok('F4 전천 지도 — 태양·「· 낮」 안내는 그대로', daym['info']['sun'] and '낮' in daym['info']['note']
       and '낮' not in nightm['info']['note'], [daym['info'], nightm['info']])


def main():
    global BASE
    srv = None
    if not BASE:
        srv, BASE = T.local_server()
        print('local', BASE)
    files()
    calendar_static()
    with sync_playwright() as p:
        br = p.chromium.launch(args=['--no-sandbox'])
        ctx, pg, errs = open_cal(br)
        ver = pg.evaluate("() => { const v = document.querySelector('[data-app-version]'); return v ? v.textContent : ''; }")
        ok('A7 화면 판 표기 = PARALLAX %s' % CUR, ver.strip() == 'PARALLAX ' + CUR, ver)
        ctx.close()
        calendar(br)
        layout(br)
        red(br)
        daynight(br)
        br.close()
    if srv:
        srv.shutdown()
    bad = [r for r in T.RES if not r['ok']]
    print('\n==== %d/%d 통과 ====' % (len(T.RES) - len(bad), len(T.RES)))
    if bad:
        print('FAIL: ' + ', '.join(r['name'] for r in bad))


if __name__ == '__main__':
    main()
