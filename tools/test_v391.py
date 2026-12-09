#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🧭 별너울 v3.92 — 스텔라리움식 자이로 추적 · 추적 중 좌우 드래그 방위 맞추기 · 센서 원시값

이번 회차
  ① 추적 중 좌우 드래그 — 한 손가락 가로 이동(dx)만큼 화면 방위가 1:1로 돌아가고(calAz 동시 이동),
     고도·롤은 중력·자이로 그대로. 센서는 꺼지지 않고, 처음 맞추면 안내 토스트 + 방위 고정.
  ② ⚙ 조작의 **🧭 나침반 자동 보정** 스위치(#liveOptCard) — 끄면 초기 1회만 나침반으로 잡고
     그 뒤로는 자이로+중력만. 나침반이 15°·180° 틀려도 화면이 끌려가지 않는지(켜짐일 때는 당겨짐).
  ③ 센서 원시값 진단 줄 — 나침반 방위·정확도(미보정 포함)·αβγ·자이로 연결을 실제 표본대로.
  ④ 버전 — APP_RELEASE 39 / APP_PATCH 1 · 네 판 v3.92 · sw 2026-12-02.4 · README 39.1

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v391.py
  실서버: python3 tools/test_v391.py https://parallax-kr.vercel.app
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
SHOTS = pathlib.Path('/workspace/screenshots/v391')
SHOTS.mkdir(parents=True, exist_ok=True)


def angd(a, b):
    return abs((a - b + 180) % 360 - 180)


def pose(az, alt, acc=6, gamma=0, rate=True):
    """[카메라 방위 az, 고도 alt] 를 만드는 W3C 표본 (+ 진단용 원시값)."""
    p = {'alpha': (360 - az) % 360, 'beta': 90 + alt, 'gamma': gamma,
         'heading': az % 360, 'acc': acc}
    if rate:
        p['rate'] = {'alpha': 0, 'beta': 0, 'gamma': 0}
    return p


# ---------------------------------------------------------------- 페이지 도우미
def boot(pg, p, warm=45):
    """센서를 새로 켜고(초기 정렬 = 지금 자세) 표본을 넣습니다.
       enableSensor 가 권한 약속(Promise)을 거치므로, 표본을 넣기 전에 한 번 기다립니다."""
    return json.loads(pg.evaluate("""async ([p, warm]) => {
        try { LiveSky.disableSensor(true); } catch (e) {}
        LiveSky.enableSensor();
        await new Promise((done) => setTimeout(done, 60));   // 권한 약속·microtask 가 끝날 때까지
        window.__pose = p;
        for (let k = 0; k < warm; k++) LiveSky.feed(window.__pose, 0.016);
        const st = LiveSky.state(), tr = LiveSky.track();
        return JSON.stringify({az: +st.az.toFixed(2), alt: +st.alt.toFixed(2), roll: +st.roll.toFixed(2),
            comp: st.compass == null ? null : +st.compass.toFixed(2), cal: +st.cal.toFixed(2),
            pin: st.manualCal, pull: st.pull, auto: st.autoComp, sensor: st.sensor,
            camAz: tr.camAz == null ? null : +tr.camAz.toFixed(2), gyro: st.gyro});
    }""", [p, warm]))


def feed(pg, n=1, p=None):
    return json.loads(pg.evaluate("""([n, p]) => {
        if (p) window.__pose = p;
        for (let k = 0; k < n; k++) LiveSky.feed(window.__pose, 0.016);
        const st = LiveSky.state(), tr = LiveSky.track();
        return JSON.stringify({az: +st.az.toFixed(2), alt: +st.alt.toFixed(2), roll: +st.roll.toFixed(2),
            comp: st.compass == null ? null : +st.compass.toFixed(2), cal: +st.cal.toFixed(2),
            pin: st.manualCal, pull: st.pull, auto: st.autoComp, sensor: st.sensor,
            camAz: tr.camAz == null ? null : +tr.camAz.toFixed(2), gyro: st.gyro});
    }""", [n, p]))


def stage_box(pg):
    return pg.evaluate("() => { const r = document.querySelector('#liveStage').getBoundingClientRect();"
                       " return {x: r.x, y: r.y, w: r.width, h: r.height}; }")


def drag(pg, dx, dy=0, steps=10, feeding=True, y_ratio=0.5):
    """무대 가운데에서 (dx, dy) 만큼 한 손가락으로 끕니다. 이동 사이에 센서 표본도 넣어
       실기기와 같은 순서(60Hz 표본 + 손가락 이동)를 만듭니다."""
    b = stage_box(pg)
    x0 = b['x'] + b['w'] / 2
    y0 = b['y'] + b['h'] * y_ratio
    pg.mouse.move(x0, y0)
    pg.mouse.down()
    for i in range(1, steps + 1):
        pg.mouse.move(x0 + dx * i / steps, y0 + dy * i / steps, steps=2)
        if feeding:
            feed(pg, 2)
    pg.mouse.up()
    pg.wait_for_timeout(30)
    return b


def toggled(pg):
    return pg.evaluate("() => { const e = document.querySelector('#liveCompAuto');"
                       " return {checked: e.getAttribute('aria-checked'), pressed: e.getAttribute('aria-pressed'),"
                       " state: document.querySelector('#liveCompState').textContent,"
                       " note: document.querySelector('#liveCompNote').textContent,"
                       " ls: localStorage.getItem('bw.compassAuto')}; }")


def raws(pg):
    return pg.evaluate("() => ({line: document.querySelector('#liveRawLine').textContent,"
                       " used: LiveSky.state().raw.used, acc: LiveSky.state().raw.acc})")


def open_card(pg):
    """⚙ 조작 카드를 엽니다(옵션 카드는 그 안에 있습니다)."""
    pg.evaluate("() => { const b = document.querySelector('#liveToolsBtn');"
                " if (b && b.getAttribute('aria-expanded') !== 'true') b.click(); }")
    pg.wait_for_timeout(320)
    return pg.evaluate("() => { const c = document.querySelector('#liveControls');"
                       " if (!c) return null; const r = c.getBoundingClientRect();"
                       " return {vis: r.height > 20, h: Math.round(r.height)}; }")


# ===================================================================== A 카드·스위치·설정
def part_a(br, base):
    ctx, pg, errs = open_page(br, base, 'mobile.html', '#live', viewport=(390, 844))
    opened = open_card(pg)
    ok('A0 ⚙ 조작 카드가 열리고 옵션 카드가 그 안에 보인다', bool(opened and opened['vis']), opened)
    info = pg.evaluate("""() => {
        const card = document.querySelector('#liveControls #liveOptCard');
        const sw = card && card.querySelector('#liveCompAuto');
        const raw = card && card.querySelector('#liveRawRow');
        return {card: !!card, inCard: !!document.querySelector('#liveControls #liveOptCard'),
                sw: sw ? sw.getAttribute('role') : null, label: sw ? sw.textContent.trim() : null,
                raw: !!raw, rawText: raw ? raw.textContent.replace(/\\s+/g, ' ').trim() : null};
    }""")
    ok('A1 ⚙ 조작(#liveControls) 안에 #liveOptCard · role=switch 토글 · 센서 원시값 줄',
       info['card'] and info['inCard'] and info['sw'] == 'switch'
       and '나침반 자동 보정' in (info['label'] or '') and info['raw'], info)

    t = toggled(pg)
    ok('A2 기본은 켜짐 — aria-checked=true · 상태 「켜짐」 · 설정 저장값 1',
       t['checked'] == 'true' and t['pressed'] == 'true' and t['state'] == '켜짐' and t['ls'] in ('1', None),
       t)

    pg.click('#liveCompAuto')
    pg.wait_for_timeout(120)
    t2 = toggled(pg)
    ok('A3 스위치를 누르면 꺼짐 — aria-checked=false · 「꺼짐 · 자이로 우선」 · localStorage 0',
       t2['checked'] == 'false' and t2['pressed'] == 'false'
       and '자이로 우선' in t2['state'] and t2['ls'] == '0', t2)
    ok('A4 끈 상태의 안내 문구가 자이로+중력 우선을 설명',
       '자이로+중력' in t2['note'], t2['note'][:120])

    pg.reload(wait_until='networkidle')
    pg.wait_for_timeout(300)
    open_card(pg)
    t3 = toggled(pg)
    ok('A5 새로 열어도 꺼짐이 유지된다(저장된 설정 복원)', t3['checked'] == 'false' and t3['ls'] == '0', t3)

    pg.click('#liveCompAuto')
    pg.wait_for_timeout(120)
    t4 = toggled(pg)
    ok('A6 다시 누르면 켜짐으로 돌아온다', t4['checked'] == 'true' and t4['ls'] == '1', t4)

    r = raws(pg)
    ok('A7 센서를 켜기 전 원시값 줄은 「센서 꺼짐」으로 표시', '센서 꺼짐' in r['line'], r)
    ok('A8 카드 조작 중 콘솔 오류 0', not errs, errs[:4])
    ctx.close()


# ===================================================================== B 추적 중 좌우 드래그
def part_b(br, base):
    ctx, pg, errs = open_page(br, base, 'mobile.html', '#live', viewport=(390, 844))
    start = boot(pg, pose(80, 17))
    ok('B1 추적 시작 — 방위 80°·고도 17°·자이로 연결',
       angd(start['az'], 80) < 2 and abs(start['alt'] - 17) < 1.5 and start['gyro'], start)

    b = stage_box(pg)
    deg_per_px = pg.evaluate("() => LiveSky.state().fov") / max(220, b['h'])
    want = -100 * deg_per_px                     # 수동 드래그와 같은 부호 — 오른쪽으로 밀면 방위 감소

    drag(pg, 100)
    s = feed(pg, 3)
    ok('B2 오른쪽 100px 드래그 — 화면 방위가 손가락만큼(1:1) 줄어든다',
       abs((s['az'] - 80) - want) < 0.6 and s['sensor'],
       {'dAz': round(s['az'] - 80, 2), 'want': round(want, 2), 'sensor': s['sensor']})
    ok('B3 방위 오프셋(calAz)이 화면 방위 변화와 같은 만큼 옮겨진다',
       angd(s['cal'], want) < 0.8, {'cal': s['cal'], 'want': round(want % 360, 2)})
    ok('B4 드래그 뒤에도 센서 추적이 살아 있고, 방위는 자이로가 지킨다(manualCal)',
       s['sensor'] and s['pin'] and not s['pull'], s)
    st = pg.evaluate("() => ({state: document.querySelector('#liveCompState').textContent,"
                     " toast: document.querySelector('#toast').textContent,"
                     " note: document.querySelector('#liveCompNote').textContent})")
    ok('B5 상태가 「방위 고정됨 · 자이로 유지」로 바뀐다', '방위 고정됨' in st['state'], st['state'])
    ok('B6 손을 뗄 때 안내 토스트 「방위를 맞췄어요 · 자이로가 이 방향을 유지합니다」',
       '방위를 맞췄어요' in st['toast'] and '자이로가 이 방향을 유지합니다' in st['toast'], st['toast'])

    alt0, roll0 = s['alt'], s['roll']
    drag(pg, 0, 60)
    v = feed(pg, 3)
    ok('B7 세로로만 끌면 아무 일도 없다 — 방위·고도 그대로(고도는 중력·자이로가 주인)',
       angd(v['az'], s['az']) < 0.3 and abs(v['alt'] - alt0) < 0.3, {'az': v['az'], 'alt': v['alt']})

    drag(pg, -100)
    w = feed(pg, 3)
    ok('B8 왼쪽으로 되밀면 방위가 반대 방향으로 같은 만큼 돌아온다',
       abs(w['az'] - 80) < 0.8, {'az': w['az'], 'cal': w['cal']})

    # 기기를 옆으로 기울인 자세(β 60 → 고도 −30)에서도 방위만 움직인다
    boot(pg, pose(120, -30))
    a0 = feed(pg, 2)
    drag(pg, 80)
    a1 = feed(pg, 3)
    ok('B9 고도 −30° 자세에서도 가로 드래그는 방위만 — 고도·롤 그대로',
       angd(a1['az'], a0['az'] + (-80 * deg_per_px)) < 0.8 and abs(a1['alt'] - a0['alt']) < 0.5,
       {'az0': a0['az'], 'az1': a1['az'], 'alt0': a0['alt'], 'alt1': a1['alt']})

    # 천정 근처(고도 80°)에서도 폭주하지 않는다
    boot(pg, pose(200, 80))
    c0 = feed(pg, 2)
    drag(pg, 60)
    c1 = feed(pg, 3)
    ok('B10 고도 80°(천정 근처)에서도 가로 드래그가 폭주하지 않는다',
       c1['sensor'] and abs(c1['alt'] - c0['alt']) < 1.5
       and angd(c1['az'], c0['az'] + (-60 * deg_per_px)) < 12,
       {'az0': c0['az'], 'az1': c1['az'], 'dAz': round(c1['az'] - c0['az'], 2)})
    ok('B11 드래그 보정 중 콘솔 오류 0', not errs, errs[:4])
    ctx.close()


# ===================================================================== C 나침반 고정(자이로 우선)
def part_c(br, base):
    ctx, pg, errs = open_page(br, base, 'mobile.html', '#live', viewport=(390, 844))

    def tap(sel):
        pg.evaluate("(s) => { const b = document.querySelector(s); if (b) b.click(); }", sel)
        pg.wait_for_timeout(140)

    # C1 기준 — 자동 보정이 켜져 있으면 나침반이 천천히 당긴다
    boot(pg, pose(80, 17))
    base_az = feed(pg, 2)['az']
    moved = feed(pg, 150, pose(95, 17))
    ok('C1 자동 보정 켜짐(고정 없음) — 나침반이 15° 움직이면 화면도 따라간다',
       (moved['az'] - base_az) > 3, {'before': base_az, 'after': moved['az'], 'pull': moved['pull']})

    # C2 드래그로 방위를 잡은 뒤 — 나침반이 15° 틀려도 화면이 끌려가지 않는다
    boot(pg, pose(80, 17))
    drag(pg, 40)
    p0 = feed(pg, 3)
    after = feed(pg, 120, pose(95, 17))
    ok('C2 방위를 직접 잡은 뒤 나침반 15° 흔들림 — 화면·방위 고정 그대로(끌려감 0)',
       angd(after['az'], p0['az']) < 1.0 and angd(after['cal'], p0['cal']) < 1.0,
       {'az': p0['az'], 'az2': after['az'], 'cal': p0['cal'], 'cal2': after['cal']})

    # C3 나침반이 180° 튀어도 마찬가지
    after2 = feed(pg, 120, pose(260, 17))
    ok('C3 방위를 직접 잡은 뒤 나침반 180° 튐 — 화면이 돌지 않는다',
       angd(after2['az'], p0['az']) < 1.0, {'az': after2['az'], 'want': p0['az']})

    # C4 스위치를 끄고 새 세션 — 초기 1회만 나침반, 그 뒤로는 자이로
    #    (앞의 드래그로 '방위 고정' 상태라, 스위치는 그 상태에서 누르면 자동 보정을 다시 켜는 쪽입니다.
    #     여기서는 설정 자체를 끈 상태를 만들어 C4~C5 를 봅니다.)
    off = pg.evaluate("() => LiveSky.autoCompass(false)")
    boot(pg, pose(70, 17))
    q0 = feed(pg, 3)
    q1 = feed(pg, 120, pose(85, 17))
    ok('C4 자동 보정을 끄고 새로 켜면 — 처음 방위(70°)는 나침반에서 잡고, 이후 15° 흔들림에 안 끌린다',
       angd(q0['az'], 70) < 2 and angd(q1['az'], q0['az']) < 1.0 and not q1['pull'] and off is False,
       {'start': q0['az'], 'after': q1['az'], 'pull': q1['pull']})

    # C5 180° 튐도 그대로
    q2 = feed(pg, 120, pose(250, 17))
    ok('C5 자동 보정 꺼짐 — 나침반 180° 튐에도 화면 방위 그대로', angd(q2['az'], q0['az']) < 1.0,
       {'az': q2['az'], 'want': q0['az']})

    # C6 스위치를 다시 켜면 나침반을 따라간다(고정 해제)
    tap('#liveCompAuto')
    q3 = feed(pg, 900, pose(100, 17))
    ok('C6 스위치를 다시 켜면 나침반 자동 보정이 돌아와 방위가 (나침반+보정) 쪽으로 간다',
       q3['pull'] and angd(q3['az'], q3['comp'] + q3['cal']) < 10 and abs(q3['az'] - q0['az']) > 8,
       {'az': q3['az'], 'comp': q3['comp'], 'cal': q3['cal'], 'from': q0['az']})

    # C7 🎯 방향 맞추기 — 지금 보는 방위로 calAz 를 다시 잡고 고정을 푼다
    boot(pg, pose(80, 17))
    drag(pg, 50)
    r0 = feed(pg, 3)
    pg.evaluate("() => document.querySelector('#liveCalBtn').click()")
    pg.wait_for_timeout(120)
    r1 = feed(pg, 3)
    ok('C7 🎯 방향 맞추기 — 고정이 풀리고(manualCal false) calAz = 지금 방위 − 나침반',
       (not r1['pin']) and angd(r1['cal'], r1['az'] - r1['comp']) < 0.6,
       {'pin': r1['pin'], 'cal': r1['cal'], 'az': r1['az'], 'comp': r1['comp'], 'before': r0['cal']})

    # C8 자동 보정을 꺼 둔 상태의 🎯 — calAz 만 다시 잡고 설정은 그대로
    tap('#liveCompAuto')
    boot(pg, pose(110, 25))
    s0 = feed(pg, 2)
    pg.evaluate("() => document.querySelector('#liveCalBtn').click()")
    pg.wait_for_timeout(120)
    s1 = feed(pg, 2)
    ok('C8 자동 보정이 꺼져 있으면 🎯 뒤에도 꺼진 채(자이로 우선) 유지',
       s1['auto'] is False and s1['pull'] is False and angd(s1['az'], s0['az']) < 1.0,
       {'auto': s1['auto'], 'pull': s1['pull'], 'az': s1['az']})
    ok('C9 나침반 고정 중 콘솔 오류 0', not errs, errs[:4])
    ctx.close()


# ===================================================================== D 센서 원시값
def part_d(br, base):
    ctx, pg, errs = open_page(br, base, 'mobile.html', '#live', viewport=(390, 844))
    boot(pg, pose(48, 17))
    p = pose(48, 17)
    p['alpha'] = 120; p['beta'] = 125; p['gamma'] = -3
    feed(pg, 4, p)
    r = raws(pg)
    ok('D1 원시값 줄 — 나침반(자북)·정확도·진북 변환·α 120°·β 125°·γ -3°·자이로 연결',
       '나침반' in r['line'] and '→ 진북 48°' in r['line'] and 'α 120°' in r['line']
       and 'β 125°' in r['line'] and 'γ -3°' in r['line'] and '자이로 연결' in r['line']
       and '정확도' in r['line'],
       r['line'])

    feed(pg, 4, dict(p, acc=15))
    line15 = raws(pg)['line']
    ok('D3 accuracy 15 표본 — 줄에 「정확도 15°」', '정확도 15°' in line15, line15)

    feed(pg, 4, dict(p, acc=-1, heading=200))
    bad = raws(pg)
    ok('D4 accuracy −1(미보정) — 줄이 「미보정 … 안 씀」으로 알리고 화면은 그 값을 쓰지 않는다',
       '미보정' in bad['line'] and '안 씀' in bad['line'] and bad['used'] is False, bad)

    feed(pg, 4, dict(p, beta=-40, gamma=12, alpha=350))
    neg = raws(pg)['line']
    ok('D5 β 가 음수로 와도 부호를 그대로 — 「β -40°」·「γ 12°」',
       'β -40°' in neg and 'γ 12°' in neg and 'α 350°' in neg, neg)

    pg.evaluate("() => LiveSky.disableSensor(true)")
    pg.wait_for_timeout(80)
    off = raws(pg)
    ok('D6 센서를 끄면 원시값 줄도 「센서 꺼짐」', '센서 꺼짐' in off['line'], off['line'])
    ok('D7 원시값 표시 중 콘솔 오류 0', not errs, errs[:4])
    ctx.close()


# ===================================================================== E 코드·버전
def part_e():
    app = (ROOT / 'app.js').read_text(encoding='utf-8')
    sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
    rd = (ROOT / 'README.md').read_text(encoding='utf-8')
    html = (ROOT / 'index.html').read_text(encoding='utf-8')

    ok('E1 app.js — 나침반 당김 조건 compassPullOn(autoComp && !manualCal)',
       'function compassPullOn()' in app and 'return !!track.autoComp && !track.manualCal;' in app
       and 'if (compassPullOn() && track.comp != null' in app, '')
    ok('E2 app.js — 추적 중 가로 드래그가 trackCalDrag 로 calAz·자세를 함께 돌린다',
       'function trackCalDrag(' in app and 'track.calAz = A.mod(track.calAz + dAz, 360);' in app
       and 'if (drag.cal)' in app, '')
    ok('E3 app.js — 자동 보정 설정 저장·스위치·상태 문구',
       "COMP_AUTO_KEY = 'bw.compassAuto'" in app and 'function setCompassAuto(' in app
       and 'function paintCompassAuto(' in app and 'function paintSensorRaw(' in app, '')
    pm = re.search(r"const APP_PATCH = '(\d*)'", app)
    ok('E4 APP_RELEASE 39 · APP_PATCH 8 (v3.98)', "const APP_RELEASE = '39'" in app
       and bool(pm) and pm.group(1) == '8', {'patch': pm.group(1) if pm else None})
    ok('E5 화면 표기 — 「별너울 v3.98」', '별너울 v3.98' in html and '별너울 v3.97' not in html, '')
    ok('E6 sw.js 캐시 2026-12-03.2', "var VERSION = '2026-12-03.2'" in sw, '')
    ok('E7 README 39.1 절', '## 2026-12-02 업데이트 (39.1)' in rd, '')
    for name, label in (('mobile.html', '모바일판'), ('desktop.html', '데스크톱판'),
                        ('별너울지도.html', '단일 파일판')):
        doc = (ROOT / name).read_text(encoding='utf-8')
        ok('E8 %s — v3.97 · liveOptCard' % label,
           '별너울 v3.98' in doc and 'liveOptCard' in doc, '')


# ===================================================================== F 화면·스크린샷
def part_f(br, base):
    for w, h, tag in ((320, 720, '320'), (390, 844, '390'), (1280, 800, '1280')):
        mobile = w < 800
        ctx, pg, errs = open_page(br, base, 'mobile.html' if mobile else 'desktop.html', '#live',
                                    viewport=(w, h), mobile=mobile)
        boot(pg, pose(80, 17), warm=30)
        pg.evaluate("() => { const b = document.querySelector('#liveToolsBtn'); if (b) b.click(); }")
        pg.wait_for_timeout(500)
        ov = pg.evaluate("() => { const d = document.documentElement;"
                         " return {sw: d.scrollWidth, cw: d.clientWidth}; }")
        ok('F1 %s — 가로 넘침 0 (liveOptCard 포함)' % tag, ov['sw'] <= ov['cw'] + 1, ov)
        card = pg.evaluate("""() => { const c = document.querySelector('#liveOptCard');
            if (!c) return null; const r = c.getBoundingClientRect();
            return {w: Math.round(r.width), h: Math.round(r.height), vis: r.height > 40,
                    inside: !!document.querySelector('#liveControls #liveOptCard')}; }""")
        ok('F2 %s — 옵션 카드가 보이고 폭이 화면 안' % tag,
           card and card['vis'] and card['inside'] and card['w'] <= w, card)
        pg.screenshot(path=str(SHOTS / ('live-optcard-%s.png' % tag)))
        # 실기기 순서 — 시트를 열어 둔 채로는 하늘을 끌 수 없으므로, 시트를 닫고 드래그한 뒤 다시 연다.
        pg.evaluate("() => { const b = document.querySelector('#liveToolsBtn'); if (b) b.click(); }")
        pg.wait_for_timeout(280)
        drag(pg, 60 if mobile else 80)
        feed(pg, 3)
        pg.evaluate("() => { const b = document.querySelector('#liveToolsBtn'); if (b) b.click(); }")
        pg.wait_for_timeout(320)
        st = pg.evaluate("() => ({state: document.querySelector('#liveCompState').textContent,"
                         " toast: document.querySelector('#toast').textContent, sensor: LiveSky.state().sensor,"
                         " pin: LiveSky.state().manualCal})")
        ok('F4 %s — 시트를 닫고 드래그하면 방위가 고정되고, 다시 열면 상태가 보인다' % tag,
           st['pin'] and st['sensor'] and '방위 고정됨' in st['state'], st)
        pg.screenshot(path=str(SHOTS / ('live-optcard-pinned-%s.png' % tag)))
        ok('F3 %s — 조작 중 콘솔 오류 0' % tag, not errs, errs[:4])
        ctx.close()


# ===================================================================== G 실서버
def part_g(base):
    for host, label in ((T.VERCEL, 'Vercel'), (T.PAGES, 'GitHub Pages')):
        for path in ('/mobile.html', '/desktop.html'):
            try:
                body = urllib.request.urlopen(host + path, timeout=30).read().decode('utf-8', 'ignore')
            except Exception as e:
                ok('G %s %s 응답' % (label, path), False, str(e)[:120])
                continue
            ok('G %s %s — v3.97 · liveOptCard 서빙' % (label, path),
               '별너울 v3.98' in body and 'liveOptCard' in body, host + path)
        try:
            js = urllib.request.urlopen(host + '/app.js', timeout=30).read().decode('utf-8', 'ignore')
            ok('G %s app.js — 39/1 · compassPullOn·trackCalDrag' % label,
               "const APP_RELEASE = '39'" in js and "const APP_PATCH = '7'" in js
               and 'function compassPullOn()' in js and 'function trackCalDrag(' in js, host)
        except Exception as e:
            ok('G %s app.js 응답' % label, False, str(e)[:120])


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
    part_e()
    if only:
        part_g(base)
    if srv:
        srv.shutdown()
    passed = sum(1 for r in T.RES if r['ok'])
    print('\n== v3.92 %s/%s 통과 ==' % (passed, len(T.RES)))
    for r in T.RES:
        if not r['ok']:
            print('FAILED:', r['name'], '::', json.dumps(r['detail'], ensure_ascii=False)[:500])
    return 0 if passed == len(T.RES) else 1


if __name__ == '__main__':
    sys.exit(main())
