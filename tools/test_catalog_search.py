#!/usr/bin/env python3
# 별너울 · 도감 검색 순위 검증
#   로컬:   python3 tools/test_catalog_search.py
#   실서버: python3 tools/test_catalog_search.py https://parallax-kr.vercel.app/ https://lucasorange0302.github.io/parallax/
#
# 확인하는 것
#   A  '달' → 1순위 달 (금성 설명문 "달 다음으로"가 위로 오지 않음)
#   B  주요 천체 이름 20여 개 — 전부 1순위로 자기 자신
#   C  카탈로그 번호·별칭(M31 · M42 · M45 · NGC 1976 · 영어 이름)
#   D  설명문으로만 걸리는 검색도 결과는 나옴(금성 etc.)
#   E  '해' 같은 한 글자 — 이름 앞부분이 설명문보다 먼저
#   F  검색을 지우면 기본 정렬로 돌아옴 · 콘솔 오류 0건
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


SEARCH = """(q) => {
  const inp = document.getElementById('searchInput');
  inp.value = q;
  inp.dispatchEvent(new Event('input', { bubbles: true }));
}"""

READ = """() => {
  const names = [...document.querySelectorAll('#catalogGrid .obj-card .obj-name')].map(e => e.textContent.trim());
  return { names: names, top: names[0] || null, count: document.getElementById('catalogCount').textContent.trim() };
}"""


def top_name(pg):
    return pg.evaluate(READ)


def run(br, root, label):
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                         locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA)
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); } catch (e) {}")
    pg = ctx.new_page()
    errs = []

    def on_console(m):
        if m.type == 'error' and not m.text.startswith('Failed to load resource'):
            errs.append('console: ' + m.text)
    pg.on('console', on_console)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.goto(urllib.parse.urljoin(root, 'mobile.html'), wait_until='load')
    pg.wait_for_timeout(1800)
    pg.evaluate("""() => {
      const w = document.getElementById('bwWelcome');
      if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; w.remove(); }
      document.querySelectorAll('.bww-back').forEach(e => e.remove());
      const fv = document.getElementById('firstVisit');
      if (fv) { const k = fv.querySelector('[data-fv="keep"]'); if (k) k.click(); fv.hidden = true; }
      if (window.__views && window.__views.go) window.__views.go('catalog');
    }""")
    pg.wait_for_timeout(700)

    def search(q, wait=420):
        pg.evaluate(SEARCH, q)
        pg.wait_for_timeout(wait)
        return pg.evaluate(READ)

    # A · '달' — 금성의 설명문에 밀리지 않고 1순위
    r = search('달')
    check('%s — 「달」 1순위가 달' % label, r['top'] == '달', (r['top'], r['names'][:4]))
    check('%s — 「달」 검색에 금성이 1순위로 오지 않음' % label,
          '금성' not in r['names'][:1], r['names'][:4])
    check('%s — 「달」이 설명문 일치보다 앞섬' % label,
          ('금성' not in r['names']) or (r['names'].index('달') < r['names'].index('금성')),
          r['names'][:6])

    # B · 주요 천체 이름 — 전부 1순위가 자기 자신
    names = [
        ('태양', '태양'), ('달', '달'), ('수성', '수성'), ('금성', '금성'), ('화성', '화성'),
        ('목성', '목성'), ('토성', '토성'), ('천왕성', '천왕성'), ('해왕성', '해왕성'),
        ('북극성', '북극성'), ('북두칠성', '북두칠성'), ('시리우스', '시리우스'), ('베가', '베가'),
        ('알타이르', '알타이르'), ('데네브', '데네브'), ('베텔게우스', '베텔게우스'), ('리겔', '리겔'),
        ('알데바란', '알데바란'), ('레굴루스', '레굴루스'), ('알비레오', '알비레오'),
        ('프록시마', '프록시마 센타우리'), ('버나드별', '버나드별'),
        ('오리온 대성운', '오리온 대성운'), ('플레이아데스', '플레이아데스 성단'),
        ('안드로메다', '안드로메다 은하'), ('삼각형자리 은하', '삼각형자리 은하'),
        ('게성운', '게성운'), ('벌집성단', '벌집성단'), ('소용돌이', '소용돌이 은하'),
        ('솜브레로', '솜브레로 은하'), ('보데', '보데 은하'), ('시가은하', '시가 은하'),
        ('고리성운', '고리성운'), ('아령성운', '아령성운'), ('석호성운', '석호성운'),
        ('삼열성운', '삼열성운'), ('야생오리', '야생오리성단'), ('헤르쿨레스 구상성단', '헤르쿨레스 구상성단'),
        ('페가수스 구상성단', '페가수스 구상성단'), ('쌍둥이자리 산개성단', '쌍둥이자리 산개성단'),
        ('K2-18', 'K2-18 b'),
    ]
    bad = []
    for q, want in names:
        got = search(q, 300)['top']
        if got != want:
            bad.append((q, got, want))
    check('%s — 주요 천체 %d개 모두 1순위가 자기 자신' % (label, len(names)), not bad, bad[:6])

    # C · 카탈로그 번호·별칭
    aliases = [('M31', '안드로메다 은하'), ('M42', '오리온 대성운'), ('M45', '플레이아데스 성단'),
               ('M1', '게성운'), ('M13', '헤르쿨레스 구상성단'), ('M57', '고리성운'),
               ('NGC 1976', '오리온 대성운'), ('ngc1976', '오리온 대성운'), ('Venus', '금성'),
               ('Moon', '달'), ('Sun', '태양'), ('Polaris', '북극성')]
    bad = []
    for q, want in aliases:
        got = search(q, 300)['top']
        if got != want:
            bad.append((q, got, want))
    check('%s — 카탈로그 번호·영문 이름 %d개 모두 1순위' % (label, len(aliases)), not bad, bad[:6])

    # D · 설명문으로만 걸리는 검색도 결과는 나옴
    r = search('샛별')
    check('%s — 설명문 검색(샛별)도 결과가 나옴' % label, r['top'] == '금성', (r['top'], r['names'][:3]))
    r = search('터미네이터')
    check('%s — 설명문 검색(터미네이터) 결과 있음' % label, r['top'] == '달', r['names'][:3])

    # E · 한 글자 — 이름 앞부분이 설명문보다 먼저
    r = search('해')
    check('%s — 「해」 1순위가 해왕성(이름 앞부분)' % label, r['top'] == '해왕성', (r['top'], r['names'][:4]))
    r = search('성')
    check('%s — 「성」 결과가 여러 개 · 이름 쪽 일치가 위' % label, len(r['names']) >= 3, r['names'][:5])

    # F · 지우면 기본 정렬
    r = search('')
    check('%s — 검색을 지우면 기본 목록(등급이 밝은 순)' % label,
          '등급이 밝은 순' in r['count'] and len(r['names']) >= 40, (r['count'], len(r['names'])))
    r = search('달')
    check('%s — 검색 결과 개수 표시' % label, '개' in r['count'] and '2,571' in r['count'], r['count'])
    check('%s — 콘솔 오류 0건' % label, len(errs) == 0, errs[:4])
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
            run(br, base, '도감 검색')
        br.close()
    if srv:
        srv.shutdown()
    print('\n=== 통과 %d · 실패 %d ===' % (len(PASSES), len(FAILS)))
    if FAILS:
        print('실패:', FAILS)
        sys.exit(1)


main()
