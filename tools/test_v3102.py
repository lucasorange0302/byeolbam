#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""📘 별너울 v3.102 — #manual 「공통 · 편의」에 「📍 내 위치」 항목 추가

v3.100 에서 위치가 「한 번 허용하면 계속」(내 위치 · 자동)으로 바뀌었지만
설명서 24가지 조작 사전에는 그 버튼이 없었습니다. 아이폰이 「한 번 허용」 뒤에도
앱을 열 때마다 다시 묻는 것(코드로 막을 수 없음)과 「허용」을 골라야 한다는 것을
설명서에서 바로 볼 수 있게 한 줄을 넣었습니다.

  A  구성 — 4번 묶음 「라이브 13 · 지도 6 · 공통 7」 · 카드 3(13/6/7) · 항목 26 · 새 항목 문구
  B  읽기 — 320·360·390px 에서 배지·설명 잘림 0 · #manual 가로 넘침 0 · 콘솔 오류 0
  C  버전·캐시 — 네 판 「별너울 v3.102」 · index.html 정적 표기 v3.102 · sw.js 2026-12-05.1
  D  실서버(인자로 주소를 주면) — 서빙된 mobile.html 에 새 항목·v3.102 반영

  로컬:   LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
          python3 tools/test_v3102.py
  실서버: python3 tools/test_v3102.py https://parallax-kr.vercel.app
"""
import json
import pathlib
import re
import sys
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T

from playwright.sync_api import sync_playwright

ROOT = T.ROOT
ok = T.ok
BASE_ARG = sys.argv[1].rstrip('/') if len(sys.argv) > 1 else None

# 버전은 원본에서 읽습니다 — 배포마다 이 검사를 손보지 않게 (v3.103 에서 바꿈).
_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
_n = int(re.search(r"const APP_RELEASE = '(\d+)'", _app).group(1))
_p = int(re.search(r"const APP_PATCH = '(\d*)'", _app).group(1) or 0)
VER = 'PARALLAX v%d.%d' % (_n // 10, (_n % 10) * 10 + _p)
SWV = re.search(r"var VERSION = '([^']+)'", _sw).group(1)


def read_manual(pg):
    return pg.evaluate("""() => {
      const sec = document.getElementById('manual');
      if (!sec) return null;
      const head = sec.querySelector('.mn-h:nth-of-type(1)');
      const h4 = [...sec.querySelectorAll('.mn-h')].filter(h => h.textContent.indexOf('조작 사전') >= 0)[0];
      const cats = [...sec.querySelectorAll('.op-cat')].map(c => ({
        head: c.querySelector('.op-cat-head') ? c.querySelector('.op-cat-head').innerText.replace(/\\s+/g,' ').trim() : '',
        n: c.querySelector('.op-cat-n') ? c.querySelector('.op-cat-n').textContent.trim() : '',
        items: [...c.querySelectorAll('.op-item')].map(it => ({
          keys: [...it.querySelectorAll('kbd')].map(k => k.textContent.trim()),
          title: it.querySelector('.op-txt b') ? it.querySelector('.op-txt b').textContent.trim() : '',
          desc: it.querySelector('.op-txt span') ? it.querySelector('.op-txt span').textContent.trim() : ''
        }))
      }));
      return { small: h4 && h4.querySelector('small') ? h4.querySelector('small').textContent.trim() : '',
               cats: cats };
    }""")


with sync_playwright() as pw:
    br = pw.chromium.launch(args=['--no-sandbox'])
    srv = None
    if BASE_ARG is None:
        srv, base = T.local_server()
    else:
        base = BASE_ARG

    # ---------------------------------------------------------------- A 구성
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                         locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA,
                         service_workers='block')
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); } catch (e) {}")
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:200]))
    pg.on('console', lambda m: errs.append('console: ' + m.text[:200]) if m.type == 'error' else None)
    pg.goto(base + '/mobile.html#manual', wait_until='load')
    pg.wait_for_timeout(1500)
    m = read_manual(pg)
    ok('A0 #manual 이 열리고 4번 묶음이 있다', bool(m and m['cats']), m and m['small'])

    ok('A1 4번 묶음 머리 — 라이브 13 · 지도 6 · 공통 7',
       bool(m) and '라이브 13' in m['small'] and '지도 6' in m['small'] and '공통 7' in m['small'],
       m and m['small'])

    cats = m['cats'] if m else []
    ok('A2 카드 3 — 배지 13/6/7 = 실제 항목 수',
       len(cats) == 3 and [c['n'] for c in cats] == ['13', '6', '7']
       and [len(c['items']) for c in cats] == [13, 6, 7],
       [(c['head'], c['n'], len(c['items'])) for c in cats])

    items = [it for c in cats for it in c['items']] if cats else []
    ok('A3 사전 항목 26개 — 배지·제목·한 줄 설명 모두', len(items) == 26
       and all(it['keys'] and it['title'] and it['desc'] for it in items), len(items))

    loc = [it for it in items if '내 위치' in ' '.join(it['keys'])]
    ok('A4 「📍 내 위치」 항목 — 제목 + 자동·아이폰 안내',
       len(loc) == 1 and loc[0]['title'] == '위치 자동 갱신'
       and '내 위치 · 자동' in loc[0]['desc'] and '아이폰' in loc[0]['desc'], loc)

    ok('A5 설명 70자 이내 · 제목 24자 이내',
       all(len(it['desc']) <= 70 for it in items) and all(len(it['title']) <= 24 for it in items),
       [len(it['desc']) for it in items if len(it['desc']) > 70])

    # ---------------------------------------------------------------- B 읽기(좁은 화면)
    for w in (320, 360, 390):
        c2 = br.new_context(viewport={'width': w, 'height': 800}, is_mobile=True, has_touch=True,
                            locale='ko-KR', timezone_id='Asia/Seoul', user_agent=T.UA,
                            service_workers='block')
        pg2 = c2.new_page()
        e2 = []
        pg2.on('pageerror', lambda e: e2.append(str(e)[:160]))
        pg2.on('console', lambda mm: e2.append(mm.text[:160]) if mm.type == 'error' else None)
        pg2.goto(base + '/mobile.html#manual', wait_until='load')
        pg2.wait_for_timeout(1200)
        r = pg2.evaluate("""() => {
          const sec = document.getElementById('manual');
          const it = [...sec.querySelectorAll('.op-item')].filter(x => x.textContent.indexOf('📍 내 위치') >= 0)[0];
          const k = it ? it.querySelector('kbd') : null;
          const t = it ? it.querySelector('.op-txt span') : null;
          const kr = k ? k.getBoundingClientRect() : null;
          const tr = t ? t.getBoundingClientRect() : null;
          return { over: Math.max(0, document.documentElement.scrollWidth - window.innerWidth),
                   kbd: kr ? [Math.round(kr.width), Math.round(kr.height)] : null,
                   desc: tr ? [Math.round(tr.width), Math.round(tr.height)] : null,
                   line: t ? getComputedStyle(t).lineHeight : null,
                   fs: t ? getComputedStyle(t).fontSize : null };
        }""")
        ok('B %dpx — 배지 %s · 설명 %s · 넘침 %dpx · 오류 %d'
           % (w, r['kbd'], r['desc'], r['over'], len(e2)),
           bool(r['kbd'] and r['kbd'][0] > 30 and r['kbd'][1] > 10)
           and bool(r['desc'] and r['desc'][0] > 80 and r['desc'][1] > 10)
           and r['over'] == 0 and not e2, dict(r, errs=e2[:2]))
        c2.close()

    ok('B4 #manual 콘솔 오류 0', not errs, errs[:3])
    ctx.close()

    # ---------------------------------------------------------------- C 버전·캐시
    app = (ROOT / 'app.js').read_text(encoding='utf-8')
    sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
    ok('C1 app.js — APP_PATCH %d' % _p, bool(re.search(r"const APP_PATCH = '%d'" % _p, app)), '')
    ok('C2 sw.js — VERSION %s' % SWV, ("var VERSION = '%s'" % SWV) in sw, '')
    for name in ('index.html', 'mobile.html', 'desktop.html', '패럴랙스지도.html'):
        doc = (ROOT / name).read_text(encoding='utf-8')
        ok('C3 %s — 「%s」 · 「📍 내 위치」 항목 포함 · op-item 26' % (name, VER),
           VER in doc and '📍 내 위치' in doc and doc.count('class="op-item"') == 26, '')
    ok('C4 index.html 정적 표기 v3.102 (build.py 동기화)', 'id="appVer"' in (ROOT / 'index.html').read_text(encoding='utf-8'), '')

    # ---------------------------------------------------------------- D 실서버
    if BASE_ARG:
        for path in ('mobile.html', 'desktop.html'):
            try:
                with urllib.request.urlopen(BASE_ARG + '/' + path, timeout=30) as r:
                    doc = r.read().decode('utf-8', 'replace')
                code = r.getcode()
            except Exception as e:      # noqa: BLE001
                doc, code = '', str(e)
            ok('D %s/%s — HTTP 200 · %s · 새 항목' % (BASE_ARG, path, VER),
               code == 200 and VER in doc and '📍 내 위치' in doc, code)
        try:
            with urllib.request.urlopen(BASE_ARG + '/sw.js', timeout=30) as r:
                swt = r.read().decode('utf-8', 'replace')
            code = r.getcode()
        except Exception as e:          # noqa: BLE001
            swt, code = '', str(e)
        ok('D sw.js — ' + SWV, code == 200 and ("var VERSION = '%s'" % SWV) in swt, code)

    br.close()
    if srv:
        srv.shutdown()

print()
passed = sum(1 for r in T.RES if r['ok'])
print('%d/%d PASS' % (passed, len(T.RES)))
sys.exit(0 if passed == len(T.RES) else 1)
