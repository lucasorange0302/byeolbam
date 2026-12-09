#!/usr/bin/env python3
"""사진 갤러리 검증 — 390×844 헤드리스 Chromium.

베가·시리우스·M42·M31·목성을 도감/라이브 시트에서 실제로 열어
갤러리에 들어간 모든 사진의 URL·제목·출처를 출력하고,
라스베가스/팬아트/개념도가 섞였는지 검사한다.

사용:
  python3 tools/check_gallery.py                 # 로컬 astronomy-site
  python3 tools/check_gallery.py --live          # 배포 URL(parallax-kr.vercel.app)
  python3 tools/check_gallery.py --page mobile.html
"""
import json, pathlib, threading, http.server, socketserver, functools, sys

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path('/workspace/tmp/shots')
OUT.mkdir(parents=True, exist_ok=True)
PORT = 8817

ARGS = [a for a in sys.argv[1:]]
LIVE = '--live' in ARGS
BASE = None
if '--base' in ARGS:
    BASE = ARGS[ARGS.index('--base') + 1]
    LIVE = True
PAGE = 'mobile.html'
for i, a in enumerate(ARGS):
    if a == '--page' and i + 1 < len(ARGS):
        PAGE = ARGS[i + 1]

BAD_PAT = [
    'las vegas', 'vegas', 'artist', 'concept', 'illustration', 'artwork',
    'painting', 'drawing', 'diagram', 'chart', 'infographic', 'poster',
    'rendering', 'simulation', 'rocket', 'launch', 'spacecraft', 'astronaut',
    'crew', 'logo', 'banner', 'lockheed', 'aircraft', 'turret', 'elevation map',
    'coverage', 'locations of', 'map of', 'comparison of', 'reprojections',
    'selfie', 'panorama from', 'mosaic of',
]


JS_PROBE = r"""() => {
  const host = document.createElement('div');
  host.id = 'probeHost';
  document.body.appendChild(host);
  const cases = [
    {tag: '별:베가(type 없음)', o: {kind:'star', key:'베가', name:'베가', sub:'항성 · 적경 18h 36m',
        raH: 18.6156, decD: 38.7837, mag: 0.03}},
    {tag: '별:Vega(type 없음)', o: {kind:'star', key:'Vega', name:'Vega', sub:'star',
        raH: 18.6156, decD: 38.7837, mag: 0.03}},
    {tag: '별:시리우스(type 없음)', o: {kind:'star', key:'시리우스', name:'시리우스', sub:'항성',
        raH: 6.7525, decD: -16.7161, mag: -1.46}},
    {tag: '별자리:오리온자리', o: {kind:'con', key:'Ori', name:'오리온자리', sub:'별자리 · Orion (Ori)',
        raH: 5.5, decD: 0}},
    {tag: '은하:M31', o: {name:'안드로메다 은하', en:'Andromeda Galaxy', type:'은하',
        raH: 0.7123, decD: 41.269, mag: 3.44}}
  ];
  const out = [];
  cases.forEach(c => {
    const fig = SkyGallery.create(c.o, {variant:'sheet'});
    host.appendChild(fig);
    out.push({tag: c.tag});
  });
  return out;
}"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve():
    handler = functools.partial(Quiet, directory=str(ROOT))
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', PORT), handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def wait_gallery(page, sel, timeout=90000):
    page.wait_for_function(
        "(sel) => { const f = document.querySelector(sel);"
        "  return !!f && !!f.__gallery && !f.__gallery.loading; }", arg=sel, timeout=timeout)


def gallery_stats(page, sel):
    return page.evaluate("""(sel) => {
      const fig = document.querySelector(sel);
      if (!fig) return null;
      const S = fig.__gallery;
      return {
        loaded: S.items.length,
        attr: fig.getAttribute('data-loaded'),
        count: (fig.querySelector('.sg-count') || {}).textContent,
        state: fig.getAttribute('data-state'),
        items: S.items.map(x => ({src: x.src, thumb: x.thumb, title: x.title, credit: x.credit, link: x.link}))
      };
    }""", sel)


def verify_urls(page, urls):
    return page.evaluate("""(urls) => Promise.all(urls.map(u => new Promise(res => {
        const im = new Image(); im.referrerPolicy = 'no-referrer';
        const t = setTimeout(() => res('timeout'), 30000);
        im.onload = () => { clearTimeout(t); res(im.naturalWidth > 0 ? 'ok' : 'zero'); };
        im.onerror = () => { clearTimeout(t); res('error'); };
        im.src = u;
      })))""", urls)


def audit(label, st, results, page):
    print('\n=== [%s] %d장 · state=%s · 카운터 %s' %
          (label, st['loaded'], st['state'], st['count']))
    urls = [it['src'] for it in st['items']]
    checks = verify_urls(page, urls) if urls else []
    flagged = []
    for it, ok in zip(st['items'], checks):
        hay = (it['title'] + ' ' + it['credit'] + ' ' + it['src']).lower()
        hits = [w for w in BAD_PAT if w in hay]
        if hits:
            flagged.append((it['title'], hits))
        print('  - [%s] %s' % (ok, it['title'][:80]))
        print('      %s' % it['credit'][:110])
        print('      %s' % it['src'][:150])
    if flagged:
        print('  !! 의심 항목:')
        for t, h in flagged:
            print('     %s → %s' % (t[:70], h))
    results[label] = {
        'count': st['loaded'], 'state': st['state'], 'ok': checks,
        'flagged': flagged,
        'items': [{'title': it['title'], 'credit': it['credit'], 'src': it['src']} for it in st['items']],
    }


def main():
    srv = None if LIVE else serve()
    base = BASE or ('https://parallax-kr.vercel.app' if LIVE else 'http://127.0.0.1:%d' % PORT)
    errors = []
    results = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                            is_mobile=True, has_touch=True,
                            user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) '
                                       'AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 '
                                       'Mobile/15E148 Safari/604.1')
        pg = ctx.new_page()
        pg.on('console', lambda m: errors.append('console:' + m.text) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
        pg.goto('%s/%s' % (base, PAGE), wait_until='load')
        pg.wait_for_timeout(1500)
        print('열림:', pg.url, '· 제목:', pg.title())

        # 1) 도감 상세 모달
        pg.evaluate("() => { location.hash = '#catalog'; }")
        pg.wait_for_timeout(900)
        for label, oid in [('베가', 'vega'), ('시리우스', 'sirius'), ('M42 오리온', 'm42'),
                           ('M31 안드로메다', 'm31'), ('목성', 'jupiter')]:
            pg.evaluate("() => { const m=document.getElementById('modal'); if (m) m.hidden=true; }")
            pg.evaluate("(id) => window.OneulBam.openObject(id)", oid)
            pg.wait_for_timeout(400)
            try:
                wait_gallery(pg, '#modalBody .sg')
                st = gallery_stats(pg, '#modalBody .sg')
                audit('도감 ' + label, st, results, pg)
                if label == '베가':
                    pg.screenshot(path=str(OUT / ('gallery-vega-%s.png' % (BASE or 'vercel').replace('https://', '').replace('/', '_'))))
            except Exception as e:
                print('  ! %s 실패: %s' % (label, str(e)[:200]))
                results['도감 ' + label] = {'error': str(e)[:200]}

        # 2) 라이브 하늘 정보 시트 (별을 탭했을 때 — 제보 경로)
        for label, key in [('라이브 베가', '베가'), ('라이브 시리우스', '시리우스')]:
            pg.evaluate("() => { const m=document.getElementById('modal'); if (m) m.hidden=true; }")
            try:
                pg.evaluate("() => { location.hash = '#live'; }")
                pg.wait_for_timeout(700)
                pg.evaluate("(k) => window.OneulBam.aimAt('star', k)", key)
                pg.wait_for_timeout(2600)
                box = pg.locator('#liveStage').bounding_box()
                if box:
                    pg.mouse.click(box['x'] + box['width'] / 2, box['y'] + box['height'] / 2)
                    pg.wait_for_timeout(1200)
                opened = pg.evaluate("() => { const b=document.getElementById('liveInfo'); return b && !b.hidden; }")
                print('\n[%s] 정보 시트 열림: %s' % (label, opened))
                if opened:
                    wait_gallery(pg, '#liGallery .sg')
                    st = gallery_stats(pg, '#liGallery .sg')
                    audit(label, st, results, pg)
                    pg.evaluate("() => { document.getElementById('liveInfo').hidden = true; }")
            except Exception as e:
                print('  ! %s 실패: %s' % (label, str(e)[:200]))
                results[label] = {'error': str(e)[:200]}

        # 3) 라이브 하늘 별 탭 경로 — 시각을 여름밤으로 옮겨 베가가 뜨게 한 뒤 탭
        try:
            pg.evaluate("() => { location.hash = '#live'; }")
            pg.wait_for_timeout(400)
            pg.evaluate("() => window.OneulBam.setViewDate('2026-08-15', '22:00')")
            pg.wait_for_timeout(1500)
            pg.evaluate("() => window.OneulBam.aimAt('star', '베가')")
            pg.wait_for_timeout(3000)
            box = pg.locator('#liveStage').bounding_box()
            if box:
                pg.mouse.click(box['x'] + box['width'] / 2, box['y'] + box['height'] / 2)
                pg.wait_for_timeout(1200)
            opened = pg.evaluate("() => { const b=document.getElementById('liveInfo'); return b && !b.hidden; }")
            print('\n[라이브 베가(여름밤)] 정보 시트 열림:', opened)
            if opened:
                wait_gallery(pg, '#liGallery .sg')
                st = gallery_stats(pg, '#liGallery .sg')
                audit('라이브 베가(여름밤)', st, results, pg)
                pg.screenshot(path=str(OUT / ('gallery-vega-sheet-%s.png' % (BASE or 'vercel').replace('https://', '').replace('/', '_'))))
        except Exception as e:
            print('  ! 라이브 베가 실패:', str(e)[:200])

        # 4) 라이브 하늘 정보 객체와 같은 모양(type 없음)으로 직접 갤러리 생성
        try:
            pg.evaluate("() => { const b=document.getElementById('liveInfo'); if (b) b.hidden = true; }")
            probe = pg.evaluate(JS_PROBE)
            pg.wait_for_timeout(1500)
            for i, c in enumerate(probe):
                pg.wait_for_function(
                    "(i) => { const f = document.querySelectorAll('#probeHost .sg')[i];"
                    " return !!f && !!f.__gallery && !f.__gallery.loading; }",
                    arg=i, timeout=90000)
                st = gallery_stats(pg, '#probeHost .sg:nth-child(%d)' % (i + 1))
                audit('합성 ' + c['tag'], st, results, pg)
        except Exception as e:
            print('  ! 합성 객체 실패:', str(e)[:200])

        print('\n콘솔/페이지 오류:', len(errors))
        for e in errors[:15]:
            print('  ', e[:200])
        b.close()
    tag = (BASE or 'vercel').replace('https://', '').replace('/', '_') if LIVE else 'local'
    (OUT / ('gallery-report-%s.json' % tag)).write_text(
        json.dumps({'results': results, 'errors': errors}, ensure_ascii=False, indent=1), encoding='utf-8')
    if srv:
        srv.shutdown()


if __name__ == '__main__':
    main()
