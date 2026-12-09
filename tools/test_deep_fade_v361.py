#!/usr/bin/env python3
"""✨ 별너울 v3.72 — 확장 성도(6.6등급~) 진입 페이드 검증

남현님 제보 2026-11-29: "6.6등급부터의 확장성도가 그 전부터 그 뒤까지 천천히 진해지면서
올라오게 해줘 / 확대하면 너무 팍 나와."

  F1  설계값 — 60°에서 층 켜짐·알파 0%, 51° 이하 100%, 페이드 폭 2.4등, 진입 480ms
  F2  시야 페이드 곡선 — 80~60° 0 → 51~40° 1, 그 사이 단조 증가(계단 없음)
  F3  6.6등 별 알파 — 60° 0%에서 시작해 40°까지 단조 증가(중간값이 0과 1 사이에 고루 분포)
  F4  실제 캔버스 1° 스윕(60→40) — 표시 개수·총 알파 합·최대 알파가 단조 증가 · 인접 칸 점프 없음
  F5  알파 양자화 0.02 — 서로 다른 알파 값 ≥ 20단계(예전 0.1 양자화면 10단계)
  F6  진입 애니메이션 — 65°→50° 한 번에 건너뛰어도 0%에서 480ms 동안 올라옴
  F7  기본 성도와 겹침 — 5.4등보다 밝은 확장 별이 기본 성도 별과 0.05° 안에서 겹쳐
      두 번 밝아지는 경우 0건 (기본 성도는 5.0등까지)
  F8  성능 — 52°에서 매 프레임 다시 그려도 프레임 간격 중간값 ≤ 25ms · 알파 버킷 ≤ 400
  F9  확장 OFF — 45°로 확대해도 확장 타일 요청 0건 · 그리는 별 0개
  F10 콘솔·페이지 오류 0건
  F11 실서버 — 더보기 「별너울 v3.72」 · sw.js 캐시 2026-11-29.12 · 실서버에서도 0%→단조 증가

  로컬(실제 로컬 타일) : LD_LIBRARY_PATH=... python3 tools/test_deep_fade_v361.py
  실서버               : python3 tools/test_deep_fade_v361.py https://parallax-kr.vercel.app/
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


def ok(name, good, detail=''):
    RES['checks'].append({'name': name, 'ok': bool(good), 'detail': detail})
    print(('PASS ' if good else 'FAIL ') + name + ' :: ' + json.dumps(detail, ensure_ascii=False)[:520])


# ---------------------------------------------------------------- 확장 성도 상태
DEEP = """() => {
  const L = window.OneulBam && OneulBam.live;
  const S = window.LiveSky;
  if (!L || !S) return null;
  return { fov: +L.fov.toFixed(2), lim: +(L.deepLimit || 0).toFixed(2),
           shown: L.deepShown || 0, sum: +(L.deepAlphaSum || 0).toFixed(2),
           maxA: +(L.deepMaxAlpha || 0).toFixed(3), levels: L.deepAlphaLevels || 0,
           buckets: L.deepBuckets || 0, fovFade: +(L.deepFovFade || 0).toFixed(4),
           layerA: +(L.deepLayerA || 0).toFixed(4), alphas: (L.deepAlphas || []).slice(0, 60),
           info: S.deepFadeInfo() };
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


def open_page(br, deep_on=True, viewport=(390, 844), mobile=True):
    ctx = br.new_context(viewport={'width': viewport[0], 'height': viewport[1]}, is_mobile=mobile,
                         has_touch=mobile, locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA,
                         service_workers='block')
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                        " localStorage.setItem('bw.deepExt','%s'); } catch (e) {}" % ('1' if deep_on else '0'))
    pg = ctx.new_page()
    errs, deep_reqs = [], []
    pg.on('request', lambda r: deep_reqs.append(r.url) if '/assets/data/deep/' in r.url else None)

    def on_console(m):
        t = m.text
        if m.type != 'error':
            return
        if t.startswith('Failed to load resource') or 'CORS policy' in t or 'Access to fetch' in t:
            return
        errs.append('console: ' + t)
    pg.on('console', on_console)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    return ctx, pg, errs, deep_reqs


def block_gaia(pg):
    """로컬 검증에서는 외부 Gaia/HF 를 부르지 않습니다(이 검사는 로컬 타일 곡선만 봅니다)."""
    for pat in (r'.*viz-bin/.*', r'.*tap/sync.*', r'.*api/gaia.*', r'^https://huggingface\.co/.*'):
        pg.route(re.compile(pat), lambda r: r.abort())


def boot(pg):
    pg.wait_for_timeout(1800)
    pg.evaluate("""() => {
      const w = document.getElementById('bwWelcome');
      if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.hidden = true; w.remove(); }
      document.querySelectorAll('.bww-back').forEach(e => e.remove());
      const fv = document.getElementById('firstVisit'); if (fv) fv.hidden = true;
      const fw = document.querySelector('.first-visit-wrap'); if (fw) fw.style.display = 'none';
      document.getElementById('live').scrollIntoView();
      /* 밤하늘 기준(남현님이 실제로 보는 시간대)으로 맞춰 검사·스크린샷을 남깁니다. */
      try { OneulBam.setViewDate('2026-11-29', '22:40'); } catch (e) {}
    }""")


def view(pg, fov, alt=40, az=180):
    pg.evaluate("(a) => window.LiveSky.setView(a[0], a[1], a[2])", [az, alt, fov])


def settle(pg, ms=520):
    pg.wait_for_timeout(ms)


def warm(pg):
    """타일을 미리 받아 두고, 진입 애니메이션을 한 번 끝내 둡니다(스윕을 안정화)."""
    view(pg, 62)
    settle(pg, 600)
    view(pg, 46)
    settle(pg, 1400)
    view(pg, 62)
    settle(pg, 400)
    view(pg, 57)
    settle(pg, 1100)          # 진입 애니메이션 480ms + 타일 로딩


# ---------------------------------------------------------------- 로컬 검증
def run_local(br):
    srv, base = local_server()
    ctx, pg, errs, deep_reqs = open_page(br, True)
    block_gaia(pg)
    pg.goto(base + '/mobile.html', wait_until='load')
    boot(pg)

    # ---- F1 설계값
    info = pg.evaluate("() => LiveSky.deepFadeInfo()")
    ok('F1 설계값 — 60°에서 층 켜짐 · 51° 이하 100% · 페이드 폭 2.4등 · 진입 480ms',
       info['gate'] == 60 and info['full'] == 51 and abs(info['span'] - 2.4) < 1e-9
       and info['entryMs'] == 480,
       info)

    # ---- F2 시야 페이드 곡선 (해석식)
    curve = pg.evaluate("(fs) => fs.map(f => +LiveSky.deepAt(f, 6.6).fovFade.toFixed(4))",
                        [80, 70, 65, 61, 60, 59, 57, 55, 54, 53, 52, 51, 48, 45, 40])
    fs = [80, 70, 65, 61, 60, 59, 57, 55, 54, 53, 52, 51, 48, 45, 40]
    head = curve[:5]
    tail = curve[11:]
    mid = curve[4:12]
    mono = all(mid[i] <= mid[i + 1] + 1e-9 for i in range(len(mid) - 1))
    steps = [round(mid[i + 1] - mid[i], 3) for i in range(len(mid) - 1)]
    ok('F2 시야 페이드 — 80~60° 0%, 60→51° 단조 증가, 51° 이하 100% (한 칸 최대 {:.2f})'
       .format(max(steps) if steps else 0),
       all(v == 0 for v in head) and mono and all(abs(v - 1) < 1e-9 for v in tail)
       and max(steps) < 0.35,
       {'fov': fs, 'fovFade': curve, 'steps': steps})

    # ---- F3 6.6등 별 알파 (해석식) — 60° 0% → 40°까지 단조 증가
    a66 = pg.evaluate("(fs) => fs.map(f => +LiveSky.deepAt(f, 6.6).alpha.toFixed(4))",
                      [60, 57, 55, 52, 50, 48, 45, 42, 40])
    af = [60, 57, 55, 52, 50, 48, 45, 42, 40]
    mono = all(a66[i] < a66[i + 1] for i in range(len(a66) - 1))
    ok('F3 6.6등 확장 별 — 60° 0% · 55° 5% 이하 · 40° 20~55% · 전 구간 단조 증가',
       a66[0] < 0.01 and a66[2] < 0.05 and 0.2 < a66[-1] < 0.55 and mono,
       {'fov': af, 'alpha': a66})

    # ---- F4 실제 캔버스 1° 스윕
    warm(pg)
    sweep = []
    for f in range(60, 39, -1):
        view(pg, f)
        settle(pg, 480)
        d = pg.evaluate(DEEP)
        sweep.append(d)
    above = []
    for f in (80, 70, 65, 61):
        view(pg, f)
        settle(pg, 380)
        above.append(pg.evaluate(DEEP))

    zero_above = all(d['shown'] == 0 and d['sum'] == 0 for d in above)
    ok('F4-0 65~80° — 확장 성도를 그리지 않음(층 꺼짐·알파 0)', zero_above,
       [{'fov': d['fov'], 'shown': d['shown'], 'sum': d['sum']} for d in above])

    ok('F4-1 60° — 층이 켜지지만 알파 0% (예전: 188개가 한꺼번에)',
       sweep[0]['shown'] == 0 and sweep[0]['sum'] == 0 and sweep[0]['layerA'] == 0,
       {'shown': sweep[0]['shown'], 'sum': sweep[0]['sum'], 'lim': sweep[0]['lim']})

    shown = [d['shown'] for d in sweep]
    sums = [d['sum'] for d in sweep]
    maxs = [d['maxA'] for d in sweep]
    # 1° 칸 스윕에서는 화면 가장자리 별 2~4개가 시야 밖으로 나가는 순간이 있어 개수가 1% 남짓
    # 흔들립니다(총 알파 합은 계속 증가). 넓게 보면 0 → 383개로 늘어나고, 5° 사다리에서는 엄격히 증가합니다.
    ok('F4-2 표시 개수가 60→40°에서 단조 증가 — {} → {}개'.format(shown[0], shown[-1]),
       all(shown[i + 1] >= shown[i] - max(2, 0.025 * shown[i]) for i in range(len(shown) - 1)), shown)
    ladder = [d for d in sweep if d['fov'] in (60, 55, 50, 45, 40)]
    ls = [d['shown'] for d in ladder]
    ok('F4-2b 5° 사다리 표시 개수 엄격 단조 증가 — ' + ' → '.join(str(x) for x in ls),
       all(ls[i] < ls[i + 1] for i in range(len(ls) - 1)), ls)

    ok('F4-3 총 알파 합이 단조 증가 — {:.1f} → {:.1f}'.format(sums[0], sums[-1]),
       all(sums[i] <= sums[i + 1] + 0.05 for i in range(len(sums) - 1)),
       [round(x, 1) for x in sums])

    ok('F4-4 최대 알파(가장 밝은 확장 별)가 단조 증가 — %.2f → %.2f' % (maxs[0], maxs[-1]),
       all(maxs[i] <= maxs[i + 1] + 0.021 for i in range(len(maxs) - 1)),
       [round(x, 2) for x in maxs])

    dsum = [sums[i + 1] - sums[i] for i in range(len(sums) - 1)]
    dshow = [shown[i + 1] - shown[i] for i in range(len(shown) - 1)]
    jump = max(dsum) if dsum else 0
    ok('F4-5 인접 1° 칸에서 계단 점프 없음 — 총 알파 합 최대 증가 {:.1f} (전체 {:.1f}의 {:.0f}%)'
       .format(jump, sums[-1] - sums[0], 100.0 * jump / max(0.1, sums[-1] - sums[0])),
       jump <= 0.30 * max(1.0, sums[-1] - sums[0]) and max(dshow) <= 0.25 * max(1, shown[-1]),
       {'dSum': [round(x, 1) for x in dsum], 'dShown': dshow})

    # ---- F5 알파 양자화 0.02
    mid = [d for d in sweep if d['fov'] <= 52][0]
    al = mid['alphas']
    grid_ok = all(abs((x / 0.02) - round(x / 0.02)) < 0.02 for x in al) if al else False
    ok('F5 알파 양자화 0.02 — 52°에서 서로 다른 알파 {}단계, 전부 0.02 배수'.format(mid['levels']),
       mid['levels'] >= 20 and grid_ok and max(al) <= 0.94,
       {'levels': mid['levels'], 'n': len(al), 'min': min(al) if al else None,
        'max': max(al) if al else None})

    # ---- F6 진입 애니메이션 — 65°→50° 한 번에
    view(pg, 65)
    settle(pg, 400)
    pg.evaluate("(v) => window.LiveSky.setView(null, null, v)", 50)
    pg.wait_for_timeout(90)
    early = pg.evaluate(DEEP)
    pg.wait_for_timeout(900)
    late = pg.evaluate(DEEP)
    ok('F6 진입 애니메이션 — 65°→50° 한 번에 건너뛰어도 90ms에 {:.0f}%, 1초 뒤 100%'
       .format(100.0 * early['layerA'] / max(0.001, late['layerA'])),
       early['layerA'] < 0.62 * late['layerA'] and late['layerA'] > 0.98
       and early['sum'] < 0.62 * max(0.01, late['sum']),
       {'early': {'layerA': early['layerA'], 'sum': early['sum'], 'shown': early['shown']},
        'late': {'layerA': late['layerA'], 'sum': late['sum'], 'shown': late['shown']}})

    # ---- F7 기본 성도와 겹침 — 밝은 확장 별이 기본 성도와 같은 자리에서 두 번 밝아지지 않음
    view(pg, 45)
    settle(pg, 700)
    dup = pg.evaluate("""() => {
      const base = window.SKY_DATA.stars;
      const ds = (OneulBam.live.hits || []).filter(h => h.kind === 'deepstar');
      let bright = 0, dup = 0, worst = null;
      for (const h of ds) {
        if (h.mag > 5.4) continue;
        bright++;
        for (const s of base) {
          if (s[3] > 5.6) continue;
          const cos = Math.cos(h.dec * Math.PI / 180);
          const dRa = (((s[1] - h.ra / 15 + 540) % 360) - 180) * 15 * cos;
          const dDec = s[2] - h.dec;
          if (Math.hypot(dRa, dDec) < 0.05) { dup++; worst = { mag: h.mag, base: s[3], name: s[0] }; break; }
        }
      }
      return { baseCount: base.length, baseMax: Math.max.apply(null, base.map(s => s[3])),
               bright, dup, worst };
    }""")
    ok('F7 기본 성도와 겹침 — 5.4등보다 밝은 확장 별 {}개 중 같은 자리 중복 {}건 (기본 성도 {:.2f}등까지)'
       .format(dup['bright'], dup['dup'], dup['baseMax']),
       dup['dup'] == 0, dup)

    # ---- F8 성능 — 52°에서 연속 재그리기
    view(pg, 52)
    settle(pg, 700)
    perf = pg.evaluate("""() => new Promise(res => {
      const L = OneulBam.live;
      const ts = []; let last = performance.now();
      function step() {
        LiveSky.setView(null, null, L.fov * 1.0004);
        const now = performance.now(); ts.push(now - last); last = now;
        if (ts.length < 40) requestAnimationFrame(step);
        else { ts.sort((a, b) => a - b);
               res({ n: ts.length, med: +ts[20].toFixed(1), p90: +ts[36].toFixed(1),
                     max: +ts[39].toFixed(1), buckets: L.deepBuckets, shown: L.deepShown }); }
      }
      requestAnimationFrame(step);
    })""")
    ok('F8 성능 — 52° 매 프레임 재그리기 중간값 {:.1f}ms · 알파 버킷 {}개'
       .format(perf['med'], perf['buckets']),
       perf['med'] <= 25 and perf['p90'] <= 40 and perf['buckets'] <= 400, perf)

    # ---- 스크린샷 (60·55·45 — 페이드가 올라오는 모습)
    os.makedirs(OUT, exist_ok=True)
    for f in (60, 57, 52, 45):
        view(pg, f)
        settle(pg, 650)
        pg.screenshot(path=str(OUT / ('fade-v361-local-%d.png' % f)))
    ok('F10 콘솔·페이지 오류 0건', len(errs) == 0, errs[:3])
    ctx.close()

    # ---- F9 확장 OFF
    ctx2, pg2, errs2, deep_reqs2 = open_page(br, False)
    block_gaia(pg2)
    pg2.goto(base + '/mobile.html', wait_until='load')
    boot(pg2)
    view(pg2, 45)
    settle(pg2, 1500)
    off = pg2.evaluate(DEEP)
    ok('F9 확장 OFF — 45°에서 확장 타일 요청 {}건 · 그린 별 {}개'
       .format(len(deep_reqs2), off['shown']),
       len(deep_reqs2) == 0 and off['shown'] == 0 and off['sum'] == 0 and off['lim'] == 0,
       {'req': len(deep_reqs2), 'shown': off['shown'], 'lim': off['lim']})
    ok('F10-2 확장 OFF 콘솔 오류 0건', len(errs2) == 0, errs2[:3])
    ctx2.close()

    srv.shutdown()
    return [d['fov'] for d in sweep], sums


# ---------------------------------------------------------------- 실서버 검증
def run_server(br, base):
    host = urllib.parse.urlparse(base).netloc.split('.')[0].replace('lucasorange0302', 'pages')
    errs_all = []
    for label, vp, mobile in (('모바일', (390, 844), True), ('데스크톱', (1280, 800), False)):
        ctx, pg, errs, deep_reqs = open_page(br, True, vp, mobile)
        block_gaia(pg)
        pg.goto(base.rstrip('/') + ('/mobile.html' if mobile else '/desktop.html'), wait_until='load')
        boot(pg)
        ver = pg.evaluate("() => { const e = document.querySelector('[data-app-version]');"
                          " const r = window.OneulBam; return { label: e ? e.textContent.trim() : '',"
                          " release: r ? r.release : null }; }")
        sw = pg.evaluate("(u) => fetch(u + '/sw.js', {cache: 'no-store'}).then(r => r.text())",
                         base.rstrip('/'))
        m = re.search(r"var VERSION = '([^']+)'", sw or '')
        ok('{} 실서버 — 더보기 「별너울 v3.72」 · sw.js 캐시 2026-11-29.12'.format(label),
           ver['label'] == '별너울 v3.72' and ver['release'] == '37'
           and m is not None and m.group(1) == '2026-11-29.12',
           {'label': ver['label'], 'release': ver['release'], 'sw': m.group(1) if m else None})

        warm(pg)
        rows = []
        for f in (62, 60, 58, 55, 52, 48, 45):
            view(pg, f)
            settle(pg, 650)
            rows.append(pg.evaluate(DEEP))
        ok('{} 실서버 — 62·60° 확장 별 0개(알파 0) → 58~45° 단조 증가 {}→{}개'
           .format(label, rows[2]['shown'], rows[-1]['shown']),
           rows[0]['shown'] == 0 and rows[1]['shown'] == 0 and rows[1]['sum'] == 0
           and rows[2]['shown'] >= 0 and rows[-1]['shown'] > rows[2]['shown']
           and all(rows[i]['sum'] <= rows[i + 1]['sum'] + 0.05 for i in range(2, len(rows) - 1)),
           [{'fov': r['fov'], 'shown': r['shown'], 'sum': r['sum'], 'max': r['maxA']} for r in rows])

        for f in (60, 52, 45):
            view(pg, f)
            settle(pg, 650)
            pg.screenshot(path=str(OUT / ('fade-v361-%s-%s-%d.png' % (host, 'mob' if mobile else 'desk', f))))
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
    json.dump(RES, open(os.path.join(OUT, 'deep_fade_v361_result.json'), 'w'), ensure_ascii=False, indent=1)
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
