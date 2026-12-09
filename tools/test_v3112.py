#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🔭 PARALLAX v3.112 — 화면 버전 전환이 취소되던 결함 + 도감 상세 창 「라이브뷰에서 찾기」

이번 회차 (2026-12-09 09:00 다중 기기 점검)
  A  파일 — 더보기 메뉴의 다른 문서 링크 처리 · 상세 창 aim 버튼 · 버전·캐시
  B  화면 버전 전환 — 폰 → 데스크톱판 · 데스크톱 → 모바일판 · 태블릿 → 자동 선택이 실제로 이동
     (v3.111 까지: closeMenu → SkyHist.dismiss → 다음 틱 history.back() 이 이동을 취소,
      desktop.html 요청이 net::ERR_ABORTED 로 끊기고 mobile.html 에 머물렀습니다)
  C  메뉴 회귀 — 해시 링크 이동 · Escape · 브라우저 뒤로 가기
  D  도감 상세 창 — 「🎯 라이브뷰에서 찾기」가 화면 안에 있고, 누르면 라이브 하늘로 이동
  E  다섯 뷰포트 × 17화면 — 넘침 0 · 쪼개짐 0 · 콘솔 오류 0

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3112.py
  실서버: python3 tools/test_v3112.py https://parallax-kr.vercel.app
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
_css = (ROOT / 'styles.css').read_text(encoding='utf-8')
_lm = (ROOT / 'layout-mobile.css').read_text(encoding='utf-8')
_sw = re.search(r"var VERSION = '([^']+)'", (ROOT / 'sw.js').read_text(encoding='utf-8')).group(1)
_n = int(re.search(r"const APP_RELEASE = '(\d+)'", _app).group(1))
_p = int(re.search(r"const APP_PATCH = '(\d*)'", _app).group(1) or 0)
VER = 'PARALLAX v%d.%d' % (_n // 10, (_n % 10) * 10 + _p)

UA_IPAD = ('Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
           '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
UA_IPHONE = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
             '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')

VIEWS = ['live', 'today', 'skymap', 'catalog', 'spacearchive', 'mysky', 'board', 'calendar',
         'sites', 'lab', 'guide', 'manual', 'science', 'learn', 'records', 'news', 'plan']
VPS = [
    ('폰 360', 360, 800, True, UA_IPHONE),
    ('폰 390', 390, 844, True, UA_IPHONE),
    ('태블릿 768', 768, 1024, True, UA_IPAD),
    ('태블릿 1024', 1024, 768, True, UA_IPAD),
    ('데스크톱 1280', 1280, 800, False, None),
]

METRICS = r"""() => {
  const d = document.documentElement, W = innerWidth, out = {ovf: Math.max(0, d.scrollWidth - W), sqz: [], off: []};
  const vis = el => { const s = getComputedStyle(el); if (s.display==='none'||s.visibility==='hidden'||+s.opacity===0) return false;
    const r = el.getBoundingClientRect(); return r.width>1&&r.height>1; };
  document.querySelectorAll('main *').forEach(el => {
    if (!vis(el)) return;
    const r = el.getBoundingClientRect();
    if (r.right > W + 1.5 && r.left < W) {
      let p = el.parentElement, sc = false;
      while (p && p !== document.body) { const ps = getComputedStyle(p); if (/(auto|scroll|hidden)/.test(ps.overflowX)) { sc = true; break; } p = p.parentElement; }
      if (!sc && out.off.length < 4) out.off.push((el.tagName + '.' + String(el.className||'')).slice(0,48) + '@' + Math.round(r.right));
    }
    if (el.children.length === 0) {
      const t = (el.textContent || '').trim();
      if (!t || t.length < 2 || t.length > 24) return;
      const s = getComputedStyle(el);
      const fs = parseFloat(s.fontSize) || 14, lh = parseFloat(s.lineHeight) || fs * 1.4;
      if (r.width < fs * 1.7 && r.height > lh * 1.8)
        out.sqz.push((t.slice(0,12) + '|' + Math.round(r.width) + 'x' + Math.round(r.height)));
    }
  });
  out.sqz = [...new Set(out.sqz)].slice(0, 4);
  out.textLen = (document.querySelector('main > :not([hidden])') || document.querySelector('main')).innerText.trim().length;
  out.bad = ['NaN', 'undefined', '[object Object]'].filter(w => (document.querySelector('main')||document.body).innerText.indexOf(w) >= 0);
  return out;
}"""

DISMISS = """() => {
  ['bwSplash','bwWelcome'].forEach(id => { const e = document.getElementById(id); if (e && e.parentNode) e.remove(); });
  document.querySelectorAll('.bww-back').forEach(e => e.remove());
  const f = document.getElementById('firstVisit');
  if (f) { const w = f.closest('.first-visit-wrap'); if (w) w.style.display = 'none'; else f.hidden = true; }
  const ck = document.getElementById('cookieFloat'); if (ck) ck.style.display = 'none';
}"""


def open_vp(br, base, w, h, mobile, ua, page, hash_='#live'):
    ctx = br.new_context(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile,
                         locale='ko-KR', timezone_id='Asia/Seoul', user_agent=ua,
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
    pg.wait_for_timeout(2300)
    pg.evaluate(DISMISS)
    pg.wait_for_timeout(300)
    return ctx, pg, errs


def run(base):
    # ------------------------------------------------------------------ A · 파일
    ok('A1 더보기 — 다른 문서 링크는 기록 칸을 이동이 이어받게(takeForNav)',
       "if (href && href.charAt(0) !== '#') {" in _app and 'SkyHist.takeForNav();' in _app)
    ok('A2 상세 창 — 「🎯 라이브뷰에서 찾기」 버튼(data-obj-aim)', 'data-obj-aim=' in _app
       and 'md-aim-row' in _app)
    ok('A3 상세 창 aim 클릭 — closeModal → aimObject', "ev.target.closest('[data-obj-aim]')" in _app
       and 'aimObject(objAim.getAttribute' in _app)
    ok('A4 styles.css — .md-aim-row', '.md-aim-row {' in _css)
    # A5·A6 은 판 번호를 박지 않고 지금 값의 형식만 봅니다(배포마다 깨지던 검사 — v3.112 회차 정리)
    ok('A5 버전 표기 형식 %s' % VER, bool(re.fullmatch(r'PARALLAX v3\.\d{2,3}', VER)), VER)
    ok('A6 sw.js VERSION 형식', bool(re.fullmatch(r'\d{4}-\d{2}-\d{2}\.\d+', _sw)), _sw)
    for f in PAGES:
        s = (ROOT / f).read_text(encoding='utf-8')
        ok('A7 %s — %s' % (f, VER), VER in s, VER)
    ok('A9 layout-mobile.css — 좁은 폰 시각칸 여유(≤400px padding 44 · 버튼 7px)',
       '@media (max-width: 400px)' in _lm and '.field-time input { padding-right: 44px; }' in _lm
       and '.field-time .mini-btn { right: 4px; padding: 0 7px; }' in _lm)
    ok('A10 layout-mobile.css — ≤384px 날짜·시각 한 줄씩', '@media (max-width: 384px)' in _lm
       and 'grid-template-areas: "prov prov" "dist geo" "date date" "time time";' in _lm)
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')
    ok('A8 README v3.112 항목', 'v3.112' in readme, readme[:40])

    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])
        srv = None
        if not base:
            srv, base = T.local_server()

        # -------------------------------------------------- B · 화면 버전 전환
        ctx, pg, errs = open_vp(br, base, 390, 844, True, UA_IPHONE, 'mobile')
        pg.click('#tabMore')
        pg.wait_for_timeout(500)
        try:
            with pg.expect_navigation(timeout=8000):
                pg.click('#moreMenu [data-ver=desktop]')
            pg.wait_for_timeout(1200)
            got = pg.evaluate("() => ({p: location.pathname, l: document.documentElement.dataset.layout})")
        except Exception as e:
            got = {'err': str(e).split('\n')[0][:90]}
        ok('B1 폰 390 · 더보기 → 「데스크톱판」 이 실제로 이동', str(got.get('p', '')).endswith('desktop.html')
           and got.get('l') == 'desktop', got)
        ok('B1b 그 이동에서 콘솔 오류 0', not errs, errs[:3])
        ctx.close()

        ctx, pg, errs = open_vp(br, base, 768, 1024, True, UA_IPAD, 'mobile', '#learn')
        pg.click('#tabMore')
        pg.wait_for_timeout(500)
        try:
            with pg.expect_navigation(timeout=8000):
                pg.click('#moreMenu [data-ver=auto]')
            pg.wait_for_timeout(2500)
            got = pg.evaluate("() => ({p: location.pathname, h: location.hash, l: document.documentElement.dataset.layout})")
        except Exception as e:
            got = {'err': str(e).split('\n')[0][:90]}
        ok('B2 태블릿 768 · 「자동 선택」 → index 라우터 → 모바일판(#learn 유지)',
           str(got.get('p', '')).endswith('mobile.html') and got.get('h') == '#learn', got)
        ctx.close()

        ctx, pg, errs = open_vp(br, base, 1280, 800, False, None, 'desktop')
        pg.click('#btnMore')
        pg.wait_for_timeout(500)
        try:
            with pg.expect_navigation(timeout=8000):
                pg.click('#moreMenu [data-ver=mobile]')
            pg.wait_for_timeout(1200)
            got = pg.evaluate("() => ({p: location.pathname, l: document.documentElement.dataset.layout})")
        except Exception as e:
            got = {'err': str(e).split('\n')[0][:90]}
        ok('B3 데스크톱 1280 · ☰ → 「모바일판」 이 실제로 이동', str(got.get('p', '')).endswith('mobile.html')
           and got.get('l') == 'mobile', got)
        ctx.close()

        # ------------------------------------------------------ C · 메뉴 회귀
        ctx, pg, errs = open_vp(br, base, 390, 844, True, UA_IPHONE, 'mobile', '#today')
        pg.click('#tabMore')
        pg.wait_for_timeout(500)
        pg.click('#moreMenu a[href="#manual"]')
        pg.wait_for_timeout(1000)
        man = pg.evaluate("""() => ({screen: document.body.dataset.screen, hidden: document.getElementById('moreMenu').hidden,
            hash: location.hash})""")
        ok('C1 더보기 → 「사용 설명서」 — 화면 manual · 메뉴 닫힘',
           man['screen'] == 'manual' and man['hidden'], man)
        pg.click('#tabMore')
        pg.wait_for_timeout(500)
        pg.keyboard.press('Escape')
        pg.wait_for_timeout(600)
        esc = pg.evaluate("""() => ({hidden: document.getElementById('moreMenu').hidden,
            hist: window.SkyHist ? SkyHist.status() : null})""")
        ok('C2 Escape — 메뉴 닫힘 · 기록 칸 정리(pushed 0)',
           esc['hidden'] and (esc['hist'] is None or (esc['hist']['pushed'] == 0 and not esc['hist']['layers'])), esc)
        pg.click('#tabMore')
        pg.wait_for_timeout(500)
        pg.go_back()
        pg.wait_for_timeout(900)
        back = pg.evaluate("""() => ({hidden: document.getElementById('moreMenu').hidden,
            screen: document.body.dataset.screen, hash: location.hash})""")
        ok('C3 브라우저 뒤로 가기 — 메뉴가 닫히고 화면은 manual 유지',
           back['hidden'] and back['screen'] == 'manual', back)
        ctx.close()

        # -------------------------------------------------- D · 도감 상세 창 aim
        for name, w, h, mob, ua in [('폰 390', 390, 844, True, UA_IPHONE), ('태블릿 768', 768, 1024, True, UA_IPAD)]:
            ctx, pg, errs = open_vp(br, base, w, h, mob, ua, 'mobile', '#catalog')
            pg.fill('#searchInput', 'M42')
            pg.wait_for_timeout(900)
            pg.evaluate("() => document.querySelector('#catalogGrid .obj-card').click()")
            pg.wait_for_timeout(1300)
            pg.evaluate("""() => { const b = document.querySelector('#modal [data-obj-aim]');
                const card = b && b.closest('.modal-card');
                /* 상세 시트는 .modal-card 안에서 스크롤합니다 — scrollIntoView 는 잠긴 body 를
                   스크롤하려 하고, scroll-behavior: smooth 라 값이 곧바로 반영되지 않습니다. */
                if (card) { card.style.scrollBehavior = 'auto';
                  const rt = b.getBoundingClientRect(), rc = card.getBoundingClientRect();
                  card.scrollTop += (rt.top - rc.top) - Math.max(60, (rc.height - rt.height) / 2); } }""")
            pg.wait_for_timeout(400)
            btn = pg.evaluate("""() => { const b = document.querySelector('#modal [data-obj-aim]');
                if (!b) return null; const r = b.getBoundingClientRect();
                const el = document.elementFromPoint(r.x + r.width/2, r.y + r.height/2);
                return {t: b.textContent.trim(), w: Math.round(r.width), h: Math.round(r.height),
                        y: Math.round(r.y), vh: innerHeight,
                        hit: el ? el.tagName + '.' + String(el.className).slice(0, 24) : null}; }""")
            ok('D1 %s — 상세 창 버튼 「🎯 라이브뷰에서 찾기」 (눌리는 자리)' % name,
               bool(btn and '라이브뷰에서 찾기' in btn['t'] and btn['w'] > 90 and btn['h'] > 30
                    and btn['hit'] and ('BUTTON' in btn['hit'] or 'btn' in btn['hit'])), btn)
            pg.evaluate("() => document.querySelector('#modal [data-obj-aim]').click()")
            pg.wait_for_timeout(1500)
            jump = pg.evaluate("""() => ({screen: document.body.dataset.screen, hash: location.hash,
                modalHidden: document.getElementById('modal').hidden,
                guide: !document.getElementById('liveGuide').hidden,
                name: document.getElementById('liveGuideName').textContent,
                state: document.getElementById('liveGuideState').textContent})""")
            ok('D2 %s — 누르면 상세 창 닫히고 라이브 하늘로 · 찾기 안내 「오리온 대성운」' % name,
               jump['screen'] == 'live' and jump['modalHidden'] and jump['guide'] and '오리온' in jump['name'], jump)
            pg.evaluate("() => { const x = document.getElementById('liveGuideX'); if (x) x.click(); }")
            pg.wait_for_timeout(300)
            txt = pg.evaluate("() => (document.getElementById('catalog') || document.body).innerText")
            ok('D3 %s — 화면 문구에 「조준」 0 (v3.110 회귀)' % name, '조준' not in txt,
               txt.count('조준'))
            ok('D4 %s — 상세 창 aim 흐름 콘솔 오류 0' % name, not errs, errs[:3])
            ctx.close()

        # ------------------------------------------- F · 좁은 폰 날짜·시각 칸
        for name, w, want_stack in [('320', 320, True), ('360', 360, True),
                                    ('375', 375, True), ('390', 390, False)]:
            ctx, pg, errs = open_vp(br, base, w, 800, True, UA_IPHONE, 'mobile', '#today')
            m = pg.evaluate("""() => { const t = document.getElementById('timeInput'), d = document.getElementById('dateInput'),
                b = document.getElementById('btnNow');
              const rt = t.getBoundingClientRect(), rd = d.getBoundingClientRect(), rb = b.getBoundingClientRect();
              const cs = getComputedStyle(t);
              return {tw: Math.round(rt.width), dw: Math.round(rd.width), ty: Math.round(rt.y), dy: Math.round(rd.y),
                      pad: parseFloat(cs.paddingRight), bw: Math.round(rb.width),
                      inField: rb.x >= rt.x && rb.right <= rt.right + 1,
                      pad: parseFloat(cs.paddingRight),
                      content: Math.round(rt.width - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight)),
                      ovf: Math.max(0, document.documentElement.scrollWidth - innerWidth)}; }""")
            stacked = abs(m['dy'] - m['ty']) > 10
            ok('F %spx — %s · 시각칸 글자 자리 %dpx · 「지금」 버튼 %dpx 칸 안'
               % (name, '날짜·시각 한 줄씩' if want_stack else '나란히(390)', m['content'], m['bw']),
               stacked == want_stack and m['inField'] and m['content'] >= (150 if want_stack else 95)
               and m['bw'] <= 40 and m['ovf'] == 0, m)
            ctx.close()

        # ------------------------------------------------ E · 다섯 뷰포트 × 17화면
        for name, w, h, mob, ua in VPS:
            page = 'mobile' if mob else 'desktop'
            ctx, pg, errs = open_vp(br, base, w, h, mob, ua, page)
            bad = []
            for v in VIEWS:
                pg.evaluate("(v) => { location.hash = '#' + v; }", v)
                pg.wait_for_timeout(850)
                m = pg.evaluate(METRICS)
                if m['ovf'] or m['sqz'] or m['bad'] or m['textLen'] < 80:
                    bad.append({'v': v, **m})
            ok('E %s — 17화면 넘침0·쪼개짐0·깨진문구0' % name, not bad, bad[:2] if bad else 'clean')
            ok('E %s — 콘솔 오류 0' % name, not errs, errs[:3])
            ctx.close()

        br.close()
        if srv:
            srv.shutdown()

    bad = [r for r in T.RES if not r['ok']]
    print('\n=== %d/%d PASS%s ===' % (len(T.RES) - len(bad), len(T.RES),
                                      ('' if not bad else ' · FAIL ' + ', '.join(b['name'] for b in bad[:6]))))
    return 0 if not bad else 1


if __name__ == '__main__':
    sys.exit(run(sys.argv[1] if len(sys.argv) > 1 else None))
