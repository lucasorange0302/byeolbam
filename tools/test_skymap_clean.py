#!/usr/bin/env python3
"""🗺️ 전천 지도 딥스카이 제거 · Gaia 별 크기 위계 · 추적 OFF · 시야 중앙 반경 (2026-11-29)

  A 전천 지도(1×·3.5×): 초록 DSO 마커·이름표·히트 영역 0개, 별·별자리·행성·달은 그대로
  B 라이브 뷰: 딥스카이는 그대로(확장 ON), Gaia 별은 0.30~0.85px 의 작은 점(후광 0)
  C 시야 중앙: 중앙 초록 원(반지름 20px) 밖 천체는 '시야 중앙'으로 뜨지 않음
  D 추적 OFF: 바깥 「🧭 추적」 불빛이 즉시 꺼지고, 보던 방위·고도가 그대로 유지됨
  E 콘솔 오류 0건

  python3 tools/test_skymap_clean.py [URL]
"""
import sys, json, threading, functools, http.server, socketserver
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else None
if URL:
    BASE = URL if URL.endswith('/') else URL + '/'
    srv = None
else:
    PORT = 8817
    ROOT = '/workspace/astronomy-site'

    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', PORT), functools.partial(Q, directory=ROOT))
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    BASE = 'http://127.0.0.1:%d/' % PORT

res = {'base': BASE, 'checks': []}


def ok(name, good, detail):
    res['checks'].append({'name': name, 'ok': bool(good), 'detail': detail})
    print(('PASS ' if good else 'FAIL ') + name + ' :: ' + json.dumps(detail, ensure_ascii=False)[:420])


COUNT = """() => {
  const svg = document.getElementById('skyMap');
  const all = [...svg.querySelectorAll('*')];
  const green = all.filter(e => {
    const st = (e.getAttribute('stroke') || '').replace(/\\s/g, '');
    const fl = (e.getAttribute('fill') || '').replace(/\\s/g, '');
    return /rgba\\(126,224,192|#7ee0c0/i.test(st) || /rgba\\(126,224,192|#7ee0c0/i.test(fl);
  });
  return {
    green: green.length,
    dsoHit: svg.querySelectorAll('[data-sky^="dso:"]').length,
    wideHit: svg.querySelectorAll('[data-sky^="wide:"]').length,
    dsoLabels: svg.querySelectorAll('.sky-dso-label').length,
    stars: svg.querySelectorAll('.sky-star-label').length,
    cons: svg.querySelectorAll('.sky-con-name').length,
    planets: svg.querySelectorAll('.sky-planet-label').length,
    starHits: svg.querySelectorAll('[data-sky^="star:"]').length
  };
}"""

with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                         is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    errs = []

    def on_console(m):
        t = m.text
        if m.type != 'error':
            return
        # 바깥 API(VizieR 미러 등)의 연결·CORS 실패는 앱 오류가 아닙니다 — 앱은 조용히 다음 서버로
        # 넘어갑니다(.21 부터는 1.2초 경쟁으로 두 번째 미러도 함께 띄우므로, 이 환경처럼 그 미러가
        # 막혀 있으면 브라우저가 CORS 오류를 찍습니다. test_hybrid_gaia 와 같은 기준입니다.)
        if t.startswith('Failed to load resource') or 'CORS policy' in t or 'Access to fetch' in t:
            return
        errs.append(t)

    pg.on('console', on_console)
    pg.on('pageerror', lambda e: errs.append(str(e)))

    # 환영 안내가 화면을 가리지 않게 미리 '봤음'으로 표시합니다.
    pg.add_init_script("try { localStorage.setItem('bw.welcome.seen', '1'); } catch (e) {}")
    pg.goto(BASE + 'index.html#skymap', wait_until='load')
    pg.wait_for_timeout(2600)
    pg.evaluate("() => { const c = document.querySelector('#bwWelcome .bww-x'); if (c) c.click(); const d = document.getElementById('bwWelcome'); if (d) d.remove(); }")
    pg.wait_for_timeout(400)
    pg.evaluate("() => { if (window.__views) __views.go('skymap'); }")
    pg.wait_for_timeout(700)

    # ---- A 전천 지도
    a1 = pg.evaluate(COUNT)
    ok('A-1 전천 지도 1× — 초록 DSO 0개 (마커·이름표·히트)', a1['green'] == 0 and a1['dsoHit'] == 0 and a1['wideHit'] == 0 and a1['dsoLabels'] == 0, a1)
    ok('A-2 전천 지도 1× — 별·별자리·행성은 그대로', a1['stars'] > 0 and a1['cons'] > 0 and a1['planets'] > 0 and a1['starHits'] > 0, a1)
    pg.evaluate("() => window.__skyZoom(3.5)")
    pg.wait_for_timeout(900)
    a2 = pg.evaluate(COUNT)
    ok('A-3 전천 지도 3.5× — 초록 DSO 0개', a2['green'] == 0 and a2['dsoHit'] == 0 and a2['wideHit'] == 0 and a2['dsoLabels'] == 0, a2)
    ok('A-4 전천 지도 3.5× — 별·별자리 이름 유지(확대해도 다시 그리지 않음)',
       a2['stars'] == a1['stars'] and a2['cons'] == a1['cons'], {'1x': a1['stars'], '35x': a2['stars']})
    pg.evaluate("() => window.__skyZoom(1)")
    pg.wait_for_timeout(200)

    # ---- B 라이브 뷰 (딥스카이 유지 · Gaia 작은 점)
    pg.evaluate("() => { if (window.__views) __views.go('live'); }")
    pg.wait_for_timeout(1200)
    pg.evaluate("() => LiveSky.setView(180, 45, 1)")
    pg.wait_for_timeout(9000)
    b = pg.evaluate("""() => {
      const L = OneulBam.live || {};
      return { fov: L.fov, deepLimit: L.deepLimit, gaia: (L.hits || []).filter(h => h.kind === 'gaia').length,
               deep: (L.hits || []).filter(h => h.kind === 'deepstar').length,
               bodies: LiveSky.bodies() };
    }""")
    ok('B-1 라이브 뷰 1° — 딥스카이 확장·Gaia 가 그대로 그려짐', b['gaia'] > 0 or b['deepLimit'] > 0, b)
    sh = pg.evaluate("""() => ({
      g115: LiveSky.deepShape('gaia', 11.5), g14: LiveSky.deepShape('gaia', 14),
      g17: LiveSky.deepShape('gaia', 17), g208: LiveSky.deepShape('gaia', 20.8),
      d5: LiveSky.deepShape('local', 5), d12: LiveSky.deepShape('local', 12)
    })""")
    gaia_max = max(sh[k]['r'] for k in ('g115', 'g14', 'g17', 'g208'))
    gaia_alpha_max = max(sh[k]['a'] for k in ('g115', 'g14', 'g17', 'g208'))
    ok('B-2 Gaia 별은 0.30~0.85px · 알파 ≤0.58 · 후광 없음 (주별 1.05~3.0px 아래)',
       abs(sh['g115']['r'] - 0.85) < 0.02 and abs(sh['g208']['r'] - 0.30) < 0.02
       and gaia_max <= 0.86 and gaia_alpha_max <= 0.59 and 'halo' not in sh['g115']
       and abs(sh['g14']['r'] - 0.78) < 0.03 and abs(sh['g17']['r'] - 0.45) < 0.03, sh)
    ok('B-3 로컬 확장 별(5·12등)은 주별보다 작고 Gaia 보다 큼', sh['d5']['r'] <= 1.0 and sh['d5']['r'] > gaia_max and sh['d12']['r'] >= 0.3, sh)

    # ---- C 시야 중앙 반경
    cands = pg.evaluate("""() => {
      const c = OneulBam.state.last, out = [];
      c.planets.forEach(p => { if (p.hor.alt > 8) out.push({ kind: 'planet', key: p.key, name: p.name, az: p.hor.az, alt: p.hor.alt }); });
      if (c.moonHor.alt > 8) out.push({ kind: 'moon', key: '', name: '달', az: c.moonHor.az, alt: c.moonHor.alt });
      return out;
    }""")
    if cands:
        t = max(cands, key=lambda x: x['alt'])
        pg.evaluate("(t) => LiveSky.setView(t.az, t.alt, 90)", t)
        pg.wait_for_timeout(700)
        c_center = pg.evaluate("() => ({ hit: document.getElementById('liveCenterCard').classList.contains('is-hit'), txt: document.getElementById('liveCenterCard').innerText })")
        # 90° 시야에서 화면 30px 떨어진 자리 — 예전(짧은 변 42% = 164px)이라면 '시야 중앙'으로 떴습니다.
        pg.evaluate("""(t) => {
          const H = document.getElementById('liveStage').getBoundingClientRect().height;
          const degPerPx = 90 / Math.max(220, H);
          const dAz = 30 * degPerPx / Math.max(0.2, Math.cos(t.alt * Math.PI / 180));
          LiveSky.setView(t.az + dAz, t.alt, 90);
        }""", t)
        pg.wait_for_timeout(700)
        c_off = pg.evaluate("() => ({ hit: document.getElementById('liveCenterCard').classList.contains('is-hit'), txt: document.getElementById('liveCenterCard').innerText })")
        ok('C-1 중앙에 정확히 맞춘 천체는 시야 중앙으로 표시', c_center['hit'] and t['name'] in c_center['txt'], c_center)
        # 30px 떨어진 자리에 다른 천체가 원 안에 들어올 수 있으니, '그 행성이 더는 중앙이 아닌 것'을 봅니다.
        ok('C-2 초록 원(20px) 밖 30px 지점의 천체는 시야 중앙이 아님',
           (not c_off['hit']) or (t['name'] not in c_off['txt']), c_off)
        ok('C-2b 초록 원 밖에 아무 천체도 없으면 안내 문구로 돌아감',
           c_off['hit'] or ('중앙 원에 맞춰' in c_off['txt']), c_off)
        pg.evaluate("""(t) => {
          const H = document.getElementById('liveStage').getBoundingClientRect().height;
          const degPerPx = 90 / Math.max(220, H);
          const dAz = 8 * degPerPx / Math.max(0.2, Math.cos(t.alt * Math.PI / 180));
          LiveSky.setView(t.az + dAz, t.alt, 90);
        }""", t)
        pg.wait_for_timeout(700)
        c_near = pg.evaluate("() => ({ hit: document.getElementById('liveCenterCard').classList.contains('is-hit'), txt: document.getElementById('liveCenterCard').innerText })")
        ok('C-3 초록 원 안(8px)에 들어오면 다시 시야 중앙', c_near['hit'], c_near)
    else:
        ok('C-0 시야 중앙 후보', False, '지평선 위 행성·달 없음')

    # ---- D 추적 OFF
    pg.evaluate("() => LiveSky.setView(200, 40, 70)")
    pg.wait_for_timeout(500)
    # 헤드리스 크롬은 requestPermission 이 'denied' 라서, 권한 허용을 흉내 냅니다.
    pg.evaluate("""() => {
      DeviceOrientationEvent.requestPermission = () => Promise.resolve('granted');
      if (window.DeviceMotionEvent) DeviceMotionEvent.requestPermission = () => Promise.resolve('granted');
      window.__fireOrient = (alpha, beta, gamma) => window.dispatchEvent(new DeviceOrientationEvent('deviceorientation',
        { alpha: alpha, beta: beta, gamma: gamma, absolute: true }));
    }""")
    pg.click('#liveTrackBtnQ')
    pg.wait_for_timeout(400)
    for i in range(6):
        pg.evaluate("(i) => window.__fireOrient(300 + i * 0.4, 88, 0)", i)
        pg.wait_for_timeout(120)
    on = pg.evaluate("""() => { const b = document.getElementById('liveTrackBtnQ');
      return { pressed: b.getAttribute('aria-pressed'), on: b.classList.contains('is-on'),
               live: LiveSky.state() }; }""")
    ok('D-1 추적 ON — 버튼 불빛·aria-pressed 켜짐', on['pressed'] == 'true' and on['on'], {'pressed': on['pressed'], 'on': on['on']})
    tracked = on['live']
    pg.click('#liveTrackBtnQ')
    pg.wait_for_timeout(1200)
    off = pg.evaluate("""() => { const b = document.getElementById('liveTrackBtnQ');
      return { pressed: b.getAttribute('aria-pressed'), on: b.classList.contains('is-on'),
               err: b.classList.contains('is-error'), live: LiveSky.state(),
               chip: (document.getElementById('liveSensorChip') || {}).textContent }; }""")
    ok('D-2 추적 OFF — 불빛·aria-pressed 즉시 꺼짐', off['pressed'] == 'false' and (not off['on']) and (not off['err']),
       {'pressed': off['pressed'], 'on': off['on'], 'err': off['err'], 'chip': off['chip']})
    d_az = abs((off['live']['az'] - tracked['az'] + 180) % 360 - 180)
    ok('D-3 추적 OFF — 보던 방위·고도가 그대로 (옛 수동 위치 200°/40° 로 되돌아가지 않음)',
       d_az < 2.0 and abs(off['live']['alt'] - tracked['alt']) < 2.0, {'tracked': [round(tracked['az'], 1), round(tracked['alt'], 1)], 'after': [round(off['live']['az'], 1), round(off['live']['alt'], 1)]})

    errs = [e for e in errs if 'vite' not in e]
    ok('E 콘솔 오류 0건', not errs, errs[:3])
    ctx.close()
    br.close()

bad = [c for c in res['checks'] if not c['ok']]
print('\n%d/%d 통과' % (len(res['checks']) - len(bad), len(res['checks'])))
sys.exit(1 if bad else 0)
