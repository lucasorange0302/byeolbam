#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""⏪ 별너울 v3.89 회귀 — 시간 역재생 · iOS 나침반(현재 v3.90: 카메라 방위 그대로) · 우주 쿠키

이번 회차
  ① ⏪ 라이브 하늘 시간 카드(#ltcDir·#ltcPlay)와 전천 지도 타임머신([data-tm-dir])에
     **시간 역재생(◀ 뒤로)** — 방향 토글 · 역재생 라벨(역재생 중 · -30분/초) · aria-pressed ·
     재생 중 방향 전환 · 과거로 흐르는 별/행성(계산 시각이 거꾸로) · 밤 창 끝에서 멈춤
  ② 🧭 iOS 나침반 — webkitCompassHeading 은 카메라(-Z) 방위입니다(v3.89 의 +180° 보정은
     실기기에서 정반대로 뒤집혀 v3.90 에서 되돌렸습니다). 합성 표본을 실제 처리 경로
     (LiveSky.feed)로 넣어 β 20~170° 에서 방위가 뒤집히지 않는지 확인:
     β 20~170° × gamma 0/±30/변화 · β 84↔96° 왕복 · alpha 회전 · 일시적 180° 튐
  ③ 🍪 떠다니는 쿠키 — 흐려진(is-over) 동안 클릭 통과 · transform 전환 제거 · 소수 좌표 ·
     좌표 박스 + 해제 여유 마진/350ms 유지로 경계에서 깜빡이지 않음
  ④ 🔖 버전(APP_RELEASE 39 · APP_PATCH 0 · sw 2026-12-02.3 · 네 판 v3.92 · README 39.0) · 넘침/오류 0

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v389.py
  실서버: python3 tools/test_v389.py https://parallax-kr.vercel.app
"""
import json
import math
import pathlib
import re
import sys
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T

from playwright.sync_api import sync_playwright

# v3.92 — 이 스위트의 나침반 표본(heading)은 **진북 방위**로 쓰여 있습니다.
# 실제 iOS 는 자북 방위를 주므로, 페이지의 feed 를 감싸 표본을 자북으로 바꿔 넣습니다.
# (편각 경로 자체는 test_v392 가 따로 검증합니다. 이렇게 두면 방위·자세 검증은 그대로입니다.)
def open_page(br, base, path='mobile.html', hash_='#live', viewport=(390, 844), mobile=True, url=None):
    ctx, pg, errs = T.open_page(br, base, path, hash_, viewport, mobile, url)
    pg.evaluate("""() => {
      if (!window.LiveSky || !LiveSky.declination) return;
      const d = LiveSky.declination();
      const o = LiveSky.feed;
      LiveSky.feed = (s, dt) => o((s && s.heading != null)
        ? Object.assign({}, s, { heading: (s.heading - d + 720) % 360 }) : s, dt);
    }""")
    return ctx, pg, errs



ROOT = T.ROOT
ok = T.ok
SHOTS = pathlib.Path('/workspace/screenshots/v389')
SHOTS.mkdir(parents=True, exist_ok=True)


def angd(a, b):
    return abs((a - b + 180) % 360 - 180)


# ---------------------------------------------------------------- 쿼터니언(합성 센서)
def qmul(a, b):
    return [a[0]*b[0]-a[1]*b[1]-a[2]*b[2]-a[3]*b[3],
            a[0]*b[1]+a[1]*b[0]+a[2]*b[3]-a[3]*b[2],
            a[0]*b[2]-a[1]*b[3]+a[2]*b[0]+a[3]*b[1],
            a[0]*b[3]+a[1]*b[2]-a[2]*b[1]+a[3]*b[0]]


def qaxis(ax, deg):
    h = math.radians(deg) / 2
    s = math.sin(h)
    return [math.cos(h), ax[0]*s, ax[1]*s, ax[2]*s]


def qrot(q, v):
    p = qmul(qmul(q, [0.0] + list(v)), [q[0], -q[1], -q[2], -q[3]])
    return p[1:]


def qeuler(a, b, g):
    """W3C 규약 R = Rz(alpha)·Rx(beta)·Ry(gamma) — app.js qFromEuler 와 같습니다."""
    return qmul(qmul(qaxis([0, 0, 1], a), qaxis([1, 0, 0], b)), qaxis([0, 1, 0], g))


def az_of(q, v):
    x, y, z = qrot(q, v)
    return math.degrees(math.atan2(x, y)) % 360


def pose(alpha, beta, gamma):
    """그 자세에서 (카메라 방위, 화면 위 방위, 화면 위 수평 성분)을 계산."""
    q = qeuler(alpha, beta, gamma)
    cam = az_of(q, [0, 0, -1])
    top = az_of(q, [0, 1, 0])
    hy = math.hypot(*qrot(q, [0, 1, 0])[:2])
    return cam, top, hy


def heading_for(alpha, beta, gamma):
    """iOS webkitCompassHeading 은 '카메라(-Z)' 방위 — v3.90 에서 자세 보정 없이 그대로 씁니다."""
    cam, top, hy = pose(alpha, beta, gamma)
    return cam


def sweep(rows, per=4):
    """[(alpha,beta,gamma) ...] 를 실제 처리 경로에 차례로 넣고 상태를 돌려받는다."""
    return rows


def feed_rows(pg, rows, per=3, keep=None, warm=0):
    return json.loads(pg.evaluate("""([rows, per, keep, warm]) => {
        const res = [];
        for (let i = 0; i < rows.length; i++) {
          const r = rows[i];
          for (let w = 0; w < warm; w++) LiveSky.feed({alpha: r.alpha, beta: r.beta, gamma: r.gamma, heading: r.heading, acc: r.acc}, 0.016);
          for (let k = 0; k < per; k++) LiveSky.feed({alpha: r.alpha, beta: r.beta, gamma: r.gamma, heading: r.heading, acc: r.acc}, 0.016);
          const st = LiveSky.state();
          if (!keep || i % keep === 0) res.push({i: i, az: +st.az.toFixed(2), alt: +st.alt.toFixed(2),
                                                 comp: st.compass == null ? null : +st.compass.toFixed(2)});
        }
        return JSON.stringify(res);
    }""", [rows, per, keep, warm]))


def enable_sensor(pg):
    pg.evaluate("() => { LiveSky.enableSensor(); }")
    pg.wait_for_timeout(500)


# ===================================================================== A
def part_a(br, base):
    ctx, pg, errs = open_page(br, base, 'mobile.html', '#live', viewport=(390, 844))
    pg.evaluate("() => document.getElementById('liveTimeBtn').click()")
    pg.wait_for_timeout(400)

    # A1 마크업 — 방향 토글 두 칸 + 배속 칩 4개는 그대로
    m = pg.evaluate("""() => { const g = document.getElementById('ltcDir');
        const card = document.getElementById('liveTimeCard');
        if (!g) return null;
        const bs = [...g.querySelectorAll('[data-dir]')];
        return { inCard: card.contains(g), role: g.getAttribute('role'), label: g.getAttribute('aria-label'),
          n: bs.length, txt: bs.map(b => b.textContent.trim()),
          dir: bs.map(b => b.getAttribute('data-dir')), press: bs.map(b => b.getAttribute('aria-pressed')),
          speeds: document.querySelectorAll('#ltcSpeeds [data-speed]').length }; }""")
    ok('A1 #liveTimeCard 안 #ltcDir — ▶ 앞으로 / ◀ 뒤로 두 칸 · aria-pressed · 배속 4칸 유지',
       m and m['inCard'] and m['role'] == 'group' and m['n'] == 2
       and m['txt'] == ['▶ 앞으로', '◀ 뒤로'] and m['dir'] == ['1', '-1']
       and m['press'] == ['true', 'false'] and m['speeds'] == 4, m)

    # A2 뒤로 선택 — 라벨·아이콘·aria-pressed
    pg.click('#ltcDir [data-dir="-1"]')
    pg.wait_for_timeout(200)
    d = pg.evaluate("""() => ({ press: [...document.querySelectorAll('#ltcDir [data-dir]')].map(b => b.getAttribute('aria-pressed')),
        active: [...document.querySelectorAll('#ltcDir [data-dir]')].map(b => b.classList.contains('is-active')),
        lbl: document.getElementById('ltcPlayLbl').textContent,
        ico: document.querySelector('#ltcPlay .ltc-play-ico').textContent,
        aria: document.getElementById('ltcPlay').getAttribute('aria-label') })""")
    ok('A2 ◀ 뒤로 — aria-pressed true/false · 라벨 「뒤로 감기 준비」 · 아이콘 ◀',
       d['press'] == ['false', 'true'] and d['active'] == [False, True]
       and d['lbl'] == '뒤로 감기 준비' and d['ico'] == '◀' and '역재생' in d['aria'], d)

    # A3 역재생 — 시각이 거꾸로 흐른다
    pg.evaluate("() => { OneulBam.state.tmSpeed = 30; }")
    pg.click('#ltcPlay')
    pg.wait_for_timeout(250)
    p0 = json.loads(pg.evaluate("() => JSON.stringify(LiveSky.play())"))
    pg.wait_for_timeout(1200)
    p1 = json.loads(pg.evaluate("() => JSON.stringify(LiveSky.play())"))
    l1 = pg.evaluate("""() => ({ lbl: document.getElementById('ltcPlayLbl').textContent,
        now: document.getElementById('ltcNow').textContent,
        btn: document.getElementById('liveTimeBtn').textContent,
        time: document.getElementById('ltcTime').value })""")
    adv = (p1['simJd'] - p0['simJd']) * 1440 if p0['simJd'] is not None else -999
    ok('A3 재생하면 하늘 시각이 과거로 흐른다(1초에 약 -30분)', p1['playing'] and p1['dir'] == -1
       and p1['simJd'] is not None and -50 <= adv <= -8, {'advancedMin': round(adv, 1), 'p0': p0, 'p1': p1})
    ok('A4 역재생 라벨 — 「역재생 중 · -30분/초」 · 카드 머리글 · 🕒 버튼 ⏸',
       '역재생 중' in l1['lbl'] and '-30분/초' in l1['lbl'] and '역재생 중' in l1['now']
       and l1['btn'].startswith('⏸'), l1)
    def hm(t):
        return int(t[:2]) * 60 + int(t[3:5])
    ok('A5 시각 칸이 재생 시각(과거)과 같다', re.match(r'^\d\d:\d\d$', l1['time'] or '') is not None
       and abs(((hm(l1['time']) - hm(p1['clock']) + 720) % 1440) - 720) <= 1,
       {'time': l1['time'], 'clock': p1['clock']})

    # A6 재생 중 방향 전환 — 같은 자리에서 앞으로
    jd_rev = p1['simJd']
    pg.click('#ltcDir [data-dir="1"]')
    pg.wait_for_timeout(900)
    p2 = json.loads(pg.evaluate("() => JSON.stringify(LiveSky.play())"))
    fwd = (p2['simJd'] - jd_rev) * 1440
    lbl2 = pg.evaluate("() => document.getElementById('ltcPlayLbl').textContent")
    ok('A6 재생 중 ▶ 앞으로로 바꾸면 그 자리에서 앞으로 흐른다', p2['playing'] and p2['dir'] == 1
       and fwd >= 5 and '시간 흐르는 중' in lbl2, {'forwardMin': round(fwd, 1), 'lbl': lbl2})

    # A7 멈춤
    pg.click('#ltcPlay')
    pg.wait_for_timeout(250)
    p3 = json.loads(pg.evaluate("() => JSON.stringify(LiveSky.play())"))
    pg.wait_for_timeout(500)
    p4 = json.loads(pg.evaluate("() => JSON.stringify(LiveSky.play())"))
    ok('A7 일시정지 — 시각 고정 · aria-pressed false',
       (not p3['playing']) and abs(p4['simJd'] - p3['simJd']) < 1e-9
       and pg.evaluate("() => document.getElementById('ltcPlay').getAttribute('aria-pressed')") == 'false',
       {'p3': p3, 'p4': p4})

    # A8 역재생 중 하늘·행성이 실제 '과거 시각'으로 계산된다 (앞으로와 반대 방향)
    both = pg.evaluate("""() => {
        const S = OneulBam.state, out = {};
        const snap = () => { const c = OneulBam.computeNight();
          const p = c.planets && c.planets.length ? c.planets[0] : null;
          return { jd: c.jd, az: p ? p.hor.az : null, alt: p ? p.hor.alt : null }; };
        S.tmSpeed = 30; S.tmDir = 1;
        document.getElementById('ltcPlay').click();
        return new Promise(res => setTimeout(() => {
          document.getElementById('ltcPlay').click();
          const a = snap();
          S.tmDir = -1;
          document.getElementById('ltcPlay').click();
          setTimeout(() => {
            document.getElementById('ltcPlay').click();
            const b = snap();
            out.fwd = a; out.rev = b;
            res(JSON.stringify(out));
          }, 1200);
        }, 1200));
      }""")
    both = json.loads(both)
    da = (both['fwd']['az'] - both['rev']['az'] + 540) % 360 - 180
    ok('A8 역재생은 앞으로 재생의 반대 방향으로 천체가 움직인다(행성 방위)', both['rev']['jd'] < both['fwd']['jd']
       and both['fwd']['az'] is not None and abs(da) > 0.2 and abs(da) < 40, {'deltaAz': round(da, 2), 'both': both})

    ok('A9 라이브 역재생 콘솔 오류 0', not errs, errs[:4])
    ctx.close()


# ===================================================================== B
DOCK_JS = "() => [...document.querySelectorAll('[data-tm]')].filter(d => d.querySelector('[data-tm-dir]'))"


def part_b(br, base):
    ctx, pg, errs = open_page(br, base, 'mobile.html', '#skymap', viewport=(390, 844))
    n = pg.evaluate("() => (%s)().length" % DOCK_JS)
    ok('B1 타임머신 도크 두 곳(라이브·전천 지도) 모두 ▶/◀ 방향 토글을 가진다', n == 2, {'docks': n})

    m = pg.evaluate("""() => { const d = (%s)()[1]; const b = d.querySelector('[data-tm-dir]');
        return { txt: b.textContent.trim(), press: b.getAttribute('aria-pressed'), cls: b.className,
          speed: d.querySelector('[data-tm-speed]').textContent }; }""" % DOCK_JS)
    ok('B2 도크 방향 토글 — 기본 ▶ 앞으로 · aria-pressed false · 속도 라벨 5분/초',
       m['txt'] == '▶ 앞으로' and m['press'] == 'false' and 'tm-chip' in m['cls']
       and m['speed'].strip() == '5분/초', m)

    pg.evaluate("""() => { const d = (%s)()[1];
        d.querySelector('[data-tm-dir]').click(); }""" % DOCK_JS)
    pg.wait_for_timeout(200)
    m2 = pg.evaluate("""() => { const d = (%s)()[1];
        const b = d.querySelector('[data-tm-dir]'), dial = d.querySelector('[data-tm-dial]');
        return { txt: b.textContent.trim(), press: b.getAttribute('aria-pressed'), active: b.classList.contains('is-active'),
          speed: d.querySelector('[data-tm-speed]').textContent, vtext: dial.getAttribute('aria-valuetext'),
          vnow: dial.getAttribute('aria-valuenow'), play: d.querySelector('[data-tm-play]').textContent.trim() }; }""" % DOCK_JS)
    ok('B3 ◀ 뒤로 — aria-pressed true · 다이얼 aria-valuetext 역재생 5분/초 · 재생 버튼 ◀ · 시계 ◀',
       m2['txt'] == '◀ 뒤로' and m2['press'] == 'true' and m2['active']
       and m2['speed'].strip() == '5분/초' and '역재생' in (m2['vtext'] or '')
       and m2['vnow'] == '5' and m2['play'] == '◀', m2)

    # B4 역재생 — '지금'에서 시작하면 그 밤의 끝(일출 직전)에서 거슬러 올라간다
    pg.evaluate("() => { OneulBam.state.tmSpeed = 30; }")
    pg.evaluate("""() => { const d = (%s)()[1];
        d.querySelector('[data-tm-now]').click(); }""" % DOCK_JS)
    pg.wait_for_timeout(300)
    pg.evaluate("() => { const d = (%s)()[1]; d.querySelector('[data-tm-play]').click(); }" % DOCK_JS)
    pg.wait_for_timeout(300)
    a0 = json.loads(pg.evaluate("() => JSON.stringify(LiveSky.play())"))
    pg.wait_for_timeout(1400)
    a1 = json.loads(pg.evaluate("() => JSON.stringify(LiveSky.play())"))
    clk = pg.evaluate("() => { const d = (%s)()[1]; return d.querySelector('[data-tm-clock]').textContent; }" % DOCK_JS)
    ok('B4 전천 지도 역재생 — 일출 직전(0.98)에서 시작해 frac·simJd 감소 · 시계에 「역재생」',
       a1['playing'] and a1['dir'] == -1 and a0['frac'] > 0.9 and a1['frac'] < a0['frac']
       and a1['simJd'] < a0['simJd'] and '역재생' in clk, {'a0': a0, 'a1': a1, 'clock': clk})

    # B5 밤 창의 시작(일몰)에서 멈춘다 — '일몰부터' 로 frac 0 에 둔 뒤 역재생
    pg.evaluate("""() => { const d = (%s)()[1];
        d.querySelector('[data-tm-sunset]').click(); }""" % DOCK_JS)
    pg.wait_for_timeout(300)
    b5a = json.loads(pg.evaluate("() => JSON.stringify(LiveSky.play())"))
    pg.evaluate("() => { const d = (%s)()[1]; d.querySelector('[data-tm-play]').click(); }" % DOCK_JS)
    pg.wait_for_timeout(900)
    b5 = json.loads(pg.evaluate("() => JSON.stringify(LiveSky.play())"))
    ok('B5 일몰(밤 창 시작)까지 되감으면 그 자리에서 멈춘다 — frac 0 · playing false',
       b5a['frac'] <= 0.002 and (not b5['playing']) and b5['frac'] <= 0.002, {'before': b5a, 'after': b5})

    # B6 다시 앞으로 — frac 증가
    pg.evaluate("""() => { const d = (%s)()[1];
        d.querySelector('[data-tm-dir]').click(); d.querySelector('[data-tm-play]').click(); }""" % DOCK_JS)
    pg.wait_for_timeout(900)
    b6 = json.loads(pg.evaluate("() => JSON.stringify(LiveSky.play())"))
    ok('B6 ▶ 앞으로로 바꾸면 다시 앞으로 흐른다', b6['dir'] == 1 and b6['frac'] > b5['frac'],
       {'b5': b5['frac'], 'b6': b6})
    pg.evaluate("() => { const d = (%s)()[1]; d.querySelector('[data-tm-play]').click(); }" % DOCK_JS)
    ok('B7 전천 지도 역재생 콘솔 오류 0', not errs, errs[:4])
    ctx.close()


# ===================================================================== C
def part_c(br, base):
    ctx, pg, errs = open_page(br, base, 'mobile.html', '#live', viewport=(390, 844))
    enable_sensor(pg)
    st = json.loads(pg.evaluate("() => JSON.stringify(LiveSky.state())"))
    ok('C1 센서 추적 켜짐 (합성 표본을 받을 준비)', st['sensor'], st)

    def check(name, rows, label):
        feed_rows(pg, [rows[0]] * 1, per=40, keep=1)      # 첫 자세에서 수렴시킨 뒤 측정
        got = feed_rows(pg, rows, per=(8 if len(rows) >= 20 else 20), keep=1)
        errs_win = []
        for r, g in zip(rows, got):
            e = angd(g['az'], r['want'])
            errs_win.append(e)
        worst = max(errs_win) if errs_win else 999
        flips = sum(1 for e in errs_win if 150 <= e <= 210)
        ok(name, worst < 6 and flips == 0,
           {'%s maxErr' % label: round(worst, 2), 'flips180': flips,
            'worst_i': errs_win.index(worst) if errs_win else None})

    # C2 β 20→170 (gamma 0) — 카메라 방위(iOS 값)를 그대로 넣는다
    rows = []
    for i in range(0, 151, 2):
        beta = 20 + i
        cam, top, hy = pose(35, beta, 0)
        rows.append({'alpha': 35, 'beta': beta, 'gamma': 0, 'want': cam,
                     'heading': cam})
    check('C2 β 20→170° — 카메라 방위가 한 번도 180° 뒤집히지 않는다', rows, 'beta')

    # C3 제시된 기울기 조합 — β 30·60·90·120·150° × γ 0·±30° (자세마다 충분히 수렴시킨 뒤 측정)
    for g in (0, 30, -30):
        rows = []
        for beta in (30, 60, 90, 120, 150):
            cam, top, hy = pose(35, beta, g)
            rows.append({'alpha': 35, 'beta': beta, 'gamma': g, 'want': cam,
                         'heading': cam})
        got = feed_rows(pg, rows, per=4, keep=1, warm=140)
        errs_ = [angd(x['az'], r['want']) for r, x in zip(rows, got)]
        flips = sum(1 for e in errs_ if 150 <= e <= 210)
        ok('C3 beta 30·60·90·120·150° · gamma %+d° — 180° 뒤집힘 없이 카메라 방위와 일치' % g,
           max(errs_) < 6 and flips == 0,
           {'errs': [round(e, 2) for e in errs_], 'flips180': flips,
            'poses': [(r['beta'], r['gamma'], round(r['want'], 1), round(x['az'], 1)) for r, x in zip(rows, got)]})

    # C4 beta 80~160° + gamma -40→40 동시 변화 (비스듬히 돌려 들기)
    rows = []
    for i in range(0, 41):
        beta = 80 + i * 2
        g = -40 + i * 2
        cam, top, hy = pose(35, beta, g)
        rows.append({'alpha': 35, 'beta': beta, 'gamma': g, 'want': cam,
                     'heading': cam})
    check('C4 beta·gamma 를 함께 움직여도(비스듬히) 180° 튐 없음', rows, 'tilt')

    # C5 경계 왕복 — 84°↔96° 를 20번 오가도 180° 가 뒤집히지 않는다
    rows = []
    for k in range(20):
        for beta in (84, 88, 92, 96, 92, 88):
            cam, top, hy = pose(35, beta, 0)
            rows.append({'alpha': 35, 'beta': beta, 'gamma': 0, 'want': cam,
                         'heading': cam})
    check('C5 β 84↔96° 왕복 20회 — 180° 반전 없음', rows, 'osc')

    # C6 alpha 회전 — 사용자가 몸을 돌리면 카메라 방위가 따라간다
    rows = []
    for i in range(0, 91):
        alpha = 30 + i * 2
        cam, top, hy = pose(alpha, 120, 0)
        rows.append({'alpha': alpha, 'beta': 120, 'gamma': 0, 'want': cam,
                     'heading': cam})
    check('C6 몸을 180° 돌려도(alpha 변화) 카메라 방위가 따라간다', rows, 'turn')

    # C7 일시적인 180° 튐(6표본)이 화면 방위를 뒤집지 않는다
    pg.evaluate("() => { LiveSky.disableSensor(); }")
    pg.wait_for_timeout(150)
    enable_sensor(pg)
    steady = []
    cam, top, hy = pose(35, 110, 0)
    for i in range(70):
        bad = 30 <= i < 33
        steady.append({'alpha': 35, 'beta': 110, 'gamma': 0,
                       'heading': (cam + 180) % 360 if bad else cam})
    got = feed_rows(pg, steady, per=2, keep=1)
    worst = max(angd(g['az'], cam) for g in got)
    flip_now = [g for g in got if 150 <= angd(g['az'], cam) <= 210]
    ok('C7 나침반이 잠깐 180° 튀어도(6표본) 화면 방위는 그대로', worst < 12 and not flip_now,
       {'maxErr': round(worst, 2), 'flipped': len(flip_now), 'want': round(cam, 2)})

    # C8 나침반 값이 그대로(카메라 방위) track.comp 에 들어간다 — v3.89 처럼 자세로 옮기지 않는다
    pg.evaluate("() => { LiveSky.disableSensor(); }")
    pg.wait_for_timeout(150)
    enable_sensor(pg)
    cam, top, hy = pose(35, 120, 0)
    feed_rows(pg, [{'alpha': 35, 'beta': 120, 'gamma': 0, 'heading': cam}], per=40, keep=1)
    stc = json.loads(pg.evaluate("() => JSON.stringify(LiveSky.state())"))
    ok('C8 beta 120° — track.comp 이 들어온 나침반 값(카메라 방위) 그대로다 — 180° 덧셈 없음',
       stc['compass'] is not None and angd(stc['compass'], cam) < 3
       and angd(stc['compass'], (cam + 180) % 360) > 90,
       {'comp': stc['compass'], 'cam': round(cam, 2), 'plus180': round((cam + 180) % 360, 2)})

    # C10 iOS 나침반 미보정(webkitCompassAccuracy < 0) — 170° 틀린 값이 와도 화면이 따라가지 않는다
    pg.evaluate("() => { LiveSky.disableSensor(); }")
    pg.wait_for_timeout(150)
    enable_sensor(pg)
    cam, top, hy = pose(35, 110, 0)                        # 고도 20° · β 110° (IMG_2638 과 같은 넘김 자세)
    feed_rows(pg, [{'alpha': 35, 'beta': 110, 'gamma': 0, 'heading': cam}], per=40, keep=1)
    base_c = json.loads(pg.evaluate("() => JSON.stringify(LiveSky.state())"))['compass']
    bad = [{'alpha': 35, 'beta': 110, 'gamma': 0, 'heading': (cam + 170) % 360, 'acc': -1}
           for _ in range(40)]
    got = feed_rows(pg, bad, per=1, keep=1)
    worst = max(angd(g['az'], cam) for g in got)
    comp_now = json.loads(pg.evaluate("() => JSON.stringify(LiveSky.state())"))['compass']
    ok('C10 미보정(accuracy -1) 170° 틀린 값 ×40표본 — 화면 방위·comp 가 흔들리지 않는다',
       worst < 8 and comp_now is not None and angd(comp_now, base_c) < 6,
       {'maxErr': round(worst, 2), 'comp': comp_now, 'before': base_c, 'want': round(cam, 2)})

    # C11 보정된(accuracy 10) 같은 편차는 12표본 뒤 실제 회전으로 받아들인다 (C10 이 전면 차단이 아님)
    good = [{'alpha': 35, 'beta': 110, 'gamma': 0, 'heading': (cam + 170) % 360, 'acc': 10}
            for _ in range(40)]
    feed_rows(pg, good, per=1, keep=1)
    comp_after = json.loads(pg.evaluate("() => JSON.stringify(LiveSky.state())"))['compass']
    ok('C11 accuracy 10 의 같은 편차는 새 기준으로 받아들인다',
       comp_after is not None and angd(comp_after, (cam + 170) % 360) < 8,
       {'comp': comp_after, 'fed': round((cam + 170) % 360, 2)})
    pg.evaluate("() => { LiveSky.disableSensor(); }")
    ok('C9 나침반 검증 콘솔 오류 0', not errs, errs[:4])
    ctx.close()


# ===================================================================== D
def part_d(br, base):
    ctx, pg, errs = open_page(br, base, 'mobile.html', '#live', viewport=(390, 844))
    css = pg.evaluate("""() => { const b = document.querySelector('.cookie-float .cookie-float-btn');
        const cs = getComputedStyle(b);
        const sh = [...document.styleSheets].flatMap(s => { try { return [...s.cssRules]; } catch (e) { return []; } })
          .map(r => r.cssText).filter(t => t.includes('cookie-float'));
        return { trans: cs.transitionProperty, transAll: cs.transition,
                 overPe: (sh.find(t => t.includes('is-over') && t.includes('pointer-events')) || ''),
                 btnRule: (sh.find(t => t.includes('.cookie-float-btn {') || t.includes('.cookie-float-btn{')) || '') }; }""")
    ok('D1 .cookie-float-btn 전환에 transform 이 없다(떨림 원인 제거)',
       'transform' not in (css['trans'] or '') and 'transform' not in (css['transAll'] or ''), css['trans'])
    ok('D2 흐려진 상태(.is-over)에는 쿠키 버튼이 포인터를 받지 않는다(pointer-events:none)',
       'pointer-events' in (css['overPe'] or '') and 'none' in (css['overPe'] or ''), css['overPe'])

    # D3 버튼 위에 쿠키를 겹쳐 놓으면 is-over + 그 자리 클릭은 아래 버튼이 받는다
    pg.evaluate("""() => { const b = document.getElementById('liveTimeBtn'); const r = b.getBoundingClientRect();
        SpaceUI.moveCookieFloat(r.left + 4, r.top + 4); }""")
    pg.wait_for_timeout(260)
    ov = json.loads(pg.evaluate("() => JSON.stringify(SpaceUI.cookieFloat())"))
    probe = pg.evaluate("""() => { const b = document.querySelector('.cookie-float .cookie-float-btn');
        const r = b.getBoundingClientRect();
        const e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
        const cs = getComputedStyle(b);
        return { hit: e ? (e.id || e.className || e.tagName) : null, pe: cs.pointerEvents,
                 rot: b.style.transform, box: document.getElementById('cookieFloat').style.transform }; }""")
    ok('D3 버튼 위를 지나면 흐려지고(is-over) 그 자리의 포인터는 아래 버튼이 받는다',
       ov['over'] and probe['pe'] == 'none' and probe['hit'] == 'liveTimeBtn', {'over': ov, 'probe': probe})

    # D4 실제 클릭이 아래 버튼으로 전달된다 (시간 카드가 열린다)
    opened = pg.evaluate("""() => { const card = document.getElementById('liveTimeCard');
        const before = card.hidden;
        const b = document.querySelector('.cookie-float .cookie-float-btn');
        const r = b.getBoundingClientRect();
        const e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
        if (e) e.click();
        return { before: before, after: card.hidden, hit: e ? (e.id || e.tagName) : null }; }""")
    ok('D4 흐려진 쿠키 아래 버튼을 누르면 그 버튼이 동작한다(🕒 시간 카드 열림)',
       opened['hit'] == 'liveTimeBtn' and opened['before'] is True and opened['after'] is False, opened)

    # D5 좌표가 소수점으로 움직인다 (1px 반올림 떨림 없음)
    fr = pg.evaluate("""() => new Promise(res => {
        const c = document.getElementById('cookieFloat'), b = c.querySelector('.cookie-float-btn');
        const seen = [];
        let n = 0;
        const t = setInterval(() => {
          seen.push({ box: c.style.transform, rot: b.style.transform });
          if (++n >= 8) { clearInterval(t); res(JSON.stringify(seen)); }
        }, 90);
      })""")
    fr = json.loads(fr)
    dec = [x for x in fr if re.search(r'-?\d+\.\d+px', x['box'] or '')]
    rotdec = [x for x in fr if re.search(r'rotate\(-?\d+\.\d+deg\)', x['rot'] or '')]
    ok('D5 쿠키 좌표·회전이 소수 둘째 자리까지 — 1px·1° 반올림 떨림 없음',
       len(dec) >= 6 and len(rotdec) == len(fr), {'withDecimal': len(dec), 'n': len(fr), 'sample': fr[0]})

    # D6 버튼에 살짝 걸친 자리에서 1.2초 흔들어도 is-over 가 깜빡이지 않는다
    flick = pg.evaluate("""() => new Promise(res => {
        const card = document.getElementById('liveTimeCard'); if (!card.hidden) document.getElementById('ltcClose').click();
        const b = document.getElementById('liveTimeBtn'); const r = b.getBoundingClientRect();
        const x0 = r.left + 3, y0 = r.top + 6;
        SpaceUI.moveCookieFloat(x0, y0);
        const seq = []; let n = 0;
        const t = setInterval(() => {
          n++;
          SpaceUI.moveCookieFloat(x0 + (n % 2 ? 0.4 : -0.4), y0 + (n % 3 ? 0.3 : -0.3));
          seq.push(document.getElementById('cookieFloat').classList.contains('is-over'));
          if (n >= 20) { clearInterval(t);
            let toggles = 0;
            for (let i = 1; i < seq.length; i++) if (seq[i] !== seq[i-1]) toggles++;
            res(JSON.stringify({seq: seq, toggles: toggles, over: seq[seq.length-1]}));
          }
        }, 60);
      })""")
    flick = json.loads(flick)
    ok('D6 버튼에 걸친 채 1.2초 미세하게 흔들어도 is-over 가 깜빡이지 않는다', flick['toggles'] <= 1 and flick['over'],
       {'toggles': flick['toggles'], 'seq': flick['seq'][:12]})

    # D7 버튼을 벗어나면 최소 유지(350ms) 뒤에 풀린다 — 그리고 실제로 풀린다
    pg.evaluate("""() => { const b = document.getElementById('liveTimeBtn'); const r = b.getBoundingClientRect();
        SpaceUI.moveCookieFloat(r.left + 4, r.top + 4); }""")
    pg.wait_for_timeout(450)
    on = pg.evaluate("() => document.getElementById('cookieFloat').classList.contains('is-over')")
    pg.evaluate("() => { SpaceUI.moveCookieFloat(4, 300); }")
    pg.wait_for_timeout(120)
    still = pg.evaluate("() => document.getElementById('cookieFloat').classList.contains('is-over')")
    pg.wait_for_timeout(700)
    gone = pg.evaluate("() => document.getElementById('cookieFloat').classList.contains('is-over')")
    ok('D7 버튼에서 벗어나면 최소 유지(350ms) 뒤에 흐림이 풀린다', on and still and not gone,
       {'on': on, 'at120ms': still, 'at720ms': gone})

    # D8 판정은 회전 DOM 측정이 아니라 좌표(CFM.x·y) 기준이다
    src = (ROOT / 'space-ui.js').read_text(encoding='utf-8')
    blk = src[src.index('function cfCheckOver'):src.index('function cfNudge')]
    ok('D8 cfCheckOver 가 elementsFromPoint/getBoundingClientRect 재측정을 쓰지 않는다',
       'elementsFromPoint' not in blk and 'CF.getBoundingClientRect' not in blk
       and 'cfBlocks()' in blk and 'overT' in blk, '')
    ok('D9 쿠키 점검 콘솔 오류 0', not errs, errs[:4])
    ctx.close()


# ===================================================================== E
def part_e(base):
    app = (ROOT / 'app.js').read_text(encoding='utf-8')
    sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
    rd = (ROOT / 'README.md').read_text(encoding='utf-8')
    html = (ROOT / 'index.html').read_text(encoding='utf-8')
    css = (ROOT / 'styles.css').read_text(encoding='utf-8')
    ui = (ROOT / 'space-ui.js').read_text(encoding='utf-8')
    pm = re.search(r"const APP_PATCH = '(\d*)'", app)
    ok('E1 app.js APP_RELEASE 39 · APP_PATCH 2 (v3.92)', "const APP_RELEASE = '39'" in app
       and bool(pm) and pm.group(1) == '2', {'patch': pm.group(1) if pm else None})
    ok('E2 sw.js 캐시 2026-12-02.3', "var VERSION = '2026-12-02.3'" in sw, '')
    ok('E3 index.html 정적 표기 별너울 v3.92', '별너울 v3.92' in html and '별너울 v3.89' not in html, '')
    ok('E4 README 에 39.0 절', '## 2026-12-02 업데이트 (39.0)' in rd, '')
    ok('E5 app.js — 방향 상태(tmDir)·setTmDir·tmSignedSpeed · 나침반 보정 코드 제거(v3.90)',
       'tmDir: 1' in app and 'function setTmDir' in app and 'function tmSignedSpeed' in app
       and 'function compassToCamAz' not in app and 'compassToCamAz(' not in app
       and 'track.compK' not in app and 'compK:' not in app
       and 'pushCompass(A.mod(heading, 360), now)' in app, '')
    ok('E6 space-ui.js — is-over 클릭 통과 CSS · 소수 좌표 · 좌표 박스 판정',
       'pointer-events: none' in css and '.cookie-float.is-over .cookie-float-btn' in css
       and 'CFM.x.toFixed(2)' in ui and 'CFM.rot.toFixed(2)' in ui and 'overT' in ui, '')
    ok('E7 키보드·스크린리더 — 방향 토글 aria-pressed · 다이얼 aria-valuetext 역재생',
       'paintTmDir' in app and "b.setAttribute('aria-label'" in app and '역재생 ' in app, '')
    for name, label in (('mobile.html', '모바일판'), ('desktop.html', '데스크톱판'),
                        ('별너울지도.html', '단일 파일판')):
        doc = (ROOT / name).read_text(encoding='utf-8')
        ok('E8 %s — v3.92 · 방향 토글(#ltcDir·data-tm-dir)' % label,
           '별너울 v3.92' in doc and 'id="ltcDir"' in doc and 'data-tm-dir' in doc, '')


# ===================================================================== F
def part_f(br, base):
    for w, h, mobile, label in ((390, 844, True, '390×844'), (1280, 800, False, '1280×800')):
        ctx, pg, errs = open_page(br, base, 'mobile.html' if mobile else 'desktop.html', '#live',
                                    viewport=(w, h), mobile=mobile)
        pg.evaluate("() => document.getElementById('liveTimeBtn').click()")
        pg.wait_for_timeout(400)
        pg.evaluate("() => document.getElementById('ltcDir').querySelector('[data-dir=\"-1\"]').click()")
        pg.wait_for_timeout(200)
        pg.evaluate("() => { OneulBam.state.tmSpeed = 5; document.getElementById('ltcPlay').click(); }")
        pg.wait_for_timeout(700)
        m = pg.evaluate("""() => { const c = document.getElementById('liveTimeCard');
            const r = c.getBoundingClientRect();
            const dir = document.getElementById('ltcDir').getBoundingClientRect();
            return { docOv: Math.max(0, document.documentElement.scrollWidth - document.documentElement.clientWidth),
              cardOv: Math.max(0, c.scrollWidth - c.clientWidth),
              dirIn: dir.left >= -1 && dir.right <= innerWidth + 1,
              h: Math.round(r.height), rows: getComputedStyle(document.querySelector('.ltc-play-row')).flexWrap }; }""")
        ss = SHOTS / ('live-reverse-%d.png' % w)
        pg.screenshot(path=str(ss))
        ok('F1 %s 라이브 카드 역재생 — 가로 넘침 0 · 방향 토글이 화면 안 · 콘솔 오류 0' % label,
           m['docOv'] <= 1 and m['cardOv'] <= 1 and m['dirIn'] and not errs, {'m': m, 'errs': errs[:3]})
        pg.evaluate("() => document.getElementById('ltcPlay').click()")
        pg.evaluate("() => { window.__views.go('skymap'); }")
        pg.wait_for_timeout(900)
        pg.evaluate("""() => { const d = [...document.querySelectorAll('[data-tm]')].filter(x => x.querySelector('[data-tm-dir]'))[1];
            const b = d.querySelector('[data-tm-dir]');
            if (b.textContent.trim() !== '◀ 뒤로') b.click(); }""")
        pg.wait_for_timeout(250)
        m2 = pg.evaluate("""() => { const d = [...document.querySelectorAll('[data-tm]')].filter(x => x.querySelector('[data-tm-dir]'))[1];
            const r = d.getBoundingClientRect();
            return { docOv: Math.max(0, document.documentElement.scrollWidth - document.documentElement.clientWidth),
              dockOv: Math.max(0, d.scrollWidth - d.clientWidth), inView: r.left >= -1 && r.right <= innerWidth + 1,
              txt: d.querySelector('[data-tm-dir]').textContent.trim() }; }""")
        ss2 = SHOTS / ('skymap-reverse-%d.png' % w)
        pg.screenshot(path=str(ss2))
        ok('F2 %s 전천 지도 도크 역재생 — 넘침 0 · 토글 표시 · 콘솔 오류 0' % label,
           m2['docOv'] <= 1 and m2['dockOv'] <= 1 and m2['inView'] and m2['txt'] == '◀ 뒤로' and not errs,
           {'m': m2, 'errs': errs[:3], 'shot': str(ss2)})
        ctx.close()
    ok('F3 스크린샷 저장 — screenshots/v389/live-reverse-390.png · skymap-reverse-390.png · 1280 두 장',
       all((SHOTS / n).exists() and (SHOTS / n).stat().st_size > 5000 for n in
           ('live-reverse-390.png', 'skymap-reverse-390.png', 'live-reverse-1280.png', 'skymap-reverse-1280.png')),
       sorted(p.name for p in SHOTS.glob('*.png')))


# ===================================================================== G (실서버)
def part_g(base):
    for host, label in ((T.VERCEL, 'Vercel'), (T.PAGES, 'GitHub Pages')):
        for path in ('/desktop.html', '/mobile.html'):
            try:
                body = urllib.request.urlopen(host + path, timeout=30).read().decode('utf-8', 'ignore')
            except Exception as e:
                ok('G %s %s 응답' % (label, path), False, str(e)[:120])
                continue
            ok('G %s %s — v3.92 · 방향 토글 서빙' % (label, path),
               '별너울 v3.92' in body and 'id="ltcDir"' in body and 'data-tm-dir' in body, host + path)


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else None
    srv = base = None
    if only:
        base = only.rstrip('/')
    else:
        srv, base = T.local_server()
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])
        part_a(br, base)
        part_b(br, base)
        part_c(br, base)
        part_d(br, base)
        part_f(br, base)
        br.close()
    part_e(base)
    if only:
        part_g(base)
    if srv:
        srv.shutdown()
    passed = sum(1 for r in T.RES if r['ok'])
    print('\n== v3.89 회귀(현재 v3.90) %s/%s 통과 ==' % (passed, len(T.RES)))
    for r in T.RES:
        if not r['ok']:
            print('FAILED:', r['name'], '::', json.dumps(r['detail'], ensure_ascii=False)[:500])
    return 0 if passed == len(T.RES) else 1


if __name__ == '__main__':
    sys.exit(main())
