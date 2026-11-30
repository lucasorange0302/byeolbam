#!/usr/bin/env python3
"""라이브 뷰 빠른 줄 — 「🌙 밤 22시」 제거 뒤 레이아웃·기능 확인 (320 / 360 / 390 / 가로 / 1280 / 데스크톱판)."""
import functools, http.server, json, pathlib, socketserver, sys, threading, urllib.parse
from playwright.sync_api import sync_playwright

BASE = pathlib.Path('/workspcae'.replace('spcae', 'space')) / 'astronomy-site'
OUT = pathlib.Path('/workspace/screenshots/live-inertia')
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def local_server():
    h = functools.partial(Quiet, directory=str(BASE))
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, 'http://127.0.0.1:%d' % srv.server_address[1]


def main():
    arg = [a for a in sys.argv[1:] if not a.startswith('-')]
    srv = None
    if arg:
        root = arg[0].rstrip('/')
    else:
        srv, root = local_server()
    errs = []
    ok = True
    report = {}
    OUT.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        b = p.chromium.launch()

        def page(w, h, mobile=True, file=None):
            ctx = b.new_context(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile,
                                device_scale_factor=2 if mobile else 1, user_agent=UA if mobile else None)
            ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); } catch (e) {}")
            pg = ctx.new_page()
            pg.on('console', lambda m: errs.append('console:' + m.text) if m.type == 'error' else None)
            pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
            pg.goto(root + '/' + (file or ('mobile.html' if mobile else 'desktop.html')), wait_until='load')
            pg.wait_for_timeout(1700)
            pg.evaluate("""() => {
              const w = document.getElementById('bwWelcome');
              if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; w.remove(); }
              document.querySelectorAll('.bww-back').forEach(e => e.remove());
              const fv = document.getElementById('firstVisit');
              if (fv) { const k = fv.querySelector('[data-fv="keep"]'); if (k) k.click(); fv.hidden = true; }
            }""")
            pg.wait_for_timeout(200)
            return ctx, pg

        def rowinfo(pg):
            return pg.evaluate("""() => {
              const row = document.querySelector('.live-quick');
              const btns = [...row.querySelectorAll('button')];
              const vis = btns.filter(b => b.offsetParent !== null && !b.hidden);
              const r = row.getBoundingClientRect();
              const lineYs = new Set(vis.map(b => Math.round(b.getBoundingClientRect().top)));
              return {
                labels: vis.map(b => b.textContent.trim()),
                n: vis.length,
                lines: lineYs.size,
                h: Math.round(r.height),
                w: Math.round(r.width),
                right: Math.round(r.right),
                left: Math.round(r.left),
                stageW: Math.round(document.getElementById('liveStage').getBoundingClientRect().width),
                stageRight: Math.round(document.getElementById('liveStage').getBoundingClientRect().right),
                night: !!document.getElementById('liveNightBtnQ') || !!document.getElementById('liveNightBtn'),
                overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
                hint: (() => { const e = document.getElementById('liveDayHint'); return e ? {hidden: e.hidden, text: e.textContent.trim()} : null; })()
              };
            }""")

        def check(tag, pg):
            nonlocal ok
            r = rowinfo(pg)
            good = (r['n'] == 4 and r['lines'] == 1 and (not r['night']) and r['overflow'] == 0
                    and r['h'] <= 44 and r['right'] <= r['stageRight'] + 2)
            report[tag] = r
            print('  %-14s 버튼 %d개 · 한 줄 %s · 높이 %dpx · 줄 오른쪽 %d / 무대 오른쪽 %d · 밤버튼 %s · 넘침 %dpx'
                  % (tag, r['n'], r['lines'] == 1, r['h'], r['right'], r['stageRight'],
                     r['night'], r['overflow']), 'OK' if good else 'FAIL', flush=True)
            ok = ok and good
            return r

        ctx, pg = page(390, 844)
        check('390', pg)
        pg.screenshot(path=str(OUT / 'quick-390.png'))
        for w, h in ((360, 740), (320, 720), (844, 390)):
            pg.set_viewport_size({'width': w, 'height': h})
            pg.wait_for_timeout(450)
            check('%dx%d' % (w, h), pg)
            if w == 320:
                pg.screenshot(path=str(OUT / 'quick-320.png'))
            if w == 844:
                pg.screenshot(path=str(OUT / 'quick-landscape.png'))
        # 레드라이트 320
        pg.set_viewport_size({'width': 320, 'height': 720})
        pg.evaluate("() => document.body.classList.add('red')")
        pg.wait_for_timeout(350)
        check('320-red', pg)
        pg.evaluate("() => document.body.classList.remove('red')")
        # 낮 안내 줄 — 버튼 없이 🕒 시각을 가리키는지
        pg.set_viewport_size({'width': 390, 'height': 844})
        pg.wait_for_timeout(300)
        hint = pg.evaluate("""() => {
          window.OneulBam.setViewDate(new Date().toISOString().slice(0,10), '13:00');
          return new Promise(r => setTimeout(() => {
            const e = document.getElementById('liveDayHint');
            r({ hidden: e.hidden, text: e.textContent.trim(), btns: e.querySelectorAll('button').length });
          }, 500));
        }""")
        report['낮 안내 줄'] = hint
        good_hint = (not hint['hidden']) and hint['btns'] == 0 and '🕒 시각' in hint['text']
        print('  낮 안내 줄      "%s" · 버튼 %d개' % (hint['text'], hint['btns']), 'OK' if good_hint else 'FAIL', flush=True)
        ok = ok and good_hint
        pg.screenshot(path=str(OUT / 'day-hint-390.png'))
        # 시각 카드는 그대로 — 22시 프리셋으로 밤하늘 이동
        pg.evaluate("() => window.OneulBam.setViewDate(new Date().toISOString().slice(0,10), '')")
        pg.wait_for_timeout(300)
        pg.click('#liveTimeBtn')
        pg.wait_for_timeout(300)
        pre = pg.evaluate("() => ({sim: window.OneulBam.state.simJd != null})")
        pg.click('#ltcPresets [data-ltc="22"]')
        pg.wait_for_timeout(700)
        post = pg.evaluate("""() => ({sim: window.OneulBam.state.simJd != null,
                                     chip: (document.getElementById('liveTimeBtn') || {}).textContent,
                                     hint: (() => { const e = document.getElementById('liveDayHint'); return e ? e.hidden : null; })()})""")
        report['시각 카드 22시'] = post
        good_clock = post['sim'] and post['hint'] is True
        print('  시각 카드 22시   시뮬레이션 %s · 칩 "%s" · 낮 안내 숨김 %s'
              % (post['sim'], (post['chip'] or '').strip(), post['hint']), 'OK' if good_clock else 'FAIL', flush=True)
        ok = ok and good_clock
        ctx.close()

        # 1280 데스크톱판 — 낮 안내 줄(무대 아래 .live-foot)이 버튼 없이 🕒 시각을 가리키는지도 확인
        c2, p2 = page(1280, 900, mobile=False)
        check('1280', p2)
        p2.evaluate("() => window.OneulBam.setViewDate(new Date().toISOString().slice(0,10), '13:00')")
        p2.wait_for_timeout(800)
        dh = p2.evaluate("""() => {
          const e = document.getElementById('liveDayHint');
          const r = e.getBoundingClientRect();
          return { hidden: e.hidden, w: Math.round(r.width), h: Math.round(r.height),
                   btns: e.querySelectorAll('button').length, text: e.textContent.trim() };
        }""")
        report['1280 낮 안내'] = dh
        good_dh = (not dh['hidden']) and dh['w'] > 100 and dh['btns'] == 0 and '🕒 시각' in dh['text']
        print('  1280 낮 안내   %dx%d · 버튼 %d개 · "%s"' % (dh['w'], dh['h'], dh['btns'], dh['text']),
              'OK' if good_dh else 'FAIL', flush=True)
        ok = ok and good_dh
        p2.screenshot(path=str(OUT / 'quick-1280.png'))
        c2.close()

        # 단일 파일판
        c3, p3 = page(390, 844, file=urllib.parse.quote('별너울지도.html'))
        check('단일파일', p3)
        c3.close()
        b.close()

    if srv:
        srv.shutdown()
    if errs:
        print('콘솔 오류:', errs[:6])
        ok = False
    else:
        print('콘솔 오류 0건')
    pathlib.Path('/workspace/work/inertia').mkdir(parents=True, exist_ok=True)
    pathlib.Path('/workspace/work/inertia/quick-row.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
    print('결과:', 'ALL OK' if ok else 'FAIL')
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
