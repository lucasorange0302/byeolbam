#!/usr/bin/env python3
# 별너울 · 오늘 밤 화면 「지금」 시각 표시 검증 (로컬·실서버 공용)
#   로컬:   python3 tools/test_nowfield.py
#   실서버: python3 tools/test_nowfield.py https://parallax-kr.vercel.app/ https://lucasorange0302.github.io/parallax/
import sys, threading, functools, http.server, socketserver, datetime, re
from playwright.sync_api import sync_playwright

ROOT = '/workspace/astronomy-site'
PORT = 8799
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
socketserver.ThreadingTCPServer.allow_reuse_address = True
srv = socketserver.ThreadingTCPServer(('127.0.0.1', PORT), functools.partial(Q, directory=ROOT))
srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
LOCAL = 'http://127.0.0.1:%d/' % PORT

FAILS = []
PASSES = []
def check(name, ok, detail=''):
    (PASSES if ok else FAILS).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + (('  · ' + str(detail)) if detail else ''))

def kst_now():
    return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9))

def hhmm_ok(v, ref, tol_min=2):
    if not re.fullmatch(r'\d{2}:\d{2}', v or ''):
        return False
    a = int(v[:2]) * 60 + int(v[3:])
    b = ref.hour * 60 + ref.minute
    d = min(abs(a - b), 1440 - abs(a - b))
    return d <= tol_min

CLIP_JS = """() => {
  const ti = document.querySelector('#timeInput');
  const cs = getComputedStyle(ti);
  const r = ti.getBoundingClientRect();
  const cv = document.createElement('canvas').getContext('2d');
  cv.font = cs.fontStyle + ' ' + cs.fontWeight + ' ' + cs.fontSize + ' ' + cs.fontFamily;
  const textW = cv.measureText(ti.value || '00:00').width;
  const inner = r.width - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight) -
                parseFloat(cs.borderLeftWidth) - parseFloat(cs.borderRightWidth);
  return {w: r.width, h: r.height, textW: textW, inner: inner,
          color: cs.color, opacity: cs.opacity, visibility: cs.visibility, display: cs.display,
          textIndent: cs.textIndent, fill: cs.webkitTextFillColor || '', textAlign: cs.textAlign};
}"""

READ = """() => {
  const ti = document.querySelector('#timeInput'), di = document.querySelector('#dateInput');
  const b = document.querySelector('#btnNow');
  return {time: ti.value, date: di.value,
          summary: (document.querySelector('#summaryDate')||{}).textContent || '',
          skyNote: (document.querySelector('#skyMapNote')||{}).textContent || '',
          pressed: b ? b.getAttribute('aria-pressed') : null,
          toast: (document.querySelector('#toast')||{}).textContent || ''};
}"""

def attach(pg, errs):
    pg.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))

def open_today(pg, base, page, wait=2200):
    pg.goto(base + page, wait_until='load')
    pg.wait_for_timeout(wait)
    for sel in ['.bww-x', '#splashSkip']:
        try:
            if pg.locator(sel).count() and pg.locator(sel).first.is_visible():
                pg.locator(sel).first.click(timeout=2000)
                pg.wait_for_timeout(300)
        except Exception:
            pass
    clicked = False
    for sel in ['a.tab-item[data-nav="today"]', 'a.nav-link[data-nav="today"]', '[data-nav="today"]']:
        loc = pg.locator(sel)
        for i in range(loc.count()):
            try:
                if loc.nth(i).is_visible():
                    loc.nth(i).click(timeout=4000)
                    clicked = True
                    break
            except Exception:
                pass
        if clicked:
            break
    if not clicked:
        pg.evaluate("() => { location.hash = '#today'; }")
    pg.wait_for_timeout(700)

def suite(pg, base, page, label):
    errs = []
    attach(pg, errs)
    now = kst_now()
    open_today(pg, base, page)
    s = '[' + label + '] '
    r = pg.evaluate(READ)
    check(s + '첫 진입 · 시각 칸에 현재 시각 표시', hhmm_ok(r['time'], now), '칸=' + str(r['time']) + ' 지금=' + now.strftime('%H:%M'))
    check(s + '첫 진입 · 날짜 칸에 오늘 표시', r['date'] == now.strftime('%Y-%m-%d'), r['date'])
    check(s + '첫 진입 · 요약에 현재 시각 + (지금)', hhmm_ok(r['summary'][-14:-8] if False else (re.search(r'(\d{2}:\d{2}) \(지금\)', r['summary']).group(1) if re.search(r'(\d{2}:\d{2}) \(지금\)', r['summary']) else ''), now), r['summary'])
    check(s + '첫 진입 · 지금 버튼 눌림 표시', r['pressed'] == 'true', r['pressed'])

    c = pg.evaluate(CLIP_JS)
    check(s + '시각 칸 크기 · 글자 잘림 없음',
          c['w'] > 60 and c['h'] > 30 and c['textW'] <= c['inner'] + 0.5,
          'w=%.0f h=%.0f 글자=%.1f 안쪽=%.1f' % (c['w'], c['h'], c['textW'], c['inner']))
    alpha = 1.0
    m = re.match(r'rgba?\(([^)]+)\)', c['color'] or '')
    if m:
        parts = [p.strip() for p in m.group(1).split(',')]
        alpha = float(parts[3]) if len(parts) > 3 else 1.0
    check(s + '시각 칸 글자가 숨겨지지 않음',
          alpha > 0.5 and c['opacity'] == '1' and c['visibility'] == 'visible' and c['display'] != 'none'
          and 'transparent' not in (c['fill'] or '') and c['textIndent'] in ('0px', '0'),
          c)

    pg.locator('.control-row-region').screenshot(path='/workspace/tmp/after_row_%s.png' % re.sub(r'\W', '_', label))

    # 지금 버튼
    pg.locator('#btnNow').click()
    pg.wait_for_timeout(700)
    r = pg.evaluate(READ)
    now = kst_now()
    check(s + '지금 버튼 · 시각/날짜 모두 표시', hhmm_ok(r['time'], now) and r['date'] == now.strftime('%Y-%m-%d'),
          r['time'] + ' / ' + r['date'])
    check(s + '지금 버튼 · 안내문', '현재 시각' in r['toast'], r['toast'])
    check(s + '지금 버튼 · 눌림 상태 유지', r['pressed'] == 'true', r['pressed'])

    # 직접 시각 변경 → 그 시각으로 고정
    pg.fill('#timeInput', '22:30')
    pg.wait_for_timeout(800)
    r = pg.evaluate(READ)
    check(s + '직접 입력 22:30 · 칸/요약 반영', r['time'] == '22:30' and '22:30' in r['summary'], r['time'] + ' | ' + r['summary'])
    check(s + '직접 입력 뒤 지금 표시 해제', r['pressed'] == 'false', r['pressed'])

    # 다른 날짜 + 빈 시각(이 밤으로 보기) → 22:00 표시
    has_bn = pg.evaluate("() => !!document.querySelector('#bestNights .bn-btn')")
    if has_bn:
        pg.evaluate("() => document.querySelector('#bestNights .bn-btn').click()")
        pg.wait_for_timeout(900)
        r = pg.evaluate(READ)
        check(s + '다른 날 밤 고르기 · 시각 칸 22:00 표시', r['time'] == '22:00', r['time'] + ' / ' + r['date'])

    # 지금으로 복귀
    pg.locator('#btnNow').click()
    pg.wait_for_timeout(800)
    r = pg.evaluate(READ)
    now = kst_now()
    check(s + '지금 복귀 · 현재 시각 재표시', hhmm_ok(r['time'], now) and r['date'] == now.strftime('%Y-%m-%d'), r['time'] + ' / ' + r['date'])

    check(s + '콘솔 오류 0건', len(errs) == 0, errs[:6])

def fake_clock_suite(pg, base, page, label):
    errs = []
    attach(pg, errs)
    s = '[' + label + '] '
    open_today(pg, base, page)
    r = pg.evaluate(READ)
    check(s + '23:59 (가짜 시계) 칸 표시', r['time'] == '23:59' and r['date'] == '2026-11-27', r['time'] + ' / ' + r['date'])
    pg.clock.fast_forward('00:00:45')
    pg.wait_for_timeout(300)
    r = pg.evaluate(READ)
    check(s + '분이 바뀌면 시각 칸 자동 갱신', r['time'] == '00:00', r['time'])
    check(s + '자정을 넘기면 날짜도 새 오늘로', r['date'] == '2026-11-28' and '11월 28일' in r['summary'], r['date'] + ' | ' + r['summary'])
    pg.clock.fast_forward('00:02:00')
    pg.wait_for_timeout(300)
    r = pg.evaluate(READ)
    check(s + '2분 뒤에도 현재 시각 유지', r['time'] == '00:02', r['time'])
    pg.fill('#timeInput', '23:30')
    pg.wait_for_timeout(500)
    pg.clock.fast_forward('00:03:00')
    pg.wait_for_timeout(300)
    r = pg.evaluate(READ)
    check(s + '직접 고른 시각은 자동 갱신에 덮이지 않음', r['time'] == '23:30' and '23:30' in r['summary'], r['time'] + ' | ' + r['summary'])
    pg.locator('#btnNow').click()
    pg.wait_for_timeout(500)
    pg.clock.fast_forward('00:01:00')
    pg.wait_for_timeout(300)
    r = pg.evaluate(READ)
    check(s + '지금 복귀 뒤 다시 자동 갱신', re.fullmatch(r'00:0\d', r['time'] or ''), r['time'])
    check(s + '콘솔 오류 0건', len(errs) == 0, errs[:6])

def main():
    targets = sys.argv[1:] or []
    with sync_playwright() as p:
        br = p.chromium.launch(args=['--no-sandbox', '--disable-dev-shm-usage'])
        # 1) 로컬 모바일 390×844
        ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, locale='ko-KR',
                             timezone_id='Asia/Seoul')
        suite(ctx.new_page(), LOCAL, 'mobile.html', '로컬 모바일 390x844')
        ctx.close()
        # 2) 로컬 데스크톱 1440×900
        ctx = br.new_context(viewport={'width': 1440, 'height': 900}, locale='ko-KR', timezone_id='Asia/Seoul')
        suite(ctx.new_page(), LOCAL, 'desktop.html', '로컬 데스크톱 1440x900')
        ctx.close()
        # 3) 단일 파일판
        ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, locale='ko-KR',
                             timezone_id='Asia/Seoul')
        suite(ctx.new_page(), LOCAL, '별너울지도.html', '로컬 단일파일 390x844')
        ctx.close()
        # 4) 가짜 시계 — 분 단위 갱신·자정 넘김
        ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, locale='ko-KR',
                             timezone_id='Asia/Seoul')
        pg = ctx.new_page()
        pg.clock.install(time=datetime.datetime(2026, 11, 27, 23, 59, 30, tzinfo=datetime.timezone(datetime.timedelta(hours=9))))
        fake_clock_suite(pg, LOCAL, 'mobile.html', '가짜 시계 모바일')
        ctx.close()
        # 5) 실서버
        for base in targets:
            base = base if base.endswith('/') else base + '/'
            ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, locale='ko-KR',
                                 timezone_id='Asia/Seoul')
            suite(ctx.new_page(), base, 'mobile.html', '실서버 ' + base)
            ctx.close()
        br.close()
    print('\n=== 통과 %d · 실패 %d ===' % (len(PASSES), len(FAILS)))
    if FAILS:
        print('실패:', FAILS)
        sys.exit(1)

main()
