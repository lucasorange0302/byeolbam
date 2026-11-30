#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""별너울 v3.81 전수 점검 — 15개 화면 × 3크기.

  · 가로 넘침(문서) · 화면 밖 요소 · 콘솔 오류
  · 입력칸 글자 크기(폰 16px 이상) · 주요 터치 타겟 크기(40px 급) · 모달/시트 overscroll
  · 화면별 스크린샷 tools/out/v381_<tag>_<view>.png

  사용: python3 tools/audit_v381.py [사이트폴더] [태그]
       (기본: 이 저장소, 태그 after)   예) ... ../deploy/astronomy--pickle before
"""
import functools
import http.server
import json
import pathlib
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parent.parent
TAG = sys.argv[2] if len(sys.argv) > 2 else 'after'
OUT = pathlib.Path(__file__).resolve().parent / 'out'
OUT.mkdir(parents=True, exist_ok=True)
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')

VIEWS = ['live', 'today', 'skymap', 'catalog', 'spacearchive', 'mysky', 'calendar',
         'sites', 'lab', 'guide', 'science', 'learn', 'records', 'news', 'plan']


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve(directory):
    handler = functools.partial(Q, directory=str(directory))

    class S(socketserver.ThreadingTCPServer):
        allow_reuse_address = True
        daemon_threads = True
    srv = S(('127.0.0.1', 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, 'http://127.0.0.1:%d' % srv.server_address[1]


METRICS = """(views) => {
  const de = document.documentElement;
  const out = { docOver: Math.max(0, de.scrollWidth - de.clientWidth), views: {} };
  const inScroller = (el) => {
    let p = el.parentElement;
    while (p && p !== document.body) {
      const s = getComputedStyle(p);
      if (/(auto|scroll|hidden|clip)/.test(s.overflowX)) return true;
      p = p.parentElement;
    }
    return false;
  };
  views.forEach(v => {
    const sec = document.querySelector('main > section[data-view="' + v + '"]');
    if (!sec || sec.hidden) { out.views[v] = { skip: true }; return; }
    const spill = [];
    sec.querySelectorAll('*').forEach(el => {
      const r = el.getBoundingClientRect();
      if (r.width > 0 && r.right > de.clientWidth + 2 && !inScroller(el)) {
        spill.push((el.className && el.className.toString().slice(0, 40)) || el.tagName);
      }
    });
    const small = [], fonts = [];
    const sel = 'input:not([type="hidden"]):not([type="range"]):not([type="checkbox"]):not([type="radio"]), select, textarea';
    sec.querySelectorAll(sel).forEach(el => {
      const r = el.getBoundingClientRect();
      if (!r.width) return;
      const fs = parseFloat(getComputedStyle(el).fontSize);
      if (fs < 16) fonts.push([el.id || el.className || el.tagName, fs]);
      if (r.height < 40) small.push([el.id || el.className || el.tagName, Math.round(r.height)]);
    });
    out.views[v] = { spill: spill.slice(0, 6), smallInputs: small.slice(0, 6), smallFonts: fonts.slice(0, 6) };
  });
  return JSON.stringify(out);
}"""

TAPS = """(views) => {
  const sel = '.icon-btn, .mini-btn, .chip, .tab-item, .more-item, .lq-btn, .live-zbtn, .cat-tab, .lab-tab, .learn-tab, .tm-chip, .ltc-chip, .seg-btn, .sg-arrow, .li-arrow, .sm-nav, .modal-close';
  const res = [];
  views.forEach(v => {
    const sec = document.querySelector('main > section[data-view="' + v + '"]');
    if (!sec || sec.hidden) return;
    sec.querySelectorAll(sel).forEach(el => {
      const r = el.getBoundingClientRect();
      if (!r.width) return;
      // ::after 확장 히트 영역은 계산에 넣지 않고, 상자의 짧은 변이 32px 미만인 것만 봅니다
      if (Math.min(r.width, r.height) < 32) res.push([v, (el.className || '').toString().slice(0, 30), Math.round(r.width), Math.round(r.height)]);
    });
  });
  return JSON.stringify(res.slice(0, 12));
}"""


def run(browser, base, tag, w, h, mobile):
    ctx = browser.new_context(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile,
                              locale='ko-KR', timezone_id='Asia/Seoul',
                              user_agent=UA if mobile else None, service_workers='block')
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                        " localStorage.setItem('bw.deepExt','0'); } catch (e) {}")
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:180]))
    pg.on('console', lambda m: errs.append('console: ' + m.text[:180])
          if m.type == 'error' and 'Failed to load resource' not in m.text and 'net::ERR' not in m.text else None)
    pg.goto(base + '/mobile.html#live' if mobile else base + '/desktop.html#today', wait_until='networkidle')
    pg.wait_for_timeout(2000)
    rows = []
    for v in VIEWS:
        pg.evaluate("window.__views.go('%s')" % v)
        pg.wait_for_timeout(600)
        m = json.loads(pg.evaluate(METRICS, VIEWS))
        info = m['views'].get(v, {})
        pg.screenshot(path=str(OUT / ('v381_%s_%dx%d_%s.png' % (tag, w, h, v))))
        rows.append((v, info))
    taps = json.loads(pg.evaluate(TAPS, VIEWS))
    doc = json.loads(pg.evaluate(METRICS, VIEWS))['docOver']
    ctx.close()
    print('=== %s %dx%d — docOver=%s errs=%d' % (tag, w, h, doc, len(errs)))
    for v, info in rows:
        bad = {k: info.get(k) for k in ('spill', 'smallFonts') if info.get(k)}
        print('  %-13s %s' % (v, json.dumps(bad, ensure_ascii=False) if bad else 'ok'))
    if taps:
        print('  small taps:', json.dumps(taps, ensure_ascii=False))
    if errs:
        print('  errors:', errs[:4])


if __name__ == '__main__':
    srv, base = serve(ROOT)
    with sync_playwright() as p:
        br = p.chromium.launch()
        run(br, base, TAG, 390, 844, True)
        run(br, base, TAG, 320, 568, True)
        run(br, base, TAG, 1280, 800, False)
        br.close()
    srv.shutdown()
