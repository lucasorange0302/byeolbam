#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""천문 계산 교차 확인용 — 실서버 화면의 오늘 값(서울 기준)을 그대로 읽는다."""
import json
import sys
from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else 'https://parallax-kr.vercel.app'
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')

with sync_playwright() as pw:
    br = pw.chromium.launch(args=['--no-sandbox'])
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True,
                         locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA)
    ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
    pg = ctx.new_page()
    pg.goto(BASE + '/mobile.html', wait_until='load')
    pg.wait_for_timeout(2600)
    pg.evaluate("() => { const s=document.getElementById('bwSplash'); if(s) s.remove(); const f=document.getElementById('firstVisit'); if(f) f.hidden=true; const w=document.getElementById('bwWelcome'); if(w) w.remove(); }")
    pg.evaluate("() => { location.hash = '#today'; }")
    pg.wait_for_timeout(1200)
    out = pg.evaluate("""() => {
      const t = (id) => { const e = document.getElementById(id); return e ? e.innerText.replace(/\\s+/g,' ').trim() : null; };
      const sum = document.getElementById('heroSummary');
      return {
        place: t('summaryPlace'), date: t('summaryDate'),
        sunset: t('heroSunset'), dusk: t('heroDusk'), dawn: t('heroDawn'),
        darkWindow: t('heroDarkWindow'), darkHours: t('heroDarkHours'),
        moonName: t('heroMoonName'), moonPct: t('heroMoonPct'), moonRS: t('heroMoonRS'),
        score: t('heroScoreNum'), lst: t('heroLst'), stars: t('heroStars'),
        planets: (document.getElementById('planetTable') || {}).innerText ? document.getElementById('planetTable').innerText.replace(/\\s+/g,' ').slice(0, 600) : null,
        summary: sum ? sum.innerText.replace(/\\s+/g,' ').slice(0, 400) : null,
        twilight: t('twilightList'),
        now: new Date().toString()
      };
    }""")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    br.close()
