#!/usr/bin/env python3
"""별너울 v3.3 — 학습관 심화 11단원 · 새 도해 18종 검증

  로컬:   python3 tools/test_learn_v33.py
  실서버: python3 tools/test_learn_v33.py https://parallax-kr.vercel.app/

확인하는 것
  · 대학 심화 단계가 「관측·측정·항성물리」 + 「천체물리·우주론 심화(11단원)」 두 묶음으로 나뉜다
  · 11단원이 모두 있고, 기본은 접힌 채 시작한다
  · 단원마다 기대한 도해가 붙고 SVG 안에 NaN·undefined가 없다
  · 도해의 글자가 viewBox 밖으로 크게 넘치지 않는다
  · 펼치면 본문·더 깊이·수치표가 보인다 (원리·수식·오개념·탐구 질문 포함)
  · 개념 검색 11종이 각각 해당 단원을 찾는다
  · 단원 앵커 주소(#lu-college-N)로 바로 열린다
  · 글자 크기 「크게」·레드라이트 대비가 새 단원에도 적용된다
  · 기존 단원(초·중·고·융합·대학 61개)과 기존 도해가 그대로 남아 있다 (회귀)
  · 콘솔 오류 0
"""
import sys, pathlib, functools, http.server, socketserver, threading

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else None
SHOTS = pathlib.Path('/workspace/screenshots/learn33')
SHOTS.mkdir(parents=True, exist_ok=True)

if URL:
    BASE = URL if URL.endswith('/') else URL + '/'
else:
    PORT = 8793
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


UNITS = [
    ('핵융합과 원소의 기원', ['onion-shell', 'binding-energy']),
    ('암흑물질 · 암흑에너지', ['cosmic-budget', 'scale-factor', 'hubble-tension']),
    ('블랙홀 — 사건의 지평선', ['blackhole']),
    ('중성자별 · 펄서 · 킬로노바', ['pulsar-kilonova']),
    ('급팽창(인플레이션)', ['inflation']),
    ('중력렌즈와 아인슈타인 고리', ['lens-geometry']),
    ('제임스 웹(JWST)', ['jwst-l2']),
    ('페르미 역설', ['drake', 'kardashev', 'great-filter']),
    ('항성의 진화 — 질량이 운명', ['stellar-branch']),
    ('은하의 생성과 진화', ['galaxy-merge', 'hubble-fork']),
    ('성운과 성단 — 별이 태어나는 곳', ['nebula-cycle', 'nebula-types']),
]

SEARCH = [
    ('r-과정', '핵융합과 원소의 기원'),
    ('허블 텐션', '암흑물질 · 암흑에너지'),
    ('호킹', '블랙홀'),
    ('TOV', '중성자별'),
    ('e-folds', '급팽창'),
    ('아인슈타인 고리', '중력렌즈'),
    ('라그랑주', '제임스 웹'),
    ('대여과기', '페르미 역설'),
    ('주계열 수명', '항성의 진화'),
    ('허블 분류', '은하의 생성과 진화'),
    ('진스', '성운과 성단'),
]

ALL_FIG_KEYS = ['onion-shell', 'binding-energy', 'cosmic-budget', 'scale-factor', 'hubble-tension',
                'blackhole', 'pulsar-kilonova', 'inflation', 'lens-geometry', 'jwst-l2',
                'drake', 'kardashev', 'great-filter', 'stellar-branch', 'galaxy-merge',
                'hubble-fork', 'nebula-cycle', 'nebula-types']
OLD_FIG_KEYS = ['parallax', 'eclipse', 'seasons', 'hr-evolution', 'hubble', 'spectral', 'cepheid',
                'sky-motion', 'cmb-recomb', 'cmb-spectrum', 'cmb-peaks', 'ladder', 'sunspot',
                'gravlens', 'cluster-cmd', 'small-bodies', 'binary']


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


def boot(pg, url):
    pg.goto(url, wait_until='load')
    pg.wait_for_timeout(2200)
    pg.evaluate("""() => {
      const fv = document.getElementById('firstVisit');
      if (fv && !fv.hidden) { const k = fv.querySelector('[data-fv="keep"]'); if (k) k.click(); }
      const w = document.getElementById('bwWelcome'); if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); }
    }""")
    pg.wait_for_timeout(350)


def main():
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True, device_scale_factor=2)
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        pg.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
        pg.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');localStorage.setItem('ob.regionSeen','1');}catch(e){}")
        boot(pg, BASE + 'mobile.html#learn')

        # ------------------------------------------------ 1) 도해 등록
        print('\n[1] 도해 18종 등록 · 기존 도해 유지')
        keys = pg.evaluate("() => window.LearnFigs ? window.LearnFigs.keys : []")
        missing = [k for k in ALL_FIG_KEYS if k not in keys]
        check('새 도해 18종이 LearnFigs 에 등록됐다', not missing, missing)
        lost = [k for k in OLD_FIG_KEYS if k not in keys]
        check('기존 도해 17종이 그대로 남아 있다', not lost, lost)
        check('도해 키가 중복되지 않는다', len(keys) == len(set(keys)), len(keys))

        # ------------------------------------------------ 2) 단계·묶음
        print('\n[2] 대학 심화 — 두 묶음')
        pg.evaluate("() => document.querySelector('.learn-level[data-level=\"college\"]').click()")
        pg.wait_for_timeout(450)
        groups = pg.evaluate("""() => Array.from(document.querySelectorAll('#learnUnits .learn-group')).map(g => ({
          t: (g.querySelector('h4') || {}).textContent, b: (g.querySelector('.lg-badge') || {}).textContent }))""")
        check('묶음 머리 2개 (관측·측정 / 천체물리·우주론 심화)', len(groups) == 2, groups)
        check('  두 번째 묶음 이름과 11단원 배지', len(groups) == 2 and '천체물리' in (groups[1]['t'] or '') and '11' in (groups[1]['b'] or ''), groups)
        total = pg.evaluate("() => document.querySelectorAll('#learnUnits .learn-unit').length")
        check('대학 심화 단원 25개 (기존 14 + 신규 11)', total == 25, total)

        # ------------------------------------------------ 3) 단원별 확인
        print('\n[3] 새 11단원 — 접힘·도해·본문')
        for i, (title, figkeys) in enumerate(UNITS):
            found = pg.evaluate("""(t) => {
              const units = Array.from(document.querySelectorAll('#learnUnits .learn-unit'));
              const u = units.find(x => (x.querySelector('.lu-title') || {}).textContent.indexOf(t) >= 0);
              if (!u) return null;
              const body = u.querySelector('.learn-unit-body');
              const figs = Array.from(u.querySelectorAll('[data-fig-key]')).map(f => f.getAttribute('data-fig-key'));
              return { id: u.id, title: u.querySelector('.lu-title').textContent, closed: body.hidden,
                       figs: figs, svgs: u.querySelectorAll('.lu-figs svg').length,
                       bad: /NaN|undefined/.test(u.querySelector('.lu-figs').innerHTML) };
            }""", title)
            check('「%s」 단원이 있다' % title, bool(found), found)
            if not found:
                continue
            check('  기본은 접힘', found['closed'], found['id'])
            check('  도해 %s' % ','.join(figkeys), found['figs'] == figkeys and found['svgs'] >= len(figkeys), found['figs'])
            check('  도해에 NaN·undefined 없음', not found['bad'])

            pg.evaluate("(id) => { const u = document.getElementById(id); const b = u.querySelector('.learn-unit-body'); if (b.hidden) u.querySelector('.learn-unit-head').click(); }", found['id'])
            pg.wait_for_timeout(320)
            op = pg.evaluate("""(id) => {
              const u = document.getElementById(id), body = u.querySelector('.learn-unit-body');
              return { open: !body.hidden, chars: body.innerText.length,
                       deep: !!u.querySelector('.lu-deep'), table: !!u.querySelector('.lux-table'),
                       mis: u.querySelectorAll('.lu-grid .lu-block li').length,
                       figBox: Array.from(u.querySelectorAll('.lu-figs svg')).map(s => s.getBoundingClientRect().height),
                       share: !!u.querySelector('.lu-share') };
            }""", found['id'])
            check('  펼치면 본문·더 깊이·수치표·오개념',
                  op['open'] and op['chars'] > 1800 and op['deep'] and op['table'] and op['mis'] >= 3, op)
            check('  도해가 화면에 그려짐 (높이 > 60px)', all(h > 60 for h in op['figBox']), op['figBox'])
            check('  단원 링크 복사 버튼', op['share'])

            # 도해 글자가 viewBox 밖으로 넘치지 않는지
            spill = pg.evaluate("""(id) => {
              const out = [];
              document.querySelectorAll('#' + id + ' .lu-figs svg').forEach(svg => {
                const vb = svg.getAttribute('viewBox').split(/\\s+/).map(Number);
                svg.querySelectorAll('text').forEach(t => {
                  try {
                    const bb = t.getBBox();
                    if (bb.x < vb[0] - 6 || bb.y < vb[1] - 6 ||
                        bb.x + bb.width > vb[0] + vb[2] + 6 || bb.y + bb.height > vb[1] + vb[3] + 6) {
                      out.push((t.textContent || '').slice(0, 18));
                    }
                  } catch (e) {}
                });
              });
              return out;
            }""", found['id'])
            check('  도해 글자가 viewBox 안에 있다', not spill, spill[:4])

            if i in (0, 4, 7, 10):
                pg.evaluate("(id) => document.getElementById(id).scrollIntoView({block:'start'})", found['id'])
                pg.wait_for_timeout(250)
                pg.screenshot(path=str(SHOTS / ('unit-%s.png' % found['id'])))
            pg.evaluate("(id) => document.getElementById(id).querySelector('.learn-unit-head').click()", found['id'])
            pg.wait_for_timeout(120)

        # ------------------------------------------------ 4) 개념 검색
        print('\n[4] 개념 검색 11종')
        for q, want in SEARCH:
            pg.evaluate("() => document.querySelector('.learn-level[data-level=\"college\"]').click()")
            pg.wait_for_timeout(150)
            pg.fill('#luSearch', q)
            pg.wait_for_timeout(450)
            r = pg.evaluate("""() => ({
              n: document.querySelectorAll('.lu-result').length,
              titles: Array.from(document.querySelectorAll('.lu-result .lu-res-title')).map(e => e.textContent).slice(0, 6)
            })""")
            check('「%s」 → %s' % (q, want), r['n'] > 0 and any(want.split(' ')[0] in t for t in r['titles']), r)
            pg.fill('#luSearch', '')
            pg.wait_for_timeout(150)

        # ------------------------------------------------ 5) 앵커
        print('\n[5] 앵커 주소 · 글자 크기 · 레드라이트')
        uid = pg.evaluate("""() => {
          const u = Array.from(document.querySelectorAll('.learn-unit')).find(x =>
            (x.querySelector('.lu-title') || {}).textContent.indexOf('은하의 생성과 진화') >= 0);
          return u ? u.id : null;
        }""")
        check('은하 진화 단원 id 확인', bool(uid), uid)
        boot(pg, BASE + 'mobile.html#' + (uid or 'lu-college-1'))
        pg.wait_for_timeout(900)
        anchor = pg.evaluate("""() => { const u = document.querySelector('.learn-unit.is-open'); return u ? u.querySelector('.lu-title').textContent : null; }""")
        check('앵커 주소로 「은하의 생성과 진화」가 열린다', bool(anchor) and '은하의 생성' in anchor, anchor)

        pg.click('[data-luf="18"]')
        pg.wait_for_timeout(250)
        fs = pg.evaluate("""() => { const p = document.querySelector('.learn-unit.is-open .learn-unit-body p'); return p ? getComputedStyle(p).fontSize : null; }""")
        check('글자 크기 「크게」가 적용된다', bool(fs) and float(fs.replace('px', '')) >= 18, fs)

        pg.evaluate("""() => {
          const btn = document.querySelector('[data-red], #redBtn, .red-toggle');
          if (btn) btn.click(); else document.body.classList.add('red');
        }""")
        pg.wait_for_timeout(450)
        con = pg.evaluate("""() => {
          const p = document.querySelector('.learn-unit.is-open .learn-unit-body p');
          const bg = getComputedStyle(document.body).backgroundColor;
          return { red: document.body.classList.contains('red'), color: p ? getComputedStyle(p).color : null, bg: bg };
        }""")
        ok_red = bool(con['color']) and contrast(parse_rgb(con['color']), parse_rgb(con['bg'])) >= 4.5
        check('레드라이트 모드 본문 대비 ≥ 4.5:1', ok_red, con)
        pg.screenshot(path=str(SHOTS / 'unit-red.png'))

        # ------------------------------------------------ 6) 기존 단원 회귀
        print('\n[6] 기존 단원에 새 도해 연결 (기존 내용 심화)')
        for lv, title, want in [
            ('high', '별의 진화와 무거운 원소의 생성', 'onion-shell'),
            ('high', 'H-R도와 별의 진화', 'stellar-branch'),
            ('high', '허블-르메트르 법칙과 우주 팽창', 'scale-factor'),
            ('fusion', '항성 핵융합과 원소의 탄생', 'binding-energy'),
            ('college', 'ΛCDM 우주 모형', 'cosmic-budget'),
            ('college', '은하의 구조와 암흑물질', 'lens-geometry'),
        ]:
            pg.evaluate("(lv) => document.querySelector('.learn-level[data-level=\"' + lv + '\"]').click()", lv)
            pg.wait_for_timeout(280)
            got = pg.evaluate("""(t) => {
              const u = Array.from(document.querySelectorAll('#learnUnits .learn-unit')).find(x =>
                (x.querySelector('.lu-title') || {}).textContent.indexOf(t) >= 0);
              return u ? Array.from(u.querySelectorAll('[data-fig-key]')).map(f => f.getAttribute('data-fig-key')) : null;
            }""", title)
            check('「%s」에 %s 도해' % (title, want), bool(got) and want in got, got)

        print('\n[7] 회귀 — 단계별 단원 수·기존 도해')
        counts = {}
        for lv in ['elementary', 'middle', 'high', 'fusion', 'college']:
            pg.evaluate("(lv) => document.querySelector('.learn-level[data-level=\"' + lv + '\"]').click()", lv)
            pg.wait_for_timeout(250)
            counts[lv] = pg.evaluate("() => document.querySelectorAll('#learnUnits .learn-unit').length")
        check('단원 수 5 / 6 / 15 / 10 / 25', counts == {'elementary': 5, 'middle': 6, 'high': 15, 'fusion': 10, 'college': 25}, counts)

        # ------------------------------------------------ 8) 데스크톱판
        print('\n[8] 데스크톱판 (1280px)')
        dp = b.new_page(viewport={'width': 1280, 'height': 900})
        d_errs = []
        dp.on('pageerror', lambda e: d_errs.append('pageerror: ' + str(e)))
        dp.on('console', lambda m: d_errs.append('console: ' + m.text) if m.type == 'error' else None)
        dp.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');localStorage.setItem('ob.regionSeen','1');}catch(e){}")
        boot(dp, BASE + 'desktop.html#learn')
        dp.evaluate("() => document.querySelector('.learn-level[data-level=\"college\"]').click()")
        dp.wait_for_timeout(450)
        d = dp.evaluate("""() => ({
          units: document.querySelectorAll('#learnUnits .learn-unit').length,
          groups: document.querySelectorAll('#learnUnits .learn-group').length
        })""")
        check('데스크톱판: 단원 25 · 묶음 2', d['units'] == 25 and d['groups'] == 2, d)
        dp.evaluate("""() => { const u = Array.from(document.querySelectorAll('.learn-unit')).find(x =>
          (x.querySelector('.lu-title') || {}).textContent.indexOf('급팽창') >= 0);
          if (u) { const b = u.querySelector('.learn-unit-body'); if (b.hidden) u.querySelector('.learn-unit-head').click(); } }""")
        dp.wait_for_timeout(400)
        df = dp.evaluate("""() => { const u = Array.from(document.querySelectorAll('.learn-unit')).find(x =>
          (x.querySelector('.lu-title') || {}).textContent.indexOf('급팽창') >= 0);
          const s = u ? u.querySelector('.lu-figs svg') : null;
          return s ? { w: Math.round(s.getBoundingClientRect().width), h: Math.round(s.getBoundingClientRect().height) } : null; }""")
        check('데스크톱판: 도해가 500px 안쪽으로 그려짐', bool(df) and 300 <= df['w'] <= 560 and df['h'] > 100, df)
        dp.screenshot(path=str(SHOTS / 'desktop-inflation.png'))
        check('데스크톱판 콘솔 오류 0건', not d_errs, d_errs[:3])
        dp.close()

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
