#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🚀 PARALLAX v3.129 — 2026-12-11 00시 야간 대규모 업데이트

  A  판·캐시 — v3.129 · sw 2026-12-11.1 · 네 판 + 단일 파일판
  B  라이브 하늘 「지금 볼 수 있는 것」 — 지평선 위 대상만 · 쉬운 것부터(달 → 유성우 → 행성 →
     성운·성단) · 방위·고도가 같은 시각 하늘과 일치 · 누르면 그 천체로 시선·찾기 안내 ·
     폰에서는 조작 시트가 접힘 · 낮에는 낮 안내 · 레드라이트 색
  C  디자인 다듬기 — 넓은 화면 라이브 무대가 조작 열 높이를 따라 커짐(빈 도크 판 제거) ·
     1150px 이하 데스크톱은 16:9 그대로 · 도움말 문구 짧게
  D  설명서 — 「라이브 15」 · 새 항목
  E  넘침·콘솔 오류 (360·390·768·1280 · 라이브 + 조작 시트)

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3129.py
  실서버: python3 tools/test_v3129.py https://parallax-kr.vercel.app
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
_srv = None
if not BASE:
    _srv, BASE = T.local_server()
SHOT = pathlib.Path('/workspace/screenshots/v3129')
SHOT.mkdir(parents=True, exist_ok=True)

CHIPS = """() => [...document.querySelectorAll('#liveBestRow .lb-chip')].map(b => ({
  id: b.dataset.lb, text: b.textContent.trim(), on: b.classList.contains('is-on'),
  color: (function () { const e = b.querySelector('b'); return e ? getComputedStyle(e).color : null; })(),
  box: (function (r) { return [Math.round(r.width), Math.round(r.height)]; })(b.getBoundingClientRect())
}))"""

# 화면과 **같은 시각**의 하늘을 따로 계산해 칩의 방위·고도와 맞춰 봅니다.
VERIFY = """() => {
  const st = OneulBam.state, c = st.last;
  const jd = c.jd, lat = st.site.lat, lon = st.site.lon;
  const sunAlt = Astro.equatorialToHorizontal(c.sun.raH, c.sun.decD, lat, lon, jd).alt;
  const rows = (OneulBam.liveBest() || []).map(p => {
    const o = (window.SKY_DATA.catalog || []).find(x => x.id === p.id) || {};
    let raH = o.raH, decD = o.decD;
    if (o.dynamic === 'moon') { const m = Astro.moonPos(jd); raH = m.raH; decD = m.decD; }
    else if (o.dynamic && o.dynamic !== 'sun') { const q = Astro.planetPos(o.dynamic, jd); raH = q.raH; decD = q.decD; }
    const h = Astro.equatorialToHorizontal(raH, decD, lat, lon, jd);
    return { id: p.id, name: o.name, group: o.group || (o.dynamic ? 'planet' : 'dso'),
             type: o.type, alt: h.alt, az: h.az, mag: o.mag };
  });
  return { sunAlt: sunAlt, rows: rows, follow: st.follow, jd: jd };
}"""

DIRS = ['북', '북동', '동', '남동', '남', '남서', '서', '북서']


def dir_of(az):
    return DIRS[int(round((az % 360) / 45)) % 8]


def open_sheet(pg):
    st = pg.evaluate("() => document.querySelector('#live .live-panel').classList.contains('is-controls-open')")
    if not st:
        pg.click('#liveToolsBtn')
        pg.wait_for_timeout(600)


def set_clock(pg, hhmm):
    pg.evaluate("""(v) => { const t = document.getElementById('timeInput'); t.value = v;
      t.dispatchEvent(new Event('change', {bubbles: true})); }""", hhmm)
    pg.wait_for_timeout(1400)


def run(base):
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox', '--force-device-scale-factor=1'])

        # ---------------------------------------------------------------- A 판
        app = (ROOT / 'app.js').read_text(encoding='utf-8')
        rel = int(re.search(r"const APP_RELEASE = '(\d+)'", app).group(1))
        pat = int(re.search(r"const APP_PATCH = '(\d*)'", app).group(1) or 0)
        ok('A1 app.js 판 — v%d.%d (v3.129 이상)' % (rel // 10, (rel % 10) * 10 + pat),
           (rel // 10, (rel % 10) * 10 + pat) >= (3, 129), [rel, pat])
        sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
        _swv = (re.search(r"VERSION = '([^']+)'", sw) or [None, ''])[1]
        ok('A2 sw.js 캐시 — %s (2026-12-11.1 이상)' % _swv, _swv >= '2026-12-11.1',
           re.findall(r"VERSION = '[^']+'", sw))
        for page in ('index.html', 'mobile.html', 'desktop.html', '패럴랙스지도.html'):
            src = (ROOT / page).read_text(encoding='utf-8', errors='ignore')
            ok('A3 %s — v3.129 이상 표기' % page,
               max([int(x) for x in re.findall(r'PARALLAX v3\.(\d+)', src)] or [0]) >= 129,
               re.findall(r'PARALLAX v3\.\d+', src)[:2])
        single = (ROOT / '패럴랙스지도.html').read_text(encoding='utf-8', errors='ignore')
        ok('A4 단일 파일판에 「지금 볼 수 있는 것」 포함',
           'id="liveBest"' in single and 'liveBestPicks' in single, '')

        # ------------------------------------------------- B 지금 볼 수 있는 것
        ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#live', viewport=(390, 844), mobile=True)
        pg.wait_for_timeout(3200)
        open_sheet(pg)
        chips = pg.evaluate(CHIPS)
        v = pg.evaluate(VERIFY)
        ok('B1 지금 볼 수 있는 것 — 칩 %d개 (1~4)' % len(chips), 1 <= len(chips) <= 4,
           {'note': pg.evaluate("() => document.getElementById('liveBestNote').textContent"),
            'chips': [c['text'] for c in chips]})
        ok('B1b 밤 시각 — 낮 안내가 아니라 대상 목록', v['sunAlt'] < -6 and len(chips) >= 1,
           {'sunAlt': round(v['sunAlt'], 1)})

        # B2 방위·고도가 같은 시각 하늘과 일치
        bad = []
        # v3.142 — 후보 rows 가 칩 수(최대 4)보다 많을 수 있어, 실제로 그려진 칩만 봅니다.
        for i, c in enumerate(chips):
            if i >= len(v['rows']):
                bad.append({'chip': c['text'], 'row': None})
                continue
            r = v['rows'][i]
            if r['group'] == 'meteor':
                continue          # 유성우 칩은 방위 대신 「극대 D-n」을 적습니다
            want_txt = dir_of(r['az']) + ' ' + str(int(round(r['alt']))) + '°'
            if want_txt not in c['text']:
                bad.append({'id': r['id'], 'want': want_txt, 'chip': c['text']})
        ok('B2 칩의 방위·고도 = 같은 시각 하늘 계산값', not bad, bad[:3])

        # B3 지평선 위 + 종류별 문턱
        wrong = []
        for r in v['rows']:
            need = {'moon': 5, 'meteor': 20, 'planet': 8, 'dso': 15}.get(r['group'], 15)
            if r['alt'] < need - 0.01:
                wrong.append([r['id'], r['group'], round(r['alt'], 1), need])
        ok('B3 모두 지평선 위(달 5°·유성우 20°·행성 8°·성운·성단 15°)', not wrong, wrong)

        # B4 순서 — 달 → 유성우 → 행성 → 성운·성단
        rank = {'moon': 0, 'meteor': 1, 'planet': 2, 'dso': 3}
        groups = [rank.get(r['group'], 9) for r in v['rows']]
        ok('B4 쉬운 것부터 — %s' % ' → '.join(r['name'] for r in v['rows']),
           all(groups[i] >= groups[i - 1] for i in range(1, len(groups))),
           [r['group'] for r in v['rows']])

        # B5 누르면 그 천체로 시선 + 찾기 안내 + 시트 접힘
        first = v['rows'][0]
        pg.click('#liveBestRow .lb-chip')
        pg.wait_for_timeout(1100)
        after = pg.evaluate("""() => ({ follow: OneulBam.state.follow,
          guide: (function () { const g = document.getElementById('liveGuide');
            return g && !g.hidden ? g.querySelector('#liveGuideName').textContent : null; })(),
          on: [...document.querySelectorAll('#liveBestRow .lb-chip')].map(b => b.classList.contains('is-on')),
          open: document.querySelector('#live .live-panel').classList.contains('is-controls-open') })""")
        ok('B5 「%s」 누르면 그 천체로 시선 + 찾기 안내' % first['name'],
           (after['follow'] or {}).get('key') == first['id'] and after['guide'] == first['name'],
           after)
        ok('B5b 고른 칩만 켜짐 · 폰에서는 조작 시트가 접힘',
           after['on'].count(True) == 1 and after['on'][0] is True and after['open'] is False, after)
        pg.screenshot(path=str(SHOT / 'p390-live-best-aim.png'))

        # B6 시각을 바꾸면 같은 규칙으로 다시 고름
        set_clock(pg, '22:00')
        open_sheet(pg)
        chips2 = pg.evaluate(CHIPS)
        v2 = pg.evaluate(VERIFY)
        wrong = [r for r in v2['rows'] if r['alt'] < 0]
        ok('B6 시각 22:00 — 목록 다시 고름(지평선 위 %d개)' % len(chips2),
           len(chips2) >= 1 and not wrong and v2['jd'] != v['jd'], [c['text'] for c in chips2])
        pg.screenshot(path=str(SHOT / 'p390-live-best-2200.png'))

        # B7 낮 — 낮 안내로 바뀌고 칩 0
        set_clock(pg, '13:00')
        open_sheet(pg)
        day = pg.evaluate("""() => ({ note: document.getElementById('liveBestNote').textContent,
          chips: document.querySelectorAll('#liveBestRow .lb-chip').length,
          text: document.getElementById('liveBestRow').textContent.trim() })""")
        vd = pg.evaluate(VERIFY)
        ok('B7 낮 13:00 — 「낮」 안내 · 칩 0', vd['sunAlt'] > 0 and day['chips'] == 0
           and day['note'] == '낮' and '낮이라 별이 보이지 않습니다' in day['text'], day)
        pg.screenshot(path=str(SHOT / 'p390-live-best-day.png'))

        # B8 레드라이트 — 칩 강조색이 붉은 계열
        set_clock(pg, '23:00')
        pg.evaluate("() => document.getElementById('btnRed').click()")
        pg.wait_for_timeout(600)
        open_sheet(pg)
        rc = pg.evaluate(CHIPS)
        def rgb(s):
            return [int(x) for x in re.findall(r'\d+', s or '')[:3]] or [0, 0, 0]
        r0 = rgb(rc[0]['color']) if rc else [0, 0, 0]
        ok('B8 레드라이트 — 칩 강조색 %s (적색 계열)' % (rc[0]['color'] if rc else '—'),
           bool(rc) and r0[0] > 200 and r0[0] > r0[1] + 60 and r0[1] >= r0[2], r0)
        pg.screenshot(path=str(SHOT / 'p390-live-best-red.png'))
        pg.evaluate("() => document.getElementById('btnRed').click()")
        pg.wait_for_timeout(400)
        ok('B9 라이브 화면 콘솔 오류 0', not errs, errs[:3])
        ctx.close()

        # ------------------------------------------------- C 레이아웃 다듬기
        for (w, h, tag, big) in [(1280, 800, 'd1280', True), (1440, 900, 'd1440', True),
                                 (1024, 768, 't1024', False)]:
            ctx, pg, errs = T.open_page(br, base, 'desktop.html', '#live', viewport=(w, h), mobile=False)
            pg.wait_for_timeout(2600)
            m = pg.evaluate("""() => {
              const st = document.getElementById('liveStage').getBoundingClientRect();
              const dk = document.querySelector('#live .tm-dock-live').getBoundingClientRect();
              return { sw: Math.round(st.width), sh: Math.round(st.height),
                       dh: Math.round(dk.height), ratio: +(st.width / st.height).toFixed(2),
                       ov: document.documentElement.scrollWidth - document.documentElement.clientWidth,
                       ver: (document.getElementById('appVer') || {}).textContent || '' };
            }""")
            if big:
                ok('C1 [%s] 라이브 무대 %d×%d — 조작 열 높이를 따라 커짐' % (tag, m['sw'], m['sh']),
                   m['sh'] >= 420 and m['sh'] > m['sw'] * 0.7, m)
            else:
                ok('C2 [%s] 1150px 이하 — 16:9 그대로(%s)' % (tag, m['ratio']),
                   1.6 <= m['ratio'] <= 1.9, m)
            ok('C3 [%s] 시간 도크가 남는 높이를 다 먹지 않음(%dpx) · 가로 넘침 0' % (tag, m['dh']),
               m['dh'] <= 200 and m['ov'] == 0, m)
            pg.screenshot(path=str(SHOT / ('%s-live-stage.png' % tag)))
            ctx.close()

        src = (ROOT / 'index.html').read_text(encoding='utf-8')
        m = re.search(r'<p class="live-help" id="liveHelp">(.*?)</p>', src, re.S)
        txt = re.sub(r'<[^>]+>', '', m.group(1)) if m else ''
        ok('C4 라이브 도움말 문구 — %d자 · 북·동·남·서·천정' % len(txt),
           '북·동·남·서·천정' in txt and len(txt) <= 90, txt)

        # ------------------------------------------------------- D 설명서
        # v3.131 — 머리표에 「달력 2」가 더해져 정확한 문자열 대신 항목별로 봅니다.
        # v3.142 — 라이브에 「🌏 별자리 문화」, 지도에 같은 토글이 들어가 16 · 7 이 됐습니다.
        #   판마다 숫자가 바뀌므로 「머리표 숫자 == 그 묶음의 항목 수」로 검사합니다.
        heads = re.findall(r'op-cat-head.*?op-cat-n">(\d+)</span></p>\s*<ul class="op-list">(.*?)</ul>', src, re.S)
        counted = all(int(n) == c.count('class="op-item"') for n, c in heads)
        ok('D1 조작 사전 — 머리표 숫자 = 항목 수 · 새 항목',
           '지금 볼 수 있는 것' in src and '🌏 별자리 문화' in src
           and len(heads) == 4 and counted, [(n, c.count('class="op-item"')) for n, c in heads])

        # ------------------------------------------------- E 넘침·콘솔 오류
        for (w, h, path, mob, tag) in [(360, 800, 'mobile.html', True, 'p360'),
                                       (390, 844, 'mobile.html', True, 'p390'),
                                       (768, 1024, 'mobile.html', True, 't768'),
                                       (1280, 800, 'desktop.html', False, 'd1280')]:
            ctx, pg, errs = T.open_page(br, base, path, '#live', viewport=(w, h), mobile=mob)
            pg.wait_for_timeout(2600)
            if mob:
                open_sheet(pg)
            pg.wait_for_timeout(500)
            m = pg.evaluate("""() => {
              const de = document.documentElement;
              const row = document.getElementById('liveBestRow');
              const chips = [...document.querySelectorAll('#liveBestRow .lb-chip')];
              const rr = row ? row.getBoundingClientRect() : null;
              return { ov: de.scrollWidth - de.clientWidth,
                       rowW: rr ? Math.round(rr.width) : 0,
                       overChip: chips.filter(c => { const r = c.getBoundingClientRect();
                         return rr && (r.right > rr.right + 1 || r.width < 40); }).length,
                       n: chips.length,
                       box: (function () { const b = document.getElementById('liveBest');
                         const r = b.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)]; })(),
                       nan: (document.body.innerText.match(/NaN|undefined|Infinity/g) || []).slice(0, 3) };
            }""")
            ok('E [%s] 라이브+조작 시트 — 넘침 %d · 칩 %d개 · 칩 밖으로 넘친 칩 %d · NaN %s'
               % (tag, m['ov'], m['n'], m['overChip'], m['nan']),
               m['ov'] == 0 and m['n'] >= 1 and m['overChip'] == 0 and not m['nan'] and not errs,
               {'m': m, 'errs': errs[:2]})
            if tag in ('p360', 'd1280'):
                pg.screenshot(path=str(SHOT / ('%s-live-best-sheet.png' % tag)))
            ctx.close()

        # ------------------------------------- F 공지사항 · 업데이트 기록 (v3.129)
        for (w, h, path, mob, tag) in [(390, 844, 'mobile.html', True, 'p390'),
                                       (1280, 800, 'desktop.html', False, 'd1280'),
                                       (360, 800, 'mobile.html', True, 'p360'),
                                       (768, 1024, 'mobile.html', True, 't768')]:
            ctx, pg, errs = T.open_page(br, base, path, '#notices', viewport=(w, h), mobile=mob)
            pg.wait_for_timeout(2400)
            st = pg.evaluate("""() => {
              const sec = document.getElementById('notices');
              const cards = [...document.querySelectorAll('#ntList .nt-card')];
              const first = cards[0];
              const de = document.documentElement;
              return { active: !!sec && sec.classList.contains('is-active'),
                       cards: cards.length,
                       latest: first ? first.classList.contains('is-latest') : false,
                       badge: first && first.querySelector('.nt-badge') ? first.querySelector('.nt-badge').textContent : null,
                       ver: first && first.querySelector('.nt-ver') ? first.querySelector('.nt-ver').textContent : null,
                       date: first && first.querySelector('.nt-date') ? first.querySelector('.nt-date').textContent : null,
                       pts: first ? first.querySelectorAll('.nt-pts li').length : 0,
                       ov: de.scrollWidth - de.clientWidth,
                       nan: (document.body.innerText.match(/NaN|undefined|Infinity/g) || []).slice(0, 3) };
            }""")
            ok('F1 [%s] #notices 화면 — 카드 %d장' % (tag, st['cards']), st['active'] and st['cards'] >= 40, st)
            if tag in ('p390', 'd1280'):
                ok('F2 [%s] 맨 위 카드 = %s · 「%s」 배지 · 접힌 요점 %d줄' % (tag, st['ver'], st['badge'], st['pts']),
                   bool(re.match(r'v3\.\d+$', st['ver'] or '')) and st['badge'] == '최신' and st['latest']
                   and 1 <= st['pts'] <= 2, st)

                # 카드를 누르면 펼쳐지고, 하나만 열립니다
                # v3.137 — 최신 두세 판의 요점이 2줄이면 「자세히」 단추가 없으므로,
                #           단추가 있는 가장 가까운 카드를 골라 검사합니다(판 내용에 따라 자리가 달라짐).
                idx = pg.evaluate("""() => [...document.querySelectorAll('#ntList .nt-card')]
                  .findIndex(c => c.querySelector('.nt-more') && c.querySelectorAll('.nt-pts li').length > 2)""")
                if idx < 0:
                    ok('F3 [%s] 「자세히」 단추가 있는 카드 없음(요점 2줄 이하) — 건너뜀' % tag, True, '')
                else:
                    pg.evaluate("i => document.querySelectorAll('#ntList .nt-card')[i].click()", idx)
                    pg.wait_for_timeout(400)
                    o1 = pg.evaluate("""i => ({ open: document.querySelectorAll('#ntList .nt-card.is-open').length,
                      pts: document.querySelectorAll('#ntList .nt-card')[i].querySelectorAll('.nt-pts li').length,
                      more: document.querySelectorAll('#ntList .nt-card')[i].querySelector('.nt-more').getAttribute('aria-expanded') })""", idx)
                    other = 0 if idx > 0 else 1
                    pg.evaluate("i => document.querySelectorAll('#ntList .nt-card')[i].click()", other)
                    pg.wait_for_timeout(400)
                    o2 = pg.evaluate("() => document.querySelectorAll('#ntList .nt-card.is-open').length")
                    ok('F3 [%s] 카드를 누르면 펼침(요점 %d줄) · 한 번에 하나만' % (tag, o1['pts']),
                       o1['pts'] >= 3 and o1['more'] == 'true' and o1['open'] == 1 and o2 == 1, [o1, o2])
                pg.screenshot(path=str(SHOT / ('%s-notices.png' % tag)))

                # 검색
                pg.fill('#ntQuery', '관측 명소')
                pg.wait_for_timeout(500)
                sr = pg.evaluate("""() => ({ n: document.querySelectorAll('#ntList .nt-card').length,
                  stats: document.getElementById('ntStats').textContent,
                  all: [...document.querySelectorAll('#ntList .nt-card')].every(c => c.textContent.indexOf('관측 명소') >= 0) })""")
                ok('F4 [%s] 검색 「관측 명소」 — %d건 모두 그 낱말 포함' % (tag, sr['n']),
                   1 <= sr['n'] < st['cards'] and sr['all'], sr)
                pg.screenshot(path=str(SHOT / ('%s-notices-search.png' % tag)))

                # 거르개
                pg.fill('#ntQuery', '')
                pg.wait_for_timeout(400)
                pg.evaluate("() => document.querySelector('[data-nt=\"v100\"]').click()")
                pg.wait_for_timeout(500)
                fr = pg.evaluate("""() => ({ n: document.querySelectorAll('#ntList .nt-card').length,
                  bad: [...document.querySelectorAll('#ntList .nt-card .nt-ver')].map(e => e.textContent).filter(t => !/^v3\.1[0-9][0-9]$/.test(t)) })""")
                ok('F5 [%s] 거르개 「v3.100 이후」 — %d건 전부 v3.1xx' % (tag, fr['n']),
                   fr['n'] >= 20 and not fr['bad'], fr)
                pg.evaluate("() => document.querySelector('[data-nt=\"all\"]').click()")
                pg.wait_for_timeout(400)
                ok('F6 [%s] 넘침 %d · NaN %s · 콘솔 오류 0' % (tag, st['ov'], st['nan']),
                   st['ov'] == 0 and not st['nan'] and not errs, {'errs': errs[:2], 'st': st})
                if tag == 'p390':
                    pg.evaluate("() => document.getElementById('btnRed').click()")
                    pg.wait_for_timeout(400)
                    rc = pg.evaluate("() => { const c = document.querySelector('#ntList .nt-card.is-latest'); const b = c.querySelector('.nt-badge'); return [getComputedStyle(c).borderColor, getComputedStyle(b).color]; }")
                    rgb = [int(x) for x in re.findall(r'\d+', rc[0])[:3]]
                    ok('F7 [%s] 레드라이트 — 최신 카드 테두리 %s' % (tag, rc[0]), rgb and rgb[0] > rgb[2], rc)
                    pg.screenshot(path=str(SHOT / 'p390-notices-red.png'))
                    pg.evaluate("() => document.getElementById('btnRed').click()")
            ctx.close()

        # F8 자료 — 판 수 · 주요 판이 빠졌는지 · 이름 노출
        nd = pg.evaluate("() => (window.PARALLAX_NOTICES || {}).items || []") if False else None
        src_nd = (ROOT / 'data-notices.js').read_text(encoding='utf-8')
        ndata = json.loads(src_nd.split('window.PARALLAX_NOTICES = ', 1)[1].rstrip().rstrip(';'))
        items = ndata['items']
        vers = [i['v'] for i in items if i['v']]
        need = ['3.100', '3.101', '3.105', '3.110', '3.115', '3.118', '3.120', '3.121',
                '3.122', '3.125', '3.126', '3.127', '3.128', '3.129']
        miss = [v for v in need if v not in vers]
        ok('F8 자료 — %d회 · v3.100~v3.129 빠진 판 %s' % (len(items), miss or '없음'),
           len(items) >= 100 and not miss, {'last': items[-1]['date'], 'first': items[0]['v']})
        ok('F8b 자료 — 최신이 맨 위(날짜 내림차순 · 첫 카드 = v3.129)',
           int((items[0]['v'] or '3.0').split('.')[1]) >= 129 and all(items[i]['date'] >= items[i + 1]['date'] for i in range(len(items) - 1)),
           [items[0]['date'], items[-1]['date']])
        ok('F9 자료에 사용자 이름이 드러나지 않음', '남현' not in src_nd, '')

        # F10 들어가는 길 — 레일 · 더보기
        ctx, pg, errs = T.open_page(br, base, 'desktop.html', '#today', viewport=(1280, 800), mobile=False)
        pg.wait_for_timeout(2200)
        rail = pg.evaluate("() => !!document.querySelector('.app-side [data-view=\"notices\"]')")
        pg.evaluate("() => document.getElementById('btnMore').click()")
        pg.wait_for_timeout(500)
        menu = pg.evaluate("() => !!document.querySelector('#moreMenu a[href=\"#notices\"]')")
        ok('F10 들어가는 길 — 데스크톱 레일 · ☰ 더보기 메뉴', rail and menu, {'rail': rail, 'menu': menu})
        ctx.close()

        br.close()
    if _srv:
        _srv.shutdown()


run(BASE)
print('\n==== %d 검사 중 실패 %d ====' % (len(T.RES), sum(1 for r in T.RES if not r['ok'])))
sys.exit(0 if all(r['ok'] for r in T.RES) else 1)
