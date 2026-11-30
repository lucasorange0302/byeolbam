#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🍪 별너울 v3.84 — 「오늘의 우주 쿠키」 서랍을 닫았다 다시 열면 새 쿠키

  A  🍪 열기 → 닫기 → 다시 열기 — 매번 다른 쿠키 · 2,000개 전체에서 뽑기 · 콘솔 오류 0
  B  🍪 「쿠키 뜯기」·「다른 쿠키 뜯기」·「전체 모아보기」 → 닫기 → 다시 열면 뽑기 화면
  C  🍪 느린 목록 — manifest(2,000개)가 늦게 와도 63개 안에 갇히지 않고 다시 뽑음
  D  버전 — APP_PATCH 4 (v3.84) · sw 2026-12-01.3 · 네 판 「v3.84」· README 기록

  LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu python3 tools/test_v384.py
"""
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

ROOT = T.ROOT
ok = T.ok

DELAY_SCRIPT = """(() => {
  const of = window.fetch;
  window.fetch = function (u, o) {
    const url = String(u && u.url ? u.url : u);
    if (url.indexOf('cookies/manifest.json') >= 0) {
      return new Promise(function (res) { setTimeout(function () { res(of(u, o)); }, 2800); });
    }
    return of(u, o);
  };
})();"""


def page(br, base, hash_='#live', w=390, h=844, init_script=None, settle=2600):
    ctx = br.new_context(viewport={'width': w, 'height': h}, is_mobile=True, has_touch=True,
                         locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA,
                         service_workers='block')
    ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
    if init_script:
        ctx.add_init_script(init_script)
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:200]))
    pg.on('console', lambda m: errs.append('console: ' + m.text[:180])
          if m.type == 'error' and 'Failed to load resource' not in m.text and 'net::ERR' not in m.text else None)
    pg.goto(base + '/mobile.html' + hash_, wait_until='load')
    pg.wait_for_timeout(settle)
    pg.evaluate("""() => { const s = document.getElementById('bwSplash'); if (s) s.remove();
      const w = document.getElementById('bwWelcome'); if (w) w.remove(); }""")
    return ctx, pg, errs


def open_drawer(pg, pause=1000):
    pg.eval_on_selector('#cookieFloat .cookie-float-btn', 'b => b.click()')
    pg.wait_for_timeout(pause)


def close_drawer(pg):
    pg.eval_on_selector('#cookieDrawer .sd-close', 'b => b.click()')
    pg.wait_for_timeout(320)


def drawer(pg):
    return pg.evaluate("""() => {
      const d = document.getElementById('cookieDrawer');
      const idx = document.querySelector('#ckBody .ck-idx');
      const ttl = document.querySelector('#ckBody .ck-title');
      const res = document.getElementById('ckResult');
      const raw = idx ? idx.textContent : '';
      const m = raw.match(/#([\\d,]+)\\s*\\/\\s*([\\d,]+)/);
      return {open: !!(d && !d.hidden),
              idx: m ? parseInt(m[1].replace(/,/g, ''), 10) : null,
              denom: m ? parseInt(m[2].replace(/,/g, ''), 10) : null,
              idxText: raw,
              title: ttl ? ttl.textContent : null,
              resultOpen: !!(res && !res.hidden && res.classList.contains('is-on')),
              stage: !!document.querySelector('#ckBody .ck-stage'),
              list: !!document.querySelector('#ckBody .ck-list-head'),
              foot: (document.querySelector('#ckFoot') || {}).textContent || ''};
    }""")


# ------------------------------------------------------- A 열기 → 닫기 → 다시 열기
def test_reopen(br, base):
    ctx, pg, errs = page(br, base)
    open_drawer(pg)
    first = drawer(pg)
    ok('A1 2,000개 목록을 받아 서랍이 열림', first['open'] and first['denom'] == 2000 and '2,000' in first['foot'], first)

    seen = [first['idx']]
    things = [first]
    for _ in range(5):
        close_drawer(pg)
        open_drawer(pg)
        st = drawer(pg)
        ok('A2 닫았다 다시 열어도 서랍이 다시 열림', st['open'] and st['denom'] == 2000, st)
        seen.append(st['idx'])
        things.append(st)
    ok('A3 여섯 번 열어 모두 다른 쿠키 (닫았다 다시 열 때 같은 쿠키 반복 없음)',
       len(set(seen)) == 6 and all(i is not None for i in seen), {'idx': seen})
    ok('A4 첫 63개(내장 목록)에 갇히지 않고 2,000개 전체에서 뽑음',
       any((i or 0) > 63 for i in seen), {'idx': seen})
    ok('A5 다시 열면 쿠키가 아직 뜯기 전 상태(결과 접힘)', all(not t['resultOpen'] for t in things), things[0])
    ok('A6 재열기 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ------------------------------------- B 뜯기 · 다른 쿠키 뜯기 · 전체 모아보기
def test_crack_and_list(br, base):
    ctx, pg, errs = page(br, base)
    open_drawer(pg)
    a = drawer(pg)
    pg.eval_on_selector('[data-ck="crack"]', 'b => b.click()')
    pg.wait_for_timeout(900)
    b = drawer(pg)
    ok('B1 「쿠키 뜯기」 → 결과 카드가 열리고 쿠키 제목·출처가 보임',
       b['resultOpen'] and b['title'] and b['idx'] == a['idx']
       and pg.evaluate("() => !!document.querySelector('#ckBody .ck-src')"), b)
    pg.eval_on_selector('[data-ck="again"]', 'b => b.click()')
    pg.wait_for_timeout(900)
    c = drawer(pg)
    ok('B2 「다른 쿠키 뜯기」 → 새 쿠키로 바뀌고 결과가 이어서 열림',
       c['idx'] != a['idx'] and c['resultOpen'] and c['denom'] == 2000, {'before': a, 'after': c})
    pg.eval_on_selector('[data-ck="again"]', 'b => b.click()')
    pg.wait_for_timeout(900)
    d = drawer(pg)
    ok('B3 「다른 쿠키 뜯기」를 한 번 더 → 또 다른 쿠키',
       d['idx'] not in (a['idx'], c['idx']) and d['resultOpen'], {'idx': [a['idx'], c['idx'], d['idx']]})
    ok('B4 쿠키 뜯기 콘솔 오류 0', not errs, errs[:3])

    # 전체 모아보기 → 닫기 → 다시 열면 뽑기 화면 + 새 쿠키
    pg.eval_on_selector('#cookieDrawer .sd-foot [data-ck="all"]', 'b => b.click()')
    pg.wait_for_timeout(900)
    lst = drawer(pg)
    ok('B5 「전체 쿠키 모아보기」 → 목록 화면', lst['list'] and not lst['stage'], lst)
    close_drawer(pg)
    open_drawer(pg)
    re_ = drawer(pg)
    ok('B6 목록을 보다 닫았다 다시 열면 뽑기 화면으로 돌아오고 새 쿠키',
       re_['stage'] and re_['idx'] != d['idx'] and re_['denom'] == 2000, {'before': d['idx'], 'after': re_})
    ok('B7 목록 이동 후 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ----------------------------------------------- C 목록이 늦게 와도 63개에 갇히지 않음
def test_slow_manifest(br, base):
    ctx, pg, errs = page(br, base, init_script=DELAY_SCRIPT, settle=700)
    open_drawer(pg, pause=700)
    early = drawer(pg)
    ok('C1 목록이 오기 전에는 내장 63개로 먼저 보여 줌', early['open'] and early['denom'] == 63, early)
    pg.wait_for_timeout(4000)
    late = drawer(pg)
    ok('C2 목록이 도착하면 2,000개 전체에서 다시 뽑음',
       late['denom'] == 2000 and late['idx'] is not None and late['idx'] != early['idx'],
       {'early': early, 'late': late})
    close_drawer(pg)
    open_drawer(pg)
    nxt = drawer(pg)
    ok('C3 그 뒤 닫았다 다시 열어도 새 쿠키', nxt['idx'] != late['idx'] and nxt['denom'] == 2000,
       {'late': late['idx'], 'next': nxt['idx']})
    ok('C4 느린 목록 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


# ------------------------------------------------------------------ D 버전
def test_version():
    app = (ROOT / 'app.js').read_text(encoding='utf-8')
    sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
    # v3.85 — 이후 수정판에서도 통과하도록 '4 이상'으로 봅니다.
    pm = re.search(r"const APP_PATCH = '(\d*)'", app)
    ok('D1 APP_RELEASE 38 · APP_PATCH 4 이상 (v3.84 이후)',
       "const APP_RELEASE = '38'" in app and bool(pm) and int(pm.group(1) or 0) >= 4, {'patch': pm.group(1) if pm else None})
    vm = re.search(r"var VERSION = '2026-12-01\.(\d+)'", sw)
    ok('D2 sw.js VERSION 2026-12-01.3 이상', bool(vm) and int(vm.group(1)) >= 3, {})
    pages = ['index.html', 'mobile.html', 'desktop.html', '별너울지도.html']
    bad = [f for f in pages if not re.search(r'별너울 v3\.\d+', (ROOT / f).read_text(encoding='utf-8'))]
    ok('D3 네 판 모두 「별너울 v3.x」 표기', not bad, {'bad': bad})
    ok('D4 README 에 v3.84 기록', 'v3.84' in (ROOT / 'README.md').read_text(encoding='utf-8'))
    src = (ROOT / 'space-ui.js').read_text(encoding='utf-8')
    ok('D5 space-ui.js — 열 때마다 새 쿠키 · 목록 도착 시 다시 뽑기 코드가 있음',
       "CK.view = 'draw';\n    STATE.cookie = pickCookie();" in src and src.count('freshOnReady') >= 4, 
       {'freshOnReady': src.count('freshOnReady')})


def main():
    srv, base = T.local_server()
    try:
        with sync_playwright() as p:
            br = p.chromium.launch()
            for fn in [test_reopen, test_crack_and_list, test_slow_manifest]:
                try:
                    fn(br, base)
                except Exception as e:
                    ok(fn.__name__ + ' 실행', False, repr(e)[:200])
            br.close()
    finally:
        srv.shutdown()
    test_version()
    bad = [r for r in T.RES if not r['ok']]
    print('\n== v3.84 결과: %d/%d 통과 · 실패 %d' % (len(T.RES) - len(bad), len(T.RES), len(bad)))
    for r in bad:
        print('FAIL', r['name'], json.dumps(r['detail'], ensure_ascii=False)[:200])


if __name__ == '__main__':
    main()
