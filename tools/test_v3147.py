#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🖼 PARALLAX v3.147 — 「오늘 밤 카드」의 밤의 띠 · 달 위상 그림

  v3.145 의 카드(점수·달·어둠·구름·맨눈 추천 3)에 v3.147 이 더한 것:
    · 밤의 띠 — 17시 → 다음 날 07시의 밝기 다섯 단계(낮·시민·항해·천문 박명·완전한 어둠),
      달이 떠 있던 시간, 한 시간 칸마다의 관측 지수를 한 줄에
    · 달 위상 그림(illum·차오름으로 그 밤 달 모양), 카드 부제의 관측지 성격(관측 명소·도시 기준)
  화면(밤 타임라인·시간별 차트)과 같은 값인지, 그림이 그 값을 실제로 칠했는지 픽셀로 확인합니다.

  A 판        — v3.147 · sw 2026-12-12.9 · 네 판 · 공지 · 기능 찾기
  B 밤의 띠   — 17→31시 · 10분 간격 85표본 · 어둠 비율 = 천문 어둠 · 시간별 지수 = 화면 값
  C 그림      — 픽셀로: 어둠/박명 밝기 · 달 금색 띠 · 막대 높이·색 · 가장 좋은 때 · 고른 시각
  D 달 위상   — illum 0·11·50·100 % 의 밝은 픽셀 비율
  E 모달·기기 — 360·390·1280 · 부제 · 저장 이름 · Esc · 레드라이트 · 콘솔 오류 0

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3147.py
  실서버: python3 tools/test_v3147.py https://parallax-kr.vercel.app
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
SHOT = pathlib.Path('/workspace/screenshots/v3147')
SHOT.mkdir(parents=True, exist_ok=True)

_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
_readme = (ROOT / 'README.md').read_text(encoding='utf-8')
_noti = (ROOT / 'data-notices.js').read_text(encoding='utf-8')
_nc = (ROOT / 'night-card.js').read_text(encoding='utf-8')
_home = (ROOT / 'index.html').read_text(encoding='utf-8')
_find = (ROOT / 'sitefind.js').read_text(encoding='utf-8')
CUR = 'v3.147'
SW_VER = re.search(r"var VERSION = '([^']+)';", _sw).group(1)

SITE = {'name': '양평 중미산천문대', 'lat': 37.5817, 'lon': 127.4593, 'bortle': 5}

DATA = r"""() => { const d = OneulBam.nightCardData();
  return JSON.parse(JSON.stringify({
    region: d.region, kind: d.placeKind, score: d.score, dateStr: d.dateStr, timeLabel: d.timeLabel,
    bortle: d.bortle, moon: d.moon, dark: d.dark, best: d.best, mark: d.mark,
    band: {from: d.band.from, to: d.band.to, stepMin: d.band.stepMin, samples: d.band.samples,
      levels: d.band.levels, moon: d.band.moon, darkFrac: d.band.darkFrac, moonFrac: d.band.moonFrac,
      hours: d.band.hours, darkStartAbs: d.band.darkStartAbs, darkEndAbs: d.band.darkEndAbs,
      sunsetAbs: d.band.sunsetAbs, sunriseAbs: d.band.sunriseAbs},
    hourly: (OneulBam.hourly() || []).map(h => ({abs: h.abs, score: h.score, tier: h.tier}))
  })); }"""

INFO = r"""() => { const l = NightCard.last();
  return { lines: l.lines, metrics: l.metrics, legend: l.legend, red: !!l.red,
    w: l.canvas.width, h: l.canvas.height,
    band: {x0: l.band.x0, x1: l.band.x1, yTop: l.band.yTop, yBot: l.band.yBot,
           barTop: l.band.barTop, barBot: l.band.barBot, hours: l.band.hours,
           labels: l.band.labels, mark: l.band.mark},
    sub: (document.getElementById('ncSub') || {}).textContent }; }"""

PIX = r"""(pts) => { const c = NightCard.last().canvas.getContext('2d');
  return pts.map(p => { const d = c.getImageData(p[0], p[1], 1, 1).data; return [d[0], d[1], d[2], d[3]]; }); }"""

# 달 위상 그림 — 원 안에서 밝은 픽셀 비율
MOONLIT = r"""(illum) => {
  const d0 = NightCard.data();
  const l = NightCard.build(Object.assign({}, d0, {moon: {name: '시험', illum: illum, waxing: true}}));
  const c = l.canvas.getContext('2d');
  const x = l.canvas.width - 84 - 46, y = 240, r = 42;
  const im = c.getImageData(x - r, y - r, r * 2, r * 2).data;
  let inside = 0, lit = 0;
  for (let j = 0; j < r * 2; j++) for (let i = 0; i < r * 2; i++) {
    const dx = i - r + 0.5, dy = j - r + 0.5;
    if (dx * dx + dy * dy > (r - 1) * (r - 1)) continue;
    inside++;
    const o = (j * r * 2 + i) * 4;
    const b = 0.299 * im[o] + 0.587 * im[o + 1] + 0.114 * im[o + 2];
    if (b > 120) lit++;
  }
  return { ratio: lit / inside, inside: inside };
}"""

CLIP = r"""() => { const m = document.getElementById('nightCardModal');
  const c = m.querySelector('.nc-card').getBoundingClientRect();
  const s = document.getElementById('ncSave').getBoundingClientRect();
  return { open: !m.hidden, card: [Math.round(c.left), Math.round(c.top), Math.round(c.right), Math.round(c.bottom)],
    save: [Math.round(s.left), Math.round(s.top), Math.round(s.right), Math.round(s.bottom)],
    vw: window.innerWidth, vh: window.innerHeight, scrollY: window.scrollY }; }"""


def mock_cloud(cloud_for):
    """Open-Meteo — 시각별 구름양을 정해 둡니다(관측 지수 모양을 시험별로 고정)."""
    def handler(route, req):
        u = urllib.parse.urlparse(req.url)
        q = urllib.parse.parse_qs(u.query)
        lats = (q.get('latitude', ['0'])[0] or '0').split(',')
        start = q.get('start_date', ['2026-12-12'])[0]
        d0 = dt.date.fromisoformat(start)
        rows = []
        for k in range(len(lats)):
            times, cc, pp, pm = [], [], [], []
            for d in range(2):
                day = (d0 + dt.timedelta(days=d)).isoformat()
                for h in range(24):
                    times.append('%sT%02d:00' % (day, h))
                    cc.append(cloud_for(h))
                    pp.append(2)
                    pm.append(0)
            rows.append({'latitude': float(lats[k]), 'longitude': 0, 'timezone': 'Asia/Seoul',
                         'hourly': {'time': times, 'cloud_cover': cc,
                                    'precipitation_probability': pp, 'precipitation': pm}})
        route.fulfill(status=200, content_type='application/json',
                      body=json.dumps(rows[0] if len(rows) == 1 else rows))
    return handler


def bright(px):
    return 0.299 * px[0] + 0.587 * px[1] + 0.114 * px[2]


def band_x(info, abs_h):
    b = info['band']
    return b['x0'] + (b['x1'] - b['x0']) * (abs_h - b['from']) / (b['to'] - b['from']) if 'from' in b else \
        b['x0'] + (b['x1'] - b['x0']) * (abs_h - 17) / 14.0


def hhmm(abs_h):
    h = int(abs_h) % 24
    m = int(round((abs_h - int(abs_h)) * 60))
    if m == 60:
        h = (h + 1) % 24
        m = 0
    return '%02d:%02d' % (h, m)


# ------------------------------------------------------------------ A 판
def section_source():
    m = re.search(r"const APP_PATCH = '(\d*)'", _app)
    ok('A1 app.js APP_PATCH ≥ 57 → v3.147', bool(m) and int(m.group(1) or 0) >= 57,
       {'patch': m.group(1) if m else None})
    # v3.148 갱신 — 이 판의 계약은 「2026-12-12.9 이상」(뒤 판이 캐시 번호를 올려도 통과)
    ok('A2 sw.js VERSION ≥ 2026-12-12.9', bool(re.match(r'^2026-12-12\.(\d+)$', SW_VER)) and
       int(SW_VER.rsplit('.', 1)[1]) >= 9, {'ver': SW_VER})
    pages = {}
    for n in ('index', 'mobile', 'desktop', '패럴랙스지도'):
        p = ROOT / (n + '.html')
        pages[n] = p.read_text(encoding='utf-8') if p.exists() else ''
    # v3.148 갱신 — 네 판의 표기 판이 v3.147 이상인지
    def _v(txt):
        hits = re.findall(r'PARALLAX v(\d+)\.(\d+)', txt or '')
        return max((int(a), int(b)) for a, b in hits) if hits else None
    bad = [k for k, v in pages.items() if not _v(v) or _v(v) < (3, 147)]
    ok('A3 네 판 모두 PARALLAX v3.147 이상', not bad, {'빠짐': bad, '판': {k: _v(v) for k, v in pages.items()}})
    ok('A4 README 첫 절이 v3.147 이상', _readme.lstrip().startswith('##') and
       max((int(a), int(b)) for a, b in re.findall(r'「v(\d+)\.(\d+)」', _readme[:1200]) or [('0', '0')]) >= (3, 147),
       {'head': _readme[:70]})
    ok('A5 공지사항(data-notices.js)에 v3.147 이상 항목',
       max((int(a), int(b)) for a, b in re.findall(r'v(\d+)\.(\d+)', _noti) or [('0', '0')]) >= (3, 147),
       {'n': _noti.count('3.148')})
    ok('A6 night-card.js 에 밤의 띠·달 위상 그리기', 'function drawBand(' in _nc and 'function moonDisk(' in _nc,
       {'drawBand': 'function drawBand(' in _nc, 'moonDisk': 'function moonDisk(' in _nc})
    ok('A7 카드 그림은 외부 요청·폰트 내려받기 없이 그린다',
       'http' not in _nc and 'fetch(' not in _nc and '@font-face' not in _nc, {})
    ok('A8 모달 부제에 id="ncSub" — 카드 내용을 한 줄로 설명', 'id="ncSub"' in _home, {})
    ok('A9 기능 찾기에 「밤의 띠」로 찾힘', '밤의 띠' in _find and 'nightcard' in _find, {})
    ok('A10 조작 사전이 밤의 띠를 설명', '밤의 띠' in _home and '17시' in _home, {})


# ------------------------------------------------------------------ B 밤의 띠 재료
def section_band(d, info):
    b = d['band']
    ok('B1 띠 구간 17시 → 31시(다음 날 07시)', b['from'] == 17 and b['to'] == 31, {'from': b['from'], 'to': b['to']})
    ok('B2 10분 간격 85표본(14시간 + 끝점)', b['stepMin'] == 10 and b['samples'] == 85 and len(b['levels']) == 85,
       {'step': b['stepMin'], 'samples': b['samples'], 'levels': len(b['levels'])})
    ok('B3 달 표본도 같은 길이', len(b['moon']) == b['samples'], {'moon': len(b['moon'])})
    # 어둠 비율 = 그 밤 천문 어둠 / 14시간
    dark_h = (b['darkEndAbs'] - b['darkStartAbs']) if (b['darkStartAbs'] and b['darkEndAbs']) else 0
    want = dark_h / 14.0
    ok('B4 완전한 어둠 비율이 그 밤 천문 어둠과 같다(±0.03)',
       abs(b['darkFrac'] - want) <= 0.03, {'darkFrac': b['darkFrac'], 'darkH': round(dark_h, 2), 'want': round(want, 3)})
    # 밝기 단계는 0 → 4 → 0 한 번의 어둠
    lv = b['levels']
    inside = [i for i, v in enumerate(lv) if v == 4]
    mono = not inside or (max(lv[:inside[0]] or [0]) <= 3 and max(lv[inside[-1] + 1:] or [0]) <= 3)
    ok('B5 밝기 단계가 낮 → 어둠 → 낮 한 번(어둠 구간 하나)', bool(inside) and mono,
       {'first': inside[0] if inside else None, 'last': inside[-1] if inside else None})
    ok('B6 띠의 어둠 시작이 화면의 「완전한 어둠」 시작과 같다',
       d['dark']['from'] == hhmm(b['darkStartAbs']), {'card': d['dark']['from'], 'band': hhmm(b['darkStartAbs'])})
    ok('B7 띠의 어둠 끝이 화면의 어둠 끝과 같다',
       d['dark']['to'] == hhmm(b['darkEndAbs']), {'card': d['dark']['to'], 'band': hhmm(b['darkEndAbs'])})
    ok('B8 달 떠 있는 시간이 띠에 있고 0보다 크다', 0 < b['moonFrac'] < 1,
       {'moonFrac': b['moonFrac'], 'h': round(b['moonFrac'] * 14, 2)})
    hr = b['hours']
    ok('B9 한 시간 칸 14개(17~30시)', len(hr) == 14 and hr[0]['abs'] == 17 and hr[-1]['abs'] == 30,
       {'n': len(hr), 'first': hr[0]['abs'] if hr else None, 'last': hr[-1]['abs'] if hr else None})
    hourly = {h['abs']: h for h in d['hourly']}
    diff = [(h['abs'], h['score'], hourly.get(h['abs'], {}).get('score')) for h in hr
            if h['score'] != hourly.get(h['abs'], {}).get('score')]
    ok('B10 띠의 시간별 지수가 화면 시간별 차트와 같은 값', not diff, {'diff': diff[:4]})
    idx = [i for i, h in enumerate(hr) if h['score'] is not None]
    contiguous = bool(idx) and idx == list(range(idx[0], idx[-1] + 1))
    ok('B11 지수가 있는 칸이 어두운 시간 안에서 끊기지 않는다(17시·07시는 제외)',
       contiguous and hr[0]['score'] is None and hr[-1]['score'] is None and idx[0] >= 1,
       {'idx': [idx[0], idx[-1]] if idx else None, '17': hr[0]['score'], '30': hr[-1]['score']})
    best = d['best']
    ok('B12 「가장 좋은 때」가 띠 안에 있다',
       best and 17 <= best.get('fromAbs', -1) and best.get('toAbs', -1) + 1 <= 31,
       best)


# ------------------------------------------------------------------ C 그림(픽셀)
def section_pixels(d, info):
    ok('C1 카드 크기 1080×1350', info['w'] == 1080 and info['h'] == 1350, {'w': info['w'], 'h': info['h']})
    ok('C2 카드 밖으로 나간 글자 0', info['metrics']['over'] == 0, info['metrics'])
    b = info['band']
    ok('C3 띠가 카드 폭 안(84 → 996)', b['x0'] == 84 and b['x1'] == 996,
       {'x0': b['x0'], 'x1': b['x1']})
    # 어둠 구간(00시) vs 시민박명(17:20) 밝기
    pts = [[int(84 + 912 * (24 - 17) / 14.0), 820], [int(84 + 912 * (17.33 - 17) / 14.0), 820],
           [int(84 + 912 * (18.5 - 17) / 14.0), 820], [540, 60]]
    px = info['_pix']
    ok('C4 어둠 구간이 박명 구간보다 어둡게 칠해짐', bright(px[0]) < bright(px[1]) - 12,
       {'dark': [round(v) for v in px[0]], 'civil': [round(v) for v in px[1]]})
    ok('C5 어둠 구간이 카드 배경과 구분된다(Δ ≥ 6)', abs(bright(px[0]) - bright(px[3])) >= 6,
       {'dark': round(bright(px[0]), 1), 'bg': round(bright(px[3]), 1)})
    # 달 떠 있는 시간 — 금색 띠(위 12px). 달이 진 뒤에는 금색이 없다
    lv_start = None
    for i, m in enumerate(d['band']['moon']):
        if m:
            lv_start = 17 + i * 10 / 60.0
            break
    up_x = int(84 + 912 * (lv_start + 0.4 - 17) / 14.0)
    down_x = int(84 + 912 * (27 - 17) / 14.0)
    px2 = info['_pix2']
    gold_up = px2[0][0] > px2[0][2] + 25 and px2[0][0] > 150
    gold_down = px2[1][0] > px2[1][2] + 25
    ok('C6 달 떠 있는 구간에만 금색 띠', gold_up and not gold_down,
       {'up': px2[0], 'down': px2[1]})
    ok('C9 시간 눈금 7개(18·20·22·00·02·04·06시)', len(b['labels']) == 7 and
       [x['text'] for x in b['labels']] == ['18시', '20시', '22시', '00시', '02시', '04시', '06시'],
       [x['text'] for x in b['labels']])
    labels = [x['text'] for x in b['labels']]
    ok('C10 눈금이 띠 안에 고르게', all(84 <= x['x'] <= 996 for x in b['labels']), [x['x'] for x in b['labels']])
    ok('C11 고른 시각(22:00) 표시가 그 자리에',
       b['mark'] == 22 and abs(info['hourx22'] - (84 + 912 * 5.5 / 14.0)) < 3,
       {'mark': b['mark'], 'x22': info['hourx22']})


def section_bars(d, info):
    """시간별 막대 — 높은 칸은 위까지 칠해지고, 낮은 칸은 그 자리가 비어 있다."""
    b = info['band']
    scored = [h for h in b['hours'] if h['score'] is not None]
    hi = max(scored, key=lambda h: h['score'])
    lo = min(scored, key=lambda h: h['score'])
    ok('C7 막대 높이가 그 시간 지수를 따른다(높은 칸은 위까지, 낮은 칸은 비어 있음)',
       hi['score'] - lo['score'] >= 20 and bright(info['_pix3'][0]) > bright(info['_pix3'][1]) + 25,
       {'hi': hi['score'], 'lo': lo['score'], 'hiPx': [round(v) for v in info['_pix3'][0]],
        'loPx': [round(v) for v in info['_pix3'][1]]})
    tier_rgb = {'t4': (126, 224, 192), 't3': (143, 184, 255), 't2': (255, 212, 121), 't1': (139, 150, 171)}
    want = tier_rgb.get(hi['tier'] or 't1')
    p = info['_pix3'][0]
    near = abs(p[0] - want[0]) <= 26 and abs(p[1] - want[1]) <= 26 and abs(p[2] - want[2]) <= 26
    ok('C8 막대 색이 그 지수의 네 단계 색', near, {'tier': hi['tier'], 'px': [round(v) for v in p], 'want': want})


def section_best(d_flat, info_flat, d_var, info_var):
    """가장 좋은 때 — 지수가 밤새 비슷하면 금색 줄을 긋지 않고, 구간이 있으면 그 위에 긋습니다."""
    ok('C12 지수가 밤새 비슷하면 금색 구간 줄을 긋지 않는다',
       bool(d_flat['best'] and d_flat['best']['flat']) and not info_flat['_goldline'],
       {'flat': d_flat['best'] and d_flat['best']['flat'], 'line': info_flat['_goldline']})
    ok('C13 구간이 있으면 그 구간 위에 금색 줄', info_var['_goldline'],
       {'best': d_var.get('best'), 'line': info_var['_goldline']})


# ------------------------------------------------------------------ D 달 위상
def section_moon(pg):
    r11 = pg.evaluate(MOONLIT, 11)
    r50 = pg.evaluate(MOONLIT, 50)
    r100 = pg.evaluate(MOONLIT, 100)
    r0 = pg.evaluate(MOONLIT, 0)
    ok('D1 11% 초승달 — 밝은 픽셀 11% 안팎(3~22%)', 0.03 <= r11['ratio'] <= 0.22, r11)
    ok('D2 반달 — 50% 안팎', 0.40 <= r50['ratio'] <= 0.60, r50)
    ok('D3 보름달 — 100% 안팎', r100['ratio'] >= 0.93, r100)
    ok('D4 삭 — 밝은 픽셀 2% 미만', r0['ratio'] <= 0.02, r0)


def section_modal(br, base):
    ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#today', viewport=(360, 800), mobile=True,
                                init_extra="try{localStorage.setItem('bw.live.conArt','0');}catch(e){}")
    pg.route('https://api.open-meteo.com/**', mock_cloud(lambda h: 12))
    pg.evaluate("() => { const f=document.getElementById('firstVisit'); if (f) f.hidden=true; }")
    pg.evaluate("() => OneulBam.setViewDate('2026-12-12','22:00')")
    pg.wait_for_timeout(700)
    pg.evaluate("() => NightCard.open()")
    pg.wait_for_timeout(500)
    c = pg.evaluate(CLIP)
    inside = c['card'][0] >= -1 and c['card'][2] <= c['vw'] + 1 and c['card'][1] >= -1
    ok('E1 360폭에서 카드 창이 화면 안', c['open'] and inside, c)
    ok('E2 360폭에서 저장 버튼이 화면에 보인다', c['save'][3] <= c['vh'] + 1 and c['save'][1] >= 0, c['save'])
    info = pg.evaluate(INFO)
    sub = info['sub'] or ''
    ok('E3 모달 부제가 지역·날짜·지수를 담는다', '서울' in sub and '12월 12일' in sub and '관측 지수' in sub, {'sub': sub})
    ok('E4 부제가 밤의 띠를 알린다', '밤의 띠' in sub, {'sub': sub})
    ok('E5 범례가 4가지 이상(어둠·박명·달·지수)',
       len(info['legend']['items']) >= 4 and '달 떠 있음' in info['legend']['items'], info['legend'])
    save = pg.evaluate("async () => await NightCard.save()")
    ok('E6 저장 파일 이름이 parallax-날짜-지역.png', bool(save) and save['name'] == 'parallax-2026-12-12-서울.png',
       save)
    ok('E7 저장한 PNG 크기가 50KB 이상', bool(save) and save['bytes'] > 50000, save)
    pg.evaluate("() => document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape'}))")
    pg.wait_for_timeout(200)
    ok('E8 Esc 로 닫힘', pg.evaluate("() => !NightCard.isOpen()"), {})
    ok('E9 모바일 360 콘솔 오류 0', not errs, errs[:3])
    ctx.close()

    # 1280 — 카드 창이 화면을 넘지 않고 저장 버튼이 보인다
    ctx, pg, errs = T.open_page(br, base, 'desktop.html', '#today', viewport=(1280, 800), mobile=False)
    pg.route('https://api.open-meteo.com/**', mock_cloud(lambda h: 12))
    pg.evaluate("() => OneulBam.setViewDate('2026-12-12','22:00')")
    pg.wait_for_timeout(700)
    pg.evaluate("() => NightCard.open()")
    pg.wait_for_timeout(500)
    c = pg.evaluate(CLIP)
    ok('E10 1280에서 카드 창이 화면 안(넓이 620 이하)', c['open'] and (c['card'][2] - c['card'][0]) <= 620 and c['card'][1] >= 0,
       c)
    ok('E11 1280에서 저장 버튼이 보인다', c['save'][3] <= c['vh'] + 1, c['save'])
    info = pg.evaluate(INFO)
    ok('E12 1280 카드도 글자 넘침 0', info['metrics']['over'] == 0, info['metrics'])
    # 레드라이트 — 붉은 팔레트
    pg.evaluate("() => { NightCard.close(); document.getElementById('btnRed').click(); }")
    pg.wait_for_timeout(400)
    pg.evaluate("() => NightCard.open()")
    pg.wait_for_timeout(500)
    red = pg.evaluate(r"""() => { const c = NightCard.last().canvas.getContext('2d');
      const d = c.getImageData(0, 0, 1080, 1350).data; let r = 0, b = 0, n = 0;
      for (let i = 0; i < d.length; i += 4 * 97) { r += d[i]; b += d[i + 2]; n++; }
      return { r: r / n, b: b / n, red: NightCard.last().red }; }""")
    ok('E13 레드라이트에서는 붉은 팔레트', red['red'] and red['r'] > red['b'] + 12,
       {'r': round(red['r'], 1), 'b': round(red['b'], 1)})
    ok('E14 데스크톱 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


def main():
    section_source()
    srv, base = (None, BASE) if REMOTE else T.local_server()
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch(args=['--no-sandbox'])
            # ── ① 지수가 밤새 비슷한 밤(맑음 12%) — 관측 명소를 골라 카드에 그 이름이 실리는지
            ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#today', viewport=(390, 844), mobile=True)
            pg.route('https://api.open-meteo.com/**', mock_cloud(lambda h: 12))
            pg.evaluate("() => { const f=document.getElementById('firstVisit'); if (f) f.hidden=true; }")
            pg.evaluate("(s) => OneulBam.setSite(s, '시험')", SITE)
            pg.evaluate("() => OneulBam.setViewDate('2026-12-12','22:00')")
            pg.wait_for_timeout(900)
            d = pg.evaluate(DATA)
            ok('B13 고른 관측 명소가 카드 제목에 실린다',
               d['region'] == SITE['name'] and d['kind'] == '관측 명소' and d['bortle'] == 5,
               {'region': d['region'], 'kind': d['kind'], 'bortle': d['bortle']})
            ok('B14 시각을 고르면 카드 부제가 그 시각', '22:00' in d['timeLabel'], {'timeLabel': d['timeLabel']})
            ok('B15 고른 시각 표시가 22시', d['mark']['abs'] == 22 and d['mark']['label'] == '고른 시각', d['mark'])
            pg.evaluate("() => NightCard.open()")
            pg.wait_for_timeout(500)
            info_flat = pg.evaluate(INFO)
            info_flat['_pix'] = pg.evaluate(PIX, [[int(84 + 912 * (24 - 17) / 14.0), 820],
                                                  [int(84 + 912 * (17.33 - 17) / 14.0), 820],
                                                  [int(84 + 912 * (18.5 - 17) / 14.0), 820], [540, 60]])
            moon_start = next((17 + i * 10 / 60.0 for i, m in enumerate(d['band']['moon']) if m), 18)
            info_flat['_pix2'] = pg.evaluate(PIX, [[int(84 + 912 * (moon_start + 0.4 - 17) / 14.0), 792],
                                                   [int(84 + 912 * (27 - 17) / 14.0), 792]])
            info_flat['hourx22'] = next((x['x'] for x in info_flat['band']['hours'] if x['abs'] == 22), 0)
            # 가장 좋은 때 금색 줄 — 띠 바로 위(y = barTop-12) 에 금색이 있는지
            info_flat['_goldline'] = _gold(pg, info_flat, d)
            _png(pg, 'card_flat.png')
            pg.screenshot(path=str(SHOT / 'p390_card_modal.png'))
            section_band(d, info_flat)
            section_pixels(d, info_flat)
            section_moon(pg)
            ok('B16 맑은 밤 390 콘솔 오류 0', not errs, errs[:3])
            ctx.close()

            # ── ② 시간마다 지수가 다른 밤(18~22시 흐림 78% · 23시 이후 맑음 5%) — 구간이 생긴다
            ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#today', viewport=(390, 844), mobile=True)
            pg.route('https://api.open-meteo.com/**', mock_cloud(lambda h: 78 if 18 <= h <= 22 else (5 if h >= 23 or h <= 5 else 40)))
            pg.evaluate("() => { const f=document.getElementById('firstVisit'); if (f) f.hidden=true; }")
            pg.evaluate("() => OneulBam.setViewDate('2026-12-12','22:00')")
            pg.wait_for_timeout(900)
            d2 = pg.evaluate(DATA)
            pg.evaluate("() => NightCard.open()")
            pg.wait_for_timeout(500)
            info_var = pg.evaluate(INFO)
            info_var['_goldline'] = _gold(pg, info_var, d2)
            info_var['best'] = d2['best']
            hrs = {h['abs']: h['score'] for h in d2['band']['hours']}
            ok('B17 시간마다 지수가 다르면 띠 막대도 다르다',
               hrs.get(20) is not None and hrs.get(25) is not None and hrs[25] - hrs[20] >= 20,
               {'20': hrs.get(20), '25': hrs.get(25)})
            ok('B18 그때 「가장 좋은 때」는 늦은 밤 구간', bool(d2['best']) and d2['best']['fromAbs'] >= 23 and
               not d2['best']['flat'], d2['best'])
            _sc = {h['abs']: h for h in info_var['band']['hours']}
            _hi = max([h for h in _sc.values() if h['score'] is not None], key=lambda h: h['score'])
            _lo = min([h for h in _sc.values() if h['score'] is not None], key=lambda h: h['score'])
            _bb = info_var['band']['barBot']
            info_var['_pix3'] = pg.evaluate(PIX, [
                [int(_hi['x']), int(_bb - (6 + 22 * _hi['score'] / 100.0) + 3)],
                [int(_lo['x']), int(_bb - (6 + 22 * _lo['score'] / 100.0) - 4)]])
            section_bars(d2, info_var)
            section_best(d, info_flat, d2, info_var)
            ok('B19 변동 밤 콘솔 오류 0', not errs, errs[:3])
            import base64
            _png(pg, 'card_variable.png')
            pg.screenshot(path=str(SHOT / 'p390_card_variable.png'))
            ctx.close()

            # ── ③ 기기·모달
            section_modal(br, base)
            br.close()
    finally:
        if srv:
            srv.shutdown()

    bad = [r for r in T.RES if not r['ok']]
    print('\n요약 — %d/%d 통과' % (len(T.RES) - len(bad), len(T.RES)))
    for r in bad:
        print('  FAIL', r['name'], json.dumps(r['detail'], ensure_ascii=False)[:300])
    sys.exit(1 if bad else 0)


def _png(pg, name):
    import base64
    url = pg.evaluate("() => NightCard.last().canvas.toDataURL('image/png')")
    (SHOT / name).write_bytes(base64.b64decode(url.split(',', 1)[1]))


def _gold(pg, info, d):
    """「가장 좋은 때」 금색 줄이 띠 위(y = barTop-12)에 그려졌는지 픽셀로."""
    best = d.get('best')
    if not best or best.get('flat') or best.get('fromAbs') is None:
        return False
    x0 = info['band']['x0'] + (info['band']['x1'] - info['band']['x0']) * (best['fromAbs'] + 0.5 - 17) / 14.0
    px = pg.evaluate(PIX, [[int(x0), info['band']['yTop'] - 10]])
    p = px[0]
    return p[0] > 180 and p[1] > 140 and p[0] > p[2] + 25


if __name__ == '__main__':
    main()
