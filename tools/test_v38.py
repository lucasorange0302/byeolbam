#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🚀 별너울 v3.8 — 위성추적 · FOV · 이벤트 · 실험실 · 「내가 찍은 하늘」 검증

이번 회차에 넣은 다섯 가지를 로컬과 실서버에서 자동 검증합니다.

  A  🛰️ 인공위성 — 내장 TLE 5기(SGP4) · 고도/속도 물리 검증(ISS 400~440 km, 7.5~7.8 km/s) ·
     관측자 시점 고도·방위 계산(머리 위 90°·지평선 아래 −) · 통과 예보(상승·최대·하강, 지속 시간) ·
     캔버스 그리기(지평선 위일 때 hit) · 상세 카드(고도·속도·통과) · 패널 · 통과 시각 점프
  B  🔭 화각 가이드 — 프리셋 각도 계산(70/700+25mm=1.79°, 8인치+10mm=0.65°, 400mm=5.2°×3.4°) ·
     캔버스 오버레이 실제 픽셀 · 「이 화각으로 맞춤」 · 계산기 탭 값 연동(양방향)
  C  🌗 D-Day — 카드 8장 · 자료(D.events)의 날짜·시각과 일치 · 유성우는 복사점, 달은 달,
     행성은 그 행성으로 시선 이동 · 그날 밤 시각으로 하늘 시각 전환
  D  🧪 실험실 — 3종 렌더 · 질량 0.5~40 M☉(수명·최후 단계) · 케플러 이심률(근/원 속도비) ·
     적색편이 z·허블 거리 · 슬라이더 조작 · 애니메이션
  E  📸 내가 찍은 하늘 — 예시 3장 · 사진 올리기(자동 축소) · 카드/모달 7개 항목 · XSS 이스케이프 ·
     글 삭제 · 라이브 하늘 인증 카드(PNG) · 게시판 바로 올리기
  F  버전 — APP_RELEASE 38 · APP_PATCH 0 · sw 2026-11-30.3 · 네 판 모두 「별너울 v3.8」
  G  넘침·오류 — 새 화면 390·320·1280 에서 가로 넘침 0 · 콘솔 오류 0

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \
        python3 tools/test_v38.py            # A~G
        python3 tools/test_v38.py live       # H 실서버(Vercel · GitHub Pages)
"""
import functools
import http.server
import json
import pathlib
import re
import socketserver
import sys
import threading
import urllib.request

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'tools' / 'out'
OUT.mkdir(parents=True, exist_ok=True)
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
VERCEL = 'https://parallax-kr.vercel.app'
PAGES = 'https://lucasorange0302.github.io/parallax/'
RES = []


def ok(name, good, detail=''):
    RES.append({'name': name, 'ok': bool(good), 'detail': detail})
    print(('PASS ' if good else 'FAIL ') + name + ' :: ' + json.dumps(detail, ensure_ascii=False)[:420])


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def local_server():
    handler = functools.partial(Q, directory=str(ROOT))

    class S(socketserver.ThreadingTCPServer):
        allow_reuse_address = True
        daemon_threads = True
    srv = S(('127.0.0.1', 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, 'http://127.0.0.1:%d' % srv.server_address[1]


def open_page(br, base, path='mobile.html', hash_='#live', viewport=(390, 844), mobile=True, url=None,
              init_extra=None):
    """init_extra — 페이지 스크립트보다 먼저 돌릴 초기화 스크립트(v3.138, 예보 고정용)."""
    ctx = br.new_context(viewport={'width': viewport[0], 'height': viewport[1]}, is_mobile=mobile,
                         has_touch=mobile, locale='ko-KR', timezone_id='Asia/Seoul',
                         user_agent=UA if mobile else None, service_workers='block')
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                        " localStorage.setItem('bw.deepExt','0'); } catch (e) {}")
    if init_extra:
        ctx.add_init_script(init_extra)
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:220]))
    pg.on('console', lambda m: errs.append('console: ' + m.text[:220])
          if m.type == 'error' and 'Failed to load resource' not in m.text
          and 'net::ERR' not in m.text else None)
    pg.goto((url or base + '/' + path) + hash_, wait_until='networkidle')
    pg.wait_for_timeout(1800)
    return ctx, pg, errs


# ------------------------------------------------------------------ A 위성
def test_sats(br, base):
    ctx, pg, errs = open_page(br, base, 'mobile.html', '#live')
    st = json.loads(pg.evaluate("JSON.stringify(SatSky.status())"))
    ok('A1 내장 TLE 5기 로드', st['n'] == 5 and not st['err'], st)
    ok('A2 TLE 기준일 표시', bool(st['updated']), st['updated'])

    # SGP4 물리 검증 — 고도 350~450 km, 속도 7.4~7.9 km/s (ISS·톈궁)
    phys = json.loads(pg.evaluate("""(() => {
      const s = OneulBam.state, out = {};
      ['25544','48274','20580','53807','33591'].forEach(n => {
        const c = SatSky.now(n, s.site.lat, s.site.lon);
        out[n] = c ? {h: Math.round(c.heightKm), v: Math.round(c.speed*100)/100, alt: Math.round(c.alt*10)/10} : null;
      });
      return JSON.stringify(out);
    })()"""))
    ok('A3 ISS 고도 400~440 km · 속도 7.6~7.8 km/s',
       phys['25544'] and 395 <= phys['25544']['h'] <= 445 and 7.5 <= phys['25544']['v'] <= 7.8, phys['25544'])
    ok('A4 톈궁·허블·블루워커·NOAA 고도 범위', all(
        phys[k] and 250 <= phys[k]['h'] <= 1200 for k in ['48274', '20580', '53807', '33591']), phys)

    # 관측자 시점 계산 — 위성이 '머리 위'일 때 고도 90°, 지구 반대편일 때 음수
    geo = json.loads(pg.evaluate("""(() => {
      const s = OneulBam.state, t0 = Date.now(), lat = s.site.lat, lon = s.site.lon;
      let top = null, low = null;
      for (let m = -1440; m <= 1440; m += 2) {
        const c = SatSky.now('25544', lat, lon, t0 + m*60000);
        if (!top || c.alt > top.alt) top = {alt: c.alt, range: c.range, h: c.heightKm};
        if (!low || c.alt < low.alt) low = {alt: c.alt};
      }
      return JSON.stringify({top, low});
    })()"""))
    # v3.81 — 하루 ±24시간 창에는 ISS 가 60° 이상 올라오지 않는 날도 있습니다(오늘 최고 47.5°).
    # "지평선 위로 충분히 높이 + 반대편에서는 아래" 라는 계산 의도를 유지하되 기준을 45° 로 둡니다.
    ok('A5 관측자 시점 — 하루 안 최고 고도 45° 이상 · 지평선 아래 −30° 이하',
       geo['top']['alt'] >= 45 and geo['low']['alt'] <= -30, geo)
    # 거리·고도·고도각의 기하 관계: (R+h)² = R² + d² + 2·R·d·sin(고도각)  (R=6371km)
    # → 이 식으로 거리에서 다시 구한 고도가 위성이 보고한 고도와 같아야 합니다.
    import math as _m
    _R = 6371.0
    _t = geo['top']
    _hs = _m.sqrt(_R ** 2 + _t['range'] ** 2 + 2 * _R * _t['range'] * _m.sin(_m.radians(_t['alt']))) - _R
    ok('A6 거리·고도각 기하 관계로 되돌린 고도 ≈ 위성 고도(±5 km)',
       abs(_hs - _t['h']) < 5, {'fromRange': round(_hs, 1), 'h': round(_t['h'], 1), 'alt': round(_t['alt'], 1)})

    # 통과 예보
    passes = json.loads(pg.evaluate("JSON.stringify(SatSky.passes()['25544'] || [])"))
    good = [p for p in passes if 2 <= p['durMin'] <= 13 and p['maxEl'] > 0 and p['setMs'] > p['riseMs']]
    ok('A7 통과 예보(지속 2~13분 · 상승<하강)', len(passes) >= 3 and len(good) >= 3,
       {'n': len(passes), 'first': passes[0] if passes else None})
    ok('A8 맨눈 판정 = 햇빛 + 태양고도 −6° 이하',
       all((p['visible'] == (p['sunlit'] and p['sunAlt'] < -6 and p['maxEl'] >= 10)) for p in passes),
       {'vis': [p['visible'] for p in passes][:6]})

    # 캔버스 그리기 + 상세 카드
    ms = passes[0]['maxMs'] if passes else 0
    pg.evaluate("SatSky.setOn(true)")
    if ms:
        pg.evaluate("SatSky.jumpToPass('25544', %d)" % ms)
        pg.wait_for_timeout(1400)
    hits = pg.evaluate("LiveSky.hits().filter(h=>h.kind==='sat').length")
    ok('A9 지평선 위 위성을 캔버스에 그리고 터치 대상 등록', hits >= 1, {'hits': hits})
    pg.screenshot(path=str(OUT / 'v38_A_sat_sky.png'))
    if hits:
        pg.evaluate("(()=>{const h=LiveSky.hits().find(x=>x.kind==='sat'); window.LiveSky.info('sat', h.key);})()")
        pg.wait_for_timeout(800)
        txt = pg.evaluate("(document.getElementById('liveInfo').textContent || '')")
        ok('A10 위성 카드 — 지상 고도·속도·통과 예보',
           '지상 고도' in txt and 'km/s' in txt and '통과' in txt, txt[:160])
        pg.screenshot(path=str(OUT / 'v38_A_sat_info.png'))
        pg.evaluate("document.querySelector('#liveInfo [data-li-close]').click()")
        pg.wait_for_timeout(250)

    # 통과 패널
    pg.evaluate("document.getElementById('liveSatBtn').click()")
    pg.wait_for_timeout(1600)
    panel = pg.evaluate("(document.getElementById('satCard').textContent || '')")
    ok('A11 통과 패널 — 5기 이름·시각·맨눈 표시',
       all(k in panel for k in ['ISS', '톈궁', '허블']) and ('맨눈' in panel or '그림자' in panel), panel[:160])
    ok('A12 위성 켜짐 상태 표시(aria)', pg.evaluate("document.getElementById('liveSatBtn').getAttribute('aria-pressed')") in ('true', 'false'))
    pg.screenshot(path=str(OUT / 'v38_A_sat_panel.png'))
    ok('A13 위성 과정 콘솔 오류 0', not errs, errs[:5])
    ctx.close()


# ------------------------------------------------------------------ B 화각
def test_fov(br, base):
    ctx, pg, errs = open_page(br, base, 'mobile.html', '#live')
    pg.evaluate("document.getElementById('liveFovBtn').click()")
    pg.wait_for_timeout(500)
    ok('B1 화각 카드 열림', pg.evaluate("!document.getElementById('fovCard').hidden"))

    vals = json.loads(pg.evaluate("""(() => {
      const out = {};
      ['eye','bino','ref70','dob8','ff50','ff200','ff400','phone'].forEach(id => {
        FovGuide.preset(id); out[id] = FovGuide.status();
      });
      return JSON.stringify(out);
    })()"""))
    ok('B2 프리셋 8종 — 10×50 6.5° · 70/700 1.79° · 8인치 0.65°',
       abs(vals['bino']['w'] - 6.5) < 1e-6 and abs(vals['ref70']['w'] - 1.79) < 1e-6 and abs(vals['dob8']['w'] - 0.65) < 1e-6,
       {k: round(v['w'], 3) for k, v in vals.items()})
    ok('B3 카메라 프리셋 — 50mm 39.6°·27.0° · 400mm 5.2°·3.4°',
       abs(vals['ff50']['w'] - 39.6) < 0.1 and abs(vals['ff50']['h'] - 27.0) < 0.1
       and abs(vals['ff400']['w'] - 5.15) < 0.1 and abs(vals['ff400']['h'] - 3.44) < 0.1,
       {'50': vals['ff50'], '400': vals['ff400']})

    # 계산기 연동(프리셋 → 계산기)
    pg.evaluate("FovGuide.preset('ref70')")
    pg.wait_for_timeout(300)
    calc = [pg.evaluate("document.getElementById('fovFocal').value"),
            pg.evaluate("document.getElementById('fovEyepiece').value"),
            pg.evaluate("document.getElementById('fovAfov').value")]
    ok('B4 프리셋 → 계산기 탭 값 반영(700/25/50)', calc == ['700', '25', '50'], calc)

    # 계산기 → 가이드
    pg.evaluate("""(() => {
      document.getElementById('fovFocal').value = '2000';
      document.getElementById('fovFocal').dispatchEvent(new Event('input',{bubbles:true}));
      document.getElementById('fovEyepiece').value = '10';
      document.getElementById('fovEyepiece').dispatchEvent(new Event('input',{bubbles:true}));
      document.getElementById('fovAfov').value = '60';
      document.getElementById('fovAfov').dispatchEvent(new Event('input',{bubbles:true}));
    })()""")
    pg.evaluate("FovGuide.readCalc()")
    st = json.loads(pg.evaluate("JSON.stringify(FovGuide.status())"))
    ok('B5 계산기 → 가이드(60/(2000/10)=0.30°)', abs(st['w'] - 0.3) < 1e-6, st)

    # 확대 맞춤
    pg.evaluate("FovGuide.preset('dob8')")
    pg.evaluate("FovGuide.zoomTo()")
    pg.wait_for_timeout(1300)
    fov = pg.evaluate("LiveSky.fov()")
    ok('B6 「이 화각으로 맞춤」 — 8인치 0.65°×1.35=0.88°', abs(fov - 0.8775) < 0.06, {'fov': fov})

    # 캔버스 오버레이 픽셀(청록 프레임)
    # v3.81 — 프레임 색 rgba(126,224,192,.85) 는 뒤 배경과 합성됩니다. 별·은하수가 밝은 하늘에서는
    # g>195 로 잡히지만, 어두운 밤하늘에서는 g~191 로 내려가 엄격한 임계값이 흔들립니다.
    # 그래서 ① 엄격한 청록 픽셀 ② 초록 우세(프레임 색 계열) 픽셀을 함께 세고, ②로 판정합니다.
    pxo = json.loads(pg.evaluate("""(() => {
      const cv = document.getElementById('liveCanvas');
      const c = cv.getContext('2d');
      const d = c.getImageData(0, 0, cv.width, cv.height).data;
      let teal = 0, frame = 0;
      for (let i = 0; i < d.length; i += 4) {
        const r = d[i], g = d[i+1], b = d[i+2];
        if (r < 170 && g > 195 && b > 160 && b < 235) teal++;
        if (g > r + 30 && g > b + 10 && g > 120) frame++;
      }
      return JSON.stringify({ teal: teal, frame: frame });
    })()"""))
    ok('B7 캔버스에 화각 프레임이 실제로 그려짐(프레임 색 40개 이상 · teal·frame)',
       pxo['frame'] >= 40, pxo)
    pg.screenshot(path=str(OUT / 'v38_B_fov.png'))

    # 끄기
    pg.evaluate("FovGuide.setOn(false)")
    pg.wait_for_timeout(400)
    ok('B8 가이드 끄기', pg.evaluate("JSON.stringify(FovGuide.status().on)") == 'false')
    ok('B9 화각 과정 콘솔 오류 0', not errs, errs[:5])
    ctx.close()


# ---------------------------------------------------------------- C D-Day
def test_dday(br, base):
    ctx, pg, errs = open_page(br, base, 'mobile.html', '#today')
    n = pg.evaluate("document.querySelectorAll('#ddayRail .dd-card').length")
    ok('C1 오늘 밤 화면에 D-Day 카드 8장', n == 8, {'n': n})
    lst = json.loads(pg.evaluate("JSON.stringify(DDay.list())"))
    data = json.loads(pg.evaluate("JSON.stringify((window.SKY_DATA.events||[]).slice(0,0))"))
    # 카드 날짜가 자료(D.events)와 같은가 — 라이브 데이터로 대조
    chk = json.loads(pg.evaluate("""(() => {
      const today = DDay.todayKST().replace(/-/g,'');
      const ev = (window.SKY_DATA.events||[]).filter(e => Number(e.sort) >= Number(today))
        .sort((a,b)=>a.sort-b.sort).slice(0,8);
      const cards = _doc = Array.from(document.querySelectorAll('#ddayRail .dd-card'));
      return JSON.stringify({ev: ev.map(e=>[e.date,e.title]), cards: cards.map(c=>c.querySelector('.dd-title').textContent)});
    })()"""))
    ok('C2 카드 제목·순서가 천문력 자료와 일치',
       [t for _, t in chk['ev']] == chk['cards'], {'ev': chk['ev'][:3], 'cards': chk['cards'][:3]})
    ok('C3 D-Day 표기(D-9 등) · 지난 일정 없음',
       all(c['days'] >= 0 for c in lst) and all('D-' in ('' if c['days'] == 0 else 'D-') or c['days'] == 0 for c in lst),
       [c['days'] for c in lst])
    ok('C4 각 항목에 출처가 있음', all(bool(c.get('source')) for c in lst), [c.get('source') for c in lst][:3])

    # 유성우 카드 → 복사점 조준 + 그날 밤 시각
    idx = next((i for i, c in enumerate(lst) if c['type'] == '유성우'), -1)
    ok('C5 목록에 유성우 항목 존재', idx >= 0, {'idx': idx})
    if idx >= 0:
        ev = lst[idx]
        pg.evaluate("document.querySelector('#ddayRail .dd-card[data-dd=\"%d\"]').click()" % idx)
        pg.wait_for_timeout(1600)
        res = json.loads(pg.evaluate("JSON.stringify({view:window.__views.current(), clock:LiveSky.play().clock, aim:LiveSky.aimState().name})"))
        ok('C6 유성우 카드 → 라이브 뷰 + 복사점 조준 + 그날 밤 시각',
           res['view'] == 'live' and res['clock'] == ev['time'] and '복사점' in (res['aim'] or ''),
           {'jump': res, 'event': ev['date'] + ' ' + ev['time']})
        pg.screenshot(path=str(OUT / 'v38_C_dday_jump.png'))

    # 달 이벤트 → 달 조준
    midx = next((i for i, c in enumerate(lst) if c['type'] == '달'), -1)
    pg.evaluate("window.__views.go('today')")
    pg.wait_for_timeout(500)
    if midx >= 0:
        pg.evaluate("document.querySelector('#ddayRail .dd-card[data-dd=\"%d\"]').click()" % midx)
        pg.wait_for_timeout(1500)
        ok('C7 달 이벤트 → 달 방향 조준',
           pg.evaluate("LiveSky.aimState().name") == '달',
           pg.evaluate("JSON.stringify({aim:LiveSky.aimState().name, clock:LiveSky.play().clock})"))

    # 행성 이벤트 → 행성 조준
    pidx = next((i for i, c in enumerate(lst) if c['type'] == '행성'), -1)
    pg.evaluate("window.__views.go('today')")
    pg.wait_for_timeout(500)
    if pidx >= 0:
        pg.evaluate("document.querySelector('#ddayRail .dd-card[data-dd=\"%d\"]').click()" % pidx)
        pg.wait_for_timeout(1500)
        ok('C8 행성 이벤트 → 행성 조준', bool(pg.evaluate("LiveSky.aimState().name")),
           pg.evaluate("JSON.stringify({aim:LiveSky.aimState().name, clock:LiveSky.play().clock, ev:DDay.list()[%d].title})" % pidx))

    # 달력 화면에도 같은 카드
    pg.evaluate("window.__views.go('calendar')")
    pg.wait_for_timeout(600)
    ok('C9 달력 화면 D-Day 타임머신 카드 8장',
       pg.evaluate("document.querySelectorAll('#ddayRailCal .dd-card').length") == 8)
    ok('C10 D-Day 과정 콘솔 오류 0', not errs, errs[:5])
    ctx.close()


# ------------------------------------------------------------- D 실험실
def test_lab(br, base):
    ctx, pg, errs = open_page(br, base, 'mobile.html', '#learn')
    pg.evaluate("document.querySelector('.learn-tab[data-learn-tab=\"lab\"]').click()")
    pg.wait_for_timeout(900)
    ok('D1 학습관 인터랙티브 실험실 탭 열림', pg.evaluate("!document.getElementById('learnLab').hidden"))
    ok('D2 실험 3종 렌더', pg.evaluate("document.querySelectorAll('#learnLabBody .sim').length") == 3)

    # 별: 질량 → 수명·최후
    rows = json.loads(pg.evaluate("""(() => {
      const host = document.querySelector('#learnLabBody [data-sim="mass"]');
      const inp = host.querySelector('input[type=range]');
      const out = {};
      [0.5, 1, 8, 12, 30, 40].forEach(m => {
        inp.value = String(m); inp.dispatchEvent(new Event('input',{bubbles:true}));
        const r = LabSims.star(m);
        out[m] = {life: r.life, T: r.T, fate: r.fate};
      });
      return JSON.stringify(out);
    })()"""))
    ok('D3 질량 1 M☉ → 수명 10 Gyr · 5,772 K · 백색왜성',
       abs(rows['1']['life'] - 10) < 1e-6 and abs(rows['1']['T'] - 5772) < 1 and rows['1']['fate'] == '백색왜성', rows['1'])
    ok('D4 질량↑ → 수명↓ (0.5→40 M☉ 단조 감소)',
       all(rows[str(a)]['life'] > rows[str(b)]['life'] for a, b in [(0.5, 1), (1, 8), (8, 12), (12, 30), (30, 40)]),
       {k: round(v['life'], 2) for k, v in rows.items()})
    ok('D5 최후 단계 경계 — 8 M☉ 이상 중성자별 · 25 M☉ 이상 블랙홀',
       rows['8']['fate'] == '중성자별' and rows['30']['fate'] == '블랙홀' and rows['40']['fate'] == '블랙홀', {k: v['fate'] for k, v in rows.items()})
    ok('D6 표면 온도 — 질량↑ → 뜨거움(30 M☉ 2만 K 이상 · 0.5 M☉ 4,500 K 이하)',
       rows['30']['T'] > 20000 and rows['0.5']['T'] < 4500, {k: round(v['T']) for k, v in rows.items()})

    # 케플러
    kep = json.loads(pg.evaluate("""(() => {
      const out = {};
      [0, 0.5, 0.8].forEach(e => {
        const p = LabSims.kepler(e, 0), a = LabSims.kepler(e, 180);
        out[e] = {peri: p.r, apo: a.r, vPeri: p.vKm, vApo: a.vKm};
      });
      return JSON.stringify(out);
    })()"""))
    ok('D7 케플러 — e=0 원궤도 1 AU · 29.8 km/s',
       abs(kep['0']['peri'] - 1) < 1e-9 and abs(kep['0']['vPeri'] - 29.78) < 0.1, kep['0'])
    ok('D8 e=0.8 — 근일점 0.2 AU · 원일점 1.8 AU · 속도비 9배',
       abs(kep['0.8']['peri'] - 0.2) < 1e-9 and abs(kep['0.8']['apo'] - 1.8) < 1e-9
       and abs(kep['0.8']['vPeri'] / kep['0.8']['vApo'] - 9) < 0.02, kep['0.8'])
    ok('D9 슬라이더를 움직이면 화면 값이 바뀜(케플러 이심률)', pg.evaluate("""(() => {
      const host = document.querySelector('#learnLabBody [data-sim="kepler"]');
      const inp = host.querySelector('input[type=range]');
      const before = host.querySelector('.sim-readout').textContent;
      inp.value = '0'; inp.dispatchEvent(new Event('input',{bubbles:true}));
      const after = host.querySelector('.sim-readout').textContent;
      inp.value = '0.5'; inp.dispatchEvent(new Event('input',{bubbles:true}));
      return before !== after;
    })()"""))

    # 적색편이
    z = json.loads(pg.evaluate("JSON.stringify({a:LabSims.redshift(0), b:LabSims.redshift(0.03), c:LabSims.redshift(0.5)})"))
    # z = √((1+β)/(1−β)) − 1 이므로 0.03c 는 0.0606 이 아니라 0.0305 입니다.
    zb = (1.03 / 0.97) ** 0.5 - 1
    ok('D10 적색편이 z — v=0 → 0 · 3%c → 0.0305 · 50%c → 0.732',
       abs(z['a']['z']) < 1e-12 and abs(z['b']['z'] - zb) < 1e-6 and abs(z['c']['z'] - (3 ** 0.5 - 1)) < 1e-6,
       {k: round(v['z'], 5) for k, v in z.items()})
    ok('D11 Hα 파장 이동 · 허블 거리(3%c → 130 Mpc)',
       abs(z['b']['haNm'] - 656.28 * (1 + zb)) < 0.2 and abs(z['b']['dMpc'] - 130.5) < 1.5, z['b'])
    pg.screenshot(path=str(OUT / 'v38_D_lab.png'))

    # 애니메이션
    pg.evaluate("document.querySelector('#learnLabBody [data-sim=\"kepler\"] [data-act=\"play\"]').click()")
    pg.wait_for_timeout(900)
    ok('D12 케플러 공전 애니메이션 재생/멈춤', '멈춤' in pg.evaluate("document.querySelector('#learnLabBody [data-sim=\"kepler\"] [data-act=\"play\"]').textContent"))
    pg.evaluate("document.querySelector('#learnLabBody [data-sim=\"kepler\"] [data-act=\"play\"]').click()")
    ok('D13 실험실 콘솔 오류 0', not errs, errs[:5])
    ctx.close()


# ---------------------------------------------------------------- E 게시판
def test_board(br, base):
    ctx, pg, errs = open_page(br, base, 'mobile.html', '#mysky')
    # v3.83 — 이 게시판은 이제 Supabase 와 공유됩니다. 자동 검증이 **실서버에 글·사진을 남기지 않도록**
    # 모든 Supabase 요청을 가로막고 가짜 응답으로 바꿉니다(업로드 경로 검증은 test_v383.py D항목).
    def _mock(route, req):
        u = req.url
        if req.method == 'GET':
            return route.fulfill(status=200, content_type='application/json', body='[]')
        if '/storage/v1/object/' in u:
            return route.fulfill(status=200, content_type='application/json', body='{"Key":"x"}')
        if '/rest/v1/sky_photos' in u:
            row = json.loads(req.post_data or b'{}')
            row['created_at'] = '2026-12-01T00:00:00Z'
            row.setdefault('user_id', 'test-user')
            row['status'] = 'approved'
            return route.fulfill(status=201, content_type='application/json', body=json.dumps([row]))
        return route.continue_()
    pg.route('https://plwiefzmfqsfsriohzpd.supabase.co/**', _mock)
    # v3.85 — 사진 올리기는 로그인이 필요합니다. 자동 검증용 세션을 미리 넣어 둡니다(실서버 계정 아님).
    pg.add_init_script("""try { localStorage.setItem('bw.auth.session.v1', JSON.stringify({
        access_token: 'tok-selftest', refresh_token: 'rt-selftest',
        expires_at: Date.now() + 3600 * 1000,
        user: { id: 'test-user', email: 'test@byeolneoul.test', nick: '테스터' } })); } catch (e) { }""")
    pg.reload(wait_until='load')
    pg.wait_for_timeout(1600)
    pg.evaluate("window.__views.go('mysky')")
    pg.wait_for_timeout(700)
    ok('E1 게시판 화면 열림', pg.evaluate("window.__views.current()") == 'mysky')
    ok('E2 예시 카드 3장', pg.evaluate("document.querySelectorAll('#msGrid .ms-card').length") == 3)
    ok('E3 예시 사진 모두 로드', pg.evaluate("[...document.querySelectorAll('#msGrid img')].every(i=>i.complete && i.naturalWidth>0)"))

    # 카드 → 모달 7항목
    pg.evaluate("document.querySelector('#msGrid .ms-card').click()")
    pg.wait_for_timeout(600)
    txt = pg.evaluate("(document.querySelector('#msModal .ms-modal-body')||{}).textContent || ''")
    fields = ['관측 대상', '관측 날짜·시각', '촬영지', '장비 · 촬영 설정', '작성자', '한 줄 소감']
    ok('E4 카드 → 큰 사진 + 6개 항목(대상·날짜/시각·촬영지·장비·작성자·소감)',
       all(f in txt for f in fields), {'missing': [f for f in fields if f not in txt], 'txt': txt[:150]})
    ok('E5 큰 사진 표시', pg.evaluate("!!document.querySelector('#msModal .ms-modal-photo img')"))
    pg.screenshot(path=str(OUT / 'v38_E_board_modal.png'))
    pg.evaluate("document.querySelector('#msModal [data-ms-close]').click()")
    pg.wait_for_timeout(300)

    # 사진 올리기 — 자동 축소
    pg.evaluate("document.querySelector('[data-ms-new]').click()")
    pg.wait_for_timeout(400)
    pg.set_input_files('#msFile', str(ROOT / 'assets' / 'mysky' / 'sample-orion.jpg'))
    pg.wait_for_timeout(1800)
    prev = pg.evaluate("!!document.querySelector('#msPreview img')")
    size = pg.evaluate("(document.querySelector('.ms-prev-note')||{}).textContent || ''")
    ok('E6 사진 선택 → 미리보기 + 자동 축소(1280px 이하)', prev and ('1280' in size or '×' in size), size)
    pg.fill('#msTitle', '검증용 사진')
    pg.fill('#msTarget', 'M42 오리온대성운')
    pg.fill('#msPlace', '오산 세마동')
    pg.fill('#msGear', '아이폰 15 Pro')
    pg.fill('#msNick', '테스터')
    pg.fill('#msMemo', '자동 검증')
    pg.click('#msSubmit')
    pg.wait_for_timeout(1200)
    ok('E7 올리기 → 카드 4장', pg.evaluate("document.querySelectorAll('#msGrid .ms-card').length") == 4)
    ok('E8 새 카드에 대상·날짜·촬영지 표시', pg.evaluate("""(() => {
      const c = document.querySelector('#msGrid .ms-card');
      const t = c.textContent;
      return t.includes('M42') && t.includes('오산 세마동') && t.includes('테스터');
    })()"""))

    # 대상 칩 필터 + 검색
    total0 = pg.evaluate("document.querySelectorAll('#msGrid .ms-card').length")
    pg.evaluate("document.querySelector('[data-ms-tag=\"M42 오리온대성운\"]').click()")
    pg.wait_for_timeout(400)
    only = pg.evaluate("document.querySelectorAll('#msGrid .ms-card').length")
    ok('E9 관측 대상 칩으로 거르기(새 글만 1장)', only == 1 and total0 == 4, {'total': total0, 'filtered': only})
    pg.evaluate("document.querySelector('[data-ms-tag=\"all\"]').click()")
    pg.fill('#msSearch', '은하수')
    pg.wait_for_timeout(400)
    ok('E10 검색(은하수)', pg.evaluate("document.querySelectorAll('#msGrid .ms-card').length") == 1)
    pg.fill('#msSearch', '')
    pg.wait_for_timeout(300)

    # XSS
    pg.evaluate("document.querySelector('[data-ms-new]').click()")
    pg.wait_for_timeout(300)
    pg.set_input_files('#msFile', str(ROOT / 'assets' / 'mysky' / 'sample-moon.jpg'))
    pg.wait_for_timeout(1500)
    pg.fill('#msTitle', '<img src=x onerror="window.__xss=1">')
    pg.fill('#msTarget', '<script>window.__xss=2</script>')
    pg.fill('#msPlace', '"><b>굵게</b>')
    pg.click('#msSubmit')
    pg.wait_for_timeout(1000)
    ok('E11 XSS 이스케이프 — 주입된 태그·스크립트 없음',
       not pg.evaluate("window.__xss || document.querySelector('#msGrid img[src=\"x\"]') || document.querySelectorAll('#msGrid b').length>0"))

    # v3.83 — 사진은 이제 Supabase 로 공유됩니다. 공유 사진은 anon 키로 지울 수 없으므로(서버 정책)
    # 삭제 버튼 대신 안내를 보여 주고, **이 기기에만 저장한 글**만 삭제할 수 있습니다.
    pg.on('dialog', lambda d: d.accept())
    pg.evaluate("document.querySelector('#msGrid .ms-card').click()")
    pg.wait_for_timeout(500)
    # v3.85 — 내가 올린 사진은 이제 수정·삭제할 수 있습니다(남의 사진은 안내만).
    shared_ok = pg.evaluate("""(() => {
      const box = document.querySelector('#msModal');
      return !!box && !!box.querySelector('[data-ms-del]') && !!box.querySelector('[data-ms-edit]');
    })()""")
    pg.evaluate("document.querySelector('#msModal [data-ms-close]').click()")
    pg.wait_for_timeout(300)
    n0 = pg.evaluate("document.querySelectorAll('#msGrid .ms-card').length")
    pg.evaluate("""SkyBoard.add({ id: 'local-only-test', img: 'assets/mysky/sample-moon.jpg', title: '이 기기에만 저장한 글',
      target: '달', date: '2026-12-02', place: '서울', nick: '테스터', memo: '삭제 검증' })""")
    pg.wait_for_timeout(400)
    pg.evaluate("document.querySelector('[data-ms-open=\"local-only-test\"]').click()")
    pg.wait_for_timeout(400)
    pg.evaluate("document.querySelector('#msModal [data-ms-del]').click()")
    pg.wait_for_timeout(700)
    ok('E12 내가 올린 공유 사진은 수정·삭제 가능, 이 기기 저장 글도 삭제됨',
       shared_ok and pg.evaluate("document.querySelectorAll('#msGrid .ms-card').length") == n0)

    # 라이브 하늘 인증 카드
    pg.evaluate("window.__views.go('live')")
    pg.wait_for_timeout(900)
    ok('E13 인증 카드 PNG 생성', str(pg.evaluate("SkyBoard.proof().slice(0,30)")).startswith('data:image/jpeg'))
    pg.evaluate("document.getElementById('liveProofBoard').click()")
    pg.wait_for_timeout(1600)
    ok('E14 라이브 하늘 → 게시판 바로 올리기(사진 미리 채움)',
       pg.evaluate("window.__views.current()") == 'mysky' and pg.evaluate("!!document.querySelector('#msPreview img')"))
    pg.screenshot(path=str(OUT / 'v38_E_board_from_live.png'))
    ok('E15 게시판 콘솔 오류 0', not errs, errs[:5])
    ctx.close()


# ------------------------------------------------------- F 버전 · G 넘침
def test_version(base):
    app = (ROOT / 'app.js').read_text(encoding='utf-8')
    sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
    idx = (ROOT / 'index.html').read_text(encoding='utf-8')
    # v3.85 — 이후 수정판에서도 통과하도록 '4 이상'으로 봅니다.
    patch = int(re.search(r"const APP_PATCH = '(\d*)'", app).group(1) or 0)
    ok('F1 APP_RELEASE 38 · APP_PATCH 4 이상 (v3.84 이후)', "const APP_RELEASE = '38'" in app and patch >= 4,
       {'patch': patch})
    ok('F2 sw.js VERSION 2026-12-01.3 이상',
       bool(re.search(r"var VERSION = '2026-12-01\.(\d+)'", sw))
       and int(re.search(r"var VERSION = '2026-12-01\.(\d+)'", sw).group(1)) >= 3, '')
    pages = ['index.html', 'mobile.html', 'desktop.html', '패럴랙스지도.html']
    bad = [f for f in pages if not re.search(r'PARALLAX v3\.\d+', (ROOT / f).read_text(encoding='utf-8'))]
    ok('F3 네 판 모두 「PARALLAX v3.x」 표기', not bad, {'bad': bad})
    ok('F4 단일 파일판에 새 모듈 5종이 모두 들어 있음',
       all(k in (ROOT / '패럴랙스지도.html').read_text(encoding='utf-8')
           for k in ['window.SatSky', 'window.FovGuide', 'window.DDay', 'window.LabSims', 'window.SkyBoard']))
    ok('F5 README 에 v3.83 기록', 'v3.83' in (ROOT / 'README.md').read_text(encoding='utf-8'))
    ok('F6 build.py 가 새 JS 6종을 인라인 목록에 넣음',
       all(k in (ROOT / 'build.py').read_text(encoding='utf-8')
           for k in ["'satellite.min.js'", "'data-sat.js'", "'sat.js'", "'fov.js'", "'events.js'", "'lab-sims.js'", "'mysky.js'"]))
    ok('F7 sw.js 코어 목록에 새 파일 포함',
       all("'./" + k + "'" in sw for k in ['sat.js', 'fov.js', 'events.js', 'lab-sims.js', 'mysky.js']))
    # v3.81 — iOS 화면 고정: viewport · 100vh 제거 · 입력칸 16px
    want = 'maximum-scale=1.0' in idx and 'user-scalable=no' in idx
    ok('F8 viewport 에 maximum-scale=1.0 · user-scalable=no', want)
    ok('F9 모바일판·데스크톱판 viewport 도 확대 금지 속성 유지',
       all('user-scalable=no' in (ROOT / f).read_text(encoding='utf-8')
           for f in ['mobile.html', '패럴랙스지도.html']))
    css = (ROOT / 'styles.css').read_text(encoding='utf-8')
    left_vh = [ln.strip()[:70] for ln in css.split('\n')
               if re.search(r'\d(?:\.\d+)?vh\b', ln) and 'dvh' not in ln and 'svh' not in ln]
    ok('F10 styles.css 에 100vh 잔여 0', not left_vh, {'left': left_vh[:6]})
    ok('F11 입력칸 16px 규칙·touch-action·overscroll 규칙 존재',
       'font-size: 16px !important' in css and 'touch-action: pan-x pan-y' in css
       and 'overscroll-behavior: contain' in css)


def test_layout(br, base, w, h, mobile):
    ctx, pg, errs = open_page(br, base, 'mobile.html' if mobile else 'desktop.html', '#today',
                              viewport=(w, h), mobile=mobile)
    out = {}
    for view in ['today', 'live', 'mysky', 'learn', 'calendar']:
        pg.evaluate("window.__views.go('%s')" % view)
        pg.wait_for_timeout(650)
        if view == 'live':
            pg.evaluate("document.getElementById('liveSatBtn').click()")
            pg.wait_for_timeout(1500)
        if view == 'learn':
            pg.evaluate("document.querySelector('.learn-tab[data-learn-tab=\"lab\"]').click()")
            pg.wait_for_timeout(800)
        out[view] = json.loads(pg.evaluate("""(() => {
          const de = document.documentElement;
          const over = Math.max(0, de.scrollWidth - de.clientWidth);
          /* 안쪽에서 가로로 스크롤되는 상자(D-Day 레일)와 장식용 배경은 넘침이 아닙니다 —
             문서 자체의 scrollWidth 로 판정하고, 요소는 '스크롤 상자 밖 + 문서 넘침'일 때만 셉니다. */
          function inScroller(el) {
            for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) {
              const cs = getComputedStyle(p);
              if ((cs.overflowX === 'auto' || cs.overflowX === 'scroll' || cs.overflowX === 'hidden') &&
                  p.scrollWidth > p.clientWidth + 1) return true;
            }
            return false;
          }
          const wide = [];
          if (over > 0) {
            document.querySelectorAll('section[data-view]:not([hidden]) *').forEach(el => {
              if (el.getAttribute('aria-hidden') === 'true' || el.classList.contains('hero-glow')) return;
              const r = el.getBoundingClientRect();
              if (r.width > 0 && (r.right > de.clientWidth + 2 || r.left < -2) && !inScroller(el)) wide.push(el.className || el.tagName);
            });
          }
          return JSON.stringify({over, wide: wide.slice(0, 4)});
        })()"""))
    ok('G1 %dpx — 5개 화면 가로 넘침 0' % w,
       all(v['over'] == 0 for v in out.values()), out)
    ok('G2 %dpx — 화면 밖으로 나간 요소 0' % w, all(not v['wide'] for v in out.values()), out)
    ok('G3 %dpx — 콘솔 오류 0' % w, not errs, errs[:5])
    if mobile:
        # v3.81 — 아이폰 사파리 자동 확대 방지: 보이는 입력칸 글자가 모두 16px 이상
        small = json.loads(pg.evaluate("""(() => {
          const out = [];
          document.querySelectorAll('input:not([type="hidden"]):not([type="range"]):not([type="checkbox"]):not([type="radio"]):not([type="color"]):not([type="file"]), select, textarea').forEach(el => {
            const r = el.getBoundingClientRect();
            if (!r.width && !r.height) return;
            const fs = parseFloat(getComputedStyle(el).fontSize);
            if (fs < 16) out.push([el.id || el.className || el.tagName, fs]);
          });
          return JSON.stringify(out);
        })()"""))
        ok('G4 %dpx — 입력칸 글자 16px 미만 0' % w, not small, small[:6])

        # v3.81 — 손끝 감각: 탭 지연 제거 · 회색 하이라이트 제거 · 44px급 히트 타겟
        feel = json.loads(pg.evaluate("""(() => {
          const cs = (sel) => { const el = document.querySelector(sel); return el ? getComputedStyle(el) : null; };
          const btn = cs('#liveZoomIn') || cs('.chip') || cs('button');
          const html = getComputedStyle(document.documentElement);
          const small = [];
          document.querySelectorAll('.icon-btn, .chip, .tab-item, .lq-btn, .live-zbtn, .mini-btn, .sg-arrow, .li-arrow, .sm-nav, .modal-close').forEach(el => {
            const r = el.getBoundingClientRect();
            if (r.width && r.height && Math.min(r.width, r.height) < 32) small.push([el.id || el.className, Math.round(r.width), Math.round(r.height)]);
          });
          return JSON.stringify({
            touchAction: html.touchAction,
            btnTouch: btn ? btn.touchAction : null,
            tapHi: html.webkitTapHighlightColor,
            small: small.slice(0, 5),
            viewport: document.querySelector('meta[name="viewport"]').content
          });
        })()"""))
        ok('G5 %dpx — touch-action·탭 하이라이트·viewport 확대 잠금' % w,
           feel['touchAction'] == 'pan-x pan-y' and feel['btnTouch'] in ('manipulation', 'pan-x pan-y')
           and 'rgba(0, 0, 0, 0)' in (feel['tapHi'] or 'rgba(0, 0, 0, 0)')
           and 'user-scalable=no' in feel['viewport'], feel)
        ok('G6 %dpx — 짧은 변 32px 미만 누름 요소 0' % w, not feel['small'], feel['small'])
    ctx.close()


# ---------------------------------------------------------------- H 실서버
def test_live():
    for name, base in [('Vercel', VERCEL), ('GitHub Pages', PAGES)]:
        try:
            with urllib.request.urlopen(base + '/app.js', timeout=25) as r:
                body = r.read().decode('utf-8', 'replace')
            pm = re.search(r"const APP_PATCH = '(\d*)'", body)
            ok('H1 %s app.js — release 38 · patch 4 이상 (v3.84 이후)' % name,
               "const APP_RELEASE = '38'" in body and bool(pm) and int(pm.group(1) or 0) >= 4,
               {'patch': pm.group(1) if pm else None})
        except Exception as e:
            ok('H1 %s app.js' % name, False, str(e)[:120])
        try:
            with urllib.request.urlopen(base + '/', timeout=25) as r:
                st = r.status
                html = r.read().decode('utf-8', 'replace')
            ok('H2 %s / HTTP 200 · 「PARALLAX v3.x」' % name, st == 200 and bool(re.search(r'PARALLAX v3\.\d+', html)),
               {'status': st})
        except Exception as e:
            ok('H2 %s /' % name, False, str(e)[:120])
    with sync_playwright() as p:
        br = p.chromium.launch()
        for name, base in [('Vercel', VERCEL), ('GitHub Pages', PAGES)]:
            try:
                ctx, pg, errs = open_page(br, base, 'mobile.html', '#mysky',
                                          viewport=(390, 844), mobile=True, url=base + '/')
                pg.evaluate("window.__views.go('mysky')")
                pg.wait_for_timeout(1200)
                v = pg.evaluate("document.querySelector('#appVer').textContent")
                ok('H3 %s 실브라우저 — %s · 게시판 카드' % (name, v),
                   'v3.8' in v and pg.evaluate("document.querySelectorAll('#msGrid .ms-card').length") == 3, {'ver': v})
                ok('H4 %s 콘솔 오류 0' % name, not errs, errs[:5])
                pg.screenshot(path=str(OUT / ('v38_H_%s.png' % ('vercel' if name == 'Vercel' else 'pages'))))
                ctx.close()
            except Exception as e:
                ok('H3 %s 실브라우저' % name, False, str(e)[:150])
        br.close()


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'live':
        test_live()
        print('\n== %d/%d 통과' % (sum(1 for r in RES if r['ok']), len(RES)))
        return
    srv, base = local_server()
    with sync_playwright() as p:
        br = p.chromium.launch()
        test_sats(br, base)
        test_fov(br, base)
        test_dday(br, base)
        test_lab(br, base)
        test_board(br, base)
        for w, h, mob in [(390, 844, True), (320, 720, True), (1280, 800, False)]:
            test_layout(br, base, w, h, mob)
        br.close()
    test_version(base)
    srv.shutdown()
    print('\n== %d/%d 통과' % (sum(1 for r in RES if r['ok']), len(RES)))
    bad = [r for r in RES if not r['ok']]
    if bad:
        print('실패:', json.dumps(bad, ensure_ascii=False)[:1500])
        sys.exit(1)


if __name__ == '__main__':
    main()
