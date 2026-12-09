#!/usr/bin/env python3
"""배포 사이트 검증 — 베가·시리우스·M42·M31·목성 갤러리의 모든 사진 URL/제목/출처를 출력한다.

  python3 tools/live_check.py https://parallax-kr.vercel.app
  python3 tools/live_check.py https://lucasorange0302.github.io/parallax
"""
import json, pathlib, sys

from playwright.sync_api import sync_playwright

OUT = pathlib.Path('/workspace/tmp/shots')
OUT.mkdir(parents=True, exist_ok=True)
BASE = sys.argv[1].rstrip('/')
_rest = sys.argv[2:]
ONLY = None
if '--ids' in _rest:
    ONLY = _rest[_rest.index('--ids') + 1].split(',')
WITH_SHEET = '--no-sheet' not in _rest
SUFFIX = _rest[_rest.index('--tag') + 1] if '--tag' in _rest else ''

BAD_PAT = ['las vegas', 'vegas', 'artist', 'concept', 'illustration', 'artwork', 'painting',
           'drawing', 'diagram', 'chart', 'infographic', 'poster', 'rendering', 'simulation',
           'rocket', 'launch', 'spacecraft', 'astronaut', 'crew', 'logo', 'banner',
           'elevation map', 'coverage', 'locations of', 'comparison of', 'reprojections',
           'lockheed', 'turret', 'aircraft', 'selfie', 'pennsylvania']


def main():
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
        pg.goto(BASE + '/', wait_until='load')
        pg.wait_for_timeout(1500)
        print('열림:', pg.url, '|', pg.title(), flush=True)
        pg.evaluate("() => { location.hash = '#catalog'; }")
        pg.wait_for_timeout(800)

        def grab(sel):
            return pg.evaluate("""(sel) => {
              const f = document.querySelector(sel);
              const S = f.__gallery;
              return {n: S.items.length, state: f.getAttribute('data-state'),
                      items: S.items.map(x => ({title: x.title, credit: x.credit, src: x.src}))};
            }""", sel)

        targets = [('베가', 'vega'), ('시리우스', 'sirius'), ('M42 오리온', 'm42'),
                   ('M31 안드로메다', 'm31'), ('목성', 'jupiter')]
        if ONLY:
            targets = [t for t in targets if t[1] in ONLY]
        for label, oid in targets:
            pg.evaluate("() => { const m=document.getElementById('modal'); if (m) m.hidden=true; }")
            pg.evaluate("(id) => window.OneulBam.openObject(id)", oid)
            pg.wait_for_timeout(500)
            try:
                pg.wait_for_function("() => { const f=document.querySelector('#modalBody .sg');"
                                     " return !!f && !!f.__gallery && !f.__gallery.loading; }",
                                     timeout=90000)
                st = grab('#modalBody .sg')
                urls = [it['src'] for it in st['items']]
                oks = pg.evaluate("""(urls) => Promise.all(urls.map(u => new Promise(res => {
                    const im = new Image(); im.referrerPolicy='no-referrer';
                    const t = setTimeout(() => res('timeout'), 25000);
                    im.onload = () => { clearTimeout(t); res(im.naturalWidth > 0 ? 'ok' : 'zero'); };
                    im.onerror = () => { clearTimeout(t); res('error'); };
                    im.src = u; })))""", urls)
                flag = []
                print('\n=== [%s] %d장 · state=%s' % (label, st['n'], st['state']), flush=True)
                for it, ok in zip(st['items'], oks):
                    hay = (it['title'] + ' ' + it['credit'] + ' ' + it['src']).lower()
                    hits = [w for w in BAD_PAT if w in hay]
                    if hits:
                        flag.append((it['title'], hits))
                    print('  - [%s] %s' % (ok, it['title'][:80]), flush=True)
                    print('      %s' % it['credit'][:110], flush=True)
                    print('      %s' % it['src'][:150], flush=True)
                if flag:
                    print('  !! 의심:', flag, flush=True)
                results[label] = {'count': st['n'], 'state': st['state'], 'ok': oks,
                                  'flagged': flag, 'items': st['items']}
            except Exception as e:
                print('  ! %s 실패 %s' % (label, str(e)[:150]), flush=True)
                results[label] = {'error': str(e)[:150]}

        # 라이브 하늘 별 탭 경로
        if not WITH_SHEET:
            print('\n(live sheet 생략)', flush=True)
            print('콘솔/페이지 오류:', len(errors), flush=True)
            b.close()
            tag = BASE.replace('https://', '').replace('/', '_') + SUFFIX
            (OUT / ('live-report-%s.json' % tag)).write_text(
                json.dumps({'results': results, 'errors': errors}, ensure_ascii=False, indent=1), encoding='utf-8')
            return
        try:
            pg.evaluate("() => { const m=document.getElementById('modal'); if (m) m.hidden=true;"
                        " location.hash = '#live'; }")
            pg.wait_for_timeout(500)
            pg.evaluate("() => window.OneulBam.setViewDate('2026-08-15', '22:00')")
            pg.wait_for_timeout(1200)
            pg.evaluate("() => window.OneulBam.aimAt('star', '베가')")
            pg.wait_for_timeout(3000)
            box = pg.locator('#liveStage').bounding_box()
            if box:
                pg.mouse.click(box['x'] + box['width'] / 2, box['y'] + box['height'] / 2)
                pg.wait_for_timeout(1200)
            opened = pg.evaluate("() => { const b=document.getElementById('liveInfo'); return b && !b.hidden; }")
            print('\n[라이브 베가] 시트 열림:', opened, flush=True)
            if opened:
                pg.wait_for_function("() => { const f=document.querySelector('#liGallery .sg');"
                                     " return !!f && !!f.__gallery && !f.__gallery.loading; }",
                                     timeout=90000)
                st = grab('#liGallery .sg')
                urls = [it['src'] for it in st['items']]
                oks = pg.evaluate("""(urls) => Promise.all(urls.map(u => new Promise(res => {
                    const im = new Image(); im.referrerPolicy='no-referrer';
                    const t = setTimeout(() => res('timeout'), 25000);
                    im.onload = () => { clearTimeout(t); res(im.naturalWidth > 0 ? 'ok' : 'zero'); };
                    im.onerror = () => { clearTimeout(t); res('error'); };
                    im.src = u; })))""", urls)
                flag = []
                print('\n=== [라이브 시트 베가] %d장 · state=%s' % (st['n'], st['state']), flush=True)
                for it, ok in zip(st['items'], oks):
                    hay = (it['title'] + ' ' + it['credit'] + ' ' + it['src']).lower()
                    hits = [w for w in BAD_PAT if w in hay]
                    if hits:
                        flag.append((it['title'], hits))
                    print('  - [%s] %s' % (ok, it['title'][:80]), flush=True)
                    print('      %s' % it['credit'][:110], flush=True)
                    print('      %s' % it['src'][:150], flush=True)
                if flag:
                    print('  !! 의심:', flag, flush=True)
                results['라이브 시트 베가'] = {'count': st['n'], 'state': st['state'], 'ok': oks,
                                              'flagged': flag, 'items': st['items']}
                pg.screenshot(path=str(OUT / ('live-vega-sheet-%s.png' % BASE.replace('https://', '').replace('/', '_'))))
        except Exception as e:
            print('  ! 라이브 베가 실패', str(e)[:150], flush=True)

        print('\n콘솔/페이지 오류:', len(errors), flush=True)
        for e in errors[:8]:
            print('  ', e[:160], flush=True)
        b.close()
    tag = BASE.replace('https://', '').replace('/', '_') + SUFFIX
    (OUT / ('live-report-%s.json' % tag)).write_text(
        json.dumps({'results': results, 'errors': errors}, ensure_ascii=False, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main()
