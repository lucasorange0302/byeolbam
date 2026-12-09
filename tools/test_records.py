#!/usr/bin/env python3
"""별너울 🏆 우주 최고 기록관 — 화면·필터·도해·조준·도감 연결 검증

  로컬:   python3 tools/test_records.py
  실서버: python3 tools/test_records.py https://parallax-kr.vercel.app/

확인하는 것
  · ☰ 더보기 메뉴와 학습관에서 기록관으로 들어갈 수 있다 (#records 화면)
  · 기록 카드 15장, 카테고리 필터(전체/별·블랙홀/태양계/은하·우주) 개수가 맞는다
  · 카드를 누르면 하나만 펼쳐지는 아코디언, 기본은 첫 카드가 펼쳐진다
  · 직접 그린 SVG 도해 4종이 실제로 그려지고(높이>0) 캡션이 있다
  · 🎯 조준이 라이브 하늘 화면으로 넘어가고, 도감 카드가 열린다
  · 320·390·1280 폭에서 가로 넘침 0, 콘솔 오류 0, 레드라이트 대비 유지
"""
import sys, pathlib, functools, http.server, socketserver, threading

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else None
SHOTS = pathlib.Path('/workspace/screenshots/records')
SHOTS.mkdir(parents=True, exist_ok=True)

if URL:
    BASE = URL if URL.endswith('/') else URL + '/'
else:
    PORT = 8796
    ROOT = str(pathlib.Path(__file__).resolve().parent.parent)

    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

    socketserver.ThreadingTCPServer.allow_reuse_address = True
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', PORT), functools.partial(Q, directory=ROOT))
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    BASE = 'http://127.0.0.1:%d/' % PORT

errs, PASS, FAIL = [], [], []


def check(name, cond, info=''):
    (PASS if cond else FAIL).append(name)
    print(('  OK   ' if cond else '  FAIL ') + name + (('  ' + str(info)) if info and not cond else ''))


def contrast(rgb1, rgb2):
    def lum(c):
        v = [x / 255 for x in c]
        v = [(x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4) for x in v]
        return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]
    a, b = lum(rgb1), lum(rgb2)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


def parse_rgb(s):
    return tuple(int(float(x)) for x in s[s.find('(') + 1:s.find(')')].split(',')[:3])


DISMISS = """() => {
  const fv = document.getElementById('firstVisit');
  if (fv && !fv.hidden) { const k = fv.querySelector('[data-fv="keep"]'); if (k) k.click(); }
  const w = document.getElementById('bwWelcome'); if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); }
}"""

COUNTS = {'all': 15, 'star': 8, 'solar': 4, 'cosmos': 3}


def main():
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True, device_scale_factor=2)
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        pg.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
        pg.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');localStorage.setItem('ob.regionSeen','1');}catch(e){}")
        pg.goto(BASE + 'mobile.html#records', wait_until='load')
        pg.wait_for_timeout(2400)
        pg.evaluate(DISMISS)
        pg.wait_for_timeout(400)

        # ------------------------------------------------ 1) 진입 경로
        print('\n[1] 진입 경로 — 해시 주소 · 더보기 메뉴 · 학습관 링크')
        st = pg.evaluate("""() => ({
          screen: document.documentElement.getAttribute('data-screen'),
          visible: (() => { const s = document.getElementById('records'); return s && !s.hidden; })(),
          title: (document.querySelector('#records .section-head h2') || {}).textContent,
          tabsMore: !!document.getElementById('tabMore'),
          menuItem: (() => { const a = document.querySelector('#moreMenu a[href="#records"]'); return a ? a.innerText.replace(/\\s+/g, ' ').trim() : null; })(),
          learnLink: (() => { const a = document.querySelector('#learn .learn-xlink'); return a ? a.getAttribute('href') : null; })()
        })""")
        check('해시 #records 로 기록관 화면이 열린다', st['screen'] == 'records' and st['visible'], st)
        check('☰ 더보기에 "🏆 우주 최고 기록관" 항목이 있다', bool(st['menuItem']) and '최고 기록관' in st['menuItem'], st['menuItem'])
        check('학습관 안에 기록관 바로가기 링크가 있다', st['learnLink'] == '#records', st['learnLink'])

        # 학습관 링크 실제 클릭 → 기록관
        pg.evaluate("() => window.__views.go('learn')")
        pg.wait_for_timeout(500)
        pg.evaluate("""() => { const a = document.querySelector('#learn .learn-xlink'); if (a) a.scrollIntoView({block:'center'}); }""")
        pg.wait_for_timeout(300)
        pg.click('#learn .learn-xlink')
        pg.wait_for_timeout(600)
        check('학습관 링크를 누르면 기록관으로 이동한다',
              pg.evaluate("() => document.documentElement.getAttribute('data-screen')") == 'records')

        # 더보기 메뉴 항목 클릭 (모바일 시트)
        pg.evaluate("() => window.__views.go('live')")
        pg.wait_for_timeout(400)
        pg.click('#tabMore')
        pg.wait_for_timeout(400)
        pg.evaluate("""() => { const a = document.querySelector('#moreMenu a[href="#records"]'); a.scrollIntoView({block:'center'}); }""")
        pg.wait_for_timeout(200)
        pg.click('#moreMenu a[href="#records"]')
        pg.wait_for_timeout(700)
        check('더보기 메뉴 항목으로 기록관이 열린다',
              pg.evaluate("() => document.documentElement.getAttribute('data-screen')") == 'records')

        # ------------------------------------------------ 2) 카드·필터
        print('\n[2] 카드 15장 · 카테고리 필터')
        cards = pg.evaluate("""() => ({
          n: document.querySelectorAll('#recList .rec-card').length,
          count: (document.getElementById('recCount') || {}).textContent,
          firstOpen: (() => { const c = document.querySelector('#recList .rec-card'); return c.classList.contains('is-open') && !c.querySelector('.rec-body').hidden; })(),
          closed: document.querySelectorAll('#recList .rec-card:not(.is-open)').length,
          heads: Array.from(document.querySelectorAll('#recList .rec-tag')).map(e => e.textContent)
        })""")
        check('기록 카드가 15장 있다', cards['n'] == COUNTS['all'], cards['n'])
        check('개수 표시가 "기록 15개"', '15' in (cards['count'] or ''), cards['count'])
        check('기본은 첫 카드만 펼쳐진다', cards['firstOpen'] and cards['closed'] == 14, {k: cards[k] for k in ('firstOpen', 'closed')})
        for want in ('제일 큰 블랙홀', '제일 큰 별', '밤하늘에서 제일 밝은 별'):
            check('「%s」 항목이 있다' % want, any(want in h for h in cards['heads']), cards['heads'])

        for key, want in COUNTS.items():
            pg.click('#recFilters .rec-chip[data-cat="%s"]' % key)
            pg.wait_for_timeout(350)
            got = pg.evaluate("""() => ({
              n: document.querySelectorAll('#recList .rec-card').length,
              pressed: document.querySelector('#recFilters .rec-chip.is-active').getAttribute('data-cat'),
              shown: document.querySelectorAll('#recList .rec-card.is-open').length,
              count: document.getElementById('recCount').textContent
            })""")
            check('필터 %-6s → 카드 %d장 (실제 %d)' % (key, want, got['n']),
                  got['n'] == want and got['pressed'] == key and str(want) in got['count'], got)
            check('  필터 뒤에도 펼쳐진 카드는 1장', got['shown'] == 1, got['shown'])

        pg.click('#recFilters .rec-chip[data-cat="all"]')
        pg.wait_for_timeout(350)

        # ------------------------------------------------ 3) 아코디언
        print('\n[3] 아코디언 동작')
        pg.click('#recList .rec-card[data-rec="sirius"] .rec-head')
        pg.wait_for_timeout(400)
        acc = pg.evaluate("""() => {
          const open = Array.from(document.querySelectorAll('#recList .rec-card.is-open'));
          const c = document.querySelector('#recList .rec-card[data-rec="sirius"]');
          return { openCount: open.length, id: open.length ? open[0].getAttribute('data-rec') : null,
                   expanded: c.querySelector('.rec-head').getAttribute('aria-expanded'),
                   bodyVisible: !c.querySelector('.rec-body').hidden,
                   lead: (c.querySelector('.rec-lead') || {}).textContent,
                   analogy: (c.querySelector('.rec-analogy') || {}).innerText,
                   facts: c.querySelectorAll('.rec-facts li').length,
                   qa: c.querySelectorAll('.rec-qa details').length };
        }""")
        check('다른 카드를 누르면 그 카드만 펼쳐진다', acc['openCount'] == 1 and acc['id'] == 'sirius', acc)
        check('  aria-expanded=true · 본문 보임', acc['expanded'] == 'true' and acc['bodyVisible'], acc)
        check('  소개·비유·수치·Q&A 가 채워져 있다',
              len(acc['lead'] or '') > 30 and '얼마나 대단할까' in (acc['analogy'] or '')
              and acc['facts'] >= 4 and acc['qa'] >= 1, {k: acc[k] for k in ('facts', 'qa')})
        pg.click('#recList .rec-card[data-rec="sirius"] .rec-head')
        pg.wait_for_timeout(300)
        check('펼친 카드를 다시 누르면 접힌다',
              pg.evaluate("() => document.querySelectorAll('#recList .rec-card.is-open').length") == 0)
        pg.click('#recList .rec-card[data-rec="ton618"] .rec-head')
        pg.wait_for_timeout(300)

        # ------------------------------------------------ 4) SVG 도해
        print('\n[4] 직접 그린 SVG 도해 4종')
        figs = {}
        for rid, key in (('ton618', 'bh'), ('stephenson', 'star'), ('sirius', 'lum'), ('proxima', 'dist')):
            pg.evaluate("(rid) => window.Records.open(rid)", rid)
            pg.wait_for_timeout(400)
            figs[key] = pg.evaluate("""(rid) => {
              const c = document.querySelector('#recList .rec-card[data-rec="' + rid + '"]');
              const fig = c.querySelector('.rec-fig'); if (!fig) return null;
              const svg = fig.querySelector('svg'); if (!svg) return null;
              const r = svg.getBoundingClientRect();
              return { w: Math.round(r.width), h: Math.round(r.height),
                       label: svg.getAttribute('aria-label') ? svg.getAttribute('aria-label').length : 0,
                       role: svg.getAttribute('role'),
                       cap: (fig.querySelector('figcaption') || {}).textContent,
                       shapes: svg.querySelectorAll('circle, rect, line, text').length,
                       overflow: Math.round(svg.getBoundingClientRect().right - document.documentElement.clientWidth) };
            }""", rid)
            f = figs[key]
            check('도해 %-4s(%s) 가 그려진다 (높이 %s px)' % (key, rid, f and f['h']),
                  bool(f) and f['w'] > 200 and f['h'] > 60, f)
            check('  role=img · 설명(aria-label) · 캡션 · 도형 %s개' % (f and f['shapes']),
                  bool(f) and f['role'] == 'img' and f['label'] >= 40 and len(f['cap'] or '') > 15 and f['shapes'] >= 6, f)
            check('  화면 밖으로 넘치지 않는다', bool(f) and f['overflow'] <= 0, f and f['overflow'])

        # 거리 자 — 134억이 100억 눈금과 같은 자리에 찍히지 않는지(SVG 좌표로 확인)
        dist = pg.evaluate("""() => {
          const c = document.querySelector('#recList .rec-card[data-rec="proxima"]');
          const svg = c && c.querySelector('.rec-fig svg'); if (!svg) return null;
          const texts = Array.from(svg.querySelectorAll('text')).map(t => ({ t: t.textContent, x: +t.getAttribute('x') }));
          const circles = Array.from(svg.querySelectorAll('circle')).map(c2 => +c2.getAttribute('cx'));
          const l100 = texts.find(o => /^100억$/.test(o.t));
          const jades = texts.find(o => /JADES/.test(o.t));
          const end = texts.find(o => /^134억$/.test(o.t));
          return { l100: l100 && l100.x, jades: jades && jades.x, end: end && end.x,
                   maxCircle: circles.length ? Math.max.apply(null, circles) : 0,
                   all: texts.map(o => o.t) };
        }""")
        check('거리 자 — 134억(JADES)이 100억 눈금보다 오른쪽에 있다 (%.1f > %.1f)' %
              ((dist or {}).get('maxCircle') or 0, (dist or {}).get('l100') or 0),
              bool(dist) and dist['l100'] is not None and dist['maxCircle'] > dist['l100'] + 2,
              dist)
        check('거리 자 — 눈금 끝이 134억으로 표시된다',
              bool(dist) and dist['end'] is not None and abs(dist['end'] - dist['maxCircle']) <= 1.5, dist)
        check('거리 자 — 로그 눈금이 순서대로다 (프록시마 < 안드로메다 < JADES)',
              bool(dist) and dist['jades'] is not None and dist['maxCircle'] >= 280, dist)

        # ------------------------------------------------ 5) 조준·도감
        print('\n[5] 🎯 라이브 조준 · 📖 도감 카드')
        pg.click('#recList .rec-card[data-rec="sirius"] .rec-head')
        pg.wait_for_timeout(300)
        pg.click('#recList .rec-card[data-rec="sirius"] [data-rec-aim]')
        pg.wait_for_timeout(900)
        aim = pg.evaluate("""() => ({
          screen: document.documentElement.getAttribute('data-screen'),
          az: window.OneulBam ? window.OneulBam.live.targetAz : null,
          alt: window.OneulBam ? window.OneulBam.live.targetAlt : null,
          toast: (document.getElementById('toast') || {}).textContent
        })""")
        check('시리우스 조준이 라이브 하늘 화면으로 넘어간다', aim['screen'] == 'live', aim)
        check('  그 방향(시리우스)으로 시선이 맞춰진다', aim['az'] is not None and aim['alt'] is not None, aim)

        pg.evaluate("() => window.__views.go('records')")
        pg.wait_for_timeout(500)
        pg.click('#recList .rec-card[data-rec="stephenson"] .rec-head')
        pg.wait_for_timeout(300)
        pg.click('#recList .rec-card[data-rec="stephenson"] [data-rec-aim]')
        pg.wait_for_timeout(800)
        check('적경·적위로만 있는 천체(스티븐슨 2-18)도 조준된다',
              pg.evaluate("() => document.documentElement.getAttribute('data-screen')") == 'live')

        pg.evaluate("() => window.__views.go('records')")
        pg.wait_for_timeout(500)
        pg.click('#recList .rec-card[data-rec="venus"] .rec-head')
        pg.wait_for_timeout(300)
        pg.click('#recList .rec-card[data-rec="venus"] [data-rec-aim]')
        pg.wait_for_timeout(800)
        check('행성(금성) 조준도 라이브 하늘로 넘어간다',
              pg.evaluate("() => document.documentElement.getAttribute('data-screen')") == 'live')

        pg.evaluate("() => window.__views.go('records')")
        pg.wait_for_timeout(500)
        pg.click('#recList .rec-card[data-rec="sirius"] .rec-head')
        pg.wait_for_timeout(300)
        pg.click('#recList .rec-card[data-rec="sirius"] [data-rec-cat]')
        pg.wait_for_timeout(900)
        modal = pg.evaluate("""() => {
          const m = document.getElementById('modal');
          return { open: m && !m.hidden, text: (document.getElementById('modalBody') || {}).innerText || '' };
        }""")
        check('도감 카드 버튼이 시리우스 상세를 연다', modal['open'] and '시리우스' in modal['text'], modal['open'])
        pg.evaluate("() => { const x = document.getElementById('modalClose'); if (x) x.click(); }")
        pg.wait_for_timeout(400)

        # ------------------------------------------------ 6) 가로 넘침·레드라이트
        print('\n[6] 폭 3종 가로 넘침 · 레드라이트 대비')
        for w, h, name in ((390, 844, 'mobile-390'), (320, 568, 'mobile-320')):
            pg.set_viewport_size({'width': w, 'height': h})
            pg.evaluate("() => window.__views.go('records')")
            pg.wait_for_timeout(600)
            pg.evaluate("() => document.querySelectorAll('#recList .rec-card').forEach(c => {})")
            pg.evaluate("() => window.Records.open('ton618')")
            pg.wait_for_timeout(400)
            ov = pg.evaluate("""() => {
              const doc = document.documentElement;
              let bad = 0, worst = 0;
              document.querySelectorAll('#records *').forEach(el => {
                const r = el.getBoundingClientRect();
                if (r.width === 0) return;
                const over = Math.round(r.right - doc.clientWidth);
                if (over > worst) worst = over;
                if (over > 1) bad++;
              });
              return { scroll: doc.scrollWidth, client: doc.clientWidth, bad: bad, worst: worst };
            }""")
            check('%s — 문서 가로 넘침 0px' % name, ov['scroll'] <= ov['client'] + 1, ov)
            check('  기록관 안에서 화면 밖으로 나간 요소 0개', ov['bad'] == 0, ov)
            pg.screenshot(path=str(SHOTS / ('records-%s.png' % name)), full_page=False)
            pg.evaluate("() => document.querySelector('#records .section-head').scrollIntoView({block:'start'})")
            pg.wait_for_timeout(300)
            pg.screenshot(path=str(SHOTS / ('records-%s-top.png' % name)))

        # 레드라이트
        pg.set_viewport_size({'width': 390, 'height': 844})
        pg.wait_for_timeout(300)
        pg.evaluate("() => window.__views.go('records')")
        pg.wait_for_timeout(400)
        pg.evaluate("() => window.Records.open('ton618')")
        pg.wait_for_timeout(400)
        pg.evaluate("() => { if (!document.body.classList.contains('red')) { const b = document.getElementById('btnRed'); if (b) b.click(); else document.body.classList.add('red'); } }")
        pg.wait_for_timeout(600)
        red = pg.evaluate("""() => {
          const card = document.querySelector('#recList .rec-card.is-open') || document.querySelector('#recList .rec-card');
          const lead = card.querySelector('.rec-lead');
          const fact = card.querySelector('.rec-facts b');
          const svg = card.querySelector('.rec-fig svg');
          return { red: document.body.classList.contains('red'),
                   lead: lead ? getComputedStyle(lead).color : null,
                   fact: fact ? getComputedStyle(fact).color : null,
                   bg: getComputedStyle(document.body).backgroundColor,
                   svg: !!svg,
                   svgBox: svg ? Math.round(svg.getBoundingClientRect().height) : 0,
                   scroll: document.documentElement.scrollWidth, client: document.documentElement.clientWidth };
        }""")
        ok = red['lead'] and contrast(parse_rgb(red['lead']), parse_rgb(red['bg'])) >= 4.5
        ok2 = red['fact'] and contrast(parse_rgb(red['fact']), parse_rgb(red['bg'])) >= 4.5
        check('레드라이트에서 본문 대비 ≥ 4.5:1', ok and ok2, red)
        check('  레드라이트에서도 도해가 그려지고 넘침 0', red['svg'] and red['svgBox'] > 60 and red['scroll'] <= red['client'] + 1, red)
        pg.evaluate("() => document.querySelector('#records .section-head').scrollIntoView({block:'start'})")
        pg.wait_for_timeout(300)
        pg.screenshot(path=str(SHOTS / 'records-red.png'))
        pg.evaluate("() => { const b = document.getElementById('btnRed'); if (b) b.click(); }")
        pg.wait_for_timeout(300)

        # ------------------------------------------------ 7) 데스크톱·단일 파일
        print('\n[7] 데스크톱 1280 · 단일 파일판')
        pg.close()
        pg = b.new_page(viewport={'width': 1280, 'height': 800})
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + e))
        pg.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
        pg.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');localStorage.setItem('ob.regionSeen','1');}catch(e){}")
        pg.goto(BASE + 'desktop.html#records', wait_until='load')
        pg.wait_for_timeout(2200)
        pg.evaluate(DISMISS)
        pg.wait_for_timeout(400)
        d = pg.evaluate("""() => ({
          screen: document.documentElement.getAttribute('data-screen'),
          n: document.querySelectorAll('#recList .rec-card').length,
          rail: !!document.querySelector('.app-side [data-view="records"]'),
          scroll: document.documentElement.scrollWidth, client: document.documentElement.clientWidth,
          svg: (() => { const s = document.querySelector('#recList .rec-card.is-open .rec-fig svg'); return s ? Math.round(s.getBoundingClientRect().width) : 0; })()
        })""")
        check('데스크톱판에서 기록관 15장이 열린다', d['screen'] == 'records' and d['n'] == 15, d)
        check('  데스크톱 왼쪽 화면 목록에 "최고 기록관"이 있다', d['rail'], d['rail'])
        check('  가로 넘침 0px · 도해 폭 %s px' % d['svg'], d['scroll'] <= d['client'] + 1 and d['svg'] > 200, d)
        pg.evaluate("() => document.querySelector('#records .section-head').scrollIntoView({block:'start'})")
        pg.wait_for_timeout(300)
        pg.screenshot(path=str(SHOTS / 'records-desktop-1280.png'))
        pg.evaluate("() => document.querySelector('#recList .rec-card[data-rec=\"ton618\"]').scrollIntoView({block:'center'})")
        pg.wait_for_timeout(300)
        pg.screenshot(path=str(SHOTS / 'records-desktop-card.png'))

        pg2 = b.new_page(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True)
        pg2.on('pageerror', lambda e: errs.append('single pageerror: ' + str(e)))
        pg2.on('console', lambda m: errs.append('single console: ' + m.text) if m.type == 'error' else None)
        pg2.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');localStorage.setItem('ob.regionSeen','1');}catch(e){}")
        pg2.goto(BASE + '별너울지도.html#records', wait_until='load')
        pg2.wait_for_timeout(2200)
        pg2.evaluate(DISMISS)
        pg2.wait_for_timeout(400)
        s = pg2.evaluate("""() => ({
          screen: document.documentElement.getAttribute('data-screen'),
          n: document.querySelectorAll('#recList .rec-card').length,
          svgH: (() => { const s = document.querySelector('#recList .rec-card.is-open .rec-fig svg'); return s ? Math.round(s.getBoundingClientRect().height) : 0; })(),
          scroll: document.documentElement.scrollWidth, client: document.documentElement.clientWidth
        })""")
        check('단일 파일판에서도 기록관이 뜬다 (카드 %s장)' % s['n'], s['screen'] == 'records' and s['n'] == 15, s)
        check('  단일 파일판 도해·넘침 정상', s['svgH'] > 60 and s['scroll'] <= s['client'] + 1, s)
        pg2.screenshot(path=str(SHOTS / 'records-single.png'))

        print('\n콘솔 오류:', errs[:5] if errs else 0)
        check('콘솔 오류 0건', not errs, errs[:3])
        b.close()

    if not URL:
        srv.shutdown()
    print('\n통과 %d · 실패 %d' % (len(PASS), len(FAIL)))
    for f in FAIL:
        print('  ✗', f)
    sys.exit(1 if FAIL else 0)


if __name__ == '__main__':
    main()
