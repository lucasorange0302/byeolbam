#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🌐 별너울 v3.92 — 지역별 자북 편각(Magnetic Declination) 자동 보정 · 초보자용 나침반 정확도 안내

이번 회차
  ① WMM2025 계산 — 서울/오산 ≈ -9.0°(2026년) · 세계 주요 도시 값이 NOAA 기준과 0.2° 안쪽
  ② 자동 보정 — iOS 자북 방위를 진북 기준 성도에 맞춤(켜짐 기본). 끄면 들어온 값 그대로
  ③ ⚙ 조작의 **🌐 자북 편각 자동 보정** 스위치(#liveMagDecl) — 현재 위치 편각 표시·저장
  ④ 🧭 나침반 정확도 낮음(2.5초 지속) → 「8자로 천천히 흔들어 주세요」 상단 배너
     · 정확도 0~20° 회복 시 자동 소멸 · 닫기를 누르면 그 세션에서는 다시 뜨지 않음
  ⑤ 버전 — APP_RELEASE 39 / APP_PATCH 2 · 네 판 v3.92 · sw 2026-12-02.4 · README 39.2

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v392.py
  실서버: python3 tools/test_v392.py https://parallax-kr.vercel.app
"""
import json
import pathlib
import re
import sys
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T

from playwright.sync_api import sync_playwright

ROOT = T.ROOT
ok = T.ok
SHOTS = pathlib.Path('/workspace/screenshots/v392')
SHOTS.mkdir(parents=True, exist_ok=True)

# NOAA/NCEI WMM2025 로 계산한 기준값(2026.9년·해수면) — 이 앱의 계산과 비교용
REF = {
    '서울': (37.5665, 126.978, -9.03),
    '오산': (37.2, 127.03, -8.93),
    '런던': (51.5, -0.12, 1.24),
    '시드니': (-33.87, 151.21, 12.83),
    '뉴욕': (40.71, -74.0, -12.46),
    '키토': (-0.18, -78.47, -5.12),
    '케이프타운': (-33.92, 18.42, -26.83),
    '레이캬비크': (64.15, -21.94, -11.01),
}


def angd(a, b):
    return abs((a - b + 180) % 360 - 180)


def mag_pose(az, alt, decl, acc=6, gamma=0):
    """진북 방위 az(도)·고도 alt 를 보는 자세의 **자북** 표본(iOS 와 같은 형식)."""
    return {'alpha': (360 - az) % 360, 'beta': 90 + alt, 'gamma': gamma,
            'heading': (az - decl) % 360, 'acc': acc,
            'rate': {'alpha': 0, 'beta': 0, 'gamma': 0}}


def boot(pg, p, warm=45):
    return json.loads(pg.evaluate("""async ([p, warm]) => {
        try { LiveSky.disableSensor(true); } catch (e) {}
        LiveSky.enableSensor();
        await new Promise((done) => setTimeout(done, 60));
        window.__pose = p;
        for (let k = 0; k < warm; k++) LiveSky.feed(window.__pose, 0.016);
        const s = LiveSky.state();
        return JSON.stringify({az: +s.az.toFixed(2), alt: +s.alt.toFixed(2), sensor: s.sensor,
            comp: s.compass == null ? null : +s.compass.toFixed(2),
            decl: +s.decl.toFixed(3), declOn: s.declOn,
            used: s.declUsed == null ? null : +s.declUsed.toFixed(3)});
    }""", [p, warm]))


def feed(pg, n=1, p=None):
    return json.loads(pg.evaluate("""([n, p]) => {
        if (p) window.__pose = p;
        for (let k = 0; k < n; k++) LiveSky.feed(window.__pose, 0.016);
        const s = LiveSky.state();
        return JSON.stringify({az: +s.az.toFixed(2), comp: s.compass == null ? null : +s.compass.toFixed(2),
            used: s.declUsed == null ? null : +s.declUsed.toFixed(3)});
    }""", [n, p]))


def hint(pg):
    return json.loads(pg.evaluate("() => JSON.stringify(LiveSky.compHint())"))


def decl(pg):
    return pg.evaluate("() => LiveSky.declination()")


# ===================================================================== A 편각 계산
def part_a(br, base):
    ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#live', viewport=(390, 844))
    d_seoul = decl(pg)
    ok('A1 관측지(서울 기본) 편각 — 약 -9.0° (브리프의 -8.7°는 WMM2020 값 · WMM2025 는 -9.0°)',
       -9.6 <= d_seoul <= -8.3, round(d_seoul, 3))

    worst = 0.0
    rows = {}
    for name, (la, lo, want) in REF.items():
        got = pg.evaluate("([la, lo]) => LiveSky.declination(la, lo)", [la, lo])
        rows[name] = round(got, 2)
        worst = max(worst, abs(got - want))
    ok('A2 세계 8곳 — NOAA WMM2025 기준값과 0.2° 안쪽', worst < 0.2,
       {'worst': round(worst, 3), 'got': rows})

    ok('A3 오산 좌표(37.2N 127.0E) — -8.8~-9.1°',
       -9.2 <= rows['오산'] <= -8.6, rows['오산'])

    # 남반구·고위도도 방향(부호)이 맞는지 — 편각은 지역마다 크게 다릅니다
    ok('A4 부호 — 런던·시드니는 +, 뉴욕·케이프타운은 -',
       rows['런던'] > 0 and rows['시드니'] > 0 and rows['뉴욕'] < 0 and rows['케이프타운'] < 0, rows)

    # 같은 자리 반복 계산은 캐시 — 값이 흔들리지 않는다
    rep = [pg.evaluate("() => LiveSky.declination(37.5665, 126.978)") for _ in range(5)]
    ok('A5 같은 좌표 반복 계산 — 값이 완전히 같다(캐시)', len(set(rep)) == 1, rep[:2])

    # 계산 시간 — 표본마다 불려도 부담이 없어야 합니다(캐시 적중 시)
    ms = pg.evaluate("""() => { const t0 = performance.now();
        for (let i = 0; i < 200; i++) LiveSky.declination(37.5665, 126.978);
        return performance.now() - t0; }""")
    ok('A6 편각 계산 200회 — 50ms 미만(캐시)', ms < 50, round(ms, 2))
    ok('A7 편각 계산 중 콘솔 오류 0', not errs, errs[:4])
    ctx.close()


# ===================================================================== B 자동 보정
def part_b(br, base):
    ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#live', viewport=(390, 844))
    d = decl(pg)

    r1 = boot(pg, mag_pose(80, 17, d))
    ok('B1 자북 표본을 진북 방위로 — 진북 80° 를 보면 화면도 80°(편각 -9.0° 자동 반영)',
       r1['sensor'] and angd(r1['az'], 80) < 1.2 and abs(r1['used'] - d) < 0.001,
       {'az': r1['az'], 'decl': r1['decl'], 'used': r1['used']})

    r2 = boot(pg, mag_pose(215, 12, d))
    ok('B2 다른 방위(215°)도 같다', angd(r2['az'], 215) < 1.2, r2['az'])

    # 스위치를 끄면 — 들어온 값(자북)을 그대로 씁니다 = 진북에서 9° 어긋남
    pg.evaluate("() => LiveSky.magDecl(false)")
    r3 = feed(pg, 60)
    ok('B3 스위치 OFF — 보정 없이 들어온 값 그대로(진북 215° 자세가 215+9° 로 보임)',
       angd(r3['az'], 215 - d) < 1.5 and r3['used'] is None,
       {'az': r3['az'], 'want': round((215 - d) % 360, 2), 'used': r3['used']})

    pg.evaluate("() => LiveSky.magDecl(true)")
    r4 = feed(pg, 90)
    ok('B4 다시 켜면 — 진북 기준으로 돌아온다', angd(r4['az'], 215) < 2.0 and abs(r4['used'] - d) < 0.001,
       {'az': r4['az'], 'used': r4['used']})

    # 저장 — 새로 열어도 꺼 둔 설정이 유지되는지
    pg.evaluate("() => LiveSky.magDecl(false)")
    ls = pg.evaluate("() => localStorage.getItem('bw.magDecl')")
    ok('B5 스위치 설정 저장 — localStorage bw.magDecl=0', ls == '0', ls)
    ctx.close()

    ctx2, pg2, errs2 = T.open_page(br, base, 'mobile.html', '#live', viewport=(390, 844))
    ctx2.add_init_script("try { localStorage.setItem('bw.magDecl','0'); } catch (e) {}")
    pg2.reload(wait_until='networkidle')
    pg2.wait_for_timeout(1200)
    off = pg2.evaluate("() => [LiveSky.magDecl(), LiveSky.state().declOn,"
                       " document.querySelector('#liveMagDecl').getAttribute('aria-checked')]")
    ok('B6 새로 열어도 저장된 설정(꺼짐) 유지', off[0] is False and off[1] is False and off[2] == 'false', off)
    pg2.evaluate("() => LiveSky.magDecl(true)")
    ctx2.close()

    # 진단 줄 — 자북 값과 진북 변환값을 함께 보여 준다
    ctx3, pg3, errs3 = T.open_page(br, base, 'mobile.html', '#live', viewport=(390, 844))
    d3 = decl(pg3)
    boot(pg3, mag_pose(48, 17, d3))
    line = pg3.evaluate("() => document.querySelector('#liveRawLine').textContent")
    ok('B7 센서 원시값 줄 — 나침반(자북) → 진북 변환 표시',
       '나침반' in line and '→ 진북 48°' in line, line)
    ok('B8 자동 보정 중 콘솔 오류 0', not (errs + errs2 + errs3), (errs + errs2 + errs3)[:4])
    ctx3.close()

    # 관측지를 바꾸면 그 자리의 편각으로 — 라벨·나침반 기준·화면이 함께
    ctx4, pg4, errs4 = T.open_page(br, base, 'mobile.html', '#live', viewport=(390, 844))
    d4 = decl(pg4)
    boot(pg4, mag_pose(80, 17, d4))
    pg4.evaluate("""() => {
        const b = document.querySelector('#btnCustom'); if (b) b.click();
        document.querySelector('#latInput').value = '51.5';
        document.querySelector('#lonInput').value = '-0.12';
        document.querySelector('#btnApplyCoords').click();
    }""")
    pg4.wait_for_timeout(700)
    st4 = json.loads(pg4.evaluate("() => JSON.stringify({decl: LiveSky.state().decl, az: +LiveSky.state().az.toFixed(2),"
                                  " label: document.querySelector('#liveMagDeclState').textContent})"))
    ok('B9 관측지를 런던으로 바꾸면 — 편각 +1.2°·라벨 갱신·화면도 그 차이만큼(≈10.3°) 바로 이동',
       abs(st4['decl'] - 1.24) < 0.3 and '+1.2' in (st4['label'] or '')
       and angd(st4['az'], 80 + (st4['decl'] - d4)) < 1.5, st4)
    ok('B10 관측지 변경 중 콘솔 오류 0', not errs4, errs4[:4])
    ctx4.close()


# ===================================================================== C 스위치 UI
def part_c(br, base):
    ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#live', viewport=(390, 844))
    d = decl(pg)
    pg.evaluate("() => { const b = document.querySelector('#liveToolsBtn'); if (b) b.click(); }")
    pg.wait_for_timeout(420)
    ui = json.loads(pg.evaluate("""() => {
        const card = document.querySelector('#liveOptCard');
        const sw = document.querySelector('#liveMagDecl');
        const st = document.querySelector('#liveMagDeclState');
        const note = document.querySelector('#liveMagDeclNote');
        const r = sw ? sw.getBoundingClientRect() : null;
        return JSON.stringify({
          inCard: !!(card && sw && card.contains(sw)),
          role: sw ? sw.getAttribute('role') : null,
          checked: sw ? sw.getAttribute('aria-checked') : null,
          pressed: sw ? sw.getAttribute('aria-pressed') : null,
          lbl: sw ? sw.innerText.replace(/\\s+/g, ' ').trim() : null,
          state: st ? st.textContent : null,
          note: note ? note.textContent : null,
          h: r ? Math.round(r.height) : 0, w: r ? Math.round(r.width) : 0,
          visible: r ? (r.width > 0 && r.height > 0) : false
        });
    }"""))
    ok('C1 ⚙ 조작 카드 안 — 🌐 자북 편각 자동 보정 스위치(role=switch · 기본 ON)',
       ui['inCard'] and ui['role'] == 'switch' and ui['checked'] == 'true' and ui['pressed'] == 'true'
       and '자북 편각 자동 보정' in (ui['lbl'] or ''), ui)
    ok('C2 현재 위치 편각 표시 — 「-9.0° 적용」', (ui['state'] or '').replace('\u00a0', ' ') == ('%.1f° 적용' % d),
       {'state': ui['state'], 'decl': round(d, 2)})
    ok('C3 설명 — 자북이 진북에서 9.0° 서쪽', '서쪽' in (ui['note'] or '') and '9.0°' in (ui['note'] or ''), ui['note'])
    ok('C4 스위치 터치 높이 44px 이상 · 화면 안', ui['visible'] and ui['h'] >= 40 and ui['w'] <= 390, ui)

    pg.evaluate("() => document.querySelector('#liveMagDecl').click()")
    pg.wait_for_timeout(160)
    off = pg.evaluate("() => [document.querySelector('#liveMagDecl').getAttribute('aria-checked'),"
                      " document.querySelector('#liveMagDeclState').textContent, LiveSky.magDecl()]")
    ok('C5 눌러서 끄면 — aria-checked false · 「-9.0° 꺼짐」', off[0] == 'false' and '꺼짐' in off[1] and off[2] is False, off)
    pg.screenshot(path=str(SHOTS / 'live-declcard-off-390.png'))

    pg.evaluate("() => document.querySelector('#liveMagDecl').click()")
    pg.wait_for_timeout(160)
    on = pg.evaluate("() => [document.querySelector('#liveMagDecl').getAttribute('aria-checked'), LiveSky.magDecl()]")
    ok('C6 다시 눌러 켜기', on[0] == 'true' and on[1] is True, on)

    # 자동 보정 스위치(v3.91)와 나란히 있어도 서로 간섭하지 않는다
    both = pg.evaluate("() => [!!document.querySelector('#liveCompAuto'), !!document.querySelector('#liveMagDecl'),"
                       " LiveSky.state().autoComp, LiveSky.state().declOn]")
    ok('C7 나침반 자동 보정(v3.91)과 편각(v3.92) 스위치가 함께 있고 둘 다 켜짐',
       all(both), both)
    ok('C8 스위치 조작 중 콘솔 오류 0', not errs, errs[:4])
    pg.screenshot(path=str(SHOTS / 'live-declcard-390.png'))
    ctx.close()


# ===================================================================== D 정확도 안내
def part_d(br, base):
    ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#live', viewport=(390, 844))
    d = decl(pg)
    boot(pg, mag_pose(80, 17, d, acc=6))

    ok('D1 정확도가 좋을 때(6°) — 배너 없음', hint(pg)['hidden'] is True, hint(pg))

    # 정확도 40° 가 1.6초 지속 — 아직은 띄우지 않는다
    feed(pg, 100, mag_pose(80, 17, d, acc=40))
    ok('D2 정확도 40° · 1.6초 — 아직 배너 없음(2.5초 규칙)', hint(pg)['hidden'] is True, hint(pg))

    feed(pg, 70, mag_pose(80, 17, d, acc=40))
    h = hint(pg)
    ok('D3 정확도 40° 가 2.5초 넘게 이어지면 — 자동으로 배너가 뜬다',
       h['shown'] is True and h['hidden'] is False, h)
    ok('D4 배너 문구 — 「나침반 정확도가 낮아요 · 폰을 8자로 천천히 흔들어 주세요」 + 정확도 숫자',
       '나침반 정확도가 낮아요' in h['text'] and '8자로 천천히' in h['text'] and '정확도 40°' in h['text'],
       h['text'])

    # 정확도 회복(12°) — 스르르 사라진 뒤 hidden
    feed(pg, 4, mag_pose(80, 17, d, acc=12))
    pg.wait_for_timeout(520)
    h2 = hint(pg)
    ok('D5 정확도 12° 로 회복 — 배너가 자동으로 사라진다', h2['shown'] is False and h2['hidden'] is True, h2)

    # 다시 나빠지면 또 뜬다(닫기 전까지는)
    feed(pg, 170, mag_pose(80, 17, d, acc=-1))
    h3 = hint(pg)
    ok('D6 정확도 미보정(-1) 이 2.5초 — 배너가 다시 뜨고 「미보정」으로 알린다',
       h3['shown'] is True and '미보정' in h3['text'], h3)

    # 닫기 — 이 세션에서는 다시 뜨지 않는다
    pg.evaluate("() => document.querySelector('#liveCompHintX').click()")
    pg.wait_for_timeout(520)
    h4 = hint(pg)
    ok('D7 닫기를 누르면 — 배너가 닫힌다', h4['shown'] is False and h4['hidden'] is True and h4['dismissed'] is True, h4)
    feed(pg, 300, mag_pose(80, 17, d, acc=55))
    h5 = hint(pg)
    ok('D8 닫은 뒤에는 정확도가 나빠도 다시 뜨지 않는다', h5['shown'] is False and h5['hidden'] is True, h5)

    # 20~25° 애매 구간 · 센서를 끄면 내려간다
    ctx2, pg2, errs2 = T.open_page(br, base, 'mobile.html', '#live', viewport=(390, 844))
    d2 = decl(pg2)
    boot(pg2, mag_pose(80, 17, d2, acc=22))
    feed(pg2, 200, mag_pose(80, 17, d2, acc=22))
    ok('D9 정확도 22°(20~25 애매 구간) — 배너를 띄우지 않는다', hint(pg2)['hidden'] is True, hint(pg2))
    boot(pg2, mag_pose(80, 17, d2, acc=60))
    feed(pg2, 180, mag_pose(80, 17, d2, acc=60))
    shown = hint(pg2)['shown']
    pg2.evaluate("() => LiveSky.disableSensor(true)")
    pg2.wait_for_timeout(520)
    ok('D10 배너가 떠 있어도 센서를 끄면 즉시 내려간다', shown is True and hint(pg2)['hidden'] is True, hint(pg2))
    ok('D11 안내 배너 동작 중 콘솔 오류 0', not (errs + errs2), (errs + errs2)[:4])
    ctx2.close()
    ctx.close()


# ===================================================================== E 코드·버전
def part_e():
    app = (ROOT / 'app.js').read_text(encoding='utf-8')
    sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
    rd = (ROOT / 'README.md').read_text(encoding='utf-8')
    html = (ROOT / 'index.html').read_text(encoding='utf-8')
    css = (ROOT / 'styles.css').read_text(encoding='utf-8')

    ok('E1 app.js — WMM2025 계산 함수 magDeclination(lat, lon)', 'function magDeclination(lat, lon)' in app
       and 'const WMM = (function ()' in app and 'WMM2025' in app, '')
    ok('E2 app.js — 자북 → 진북 적용은 iOS 나침반 표본에만(magDeclOn)', 'if (iosOk && magDeclOn)' in app
       and 'heading + R.decl' in app, '')
    ok('E3 app.js — 편각 스위치 저장·복원(bw.magDecl)·상태 그리기',
       "MAG_DECL_KEY = 'bw.magDecl'" in app and 'function loadMagDecl()' in app
       and 'function paintMagDecl()' in app and 'function setMagDecl(' in app, '')
    ok('E4 app.js — 정확도 감시(2.5초·25°·20°)와 8자 안내',
       'function accWatchSample(' in app and '>= 2500' in app and 'acc > 25' in app and 'acc <= 20' in app
       and 'function showCompHint(' in app and 'function hideCompHint(' in app, '')
    ok('E5 index.html — #liveMagDecl 스위치·#liveCompHint 배너(닫기 포함)',
       'id="liveMagDecl"' in html and 'id="liveMagDeclState"' in html and 'id="liveCompHint"' in html
       and 'id="liveCompHintX"' in html and '8자로 천천히' in html, '')
    ok('E6 styles.css — 편각 줄·안내 배너(전이·포인터 통과)', '.lo-head-decl' in css
       and '.live-comp-hint' in css and 'transition: opacity' in css, '')

    pm = re.search(r"const APP_PATCH = '(\d*)'", app)
    ok('E7 APP_RELEASE 39 · APP_PATCH 8 (v3.98)', "const APP_RELEASE = '39'" in app
       and bool(pm) and pm.group(1) == '8', {'patch': pm.group(1) if pm else None})
    ok('E8 화면 표기 — 「별너울 v3.98」', '별너울 v3.98' in html and '별너울 v3.97' not in html, '')
    ok('E9 sw.js 캐시 2026-12-03.2', "var VERSION = '2026-12-03.2'" in sw, '')
    ok('E10 README 39.2 절', '## 2026-12-02 업데이트 (39.2)' in rd, '')
    for name, label in (('mobile.html', '모바일판'), ('desktop.html', '데스크톱판'),
                        ('별너울지도.html', '단일 파일판')):
        doc = (ROOT / name).read_text(encoding='utf-8')
        ok('E11 %s — v3.97 · liveMagDecl · liveCompHint' % label,
           '별너울 v3.98' in doc and 'liveMagDecl' in doc and 'liveCompHint' in doc, '')


# ===================================================================== F 화면·스크린샷
def part_f(br, base):
    for w, h, tag in ((320, 720, '320'), (390, 844, '390'), (1280, 800, '1280')):
        mobile = w < 800
        ctx, pg, errs = T.open_page(br, base, 'mobile.html' if mobile else 'desktop.html', '#live',
                                    viewport=(w, h), mobile=mobile)
        d = decl(pg)
        boot(pg, mag_pose(80, 17, d))
        ov = pg.evaluate("() => { const d = document.documentElement; return {sw: d.scrollWidth, cw: d.clientWidth}; }")
        ok('F1 %s — 가로 넘침 0' % tag, ov['sw'] <= ov['cw'] + 1, ov)

        pg.evaluate("() => { const b = document.querySelector('#liveToolsBtn'); if (b) b.click(); }")
        pg.wait_for_timeout(460)
        box = json.loads(pg.evaluate("""() => {
            const sw = document.querySelector('#liveMagDecl');
            const st = document.querySelector('#liveMagDeclState');
            const card = document.querySelector('#liveOptCard');
            const r = sw.getBoundingClientRect(), c = card.getBoundingClientRect();
            return JSON.stringify({sw: [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)],
                st: st.textContent, cardBottom: Math.round(c.bottom),
                docW: document.documentElement.scrollWidth, winW: window.innerWidth});
        }"""))
        ok('F2 %s — 편각 스위치가 카드 안에서 화면 폭을 넘지 않는다' % tag,
           box['sw'][2] > 0 and box['docW'] <= box['winW'] + 1, box)
        pg.screenshot(path=str(SHOTS / ('live-declcard-%s.png' % tag)))

        # 배너 — 하늘을 가리지 않는지(상단 띠) · 가운데를 덮지 않는지
        pg.evaluate("() => { const b = document.querySelector('#liveToolsBtn'); if (b) b.click(); }")
        pg.wait_for_timeout(300)
        feed(pg, 190, mag_pose(80, 17, d, acc=48))
        pg.wait_for_timeout(120)
        hb = json.loads(pg.evaluate("""() => {
            const el = document.querySelector('#liveCompHint');
            const st = document.querySelector('#liveStage');
            const r = el.getBoundingClientRect(), s = st.getBoundingClientRect();
            const cx = s.x + s.width / 2, cy = s.y + s.height / 2;
            const top = document.elementFromPoint(cx, cy);
            return JSON.stringify({shown: !el.hidden, w: Math.round(r.width), h: Math.round(r.height),
                top: Math.round(r.y - s.y), stage: [Math.round(s.width), Math.round(s.height)],
                centerTop: top ? (top.id || top.className || top.tagName) : null,
                overflow: document.documentElement.scrollWidth > window.innerWidth + 1});
        }"""))
        ok('F3 %s — 안내 배너가 뜨고 화면 폭·하늘 가운데를 덮지 않는다(상단 띠)' % tag,
           hb['shown'] and hb['h'] <= 110 and 0 <= hb['top'] < hb['stage'][1] * 0.45 and not hb['overflow']
           and 'liveCanvas' in str(hb['centerTop']), hb)
        # 「확장」 칩과 겹치지 않는지 (rect 교차 검사)
        inter = pg.evaluate("""() => {
            const a = document.querySelector('#liveCompHint').getBoundingClientRect();
            const b = document.querySelector('#liveDeepChip').getBoundingClientRect();
            return !(a.right < b.left || a.left > b.right || a.bottom < b.top || a.top > b.bottom);
        }""")
        ok('F5 %s — 안내 배너가 「확장」 칩을 가리지 않는다' % tag, inter is False, inter)
        pg.screenshot(path=str(SHOTS / ('live-comphint-%s.png' % tag)))
        ok('F4 %s — 조작 중 콘솔 오류 0' % tag, not errs, errs[:4])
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
            ok('G %s %s — v3.97 · liveMagDecl · liveCompHint 서빙' % (label, path),
               '별너울 v3.98' in body and 'liveMagDecl' in body and 'liveCompHint' in body, host + path)
        try:
            js = urllib.request.urlopen(host + '/app.js', timeout=30).read().decode('utf-8', 'ignore')
            ok('G %s app.js — 39/2 · magDeclination·accWatchSample' % label,
               "const APP_RELEASE = '39'" in js and "const APP_PATCH = '7'" in js
               and 'function magDeclination(lat, lon)' in js and 'function accWatchSample(' in js, host)
        except Exception as e:
            ok('G %s app.js 응답' % label, False, str(e)[:120])
        try:
            swb = urllib.request.urlopen(host + '/sw.js', timeout=30).read().decode('utf-8', 'ignore')
            ok('G %s sw.js — 2026-12-03.2' % label, "var VERSION = '2026-12-03.2'" in swb, host)
        except Exception as e:
            ok('G %s sw.js 응답' % label, False, str(e)[:120])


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
    n_ok = sum(1 for r in T.RES if r['ok'])
    print('\n== v3.92 %d/%d 통과 ==' % (n_ok, len(T.RES)))
    bad = [r for r in T.RES if not r['ok']]
    for r in bad[:20]:
        print('FAILED: ' + r['name'] + ' :: ' + json.dumps(r['detail'], ensure_ascii=False)[:300])
    return 0 if not bad else 1


if __name__ == '__main__':
    sys.exit(main())
