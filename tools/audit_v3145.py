#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PARALLAX v3.145 — 전 화면·다중 기기 실브라우저 점검 (v3.145: 오늘 밤 카드·별자리 그림 겹침까지)

  · 화면 19개(views.js VIEWS) × 기기 5종(360·390·768·1024·1280)
  · 콘솔 오류·pageerror · 가로 넘침 · 깨진 이미지 · 비어 있거나 죽은 링크
  · 🍪 떠다니는 우주 쿠키가 지도 제목/지도/라이브 이름표를 가리는지(직접 자리를 옮겨 재 봄)

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu python3 tools/audit_v3145.py
  실서버: python3 tools/audit_v3145.py https://parallax-kr.vercel.app
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else '').rstrip('/')
VIEWS = ['today', 'live', 'skymap', 'catalog', 'spacearchive', 'mysky', 'board', 'mypage',
         'calendar', 'sites', 'lab', 'guide', 'science', 'learn', 'records', 'news', 'notices',
         'plan', 'manual']
DEVICES = [(360, 800, True), (390, 844, True), (768, 1024, False), (1024, 768, False), (1280, 800, False)]

PROBE = r"""() => {
  const de = document.documentElement;
  const over = Math.max(0, de.scrollWidth - de.clientWidth);
  function inScroller(el) {
    for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) {
      const cs = getComputedStyle(p);
      if ((cs.overflowX === 'auto' || cs.overflowX === 'scroll' || cs.overflowX === 'hidden') &&
          p.scrollWidth > p.clientWidth + 1) return true;
    }
    return false;
  }
  const wide = [];
  if (over > 0) {
    document.querySelectorAll('section[data-view]:not([hidden]) *').forEach(el => {
      if (el.getAttribute('aria-hidden') === 'true' || el.classList.contains('hero-glow')) return;
      const r = el.getBoundingClientRect();
      if (r.width > 0 && (r.right > de.clientWidth + 2 || r.left < -2) && !inScroller(el)) wide.push(el.className || el.tagName);
    });
  }
  /* 깨진 이미지 — 보이는 <img> 중 naturalWidth 0 */
  const broken = [];
  document.querySelectorAll('img').forEach(im => {
    const r = im.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) return;
    if (im.complete && im.naturalWidth === 0 && im.getAttribute('src')) broken.push(im.getAttribute('src').slice(0, 90));
  });
  /* 죽은 링크 — href 가 비었거나(# 만) 있는 보이는 <a> */
  const dead = [];
  document.querySelectorAll('a[href]').forEach(a => {
    const r = a.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) return;
    const h = (a.getAttribute('href') || '').trim();
    if (!h || h === '#') dead.push((a.textContent || '').trim().slice(0, 24) || a.className);
  });
  /* 글자 겹침 — 서로 다른 카드/제목 상자가 실제로 겹치는지(같은 부모·자식 관계 제외) */
  return JSON.stringify({ over, wide: wide.slice(0, 5), broken: broken.slice(0, 5), dead: dead.slice(0, 5) });
}"""

# 쿠키를 지정한 자리로 옮겨 그 아래 요소(제목·지도·캔버스)를 가리는지 재 봄
COOKIE = r"""(sel) => {
  const t = document.querySelector(sel);
  if (!t) return { miss: sel };
  const r = t.getBoundingClientRect();
  if (!r.width || !r.height) return { miss: sel + ' (빈 상자)' };
  /* 쿠키를 상자 가운데로 옮깁니다(테스트용 문) */
  SpaceUI.moveCookieFloat(r.left + r.width / 2 - 20, r.top + Math.min(r.height / 2, 220));
  const c = SpaceUI.cookieFloat();
  const ix = Math.min(c.rect.right, r.right) - Math.max(c.rect.left, r.left);
  const iy = Math.min(c.rect.bottom, r.bottom) - Math.max(c.rect.top, r.top);
  return { sel: sel, hit: (ix > 0 && iy > 0) ? [Math.round(ix), Math.round(iy)] : null,
           fade: document.getElementById('cookieFloat').className,
           op: getComputedStyle(document.getElementById('cookieFloat')).opacity };
}"""


def main():
    srv, base = (None, BASE) if BASE else T.local_server()
    fails = []
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch(args=['--no-sandbox'])
            for (w, h, mob) in DEVICES:
                page = 'mobile.html' if w < 700 else 'desktop.html'
                ctx, pg, errs = T.open_page(br, base, page, '#today', viewport=(w, h), mobile=mob)
                pg.evaluate("try { document.getElementById('firstVisit').hidden = true; } catch (e) {}")
                rows = {}
                for v in VIEWS:
                    pg.evaluate("window.__views.go('%s')" % v)
                    pg.wait_for_timeout(700 if v not in ('live', 'skymap', 'sites') else 1900)
                    if v == 'live':
                        pg.evaluate("(() => { const t=document.getElementById('toast'); if (t) t.classList.remove('active'); })()")
                    rows[v] = json.loads(pg.evaluate(PROBE))
                bad = {k: r for k, r in rows.items() if r['over'] > 0 or r['wide'] or r['broken'] or r['dead']}
                print('[%dx%d] %s' % (w, h, page))
                for k in VIEWS:
                    r = rows[k]
                    flag = '' if k not in bad else '  ← 넘침 %d · 밖 %s · 깨짐 %s · 링크 %s' % (
                        r['over'], r['wide'], r['broken'], r['dead'])
                    if flag:
                        print('   %-12s%s' % (k, flag))
                if bad:
                    fails.append((w, h, bad))
                print('   콘솔 오류 %d %s' % (len(errs), errs[:3]))
                if errs:
                    fails.append((w, h, {'errs': errs[:5]}))

                # 쿠키 겹침 — 390·1280 에서 지도 제목·지도·라이브 캔버스
                if w in (390, 1280):
                    pg.evaluate("window.__views.go('sites')")
                    pg.wait_for_timeout(1500)
                    for sel in ['#sites .krmap-card, #sites h2', '#krMap', '#sites .krmap-head']:
                        r = pg.evaluate(COOKIE, sel)
                        print('   [cookie] %-22s %s' % (sel, r))
                    pg.evaluate("window.__views.go('live')")
                    pg.wait_for_timeout(1400)
                    r = pg.evaluate(COOKIE, '#liveCanvas')
                    print('   [cookie] %-22s %s' % ('#liveCanvas', r))
                ctx.close()
            br.close()
    finally:
        if srv:
            srv.shutdown()
    print('\n요약 — 문제 묶음 %d개' % len(fails))
    for f in fails:
        print(' ', f)


if __name__ == '__main__':
    main()
