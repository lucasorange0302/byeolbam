#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🌌 별너울 v3.93 — 별자리 선을 스텔라리움 기본 서양식(modern)으로 · 라이브 하늘 별자리 이름 표시

남현님 제보(2026-12-02 08:20 KST)
  ① 「스텔라리움이랑 너랑 별자리 모양이 다르고」 — 큰부리새자리로 확인
  ② 「너는 이름이 안 보여」

이번 회차
  ① 별자리 연결선 — Stellarium `skycultures/modern/index.json`(기본 서양식)으로 다시 생성.
     예전엔 신규 IAU 스틱 피겨(modern_iau). 큰부리새자리(Tuc)가 여섯 별의 고리 →
     스텔라리움과 같은 두 줄([[α,γ,1599],[γ,ζ]])이 됩니다. 88종 695개 선분 전부 대조.
  ② 라이브 하늘 이름 — rank 3 는 FOV 70° 초과에서 전부 숨기고(88종의 42종), 화면 일부만 걸친
     별자리는 frac<0.34 면 빼고, 화면 밖 이름 자리가 개수를 잡아먹던 것을 고쳤습니다.
     지평선 아래 하늘(큰부리새자리·센타우루스)을 내려다볼 때도 이름이 뜹니다.
  ③ 이름 개수 45/32/22 · 뷰포트 안일 때만 그림 · 겹치면 16·30px 비켜 놓기.
  ④ 전천 지도 이름 상한 24→36 · rank 3 10→24.
  ⑤ 버전 — APP_RELEASE 39 / APP_PATCH 5 · 네 판 v3.95 · sw 2026-12-03.2 · README 39.5 (이후 판에서 버전 문자열만 맞춤)

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v393.py
  실서버: python3 tools/test_v393.py https://parallax-kr.vercel.app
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
SHOTS = pathlib.Path('/workspace/screenshots/v393')
SHOTS.mkdir(parents=True, exist_ok=True)

# 스텔라리움 기본 서양식 자료 — 생성기가 쓴 그 파일
STELL = json.loads((ROOT / 'tools' / 'source' / 'stellarium-modern.json').read_text(encoding='utf-8'))
SEGS = {c['id'].split()[-1]: sum(len(l) - 1 for l in c['lines']) for c in STELL['constellations']}

# 화면을 옮기는 JS — 적경·적위(또는 방위·고도)로 라이브 시선을 옮기고 그 프레임의 이름 목록을 받습니다
SET_RADEC = """([raH, decD, fov]) => {
  const s = OneulBam.state;
  const jd = (s.last || OneulBam.computeNight()).jd;
  const h = Astro.equatorialToHorizontal(raH, decD, s.site.lat, s.site.lon, jd);
  LiveSky.setView(h.az, h.alt, fov);
  return JSON.stringify({az: +h.az.toFixed(2), alt: +h.alt.toFixed(2), fov: LiveSky.fov(),
    w: OneulBam.live.w, h: OneulBam.live.h, labels: LiveSky.conLabels()});
}"""

SET_AZALT = """([az, alt, fov]) => {
  LiveSky.setView(az, alt, fov);
  return JSON.stringify({az: az, alt: alt, fov: LiveSky.fov(),
    w: OneulBam.live.w, h: OneulBam.live.h, labels: LiveSky.conLabels()});
}"""


def con_of(pg, abbr):
    return json.loads(pg.evaluate("""(abbr) => {
      const c = window.SKY_DATA.constellations.find(o => o.abbr === abbr);
      const st = window.SKY_DATA.stars;
      return JSON.stringify({abbr: c.abbr, name: c.name, rank: c.rank, raH: c.raH, decD: c.decD,
        segs: c.lines.length, stars: c.lines.map(p => p.map(i => st[i] ? st[i][0] : null))});
    }""", abbr))


# ============================================================== A 별자리 선(스텔라리움 modern)
def part_a(br, base):
    ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#live', viewport=(390, 844))

    tuc = con_of(pg, 'Tuc')
    ok('A1 큰부리새자리(Tuc) — 스텔라리움과 같은 두 줄(선분 3개)',
       tuc['segs'] == SEGS['Tuc'] == 3, {'segs': tuc['segs'], 'want': SEGS['Tuc']})
    flat = [n for pair in tuc['stars'] for n in pair]
    ok('A2 큰부리새자리 — α·γ·ζ·β1 네 별의 「ㄱ」자 두 줄 (modern_iau 여섯 별 고리 아님)',
       sorted(set(flat)) == sorted(['α Tuc', 'γ Tuc', 'ζ Tuc', 'β1 Tuc']) and tuc['segs'] == 3,
       {'stars': sorted(set(flat))})
    ok('A3 큰부리새자리 — 이름·중요도(rank 3) 그대로',
       tuc['name'] == '큰부리새자리' and tuc['rank'] == 3, tuc['name'] + ' rank ' + str(tuc['rank']))

    # 88종 전부 — 스텔라리움 modern 의 선분 수와 하나씩 대조 (별이 빠지면 개수가 달라집니다)
    allsegs = json.loads(pg.evaluate("""() => JSON.stringify(window.SKY_DATA.constellations.map(c => [c.abbr, c.lines.length]))"""))
    got = dict(allsegs)
    ok('A4 별자리 88종 — 선분 수가 스텔라리움 modern 과 전부 같다(총 %d개)' % sum(SEGS.values()),
       len(got) == 88 and all(got.get(k) == v for k, v in SEGS.items()),
       {'n': len(got), 'diff': [(k, v, got.get(k)) for k, v in SEGS.items() if got.get(k) != v][:6]})

    # 대표 별자리 모양 — 큰곰(북두칠성 국자+몸통), 오리온(모래시계)이 스텔라리움과 같은 별로 이어졌는지
    uma = con_of(pg, 'UMa')
    ok('A5 큰곰자리 — 스텔라리움 modern 선분 %d개 그대로' % SEGS['UMa'],
       uma['segs'] == SEGS['UMa'], {'segs': uma['segs'], 'want': SEGS['UMa']})
    ori = con_of(pg, 'Ori')
    ori_names = [n for pair in ori['stars'] for n in pair]
    ok('A6 오리온자리 — 베텔게우스·리겔·알니타크·민타카가 같은 그림으로',
       ori['segs'] == SEGS['Ori'] and {'베텔게우스', '리겔', '알니타크', '민타카'} <= set(ori_names),
       {'segs': ori['segs'], 'want': SEGS['Ori'], 'has': sorted(set(ori_names))[:8]})

    # 데이터 무결성 — 별 이름을 그대로 이어받았고(앱이 이름으로 찾는 별), 중복·빈 이름 0
    st = json.loads(pg.evaluate("""() => {
      const names = window.SKY_DATA.stars.map(s => s[0]);
      const want = ['시리우스','베텔게우스','베가','아르크투루스','카펠라','안타레스','알타이르','폴룩스',
        '폴라리스','알데바란','프로키온','포말하우트','카스토르','미라크','카노푸스','아케르나르','리겔','데네브'];
      return JSON.stringify({n: names.length, missing: want.filter(w => !names.includes(w)),
        dup: names.length - new Set(names).size, empty: names.filter(x => !x || !x.trim()).length});
    }"""))
    ok('A7 별 목록 — 1,665개 · 앱이 이름으로 찾는 밝은 별 18개 이름 그대로 (중복·빈 이름 0)',
       st['n'] >= 1660 and not st['missing'] and st['dup'] == 0 and st['empty'] == 0, st)

    # 관측지·메타 등 나머지 데이터가 살아 있는지 (생성기가 별·별자리 블록만 다시 씁니다)
    meta = json.loads(pg.evaluate("""() => JSON.stringify({sites: (window.SKY_DATA.sites || []).length,
      locations: (window.SKY_DATA.locations || []).length, catalog: (window.SKY_DATA.catalog || []).length,
      version: window.SKY_DATA.meta.version, events: (window.SKY_DATA.events || []).length,
      glossary: (window.SKY_DATA.glossary || []).length})"""))
    ok('A8 데이터 나머지 그대로 — 관측지·명소·도감·이벤트·용어·메타', meta['sites'] >= 30 and meta['locations'] >= 20
       and meta['catalog'] >= 40 and meta['events'] > 10 and meta['glossary'] > 10 and bool(meta['version']), meta)
    ok('A9 데이터 재생성 후 콘솔 오류 0', not errs, errs[:4])
    ctx.close()


# ============================================================== B 라이브 하늘 별자리 이름
def part_b(br, base):
    ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#live', viewport=(390, 844))

    # 큰부리새자리는 한국(서울 기본 관측지)에서 늘 지평선 아래 — 발밑 하늘을 내려다봐야 보입니다
    below = json.loads(pg.evaluate(SET_RADEC, [23.2, -64, 65]))
    ok('B1 큰부리새자리 중심 — 지평선 아래(고도 < 0) 하늘이다', below['alt'] < -10, round(below['alt'], 1))
    names65 = {o['abbr']: o for o in below['labels']}
    ok('B2 FOV 65° · 지평선 아래 남쪽 — 「큰부리새자리」 이름이 그려진다',
       'Tuc' in names65 and names65['Tuc']['name'] == '큰부리새자리',
       {'n': len(names65), 'tuc': names65.get('Tuc')})

    up85 = json.loads(pg.evaluate(SET_RADEC, [23.2, -64, 85]))
    names85 = {o['abbr']: o for o in up85['labels']}
    ok('B3 FOV 85° — rank 3(큰부리새자리 포함) 이름이 계속 보인다(예전엔 70° 넘으면 전부 숨김)',
       'Tuc' in names85, {'n': len(names85), 'names': sorted(names85)[:12]})
    rank3_85 = [o for o in up85['labels'] if o['rank'] == 3]
    ok('B4 FOV 85° — rank 3 이름이 여러 개(2개 이상) 나온다', len(rank3_85) >= 2,
       [o['abbr'] for o in rank3_85])

    wide = json.loads(pg.evaluate(SET_RADEC, [23.2, -64, 115]))
    ok('B5 FOV 115° — 넓은 시야에서도 이름이 뜬다(예전엔 110° 초과면 0개)',
       len(wide['labels']) >= 5, {'n': len(wide['labels']), 'names': [o['abbr'] for o in wide['labels']][:10]})

    # 화면 밖 좌표에 이름을 찍지 않는다 — 모든 이름 자리가 뷰포트 안
    bad = [o for o in wide['labels'] if not (16 <= o['x'] <= wide['w'] - 16 and 24 <= o['y'] <= wide['h'] - 24)]
    ok('B6 그려진 이름 %d개 — 전부 화면 안(여백 16·24px)' % len(wide['labels']), not bad, bad[:3])

    # 지평선 위(오리온) — 원래 보이던 이름이 그대로 (회귀)
    ori = json.loads(pg.evaluate(SET_RADEC, [5.6, 13, 65]))
    ori_names = {o['abbr'] for o in ori['labels']}
    ok('B7 지평선 위(오리온) FOV 65° — 오리온자리 이름 그대로',
       'Ori' in ori_names and len(ori_names) >= 3, {'n': len(ori_names), 'names': sorted(ori_names)})

    # 이름 표시를 끄면 하나도 안 나온다
    off = json.loads(pg.evaluate("""() => {
      const s = OneulBam.state;
      const jd = (s.last || OneulBam.computeNight()).jd;
      const h = Astro.equatorialToHorizontal(5.6, 13, s.site.lat, s.site.lon, jd);
      OneulBam.live.labels = false;
      LiveSky.setView(h.az, h.alt, 65);
      const n = LiveSky.conLabels().length;
      OneulBam.live.labels = true;
      LiveSky.setView(h.az, h.alt, 65);
      return JSON.stringify({off: n});
    }"""))
    ok('B8 이름 표시를 끄면 별자리 이름 0개 (표시 설정을 존중한다)', off['off'] == 0, off)

    # ── 실제 캔버스 픽셀 — 이름을 켜고 끈 두 프레임의 차이로 「글자가 그려졌다」를 확인합니다.
    # v3.96 — setView 는 다음 프레임에 그리므로, grab 전에 프레임을 기다립니다.
    # (기다리지 않으면 '이름 켠' grab 이 **이전 화면**을 읽어, 시각·프레임 타이밍에 따라 bright 0 으로 실패)
    pix = json.loads(pg.evaluate("""async () => {
      const frame = () => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
      const s = OneulBam.state;
      const jd = (s.last || OneulBam.computeNight()).jd;
      const h = Astro.equatorialToHorizontal(23.2, -64, s.site.lat, s.site.lon, jd);
      /* 화면 가운데 고도 이름(「−60°」)과 겹치지 않게 6° 위를 봅니다 */
      LiveSky.setView(h.az, h.alt + 6, 85);
      await frame();
      const cv = document.getElementById('liveCanvas');
      const c2 = cv.getContext('2d');
      const dpr = cv.width / OneulBam.live.w;
      const tuc = LiveSky.conLabels().find(o => o.abbr === 'Tuc');
      if (!tuc) return JSON.stringify({found: false, n: LiveSky.conLabels().length});
      const grab = (x, y, w, hh) => c2.getImageData(Math.round(x * dpr), Math.round(y * dpr),
        Math.max(1, Math.round(w * dpr)), Math.max(1, Math.round(hh * dpr))).data;
      const halfW = Math.max(28, tuc.name.length * 6), halfH = 10;
      const x = tuc.x - halfW, y = tuc.y - halfH, w = halfW * 2, hh = halfH * 2;
      const on = grab(x, y, w, hh);
      OneulBam.live.labels = false;
      LiveSky.setView(h.az, h.alt + 6, 85);
      await frame();
      const offd = grab(x, y, w, hh);
      OneulBam.live.labels = true;
      LiveSky.setView(h.az, h.alt + 6, 85);
      await frame();
      /* v3.96 — 「글자가 있다」는 판정을 **켠 프레임이 끈 프레임보다 밝은 픽셀**로 셉니다.
         예전에는 절대 밝기(합 330 초과)를 봤는데, rank 3 이름은 알파 0.78 에 작은 글꼴이라
         절대값이 낮아 시각·글꼴에 따라 늘 실패했습니다(실측: 이름 켬 합 188 · 끔 합 20). */
      let diff = 0, bright = 0, up = 0;
      for (let i = 0; i < on.length; i += 4) {
        const ds = Math.abs(on[i] - offd[i]) + Math.abs(on[i+1] - offd[i+1]) + Math.abs(on[i+2] - offd[i+2]);
        if (ds > 60) diff++;
        if (on[i] + on[i+1] + on[i+2] > 330) bright++;
        if ((on[i] + on[i+1] + on[i+2]) - (offd[i] + offd[i+1] + offd[i+2]) > 60) up++;
      }
      return JSON.stringify({found: true, x: Math.round(tuc.x), y: Math.round(tuc.y),
        halfW: halfW, diff: diff, bright: bright, up: up, total: on.length / 4});
    }"""))
    ok('B9 캔버스 픽셀 — 이름을 켜고 끈 차이가 그 자리에 실제로 있다(글자가 그려졌다)',
       pix.get('found') and pix['diff'] >= 40 and pix['up'] >= 30, pix)

    # 이름이 늘어나도 프레임이 무너지지 않는지 — 그리기 시간(참고값)
    ms = pg.evaluate("""() => { const t0 = performance.now();
        for (let i = 0; i < 30; i++) LiveSky.setView(OneulBam.live.az, OneulBam.live.alt, 65);
        return (performance.now() - t0) / 30; }""")
    ok('B10 라이브 한 프레임 평균 %.1fms — 33ms(30fps) 아래' % ms, ms < 33, round(ms, 1))
    ok('B11 이름 표시 동작 중 콘솔 오류 0', not errs, errs[:4])
    pg.screenshot(path=str(SHOTS / 'live-tuc-390.png'))
    ctx.close()


# ============================================================== C 전천 지도 이름
def part_c(br, base):
    ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#skymap', viewport=(390, 844))
    # v3.95 — 이름 개수는 하늘(시각)에 따라 달라집니다. 밤 22:00 시각으로 고정해 매번 같은 하늘을 잽니다.
    pg.evaluate("() => OneulBam.setViewDate('2026-12-02', '22:00')")
    pg.wait_for_timeout(1200)
    info = json.loads(pg.evaluate("""() => {
      const t = [...document.querySelectorAll('#skyMap .sky-con-name')].map(e => e.textContent);
      const svg = document.querySelector('#skyMap');
      const vb = (svg.getAttribute('viewBox') || '0 0 0 0').split(/\\s+/).map(Number);
      const out = [...document.querySelectorAll('#skyMap .sky-con-name')].filter(e => {
        const x = +e.getAttribute('x'), y = +e.getAttribute('y');
        return !(vb[0] - 2 <= x && x <= vb[0] + vb[2] + 2 && vb[1] - 2 <= y && y <= vb[1] + vb[3] + 2);
      }).length;
      /* v3.94 — 손으로 고른 7개 이름만 보면 하늘에 따라(시각·계절) 그중 몇 개가 뜨는지가 달라져
         실제 코드는 그대로인데도 검사가 실패했습니다(12:00 실행에서 2개). 데이터의 rank 3 전체와
         견주도록 바꿉니다. */
      const r3 = new Set((window.SKY_DATA ? SKY_DATA.constellations : []).filter(c => c.rank === 3).map(c => c.name));
      return JSON.stringify({n: t.length, rank3: t.filter(x => r3.has(x)), r3total: r3.size, out: out});
    }"""))
    ok('C1 전천 지도 — 별자리 이름 24개 이상 (예전 상한 24 · rank 3 은 10개에서 끊김)',
       info['n'] >= 24, {'n': info['n']})
    ok('C2 전천 지도 — rank 3(작은 별자리) 이름이 여러 개 나온다', len(info['rank3']) >= 4,
       {'rank3': info['rank3'], 'of': info.get('r3total')})
    ok('C3 전천 지도 — 도형 밖으로 나간 이름 0개', info['out'] == 0, info['out'])
    ok('C4 전천 지도 콘솔 오류 0', not errs, errs[:4])
    pg.screenshot(path=str(SHOTS / 'skymap-390.png'))
    ctx.close()


# ============================================================== D 코드·버전
def part_d():
    app = (ROOT / 'app.js').read_text(encoding='utf-8')
    sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
    rd = (ROOT / 'README.md').read_text(encoding='utf-8')
    html = (ROOT / 'index.html').read_text(encoding='utf-8')
    gen = (ROOT / 'tools' / 'gen_sky_data.py').read_text(encoding='utf-8')

    ok('D1 gen_sky_data.py — Stellarium 기본 서양식(skycultures/modern)을 쓴다',
       'skycultures/modern/index.json' in gen and 'skycultures/modern_iau' not in gen, '')
    ok('D2 gen_sky_data.py — 기존 한국어 이름 이어받기(5칸 저장 형식)', '기존 이름 %d개 이어받기' in gen, '')
    ok('D3 app.js — 검증용 conLabels() · 뷰포트 안에서만 그리기 · rank 제한 삭제',
       'conLabels: function ()' in app and 'live.conLabels = []' in app
       and 'it.con.rank === 3 && fovDeg > 70' not in app and 'const maxLabels = fovDeg <= 45 ? 45' in app, '')
    ok('D4 app.js — 지평선 아래 이름 자리도 투영(projectVec) · 화면 밖이면 선분 중심',
       'const lp = projectVec(lh.e, lh.n, lh.u, 0);' in app and 'if (!lp && !n) return;' in app, '')

    pm = re.search(r"const APP_PATCH = '(\d*)'", app)
    ok('D5 APP_RELEASE 39 · APP_PATCH 8 (v3.98)', "const APP_RELEASE = '39'" in app
       and bool(pm) and pm.group(1) == '8', {'patch': pm.group(1) if pm else None})
    ok('D6 화면 표기 — 「별너울 v3.98」', '별너울 v3.98' in html and '별너울 v3.97' not in html, '')
    ok('D7 sw.js 캐시 2026-12-03.2', "var VERSION = '2026-12-03.2'" in sw, '')
    ok('D8 README 39.4 절', '## 2026-12-02 업데이트 (39.4)' in rd, '')
    for name, label in (('mobile.html', '모바일판'), ('desktop.html', '데스크톱판'),
                        ('별너울지도.html', '단일 파일판')):
        doc = (ROOT / name).read_text(encoding='utf-8')
        ok('D9 %s — v3.97' % label, '별너울 v3.98' in doc, '')


# ============================================================== E 화면·스크린샷
def part_e(br, base):
    for w, h, tag in ((320, 720, '320'), (390, 844, '390'), (1280, 800, '1280')):
        mobile = w < 800
        ctx, pg, errs = T.open_page(br, base, 'mobile.html' if mobile else 'desktop.html', '#live',
                                    viewport=(w, h), mobile=mobile)
        out = json.loads(pg.evaluate(SET_RADEC, [23.2, -64, 75]))
        names = {o['abbr'] for o in out['labels']}
        ok('E1 %s — 지평선 아래 큰부리새자리 이름이 뜬다' % tag, 'Tuc' in names,
           {'n': len(names), 'names': sorted(names)[:8]})
        ov = pg.evaluate("() => { const d = document.documentElement; return {sw: d.scrollWidth, cw: d.clientWidth}; }")
        ok('E2 %s — 가로 넘침 0' % tag, ov['sw'] <= ov['cw'] + 1, ov)
        ok('E3 %s — 콘솔 오류 0' % tag, not errs, errs[:4])
        pg.screenshot(path=str(SHOTS / ('live-tuc-%s.png' % tag)))
        ctx.close()


# ============================================================== F 실서버
def part_f(base):
    for host, label in ((T.VERCEL, 'Vercel'), (T.PAGES, 'GitHub Pages')):
        for path in ('/mobile.html', '/desktop.html'):
            try:
                body = urllib.request.urlopen(host + path, timeout=30).read().decode('utf-8', 'ignore')
            except Exception as e:
                ok('F %s %s 응답' % (label, path), False, str(e)[:120])
                continue
            ok('F %s %s — v3.97 서빙' % (label, path), '별너울 v3.98' in body, host + path)
        try:
            js = urllib.request.urlopen(host + '/app.js', timeout=30).read().decode('utf-8', 'ignore')
            ok('F %s app.js — 39/4 · conLabels' % label,
               "const APP_RELEASE = '39'" in js and "const APP_PATCH = '7'" in js
               and 'conLabels: function ()' in js, host)
        except Exception as e:
            ok('F %s app.js 응답' % label, False, str(e)[:120])
        try:
            dj = urllib.request.urlopen(host + '/data.js', timeout=30).read().decode('utf-8', 'ignore')
            tuc = re.search(r"abbr: 'Tuc'.*?lines: \[(.*?)\] \},", dj, re.S)
            ok('F %s data.js — 큰부리새자리 두 줄(선분 3개)' % label,
               bool(tuc) and tuc.group(1).count('[') == 3, tuc.group(1)[:60] if tuc else None)
        except Exception as e:
            ok('F %s data.js 응답' % label, False, str(e)[:120])
        try:
            swb = urllib.request.urlopen(host + '/sw.js', timeout=30).read().decode('utf-8', 'ignore')
            ok('F %s sw.js — 2026-12-03.2' % label, "var VERSION = '2026-12-03.2'" in swb, host)
        except Exception as e:
            ok('F %s sw.js 응답' % label, False, str(e)[:120])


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
        part_e(br, base)
        br.close()
    part_d()
    if only:
        part_f(base)
    if srv:
        srv.shutdown()
    n_ok = sum(1 for r in T.RES if r['ok'])
    print('\n== v3.93 %d/%d 통과 ==' % (n_ok, len(T.RES)))
    bad = [r for r in T.RES if not r['ok']]
    for r in bad[:20]:
        print('FAILED: ' + r['name'] + ' :: ' + json.dumps(r['detail'], ensure_ascii=False)[:300])
    return 0 if not bad else 1


if __name__ == '__main__':
    sys.exit(main())
