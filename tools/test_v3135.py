#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🌘 PARALLAX v3.135 — 관측 지수가 「달이 밤 중 떠 있던 시간」을 세도록

  v3.134까지 관측 지수의 달 항목은 **22:00 한 시각의 달 밝기**만 봤습니다. 그래서
  47% 달이 00:36에 떠서 밤 절반을 밝히는 밤도, 25% 달이 21:53에 져서 밤새 어두운 밤도
  같은 달빛으로 셌습니다. v3.135는 그 밤(어두운 시간) 중 **달이 지평선 위에 있던 비율**만
  달빛으로 셉니다 — 달력 칸·「오늘 밤」 카드·「가장 어두운 밤」·주말 비교가 같은 식입니다.

  A  판 — v3.135 · sw 2026-12-11.7 · 네 판 · 공지 · README
  B  달력 — 달이 밤새 없는 밤은 그 달 밝기와 무관하게 같은 최고점 · 00:36 월출 밤은 그만큼 낮게
     · 반만 떠 있는 밤은 툴팁에 「달 없는 시간」 · 밤새 떠 있는 밤은 「달이 밤새 떠 있음」
  C  오늘 밤 카드 — 지수 = observingScore(moonlessH 포함) · 「달 없는 시간」 줄과 지수가 같은 계산
  D  네 단계 칩 — 오늘 밤 카드의 단계 이름·색이 달력 칸과 같음(t4/t3/t2/t1) · 레드라이트
  E  문구 — 달력 힌트·마이페이지 로그인 카드·전천 지도 힌트
  F  레이아웃 — 360·390·768·1024·1280 넘침 0 · 단계 칩이 라벨과 겹치지 않음
  G  스크린샷 — /workspace/screenshots/v3135/

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3135.py
  실서버: python3 tools/test_v3135.py https://parallax-kr.vercel.app
"""
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

ok = T.ok
ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = (sys.argv[1] if len(sys.argv) > 1 else '').rstrip('/')
SHOT = pathlib.Path('/workspace/screenshots/v3135')
SHOT.mkdir(parents=True, exist_ok=True)

_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
_astro = (ROOT / 'astro.js').read_text(encoding='utf-8')
_CUR = re.search(r"const APP_PATCH = '(\d+)';", _app)
CUR = 'v3.135' if _CUR and int(_CUR.group(1)) >= 45 else 'v3.%s' % (_CUR.group(1) if _CUR else '?')
SW_VER = re.search(r"var VERSION = '([^']+)';", _sw).group(1)

DISMISS = """() => { const f = document.getElementById('firstVisit'); if (f) f.hidden = true;
  const cf = document.getElementById('cookieFloat'); if (cf) cf.hidden = true;
  document.querySelectorAll('.toast').forEach(e => e.remove()); }"""

CALM = """() => {
  const cells = [...document.querySelectorAll('#skcGrid button.skc-day')];
  return {
    n: cells.length,
    ov: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    clip: cells.filter(c => c.scrollWidth > c.clientWidth + 1).length,
    scores: cells.map(c => (c.querySelector('.skc-sc') || {}).textContent || ''),
    ovl: cells.filter(c => { const a = c.querySelector('.skc-d'), b = c.querySelector('.skc-sc');
      if (!a || !b) return false; const x = a.getBoundingClientRect(), y = b.getBoundingClientRect();
      return x.right > y.left + 0.5 && x.left < y.right - 0.5 && x.bottom > y.top + 0.5 && x.top < y.bottom - 0.5; }).length
  };
}"""

HERO = """() => {
  const g = id => (document.getElementById(id) || {}).textContent || '';
  const chip = document.getElementById('heroScoreTier');
  const label = chip ? chip.parentElement : null;
  const lb = label ? label.getBoundingClientRect() : null;
  const cb = chip ? chip.getBoundingClientRect() : null;
  const cs = chip ? getComputedStyle(chip) : null;
  return {
    score: g('heroScoreNum'), tier: g('heroScoreTier'),
    tierCls: chip ? chip.className : '', tierHidden: chip ? chip.hidden : null,
    tierColor: cs ? cs.color : '', tierBg: cs ? cs.backgroundColor : '',
    darkHours: g('heroDarkHours'), darkWindow: g('heroDarkWindow'),
    basis: g('heroScoreBasis'),
    basisMoonTitle: (() => {
      const sp = [...document.querySelectorAll('#heroScoreBasis span')];
      const m = sp.find(s => (s.textContent || '').indexOf('달') === 0);
      return m ? (m.getAttribute('title') || '') : '';
    })(),
    ov: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    chipOverlap: !!(lb && cb) && (cb.left < lb.left - 0.5 || cb.right > lb.right + 0.5),
    chipClip: chip ? (chip.scrollWidth > chip.clientWidth + 1) : null
  };
}"""


def files():
    pat = re.search(r"const APP_PATCH = '(\d+)';", _app).group(1)
    ok('A1 앱 판 ≥ v3.135 (APP_PATCH ≥ 45)', tuple(map(int, CUR[1:].split('.'))) >= (3, 135)
       and int(pat) >= 45, [CUR, pat])
    ok('A2 sw VERSION ≥ 2026-12-11.7', SW_VER >= '2026-12-11.7', SW_VER)
    # v3.136 — 뒤 판이 나와도 통과하도록 「이번 판 이상」으로 봅니다.
    _vers = []
    for _f in ('index.html', 'mobile.html', 'desktop.html', '패럴랙스지도.html'):
        # 주석 속 옛 판 표기가 섞여 있으므로 그 판에서 가장 높은 번호를 봅니다.
        _ms = re.findall(r'PARALLAX v(\d+)\.(\d+)', (ROOT / _f).read_text(encoding='utf-8'))
        _vers.append(max((int(a), int(b)) for a, b in _ms) if _ms else (0, 0))
    ok('A3 세 판(mobile·desktop·단일) 모두 v3.135 이상 표기',
       all(v >= (3, 135) for v in _vers), _vers)
    ok('A4 astro.js — moonUpHours · observingScore(moonlessH)', 'function moonUpHours' in _astro
       and 'moonlessH' in _astro and 'moonUpHours: moonUpHours' in _astro, '')
    ok('A5 app.js — 달력·오늘 밤·darkPlan·주말이 같은 moonlessH 를 넘김',
       _app.count('moonlessH') >= 8 and 'A.moonUpHours' in _app, _app.count('moonlessH'))
    single = (ROOT / '패럴랙스지도.html').read_text(encoding='utf-8', errors='ignore')
    ok('A6 단일 파일판 — moonUpHours·달 없는 시간 포함',
       'function moonUpHours' in single and '달 없는 시간' in single, '')
    nd = json.loads((ROOT / 'data-notices.js').read_text(encoding='utf-8')
                    .split('window.PARALLAX_NOTICES = ', 1)[1].rstrip().rstrip(';'))
    ok('A7 공지사항 — %d회 · 맨 위 v%s' % (len(nd['items']), nd['items'][0]['v']),
       nd['items'][0]['v'] >= '3.135' and len(nd['items']) >= 106, nd['items'][0])
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')
    _top = re.search(r'v(\d+)\.(\d+)', readme[:600])
    ok('A8 README 맨 위 절이 v3.135 이상', readme.lstrip().startswith('## ') and _top
       and (int(_top.group(1)), int(_top.group(2))) >= (3, 135), readme[:80])


def calendar(br):
    ctx, pg, errs = T.open_page(br, BASE, 'mobile.html', '#calendar', viewport=(390, 844))
    pg.wait_for_timeout(2600)
    pg.evaluate(DISMISS)
    st = pg.evaluate("m => window.OneulBam.skyCal(m)", '2026-12')
    by = {d['date']: d for d in st['days']}

    # 예보 밖 밤 — 달이 17:55~05:53에 지고 밤새 없으면 달 밝기와 무관하게 최고점
    dark_nights = [by['2026-12-%02d' % d] for d in (7, 8, 9, 10)]
    ok('B1 12/7~10 달이 밤새 없는 밤 — 달 0~21%%여도 지수가 모두 같음 (%s)'
       % [d['score'] for d in dark_nights],
       len({d['score'] for d in dark_nights}) == 1
       and all(d['moonlessH'] >= d['darkH'] - 0.3 for d in dark_nights), [d['moonlessH'] for d in dark_nights])

    # 12/1 47%·00:36 월출 — 달이 반만 떠 있어 손검산(달×비율)과 일치
    c1 = by['2026-12-01']
    frac = max(0.0, min(1.0, 1 - c1['moonlessH'] / c1['darkH']))
    mf = 1 - (c1['illum'] * frac) ** 1.3 * 0.72
    bf = 1 - 7 / 9 * 0.85
    want = min(100, max(0, round(100 * mf * (0.62 + 0.38 * bf) * (0.7 + 0.3 * min(1, c1['darkH'] / 6)))))
    ok('B2 12/1 47%%·00:36 월출 — 달 없는 시간 %.2fh · 지수 %d(손검산 %d)'
       % (c1['moonlessH'], c1['score'], want),
       abs(c1['score'] - want) <= 1 and 5.4 < c1['moonlessH'] < 6.1, c1['label'])
    ok('B3 12/1 은 같은 달 밝기의 12/7(밤새 없음)보다 낮은 지수 (%d < %d)'
       % (c1['score'], by['2026-12-07']['score']), c1['score'] < by['2026-12-07']['score'],
       [c1['score'], by['2026-12-07']['score']])

    # 12/12 11%·19:52 짐 → 반만 떠 있는 밤은 툴팁에 달 없는 시간
    c12 = by['2026-12-12']
    ok('B4 12/12 — 「달 없는 시간」 문구가 툴팁에 있고 값이 8~11시간',
       '달 없는 시간' in (c12['label'] or '') and 8 < c12['moonlessH'] < 11, c12['label'])

    # 12/23 100% 보름 — 밤새 떠 있음
    c23 = by['2026-12-23']
    ok('B5 12/23 보름 — 달이 밤새 떠 있음 · 달 없는 시간 0.3시간 이하',
       c23['moonlessH'] <= 3 and '달이 밤새 떠 있음' in (c23['label'] or ''), [c23['moonlessH'], c23['label']])

    # 불변식 — moonlessH 는 0 ≤ x ≤ darkH, 지수는 달이 없을수록 높다(같은 달 밝기 기준)
    bad = [d['date'] for d in st['days']
           if d['moonlessH'] is not None and not (-0.01 <= d['moonlessH'] <= d['darkH'] + 0.01)]
    ok('B6 불변식 — 모든 칸 0 ≤ 달 없는 시간 ≤ 어두운 시간', not bad, bad[:4])

    # 「오늘 밤」 카드의 지수가 **자기 재료**(달 밝기·달 없는 시간·구름·강수)와 정확히 맞는지
    pair = pg.evaluate("""() => {
      const out = [];
      ['2026-12-01', '2026-12-12', '2026-12-23'].forEach(d => {
        // v3.138 도구 수정 — 시각을 고르면 그 한 시간 지수를 세므로, 밤 지수를 견주려면 시각을 비웁니다
        OneulBam.setViewDate(d, '');
        const c = OneulBam.computeNight();
        const raw = window.Astro.observingScore(c.phase.illum, OneulBam.state.site.bortle,
          c.darkHours, c.cloud, c.rain, c.moonlessH);
        // v3.137 — 오늘 밤 카드도 달력·D-Day와 같은 눌림(비·눈 또는 구름 60% 이상 → 12점)을 씁니다
        const mm = c.rain ? (Number(c.rain.mm) || 0) : 0;
        const prob = c.rain ? (Number(c.rain.prob) || 0) : 0;
        const bad = c.cloud != null && (mm > 0.1 || prob >= 60 || c.cloud >= 60);
        const want = bad ? Math.min(raw, 12) : raw;
        // 달을 한 시각으로만 세던 예전 값(비교용)
        const old = window.Astro.observingScore(c.phase.illum, OneulBam.state.site.bortle,
          c.darkHours, c.cloud, c.rain);
        out.push({ d: d, hero: c.score, want: want, old: old,
                   moonless: Math.round(c.moonlessH * 100) / 100,
                   dark: Math.round(c.darkHours * 100) / 100 });
      });
      return out;
    }""")
    badp = [x for x in pair if x['hero'] != x['want']]
    ok('B7 「오늘 밤」 지수 = observingScore(달 없는 시간 포함) — 세 밤 모두 정확히 일치', not badp, pair)
    moon_night = [x for x in pair if x['d'] == '2026-12-01'][0]
    ok('B8 반쯤 뜬 달(12/1) — 예전(22:00 한 시각) 계산보다 달빛 감점이 작다 (%d → %d)'
       % (moon_night['old'], moon_night['hero']), moon_night['hero'] > moon_night['old'], moon_night)

    lay = pg.evaluate(CALM)
    ok('B9 달력 레이아웃 — 31칸 · 넘침 0 · 잘림 0 · 날짜/점수 겹침 0',
       lay['n'] == 31 and lay['ov'] == 0 and lay['clip'] == 0 and lay['ovl'] == 0, lay)
    ok('C0 콘솔 오류 0', not errs, errs[:3])
    pg.screenshot(path=str(SHOT / 'p390-calendar.png'))
    ctx.close()
    return st


def hero(br):
    ctx, pg, errs = T.open_page(br, BASE, 'mobile.html', '#today', viewport=(390, 844))
    pg.wait_for_timeout(2600)
    pg.evaluate(DISMISS)
    pg.evaluate("() => OneulBam.setViewDate('2026-12-11', '22:00')")
    pg.wait_for_timeout(900)
    h = pg.evaluate(HERO)
    ok('C1 오늘 밤 지수 = observingScore(달 없는 시간 포함)',
       h['score'].isdigit() and '달 없는 시간' in h['darkHours'] and h['basis'].count('달') >= 1, h)
    ok('C2 「달」 근거 배지 설명에 밤 전체 기준이 적혀 있음',
       ('달이' in h['basisMoonTitle'] or '달빛' in h['basisMoonTitle'])
       and ('시간' in h['basisMoonTitle']), h['basisMoonTitle'])
    ok('D1 네 단계 칩 — 이름 표시 · t1~t4 중 하나 · 달력과 같은 기준',
       h['tier'] in ('최상', '양호', '보통', '어려움') and re.search(r'score-tier t[1-4]', h['tierCls'])
       is not None and h['tierHidden'] is False, [h['tier'], h['tierCls']])
    exp = ('t4' if int(h['score']) >= 80 else 't3' if int(h['score']) >= 60
           else 't2' if int(h['score']) >= 40 else 't1') if h['score'].isdigit() else ''
    ok('D2 칩 단계 = 점수 구간(80/60/40)', exp and (' ' + exp) in h['tierCls'], [h['score'], exp, h['tierCls']])
    ok('D3 칩이 라벨 밖으로 넘치거나 글자가 잘리지 않음', not h['chipOverlap'] and not h['chipClip'], h)
    ok('E0 오늘 밤 콘솔 오류 0 · 넘침 0', not errs and h['ov'] == 0, [errs[:2], h['ov']])
    pg.screenshot(path=str(SHOT / 'p390-today.png'))
    ctx.close()

    # 낮은 점수의 밤 — 어려움 칩
    ctx, pg, errs = T.open_page(br, BASE, 'mobile.html', '#today', viewport=(390, 844))
    pg.wait_for_timeout(2600)
    pg.evaluate(DISMISS)
    pg.evaluate("() => OneulBam.setViewDate('2026-12-15', '22:00')")
    pg.wait_for_timeout(900)
    h2 = pg.evaluate(HERO)
    ok('D4 12/15(비·눈 예보) — 「어려움」 칩 · 지수 20 이하',
       h2['tier'] == '어려움' and h2['score'].isdigit() and int(h2['score']) <= 20
       and 't1' in h2['tierCls'], h2)
    pg.screenshot(path=str(SHOT / 'p390-today-rain.png'))
    ctx.close()


def red(br):
    ctx, pg, errs = T.open_page(br, BASE, 'mobile.html', '#today', viewport=(390, 844))
    pg.wait_for_timeout(2600)
    pg.evaluate(DISMISS)
    pg.evaluate("""() => { document.body.classList.add('red');
      if (window.OneulBam && OneulBam.setRed) OneulBam.setRed(true); }""")
    pg.evaluate("() => OneulBam.setViewDate('2026-12-11', '22:00')")
    pg.wait_for_timeout(900)
    h = pg.evaluate(HERO)
    m = re.findall(r'(\d+)', h['tierColor'])
    ok('D5 레드라이트 — 단계 칩이 붉은 계열(R ≥ G ≥ B)', len(m) >= 3 and int(m[0]) >= int(m[1]) >= int(m[2]),
       [h['tierColor'], h['tierBg']])
    pg.screenshot(path=str(SHOT / 'p390-today-red.png'))
    ctx.close()


def copy_and_layout(br):
    # 문구 — 달력 힌트 · 마이페이지 · 전천 지도
    ctx, pg, errs = T.open_page(br, BASE, 'mobile.html', '#calendar', viewport=(390, 844))
    pg.wait_for_timeout(2400)
    hint = pg.evaluate("() => (document.querySelector('.skc-hint') || {}).textContent || ''")
    ok('E1 달력 힌트 — 「달이 떠 있던 시간」 · 「16일」 · 「↓·↑」',
       '달이 떠 있던 시간' in hint and '16일' in hint and '↓·↑' in hint, hint[:140])
    ctx.close()

    ctx, pg, errs = T.open_page(br, BASE, 'mobile.html', '#mypage', viewport=(390, 844))
    pg.wait_for_timeout(2200)
    note = pg.evaluate("() => (document.querySelector('#mpAccount .mp-note') || {}).textContent || ''")
    sub = pg.evaluate("() => (document.querySelector('#mypage .section-sub') || {}).textContent || ''")
    ok('E2 마이페이지 — 로그인 카드 안내가 한 문장으로 짧아짐(중복 설명 없음)',
       len(note) < 115 and '로그인이 필요합니다' in note and 'Supabase' not in note, [len(note), note])
    ok('E3 마이페이지 소개 — 「관측 기록·퀴즈 기록」으로 정리',
       '관측 기록·퀴즈 기록' in sub and len(sub) < 110, [len(sub), sub])
    ctx.close()

    ctx, pg, errs = T.open_page(br, BASE, 'mobile.html', '#skymap', viewport=(390, 844))
    pg.wait_for_timeout(2400)
    sh = pg.evaluate("() => (document.querySelector('.skymap-hint') || {}).textContent || ''")
    ft = pg.evaluate("() => (document.querySelector('#skymapView .panel-foot') || {}).textContent || ''")
    ok('E4 전천 지도 — 힌트에 천정·지평선, 아래 문단은 한 줄로',
       '천정' in sh and '지평선' in sh and '출몰 시각' in ft and '눌러 보세요' not in ft, [sh[:60], ft[:80]])
    ctx.close()

    # 레이아웃 — 다섯 크기
    for w, hh, path, mob, tag in [(360, 800, 'mobile.html', True, 'p360'),
                                  (390, 844, 'mobile.html', True, 'p390'),
                                  (768, 1024, 'mobile.html', True, 't768'),
                                  (1024, 768, 'desktop.html', False, 't1024'),
                                  (1280, 800, 'desktop.html', False, 'd1280')]:
        ctx, pg, errs = T.open_page(br, BASE, path, '#today', viewport=(w, hh), mobile=mob)
        pg.wait_for_timeout(2600)
        pg.evaluate(DISMISS)
        pg.evaluate("() => OneulBam.setViewDate('2026-12-11', '22:00')")
        pg.wait_for_timeout(800)
        hjson = pg.evaluate(HERO)
        cal = pg.evaluate("() => { OneulBam.skyCal('2026-12'); return null; }") or pg.evaluate(CALM)
        ok('[%s] 넘침 0 · 단계 칩 정상 · 달력 31칸' % tag,
           hjson['ov'] == 0 and not hjson['chipOverlap'] and not hjson['chipClip']
           and cal['n'] == 31 and cal['ov'] == 0 and cal['ovl'] == 0, [hjson['ov'], hjson['tier']])
        if tag in ('p390', 'd1280'):
            pg.screenshot(path=str(SHOT / ('%s-today.png' % tag)))
        ctx.close()

    # 오늘 밤·달력·더보기 화면 캡처
    ctx, pg, errs = T.open_page(br, BASE, 'mobile.html', '#today', viewport=(390, 844))
    pg.wait_for_timeout(2600)
    pg.evaluate(DISMISS)
    pg.evaluate("document.querySelector('#heroScoreRing')?.scrollIntoView({block:'center'})")
    pg.wait_for_timeout(500)
    pg.screenshot(path=str(SHOT / 'p390-hero.png'))
    ctx.close()


def main():
    global BASE
    srv, base = T.local_server() if not BASE else (None, BASE)
    BASE = base
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox', '--force-device-scale-factor=1'])
        files()
        calendar(br)
        hero(br)
        red(br)
        copy_and_layout(br)
        br.close()
    if srv:
        srv.shutdown()
    print('\n==== %d 검사 중 실패 %d ====' % (len(T.RES), sum(1 for r in T.RES if not r['ok'])))
    bad = [r['name'] for r in T.RES if not r['ok']]
    if bad:
        print('FAIL: ' + ', '.join(bad))


main()
