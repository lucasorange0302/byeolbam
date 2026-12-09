#!/usr/bin/env python3
# 별너울 · 「📅 이번 주말」·「🌟 별 보기 좋은 날」 검증
#   로컬:   python3 tools/test_weekend_preset.py
#   실서버: python3 tools/test_weekend_preset.py https://parallax-kr.vercel.app/ https://lucasorange0302.github.io/parallax/
#
# 확인하는 것
#   A  실제 오늘(토요일) — 칩 2개(토·일), 금요일 없음, 더 좋은 밤 자동 선택
#   B  화요일(가짜 시계) — 금·토·일 3개, 구름 예보가 있으면 구름까지 넣어 금요일 자동 선택
#   C  같은 화요일, 예보 없음 — 달빛·어두운 시간만으로 비교(공정성)
#   D  일부 날짜만 예보 — 한쪽만 유리해지지 않게 달빛 기준으로 되돌림
#   E  칩 전환 — dateInput·요약 날짜·달/관측 지수가 즉시 바뀜
#   F  다른 프리셋·날짜 직접 변경 → 전환 바 숨김
#   G  일요일(가짜 시계) — 오늘 일요일 기본 선택
#   H  레이아웃 — 320 / 390 / 320 레드라이트 / 가로 / 1280 / 단일 파일판 넘침 0
#   I  🌟 별 보기 좋은 날 — 비·흐린 삭(12/7) 대신 맑고 달빛 적은 날 / 예보 없음 / 전부 흐림
#   J  앞으로 30일 카드(#bestNights)도 같은 지수로 TOP 3, 흐린 날 제외
import sys, threading, functools, http.server, socketserver, datetime, urllib.parse
from playwright.sync_api import sync_playwright

ROOT = '/workspace/astronomy-site'
PORT = 8797
TZ = datetime.timezone(datetime.timedelta(hours=9))
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


socketserver.ThreadingTCPServer.allow_reuse_address = True
srv = socketserver.ThreadingTCPServer(('127.0.0.1', PORT), functools.partial(Q, directory=ROOT))
srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()
LOCAL = 'http://127.0.0.1:%d/' % PORT

FAILS, PASSES = [], []


def check(name, ok, detail=''):
    (PASSES if ok else FAILS).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + (('  · ' + str(detail)) if detail != '' else ''))


def fake_date_script(y, m, d, hh=19, mm=30):
    ms = int(datetime.datetime(y, m, d, hh, mm, tzinfo=TZ).timestamp() * 1000)
    return ("(() => { const R = Date; const F = %d;"
            " class FD extends R { constructor(...a) { if (a.length === 0) super(F); else super(...a); }"
            " static now() { return F; } }"
            " window.Date = FD; })()" % ms)


CLOSE = """() => {
  const w = document.getElementById('bwWelcome');
  if (w) {
    const g = w.querySelector('[data-bww-close]');
    if (g) g.click();
    w.hidden = true;
    w.remove();
  }
  document.querySelectorAll('.bww-back').forEach(e => e.remove());
  const fv = document.getElementById('firstVisit');
  if (fv) { const k = fv.querySelector('[data-fv="keep"]'); if (k) k.click(); fv.hidden = true; }
  const sp = document.getElementById('splash');
  if (sp) sp.remove();
}"""

# 실제 SkyWeather 모듈의 cached/fetch/fetchRange 만 바꿔 끼웁니다
# (cloudFor·precipFor·bestWindow 는 그대로). 값은 숫자(구름 %) 또는 {cloud, prob, mm}.
STUB_WX = """(map) => {
  const SW = window.SkyWeather;
  if (!SW) return 'no-skyweather';
  function addDay(d) { const p = d.split('-').map(Number); const x = new Date(Date.UTC(p[0], p[1]-1, p[2])); x.setUTCDate(x.getUTCDate()+1); return x.toISOString().slice(0,10); }
  const snaps = {};
  Object.keys(map).forEach(function (date) {
    const v = map[date];
    const cloud = typeof v === 'number' ? v : v.cloud;
    const prob = typeof v === 'number' ? 0 : (v.prob || 0);
    const mm = typeof v === 'number' ? 0 : (v.mm || 0);
    const series = [];
    for (let a = 18; a <= 23; a++) series.push({abs: a, hour: a, day: date, clock: a, cloud: cloud, prob: prob, mm: mm});
    const nx = addDay(date);
    for (let b = 0; b <= 6; b++) series.push({abs: 24 + b, hour: b, day: nx, clock: b, cloud: cloud, prob: prob, mm: mm});
    snaps[date] = {status: 'ok', date: date, series: series, fetchedAt: Date.now(), tz: 'Asia/Seoul'};
  });
  SW.cached = function (lat, lon, date) { return snaps[date] || null; };
  SW.fetch = function (lat, lon, date, cb) {
    try { cb(snaps[date] || {status: 'unavailable', date: date, series: [], reason: 'range'}); } catch (e) {}
  };
  SW.fetchRange = function (lat, lon, start, end, cb) {
    const out = {}, fresh = [];
    let d = start;
    for (let i = 0; i < 40 && d <= end; i++) {
      if (snaps[d]) out[d] = snaps[d]; else fresh.push(d);
      d = addDay(d);
    }
    try { cb(out, fresh); } catch (e) {}
  };
  return 'ok';
}"""

READ = """() => {
  const bar = document.getElementById('weekendSwitch');
  const chips = [...document.querySelectorAll('#weekendChips .ws-chip')].map(b => {
    const r = b.getBoundingClientRect();
    return { day: b.getAttribute('data-weekend-day'), date: b.getAttribute('data-weekend-date'),
             text: b.textContent.replace(/\\s+/g, ' ').trim(),
             active: b.classList.contains('is-active'), rec: !!b.querySelector('.ws-badge'),
             pressed: b.getAttribute('aria-pressed'),
             left: Math.round(r.left), right: Math.round(r.right), top: Math.round(r.top),
             bottom: Math.round(r.bottom), w: Math.round(r.width), h: Math.round(r.height) };
  });
  const wk = window.OneulBam && window.OneulBam.state ? window.OneulBam.state.weekend : null;
  const qa = document.getElementById('quickActions');
  return {
    hidden: !bar || bar.hidden,
    shown: !!(bar && !bar.hidden),
    chips: chips,
    why: (document.getElementById('weekendWhy') || {}).textContent || '',
    date: (document.getElementById('dateInput') || {}).value,
    time: (document.getElementById('timeInput') || {}).value,
    summary: (document.getElementById('summaryDate') || {}).textContent || '',
    moon: (document.getElementById('heroMoonPct') || {}).textContent || '',
    moonName: (document.getElementById('heroMoonName') || {}).textContent || '',
    score: (document.getElementById('heroScoreNum') || {}).textContent || '',
    toast: (document.getElementById('toast') || {}).textContent || '',
    qaActive: [...document.querySelectorAll('#quickActions .qa-btn.is-active')].map(b => b.getAttribute('data-preset')),
    qaDarkLabel: (() => { const b = document.querySelector('#quickActions [data-preset="dark"]'); return b ? b.textContent.replace(/\\s+/g, ' ').trim() : ''; })(),
    bestTitle: (() => { const p = document.querySelector('[data-dash="best"]'); const h = p && p.querySelector('h2'); return h ? h.textContent.trim() : ''; })(),
    bestNote: (() => { const p = document.querySelector('[data-dash="best"]'); const n = p && p.querySelector('.panel-note'); return n ? n.textContent.trim() : ''; })(),
    bestCards: [...document.querySelectorAll('#bestNights .best-night')].map(c => ({
      date: (c.querySelector('.bn-btn') || {}).getAttribute ? c.querySelector('.bn-btn').getAttribute('data-date') : '',
      score: parseInt((c.querySelector('.bn-score') || {}).textContent || '0', 10),
      meta: [...c.querySelectorAll('.bn-meta')].map(m => m.textContent.replace(/\\s+/g, ' ').trim())
    })),
    overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    innerW: window.innerWidth,
    barTop: bar ? Math.round(bar.getBoundingClientRect().top) : null,
    barRight: bar ? Math.round(bar.getBoundingClientRect().right) : null,
    qaBottom: qa ? Math.round(qa.getBoundingClientRect().bottom) : null,
    wk: wk ? { userPicked: !!wk.userPicked, chosenKey: wk.chosenKey,
               mode: wk.plan.mode, allWx: wk.plan.allWx, best: wk.plan.best.key,
               rows: wk.plan.list.map(r => ({ key: r.key, date: r.date, score: r.score,
                                              cloud: r.n.cloud, illum: Math.round(r.n.illum * 100) })) } : null
  };
}"""

DARK = """() => {
  const plan = window.OneulBam.darkPlan();
  return {
    date: (document.getElementById('dateInput') || {}).value,
    time: (document.getElementById('timeInput') || {}).value,
    summary: (document.getElementById('summaryDate') || {}).textContent || '',
    toast: (document.getElementById('toast') || {}).textContent || '',
    moon: (document.getElementById('heroMoonPct') || {}).textContent || '',
    score: (document.getElementById('heroScoreNum') || {}).textContent || '',
    kind: plan.kind,
    chosen: plan.row.date,
    rows: plan.rows.map(r => ({ date: r.date, i: r.i, score: r.score, bad: !!r.bad,
                                hasWx: !!r.hasWx, cloud: r.n.cloud,
                                illum: Math.round(r.n.illum * 100) })),
    cards: [...document.querySelectorAll('#bestNights .best-night')].map(c => ({
      date: (c.querySelector('.bn-btn') || {}).getAttribute ? c.querySelector('.bn-btn').getAttribute('data-date') : '',
      score: parseInt((c.querySelector('.bn-score') || {}).textContent || '0', 10),
      meta: [...c.querySelectorAll('.bn-meta')].map(m => m.textContent.replace(/\\s+/g, ' ').trim())
    }))
  };
}"""


def attach(pg, errs):
    def on_console(m):
        if m.type != 'error':
            return
        t = m.text
        # 외부 예보 API(Open-Meteo) 등 네트워크 리소스 실패는 앱 오류가 아니므로 건너뜁니다.
        if t.startswith('Failed to load resource'):
            return
        errs.append('console: ' + t)
    pg.on('console', on_console)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))


def open_page(br, base, file='mobile.html', w=390, h=844, mobile=True, red=False, fake=None):
    ctx = br.new_context(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile,
                         locale='ko-KR', timezone_id='Asia/Seoul',
                         user_agent=UA if mobile else None)
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); } catch (e) {}")
    if fake:
        ctx.add_init_script(fake_date_script(*fake))
    if red:
        ctx.add_init_script("try { localStorage.setItem('ob.red','true'); } catch (e) {}")
    pg = ctx.new_page()
    errs = []
    attach(pg, errs)
    pg.goto(urllib.parse.urljoin(base, file), wait_until='load')
    pg.wait_for_timeout(1900)
    for _ in range(8):
        try:
            pg.evaluate(CLOSE)
        except Exception:
            pass
        if pg.evaluate("!document.getElementById('bwWelcome')"):
            break
        pg.wait_for_timeout(250)
    # 앱은 라이브 하늘 화면으로 열립니다 — 「오늘 밤」 탭으로 옮겨야 빠른 날짜 버튼이 보입니다.
    try:
        pg.evaluate("() => { if (window.__views && window.__views.go) window.__views.go('today'); }")
    except Exception:
        pass
    pg.wait_for_timeout(450)
    return ctx, pg, errs


def stub(pg, mapping):
    return pg.evaluate(STUB_WX, mapping)


def click_preset(pg, name):
    pg.click('#quickActions .qa-btn[data-preset="%s"]' % name)
    pg.wait_for_timeout(500)


def weekday_range(start, days):
    d0 = datetime.date.fromisoformat(start)
    return [(d0 + datetime.timedelta(days=i)).isoformat() for i in range(days)]


# ---------------------------------------------------------------- 시나리오
def scenario_saturday(br, base):
    """A · 실제 오늘(토요일) — 남은 토·일 두 밤만 (지난 금요일 없음)"""
    ctx, pg, errs = open_page(br, base)
    stub(pg, {})
    click_preset(pg, 'weekend')
    r = pg.evaluate(READ)
    days = [c['day'] for c in r['chips']]
    check('A 토요일 — 칩 2개 토·일 (금요일 없음)', r['shown'] and days == ['sat', 'sun'], days)
    check('A 토요일 — 「이번 주말」 버튼이 켜짐', r['qaActive'] == ['weekend'], r['qaActive'])
    act = [c for c in r['chips'] if c['active']]
    rec = [c for c in r['chips'] if c['rec']]
    check('A 토요일 — 활성 칩 1개 · 추천 배지 1개', len(act) == 1 and len(rec) == 1,
          (act and act[0]['text'], rec and rec[0]['text']))
    check('A 토요일 — 선택된 날짜가 dateInput·요약과 일치',
          bool(act) and r['date'] == act[0]['date'] and
          (str(int(r['date'][5:7])) + '월 ' + str(int(r['date'][8:10])) + '일') in r['summary'],
          (r['date'], act and act[0]['date'], r['summary']))
    check('A 토요일 — 22:00 기준으로 전환', r['time'] == '22:00' and '22:00' in r['summary'],
          (r['time'], r['summary']))
    check('A 토요일 — 추천 이유 1줄 표시', len(r['why']) > 6, r['why'])
    check('A 토요일 — 콘솔 오류 0건', len(errs) == 0, errs[:4])
    ctx.close()


def scenario_weekday(br, base):
    """B~E · 화요일: 금·토·일 3개 비교, 구름/달빛 두 기준, 칩 전환"""
    M = {'2026-12-04': 10, '2026-12-05': 45, '2026-12-06': 85}
    ctx, pg, errs = open_page(br, base, fake=(2026, 12, 1, 19, 30))   # 화요일
    stub(pg, M)
    click_preset(pg, 'weekend')
    r = pg.evaluate(READ)
    days = [c['day'] for c in r['chips']]
    check('B 화요일 — 금·토·일 칩 3개', r['shown'] and days == ['fri', 'sat', 'sun'], days)
    check('B 화요일 — 날짜 12/4 · 12/5 · 12/6',
          [c['date'] for c in r['chips']] == ['2026-12-04', '2026-12-05', '2026-12-06'],
          [c['date'] for c in r['chips']])
    act = [c for c in r['chips'] if c['active']]
    check('B 화요일 — 가장 맑은 금요일을 자동 선택',
          bool(act) and act[0]['day'] == 'fri' and r['date'] == '2026-12-04',
          (act and act[0]['text'], r['date']))
    check('B 화요일 — 구름까지 반영(allWx)', bool(r['wk']) and r['wk']['allWx'] is True,
          r['wk'] and r['wk']['allWx'])
    scores = {x['key']: x['score'] for x in (r['wk'] or {}).get('rows', [])}
    check('B 금 > 토 > 일 관측 지수', scores.get('fri', 0) > scores.get('sat', 0) > scores.get('sun', 0), scores)
    check('B 추천 이유에 세 날 구름이 보임',
          all(s in r['why'] for s in ('금 10%', '토 45%', '일 85%')) and '금요일' in r['why'], r['why'])
    check('B 칩 글자 — 요일+날짜(+추천)',
          r['chips'][0]['text'].startswith('금') and '12/4' in r['chips'][0]['text'],
          [c['text'] for c in r['chips']])
    check('B 칩에 aria-pressed', all(c['pressed'] in ('true', 'false') for c in r['chips']),
          [c['pressed'] for c in r['chips']])

    # C · 예보가 하나도 없으면 달빛 기준
    ctx2, pg2, errs2 = open_page(br, base, fake=(2026, 12, 1, 19, 30))
    stub(pg2, {})
    click_preset(pg2, 'weekend')
    r2 = pg2.evaluate(READ)
    rows = (r2['wk'] or {}).get('rows', [])
    check('C 예보 없음 — 달빛 기준으로 비교(allWx=false)', bool(r2['wk']) and r2['wk']['allWx'] is False,
          r2['wk'] and r2['wk']['allWx'])
    check('C 예보 없음 — 이유가 달빛 기준임을 밝힘', '달빛' in r2['why'] and '구름 예보 전' in r2['why'], r2['why'])
    check('C 예보 없음 — 달이 가장 어두운 밤을 골랐는가',
          bool(rows) and r2['wk']['best'] == min(rows, key=lambda x: x['illum'])['key'],
          (r2['wk'] and r2['wk']['best'], [(x['key'], x['illum']) for x in rows]))

    # D · 일부 날짜만 예보 → 한쪽만 유리해지지 않게 달빛 기준으로 되돌림
    ctx3, pg3, errs3 = open_page(br, base, fake=(2026, 12, 1, 19, 30))
    stub(pg3, {'2026-12-04': 5, '2026-12-05': 10})          # 일요일만 예보 없음
    click_preset(pg3, 'weekend')
    r3 = pg3.evaluate(READ)
    check('D 일부만 예보 — 구름을 빼고 달빛으로 공정 비교', r3['wk'] and r3['wk']['allWx'] is False,
          r3['wk'] and r3['wk']['allWx'])
    check('D 일부만 예보 — 이유도 달빛 기준', '구름 예보 전' in r3['why'], r3['why'])

    # E · 칩 전환 — 금 → 일
    before = pg.evaluate(READ)
    pg.click('#weekendChips .ws-chip[data-weekend-day="sun"]')
    pg.wait_for_timeout(600)
    after = pg.evaluate(READ)
    check('E 칩 전환 — dateInput 12/6', after['date'] == '2026-12-06', after['date'])
    check('E 칩 전환 — 요약 날짜 변경', '12월 6일' in after['summary'] and after['summary'] != before['summary'],
          (before['summary'], after['summary']))
    check('E 칩 전환 — 달·관측 지수가 그 밤 기준으로 바뀜',
          after['moon'] != before['moon'] and after['score'] != before['score'],
          (before['moon'], before['score'], after['moon'], after['score']))
    act2 = [c for c in after['chips'] if c['active']]
    check('E 칩 전환 — 활성 칩이 일요일로 이동', bool(act2) and act2[0]['day'] == 'sun',
          act2 and act2[0]['text'])
    check('E 칩 전환 — 직접 고른 뒤에는 추천이 날짜를 빼앗지 않음',
          after['wk']['userPicked'] is True and after['date'] == '2026-12-06',
          (after['wk']['userPicked'], after['date']))
    check('E 칩 전환 — 전환 바 유지', after['shown'] is True)
    check('E 화요일 시나리오 콘솔 오류 0건', len(errs) + len(errs2) + len(errs3) == 0,
          (errs + errs2 + errs3)[:4])
    ctx.close(); ctx2.close(); ctx3.close()


def scenario_hide(br, base):
    """F · 다른 프리셋·날짜 직접 변경 → 전환 바 숨김"""
    ctx, pg, errs = open_page(br, base)
    stub(pg, {'2026-12-04': 10, '2026-12-05': 45, '2026-12-06': 85})
    click_preset(pg, 'weekend')
    check('F 시작 — 전환 바 보임', pg.evaluate(READ)['shown'] is True)
    click_preset(pg, 'tonight')
    r = pg.evaluate(READ)
    check('F 「오늘 밤」 — 전환 바 숨김', r['hidden'] is True and r['qaActive'] == ['tonight'],
          (r['hidden'], r['qaActive']))
    click_preset(pg, 'weekend')
    check('F 「이번 주말」 다시 — 전환 바 보임', pg.evaluate(READ)['shown'] is True)
    click_preset(pg, 'dark')
    r = pg.evaluate(READ)
    check('F 「별 보기 좋은 날」 — 전환 바 숨김', r['hidden'] is True, (r['hidden'], r['qaActive']))
    click_preset(pg, 'weekend')
    pg.fill('#dateInput', '2026-12-20')
    pg.dispatch_event('#dateInput', 'change')
    pg.wait_for_timeout(500)
    r = pg.evaluate(READ)
    check('F 날짜 직접 변경 — 전환 바 숨김',
          r['hidden'] is True and r['date'] == '2026-12-20', (r['hidden'], r['date']))
    check('F 숨김 시나리오 콘솔 오류 0건', len(errs) == 0, errs[:4])
    ctx.close()


def scenario_sunday(br, base):
    """G · 일요일 — 남은 오늘 일요일 밤이 기본"""
    ctx, pg, errs = open_page(br, base, fake=(2026, 11, 29, 19, 30))
    stub(pg, {})
    click_preset(pg, 'weekend')
    r = pg.evaluate(READ)
    days = [c['day'] for c in r['chips']]
    act = [c for c in r['chips'] if c['active']]
    check('G 일요일 — 오늘(일) + 다음 주 토요일 칩', r['shown'] and days == ['sun', 'sat'], days)
    check('G 일요일 — 오늘 일 11/29 기본 선택',
          bool(act) and act[0]['day'] == 'sun' and r['date'] == '2026-11-29', (act and act[0]['text'], r['date']))
    check('G 일요일 — 다음 주 토 12/5', r['chips'][1]['date'] == '2026-12-05', r['chips'][1]['date'])
    check('G 일요일 — 이유에 오늘 밤 안내', '일요일' in r['why'], r['why'])
    pg.click('#weekendChips .ws-chip[data-weekend-day="sat"]')
    pg.wait_for_timeout(500)
    r2 = pg.evaluate(READ)
    check('G 일요일 — 다음 주 토요일로 전환', r2['date'] == '2026-12-05', r2['date'])
    check('G 일요일 콘솔 오류 0건', len(errs) == 0, errs[:4])
    ctx.close()


def scenario_dark(br, base):
    """I·J · 🌟 별 보기 좋은 날 — 비·흐린 삭(12/7) 대신 실제 관측 지수 좋은 날"""
    days = weekday_range('2026-12-01', 16)
    # 12/7(삭)은 흐리고 비, 나머지 예보일은 짙은 구름 — 12/4 만 맑음
    wet = {d: {'cloud': 95, 'prob': 90, 'mm': 1.2} for d in days}
    wet['2026-12-04'] = {'cloud': 5, 'prob': 0, 'mm': 0}
    ctx, pg, errs = open_page(br, base, fake=(2026, 12, 1, 19, 30))
    stub(pg, wet)
    r0 = pg.evaluate(READ)
    check('I 버튼 이름 — 🌟 별 보기 좋은 날', '별 보기 좋은 날' in r0['qaDarkLabel'], r0['qaDarkLabel'])
    check('J 패널 제목 — 앞으로 30일, 별 보기 좋은 날',
          r0['bestTitle'] == '앞으로 30일, 별 보기 좋은 날', r0['bestTitle'])
    check('J 부제 — 구름·강수까지 계산한다고 표시',
          '구름·강수' in r0['bestNote'] and '30일' in r0['bestNote'], r0['bestNote'])

    click_preset(pg, 'dark')
    d = pg.evaluate(DARK)
    check('I 12/7(흐림·비)이 아니라 맑은 12/4 선택', d['date'] == '2026-12-04', (d['date'], d['kind']))
    check('I 선택 근거가 구름·강수 반영(kind=wx)', d['kind'] == 'wx', d['kind'])
    check('I 23:00 기준으로 전환', d['time'] == '23:00' and '23:00' in d['summary'], (d['time'], d['summary']))
    check('I 안내 문구에 달빛·구름이 함께 나옴',
          '구름 5%' in d['toast'] and '달' in d['toast'], d['toast'])
    row47 = [x for x in d['rows'] if x['date'] == '2026-12-07']
    check('I 12/7 은 흐림/비로 크게 감점', bool(row47) and row47[0]['bad'] is True and row47[0]['score'] <= 12,
          row47 and (row47[0]['bad'], row47[0]['score']))

    cards = d['cards']
    dates = [c['date'] for c in cards]
    check('J 카드 3장', len(cards) == 3, dates)
    check('J 카드에 흐린 12/7 없음', '2026-12-07' not in dates, dates)
    check('J 카드 1위가 12/4', bool(dates) and dates[0] == '2026-12-04', dates)
    check('J 카드에 구름・달 정보 표시',
          all(('구름' in ' '.join(c['meta'])) and ('달' in ' '.join(c['meta'])) for c in cards),
          [c['meta'] for c in cards])
    good_scores = sorted([x['score'] for x in d['rows'] if not x['bad']], reverse=True)[:3]
    check('J 카드 = (흐린 밤을 뺀) 관측 지수 상위 3일',
          sorted([c['score'] for c in cards], reverse=True) == good_scores,
          ([c['score'] for c in cards], good_scores))

    # 카드 「이 밤으로 보기」 → 그 밤으로 이동
    pg.click('#bestNights .bn-btn[data-date="2026-12-04"]')
    pg.wait_for_timeout(500)
    d2 = pg.evaluate(DARK)
    check('J 카드 버튼 — 그 밤(12/4) 23시로 이동',
          d2['date'] == '2026-12-04' and d2['time'] == '23:00', (d2['date'], d2['time']))

    # 예보가 전혀 없으면 — 달이 가장 어두운 밤으로 먼저
    ctx2, pg2, errs2 = open_page(br, base, fake=(2026, 12, 1, 19, 30))
    stub(pg2, {})
    click_preset(pg2, 'dark')
    n = pg2.evaluate(DARK)
    darkest = min(n['rows'], key=lambda x: (x['illum'], x['i']))
    check('I 예보 없음 — 달이 가장 어두운 밤(예전 동작)으로 먼저',
          n['kind'] == 'moon' and n['date'] == darkest['date'], (n['kind'], n['date'], darkest['date']))
    check('I 예보 없음 — 안내에 「예보 전」이 나옴', '예보 전' in n['toast'], n['toast'])

    # 예보 16일이 전부 흐리면 — 범위 밖에서 달이 가장 어두운 밤
    dark_days = {x: {'cloud': 95, 'prob': 80, 'mm': 2.0} for x in days}
    ctx3, pg3, errs3 = open_page(br, base, fake=(2026, 12, 1, 19, 30))
    stub(pg3, dark_days)
    click_preset(pg3, 'dark')
    f = pg3.evaluate(DARK)
    check('I 16일 전부 흐림 — 예보 범위 밖 가장 어두운 밤',
          f['kind'] == 'far' and f['date'] >= '2026-12-17', (f['kind'], f['date']))
    check('I 16일 전부 흐림 — 안내 문구', '예보 범위' in f['toast'], f['toast'])
    check('I 별 보기 좋은 날 콘솔 오류 0건', len(errs) + len(errs2) + len(errs3) == 0,
          (errs + errs2 + errs3)[:4])
    ctx.close(); ctx2.close(); ctx3.close()


def scenario_layout(br, base):
    """H · 320 / 390 / 320 레드라이트 / 가로 / 1280 / 단일 파일판 — 넘침 0"""
    cases = [
        ('320', 320, 640, True, 'mobile.html', False),
        ('390', 390, 844, True, 'mobile.html', False),
        ('320 레드라이트', 320, 640, True, 'mobile.html', True),
        ('가로 844x390', 844, 390, True, 'mobile.html', False),
        ('1280 데스크톱', 1280, 900, False, 'desktop.html', False),
        ('단일 파일판 390', 390, 844, True, '별너울지도.html', False),
    ]
    for label, w, h, mobile, file, red in cases:
        ctx, pg, errs = open_page(br, base, file=file, w=w, h=h, mobile=mobile, red=red,
                                  fake=(2026, 12, 1, 19, 30))
        stub(pg, {'2026-12-04': 10, '2026-12-05': 45, '2026-12-06': 85})
        click_preset(pg, 'weekend')
        r = pg.evaluate(READ)
        body_red = pg.evaluate("document.body.classList.contains('red')")
        chips = r['chips']
        lines = len(set(c['top'] for c in chips))
        widest = max(c['right'] for c in chips) if chips else 0
        check('H %s — 칩 3개 표시' % label, r['shown'] and len(chips) == 3, [c['text'] for c in chips])
        check('H %s — 가로 넘침 0px (주말 바)' % label, r['overflow'] == 0, r['overflow'])
        check('H %s — 칩이 화면 안(우측 %d ≤ %d)' % (label, widest, r['innerW']),
              widest <= r['innerW'] + 1, (widest, r['innerW']))
        check('H %s — 칩 줄 수 1~2줄' % label, 1 <= lines <= 2, lines)
        check('H %s — 빠른 버튼 줄과 겹치지 않음' % label, r['barTop'] >= r['qaBottom'] - 1,
              (r['qaBottom'], r['barTop']))
        check('H %s — 칩 터치 높이 26px 이상' % label, min(c['h'] for c in chips) >= 26,
              [c['h'] for c in chips])
        check('H %s — 이유 1줄 표시' % label, len(r['why']) > 6, r['why'])
        if red:
            check('H %s — 레드라이트 모드로 떴음' % label, body_red is True, body_red)
        # 별 보기 좋은 날 화면도 같은 폭에서 넘치지 않는지
        click_preset(pg, 'dark')
        r2 = pg.evaluate(READ)
        check('H %s — 별 보기 좋은 날 넘침 0px' % label, r2['overflow'] == 0, r2['overflow'])
        check('H %s — 콘솔 오류 0건' % label, len(errs) == 0, errs[:4])
        ctx.close()


def main():
    targets = sys.argv[1:] or [LOCAL]
    with sync_playwright() as p:
        br = p.chromium.launch(args=['--no-sandbox', '--disable-dev-shm-usage'])
        for base in targets:
            base = base if base.endswith('/') else base + '/'
            if len(targets) > 1 or base != LOCAL:
                print('\n=== ' + base + ' ===')
            scenario_saturday(br, base)
            scenario_weekday(br, base)
            scenario_hide(br, base)
            scenario_sunday(br, base)
            scenario_dark(br, base)
            scenario_layout(br, base)
        br.close()
    print('\n=== 통과 %d · 실패 %d ===' % (len(PASSES), len(FAILS)))
    if FAILS:
        print('실패:', FAILS)
        sys.exit(1)


main()
