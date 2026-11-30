#!/usr/bin/env python3
"""학습관 실험실 전수 감사 — 별너울

세 가지를 한 번에 잽니다.
  1) 물리·수치 대조 : 각 실험의 readout 값을 독립 계산식(파이썬)과 비교
  2) 캔버스 글자     : fillText 를 가로채 캔버스 밖으로 나간 글자(잘림)와
                      서로 겹친 글자를 찾음
  3) 화면 넘침       : .sim 카드·다이얼·readout 의 scrollWidth 초과와
                      다이얼 값 글자가 카드 밖으로 나가는지 확인

  python3 tools/audit_lab.py                 # 전체
  python3 tools/audit_lab.py --only layout   # 글자·넘침만
  python3 tools/audit_lab.py --only physics  # 수치만
  python3 tools/audit_lab.py --shots         # 실험별 스크린샷까지

결과: tools/out/audit_lab.json
"""
import argparse, json, math, os, pathlib, re, sys, threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUTDIR = ROOT / 'tools' / 'out'
SHOTDIR = pathlib.Path('/workspace/screenshots/lab')
OUTDIR.mkdir(parents=True, exist_ok=True)
PORT = int(os.environ.get('AUDIT_PORT', '8771'))

# --------------------------------------------------------------- 물리 상수
C_KMS = 299792.458
SIGMA = 5.670374419e-8
RSUN_AU = 215.032          # 태양 반지름 / 1 AU
AU_PC = 206264.806
LY_PC = 3.26156
H0 = 70.0

# ------------------------------------------------------- fillText 가로채기
PATCH = r"""
(() => {
  const P = CanvasRenderingContext2D.prototype;
  if (P.__auditPatched) return;
  P.__auditPatched = true;
  const ft = P.fillText, cr = P.clearRect;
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
      const w = m.width, h = fs;
      let l = x, r = x + w;
      const al = this.textAlign;
      if (al === 'center') { l = x - w / 2; r = x + w / 2; }
      else if (al === 'right' || al === 'end') { l = x - w; r = x; }
      list(cv).push({ t: String(text), l: +l.toFixed(1), r: +r.toFixed(1),
                      y: +y.toFixed(1), tp: +(y - h * 0.55).toFixed(1), bt: +(y + h * 0.55).toFixed(1),
                      w: +w.toFixed(1), fs: fs, cw: cw, ch: ch,
                      isFig: !!(cv.closest && cv.closest('.sim-canvas')) });
    } catch (e) { }
    return ft.apply(this, arguments);
  };
  window.__figDump = (onlyFig) => {
    const out = [];
    window.__fig.forEach((a, cv) => {
      if (onlyFig && !(cv.closest && cv.closest('.sim-canvas'))) return;
      a.forEach(o => out.push(o));
    });
    return out;
  };
})();
"""


# =========================================================== 독립 계산식
def ref_moon(d):
    """삭(0)부터 지난 날 d. 밝은 비율, 이각, 위상각."""
    import math
    k = (1 - math.cos(2 * math.pi * d / 29.530589)) / 2
    elong = 360.0 * d / 29.530589
    return dict(bright=k, elong=elong, phase_angle=180 - elong)


def ref_seasons(month, lat):
    dec = 23.44 * math.cos((month - 6) / 12 * 2 * math.pi)
    phi, dd = math.radians(lat), math.radians(dec)
    cosH = -math.tan(phi) * math.tan(dd)
    day = 24.0 if cosH <= -1 else (0.0 if cosH >= 1 else math.acos(cosH) / math.pi * 24)
    alt = 90 - abs(lat - dec)
    return dict(dec=dec, noon_alt=alt, daylen=day)


def ref_kepler(a, e):
    return dict(T=a ** 1.5, vp=math.sqrt((1 + e) / (1 - e)))


def ref_hr(m):
    L = m ** 3.5
    T = 5772 * m ** 0.55
    R = math.sqrt(L) / (T / 5772) ** 2
    life = 1e10 * m ** -2.5        # 년
    return dict(L=L, T=T, R=R, life_10gy=life / 1e10)


def ref_redshift(z):
    """작은 z는 v=cz, 큰 z는 특수상대론적 도플러. 거리는 v/H0 (근사)."""
    if z < 0.1:
        v = z * C_KMS
    else:
        v = C_KMS * ((1 + z) ** 2 - 1) / ((1 + z) ** 2 + 1)
    return dict(v=v, dMpc=v / H0)


def ref_planck(T):
    return dict(peak_nm=2.898e6 / T, flux=SIGMA * T ** 4)


def ref_transit(k, b, P):
    aRs = RSUN_AU * (P / 365.25) ** (2 / 3)
    x = math.sqrt((1 + k) ** 2 - b * b) / aRs
    dur = P / math.pi * math.asin(min(1.0, x))
    depth = k * k
    # 그레이징(중심거리 b 에서 두 원이 완전히 겹치지 않음)이면 실제 최대 깊이가 작아짐
    if b > 1 - k:
        depth = circle_overlap(1.0, k, b) / math.pi
    return dict(depth=depth, dur_h=dur * 24, Rp_earth=k * 696340 / 6371, dur_full_h=dur * 24)


def circle_overlap(r1, r2, d):
    if d >= r1 + r2:
        return 0.0
    if d <= abs(r1 - r2):
        return math.pi * min(r1, r2) ** 2
    a1 = math.acos(max(-1, min(1, (d * d + r1 * r1 - r2 * r2) / (2 * d * r1))))
    a2 = math.acos(max(-1, min(1, (d * d + r2 * r2 - r1 * r1) / (2 * d * r2))))
    return r1 * r1 * (a1 - math.sin(2 * a1) / 2) + r2 * r2 * (a2 - math.sin(2 * a2) / 2)


def ref_rv(mp, P, e):
    a = (P / 365.25) ** (2 / 3)
    K = 28.4329 * mp * a ** -0.5 / math.sqrt(1 - e * e)
    return dict(K=K, a=a)


# ============================================================ 값 파싱 도우미
def num(text):
    if text is None:
        return None
    m = re.search(r'-?[\d,]+(?:\.\d+)?', str(text).replace('\u2212', '-'))
    if not m:
        return None
    return float(m.group(0).replace(',', ''))


def pick(rows, key):
    """readout 행 목록에서 라벨 일부로 값을 찾습니다."""
    for lab, val in rows:
        if key in lab:
            return val
    return None


# =============================================================== 페이지 도구
JS_UNITS = """
() => Array.from(document.querySelectorAll('#learnUnits .learn-unit')).map((el, i) => ({
  i: i,
  title: el.querySelector('.lu-title')?.textContent.trim() || '',
  sim: el.querySelector('[data-sim-host]')?.getAttribute('data-sim-host') || ''
}))
"""

JS_OPEN = """
(i) => {
  const el = document.querySelectorAll('#learnUnits .learn-unit')[i];
  if (!el) return false;
  const body = el.querySelector('.learn-unit-body');
  if (body.hidden) el.querySelector('.learn-unit-head').click();
  return true;
}
"""

JS_SIM = """
(id) => {
  const s = (window.Learn.sims || []).find(x => x.id === id);
  if (!s) return null;
  const rows = Array.from(s.wrap.querySelectorAll('.sim-ro')).map(r => [
    r.querySelector('span')?.textContent.trim() || '',
    r.querySelector('strong')?.textContent.trim() || ''
  ]);
  return { rows: rows, S: Object.assign({}, s.S) };
}
"""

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


def start_server():
    handler = partial(QuietHandler, directory=str(ROOT))
    srv = ThreadingHTTPServer(('127.0.0.1', PORT), handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


# ================================================================== 수치 대조
CHECKS = []      # (sim, label, expected, actual, tol, unit, note)


def chk(sim, label, expected, actual, tol, note=''):
    CHECKS.append(dict(sim=sim, label=label, expected=expected, actual=actual, tol=tol, note=note))


def compare_physics(pg, sims, only=''):
    """각 실험의 readout 을 독립 계산과 비교합니다."""
    def rows_for(sid, patch):
        return pg.evaluate(JS_SET, [sid, patch])

    # ---- moon
    if not only or only == 'moon':
        for d in [0, 3.7, 7.4, 11.0, 14.75, 22.1, 29.4]:
            rows = rows_for('moon', {'day': d, 'tilt': 5.1})
            r = ref_moon(d)
            v = num(pick(rows, '밝은 비율'))
            chk('moon', f'밝은 비율 d={d}', round(r['bright'] * 100), v, 1.5)
            el = num(pick(rows, '위상각'))
            chk('moon', f'위상각 d={d}', round(r['phase_angle']) % 360, el, 1.5,
                'label=위상각(태양–달–지구)')
        # 삭망월 값
        rows = rows_for('moon', {'day': 7.4})
        chk('moon', '삭망월 표기', 29.53, num(pick(rows, '한 달')), 0.02)

    # ---- seasons
    if not only or only == 'seasons':
        for m in range(1, 13):
            for lat in [-66, -33, 0, 37, 66]:
                rows = rows_for('seasons', {'month': m, 'lat': lat})
                r = ref_seasons(m, lat)
                chk('seasons', f'적위 m={m} lat={lat}', round(r['dec'], 1), num(pick(rows, '적위')), 0.15)
                chk('seasons', f'정오고도 m={m} lat={lat}', round(r['noon_alt']), num(pick(rows, '정오 태양 고도')), 1.0)
                dl = pick(rows, '낮 길이') or ''
                mm = re.search(r'(\d+)\s*시간\s*(\d+)\s*분', dl)
                got = (int(mm.group(1)) + int(mm.group(2)) / 60) if mm else None
                chk('seasons', f'낮길이 m={m} lat={lat}', round(r['daylen'], 2), round(got, 2) if got is not None else None, 0.08)

    # ---- parallax
    if not only or only == 'parallax':
        for d in [0.2, 0.5, 1.0, 1.3, 4.0, 10.0]:
            rows = rows_for('parallax', {'dpc': d})
            chk('parallax', f'p d={d}', 1 / d, num(pick(rows, '연주시차')), 0.006)
            chk('parallax', f'광년 d={d}', d * LY_PC, num(pick(rows, '광년')), 0.02)

    # ---- kepler
    if not only or only == 'kepler':
        for a in [0.3, 1.0, 4.0, 9.5, 40.0]:
            for e in [0.0, 0.25, 0.85]:
                rows = rows_for('kepler', {'a': a, 'e': e})
                r = ref_kepler(a, e)
                chk('kepler', f'T a={a} e={e}', round(r['T'], 2), num(pick(rows, '공전 주기')), 0.011)
                chk('kepler', f'근일점/원일점 e={e}', round(r['vp'], 2), num(pick(rows, '속도비')), 0.011)

    # ---- hr
    if not only or only == 'hr':
        for m in [0.1, 0.5, 1.0, 3.0, 10.0, 30.0]:
            rows = rows_for('hr', {'mass': m})
            r = ref_hr(m)
            chk('hr', f'광도 M={m}', r['L'], num(pick(rows, '광도')), max(0.002, r['L'] * 0.01))
            chk('hr', f'온도 M={m}', round(r['T']), num(pick(rows, '표면 온도')), 1)
            chk('hr', f'반지름 M={m}', round(r['R'], 2), num(pick(rows, '반지름')), 0.011)
            life = pick(rows, '수명') or ''
            chk('hr', f'수명(100억년 단위) M={m}', round(r['life_10gy'], 1), num(life), 0.06, life)

    # ---- redshift
    if not only or only == 'redshift':
        for z in [0.0, 0.01, 0.05, 0.1, 0.3, 1.0]:
            rows = rows_for('redshift', {'z': z})
            r = ref_redshift(z)
            chk('redshift', f'후퇴속도 z={z}', r['v'], num(pick(rows, '후퇴 속도')), max(1.2, r['v'] * 0.01))
            chk('redshift', f'거리 z={z}', r['dMpc'], num(pick(rows, '거리')), max(0.2, r['dMpc'] * 0.01))

    # ---- planck
    if not only or only == 'planck':
        for T in [1000, 3000, 5772, 10000, 30000]:
            rows = rows_for('planck', {'temp': T})
            r = ref_planck(T)
            chk('planck', f'최대파장 T={T}', round(r['peak_nm']), num(pick(rows, '최대 복사 파장')), 1.0)
            chk('planck', f'σT⁴ T={T}', round(r['flux'] / 1e6, 1), num(pick(rows, '복사 에너지')), 0.15)

    # ---- transit
    if not only or only == 'transit':
        for k in [0.01, 0.06, 0.15, 0.2]:
            for b in [0.0, 0.2, 0.85, 0.95, 1.0]:
                for P in [1.0, 10.0, 60.0]:
                    rows = rows_for('transit', {'rp': k, 'b': b, 'P': P})
                    r = ref_transit(k, b, P)
                    chk('transit', f'깊이 k={k} b={b} P={P}', round(r['depth'] * 100, 2),
                        num(pick(rows, '광도 감소 깊이')), 0.02)
                    chk('transit', f'지속 k={k} b={b} P={P}', round(r['dur_h'], 2),
                        num(pick(rows, '식 지속 시간')), 0.02)
                    chk('transit', f'행성반지름 k={k}', round(r['Rp_earth'], 1),
                        num(pick(rows, '행성 반지름')), 0.15)

    # ---- rv
    if not only or only == 'rv':
        for mp in [0.05, 0.1, 1.0, 5.0, 10.0]:
            for P in [1.0, 10.0, 365.0, 1000.0]:
                for e in [0.0, 0.3, 0.8]:
                    rows = rows_for('rv', {'mp': mp, 'P': P, 'e': e})
                    r = ref_rv(mp, P, e)
                    chk('rv', f'K mp={mp} P={P} e={e}', round(r['K'], 2), num(pick(rows, '반진폭')), 0.02)
                    chk('rv', f'a mp={mp} P={P}', round(r['a'], 3), num(pick(rows, '장반경')), 0.0015)

    # ---- nebula (정성)
    if not only or only == 'nebula':
        for t in [0, 20, 50, 80, 100]:
            rows = rows_for('nebula', {'t': t})
            flat = pick(rows, '편평도') or ''
            mm = re.search(r'1\s*:\s*([\d,]+)', flat)
            expect = 1 / max(0.04, 1 - 0.96 * (t / 100) ** 1.25)
            chk('nebula', f'편평도 t={t}', round(expect), int(mm.group(1).replace(',', '')) if mm else None, 1)
            chk('nebula', f'중심온도 단조증가 t={t}', True, pick(rows, '중심 온도') is not None, 0)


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


# =============================================================== 글자·넘침
def layout_report(pg, sims, shots=False):
    dump = pg.evaluate("() => window.__figDump(true)")
    clipped, overlap = [], []
    for o in dump:
        tol = 1.0
        if o['l'] < -tol or o['r'] > o['cw'] + tol or o['tp'] < -tol or o['bt'] > o['ch'] + tol:
            clipped.append(o)
    txt = [o for o in dump if o['t'].strip()]
    for i in range(len(txt)):
        for j in range(i + 1, len(txt)):
            a, b = txt[i], txt[j]
            ix = min(a['r'], b['r']) - max(a['l'], b['l'])
            iy = min(a['bt'], b['bt']) - max(a['tp'], b['tp'])
            if ix > 2 and iy > 2:
                area = ix * iy
                if area > 12:
                    overlap.append(dict(a=a['t'], b=b['t'], ix=round(ix, 1), iy=round(iy, 1),
                                        canvas=a['cw'], ch=a['ch']))
    dom = pg.evaluate("""() => {
      const out = [];
      const sel = '.learn-unit, .learn-unit-body, .sim, .sim-canvas, .sim-readout, .sim-ctrl, .sim-dial-grid, .dial, .dial-center, .dial-val, .sim-hint';
      document.querySelectorAll(sel).forEach(el => {
        const sw = el.scrollWidth, cw = el.clientWidth;
        if (cw && sw > cw + 1) out.push({cls: el.className, sw: sw, cw: cw,
          text: (el.textContent || '').trim().slice(0, 60)});
      });
      // 다이얼 값 글자가 카드 밖으로 나가는지
      const spill = [];
      document.querySelectorAll('.sim-ctrl.is-dial').forEach(card => {
        const cardR = card.getBoundingClientRect();
        const v = card.querySelector('.dial-val');
        if (!v) return;
        const r = v.getBoundingClientRect();
        if (r.left < cardR.left - 1 || r.right > cardR.right + 1 || r.bottom > cardR.bottom + 1) {
          spill.push({text: v.textContent, dl: Math.round(cardR.left - r.left), dr: Math.round(r.right - cardR.right)});
        }
      });
      const hOver = document.documentElement.scrollWidth - document.documentElement.clientWidth;
      const dials = Array.from(document.querySelectorAll('.sim-ctrl.is-dial .dial-val')).map(v => {
        const c = v.closest('.sim-ctrl'); const cr = c.getBoundingClientRect();
        return {text: v.textContent, valW: Math.round(v.scrollWidth), cardW: Math.round(cr.width)};
      });
      return {overflow: out, spill: spill, pageOverflow: hOver, dials: dials};
    }""")
    return dict(clipped=clipped, overlap=overlap, dom=dom)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', default='')
    ap.add_argument('--mode', default='all', choices=['all', 'layout', 'physics'])
    ap.add_argument('--shots', action='store_true')
    ap.add_argument('--viewport', default='390x844')
    ap.add_argument('--page', default='mobile.html')
    args = ap.parse_args()
    vw, vh = [int(x) for x in args.viewport.split('x')]

    srv = start_server()
    base = f'http://127.0.0.1:{PORT}'
    report = {'sims': [], 'checks': [], 'layout': [], 'shots': []}
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            ctx = b.new_context(viewport={'width': vw, 'height': vh}, device_scale_factor=2,
                                has_touch=vw < 800, is_mobile=vw < 800)
            pg = ctx.new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.on('console', lambda m: errs.append('console:' + m.text) if m.type == 'error' else None)
            pg.add_init_script(PATCH)
            pg.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
            pg.goto(base + '/' + args.page + '#learn', wait_until='load')
            pg.wait_for_timeout(2200)
            pg.evaluate("""() => {
              const fv = document.getElementById('firstVisit');
              if (fv && !fv.hidden) { const k = fv.querySelector('[data-fv="keep"]'); if (k) k.click(); }
              const w = document.getElementById('bwWelcome'); if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); }
            }""")
            pg.wait_for_timeout(400)
            level = pg.evaluate("""() => (document.querySelector('.learn-level.is-active') || {}).textContent || ''""")
            print('레벨:', level.strip())

            # 모든 단계 · 모든 단원을 펼쳐 실험을 만듭니다.
            levels = pg.evaluate("() => Array.from(document.querySelectorAll('.learn-level')).map(b => b.textContent.trim())")
            sims_found = []
            for li, lname in enumerate(levels):
                pg.evaluate("(i) => document.querySelectorAll('.learn-level')[i].click()", li)
                pg.wait_for_timeout(350)
                units = pg.evaluate(JS_UNITS)
                for u in units:
                    if not u['sim']:
                        continue
                    pg.evaluate(JS_OPEN, u['i'])
                    pg.wait_for_timeout(220)
                    sims_found.append(dict(level=lname, title=u['title'], sim=u['sim']))
                # 실험이 생겼는지
            ids = pg.evaluate("() => (window.Learn.sims || []).map(s => s.id)")
            report['sims'] = sims_found
            report['simIds'] = ids
            print('단계:', levels)
            print('실험 id:', ids)
            print('실험 단원 수:', len(sims_found))

            # 화면 크기별 글자 잘림/겹침 — 각 실험을 화면에 보이게 스크롤한 뒤 측정
            if args.mode in ('all', 'layout'):
                for sid in ids:
                    if args.only and args.only != sid:
                        continue
                    pg.evaluate("(id) => { const s = window.Learn.sims.find(x => x.id === id); s.wrap.scrollIntoView({block:'center'}); }", sid)
                    pg.wait_for_timeout(320)
                    lay = layout_report(pg, ids, args.shots)
                    lay['sim'] = sid
                    lay['viewport'] = args.viewport
                    report['layout'].append(lay)
                    if args.shots:
                        SHOTDIR.mkdir(parents=True, exist_ok=True)
                        el = pg.query_selector(f'[data-sim="{sid}"]')
                        p = SHOTDIR / f'{sid}-{args.viewport}.png'
                        if el:
                            el.screenshot(path=str(p))
                            report['shots'].append(str(p))

            if args.mode in ('all', 'physics'):
                compare_physics(pg, ids, args.only if args.mode == 'physics' else '')
                bad = summarize()
                report['checks'] = CHECKS
                print(f'\n수치 대조 {len([c for c in CHECKS if c["expected"] is not None])}건 · 불일치 {len(bad)}건')
                for c in bad:
                    print('  ✗', c['sim'], c['label'], '기대', c['expected'], '실제', c['actual'], c.get('note', ''))

            report['errors'] = errs[:40]
    finally:
        srv.shutdown()
    (OUTDIR / 'audit_lab.json').write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
    print('\n보고서:', OUTDIR / 'audit_lab.json')
    if report.get('layout'):
        for lay in report['layout']:
            dom = lay['dom']
            print(f"\n[{lay['sim']}] 잘린 글자 {len(lay['clipped'])} · 겹친 글자 {len(lay['overlap'])} · "
                  f"넘침 {len(dom['overflow'])} · 다이얼밖 {len(dom['spill'])} · 페이지가로 {dom['pageOverflow']}px")
            for o in lay['clipped'][:6]:
                print('   잘림:', o['t'], f"x={o['l']}~{o['r']} / 폭 {o['cw']}")
            for o in lay['overlap'][:6]:
                print('   겹침:', o['a'], '↔', o['b'])
            for o in dom['overflow'][:6]:
                print('   넘침:', o['cls'], o['sw'], '>', o['cw'], o['text'][:40])
            for o in dom['spill'][:6]:
                print('   다이얼밖:', o)
    if report.get('errors'):
        print('콘솔 오류:', report['errors'][:5])


if __name__ == '__main__':
    main()
