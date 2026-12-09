#!/usr/bin/env python3
# 별너울 · 🌌 하이브리드 Gaia · 확장 카탈로그 · 딥스카이 ON/OFF 검증
#   로컬:   python3 tools/test_hybrid_gaia.py
#   실서버: python3 tools/test_hybrid_gaia.py https://parallax-kr.vercel.app/ https://lucasorange0302.github.io/parallax/
#
# 확인하는 것
#   ① 상단 「딥스카이 확장 OFF」 — 확대(라이브 15°·전천 지도 3.5×·확장 도감 검색)해도
#      확장 타일·Gaia 네트워크 요청이 0건
#   ② 「ON」 — 단계적 확대에 따라 로컬 타일 지연 로딩 → Gaia DR3 실시간 요청이 일어나고
#      라이브 캔버스에 그려지며, 눌러서 Gaia DR3 ID·등급·색지수·거리 정보가 열림
#   (2026-11-28) 전천 지도에서는 확장 자체를 뺐습니다 — 토글 없음·확대해도 확장 요청 0건,
#      기본 별과 메시에·NGC(2,571종)만 그립니다.
#   ③ 퀴즈·기본 도감(2,571종)에 확장/Gaia 별이 섞이지 않음
#   ④ 320px / 390px / 가로모드 / 1280px 레이아웃 넘침 0px · 토글 접근성
#
# Gaia 응답은 VizieR asu-tsv(I/355/gaiadr3) 형식 그대로 되돌려 주는 목을 씁니다.
#   목 안의 별 값은 실제 ESA Gaia DR3(ARI Heidelberg TAP)에서 2026-11-28에 받은
#   300개 표본(tools/fixtures/gaia_dr3_sample.json)을 요청한 좌표 주변으로 옮겨 쓴 것입니다.
import functools
import http.server
import json
import pathlib
import re
import socketserver
import sys
import threading
import urllib.parse

from playwright.sync_api import sync_playwright

BASE = pathlib.Path(__file__).resolve().parent.parent
FIXTURE = BASE / 'tools' / 'fixtures' / 'gaia_dr3_sample.json'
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


# ---------------------------------------------------------------- Gaia 목 응답
SAMPLE = json.load(open(FIXTURE, encoding='utf-8'))['rows']


def vizier_tsv(ra0, dec0):
    lines = ['Source|RA_ICRS|DE_ICRS|Gmag|BP-RP|Plx', '---|deg|deg|mag|mag|mas']
    for r in SAMPLE:
        ra = (ra0 + r['dra']) % 360
        dec = max(-89.9, min(89.9, dec0 + r['ddec']))
        lines.append('|'.join([
            r['id'], '%.11f' % ra, '%+.11f' % dec, '%.6f' % r['g'],
            '' if r['bprp'] is None else '%.6f' % r['bprp'],
            '' if r['plx'] is None else '%.4f' % r['plx'],
        ]))
    return '\n'.join(lines) + '\n'


def install_gaia_mock(pg):
    """VizieR asu-tsv 요청을 가로채 실제와 같은 TSV로 답합니다."""
    def handler(route):
        u = urllib.parse.urlparse(route.request.url)
        qs = urllib.parse.parse_qs(u.query)
        c = (qs.get('-c') or ['0 0'])[0].replace(',', ' ').split()
        try:
            ra0, dec0 = float(c[0]), float(c[1])
        except (IndexError, ValueError):
            ra0, dec0 = 0.0, 0.0
        route.fulfill(status=200, headers={'Access-Control-Allow-Origin': '*', 'Content-Type': 'text/plain'},
                      body=vizier_tsv(ra0, dec0))
    pg.route(re.compile(r'.*viz-bin/asu-tsv.*'), handler)


GAIA_HOSTS = ('viz-bin/asu-tsv', 'gea.esac.esa.int', 'gaia.ari.uni-heidelberg.de')


def is_gaia(url):
    return any(h in url for h in GAIA_HOSTS)


# --------------------------------------------------------------------- helpers
# 시야는 라이브 API 로 바꿉니다 — #liveFov 슬라이더는 1′~115° 를 담는 로그 눈금(0~1000)이라
# 값을 그대로 도(°)로 넣을 수 없습니다(2026-11-28). 화면과 같은 경로(setView)를 씁니다.
SET_FOV = """(v) => { window.LiveSky.setView(null, null, v); }"""


def mag_curve(f):
    """앱과 같은 로그 곡선 — 65° 6.4등, 시야가 절반이 될 때마다 +2.05등
    (시야 절반 = 면적 1/4, 별 밀도를 유지하려면 약 2등이 올라가야 합니다)."""
    import math
    return 6.4 + 2.05 * math.log2(65.0 / min(65.0, max(1 / 60.0, f)))

LIVE_HITS = """() => {
  const L = window.OneulBam && OneulBam.live;
  if (!L) return null;
  return {
    deep: (L.hits || []).filter(h => h.kind === 'deepstar').length,
    gaia: (L.hits || []).filter(h => h.kind === 'gaia').length,
    count: L.deepCount || 0,
    fov: L.fov
  };
}"""

CANVAS_INK = """(rgbFirst) => {
  const c = document.getElementById('liveCanvas');
  if (!c) return -1;
  const g = c.getContext('2d');
  const d = g.getImageData(0, 0, c.width, c.height).data;
  let n = 0;
  for (let i = 0; i < d.length; i += 4) {
    if (rgbFirst) { if (d[i] > 220 && d[i + 1] > 170 && d[i + 2] > 90 && d[i + 2] < 210) n++; }
    else if (d[i] > 150 && d[i + 1] > 170 && d[i + 2] > 200) n++;
  }
  return n;
}"""


def stats(pg):
    return pg.evaluate("() => window.DeepSky ? DeepSky.stats() : null")


def deep_reqs(reqs):
    return [u for u in reqs if '/assets/data/deep/' in u]


def gaia_reqs(reqs):
    return [u for u in reqs if is_gaia(u)]


def open_page(br, root, label, off=False, mobile=True, width=390, height=844, set_deep=True):
    ctx = br.new_context(viewport={'width': width, 'height': height}, is_mobile=mobile, has_touch=mobile,
                         locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA, service_workers='block')
    script = "try { localStorage.setItem('bw.welcome.seen','1');"
    if set_deep:
        script += "localStorage.setItem('bw.deepExt', '%s');" % ('0' if off else '1')
    script += " } catch (e) {}"
    ctx.add_init_script(script)
    pg = ctx.new_page()
    reqs, errs = [], []

    def on_req(r):
        reqs.append(r.url)

    def on_console(m):
        t = m.text
        if m.type != 'error':
            return
        if t.startswith('Failed to load resource') or 'CORS policy' in t or 'Access to fetch' in t:
            return      # 외부 API 차단은 앱 오류가 아닙니다(앱은 조용히 폴백)
        errs.append('console: ' + t)
    pg.on('request', on_req)
    pg.on('console', on_console)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.goto(urllib.parse.urljoin(root, 'mobile.html' if mobile else 'desktop.html'), wait_until='load')
    pg.wait_for_timeout(2200)
    pg.evaluate("""() => {
      const w = document.getElementById('bwWelcome');
      if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; w.remove(); }
      document.querySelectorAll('.bww-back').forEach(e => e.remove());
      /* 첫 방문 지역 안내 카드도 걷어 냅니다 — 화면 위쪽을 덮어 캔버스 터치를 가로챕니다 */
      const fv = document.getElementById('firstVisit');
      if (fv) { const x = fv.querySelector('[data-fv-close], .fv-x, button'); if (x) x.click(); fv.hidden = true; }
      const fw = document.querySelector('.first-visit-wrap'); if (fw) fw.style.display = 'none';
    }""")
    return ctx, pg, reqs, errs


# ------------------------------------------------------------------- ① OFF
def run_off(br, root, label):
    ctx, pg, reqs, errs = open_page(br, root, label, off=True)
    # OFF 상태 확인
    st0 = stats(pg)
    check('①-a OFF 로드 — DeepSky OFF·요청 0건',
          st0 is not None and st0['on'] is False and len(deep_reqs(reqs)) == 0,
          'deep=%d on=%s' % (len(deep_reqs(reqs)), st0 and st0['on']))
    check('①-b OFF 표시 — 상단·라이브·확장 탭 토글 모두 aria-pressed=false (전천 지도는 토글 없음)',
          pg.evaluate("""() => ['deepExtBtn','liveDeepChip','deepPanelToggle'].every(id => {
            const b = document.getElementById(id); return b && b.getAttribute('aria-pressed') === 'false'; })
            && !document.getElementById('skyDeepChip')"""))
    # 라이브 최대 확대
    pg.evaluate(SET_FOV, 1)
    pg.wait_for_timeout(1600)
    live = pg.evaluate(LIVE_HITS)
    # 전천 지도 최대 확대
    pg.evaluate("() => { if (window.__views) __views.go('skymap'); }")
    pg.wait_for_timeout(500)
    pg.evaluate("() => window.__skyZoom(3.5)")
    pg.wait_for_timeout(1200)
    skydeep = pg.evaluate("() => document.querySelectorAll('#skyMap [data-sky^=\"deep:\"]').length")
    # 확장 도감 탭 + Gaia 검색
    pg.evaluate("() => { if (window.__views) __views.go('catalog'); }")
    pg.wait_for_timeout(400)
    pg.evaluate("() => document.getElementById('tabDeep').click()")
    pg.wait_for_timeout(400)
    pg.evaluate("""() => { const q=document.getElementById('deepQuery'); q.value='3209521209381041024'; document.getElementById('deepGo').click(); }""")
    pg.wait_for_timeout(1500)
    panel_note = pg.evaluate("() => document.getElementById('deepResult').textContent.trim().slice(0,60)")
    st1 = stats(pg)
    check('①-c OFF 확대해도 확장 타일 요청 0건 (라이브 15°·전천 3.5×·확장 탭)',
          len(deep_reqs(reqs)) == 0 and st1['tileReq'] == 0, 'deep=%d tileReq=%d' % (len(deep_reqs(reqs)), st1['tileReq']))
    check('①-d OFF 이면 Gaia 요청도 0건', len(gaia_reqs(reqs)) == 0 and st1['gaiaReq'] == 0,
          'gaia=%d' % len(gaia_reqs(reqs)))
    check('①-e OFF 라이브에 확장 별 0개 · 지도에 확장 점 0개', live['deep'] == 0 and live['gaia'] == 0 and skydeep == 0,
          'deep=%s sky=%s' % (live['deep'], skydeep))
    check('①-f OFF 확장 탭 안내 문구', '꺼져' in panel_note, panel_note)
    check('①-g OFF 콘솔 오류 0건', not errs, errs[:3])
    ctx.close()


# -------------------------------------------------------------------- ② ON
def run_on(br, root, label):
    ctx, pg, reqs, errs = open_page(br, root, label, off=False)
    install_gaia_mock(pg)
    st0 = stats(pg)
    check('②-a ON 로드 — 기본 시야에서는 확장 요청 0건(게으른 로딩)',
          st0['on'] is True and len(deep_reqs(reqs)) == 0, 'deep=%d' % len(deep_reqs(reqs)))

    # (1) 라이브 30° — 로컬 타일만
    pg.evaluate("() => document.getElementById('live').scrollIntoView()")
    pg.wait_for_timeout(200)
    pg.evaluate(SET_FOV, 30)
    pg.wait_for_timeout(1800)
    st1 = stats(pg)
    live1 = pg.evaluate(LIVE_HITS)
    n1 = len(deep_reqs(reqs))
    check('②-b 라이브 30° — 로컬 확장 타일 지연 로딩 + 별 그리기',
          st1['tileReq'] > 0 and st1['tileOk'] > 0 and live1['deep'] > 0,
          'tileReq=%d ok=%d stars=%d hits=%d' % (st1['tileReq'], st1['tileOk'], st1['starsLoaded'], live1['deep']))
    check('②-c 라이브 30° — Gaia는 아직 부르지 않음', st1['gaiaReq'] == 0, 'gaiaReq=%d' % st1['gaiaReq'])
    # 2026-11-28: 카탈로그 번호를 담느라 타일을 30°×15°(144칸)로 잘게 나눴습니다 — 칸 수가 늘어도 한 칸은 가볍습니다.
    check('②-d 타일 파일은 화면에 걸치는 칸만 (요청 수 ≤ 28)', n1 <= 28, n1)

    # (1-b) 이름이 없는 확장 별도 실제 카탈로그 번호로 — '확장 성도 별'은 예외 폴백에만
    names = pg.evaluate("""() => {
      const L = window.OneulBam.live;
      const ns = (L.hits || []).filter(h => h.kind === 'deepstar').map(h => h.name || '');
      const has = (re) => ns.filter(x => re.test(x)).length;
      return { n: ns.length, hip: has(/^HIP /), hd: has(/^HD /), hr: has(/^HR /), hyg: has(/^HYG /),
               named: ns.filter(x => x && !/^(HIP|HD|HR|HYG) /.test(x)).length,
               generic: ns.filter(x => x === '확장 성도 별' || x === '확장 별').length,
               sample: ns.slice(0, 5) };
    }""")
    check('②-b2 확장 별 제목 — 이름 있는 별은 이름, 나머지는 실제 카탈로그 번호(HIP/HD/HR/HYG)',
          names['n'] > 0 and names['generic'] == 0 and names['hip'] > 0 and
          names['hip'] + names['hd'] + names['hr'] + names['hyg'] + names['named'] == names['n'],
          names)

    # 그 별을 눌러 정보 창 제목도 같은 번호인지
    dpos = pg.evaluate("""() => {
      const L = window.OneulBam.live;
      /* 화면 안에 실제로 그려진 별만 — inBox(p, 6) 은 화면 밖 6px 까지 히트를 남기므로
         가장 밝은 별이 y=-4px 처럼 캔버스 바로 위에 걸릴 수 있습니다(.21 타일 반경 축소로 노출). */
      const h = (L.hits || []).filter(x => x.kind === 'deepstar' && /^(HIP|HD|HR|HYG) /.test(x.name || '')
        && x.x > 8 && x.x < L.w - 8 && x.y > 8 && x.y < L.h - 8)
        .sort((a, b) => a.mag - b.mag)[0];
      if (!h) return null;
      const r = document.getElementById('liveStage').getBoundingClientRect();
      return { x: r.left + h.x, y: r.top + h.y, name: h.name };
    }""")
    if dpos:
        pg.evaluate("() => document.getElementById('liveStage').scrollIntoView({block: 'center'})")
        pg.wait_for_timeout(250)
        dpos = pg.evaluate("""() => {
          const L = window.OneulBam.live;
          const h = (L.hits || []).filter(x => x.kind === 'deepstar' && /^(HIP|HD|HR|HYG) /.test(x.name || '')
            && x.x > 8 && x.x < L.w - 8 && x.y > 8 && x.y < L.h - 8)
            .sort((a, b) => a.mag - b.mag)[0];
          if (!h) return null;
          const r = document.getElementById('liveStage').getBoundingClientRect();
          return { x: r.left + h.x, y: r.top + h.y, name: h.name };
        }""")
    if dpos:
        # 무대 좌표로 직접 click 이벤트를 보냅니다 — 페이지 스크롤 때문에 마우스 좌표가
        # 어긋나 엉뚱한 천체(금성)가 잡히던 문제를 없앱니다.
        pg.evaluate("""(name) => {
          const L = window.OneulBam.live;
          const h = (L.hits || []).filter(x => x.kind === 'deepstar' && x.name === name)[0];
          if (!h) return false;
          const r = document.getElementById('liveStage').getBoundingClientRect();
          const st = document.getElementById('liveStage');
          const x = r.left + h.x, y = r.top + h.y;
          const o = { clientX: x, clientY: y, bubbles: true, cancelable: true, pointerId: 7, pointerType: 'touch', isPrimary: true };
          st.dispatchEvent(new PointerEvent('pointerdown', o));
          st.dispatchEvent(new PointerEvent('pointerup', o));   // 탭 판정은 pointerup 에서 합니다
          return true;
        }""", dpos['name'])
        pg.wait_for_timeout(800)
        dtxt = pg.evaluate("() => { const b=document.getElementById('liveInfo'); return b.hidden ? '' : b.innerText; }")
        check('②-b3 확장 별을 누르면 정보 창 제목도 카탈로그 번호', dpos['name'] in dtxt,
              (dpos['name'], dtxt.replace('\n', ' / ')[:90]))
        pg.evaluate("() => { const b=document.getElementById('liveInfo'); const x=b.querySelector('[data-li-close]'); if(x) x.click(); }")
        pg.wait_for_timeout(200)
    else:
        check('②-b3 확장 별을 누르면 정보 창 제목도 카탈로그 번호', False, 'no deepstar hit')

    # (2) 라이브 1° — Gaia DR3 실시간 (곡선상 15.1등까지)
    pg.evaluate(SET_FOV, 1)
    pg.wait_for_timeout(4000)
    st2 = stats(pg)
    live2 = pg.evaluate(LIVE_HITS)
    check('②-e 라이브 1° — Gaia DR3 실시간 요청 1회 · 그리기',
          st2['gaiaReq'] >= 1 and st2['gaiaOk'] >= 1 and live2['gaia'] > 0,
          'req=%d ok=%d fail=%d drawn=%d' % (st2['gaiaReq'], st2['gaiaOk'], st2['gaiaFail'], live2['gaia']))
    gold = pg.evaluate(CANVAS_INK, True)
    check('②-f Gaia 별이 캔버스에 실제로 찍힘(금빛 픽셀)', gold > 20, gold)

    # (2-b) 시야에 따라 매끄럽게 깊어지는가 — 로그 곡선(2배마다 +1.45등)
    ladder = []
    for f in (60, 55, 40, 28, 20, 6, 3, 1):
        pg.evaluate(SET_FOV, f)
        pg.wait_for_timeout(900)
        ladder.append(pg.evaluate("() => ({ fov: OneulBam.live.fov, lim: +(OneulBam.live.deepLimit || 0).toFixed(2), shown: OneulBam.live.deepShown || 0 })"))
    lims = [x['lim'] for x in ladder]
    want = [min(mag_curve(f), 15.0) for f in (60, 55, 40, 28, 20, 6, 3, 1)]   # v3.5: 12~15등 타일(14~15등은 HF)
    check('②-e2 시야가 좁아질수록 한계 등급이 매끄럽게 깊어짐 (60→1°, 로그 곡선·v3.5 12~15등 타일)',
          all(abs(lims[i] - want[i]) < 0.06 for i in range(len(lims))) and
          all(lims[i] <= lims[i + 1] + 0.001 for i in range(len(lims) - 1)),
          ' / '.join('%g°%.2f등(목표 %.2f·%d개)' % (x['fov'], x['lim'], want[i], x['shown']) for i, x in enumerate(ladder)))
    check('②-e3 65°에서 6.4등 · 2배 확대마다 +2.05등 (60·30·15°)',
          abs(mag_curve(65) - 6.4) < 0.001 and
          abs(mag_curve(30) - (mag_curve(60) + 2.05)) < 0.001 and
          abs(mag_curve(15) - (mag_curve(30) + 2.05)) < 0.001,
          '%s' % [round(mag_curve(f), 2) for f in (65, 60, 30, 15, 17, 10, 3, 1)])
    pg.evaluate(SET_FOV, 70)
    pg.wait_for_timeout(800)
    wide = pg.evaluate("() => ({ lim: OneulBam.live.deepLimit, shown: OneulBam.live.deepShown })")
    check('②-e4 넓은 시야(70°)에서는 확장 별을 그리지 않음', wide['lim'] == 0 and wide['shown'] == 0, wide)
    pg.evaluate(SET_FOV, 1 / 60)
    pg.wait_for_timeout(1500)
    deep1 = pg.evaluate("() => ({ fov: OneulBam.live.fov, lim: OneulBam.live.deepLimit, gaiaMax: OneulBam.live.deepLimit })")
    label1 = pg.evaluate("() => LiveSky.fmtFov(OneulBam.live.fov)")
    check('②-e5 1′까지 확대 — 시야 표시가 1′ · 로컬 한계는 15등(12~15등 타일)에서 멈춤',
          label1 == '1′' and deep1['lim'] == 15, {'label': label1, 'deep': deep1})

    # (3) Gaia 별 터치 → 정보 창
    #   1′ 화면은 하늘 0.017°×0.008° 만 담아 Gaia 별이 화면에 한 개도 안 들어오는 날이 있습니다
    #   (v3.6 배포본에서도 0건 — 검사 자체가 흔들렸습니다). 별이 확실히 있는 1°로 돌아가서 누릅니다.
    pg.evaluate(SET_FOV, 1)
    pg.wait_for_timeout(1600)

    pos = pg.evaluate("""() => {
      const L = window.OneulBam.live;
      const h = (L.hits || []).filter(x => x.kind === 'gaia').sort((a,b) => a.mag - b.mag)[0];
      if (!h) return null;
      const r = document.getElementById('liveStage').getBoundingClientRect();
      return { x: r.left + h.x, y: r.top + h.y, id: h.id };
    }""")
    if pos:
        pg.mouse.click(pos['x'], pos['y'])
        pg.wait_for_timeout(700)
        txt = pg.evaluate("() => { const b=document.getElementById('liveInfo'); return b.hidden ? '' : b.innerText; }")
        check('②-g Gaia 별을 누르면 정보 창 — Gaia DR3 ID·색지수·거리',
              ('Gaia DR3' in txt) and (str(pos['id']) in txt) and ('색지수' in txt or '거리' in txt),
              txt.replace('\n', ' / ')[:120])
        pg.evaluate("() => { const b=document.getElementById('liveInfo'); const x=b.querySelector('[data-li-close]'); if(x) x.click(); }")
        pg.wait_for_timeout(200)
    else:
        check('②-g Gaia 별을 누르면 정보 창', False, 'no gaia hit')

    # (4) 전천 지도 — 확장은 빠졌습니다(2026-11-28): 토글 없음 · 확대해도 확장 타일/Gaia 요청 0건
    #     기본 별과 확대 시 메시에·NGC(2,571종)는 그대로 그려집니다.
    pg.evaluate("() => { if (window.__views) __views.go('skymap'); }")
    pg.wait_for_timeout(600)
    pg.evaluate("() => window.__skyZoom(1)")
    pg.wait_for_timeout(300)
    before = len(deep_reqs(reqs))
    g_before = stats(pg)['gaiaReq']
    pg.evaluate("() => window.__skyZoom(2.2)")
    pg.wait_for_timeout(1500)
    sky_ui = pg.evaluate("""() => ({
        chip: !!document.getElementById('skyDeepChip'),
        chipBtn: document.querySelectorAll('#skymap .sky-deep-btn, #skymap .deep-toggle').length,
        deepPts: document.querySelectorAll('#skyMap [data-sky^="deep:"]').length,
        wide: document.querySelectorAll('#skyMap [data-sky^="wide:"]').length,
        stars: document.querySelectorAll('#skyMap [data-sky^="star:"]').length,
        debug: typeof window.__skyDeep
      })""")
    check('②-h 전천 지도 — 확장 토글 없음 · 확장 점 없음', (not sky_ui['chip']) and sky_ui['chipBtn'] == 0 and sky_ui['deepPts'] == 0,
          'chip=%s btn=%d deepPts=%d' % (sky_ui['chip'], sky_ui['chipBtn'], sky_ui['deepPts']))
    pg.evaluate("() => window.__skyZoom(3.5)")
    pg.wait_for_timeout(2200)
    sky_ui2 = pg.evaluate("""() => ({
        wide: document.querySelectorAll('#skyMap [data-sky^="wide:"]').length,
        stars: document.querySelectorAll('#skyMap [data-sky^="star:"]').length,
        deepPts: document.querySelectorAll('#skyMap [data-sky^="deep:"]').length
      })""")
    st_sky = stats(pg)
    check('②-i 전천 지도 3.5× — 확대해도 확장 타일·Gaia 요청 0건',
          len(deep_reqs(reqs)) == before and st_sky['gaiaReq'] == g_before,
          'tile=%d→%d gaia=%d→%d' % (before, len(deep_reqs(reqs)), g_before, st_sky['gaiaReq']))
    check('②-i2 전천 지도 3.5× — 기본 별은 그대로 · 딥스카이(초록 DSO)는 0개 (2026-11-29)',
          sky_ui2['stars'] > 0 and sky_ui2['wide'] == 0 and sky_ui2['deepPts'] == 0,
          'wide=%d stars=%d deepPts=%d' % (sky_ui2['wide'], sky_ui2['stars'], sky_ui2['deepPts']))
    ok_card = pg.evaluate("""() => {
        const svg = document.getElementById('skyMap');
        const all = [...svg.querySelectorAll('*')];
        const green = all.filter(e => {
          const st = (e.getAttribute('stroke') || '').replace(/\s/g, '');
          return /rgba\(126,224,192|#7ee0c0/i.test(st);
        });
        return { green: green.length, wide: svg.querySelectorAll('[data-sky^="wide:"]').length,
                 dso: svg.querySelectorAll('[data-sky^="dso:"]').length };
      }""")
    check('②-j 전천 지도 — 초록 딥스카이 마커·히트 영역 0개 (라이브 뷰에서만 보입니다)',
          ok_card['green'] == 0 and ok_card['wide'] == 0 and ok_card['dso'] == 0, ok_card)
    pg.evaluate("() => { const m=document.getElementById('modal'); if(m) m.hidden=true; document.body.style.overflow=''; window.__skyZoom(1); }")
    # (5) 확장 도감 탭 — 구역 목록 · Gaia ID 검색 · 이름 검색
    pg.evaluate("() => { if (window.__views) __views.go('catalog'); }")
    pg.wait_for_timeout(400)
    pg.evaluate("() => document.getElementById('tabDeep').click()")
    pg.wait_for_timeout(1200)
    cards = pg.evaluate("() => document.querySelectorAll('#deepResult .deep-card').length")
    check('②-k 확장 도감 — 구역에서 밝은 순 카드', cards >= 20, cards)
    labels = pg.evaluate("() => Array.from(document.querySelectorAll('#deepResult .deep-card b')).slice(0, 8).map(b => b.textContent)")
    check('②-k2 확장 도감 카드 제목도 카탈로그 번호', any(str(x).startswith(('HIP ', 'HD ', 'HR ', 'HYG ')) for x in labels), labels)
    pg.evaluate("""() => { const q=document.getElementById('deepQuery'); q.value='3209521209381041024'; document.getElementById('deepGo').click(); }""")
    pg.wait_for_timeout(1600)
    gcard = pg.evaluate("() => { const c=document.querySelector('#deepResult .deep-card'); return c ? c.innerText : ''; }")
    check('②-l 확장 도감 — Gaia DR3 ID 조회 결과 카드', 'Gaia DR3' in gcard, gcard.replace('\n', ' / ')[:90])
    pg.evaluate("() => document.querySelector('#deepResult .deep-card').click()")
    pg.wait_for_timeout(700)
    modal = pg.evaluate("() => document.getElementById('modalBody').innerText")
    check('②-m Gaia 카드 상세 — ID·BP−RP·거리', ('Gaia DR3 ID' in modal) and ('Gaia DR3' in modal), modal.replace('\n', ' / ')[:130])
    pg.evaluate("() => { const m=document.getElementById('modal'); m.hidden=true; document.body.style.overflow=''; }")
    nameq = pg.evaluate("() => (window.DeepSky ? null : null)")
    del nameq
    pg.evaluate("""() => { const q=document.getElementById('deepQuery'); q.value='Chi'; document.getElementById('deepGo').click(); }""")
    pg.wait_for_timeout(1200)
    ncards = pg.evaluate("() => document.querySelectorAll('#deepResult .deep-card').length")
    check('②-n 확장 도감 — 이름 검색(Chi)', ncards >= 1, ncards)

    st3 = stats(pg)
    check('②-o 확장 카탈로그 규모 — 11만 6천여 개·144타일', st3['manifestCount'] == 116006, st3['manifestCount'])
    check('②-p ON 콘솔 오류 0건', not errs, errs[:3])
    ctx.close()


# --------------------------------------------------- ③ 퀴즈·기본 도감 분리
def run_quiz(br, root, label):
    ctx, pg, reqs, errs = open_page(br, root, label, off=False)
    st = pg.evaluate("""() => ({
      catalog: (window.SKY_DATA && SKY_DATA.catalog.length) || 0,
      space: (window.SPACE_CATALOG && SPACE_CATALOG.items.length) || 0,
      stars: (window.SKY_DATA && SKY_DATA.stars.length) || 0
    })""")
    # 확장 타일을 실제로 받아 둔 뒤에도 퀴즈 풀이 그대로인지
    pg.evaluate("() => { if (window.__views) __views.go('catalog'); }")
    pg.wait_for_timeout(400)
    pg.evaluate("() => document.getElementById('tabDeep').click()")
    pg.wait_for_timeout(1500)
    st2 = pg.evaluate("""() => ({
      catalog: (window.SKY_DATA && SKY_DATA.catalog.length) || 0,
      space: (window.SPACE_CATALOG && SPACE_CATALOG.items.length) || 0,
      tiles: DeepSky.stats().tilesHeld,
      deepNames: (() => { const m = DeepSky.manifest(); if (!m) return 0; return m.count; })()
    })""")
    check('③-a 기본 도감(대표 52) · 전체 도감(2,571종) 그대로',
          st['catalog'] == 52 and st['space'] == 2571 and st2['space'] == 2571,
          '대표=%d 전체=%d→%d' % (st['catalog'], st['space'], st2['space']))
    check('③-b 확장 타일을 받아도 기본·전체 도감 길이 불변', st2['tiles'] > 0 and st2['catalog'] == 52 and st2['space'] == 2571,
          'tiles=%d 대표=%d 전체=%d' % (st2['tiles'], st2['catalog'], st2['space']))
    q = pg.evaluate("""() => {
      const out = [];
      for (const s of [1,2,3]) for (const lv of [1,2,3]) {
        const qs = window.ByeolQuiz.build(s, lv, 20);
        out.push({ scope: s, level: lv, n: qs.length,
                   text: qs.map(x => (x.q || '') + '|' + (x.a || '') + '|' + (x.key || '')).join('§') });
      }
      return out;
    }""")
    alltext = '§'.join(x['text'] for x in q)
    check('③-c 퀴즈 9개 조합 20문제씩 생성', all(x['n'] == 20 for x in q),
          ','.join('%d:%d' % (x['scope'], x['n']) for x in q))
    check('③-d 퀴즈에 Gaia DR3 문구 없음', 'Gaia' not in alltext and 'DR3' not in alltext)
    leak = pg.evaluate("""() => {
      const m = DeepSky.manifest();
      if (!m) return 0;
      const names = [];
      const all = [];
      for (const t of m.tiles) { /* 타일은 이미 받은 것만 */ }
      return 0;
    }""")
    del leak
    # 실제로 받아 둔 확장 별 이름이 퀴즈 정답/보기에 나오는지
    leak2 = pg.evaluate("""() => {
      const qs = [];
      for (const s of [1,2,3]) for (const lv of [1,2,3]) qs.push(...window.ByeolQuiz.build(s, lv, 20));
      const texts = qs.map(x => JSON.stringify(x));
      const st = DeepSky.stats();
      return { n: qs.length, hasGaia: texts.some(t => /gaia/i.test(t)), tiles: st.tilesHeld };
    }""")
    check('③-e 퀴즈 안에 Gaia 항목 없음(확장 로딩 후)', (not leak2['hasGaia']) and leak2['n'] == 180, leak2)
    check('③-f 퀴즈 탭은 여전히 동작', pg.evaluate("""() => {
        document.getElementById('tabQuiz').click();
        return !!document.querySelector('#quizShell .quiz-intro, #quizShell .quiz-card, #quizShell .quiz-start');
      }"""))
    check('③-g 콘솔 오류 0건', not errs, errs[:3])
    ctx.close()


# ------------------------------------------- ⑥ 기본 도감 검색 → 전체 도감 확장
def run_wide_search(br, root, label):
    ctx, pg, reqs, errs = open_page(br, root, label)
    pg.evaluate("() => { if (window.__views) __views.go('catalog'); }")
    pg.wait_for_timeout(600)
    pg.evaluate("""() => { const i=document.getElementById('searchInput'); i.value='NGC 891';
        i.dispatchEvent(new Event('input',{bubbles:true})); }""")
    pg.wait_for_timeout(700)
    r = pg.evaluate("""() => ({
        hits: document.querySelectorAll('#wideHits .deep-card').length,
        head: (document.querySelector('.wide-hits-head') || {}).textContent || '',
        hidden: document.getElementById('wideHits').hidden,
        grid: document.getElementById('catalogGrid').innerText.slice(0, 40)
    })""")
    check('⑥-a 기본 도감 검색이 전체 도감(2,571종)까지 찾음', (not r['hidden']) and r['hits'] >= 1 and '2,571' in r['head'], r['head'])
    pg.evaluate("() => { const c = document.querySelector('#wideHits .deep-card'); if (c) c.click(); }")
    pg.wait_for_timeout(800)
    opened = pg.evaluate("""() => {
        const m = document.getElementById('spaceModal');
        if (!m || m.hidden) return '';
        return (m.innerText || '').split('\\n').join(' ').slice(0, 70);
      }""")
    check('⑥-b 그 카드를 누르면 전체 도감 상세 카드', 'NGC' in opened or '은하' in opened, opened[:70])
    pg.evaluate("() => { const m=document.getElementById('spaceModal'); if (m) m.hidden = true; document.body.classList.remove('space-lock'); }")
    # 검색을 지우면 전체 도감 결과가 사라져야 합니다
    pg.evaluate("() => { const i=document.getElementById('searchInput'); i.value=''; i.dispatchEvent(new Event('input',{bubbles:true})); }")
    pg.wait_for_timeout(500)
    check('⑥-c 검색을 지우면 전체 도감 결과 숨김', pg.evaluate("() => document.getElementById('wideHits').hidden"))
    check('⑥-d 퀴즈 범위는 그대로 2,571종', pg.evaluate("() => SPACE_CATALOG.items.length") == 2571)
    check('⑥-e 콘솔 오류 0건', not errs, errs[:3])
    ctx.close()


# ------------------------------------------------------------- ④ 레이아웃
def run_layout(br, root, label):
    cases = [('320', 320, 640, True), ('390', 390, 844, True), ('가로 844×390', 844, 390, True), ('1280', 1280, 800, False)]
    for name, w, h, mobile in cases:
        ctx, pg, reqs, errs = open_page(br, root, label, off=False, mobile=mobile, width=w, height=h)
        pg.evaluate("() => { if (window.__views) __views.go('catalog'); }")
        pg.wait_for_timeout(400)
        pg.evaluate("() => document.getElementById('tabDeep').click()")
        pg.wait_for_timeout(900)
        def vis_of(js):
            return pg.evaluate("""(js) => { const b = eval(js); if (!b) return false;
                const r = b.getBoundingClientRect(); return r.width > 0 && r.height > 0; }""", js)
        seen = {}
        pg.evaluate("() => { if (window.__views) __views.go('live'); }")
        pg.wait_for_timeout(450)
        seen['live'] = pg.evaluate("""() => {
          const b = document.getElementById('liveDeepChip'); const r = b.getBoundingClientRect();
          const st = document.getElementById('liveStage').getBoundingClientRect();
          return r.width > 0 && r.left >= st.left - 1 && r.right <= st.right + 1 && r.top >= st.top - 1;
        }""")
        pg.evaluate("() => { if (window.__views) __views.go('skymap'); }")
        pg.wait_for_timeout(450)
        seen['sky'] = pg.evaluate("() => !document.getElementById('skyDeepChip') && !document.querySelector('#skymap .sky-deep-btn')")
        pg.evaluate("() => { if (window.__views) __views.go('catalog'); }")
        pg.wait_for_timeout(450)
        seen['panel'] = vis_of("document.getElementById('deepPanelToggle')")
        seen['header'] = vis_of("document.getElementById('deepExtBtn')")
        over = pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        cards = pg.evaluate("() => document.querySelectorAll('#deepResult .deep-card').length")
        seen['menu'] = pg.evaluate("""() => { const b = document.getElementById('deepMenuBtn'); return !!b; }""")
        need = seen['live'] and seen['sky'] and seen['panel'] and (seen['header'] or mobile) and seen['menu']
        if not mobile:
            need = need and seen['header']
        check('④-%s 넘침 0px · 확장 토글(전천 지도는 없음) · 확장 도감 카드' % name, over == 0 and need,
              'over=%d live=%s skyOff=%s panel=%s header=%s menu=%s' % (over, seen['live'], seen['sky'], seen['panel'], seen['header'], seen['menu']))
        check('④-%s 확장 도감 카드 렌더' % name, cards >= 1, cards)
        if errs:
            check('④-%s 콘솔 오류 0건' % name, False, errs[:2])
        ctx.close()

    # 단일 파일판
    ctx, pg, reqs, errs = open_page(br, root, label, off=False)
    pg.goto(urllib.parse.urljoin(root, urllib.parse.quote('별너울지도.html')), wait_until='load')
    pg.wait_for_timeout(2200)
    ok = pg.evaluate("""() => {
      const b = document.getElementById('deepExtBtn');
      return !!b && !!window.DeepSky && !!document.getElementById('panelDeep');
    }""")
    pg.evaluate("() => { if (window.__views) __views.go('catalog'); }")
    pg.wait_for_timeout(400)
    pg.evaluate("() => document.getElementById('tabDeep').click()")
    pg.wait_for_timeout(1500)
    cards = pg.evaluate("() => document.querySelectorAll('#deepResult .deep-card').length")
    over = pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
    check('④-단일 파일판 — 토글·확장 탭·타일 로딩', ok and cards >= 1 and over == 0, 'cards=%d over=%d' % (cards, over))
    ctx.close()


# --------------------------------------------------------- ⑤ 상태 저장
def run_persist(br, root, label):
    ctx, pg, reqs, errs = open_page(br, root, label, set_deep=False)
    pg.evaluate("() => { try { localStorage.setItem('bw.deepExt','1'); } catch(e){} }")
    pg.reload(wait_until='load')
    pg.wait_for_timeout(1600)
    start = pg.evaluate("() => DeepSky.on()")
    pg.evaluate("() => { if (window.__views) __views.go('live'); }")
    pg.wait_for_timeout(300)
    pg.evaluate("() => document.getElementById('liveDeepChip').click()")
    pg.wait_for_timeout(400)
    off_now = pg.evaluate("() => ({ on: DeepSky.on(), ls: localStorage.getItem('bw.deepExt') })")
    pg.reload(wait_until='load')
    pg.wait_for_timeout(1700)
    after = pg.evaluate("() => ({ on: DeepSky.on(), pressed: document.getElementById('deepExtBtn').getAttribute('aria-pressed') })")
    check('⑤-a 라이브 칩으로 OFF — 저장되어 새로고침해도 OFF',
          start is True and off_now['on'] is False and off_now['ls'] == '0' and after['on'] is False and after['pressed'] == 'false',
          '%s → %s → %s' % (start, off_now, after))
    pg.evaluate("() => { if (window.__views) __views.go('live'); }")
    pg.wait_for_timeout(300)
    pg.evaluate("() => document.getElementById('liveDeepChip').click()")
    pg.wait_for_timeout(400)
    on_now = pg.evaluate("() => ({ on: DeepSky.on(), ls: localStorage.getItem('bw.deepExt') })")
    pg.reload(wait_until='load')
    pg.wait_for_timeout(1600)
    after2 = pg.evaluate("() => ({ on: DeepSky.on(), pressed: document.getElementById('deepExtBtn').getAttribute('aria-pressed') })")
    check('⑤-b 다시 ON — 저장·네 토글 동기화',
          on_now['on'] is True and on_now['ls'] == '1' and after2['on'] is True and after2['pressed'] == 'true',
          '%s → %s' % (on_now, after2))
    ctx.close()


def run(br, root, label):
    print('\n===== %s =====' % label)
    run_off(br, root, label)
    run_on(br, root, label)
    run_quiz(br, root, label)
    run_wide_search(br, root, label)
    run_layout(br, root, label)
    run_persist(br, root, label)


def main():
    targets = sys.argv[1:] or ['local']
    if targets == ['local']:
        srv, root = local_server()
        targets = [root]
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        for t in targets:
            label = '로컬' if t.startswith('http://127.0.0.1') else t
            try:
                run(br, t, label)
            except Exception as e:      # 한 곳이 실패해도 나머지 서버는 계속
                FAILS.append('%s 실행 오류' % label)
                import traceback
                traceback.print_exc()
        br.close()
    print('\n통과 %d · 실패 %d' % (len(PASSES), len(FAILS)))
    if FAILS:
        print('실패 목록:', FAILS)
    sys.exit(1 if FAILS else 0)


if __name__ == '__main__':
    main()
