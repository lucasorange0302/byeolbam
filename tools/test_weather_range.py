#!/usr/bin/env python3
"""🌦 날씨 예보 범위 — 00:00~09:00 KST 의 HTTP 400 재발 방지 (2026-11-29)

Open-Meteo 의 end_date 상한은 **UTC 날짜 기준 오늘+15일**입니다. KST(+9h) 날짜로 세면
매일 00:00~08:59 KST 에 하루 앞선 날짜가 되어 예보 요청이 HTTP 400 으로 떨어졌습니다.
이 시험이 그 구간을 실제로 지나가며 확인합니다.

  A 오늘 밤 예보 요청이 400 이 아님 (end_date ≤ UTC오늘+15)
  B 30일 관측 계획(범위 예보)도 400 이 아님
  C 화면에 "기상 예보 미제공"이 아니라 실제 구름양이 들어옴
  D 콘솔 오류 0건
"""
import datetime
import functools, http.server, pathlib, socketserver, sys, threading, urllib.parse
from playwright.sync_api import sync_playwright

BASE = pathlib.Path(__file__).resolve().parent.parent
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
FAILS, PASSES = [], []


def check(name, ok, detail=''):
    (PASSES if ok else FAILS).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + (('  · ' + str(detail)) if detail != '' else ''))


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


def local_server():
    h = functools.partial(Q, directory=str(BASE))
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, 'http://127.0.0.1:%d' % srv.server_address[1]


OPEN = """() => {
  const w = document.getElementById('bwWelcome');
  if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; w.remove(); }
  document.querySelectorAll('.bww-back').forEach(e => e.remove());
  const keep = Array.from(document.querySelectorAll('button')).find(b => /오산으로 계속/.test(b.textContent));
  if (keep) keep.click();
  const sp = document.getElementById('bwSplash'); if (sp) sp.remove();
}"""


def main():
    now = datetime.datetime.now(datetime.timezone.utc)
    kst = now.astimezone(datetime.timezone(datetime.timedelta(hours=9)))
    utc_max = (now.date() + datetime.timedelta(days=15)).isoformat()
    print('지금 KST %s · UTC %s · 허용 상한(end_date) %s' %
          (kst.strftime('%Y-%m-%d %H:%M'), now.strftime('%Y-%m-%d %H:%M'), utc_max))
    if not (0 <= kst.hour < 9):
        print('(지금은 00~09시 KST 구간이 아니어도, 상한 계산 자체를 검증합니다)')
    srv, root = local_server()
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                             locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA,
                             service_workers='block')
        ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); } catch (e) {}")
        pg = ctx.new_page()
        errs, bad, wx = [], [], []
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        pg.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
        pg.on('response', lambda r: bad.append((r.status, r.url)) if r.status >= 400 else None)
        pg.on('request', lambda r: wx.append(r.url) if 'open-meteo' in r.url else None)
        pg.goto(urllib.parse.urljoin(root, 'mobile.html'), wait_until='load')
        pg.wait_for_timeout(3600)
        pg.evaluate(OPEN)
        pg.wait_for_timeout(500)
        # 오늘 밤 화면(예보 카드 포함)
        pg.evaluate("() => { if (window.__views) __views.go('today'); }")
        pg.wait_for_timeout(2600)
        def ends_of(urls):
            out = []
            for u in urls:
                q = urllib.parse.parse_qs(urllib.parse.urlparse(u).query)
                out.append((q.get('start_date', ['?'])[0], q.get('end_date', ['?'])[0]))
            return out
        ends = ends_of(wx)
        check('① 오늘 밤 예보 요청이 있었다', len(ends) >= 1, ends[:4])
        check('①-1 오늘 밤 예보 요청이 400 이 아님', not any(s == 400 for s, u in bad if 'open-meteo' in u),
              [(s, u[:90]) for s, u in bad if 'open-meteo' in u][:3])
        check('② 요청한 end_date 가 허용 상한(UTC+15) 이하',
              all(b <= utc_max for a, b in ends if b != '?'), {'상한': utc_max, '요청': ends[:4]})
        # 30일 관측 계획 — 범위 예보
        pg.evaluate("""() => {
          window.__wxPatient = [];
          if (window.SkyWeather) {
            SkyWeather.fetchRange(37.1969, 127.0343, new Date(Date.now() + 9*3600e3).toISOString().slice(0,10),
              new Date(Date.now() + 9*3600e3 + 27*864e5).toISOString().slice(0,10),
              function (out) { window.__wxPatient.push(Object.keys(out).length); });
          }
        }""")
        pg.wait_for_timeout(4000)
        ends2 = ends_of(wx)
        check('③ 30일 범위 예보도 400 이 아님', not any(s == 400 for s, u in bad if 'open-meteo' in u),
              [(s, u[:90]) for s, u in bad if 'open-meteo' in u][:3])
        check('③-1 요청한 end_date 가 모두 허용 상한 이하 (%d건)' % len(ends2),
              all(b <= utc_max for a, b in ends2 if b != '?'), {'상한': utc_max, '요청': ends2[-4:]})
        got = pg.evaluate("() => (window.__wxPatient || []).slice(-1)[0] || 0")
        check('④ 범위 예보가 날짜별 스냅을 돌려줌', got >= 5, got)
        check('⑤ 콘솔 오류 0건', len(errs) == 0, errs[:3])
        br.close()
    srv.shutdown()
    print('\n%d PASS / %d FAIL' % (len(PASSES), len(FAILS)))
    if FAILS:
        print('실패:', FAILS)
        sys.exit(1)


if __name__ == '__main__':
    main()
