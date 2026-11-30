#!/usr/bin/env python3
"""학습관 점검 — 콘솔 오류 · 도해 · 검색 · 글자 크기 · 가로 넘침 · 스크린샷

  python3 tools/audit_learn.py            # 모바일 390x844
  python3 tools/audit_learn.py --all      # 320x568 · 390x844 · 1280x800 · 844x390
결과: tools/out/audit_learn.json, 스크린샷 /workspace/screenshots/learn/
"""
import argparse, json, os, pathlib, threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'tools' / 'out'
SHOTS = pathlib.Path('/workspace/screenshots/learn')
OUT.mkdir(parents=True, exist_ok=True)
SHOTS.mkdir(parents=True, exist_ok=True)
PORT = int(os.environ.get('AUDIT_PORT', '8793'))


class Q(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def decide(page_name, vw):
    return page_name or ('mobile.html' if vw < 800 else 'desktop.html')


def run(vw, vh, page_name, tag, shots=True):
    srv = ThreadingHTTPServer(('127.0.0.1', PORT), partial(Q, directory=str(ROOT)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = 'http://127.0.0.1:%d/' % PORT
    res = {'viewport': '%dx%d' % (vw, vh), 'page': page_name, 'errors': [], 'levels': [], 'figs': [],
           'overflow': [], 'shots': []}
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            ctx = b.new_context(viewport={'width': vw, 'height': vh}, device_scale_factor=2,
                                has_touch=vw < 800, is_mobile=vw < 800)
            pg = ctx.new_page()
            pg.on('pageerror', lambda e: res['errors'].append('pageerror: ' + str(e)))
            pg.on('console', lambda m: res['errors'].append('console: ' + m.text) if m.type == 'error' else None)
            pg.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
            pg.goto(base + page_name + '#learn', wait_until='load')
            pg.wait_for_timeout(2000)
            pg.evaluate("""() => {
              const fv = document.getElementById('firstVisit');
              if (fv && !fv.hidden) { const k = fv.querySelector('[data-fv="keep"]'); if (k) k.click(); }
              const w = document.getElementById('bwWelcome'); if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); }
            }""")
            pg.wait_for_timeout(300)

            # 단계별로 모든 단원을 펼칩니다.
            levels = pg.evaluate("() => Array.from(document.querySelectorAll('.learn-level')).map(b => b.getAttribute('data-level'))")
            for lv in levels:
                pg.evaluate("(lv) => document.querySelector('.learn-level[data-level=\"' + lv + '\"]').click()", lv)
                pg.wait_for_timeout(260)
                n = pg.evaluate("() => document.querySelectorAll('#learnUnits .learn-unit').length")
                heads = pg.query_selector_all('#learnUnits .learn-unit-head')
                for h in heads:
                    try:
                        if h.get_attribute('aria-expanded') == 'false':
                            h.click()
                    except Exception:
                        pass
                    pg.wait_for_timeout(60)
                pg.wait_for_timeout(500)
                info = pg.evaluate("""() => {
                  const units = Array.from(document.querySelectorAll('#learnUnits .learn-unit'));
                  return {
                    n: units.length,
                    figs: units.map(u => [u.id, u.querySelectorAll('.lu-figure, .lu-fig-grid').length,
                                          Array.from(u.querySelectorAll('.lu-figure, .lu-fig-grid')).map(f => f.getAttribute('data-fig-key'))]),
                    sims: Array.from(document.querySelectorAll('.sim')).map(s => s.getAttribute('data-sim')),
                    ovf: (() => {
                      const out = [];
                      document.querySelectorAll('#learn *').forEach(el => {
                        if (el.closest('svg')) return;                 // SVG 텍스트는 bbox 기준이라 제외
                        const sw = el.scrollWidth, cw = el.clientWidth;
                        if (cw && sw > cw + 1 && el.clientWidth > 0) {
                          const cs = getComputedStyle(el);
                          if (cs.overflowX === 'auto' || cs.overflowX === 'scroll') return;
                          out.push({cls: el.className && el.className.toString().slice(0,40), sw, cw, t: (el.textContent||'').trim().slice(0,50)});
                        }
                      });
                      return out.slice(0, 12);
                    })(),
                    pageOverflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
                    body: (() => { const p = document.querySelector('.learn-unit-body p'); if (!p) return null;
                      const cs = getComputedStyle(p); return {fs: cs.fontSize, lh: cs.lineHeight, w: Math.round(p.getBoundingClientRect().width)}; })()
                  };
                }""")
                info['level'] = lv
                res['levels'].append({k: info[k] for k in ('level', 'n', 'sims', 'pageOverflow', 'body')})
                res['figs'] += [(lv, a) for a in info['figs'] if a[1]]
                res['overflow'] += [(lv, o) for o in info['ovf']]
                if info['pageOverflow'] > 0:
                    res['errors'].append('가로 넘침 %s %dpx' % (lv, info['pageOverflow']))
                if shots:
                    pg.evaluate("() => { const el = document.querySelector('.learn-tools'); if (el) el.scrollIntoView({block:'start'}); }")
                    pg.wait_for_timeout(200)
                    p = SHOTS / ('learn-%s-%s.png' % (lv, tag))
                    pg.screenshot(path=str(p))
                    res['shots'].append(str(p))

            # 검색 동작
            pg.evaluate("() => document.querySelector('.learn-level[data-level=\"elementary\"]').click()")
            pg.wait_for_timeout(200)
            pg.fill('#luSearch', '연주시차')
            pg.wait_for_timeout(450)
            res['search'] = pg.evaluate("""() => ({
              note: (document.getElementById('luSearchNote')||{}).textContent,
              n: document.querySelectorAll('.lu-result').length,
              first: (document.querySelector('.lu-result .lu-res-title')||{}).textContent
            })""")
            if shots:
                pg.screenshot(path=str(SHOTS / ('learn-search-%s.png' % tag)))
                res['shots'].append(str(SHOTS / ('learn-search-%s.png' % tag)))
            # 결과 클릭 → 그 단원이 열리는지
            if pg.query_selector('.lu-result'):
                pg.click('.lu-result')
                pg.wait_for_timeout(700)
                res['search']['opened'] = pg.evaluate("""() => {
                  const open = document.querySelector('.learn-unit.is-open');
                  return open ? {id: open.id, title: open.querySelector('.lu-title').textContent} : null;
                }""")

            # 글자 크기 저장
            pg.click('[data-luf="18"]')
            pg.wait_for_timeout(150)
            res['font'] = pg.evaluate("""() => ({
              var: getComputedStyle(document.documentElement).getPropertyValue('--lu-fs').trim(),
              stored: localStorage.getItem('lu.font'),
              pressed: (document.querySelector('[data-luf="18"]')||{}).getAttribute ? document.querySelector('[data-luf="18"]').getAttribute('aria-pressed') : null
            })""")
            pg.reload(wait_until='load')
            pg.wait_for_timeout(1600)
            res['font']['afterReload'] = pg.evaluate("() => getComputedStyle(document.documentElement).getPropertyValue('--lu-fs').trim()")

            # 앵커 링크
            pg.goto(base + page_name + '#lu-middle-1', wait_until='load')
            pg.wait_for_timeout(1800)
            res['anchor'] = pg.evaluate("""() => {
              const open = document.querySelector('.learn-unit.is-open');
              return open ? open.id : null;
            }""")
            if shots:
                p = SHOTS / ('learn-anchor-%s.png' % tag)
                pg.screenshot(path=str(p))
                res['shots'].append(str(p))

            b.close()
    finally:
        srv.shutdown()
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--vp', default='')
    ap.add_argument('--page', default='')
    args = ap.parse_args()
    if args.vp:
        w, h = [int(x) for x in args.vp.split('x')]
        sizes = [(w, h)]
    elif args.all:
        sizes = [(390, 844), (320, 568), (1280, 800), (844, 390)]
    else:
        sizes = [(390, 844)]
    out = []
    for vw, vh in sizes:
        page = args.page or decide('', vw)
        tag = ('m' if vw < 800 else 'd') + str(vw)
        r = run(vw, vh, page, tag)
        print('==', r['viewport'], page, '· 오류', len(r['errors']), '· 도해', len(r['figs']), '· 넘침', len(r['overflow']))
        for e in r['errors'][:6]:
            print('   !', e)
        for o in r['overflow'][:8]:
            print('   넘침', o)
        print('   검색:', r.get('search'))
        print('   글자:', r.get('font'), '· 앵커:', r.get('anchor'))
        out.append(r)
    (OUT / 'audit_learn.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print('보고서:', OUT / 'audit_learn.json')


if __name__ == '__main__':
    main()
