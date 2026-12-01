#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.89 탐색 ② — 나침반 180° 보정 합성 시나리오."""
import json
import math
import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright


def qmul(a, b):
    return [a[0]*b[0]-a[1]*b[1]-a[2]*b[2]-a[3]*b[3],
            a[0]*b[1]+a[1]*b[0]+a[2]*b[3]-a[3]*b[2],
            a[0]*b[2]-a[1]*b[3]+a[2]*b[0]+a[3]*b[1],
            a[0]*b[3]+a[1]*b[2]-a[2]*b[1]+a[3]*b[0]]


def qaxis(ax, deg):
    h = math.radians(deg) / 2
    s = math.sin(h)
    return [math.cos(h), ax[0]*s, ax[1]*s, ax[2]*s]


def qrot(q, v):
    p = qmul(qmul(q, [0.0]+list(v)), [q[0], -q[1], -q[2], -q[3]])
    return p[1:]


def qeuler(a, b, g):
    return qmul(qmul(qaxis([0, 0, 1], a), qaxis([1, 0, 0], b)), qaxis([0, 1, 0], g))


def heading_of(q, v):
    x, y, z = qrot(q, v)
    return math.degrees(math.atan2(x, y)) % 360, math.hypot(x, y)


def angd(a, b):
    return abs((a - b + 180) % 360 - 180)


def rows(convention='top'):
    out = []
    for beta in range(20, 171, 10):
        for gamma in (0, 30, -30):
            alpha = 35.0
            q = qeuler(alpha, beta, gamma)
            cam_az, _ = heading_of(q, [0, 0, -1])
            top_az, top_hy = heading_of(q, [0, 1, 0])
            h = top_az if convention == 'top' and top_hy >= 0.05 else cam_az
            out.append({'alpha': alpha, 'beta': beta, 'gamma': gamma,
                        'heading': round(h, 2), 'cam': round(cam_az, 2),
                        'top': round(top_az, 2), 'hy': round(top_hy, 2)})
    return out


def run(pg, sample):
    return json.loads(pg.evaluate("""(rows)=>{
        const out=[];
        for (const r of rows){
          let last=null;
          for (let i=0;i<70;i++) last=LiveSky.feed({alpha:r.alpha,beta:r.beta,gamma:r.gamma,heading:r.heading}, 0.016);
          const st=LiveSky.state();
          out.push({az:+st.az.toFixed(2), comp: st.compass==null?null:+st.compass.toFixed(2)});
        }
        return JSON.stringify(out);
    }""", sample))


def main():
    srv, base = T.local_server()
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])
        ctx, pg, errs = T.open_page(br, base, 'mobile.html', '#live')
        pg.evaluate("()=>{ LiveSky.enableSensor(); }")
        pg.wait_for_timeout(600)
        print('sensor', json.loads(pg.evaluate("()=>JSON.stringify(LiveSky.state())")))
        for conv in ('top', 'cam'):
            samp = rows(conv)
            got = run(pg, samp)
            bad = []
            for s, g in zip(samp, got):
                if angd(g['az'], s['cam']) > 3:
                    bad.append((s['beta'], s['gamma'], s['cam'], g['az'], g['comp'], s['heading']))
            print('== convention', conv, 'samples', len(samp), 'bad', len(bad))
            for row in bad[:8]:
                print('   ', row)
            print('   first3', [(s['beta'], s['gamma'], s['cam'], g['az'], g['comp']) for s, g in list(zip(samp, got))[:3]])

        # 한 번에 젖히기(20°→160°) — 경계 통과 중 180° 튐이 없는지
        sweep = []
        for i in range(0, 161):
            beta = 20 + i
            alpha = 35.0
            q = qeuler(alpha, beta, 0)
            cam_az, _ = heading_of(q, [0, 0, -1])
            top_az, hy = heading_of(q, [0, 1, 0])
            sweep.append({'alpha': alpha, 'beta': beta, 'gamma': 0,
                          'heading': round(top_az if hy >= 0.05 else cam_az, 2), 'cam': round(cam_az, 2)})
        out = json.loads(pg.evaluate("""(rows)=>{
            const res=[];
            for (let i=0;i<rows.length;i++){
              const r=rows[i];
              for (let k=0;k<4;k++) LiveSky.feed({alpha:r.alpha,beta:r.beta,gamma:r.gamma,heading:r.heading}, 0.016);
              if (i%8===0) { const st=LiveSky.state(); res.push({beta:r.beta, az:+st.az.toFixed(2), cam:r.cam}); }
            }
            return JSON.stringify(res);
        }""", sweep))
        worst = max(angd(o['az'], o['cam']) for o in out)
        print('sweep max err', round(worst, 2), 'n', len(out))
        print('sweep', [(o['beta'], o['cam'], o['az']) for o in out])
        pg.evaluate("()=>{ LiveSky.disableSensor(); }")
        br.close()
    srv.shutdown()


if __name__ == '__main__':
    main()
