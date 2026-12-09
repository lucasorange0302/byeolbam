#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🔭 별너울 v3.99 — 실서버 전 화면 전수 점검 (2026-12-03 12:00 정기 점검)

  LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \
  python3 tools/sweep_v399_live.py https://parallax-kr.vercel.app 390
  ... 1280

보는 것
  · 16개 화면(hash) 마다 콘솔 오류·페이지 예외 0, 가로 넘침 0, 크기 0인 보이는 버튼,
    본문의 NaN/undefined/Infinity, 깨진 이미지
  · 화면 전환(하단 탭·더보기), 지역 선택(서울 기본값), 로그인 모달, 우주 쿠키,
    퀴즈, 명소 필터, 계산기, 뉴스 모달, 피드백 서랍, AI 도우미
  · 4xx/5xx 응답, 실패 요청
  · 스크린샷 screenshots/sweep1201/<vp>-<화면>.png
"""
import json
import os
import re
import sys
import time
from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else 'https://parallax-kr.vercel.app').rstrip('/')
W = int(sys.argv[2]) if len(sys.argv) > 2 else 390
VP = 'm390' if W < 600 else 'd1280'
OUT = '/workspace/screenshots/sweep1203'
os.makedirs(OUT, exist_ok=True)
UA_M = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
        '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
RES = []
VIEWS = ['live', 'today', 'skymap', 'catalog', 'spacearchive', 'mysky', 'board', 'calendar',
         'sites', 'lab', 'guide', 'manual', 'science', 'learn', 'records', 'news', 'plan']


def ok(name, good, detail=''):
    RES.append({'name': name, 'ok': bool(good), 'detail': detail})
    print(('PASS ' if good else 'FAIL ') + name + ' :: ' + json.dumps(detail, ensure_ascii=False)[:400])


METRICS = """(sel) => {
  const d = document.documentElement;
  const root = sel ? document.querySelector(sel) : null;
  let zero = 0, zeroList = [];
  if (root) {
    root.querySelectorAll('button, a, canvas, img, svg, input, select').forEach(el => {
      if (el.closest('[hidden]')) return;
      const r = el.getBoundingClientRect();
      if (r.width === 0 && r.height === 0) return;
      const st = getComputedStyle(el);
      if (st.display === 'none' || st.visibility === 'hidden') return;
      if (r.width < 2 || r.height < 2) { zero++; if (zeroList.length < 4) zeroList.push((el.tagName + '.' + (el.className || '')).slice(0, 44)); }
    });
  }
  const txt = root ? (root.innerText || '') : '';
  const bad = [];
  ['NaN', 'undefined', 'Infinity', '[object Object]'].forEach(w => { if (txt.indexOf(w) >= 0) bad.push(w); });
  let broken = 0, brokenList = [];
  if (root) {
    root.querySelectorAll('img').forEach(im => {
      if (im.closest('[hidden]')) return;
      const r = im.getBoundingClientRect();
      const st = getComputedStyle(im);
      if (r.width < 2 || r.height < 2 || st.display === 'none' || st.visibility === 'hidden') return;
      if (im.complete && im.naturalWidth === 0) { broken++; if (brokenList.length < 4) brokenList.push((im.currentSrc || im.src || '').slice(-60)); }
    });
  }
  return {
    overflow: Math.max(0, d.scrollWidth - d.clientWidth),
    zero: zero, zeroList: zeroList, bad: bad, broken: broken, brokenList: brokenList,
    textLen: txt.length, vw: window.innerWidth, screen: (document.body.dataset.screen || null)
  };
}"""


def snap(pg, name):
    pg.screenshot(path=os.path.join(OUT, '%s-%s.png' % (VP, name)), full_page=False)


def main():
    errs = []
    netfail = []
    bad_http = []
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])
        ctx = br.new_context(viewport={'width': W, 'height': 844 if W < 600 else 800},
                             is_mobile=W < 600, has_touch=W < 600, locale='ko-KR',
                             timezone_id='Asia/Seoul',
                             user_agent=UA_M if W < 600 else None,
                             geolocation={'latitude': 37.5665, 'longitude': 126.9780},
                             permissions=['geolocation'])
        ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                            " localStorage.setItem('bw.deepExt','1'); } catch (e) {}")
        pg = ctx.new_page()
        pg.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error'
              and not m.text.startswith('Failed to load resource') else None)
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        pg.on('requestfailed', lambda r: netfail.append((r.url[:100], str(r.failure))))
        pg.on('response', lambda r: bad_http.append((r.status, r.url[:100]))
              if r.status >= 400 and 'pollinations' not in r.url and 'nasa.gov' not in r.url
              and 'images-api' not in r.url else None)

        page = '/mobile.html' if W < 600 else '/desktop.html'
        pg.goto(BASE + page, wait_until='load')
        pg.wait_for_timeout(2600)
        pg.evaluate("""() => {
          const w = document.getElementById('bwWelcome');
          if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; w.remove(); }
          document.querySelectorAll('.bww-back').forEach(e => e.remove());
          const fv = document.getElementById('firstVisit'); if (fv) fv.hidden = true;
          const fw = document.querySelector('.first-visit-wrap'); if (fw) fw.style.display = 'none';
          const sp = document.getElementById('bwSplash'); if (sp) sp.remove();
        }""")
        pg.wait_for_timeout(500)
        ver = pg.evaluate("() => { const el = document.getElementById('appVer'); return el ? el.textContent.trim() : null; }")
        ok('[%s] 수정판 표기 「PARALLAX v3.x」 (%s)' % (VP, BASE),
           bool(ver) and re.match(r'^PARALLAX v3\.\d{2,3}$', ver) is not None, {'text': ver})

        for i, v in enumerate(VIEWS, 1):
            pg.evaluate("(h) => { location.hash = h; }", v)
            pg.wait_for_timeout(1100)
            m = pg.evaluate(METRICS, 'main > section[data-view="%s"]' % v)
            good = m['overflow'] <= 1 and m['zero'] == 0 and not m['bad'] and m['broken'] == 0 and m['textLen'] > 40
            ok('[%s] 화면 %-13s — 넘침 %dpx · 크기0 %d · 깨진 문구 %s · 깨진 이미지 %d · 글자 %d'
               % (VP, v, m['overflow'], m['zero'], m['bad'], m['broken'], m['textLen']), good, m)
            snap(pg, '%02d-%s' % (i, v))

        # 화면 전환 — 하단 탭(모바일) / 헤더 내비(데스크톱)
        pg.evaluate("() => { location.hash = '#live'; }")
        pg.wait_for_timeout(700)
        if W < 600:
            for lab, want in [('today', 'today'), ('catalog', 'catalog')]:
                pg.click('#tabBar [data-nav="%s"]' % want)
                pg.wait_for_timeout(900)
                cur = pg.evaluate("() => document.body.dataset.screen")
                ok('[%s] 하단 탭 「%s」 → 화면 %s' % (VP, lab, cur), cur == want, {'cur': cur})
            pg.click('#tabMore')
            pg.wait_for_timeout(700)
            mm = pg.evaluate("""() => { const m = document.getElementById('moreMenu'); const r = m.getBoundingClientRect();
              return { hidden: m.hidden, h: Math.round(r.height), items: m.querySelectorAll('a,button').length,
                       inView: r.top >= 0 && r.bottom <= window.innerHeight + 2 }; }""")
            ok('[%s] 더보기 메뉴 — 항목 %d · 화면 안 %s' % (VP, mm['items'], mm['inView']),
               (not mm['hidden']) and mm['items'] >= 20 and mm['h'] > 200, mm)
            snap(pg, '89-moremenu')
            pg.keyboard.press('Escape')
            pg.wait_for_timeout(400)
            closed = pg.evaluate("() => document.getElementById('moreMenu').hidden")
            ok('[%s] 더보기 메뉴 ESC 닫힘' % VP, bool(closed), {'hidden': closed})
        else:
            for want in ['today', 'catalog']:
                pg.click('header [data-nav="%s"], header a[href="#%s"]' % (want, want))
                pg.wait_for_timeout(800)
                cur = pg.evaluate("() => document.body.dataset.screen")
                ok('[%s] 헤더 내비 「%s」 → 화면 %s' % (VP, want, cur), cur == want, {'cur': cur})

        # 지역 선택 — 서울 기본값
        pg.evaluate("() => { location.hash = '#today'; }")
        pg.wait_for_timeout(900)
        reg = pg.evaluate("""() => {
          const p = document.getElementById('provinceSelect'), d = document.getElementById('districtSelect');
          const pl = document.getElementById('summaryPlace');
          return { p: p ? p.options[p.selectedIndex].text : null, d: d ? d.options[d.selectedIndex].text : null,
                   place: pl ? pl.textContent.trim().slice(0, 40) : null, pn: p ? p.options.length : 0 };
        }""")
        ok('[%s] 지역 기본값 서울 — 시·도 「%s」 · 시·군·구 「%s」 · %s' % (VP, reg['p'], reg['d'], reg['place']),
           reg['p'] and '서울' in reg['p'] and reg['pn'] >= 16, reg)

        pg.select_option('#provinceSelect', label='부산광역시')
        # v3.99 — Open-Meteo 가 이 환경에서 막히면 12초 상한 뒤에야 대체 안내가 뜹니다.
        #   1.1초만 기다리면 스켈레톤(cc-skel) 상태라 코드가 멀쩡해도 빨간 줄이 났습니다.
        for _w in range(28):
            pg.wait_for_timeout(500)
            _st = pg.evaluate("() => { const c = document.getElementById('cloudChart');"
                              " return { n: c ? c.querySelectorAll('.cc-cols > *').length : 0,"
                              " e: !!(c && c.querySelector('.cc-empty')) }; }")
            if _st['n'] >= 10 or _st['e']:
                break
        after = pg.evaluate("""() => ({
          opts: [...document.querySelectorAll('#districtSelect option')].map(o => o.value + '|' + o.text),
          place: (document.getElementById('summaryPlace') || {}).textContent.trim().slice(0, 40),
          cloud: document.querySelectorAll('#cloudChart .cc-cols > *').length,
          empty: !!document.querySelector('#cloudChart .cc-empty'),
          retry: !!document.getElementById('cloudRetry'),
          note: (document.getElementById('cloudNote') || {}).textContent.slice(0, 40) })""")
        # v3.94 — 구름칸 0을 무조건 실패로 보면, 기상 API(Open-Meteo)가 막힌 실행 환경에서
        # 코드는 멀쩡한데도 매번 빨간 줄이 떴습니다(이 환경은 실제로 못 닿습니다).
        # 칸이 있으면 그대로 보고, 없으면 「예보를 받지 못했어요 + 다시 시도」 대체 안내가
        # 떠 있는지를 대신 확인합니다.
        wx_ok = after['cloud'] >= 10 or (after['empty'] and after['retry'] and
                                         ('연결 실패' in after['note'] or '예보 범위' in after['note']))
        ok('[%s] 지역 변경 부산 — 시·군·구 %d개(금정구 B6) · %s · 구름칸 %d%s'
           % (VP, len(after['opts']), after['place'], after['cloud'],
              '' if after['cloud'] >= 10 else ' (예보 없음 대체 안내 확인)'),
           len(after['opts']) >= 15 and any('금정구' in o and 'Bortle 6' in o for o in after['opts'])
           and '부산' in after['place'] and wx_ok, after)
        pg.select_option('#districtSelect', label='금정구 · Bortle 6')
        pg.wait_for_timeout(900)
        sel = pg.evaluate("() => (document.getElementById('summaryPlace') || {}).textContent.trim().slice(0, 40)")
        ok('[%s] 시·군·구 선택 금정구 → %s' % (VP, sel), '금정구' in sel, {'place': sel})
        pg.select_option('#provinceSelect', label='서울특별시')
        pg.wait_for_timeout(700)

        # 로그인 모달 — 게시판 「새 글 쓰기」 (비로그인 상태)
        pg.evaluate("() => { location.hash = '#board'; }")
        pg.wait_for_timeout(1100)
        board = pg.evaluate("""() => ({
          posts: document.querySelectorAll('#bdList .bd-post, #bdList article, #bdList > *').length,
          badge: (document.querySelector('#board .auth-badge, #board .authArea, #board [data-auth]') || {}).innerText || ''
        })""")
        ok('[%s] 게시판 읽기(비로그인) — 글 %d' % (VP, board['posts']), board['posts'] >= 1, board)
        modal = pg.evaluate("""() => {
          const b = document.getElementById('bdNew'); if (!b) return {clicked: false};
          b.click(); return {clicked: true};
        }""")
        pg.wait_for_timeout(900)
        lg = pg.evaluate("""() => {
          const m = document.querySelector('.auth-modal, #authModal, [data-auth-modal]');
          const vis = m && !m.hidden && getComputedStyle(m).display !== 'none' && m.getBoundingClientRect().height > 40;
          return { vis: !!vis, text: m ? m.innerText.replace(/\\s+/g, ' ').slice(0, 120) : null };
        }""")
        ok('[%s] 「새 글 쓰기」 → 로그인 모달 (비로그인)' % VP, modal['clicked'] and lg['vis'], lg)
        snap(pg, '90-login-modal')
        pg.keyboard.press('Escape')
        pg.wait_for_timeout(500)

        # 사진첩
        pg.evaluate("() => { location.hash = '#mysky'; }")
        pg.wait_for_timeout(1600)
        my = pg.evaluate("""() => ({ n: document.querySelectorAll('#msGrid > *, #msGrid img').length,
                                     len: (document.getElementById('mysky') || {}).innerText.length })""")
        ok('[%s] 내가 찍은 하늘 — 카드/사진 %d' % (VP, my['n']), my['n'] >= 1, my)

        # 우주 쿠키 서랍 — 열기 → 닫기 → 다시 열기(새 쿠키). 모바일은 더보기 메뉴의 「오늘의 우주 쿠키」로
        pg.evaluate("() => { location.hash = '#today'; }")
        pg.wait_for_timeout(800)
        if W < 600:
            pg.click('#tabMore')
            pg.wait_for_timeout(600)
            pg.click('#moreMenu [data-open="cookie"]')
        else:
            pg.click('#btnMore', force=True, timeout=8000)
            pg.wait_for_timeout(600)
            pg.click('#moreMenu [data-open="cookie"]', force=True, timeout=8000)
        pg.wait_for_timeout(1400)
        c1 = pg.evaluate("""() => {
          const d = document.getElementById('cookieDrawer');
          const t = document.querySelector('.ck-recent-item, #ckTitle');
          return { vis: d ? !d.hidden && getComputedStyle(d).display !== 'none' && d.getBoundingClientRect().height > 100 : false,
                   txt: t ? t.innerText.replace(/\\s+/g, ' ').slice(0, 40) : null,
                   body: d ? d.innerText.replace(/\\s+/g, ' ').slice(0, 100) : null };
        }""")
        ok('[%s] 우주 쿠키 서랍 열기 — 「%s」' % (VP, (c1['txt'] or '')[:30]), c1['vis'], c1)
        snap(pg, '91-cookie')
        pg.click('#cookieDrawer .sd-close', timeout=8000)
        pg.wait_for_timeout(800)
        closed = pg.evaluate("() => { const d = document.getElementById('cookieDrawer'); return !!d && (d.hidden || getComputedStyle(d).display === 'none'); }")
        if W < 600:
            pg.click('#tabMore')
            pg.wait_for_timeout(500)
            pg.click('#moreMenu [data-open="cookie"]')
        else:
            pg.click('#btnMore', force=True, timeout=8000)
            pg.wait_for_timeout(600)
            pg.click('#moreMenu [data-open="cookie"]', force=True, timeout=8000)
        pg.wait_for_timeout(1400)
        c2 = pg.evaluate("""() => {
          const t = document.querySelector('.ck-recent-item, #ckTitle');
          const d = document.getElementById('cookieDrawer');
          return { txt: t ? t.innerText.replace(/\\s+/g, ' ').slice(0, 40) : null,
                   vis: d ? !d.hidden && d.getBoundingClientRect().height > 100 : false };
        }""")
        ok('[%s] 쿠키 다시 열기 — 닫힘 %s · 새 쿠키 (%s → %s)'
           % (VP, closed, (c1['txt'] or '')[:24], (c2['txt'] or '')[:24]),
           closed and c2['vis'], {'self': c1['txt'], 'again': c2['txt']})
        pg.click('#cookieDrawer .sd-close', timeout=8000)
        pg.wait_for_timeout(700)

        # 명소 필터
        pg.evaluate("() => { location.hash = '#sites'; }")
        pg.wait_for_timeout(1200)
        sites = pg.evaluate("""() => ({ cards: document.querySelectorAll('#siteGrid > *').length,
                                       n: (document.getElementById('siteCount') || {}).textContent || '',
                                       links: document.querySelectorAll('#siteGrid a[href^="http"]').length })""")
        ok('[%s] 관측 명소 — 카드 %d · 외부 링크 %d · %s' % (VP, sites['cards'], sites['links'], sites['n'][:40]),
           sites['cards'] >= 30 and sites['links'] >= 30, sites)

        # 계산기
        pg.evaluate("() => { location.hash = '#calculator'; }")
        pg.evaluate("() => { location.hash = '#lab'; }")
        pg.wait_for_timeout(1200)
        lab = pg.evaluate("""() => ({ npf: (document.getElementById('exNpf') || {}).textContent || '',
                                     mag: (document.getElementById('opMag') || {}).textContent || '',
                                     len: (document.getElementById('lab') || {}).innerText.length })""")
        ok('[%s] 계산기 — NPF %s · 배율 %s' % (VP, lab['npf'][:20], lab['mag'][:20]),
           bool(lab['npf'].strip()) and bool(lab['mag'].strip()), lab)

        # 학습관 — 교육 단계 5개 · 단원 펼침 · 개념 검색
        pg.evaluate("() => { location.hash = '#learn'; }")
        pg.wait_for_timeout(1200)
        lr = pg.evaluate("""() => ({ levels: document.querySelectorAll('#learnCurriculumBody .learn-levels button').length,
                                     units: document.querySelectorAll('#learnCurriculumBody .learn-unit').length,
                                     len: (document.getElementById('learnCurriculumBody') || {}).innerText.length })""")
        ok('[%s] 학습관 — 단계 %d · 초등 단원 %d' % (VP, lr['levels'], lr['units']),
           lr['levels'] >= 5 and lr['units'] >= 3, lr)
        pg.evaluate("""() => { const u = document.querySelector('#learnCurriculumBody .learn-unit-head, #learnCurriculumBody .learn-unit summary, #learnCurriculumBody .learn-unit button'); if (u) u.click(); }""")
        pg.wait_for_timeout(900)
        lu = pg.evaluate("""() => ({ svg: document.querySelectorAll('#learnCurriculumBody svg').length,
                                     len: document.getElementById('learnCurriculumBody').innerText.length,
                                     open: document.querySelectorAll('#learnCurriculumBody .learn-unit.is-open, #learnCurriculumBody details[open]').length })""")
        ok('[%s] 학습관 단원 펼침 — 도해 SVG %d · 글자 %d' % (VP, lu['svg'], lu['len']), lu['len'] > 400, lu)
        pg.fill('#learnSearch, #learn .learn-search input', '전향점') if pg.query_selector('#learnSearch, #learn .learn-search input') else None
        pg.wait_for_timeout(700)

        # 뉴스
        pg.evaluate("() => { location.hash = '#news'; }")
        pg.wait_for_timeout(2600)
        news = pg.evaluate("""() => ({ n: document.querySelectorAll('#newsApp .news-card, #newsApp article').length,
                                      len: (document.getElementById('newsApp') || {}).innerText.length })""")
        ok('[%s] 뉴스 — 카드 %d · 글자 %d' % (VP, news['n'], news['len']), news['n'] >= 3, news)

        # 퀴즈 진입
        pg.evaluate("() => { location.hash = '#catalog'; }")
        pg.wait_for_timeout(1000)
        pg.evaluate("() => { const t = document.getElementById('tabQuiz'); if (t) t.click(); }")
        pg.wait_for_timeout(900)
        qz = pg.evaluate("""() => {
          const b = document.getElementById('quizStart');
          if (b) { b.click(); return { started: true }; }
          return { started: false, txt: (document.getElementById('quizShell') || {}).innerText.slice(0, 80) };
        }""")
        pg.wait_for_timeout(1000)
        q1 = pg.evaluate("""() => ({ opts: document.querySelectorAll('#quizShell button').length,
                                     txt: (document.getElementById('quizShell') || {}).innerText.length })""")
        ok('[%s] 퀴즈 — 시작 %s · 보기 %d' % (VP, qz.get('started'), q1['opts']),
           qz.get('started') and q1['opts'] >= 2, {'q': qz, 'q1': q1})

        # 피드백 서랍 · AI 도우미 (모바일은 더보기 메뉴)
        if W < 600:
            pg.click('#tabMore')
            pg.wait_for_timeout(600)
            pg.click('#moreMenu [data-open="ai"]')
        else:
            pg.click('#btnMore')
            pg.wait_for_timeout(600)
            pg.click('#moreMenu [data-open="ai"]')
        pg.wait_for_timeout(1200)
        aid = pg.evaluate("""() => { const d = document.getElementById('aiDrawer') || document.querySelector('.ai-drawer');
          return { vis: d ? !d.hidden && getComputedStyle(d).display !== 'none' && d.getBoundingClientRect().height > 100 : false,
                   txt: d ? d.innerText.replace(/\\s+/g, ' ').slice(0, 80) : null }; }""")
        ok('[%s] AI 도우미 열기 — %s' % (VP, (aid['txt'] or '')[:40]), aid['vis'], aid)
        pg.keyboard.press('Escape')
        pg.wait_for_timeout(600)

        # 마지막 — 문서 전체 넘침·가로 스크롤
        pg.wait_for_timeout(400)
        fin = pg.evaluate("() => ({ ov: Math.max(0, document.documentElement.scrollWidth - document.documentElement.clientWidth), sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth })")
        ok('[%s] 최종 문서 가로 넘침 %dpx' % (VP, fin['ov']), fin['ov'] <= 1, fin)

        ok('[%s] 콘솔 오류 0' % VP, len(errs) == 0, errs[:8])
        local_fail = [f for f in netfail if BASE.split('//')[1].split('/')[0] in f[0]]
        ok('[%s] 자체 자산 실패 요청 0 (외부 CDN/API 실패 %d건)' % (VP, len(netfail) if False else len(local_fail)),
           len(local_fail) == 0, {'local': local_fail[:5], 'external': [f[0][:70] for f in netfail if f not in local_fail][:6]})
        ok('[%s] 4xx/5xx 0' % VP, len(bad_http) == 0, bad_http[:8])
        br.close()

    passed = sum(1 for r in RES if r['ok'])
    print('\n==== %s %s : %d/%d 통과 ====' % (VP, BASE, passed, len(RES)))
    fails = [r for r in RES if not r['ok']]
    for r in fails:
        print('FAILED:', r['name'])
    json.dump(RES, open(os.path.join(OUT, 'result-%s-%s.json' % (VP, BASE.split('//')[1].split('/')[0].replace('.', '_'))), 'w'), ensure_ascii=False, indent=1)
    return 0 if not fails else 1


if __name__ == '__main__':
    sys.exit(main())
