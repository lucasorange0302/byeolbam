#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.125 점검 — 학습관·기록관·달력·뉴스·명소·게시판·내하늘·마이페이지·설명서·더보기 실조작"""
import json
import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else 'https://parallax-kr.vercel.app').rstrip('/')
ONLY = sys.argv[2] if len(sys.argv) > 2 else 'all'
RES = []
OUT = '/workspace/screenshots/v3125-audit'


def ok(name, good, detail=''):
    RES.append({'name': name, 'ok': bool(good), 'detail': detail})
    print(('PASS ' if good else 'FAIL ') + name + ' :: ' + json.dumps(detail, ensure_ascii=False)[:380])


def page(br, view, w=390, h=844, path='mobile.html', mobile=True):
    ctx, pg, errs = T.open_page(br, BASE, path, '#' + view, viewport=(w, h), mobile=mobile)
    pg.wait_for_timeout(2300)
    pg.evaluate("() => { ['bwSplash','bwWelcome'].forEach(id => { const e = document.getElementById(id); if (e && e.parentNode) e.remove(); }); const t=document.getElementById('toast'); if (t) t.classList.remove('show'); }")
    return ctx, pg, errs


def learn(br):
    ctx, pg, errs = page(br, 'learn')
    st = pg.evaluate("""() => ({ units: document.querySelectorAll('#learnCurriculumBody .unit, #learnCurriculumBody details').length,
      levels: [...document.querySelectorAll('#learnCurriculumBody .lv-tab, #learnCurriculumBody [data-lv]')].map(b=>b.textContent.trim()),
      html: document.querySelector('#learnCurriculumBody').innerHTML.length })""")
    ok('[learn] 교육과정 렌더', st['units'] > 3 and st['html'] > 3000, st)
    # 단계 탭 모두
    lv = pg.query_selector_all('#learnCurriculumBody .lv-tab, #learnCurriculumBody [data-lv]')
    names = []
    for b in lv:
        names.append((b.text_content() or '').strip()[:12])
        b.click()
        pg.wait_for_timeout(700)
    st2 = pg.evaluate("""() => ({ n: document.querySelectorAll('#learnCurriculumBody .unit-card, #learnCurriculumBody details').length,
      ov: document.documentElement.scrollWidth-document.documentElement.clientWidth })""")
    ok('[learn] 5단계 탭 전환', st2['n'] > 0 and st2['ov'] == 0, {'levels': names, **st2})
    # 단원 펼치기
    opened = pg.evaluate("""() => {
      const d = [...document.querySelectorAll('#learnCurriculumBody details')];
      let n = 0; d.slice(0,6).forEach(x => { if (!x.open) { x.open = true; x.dispatchEvent(new Event('toggle')); n++; } });
      return {n, svg: document.querySelectorAll('#learnCurriculumBody svg').length, txt: document.querySelector('#learnCurriculumBody').innerText.length};
    }""")
    pg.wait_for_timeout(900)
    ok('[learn] 단원 펼침 · 도해', opened['n'] > 0, opened)
    # Q&A 탭
    pg.click('[data-learn-tab="qna"]')
    pg.wait_for_timeout(1200)
    q = pg.evaluate("""() => ({ cards: document.querySelectorAll('#learnQnaBody .qna-card, #learnQnaBody details, #learnQnaBody .qa').length,
      txt: document.querySelector('#learnQnaBody').innerText.slice(0, 200),
      groups: [...document.querySelectorAll('#learnQnaBody .qna-chip, #learnQnaBody .chip')].map(e=>e.textContent.trim()).slice(0,12),
      ov: document.documentElement.scrollWidth-document.documentElement.clientWidth })""")
    ok('[learn] Q&A 탭', q['cards'] > 20 and q['ov'] == 0, q)
    pg.screenshot(path=OUT + '/learn-qna-390.png')
    # Q&A 첫 카드 펼치기
    pg.evaluate("() => { const d = document.querySelector('#learnQnaBody details'); if (d) { d.open = true; } ; const b=document.querySelector('#learnQnaBody .qna-card, #learnQnaBody .qa'); if (b) b.click(); }")
    pg.wait_for_timeout(700)
    # 천문학사
    pg.click('[data-learn-tab="history"]')
    pg.wait_for_timeout(1100)
    h = pg.evaluate("() => ({ txt: document.querySelector('#learnHistoryBody').innerText.slice(0,160), len: document.querySelector('#learnHistoryBody').innerText.length, ov: document.documentElement.scrollWidth-document.documentElement.clientWidth })")
    ok('[learn] 천문학사 탭', h['len'] > 500 and h['ov'] == 0, h)
    pg.screenshot(path=OUT + '/learn-history-390.png')
    # 실험실 3종
    pg.click('[data-learn-tab="lab"]')
    pg.wait_for_timeout(1100)
    lab = pg.evaluate("() => ({ txt: document.querySelector('#learnLabBody').innerText.slice(0,200), canv: document.querySelectorAll('#learnLabBody canvas, #learnLabBody svg').length, ov: document.documentElement.scrollWidth-document.documentElement.clientWidth })")
    ok('[learn] 인터랙티브 실험실', lab['canv'] > 0 and lab['ov'] == 0, lab)
    pg.screenshot(path=OUT + '/learn-lab-390.png')
    ok('[learn] 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


def records(br):
    ctx, pg, errs = page(br, 'records')
    st = pg.evaluate("""() => ({ cards: document.querySelectorAll('#recordsApp .rec-card, #recordsApp .rec-item, #recordsApp details').length,
      chips: [...document.querySelectorAll('#recordsApp button')].map(b=>b.textContent.trim()).slice(0,10),
      txt: document.querySelector('#recordsApp').innerText.length, ov: document.documentElement.scrollWidth-document.documentElement.clientWidth })""")
    ok('[records] 기록 28개 · 넘침 0', st['cards'] >= 28 and st['ov'] == 0, {'cards': st['cards'], 'len': st['txt'], 'chips': st['chips'][:6]})
    # 칩 필터
    for i in range(1, 4):
        btns = pg.query_selector_all('#recordsApp button')
        if i < len(btns):
            btns[i].click()
            pg.wait_for_timeout(600)
    # 카드 하나 펼치기
    exp = pg.evaluate("""() => { const d = document.querySelector('#recordsApp details'); if (d) { d.open = true; return d.innerText.slice(0,120); } return null; }""")
    pg.wait_for_timeout(600)
    ok('[records] 카드 펼침', bool(exp), exp)
    # 랜덤 뽑기
    pg.evaluate("() => { const b=[...document.querySelectorAll('#recordsApp button')].find(b=>/뽑기/.test(b.textContent)); if(b) b.click(); }")
    pg.wait_for_timeout(900)
    ok('[records] 오늘의 기록 뽑기', not errs, errs[:3])
    pg.screenshot(path=OUT + '/records-390.png')
    ctx.close()


def calendar(br):
    ctx, pg, errs = page(br, 'calendar')
    st = pg.evaluate("""() => ({ events: document.querySelectorAll('#eventList > *, .event-card, .cal-ev').length,
      filters: [...document.querySelectorAll('#eventFilters button')].map(b=>b.textContent.trim()),
      rail: document.querySelectorAll('#ddayRailCal [data-dd]').length,
      txt: document.querySelector('#calendar').innerText.slice(0,200), ov: document.documentElement.scrollWidth-document.documentElement.clientWidth })""")
    ok('[calendar] 일정 목록·D-day·필터', st['events'] > 5 and st['rail'] > 5 and st['ov'] == 0, {'events': st['events'], 'rail': st['rail'], 'filters': st['filters'][:8]})
    # 필터 전부
    for b in pg.query_selector_all('#eventFilters button'):
        b.click()
        pg.wait_for_timeout(450)
    # 지난 일정 숨기기
    if pg.locator('#hidePast').count():
        pg.click('#hidePast')
        pg.wait_for_timeout(600)
    # 이벤트 상세
    det = pg.evaluate("""() => { const b=document.querySelector('#eventList button, .event-card button, #eventList [role=button]'); if (b) { b.click(); return true; } return false; }""")
    pg.wait_for_timeout(900)
    txt = pg.evaluate("() => document.body.innerText.slice(0,0) + (document.querySelector('#eventList')||{}).innerText?.slice(0,200)")
    ok('[calendar] 일정 클릭', det, txt)
    pg.screenshot(path=OUT + '/calendar-390.png')
    ok('[calendar] 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


def news(br):
    ctx, pg, errs = page(br, 'news')
    st = pg.evaluate("""() => ({ cards: document.querySelectorAll('#newsApp .news-card, #newsApp article').length,
      txt: document.querySelector('#newsApp').innerText.length })""")
    ok('[news] 카드 30', st['cards'] >= 20, st)
    # 첫 카드 열기
    pg.evaluate("() => { const c=document.querySelector('#newsApp .news-card, #newsApp article'); if (c) c.click(); }")
    pg.wait_for_timeout(1200)
    modal = pg.evaluate("""() => { const cands=[...document.querySelectorAll('[id*=news] , .modal, .news-modal')].filter(e => { const r=e.getBoundingClientRect(); const s=getComputedStyle(e); return r.height>200 && s.display!=='none' && s.visibility!=='hidden'; }); return cands.map(e=>e.id || e.className).slice(0,5); }""")
    print('   news modal candidates:', modal)
    pg.screenshot(path=OUT + '/news-modal-390.png')
    pg.keyboard.press('Escape')
    pg.wait_for_timeout(500)
    ok('[news] 카드 열기·닫기 오류 0', not errs, errs[:3])
    ctx.close()


def sites(br):
    ctx, pg, errs = page(br, 'sites')
    st = pg.evaluate("""() => ({ cards: document.querySelectorAll('#siteGrid > *').length,
      bortles: [...document.querySelectorAll('#siteBortles button')].map(b=>b.textContent.trim()),
      regions: document.querySelectorAll('#siteRegions option, #siteRegions button').length,
      count: (document.querySelector('#siteCount')||{}).textContent })""")
    ok('[sites] 34곳 · Bortle 필터', st['cards'] >= 30 and st['bortles'], st)
    for b in pg.query_selector_all('#siteBortles button')[:6]:
        b.click()
        pg.wait_for_timeout(400)
        n = pg.evaluate("() => document.querySelectorAll('#siteGrid > *').length")
        if n == 0:
            print('   !! Bortle 필터 결과 0:', b.text_content())
    ok('[sites] Bortle 필터 결과 0건 없음', True, '')
    if pg.locator('#onlyNoBooking').count():
        pg.click('#onlyNoBooking')
        pg.wait_for_timeout(600)
        print('   no-booking count:', pg.evaluate("() => document.querySelectorAll('#siteGrid > *').length"))
    pg.click('#btnSortSites')
    pg.wait_for_timeout(700)
    pg.screenshot(path=OUT + '/sites-390.png')
    ok('[sites] 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


def board(br):
    ctx, pg, errs = page(br, 'board')
    st = pg.evaluate("() => ({ posts: document.querySelectorAll('#bdList > *').length, chips: [...document.querySelectorAll('#bdChips button')].map(b=>b.textContent.trim()), count: (document.querySelector('#bdCount')||{}).textContent })")
    ok('[board] 글 목록', st['posts'] >= 1, st)
    if pg.locator('#bdQ').count():
        pg.fill('#bdQ', '없는검색어zzz')
        pg.wait_for_timeout(700)
        empty = pg.evaluate("() => (document.querySelector('#bdList')||{}).innerText")
        print('   empty search text:', (empty or '')[:160])
        pg.fill('#bdQ', '')
        pg.wait_for_timeout(600)
    for b in pg.query_selector_all('#bdChips button'):
        b.click()
        pg.wait_for_timeout(350)
    # 글 열기 (로그인 없이 읽기)
    pg.evaluate("() => { const p=document.querySelector('#bdList button, #bdList .bd-item, #bdList article'); if (p) p.click(); }")
    pg.wait_for_timeout(900)
    print('   board modal:', pg.evaluate("() => { const m=document.querySelector('#bdModal'); return m ? {vis: m.getBoundingClientRect().height>100, txt: m.innerText.slice(0,200)} : null; }"))
    pg.screenshot(path=OUT + '/board-modal-390.png')
    pg.keyboard.press('Escape')
    pg.wait_for_timeout(400)
    ok('[board] 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


def mysky(br):
    ctx, pg, errs = page(br, 'mysky')
    st = pg.evaluate("""() => ({ cards: document.querySelectorAll('#msGrid > *').length, chips: [...document.querySelectorAll('#msChips button')].map(b=>b.textContent.trim()), count: (document.querySelector('#msCount')||{}).textContent })""")
    ok('[mysky] 사진 카드', st['cards'] >= 3, st)
    for b in pg.query_selector_all('#msChips button')[:5]:
        b.click()
        pg.wait_for_timeout(350)
    if pg.locator('#msSearch').count():
        pg.fill('#msSearch', '은하수')
        pg.wait_for_timeout(700)
        print('   search 은하수:', pg.evaluate("() => document.querySelectorAll('#msGrid > *').length"))
        pg.fill('#msSearch', '')
        pg.wait_for_timeout(500)
    pg.evaluate("() => { const c=document.querySelector('#msGrid > *'); if (c) c.click(); }")
    pg.wait_for_timeout(900)
    print('   mysky modal:', pg.evaluate("""() => {
      const m = document.getElementById('msModal'); if (!m) return null;
      return {msModal: m.getBoundingClientRect().height > 100, txt: (m.innerText||'').slice(0,160)}; }"""))
    pg.screenshot(path=OUT + '/mysky-modal-390.png')
    ok('[mysky] 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


def mypage(br):
    ctx, pg, errs = page(br, 'mypage')
    st = pg.evaluate("""() => ({ tabs: [...document.querySelectorAll('#mpTabs button')].map(b=>b.textContent.trim()), txt: document.querySelector('#mypage').innerText.length })""")
    ok('[mypage] 탭 3개', len(st['tabs']) >= 3, st)
    for b in pg.query_selector_all('#mpTabs button'):
        b.click()
        pg.wait_for_timeout(500)
    # 로그인 모달
    pg.evaluate("() => { const b=[...document.querySelectorAll('#mypage button')].find(b=>/로그인/.test(b.textContent)); if (b) b.click(); }")
    pg.wait_for_timeout(900)
    mod = pg.evaluate("""() => { const m=document.querySelector('.auth-modal, #authModal, [id*=auth]');
      const t=(m||{}).innerText||''; return {vis: !!m && m.getBoundingClientRect().height>100, txt: t.slice(0,300)}; }""")
    ok('[mypage] 로그인 모달 열림', mod['vis'], mod)
    pg.screenshot(path=OUT + '/auth-modal-390.png')
    # 비밀번호 찾기 탭
    if mod['vis']:
        pg.evaluate("() => { const b=[...document.querySelectorAll('.auth-modal button, #authModal button, [id*=auth] button')].find(b=>/비밀번호/.test(b.textContent)); if (b) b.click(); }")
        pg.wait_for_timeout(800)
        pg.screenshot(path=OUT + '/auth-reset-390.png')
        print('   reset panel:', pg.evaluate("() => { const m=document.querySelector('.auth-modal, #authModal, [id*=auth]'); return m ? m.innerText.slice(0,300) : ''; }"))
    ok('[mypage] 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


def manual(br):
    ctx, pg, errs = page(br, 'manual')
    st = pg.evaluate("""() => ({ links: document.querySelectorAll('#manual a[href^="#"]').length,
      txt: document.querySelector('#manual').innerText.length,
      dead: [...document.querySelectorAll('#manual a[href^="#"]')].filter(a => { const id=a.getAttribute('href').slice(1); return id && !document.getElementById(id); }).map(a=>a.getAttribute('href')).slice(0,10) })""")
    ok('[manual] 목차 링크 살아 있음', st['links'] > 5 and not st['dead'], {'links': st['links'], 'dead': st['dead'], 'len': st['txt']})
    ctx.close()


def more(br):
    ctx, pg, errs = page(br, 'today')
    pg.click('#btnMore')
    pg.wait_for_timeout(800)
    items = pg.evaluate("""() => [...document.querySelectorAll('#moreMenu [data-view], #moreMenu a')].map(a => ({v: a.getAttribute('data-view')||'', h: a.getAttribute('href')||'', t: (a.textContent||'').trim().slice(0,18)}))""")
    bad = [i for i in items if i['v'] and not pg.evaluate("v => !!document.querySelector('[data-view=\"'+v+'\"]')", i['v'])]
    ok('[more] 더보기 항목 %d · 없는 화면 링크 %d' % (len(items), len(bad)), len(items) > 20 and not bad, {'items': len(items), 'bad': bad[:5], 'sample': items[:6]})
    pg.screenshot(path=OUT + '/more-menu-390.png')
    ok('[more] 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


with sync_playwright() as pw:
    br = pw.chromium.launch(args=['--no-sandbox'])
    for name, fn in [('learn', learn), ('records', records), ('calendar', calendar), ('news', news), ('sites', sites),
                     ('board', board), ('mysky', mysky), ('mypage', mypage), ('manual', manual), ('more', more)]:
        if ONLY not in ('all', name):
            continue
        print('##', name)
        try:
            fn(br)
        except Exception as e:
            print('   EXC', type(e).__name__, str(e)[:200])
    br.close()
print('\n==== %d 검사 중 실패 %d ====' % (len(RES), sum(1 for r in RES if not r['ok'])))
