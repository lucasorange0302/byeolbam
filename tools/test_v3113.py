#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🔭 PARALLAX v3.113 — 지평선 아래 대상 찾기 안내 문구 · 행성 등급 표-카드 일치

이번 회차 (2026-12-09 12:00 정기 점검)
  A  파일 — 찾기 안내 「방향 도착」(지평선 아래) · 추천 카드가 계산 등급 · 네 판 v3.113 · sw 판
  B  라이브 — 지평선 아래(목성)로 조준해 도착하면 「방향 도착 · 지평선 아래」, 지평선 위(달)는 「찾았어요!」
  C  오늘 밤 — 행성 카드 등급 = 「지금 행성」 표 등급 (같은 시각 같은 값)
  D  화면 — 390·1280 넘침 0 · 콘솔 오류 0

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3113.py
  실서버: python3 tools/test_v3113.py https://parallax-kr.vercel.app
"""
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T

from playwright.sync_api import sync_playwright

ok = T.ok
ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGES = ('index.html', 'mobile.html', 'desktop.html', '패럴랙스지도.html')

_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_sw = re.search(r"var VERSION = '([^']+)'", (ROOT / 'sw.js').read_text(encoding='utf-8')).group(1)
_rd = (ROOT / 'README.md').read_text(encoding='utf-8')
_n = int(re.search(r"const APP_RELEASE = '(\d+)'", _app).group(1))
_p = int(re.search(r"const APP_PATCH = '(\d*)'", _app).group(1) or 0)
VER = 'PARALLAX v%d.%d' % (_n // 10, (_n % 10) * 10 + _p)

UA_IPHONE = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
             '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')

DISMISS = """() => {
  ['bwSplash','bwWelcome'].forEach(id => { const e = document.getElementById(id); if (e && e.parentNode) e.remove(); });
  document.querySelectorAll('.bww-back').forEach(e => e.remove());
  const ck = document.getElementById('cookieFloat'); if (ck) ck.style.display = 'none';
  const nv = document.getElementById('navNudge'); if (nv) nv.remove();
}"""

METRICS = r"""() => {
  const d = document.documentElement, W = innerWidth;
  const txt = (document.querySelector('main > :not([hidden])') || document.querySelector('main') || document.body).innerText || '';
  return {ovf: Math.max(0, d.scrollWidth - W),
          bad: ['NaN','undefined','[object Object]'].filter(w => txt.indexOf(w) >= 0),
          len: txt.trim().length};
}"""


def open_vp(br, base, w, h, mobile, page='mobile', hash_='#today'):
    ctx = br.new_context(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile,
                         locale='ko-KR', timezone_id='Asia/Seoul',
                         user_agent=UA_IPHONE if mobile else None,
                         service_workers='block', device_scale_factor=1)
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                        " localStorage.setItem('bw.deepExt','0'); } catch (e) {}")
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:180]))
    pg.on('console', lambda m: errs.append('console: ' + m.text[:180])
          if m.type == 'error' and 'Failed to load resource' not in m.text
          and 'net::ERR' not in m.text else None)
    pg.goto(base + '/' + page + '.html' + hash_, wait_until='load')
    pg.wait_for_timeout(2600)
    pg.evaluate(DISMISS)
    pg.wait_for_timeout(200)
    return ctx, pg, errs


AIM = """([kind]) => {
  const A = window.Astro;
  const jd = A.jdFromDate(new Date());
  let raH, dec, name;
  if (kind === 'jupiter') { const p = A.planetPos('jupiter', jd); raH = p.raH; dec = p.decD; name = '목성'; }
  /* B3 은 시각에 따라 달이 지평선 아래로 내려가므로(2026-12-09 18시 달 고도 −14°)
     언제나 지평선 위인 북극성을 씁니다. */
  else if (kind === 'polaris') { raH = 2.5302; dec = 89.2641; name = '북극성'; }
  else { const m = A.moonPos(jd); raH = m.raH; dec = m.decD; name = '달'; }
  const hor = A.equatorialToHorizontal(raH, dec, 37.5665, 126.9780, jd);
  window.OneulBam.aimRaDec(raH * 15, dec, name);
  window.LiveSky.setView(hor.az, hor.alt, 70);
  return {alt: +hor.alt.toFixed(2), az: +hor.az.toFixed(2), name: name};
}"""

READ = """() => {
  const g = id => { const e = document.getElementById(id); return e ? e.textContent.trim() : null; };
  return {state: g('liveGuideState'), name: g('liveGuideName'),
          belowShown: !!((document.getElementById('liveGuideBelow') || {}).offsetParent),
          guideHidden: document.getElementById('liveGuide').hidden};
}"""

MAGCHECK = """() => {
  const rows = {};
  document.querySelectorAll('#planetTable tbody tr').forEach(tr => {
    const c = [...tr.children].map(td => td.textContent.trim());
    if (c.length > 1) rows[c[0]] = c[1];
  });
  const cards = {};
  document.querySelectorAll('#tonightTargets .target-item').forEach(el => {
    const name = (el.querySelector('strong') || {}).textContent;
    const sp = [...el.querySelectorAll('.t-geo .small')].map(x => x.textContent.trim());
    if (name) cards[name.trim()] = sp[0] || null;
  });
  return {rows: rows, cards: cards};
}"""


def run(base):
    # ------------------------------------------------------------------ A · 파일
    ok('A1 찾기 안내 — 지평선 아래 도착은 「방향 도착」(안내 바)',
       "g.below ? '방향 도착' : '찾았어요!'" in _app)
    ok('A2 찾기 안내 — 캔버스 글자도 「🎯 방향 도착」',
       "g.below ? '🎯 방향 도착' : '🎯 찾았어요!'" in _app)
    ok('A3 추천 카드 — 행성은 그 시각 계산 등급(r.pos.mag)을 씁니다',
       "const mg = (o.dynamic && r.pos && typeof r.pos.mag === 'number') ? r.pos.mag : o.mag;" in _app)
    ok('A4 네 판 표기 — %s' % VER,
       all(VER in (ROOT / p).read_text(encoding='utf-8') for p in PAGES), VER)
    ok('A5 서비스 워커 판 — 날짜.번호 형식 · README 에 v3.113', 
       bool(re.fullmatch(r'\d{4}-\d{2}-\d{2}\.\d+', _sw)) and 'v3.113' in _rd
       and '40.3' in _rd, _sw)

    with sync_playwright() as pw:
        br = pw.chromium.launch()

        # ------------------------------------------------ B · 찾기 안내 (라이브)
        ctx, pg, errs = open_vp(br, base, 390, 844, True, 'mobile', '#live')
        j = pg.evaluate(AIM, ['jupiter'])
        pg.wait_for_timeout(600)
        d = pg.evaluate(READ)
        ok('B1 지평선 아래(목성 %.1f°) — 「방향 도착 · 지평선 아래」' % j['alt'],
           d['state'] and '방향 도착' in d['state'] and '찾았어요' not in d['state']
           and '지평선 아래' in d['state'], d)
        ok('B2 그때도 「지평선 아래」 배지가 보입니다', d['belowShown'] is True or '지평선 아래' in (d['state'] or ''), d)
        m = pg.evaluate(AIM, ['polaris'])
        pg.wait_for_timeout(600)
        d2 = pg.evaluate(READ)
        ok('B3 지평선 위(%s %.1f°) — 그대로 「찾았어요!」' % (m['name'], m['alt']),
           d2['state'] and '찾았어요' in d2['state'] and '지평선 아래' not in d2['state'], d2)
        ok('B4 찾기 흐름 콘솔 오류 0', not errs, errs[:3])
        ctx.close()

        # ------------------------------------------- C · 행성 등급 (표 = 카드)
        for name, w, h, mob in [('폰 390', 390, 844, True), ('데스크톱 1280', 1280, 800, False)]:
            ctx, pg, errs = open_vp(br, base, w, h, mob, 'mobile' if mob else 'desktop', '#today')
            pg.wait_for_timeout(1500)
            mc = pg.evaluate(MAGCHECK)
            def num(x):
                try:
                    return round(float(str(x).replace('+', '').replace('등', '').strip()), 1)
                except Exception:
                    return None
            same = {k: (mc['rows'].get(k), mc['cards'].get(k)) for k in ('금성', '목성', '수성')
                    if mc['cards'].get(k) and mc['rows'].get(k)}
            good = bool(same) and all(num(a) is not None and num(a) == num(b) for a, b in same.values())
            ok('C1 %s — 행성 카드 등급 = 표 등급 (%s)' % (name, ', '.join('%s %s/%s' % (k, a, b) for k, (a, b) in same.items())),
               good, same)
            ok('C2 %s — 카드에 「NaN」 없음' % name, not any('NaN' in (v or '') for v in mc['cards'].values()), mc['cards'])
            ctx.close()

        # ------------------------------------------------------- D · 화면·넘침
        for name, w, h, mob, page in [('폰 390', 390, 844, True, 'mobile'),
                                      ('데스크톱 1280', 1280, 800, False, 'desktop')]:
            for scr in ('#today', '#live'):
                ctx, pg, errs = open_vp(br, base, w, h, mob, page, scr)
                met = pg.evaluate(METRICS)
                ok('D %s %s — 가로 넘침 %dpx · 깨진 문구 %s · 글자 %d' % (name, scr, met['ovf'], met['bad'], met['len']),
                   met['ovf'] == 0 and not met['bad'] and met['len'] > 60, met)
                ok('D %s %s — 콘솔 오류 0' % (name, scr), not errs, errs[:3])
                ctx.close()
        br.close()


if __name__ == '__main__':
    base = sys.argv[1].rstrip('/') if len(sys.argv) > 1 else None
    srv = None
    if not base:
        srv, base = T.local_server()
    try:
        run(base)
    finally:
        if srv:
            srv.shutdown()
    bad = [r for r in T.RES if not r['ok']]
    print('\n=== %d/%d PASS ===' % (len(T.RES) - len(bad), len(T.RES)))
    if bad:
        for r in bad:
            print('FAIL', r['name'], json.dumps(r['detail'], ensure_ascii=False)[:300])
    sys.exit(1 if bad else 0)
