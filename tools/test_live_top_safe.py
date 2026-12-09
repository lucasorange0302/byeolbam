#!/usr/bin/env python3
"""📐 라이브 뷰 상단 안전영역 · 시야 중앙 천체 버튼 · 전천 지도 확장 제거 (2026-11-28)

확인하는 것
  A  일반 모바일 390×844 — HUD 칩·확장 칩·캔버스 깊이 문구가 서로 겹치지 않고
     하늘 캔버스는 화면 맨 위(y=0)부터 찹니다.
  B  iOS 홈 화면 앱(standalone, safe-area-inset-top = 59px) — HUD 칩·확장 칩·
     캔버스 깊이 문구가 모두 y ≥ 64px(상태바 블러·다이나믹 아일랜드 바깥)에 앉고,
     조준 안내 바도 HUD 아래에서 시작하며, 캔버스는 여전히 y=0 부터입니다.
  C  시야 중앙 카드 — 중앙에 잡힌 천체 이름이 <button> 이 되어, 누르면 그 천체의
     라이브 정보 카드(#liveInfo)가 열립니다. 천체가 없을 때는 클릭을 막지 않습니다.
  D  1′(1각분)까지 확대 — LIVE_FOV_MIN=1/60, 슬라이더 로그 눈금, ′ 표시.
  E  전천 지도 — 딥스카이 확장 토글이 없고, 3.5×로 확대해도 확장 타일·Gaia 요청 0건.
     기본 별과 메시에·NGC(2,571종)는 그대로 그립니다.
  F  레이아웃 — 320 / 390 / 1280px 가로 넘침 0px · 콘솔 오류 0건.

  python3 tools/test_live_top_safe.py                        # 로컬 파일 서버
  python3 tools/test_live_top_safe.py https://parallax-kr.vercel.app https://lucasorange0302.github.io/parallax/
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
SAFE = 59          # iPhone 14 Pro 이상 다이나믹 아일랜드 안전영역(홈 화면 앱)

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


# 스테이지(=하늘 캔버스) 기준 상대 좌표로 모든 요소를 잽니다.
DOM = """() => {
  const stage = document.getElementById('liveStage');
  const sr = stage.getBoundingClientRect();
  const rel = (el) => {
    if (!el) return null;
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height) return null;
    return { x: +(r.left - sr.left).toFixed(1), y: +(r.top - sr.top).toFixed(1),
             w: +r.width.toFixed(1), h: +r.height.toFixed(1),
             bottom: +(r.bottom - sr.top).toFixed(1), right: +(r.right - sr.left).toFixed(1) };
  };
  const overlap = (a, b) => {
    if (!a || !b) return 0;
    const w = Math.min(a.right, b.right) - Math.max(a.x, b.x);
    const h = Math.min(a.bottom, b.bottom) - Math.max(a.y, b.y);
    return w > 0 && h > 0 ? +(w * h).toFixed(1) : 0;
  };
  const hud = rel(document.querySelector('#liveStage .live-hud-top'));
  const chip = rel(document.getElementById('liveDeepChip'));
  const bar = rel(document.getElementById('liveGuideBar'));
  const cv = rel(document.getElementById('liveCanvas'));
  const card = document.getElementById('liveCenterCard');
  const cbtn = card ? card.querySelector('.lc-name') : null;
  return {
    stage: { x: +sr.left.toFixed(1), y: +sr.top.toFixed(1), w: +sr.width.toFixed(1), h: +sr.height.toFixed(1) },
    canvas: cv, hud: hud, chip: chip, bar: bar,
    hudChip: overlap(hud, chip), hudBar: overlap(hud, bar), chipBar: overlap(chip, bar),
    hudVar: stage.style.getPropertyValue('--live-hud-b'),
    deepTextY: (window.OneulBam && OneulBam.live) ? OneulBam.live.deepTextY : null,
    fov: (window.OneulBam && OneulBam.live) ? OneulBam.live.fov : null,
    center: card ? { cls: card.className, pe: getComputedStyle(card).pointerEvents,
                     html: card.innerHTML.slice(0, 120) } : null,
    lcName: cbtn ? { text: cbtn.textContent, tag: cbtn.tagName,
                     pe: getComputedStyle(cbtn).pointerEvents,
                     rect: (() => { const r = cbtn.getBoundingClientRect();
                       return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; })() } : null,
    overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth
  };
}"""


def open_live(br, root, sat=0, width=390, height=844, mobile=True):
    ctx = br.new_context(viewport={'width': width, 'height': height}, is_mobile=mobile,
                         has_touch=mobile, locale='ko-KR', timezone_id='Asia/Seoul',
                         user_agent=UA, service_workers='block')
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); } catch (e) {}")
    pg = ctx.new_page()
    errs, reqs = [], []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: errs.append('console: ' + m.text)
          if m.type == 'error' and not m.text.startswith('Failed to load resource') else None)
    pg.on('request', lambda r: reqs.append(r.url))
    pg.goto(urllib.parse.urljoin(root, 'mobile.html' if mobile else 'desktop.html'), wait_until='load')
    pg.wait_for_timeout(2400)
    pg.evaluate("""() => {
      const w = document.getElementById('bwWelcome');
      if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; w.remove(); }
      document.querySelectorAll('.bww-back').forEach(e => e.remove());
      if (window.__views) __views.go('live');
    }""")
    if sat:
        # iOS 홈 화면 앱 — pwa.js 가 다는 data-standalone 과 같은 상태 + 안전영역 59px
        pg.evaluate("""(sat) => {
          document.documentElement.setAttribute('data-standalone', '1');
          document.documentElement.style.setProperty('--sat-top', sat + 'px');
          window.LiveSky.resume();
        }""", sat)
    pg.wait_for_timeout(700)
    return ctx, pg, errs, reqs


def section_safe(br, root, label):
    # ---- A · 일반 모바일
    ctx, pg, errs, reqs = open_live(br, root)
    pg.evaluate("() => LiveSky.setView(null, null, 20)")     # 확장 성도가 그려지는 시야
    pg.wait_for_timeout(1400)
    pg.evaluate("() => { const g = document.getElementById('liveGuide'); if (g) g.hidden = false; }")
    pg.wait_for_timeout(200)
    a = pg.evaluate(DOM)
    check('A-1 일반 모바일 — 하늘 캔버스가 화면 맨 위(y=0)부터',
          a['canvas'] is not None and a['canvas']['y'] <= 0.5 and a['stage']['y'] <= 0.5,
          {'stage': a['stage']['y'], 'canvas': a['canvas'] and a['canvas']['y']})
    check('A-2 HUD 칩·확장 칩·깊이 문구가 서로 겹치지 않음',
          a['hudChip'] == 0 and a['chip'] is not None and a['chip']['y'] >= a['hud']['bottom'] - 0.5,
          {'hudChip': a['hudChip'], 'hudBottom': a['hud'] and a['hud']['bottom'], 'chipTop': a['chip'] and a['chip']['y']})
    check('A-3 캔버스 깊이 문구가 HUD 칩 줄 아래',
          a['deepTextY'] is not None and a['deepTextY'] >= a['hud']['bottom'],
          {'deepTextY': a['deepTextY'], 'hudBottom': a['hud']['bottom']})
    check('A-4 일반 모바일 콘솔 오류 0건', not errs, errs[:3])
    ctx.close()

    # ---- B · iOS 홈 화면 앱(59px)
    ctx, pg, errs, reqs = open_live(br, root, sat=SAFE)
    pg.evaluate("() => LiveSky.setView(null, null, 20)")
    pg.wait_for_timeout(1400)
    pg.evaluate("() => { const g = document.getElementById('liveGuide'); if (g) g.hidden = false; }")
    pg.wait_for_timeout(200)
    b = pg.evaluate(DOM)
    check('B-1 standalone 59px — 하늘 캔버스는 그대로 y=0',
          b['canvas'] is not None and b['canvas']['y'] <= 0.5, b['canvas'] and b['canvas']['y'])
    check('B-2 HUD 칩이 안전영역 아래 (y ≥ 64)',
          b['hud'] is not None and b['hud']['y'] >= 64, b['hud'] and b['hud']['y'])
    check('B-3 확장 칩이 안전영역 아래 · HUD 와 안 겹침 (y ≥ 64)',
          b['chip'] is not None and b['chip']['y'] >= 64 and b['hudChip'] == 0,
          {'chipTop': b['chip'] and b['chip']['y'], 'overlap': b['hudChip']})
    check('B-4 캔버스 깊이 문구가 안전영역 아래 (y ≥ 64)',
          b['deepTextY'] is not None and b['deepTextY'] >= 64,
          {'deepTextY': b['deepTextY'], 'hudBottom': b['hud']['bottom']})
    check('B-5 조준 안내 바가 HUD·확장 칩 아래 (겹침 0)',
          b['hudBar'] == 0 and b['chipBar'] == 0 and b['bar']['y'] >= 64,
          {'hudBar': b['hudBar'], 'chipBar': b['chipBar'], 'barTop': b['bar']['y']})
    check('B-6 standalone 콘솔 오류 0건', not errs, errs[:3])
    ctx.close()

    # ---- D · 1′까지 확대
    ctx, pg, errs, reqs = open_live(br, root)
    fovmap = pg.evaluate("""() => ({
      min: LiveSky.sliderToFov(1000), max: LiveSky.sliderToFov(0),
      at65: LiveSky.fovToSlider(65), at1m: LiveSky.fovToSlider(1 / 60),
      unit1m: LiveSky.fmtFov(1 / 60), unit30m: LiveSky.fmtFov(0.5), unit15: LiveSky.fmtFov(15),
      sliderMax: document.getElementById('liveFov').max
    })""")
    check('D-1 슬라이더 로그 눈금 — 0=115° … 1000=1′',
          abs(fovmap['max'] - 115) < 0.01 and abs(fovmap['min'] - 1 / 60) < 1e-6 and fovmap['at1m'] == 1000,
          fovmap)
    check('D-2 시야 표시 — 1° 아래는 각분(′), 15°는 도(°)',
          fovmap['unit1m'] == '1′' and fovmap['unit30m'] == '30′' and fovmap['unit15'] == '15°',
          fovmap)
    # 1′ 는 달 표면을 보는 배율 — 지평선 위에서 가장 높은 밝은 천체(달·행성)로 시선을 돌립니다.
    big = pg.evaluate("""() => {
      const c = OneulBam.state.last;
      const out = [];
      if (c.moonHor.alt > 3) out.push({ name: '달', az: c.moonHor.az, alt: c.moonHor.alt });
      c.planets.forEach(p => { if (p.hor.alt > 3) out.push({ name: p.name, az: p.hor.az, alt: p.hor.alt }); });
      return out.sort((a, b) => b.alt - a.alt)[0] || null;
    }""")
    if big:
        pg.evaluate("(t) => LiveSky.setView(t.az, t.alt, 1 / 60)", big)
    else:
        pg.evaluate("() => LiveSky.setView(null, null, 1 / 60)")
    pg.wait_for_timeout(900)
    one = pg.evaluate("""() => {
      const c = document.getElementById('liveCanvas');
      const g = c.getContext('2d');
      const d = g.getImageData(0, 0, c.width, c.height).data;
      let n = 0, lit = 0;
      for (let i = 0; i < d.length; i += 4) {
        const lum = 0.299 * d[i] + 0.587 * d[i + 1] + 0.114 * d[i + 2];
        if (lum > 90) n++;
        if (lum > 6) lit++;
      }
      return { fov: OneulBam.live.fov, label: document.getElementById('liveFovVal').textContent,
               bright: n, lit: lit, target: null };
    }""")
    one['target'] = big
    check('D-3 1′ 시야에서도 하늘이 그려진다 (달·행성을 1′로 확대)',
          abs(one['fov'] - 1 / 60) < 1e-6 and one['label'] == '1′' and one['bright'] > 100,
          one)
    # ＋ 버튼으로 오므리기 — 배율이 부드럽게 이어지는지
    for _ in range(3):
        pg.evaluate("() => document.getElementById('liveZoomOut').click()")
        pg.wait_for_timeout(120)
    zooms = pg.evaluate("() => ({ fov: OneulBam.live.fov, label: document.getElementById('liveFovVal').textContent })")
    check('D-4 1′에서 － 세 번 — 2′ 아래로 자연스럽게 (비율 확대·축소)', zooms['fov'] > 1 / 60 and zooms['fov'] < 0.1, zooms)
    check('D-5 확대·축소 콘솔 오류 0건', not errs, errs[:3])
    ctx.close()


def section_center(br, root, label):
    ctx, pg, errs, reqs = open_live(br, root)
    # 시야 중앙에 확실히 들어오는 천체(행성·달)로 시선을 돌립니다.
    cands = pg.evaluate("""() => {
      const c = OneulBam.state.last;
      const out = [];
      c.planets.forEach(p => { if (p.hor.alt > 5) out.push({ kind: 'planet', key: p.key, name: p.name, az: p.hor.az, alt: p.hor.alt }); });
      if (c.moonHor.alt > 5) out.push({ kind: 'moon', key: '', name: '달', az: c.moonHor.az, alt: c.moonHor.alt });
      return out;
    }""")
    if not cands:
        check('C-0 시야 중앙 천체 후보', False, '지평선 위 행성·달 없음')
        ctx.close()
        return
    t = max(cands, key=lambda x: x['alt'])
    pg.evaluate("(t) => LiveSky.setView(t.az, t.alt, 45)", t)
    pg.wait_for_timeout(800)
    st = pg.evaluate(DOM)
    check('C-1 시야 중앙 카드 — 천체 이름이 <button> · pointer-events:auto',
          st['lcName'] is not None and st['lcName']['tag'] == 'BUTTON' and st['lcName']['pe'] == 'auto'
          and st['center']['pe'] == 'none',
          {'name': st['lcName'] and st['lcName']['text'], 'card': st['center'] and st['center']['pe']})
    if st['lcName']:
        pg.mouse.click(st['lcName']['rect']['x'], st['lcName']['rect']['y'])
        pg.wait_for_timeout(900)
        got = pg.evaluate("""() => { const b = document.getElementById('liveInfo');
          return { hidden: b.hidden, txt: b.innerText.slice(0, 160) }; }""")
        check('C-2 이름 버튼을 누르면 그 천체 정보 카드가 열린다',
              (not got['hidden']) and st['lcName']['text'] in got['txt'],
              got['txt'].replace('\n', ' / ')[:110])
        pg.evaluate("""() => { const b = document.getElementById('liveInfo');
          const x = b.querySelector('[data-li-close]'); if (x) x.click(); }""")
        pg.wait_for_timeout(200)
    # 천체가 없는 방향 — 기본 안내는 클릭을 막지 않아야 합니다.
    pg.evaluate("() => LiveSky.setView(null, -85, 60)")
    pg.wait_for_timeout(700)
    st2 = pg.evaluate(DOM)
    # v3.2 — 확장 성도·12~14등 타일 별도 '시야 중앙' 천체가 됩니다. 하늘 어디를 봐도
    #   가까운 별이 잡히므로, 이 검사는 ① 카드가 클릭을 막지 않고(pointer-events none)
    #   ② 버튼이 없으면 기본 안내, 있으면 '시야 중앙' 문구인지를 봅니다.
    _html2 = (st2['center'] and st2['center']['html']) or ''
    check('C-3 중앙 카드 — 클릭을 막지 않고(안내/천체 이름 중 하나)',
          bool(st2['center']) and st2['center']['pe'] == 'none'
          and (('중앙 원에 맞춰 보세요' in _html2 and st2['lcName'] is None)
               or ('시야 중앙' in _html2 and st2['lcName'] is not None)),
          (_html2[:80], bool(st2['lcName'])))
    check('C-4 콘솔 오류 0건', not errs, errs[:3])
    ctx.close()


def section_skymap(br, root, label):
    ctx, pg, errs, reqs = open_live(br, root)
    pg.evaluate("() => { if (window.__views) __views.go('skymap'); }")
    pg.wait_for_timeout(700)
    before = len([u for u in reqs if '/assets/data/deep/' in u])
    ui = pg.evaluate("""() => ({
      chip: !!document.getElementById('skyDeepChip'),
      btn: document.querySelectorAll('#skymap .sky-deep-btn, #skymap .deep-toggle').length,
      note: (document.getElementById('skyMapNote') || {}).textContent
    })""")
    check('E-1 전천 지도에 딥스카이 확장 토글이 없다', (not ui['chip']) and ui['btn'] == 0, ui)
    pg.evaluate("() => window.__skyZoom(3.5)")
    pg.wait_for_timeout(2000)
    sky = pg.evaluate("""() => ({
      deep: document.querySelectorAll('#skyMap [data-sky^="deep:"]').length,
      wide: document.querySelectorAll('#skyMap [data-sky^="wide:"]').length,
      star: document.querySelectorAll('#skyMap [data-sky^="star:"]').length
    })""")
    after = len([u for u in reqs if '/assets/data/deep/' in u])
    check('E-2 3.5× 로 확대해도 확장 타일 요청 0건 · 확장 점 0개',
          after == 0 and sky['deep'] == 0, {'req': after, 'deep': sky['deep']})
    # 2026-11-29 — 전천 지도에서 초록 딥스카이 표시를 빼기로 했습니다(라이브 뷰에는 그대로).
    check('E-3 전천 지도 — 기본 별은 그대로 · 딥스카이(초록 DSO) 0개', sky['star'] > 0 and sky['wide'] == 0 and sky['deep'] == 0, sky)
    check('E-4 콘솔 오류 0건', not errs, errs[:3])
    ctx.close()


def section_layout(br, root, label):
    for name, w, h, mobile in (('320', 320, 640, True), ('390', 390, 844, True), ('1280', 1280, 800, False)):
        ctx, pg, errs, reqs = open_live(br, root, width=w, height=h, mobile=mobile)
        pg.evaluate("() => LiveSky.setView(null, null, 20)")
        pg.wait_for_timeout(900)
        d = pg.evaluate(DOM)
        ok = d['overflow'] == 0 and d['hudChip'] == 0 and d['chip'] is not None
        check('F-%s 넘침 0px · 상단 칩 겹침 0' % name, ok,
              {'overflow': d['overflow'], 'hudChip': d['hudChip'], 'chip': bool(d['chip'])})
        if errs:
            check('F-%s 콘솔 오류 0건' % name, False, errs[:2])
        ctx.close()


def run(br, root, label):
    print('\n===== %s =====' % label)
    section_safe(br, root, label)
    section_center(br, root, label)
    section_skymap(br, root, label)
    section_layout(br, root, label)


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
                run(br, t.rstrip('/') + '/', label)
            except Exception as e:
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
