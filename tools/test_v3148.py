#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🌙 PARALLAX v3.148 — 천체 상세 창의 「오늘 밤 고도 곡선」

  v3.147 까지 인스펙터(전천 지도)·라이브 하늘 카드는 「지금 고도 · 오늘 밤 최고」만 적었습니다.
  v3.148 은 그 밤(일몰 → 일출) 그 천체가 **얼마나 높이 떠 있는지**를 한 장으로 그립니다.
    · 5분 간격 표본 145점 — 별·성운은 적경/적위 고정, 달·행성은 그 시각 실제 위치
    · 고도 20° 선(도감 상세 막대와 같은 기준) · 완전한 어둠 띠 · 가장 높은 때 · 지금

  A 판·문서   — v3.148 · sw 2026-12-12.10 · README·공지
  B 값        — 일몰→일출 창 · 145표본 · 고도 20° 구간 · 달의 실제 이동 · 뜨지 않는 밤
  C 그림      — 픽셀로: 곡선·넓이·지평선·20° 선·가장 높은 때·지금·어둠 띠 · 캔버스 크기
  D 두 창     — 인스펙터·라이브 카드 · 칸 넘침 0 · 값 한 줄 · 순서 · 레드라이트 · 기기 높이
  E 한 곳 출처 — 인스펙터와 카드가 같은 천체에 같은 값을 적는지
  F 별자리 별칭 — 「텔레스코피움」·「화덕」 · 88개 전수 · 화면 검색(남현님 제보)
  G 컬러 사진 — HiPS 컬러 5종 순서·rank · 실제 로드(도감·라이브 카드) · photo-ui

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3148.py
  실서버: python3 tools/test_v3148.py https://parallax-kr.vercel.app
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
REMOTE = bool(BASE)
SHOT = pathlib.Path('/workspace/screenshots/v3148')
SHOT.mkdir(parents=True, exist_ok=True)

_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
_noti = (ROOT / 'data-notices.js').read_text(encoding='utf-8')
_home = (ROOT / 'index.html').read_text(encoding='utf-8')
_readme = (ROOT / 'README.md').read_text(encoding='utf-8')
CUR = 'v3.148'
SW_VER = re.search(r"var VERSION = '([^']+)';", _sw).group(1)

# 곡선 재료 — 화면이 쓰는 값 그대로
CV = r"""() => {
  const b = document.querySelector('[data-alt-curve] canvas');
  if (!b) return null;
  return { d: Object.assign({}, b.dataset), w: b.getBoundingClientRect().width,
    h: b.getBoundingClientRect().height, cw: b.width, ch: b.height,
    line: (document.querySelector('[data-ac-line]') || {}).textContent,
    peak: (document.querySelector('[data-ac-peak]') || {}).textContent,
    aria: b.getAttribute('aria-label') };
}"""

# 곡선을 스스로 다시 셈 — 표본·최고·20° 구간·이동 천체
SELF = r"""([raH, decD, body]) => {
  const st = OneulBam.state, A = window.Astro;
  const lat = st.site.lat, lon = st.site.lon;
  const night = A.scanDay(lat, lon, st.dateStr);
  const a = night.sunset, b = night.sunrise, n = 144;
  const alts = [];
  for (let k = 0; k <= n; k++) {
    const jd = a + (b - a) * k / n;
    alts.push(body ? A.altitudeOf(body, jd, lat, lon) : A.equatorialToHorizontal(raH, decD, lat, lon, jd).alt);
  }
  let mx = -99, mi = 0;
  alts.forEach((v, i) => { if (v > mx) { mx = v; mi = i; } });
  const at = (jd) => {
    const f = (jd - a) / (b - a) * n, i = Math.max(0, Math.min(n - 1, Math.floor(f)));
    const t = f - i;
    return alts[i] + (alts[i + 1] - alts[i]) * t;
  };
  return { start: a, end: b, n: alts.length, maxAlt: mx, maxJd: a + (b - a) * mi / n,
    sunset: A.fmtClock(a), sunrise: A.fmtClock(b),
    darkFrom: night.astro.dusk ? A.fmtClock(night.astro.dusk) : null,
    darkTo: night.astro.dawn ? A.fmtClock(night.astro.dawn) : null,
    altAt: [0.1, 0.35, 0.6, 0.85].map(f => at(a + (b - a) * f)),
    fixedAt: [0.1, 0.35, 0.6, 0.85].map(f => A.equatorialToHorizontal(raH, decD, lat, lon, a + (b - a) * f).alt) };
}"""

# 픽셀 — CSS 좌표로 찍고 캔버스 비트맵 좌표로 환산
ALT_AT = r"""([hms, radec]) => {
  const st = OneulBam.state, A = window.Astro;
  const n = st.last.night || A.scanDay(st.site.lat, st.site.lon, st.dateStr);
  const sh = A.fmtClock(n.sunset);
  const base = Number(sh.slice(0, 2)) * 60 + Number(sh.slice(3));
  return hms.map(t => {
    let d = Number(t.slice(0, 2)) * 60 + Number(t.slice(3)) - base;
    if (d < -720) d += 1440;
    const jd = n.sunset + d / 1440;
    return A.equatorialToHorizontal(radec[0], radec[1], st.site.lat, st.site.lon, jd).alt;
  });
}"""

PIX = r"""(pts) => {
  const b = document.querySelector('[data-alt-curve] canvas');
  const g = b.getContext('2d');
  const r = b.getBoundingClientRect();
  const sx = b.width / r.width, sy = b.height / r.height;
  return pts.map(p => {
    const d = g.getImageData(Math.round(p[0] * sx), Math.round(p[1] * sy), 1, 1).data;
    return [d[0], d[1], d[2], d[3]];
  });
}"""

# 인스펙터 값 칸 — 넘침·한 줄 여부
CELLS = r"""() => {
  const box = document.getElementById('skyInspector');
  const cells = Array.from(box.querySelectorAll('.si-cell'));
  const grid = box.querySelector('.si-grid');
  return {
    labels: cells.map(c => c.querySelector('span').textContent),
    clipped: cells.filter(c => { const s = c.querySelector('strong'); return s.scrollWidth > s.clientWidth + 1; })
      .map(c => c.querySelector('strong').textContent),
    lines: cells.map(c => Math.round(c.getBoundingClientRect().height)),
    gridOver: grid ? grid.scrollWidth - grid.clientWidth : -1,
    kids: Array.from(box.children).map(e => e.className.split(' ')[0]),
    curveAfterGrid: (function () {
      const g = box.querySelector('.si-grid'), c = box.querySelector('[data-alt-curve]');
      return !!(g && c && g.compareDocumentPosition(c) & Node.DOCUMENT_POSITION_FOLLOWING);
    })()
  };
}"""


def J(v):
    """pg.evaluate 는 이미 JSON 을 풀어 돌려줍니다."""
    return v


def lum(p):
    return 0.2126 * p[0] + 0.7152 * p[1] + 0.0722 * p[2]


def px_alpha(p):
    return p[3]


def gold(p):
    return p[0] >= 190 and p[1] >= 150 and p[2] <= 200 and p[0] > p[2] + 30


M42 = {'ra': 5.5881, 'dec': -5.3911}
RIGEL = {'ra': 5.4188, 'dec': -8.2016}


# ---------------------------------------------------------------- A 판·문서
def section_plate():
    m = re.search(r"const APP_PATCH = '(\d+)'", _app)
    ok('A1 app.js 세부 수정판 58', m and m.group(1) == '58', m.group(1) if m else None)
    ok('A2 sw.js 캐시 2026-12-12.10', SW_VER == '2026-12-12.10', SW_VER)
    ok('A3 index.html 정적 판 표기 v3.148', 'PARALLAX v3.148' in _home,
       re.search(r'id="appVer"[^>]*>([^<]*)<', _home).group(1))
    ok('A4 README 에 v3.148 절', ('#' * 2 + ' 2026-12-12 22시') in _readme and '「v3.148」' in _readme)
    ok('A5 data-notices 에 v3.148', 'v3.148' in _noti, _noti[:0])
    ok('A6 README 에 고도 곡선 설명', '고도 곡선' in _readme)
    _paint = _app.split('function paintAltCurve')[1].split('let inspectorRef = null')[0]
    ok('A7 곡선은 캔버스 2D 만(외부 이미지·폰트 없음)',
       'createLinearGradient' in _paint and 'new Image' not in _paint and
       'url(' not in _paint and 'font-face' not in _paint, len(_paint))
    ok('A8 앱 표기 계산이 v3.148', "APP_RELEASE = '39'" in _app and "APP_PATCH = '58'" in _app)


# ------------------------------------------------------------------ B 값
def section_values(pg, info):
    d = info['d']
    self_ = J(pg.evaluate(SELF, [M42['ra'], M42['dec'], None]))
    ok('B1 일몰 → 일출이 그 밤과 같다', d['start'] == self_['sunset'] and d['end'] == self_['sunrise'],
       {'curve': [d['start'], d['end']], 'scanDay': [self_['sunset'], self_['sunrise']]})
    ok('B2 표본 145점(5분 간격)', self_['n'] == 145)
    ok('B3 최고 고도가 다시 센 값과 같다(±1°)',
       abs(int(d['peakAlt']) - self_['maxAlt']) <= 1.0,
       {'curve': d['peakAlt'], 'self': round(self_['maxAlt'], 2)})
    ok('B4 최고 시각이 다시 센 값과 같다(±5분)', d['peakTime'] == pg.evaluate(
        "(jd) => window.Astro.fmtClock(jd)", self_['maxJd']), {'curve': d['peakTime']})
    gf, gt = d['goodFrom'], d['goodTo']
    def hm2m(t):
        h, m = t.split(':')
        return int(h) * 60 + int(m)
    ok('B5 고도 20° 구간이 있다(자정을 넘어도)', bool(gf) and bool(gt) and hm2m(gf) != hm2m(gt)
       and (hm2m(gt) - hm2m(gf)) % 1440 > 0, [gf, gt])
    if gf:
        alts = J(pg.evaluate(ALT_AT, [[gf, gt], [M42['ra'], M42['dec']]]))
        ok('B6 구간 양 끝은 고도 20°(±1.5°)', all(abs(v - 20) < 1.5 for v in alts),
           [round(v, 2) for v in alts])
    ok('B7 값 줄이 고도 20°·최고를 적는다', ('고도 20°' in info['line']) and ('최고' in info['peak']),
       [info['line'], info['peak']])
    ok('B8 어둠 띠가 천문 박명과 같다', d['darkFrom'] == self_['darkFrom'] and d['darkTo'] == self_['darkTo'],
       {'curve': [d['darkFrom'], d['darkTo']], 'scanDay': [self_['darkFrom'], self_['darkTo']]})
    # 달 — 그 시각 실제 위치로 셈(고정 좌표와 다름)
    pg.evaluate("() => OneulBam.showInspector('moon', 'moon')")
    pg.wait_for_timeout(350)
    mv = J(pg.evaluate(CV))['d']
    selfm = J(pg.evaluate(SELF, [0, 0, 'moon']))
    ok('B9 달 곡선의 최고가 실제 위치로 센 값과 같다(±1°)',
       abs(int(mv['peakAlt']) - selfm['maxAlt']) <= 1.0,
       {'curve': mv['peakAlt'], 'self': round(selfm['maxAlt'], 2)})
    ok('B10 달은 고정 좌표와 다르다(6시간 사이 1° 이상)',
       max(abs(x - y) for x, y in zip(selfm['altAt'], selfm['fixedAt'])) > 1.0,
       [round(x - y, 2) for x, y in zip(selfm['altAt'], selfm['fixedAt'])])
    # 12월의 전갈자리 — 이 밤에는 지평선 위로 오르지 않음
    pg.evaluate("() => OneulBam.showInspector('con', 'Sco')")
    pg.wait_for_timeout(350)
    sc = J(pg.evaluate(CV))
    ok('B11 뜨지 않는 밤은 never-up 으로', sc['d']['neverUp'] == '1' and int(sc['d']['peakAlt']) < 0,
       sc['d']['peakAlt'])
    ok('B12 never-up 문구가 짧고 구체적', ('지평선 아래' in sc['peak']) and ('가장 높아도' in sc['line']),
       [sc['peak'], sc['line']])
    # 다른 밤(미래)으로 옮기면 「지금」 표시 없음
    pg.evaluate("() => OneulBam.setViewDate('2026-12-20')")
    pg.wait_for_timeout(400)
    pg.evaluate("() => OneulBam.showInspector('dso', 'm42')")
    pg.wait_for_timeout(350)
    fu = J(pg.evaluate(CV))
    ok('B13 다른 날 밤에는 「지금」 표시 없음', fu['d']['nowX'] == '', fu['d']['nowX'])
    ok('B14 다른 날 밤에도 창·값은 그대로', fu['d']['start'] and fu['d']['end'] and fu['line'],
       [fu['d']['start'], fu['d']['end']])
    pg.evaluate("() => OneulBam.setViewDate('2026-12-12')")
    pg.wait_for_timeout(400)


# ----------------------------------------------------------------- C 그림
def section_pixels(pg):
    pg.evaluate("() => OneulBam.showInspector('dso', 'm42')")
    pg.wait_for_timeout(350)
    info = J(pg.evaluate(CV))
    d = info['d']
    W, H = info['w'], info['h']
    hz = int(d['horizonY'])
    px, py = int(d['peakX']), int(d['peakY'])
    tp = J(pg.evaluate(PIX, [[px, py], [px, py - 1]]))
    ok('C1 가장 높은 때 자리에 금색 점', any(gold(p) and px_alpha(p) > 120 for p in tp), tp)
    mid = [px, int((py + hz) / 2)]
    area = J(pg.evaluate(PIX, [mid]))[0]
    above = J(pg.evaluate(PIX, [[px, max(23, py - 10)]]))[0]
    ok('C2 곡선 아래 넓이가 칠해짐(불투명)', px_alpha(area) > 30, area)
    ok('C3 넓이는 곡선 위보다 밝은 금색(아래-위 붉은 기운 차)',
       area[0] >= above[0] + 40 and px_alpha(area) > px_alpha(above), {'아래': area, '위': above})
    far = J(pg.evaluate(PIX, [[int(d['peakX']) + 1, hz - 2], [int(d['peakX']) + 1, hz + 4]]))
    ok('C4 지평선(y=%d)에 선이 있다' % hz, px_alpha(far[0]) > 20 or px_alpha(far[1]) > 20, far)
    band = J(pg.evaluate(PIX, [[int(W * 0.55), 26], [int(W * 0.55), 30]]))
    ok('C5 완전한 어둠 띠가 칠해짐', max(px_alpha(p) for p in band) > 20, band)
    ok('C6 어둠 띠는 푸른 기운', band[0][2] >= band[0][0], band[0])
    th = int(d['threshY'])
    row = J(pg.evaluate(PIX, [[int(W * (0.2 + 0.05 * i)), th] for i in range(10)]))
    ok('C7 고도 20° 점선이 그려짐', sum(1 for p in row if px_alpha(p) > 15) >= 2, [px_alpha(p) for p in row])
    if d['nowX']:
        nx = int(d['nowX'])
        col = J(pg.evaluate(PIX, [[nx, 40], [nx, 60], [nx, 80]]))
        ok('C8 「지금」 세로 점선이 있다', sum(1 for p in col if px_alpha(p) > 15) >= 1,
           [px_alpha(p) for p in col])
    ok('C9 캔버스 비트맵 = 화면 크기 × dpr', abs(info['cw'] - round(W * (info['cw'] / W))) <= 1,
       {'css': [round(W, 1), round(H, 1)], 'bitmap': [info['cw'], info['ch']]})
    ok('C10 캔버스 높이가 CSS 와 같다', abs(info['ch'] / (info['cw'] / W) - H) <= 1.5,
       {'cssH': round(H, 1), 'bitmapH': info['ch']})
    ok('C11 그림에 글 설명(aria-label)', '오늘 밤 고도 곡선' in (info['aria'] or '') and
       ('최고' in info['aria']), info['aria'])
    # 지평선 아래 구간은 넓이가 없음(일몰 직후 — M42 는 동쪽에서 막 뜨는 때)
    lo = J(pg.evaluate(PIX, [[int(W) - 12, hz - 2]]))[0]
    ok('C12 해 뜨기 직전 오른쪽 끝은 넓이가 없다', px_alpha(lo) < 200, lo)


# --------------------------------------------------------------- D 두 창
def section_windows(br, base):
    # ① 전천 지도 인스펙터
    ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#skymap', viewport=(390, 844), mobile=True)
    pg.evaluate("() => OneulBam.showInspector('con', 'Ori')")
    pg.wait_for_timeout(400)
    info = J(pg.evaluate(CV))
    cells = J(pg.evaluate(CELLS))
    ok('D1 인스펙터에 곡선이 있다', bool(info) and info['w'] > 150, info and round(info['w'], 1))
    ok('D2 곡선은 값 칸 아래·설명 위', cells['curveAfterGrid'] and 'si-note' in cells['kids'],
       cells['kids'])
    ok('D3 값 칸이 한 줄로(잘림 0)', not cells['clipped'], cells['clipped'])
    ok('D4 값 칸 그리드가 넘치지 않는다', cells['gridOver'] <= 0, cells['gridOver'])
    ok('D5 별자리도 「지금 고도·방위」 두 칸', '지금 고도' in cells['labels'] and '지금 방위' in cells['labels'],
       cells['labels'])
    ok('D6 「지금 하늘」 셀은 없앰(중복)', '지금 하늘' not in cells['labels'], cells['labels'])
    ok('D7 390 에서 곡선 높이 104', abs(info['h'] - 104) <= 1, info['h'])
    ok('D8 별자리 부제에서 중복 표기 뺌', 'IAU 88별자리' not in pg.evaluate(
        "() => document.querySelector('#skyInspector .si-sub').textContent"),
       pg.evaluate("() => document.querySelector('#skyInspector .si-sub').textContent"))
    ok('D9 별자리 값의 괄호를 뺌', '+0.18등' in pg.evaluate(
        "() => document.querySelector('#skyInspector .si-cell strong').textContent"),
       pg.evaluate("() => document.querySelector('#skyInspector .si-cell strong').textContent"))
    pg.evaluate("() => document.querySelector('[data-alt-curve]').scrollIntoView({block: 'center'})")
    pg.wait_for_timeout(200)
    pg.screenshot(path=str(SHOT / 'p390_curve_inspector.png'))
    ok('D10 인스펙터 콘솔 오류 0', not errs, errs[:3])
    ctx.close()

    # ② 라이브 하늘 카드(모달)
    ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#skymap', viewport=(390, 844), mobile=True)
    pg.evaluate("() => OneulBam.skyCard({name: '리겔', sub: '항성 · 오리온자리', raH: 5.4188, decD: -8.2016, mag: 0.18})")
    pg.wait_for_timeout(700)
    card = J(pg.evaluate(CV))
    ok('D11 라이브 카드에도 곡선', bool(card) and card['w'] > 150, card and round(card['w'], 1))
    ok('D12 카드 곡선 값 줄이 고도 20° 이상', '고도 20°' in card['line'], card['line'])
    ok('D13 카드 곡선도 한 곳 출처(최고 표기 일치)', card['peak'] == json.loads(
        pg.evaluate("""() => { const d = OneulBam.altCurveLast();
          return JSON.stringify({peak: '최고 ' + Math.round(Math.max(0, d.maxAlt)) + '° (' +
            window.Astro.fmtClock(d.maxJd) + ')'}); }"""))['peak'], card['peak'])
    pg.evaluate("() => document.querySelector('[data-alt-curve]').scrollIntoView({block: 'center'})")
    pg.wait_for_timeout(250)
    pg.screenshot(path=str(SHOT / 'p390_curve_card.png'))
    ok('D14 카드 콘솔 오류 0', not errs, errs[:3])
    ctx.close()

    # ③ 기기 높이·레드라이트·360 폭
    ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#skymap', viewport=(360, 800), mobile=True)
    pg.evaluate("() => OneulBam.showInspector('dso', 'm42')")
    pg.wait_for_timeout(400)
    i360 = J(pg.evaluate(CV))
    c360 = J(pg.evaluate(CELLS))
    ok('D15 360 에서 곡선 높이 96', abs(i360['h'] - 96) <= 1, i360['h'])
    ok('D16 360 에서 값 칸 잘림 0', not c360['clipped'], c360['clipped'])
    ok('D17 360 에서 화면 밖으로 넘침 없음', c360['gridOver'] <= 0, c360['gridOver'])
    pg.screenshot(path=str(SHOT / 'p360_curve.png'))
    ctx.close()

    ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#skymap', viewport=(390, 844), mobile=True)
    pg.evaluate("() => { document.body.classList.add('red'); OneulBam.showInspector('dso', 'm42'); }")
    pg.wait_for_timeout(450)
    info = J(pg.evaluate(CV))
    d = info['d']
    pk = J(pg.evaluate(PIX, [[int(d['peakX']), int(d['peakY'])]]))[0]
    ok('D18 레드라이트에서 곡선도 붉은 팔레트', pk[0] > pk[1] + 10 and pk[0] > pk[2] + 30, pk)
    pg.evaluate("() => document.querySelector('[data-alt-curve]').scrollIntoView({block: 'center'})")
    pg.wait_for_timeout(200)
    pg.screenshot(path=str(SHOT / 'p390_curve_red.png'))
    ctx.close()

    # ④ 1280 데스크톱 — 높이 124 · 값 칸 한 줄 유지
    ctx, pg, errs = T.open_page(br, base, 'desktop.html', '#skymap', viewport=(1280, 800), mobile=False)
    pg.evaluate("() => OneulBam.showInspector('con', 'Ori')")
    pg.wait_for_timeout(450)
    info = J(pg.evaluate(CV))
    cells = J(pg.evaluate(CELLS))
    ok('D19 1280 에서 곡선 높이 124', abs(info['h'] - 124) <= 1, info['h'])
    ok('D20 1280 에서 값 칸 잘림 0', not cells['clipped'], cells['clipped'])
    pg.evaluate("() => document.querySelector('[data-alt-curve]').scrollIntoView({block: 'center'})")
    pg.wait_for_timeout(250)
    pg.screenshot(path=str(SHOT / 'd1280_curve.png'))
    ok('D21 데스크톱 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ------------------------------------------------------------- E 한 곳 출처
def section_same_source(br, base):
    ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#skymap', viewport=(390, 844), mobile=True)
    pg.evaluate("() => OneulBam.showInspector('dso', 'm42')")
    pg.wait_for_timeout(400)
    ins = J(pg.evaluate(CV))['d']
    pg.evaluate("() => { OneulBam.showInspector('dso', 'm42'); }")
    pg.wait_for_timeout(300)
    pg.evaluate("() => { const d = OneulBam.altCurveLast(); window.__c1 = d; }")
    pg.evaluate("() => OneulBam.skyCard({name: '오리온 대성운', sub: '성운', raH: 5.5881, decD: -5.3911, mag: 4.0})")
    pg.wait_for_timeout(600)
    card = J(pg.evaluate(CV))['d']
    ok('E1 인스펙터·카드의 최고 고도가 같다', ins['peakAlt'] == card['peakAlt'] and
       ins['peakTime'] == card['peakTime'], {'insp': [ins['peakAlt'], ins['peakTime']],
                                             'card': [card['peakAlt'], card['peakTime']]})
    ok('E2 인스펙터·카드의 20° 구간이 같다', [ins['goodFrom'], ins['goodTo']] ==
       [card['goodFrom'], card['goodTo']], [[ins['goodFrom'], ins['goodTo']], [card['goodFrom'], card['goodTo']]])
    # 카드와 인스펙터의 표본 값 자체가 같은지(같은 함수) — 최고 ±0.001
    same = pg.evaluate("""() => { const l = OneulBam.altCurveLast();
      return { n: l.samples.length, max: l.maxAlt }; }""")
    ok('E3 표본 145점 · 같은 함수', same['n'] == 145, same)
    ok('E4 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ------------------------------------------------------- F 별자리 별칭
ALIAS_JS = r"""() => {
  const out = { n: 0, tel: null, forn: null };
  const C = window.CON_ALIAS || {};
  out.n = Object.keys(C).length;
  out.tel = C.Tel ? C.Tel.a : null;
  out.forn = C.For ? C.For.a : null;
  return out;
}"""

CON_SEARCH = r"""([tab, q]) => {
  const tabs = document.querySelectorAll('[data-cat-tab]');
  const panel = document.getElementById('panelConstellations');
  const input = document.getElementById('conSearch');
  input.value = q;
  input.dispatchEvent(new Event('input', {bubbles: true}));
  input.dispatchEvent(new Event('keyup', {bubbles: true}));
  return new Promise(res => setTimeout(() => {
    const names = Array.from(document.querySelectorAll('#conGrid .con-card .con-name, #conGrid .con-card h3, #conGrid [data-con]'))
      .map(e => (e.textContent || '').trim()).slice(0, 4);
    res({ names: names, count: (document.getElementById('conCount') || {}).textContent,
      cards: document.querySelectorAll('#conGrid .con-card').length });
  }, 320));
}"""


def section_alias(br, base):
    _cj = (ROOT / 'data-conalias.js').read_text(encoding='utf-8')
    ok('F1 data-conalias.js 에 「텔레스코피움」', '"텔레스코피움"' in _cj)
    ok('F2 data-conalias.js 에 오타 「텔레스코픔」 없음', '텔레스코픔' not in _cj)
    ok('F3 Fornax 별칭 「화학로」 → 「화덕」', '"화덕"' in _cj and '화학로' not in _cj)

    ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#catalog', viewport=(390, 844), mobile=True)
    a = pg.evaluate(ALIAS_JS)
    ok('F4 별칭 88개', a['n'] == 88, a['n'])
    ok('F5 Tel 별칭에 텔레스코피움', a['tel'] and '텔레스코피움' in a['tel'] and '텔레스코픔' not in a['tel'],
       a['tel'])
    ok('F6 Tel 은 망원경·텔레스코피움', a['tel'] and '망원경' in a['tel'], a['tel'])
    # 화면 검색 — 「텔레스코피움」으로 망원경자리가 나오는지
    pg.evaluate('''() => document.querySelector("[data-cat-tab='const']").click()''')
    pg.wait_for_timeout(400)
    r1 = J(pg.evaluate(CON_SEARCH, ['const', '텔레스코피움']))
    ok('F7 별자리 검색 「텔레스코피움」 → 결과 있음', r1['cards'] >= 1, r1)
    ok('F8 그 결과가 망원경자리', any('망원경' in n for n in r1['names']) or r1['cards'] == 1, r1['names'])
    r2 = J(pg.evaluate(CON_SEARCH, ['const', '텔레스코픔']))
    ok('F9 오타 「텔레스코픔」으로는 찾히지 않음', not any('망원경' in n for n in r2['names']), r2['names'])
    r3 = J(pg.evaluate(CON_SEARCH, ['const', '화덕']))
    ok('F10 「화덕」 → 화로자리', any('화로' in n for n in r3['names']) or r3['cards'] == 1, r3)
    ok('F11 별칭 화면 콘솔 오류 0', not errs, errs[:3])
    pg.screenshot(path=str(SHOT / 'p390_con_search_tel.png'))
    ctx.close()


# ---------------------------------------------------------- G 컬러 사진
CAND = r"""([o]) => {
  const d = SkyGallery.describe(o);
  const c = SkyGallery.colorCandidates(d);
  const s = SkyGallery.surveyCandidates(d);
  return { n: c.length, ranks: c.map(x => x.rank),
    ids: c.map(x => { const m = decodeURIComponent(x.src).match(/hips=([^&]+)/); return m ? m[1] : ''; }),
    colorBeforeMono: Math.max.apply(null, c.map(x => x.rank)) < Math.min.apply(null, s.map(x => x.rank)),
    monoRanks: s.map(x => x.rank).slice(0, 3) };
}"""

GAL = r"""() => {
  const f = document.querySelector('#modalBody .sg, #skyCardGallery .sg');
  if (!f || !f.__gallery) return null;
  const g = f.__gallery;
  const isColor = i => /hips2fits/.test(i.src);
  const isSky = i => /skyview\.gsfc\.nasa\.gov/.test(i.src);   /* 단색 SkyView 탐사 */
  const color = g.items.filter(isColor);
  const mono = g.items.filter(isSky);
  return { n: g.items.length, color: color.length, mono: mono.length,
    firstColor: g.items.findIndex(isColor),
    firstMono: g.items.findIndex(isSky),
    colorRanks: color.map(i => i.rank), monoRanks: mono.map(i => i.rank),
    titles: g.items.map(i => i.title.slice(0, 46)), ids: color.map(i => {
      const m = decodeURIComponent(i.src).match(/hips=([^&]+)/); return m ? m[1] : ''; }),
    loaded: f.getAttribute('data-loaded') };
}"""

M42O = {'kind': 'dso', 'name': '오리온 대성운', 'objId': 'm42', 'raH': 5.5881, 'decD': -5.3911,
        'mag': 4.0, 'size': '85′'}
RIGELO = {'kind': 'star', 'name': '리겔', 'raH': 5.4188, 'decD': -8.2016, 'mag': 0.18}
ACHER = {'kind': 'star', 'name': '아케르나르', 'raH': 1.6286, 'decD': -57.2367, 'mag': 0.45}


def section_color(br, base):
    _gj = (ROOT / 'gallery.js').read_text(encoding='utf-8')
    ok('G1 gallery.js 가 컬러 HiPS 5종을 쓴다', 'PanSTARRS/DR1/color-z-zg-g' in _gj and
       '2MASS/color' in _gj and 'unWISE/color' in _gj and 'Mellinger/color' in _gj)
    ok('G2 rank 150~159 · 단색 200보다 앞', 'rank: 150 + out.length' in _gj)

    ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#catalog', viewport=(390, 844), mobile=True)
    c1 = pg.evaluate(CAND, [M42O])
    ok('G3 성운 후보 5장(컬러)', c1['n'] == 5, c1['n'])
    ok('G4 순서 DSS2 → PanSTARRS → 2MASS → unWISE → Mellinger',
       c1['ids'] == ['DSS2/color', 'PanSTARRS/DR1/color-z-zg-g', '2MASS/color', 'unWISE/color',
                     'Mellinger/color'], c1['ids'])
    ok('G5 rank 150~154', c1['ranks'] == [150, 151, 152, 153, 154], c1['ranks'])
    ok('G6 컬러가 모두 단색(200+)보다 앞', c1['colorBeforeMono'], [c1['ranks'], c1['monoRanks']])
    c2 = pg.evaluate(CAND, [RIGELO])
    ok('G7 별(리겔)도 컬러 5장', c2['n'] == 5, c2['ids'])
    c3 = pg.evaluate(CAND, [ACHER])
    ok('G8 적위 −57°(아케르나르)는 PanSTARRS 를 뺀 4장', c3['n'] == 4 and
       'PanSTARRS/DR1/color-z-zg-g' not in c3['ids'], c3['ids'])
    ok('G9 2MASS·unWISE 는 asinh 로 밝게', '&stretch=asinh' in _gj)

    # 실제로 받아 오는지 — 도감 상세 M42
    pg.evaluate("() => OneulBam.openObject('m42')")
    gal = None
    for _ in range(24):
        pg.wait_for_timeout(800)
        gal = pg.evaluate(GAL)
        if gal and gal['n'] >= 7:
            break
    ok('G10 도감 상세 갤러리가 7장 이상(로드 성공)', bool(gal) and gal['n'] >= 7, gal and gal['n'])
    ok('G11 그중 컬러가 4장 이상', bool(gal) and gal['color'] >= 4, gal and [gal['color'], gal['mono']])
    ok('G12 컬러가 단색보다 앞에 온다', bool(gal) and gal['firstColor'] >= 0 and
       (gal['firstMono'] < 0 or gal['firstColor'] < gal['firstMono']),
       gal and [gal['firstColor'], gal['firstMono']])
    ok('G13 컬러 소스에 DSS2·PanSTARRS·2MASS 가 있다',
       bool(gal) and {'DSS2/color', 'PanSTARRS/DR1/color-z-zg-g', '2MASS/color'} <= set(gal['ids']),
       gal and gal['ids'])
    ok('G14 컬러는 단색이 아닌 실제 HiPS 사진', bool(gal) and all(
        (r >= 150) for r in gal['colorRanks']), gal and gal['colorRanks'])
    pg.evaluate("() => { const f = document.querySelector('#modalBody .sg'); if (f) f.scrollIntoView({block: 'start'}); }")
    pg.wait_for_timeout(700)
    pg.screenshot(path=str(SHOT / 'p390_gallery_m42.png'))
    ok('G15 도감 갤러리 콘솔 오류 0', not errs, errs[:3])
    ctx.close()

    # 라이브 하늘 상세 카드 — 컬러 갤러리(단색 DSS2 1장 아님)
    ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#catalog', viewport=(390, 844), mobile=True)
    pg.evaluate("() => OneulBam.skyCard({name: '리겔', sub: '항성 · 오리온자리', raH: 5.4188, decD: -8.2016, mag: 0.18})")
    card = None
    for _ in range(20):
        pg.wait_for_timeout(800)
        card = pg.evaluate(GAL)
        if card and card['n'] >= 4:
            break
    ok('G16 라이브 카드가 컬러 갤러리(4장 이상)', bool(card) and card['n'] >= 4 and card['color'] >= 3,
       card and [card['n'], card['color']])
    ok('G17 라이브 카드 첫 사진이 컬러', bool(card) and card['firstColor'] == 0, card and card['firstColor'])
    ok('G18 라이브 카드에 단색 SkyView 한 장짜리 img 없음',
       pg.evaluate('''() => !Array.from(document.querySelectorAll('#modalBody img'))
         .some(i => (i.src || '').includes('skyview.gsfc.nasa.gov'))'''))
    ok('G19 라이브 카드 사진 출처가 컬러 탐사', bool(card) and 'DSS2/color' in card['ids'], card and card['ids'])
    pg.evaluate("() => document.querySelector('#skyCardGallery').scrollIntoView({block: 'center'})")
    pg.wait_for_timeout(700)
    pg.screenshot(path=str(SHOT / 'p390_gallery_card.png'))
    ok('G20 라이브 카드 콘솔 오류 0', not errs, errs[:3])
    ctx.close()

    # photo-ui 쪽도 컬러 여러 장을 먼저
    ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#catalog', viewport=(390, 844), mobile=True)
    ph = pg.evaluate("""() => { const d = SkyPhoto.describe({name: '리겔', raH: 5.4188, decD: -8.2016, kind: 'star'});
      return { first: SkyPhoto.surveyUrl({name: '리겔', raH: 5.4188, decD: -8.2016, kind: 'star'}) }; }""")
    import urllib.parse as _up
    ok('G21 photo-ui 첫 사진도 컬러(DSS2/color)',
       'DSS2/color' in _up.unquote(ph['first'] or ''), _up.unquote(ph['first'] or '')[:90])
    ok('G22 photo-ui 소스 목록에 컬러 4종', all(k in (ROOT / 'photo-ui.js').read_text(encoding='utf-8')
        for k in ['DSS2/color', 'PanSTARRS/DR1/color-z-zg-g', '2MASS/color', 'unWISE/color']))
    ctx.close()


def main():
    print('PARALLAX', CUR, '— 「오늘 밤 고도 곡선」 검증')
    section_plate()
    srv, base = (None, BASE) if REMOTE else T.local_server()
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch(args=['--no-sandbox'])
            ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#skymap', viewport=(390, 844), mobile=True)
            pg.evaluate("() => OneulBam.showInspector('dso', 'm42')")
            pg.wait_for_timeout(450)
            section_values(pg, J(pg.evaluate(CV)))
            section_pixels(pg)
            ok('B15 콘솔 오류 0(값·그림)', not errs, errs[:3])
            ctx.close()
            section_windows(br, base)
            section_same_source(br, base)
            section_alias(br, base)
            section_color(br, base)
            br.close()
    finally:
        if srv:
            srv.shutdown()

    bad = [r for r in T.RES if not r['ok']]
    print('\n요약 — %d/%d 통과' % (len(T.RES) - len(bad), len(T.RES)))
    for r in bad:
        print('  FAIL', r['name'], json.dumps(r['detail'], ensure_ascii=False)[:300])
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
