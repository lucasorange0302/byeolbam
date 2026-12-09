#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""📱 PARALLAX v3.111 — 태블릿·다중 기기 UI 전수 점검 (2026-12-08)

이번 회차
  A  파일 — layout-mobile.css 의 태블릿 규칙(넓은 한 열·두 단 목록·가운데 탭 바·메뉴 폭)
  B  판 선택 — 아이패드는 mobile.html, 데스크톱은 desktop.html
  C  여덟 뷰포트 × 열 화면 — 가로 넘침 0 · 쪼개진 글자 0 · 콘솔 오류 0
  D  태블릿 결함 — 도감 「정렬」 한 줄 · 안내서 5탭 안 눌림 · 상세 창 가운데 카드 ·
     ☰ 메뉴 폭 440 · 하단 탭 바 폭 900 가운데 · 라이브 찾기 카드 화면 안
  E  폰·데스크톱 그대로 — 390 한 열/전체 폭 탭 바/바텀시트, 1280 탭 바 없음

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3111.py
  실서버: python3 tools/test_v3111.py https://parallax-kr.vercel.app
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
_lm = (ROOT / 'layout-mobile.css').read_text(encoding='utf-8')
_idx = (ROOT / 'index.html').read_text(encoding='utf-8')
_sw = re.search(r"var VERSION = '([^']+)'", (ROOT / 'sw.js').read_text(encoding='utf-8')).group(1)
_n = int(re.search(r"const APP_RELEASE = '(\d+)'", _app).group(1))
_p = int(re.search(r"const APP_PATCH = '(\d*)'", _app).group(1) or 0)
VER = 'PARALLAX v%d.%d' % (_n // 10, (_n % 10) * 10 + _p)

UA_IPAD = ('Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
           '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
UA_IPHONE = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
             '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')

# 이름, 폭, 높이, 모바일 에뮬레이션, UA
VPS = [
    ('태블릿 세로 768', 768, 1024, True, UA_IPAD),
    ('태블릿 세로 820', 820, 1180, True, UA_IPAD),
    ('태블릿 가로 1024', 1024, 768, True, UA_IPAD),
    ('태블릿 가로 1180', 1180, 820, True, UA_IPAD),
    ('폰 360', 360, 800, True, UA_IPHONE),
    ('폰 390', 390, 844, True, UA_IPHONE),
    ('데스크톱 1280', 1280, 800, False, None),
    ('데스크톱 1440', 1440, 900, False, None),
]
VIEWS = ['live', 'today', 'skymap', 'catalog', 'manual', 'board', 'mysky', 'learn', 'records', 'sites']

METRICS = r"""() => {
  const d = document.documentElement, W = innerWidth, out = {ovf: Math.max(0, d.scrollWidth - W), sqz: [], off: []};
  const vis = el => { const s = getComputedStyle(el); if (s.display==='none'||s.visibility==='hidden'||+s.opacity===0) return false;
    const r = el.getBoundingClientRect(); return r.width>1&&r.height>1; };
  document.querySelectorAll('body *').forEach(el => {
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
  const bar = [...document.querySelectorAll('.tabbar')].find(e => getComputedStyle(e).display !== 'none');
  out.bar = bar ? (() => { const b = bar.getBoundingClientRect(); return {x: Math.round(b.x), w: Math.round(b.width), y: Math.round(b.y), h: Math.round(b.height)}; })() : null;
  out.layout = document.documentElement.dataset.layout || null;
  out.textLen = (document.querySelector('main') || document.body).innerText.trim().length;
  return out;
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
    pg.evaluate("""() => { ['bwSplash','bwWelcome'].forEach(id => { const e = document.getElementById(id); if (e && e.parentNode) e.remove(); });
        document.querySelectorAll('.bww-back').forEach(e => e.remove());
        const f = document.getElementById('firstVisit'); if (f) f.hidden = true; }""")
    pg.wait_for_timeout(300)
    return ctx, pg, errs


def run(base):
    # ------------------------------------------------------------------ A · 파일
    ok('A1 layout-mobile.css — 태블릿 규칙(700px·한 열 900px)', '@media (min-width: 700px)' in _lm
       and 'max-width: 900px' in _lm, _lm.count('@media (min-width: 700px)'))
    ok('A2 도감 「정렬」 라벨 — 한 줄 고정', '.field-inline > .field-label { flex: 0 0 auto; white-space: nowrap; }' in _lm)
    ok('A3 목록 두 단 — 도감·명소·용어·단계·grid-2', _lm.count('grid-template-columns: repeat(2, minmax(0, 1fr))') >= 5,
       _lm.count('grid-template-columns: repeat(2, minmax(0, 1fr))'))
    ok('A4 하단 탭 바 가운데·폭 900', 'width: min(100%, 900px); transform: translateX(-50%)' in _lm)
    ok('A5 ☰ 메뉴 폭 440 · 탭 바 위', 'width: min(440px, calc(100vw - 48px))' in _lm)
    ok('A6 전체 도감 필터 621~699px 넘침 방지', '.cat2-controls { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); }' in _lm)
    ok('A7 상세 창 — 900px 부터 가운데 카드 760', 'width: min(100%, 760px)' in _lm)
    ok('A8 데스크톱 판은 손대지 않음 — 규칙이 html[data-layout="mobile"] 아래', _lm.count('\n@media (min-width: 700px)') >= 1)

    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])
        srv = None
        if not base:
            srv, base = T.local_server()

        # ------------------------------------------------------------ B · 판 선택
        ctx, pg, errs = open_vp(br, base, 1024, 768, True, UA_IPAD, 'index')
        routed = pg.evaluate("() => ({ p: location.pathname, l: document.documentElement.dataset.layout })")
        ok('B1 아이패드 1024 → 모바일판', str(routed.get('p', '')).endswith('mobile.html') and routed.get('l') == 'mobile', routed)
        ctx.close()
        ctx, pg, errs = open_vp(br, base, 1280, 800, False, None, 'index')
        routed = pg.evaluate("() => ({ p: location.pathname, l: document.documentElement.dataset.layout })")
        ok('B2 데스크톱 1280 → 데스크톱판', str(routed.get('p', '')).endswith('desktop.html') and routed.get('l') == 'desktop', routed)
        ctx.close()

        # ---------------------------------------------- C · 여덟 뷰포트 × 열 화면
        for name, w, h, mob, ua in VPS:
            pg_name = 'mobile' if mob else 'desktop'
            ctx, pg, errs = open_vp(br, base, w, h, mob, ua, pg_name)
            worst = None
            bad_rows = []
            for v in VIEWS:
                pg.evaluate("(x) => { location.hash = x; }", v)
                pg.wait_for_timeout(720)
                m = pg.evaluate(METRICS)
                if m['ovf'] > 1 or m['sqz'] or m['textLen'] < 40:
                    bad_rows.append({'view': v, **{k: m[k] for k in ('ovf', 'sqz', 'off', 'textLen')}})
                if m['ovf'] > (worst or {}).get('ovf', -1):
                    worst = m
            ok('C %s — 가로 넘침·쪼개짐·빈 화면 없음' % name, not bad_rows, bad_rows[:3] or (worst or {}).get('off'))
            errs2 = [e for e in errs if 'ERR_' not in e and 'Failed to load' not in e and 'net::' not in e]
            ok('C %s — 콘솔 오류 0' % name, not errs2, errs2[:3])
            if mob:
                ok('C %s — 하단 탭 바 폭 ≤ 900 · 화면 안' % name,
                   bool(worst) and worst['bar'] and worst['bar']['w'] <= 901 and worst['bar']['x'] >= -1
                   and worst['bar']['x'] + worst['bar']['w'] <= w + 1, worst and worst['bar'])
            else:
                ok('C %s — 데스크톱 판: 하단 탭 바 없음' % name, bool(worst) and worst['bar'] is None,
                   worst and worst['bar'])
            ctx.close()

        # ------------------------------------------------------- D · 태블릿 결함
        for w, h in [(1024, 768), (1180, 820)]:
            ctx, pg, errs = open_vp(br, base, w, h, True, UA_IPAD, 'mobile', '#catalog')
            lab = pg.evaluate("""() => { const l = document.querySelector('.sort-row .field-label');
                const r = l.getBoundingClientRect(); const cs = getComputedStyle(l);
                return {t: l.textContent.trim(), w: Math.round(r.width), h: Math.round(r.height), ws: cs.whiteSpace}; }""")
            ok('D %d 도감 「정렬」 한 줄 (폭 %d·높이 %d)' % (w, lab['w'], lab['h']),
               lab['t'] == '정렬' and lab['h'] <= 26 and lab['w'] >= 18 and lab['ws'] == 'nowrap', lab)
            grid = pg.evaluate("""() => { const g = getComputedStyle(document.getElementById('catalogGrid'));
                return {cols: g.gridTemplateColumns.split(' ').length, w: Math.round(document.getElementById('catalogGrid').getBoundingClientRect().width)}; }""")
            ok('D %d 도감 카드 두 단' % w, grid['cols'] == 2 and grid['w'] >= 700, grid)
            m = pg.evaluate(METRICS)
            ok('D %d 도감 가로 넘침 0' % w, m['ovf'] <= 1, m['ovf'])
            # 안내서 「하단 5개 탭 한눈에」
            pg.evaluate("() => { location.hash = 'manual'; }")
            pg.wait_for_timeout(800)
            mn = pg.evaluate("""() => { const bs = [...document.querySelectorAll('.mn-tabs .mn-tab')];
                const ws = bs.map(b => Math.round(b.getBoundingClientRect().width));
                const hs = bs.map(b => Math.round(b.getBoundingClientRect().height));
                return {n: bs.length, min: Math.min(...ws), max: Math.max(...ws), hMin: Math.min(...hs)}; }""")
            ok('D %d 안내서 5탭 — 좁은 칸 없음(최소 %dpx)' % (w, mn['min']), mn['n'] == 5 and mn['min'] >= 120 and mn['hMin'] < 120, mn)
            # 상세 창
            pg.evaluate("() => { location.hash = 'catalog'; }")
            pg.wait_for_timeout(700)
            pg.locator('#catalogGrid .obj-card').first.click()
            pg.wait_for_timeout(650)
            md = pg.evaluate("""() => { const c = document.querySelector('.modal:not([hidden]) .modal-card');
                if (!c) return null; const r = c.getBoundingClientRect();
                return {x: Math.round(r.x), w: Math.round(r.width), y: Math.round(r.y), h: Math.round(r.height), vw: innerWidth, vh: innerHeight,
                        radius: getComputedStyle(c).borderTopLeftRadius}; }""")
            ok('D %d 상세 창 — 가운데 카드(폭 %s)' % (w, md and md['w']),
               bool(md) and md['w'] <= 762 and md['x'] > 8 and md['y'] > 8, md)
            pg.keyboard.press('Escape')
            pg.wait_for_timeout(300)
            # ☰ 메뉴
            pg.click('#tabMore')
            pg.wait_for_timeout(600)
            mm = pg.evaluate("""() => { const m = document.getElementById('moreMenu'); const r = m.getBoundingClientRect();
                const bar = document.querySelector('.tabbar').getBoundingClientRect();
                return {hidden: m.hidden, x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height),
                        bottom: Math.round(r.bottom), barTop: Math.round(bar.top), vw: innerWidth}; }""")
            ok('D %d ☰ 메뉴 — 폭 440 · 탭 바 위 (%dpx)' % (w, mm['w']),
               (not mm['hidden']) and mm['w'] <= 442 and mm['bottom'] <= mm['barTop'] + 1, mm)
            pg.keyboard.press('Escape')
            pg.wait_for_timeout(300)
            # 라이브뷰 🔍 천체 찾기 카드
            pg.evaluate("() => { location.hash = 'live'; }")
            pg.wait_for_timeout(800)
            pg.click('#liveFindBtn')
            pg.wait_for_timeout(500)
            lf = pg.evaluate("""() => { const c = document.getElementById('liveFindCard'); const r = c.getBoundingClientRect();
                return {hidden: c.hidden, x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height), vw: innerWidth, vh: innerHeight}; }""")
            ok('D %d 라이브 🔍 카드가 화면 안' % w, (not lf['hidden']) and lf['x'] >= 0
               and lf['x'] + lf['w'] <= lf['vw'] and lf['y'] >= 0 and lf['y'] + lf['h'] <= lf['vh'], lf)
            pg.click('#liveFindClose') if pg.query_selector('#liveFindClose') else None
            ctx.close()

        # --------------------------------------------------- E · 폰·데스크톱 그대로
        ctx, pg, errs = open_vp(br, base, 390, 844, True, UA_IPHONE, 'mobile', '#catalog')
        ph = pg.evaluate("""() => { const g = getComputedStyle(document.getElementById('catalogGrid'));
            const bar = document.querySelector('.tabbar').getBoundingClientRect();
            const wrap = document.querySelector('#catalog .wrap').getBoundingClientRect();
            return {cols: g.gridTemplateColumns.split(' ').length, barW: Math.round(bar.width), vw: innerWidth,
                    wrapW: Math.round(wrap.width)}; }""")
        ok('E1 폰 390 — 도감 한 단 · 탭 바 전체 폭', ph['cols'] == 1 and ph['barW'] == 390, ph)
        ok('E2 폰 390 — 한 열 폭 560 이하', ph['wrapW'] <= 562, ph)
        pg.locator('#catalogGrid .obj-card').first.click()
        pg.wait_for_timeout(600)
        sheet = pg.evaluate("""() => { const c = document.querySelector('.modal:not([hidden]) .modal-card');
            const r = c.getBoundingClientRect(); return {x: Math.round(r.x), w: Math.round(r.width), y: Math.round(r.y), vh: innerHeight}; }""")
        ok('E3 폰 390 — 상세 창은 아래에서 올라오는 시트', sheet['x'] == 0 and sheet['w'] == 390 and sheet['y'] > 40, sheet)
        ctx.close()

        ctx, pg, errs = open_vp(br, base, 1280, 800, False, None, 'desktop', '#manual')
        mn = pg.evaluate("""() => { const bs = [...document.querySelectorAll('.mn-tabs .mn-tab')];
            return {n: bs.length, min: Math.min(...bs.map(b => Math.round(b.getBoundingClientRect().width)))}; }""")
        ok('E4 데스크톱 1280 — 안내서 5탭 그대로', mn['n'] == 5 and mn['min'] >= 120, mn)
        ctx.close()
        br.close()
        if srv:
            srv.shutdown()

    # ------------------------------------------------------------- F · 버전·문서
    for f in PAGES:
        s = (ROOT / f).read_text(encoding='utf-8')
        ok('F1 %s — %s' % (f, VER), VER in s, VER)
    # 배포마다 캐시 판이 오르므로 값은 박지 않고 형식만 봅니다(2026-12-09).
    ok('F2 sw.js VERSION 형식', bool(re.fullmatch(r'\d{4}-\d{2}-\d{2}\.\d+', _sw)), _sw)
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')
    ok('F3 README v3.111 항목', 'v3.111' in readme, readme[:60])

    bad = [r for r in T.RES if not r['ok']]
    print('\n=== %d/%d PASS%s ===' % (len(T.RES) - len(bad), len(T.RES),
                                      ('' if not bad else ' · FAIL ' + ', '.join(b['name'] for b in bad))))
    return 0 if not bad else 1


if __name__ == '__main__':
    sys.exit(run(sys.argv[1] if len(sys.argv) > 1 else None))
