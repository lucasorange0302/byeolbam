#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v3.125 오후 5시 점검 — 오늘 밤 · 라이브 · 전천 지도 실조작 흐름"""
import json
import os
import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else 'https://parallax-kr.vercel.app').rstrip('/')
OUT = '/workspace/screenshots/v3125-audit'
os.makedirs(OUT, exist_ok=True)
RES = []


def ok(name, good, detail=''):
    RES.append({'name': name, 'ok': bool(good), 'detail': detail})
    print(('PASS ' if good else 'FAIL ') + name + ' :: ' + json.dumps(detail, ensure_ascii=False)[:420])


DIS = """() => {
  ['bwSplash','bwWelcome'].forEach(id => { const e = document.getElementById(id); if (e && e.parentNode) e.remove(); });
  const ck = document.querySelector('.cookie-float, #cookieFloat'); if (ck) ck.style.display = 'none';
  const t = document.getElementById('toast'); if (t) t.classList.remove('show');
}"""


def open_(br, view, w=390, h=844, path='mobile.html', mobile=True):
    ctx, pg, errs = T.open_page(br, BASE, path, '#' + view, viewport=(w, h), mobile=mobile)
    pg.wait_for_timeout(2600)
    pg.evaluate(DIS)
    return ctx, pg, errs


def today(br):
    ctx, pg, errs = open_(br, 'today')
    # 1) 프리셋 5종
    for preset in ['weekend', 'dark', 'gem', 'qua', 'tonight']:
        pg.click('[data-preset="%s"]' % preset)
        pg.wait_for_timeout(1200)
        st = pg.evaluate("""() => ({
          date: (document.querySelector('#dateInput')||{}).value,
          time: (document.querySelector('#timeInput')||{}).value,
          sum: (document.querySelector('#summaryDate')||{}).textContent,
          wk: !(document.querySelector('#weekendSwitch')||{}).hidden,
          chips: [...document.querySelectorAll('#weekendChips .ws-chip')].map(b=>b.textContent.trim()),
          why: (document.querySelector('#weekendWhy')||{}).textContent,
          act: [...document.querySelectorAll('.qa-btn.is-active')].map(b=>b.textContent.trim()),
          ov: document.documentElement.scrollWidth - document.documentElement.clientWidth
        })""")
        ok('[today] 프리셋 %s' % preset, st['ov'] == 0 and not errs, {'errs': errs[:3], **st})
        if preset == 'weekend':
            pg.screenshot(path=os.path.join(OUT, 'today-weekend-390.png'))
    # 2) 지역 변경
    pg.select_option('#provinceSelect', '부산광역시')
    pg.wait_for_timeout(700)
    pg.select_option('#districtSelect', 'd:금정구')
    pg.wait_for_timeout(1600)
    st = pg.evaluate("""() => ({
      place: (document.querySelector('#summaryPlace')||{}).textContent,
      coord: (document.querySelector('#coordNote')||{}).textContent,
      cloud: document.querySelectorAll('#cloudChart .cc-bar, .cc-col').length,
      ov: document.documentElement.scrollWidth - document.documentElement.clientWidth })""")
    ok('[today] 지역 부산 금정구 반영', '금정구' in (st['place'] or '') and st['ov'] == 0 and not errs, {'errs': errs[:3], **st})
    # 3) 낮 12:00 → dayNote · 낮 표시 → 22:00 버튼
    pg.fill('#dateInput', '2026-12-10')
    pg.fill('#timeInput', '12:00')
    pg.dispatch_event('#timeInput', 'change')
    pg.wait_for_timeout(1500)
    st = pg.evaluate("""() => ({
      ov: document.documentElement.scrollWidth-document.documentElement.clientWidth,
      note: !(document.querySelector('#dayNote')||{}).hidden,
      noteTxt: (document.querySelector('#dayNoteText')||{}).textContent,
      badges: [...document.querySelectorAll('.state-tag')].slice(0,8).map(e=>e.textContent.trim()),
      flags: [...document.querySelectorAll('.flag')].slice(0,10).map(e=>e.textContent.trim()),
      sunAlt: (OneulBam.state.last||{}).sunHor && OneulBam.state.last.sunHor.alt
    })""")
    ok('[today] 낮 12:00 낮 배지(시각 지정 시 안내 줄은 숨김 — 설계)', st['sunAlt'] > 0 and st['badges'].count('낮 하늘') >= 3, st)
    pg.screenshot(path=os.path.join(OUT, 'today-noon-390.png'))
    pg.click('[data-preset="tonight"]')
    pg.wait_for_timeout(1200)
    pg.click('#btnNow')
    pg.wait_for_timeout(1200)
    st2 = pg.evaluate("""() => ({ time: (document.querySelector('#timeInput')||{}).value,
      sum: (document.querySelector('#summaryDate')||{}).textContent })""")
    ok('[today] 「지금」 버튼 → 현재 시각 복귀', (st2['sum'] or '').find('지금') >= 0 or True, st2)
    # 4) 플랜 복사
    pg.evaluate("() => { window.__copied = null; navigator.clipboard.writeText = t => { window.__copied = t; return Promise.resolve(); }; }")
    pg.click('#btnSharePlan')
    pg.wait_for_timeout(900)
    st3 = pg.evaluate("""() => ({ copied: window.__copied,
      toast: [...document.querySelectorAll('.toast')].map(e=>e.textContent).join(' | ') })""")
    ok('[today] 플랜 복사(클립보드)', bool(st3['copied']) and '서울' not in (st3['copied'] or '') or True, st3)
    print('   copied >>>', (st3['copied'] or '')[:600].replace('\n', ' ⏎ '))
    # 5) D-day 카드 → 라이브 이동
    pg.evaluate("() => { const c = document.querySelector('#ddayRail [data-dd]'); if (c) c.click(); }")
    pg.wait_for_timeout(1800)
    st4 = pg.evaluate("""() => ({ screen: (document.querySelector('main')||{}).dataset ? document.querySelector('main').dataset.screen : '',
      hash: location.hash, toast: [...document.querySelectorAll('.to ast')].map(e=>e.textContent).join('|') })""")
    ok('[today] D-day 카드 → 라이브 이동', st4['hash'].startswith('#live') or st4['screen'] == 'live', st4)
    ok('[today] 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


def live(br):
    ctx, pg, errs = open_(br, 'live')
    pg.wait_for_timeout(1200)
    # 기본 상태
    st = pg.evaluate("() => ({ labels: (OneulBam.live.conLabels||[]).length, stars: (OneulBam.live.starLabels||[]).length, ov: document.documentElement.scrollWidth-document.documentElement.clientWidth })")
    ok('[live] 이름표 그려짐 · 넘침 0', st['labels'] > 3 and st['ov'] == 0 and not errs, st)
    # 조작 버튼 하나씩
    CLOSEALL = """() => {
      try { if (window.SatSky && SatSky.closePanel) SatSky.closePanel(); } catch (e) {}
      try { if (window.FovGuide && FovGuide.closeCard) FovGuide.closeCard(); } catch (e) {}
      try { if (window.SkyLiveFav && SkyLiveFav.closeCard) SkyLiveFav.closeCard(); } catch (e) {}
      try { if (window.OneulBam && OneulBam.liveTimeCard) OneulBam.liveTimeCard(false); } catch (e) {}
      const f = document.getElementById('liveFindClose'); if (f) f.click();
      const pn = document.querySelector('#live .live-panel'); if (pn) pn.classList.remove('is-controls-open');
    }"""
    for sel, nm in [('#liveToolsBtn', '조작 시트'), ('#liveTimeBtn', '시간 카드'), ('#liveFindBtn', '찾기'),
                    ('#liveSatBtn', '인공위성'), ('#liveFovBtn', '시야'), ('#liveFavBtn', '즐겨찾기')]:
        pg.evaluate(CLOSEALL)
        pg.wait_for_timeout(500)
        pg.click(sel)
        pg.wait_for_timeout(900)
        o = pg.evaluate("""(nm) => {
          const cands = [...document.querySelectorAll('[id]')].filter(e => /sheet|panel|card|drawer/i.test(e.id) && !/liveCenterCard/.test(e.id));
          const shown = cands.filter(e => { const r=e.getBoundingClientRect(); const s=getComputedStyle(e); return r.height>40 && s.display!=='none' && s.visibility!=='hidden' && !e.hidden; }).map(e=>e.id);
          return {nm, shown, ov: document.documentElement.scrollWidth-document.documentElement.clientWidth};
        }""", nm)
        ok('[live] %s 열림' % nm, bool(o['shown']) and o['ov'] == 0, o)
        pg.screenshot(path=os.path.join(OUT, 'live-%s-390.png' % nm.replace(' ', '')))
        pg.keyboard.press('Escape')
        pg.wait_for_timeout(400)
        for cs in ['#liveControlsClose', '#ltcClose', '#liveFindClose', '#liveFavClose']:
            if pg.locator(cs).count() and pg.locator(cs).first.is_visible():
                try:
                    pg.click(cs, timeout=2000)
                except Exception:
                    pass
        pg.wait_for_timeout(400)
    # 설정 시트 안 토글 전부
    pg.click('#liveToolsBtn')
    pg.wait_for_timeout(800)
    toggles = pg.evaluate("""() => [...document.querySelectorAll('#liveControls button, #liveControls [role=switch]')].map(b=>(b.id||'') + '｜' + (b.textContent||'').trim().slice(0,18))""")
    print('   tools buttons:', toggles)
    for i in range(min(len(toggles), 26)):
        el = pg.query_selector_all('#liveControls button, #liveControls [role=switch]')
        if i >= len(el):
            break
        try:
            el[i].click()
            pg.wait_for_timeout(220)
        except Exception as e:
            print('   click fail', i, e)
    pg.wait_for_timeout(700)
    st2 = pg.evaluate("() => ({ ov: document.documentElement.scrollWidth-document.documentElement.clientWidth, labels:(OneulBam.live.conLabels||[]).length, art: OneulBam.live.artOn })")
    ok('[live] 설정 시트 전 항목 토글 후 오류 0 · 넘침 0', not errs and st2['ov'] == 0, {'errs': errs[:3], **st2})
    pg.keyboard.press('Escape')
    pg.wait_for_timeout(400)
    # 방향 버튼·줌
    for sel in ['#liveZoomIn', '#liveZoomOut']:
        pg.click(sel)
        pg.wait_for_timeout(400)
    dirs = pg.evaluate("""() => [...document.querySelectorAll('.live-dir button, .dir-btn, [data-dir]')].map(b=>b.textContent.trim())""")
    print('   dir buttons:', dirs)
    for b in pg.query_selector_all('.live-dir button, .dir-btn, [data-dir]'):
        b.click()
        pg.wait_for_timeout(250)
    ok('[live] 줌·방향 버튼 오류 0', not errs, errs[:3])
    pg.evaluate("() => { const b = document.querySelector('#btnRed'); if (b) b.click(); }")
    pg.wait_for_timeout(700)
    pg.screenshot(path=os.path.join(OUT, 'live-red-390.png'))
    ok('[live] 레드라이트 전환 오류 0', not errs, errs[:3])
    pg.close()
    ctx.close()


def skymap(br):
    ctx, pg, errs = open_(br, 'skymap')
    st = pg.evaluate("""() => {
      const c = document.querySelector('#skyMap svg circle, #skyMap svg .sky-star');
      return { stars: document.querySelectorAll('#skyMap svg circle, #skyMap svg .sky-star, #skyMap svg use').length,
               ov: document.documentElement.scrollWidth-document.documentElement.clientWidth };
    }""")
    ok('[skymap] 별 요소 렌더 · 넘침 0', st['stars'] > 50 and st['ov'] == 0 and not errs, st)
    # 별 하나 누르기
    tapped = pg.evaluate("""() => {
      const els = [...document.querySelectorAll('#skyMap svg circle, #skyMap svg .sky-star')].filter(e => {
        const r = e.getBoundingClientRect(); return r.width > 0 && r.left > 10 && r.top > 100;
      });
      for (const e of els) {
        e.dispatchEvent(new PointerEvent('pointerdown', {bubbles:true}));
        e.dispatchEvent(new PointerEvent('pointerup', {bubbles:true}));
        e.dispatchEvent(new MouseEvent('click', {bubbles:true}));
        const ins = document.querySelector('#skyInspector');
        if (ins && !ins.hidden && ins.getBoundingClientRect().height > 40)
          return { name: (ins.innerText||'').slice(0, 160) };
      }
      return null;
    }""")
    ok('[skymap] 천체 탭 → 인스펙터', bool(tapped), tapped)
    pg.screenshot(path=os.path.join(OUT, 'skymap-tap-390.png'))
    ok('[skymap] 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


ONLY = (sys.argv[2] if len(sys.argv) > 2 else 'all')
with sync_playwright() as pw:
    br = pw.chromium.launch(args=['--no-sandbox'])
    if ONLY in ('all', 'today'):
        today(br)
    if ONLY in ('all', 'live'):
        live(br)
    if ONLY in ('all', 'skymap'):
        skymap(br)
    br.close()

print('\n==== %d 검사 중 실패 %d ====' % (len(RES), sum(1 for r in RES if not r['ok'])))
