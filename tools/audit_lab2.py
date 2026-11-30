#!/usr/bin/env python3
"""학습관 실험실 전수 감사 — 별너울 (2026-11-28 개정판)

  1) 물리·수치 대조 : 각 실험의 readout 을 파이썬 독립 계산과 비교
  2) 캔버스 글자     : fillText 를 가로채 **실험 하나의 캔버스 안에서만**
                      잘린 글자·겹친 글자를 찾음 (이전 판은 페이지 전체를 섞었음)
  3) 화면 넘침       : .sim / 다이얼 값 / readout 의 scrollWidth 초과

  python3 tools/audit_lab2.py                 # 전체 (390x844)
  python3 tools/audit_lab2.py --only physics
  python3 tools/audit_lab2.py --only layout --viewport 320x568
결과: tools/out/audit_lab2.json
"""
import argparse, json, math, os, pathlib, re, threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'tools' / 'out'
OUT.mkdir(parents=True, exist_ok=True)
PORT = int(os.environ.get('AUDIT_PORT', '8831'))

C_KMS = 299792.458
SIGMA = 5.670374419e-8
AU_PC = 206264.806
LY_PC = 3.26156

PATCH = r"""
(() => {
  const P = CanvasRenderingContext2D.prototype;
  if (P.__auditPatched) return;
  P.__auditPatched = true;
  const ft = P.fillText, cr = P.clearRect, beg = P.beginPath;
  window.__fig = new Map();
  function list(cv) { let a = window.__fig.get(cv); if (!a) { a = []; window.__fig.set(cv, a); } return a; }
  P.clearRect = function () {
    const a = window.__fig.get(this.canvas);
    if (a) a.length = 0;
    return cr.apply(this, arguments);
  };
  P.fillText = function (text, x, y) {
    try {
      const cv = this.canvas;
      const cw = cv.clientWidth || cv.width, ch = cv.clientHeight || cv.height;
      const m = this.measureText(String(text));
      const fs = parseFloat((this.font || '').match(/([\d.]+)px/)?.[1] || '12');
      const w = m.width;
      let l = x, r = x + w;
      const al = this.textAlign;
      if (al === 'center') { l = x - w / 2; r = x + w / 2; }
      else if (al === 'right' || al === 'end') { l = x - w; r = x; }
      list(cv).push({ t: String(text), l: +l.toFixed(1), r: +r.toFixed(1),
                      y: +y.toFixed(1), tp: +(y - fs * 0.55).toFixed(1), bt: +(y + fs * 0.55).toFixed(1),
                      w: +w.toFixed(1), fs: fs, cw: cw, ch: ch });
    } catch (e) { }
    return ft.apply(this, arguments);
  };
  window.__figFor = (cv) => (window.__fig.get(cv) || []).slice();
  window.__figDump = () => { const out = []; window.__fig.forEach(a => a.forEach(o => out.push(o))); return out; };
})();
"""


# ============================================================ 독립 계산식
def solar_dec(month):
    days = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    d = days[month - 1] + 15
    lam = math.radians((d - 80) / 365.2422 * 360)
    return math.degrees(math.asin(math.sin(math.radians(23.4393)) * math.sin(lam)))


def day_len(lat, dec):
    p, d = math.radians(lat), math.radians(dec)
    c = -math.tan(p) * math.tan(d)
    if c <= -1:
        return 24.0
    if c >= 1:
        return 0.0
    return 2 * math.degrees(math.acos(c)) / 15.0


def ref_moon(day, inc, node):
    syn = 29.530589
    k = (1 - math.cos(2 * math.pi * day / syn)) / 2
    elong = 360.0 * day / syn
    phase = (180 - elong) % 360
    beta = inc * math.sin(math.radians(360.0 * day / syn + node))
    return dict(bright=k, phase=phase % 360, beta=beta)


def ref_moonmid(day, inc, node):
    syn = 29.530589
    sid = day * 27.321661 / syn
    beta = inc * math.sin(math.radians(360.0 * day / syn + node))
    bnew = inc * math.sin(math.radians(node))
    return dict(sid=sid, beta=beta, bnew=bnew)


def ref_hr(M):
    L = 0.23 * M ** 2.3 if M < 0.43 else (M ** 4 if M < 2 else 1.4 * M ** 3.5)
    R = M ** 0.8 if M < 1 else M ** 0.6
    return dict(L=L, R=R, T=5772 * (L / (R * R)) ** 0.25, life=1e10 * M ** -2.5)


def ref_redshift(z):
    v = z * C_KMS if z < 0.3 else C_KMS * ((1 + z) ** 2 - 1) / ((1 + z) ** 2 + 1)
    n = 400
    s = 0.0
    for i in range(n):
        z1, z2 = z * i / n, z * (i + 1) / n
        f = lambda zz: 1 / math.sqrt(0.3 * (1 + zz) ** 3 + 0.7)
        s += (f(z1) + f(z2)) / 2 * (z2 - z1)
    dc = C_KMS / 70.0 * s
    return dict(v=v, dL=(1 + z) * dc)


def circle_overlap(r1, r2, d):
    if d >= r1 + r2:
        return 0.0
    if d <= abs(r1 - r2):
        return math.pi * min(r1, r2) ** 2
    a1 = math.acos(max(-1, min(1, (d * d + r1 * r1 - r2 * r2) / (2 * d * r1))))
    a2 = math.acos(max(-1, min(1, (d * d + r2 * r2 - r1 * r1) / (2 * d * r2))))
    return r1 * r1 * (a1 - math.sin(2 * a1) / 2) + r2 * r2 * (a2 - math.sin(2 * a2) / 2)


def ref_transit(k, b, P):
    aRs = 215.032 * (P / 365.256) ** (2 / 3)
    dur = P / math.pi * math.asin(min(1.0, math.sqrt((1 + k) ** 2 - b * b) / aRs))
    return dict(depth=circle_overlap(1.0, k, b) / math.pi, dur_h=dur * 24)


def ref_rv(mp, P, e):
    a = (P / 365.256) ** (2 / 3)
    return dict(K=28.4329 * mp * a ** -0.5 / math.sqrt(1 - e * e), a=a)


def num(text):
    if text is None:
        return None
    t = str(text).replace('\u2212', '-').replace('−', '-')
    m = re.search(r'-?[\d,]+(?:\.\d+)?', t)
    if not m:
        return None
    return float(m.group(0).replace(',', ''))


def num_exp(text):
    """'9.5e-8' 형태"""
    if text is None:
        return None
    m = re.search(r'([\d.]+)e([-+]?\d+)', str(text))
    return float(m.group(1)) * 10 ** int(m.group(2)) if m else None


def pick(rows, key):
    for lab, val in rows:
        if key in lab:
            return val
    return None


def pick_lab(rows, key):
    for lab, val in rows:
        if key in lab:
            return lab
    return None


# ================================================================ 페이지 도구
JS_SET = """
([id, patch]) => {
  const s = (window.Learn.sims || []).find(x => x.id === id);
  if (!s) return null;
  Object.keys(patch).forEach(k => { s.S[k] = patch[k]; });
  s.render();
  const rows = Array.from(s.wrap.querySelectorAll('.sim-ro')).map(r => [
    r.querySelector('span')?.textContent.trim() || '',
    r.querySelector('strong')?.textContent.trim() || ''
  ]);
  return rows;
}
"""

JS_LAYOUT = """
(id) => {
  const s = (window.Learn.sims || []).find(x => x.id === id);
  if (!s) return null;
  const cv = s.wrap.querySelector('canvas');
  const dump = window.__figFor(cv).filter(o => o.t.trim());
  const clipped = [], overlap = [];
  dump.forEach(o => {
    if (o.l < -1 || o.r > o.cw + 1 || o.tp < -1 || o.bt > o.ch + 1) clipped.push(o);
  });
  for (let i = 0; i < dump.length; i++) {
    for (let j = i + 1; j < dump.length; j++) {
      const a = dump[i], b = dump[j];
      const ix = Math.min(a.r, b.r) - Math.max(a.l, b.l);
      const iy = Math.min(a.bt, b.bt) - Math.max(a.tp, b.tp);
      if (ix > 1.5 && iy > 1.5) overlap.push({a: a.t, b: b.t, ix: +ix.toFixed(1), iy: +iy.toFixed(1)});
    }
  }
  const card = s.wrap;
  const spill = [];
  card.querySelectorAll('.sim-ctrl.is-dial').forEach(c => {
    const cr = c.getBoundingClientRect();
    const v = c.querySelector('.dial-val');
    if (!v) return;
    const r = v.getBoundingClientRect();
    if (r.left < cr.left - 1 || r.right > cr.right + 1 || r.bottom > cr.bottom + 1)
      spill.push({text: v.textContent, dl: Math.round(cr.left - r.left), dr: Math.round(r.right - cr.right)});
  });
  const ovf = [];
  card.querySelectorAll('*').forEach(el => {
    if (el.scrollWidth > el.clientWidth + 1 && el.clientWidth > 0) {
      const cs = getComputedStyle(el);
      if (cs.overflowX === 'auto' || cs.overflowX === 'scroll') return;
      ovf.push({cls: (el.className || '').toString().slice(0, 30), sw: el.scrollWidth, cw: el.clientWidth,
                t: (el.textContent || '').trim().slice(0, 40)});
    }
  });
  return {w: cv.clientWidth, h: cv.clientHeight, texts: dump.length,
          clipped, overlap, spill, overflow: ovf.slice(0, 6),
          pageOverflow: document.documentElement.scrollWidth - document.documentElement.clientWidth};
}
"""

JS_IDS = "() => (window.Learn.sims || []).map(s => s.id)"


class Q(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


CHECKS = []


def chk(sim, label, expected, actual, tol, note=''):
    CHECKS.append(dict(sim=sim, label=label, expected=expected, actual=actual, tol=tol, note=note))


def compare_physics(pg, ids):
    def rows(sid, patch):
        return pg.evaluate(JS_SET, [sid, patch]) or []

    if 'moon' in ids:
        for d in [0, 3.7, 7.4, 11.0, 14.75, 22.1, 29.4]:
            r = rows('moon', {'day': d, 'tilt': 5.145, 'node': 18})
            ref = ref_moon(d, 5.145, 18)
            chk('moon', f'밝은 비율 d={d}', round(ref['bright'] * 100), num(pick(r, '밝은 비율')), 1.6)
            chk('moon', f'위상각 d={d}', round(ref['phase']) % 360, num(pick(r, '위상각')), 1.6)
            chk('moon', f'황위 β d={d}', round(ref['beta'], 2), num(pick(r, '황위')), 0.02)
        chk('moon', '삭망월 표기', 29.53, num(pick(rows('moon', {'day': 7.4}), '한 달')), 0.02)

    if 'moonMid' in ids:
        for d in [0.0, 5.0, 14.765, 22.0, 29.5]:
            for inc in [0.0, 5.145, 9.0]:
                r = rows('moonMid', {'syn': d, 'inc': inc, 'node': 25})
                ref = ref_moonmid(d, inc, 25)
                chk('moonMid', f'항성월 환산 d={d} i={inc}', round(ref['sid'], 1), num(pick(r, '항성월')), 0.06)
                chk('moonMid', f'황위 β d={d} i={inc}', round(ref['beta'], 2), num(pick(r, '황위')), 0.02)

    if 'seasons' in ids:
        for m in range(1, 13):
            for lat in [-66, -33, 0, 37, 66]:
                r = rows('seasons', {'month': m, 'lat': lat})
                dec = solar_dec(m)
                chk('seasons', f'적위 m={m}', round(dec, 1), num(pick(r, '적위')), 0.15)
                chk('seasons', f'정오고도 m={m} lat={lat}', round(90 - abs(lat - dec)), num(pick(r, '정오 태양 고도')), 1.0)
                dl = pick(r, '낮 길이') or ''
                mm = re.search(r'(\d+)\s*시간\s*(\d+)\s*분', dl)
                got = (int(mm.group(1)) + int(mm.group(2)) / 60) if mm else (24.0 if '24' in dl else (0.0 if '0시간' in dl else None))
                chk('seasons', f'낮길이 m={m} lat={lat}', round(day_len(lat, dec), 2), round(got, 2) if got is not None else None, 0.09)

    if 'parallax' in ids:
        for d in [0.2, 0.5, 1.0, 1.3, 4.0, 10.0]:
            r = rows('parallax', {'dpc': d})
            chk('parallax', f'p d={d}', 1 / d, num(pick(r, '연주시차')), 0.006)
            chk('parallax', f'광년 d={d}', d * LY_PC, num(pick(r, '광년')), 0.02)
            chk('parallax', f'2p d={d}', 2 / d, num(pick(r, '관측된')), 0.012)

    if 'kepler' in ids:
        for a in [0.3, 1.0, 4.0, 9.5, 40.0]:
            for e in [0.0, 0.25, 0.85]:
                r = rows('kepler', {'a': a, 'e': e})
                chk('kepler', f'T a={a}', round(a ** 1.5, 2), num(pick(r, '공전 주기')), 0.011)
                chk('kepler', f'속도비 e={e}', round(math.sqrt((1 + e) / (1 - e)), 2), num(pick(r, '속도비')), 0.011)

    if 'hr' in ids:
        for m in [0.1, 0.2, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0]:
            r = rows('hr', {'mass': m})
            ref = ref_hr(m)
            chk('hr', f'광도 M={m}', round(ref['L'], 6), num(pick(r, '광도')), max(0.002, ref['L'] * 0.01))
            chk('hr', f'온도 M={m}', round(ref['T']), num(pick(r, '표면 온도')), 1.5)
            chk('hr', f'반지름 M={m}', round(ref['R'], 3), num(pick(r, '반지름')), 0.011)
            life = pick(r, '수명') or ''
            if '조' in life:
                got = num(life) * 1e12 / 1e10
            elif '억' in life:
                got = num(life) * 1e8 / 1e10
            elif '백만' in life:
                got = num(life) * 1e6 / 1e10
            else:
                got = None
            chk('hr', f'수명 M={m}', round(ref['life'] / 1e10, 2), round(got, 2) if got is not None else None, max(0.02, ref['life'] / 1e10 * 0.02))

    if 'redshift' in ids:
        for z in [0.0, 0.01, 0.05, 0.1, 0.3, 1.0]:
            r = rows('redshift', {'z': z})
            ref = ref_redshift(z)
            chk('redshift', f'후퇴속도 z={z}', ref['v'], num(pick(r, '후퇴 속도')), max(1.2, ref['v'] * 0.01))
            chk('redshift', f'거리 z={z}', ref['dL'], num(pick(r, '거리')), max(0.6, ref['dL'] * 0.01))
            ha = (pick(r, 'Hα') or '').split('→')[-1]
            chk('redshift', f'Hα z={z}', 656.3 * (1 + z), num(ha), 0.11)

    if 'planck' in ids:
        for T in [1000, 3000, 5772, 10000, 30000]:
            r = rows('planck', {'temp': T})
            chk('planck', f'최대파장 T={T}', round(2.898e6 / T), num(pick(r, '최대 복사 파장')), 1.0)
            chk('planck', f'σT⁴ T={T}', round(SIGMA * T ** 4 / 1e6, 1), num(pick(r, '복사 에너지')), 0.15)

    if 'transit' in ids:
        for k in [0.01, 0.06, 0.15, 0.2]:
            for b in [0.0, 0.2, 0.85, 0.95, 1.0]:
                for P in [1.0, 10.0, 60.0]:
                    r = rows('transit', {'rp': k, 'b': b, 'P': P})
                    ref = ref_transit(k, b, P)
                    chk('transit', f'깊이 k={k} b={b} P={P}', round(ref['depth'] * 100, 3), num(pick(r, '광도 감소 깊이')), 0.004)
                    chk('transit', f'지속 k={k} b={b} P={P}', round(ref['dur_h'], 2), num(pick(r, '식 지속 시간')), 0.02)

    if 'rv' in ids:
        for mp in [0.05, 0.1, 1.0, 5.0, 10.0]:
            for P in [1.0, 10.0, 365.0, 1000.0]:
                for e in [0.0, 0.3, 0.8]:
                    r = rows('rv', {'mp': mp, 'P': P, 'e': e})
                    ref = ref_rv(mp, P, e)
                    chk('rv', f'K mp={mp} P={P} e={e}', round(ref['K'], 3), num(pick(r, '반진폭')), max(0.051, ref['K'] * 0.01))
                    chk('rv', f'a P={P}', round(ref['a'], 3), num(pick(r, '장반경')), 0.0016)

    if 'nebula' in ids:
        for t in [0, 20, 50, 80, 100]:
            r = rows('nebula', {'t': t})
            flat = pick(r, '편평도') or ''
            mm = re.search(r'1\s*:\s*([\d,]+)', flat)
            expect = 1 / max(0.04, 1 - 0.96 * (t / 100) ** 1.25)
            chk('nebula', f'편평도 t={t}', round(expect), int(mm.group(1).replace(',', '')) if mm else None, 1)
            chk('nebula', f'중심온도 있음 t={t}', True, pick(r, '중심 온도') is not None, 0)


def summarize():
    bad = []
    for c in CHECKS:
        exp, act = c['expected'], c['actual']
        if exp is None:
            continue
        if act is None:
            c['ok'] = False
            bad.append(c)
            continue
        ok = abs(float(act) - float(exp)) <= max(c['tol'], abs(float(exp)) * 1e-9) + 1e-9
        c['ok'] = ok
        if not ok:
            bad.append(c)
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', default='all', choices=['all', 'layout', 'physics'])
    ap.add_argument('--viewport', default='390x844')
    ap.add_argument('--page', default='')
    args = ap.parse_args()
    vw, vh = [int(x) for x in args.viewport.split('x')]
    page = args.page or ('mobile.html' if vw < 800 else 'desktop.html')

    srv = ThreadingHTTPServer(('127.0.0.1', PORT), partial(Q, directory=str(ROOT)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = 'http://127.0.0.1:%d/' % PORT
    report = {}
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            ctx = b.new_context(viewport={'width': vw, 'height': vh}, device_scale_factor=1,
                                has_touch=vw < 800, is_mobile=vw < 800)
            pg = ctx.new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.on('console', lambda m: errs.append('console:' + m.text) if m.type == 'error' else None)
            pg.add_init_script(PATCH)
            pg.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
            pg.goto(base + page + '#learn', wait_until='load')
            pg.wait_for_timeout(2200)
            pg.evaluate("""() => {
              const fv = document.getElementById('firstVisit');
              if (fv && !fv.hidden) { const k = fv.querySelector('[data-fv="keep"]'); if (k) k.click(); }
              const w = document.getElementById('bwWelcome'); if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); }
            }""")
            # 모든 단계의 실험을 만듭니다
            for lv in pg.evaluate("() => Array.from(document.querySelectorAll('.learn-level')).map(b => b.getAttribute('data-level'))"):
                pg.evaluate("(lv) => document.querySelector('.learn-level[data-level=\"' + lv + '\"]').click()", lv)
                pg.wait_for_timeout(220)
                n = pg.evaluate("() => document.querySelectorAll('#learnUnits .learn-unit').length")
                for i in range(n):
                    pg.evaluate("""(i) => { const u=document.querySelectorAll('#learnUnits .learn-unit')[i];
                        const h=u.querySelector('.learn-unit-head');
                        if (h.getAttribute('aria-expanded')==='false' && u.querySelector('[data-sim-host]')) h.click(); }""", i)
                pg.wait_for_timeout(120)
            pg.wait_for_timeout(800)
            ids = pg.evaluate(JS_IDS)
            report['ids'] = ids
            print('실험 id:', ', '.join(ids))

            if args.only in ('all', 'layout'):
                lay = []
                for sid in ids:
                    pg.evaluate("(id) => { const s = window.Learn.sims.find(x => x.id === id); s.wrap.scrollIntoView({block:'center'}); }", sid)
                    pg.wait_for_timeout(260)
                    r = pg.evaluate(JS_LAYOUT, sid)
                    r['sim'] = sid
                    lay.append(r)
                    print('[%s] 글자 %d · 잘림 %d · 겹침 %d · 다이얼밖 %d · 넘침 %d · 페이지가로 %d' %
                          (sid, r['texts'], len(r['clipped']), len(r['overlap']), len(r['spill']), len(r['overflow']), r['pageOverflow']))
                    for o in r['clipped'][:4]:
                        print('    잘림:', o['t'], 'x', o['l'], '~', o['r'], '/ 폭', o['cw'])
                    for o in r['overlap'][:4]:
                        print('    겹침:', o['a'], '↔', o['b'])
                report['layout'] = lay

            if args.only in ('all', 'physics'):
                CHECKS.clear()
                compare_physics(pg, ids)
                bad = summarize()
                report['checks'] = CHECKS
                total = len([c for c in CHECKS if c['expected'] is not None])
                print('\n수치 대조 %d건 · 불일치 %d건' % (total, len(bad)))
                for c in bad[:40]:
                    print('  ✗', c['sim'], c['label'], '기대', c['expected'], '실제', c['actual'], c.get('note', ''))

            report['errors'] = errs[:20]
            if errs:
                print('콘솔 오류:', errs[:5])
            b.close()
    finally:
        srv.shutdown()
    (OUT / 'audit_lab2.json').write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
    print('보고서:', OUT / 'audit_lab2.json')


if __name__ == '__main__':
    main()
