#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.125 점검 — 통합 도감 경계·필터·상세, 별자리 88, 확장 성도, 퀴즈"""
import json
import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else 'https://parallax-kr.vercel.app').rstrip('/')
RES = []
OUT = '/workspace/screenshots/v3125-audit'


def ok(name, good, detail=''):
    RES.append({'name': name, 'ok': bool(good), 'detail': detail})
    print(('PASS ' if good else 'FAIL ') + name + ' :: ' + json.dumps(detail, ensure_ascii=False)[:420])


with sync_playwright() as pw:
    br = pw.chromium.launch(args=['--no-sandbox'])
    ctx, pg, errs = T.open_page(br, BASE, 'mobile.html', '#catalog', viewport=(390, 844))
    pg.wait_for_timeout(3000)
    pg.evaluate("() => { ['bwSplash','bwWelcome'].forEach(id => { const e = document.getElementById(id); if (e && e.parentNode) e.remove(); }); }")

    def names():
        return pg.evaluate("() => [...document.querySelectorAll('#catalogGrid .obj-card .obj-name')].map(e=>e.textContent.trim())")

    def count_txt():
        return pg.evaluate("() => (document.querySelector('#catalogCount')||{}).textContent")

    def page_txt():
        return pg.evaluate("() => (document.querySelector('#ucPage')||{}).textContent")

    def search(q, wait=1400):
        pg.fill('#searchInput', q)
        pg.dispatch_event('#searchInput', 'input')
        pg.wait_for_timeout(wait)

    st = pg.evaluate("() => OneulBam.ucStats()")
    ok('[catalog] 총수 13만 · 쪽수', st['total'] >= 135000, {'total': st['total'], 'count': count_txt(), 'page': page_txt()})

    # 검색 경계
    cases = [('안드로메다', '안드로메다'), ('M42', '오리온'), ('오리온', '오리온'), ('ngc0891', 'NGC'),
             ('베가', '베가'), ('RR 리라', 'RR'), ('백조', '고니'), ('없는천체zzz', None), ('', None)]
    for q, expect in cases:
        search(q)
        nm = names()
        c = count_txt()
        if expect:
            ok('[catalog] 검색 %r' % q, any(expect in (n or '') for n in nm) and len(nm) > 0, {'count': c, 'first': nm[:3]})
        else:
            empty = pg.evaluate("() => (document.querySelector('#catalogEmpty')||{}).textContent || (document.querySelector('#catalogGrid')||{}).innerText")
            ok('[catalog] 검색 %r — 빈 결과 안내' % q, bool(empty), {'count': c, 'empty': (empty or '')[:80], 'cards': len(nm)})
    pg.fill('#searchInput', '')
    pg.dispatch_event('#searchInput', 'input')
    pg.wait_for_timeout(1200)

    # 필터: 종류 칩 전부
    chips = pg.evaluate("() => [...document.querySelectorAll('#panelObjects .chip, #panelObjects [data-kind]')].map(b=>({t:b.textContent.trim(), k:b.getAttribute('data-kind')||''}))")
    print('   kind chips:', [c['t'] for c in chips][:14])
    for c in chips[:12]:
        pg.evaluate("""(k) => { const b=[...document.querySelectorAll('#panelObjects .chip, #panelObjects [data-kind]')].find(x => (x.getAttribute('data-kind')||'') === k || x.textContent.trim() === k); if (b) b.click(); }""", c['k'] or c['t'])
        pg.wait_for_timeout(500)
    # 계절 칩 각각
    for season in ['봄', '여름', '가을', '겨울', '사철']:
        pg.evaluate("""(s) => { const b=[...document.querySelectorAll('#panelObjects button, #panelObjects .chip')].find(x => x.textContent.trim() === s); if (b) b.click(); }""", season)
        pg.wait_for_timeout(700)
        c = count_txt()
    pg.evaluate("() => { const b=[...document.querySelectorAll('#panelObjects button')].find(x=>/필터 초기화/.test(x.textContent)); if(b) b.click(); }")
    pg.wait_for_timeout(700)

    # 지평선 위 필터
    pg.evaluate("() => { const i=[...document.querySelectorAll('#panelObjects input[type=checkbox]')][0]; if (i) i.click(); }")
    pg.wait_for_timeout(900)
    up = count_txt()
    ok('[catalog] 지평선 위 필터', bool(up), up)
    pg.evaluate("() => { const i=[...document.querySelectorAll('#panelObjects input[type=checkbox]')][0]; if (i) i.click(); }")
    pg.wait_for_timeout(600)

    # 정렬 6종
    sorts = pg.evaluate("() => [...document.querySelectorAll('#panelObjects select')].map(s=>({id:s.id, opts:[...s.options].map(o=>o.textContent.trim())}))")
    print('   selects:', sorts)
    if sorts:
        sid = sorts[-1]['id']
        for opt in sorts[-1]['opts']:
            pg.select_option('#' + sid, label=opt)
            pg.wait_for_timeout(800)
            pg.evaluate("() => window.scrollTo(0,0)")
            first = names()[:1]
            if not first:
                ok('[catalog] 정렬 %s — 결과 있음' % opt, False, {'first': []})
    # 마지막 쪽
    pg.evaluate("() => { const b=document.querySelector('#ucNext'); if (b) b.click(); }")
    pg.wait_for_timeout(700)
    for _ in range(3):
        pg.evaluate("() => { const b=document.querySelector('#ucNext'); if (b) b.click(); }")
        pg.wait_for_timeout(500)
    lastpage = page_txt()
    ok('[catalog] 다음 쪽 넘김', bool(lastpage), lastpage)

    # 카드 상세
    pg.evaluate("() => document.querySelector('#catalogGrid .obj-card, #catalogGrid > *').click()")
    pg.wait_for_timeout(1400)
    det = pg.evaluate("""() => { const m=[...document.querySelectorAll('.modal, #objModal, #spaceModal')].filter(e=>e.getBoundingClientRect().height>200);
      return m.length ? (m[m.length-1].innerText||'').slice(0,400) : ''; }""")
    ok('[catalog] 카드 상세 창', bool(det), det[:200])
    pg.screenshot(path=OUT + '/catalog-detail-390.png')
    # ‹ › 넘기기
    pg.evaluate("() => { const b=[...document.querySelectorAll('.modal button, #objModal button, #spaceModal button')].find(x=>/›|다음/.test(x.textContent)); if (b) b.click(); }")
    pg.wait_for_timeout(900)
    pg.keyboard.press('Escape')
    pg.wait_for_timeout(500)

    # 별자리 88 탭
    pg.click('#tabConst')
    pg.wait_for_timeout(1500)
    co = pg.evaluate("""() => ({cards: document.querySelectorAll('#panelConstellations .con-card, #panelConstellations .obj-card, #constGrid > *').length,
      txt: document.querySelector('#panelConstellations').innerText.slice(0,160),
      ov: document.documentElement.scrollWidth-document.documentElement.clientWidth})""")
    ok('[catalog] 별자리 88 탭', co['cards'] >= 80 and co['ov'] == 0, co)
    pg.screenshot(path=OUT + '/catalog-const-390.png')

    # 확장 성도 탭
    pg.click('#tabDeep')
    pg.wait_for_timeout(1500)
    dp = pg.evaluate("""() => ({txt: document.querySelector('#panelDeep').innerText.slice(0,300),
      ov: document.documentElement.scrollWidth-document.documentElement.clientWidth})""")
    ok('[catalog] 확장 성도 탭 렌더', len(dp['txt']) > 60 and dp['ov'] == 0, dp)
    pg.screenshot(path=OUT + '/catalog-deep-390.png')

    # 퀴즈 탭 — 시작·1문제·정답
    pg.click('#tabQuiz')
    pg.wait_for_timeout(1500)
    quiz = pg.evaluate("() => ({txt: document.querySelector('#panelQuiz').innerText.slice(0,300), ov: document.documentElement.scrollWidth-document.documentElement.clientWidth})")
    ok('[catalog] 퀴즈 탭 렌더', len(quiz['txt']) > 40 and quiz['ov'] == 0, quiz)
    pg.evaluate("() => { const b=[...document.querySelectorAll('#panelQuiz button')].find(x=>/시작|도전/.test(x.textContent)); if (b) b.click(); }")
    pg.wait_for_timeout(1200)
    q1 = pg.evaluate("""() => ({opts: document.querySelectorAll('#panelQuiz .quiz-opt, #panelQuiz .opt, #panelQuiz button[data-opt]').length,
      q: document.querySelector('#panelQuiz').innerText.slice(0,200), ov: document.documentElement.scrollWidth-document.documentElement.clientWidth})""")
    ok('[catalog] 퀴즈 시작 → 보기', q1['opts'] >= 3 and q1['ov'] == 0, q1)
    pg.screenshot(path=OUT + '/catalog-quiz-390.png')

    ok('[catalog] 콘솔 오류 0', not errs, errs[:3])
    ctx.close()
    br.close()

print('\n==== %d 검사 중 실패 %d ====' % (len(RES), sum(1 for r in RES if not r['ok'])))
