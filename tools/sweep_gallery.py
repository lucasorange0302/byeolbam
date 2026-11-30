#!/usr/bin/env python3
"""도감 전체 갤러리 회귀 점검 — 지정 구간의 천체를 차례로 열어 사진 수·구성을 기록한다."""
import json, pathlib, threading, http.server, socketserver, functools, sys, re

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path('/workspace/tmp/shots')
OUT.mkdir(parents=True, exist_ok=True)
_raw = sys.argv[1:]
PORT = int(_raw[_raw.index('--port') + 1]) if '--port' in _raw else 8819

IDS = ['m42', 'betelgeuse', 'rigel', 'm45', 'sirius', 'm35', 'aldebaran', 'm1', 'm31', 'm33',
       'm44', 'm51', 'm104', 'm81', 'm82', 'regulus', 'vega', 'deneb', 'altair', 'm13',
       'm57', 'm27', 'm8', 'm20', 'm11', 'albireo', 'm15', 'proxima', 'barnard', 'k218b',
       'mercury', 'venus', 'mars', 'jupiter', 'saturn', 'uranus', 'neptune', 'moon']

BAD = ['las vegas', 'vegas', 'artist', 'concept', 'illustration', 'artwork', 'painting',
       'drawing', 'diagram', 'chart', 'infographic', 'poster', 'rendering', 'simulation',
       'rocket', 'launch', 'spacecraft', 'astronaut', 'crew', 'logo', 'banner',
       'elevation map', 'coverage', 'locations of', 'comparison of', 'reprojections',
       'lockheed', 'turret', 'aircraft']


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    handler = functools.partial(Quiet, directory=str(ROOT))
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', PORT), handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def main():
    argv = [a for a in _raw if a.lstrip('-').isdigit() and a != str(PORT)][:2]
    a0 = int(argv[0]) if argv else 0
    a1 = int(argv[1]) if len(argv) > 1 else len(IDS)
    ids = IDS[a0:a1]
    srv = serve()
    errors = []
    rows = {}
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
        pg.goto('http://127.0.0.1:%d/mobile.html' % PORT, wait_until='load')
        pg.wait_for_timeout(1200)
        pg.evaluate("() => { location.hash = '#catalog'; }")
        pg.wait_for_timeout(600)
        for oid in ids:
            pg.evaluate("() => { const m=document.getElementById('modal'); if (m) m.hidden=true; }")
            pg.evaluate("(id) => window.OneulBam.openObject(id)", oid)
            pg.wait_for_timeout(300)
            try:
                pg.wait_for_function(
                    "() => { const f = document.querySelector('#modalBody .sg');"
                    " return !!f && !!f.__gallery && !f.__gallery.loading; }", timeout=90000)
                items = pg.evaluate("""() => document.querySelector('#modalBody .sg').__gallery.items
                    .map(x => ({title: x.title, credit: x.credit, src: x.src}))""")
            except Exception as e:
                rows[oid] = {'error': str(e)[:120]}
                print('%-11s ! %s' % (oid, str(e)[:90]), flush=True)
                continue
            flag = []
            for it in items:
                hay = (it['title'] + ' ' + it['credit'] + ' ' + it['src']).lower()
                for w in BAD:
                    if w in hay:
                        flag.append(it['title'][:50] + ' → ' + w)
            rows[oid] = {'count': len(items), 'flagged': flag,
                         'titles': [it['title'][:64] for it in items]}
            print('%-11s %2d장  %s%s' % (oid, len(items),
                                         '의심 ' + str(flag) if flag else '',
                                         '' if len(items) >= 5 else '  << 5장 미만'), flush=True)
        print('오류', errors[:6])
        b.close()
    srv.shutdown()
    (OUT / ('sweep-%d-%d.json' % (PORT, a0))).write_text(
        json.dumps({'rows': rows, 'errors': errors}, ensure_ascii=False, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main()
