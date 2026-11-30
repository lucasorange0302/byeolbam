#!/usr/bin/env python3
# 별너울 · 🔭 Gaia DR3 실제 라이브 검증 (목 없음 — 진짜 VizieR 에 묻습니다)
#   python3 tools/test_gaia_live_real.py
#
# 확인하는 것
#   ① `-c.rd=`(도) 로 원뿔 조회가 실제 별을 받아 오는가 (예전 `-c.rs=` 는 늘 0건)
#   ② 라이브 10° · 1° · 1′ 에서 Gaia DR3 별이 화면에 그려지는가
#   ③ 좁은 시야에서도 화면 가장자리까지 별이 차는가 (조회 반경 fov×1.15)
#      — 예전 fov×0.35 였다면 1° 에서 0.35° 밖(가장자리)은 늘 비어 있었습니다
#   ④ 타일 주소에 `?v=<타일 판>` 이 붙는가 (예전 번호 없는 타일 캐시 회피)
#   ⑤ 스크린샷 screenshots/gaia-live-fix/
import functools
import http.server
import re
import pathlib
import socketserver
import threading
import urllib.parse

from playwright.sync_api import sync_playwright

BASE = pathlib.Path(__file__).resolve().parent.parent
SHOT_DIR = pathlib.Path(__file__).resolve().parent.parent.parent / 'screenshots' / 'gaia-live-fix'
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')

FAILS, PASSES = [], []


def check(name, ok, detail=''):
    (PASSES if ok else FAILS).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + (('  · ' + str(detail)) if detail != '' else ''))


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    handler = functools.partial(Q, directory=str(BASE))
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, 'http://127.0.0.1:%d' % srv.server_address[1]


SET_FOV = "(v) => { window.LiveSky.setView(null, null, v); }"

# 화면에 그려진 Gaia 별의 분포 — 가장자리(위/아래/좌/우 15%)에 몇 개가 있는지,
# 그리고 중심에서 0.35°(예전 조회 반경) 밖에 있는 별이 몇 개인지 셉니다.
LIVE = """() => {
  const L = window.OneulBam && OneulBam.live;
  if (!L) return null;
  const hits = L.hits || [];
  const g = hits.filter(h => h.kind === 'gaia');
  const names = hits.filter(h => h.kind === 'deepstar').map(h => h.name || '');
  const H = L.h || 0, W = L.w || 0;
  const cen = window.DeepSky.gaiaMeta();
  const dist = h => {
    const dRa = ((h.ra - cen.ra + 540) % 360 - 180) * Math.cos(cen.dec * Math.PI / 180);
    return Math.hypot(dRa, h.dec - cen.dec);
  };
  return {
    fov: L.fov, w: W, h: H, alt: L.alt, az: L.az,
    gaia: g.length, deep: hits.filter(h => h.kind === 'deepstar').length,
    top: g.filter(h => h.y < H * 0.15).length,
    bot: g.filter(h => h.y > H * 0.85).length,
    lef: g.filter(h => h.x < W * 0.15).length,
    rig: g.filter(h => h.x > W * 0.85).length,
    beyond035: g.filter(h => dist(h) > 0.35).length,
    generic: names.filter(n => n === '확장 성도 별' || n === '확장 별').length,
    sample: g.slice(0, 3).map(h => ({ id: h.id, mag: +(h.mag || 0).toFixed(2) }))
  };
}"""


def main():
    import sys
    roots = sys.argv[1:]
    srv = None
    if roots:
        print('실서버 검증: ' + ' · '.join(roots))
        srv = None
    else:
        srv, root0 = serve()
        roots = [root0]
    SHOT_DIR.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        for root in roots:
            run_server(br, root)
        br.close()
    if srv:
        srv.shutdown()
    print('\n통과 %d · 실패 %d' % (len(PASSES), len(FAILS)))
    print('스크린샷: %s' % SHOT_DIR)
    if FAILS:
        print('실패: ' + ', '.join(FAILS))
        raise SystemExit(1)


def run_server(br, root):
    print('\n=== %s' % root)
    suffix = '' if '127.0.0.1' in root else '-' + re.sub(r'[^a-z0-9]+', '', root.replace('https://', '').lower())[:12]
    if True:
        ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                             locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA,
                             service_workers='block')
        ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                            "localStorage.setItem('bw.deepExt','1'); } catch (e) {}")
        pg = ctx.new_page()
        reqs, errs, gaia_urls = [], [], []

        def on_req(r):
            reqs.append(r.url)
            if 'viz-bin/asu-tsv' in r.url or 'tap/sync' in r.url:
                gaia_urls.append(r.url)
        pg.on('request', on_req)

        def on_console(m):
            if m.type != 'error':
                return
            t = m.text
            if t.startswith('Failed to load resource') or 'CORS' in t:
                return
            errs.append('console: ' + t)
        pg.on('console', on_console)
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))

        pg.goto(urllib.parse.urljoin(root, 'mobile.html'), wait_until='load')
        pg.wait_for_timeout(2500)
        pg.evaluate("""() => {
          const w = document.getElementById('bwWelcome');
          if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; w.remove(); }
          document.querySelectorAll('.bww-back').forEach(e => e.remove());
          const fv = document.getElementById('firstVisit');
          if (fv) { const x = fv.querySelector('[data-fv-close], .fv-x, button'); if (x) x.click(); fv.hidden = true; }
          const fw = document.querySelector('.first-visit-wrap'); if (fw) fw.style.display = 'none';
          const l = document.getElementById('live'); if (l) l.scrollIntoView();
        }""")
        pg.wait_for_timeout(600)

        def settle(fov, tries=22):
            pg.evaluate(SET_FOV, fov)
            pg.wait_for_timeout(1500)          # 디바운스 420ms + 첫 프레임
            for _ in range(tries):             # 실제 네트워크(2~13초)를 넉넉히
                st = pg.evaluate("() => window.DeepSky ? DeepSky.stats() : null")
                if st and st['gaiaReq'] > 0 and st['gaiaOk'] + st['gaiaFail'] >= st['gaiaReq']:
                    break
                pg.wait_for_timeout(1000)
            pg.wait_for_timeout(700)
            return pg.evaluate("() => DeepSky.stats()")

        results = {}
        for label, fov in (('10deg', 10.0), ('1deg', 1.0), ('1arcmin', 1 / 60.0)):
            if label != '10deg':
                # 화면 중심을 방금 받은 Gaia 별 하나에 맞춥니다(1′ 처럼 좁은 시야는 하늘에서
                # 별을 정확히 겨눠야 별이 보입니다 — 실기기에서 사용자가 하는 것과 같습니다).
                centre = pg.evaluate("""() => {
                  const L = window.OneulBam.live;
                  const g = (L.hits || []).filter(h => h.kind === 'gaia').sort((a, b) => a.mag - b.mag)[0];
                  if (!g) return null;
                  window.OneulBam.aimRaDec(g.ra, g.dec, 'Gaia 검증별');
                  return { id: g.id, ra: g.ra, dec: g.dec, mag: g.mag };
                }""")
                pg.wait_for_timeout(900)
                print('    중심 별: %s' % centre)
                if centre:
                    # aimRaDec 는 0.12도 안으로 붙으면 움직임을 멈춥니다. 1분 화면에서는 그 0.12도가
                    # 화면 밖이라, 별의 지평 좌표로 시선을 정확히 맞춥니다(사용자가 별을 정중앙에 둔 것과 같음).
                    pg.evaluate("""(c) => {
                      const st = window.OneulBam.state;
                      const jd = (st.last || window.OneulBam.computeNight()).jd;
                      const h = window.Astro.equatorialToHorizontal(c.ra / 15, c.dec, st.site.lat, st.site.lon, jd);
                      window.LiveSky.setView(h.az, h.alt, null);
                    }""", centre)
                    pg.wait_for_timeout(400)
                results[label + '_centre'] = centre
            st = settle(fov)
            if label == '1arcmin':
                # 1′ 화면(세로 반각 0.5′)은 하늘이 35초에 0.15° 움직입니다(정지한 폰은 별이 몇 초 만에
                # 화면 밖으로 흐릅니다). 그래서 '가장 가까운 별로 시선 맞추기 → 그리기 → 세기'를
                # 한 번에(같은 프레임 안에서) 합니다.
                res = pg.evaluate("""() => {
                  const L = window.OneulBam.live, st = window.OneulBam.state;
                  const jd = (st.last || window.OneulBam.computeNight()).jd;
                  const list = window.DeepSky.gaiaStars();
                  let best = null, bestD = 1e9;
                  for (const g of list) {
                    const h = window.Astro.equatorialToHorizontal(g.ra / 15, g.dec, st.site.lat, st.site.lon, jd);
                    const dAz = ((h.az - L.az + 540) % 360 + 360) % 360 - 180;
                    const d = Math.hypot(dAz * Math.cos(L.alt * Math.PI / 180), h.alt - L.alt);
                    if (d < bestD) { bestD = d; best = h; }
                  }
                  if (best) {
                    window.LiveSky.aimClear(true);
                    window.LiveSky.setView(best.az, best.alt, L.fov);   // 이 호출이 그 자리에서 한 프레임 그립니다
                  }
                  const hits = (L.hits || []).filter(h => h.kind === 'gaia');
                  const m = window.DeepSky.gaiaMeta();
                  return { d: +bestD.toFixed(5), hits: hits.length, n: m.n, r: m.r,
                           first: hits[0] ? { x: +hits[0].x.toFixed(1), y: +hits[0].y.toFixed(1) } : null };
                }""")
                print('    1′ — 가장 가까운 별 %s° 로 시선 맞춤 · 그 프레임의 Gaia %d개 (조회 %d개)'
                      % (res['d'], res['hits'], res['n']))
                results['1arcmin_snap'] = res
                live = pg.evaluate(LIVE)
                live['gaia'] = res['hits']          # 정지 화면의 시간 흐름(0.15°/35초)을 빼고 그 프레임 값으로 셉니다
                st = pg.evaluate("() => DeepSky.stats()")
                meta = pg.evaluate("() => DeepSky.gaiaMeta()")
                results[label] = (live, st, meta)
                pg.screenshot(path=str(SHOT_DIR / ('gaia-live-%s%s.png' % (label, suffix))))
                continue
            live = pg.evaluate(LIVE)
            meta = pg.evaluate("() => DeepSky.gaiaMeta()")
            results[label] = (live, st, meta)
            pg.screenshot(path=str(SHOT_DIR / ('gaia-live-%s%s.png' % (label, suffix))))
            print('[%s] fov=%.4f 그려진Gaia=%d 확장=%d req=%d ok=%d fail=%d endpoint=%s r=%.3f° n=%d'
                  % (label, live['fov'], live['gaia'], live['deep'], st['gaiaReq'], st['gaiaOk'],
                     st['gaiaFail'], st['lastEndpoint'], meta['r'], meta['n']))
            print('    상/하/좌/우 끝 Gaia: %d / %d / %d / %d · 중심 0.35° 밖: %d (화면 %dx%d)'
                  % (live['top'], live['bot'], live['lef'], live['rig'], live['beyond035'],
                     live['w'], live['h']))

        # ① 원뿔 조회 주소에 -c.rd 가 실제로 실렸는가
        rd_urls = [u for u in gaia_urls if 'c.rd=' in u]
        rs_urls = [u for u in gaia_urls if 'c.rs=' in u]
        check('① Gaia 원뿔 조회가 -c.rd=(도) 로 나감 · -c.rs= 없음', bool(rd_urls) and not rs_urls,
              'rd=%d rs=%d' % (len(rd_urls), len(rs_urls)))
        if rd_urls:
            print('    예: ' + urllib.parse.unquote(rd_urls[0])[:200])

        for label in ('10deg', '1deg', '1arcmin'):
            live, st, meta = results[label]
            check('② %s — Gaia DR3 별을 실제로 받아 화면에 그림' % label,
                  live['gaia'] > 0 and st['gaiaOk'] > 0,
                  'drawn=%d ok=%d fail=%d endpoint=%s' % (live['gaia'], st['gaiaOk'], st['gaiaFail'], st['lastEndpoint']))
            check('② %s — 응답이 HTML 로 새지 않음(마지막 오류 %s)' % (label, st['lastErr']),
                  st['lastErr'] in (None, 'Gaia 응답 없음'), st['lastErr'])

        # ③ 1° — 화면 가장자리까지 (예전 반경 0.35° 였다면 비어 있던 자리)
        live2, st2, meta2 = results['1deg']
        check('③ 1° 시야 — 조회 반경 1.15°(fov×1.15)', abs(meta2['r'] - 1.15) < 1e-6, meta2['r'])
        check('③ 1° 시야 — 화면 위·아래 끝에도 Gaia 별', live2['top'] > 0 and live2['bot'] > 0,
              'top=%d bot=%d' % (live2['top'], live2['bot']))
        check('③ 1° 시야 — 예전 반경(0.35°) 밖의 별이 화면에 있음(수정이 실제로 별을 채움)',
              live2['beyond035'] > 0, 'beyond0.35=%d' % live2['beyond035'])

        # ③-b 1′ — 조준한 그 별이 화면에
        live3, st3, meta3 = results['1arcmin']
        cen = results.get('1arcmin_centre') or {}
        check('③ 1′ 시야 — 조회 반경 0.03°(fov×1.15, 최소 1.8′)', abs(meta3['r'] - 0.03) < 1e-6, meta3['r'])
        check('③ 1′ 시야 — 조준한 Gaia 별이 화면에 그려짐', live3['gaia'] > 0,
              'drawn=%d n=%d centre=%s' % (live3['gaia'], meta3['n'], cen.get('id')))

        # ④ 타일 주소에 판 번호
        tiles = [u for u in reqs if '/assets/data/deep/d-' in u]
        versioned = [u for u in tiles if 'v=20261128.18' in u]
        check('④ 확장 타일 요청에 ?v=20261128.18', bool(tiles) and len(versioned) == len(tiles),
              'tiles=%d versioned=%d' % (len(tiles), len(versioned)))
        check('④ names.json·manifest 도 판 번호를 붙임',
              all('v=20261128.18' in u for u in reqs if u.endswith('names.json') or '/deep/manifest.json' in u),
              [u[-60:] for u in reqs if u.endswith('names.json') or '/deep/manifest.json' in u][:3])

        # ⑤ '확장 성도 별' 이라는 이름이 남아 있지 않은가
        live1 = results['1deg'][0]
        check("⑤ 확장 별 이름에 '확장 성도 별' 없음(카탈로그 번호)", live1['generic'] == 0,
              'generic=%d / deep=%d' % (live1['generic'], live1['deep']))

        # ⑥ 화면을 빠르게 움직여 요청을 취소(Abort)해도 정상 서버가 '쉼'에 오르지 않는가
        pg.evaluate("""() => {
          try { localStorage.removeItem('bw.gaia.ep.v2'); localStorage.removeItem('bw.gaia.ep'); } catch (e) {}
          const s0 = LiveSky.state();
          LiveSky.setView(s0.az, 60, 10);
        }""")
        pg.wait_for_timeout(500)
        for k in range(6):
            pg.evaluate("""(k) => { const s = LiveSky.state(); LiveSky.setView(s.az + 9 + k, 58, 10); }""", k)
            pg.wait_for_timeout(220)
        pg.wait_for_timeout(900)
        ep = pg.evaluate("""() => ({ v2: localStorage.getItem('bw.gaia.ep.v2'), old: localStorage.getItem('bw.gaia.ep') })""")
        import json as _json
        try:
            epd = _json.loads(ep['v2'] or '{}')
        except Exception:
            epd = None
        bad = [k for k, v in (epd or {}).items() if not v.get('ok')]
        check('⑥ 화면을 움직여 취소한 요청이 서버를 쉬게 하지 않음 (실패 기록 %d개)' % len(bad), epd is not None and not bad,
              {'ep': epd, 'old 키 사용': ep['old'] is not None})
        check('⑥-1 서버 기억 키가 v2 (예전 6시간 차단 기록 초기화)', ep['old'] is None, ep['old'])

        check('⑦ 콘솔·페이지 오류 0건', not errs, errs[:4])

        ctx.close()


if __name__ == '__main__':
    main()
