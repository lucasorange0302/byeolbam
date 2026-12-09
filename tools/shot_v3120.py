#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""📱 PARALLAX v3.120 — 아이폰 16 Pro 홈 화면 앱(standalone) 상단 여백·상태바 확인용 스크린샷/계측

  · 390×844 뷰포트 · data-standalone="1" · --sat-top: 59px (아이폰 16 Pro 상태바 높이 모사)
  · 지도(#skymap) · 오늘 밤(#today) · 라이브(#live) 세 화면의
    첫 내용 y · main/section padding · body::before 그늘 높이 · 가로 넘침을 잽니다.

  LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu python3 tools/shot_v3120.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T

from playwright.sync_api import sync_playwright

SHOT = pathlib.Path('/workspace/screenshots/v3120')
SHOT.mkdir(parents=True, exist_ok=True)

UA_IPHONE = ('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 '
             '(KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1')

DISMISS = """() => {
  ['bwSplash','bwWelcome'].forEach(id => { const e = document.getElementById(id); if (e && e.parentNode) e.remove(); });
  document.querySelectorAll('.bww-back').forEach(e => e.remove());
  const ck = document.querySelector('.cookie-float, #cookieFloat'); if (ck) ck.style.display = 'none';
  document.documentElement.setAttribute('data-standalone', '1');
  document.documentElement.style.setProperty('--sat-top', '59px');
  // 첫 접속 지역 안내가 떠 있으면 닫습니다(인사 카드가 상단을 가리지 않게)
  document.querySelectorAll('.first-visit button').forEach(b => {
    if ((b.textContent || '').indexOf('계속') >= 0) b.click();
  });
  // 첫 접속 지역 안내는 흐름에서 빠집니다(실제 사용자는 이미 지역을 골라 본 상태)
  const fv = document.querySelector('.first-visit-wrap'); if (fv) fv.remove();
}"""

SCROLL_TOP = "() => { window.scrollTo(0, 0); document.documentElement.scrollTop = 0; document.body.scrollTop = 0; return window.scrollY; }"

MEASURE = """() => {
  const q = s => document.querySelector(s);
  const rect = e => { if (!e) return null; const r = e.getBoundingClientRect();
    return { top: +r.top.toFixed(1), h: +r.height.toFixed(1), left: +r.left.toFixed(1), w: +r.width.toFixed(1) }; };
  const cs = (e, p) => e ? getComputedStyle(e).getPropertyValue(p) : null;
  const view = document.querySelector('main > section[data-view].is-active');
  const before = getComputedStyle(document.body, '::before');
  const first = (() => {
    if (!view) return null;
    const it = document.createTreeWalker(view, NodeFilter.SHOW_ELEMENT);
    let n;
    while ((n = it.nextNode())) {
      const cs2 = getComputedStyle(n);
      if (cs2.display === 'none' || cs2.visibility === 'hidden') continue;
      const r = n.getBoundingClientRect();
      if (r.height > 0 && r.top >= 0) return { tag: n.tagName.toLowerCase(), cls: n.className || '',
        top: +r.top.toFixed(1), text: (n.textContent || '').trim().slice(0, 24) };
    }
    return null;
  })();
  return {
    view: view && view.id,
    sectionPadTop: cs(view, 'padding-top'),
    heroPadTop: cs(q('#today .section-hero'), 'padding-top'),
    first: first,
    scrim: { content: before.content, height: before.height, bg: before.backgroundImage.slice(0, 90), z: before.zIndex },
    live: { stage: rect(q('#liveStage')), chip: rect(q('#liveAzChip')), guide: rect(q('#liveGuideBar')) },
    scrollH: document.documentElement.scrollHeight,
    scrollY: window.scrollY,
    overflowX: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    bodyBg: getComputedStyle(document.body).backgroundImage.slice(0, 80),
  };
}"""


def main():
    _srv, base = T.local_server()
    print('local', base)
    out = {}
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        for w, h in ((390, 844), (360, 780)):
            for view in ('skymap', 'today', 'live'):
                ctx = br.new_context(viewport={'width': w, 'height': h}, is_mobile=True, has_touch=True,
                                     device_scale_factor=3, locale='ko-KR', timezone_id='Asia/Seoul',
                                     user_agent=UA_IPHONE, service_workers='block')
                pg = ctx.new_page()
                errs = []
                pg.on('pageerror', lambda e: errs.append(str(e)[:160]))
                pg.on('console', lambda m: errs.append(m.text[:160]) if m.type == 'error' else None)
                cdp = ctx.new_cdp_session(pg)
                cdp.send('Emulation.setEmulatedMedia', {'features': [
                    {'name': 'display-mode', 'value': 'standalone'}]})
                pg.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');"
                                   "localStorage.removeItem('bw.aim.hint.v1');}catch(e){}")
                pg.goto(base + '/mobile.html#' + view, wait_until='load')
                pg.wait_for_timeout(2600)
                pg.evaluate(DISMISS)
                pg.wait_for_timeout(300)
                pg.evaluate(SCROLL_TOP)
                pg.wait_for_timeout(500)
                m = pg.evaluate(MEASURE)
                m['errors'] = errs[:3]
                out['%dx%d_%s' % (w, h, view)] = m
                print(w, h, view, m['sectionPadTop'], m['first'], m['scrim']['height'], 'scroll', m['scrollY'], 'ovf', m['overflowX'])
                pg.screenshot(path=str(SHOT / ('%d-%s-top.png' % (w, view))), clip={'x': 0, 'y': 0,
                                                                                    'width': w, 'height': h})
                if view == 'live':
                    pg.screenshot(path=str(SHOT / ('%d-live-top-zoom.png' % w)),
                                  clip={'x': 0, 'y': 0, 'width': w, 'height': 220})
                ctx.close()
        br.close()
    import json
    (SHOT / 'measure.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print('saved', SHOT)


if __name__ == '__main__':
    main()
