#!/usr/bin/env python3
"""별너울 도감 퀴즈 v2 검증 — 문제 범위 × 난이도 분리 · 색다른 유형 · 기록 · 도감/조준 연결.

  LD_LIBRARY_PATH=/workspace/tmp/pwlibs python3 tools/test_quiz_v2.py
  LD_LIBRARY_PATH=/workspace/tmp/pwlibs python3 tools/test_quiz_v2.py https://parallax-kr.vercel.app/q.html

기본은 로컬 `mobile.html` 을 임시 http 서버로 띄워 검사합니다.
"""
import functools
import http.server
import json
import os
import pathlib
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = '/workspace/astronomy-site'
PORT = 8841
SHOTS = pathlib.Path('/workspace/tmp/shots/quiz-v2')
SHOTS.mkdir(parents=True, exist_ok=True)

FAIL = []
PASS = []


def check(cond, msg):
    (PASS if cond else FAIL).append(msg)
    print(('  ok  ' if cond else '  FAIL') + ' ' + msg)


def serve():
    Handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    Handler.log_message = lambda *a, **k: None

    class Srv(socketserver.ThreadingTCPServer):
        allow_reuse_address = True
        daemon_threads = True

    httpd = Srv(('127.0.0.1', PORT), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return 'http://127.0.0.1:%d' % PORT


def dismiss_welcome(page):
    # 첫 방문 안내(#bwWelcome)는 도입화면이 사라진 뒤 뜹니다 — 미리 '본 적 있음'으로 표시합니다.
    page.evaluate("() => { try { localStorage.setItem('bw.welcome.seen', '1'); } catch (e) {} }")
    page.wait_for_timeout(1600)
    page.evaluate("""() => {
      const w = document.querySelector('#bwWelcome');
      if (w) { w.hidden = true; w.remove(); }
      document.body.style.overflow = '';
    }""")
    page.wait_for_timeout(120)


def open_quiz(page, base, pagefile='mobile.html'):
    page.goto('%s/%s' % (base, pagefile), wait_until='load')
    page.wait_for_timeout(1200)
    dismiss_welcome(page)
    page.evaluate("location.hash = '#catalog'")
    page.wait_for_timeout(400)
    page.click('[data-cat-tab="quiz"]')
    page.wait_for_timeout(400)


def set_combo(page, scope, level):
    page.click('.quiz-scopes [data-scope="%d"]' % scope)
    page.wait_for_timeout(120)
    page.click('.quiz-diffs [data-level="%d"]' % level)
    page.wait_for_timeout(120)


def play(page, correct=True):
    """출제된 문제 수만큼 풀고 문제 유형 목록을 돌려줍니다."""
    kinds = []
    page.click('#quizStart')
    page.wait_for_timeout(400)
    total = page.evaluate("() => window.ByeolQuiz.state.qs.length")
    for _ in range(total):
        info = page.evaluate("""() => {
          const st = window.ByeolQuiz.state;
          const q = st.qs[st.i];
          return {kind:q.kind, answer:q.answer, choices:q.choices, total:st.qs.length};
        }""")
        kinds.append(info['kind'])
        idx = info['choices'].index(info['answer']) if correct else (
            0 if info['choices'][0] != info['answer'] else 1)
        page.locator('.quiz-opt').nth(idx).click()
        page.wait_for_timeout(80)
        page.click('#qfNext')
        page.wait_for_timeout(160)
    return kinds


def overflow(page):
    return page.evaluate("""() => {
      const d = document.documentElement;
      const bad = [];
      document.querySelectorAll('#quizShell *').forEach(el => {
        const r = el.getBoundingClientRect();
        if (r.width && (r.right > d.clientWidth + 1 || r.left < -1)) bad.push([el.className, Math.round(r.left), Math.round(r.right)]);
      });
      return {scrollW: d.scrollWidth, clientW: d.clientWidth, bad: bad.slice(0, 5)};
    }""")


def main():
    base = serve()
    pagefile = 'mobile.html'
    if len(sys.argv) > 1 and sys.argv[1].startswith('http'):
        base = sys.argv[1].rstrip('/')
        pagefile = ''
        if base.endswith('.html'):
            base, pagefile = base.rsplit('/', 1)

    errors = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
        page = ctx.new_page()
        page.on('console', lambda m: errors.append('console:' + m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errors.append('pageerror:' + str(e)))

        print('== 1. 범위·난이도 선택 UI ==')
        open_quiz(page, base, pagefile or 'mobile.html')
        check(page.eval_on_selector_all('.quiz-scopes .quiz-level', 'e=>e.length') == 3, '문제 범위 버튼 3개')
        check(page.eval_on_selector_all('.quiz-diffs .quiz-level', 'e=>e.length') == 3, '문제 난이도 버튼 3개')
        labels = page.eval_on_selector_all('.quiz-scopes .quiz-level b', 'e=>e.map(x=>x.textContent)')
        check(labels == ['대표 도감', '도감 + 88별자리', '전체 도감'], '범위 이름 3종: ' + ' / '.join(labels))
        dl = page.eval_on_selector_all('.quiz-diffs .quiz-level b', 'e=>e.map(x=>x.textContent)')
        check(dl == ['쉬움', '보통', '어려움'], '난이도 이름 3종: ' + ' / '.join(dl))
        act = page.evaluate("""() => ({
          scope: document.querySelector('.quiz-scopes .is-active b').textContent,
          level: document.querySelector('.quiz-diffs .is-active b').textContent,
          pressed: [document.querySelector('.quiz-scopes .is-active').getAttribute('aria-pressed'),
                    document.querySelector('.quiz-diffs .is-active').getAttribute('aria-pressed')],
          best: document.querySelector('#quizBest').textContent })""")
        check(act['scope'] == '대표 도감' and act['level'] == '쉬움', '기본 선택 = 대표 도감 · 쉬움')
        check(act['pressed'] == ['true', 'true'], 'aria-pressed 동기화')
        check('대표 도감 · 쉬움' in act['best'], '최고 기록 줄이 현재 조합을 알려 줌')

        set_combo(page, 3, 3)
        act2 = page.evaluate("""() => ({
          scope: document.querySelector('.quiz-scopes .is-active b').textContent,
          level: document.querySelector('.quiz-diffs .is-active b').textContent,
          best: document.querySelector('#quizBest').textContent,
          how: document.querySelector('.quiz-how-title').textContent })""")
        check(act2['scope'] == '전체 도감' and act2['level'] == '어려움', '전체 도감 · 어려움 선택 반영')
        check('전체 도감 · 어려움' in act2['best'], '최고 기록 줄이 조합별로 바뀜')
        check('어려움' in act2['how'], '유형 안내가 난이도에 따라 바뀜')
        check(page.eval_on_selector_all('.quiz-how li', 'e=>e.length') >= 6, '어려움 유형 안내 6종 이상')
        page.screenshot(path=str(SHOTS / 'intro-390.png'))
        ov = overflow(page)
        check(ov['scrollW'] <= ov['clientW'] + 1 and not ov['bad'], '인트로 390px 가로 넘침 0 (%s/%s)' % (ov['scrollW'], ov['clientW']))

        print('== 2. 9개 조합 전부 기본 문제 수 완주 · 조합별 최고 기록 ==')
        TOTAL = page.evaluate("() => window.ByeolQuiz.state.total")
        check(TOTAL == 10, '기본 문제 수 10문제 (v2: 5·10·20·50·100 선택)')
        combos = [(s, l) for s in (1, 2, 3) for l in (1, 2, 3)]
        combo_kinds = {}
        for s, l in combos:
            set_combo(page, s, l)
            kinds = play(page, correct=True)
            combo_kinds['%d:%d' % (s, l)] = kinds
            done = page.evaluate("""() => ({
              score: document.querySelector('.quiz-scorebig b').textContent,
              ctx: document.querySelector('.quiz-ctx-line').textContent,
              best: (document.querySelector('.quiz-best') || {}).textContent || '',
              newrec: !!document.querySelector('.quiz-new') })""")
            check(len(kinds) == TOTAL and done['score'] == str(TOTAL),
                  '범위%d·난이도%d — %d문제 전부 정답 (점수 %s)' % (s, l, TOTAL, done['score']))
            check(done['newrec'] or ('%d / %d' % (TOTAL, TOTAL)) in done['best'],
                  '범위%d·난이도%d — 최고 기록 %d/%d 저장 표시' % (s, l, TOTAL, TOTAL))
            if (s, l) == (3, 3):
                page.screenshot(path=str(SHOTS / 'done-3-3-390.png'))
            page.click('#quizOther')
            page.wait_for_timeout(250)

        stored = page.evaluate("() => JSON.parse(localStorage.getItem('bw.quiz.best') || '{}')")
        keys = sorted([k for k in stored if k.count(':') == 2])
        want = sorted(['%d:%d:%d' % (a, b2, TOTAL) for a in (1, 2, 3) for b2 in (1, 2, 3)])
        check(keys == want, 'localStorage bw.quiz.best — 범위:난이도:문제수 9개 키: ' + ','.join(keys))
        check(all(stored.get(k) == TOTAL for k in keys), '조합별로 %d점이 따로 저장됨' % TOTAL)

        print('== 3. 난이도별 유형 구성 ==')
        for combo in ('1:1', '1:2', '1:3', '3:1', '3:2', '3:3'):
            kinds = combo_kinds[combo]
            u = sorted(set(kinds))
            print('   %s → %s' % (combo, ','.join(kinds)))
            check(len(u) >= 4, '%s 유형 다양성 %d종' % (combo, len(u)))
        hard = set(combo_kinds['3:3'])
        need = {'cat', 'ratio', 'dim', 'dec', 'season', 'pair', 'conarea'}
        check(need <= hard, '전체 도감·어려움에 색다른 유형 출제: ' + ','.join(sorted(need & hard)))
        check(set(combo_kinds['1:1']) <= {'brief', 'type', 'con', 'mag'}, '쉬움은 기본 4유형만')
        check('cat' in combo_kinds['1:2'] or 'oddcon' in combo_kinds['1:2'], '보통은 중급 유형 포함')

        print('== 4. 결과 화면 — 도감 · 조준 · 별자리 연결 ==')
        # 일부러 틀려서 '다시 볼 천체' 목록과 연결 버튼을 만듭니다.
        page.evaluate("localStorage.removeItem('bw.quiz.stage')")
        # 전체 도감(3) × 보통(2) — 대표 카드·전체 도감·별자리 문제가 섞입니다.
        set_combo(page, 3, 2)
        page.click('#quizStart')
        page.wait_for_timeout(350)
        targets = {}
        for _ in range(page.evaluate("() => window.ByeolQuiz.state.qs.length")):
            info = page.evaluate("""() => {
              const st = window.ByeolQuiz.state, q = st.qs[st.i];
              return {kind:q.kind, answer:q.answer, choices:q.choices,
                      id:q.obj && q.obj.id || null, wide:q.obj && q.obj.wide || null,
                      con:q.obj && q.obj.conAbbr || null, name:q.obj && q.obj.name};
            }""")
            if info['id'] and 'catalog' not in targets: targets['catalog'] = info['name']
            if info['wide'] and not info['id'] and 'wide' not in targets: targets['wide'] = info['name']
            if info['con'] and 'con' not in targets: targets['con'] = info['con']
            idx = 0 if info['choices'][0] != info['answer'] else 1
            page.locator('.quiz-opt').nth(idx).click()
            page.wait_for_timeout(70)
            page.click('#qfNext')
            page.wait_for_timeout(150)
        check(len(targets) >= 2, '연결 대상 확보: ' + json.dumps(targets, ensure_ascii=False))
        page.screenshot(path=str(SHOTS / 'done-wrong-390.png'))
        wrong_items = page.eval_on_selector_all('.quiz-wrong li', 'e=>e.length')
        check(wrong_items >= 6, '틀린 천체 목록 %d건' % wrong_items)

        # 별자리 카드 열기
        if page.eval_on_selector_all('[data-con-open]', 'e=>e.length'):
            abbr = page.get_attribute('[data-con-open]', 'data-con-open')
            page.click('[data-con-open]')
            page.wait_for_timeout(900)
            vis = page.evaluate("() => !document.querySelector('#modal').hidden")
            title = page.evaluate("() => document.querySelector('#modalTitle').textContent")
            check(vis and title.endswith('자리'), '별자리 카드 열림 — %s (%s)' % (title, abbr))
            page.screenshot(path=str(SHOTS / 'constellation-card.png'))
            page.evaluate("() => { document.querySelector('#modal').hidden = true; document.body.style.overflow=''; }")
            page.wait_for_timeout(200)

        # 전체 도감 항목 카드 (#spaceModal)
        if page.eval_on_selector_all('[data-open-wide]', 'e=>e.length'):
            page.click('[data-open-wide]')
            page.wait_for_timeout(1400)
            sm = page.evaluate("""() => {
              const m = document.querySelector('#spaceModal');
              return {vis: !!m && !m.hidden, title: (document.querySelector('#smTitle')||{}).textContent,
                      kind: (document.querySelector('#smKind')||{}).textContent};
            }""")
            check(sm['vis'], '전체 도감 항목 카드 열림 (data-open-wide) — %s / %s' % (sm['title'], sm['kind']))
            page.screenshot(path=str(SHOTS / 'wide-card.png'))
            page.click('.sm-close')
            page.wait_for_timeout(300)
        elif page.eval_on_selector_all('[data-open]', 'e=>e.length'):
            page.click('[data-open]')
            page.wait_for_timeout(900)
            check(page.evaluate("() => !document.querySelector('#modal').hidden"), '대표 도감 카드 열림 (data-open)')
        else:
            check(False, '도감 연결 버튼이 없음')

        # 🎯 조준 — 결과 화면 버튼이 라이브 하늘로 이어지는지
        page.evaluate("() => { ['#modal','#spaceModal'].forEach(s=>{const m=document.querySelector(s); if(m) m.hidden=true;}); document.body.classList.remove('space-lock'); document.body.style.overflow=''; }")
        page.wait_for_timeout(200)
        sel = '[data-aim-radec]' if page.eval_on_selector_all('[data-aim-radec]', 'e=>e.length') else (
            '[data-aim]' if page.eval_on_selector_all('[data-aim]', 'e=>e.length') else '[data-con-aim]')
        clicked = ''
        if page.eval_on_selector_all(sel, 'e=>e.length'):
            clicked = page.get_attribute(sel, 'data-name') or page.get_attribute(sel, 'data-aim') or page.get_attribute(sel, 'data-con-aim')
            page.click(sel)
            page.wait_for_timeout(1100)
            live = page.evaluate("""() => {
              const sec = document.querySelector('[data-view=\"live\"]');
              return {vis: sec ? !sec.hidden : null,
                      screen: document.body.getAttribute('data-screen')};
            }""")
            check(live['vis'] is True, '🎯 조준 → 라이브 하늘 화면 (%s, 화면=%s)' % (clicked, live['screen']))
            page.screenshot(path=str(SHOTS / 'aim-live-390.png'))
            page.evaluate("location.hash = '#catalog'")
            page.wait_for_timeout(400)

        print('== 5. 320px · 1280px 넘침 · 콘솔 ==')
        page.evaluate("() => { ['#modal','#spaceModal'].forEach(s=>{const m=document.querySelector(s); if(m) m.hidden=true;}); document.body.style.overflow=''; document.body.classList.remove('space-lock'); }")
        page.set_viewport_size({'width': 320, 'height': 568})
        page.evaluate("location.hash = '#catalog'")
        page.wait_for_timeout(300)
        page.evaluate("() => { const s=document.querySelector('#quizShell'); if (window.ByeolQuiz) ByeolQuiz.start(); }")
        page.wait_for_timeout(300)
        ov = overflow(page)
        check(ov['scrollW'] <= ov['clientW'] + 1 and not ov['bad'], '320px 문제 화면 가로 넘침 0 (%s/%s)' % (ov['scrollW'], ov['clientW']))
        page.screenshot(path=str(SHOTS / 'question-320.png'))
        page.evaluate("() => { if (window.ByeolQuiz) ByeolQuiz.start(); }")
        page.wait_for_timeout(200)
        qov = overflow(page)
        check(qov['scrollW'] <= qov['clientW'] + 1 and not qov['bad'], '320px 두 번째 문제도 넘침 0')

        desk = ctx.new_page()
        desk.on('console', lambda m: errors.append('console:' + m.text) if m.type == 'error' else None)
        desk.on('pageerror', lambda e: errors.append('pageerror:' + str(e)))
        desk.set_viewport_size({'width': 1280, 'height': 800})
        desk.goto('%s/desktop.html' % base, wait_until='load')
        desk.wait_for_timeout(1200)
        dismiss_welcome(desk)
        desk.evaluate("location.hash = '#catalog'")
        desk.wait_for_timeout(400)
        desk.click('[data-cat-tab="quiz"]')
        desk.wait_for_timeout(400)
        desk.screenshot(path=str(SHOTS / 'intro-1280.png'))
        dov = overflow(desk)
        check(dov['scrollW'] <= dov['clientW'] + 1 and not dov['bad'], '1280px 인트로 넘침 0 (%s/%s)' % (dov['scrollW'], dov['clientW']))
        desk.click('[data-scope="3"]')
        desk.click('[data-level="3"]')
        desk.click('#quizStart')
        desk.wait_for_timeout(300)
        desk.screenshot(path=str(SHOTS / 'question-1280.png'))
        dov2 = overflow(desk)
        check(dov2['scrollW'] <= dov2['clientW'] + 1 and not dov2['bad'], '1280px 문제 화면 넘침 0')

        print('== 6. 단일 파일판 ==')
        single = ctx.new_page()
        single.on('console', lambda m: errors.append('console:' + m.text) if m.type == 'error' else None)
        single.on('pageerror', lambda e: errors.append('pageerror:' + str(e)))
        single.set_viewport_size({'width': 390, 'height': 844})
        single.goto('%s/별너울지도.html' % base, wait_until='load')
        single.wait_for_timeout(1500)
        dismiss_welcome(single)
        single.evaluate("location.hash = '#catalog'")
        single.wait_for_timeout(400)
        single.click('[data-cat-tab="quiz"]')
        single.wait_for_timeout(400)
        single.click('.quiz-scopes [data-scope="3"]')
        single.click('.quiz-diffs [data-level="3"]')
        kinds = play(single, correct=True)
        check(len(kinds) == 10 and len(set(kinds)) >= 5, '단일 파일판 어려움 10문제 (%d종 유형)' % len(set(kinds)))
        single.screenshot(path=str(SHOTS / 'single-done-390.png'))

        print('== 6. 문제 수 선택 (5 · 10 · 20 · 50 · 100) ==')
        page.set_viewport_size({'width': 390, 'height': 844})
        open_quiz(page, base, pagefile or 'mobile.html')
        if not page.eval_on_selector_all('.quiz-count', 'e=>e.length'):
            if page.eval_on_selector_all('#quizOther', 'e=>e.length'):
                page.click('#quizOther')
                page.wait_for_timeout(400)
        chips = page.eval_on_selector_all('.quiz-count', 'e=>e.map(x=>x.textContent.trim())')
        check(chips == ['5문제', '10문제', '20문제', '50문제', '100문제'], '문제 수 칩 5종: ' + ' / '.join(chips))
        for n in (5, 20, 50, 100):
            page.click('.quiz-count[data-count=\"%d\"]' % n)
            page.wait_for_timeout(150)
            page.click('#quizStart')
            page.wait_for_timeout(400)
            got = page.evaluate("""() => {
              const st = window.ByeolQuiz.state;
              return {n: st.qs.length, uniq: new Set(st.qs.map(q => q.key)).size,
                      prog: (document.querySelector('.quiz-step') || {}).textContent || ''};
            }""")
            check(got['n'] == n and got['uniq'] == n,
                  '%d문제 선택 — 실제 %d문제(중복 없음) %s' % (n, n, '' if got['n'] == n and got['uniq'] == n else got))
            check(('1 / %d' % n) in got['prog'].replace('문제 ', ''),
                  '%d문제 — 진행 표시 1 / %d (%s)' % (n, n, got['prog']))
            kinds2 = []
            for _ in range(n):
                info = page.evaluate("""() => {
                  const st = window.ByeolQuiz.state, q = st.qs[st.i];
                  return {kind: q.kind, answer: q.answer, choices: q.choices};
                }""")
                kinds2.append(info['kind'])
                idx = info['choices'].index(info['answer'])
                page.locator('.quiz-opt').nth(idx).click()
                page.wait_for_timeout(60)
                page.click('#qfNext')
                page.wait_for_timeout(120)
            done2 = page.evaluate("""() => (document.querySelector('.quiz-scorebig') || {}).textContent || ''""")
            check(len(kinds2) == n and ('%d' % n) in done2,
                  '%d문제 — 끝까지 풀고 결과 %d점 만점 (%s)' % (n, n, done2))
            page.click('#quizOther')
            page.wait_for_timeout(250)
        dark = page.evaluate("""() => {
          const ov = document.documentElement.scrollWidth - document.documentElement.clientWidth;
          return {ov: ov, chips: [...document.querySelectorAll('.quiz-count')].map(b => Math.round(b.getBoundingClientRect().right))};
        }""")
        check(dark['ov'] == 0, '문제 수 칩 — 가로 넘침 0px (%s)' % dark)

        print('== 콘솔 오류 ==')
        real = [e for e in errors if 'favicon' not in e]
        check(not real, '콘솔 오류 0건' + (' — ' + str(real[:3]) if real else ''))
        b.close()

    print()
    print('통과 %d · 실패 %d' % (len(PASS), len(FAIL)))
    if FAIL:
        for f in FAIL:
            print('  ✗', f)
        sys.exit(1)
    print('ALL OK')


if __name__ == '__main__':
    main()
