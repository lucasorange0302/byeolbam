#!/usr/bin/env python3
"""🎯 별너울 v3.72 — 시야 중앙 별자리 별 인식 검증

남현님 제보 2026-11-29: "시야 중앙에 화성이나 목성, 은하 등 주요 천체가 있을 때는 괜찮은데
확장성도도 별까지도 잘 인식하거든? 근데 별자리 별을 화면 중앙에 두면 안 떠"

원인 — 기본 성도 `D.stars`(별자리 연결선이 가리키는 745개 별 포함)는 매 프레임 `live.hits`
(터치 판정)에만 들어가고 중앙 카드의 후보 배열 `inView` 에는 들어가지 않았습니다. 그래서
베가·시리우스 같은 이름 있는 별도, θ Oct 같은 고유명 없는 연결선 별도 중앙 원 안에서
'시야 중앙' 카드가 켜지지 않았습니다.

  C1  판정 반경 — LIVE_CENTER_HIT 20px · 중앙 후보 상한 60px
  C2  이름 있는 별자리 별(베가·시리우스·알페라츠 등) — 중앙 0px에서 카드 is-hit · '시야 중앙 <이름>'
  C3  고유명 없는 연결선 별(θ Oct·30 Psc 등) — '시야 중앙 <별자리> <표기>' 로 표시
  C4  카드 이름 버튼 → 정보 창(#liveInfo) 열림 · 제목·항성·별자리 줄
  C5  경계 — 중앙에서 20px 안은 켜지고 밖은 꺼짐(측정 거리와 일치)
  C6  캔버스에서 별을 직접 눌러도 정보 창(터치 경로 유지)
  C7  「이 방향 시야에 밝은 천체」 목록에 기본 성도 별이 섞이지 않음 · 행성 인식은 그대로
  C8  중앙 후보(inView)에 별이 named/deep 구분·등급과 함께 들어감
  C9  콘솔·페이지 오류 0건
  C10 실서버(Vercel·GitHub Pages) — 「별너울 v3.72」·release 37·sw 2026-11-29.12 · 중앙 별 인식

  로컬 : LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \
         python3 tools/test_center_star_v362.py
  실서버: python3 tools/test_center_star_v362.py https://parallax-kr.vercel.app/
"""
import functools
import http.server
import json
import os
import pathlib
import re
import socketserver
import sys
import threading
import urllib.parse

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'tools' / 'out'
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
RES = {'checks': []}

# 이름 있는 별자리 별 · 고유명 없는 연결선 별(카탈로그 표기)
NAMED = ['베가', '시리우스', '알페라츠', '카펠라', '리겔', '안타레스']
NAMELESS = ['ι Cyg', 'δ Cet', 'δ2 Lyr', 'ο2 Cyg', 'μ Cet', 'α Ant', 'β Pav']

def ok(name, good, detail=''):
    RES['checks'].append({'name': name, 'ok': bool(good), 'detail': detail})
    print(('PASS ' if good else 'FAIL ') + name + ' :: ' + json.dumps(detail, ensure_ascii=False)[:560])


# ---------------------------------------------------------------- 페이지 안 계산
JS_STAR = """(name) => {
  const st = window.SKY_DATA.stars.find(s => s[0] === name);
  if (!st) return null;
  const O = window.OneulBam, c = O.state.last || O.computeNight();
  const h = window.Astro.equatorialToHorizontal(st[1], st[2], O.state.site.lat, O.state.site.lon, c.jd);
  return { name: st[0], mag: st[3], alt: h.alt, az: h.az };
}"""

# 별 → 소속 별자리(연결선 기준 · 테스트가 앱과 독립적으로 계산)
JS_CON_OF = """(name) => {
  const D = window.SKY_DATA;
  for (const con of D.constellations) {
    for (const pair of (con.lines || [])) {
      for (const i of pair) {
        const st = D.stars[i];
        if (st && st[0] === name) return con.name;
      }
    }
  }
  return '';
}"""

JS_CARD = """() => {
  const card = document.getElementById('liveCenterCard');
  const L = window.OneulBam.live;
  const cx = L.w / 2, cy = L.h / 2;
  const b = card ? card.querySelector('.lc-name') : null;
  const items = Array.prototype.map.call(document.querySelectorAll('#liveInView [data-iv]'),
    e => ({ attr: e.getAttribute('data-iv'), text: e.textContent.trim() }));
  const ivBox = document.getElementById('liveInView');
  return {
    hit: card ? card.classList.contains('is-hit') : null,
    text: card ? card.textContent.trim() : '',
    btn: b ? { kind: b.getAttribute('data-lc-kind'), key: b.getAttribute('data-lc-key'),
               name: b.getAttribute('data-lc-name'), label: b.textContent.trim() } : null,
    items: items,
    ivEmpty: ivBox ? !!ivBox.querySelector('.iv-empty') : null,
    starsNear: (L.hits || []).filter(h => h.kind === 'star' && Math.hypot(h.x - cx, h.y - cy) < 2)
      .map(h => h.key),
    inView: (window.LiveSky.inView ? LiveSky.inView() : [])
  };
}"""

JS_INFO = """() => {
  const box = document.getElementById('liveInfo');
  if (!box) return null;
  const h3 = box.querySelector('.li-head h3');
  const sub = box.querySelector('.li-head p');
  const facts = Array.prototype.map.call(box.querySelectorAll('.li-fact'), e => e.textContent.trim());
  return { open: !box.hidden, title: h3 ? h3.textContent.trim() : '',
           sub: sub ? sub.textContent.trim() : '', facts: facts };
}"""


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def local_server():
    handler = functools.partial(Q, directory=str(ROOT))
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, 'http://127.0.0.1:%d' % srv.server_address[1]


def open_page(br, viewport=(390, 844), mobile=True):
    ctx = br.new_context(viewport={'width': viewport[0], 'height': viewport[1]}, is_mobile=mobile,
                         has_touch=mobile, locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA,
                         service_workers='block')
    # 확장 성도는 끕니다 — 이 검사는 기본 성도 별만 봅니다(타일 로딩·외부 요청 배제).
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                        " localStorage.setItem('bw.deepExt','0'); } catch (e) {}")
    pg = ctx.new_page()
    errs = []
    pg.on('console', lambda m: errs.append('console: ' + m.text)
          if m.type == 'error' and not m.text.startswith('Failed to load resource')
          and 'CORS policy' not in m.text and 'Access to fetch' not in m.text else None)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    return ctx, pg, errs


def boot(pg):
    pg.wait_for_timeout(1800)
    pg.evaluate("""() => {
      const w = document.getElementById('bwWelcome');
      if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; w.remove(); }
      document.querySelectorAll('.bww-back').forEach(e => e.remove());
      const fv = document.getElementById('firstVisit'); if (fv) fv.hidden = true;
      const fw = document.querySelector('.first-visit-wrap'); if (fw) fw.style.display = 'none';
      document.getElementById('live').scrollIntoView();
      try { OneulBam.setViewDate('2026-11-29', '22:40'); } catch (e) {}
    }""")
    pg.wait_for_timeout(600)


def center_on_star(pg, name, fov=42):
    """별의 지금 고도·방위로 시선을 맞추고, 화면 중앙에서 벗어난 거리를 돌려줍니다."""
    st = pg.evaluate(JS_STAR, name)
    if not st:
        return None
    pg.evaluate("(a) => LiveSky.setView(a[0], a[1], a[2])", [st['az'], st['alt'], fov])
    pg.wait_for_timeout(420)
    r = pg.evaluate(JS_CARD)
    r['star'] = st
    dists = [o['d'] for o in r['inView'] if o['kind'] == 'star' and o['key'] == name]
    r['d'] = dists[0] if dists else None
    return r


def nudge(pg, fov=42):
    """「이 방향 시야에 밝은 천체」 목록은 그리기 프레임에서 350ms 간격으로만 갱신됩니다.
    정지 상태에서는 프레임이 멈춰 목록이 낡은 채로 남으므로, 시야를 아주 조금 흔들어
    프레임을 두 번 돌린 뒤 읽습니다."""
    pg.evaluate("(f) => LiveSky.setView(null, null, f * 1.0006)", fov)
    pg.wait_for_timeout(420)
    pg.evaluate("(f) => LiveSky.setView(null, null, f)", fov)
    pg.wait_for_timeout(420)


def close_info(pg):
    if pg.evaluate("() => { const b = document.getElementById('liveInfo'); return !!(b && !b.hidden); }"):
        pg.click('#liveInfo .li-close')
        pg.wait_for_timeout(250)


def usable(pg, names):
    out = []
    for nm in names:
        st = pg.evaluate(JS_STAR, nm)
        if st and st['alt'] > -80:
            out.append(nm)
    return out


# ---------------------------------------------------------------- 로컬 검증
def run_local(br):
    srv, base = local_server()
    ctx, pg, errs = open_page(br)
    pg.goto(base + '/mobile.html', wait_until='load')
    boot(pg)
    os.makedirs(OUT, exist_ok=True)

    # ---- C1 판정 반경
    cfg = pg.evaluate("() => ({ hit: LiveSky.centerHit(), hasIv: typeof LiveSky.inView === 'function' })")
    ok('C1 판정 반경 — LIVE_CENTER_HIT 20px · 중앙 후보 API', cfg['hit'] == 20 and cfg['hasIv'], cfg)

    # ---- C2 이름 있는 별자리 별
    named = usable(pg, NAMED)
    rows = []
    for nm in named:
        r = center_on_star(pg, nm)
        exp = '시야 중앙 ' + nm + ' · '
        rows.append({'name': nm, 'd': r['d'], 'hit': r['hit'], 'text': r['text'],
                     'kind': r['btn']['kind'] if r['btn'] else None,
                     'key': r['btn']['key'] if r['btn'] else None})
        if len(rows) >= 4:
            break
    good = (len(rows) >= 3 and all(x['hit'] and x['d'] is not None and x['d'] <= 20
                                   and x['text'].startswith('시야 중앙 ' + x['name'] + ' · ')
                                   and x['kind'] == 'star' and x['key'] == x['name'] for x in rows))
    ok('C2 이름 있는 별자리 별 {}종 — 중앙 0~{:.1f}px에서 카드 is-hit · 「시야 중앙 <이름>」'
       .format(len(rows), max([x['d'] or 0 for x in rows] or [0])), good, rows)

    # ---- C3 고유명 없는 연결선 별
    nameless = usable(pg, NAMELESS)
    rows3 = []
    for nm in nameless:
        con = pg.evaluate(JS_CON_OF, nm)
        r = center_on_star(pg, nm)
        rows3.append({'name': nm, 'con': con, 'd': r['d'], 'hit': r['hit'], 'text': r['text'],
                      'label': r['btn']['label'] if r['btn'] else None,
                      'key': r['btn']['key'] if r['btn'] else None})
        if len(rows3) >= 4:
            break
    good3 = (len(rows3) >= 3 and all(
        x['hit'] and x['d'] is not None and x['d'] <= 20 and x['con']
        and x['text'].startswith('시야 중앙 ' + x['con'] + ' ' + x['name'] + ' · ')
        and x['label'] == x['con'] + ' ' + x['name'] and x['key'] == x['name'] for x in rows3))
    ok('C3 고유명 없는 연결선 별 {}종 — 「시야 중앙 <별자리> <표기>」'.format(len(rows3)), good3, rows3)
    if rows3:
        nm3 = rows3[0]['name']
        center_on_star(pg, nm3)
        pg.screenshot(path=str(OUT / 'center-star-v362-local-nameless.png'))
        pg.click('#liveCenterCard .lc-name')
        pg.wait_for_timeout(450)
        info = pg.evaluate(JS_INFO)
        pg.screenshot(path=str(OUT / 'center-star-v362-local-nameless-info.png'))
        ok('C4 무명 별 카드 버튼 → 정보 창 열림 · 제목 「{}」·항성·별자리 {}'.format(
            info['title'] if info else '?', rows3[0]['con']),
           bool(info) and info['open'] and info['title'] == nm3
           and '항성' in info['sub'] and any('별자리' in f for f in info['facts']), info)
        close_info(pg)

    # ---- C4 이름 있는 별 정보 창
    if rows:
        nm = rows[0]['name']
        r = center_on_star(pg, nm)
        pg.click('#liveCenterCard .lc-name')
        pg.wait_for_timeout(450)
        info = pg.evaluate(JS_INFO)
        pg.screenshot(path=str(OUT / 'center-star-v362-local-named-info.png'))
        ok('C4 카드 이름 버튼 → 정보 창 열림 · 「{}」 · 항성 · 겉보기 등급'.format(nm),
           bool(info) and info['open'] and info['title'] == nm and '항성' in info['sub']
           and any('겉보기 등급' in f for f in info['facts']), info)
        close_info(pg)

    # ---- C5 경계 — 20px 안/밖 (8° 시야: 1°≈95px, 이웃 별이 20px 원에 못 들어오는 배율)
    nm = rows[0]['name'] if rows else (rows3[0]['name'] if rows3 else '베가')
    st = pg.evaluate(JS_STAR, nm)
    pg.evaluate("(a) => { LiveSky.setView(a[0], a[1], 8); return 1; }", [st['az'], st['alt']])
    pg.wait_for_timeout(420)
    c0 = pg.evaluate(JS_CARD)
    pg.evaluate("(a) => { LiveSky.setView(a[0], a[1] + 0.10, 8); return 1; }", [st['az'], st['alt']])
    pg.wait_for_timeout(420)
    cin = pg.evaluate(JS_CARD)
    pg.evaluate("(a) => { LiveSky.setView(a[0], a[1] + 0.42, 8); return 1; }", [st['az'], st['alt']])
    pg.wait_for_timeout(420)
    cout = pg.evaluate(JS_CARD)
    def _d(r):
        v = [o['d'] for o in r['inView'] if o['kind'] == 'star' and o['key'] == nm]
        return v[0] if v else None
    d0, din, dout = _d(c0), _d(cin), _d(cout)
    ok('C5 경계 — 중앙 {:.1f}px hit {} · {:.1f}px(안) hit {} · {}px(밖) hit {} · 「{}」'
       .format(d0 or 0, c0['hit'], din or 0, cin['hit'], ('%.1f' % dout) if dout else '60+',
               cout['hit'], cout['text'][:34]),
       d0 is not None and d0 <= 20 and c0['hit'] and din is not None and din <= 20 and cin['hit']
       and (dout is None or dout > 20) and (not cout['hit'] or nm not in cout['text']),
       {'center': {'d': d0, 'hit': c0['hit']}, 'in': {'d': din, 'hit': cin['hit'], 'text': cin['text']},
        'out': {'d': dout, 'hit': cout['hit'], 'text': cout['text']}})
    pg.evaluate("(a) => { LiveSky.setView(a[0], a[1], 42); return 1; }", [st['az'], st['alt']])
    pg.wait_for_timeout(300)

    # ---- C6 캔버스에서 별 직접 누르기
    center_on_star(pg, nm)
    box = pg.evaluate("""() => {
      const c = document.querySelector('#liveStage canvas') || document.querySelector('#liveStage');
      const r = c.getBoundingClientRect();
      return { x: r.left + r.width / 2, y: r.top + r.height / 2 };
    }""")
    pg.mouse.click(box['x'], box['y'])
    pg.wait_for_timeout(420)
    info6 = pg.evaluate(JS_INFO)
    ok('C6 캔버스에서 별({})을 직접 눌러도 정보 창'.format(nm),
       bool(info6) and info6['open'] and info6['title'] == nm, info6)
    close_info(pg)

    # ---- C7 목록 품질 + 행성 인식
    r = center_on_star(pg, '베가')
    nudge(pg)
    r = pg.evaluate(JS_CARD)
    star_items = [i for i in r['items'] if i['attr'].startswith('star:')]
    star_named = [i for i in r['items'] if '베가' in i['text']]
    ok('C7-1 「이 방향 시야에 밝은 천체」 목록에 기본 성도 별 없음 — 항목 {}개 · star: {}건'
       .format(len(r['items']), len(star_items)), not star_items and not star_named, r['items'][:10])

    pg.evaluate("() => LiveSky.aim('planet', 'jupiter')")
    pg.wait_for_timeout(300)
    a = pg.evaluate("() => LiveSky.aimState()")
    pg.evaluate("(v) => LiveSky.setView(v[0], v[1], 42)", [a['az'], a['alt']])
    pg.wait_for_timeout(450)
    pg.evaluate("() => LiveSky.aimClear(true)")
    nudge(pg)
    rp = pg.evaluate(JS_CARD)
    items_txt = ' | '.join(i['text'] for i in rp['items'])
    ok('C7-2 행성 인식 그대로 — 목성 중앙 hit {} · 목록에 목성 {}'
       .format(rp['hit'], '목성' in items_txt),
       rp['hit'] and rp['btn'] and rp['btn']['kind'] == 'planet' and '목성' in rp['text'],
       {'text': rp['text'], 'items': rp['items'][:8]})
    pg.screenshot(path=str(OUT / 'center-star-v362-local-planet.png'))

    # ---- C8 중앙 후보에 별이 등급·이름 구분과 함께 들어감
    r = center_on_star(pg, '알페라츠')
    pg.wait_for_timeout(300)
    r = pg.evaluate(JS_CARD)
    stars = [o for o in r['inView'] if o['kind'] == 'star']
    hit = [o for o in stars if o['key'] == '알페라츠']
    ok('C8 중앙 후보에 별 {}개 — 알페라츠 name 「{}」 named {} mag {} · deep 후보 {}개'
       .format(len(stars), hit[0]['name'] if hit else '-', hit[0]['named'] if hit else '-',
               hit[0]['mag'] if hit else '-', len([o for o in r['inView'] if o['deep']])),
       bool(hit) and hit[0]['named'] is True and hit[0]['name'] == '알페라츠'
       and any(o['deep'] for o in r['inView']) is False, r['inView'][:8])

    # ---- C9 오류
    ok('C9 콘솔·페이지 오류 0건', len(errs) == 0, errs[:3])
    ctx.close()
    srv.shutdown()


# ---------------------------------------------------------------- 실서버 검증
def run_server(br, base):
    host = urllib.parse.urlparse(base).netloc.split('.')[0].replace('lucasorange0302', 'pages')
    errs_all = []
    for label, vp, mobile in (('모바일', (390, 844), True), ('데스크톱', (1280, 800), False)):
        ctx, pg, errs = open_page(br, vp, mobile)
        pg.goto(base.rstrip('/') + ('/mobile.html' if mobile else '/desktop.html'), wait_until='load')
        boot(pg)
        ver = pg.evaluate("() => { const e = document.querySelector('[data-app-version]');"
                          " const r = window.OneulBam; return { label: e ? e.textContent.trim() : '',"
                          " release: r ? r.release : null, hit: window.LiveSky ? LiveSky.centerHit() : null }; }")
        sw = pg.evaluate("(u) => fetch(u + '/sw.js', {cache: 'no-store'}).then(r => r.text())",
                         base.rstrip('/'))
        m = re.search(r"var VERSION = '([^']+)'", sw or '')
        ok('{} 실서버 — 더보기 「별너울 v3.72」 · release 37 · sw.js 캐시 2026-11-29.12'
           .format(label),
           ver['label'] == '별너울 v3.72' and ver['release'] == '37' and ver['hit'] == 20
           and m is not None and m.group(1) == '2026-11-29.12',
           {'label': ver['label'], 'release': ver['release'], 'sw': m.group(1) if m else None})

        rows = []
        for nm in ['베가', '시리우스'] + NAMELESS[:2]:
            st = pg.evaluate(JS_STAR, nm)
            if not st or st['alt'] <= -80:
                continue
            r = center_on_star(pg, nm)
            con = pg.evaluate(JS_CON_OF, nm)
            exp = ('시야 중앙 ' + nm + ' · ') if re.search('[가-힣]', nm) \
                else ('시야 중앙 ' + con + ' ' + nm + ' · ')
            rows.append({'name': nm, 'd': r['d'], 'hit': r['hit'], 'ok': bool(
                r['hit'] and r['d'] is not None and r['d'] <= 20 and r['text'].startswith(exp)
                and r['btn'] and r['btn']['kind'] == 'star' and r['btn']['key'] == nm),
                'text': r['text']})
        ok('{} 실서버 — 별자리 별 {}종 중앙 인식 {}건'.format(label, len(rows), sum(1 for x in rows if x['ok'])),
           len(rows) >= 2 and all(x['ok'] for x in rows), rows)

        pg.click('#liveCenterCard .lc-name')
        pg.wait_for_timeout(500)
        info = pg.evaluate(JS_INFO)
        pg.screenshot(path=str(OUT / ('center-star-v362-%s-%s.png'
                                      % (host, 'mob' if mobile else 'desk'))))
        ok('{} 실서버 — 카드 버튼 → 정보 창 · 제목 「{}」'.format(label, info['title'] if info else '?'),
           bool(info) and info['open'] and info['title'] == rows[-1]['name'], info)
        close_info(pg)
        ok('{} 실서버 — 콘솔 오류 {}건'.format(label, len(errs)), len(errs) == 0, errs[:3])
        errs_all += errs
        ctx.close()
    return errs_all


def main():
    target = sys.argv[1] if len(sys.argv) > 1 else None
    os.makedirs(OUT, exist_ok=True)
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])
        if target:
            run_server(br, target)
        else:
            run_local(br)
        br.close()
    fails = [c for c in RES['checks'] if not c['ok']]
    print('\n통과 %d · 실패 %d' % (len(RES['checks']) - len(fails), len(fails)))
    json.dump(RES, open(os.path.join(OUT, 'center_star_v362_result.json'), 'w'), ensure_ascii=False, indent=1)
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
