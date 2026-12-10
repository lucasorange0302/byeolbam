#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.125 점검 — 실험실·계산기 수치 검증 (공식과 대조)"""
import json
import math
import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else 'https://parallax-kr.vercel.app').rstrip('/')
RES = []


def ok(name, good, detail=''):
    RES.append({'name': name, 'ok': bool(good), 'detail': detail})
    print(('PASS ' if good else 'FAIL ') + name + ' :: ' + json.dumps(detail, ensure_ascii=False)[:400])


def num(s):
    return float(str(s).replace(',', '').replace('배', '').replace('초', '').replace('°', '')
                 .replace('mm', '').replace('µm', '').replace('″', '').replace('px', '').strip())


with sync_playwright() as pw:
    br = pw.chromium.launch(args=['--no-sandbox'])
    ctx, pg, errs = T.open_page(br, BASE, 'mobile.html', '#lab', viewport=(390, 844))
    pg.wait_for_timeout(2500)
    pg.evaluate("() => { ['bwSplash','bwWelcome'].forEach(id => { const e = document.getElementById(id); if (e && e.parentNode) e.remove(); }); }")

    # ---------- ① 별 점상 노출 (NPF) ----------
    def setv(sel, v):
        pg.fill(sel, str(v))
        pg.dispatch_event(sel, 'input')
        pg.dispatch_event(sel, 'change')
        pg.wait_for_timeout(250)

    setv('#exFocal', 24); setv('#exAperture', 2.8); setv('#exMp', 24); setv('#exDec', 0)
    st = (pg.evaluate("""() => ({
      npf: (document.querySelector('#exNpf')||{}).textContent,
      rule: (document.querySelector('#exRule500')||{}).textContent,
      pitch: (document.querySelector('#exPitch')||{}).textContent,
      scale: (document.querySelector('#exScale')||{}).textContent,
      trail: (document.querySelector('#exTrail')||{}).textContent,
      fov: (document.querySelector('#exExplain')||{}).textContent.slice(0,400)
    })"""))
    # 센서 36×24, 24MP → 픽셀 피치 = sqrt(36*24/24e6)*1000 µm
    pitch = math.sqrt(36 * 24 / 24e6) * 1000
    scale = 206265 * 2.8 / 1000 * 1e-3  # 초점거리 24mm·2.8µm → "/px
    scale = 206.265 * 2.8 / 24.0        # 206265 * pitch(mm) / focal(mm)
    ok('실험실 NPF 픽셀 피치', abs(num(st['pitch']) - pitch) < 0.15, {'calc': round(pitch, 3), 'app': st['pitch']})
    ok('실험실 픽셀당 화각', abs(num(st['scale']) - scale) < 0.6, {'calc': round(scale, 2), 'app': st['scale']})
    # NPF: t = (35*N + 30*p) / f  (p=피치 µm, f=mm) — 앱이 쓰는 식을 그대로 대조
    npf_calc = (35 * 2.8 + 30 * pitch) / 24
    ok('실험실 NPF 노출 시간', abs(num(st['npf']) - npf_calc) < 0.2, {'calc': round(npf_calc, 2), 'app': st['npf']})
    ok('실험실 500법칙 500/f', abs(num(st['rule']) - 500 / 24) < 0.2, {'calc': round(500/24, 2), 'app': st['rule']})

    # 적위 60° → NPF 더 길어짐 (cos 보정)
    setv('#exDec', 60)
    npf60 = num(pg.evaluate("() => (document.querySelector('#exNpf')||{}).textContent"))
    ok('적위 60° NPF가 더 길다', npf60 > npf_calc * 1.5, {'dec0': round(npf_calc, 2), 'dec60': npf60})

    # ---------- ② 망원경 광학 ----------
    tabs = pg.evaluate("() => [...document.querySelectorAll('#labTabs button, .lab-tabs button')].map(b=>b.textContent.trim().slice(0,20))")
    print('   lab tabs:', tabs)
    pg.evaluate("() => { const b=[...document.querySelectorAll('#labTabs button, .lab-tabs button')].find(b=>/광학/.test(b.textContent)); if(b) b.click(); }")
    pg.wait_for_timeout(700)
    setv('#opAperture', 200); setv('#opFocal', 1200); setv('#opEyepiece', 25); setv('#opAfov', 52)
    st2 = (pg.evaluate("""() => ({
      mag:(document.querySelector('#opMag')||{}).textContent, tfov:(document.querySelector('#opTfov')||{}).textContent,
      exit:(document.querySelector('#opExit')||{}).textContent, fratio:(document.querySelector('#opFratio')||{}).textContent,
      dawes:(document.querySelector('#opDawes')||{}).textContent, limit:(document.querySelector('#opLimit')||{}).textContent,
      light:(document.querySelector('#opLight')||{}).textContent, maxmag:(document.querySelector('#opMaxMag')||{}).textContent,
      verdict:(document.querySelector('#opVerdict')||{}).textContent.slice(0,120)
    })"""))
    ok('광학 배율 48배', abs(num(st2['mag']) - 48) < 0.6, st2['mag'])
    ok('광학 실시야 52/48≈1.08°', abs(num(st2['tfov']) - 52 / 48) < 0.05, st2['tfov'])
    ok('광학 사출동공 200/48≈4.2mm', abs(num(st2['exit']) - 200 / 48) < 0.2, st2['exit'])
    ok('광학 F비 6.0', abs(num(st2['fratio']) - 6) < 0.1, st2['fratio'])
    ok('도스 한계 116/200≈0.58″', abs(num(st2['dawes']) - 116 / 200) < 0.05, st2['dawes'])

    # ---------- ③ 등급 · 거리 ----------
    pg.evaluate("() => { const b=[...document.querySelectorAll('#labTabs button, .lab-tabs button')].find(b=>/등급/.test(b.textContent)); if(b) b.click(); }")
    pg.wait_for_timeout(700)
    # 기본값 읽기
    st3 = (pg.evaluate("""() => ({
      m:(document.querySelector('#mgApparent')||{}).value, d:(document.querySelector('#mgDistance')||{}).value,
      unit:(document.querySelector('#mgUnit')||{}).value,
      abs:(document.querySelector('#mgOutAbs')||{}).textContent, lum:(document.querySelector('#mgOutLum')||{}).textContent,
      dist:(document.querySelector('#mgOutDist')||{}).textContent })"""))
    print('   mag defaults:', st3)

    # ---------- ④ 시야 시뮬레이터 ----------
    pg.evaluate("() => { const b=[...document.querySelectorAll('#labTabs button, .lab-tabs button')].find(b=>/시야/.test(b.textContent)); if(b) b.click(); }")
    pg.wait_for_timeout(800)
    st4 = (pg.evaluate("""() => ({
      out:(document.querySelector('#fovOutMag')||{}).textContent, tfov:(document.querySelector('#fovOutTfov')||{}).textContent,
      note:(document.querySelector('#fovOutMagNote')||{}).textContent.slice(0,80),
      bars:(document.querySelector('#fovBars')||{}).innerText.slice(0,200),
      ov: document.documentElement.scrollWidth-document.documentElement.clientWidth })"""))
    ok('시야 시뮬레이터 렌더 · 넘침 0', bool(st4['out']) and st4['ov'] == 0 and not errs, st4)
    pg.screenshot(path='/workspace/screenshots/v3125-audit/lab-fov-390.png')

    ok('실험실 콘솔 오류 0', not errs, errs[:3])
    ctx.close()
    br.close()

print('\n==== %d 검사 중 실패 %d ====' % (len(RES), sum(1 for r in RES if not r['ok'])))
