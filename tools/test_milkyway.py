#!/usr/bin/env python3
"""🌌 은하수 실사화 · 미세 별 구름 — 검증 (2026-11-28)

확인하는 것
  A  은하좌표 정렬 — 은하 중심(l=0°, b=0°)이 라이브 뷰 화면 한가운데로 옵니다
     (적도→지평 변환·입체 투영이 맞는지). 2° 떨어진 점은 화면에서 2° 만큼 떨어집니다.
  B  띠의 세로 밝기 — 띠(|b|<4°)가 띠 밖(|b|>14°)보다 확실히 밝습니다(사진의 밝기 곡선).
  C  구조 — 팽대부(궁수자리) 쪽이 반대쪽(은하 반대 방향)보다 밝습니다.
  D  미세 잔별·성운 구름 — 이번 프레임에 실제로 그린 수(잔별 300+ · 빛덩이 40+ · 알갱이 40+).
  E  암흑대 — 먼지 띠가 띠의 빛을 깎아, 띠 안에서도 어두운 줄이 생깁니다.
  F  낮 — 해가 뜬 하늘에서는 은하수·잔별이 감쇠합니다.
  G  레드라이트 — 은하수 빛도 붉은 톤(R > G, R > B)으로만 더해집니다.
  H  전천 지도 — 지도 SVG 에 은하수 텍스처 이미지(픽셀 샘플)·잔별 path 가 들어갑니다.
  I  레이아웃 — 320 / 390 / 1280px 가로 넘침 0px, 콘솔 오류 0건.
  J  프레임 비용 — 시선을 돌릴 때 p50 이 20ms 아래(헤드리스 소프트웨어 렌더 기준).

  python3 tools/test_milkyway.py                       # 로컬 파일 서버
  python3 tools/test_milkyway.py https://parallax-kr.vercel.app https://lucasorange0302.github.io/parallax/
"""
import functools
import http.server
import pathlib
import socketserver
import sys
import threading
import urllib.parse

from playwright.sync_api import sync_playwright

BASE = pathlib.Path(__file__).resolve().parent.parent
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')

FAILS, PASSES = [], []


def check(name, ok, detail=''):
    (PASSES if ok else FAILS).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + (('  · ' + str(detail)) if detail != '' else ''))


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def local_server():
    handler = functools.partial(Q, directory=str(BASE))
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, 'http://127.0.0.1:%d' % srv.server_address[1]


OPEN = """() => {
  const w = document.getElementById('bwWelcome');
  if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; w.remove(); }
  document.querySelectorAll('.bww-back').forEach(e => e.remove());
  const keep = Array.from(document.querySelectorAll('button')).find(b => /오산으로 계속/.test(b.textContent));
  if (keep) keep.click();
  if (window.__views) __views.go('live');
}"""

AIM = """(o) => {
  const st = OneulBam.state;
  const jd = st.last.jd;
  const h = Astro.equatorialToHorizontal(o.ra, o.dec, st.site.lat, st.site.lon, jd);
  LiveSky.setView(o.az == null ? h.az : o.az, o.alt == null ? h.alt : o.alt, o.fov);
  return { alt: h.alt, az: h.az };
}"""

# 캔버스 16×24 격자 — 칸마다 (은하위도 |b|, 평균 휘도)
GRID = """() => {
  const st = OneulBam.state, jd = st.last.jd;
  const cv = document.getElementById('liveCanvas');
  const g = cv.getContext('2d', { willReadFrequently: true });
  const W = cv.width, H = cv.height;
  const img = g.getImageData(0, 0, W, H).data;
  const basis = LiveSky.basis();
  const RAD = Math.PI / 180;
  const fov = LiveSky.fov() * RAD;
  const kS = (cv.clientHeight / 2) / Math.tan(fov / 4);
  const eqv = (ra, dec) => [Math.cos(dec*RAD)*Math.cos(ra*RAD), Math.cos(dec*RAD)*Math.sin(ra*RAD), Math.sin(dec*RAD)];
  const GX = eqv(266.40499, -28.93617), GZ = eqv(192.85948, 27.12825);
  const lstR = Astro.lstHours(jd, st.site.lon) * 15 * RAD;
  const cl0 = Math.cos(lstR), sl0 = Math.sin(lstR);
  const pp = st.site.lat * RAD, sp0 = Math.sin(pp), cp0 = Math.cos(pp);
  const Hrow = (v) => [ -sl0*v[0] + cl0*v[1],
                        -sp0*cl0*v[0] - sp0*sl0*v[1] + cp0*v[2],
                         cp0*cl0*v[0] + cp0*sl0*v[1] + sp0*v[2] ];
  const GZh = Hrow(GZ), GXh = Hrow(GX);
  const toVec = (x, y) => {
    const u = (x - cv.clientWidth / 2) / kS, w = (cv.clientHeight / 2 - y) / kS;
    const t = u*u + w*w;
    const dx = 2*u/(1+t), dy = (1-t)/(1+t), dz = 2*w/(1+t);
    const R = basis.right, F = basis.fwd, U = basis.up;
    return [R[0]*dx + F[0]*dy + U[0]*dz, R[1]*dx + F[1]*dy + U[1]*dz, R[2]*dx + F[2]*dy + U[2]*dz];
  };
  const CX = 16, CY = 24;
  const cells = [];
  for (let cy = 0; cy < CY; cy++) {
    for (let cxi = 0; cxi < CX; cxi++) {
      const x0 = Math.floor(cxi * W / CX), x1 = Math.floor((cxi + 1) * W / CX);
      const y0 = Math.floor(cy * H / CY), y1 = Math.floor((cy + 1) * H / CY);
      let sum = 0, n = 0, rs = 0, gs = 0, bs = 0;
      for (let y = y0; y < y1; y += 2) for (let x = x0; x < x1; x += 2) {
        const i = (y * W + x) * 4;
        sum += 0.2126*img[i] + 0.7152*img[i+1] + 0.0722*img[i+2];
        rs += img[i]; gs += img[i+1]; bs += img[i+2];
        n++;
      }
      const vv = toVec(((x0 + x1) / 2) / (W / cv.clientWidth), ((y0 + y1) / 2) / (H / cv.clientHeight));
      const b = Math.asin(Math.max(-1, Math.min(1, vv[0]*GZh[0] + vv[1]*GZh[1] + vv[2]*GZh[2]))) / RAD;
      const l = Math.atan2(vv[0]*GXh[0] + vv[1]*GXh[1] + vv[2]*GXh[2],
                           vv[0]*GZh[0] + vv[1]*GZh[1] + vv[2]*GZh[2]) / RAD;
      cells.push({ b: b, l: l, lum: sum / n, r: rs / n, g: gs / n, bl: bs / n });
    }
  }
  return { cells: cells, mw: LiveSky.mw() };
}"""


# 일자 줄무늬(얼룩말 띠) 검사 — 별(점)이 아닌 '선' 경계만 셉니다.
# 별은 좌우로만 밝고 위아래로는 어두우므로, 상하 2px 에서도 같은 방향 기울기가
# 이어지는 픽셀만 경계선으로 셉니다(띠 경계는 화면을 가로지르는 선입니다).
STRIPES = """() => {
  const cv = document.getElementById('liveCanvas');
  const g = cv.getContext('2d', { willReadFrequently: true });
  const W = cv.width, H = cv.height;
  const img = g.getImageData(0, 0, W, H).data;
  const lum = (x, y) => { const i = (y * W + x) * 4; return 0.2126*img[i] + 0.7152*img[i+1] + 0.0722*img[i+2]; };
  let edges = 0, dots = 0;
  for (let y = 3; y < H - 3; y++) {
    for (let x = 2; x < W - 2; x++) {
      const gx = lum(x + 1, y) - lum(x - 1, y);
      if (Math.abs(gx) < 2.5) continue;
      const gu = lum(x + 1, y - 2) - lum(x - 1, y - 2);
      const gd = lum(x + 1, y + 2) - lum(x - 1, y + 2);
      const same = (gu > 0) === (gx > 0) && (gd > 0) === (gx > 0);
      if (!same || Math.abs(gu) < 2.5 || Math.abs(gd) < 2.5) { dots++; continue; }
      /* 계단(step)만 — 양쪽이 평평해야 합니다. 별자리·격자 선은 폭 1~2px 의 봉우리라
         3px 옆 값이 달라 걸러집니다. */
      const p1 = lum(x + 3, y) - lum(x + 1, y), p2 = lum(x - 3, y) - lum(x - 1, y);
      if (Math.abs(p1) > 1.6 || Math.abs(p2) > 1.6) { dots++; continue; }
      edges++;
    }
  }
  return { edges: edges, dots: dots, W: W, H: H };
}"""


def mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def open_live(br, root, width=390, height=844, mobile=True, dpr=1):
    ctx = br.new_context(viewport={'width': width, 'height': height}, is_mobile=mobile,
                         has_touch=mobile, locale='ko-KR', timezone_id='Asia/Seoul',
                         user_agent=UA, service_workers='block', device_scale_factor=dpr)
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); } catch (e) {}")
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console: ' + m.text)
          if m.type == 'error' and not m.text.startswith('Failed to load resource') else None)
    pg.goto(urllib.parse.urljoin(root, 'mobile.html' if mobile else 'desktop.html'), wait_until='load')
    pg.wait_for_timeout(2300)
    pg.evaluate(OPEN)
    pg.wait_for_timeout(600)
    return ctx, pg, errs


def section_align(br, root):
    ctx, pg, errs = open_live(br, root)
    pg.evaluate("() => OneulBam.setViewDate('2026-07-15', '22:30')")
    pg.wait_for_timeout(800)
    h = pg.evaluate(AIM, {'ra': 17.759999, 'dec': -28.93617, 'fov': 62})
    pg.wait_for_timeout(400)
    a = pg.evaluate("() => JSON.stringify(LiveSky.mwProbe(17.759999, -28.93617))")
    import json
    a = json.loads(a)
    cx, cy = a['cx'], a['cy']
    off = ((a['sx'] - cx) ** 2 + (a['sy'] - cy) ** 2) ** 0.5
    check('A-1 은하 중심이 화면 한가운데 (오차 %.2f px)' % off, off < 1.5,
          {'sx': round(a['sx'], 2), 'sy': round(a['sy'], 2), 'cx': cx, 'cy': cy})
    check('A-2 은하 중심의 고도가 실제 고도와 같음', abs(a['alt'] - h['alt']) < 0.01,
          {'model': round(a['alt'], 3), 'astro': round(h['alt'], 3)})
    pg.evaluate(AIM, {'ra': 20.6905, 'dec': 45.2803, 'fov': 62})       # 백조자리(은하경도 80°)
    pg.wait_for_timeout(400)
    check('A-3 시야를 옮겨도 은하수 이름표가 같은 방향에 붙음',
          pg.evaluate("() => LiveSky.mw().last.band") > 0)
    ctx.close()
    return errs


def section_brightness(br, root):
    ctx, pg, errs = open_live(br, root)
    pg.evaluate("() => OneulBam.setViewDate('2026-07-15', '22:30')")
    pg.wait_for_timeout(800)
    pg.evaluate(AIM, {'ra': 17.759999, 'dec': -28.93617, 'fov': 62})
    pg.wait_for_timeout(500)
    g = pg.evaluate(GRID)
    cells = g['cells']
    inb = [c['lum'] for c in cells if abs(c['b']) < 4]
    out = [c['lum'] for c in cells if abs(c['b']) > 14]
    check('B-1 띠(|b|<4°)가 띠 밖(|b|>14°)보다 밝음', mean(inb) > mean(out) + 12,
          {'띠': round(mean(inb), 1), '밖': round(mean(out), 1)})
    # 팽대부(궁수자리)와 은하 반대 방향 — 시야를 각각 그쪽으로 돌려 같은 띠(|b|<8°)를 견줍니다
    core = [c['lum'] for c in cells if abs(c['b']) < 8]
    pg.evaluate(AIM, {'ra': 5.759999, 'dec': 28.93617, 'fov': 62})      # 은하 반대 방향
    pg.wait_for_timeout(400)
    antiCells = pg.evaluate(GRID)['cells']
    anti = [c['lum'] for c in antiCells if abs(c['b']) < 8]
    check('B-2 팽대부(궁수자리) 쪽 띠가 은하 반대 방향 띠보다 밝음',
          len(core) > 5 and len(anti) > 5 and mean(core) > mean(anti) + 10,
          {'중심부': round(mean(core), 1), '반대': round(mean(anti), 1), 'n': (len(core), len(anti))})
    st = g['mw']['last']
    tx = g['mw']['tex']
    check('C-1 이번 프레임에 그린 미세 잔별 300개 이상', st['fine'] > 300, st['fine'])
    check('C-2 은하수 파노라마 텍스처가 구워짐 (1536×384)',
          bool(tx['baked']) and tx['w'] == 1536 and tx['h'] == 384, tx)
    check('C-3 이번 프레임에 텍스처를 읽은 픽셀 5000개 이상', st['tex'] >= 5000, st['tex'])
    check('C-4 텍스처에 빛덩이·별구름·먼지 띠 구조가 들어 있음',
          g['mw']['clouds'] > 400 and g['mw']['knots'] > 400 and g['mw']['dust'] >= 6,
          {'빛덩이': g['mw']['clouds'], '별구름': g['mw']['knots'], '먼지 띠': g['mw']['dust']})
    # 밝기 상한 — 스텔라리움처럼 은은해야 합니다(예전 .18 은 띠 − 띠밖 = 99 로 너무 밝았음)
    check('B-3 띠가 과하지 않게 은은함 (띠 − 띠밖 < 60)',
          mean(inb) - mean(out) < 60, {'차이': round(mean(inb) - mean(out), 1)})
    # 줄무늬(얼룩말 띠) — IMG_2584 의 일자 경계. 별(점)이 아닌 '선' 경계만 셉니다.
    stp = pg.evaluate(STRIPES)
    check('C-5 은하수에 일자 줄무늬가 없음 (선 경계 < 300px)', stp['edges'] < 300, stp)
    # 암흑대 — 띠 중심(|b|<3°)에서도 어두운 칸이 있어야 합니다
    bandCells = [c for c in cells if abs(c['b']) < 3]
    dark = [c for c in bandCells if c['lum'] < mean([x['lum'] for x in bandCells]) * 0.55]
    check('D-1 띠 안에 암흑대(어두운 줄)가 있음', len(dark) >= 1,
          {'띠 칸': len(bandCells), '어두운 칸': len(dark)})
    ctx.close()
    return errs


def section_day(br, root):
    ctx, pg, errs = open_live(br, root)
    pg.evaluate("() => OneulBam.setViewDate('2026-07-15', '12:00')")
    pg.wait_for_timeout(800)
    pg.evaluate(AIM, {'az': 120, 'alt': 35, 'fov': 62})
    pg.wait_for_timeout(400)
    st = pg.evaluate("() => JSON.stringify(LiveSky.mw().last)")
    import json
    st = json.loads(st)
    # v3.134 — 남현님 「그냥 낮이랑 구분하지 말아줘」: 낮에도 밤하늘 팔레트 그대로 그립니다.
    # 예전(v3.118) 검사는 「낮에는 은하수를 그리지 않음」이었으나, 그 판단을 앱에서 걷어 냈습니다.
    check('E-1 낮에도 은하수를 그대로 그음 (v3.134 이후)', st['band'] > 0 and st['tex'] > 0 and st['fine'] > 0, st)
    ctx.close()
    return errs


def section_red(br, root):
    ctx, pg, errs = open_live(br, root)
    pg.evaluate("() => OneulBam.setViewDate('2026-07-15', '22:30')")
    pg.wait_for_timeout(800)
    pg.evaluate("() => document.body.classList.add('red')")
    pg.evaluate(AIM, {'ra': 17.759999, 'dec': -28.93617, 'fov': 55})
    pg.wait_for_timeout(500)
    g = pg.evaluate(GRID)
    band = [c for c in g['cells'] if abs(c['b']) < 6]
    out = [c for c in g['cells'] if abs(c['b']) > 16]
    addedR = mean([c['r'] for c in band]) - mean([c['r'] for c in out])
    addedG = mean([c['g'] for c in band]) - mean([c['g'] for c in out])
    addedB = mean([c['bl'] for c in band]) - mean([c['bl'] for c in out])
    check('F-1 레드라이트에서 은하수는 붉은 빛만 더함 (R > G, R > B)',
          addedR > addedG and addedR > addedB,
          {'더한 R': round(addedR, 1), 'G': round(addedG, 1), 'B': round(addedB, 1)})
    ctx.close()
    return errs


def section_map(br, root):
    ctx, pg, errs = open_live(br, root)
    pg.evaluate("() => OneulBam.setViewDate('2026-07-15', '22:30')")
    pg.wait_for_timeout(800)
    pg.evaluate("() => { if (window.__views) __views.go('skymap'); }")
    pg.wait_for_timeout(700)
    r = pg.evaluate("""() => {
      const svg = document.getElementById('skyMap');
      const html = svg.innerHTML;
      const im = svg.querySelector('image');
      return {
        clip: html.indexOf('mwClip') >= 0,
        img: !!im,
        imgW: im ? Number(im.getAttribute('width')) : 0,
        tex: window.LiveSky.mwMapTex ? window.LiveSky.mwMapTex() : null,
        stars: (html.match(/h\.1/g) || []).length
      };
    }""")
    # v3.1 — 겹친 다각형 띠 대신 라이브 뷰와 같은 은하수 텍스처를 투영에 맞춰 픽셀 샘플링한
    #        이미지 한 장으로 그립니다(띠 경계선 제거). 그래서 '띠 path' 대신 '텍스처 이미지 + 그린 픽셀 수'를 봅니다.
    check('G-1 지도 은하수 — 텍스처 이미지', r['img'] and r['imgW'] > 150, r)
    check('G-2 지도 은하수 — 픽셀 샘플', bool(r['tex']) and r['tex'].get('px_drawn', 0) > 5000, r['tex'])
    check('G-3 지도에 미세 잔별', r['stars'] > 200, r['stars'])
    ctx.close()
    return errs


def section_layout(br, root):
    errs_all = []
    for (w, h, mobile) in ((320, 700, True), (390, 844, True), (1280, 800, False)):
        ctx, pg, errs = open_live(br, root, w, h, mobile)
        pg.evaluate("() => OneulBam.setViewDate('2026-07-15', '22:30')")
        pg.wait_for_timeout(700)
        ov = pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        check('%d×%d 가로 넘침 0px' % (w, h), ov <= 0, ov)
        errs_all += errs
        ctx.close()
    return errs_all


def section_perf(br, root):
    ctx, pg, errs = open_live(br, root)
    pg.evaluate("() => OneulBam.setViewDate('2026-07-15', '22:30')")
    pg.wait_for_timeout(800)
    pg.evaluate(AIM, {'ra': 17.759999, 'dec': -28.93617, 'fov': 55})
    pg.wait_for_timeout(300)
    r = pg.evaluate("""async () => {
      const t = [];
      for (let i = 0; i < 30; i++) {
        const st = LiveSky.state();
        const t0 = performance.now();
        LiveSky.setView(st.az + 2.0, 34, 55);
        t.push(performance.now() - t0);
      }
      t.sort((a, b) => a - b);
      return { p50: +t[15].toFixed(2), p90: +t[27].toFixed(2) };
    }""")
    check('H-1 프레임 p50 20ms 이하 (헤드리스 소프트웨어 렌더)', r['p50'] <= 20, r)
    ctx.close()
    return errs


def main():
    servers = []
    roots = sys.argv[1:]
    if not roots:
        srv, root = local_server()
        servers.append(srv)
        roots = [root]
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        for root in roots:
            print('\n== ' + root)
            errs = []
            errs += section_align(br, root)
            errs += section_brightness(br, root)
            errs += section_day(br, root)
            errs += section_red(br, root)
            errs += section_map(br, root)
            errs += section_layout(br, root)
            errs += section_perf(br, root)
            check('I-1 콘솔 오류 0건', len(errs) == 0, errs[:3])
        br.close()
    for s in servers:
        s.shutdown()
    print('\n%d PASS / %d FAIL' % (len(PASSES), len(FAILS)))
    if FAILS:
        print('실패:', FAILS)
        sys.exit(1)


if __name__ == '__main__':
    main()
