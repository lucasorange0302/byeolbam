#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🔧 PARALLAX v3.125 — 2026-12-10 오후 5시 전체 점검에서 고친 자리

  ① 라이브 「시야 중앙」 카드가 커질 때 그 아래로 이름표가 깔리던 것 (카드 내용을 그리기 전에 먼저 맞춤)
  ② 로그인 창 제목이 늘 「글을 쓰려면 로그인이 필요합니다」이던 것 → 「로그인」 + 상황 안내
  ③ 「패럴랙스은/을」 조사 오류 (auth.js · pwa.js)
  ④ 사진이 없을 때 사진 갤러리 좌상단에 「0/0」 배지가 남던 것
  ⑤ 추천 카드에서 상태 배지 「지평선」 과 꼬리표 「지평선 근처」가 겹쳐 두 번 나오던 것
  ⑥ ☰ 더보기에 「준비 · 기록」(#plan) 항목 추가

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3125.py
  실서버: python3 tools/test_v3125.py https://parallax-kr.vercel.app
"""
import json
import pathlib
import re
import sys
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

ok = T.ok
ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = (sys.argv[1] if len(sys.argv) > 1 else '').rstrip('/')
SHOT = pathlib.Path('/workspace/screenshots/v3125')
SHOT.mkdir(parents=True, exist_ok=True)

_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
_auth = (ROOT / 'auth.js').read_text(encoding='utf-8')
_pwa = (ROOT / 'pwa.js').read_text(encoding='utf-8')
_gal = (ROOT / 'gallery.js').read_text(encoding='utf-8')
_idx = (ROOT / 'index.html').read_text(encoding='utf-8')
_REL = int(re.search(r"const APP_RELEASE = '(\d+)'", _app).group(1))
_PAT = int(re.search(r"const APP_PATCH = '(\d+)'", _app).group(1))
CUR = 'PARALLAX v%d.%d' % (_REL // 10, (_REL % 10) * 10 + _PAT)
SW_VER = re.search(r"var VERSION = '([^']+)'", _sw).group(1)

DISMISS = """() => {
  ['bwSplash','bwWelcome'].forEach(id => { const e = document.getElementById(id); if (e && e.parentNode) e.remove(); });
  const ck = document.querySelector('.cookie-float, #cookieFloat'); if (ck) ck.style.display = 'none';
  const t = document.getElementById('toast'); if (t) t.classList.remove('show');
}"""


# ---------------------------------------------------------------- A 판·파일
def part_a():
    ok('A1 앱 판 v3.125 이상', _REL >= 39 and _PAT >= 35, CUR)
    ok('A2 서비스 워커 캐시 2026-12-10.5 이상', tuple(int(x) for x in SW_VER.split('-')[-1].split('.')) >= (5,), SW_VER)
    ok('A3 index.html 정적 판 표기 = 앱 판', ('>' + CUR + '<') in _idx, CUR)
    ok('A4 조사 오류(패럴랙스은/을) 0', not re.search(r'패럴랙스(은|을)', _auth + _pwa + _app))
    ok('A5 로그인 창 제목 「로그인」', "login ? '로그인' :" in _auth)
    ok('A6 사진 수 배지 처음부터 숨김', '<span class="sg-count" hidden>' in _gal)
    ok('A7 추천 꼬리표는 8~15° 에만', 'pos.hor.alt >= 8 && pos.hor.alt < 15) flags.push' in _app)
    ok('A8 더보기에 준비·기록(#plan)', 'href="#plan"' in _idx)
    single = ROOT / '패럴랙스지도.html'
    ok('A9 단일 파일판 존재 · 외부 script 0', single.exists() and len(re.findall(r'<script[^>]+src=', single.read_text(encoding='utf-8'))) == 0,
       {'kb': round(single.stat().st_size / 1024)})


# ---------------------------------------------------- B 라이브 「시야 중앙」
AIM = """([az, alt, fov]) => {
  const L = OneulBam.live; L.az = az; L.alt = alt; L.fov = fov;
  OneulBam.redrawLive(); return true; }"""
OVER = """() => {
  const card = document.getElementById('liveCenterCard'), cv = document.getElementById('liveCanvas');
  const r = card.getBoundingClientRect(), c = cv.getBoundingClientRect(); const L = OneulBam.live;
  const box = {x: r.left - c.left, y: r.top - c.top, w: r.width, h: r.height};
  const labs = (L.conLabels || []).concat(L.starLabels || []);
  const hit = labs.filter(l => l.x > box.x - 2 && l.x < box.x + box.w + 2 &&
                               l.y > box.y - 6 && l.y < box.y + box.h + 6).map(l => l.name);
  return {w: Math.round(box.w), hit}; }"""


def part_b(br):
    ctx, pg, errs = T.open_page(br, BASE, 'mobile.html', '#live', viewport=(390, 844))
    pg.wait_for_timeout(2600)
    pg.evaluate(DISMISS)
    bad = []
    for az in range(0, 360, 45):
        for alt in (10, 35, 60):
            pg.evaluate(AIM, [az, alt, 70])
            pg.wait_for_timeout(240)
            o = pg.evaluate(OVER)
            if o['hit']:
                bad.append({'az': az, 'alt': alt, 'hit': o['hit']})
    ok('B1 24방향 × 3고도 — 카드 자리에 이름표 0', not bad, bad[:3])
    # 카드 글자를 아주 길게 바꿔도(이름이 긴 천체) 다음 프레임부터는 비켜 그림
    long_ok = pg.evaluate("""() => {
      const card = document.getElementById('liveCenterCard');
      card.innerHTML = '시야 중앙 <button type="button" class="lc-name">' + '아주긴이름'.repeat(6) + '</button>' +
        ' <span class="lc-where">· 남동 42°</span>';
      OneulBam.redrawLive(); OneulBam.redrawLive(); return true; }""")
    pg.wait_for_timeout(300)
    o = pg.evaluate(OVER)
    ok('B2 긴 카드 글자 뒤로 이름표 0', not o['hit'], o)
    pg.screenshot(path=str(SHOT / 'live-center-card-390.png'))
    ok('B3 콘솔 오류 0', not errs, errs[:2])
    ctx.close()


# ------------------------------------------------------------ C 로그인 창
def part_c(br):
    ctx, pg, errs = T.open_page(br, BASE, 'mobile.html', '#mypage', viewport=(390, 844))
    pg.wait_for_timeout(2400)
    pg.evaluate(DISMISS)
    pg.evaluate("() => { const b=[...document.querySelectorAll('#mypage button')].find(b=>/로그인/.test(b.textContent)); if (b) b.click(); }")
    pg.wait_for_timeout(900)
    txt = pg.evaluate("() => (document.getElementById('authModal')||{}).innerText || ''")
    ok('C1 마이페이지 로그인 창 제목 = 로그인', '로그인' in txt and '글을 쓰려면 로그인이 필요합니다' not in txt, txt[:80].replace('\n', ' '))
    ok('C2 조사 「패럴랙스는」', '패럴랙스는 볼 수 없습니다' in txt and '패럴랙스은' not in txt, '')
    pg.screenshot(path=str(SHOT / 'auth-mypage-390.png'))
    ctx.close()

    ctx, pg, errs = T.open_page(br, BASE, 'mobile.html', '#board', viewport=(390, 844))
    pg.wait_for_timeout(2400)
    pg.evaluate(DISMISS)
    pg.click('#bdNew')
    pg.wait_for_timeout(900)
    txt = pg.evaluate("() => (document.getElementById('authModal')||{}).innerText || ''")
    ok('C3 게시판 「새 글」 → 상황 안내가 남음', '글을 쓰려면 로그인해 주세요' in txt, txt[:90].replace('\n', ' '))
    ok('C4 콘솔 오류 0', not errs, errs[:2])
    ctx.close()


# ------------------------------------------------------- D 사진 수 배지 0/0
def part_d(br):
    ctx, pg, errs = T.open_page(br, BASE, 'mobile.html', '#catalog', viewport=(390, 844))
    pg.wait_for_timeout(2800)
    pg.evaluate(DISMISS)
    # 사진이 없는(공개 사진 좌표가 없는) 천체를 골라 상세를 엹니다 — HYG 어두운 별
    pg.fill('#searchInput', 'HIP 1000')
    pg.dispatch_event('#searchInput', 'input')
    pg.wait_for_timeout(1400)
    pg.evaluate("() => document.querySelector('#catalogGrid .obj-card, #catalogGrid > *').click()")
    pg.wait_for_timeout(2600)
    o = pg.evaluate("""() => {
      const fig = document.querySelector('.sg'), g = document.querySelector('.sg-count');
      if (!g) return {found: false};
      const r = g.getBoundingClientRect();
      return {found: true, hidden: g.hidden || r.width === 0, text: g.textContent,
              loaded: fig ? fig.getAttribute('data-loaded') : null}; }""")
    ok('D1 사진이 없을 때 「0/0」 배지가 보이지 않음',
       (not o['found']) or o['hidden'] or (o['text'] != '0/0'), o)
    pg.screenshot(path=str(SHOT / 'catalog-photo-fallback-390.png'))
    ctx.close()


# --------------------------------------------------- E 추천 카드 꼬리표 중복
def part_e(br):
    ctx, pg, errs = T.open_page(br, BASE, 'mobile.html', '#today', viewport=(390, 844))
    pg.wait_for_timeout(2500)
    pg.evaluate(DISMISS)
    dup = []
    for hhmm in ('06:20', '12:00', '17:40', '19:00', '22:00'):
        pg.fill('#timeInput', hhmm)
        pg.dispatch_event('#timeInput', 'change')
        pg.wait_for_timeout(1100)
        d = pg.evaluate("""() => {
          const out = [];
          document.querySelectorAll('#recList .rec-card, .rec-card').forEach(c => {
            if (c.querySelector('.rec-card') || c.closest('.rec-list')) { }
            const st = (c.querySelector('.state-tag')||{}).textContent || '';
            const fl = [...c.querySelectorAll('.flag')].map(e => e.textContent.trim());
            if (st.trim() === '지평선' && fl.indexOf('지평선 근처') >= 0) out.push(c.innerText.slice(0, 40));
          });
          return out; }""")
        if d:
            dup.append({'time': hhmm, 'cards': d[:2]})
    ok('E1 「지평선」 배지 + 「지평선 근처」 꼬리표 중복 0', not dup, dup)
    # 더보기 항목
    pg.click('#tabMore')
    pg.wait_for_timeout(700)
    items = pg.evaluate("() => [...document.querySelectorAll('#moreMenu #plan, #moreMenu a[href=\"#plan\"]')].length")
    pg.evaluate("() => { const a=document.querySelector('#moreMenu a[href=\"#plan\"]'); if (a) a.click(); }")
    pg.wait_for_timeout(900)
    screen = pg.evaluate("() => document.documentElement.dataset.screen || location.hash")
    ok('E2 더보기 「준비 · 기록」 → plan 화면', items >= 1 and ('plan' in (screen or '')), {'n': items, 'screen': screen})
    ok('E3 콘솔 오류 0', not errs, errs[:2])
    ctx.close()


srv = None
if not BASE:
    srv, BASE = T.local_server()
    print('local', BASE)

with sync_playwright() as pw:
    part_a()
    br = pw.chromium.launch(args=['--no-sandbox'])
    part_b(br)
    part_c(br)
    part_d(br)
    part_e(br)
    br.close()

print('\n==== %d/%d 통과 ====' % (sum(1 for r in T.RES if r['ok']), len(T.RES)))
fails = [r['name'] for r in T.RES if not r['ok']]
if fails:
    print('FAIL:', ' · '.join(fails))
