#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🚀 PARALLAX v3.126 — 2026-12-10 19시 야간 대규모 업데이트

  ① 전천 지도 재생 중 「· 시뮬레이션」이 시계 글자에 이어 붙어 「지금」 칩을 밀어내고
     속도 다이얼과 겹치던 것 (360·390·402·430px · 정방향/역재생)
  ② 도감 「쉬운 순」 → 「관측 쉬운 순」 + 카드마다 「맨눈 · 아주 쉬움」 같은 장비·난이도 배지
  ③ 데스크톱 왼쪽 레일에 「준비 · 기록」 (모바일과 일관성) · 중복 항목 정리
  ④ 라이브 상단 HUD 칩 뒤로 별자리·별 이름표가 깔리던 것

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3126.py
  실서버: python3 tools/test_v3126.py https://parallax-kr.vercel.app
"""
import json
import re
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

ok = T.ok
ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = (sys.argv[1] if len(sys.argv) > 1 else '').rstrip('/')
SHOT = pathlib.Path('/workspace/screenshots/v3126')
SHOT.mkdir(parents=True, exist_ok=True)


def overlap(a, b):
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


DOCK_BOX = """(sel) => {
  const d = document.querySelector(sel + ' .tm-dock') || document.querySelector('.tm-dock');
  if (!d) return null;
  const r = el => { if (!el) return null; const b = el.getBoundingClientRect();
    return [Math.round(b.left), Math.round(b.top), Math.round(b.right), Math.round(b.bottom)]; };
  return {
    dock: r(d), readout: r(d.querySelector('.tm-readout')), clock: r(d.querySelector('[data-tm-clock]')),
    sim: r(d.querySelector('[data-tm-sim]')), simTxt: (d.querySelector('[data-tm-sim]') || {}).textContent,
    simHidden: (d.querySelector('[data-tm-sim]') || {}).hidden,
    quick: r(d.querySelector('.tm-quick')), dial: r(d.querySelector('[data-tm-dial]')),
    chips: [...d.querySelectorAll('.tm-chip')].map(r), play: r(d.querySelector('.tm-play')),
    slide: r(d.querySelector('.tm-slide')),
    clockTxt: (d.querySelector('[data-tm-clock]') || {}).textContent || ''
  };
}"""

HUD_CASE = """(a) => {
  LiveSky.setView(a.az, a.alt, a.fov);
  const cv = document.querySelector('#liveCanvas');
  const c = cv.getBoundingClientRect();
  const chips = [...document.querySelectorAll('#liveStage .live-chip, #liveStage .live-deep-chip')].map(el => {
    const q = el.getBoundingClientRect();
    return {x: q.left - c.left, y: q.top - c.top, w: q.width, h: q.height, t: el.textContent.trim().slice(0, 12)};
  });
  const ctx = cv.getContext('2d');
  const labels = LiveSky.conLabels().map(o => Object.assign({}, o, {align: 'center'}))
    .concat(LiveSky.starLabels().map(o => ({name: o.name, x: o.x, y: o.y, align: 'left'})));
  const bad = [];
  for (const l of labels) {
    let f;
    if (l.align === 'center') {
      const size = l.rank === 1 ? 12 : l.rank === 2 ? 10.5 : 9.5;
      f = (l.rank === 1 ? '700 ' : '600 ') + size + 'px system-ui, sans-serif';
    } else f = '600 11px system-ui, sans-serif';
    ctx.font = f;
    const w = ctx.measureText(l.name).width;
    const box = l.align === 'center' ? {x: l.x - w / 2, y: l.y - 9, w: w, h: 13}
                                     : {x: l.x, y: l.y - 9, w: w, h: 13};
    for (const ch of chips) {
      if (box.x < ch.x + ch.w && box.x + box.w > ch.x && box.y < ch.y + ch.h && box.y + box.h > ch.y) {
        bad.push([l.name, ch.t, Math.round(box.x), Math.round(box.y)]);
      }
    }
  }
  return {labels: labels.length, chips: chips.length, bad: bad.slice(0, 4), nbad: bad.length};
}"""


def main():
    global BASE
    srv = None
    if not BASE:
        srv, BASE = T.local_server()
        print('local', BASE)

    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])

        # ---------------------------------------------------------------- A 판·캐시
        ctx, pg, errs = T.open_page(br, BASE, 'mobile.html', '#today', viewport=(390, 844))
        pg.wait_for_timeout(2600)
        ver = pg.evaluate("() => document.querySelector('#appVer') ? document.querySelector('#appVer').textContent.trim() : ''")
        # v3.127 — 판 번호를 박아 두면 배포마다 깨집니다. 「v3.126 이상」+ 형식 검사로 바꿨습니다.
        def _vn(t):
            mm = re.search(r'v3\.(\d+)', t or '')
            return int(mm.group(1)) if mm else -1
        ok('A1 앱 판 v3.126 이상', _vn(ver) >= 126, ver)
        js = pg.evaluate("() => fetch('sw.js').then(r => r.text())")
        sw = (js or '').split("var VERSION = '")[-1].split("'")[0] if js else ''
        ok('A2 서비스 워커 캐시 2026-12-10.6 이상', bool(re.match(r'^20\d\d-\d\d-\d\d\.\d+$', sw)) and sw >= '2026-12-10.6', sw)
        idx = pg.evaluate("() => fetch('index.html').then(r => r.text())")
        m = len(re.findall(r'>PARALLAX v3\.\d+<', idx))
        ok('A3 index.html 정적 판 표기 있음', m >= 1, {'n': m})
        ok('A4 판 4곳 동기화(A1·A3)', _vn(ver) >= 126 and ('>PARALLAX v' + ver.split('v')[-1] + '<') in idx, {'ver': ver, 'n': m})
        single = pg.evaluate("() => fetch('패럴랙스지도.html').then(r => r.status)")
        ok('A5 단일 파일판 응답', single == 200, single)
        ok('A6 콘솔 오류 0', not errs, errs[:2])
        ctx.close()

        # ------------------------------------------------------- B 지도 도크 배치
        for w, h in ((360, 780), (390, 844), (402, 874), (430, 932), (1280, 900)):
            mobile = w < 900
            ctx, pg, errs = T.open_page(br, BASE, 'mobile.html' if mobile else 'desktop.html', '#skymap',
                                        viewport=(w, h), mobile=mobile)
            pg.wait_for_timeout(2400)
            pg.evaluate("() => { ['bwSplash','bwWelcome'].forEach(id => { const e = document.getElementById(id); if (e && e.parentNode) e.remove(); }); }")
            for rev in (False, True):
                if rev:
                    pg.evaluate("() => { const b = document.querySelector('#skymapView [data-tm-dir]'); if (b) b.click(); }")
                    pg.wait_for_timeout(250)
                pg.evaluate("() => { const b = document.querySelector('#skymapView [data-tm-play]'); if (b) b.click(); }")
                pg.wait_for_timeout(1400)
                b = pg.evaluate(DOCK_BOX, '#skymapView')
                tag = '%dpx %s' % (w, '역재생' if rev else '재생')
                if not b:
                    ok('B1 [%s] 도크를 찾음' % tag, False, b)
                    continue
                pairs = [('시계×다이얼', 'clock', 'dial'), ('꼬리표×다이얼', 'sim', 'dial'),
                         ('칩×다이얼', 'quick', 'dial'), ('시계×칩', 'clock', 'quick'),
                         ('꼬리표×칩', 'sim', 'quick')]
                hits = [[nm, b[a], b[c]] for nm, a, c in pairs if b.get(a) and b.get(c) and overlap(b[a], b[c])]
                ok('B1 [%s] 시간 표시·꼬리표·칩·속도 다이얼 겹침 0' % tag, not hits, hits[:2])
                out = [k for k in ('play', 'readout', 'dial', 'slide')
                       if b.get(k) and (b[k][0] < b['dock'][0] - 0.5 or b[k][2] > b['dock'][2] + 0.5)]
                ok('B2 [%s] 도크 밖으로 넘친 칸 0' % tag, not out, out)
                ok('B3 [%s] 꼬리표 = %s' % (tag, '역재생' if rev else '시뮬레이션'),
                   b.get('simTxt') == ('역재생' if rev else '시뮬레이션') and b.get('simHidden') is False, b.get('simTxt'))
                ok('B4 [%s] 시계 글자에 「· 시뮬레이션」 없음' % tag,
                   '시뮬레이션' not in (b.get('clockTxt') or '') and '역재생' not in (b.get('clockTxt') or ''),
                   b.get('clockTxt'))
                pg.evaluate("() => { const b = document.querySelector('#skymapView [data-tm-play]'); if (b) b.click(); }")
                pg.wait_for_timeout(250)
                pg.evaluate("() => { const d = document.querySelector('#skymapView .tm-dock'); if (d) d.scrollIntoView({block:'center'}); }")
                pg.wait_for_timeout(350)
                if w in (390, 402) or (w == 1280 and rev):
                    pg.screenshot(path=str(SHOT / ('dock-%s-%d.png' % ('rev' if rev else 'fwd', w))))
            # 재생을 멈춰도 시뮬레이션 시각에 머무르므로 꼬리표는 남습니다.
            # 「지금」으로 돌아가면 꼬리표가 사라져야 합니다.
            pg.evaluate("() => { const b = document.querySelector('#skymapView [data-tm-now]'); if (b) b.click(); }")
            pg.wait_for_timeout(900)
            b2 = pg.evaluate(DOCK_BOX, '#skymapView')
            ok('B5 [%dpx] 「지금」을 누르면 꼬리표 숨김' % w,
               b2 and b2.get('simHidden') is True and '시뮬레이션' not in (b2.get('clockTxt') or ''),
               b2 and [b2.get('simHidden'), b2.get('clockTxt')])
            ovf = pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
            ok('B6 [%dpx] 가로 넘침 0 · 콘솔 오류 0' % w, ovf == 0 and not errs, {'ovf': ovf, 'errs': errs[:2]})
            ctx.close()

        # ------------------------------------------------------ C 도감 관측 쉬운 순
        for w, h in ((390, 844), (1280, 900)):
            mobile = w < 900
            ctx, pg, errs = T.open_page(br, BASE, 'mobile.html' if mobile else 'desktop.html', '#catalog',
                                        viewport=(w, h), mobile=mobile)
            pg.wait_for_timeout(2800)
            pg.evaluate("() => { ['bwSplash','bwWelcome'].forEach(id => { const e = document.getElementById(id); if (e && e.parentNode) e.remove(); }); }")
            opts = pg.evaluate("() => [...document.querySelectorAll('#sortSelect option')].map(o => o.value + ':' + o.textContent)")
            ok('C1 [%dpx] 정렬 이름 「관측 쉬운 순」' % w, 'diff:관측 쉬운 순' in opts, opts)
            pg.select_option('#sortSelect', 'diff')
            pg.wait_for_timeout(1500)
            r = pg.evaluate("""() => {
              const e = document.querySelector('#ucEase');
              const cards = [...document.querySelectorAll('#catalogGrid .obj-card')];
              const badges = cards.map(c => (c.querySelector('.ease') || {}).textContent || '');
              const lv = badges.map(t => t.indexOf('맨눈') >= 0 ? 1 : t.indexOf('쌍안경') >= 0 ? 2 : t.indexOf('소형') >= 0 ? 3 : t.indexOf('중·대구경') >= 0 ? 4 : 5);
              const sorted = lv.every((v, i) => i === 0 || lv[i-1] <= v);
              const ov = [];
              cards.forEach(c => { const b = c.querySelector('.ease'), g = c.querySelector('.geo-now');
                if (!b) return;
                const rb = b.getBoundingClientRect(), rc = c.getBoundingClientRect();
                if (rb.right > rc.right + 0.5) ov.push([b.textContent, Math.round(rb.right), Math.round(rc.right)]);
                if (g) { const rg = g.getBoundingClientRect();
                  if (rb.right > rg.left + 0.5 && rb.left < rg.right && rb.bottom > rg.top && rb.top < rg.bottom) ov.push(['겹침', b.textContent]); } });
              return {ease: e ? !e.hidden : null, n: cards.length, badge: badges[0], none: badges.filter(x => !x).length,
                      sorted, ov: ov.slice(0, 4), count: (document.querySelector('#catalogCount') || {}).textContent};
            }""")
            ok('C2 [%dpx] 정렬하면 장비 안내줄이 보임' % w, r['ease'] is True, r['ease'])
            ok('C3 [%dpx] 카드 %d장 모두 배지' % (w, r['n']), r['none'] == 0 and r['n'] > 0, r['none'])
            ok('C4 [%dpx] 첫 배지 = 「맨눈 · 아주 쉬움」' % w, r['badge'].strip() == '맨눈 · 아주 쉬움', r['badge'])
            ok('C5 [%dpx] 배지 난이도 오름차순' % w, r['sorted'], r['sorted'])
            ok('C6 [%dpx] 배지가 카드·고도 글자를 침범하지 않음' % w, not r['ov'], r['ov'])
            ok('C7 [%dpx] 수 표기 「관측 쉬운 순」' % w, '관측 쉬운 순' in (r['count'] or ''), r['count'])
            if w == 390:
                pg.screenshot(path=str(SHOT / 'catalog-ease-390.png'))
            pg.select_option('#sortSelect', 'mess')
            pg.wait_for_timeout(900)
            hidden = pg.evaluate("() => (document.querySelector('#ucEase') || {}).hidden")
            ok('C8 [%dpx] 다른 정렬에서는 안내줄 숨김' % w, hidden is True, hidden)
            ovf = pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
            ok('C9 [%dpx] 가로 넘침 0 · 콘솔 오류 0' % w, ovf == 0 and not errs, {'ovf': ovf, 'errs': errs[:2]})
            ctx.close()

        # --------------------------------------------------------- D 데스크톱 레일
        ctx, pg, errs = T.open_page(br, BASE, 'desktop.html', '#today', viewport=(1280, 900), mobile=False)
        pg.wait_for_timeout(2600)
        items = pg.evaluate("() => [...document.querySelectorAll('#appSide .as-item')].map(b => b.textContent.replace(/\\s+/g,' ').trim())")
        ok('D1 레일에 「준비 · 기록」', any('준비 · 기록' in x for x in items), [x for x in items if '준비' in x])
        dup = [x for x in items if x.count('자료관') > 1 or x.count('내가 찍은 하늘') > 1 or x.count('공유 게시판') > 1]
        ok('D2 레일 중복 항목 0', not dup, dup)
        pg.evaluate("() => { const b = [...document.querySelectorAll('#appSide .as-item')].find(x => x.textContent.indexOf('준비') >= 0); if (b) b.click(); }")
        pg.wait_for_timeout(1500)
        st = pg.evaluate("() => ({h: location.hash, s: document.documentElement.dataset.screen})")
        ok('D3 레일 클릭 → #plan 화면', st['h'] == '#plan' and st['s'] == 'plan', st)
        pg.screenshot(path=str(SHOT / 'rail-plan-1280.png'))
        ok('D4 콘솔 오류 0', not errs, errs[:2])
        ctx.close()

        # ------------------------------------------------------------ E 라이브 HUD
        for w, h, mobile in ((390, 844, True), (1280, 900, False)):
            ctx, pg, errs = T.open_page(br, BASE, 'mobile.html' if mobile else 'desktop.html', '#live',
                                        viewport=(w, h), mobile=mobile)
            pg.wait_for_timeout(3000)
            pg.evaluate("() => { ['bwSplash','bwWelcome'].forEach(id => { const e = document.getElementById(id); if (e && e.parentNode) e.remove(); }); }")
            pg.wait_for_function("() => window.OneulBam && typeof OneulBam.setViewDate === 'function'")
            pg.evaluate("() => { const d = new Date(); const ds = d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0'); OneulBam.setViewDate(ds, '22:30'); }")
            pg.wait_for_timeout(1800)
            worst, seen = 0, 0
            for alt in (20, 45, 70):
                for k in range(0, 24):
                    r = pg.evaluate(HUD_CASE, {'az': k * 15, 'alt': alt, 'fov': 65})
                    seen += r['labels']
                    worst = max(worst, r['nbad'])
                    if r['nbad']:
                        ok('E1 [%dpx] %d°/%d° 칩 뒤 이름표 0' % (w, k * 15, alt), False, r['bad'])
            ok('E1 [%dpx] 24방위 × 3고도 — HUD 칩 뒤 이름표 0' % w, worst == 0, {'worst': worst, 'labels': seen})
            pg.evaluate("() => { LiveSky.setView(167, 53, 65); }")
            pg.wait_for_timeout(500)
            pg.screenshot(path=str(SHOT / ('live-hud-%d.png' % w)))
            ok('E2 [%dpx] 콘솔 오류 0' % w, not errs, errs[:2])
            ctx.close()

        br.close()
    if srv:
        srv.shutdown()

    bad = [r for r in T.RES if not r['ok']]
    print('\n==== %d/%d 통과 ====' % (len(T.RES) - len(bad), len(T.RES)))
    for r in bad:
        print('FAIL', r['name'], json.dumps(r['detail'], ensure_ascii=False)[:300])
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
