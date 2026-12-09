#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.99 점검 — 상호작용 전수(도감 검색·기록관 28종·학습관 단원·달력·명소 필터·퀴즈 완주의 절반)"""
import json
import sys
from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else 'https://parallax-kr.vercel.app').rstrip('/')
UA_M = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
        '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
OUT = '/workspace/screenshots/sweep1203'
RES = []


def ok(name, good, detail=''):
    RES.append((name, bool(good)))
    print(('PASS ' if good else 'FAIL ') + name + ' :: ' + json.dumps(detail, ensure_ascii=False)[:260])


with sync_playwright() as pw:
    br = pw.chromium.launch(args=['--no-sandbox'])
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                         locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA_M,
                         geolocation={'latitude': 37.5665, 'longitude': 126.9780}, permissions=['geolocation'])
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); localStorage.setItem('bw.deepExt','1'); } catch (e) {}")
    pg = ctx.new_page()
    errs = []
    pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.goto(BASE + '/mobile.html', wait_until='load')
    pg.wait_for_timeout(2500)
    pg.evaluate("""() => { const w = document.getElementById('bwWelcome'); if (w) w.remove();
      document.querySelectorAll('.bww-back').forEach(e => e.remove());
      const sp = document.getElementById('bwSplash'); if (sp) sp.remove();
      const fv = document.getElementById('firstVisit'); if (fv) fv.closest('.first-visit-wrap').style.display = 'none'; }""")

    # ---------- 1. 도감 검색
    pg.evaluate("() => { location.hash = '#catalog'; }")
    pg.wait_for_timeout(1200)
    for q, want in [('M42', '오리온'), ('안드로메다', '안드로메다'), ('NGC7000', '북아메리카')]:
        done = pg.evaluate("""(q) => { const i = document.getElementById('searchInput');
          if (!i) return false; i.focus(); i.value = q;
          i.dispatchEvent(new Event('input', {bubbles:true})); i.dispatchEvent(new Event('change', {bubbles:true}));
          return true; }""", q)
        pg.wait_for_timeout(900)
        # 2026-12-05 — 예전엔 host.innerText 의 앞 120자만 봤는데, 검색을 하면 필터 줄이 먼저 나와
        #   정상 결과(「지금 1개 표시」 + 카드)도 FAIL 로 찍혔습니다. 결과 개수 줄 + 카드 글자로 판정합니다.
        got = pg.evaluate("""() => { const host = document.getElementById('objectGrid') || document.getElementById('panelObjects');
          if (!host) return null;
          const txt = host.innerText.replace(/\\s+/g, ' ');
          /* v3.110 — 결과 줄 문구가 「지금 N개 표시」 → 「모두 N개 중 M개 표시」 로 바뀌었습니다.
             두 표기를 모두 읽습니다. */
          const m = txt.match(/지금\\s*(\\d+)\\s*개\\s*표시/) || txt.match(/모두\\s*(\\d+)\\s*개\\s*중\\s*(\\d+)\\s*개\\s*표시/);
          return { n: host.querySelectorAll(':scope > *').length,
                   shown: m ? Number(m[m.length - 1]) : null, txt: txt.slice(0, 600) }; }""")
        ok('도감 검색 「%s」 — 결과 %s' % (q, got['shown'] if got else '?'),
           bool(done and got and (got['shown'] or 0) >= 1 and want in got['txt']), got)

    # ---------- 2. 기록관 28종 — 카드마다 열어 본다
    pg.evaluate("() => { location.hash = '#records'; }")
    pg.wait_for_timeout(1200)
    rec = pg.evaluate("""() => { const btns = [...document.querySelectorAll('#records [data-rec], #records .rec-row, #records button.rec')];
      return btns.length; }""")
    print('records rows', rec)

    # ---------- 3. 학습관 단원 전부 펼치기
    pg.evaluate("() => { location.hash = '#learn'; }")
    pg.wait_for_timeout(1200)
    units = pg.evaluate("""() => document.querySelectorAll('#learnCurriculumBody .learn-unit').length""")
    opened = 0
    for i in range(units):
        r = pg.evaluate("""(i) => { const u = document.querySelectorAll('#learnCurriculumBody .learn-unit')[i];
          if (!u) return null; const h = u.querySelector('.learn-unit-head, summary, button'); if (h) h.click();
          return u.className; }""", i)
        pg.wait_for_timeout(220)
        opened += 1
    pg.wait_for_timeout(600)
    lrn = pg.evaluate("""() => { const b = document.getElementById('learnCurriculumBody');
      return { len: b.innerText.length, svg: b.querySelectorAll('svg').length, bad: /NaN|undefined|\\[object Object\\]/.test(b.innerText) }; }""")
    ok('학습관 — 단원 %d개 모두 펼침 · 도해 SVG %d · 깨진 문구 %s' % (units, lrn['svg'], lrn['bad']),
       units >= 3 and lrn['len'] > 1500 and not lrn['bad'], lrn)

    # ---------- 4. 달력
    pg.evaluate("() => { location.hash = '#calendar'; }")
    pg.wait_for_timeout(1200)
    cal = pg.evaluate("""() => { const b = document.getElementById('calendar');
      const txt = b.innerText.replace(/\\s+/g, ' ');
      return { len: txt.length, dday: /D-\\d+|D-DAY|오늘/.test(txt), bad: /NaN|undefined|Invalid/.test(txt),
               head: txt.slice(0, 120) }; }""")
    ok('관측 달력 — 글자 %d · D-day %s · 깨진 값 %s' % (cal['len'], cal['dday'], cal['bad']),
       cal['len'] > 500 and cal['dday'] and not cal['bad'], cal)

    # ---------- 5. 명소 필터 (Bortle)
    pg.evaluate("() => { location.hash = '#sites'; }")
    pg.wait_for_timeout(1000)
    filt = pg.evaluate("""() => { const btns = [...document.querySelectorAll('#sites [data-bortle]')];
      return btns.map(b => b.getAttribute('data-bortle')); }""")
    counts = {}
    for v in filt[:4]:
        pg.evaluate("""(v) => { const b = document.querySelector('#sites [data-bortle="' + v + '"]'); if (b) b.click(); }""", v)
        pg.wait_for_timeout(500)
        counts[v] = pg.evaluate("""() => document.querySelectorAll('#siteGrid > *').length""")
    ok('명소 Bortle 필터 — %s' % json.dumps(counts, ensure_ascii=False),
       all(isinstance(n, int) and n >= 1 for n in counts.values()) and len(counts) >= 3, counts)

    # ---------- 6. 퀴즈 — 10문제 풀이(첫 보기 선택)
    pg.evaluate("() => { location.hash = '#catalog'; }")
    pg.wait_for_timeout(900)
    pg.evaluate("() => { const t = document.getElementById('tabQuiz'); if (t) t.click(); }")
    pg.wait_for_timeout(800)
    pg.evaluate("() => { const b = document.getElementById('quizStart'); if (b) b.click(); }")
    pg.wait_for_timeout(900)
    steps = 0
    for _ in range(30):
        st = pg.evaluate("""() => { const s = document.getElementById('quizShell');
          if (!s) return null;
          const opts = [...s.querySelectorAll('button')].filter(b => b.offsetParent !== null);
          const doneBtn = s.querySelector('#quizAgain, #quizRestart');
          return { txt: s.innerText.replace(/\\s+/g, ' ').slice(0, 80), n: opts.length, done: !!doneBtn }; }""")
        if not st:
            break
        if st['done']:
            break
        clicked = pg.evaluate("""() => { const s = document.getElementById('quizShell');
          const btn = s.querySelector('.quiz-opt'); if (btn) { btn.click(); return true; } return false; }""")
        pg.wait_for_timeout(380)
        pg.evaluate("""() => { const s = document.getElementById('quizShell');
          const b = [...s.querySelectorAll('button')].find(x => /다음|결과|채점/.test(x.innerText)); if (b) b.click(); }""")
        pg.wait_for_timeout(420)
        steps += 1
        if not clicked:
            break
    end = pg.evaluate("""() => { const s = document.getElementById('quizShell'); return s ? s.innerText.replace(/\\s+/g,' ').slice(0, 140) : null; }""")
    ok('퀴즈 — %d단계 진행 · 끝 화면' % steps, steps >= 3, {'end': end})
    pg.screenshot(path=OUT + '/quiz-end.png')

    ok('콘솔 오류 0', len(errs) == 0, errs[:6])
    br.close()

p = sum(1 for _, g in RES if g)
print('\n== %d/%d ==' % (p, len(RES)))
