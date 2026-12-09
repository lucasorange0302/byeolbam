#!/usr/bin/env python3
"""별너울 v3.5 — 실서버 전 화면 전수 점검 (모바일 390 · 데스크톱 1280)

  python3 tools/sweep_v35.py https://parallax-kr.vercel.app 390
  python3 tools/sweep_v35.py https://lucasorange0302.github.io/parallax 1280

화면마다 보는 것
  · 콘솔 오류(JS)·페이지 오류 0건
  · 가로 넘침 0px (문서·화면 구역)
  · 깨진 UI — 크기 0인 보이는 버튼/링크/캔버스, 본문의 NaN·undefined·Infinity
  · 화면별 기능 신호(카드 수·별 그리기·퀴즈 진행·Gaia 0초 등)
  · 스크린샷 저장 screenshots/sweep35/<vp>-<화면>.png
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
OUT = '/workspace/screenshots/sweep35'
os.makedirs(OUT, exist_ok=True)
UA_M = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
        '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
RES = []


def ok(name, good, detail=''):
    RES.append({'name': name, 'ok': bool(good), 'detail': detail})
    print(('PASS ' if good else 'FAIL ') + name + ' :: ' + json.dumps(detail, ensure_ascii=False)[:360])


METRICS = """(sel) => {
  const d = document.documentElement;
  const root = sel ? document.querySelector(sel) : null;
  const vis = (el) => {
    const r = el.getBoundingClientRect();
    const st = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && st.visibility !== 'hidden' && st.display !== 'none' && st.opacity !== '0';
  };
  let zero = 0, zeroList = [];
  if (root) {
    root.querySelectorAll('button, a, canvas, img, svg, input, select').forEach(el => {
      if (el.closest('[hidden]')) return;
      const r = el.getBoundingClientRect();
      if (r.width === 0 && r.height === 0) return;          // 접힌 패널은 제외
      const st = getComputedStyle(el);
      if (st.display === 'none' || st.visibility === 'hidden') return;
      if (r.width < 2 || r.height < 2) { zero++; if (zeroList.length < 4) zeroList.push((el.tagName + '.' + (el.className || '')).slice(0, 40)); }
    });
  }
  const txt = root ? (root.innerText || '') : '';
  const bad = [];
  ['NaN', 'undefined', 'Infinity', '[object Object]'].forEach(w => { if (txt.indexOf(w) >= 0) bad.push(w); });
  const rr = root ? root.getBoundingClientRect() : null;
  return {
    overflow: Math.max(0, d.scrollWidth - d.clientWidth),
    right: rr ? Math.round(rr.right) : null,
    zero: zero, zeroList: zeroList, bad: bad,
    textLen: txt.length, vw: window.innerWidth
  };
}"""


def snap(pg, name):
    pg.screenshot(path=os.path.join(OUT, '%s-%s.png' % (VP, name)), full_page=False)


def go(pg, hash_id):
    pg.evaluate("(h) => { location.hash = h; }", hash_id)
    pg.wait_for_timeout(900)


def main():
    errs, net = [], []
    reqlog = []
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])
        ctx = br.new_context(viewport={'width': W, 'height': 844 if W < 600 else 800},
                             is_mobile=W < 600, has_touch=W < 600, locale='ko-KR',
                             timezone_id='Asia/Seoul', user_agent=UA_M if W < 600 else None,
                             geolocation={'latitude': 37.1971, 'longitude': 127.0341},
                             permissions=['geolocation'])
        # 처음 방문 환영 안내(2.8초 뒤 뜨는 배너)를 미리 닫아 둔 상태로 점검합니다 —
        # 스크린샷이 배너에 가리지 않고, 실제 재방문 사용자 화면과 같습니다.
        ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                            " localStorage.setItem('bw.deepExt','1'); } catch (e) {}")
        pg = ctx.new_page()
        pg.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error'
              and not m.text.startswith('Failed to load resource') else None)
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        pg.on('requestfailed', lambda r: net.append((r.url[:90], r.failure)))
        pg.on('request', lambda r: reqlog.append({'t': time.time(), 'url': r.url}))

        page = '/mobile.html' if W < 600 else '/desktop.html'
        pg.goto(BASE + page, wait_until='load')
        pg.wait_for_timeout(2500)
        pg.evaluate("""() => {
          const w = document.getElementById('bwWelcome');
          if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; w.remove(); }
          document.querySelectorAll('.bww-back').forEach(e => e.remove());
          const fv = document.getElementById('firstVisit'); if (fv) fv.hidden = true;
          const fw = document.querySelector('.first-visit-wrap'); if (fw) fw.style.display = 'none';
          const sp = document.getElementById('bwSplash'); if (sp) sp.remove();
        }""")
        pg.wait_for_timeout(400)
        ver = pg.evaluate("() => { const el = document.getElementById('appVer'); return el ? el.textContent.trim() : null; }")
        ok('[%s] 수정판 표기 v3.4 (%s)' % (VP, BASE), ver == '별너울 v3.5', {'text': ver})

        def check(tag, sel, extra_ok=True, extra=None, min_text=120):
            m = pg.evaluate(METRICS, sel)
            good = m['overflow'] <= 1 and m['zero'] == 0 and not m['bad'] and extra_ok and m['textLen'] > min_text
            ok('[%s] %s — 넘침 %dpx · 크기0 %d · 깨진 문구 %s · 글자 %d' %
               (VP, tag, m['overflow'], m['zero'], m['bad'], m['textLen']),
               good, {'m': m, 'extra': extra})
            return m

        # 1) 오늘 밤
        go(pg, '#today')
        cards = pg.evaluate("() => document.querySelectorAll('#tonightList > *, #today .card, #today article').length")
        check('오늘 밤', '#today', m_ok := True, {'cards': cards}, min_text=600)
        snap(pg, '01-today')

        # 2) 라이브 하늘 — 별 그리기 · 3.0° 예열 · 0.8° 0초 · 6° 요청 0건
        go(pg, '#live')
        pg.wait_for_timeout(1200)
        draws0 = pg.evaluate("() => window.LiveSky ? LiveSky.draws() : -1")
        pg.evaluate("() => window.LiveSky.setView(180, 45, 3.0)")
        n_pre = len([r for r in reqlog if '/api/gaia' in r['url']])
        pg.wait_for_timeout(12000)      # 선로딩은 배경 요청 — Edge 캐시가 비어 있어도 끝날 시간을 줍니다
        api_pre = [r for r in reqlog if 'r=0.750' in r['url']]
        st_pre = pg.evaluate("() => DeepSky.stats()")
        t0 = time.time()
        pg.evaluate("() => window.LiveSky.setView(180, 45, 0.8)")
        hits = pg.evaluate("() => (OneulBam.live.hits || []).filter(h => h.kind === 'gaia').length")
        dt = (time.time() - t0) * 1000
        live = pg.evaluate("() => ({d: LiveSky.draws(), st: LiveSky.deepStats(), meta: DeepSky.gaiaMeta(), s: DeepSky.stats()})")
        pg.wait_for_timeout(1300)          # 0.8° 의 디바운스(420ms) 조회가 끝날 시간
        t6 = time.time()
        pg.evaluate("() => window.LiveSky.setView(180, 45, 6.0)")
        pg.wait_for_timeout(1800)
        # 6° 로 들어선 뒤 **디바운스(420ms)가 지난 다음**에 시작된 요청만 셉니다.
        # (0.8° 에서 예약된 조회가 전환 직후에 늦게 나가는 것은 6° 정책 위반이 아닙니다.)
        new6 = [r['url'] for r in reqlog if r['t'] > t6 + 0.8 and
                ('/api/gaia' in r['url'] or 'viz-bin' in r['url'])]
        check('라이브 하늘', '#live',
              draws0 > 3 and live['d'] > draws0 and hits >= 3 and dt < 900 and len(api_pre) >= 1
              and len(new6) == 0,
              {'draws': [draws0, live['d']], 'gaiaHits': hits, 'toStar': round(dt, 1),
               'pre': len(api_pre), 'apiReq': n_pre, 'req6': len(new6), 'url6': new6[:2],
               'meta': live['meta'], 'api': live['s'].get('apiOk')}, min_text=60)
        snap(pg, '02-live-gaia')

        # 3) 전천 지도
        go(pg, '#skymap')
        pg.wait_for_timeout(1500)
        sky = pg.evaluate("""() => {
          const c = document.getElementById('skyMap');
          const note = document.getElementById('skyMapNote');
          const r = c ? c.getBoundingClientRect() : null;
          return { has: !!c, w: r ? Math.round(r.width) : 0, h: r ? Math.round(r.height) : 0,
                   note: note ? note.textContent.trim().slice(0, 80) : null };
        }""")
        check('전천 지도', '#skymapView', sky['has'] and sky['w'] > 200 and sky['h'] > 200, sky)
        snap(pg, '03-skymap')

        # 4) 도감 — 천체 / 별자리 / 확장 성도·Gaia / 퀴즈 탭
        go(pg, '#catalog')
        pg.evaluate("() => { const t = document.getElementById('tabObjects'); if (t) t.click(); }")
        pg.wait_for_timeout(700)
        cat = pg.evaluate("""() => ({
          n: document.querySelectorAll('#catalogGrid .obj-card, #catalogGrid > *').length,
          count: (document.getElementById('catalogCount') || {}).textContent || ''
        })""")
        check('도감 · 천체', '#panelObjects', cat['n'] >= 10, cat)
        snap(pg, '04-catalog')

        # 검색 기능
        pg.fill('#searchInput', '오리온')
        pg.wait_for_timeout(600)
        srch = pg.evaluate("() => ({ n: document.querySelectorAll('#catalogGrid > *').length, txt: (document.getElementById('wideHits')||{}).textContent||'' })")
        ok('[%s] 도감 검색 「오리온」 — 결과 %d' % (VP, srch['n']), srch['n'] >= 1, srch)
        pg.fill('#searchInput', '')
        pg.wait_for_timeout(400)

        pg.evaluate("() => { const t = document.getElementById('tabConst'); if (t) t.click(); }")
        pg.wait_for_timeout(700)
        con = pg.evaluate("() => document.querySelectorAll('#constellations .con-card').length")
        check('도감 · 별자리 88', '#panelConstellations', con >= 50, {'n': con}, min_text=2000)

        pg.evaluate("() => { const t = document.getElementById('tabDeep'); if (t) t.click(); }")
        pg.wait_for_timeout(900)
        deep = pg.evaluate("""() => ({
          n: document.querySelectorAll('#panelDeep .deep-card, #panelDeep .obj-card, #panelDeep .cat-card').length,
          status: (document.getElementById('deepStatus') || {}).textContent || ''
        })""")
        check('도감 · 확장 성도(Gaia)', '#panelDeep', deep['n'] >= 5, deep)
        snap(pg, '05-deep')

        pg.evaluate("() => { const t = document.getElementById('tabQuiz'); if (t) t.click(); }")
        pg.wait_for_timeout(900)
        q0 = pg.evaluate("() => (document.getElementById('quizShell') || {}).innerText || ''")
        started = pg.evaluate("""() => {
          const b = document.getElementById('quizStart');
          if (b) { b.click(); return true; } return false;
        }""")
        pg.wait_for_timeout(900)
        q1 = pg.evaluate("""() => ({
          txt: (document.getElementById('quizShell') || {}).innerText || '',
          opts: document.querySelectorAll('#quizShell button, #quizShell .q-opt').length
        })""")
        check('도감 · 퀴즈', '#panelQuiz', started and q1['opts'] >= 2 and len(q1['txt']) > 60,
              {'start': started, 'opts': q1['opts'], 'len0': len(q0), 'len1': len(q1['txt'])}, min_text=60)
        snap(pg, '06-quiz')

        # 5) 우주 최고 기록관
        go(pg, '#records')
        pg.wait_for_timeout(1200)
        rec = pg.evaluate("() => ({ n: document.querySelectorAll('#recordsApp .rec-card, #recordsApp > *').length, len: (document.getElementById('recordsApp')||{}).innerText.length })")
        check('우주 최고 기록관', '#records', rec['n'] >= 5, rec)
        snap(pg, '07-records')

        # 6) 학습관
        go(pg, '#learn')
        pg.wait_for_timeout(1200)
        learn = pg.evaluate("""() => ({
          units: document.querySelectorAll('#learnCurriculumBody .learn-unit, #learnCurriculumBody details, #learnCurriculumBody > *').length,
          len: (document.getElementById('learnCurriculumBody')||{}).innerText.length
        })""")
        check('학습관', '#learn', learn['units'] >= 5, learn, min_text=200)
        pg.evaluate("""() => {
          const b = document.querySelector('#learnCurriculumBody .learn-unit-head, #learnCurriculumBody summary, #learnCurriculumBody button');
          if (b) b.click();
        }""")
        pg.wait_for_timeout(900)
        fig = pg.evaluate("() => document.querySelectorAll('#learn svg').length")
        ok('[%s] 학습관 단원 펼침 — 도해 SVG %d개' % (VP, fig), fig >= 1, {'svg': fig})
        snap(pg, '08-learn')

        # 7) 뉴스
        go(pg, '#news')
        pg.wait_for_timeout(2500)
        news = pg.evaluate("() => ({ n: document.querySelectorAll('#newsApp .news-card, #newsApp article, #newsApp > *').length, len: (document.getElementById('newsApp')||{}).innerText.length })")
        check('우주 뉴스', '#news', news['n'] >= 1, news)
        snap(pg, '09-news')

        # 8) 자료관
        go(pg, '#spacearchive')
        pg.wait_for_timeout(2500)
        arc = pg.evaluate("""() => {
          const s = document.getElementById('spacearchive');
          return { has: !!s, cards: s ? s.querySelectorAll('.sa-card, .gal-card, figure, img').length : 0,
                   len: s ? s.innerText.length : 0 };
        }""")
        check('자료관', '#spacearchive', arc['has'] and arc['cards'] >= 3, arc)
        snap(pg, '10-archive')

        # 9) 일정·명소·계산기·원리·용어 (간단 확인)
        for hid, name in [('#calendar', '관측 일정'), ('#sites', '관측 명소'), ('#lab', '계산기'),
                          ('#science', '원리 깊이'), ('#glossaryPanel', '용어사전')]:
            go(pg, hid)
            pg.wait_for_timeout(600)
            check(name, hid)
        snap(pg, '11-glossary')

        # 10) 더보기 · 공유(QR) · 모달
        pg.evaluate("() => { const b = document.getElementById('btnMore'); if (b) b.click(); }")
        pg.wait_for_timeout(400)
        menu = pg.evaluate("""() => {
          const m = document.getElementById('moreMenu');
          return { open: m && !m.hidden, items: m ? m.querySelectorAll('.more-item').length : 0,
                   ver: (document.getElementById('appVer')||{}).textContent || '' };
        }""")
        ok('[%s] ☰ 더보기 — 항목 %d · 표기 %s' % (VP, menu['items'], menu['ver'].strip()),
           menu['open'] and menu['items'] >= 10 and menu['ver'].strip() == '별너울 v3.5', menu)
        snap(pg, '12-more')

        pg.evaluate("() => { const b = document.querySelector('#moreMenu [data-open=share]'); if (b) b.click(); }")
        pg.wait_for_timeout(900)
        share = pg.evaluate("""() => {
          const q = document.querySelector('.bwshare-qr, .bwshare canvas, .bwshare img');
          const u = document.querySelector('.bwshare-url');
          return { qr: !!q, url: u ? u.textContent.trim() : null,
                   ver: (document.querySelector('.bwshare-ver')||{}).textContent || '' };
        }""")
        ok('[%s] 공유 — QR %s · 주소 %s · %s' % (VP, share['qr'], share['url'], share['ver'].strip()),
           share['qr'] and share['url'] and share['ver'].strip() == '별너울 v3.5', share)
        snap(pg, '13-share')
        pg.keyboard.press('Escape')
        pg.wait_for_timeout(400)

        # 11) 모달 3종 열고 닫기
        opened = []
        DRAWER = {'cookie': 'cookieDrawer', 'ai': 'aiDrawer', 'feedback': 'feedbackDrawer'}
        for name in ('cookie', 'ai', 'feedback'):
            pg.evaluate("() => { const b = document.getElementById('btnMore'); if (b) b.click(); }")
            pg.wait_for_timeout(300)
            pg.evaluate("(n) => { const b = document.querySelector('#moreMenu [data-open=\"' + n + '\"]'); if (b) b.click(); }", name)
            pg.wait_for_timeout(900)
            vis = pg.evaluate("""(id) => {
              const d = document.getElementById(id);
              if (!d) return false;
              const r = d.getBoundingClientRect();
              return !d.hidden && r.width > 100 && r.height > 100;
            }""", DRAWER[name])
            opened.append(bool(vis))
            snap(pg, '14-modal-' + name)
            pg.keyboard.press('Escape')
            pg.wait_for_timeout(400)
        ok('[%s] 모달 3종(우주 쿠키·AI·피드백) 열림' % VP, all(opened), {'opened': opened})

        # 12) 전체 가로 넘침(최종)
        final = pg.evaluate(METRICS, None)
        ok('[%s] 전체 문서 가로 넘침 %dpx' % (VP, final['overflow']), final['overflow'] <= 1, final)

        pg.wait_for_timeout(300)
        ctx.close()
        br.close()

    print('\nJS 오류 %d · 네트워크 실패 %d' % (len(errs), len(net)))
    ok('[%s] 콘솔·페이지 오류 0건' % VP, len(errs) == 0, errs[:5])
    fails = [c for c in RES if not c['ok']]
    print('통과 %d · 실패 %d' % (len(RES) - len(fails), len(fails)))
    json.dump({'base': BASE, 'vp': VP, 'checks': RES, 'errs': errs, 'net': net[:10]},
              open(os.path.join(OUT, 'sweep-%s.json' % VP), 'w'), ensure_ascii=False, indent=1)
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
