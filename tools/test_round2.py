#!/usr/bin/env python3
"""2단계 지역 선택 · 사진 갤러리 · 모바일 상단 바 · 강수량 표시를 실제 브라우저로 확인한다."""
import json, pathlib, threading, http.server, socketserver, functools

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path('/workspace/tmp/shots')
OUT.mkdir(parents=True, exist_ok=True)
PORT = 8811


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


def wait_gallery(page, sel, timeout=60000):
    page.wait_for_function(
        "(sel) => { const f = document.querySelector(sel);"
        "  return !!f && !!f.__gallery && !f.__gallery.loading; }", arg=sel, timeout=timeout)


def gallery_stats(page, sel):
    return page.evaluate("""(sel) => {
      const fig = document.querySelector(sel);
      if (!fig) return null;
      const S = fig.__gallery;
      const urls = S.items.map(x => x.src);
      const thumbs = Array.from(fig.querySelectorAll('.sg-thumb img'));
      return {
        loaded: S.items.length,
        attr: fig.getAttribute('data-loaded'),
        count: (fig.querySelector('.sg-count') || {}).textContent,
        thumbs: thumbs.length,
        thumbsReady: thumbs.filter(i => i.naturalWidth > 0).length,
        titles: S.items.map(x => (x.title || '').slice(0, 46)),
        urls: urls
      };
    }""", sel)


def verify_urls(page, urls):
    return page.evaluate("""(urls) => Promise.all(urls.map(u => new Promise(res => {
        const im = new Image();
        im.onload = () => res(im.naturalWidth > 0);
        im.onerror = () => res(false);
        im.src = u;
      }))).then(a => a.filter(Boolean).length)""", urls)


def main():
    srv = serve()
    errors = []
    summary = {}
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
        pg.goto(f'http://127.0.0.1:{PORT}/mobile.html', wait_until='load')
        pg.wait_for_timeout(1200)
        pg.evaluate("() => { location.hash = '#today'; }")
        pg.wait_for_timeout(900)

        head = pg.evaluate("""() => {
          const h = document.querySelector('.site-header');
          const bar = document.querySelector('.tabbar');
          return { headerH: Math.round(h.getBoundingClientRect().height),
                   headerDisplay: getComputedStyle(h).display,
                   headerPos: getComputedStyle(h).position,
                   tabbar: bar ? getComputedStyle(bar).display : 'none',
                   viewport: innerWidth,
                   pageScrollW: document.documentElement.scrollWidth };
        }""")
        print('모바일 헤더:', head)

        prov = pg.locator('#provinceSelect')
        print('시·도 옵션 수:', prov.locator('option').count(),
              '| 앞쪽:', prov.locator('option').all_text_contents()[:4],
              '| 끝:', prov.locator('option').all_text_contents()[-2:])
        prov.select_option('p:gyeonggi')
        pg.wait_for_timeout(500)
        dist = pg.locator('#districtSelect option').all_text_contents()
        print('경기도 2단계 옵션 수:', len(dist), '·', dist[:6])
        pg.select_option('#districtSelect', 'd:오산시')
        pg.wait_for_timeout(700)
        print('선택 좌표:', pg.evaluate("() => window.OneulBam.state.site"),
              '| 카드:', pg.inner_text('#summaryPlace'))

        pg.select_option('#provinceSelect', 'p:jeonnam')
        pg.wait_for_timeout(400)
        jn = pg.locator('#districtSelect option').all_text_contents()
        print('전남광주 2단계:', len(jn), jn[:4], '...', jn[-3:])
        pg.select_option('#provinceSelect', 'spots')
        pg.wait_for_timeout(400)
        print('관측 명소 모드:', pg.locator('#districtSelect option').count())

        overflow = pg.evaluate("""() => {
          const card = document.querySelector('#controlPanel');
          const cr = card.getBoundingClientRect();
          const bad = [];
          card.querySelectorAll('select, input, button').forEach(el => {
            const r = el.getBoundingClientRect();
            if (r.width && (r.right > cr.right + 0.5 || r.left < cr.left - 0.5))
              bad.push([el.id || el.tagName, Math.round(r.left), Math.round(r.right)]);
          });
          return { pageScrollW: document.documentElement.scrollWidth, clientW: document.documentElement.clientWidth,
                   panel: [Math.round(cr.left), Math.round(cr.right)], bad };
        }""")
        print('넘침 검사:', overflow)
        pg.screenshot(path=str(OUT / 'm390-top.png'))

        pg.click('#tabMore')
        pg.wait_for_timeout(400)
        print('더보기 메뉴:', pg.evaluate("""() => { const m=document.getElementById('moreMenu');
            const r=m.getBoundingClientRect();
            return {hidden:m.hidden, top:Math.round(r.top), bottom:Math.round(r.bottom),
                    vh:innerHeight, screenGroup:!!m.querySelector('.more-screen')}; }"""))
        pg.screenshot(path=str(OUT / 'm390-more.png'))
        pg.click('.more-screen [data-trigger="btnRed"]')
        pg.wait_for_timeout(300)
        print('레드라이트 켜짐:', pg.evaluate("() => document.body.classList.contains('red')"))
        pg.evaluate("() => document.getElementById('btnRed').click()")
        pg.wait_for_timeout(200)
        pg.screenshot(path=str(OUT / 'm390-headless.png'))

        pg.click('#tabBar a[data-nav="live"]')
        pg.wait_for_timeout(900)
        print('라이브 스테이지:', pg.evaluate("""() => { const s=document.querySelector('#live .live-stage');
            const r=s.getBoundingClientRect(); return {h:Math.round(r.height), top:Math.round(r.top), vh:innerHeight}; }"""))
        pg.screenshot(path=str(OUT / 'm390-live.png'))

        # 라이브 정보 시트 — 달을 조준하고 중앙을 눌러 연다
        pg.evaluate("() => window.OneulBam.aimAt('moon','')")
        pg.wait_for_timeout(2500)
        box = pg.locator('#liveStage').bounding_box()
        if box:
            pg.mouse.click(box['x'] + box['width'] / 2, box['y'] + box['height'] / 2)
            pg.wait_for_timeout(800)
        opened = pg.evaluate("() => { const b=document.getElementById('liveInfo'); return b && !b.hidden; }")
        print('라이브 정보 시트 열림:', opened)
        if opened:
            wait_gallery(pg, '#liGallery .sg')
            st = gallery_stats(pg, '#liGallery .sg')
            print('  라이브 시트 사진:', st['loaded'], '장 · 카운터', st['count'],
                  '· 실제 재확인', verify_urls(pg, st['urls']))
            pg.screenshot(path=str(OUT / 'm390-sheet.png'))
            pg.evaluate("() => document.getElementById('liveInfo').hidden = true")

        # 도감 모달
        pg.evaluate("() => { location.hash='#catalog'; }")
        pg.wait_for_timeout(800)
        for label, oid in [('목성', 'jupiter'), ('M42 오리온', 'm42'), ('M31 안드로메다', 'm31'),
                           ('베가', 'vega'), ('시리우스', 'sirius')]:
            pg.evaluate("() => { const m=document.getElementById('modal'); if (m) m.hidden=true; }")
            pg.evaluate("(id) => window.OneulBam.openObject(id)", oid)
            pg.wait_for_timeout(300)
            try:
                wait_gallery(pg, '#modalBody .sg')
                st = gallery_stats(pg, '#modalBody .sg')
                real = verify_urls(pg, st['urls'])
                print(f'  [{label}] items={st["loaded"]} data-loaded={st["attr"]} 카운터={st["count"]} '
                      f'썸네일 {st["thumbsReady"]}/{st["thumbs"]} 개별재확인={real}')
                print('      ', st['titles'][:6])
                summary[label] = st['loaded']
            except Exception as e:
                print('  !', label, '실패', str(e)[:160])
                summary[label] = None
        pg.screenshot(path=str(OUT / 'm390-modal.png'))

        # NGC 7000 — 하늘 전체 도감(spaceModal)
        pg.evaluate("() => { const m=document.getElementById('modal'); if (m) m.hidden=true; }")
        pg.fill('#c2q', 'NGC 7000')
        pg.wait_for_timeout(700)
        card = pg.locator('#c2grid [data-c2="NGC7000"]').first
        print('NGC7000 카드 수:', pg.locator('#c2grid .c2-card').count())
        if pg.locator('#c2grid .c2-card').count():
            card.click()
            pg.wait_for_timeout(400)
            try:
                wait_gallery(pg, '#smPhoto .sg')
                st = gallery_stats(pg, '#smPhoto .sg')
                real = verify_urls(pg, st['urls'])
                print(f'  [NGC 7000] items={st["loaded"]} data-loaded={st["attr"]} 카운터={st["count"]} '
                      f'개별재확인={real}')
                print('      ', st['titles'][:6])
                summary['NGC7000'] = st['loaded']
            except Exception as e:
                print('  ! NGC7000 실패', str(e)[:200])
                summary['NGC7000'] = None
            pg.screenshot(path=str(OUT / 'm390-spacemodal.png'))

        # 강수량
        pg.evaluate("""() => { const m=document.getElementById('spaceModal'); if (m) m.hidden=true;
            location.hash='#today'; }""")
        pg.wait_for_timeout(3000)
        print('강수 표시:', pg.evaluate("""() => {
          const cols = document.querySelectorAll('#cloudChart .cc-col').length;
          const rainbars = document.querySelectorAll('#cloudChart .cc-rain').length;
          const wet = document.querySelectorAll('#cloudChart .cc-col.is-wet').length;
          const line = document.querySelector('#cloudChart .cc-rainline');
          const foot = document.getElementById('cloudFoot');
          const pill = document.getElementById('cloudPill');
          const basis = document.getElementById('heroScoreBasis');
          return {cols, rainbars, wet, line: line ? line.textContent.slice(0, 140) : null,
                  foot: foot ? foot.textContent.slice(0, 160) : null,
                  pill: pill ? pill.textContent : null,
                  basis: basis ? basis.textContent : null};
        }"""))
        pg.screenshot(path=str(OUT / 'm390-cloud.png'))
        print('모바일 콘솔 오류:', len(errors), errors[:8])
        ctx.close()

        # 데스크톱
        errs2 = []
        ctx2 = b.new_context(viewport={'width': 1280, 'height': 900})
        pg2 = ctx2.new_page()
        pg2.on('console', lambda m: errs2.append('console:' + m.text) if m.type == 'error' else None)
        pg2.on('pageerror', lambda e: errs2.append('pageerror: ' + str(e)))
        pg2.goto(f'http://127.0.0.1:{PORT}/desktop.html', wait_until='load')
        pg2.wait_for_timeout(1500)
        print('데스크톱:', pg2.evaluate("""() => {
          const h=document.querySelector('.site-header');
          return {headerH: Math.round(h.getBoundingClientRect().height),
                  display: getComputedStyle(h).display,
                  nav: !!document.querySelector('#mainNav'),
                  tabbar: document.querySelector('.tabbar') ? getComputedStyle(document.querySelector('.tabbar')).display : 'none',
                  prov: document.querySelectorAll('#provinceSelect option').length,
                  dist: document.querySelectorAll('#districtSelect option').length,
                  overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth};
        }"""))
        pg2.screenshot(path=str(OUT / 'd1280-top.png'))
        pg2.evaluate("(id) => window.OneulBam.openObject(id)", 'm42')
        wait_gallery(pg2, '#modalBody .sg')
        st = gallery_stats(pg2, '#modalBody .sg')
        print('데스크톱 M42:', st['loaded'], '장 · 실제 재확인', verify_urls(pg2, st['urls']))
        pg2.screenshot(path=str(OUT / 'd1280-modal.png'))
        print('데스크톱 콘솔 오류:', len(errs2), errs2[:8])
        ctx2.close()
        b.close()
    srv.shutdown()
    print('SUMMARY', json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    main()
