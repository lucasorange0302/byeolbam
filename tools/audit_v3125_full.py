#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🔧 PARALLAX v3.125 — 2026-12-10 오후 5시 전체 점검용 전 화면·다중 기기 감사

  LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \
  python3 tools/audit_v3125_full.py https://parallax-kr.vercel.app

  보는 것 (화면마다)
    · 콘솔 오류·페이지 예외, 문서 가로 넘침, 깨진 이미지, NaN/undefined/Infinity
    · 글자가 잘린 요소(scrollWidth > clientWidth), 0×0 으로 보이는 버튼
    · 겹친 글자 상자(같은 부모 안, 둘 다 보이는 요소)
    · 스크린샷 screenshots/v3125-audit/
"""
import json
import os
import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else 'https://parallax-kr.vercel.app').rstrip('/')
OUT = '/workspace/screenshots/v3125-audit'
os.makedirs(OUT, exist_ok=True)
RES = []


def ok(name, good, detail=''):
    RES.append({'name': name, 'ok': bool(good), 'detail': detail})
    print(('PASS ' if good else 'FAIL ') + name + ' :: ' + json.dumps(detail, ensure_ascii=False)[:500])


METRICS = r"""() => {
  const out = {};
  const de = document.documentElement;
  out.ov = de.scrollWidth - de.clientWidth;
  out.sw = de.scrollWidth; out.cw = de.clientWidth;
  const vis = el => {
    const r = el.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) return null;
    const st = getComputedStyle(el);
    if (st.visibility === 'hidden' || st.display === 'none' || +st.opacity === 0) return null;
    if (el.closest('[hidden]')) return null;
    return r;
  };
  // 깨진 이미지
  out.badImg = [];
  document.querySelectorAll('img').forEach(im => {
    const r = vis(im); if (!r) return;
    if (im.src && im.complete && im.naturalWidth === 0) out.badImg.push((im.alt || im.src).slice(0, 80));
  });
  // 잘린 글자
  out.clip = [];
  document.querySelectorAll('h1,h2,h3,h4,p,span,div,li,button,a,td,th,label,strong,em,small').forEach(el => {
    if (!vis(el)) return;
    if (el.children.length) return;  // 글자만 든 요소
    const t = (el.textContent || '').trim(); if (!t) return;
    if (el.scrollWidth > el.clientWidth + 2 || el.scrollHeight > el.clientHeight + 3) {
      const st = getComputedStyle(el);
      if (st.overflow === 'visible' && st.textOverflow !== 'ellipsis') return;
      out.clip.push(t.slice(0, 40) + ' [' + el.tagName.toLowerCase() + ' ' +
        el.scrollWidth + '>' + el.clientWidth + ' / ' + el.scrollHeight + '>' + el.clientHeight + ']');
    }
  });
  // 0 크기 버튼
  out.zeroBtn = [];
  document.querySelectorAll('button,a,input,select,textarea').forEach(el => {
    if (el.closest('[hidden]')) return;
    const st = getComputedStyle(el);
    if (st.display === 'none' || st.visibility === 'hidden') return;
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) return;
    if ((r.width < 8 || r.height < 8) && (el.textContent || el.getAttribute('aria-label') || '').trim())
      out.zeroBtn.push(((el.textContent || el.getAttribute('aria-label') || '').trim().slice(0, 24)) +
        ' ' + Math.round(r.width) + 'x' + Math.round(r.height));
  });
  // 겹친 글자 상자 — 같은 부모의 형제 중 둘 다 글자를 가진 요소
  out.overlap = [];
  const sels = 'h1,h2,h3,h4,p,span,strong,em,small,button,a,label';
  document.querySelectorAll('*').forEach(par => {
    if (par.closest('canvas,svg,noscript')) return;
    const kids = [...par.children].filter(el => el.matches(sels) && vis(el));
    if (kids.length < 2) return;
    for (let i = 0; i < kids.length; i++) for (let j = i + 1; j < kids.length; j++) {
      const a = kids[i], b = kids[j];
      const ra = a.getBoundingClientRect(), rb = b.getBoundingClientRect();
      const ix = Math.min(ra.right, rb.right) - Math.max(ra.left, rb.left);
      const iy = Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top);
      if (ix > 3 && iy > 3 && !a.contains(b) && !b.contains(a)) {
        if (out.overlap.length < 8) out.overlap.push(
          (a.textContent || '').trim().slice(0, 22) + ' ⨯ ' + (b.textContent || '').trim().slice(0, 22) +
          ' (' + Math.round(ix) + '×' + Math.round(iy) + ')');
      }
    }
  });
  // 이상한 글자
  const txt = (document.body.innerText || '');
  out.nan = (txt.match(/NaN|undefined|Infinity|\bnull\b/g) || []).slice(0, 6);
  out.ver = (document.querySelector('#appVer') || {}).textContent || '';
  return out;
}"""

VIEWS = ['today', 'live', 'skymap', 'catalog', 'lab', 'guide', 'sites', 'plan',
         'mysky', 'board', 'calendar', 'science', 'learn', 'records', 'news', 'notices', 'manual', 'mypage']

DISMISS = """() => {
  ['bwSplash','bwWelcome'].forEach(id => { const e = document.getElementById(id); if (e && e.parentNode) e.remove(); });
  document.querySelectorAll('.first-visit button').forEach(b => { if ((b.textContent||'').indexOf('계속') >= 0) b.click(); });
  const ck = document.querySelector('.cookie-float, #cookieFloat'); if (ck) ck.style.display = 'none';
  document.querySelectorAll('.toast').forEach(e => e.remove());
}"""

VIEWPORTS = [
    (360, 800, 'mobile.html', True, 'p360'),
    (390, 844, 'mobile.html', True, 'p390'),
    (768, 1024, 'mobile.html', True, 't768'),
    (1024, 768, 'desktop.html', False, 't1024'),
    (1280, 800, 'desktop.html', False, 'd1280'),
]


def run():
    want = [x for x in (sys.argv[2] if len(sys.argv) > 2 else '').split(',') if x]
    # v3.132 — 빈 문자열이 목록에 들어가 태그를 주지 않으면 0검사로 끝나던 것을 고쳤습니다.
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox', '--force-device-scale-factor=1'])
        for w, h, path, mobile, tag in VIEWPORTS:
            if want and tag not in want:
                continue
            ctx, pg, errs = T.open_page(br, BASE, path, '#today', viewport=(w, h), mobile=mobile)
            for view in VIEWS:
                errs.clear()
                pg.evaluate("v => { location.hash = '#' + v; }", view)
                pg.wait_for_timeout(1500)
                pg.evaluate(DISMISS)
                m = pg.evaluate(METRICS)
                bad = (errs or m['ov'] > 0 or m['badImg'] or m['clip'] or m['zeroBtn'] or m['nan'])
                ok('[%s] %s 검사' % (tag, view), not bad,
                   {'errs': errs[:2], 'ov': m['ov'], 'img': m['badImg'][:3], 'clip': m['clip'][:5],
                    'zero': m['zeroBtn'][:4], 'nan': m['nan'], 'ovl': m['overlap'][:4]})
                if view in ('today', 'catalog') or w in (390, 1280):
                    pg.screenshot(path=os.path.join(OUT, '%s-%s.png' % (tag, view)), full_page=False)
            ctx.close()
        br.close()


run()
print('\n==== %d 검사 중 실패 %d ====' % (len(RES), sum(1 for r in RES if not r['ok'])))
