#!/usr/bin/env python3
"""별너울 — 라이브 하늘 「해(태양)」·지평선 아래 시야·낮 땅 투명도·별/별자리 시인성 검증

  로컬:   python3 tools/test_live_sun.py
  실서버: python3 tools/test_live_sun.py https://parallax-kr.vercel.app/

확인하는 것
  1) 낮(10:00) 라이브 하늘에 태양이 그려지고, 눌러서 정보 카드가 열린다
     (방위·고도·겉보기 등급 −26.7·일출/일몰·태양 필터 경고·NASA 사진)
  2) 고도 슬라이더·시선이 −90°까지 내려가고, 그 아래에서도 격자·태양·별이 그려진다 (v3.7 — −85°→−90°)
  3) 낮 10:00 / 14:00 지평선 아래에서 별·별자리선이 땅 너머로 또렷하게 보인다
  4) 밤·낮·지평선 아래 화면을 screenshots/ 에 남긴다
"""
import sys, pathlib, functools, http.server, socketserver, threading

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else None
SHOTS = pathlib.Path('/workspace/screenshots')
SHOTS.mkdir(parents=True, exist_ok=True)

if URL:
    BASE = URL if URL.endswith('/') else URL + '/'
else:
    PORT = 8783
    ROOT = str(pathlib.Path(__file__).resolve().parent.parent)

    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

    socketserver.ThreadingTCPServer.allow_reuse_address = True
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', PORT), functools.partial(Q, directory=ROOT))
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    BASE = 'http://127.0.0.1:%d/' % PORT

errs = []
PASS, FAIL = [], []


def check(name, cond, info=''):
    (PASS if cond else FAIL).append(name)
    print(('  OK   ' if cond else '  FAIL ') + name + (('  ' + str(info)) if info and not cond else ''))


def prep(pg):
    pg.add_init_script(
        "try{localStorage.setItem('bw.welcome.seen','1');localStorage.setItem('ob.regionSeen','1');}catch(e){}")
    pg.goto(BASE + 'mobile.html#live', wait_until='load')
    pg.wait_for_timeout(1900)
    pg.evaluate("""() => {
      const fv = document.getElementById('firstVisit');
      if (fv && !fv.hidden) { const k = fv.querySelector('[data-fv="keep"]'); if (k) k.click(); }
      const w = document.getElementById('bwWelcome');
      if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); }
    }""")
    pg.wait_for_timeout(400)


def set_time(pg, hhmm):
    pg.evaluate("""(t) => {
      const el = document.getElementById('ltcTime');
      if (!el) return;
      el.value = t;
      el.dispatchEvent(new Event('change', { bubbles: true }));
    }""", hhmm)
    pg.wait_for_timeout(700)


def set_view(pg, alt, az=None, fov=None):
    # 시야는 라이브 API 로 — #liveFov 슬라이더는 1′~115° 로그 눈금(0~1000)입니다(2026-11-28).
    pg.evaluate("""([alt, az]) => {
      const a = document.getElementById('liveAlt'), z = document.getElementById('liveAz');
      if (z && az != null) { z.value = String(az); z.dispatchEvent(new Event('input', { bubbles: true })); }
      if (a) { a.value = String(alt); a.dispatchEvent(new Event('input', { bubbles: true })); }
    }""", [alt, az])
    if fov is not None:
        pg.evaluate("(f) => window.LiveSky.setView(null, null, f)", fov)
    pg.wait_for_timeout(700)


def stats(pg):
    """캔버스 픽셀 통계 — 밝은 점(별) 개수, 땅/하늘 평균 밝기, 대비."""
    return pg.evaluate("""() => {
      const cv = document.getElementById('liveCanvas');
      const g = cv.getContext('2d');
      const W = cv.width, H = cv.height;
      const img = g.getImageData(0, 0, W, H).data;
      const row = (y0, y1) => {
        let n = 0, sum = 0, hot = 0, star = 0, blue = 0;
        for (let y = Math.floor(H * y0); y < Math.floor(H * y1); y += 2) {
          for (let x = 0; x < W; x += 2) {
            const i = (y * W + x) * 4;
            const r = img[i], gg = img[i + 1], b = img[i + 2], lum = (r + gg + b) / 3;
            n++; sum += lum;
            if (lum > 150) hot++;
            if (lum > 110 && b - r < 40) star++;      // 하얀 별 점(푸른 선·배경 제외)
            if (b > r + 22 && b > 70) blue++;          // 별자리 연결선(푸른 선)
          }
        }
        return { mean: sum / Math.max(1, n), hot: hot, star: star, blue: blue, n: n };
      };
      return { top: row(0, 0.18), mid: row(0.35, 0.55), bottom: row(0.82, 1.0), w: W, h: H };
    }""")


def main():
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True,
                        device_scale_factor=2)
        pg.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        prep(pg)

        # ---------------------------------------------------- 1) 낮 10:00 태양
        print('\n[1] 낮 10:00 — 태양 그리기·정보 카드')
        set_time(pg, '10:00')
        pg.evaluate("() => { try { LiveSky.aim('sun', ''); } catch (e) {} }")
        pg.wait_for_timeout(900)
        sun = pg.evaluate("""() => {
          const s = LiveSky.state();
          const h = LiveSky.hits().filter(x => x.kind === 'sun');
          return { alt: s.alt, az: s.az, hit: h.length ? { x: h[0].x, y: h[0].y, mag: h[0].mag } : null };
        }""")
        check('라이브 하늘에 태양이 있다(터치 대상)', bool(sun['hit']), sun)
        pg.screenshot(path=str(SHOTS / 'live-sun-day-1000.png'))

        if sun['hit']:
            box = pg.evaluate("() => { const r = document.getElementById('liveStage').getBoundingClientRect(); return {l:r.left, t:r.top}; }")
            pg.mouse.click(box['l'] + sun['hit']['x'], box['t'] + sun['hit']['y'])
            pg.wait_for_timeout(900)
            card = pg.evaluate("""() => {
              const b = document.getElementById('liveInfo');
              if (!b || b.hidden) return null;
              return {
                name: b.querySelector('h3') ? b.querySelector('h3').textContent : '',
                facts: b.querySelector('.li-facts') ? b.querySelector('.li-facts').innerText : '',
                warn: !!b.querySelector('.li-sun-warn'),
                imgs: Array.from(b.querySelectorAll('.li-gallery img, .li-gallery [style*="background-image"]')).length,
                srcs: Array.from(b.querySelectorAll('.li-gallery img')).map(i => i.getAttribute('src')).slice(0, 4)
              };
            }""")
            check('태양을 누르면 정보 카드가 열린다', bool(card), card)
            if card:
                f = card['facts'].replace('−', '-')
                check('카드에 겉보기 등급 −26.7', '-26.7' in f, f[:160])
                check('카드에 일출·일몰', '일출' in card['facts'] and '일몰' in card['facts'], card['facts'][:160])
                check('카드에 태양 필터 경고', card['warn'], card)
                check('카드에 NASA 태양 사진', card['imgs'] > 0 and any('ps-sun' in (s or '') for s in card['srcs']), card['srcs'])
            pg.screenshot(path=str(SHOTS / 'live-sun-card-1000.png'))
            pg.evaluate("() => { const c = document.querySelector('#liveInfo .li-close'); if (c) c.click(); }")
            pg.wait_for_timeout(300)

        # ------------------------------------------- 2) 고도 한계 −90°와 지평선 아래 (v3.7)
        print('\n[2] 고도 한계·지평선 아래 렌더링')
        lo = pg.evaluate("() => Number(document.getElementById('liveAlt').min)")
        check('고도 슬라이더 최소값이 −90°', lo == -90, lo)
        set_view(pg, -90, 180, 100)
        st = pg.evaluate("() => LiveSky.state()")
        check('고도를 −90°까지 내릴 수 있다', st['alt'] <= -89.5, st)
        below = pg.evaluate("""() => {
          const hs = LiveSky.hits();
          return {
            stars: hs.filter(h => h.kind === 'star').length,
            sun: hs.filter(h => h.kind === 'sun').length,
            grid: LiveSky.grid()
          };
        }""")
        check('지평선 아래에서도 별이 그려진다', below['stars'] > 100, below)
        check('격자가 켜져 있다', below['grid']['on'], below)
        pg.screenshot(path=str(SHOTS / 'live-below-90-day.png'))

        # ------------------------------------------- 3) 낮 지평선 아래 가시성
        print('\n[3] 낮 지평선 아래 — 땅 너머 별·별자리')
        for t in ('10:00', '14:00'):
            set_time(pg, t)
            set_view(pg, -60, 180, 100)
            s = stats(pg)
            check(f'{t} 지평선 아래에 밝은 별 점이 보인다', s['bottom']['star'] > 40, s['bottom'])
            check(f'{t} 지평선 아래 별자리선(푸른 선)이 보인다', s['bottom']['blue'] > 200, s['bottom'])
            pg.screenshot(path=str(SHOTS / ('live-below-day-%s.png' % t.replace(':', ''))))

        # -------------------------------------------------- 4) 밤·낮 시인성 비교
        print('\n[4] 밤/낮 별·별자리 시인성')
        set_time(pg, '22:00')
        set_view(pg, 35, 180, 90)
        night = stats(pg)
        check('밤 하늘에 밝은 별 점이 많다', night['mid']['star'] > 150, night['mid'])
        pg.screenshot(path=str(SHOTS / 'live-night-2200.png'))
        set_time(pg, '10:00')
        set_view(pg, 35, 180, 90)
        day = stats(pg)
        check('낮에도 별자리선이 보인다', day['mid']['blue'] > 150, day['mid'])
        pg.screenshot(path=str(SHOTS / 'live-day-1000-sky.png'))

        print('\n콘솔 오류:', errs[:5] if errs else 0)
        check('콘솔 오류 0건', not errs, errs[:3])
        b.close()

    if not URL:
        srv.shutdown()
    print('\n통과 %d · 실패 %d' % (len(PASS), len(FAIL)))
    for f in FAIL:
        print('  ✗', f)
    sys.exit(1 if FAIL else 0)


if __name__ == '__main__':
    main()
