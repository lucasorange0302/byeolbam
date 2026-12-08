#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""📱 PARALLAX v3.111 — 태블릿·다중 기기 UI 전수 점검 탐침

  LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \
    python3 tools/probe_tablet.py [base]

· 실제 아이패드가 받는 판(index.html → 자동 라우터)을 먼저 확인하고,
  각 뷰포트에서 화면을 돌며 가로 넘침·겹침·잘림·세로 쪼개짐을 잰다.
· 스크린샷 screenshots/tablet_probe/<vp>-<view>.png
"""
import functools
import http.server
import json
import pathlib
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE_ARG = sys.argv[1] if len(sys.argv) > 1 else None
OUT = pathlib.Path('/workspace/screenshots/tablet_probe')
OUT.mkdir(parents=True, exist_ok=True)
UA_IPAD = ('Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
           '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
UA_IPHONE = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
             '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')

VPS = [
    ('tab-768x1024', 768, 1024, True, UA_IPAD),
    ('tab-820x1180', 820, 1180, True, UA_IPAD),
    ('tab-1024x768', 1024, 768, True, UA_IPAD),
    ('tab-1180x820', 1180, 820, True, UA_IPAD),
    ('ph-360x800', 360, 800, True, UA_IPHONE),
    ('ph-390x844', 390, 844, True, UA_IPHONE),
    ('desk-1280x800', 1280, 800, False, None),
    ('desk-1440x900', 1440, 900, False, None),
]
VIEWS = ['live', 'today', 'skymap', 'catalog', 'manual', 'board', 'mysky', 'learn', 'records']

METRICS = r"""() => {
  const d = document.documentElement;
  const W = window.innerWidth;
  const out = {overflow: Math.max(0, d.scrollWidth - W), vw: W, offenders: []};
  const vis = el => {
    const s = getComputedStyle(el);
    if (s.display === 'none' || s.visibility === 'hidden' || +s.opacity === 0) return false;
    const r = el.getBoundingClientRect();
    return r.width > 1 && r.height > 1;
  };
  document.querySelectorAll('body *').forEach(el => {
    if (!vis(el)) return;
    const r = el.getBoundingClientRect();
    if (r.right > W + 1.5 && r.left < W) {
      let p = el.parentElement, scroller = false;
      while (p && p !== document.body) {
        const ps = getComputedStyle(p);
        if (/(auto|scroll|hidden)/.test(ps.overflowX)) { scroller = true; break; }
        p = p.parentElement;
      }
      if (!scroller && out.offenders.length < 8)
        out.offenders.push((el.tagName + '.' + String(el.className || '')).slice(0, 60) + '@' + Math.round(r.right));
    }
  });
  // 세로로 쪼개진 글자 — 한두 글자 폭으로 좁아진 낱말
  out.squeezed = [];
  document.querySelectorAll('body *').forEach(el => {
    if (!vis(el)) return;
    const t = (el.innerText || '').trim();
    if (!t || t.length > 30 || /[\n]/.test(t)) return;
    if (el.children.length > 0) return;
    const r = el.getBoundingClientRect();
    const fs = parseFloat(getComputedStyle(el).fontSize) || 14;
    const lh = parseFloat(getComputedStyle(el).lineHeight) || fs * 1.4;
    if (r.width < fs * 1.6 && r.height > lh * 1.7)
      out.squeezed.push((t + '|' + Math.round(r.width) + 'x' + Math.round(r.height)).slice(0, 60));
  });
  out.squeezed = [...new Set(out.squeezed)].slice(0, 8);
  // 고정 요소(탭바·플로팅)가 실제로 무엇을 덮는지 — 화면 안에 있는 중요 요소 기준
  const fixed = [...document.querySelectorAll('body *')].filter(el => {
    const s = getComputedStyle(el);
    if (s.position !== 'fixed' || !vis(el)) return false;
    const r = el.getBoundingClientRect();
    return r.width > 24 && r.height > 18 && r.bottom > 0 && r.top < window.innerHeight;
  }).map(el => {
    const r = el.getBoundingClientRect();
    return {id: (el.id || String(el.className || el.tagName)).slice(0, 40), x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height)};
  });
  out.fixed = fixed.slice(0, 8);
  out.textLen = (document.querySelector('main') || document.body).innerText.trim().length;
  out.screen = document.body.dataset.screen || null;
  out.layout = document.documentElement.dataset.layout || null;
  return out;
}"""

BOTTOM = r"""() => {
  const sec = document.querySelector('main > section:not([hidden])');
  const bar = [...document.querySelectorAll('#tabBar')].find(e => {
    const s = getComputedStyle(e); return s.display !== 'none' && s.position === 'fixed';
  });
  const res = {bar: null, lastGap: null, padBottom: null};
  if (!sec) return res;
  if (bar) { const br = bar.getBoundingClientRect(); res.bar = {top: Math.round(br.top), h: Math.round(br.height)}; }
  window.scrollTo(0, document.documentElement.scrollHeight);
  return new Promise(r => setTimeout(() => {
    const kids = [...sec.querySelectorAll('button, a, .card, .obj-card, .m-card, p, li')].filter(el => {
      const s = getComputedStyle(el); const b = el.getBoundingClientRect();
      return s.display !== 'none' && s.visibility !== 'hidden' && b.height > 2 && b.width > 2;
    });
    if (kids.length) {
      const last = kids[kids.length - 1].getBoundingClientRect();
      res.lastGap = Math.round(window.innerHeight - last.bottom);
    }
    res.padBottom = Math.round(parseFloat(getComputedStyle(sec).paddingBottom) || 0);
    res.docH = document.documentElement.scrollHeight;
    r(res);
  }, 500));
}"""


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def local_server():
    handler = functools.partial(Q, directory=str(ROOT))

    class S(socketserver.ThreadingTCPServer):
        allow_reuse_address = True
        daemon_threads = True
    srv = S(('127.0.0.1', 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, 'http://127.0.0.1:%d' % srv.server_address[1]


def main():
    srv = None
    base = BASE_ARG
    if not base:
        srv, base = local_server()
    print('BASE', base)
    results = []
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])
        for vname, w, h, mobile, ua in VPS:
            ctx = br.new_context(viewport={'width': w, 'height': h}, is_mobile=mobile,
                                 has_touch=mobile, locale='ko-KR', timezone_id='Asia/Seoul',
                                 user_agent=ua, geolocation={'latitude': 37.5665, 'longitude': 126.9780},
                                 permissions=['geolocation'], service_workers='block',
                                 device_scale_factor=1)
            ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                                " localStorage.setItem('bw.deepExt','0'); } catch (e) {}")
            pg = ctx.new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:200]))
            pg.on('console', lambda m: errs.append('console: ' + m.text[:200])
                  if m.type == 'error' and 'Failed to load resource' not in m.text
                  and 'net::ERR' not in m.text else None)
            pg.goto(base + '/index.html#live', wait_until='domcontentloaded')
            pg.wait_for_timeout(1500)
            routed = pg.evaluate("() => ({url: location.pathname, layout: document.documentElement.dataset.layout || null})")
            page = 'mobile' if routed['url'].endswith('mobile.html') else 'desktop' if routed['url'].endswith('desktop.html') else 'index'
            print('\n=== %s  route → %s' % (vname, page))
            pg.goto(base + '/' + page + '.html#live', wait_until='load')
            pg.wait_for_timeout(2600)
            pg.evaluate("""() => {
              const w = document.getElementById('bwWelcome');
              if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; w.remove(); }
              document.querySelectorAll('.bww-back').forEach(e => e.remove());
              const fv = document.getElementById('firstVisit'); if (fv) fv.hidden = true;
              const fw = document.querySelector('.first-visit-wrap'); if (fw) fw.style.display = 'none';
              const sp = document.getElementById('bwSplash'); if (sp && sp.parentNode) sp.remove();
            }""")
            pg.wait_for_timeout(600)
            for v in VIEWS:
                pg.evaluate("(h) => { location.hash = h; }", v)
                pg.wait_for_timeout(1000)
                m = pg.evaluate(METRICS)
                shot = OUT / ('%s-%s.png' % (vname, v))
                pg.screenshot(path=str(shot))
                b = pg.evaluate(BOTTOM)
                pg.evaluate("() => window.scrollTo(0,0)")
                pg.wait_for_timeout(200)
                shotb = OUT / ('%s-%s-bottom.png' % (vname, v))
                pg.screenshot(path=str(shotb))
                row = {'vp': vname, 'view': v, **m, 'bottom': b, 'shot': str(shot)}
                results.append(row)
                print('%-11s %-8s ovf=%-4d sqz=%d gapBottom=%s fixed=%s text=%d  %s' % (
                    vname, v, m['overflow'], len(m['squeezed']), b.get('lastGap'),
                    [(f['id'][:16], f['x'], f['y'], f['w'], f['h']) for f in m['fixed']],
                    m['textLen'],
                    json.dumps([m['offenders'][:2], m['squeezed'][:3]], ensure_ascii=False)[:240]))
            # ☰ 더보기 메뉴
            if W := 0:
                pass
            try:
                if page == 'mobile':
                    pg.click('#tabMore')
                else:
                    pg.click('header .more-btn, header [aria-label*="더보기"], #btnMore')
                pg.wait_for_timeout(700)
                pg.screenshot(path=str(OUT / ('%s-moremenu.png' % vname)))
                mm = pg.evaluate("""() => { const m = document.getElementById('moreMenu'); if (!m) return null;
                   const r = m.getBoundingClientRect();
                   return {hidden: m.hidden, top: Math.round(r.top), bottom: Math.round(r.bottom), h: Math.round(r.height),
                           vh: window.innerHeight, items: m.querySelectorAll('a,button').length,
                           overflowY: getComputedStyle(m).overflowY}; }""")
                print('   moremenu', mm)
            except Exception as e:
                print('   moremenu fail', e)
            if errs:
                print('   console/page errors:', errs[:4])
            ctx.close()
        br.close()
    if srv:
        srv.shutdown()
    (OUT / 'probe.json').write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding='utf-8')
    print('\nwrote', OUT / 'probe.json')


if __name__ == '__main__':
    main()
