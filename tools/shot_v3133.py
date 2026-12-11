#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🎨 v3.133 확인용 스크린샷 — 라이브뷰(낮) · 전천 지도(낮) · 밤 대조

  LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \
      python3 tools/shot_v3133.py [tag]
  tag 를 주면 파일 이름에 붙습니다(예: before / after).
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

TAG = (sys.argv[1] if len(sys.argv) > 1 else 'shot')
SHOT = pathlib.Path('/workspace/screenshots/v3133')
SHOT.mkdir(parents=True, exist_ok=True)

DISMISS = """() => {
  ['bwSplash','bwWelcome'].forEach(id => { const e = document.getElementById(id); if (e && e.parentNode) e.remove(); });
  document.querySelectorAll('.bww-back').forEach(e => e.remove());
  const ck = document.querySelector('.cookie-float, #cookieFloat'); if (ck) ck.style.display = 'none';
  document.querySelectorAll('.first-visit button').forEach(b => { if ((b.textContent||'').indexOf('계속') >= 0) b.click(); });
  const fv = document.querySelector('.first-visit-wrap'); if (fv) fv.remove();
  document.querySelectorAll('.toast').forEach(e => e.remove());
}"""

# 하늘 휘도·색 통계 — 라이브 캔버스
LIVE_STATS = """() => {
  const cv = document.getElementById('liveCanvas'), L = OneulBam.live, dpr = L.dpr || 1;
  const g = cv.getContext('2d');
  const lum = (r, gr, b) => 0.299 * r + 0.587 * gr + 0.114 * b;
  function avg(x0, y0, w, h) {
    const d = g.getImageData(Math.round(x0*dpr), Math.round(y0*dpr), Math.round(w*dpr), Math.round(h*dpr)).data;
    let s = [0, 0, 0], n = 0;
    for (let i = 0; i < d.length; i += 4) { s[0] += d[i]; s[1] += d[i+1]; s[2] += d[i+2]; n++; }
    return [Math.round(s[0]/n), Math.round(s[1]/n), Math.round(s[2]/n)];
  }
  const W = cv.width / dpr, H = cv.height / dpr;
  const top = avg(0, 30, W, 60), mid = avg(0, 200, W, 60), low = avg(0, 380, W, 60);
  return { top: top, mid: mid, low: low,
    lumTop: Math.round(lum.apply(null, top)), lumMid: Math.round(lum.apply(null, mid)),
    lumLow: Math.round(lum.apply(null, low)), W: Math.round(W), H: Math.round(H),
    sunAlt: (OneulBam.state.last || {}).sunHor ? Math.round(OneulBam.state.last.sunHor.alt * 10) / 10 : null };
}"""


def live_shot(br, date_str, time_str, name, aim=(180, 6, 80), w=390, h=844):
    ctx, pg, errs = T.open_page(br, T_BASE, 'mobile.html', '#live', viewport=(w, h))
    pg.wait_for_timeout(2000)
    pg.evaluate(DISMISS)
    pg.evaluate("([d, t]) => { OneulBam.setViewDate(d, t); }", [date_str, time_str])
    if aim:
        pg.evaluate("""([az, alt, fov]) => {
          const L = OneulBam.live; L.az = L.targetAz = az; L.alt = L.targetAlt = alt; L.fov = fov;
          OneulBam.redrawLive();
        }""", aim)
    pg.wait_for_timeout(1600)
    pg.evaluate("() => { document.querySelectorAll('.toast').forEach(e => e.remove()); }")
    st = json.loads(pg.evaluate('JSON.stringify((' + LIVE_STATS + ')())'))
    path = SHOT / ('%s-%s.png' % (name, TAG))
    pg.screenshot(path=str(path))
    print('LIVE', name, json.dumps(st, ensure_ascii=False), 'err', errs[:2], '->', path)
    ctx.close()
    return st


def skymap_shot(br, date_str, time_str, name, w=390, h=844):
    ctx, pg, errs = T.open_page(br, T_BASE, 'mobile.html', '#skymap', viewport=(w, h))
    pg.wait_for_timeout(2200)
    pg.evaluate(DISMISS)
    pg.evaluate("([d, t]) => { OneulBam.setViewDate(d, t); }", [date_str, time_str])
    pg.wait_for_timeout(1800)
    pg.evaluate("""() => {
      const el = document.querySelector('.skymap-wrap'); if (el) el.scrollIntoView({block: 'center'});
      document.querySelectorAll('.toast').forEach(e => e.remove());
    }""")
    pg.wait_for_timeout(600)
    # 원판 가운데·위쪽 배경 색(별·선이 없는 자리) 표본
    st = json.loads(pg.evaluate("""JSON.stringify((() => {
      const svg = document.getElementById('skyMap');
      const cs = [...svg.querySelectorAll('circle')].map(c => c.getAttribute('fill')).filter(f => f && f.indexOf('rgba(') === 0);
      return { note: document.getElementById('skyMapNote').textContent,
               veil: cs.slice(0, 6), ncircle: svg.querySelectorAll('circle').length };
    })())"""))
    path = SHOT / ('%s-%s.png' % (name, TAG))
    pg.screenshot(path=str(path))
    print('SKYMAP', name, json.dumps(st, ensure_ascii=False), 'err', errs[:2], '->', path)
    ctx.close()
    return st


if __name__ == '__main__':
    srv, T_BASE = T.local_server()
    print('local', T_BASE)
    with sync_playwright() as p:
        br = p.chromium.launch(args=['--no-sandbox'])
        live_shot(br, '2026-12-11', '15:37', 'live-day1537')
        live_shot(br, '2026-12-11', '17:05', 'live-dusk1705')
        live_shot(br, '2026-12-11', '22:00', 'live-night2200')
        skymap_shot(br, '2026-12-11', '15:38', 'skymap-day1538')
        skymap_shot(br, '2026-12-11', '22:00', 'skymap-night2200')
        br.close()
    srv.shutdown()
