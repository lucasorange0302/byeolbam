#!/usr/bin/env python3
# 별너울 · 라이브 뷰 확장 검증 (별 상세·별자리·조준 마커·별자리 선 클리핑) + 퀴즈 문제 수
#   로컬:   python3 tools/test_live_extras.py
#   실서버: python3 tools/test_live_extras.py https://parallax-kr.vercel.app/ https://lucasorange0302.github.io/parallax/
#
# 확인하는 것
#   A  별을 누르면 소속 별자리가 부제·사실 칸에 바로 보이고 ✨ 별자리 버튼으로 이어짐
#   B  대표 도감에 없는 별도 「도감에서 보기」가 항상 있고, 전체 도감/별 상세 카드가 열림
#   C  전체 도감의 어두운 천체를 조준하면 라이브 하늘 그 자리에 🎯 마커가 그려지고 눌러서 정보가 열림
#   D  별자리 한쪽 별이 시야 밖/뒤로 넘어가도 연결선이 화면 가장자리까지 그려짐(클리핑)
#   E  퀴즈 문제 수 5 · 10 · 20 · 50 · 100 — 실제 N문제가 출제되고 끝까지 풀림
import functools
import http.server
import pathlib
import socketserver
import sys
import threading
import urllib.parse

from playwright.sync_api import sync_playwright

BASE = pathlib.Path(__file__).resolve().parent.parent
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')

FAILS, PASSES = [], []


def check(name, ok, detail=''):
    (PASSES if ok else FAILS).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + (('  · ' + str(detail)) if detail != '' else ''))


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def local_server():
    handler = functools.partial(Q, directory=str(BASE))
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, 'http://127.0.0.1:%d' % srv.server_address[1]


def open_page(br, root, file='mobile.html', w=390, h=844, mobile=True):
    ctx = br.new_context(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile,
                         locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA if mobile else None)
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); } catch (e) {}")
    pg = ctx.new_page()
    errs = []

    def on_console(m):
        if m.type == 'error' and not m.text.startswith('Failed to load resource'):
            errs.append('console: ' + m.text)
    pg.on('console', on_console)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.goto(urllib.parse.urljoin(root, 'mobile.html' if mobile else 'desktop.html'), wait_until='load')
    pg.wait_for_timeout(1800)
    pg.evaluate("""() => {
      const w = document.getElementById('bwWelcome');
      if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; w.remove(); }
      document.querySelectorAll('.bww-back').forEach(e => e.remove());
      const fv = document.getElementById('firstVisit');
      if (fv) { const k = fv.querySelector('[data-fv="keep"]'); if (k) k.click(); fv.hidden = true; }
    }""")
    pg.wait_for_timeout(250)
    return ctx, pg, errs


def scenario_live(br, root):
    ctx, pg, errs = open_page(br, root)
    # A · 별 → 소속 별자리
    a = pg.evaluate("""() => {
      window.LiveSky.info('star', '베텔게우스');
      const box = document.getElementById('liveInfo');
      return {
        shown: box && !box.hidden,
        sub: (box.querySelector('.li-head p') || {}).textContent || '',
        facts: [...box.querySelectorAll('.li-fact')].map(e => e.textContent.replace(/\\s+/g, ' ').trim()),
        conBtn: [...box.querySelectorAll('.li-actions button')].some(b => b.getAttribute('data-li-con'))
      };
    }""")
    check('A 별 정보 — 부제에 소속 별자리', '오리온자리' in a['sub'], a['sub'])
    check('A 별 정보 — 사실 칸에 별자리', any('별자리' in f and '오리온자리' in f for f in a['facts']), a['facts'])
    check('A 별 정보 — ✨ 별자리 버튼', a['conBtn'] is True)
    con = pg.evaluate("""() => {
      const b = document.querySelector('#liveInfo [data-li-con]');
      if (!b) return null;
      b.click();
      const t = document.getElementById('modalTitle');
      return { title: t ? t.textContent : null, open: !document.getElementById('modal').hidden };
    }""")
    check('A ✨ 버튼 — 별자리 상세가 열림', bool(con) and con['open'] and con['title'] == '오리온자리', con)
    pg.evaluate("() => { const b = document.querySelector('#modal [data-close]'); if (b) b.click(); }")
    pg.wait_for_timeout(200)

    # B · 대표 도감에 없는 별 → 「도감에서 보기」 항상
    b = pg.evaluate("""() => {
      const D = window.SKY_DATA;
      const inCat = {}; D.catalog.forEach(o => { inCat[o.name] = 1; });
      const st = D.stars.find(s => !inCat[s[0]] && s[3] < 5);
      window.LiveSky.info('star', st[0]);
      const box = document.getElementById('liveInfo');
      const btns = [...box.querySelectorAll('.li-actions button')].map(x => x.textContent.trim());
      return { name: st[0], btns, hasObj: !!box.querySelector('[data-li-obj], [data-li-wide], [data-li-card]') };
    }""")
    check('B 도감 밖 별 — 「도감에서 보기」 버튼 있음', b['hasObj'] is True, b['btns'])
    card = pg.evaluate("""() => {
      const box = document.getElementById('liveInfo');
      const wide = box.querySelector('[data-li-wide]');
      const card = box.querySelector('[data-li-card]');
      const btn = wide || card;
      if (!btn) return { how: 'none' };
      btn.click();
      return { how: wide ? 'wide' : 'card', open: !document.getElementById('modal').hidden,
               title: (document.getElementById('modalTitle') || {}).textContent };
    }""")
    check('B 도감에서 보기 — 전체 도감/별 상세 카드가 열림',
          card['how'] in ('wide', 'card') and card['open'] and card['title'], card)
    pg.evaluate("() => { const b = document.querySelector('#modal [data-close]'); if (b) b.click(); }")
    pg.wait_for_timeout(200)

    # C · 어두운 천체 조준 → 마커
    m = pg.evaluate("""() => { window.OneulBam.aimRaDec(30.0, 40.0, 'NGC 9999'); return window.LiveSky.aimMarker(); }""")
    pg.wait_for_timeout(1300)
    hits = pg.evaluate("""() => window.LiveSky.hits().filter(h => h.kind === 'aim').map(h => ({ x: Math.round(h.x), y: Math.round(h.y), name: h.name }))""")
    check('C 조준 마커 — 기본 캔버스에 없는 천체는 마커로 표시', m['marker'] is True, m)
    check('C 조준 마커 — 캔버스에 터치 대상으로 들어감', len(hits) == 1, hits)
    tap = pg.evaluate("""() => {
      const h = window.LiveSky.hits().filter(x => x.kind === 'aim')[0];
      if (!h) return null;
      const st = document.getElementById('liveStage').getBoundingClientRect();
      const ev = new PointerEvent('pointerdown', { pointerId: 41, pointerType: 'touch', isPrimary: true, bubbles: true, clientX: st.left + h.x, clientY: st.top + h.y, buttons: 1 });
      const up = new PointerEvent('pointerup', { pointerId: 41, pointerType: 'touch', isPrimary: true, bubbles: true, clientX: st.left + h.x, clientY: st.top + h.y, buttons: 0 });
      const stg = document.getElementById('liveStage');
      stg.dispatchEvent(ev); stg.dispatchEvent(up);
      const box = document.getElementById('liveInfo');
      return { open: box && !box.hidden, title: (box.querySelector('.li-head h3') || {}).textContent };
    }""")
    check('C 조준 마커 — 눌러서 정보 창이 열림', bool(tap) and tap['open'] and tap['title'] == 'NGC 9999', tap)
    pg.evaluate("() => { const b = document.querySelector('#liveInfo [data-li-close]'); if (b) b.click(); window.LiveSky.aimClear(true); }")
    pg.wait_for_timeout(200)

    # D · 별자리 선 클리핑
    d = pg.evaluate("""() => {
      const D = window.SKY_DATA;
      const con = D.constellations.find(c => c.abbr === 'Ori');
      const i = con.lines[0][0], j = con.lines[0][1];
      const a = D.stars[i], b2 = D.stars[j];
      // 두 별 사이(정확히 한 별에 붙여)로 시선을 옮깁니다 — 반대편 별이 화면 밖으로 나갑니다
      const hor = window.Astro.equatorialToHorizontal(a[1], a[2], 37.2, 127.03, window.OneulBam.state.last.jd);
      window.LiveSky.conClippedReset();
      window.LiveSky.setView(hor.az, hor.alt, 5);
      return { a: a[0], b: b2[0], az: hor.az, alt: hor.alt };
    }""")
    pg.wait_for_timeout(500)
    d2 = pg.evaluate("""() => {
      const cv = document.getElementById('liveCanvas');
      const ctx = cv.getContext('2d');
      const W = cv.width, H = cv.height;
      const d = ctx.getImageData(0, 0, W, H).data;
      let blue = 0;
      for (let i = 0; i < d.length; i += 4) {
        const r = d[i], g = d[i + 1], b = d[i + 2];
        if (b > 70 && b > r + 25 && b > g + 8) blue++;      // 별자리 선(푸른색) 픽셀
      }
      return { clipped: window.LiveSky.conClipped(), blue: blue, W: W, H: H };
    }""")
    check('D 별자리 선 — 한쪽 별이 시야 밖이어도 선이 그려짐', d2['clipped'] > 0, d2)
    check('D 별자리 선 — 캔버스에 선 픽셀이 실제로 있음', d2['blue'] > 20, d2)

    # E · 퀴즈 문제 수
    pg.evaluate("() => { if (window.__views) window.__views.go('catalog'); }")
    pg.wait_for_timeout(400)
    pg.click('#tabQuiz')
    pg.wait_for_timeout(500)
    e = pg.evaluate("""() => ({
      chips: [...document.querySelectorAll('.quiz-count')].map(b => b.textContent.trim()),
      active: (document.querySelector('.quiz-count.is-active') || {}).textContent
    })""")
    check('E 퀴즈 — 문제 수 칩 5·10·20·50·100', e['chips'] == ['5문제', '10문제', '20문제', '50문제', '100문제'], e['chips'])
    check('E 퀴즈 — 기본 10문제', (e['active'] or '').strip() == '10문제', e['active'])
    for n in (5, 20, 50, 100):
        got = pg.evaluate("""(n) => {
          const chip = [...document.querySelectorAll('.quiz-count')].find(b => b.getAttribute('data-count') === String(n));
          if (!chip) return { err: 'no chip' };
          chip.click();
          const start = document.getElementById('quizStart');
          start.click();
          const total = window.ByeolQuiz.state.qs.length;
          const uniq = new Set(window.ByeolQuiz.state.qs.map(q => q.key)).size;
          // 끝까지 풀기 — 첫 보기부터 차례로 누릅니다
          let guard = 0;
          while (guard++ < n + 40) {
            const opts = [...document.querySelectorAll('.quiz-opt')];
            if (!opts.length) break;
            opts[0].click();
            const next = document.getElementById('qfNext');
            if (next) next.click();
          }
          const done = document.querySelector('.quiz-scorebig');
          return { total: total, uniq: uniq, result: done ? done.textContent.replace(/\\s+/g, ' ').trim() : null,
                   progress: (document.querySelector('.quiz-step') || {}).textContent || '' };
        }""", n)
        check('E 퀴즈 %d문제 — 실제 %d문제 출제(중복 없음)' % (n, n),
              got.get('total') == n and got.get('uniq') == n, got)
        check('E 퀴즈 %d문제 — 끝까지 풀고 결과 %d점 만점 표시' % (n, n),
              bool(got.get('result')) and ('/ %d' % n) in got['result'].replace('/', '/ ').replace('/  ', '/ '),
              got.get('result'))
        pg.evaluate("() => { const b = document.getElementById('quizOther') || document.getElementById('quizRetry'); if (b) b.click(); }")
        pg.wait_for_timeout(300)

    # F · 확대할수록 딥스카이 — 기본 시야 vs 확대
    pg.evaluate("() => { window.LiveSky.aimClear(true); window.LiveSky.setView(60, 35, 65); }")
    pg.wait_for_timeout(300)
    base_n = pg.evaluate("() => window.LiveSky.hits().filter(h => h.kind === 'wide').length")
    pg.evaluate("() => window.LiveSky.setView(60, 35, 48)")
    pg.wait_for_timeout(300)
    mid_n = pg.evaluate("() => window.LiveSky.hits().filter(h => h.kind === 'wide').length")
    pg.evaluate("() => window.LiveSky.setView(60, 35, 20)")
    pg.wait_for_timeout(300)
    zoom_n = pg.evaluate("() => window.LiveSky.hits().filter(h => h.kind === 'wide').length")
    check('F 기본 시야(65°) — 대표 도감만', base_n == 0, base_n)
    check('F 확대(48°) — 전체 도감 딥스카이가 나타남', mid_n > 3, mid_n)
    check('F 더 확대(20°) — 더 어두운 천체까지 후보에 들어옴', zoom_n >= 1, (mid_n, zoom_n))
    tap2 = pg.evaluate("""() => {
      const h = window.LiveSky.hits().filter(x => x.kind === 'wide')[0];
      if (!h) return null;
      window.LiveSky.info('wide', h.key);
      const box = document.getElementById('liveInfo');
      return { title: (box.querySelector('.li-head h3') || {}).textContent,
               sub: (box.querySelector('.li-head p') || {}).textContent,
               btns: [...box.querySelectorAll('.li-actions button')].map(b => b.textContent.trim()) };
    }""")
    check('F 확대 딥스카이 — 눌러서 정보 카드가 열림', bool(tap2) and bool(tap2['title']), tap2)
    check('F 확대 딥스카이 — 전체 도감 항목으로 이어짐',
          bool(tap2) and '전체 도감' in tap2['sub'] and '도감에서 보기' in tap2['btns'], tap2)
    pg.evaluate("() => { const b = document.querySelector('#liveInfo [data-li-close]'); if (b) b.click(); }")

    # G · 전천 지도 확대 단계 — 2026-11-29 부터 전천 지도에는 딥스카이(초록 DSO)를 그리지 않습니다.
    pg.evaluate("() => { if (window.__views) window.__views.go('skymap'); window.LiveSky.setView(60, 35, 65); }")
    pg.wait_for_timeout(700)
    sm_base = pg.evaluate("() => document.querySelectorAll('#skyMap [data-sky^=\"wide:\"]').length")
    pg.evaluate("() => window.__skyZoom(2.5)")
    pg.wait_for_timeout(700)
    sm_zoom = pg.evaluate("() => ({ n: document.querySelectorAll('#skyMap [data-sky^=\"wide:\"]').length, label: (document.getElementById('skyMapReset') || {}).textContent, stars: document.querySelectorAll('#skyMap [data-sky^=\"star:\"]').length })")
    check('G 전천 지도 1× — 딥스카이 확장 없음', sm_base == 0, sm_base)
    check('G 전천 지도 확대 — 초록 딥스카이 0개 · 별 히트는 그대로', sm_zoom['n'] == 0 and sm_zoom['stars'] > 0, sm_zoom)
    check('라이브 확장 시나리오 콘솔 오류 0건', len(errs) == 0, errs[:5])
    ctx.close()


def main():
    arg = [x for x in sys.argv[1:] if not x.startswith('-')]
    srv = None
    if arg:
        root = arg[0] if arg[0].endswith('/') else arg[0] + '/'
    else:
        srv, root = local_server()
        root += '/'
    with sync_playwright() as p:
        br = p.chromium.launch(args=['--no-sandbox'])
        for base in ([root] if not arg else arg):
            base = base if base.endswith('/') else base + '/'
            if len(arg) > 1:
                print('\n=== ' + base + ' ===')
            scenario_live(br, base)
        br.close()
    if srv:
        srv.shutdown()
    print('\n=== 통과 %d · 실패 %d ===' % (len(PASSES), len(FAILS)))
    if FAILS:
        print('실패:', FAILS)
        sys.exit(1)


main()
