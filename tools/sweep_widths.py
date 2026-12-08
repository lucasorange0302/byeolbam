#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""폭 스윕 — mobile.html 을 여러 폭에서 열어 화면별 넘침·쪼개짐을 잰다.
  LD_LIBRARY_PATH=... python3 tools/sweep_widths.py [base] [w1,w2,...]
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
BASE_ARG = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].replace(',', '').isdigit() else None
WS = [int(x) for x in (sys.argv[2] if BASE_ARG else sys.argv[1] if len(sys.argv) > 1 else '').split(',') if x] or \
     [640, 700, 768, 800, 820, 900, 980, 1000, 1024, 1100, 1180, 1200, 1280]
VIEWS = ['live', 'today', 'skymap', 'catalog', 'manual', 'board', 'mysky', 'learn', 'records', 'sites', 'calendar', 'spacearchive']
UA_IPAD = ('Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
           '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')

M = r"""() => {
  const d = document.documentElement, W = innerWidth, out = {ovf: Math.max(0, d.scrollWidth - W), sqz: [], off: []};
  const vis = el => { const s = getComputedStyle(el); if (s.display==='none'||s.visibility==='hidden'||+s.opacity===0) return false;
    const r = el.getBoundingClientRect(); return r.width>1&&r.height>1; };
  document.querySelectorAll('body *').forEach(el => {
    if (!vis(el)) return;
    const r = el.getBoundingClientRect();
    if (r.right > W + 1.5 && r.left < W) {
      let p = el.parentElement, sc = false;
      while (p && p !== document.body) { const ps = getComputedStyle(p); if (/(auto|scroll|hidden)/.test(ps.overflowX)) { sc = true; break; } p = p.parentElement; }
      if (!sc && out.off.length < 5) out.off.push((el.tagName + '.' + String(el.className||'')).slice(0,50) + '@' + Math.round(r.right));
    }
    if (el.children.length === 0) {
      const t = (el.textContent || '').trim();
      if (!t || t.length > 24) return;
      const s = getComputedStyle(el);
      const fs = parseFloat(s.fontSize) || 14, lh = parseFloat(s.lineHeight) || fs * 1.4;
      if (r.width < fs * 1.7 && r.height > lh * 1.8 && t.length >= 2)
        out.sqz.push((t.slice(0,14) + '|' + Math.round(r.width) + 'x' + Math.round(r.height)));
    }
  });
  out.sqz = [...new Set(out.sqz)].slice(0, 5);
  return out;
}"""


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def main():
    base = BASE_ARG
    srv = None
    if not base:
        class S(socketserver.ThreadingTCPServer):
            allow_reuse_address = True
            daemon_threads = True
        srv = S(('127.0.0.1', 0), functools.partial(Q, directory=str(ROOT)))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = 'http://127.0.0.1:%d' % srv.server_address[1]
    print('BASE', base, 'widths', WS)
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])
        for w in WS:
            ctx = br.new_context(viewport={'width': w, 'height': 900}, is_mobile=True, has_touch=True,
                                 locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA_IPAD,
                                 service_workers='block')
            ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
            pg = ctx.new_page()
            pg.goto(base + '/mobile.html#live', wait_until='load')
            pg.wait_for_timeout(2200)
            pg.evaluate("""() => { const w=document.getElementById('bwWelcome'); if(w) w.remove();
              document.querySelectorAll('.bww-back').forEach(e=>e.remove());
              const sp=document.getElementById('bwSplash'); if(sp) sp.remove(); }""")
            line = []
            for v in VIEWS:
                pg.evaluate("(h)=>location.hash=h", v)
                pg.wait_for_timeout(650)
                m = pg.evaluate(M)
                bad = m['ovf'] > 1 or m['sqz']
                line.append('%s%s' % (v, '' if not bad else '!' + str(m['ovf']) + ('/' + ','.join(m['sqz'][:2]) if m['sqz'] else '')))
                if m['off']:
                    line.append('   OFF ' + v + ' ' + str(m['off'][:3]))
            print('%5d  %s' % (w, '  '.join(line)))
            if w in (768, 1024):
                pg.evaluate("(h)=>location.hash=h", 'catalog')
                pg.wait_for_timeout(500)
                pg.screenshot(path='/workspace/screenshots/tablet_probe/w%d-catalog.png' % w)
            ctx.close()
        br.close()
    if srv:
        srv.shutdown()


if __name__ == '__main__':
    main()
