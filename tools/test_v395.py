#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🌌 별너울 v3.97 — 라이브 하늘 이름표 확대(주요 별·성운·성단) · 시야 최대 180°

남현님 제보(2026-12-02 15:34, IMG_2658 — 남동 157° · 고도 −53° · 시야 69°)
  ① 「별자리 이름은 뜨는데 주요 별 이름이 거의 안 보임」
  ② 「성운·성단·은하 이름도 안 보임」
  + 추가 요청 「라이브뷰의 최소 각을 180도로 해줘」

이번 회차
  ① 별 이름 — 고정 20개(labelStars)에 더해, 지금 화면 안의 밝은 별 중 한국어 고유 이름이 있는 별을
     밝은 순으로(시야 110° 이하 2.3등 20개 · 55° 이하 3.2등 30개 · 25° 이하 4.0등 40개 + 바이어 표기 ·
     180° 1.6등 12개). 화면 밖·겹침은 drawLabel 이 거르고, 겹치면 위·아래로 한 번 비켜 그립니다.
  ② 딥스카이 — dsoIndex 의 적위 −28° 제한 삭제, 지평선 아래(hv.u<0) 제한 삭제,
     48~85° 에 5.5등 한 단계(한국어 이름 있는 대표 천체만 마커 20·이름 12) 추가,
     남반구 대표 천체 한국어 이름(대·소마젤란은하·타란툴라·에타 카리나·오메가 센타우리·47 투칸)과
     목록에 없는 대마젤란은하(LMC) 좌표 추가. 「오리온 대성운」을 「오리온」으로 줄이던 표기 수정.
  ③ 시야 180° — LIVE_FOV_MAX 115 → 180. 입체 투영 kS=(H/2)/tan(fov/4) 이므로 180°에서
     kS=H/2, 중심에서 90° 떨어진 곳이 정확히 화면 위·아래 가장자리. 별자리 이름 125° 제한 삭제.

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v395.py
  실서버: python3 tools/test_v395.py https://parallax-kr.vercel.app
"""
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T

from playwright.sync_api import sync_playwright

ROOT = T.ROOT
ok = T.ok
SHOTS = pathlib.Path('/workspace/screenshots/v395')
SHOTS.mkdir(parents=True, exist_ok=True)

READ = """() => ({fov: LiveSky.fov(), w: OneulBam.live.w, h: OneulBam.live.h,
  stars: LiveSky.starLabels(), dso: LiveSky.dsoLabels(), cons: LiveSky.conLabels(),
  hits: OneulBam.live.hits.length, deep: OneulBam.live.deep})"""

SET_AZALT = """([az, alt, fov]) => { LiveSky.setView(az, alt, fov); return window.__v395(); }"""

SET_RADEC = """([raH, decD, fov]) => {
  const s = OneulBam.state, c = s.last || OneulBam.computeNight();
  const h = Astro.equatorialToHorizontal(raH, decD, s.site.lat, s.site.lon, c.jd);
  LiveSky.setView(h.az, h.alt, fov);
  const out = window.__v395();
  out.az = h.az; out.alt = h.alt;
  return out;
}"""

PROJ = """([az, alt, fov]) => {
  LiveSky.setView(az, alt, fov);
  const l = OneulBam.live, c = OneulBam.state.last || OneulBam.computeNight();
  const hits = LiveSky.hits().filter(h => h.kind === 'star' && h.mag <= 2.5);
  const out = [];
  for (const h of hits) {
    const st = window.SKY_DATA.stars.find(s => s[0] === h.key);
    if (!st) continue;
    const hh = Astro.equatorialToHorizontal(st[1], st[2], OneulBam.state.site.lat, OneulBam.state.site.lon, c.jd);
    const a1 = alt * Math.PI / 180, a2 = hh.alt * Math.PI / 180, dz = (hh.az - az) * Math.PI / 180;
    const cosd = Math.sin(a1) * Math.sin(a2) + Math.cos(a1) * Math.cos(a2) * Math.cos(dz);
    const th = Math.acos(Math.max(-1, Math.min(1, cosd)));
    if (th > 85 * Math.PI / 180) continue;            // 화면 밖 가장자리(발산)는 뺌
    const r = Math.hypot(h.x - l.w / 2, h.y - l.h / 2);
    const want = (l.h / 2) / Math.tan(fov * Math.PI / 720) * Math.tan(th / 2);
    out.push({ name: h.key, th: +(th * 180 / Math.PI).toFixed(2), r: +r.toFixed(1),
               want: +want.toFixed(1), miss: +Math.abs(r - want).toFixed(2) });
    if (out.length >= 8) break;
  }
  return out;
}"""

ZOOM = """(n) => {
  const b = document.querySelector('#liveZoomOut');
  for (let i = 0; i < n; i++) b.click();
  return {fov: LiveSky.fov(), txt: (document.querySelector('#liveFovVal') || {}).textContent,
    slider: (document.querySelector('#liveFov') || {}).value};
}"""

FOVTXT = """() => ({txt: (document.querySelector('#liveFovVal') || {}).textContent,
  slider: (document.querySelector('#liveFov') || {}).value})"""


def open_live(br, base, path='mobile.html', viewport=(390, 844), mobile=True):
    """도입화면·네트워크 대기 없이 라이브 하늘을 엽니다(networkidle 은 외부 API 지연에 흔들립니다)."""
    ctx = br.new_context(viewport={'width': viewport[0], 'height': viewport[1]}, is_mobile=mobile,
                         has_touch=mobile, locale='ko-KR', timezone_id='Asia/Seoul',
                         user_agent=T.UA if mobile else None, service_workers='block',
                         geolocation={'latitude': 37.5665, 'longitude': 126.978, 'accuracy': 30},
                         permissions=['geolocation'] if mobile else [])
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                        " localStorage.setItem('bw.deepExt','0'); } catch (e) {}")
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:220]))
    pg.on('console', lambda m: errs.append('console: ' + m.text[:220])
          if m.type == 'error' and 'Failed to load resource' not in m.text
          and 'net::ERR' not in m.text else None)
    pg.goto(base + '/' + path + '#live', wait_until='domcontentloaded', timeout=30000)
    pg.wait_for_function('() => window.LiveSky && window.OneulBam && OneulBam.live', timeout=30000)
    pg.evaluate("() => { const s = document.getElementById('bwSplash'); if (s) s.remove(); }")
    pg.evaluate("() => { window.__v395 = " + READ.strip() + "; }")
    pg.wait_for_timeout(700)
    return ctx, pg, errs


def rd(pg):
    return pg.evaluate(READ)


def labels_inside(r, margin=(16, 24)):
    """모든 이름표가 실제 뷰포트 안(여백 16·24px)에 있는지."""
    bad = []
    for kind in ('stars', 'dso', 'cons'):
        for x in r[kind]:
            if not (margin[0] <= x['x'] <= r['w'] - margin[0] and margin[1] <= x['y'] <= r['h'] - margin[1]):
                bad.append((kind, x['name'], round(x['x']), round(x['y'])))
    return bad


def dup_names(r):
    out = []
    for kind in ('stars', 'dso'):
        seen = set()
        for x in r[kind]:
            if x['name'] in seen:
                out.append((kind, x['name']))
            seen.add(x['name'])
    return out


# ============================================================ A 남쪽 하늘(제보 화면 그대로)
def part_a(br, base):
    ctx, pg, errs = open_live(br, base)
    # 제보 사진과 같은 조건 — 방위 157° 남동, 고도 −53°, 시야 69° (지평선 아래 남쪽 하늘)
    pg.evaluate(SET_AZALT, [157, -53, 69])
    pg.wait_for_timeout(300)
    r = rd(pg)
    names = [x['name'] for x in r['stars']]
    dso = [x['name'] for x in r['dso']]
    ok('A1 남쪽 하늘(고도 −53°, 69°) — 주요 별 이름 4개 이상 (v3.94 에서는 0개)',
       len(names) >= 4, names)
    # 실행 시각(LST)에 따라 두 은하가 제보 화면(157°·−53°·69°) 밖으로 나갈 수 있습니다(22시 무렵 소마젤란은하).
    # 두 은하가 함께 보이는 쪽(적경 3h · 적위 −71°, 둘은 하늘에서 약 22° 떨어짐)으로 시선을 옮겨 확인합니다.
    pair = ('대마젤란은하', '소마젤란은하')
    if not all(n in dso for n in pair):
        pg.evaluate(SET_RADEC, [3.0, -71.0, 69])
        pg.wait_for_timeout(300)
        dso = [x['name'] for x in rd(pg)['dso']]
    ok('A2 남쪽 하늘 — 성운·성단·은하 이름에 대마젤란은하·소마젤란은하 포함 (v3.94 에서는 0개)',
       all(n in dso for n in pair), dso)
    ok('A3 남쪽 하늘 — 별자리 이름도 그대로 10개 이상', len(r['cons']) >= 10,
       [c['name'] for c in r['cons']][:8])
    ok('A4 남쪽 하늘 — 이름표가 모두 화면 안(여백 16·24px)', not labels_inside(r), labels_inside(r))
    ok('A5 남쪽 하늘 — 같은 별·천체 이름이 두 번 그려지지 않음', not dup_names(r), dup_names(r))
    ok('A6 남쪽 하늘 — 콘솔 오류 0', not errs, errs[:3])
    pg.screenshot(path=str(SHOTS / 'south-390.png'))
    ctx.close()


# ============================================================ B 겨울밤 오리온·황소 (fov 65)
def part_b(br, base):
    ctx, pg, errs = open_live(br, base)
    pg.evaluate("() => OneulBam.setViewDate('2026-12-02', '22:00')")
    pg.wait_for_timeout(700)
    pg.evaluate(SET_RADEC, [5.2, 12.0, 65])
    pg.wait_for_timeout(300)
    r = rd(pg)
    names = [x['name'] for x in r['stars']]
    dso = [x['name'] for x in r['dso']]
    ok('B1 겨울밤 오리온·황소(65°) — 베텔게우스·리겔·알데바란 이름',
       all(n in names for n in ('베텔게우스', '리겔', '알데바란')), names)
    ok('B2 겨울밤 — 성운·성단 이름에 오리온 대성운·플레이아데스',
       '오리온 대성운' in dso and any(n.startswith('플레이아데스') for n in dso), dso)
    ok('B3 겨울밤 — 이름표 모두 화면 안 · 중복 0',
       not labels_inside(r) and not dup_names(r), labels_inside(r) + dup_names(r))
    ok('B4 겨울밤 — 콘솔 오류 0', not errs, errs[:3])
    pg.screenshot(path=str(SHOTS / 'orion-65-390.png'))
    ctx.close()


# ============================================================ C 확대(25°) — 3~4등성·바이어·어두운 딥스카이
def part_c(br, base):
    ctx, pg, errs = open_live(br, base)
    pg.evaluate("() => OneulBam.setViewDate('2026-12-02', '22:00')")
    pg.wait_for_timeout(700)
    pg.evaluate(SET_RADEC, [5.6, 0.0, 25])
    pg.wait_for_timeout(300)
    r = rd(pg)
    names = [x['name'] for x in r['stars']]
    mags = [x['mag'] for x in r['stars'] if x['mag'] is not None]
    bayer = [n for n in names if re.match(r'^[α-ωΑ-Ω]', n)]
    ok('C1 확대(25°) — 별 이름 8개 이상, 3등성 이하(2.5등보다 어두운 별) 포함',
       len(names) >= 8 and any(m >= 2.5 for m in mags), {'names': names, 'mags': mags})
    ok('C2 확대(25°) — 바이어 표기(α/π 등) 별 이름도 (좁은 시야에서만)', len(bayer) >= 1, bayer)
    dso = [(x['name'], x['mag']) for x in r['dso']]
    ok('C3 확대(25°) — 8.5등 딥스카이 단계(6.5등보다 어두운 이름) 존재',
       any(m is not None and m > 6.5 for _, m in dso), dso)
    ok('C4 확대(25°) — 이름표 화면 안 · 중복 0 · 콘솔 오류 0',
       not labels_inside(r) and not dup_names(r) and not errs, [labels_inside(r), dup_names(r), errs[:2]])
    pg.screenshot(path=str(SHOTS / 'orion-25-390.png'))
    ctx.close()


# ============================================================ D 딥스카이 확장 OFF — 5.5등 한 단계
def part_d(br, base):
    ctx, pg, errs = open_live(br, base)
    pg.evaluate("() => OneulBam.setViewDate('2026-12-02', '22:00')")
    pg.wait_for_timeout(700)
    pg.evaluate("() => { OneulBam.live.deep = false; }")
    pg.evaluate(SET_RADEC, [5.2, 12.0, 65])
    pg.wait_for_timeout(300)
    r = rd(pg)
    dso = [(x['name'], x['layer']) for x in r['dso']]
    names = [n for n, _ in dso]
    ok('D1 확장(대표 도감)을 꺼도 65° 에서 플레이아데스·오리온 대성운 이름 (wide 단계)',
       any(n.startswith('플레이아데스') for n in names) and '오리온 대성운' in names
       and all(l == 'wide' for _, l in dso), dso)
    ok('D2 확장 OFF — 이름 중복 0 · 콘솔 오류 0', not dup_names(r) and not errs, [dup_names(r), errs[:2]])
    pg.evaluate("() => { OneulBam.live.deep = true; }")
    ctx.close()


# ============================================================ E 시야 180°
def part_e(br, base):
    ctx, pg, errs = open_live(br, base)
    rng = pg.evaluate("() => LiveSky.fovRange()")
    ok('E1 시야 범위 — 최소 1′ · 최대 180°', abs(rng['min'] - 1 / 60) < 1e-9 and rng['max'] == 180, rng)

    pg.evaluate(SET_AZALT, [180, 30, 180])
    pg.wait_for_timeout(300)
    r = rd(pg)
    t = pg.evaluate(FOVTXT)
    ok('E2 setView 180° — 시야 180 · 표시 「180°」 · 슬라이더 왼쪽 끝(0)',
       abs(r['fov'] - 180) < 0.01 and t['txt'] == '180°' and t['slider'] == '0',
       {'fov': r['fov'], 'txt': t['txt'], 'slider': t['slider']})

    # － 버튼으로 65° → 180° (넓히기). 180 에서 더 눌러도 그대로.
    pg.evaluate(SET_AZALT, [180, 30, 65])
    z = pg.evaluate(ZOOM, 8)
    pg.wait_for_timeout(400)                       # 버튼 → rAF 한 프레임 → 슬라이더·값 반영
    z = dict(z, **pg.evaluate(FOVTXT))
    ok('E3 － 버튼 — 65° 에서 180° 까지 도달하고 더 눌러도 180° 유지',
       abs(z['fov'] - 180) < 0.01 and z['txt'] == '180°' and z['slider'] == '0', z)

    # 투영 기하 — 입체 투영 r = (H/2)/tan(fov/4)·tan(θ/2). 180° 에서는 kS = H/2.
    proj = pg.evaluate(PROJ, [180, 20, 180])
    worst = max([p['miss'] for p in proj], default=999)
    ok('E4 180° 투영 — 중심에서 θ 떨어진 별의 화면 거리가 입체 투영식과 2px 이내',
       len(proj) >= 4 and worst <= 2.0, {'n': len(proj), 'worst': worst, 'rows': proj[:4]})

    r = rd(pg)
    ok('E5 180° — 별자리 이름 15개 이상 · 그려진 별 300개 이상',
       len(r['cons']) >= 15 and r['hits'] >= 300, {'cons': len(r['cons']), 'hits': r['hits']})
    ok('E6 180° — 이름표 화면 안 · 중복 0', not labels_inside(r) and not dup_names(r),
       [labels_inside(r), dup_names(r)])
    ok('E7 180° — 콘솔 오류 0', not errs, errs[:3])
    pg.screenshot(path=str(SHOTS / 'fov180-390.png'))
    ctx.close()


# ============================================================ F 화면 크기(320·1280) — 180° 에서도 깨지지 않음
def part_f(br, base):
    for w, h, path, mobile in ((320, 720, 'mobile.html', True), (1280, 800, 'desktop.html', False)):
        ctx, pg, errs = open_live(br, base, path=path, viewport=(w, h), mobile=mobile)
        pg.evaluate(SET_AZALT, [180, 30, 180])
        pg.wait_for_timeout(400)
        r = rd(pg)
        over = pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        ok('F %dpx — 180° 시야에서 별자리 이름 20개 이상 · 가로 넘침 0 · 콘솔 오류 0'
           % w, len(r['cons']) >= 20 and over <= 1 and not errs,
           {'cons': len(r['cons']), 'over': over, 'fov': r['fov'], 'errs': errs[:2]})
        pg.screenshot(path=str(SHOTS / ('fov180-%d.png' % w)))
        ctx.close()


# ============================================================ G 버전
def part_g():
    app = (ROOT / 'app.js').read_text(encoding='utf-8')
    sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
    rd_ = (ROOT / 'README.md').read_text(encoding='utf-8')
    pm = re.search(r"const APP_PATCH = '(\d*)'", app)
    ok('G1 APP_RELEASE 39 · APP_PATCH 9 (v3.99)',
       "const APP_RELEASE = '39'" in app and bool(pm) and pm.group(1) == '9',
       {'patch': pm.group(1) if pm else None})
    for name in ('index.html', 'mobile.html', 'desktop.html', '별너울지도.html'):
        html = (ROOT / name).read_text(encoding='utf-8')
        ok('G2 %s — 「별너울 v3.99」 · v3.95 없음' % name,
           '별너울 v3.99' in html and '별너울 v3.98' not in html, '')
    ok('G3 sw.js 캐시 2026-12-03.3', "var VERSION = '2026-12-03.3'" in sw, '')
    ok('G4 README 39.5 절', '## 2026-12-02 업데이트 (39.5)' in rd_, '')
    ok('G5 단일 파일판 — 외부 script 0',
       '<script src=' not in (ROOT / '별너울지도.html').read_text(encoding='utf-8'), '')
    ok('G6 시야 상한이 코드에 180 으로 (LIVE_FOV_MAX = 180)', 'LIVE_FOV_MAX = 180' in app, '')


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else None
    if base is None:
        srv, base = T.local_server()
    else:
        srv = None
    with sync_playwright() as p:
        br = p.chromium.launch(args=['--no-sandbox', '--disable-dev-shm-usage'])
        part_a(br, base)
        part_b(br, base)
        part_c(br, base)
        part_d(br, base)
        part_e(br, base)
        part_f(br, base)
        br.close()
    if srv:
        srv.shutdown()
    part_g()
    print()
    print('== v3.95 %d/%d 통과 ==' % (sum(1 for r in T.RES if r['ok']), len(T.RES)))
    bad = [r['name'] for r in T.RES if not r['ok']]
    for b in bad:
        print('FAILED:', b)
    sys.exit(0 if not bad else 1)


if __name__ == '__main__':
    main()
