#!/usr/bin/env python3
"""별너울 학습관 — 새 단원 3개(성단과 나이 / 태양계 소천체 / 쌍성·항성계) 검증

  로컬:   python3 tools/test_learn_units.py
  실서버: python3 tools/test_learn_units.py https://parallax-kr.vercel.app/

확인하는 것
  · 단원이 고등(지구과학Ⅰ·Ⅱ)·대학 심화에 각각 있고, 접혀서 시작한다
  · 각 단원에 직접 그린 도해(SVG)가 붙어 있고 데이터가 비어 있지 않다
  · 개념 검색(전향점·카이퍼벨트·알골)으로 찾아지고, 누르면 그 단원이 열린다
  · 앵커 주소(#lu-…)로 바로 열린다 · 단원 링크 복사 버튼이 있다
  · 글자 크기 조절이 새 단원에도 적용된다
  · 레드라이트 모드에서 본문·표 대비가 유지된다
"""
import sys, pathlib, functools, http.server, socketserver, threading

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else None
SHOTS = pathlib.Path('/workspace/screenshots/learn')
SHOTS.mkdir(parents=True, exist_ok=True)

if URL:
    BASE = URL if URL.endswith('/') else URL + '/'
else:
    PORT = 8791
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
    ('high', '성단과 나이', 'cluster-cmd'),
    ('high', '태양계 소천체', 'small-bodies'),
    ('college', '쌍성·항성계', 'binary'),
]
SEARCH = [('전향점', '성단과 나이'), ('카이퍼벨트', '태양계 소천체'), ('알골', '쌍성·항성계')]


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


def main():
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True, device_scale_factor=2)
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        pg.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
        pg.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');localStorage.setItem('ob.regionSeen','1');}catch(e){}")
        pg.goto(BASE + 'mobile.html#learn', wait_until='load')
        pg.wait_for_timeout(2200)
        pg.evaluate("""() => {
          const fv = document.getElementById('firstVisit');
          if (fv && !fv.hidden) { const k = fv.querySelector('[data-fv="keep"]'); if (k) k.click(); }
          const w = document.getElementById('bwWelcome'); if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); }
        }""")
        pg.wait_for_timeout(400)

        # ---------------------------------------------- 1) 단원 존재·기본 닫힘·도해
        print('\n[1] 새 단원 3개 — 자리·기본 닫힘·도해')
        for level, title, figkey in UNITS:
            pg.evaluate("(lv) => document.querySelector('.learn-level[data-level=\"' + lv + '\"]').click()", level)
            pg.wait_for_timeout(350)
            found = pg.evaluate("""(t) => {
              const units = Array.from(document.querySelectorAll('#learnUnits .learn-unit'));
              const u = units.find(x => (x.querySelector('.lu-title')||{}).textContent.indexOf(t) >= 0);
              if (!u) return null;
              const head = u.querySelector('.learn-unit-head');
              const body = u.querySelector('.learn-unit-body');
              const fig = u.querySelector('.lu-figure, .lu-fig-grid');
              return {
                id: u.id, title: u.querySelector('.lu-title').textContent,
                closed: body.hidden && head.getAttribute('aria-expanded') === 'false',
                figKeys: fig ? fig.getAttribute('data-fig-key') : null,
                svg: u.querySelectorAll('svg').length,
                blocks: { deep: !!u.querySelector('.lu-deep'), table: !!u.querySelector('.lux-table'),
                          exam: !!u.querySelector('.lu-exam'), mis: u.querySelectorAll('.lu-grid .lu-block li').length }
              };
            }""", title)
            check('%s 단계에 「%s」 단원이 있다' % (level, title), bool(found), found)
            if not found:
                continue
            check('  기본은 접힌 상태', found['closed'], found)
            check('  도해(%s)가 붙어 있다' % figkey, found['figKeys'] == figkey and found['svg'] >= 1, found['figKeys'])
            check('  더 깊이·수치표·포인트 블록이 있다',
                  found['blocks']['deep'] and found['blocks']['table'] and found['blocks']['exam'], found['blocks'])

            # 펼쳐서 본문·도해·표가 실제로 보이는지 + 앵커 링크 버튼
            pg.click('#' + found['id'] + ' .learn-unit-head')
            pg.wait_for_timeout(450)
            opened = pg.evaluate("""(id) => {
              const u = document.getElementById(id);
              const body = u.querySelector('.learn-unit-body');
              const fig = u.querySelector('.lu-figure, .lu-fig-grid');
              return { open: !body.hidden, chars: body.innerText.length,
                       figBox: fig ? fig.getBoundingClientRect().height : 0,
                       share: !!u.querySelector('.lu-share') };
            }""", found['id'])
            check('  펼치면 본문·도해가 보인다', opened['open'] and opened['chars'] > 1500 and opened['figBox'] > 60, opened)
            check('  단원 공유 앵커 버튼이 있다', opened['share'], opened)
            if title.startswith('성단'):
                pg.evaluate("(id) => document.getElementById(id).scrollIntoView({block:'start'})", found['id'])
                pg.wait_for_timeout(300)
                pg.screenshot(path=str(SHOTS / 'learn-new-cluster.png'))
            if title.startswith('태양계'):
                pg.evaluate("(id) => document.getElementById(id).scrollIntoView({block:'start'})", found['id'])
                pg.wait_for_timeout(300)
                pg.screenshot(path=str(SHOTS / 'learn-new-smallbodies.png'))
            if title.startswith('쌍성'):
                pg.evaluate("(id) => document.getElementById(id).scrollIntoView({block:'start'})", found['id'])
                pg.wait_for_timeout(300)
                pg.screenshot(path=str(SHOTS / 'learn-new-binary.png'))

        # ------------------------------------------------------ 2) 개념 검색
        print('\n[2] 개념 검색')
        for q, want in SEARCH:
            pg.evaluate("() => document.querySelector('.learn-level[data-level=\"high\"]').click()")
            pg.wait_for_timeout(200)
            pg.fill('#luSearch', q)
            pg.wait_for_timeout(500)
            r = pg.evaluate("""() => ({
              n: document.querySelectorAll('.lu-result').length,
              titles: Array.from(document.querySelectorAll('.lu-result .lu-res-title')).map(e => e.textContent).slice(0, 5)
            })""")
            check('「%s」 검색 결과에 「%s」' % (q, want), r['n'] > 0 and any(want in t for t in r['titles']), r)
            if r['n']:
                pg.click('.lu-result')
                pg.wait_for_timeout(600)
                op = pg.evaluate("() => { const u = document.querySelector('.learn-unit.is-open'); return u ? u.querySelector('.lu-title').textContent : null; }")
                check('  결과를 누르면 그 단원이 열린다', bool(op) and want in op, op)
            pg.fill('#luSearch', '')
            pg.wait_for_timeout(200)

        # ------------------------------------------------------ 3) 앵커 주소
        print('\n[3] 앵커 주소·글자 크기·레드라이트')
        pg.evaluate("() => document.querySelector('.learn-level[data-level=\"high\"]').click()")
        pg.wait_for_timeout(400)
        anchor_id = pg.evaluate("""() => {
          const u = Array.from(document.querySelectorAll('.learn-unit')).find(x =>
            (x.querySelector('.lu-title') || {}).textContent.indexOf('성단과 나이') >= 0);
          return u ? u.id : null;
        }""")
        check('「성단과 나이」 단원 id 를 찾았다', bool(anchor_id), anchor_id)
        pg.goto(BASE + 'mobile.html#' + (anchor_id or 'lu-high-1'), wait_until='load')
        pg.wait_for_timeout(2000)
        pg.evaluate("""() => {
          const fv = document.getElementById('firstVisit');
          if (fv && !fv.hidden) { const k = fv.querySelector('[data-fv="keep"]'); if (k) k.click(); }
        }""")
        pg.wait_for_timeout(500)
        anchor = pg.evaluate("""() => {
          const u = document.querySelector('.learn-unit.is-open');
          return u ? { id: u.id, title: u.querySelector('.lu-title').textContent } : null;
        }""")
        check('앵커 주소로 「성단과 나이」가 바로 열린다', bool(anchor) and '성단' in (anchor['title'] if anchor else ''), anchor)

        pg.click('[data-luf="18"]')
        pg.wait_for_timeout(250)
        fs = pg.evaluate("""() => {
          const p = document.querySelector('.learn-unit.is-open .learn-unit-body p');
          return p ? getComputedStyle(p).fontSize : null;
        }""")
        check('글자 크기 「크게」가 새 단원 본문에 적용된다', bool(fs) and float(fs.replace('px', '')) >= 18, fs)

        # 레드라이트 모드 대비
        pg.evaluate("""() => {
          const btn = document.querySelector('[data-red], #redBtn, .red-toggle');
          if (btn) btn.click(); else document.body.classList.add('red');
        }""")
        pg.wait_for_timeout(500)
        con = pg.evaluate("""() => {
          const p = document.querySelector('.learn-unit.is-open .learn-unit-body p');
          const tb = document.querySelector('.learn-unit.is-open .lux-table td, .learn-unit.is-open .lux-table th');
          const bg = getComputedStyle(document.body).backgroundColor;
          const cp = p ? getComputedStyle(p).color : null;
          const ct = tb ? getComputedStyle(tb).color : null;
          return { body: document.body.classList.contains('red'), color: cp, table: ct, bg: bg };
        }""")
        ok_red = False
        if con['color']:
            ok_red = contrast(parse_rgb(con['color']), parse_rgb(con['bg'])) >= 4.5
        check('레드라이트 모드에서 본문 대비 ≥ 4.5:1', ok_red, con)
        pg.screenshot(path=str(SHOTS / 'learn-new-red.png'))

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
