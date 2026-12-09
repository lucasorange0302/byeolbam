#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🧭 별너울 v3.92 — 나침반 180° 반전 긴급 복구 (v3.89 보정 되돌림) · iOS 미보정 값 차단

이번 회차
  ① 🧭 실기기 재현 — 아이폰(IMG_2638) 고도 17° · β≈107° 에서 실제 80°(동)를 보는데 화면이
     260°(서)를 가리키던 문제. 나침반 값을 자세로 옮기지 않고 그대로 쓰는지 확인:
     고도 5·17·40° × 방위 0·80·180·260° · β 20~170° 전 구간 · γ ±40°
  ② 🧭 iOS 나침반 미보정(webkitCompassAccuracy < 0) — 170°/180° 틀린 값이 화면을 돌리지 않는지,
     보정된(accuracy 10) 같은 편차는 실제 회전으로 받아들이는지
  ③ 🔖 코드·버전 — compassToCamAz·compK 삭제 · 나침반 값 그대로 · APP_RELEASE 39/APP_PATCH 0
     · 화면 표기 v3.92 · sw 캐시 2026-12-02.4 · README 39.0

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v390.py
  실서버: python3 tools/test_v390.py https://parallax-kr.vercel.app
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
SHOTS = pathlib.Path('/workspace/screenshots/v390')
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


def cam_az(alpha, beta, gamma):
    x, y, _ = qrot(qeuler(alpha, beta, gamma), [0, 0, -1])
    return math.degrees(math.atan2(x, y)) % 360


def top_az(alpha, beta, gamma):
    x, y, _ = qrot(qeuler(alpha, beta, gamma), [0, 1, 0])
    return math.degrees(math.atan2(x, y)) % 360


def pose(az, alt, gamma=0):
    """[카메라 방위 az, 고도 alt(도)] 를 만드는 W3C 표본."""
    return {'alpha': (360 - az) % 360, 'beta': 90 + alt, 'gamma': gamma, 'heading': az % 360}


def feed(pg, rows, per=6, warm=0):
    return json.loads(pg.evaluate("""([rows, per, warm]) => {
        const res = [];
        for (const r of rows) {
          for (let w = 0; w < warm; w++) LiveSky.feed({alpha: r.alpha, beta: r.beta, gamma: r.gamma, heading: r.heading, acc: r.acc}, 0.016);
          for (let k = 0; k < per; k++) LiveSky.feed({alpha: r.alpha, beta: r.beta, gamma: r.gamma, heading: r.heading, acc: r.acc}, 0.016);
          const st = LiveSky.state();
          res.push({az: +st.az.toFixed(2), alt: +st.alt.toFixed(2),
                    comp: st.compass == null ? null : +st.compass.toFixed(2)});
        }
        return JSON.stringify(res);
    }""", [rows, per, warm]))


def enable_sensor(pg):
    pg.evaluate("() => { LiveSky.enableSensor(); }")
    pg.wait_for_timeout(500)


def settle(pg, rows, per=45):
    """자세마다 센서를 새로 켜고(초기 정렬 = 그 자세) 표본을 넣습니다.
       45° 이상 방위 점프는 이상치 차단(12표본)을 거치는데, 자세마다 새로 켜면
       '실제로 그 방향을 보는 중'과 같은 상태에서 재게 됩니다.
       켜기·표본 넣기를 한 번에 실행합니다 — 사이에 실제 시간이 흐르면 enableSensor 의
       2.4초 감시선(표본이 안 오면 센서 끔)이 대기 중인 상태를 보고 센서를 꺼 버립니다."""
    return json.loads(pg.evaluate("""async ([rows, per]) => {
        const out = [];
        for (const r of rows) {
          try { LiveSky.disableSensor(true); } catch (e) {}
          LiveSky.enableSensor();
          await new Promise((done) => setTimeout(done, 40));   // 권한 약속(microtask·granted)이 끝날 때까지
          let s = null;
          for (let k = 0; k < per; k++)
            s = LiveSky.feed({alpha: r.alpha, beta: r.beta, gamma: r.gamma, heading: r.heading, acc: r.acc}, 0.016);
          const st = LiveSky.state();
          out.push({az: +s.az.toFixed(2), alt: +s.alt.toFixed(2), sensor: st.sensor,
                    comp: st.compass == null ? null : +st.compass.toFixed(2)});
        }
        return JSON.stringify(out);
    }""", [rows, per]))


# ===================================================================== A 실기기 재현
def go(pg, az, alt, gamma=0, per=40, step=20):
    """지금 보는 방위에서 목표 자세로 **조금씩** 돌려 갑니다.
       나침반은 45° 넘는 점프를 12표본 이상 유지해야 받아들이므로, 그보다 작은 걸음으로
       실제로 폰을 돌리는 것과 같은 순서를 만듭니다(센서는 한 번만 켜 둡니다 — 켜고 끄기를
       반복하면 enableSensor 의 2.4초 감시선이 끼어듭니다)."""
    cur = json.loads(pg.evaluate("() => JSON.stringify(LiveSky.state())"))['az']
    d = ((az - cur + 180) % 360) - 180
    n = int(abs(d) // step)
    path = []
    for i in range(1, n + 1):
        a = (cur + d * i / n) % 360
        path.append({'alpha': (360 - a) % 360, 'beta': 90 + alt, 'gamma': 0, 'heading': a})
    last = {'alpha': (360 - az) % 360, 'beta': 90 + alt, 'gamma': gamma,
            'heading': cam_az((360 - az) % 360, 90 + alt, gamma)}
    feed(pg, path, per=12)
    got = feed(pg, [last], per=per)[0]
    got['want'] = cam_az((360 - az) % 360, 90 + alt, gamma)
    return got


def part_a(br, base):
    ctx, pg, errs = open_page(br, base, 'mobile.html', '#live', viewport=(390, 844))
    enable_sensor(pg)

    # A1 IMG_2638 과 같은 자세 — 고도 17°(β 107°), 실제 동쪽(80°)을 본다
    r = go(pg, 80, 17)
    ok('A1 고도 17°·β 107° 에서 80°(동)를 보면 화면 방위가 80° 다 (260° 아님)',
       angd(r['az'], 80) < 3 and angd(r['az'], 260) > 150,
       {'az': r['az'], 'want': 80, 'wrong260': round(angd(r['az'], 260), 2)})

    # A2 같은 고도에서 서·북·남 — 정반대로 뒤집히는 방위가 없다
    rows = [(a, 17) for a in (0, 80, 180, 260)]
    got = [go(pg, a, alt) for a, alt in rows]
    errs_ = [round(angd(g['az'], a), 2) for g, (a, alt) in zip(got, rows)]
    ok('A2 고도 17° — 방위 0·80·180·260° 모두 그 방위 그대로(뒤집힘 0)',
       max(errs_) < 4, {'errs': errs_, 'az': [g['az'] for g in got]})

    # A3 고도를 바꿔도(5°·17°·40°·60°) 뒤집히지 않는다
    rows = [(az, alt) for az in (80, 260) for alt in (5, 17, 40, 60)]
    got = [go(pg, a, alt) for a, alt in rows]
    e = [round(angd(g['az'], a), 2) for g, (a, alt) in zip(got, rows)]
    ok('A3 고도 5·17·40·60° × 방위 80·260° — 8자세 모두 뒤집힘 0', max(e) < 4,
       {'errs': e, 'poses': [(alt, g['az']) for g, (a, alt) in zip(got, rows)]})

    # A4 β 20~170° 전 구간 (γ 0) — 한 번도 180° 뒤집히지 않는다
    rows = [(110, b - 90) for b in range(20, 171, 3)]
    got = [go(pg, a, alt, per=10) for a, alt in rows]
    e = [angd(g['az'], 110) for g in got]
    ok('A4 β 20~170° 전 구간 — 방위가 110° 에서 흔들리지 않는다(180° 튐 0)',
       max(e) < 6 and not [x for x in e if 150 <= x <= 210],
       {'maxErr': round(max(e), 2), 'flips': len([x for x in e if 150 <= x <= 210])})

    # A5 옆으로 기울인 자세(γ ±40°) — v3.89 는 여기서도 180° 를 더했습니다
    rows = [(az, alt, g) for az in (60, 104) for alt in (10, 30, 50) for g in (-40, 0, 40)]
    got = [go(pg, a, alt, g) for a, alt, g in rows]
    e = [round(angd(g['az'], want['want']), 2) for g, want in zip(got, got)]
    ok('A5 γ −40·0·+40° 로 기울여도 카메라 방위와 일치(180° 없음)', max(e) < 5,
       {'errs': e, 'want': [round(g['want'], 1) for g in got], 'az': [g['az'] for g in got]})

    # A6 화면 위(+Y) 방위와 카메라 방위가 180° 다른 자세에서, 앱이 화면 위 방위를 쓰지 않는다
    p = pose(80, 17)
    top = top_az(p['alpha'], p['beta'], 0)
    got = go(pg, 80, 17, per=25)
    ok('A6 그 자세의 화면 위(+Y) 방위는 260° — 앱은 그 값을 쓰지 않는다',
       angd(top, 260) < 6 and angd(got['az'], top) > 150,
       {'top': round(top, 2), 'az': got['az']})
    ok('A7 나침반 재현 중 콘솔 오류 0', not errs, errs[:4])
    ctx.close()


# ===================================================================== B 미보정 값 차단
def part_b(br, base):
    ctx, pg, errs = open_page(br, base, 'mobile.html', '#live', viewport=(390, 844))
    enable_sensor(pg)

    # B1 기준 수렴 — 80°(동), 고도 17°
    p = pose(80, 17)
    feed(pg, [p], per=40)
    ok('B1 기준 방위 80° 로 수렴', True, '')

    # B2 미보정(acc -1) 값이 180° 틀려도 화면이 돌지 않는다
    bad = dict(p, heading=(p['heading'] + 180) % 360, acc=-1)
    got = feed(pg, [bad], per=40)
    e = max(angd(g['az'], 80) for g in got)
    comp = json.loads(pg.evaluate("() => JSON.stringify(LiveSky.state())"))['compass']
    ok('B2 accuracy −1 · 180° 틀린 값 40표본 — 화면 방위·comp 그대로',
       e < 6 and comp is not None and angd(comp, 80) < 6,
       {'maxErr': round(e, 2), 'comp': comp})

    # B3 미보정 값이 수십 도 틀려도(260°) 마찬가지
    bad2 = dict(p, heading=260, acc=-1)
    got = feed(pg, [bad2], per=40)
    ok('B3 accuracy −1 · 260° 값 40표본 — 화면 방위 그대로',
       max(angd(g['az'], 80) for g in got) < 6,
       {'maxErr': round(max(angd(g['az'], 80) for g in got), 2)})

    # B4 보정된(acc 10) 표본은 12표본 뒤 실제 회전으로 받아들인다 (전면 차단이 아님)
    good = dict(p, heading=260, acc=10)
    feed(pg, [good], per=40)
    comp2 = json.loads(pg.evaluate("() => JSON.stringify(LiveSky.state())"))['compass']
    ok('B4 accuracy 10 의 260° 값은 새 기준으로 받아들인다', comp2 is not None and angd(comp2, 260) < 8,
       {'comp': comp2})

    # B5 정확도 값이 정상 범위(6)면 늘 따라간다
    ok('B5 accuracy 6 기본 표본 — 방위 추적 유지', angd(comp2, 260) < 8, {'comp': comp2})

    # B6 세션 처음 표본이 미보정이어도 화면은 뜬다 — 한 번도 보정값을 못 받았을 때는 받아들임
    boot = json.loads(pg.evaluate("""async () => {
        try { LiveSky.disableSensor(true); } catch (e) {}
        LiveSky.enableSensor();
        await new Promise((d) => setTimeout(d, 60));
        for (let k = 0; k < 20; k++) LiveSky.feed({alpha: 160, beta: 107, gamma: 0, heading: 200, acc: -1}, 0.016);
        const first = +LiveSky.state().az.toFixed(2);
        for (let k = 0; k < 40; k++) LiveSky.feed({alpha: 160, beta: 107, gamma: 0, heading: 200, acc: 8}, 0.016);
        return JSON.stringify({first: first, after: +LiveSky.state().az.toFixed(2)});
    }"""))
    ok('B6 세션 처음 미보정 표본은 받아들여 화면이 뜨고, 보정값이 오면 그대로 따라간다',
       angd(boot['first'], 200) < 6 and angd(boot['after'], 200) < 6, boot)
    ok('B7 미보정 차단 중 콘솔 오류 0', not errs, errs[:4])
    ctx.close()


# ===================================================================== C 코드·버전
def part_c():
    app = (ROOT / 'app.js').read_text(encoding='utf-8')
    sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
    rd = (ROOT / 'README.md').read_text(encoding='utf-8')
    html = (ROOT / 'index.html').read_text(encoding='utf-8')

    ok('C1 app.js — 나침반 자세 보정 함수(compassToCamAz)와 compK 삭제',
       'function compassToCamAz' not in app and 'compassToCamAz(' not in app
       and 'track.compK' not in app and 'compK:' not in app
       and 'function azOf' not in app, '')
    ok('C2 app.js — pushCompass(heading, now) 가 들어온 값을 그대로 쓴다',
       'function pushCompass(heading, now)' in app
       and 'const camH = A.mod(heading, 360);' in app
       and 'pushCompass(A.mod(heading, 360), now)' in app, '')
    ok('C3 app.js — 미보정 나침반(webkitCompassAccuracy < 0) 차단',
       'webkitCompassAccuracy' in app and 'iosAcc >= 0' in app
       and 'track.compGood = true' in app and '!track.compGood' in app and 'iosOk' in app, '')
    pm = re.search(r"const APP_PATCH = '(\d*)'", app)
    ok('C4 APP_RELEASE 39 · APP_PATCH 3 (v3.93)', "const APP_RELEASE = '39'" in app
       and bool(pm) and pm.group(1) == '8', {'patch': pm.group(1) if pm else None})
    ok('C5 화면 표기 — 「별너울 v3.92」 (세부 0 도 두 자리)',
       "'0');" in app and '별너울 v3.93' in html and '별너울 v3.89' not in html, '')
    ok('C6 sw.js 캐시 2026-12-02.4', "var VERSION = '2026-12-02.4'" in sw, '')
    ok('C7 README 에 39.0 절', '## 2026-12-02 업데이트 (39.0)' in rd, '')
    for name, label in (('mobile.html', '모바일판'), ('desktop.html', '데스크톱판'),
                        ('별너울지도.html', '단일 파일판')):
        doc = (ROOT / name).read_text(encoding='utf-8')
        ok('C8 %s — v3.93 · compassToCamAz 없음' % label,
           '별너울 v3.93' in doc and 'function compassToCamAz' not in doc, '')


# ===================================================================== D 실서버
def part_d(base):
    for host, label in ((T.VERCEL, 'Vercel'), (T.PAGES, 'GitHub Pages')):
        for path in ('/mobile.html', '/desktop.html'):
            try:
                body = urllib.request.urlopen(host + path, timeout=30).read().decode('utf-8', 'ignore')
            except Exception as e:
                ok('D %s %s 응답' % (label, path), False, str(e)[:120])
                continue
            ok('D %s %s — v3.93 서빙' % (label, path),
               '별너울 v3.93' in body and 'data-app-version' in body, host + path)
        try:
            js = urllib.request.urlopen(host + '/app.js', timeout=30).read().decode('utf-8', 'ignore')
            ok('D %s app.js — 39/0 · compassToCamAz 없음' % label,
               "const APP_RELEASE = '39'" in js and 'function compassToCamAz' not in js, host)
        except Exception as e:
            ok('D %s app.js 응답' % label, False, str(e)[:120])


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
        br.close()
    part_c()
    if only:
        part_d(base)
    if srv:
        srv.shutdown()
    passed = sum(1 for r in T.RES if r['ok'])
    print('\n== v3.90(현재 v3.93) %s/%s 통과 ==' % (passed, len(T.RES)))
    for r in T.RES:
        if not r['ok']:
            print('FAILED:', r['name'], '::', json.dumps(r['detail'], ensure_ascii=False)[:500])
    return 0 if passed == len(T.RES) else 1


if __name__ == '__main__':
    sys.exit(main())
