#!/usr/bin/env python3
"""실서버 카드 스크린샷 — 시야 중앙 별자리 별(카드가 보이는 상태)."""
import pathlib, sys
from playwright.sync_api import sync_playwright
OUT = pathlib.Path(__file__).resolve().parent / 'out'
UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
      '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
base = sys.argv[1] if len(sys.argv) > 1 else 'https://parallax-kr.vercel.app'
host = base.split('//')[1].split('.')[0].replace('lucasorange0302', 'pages')
with sync_playwright() as pw:
    br = pw.chromium.launch(args=['--no-sandbox'])
    for label, vp, mobile in (('mob', (390, 844), True), ('desk', (1280, 800), False)):
        ctx = br.new_context(viewport={'width': vp[0], 'height': vp[1]}, is_mobile=mobile, has_touch=mobile,
                             locale='ko-KR', timezone_id='Asia/Seoul', user_agent=UA, service_workers='block')
        ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');localStorage.setItem('bw.deepExt','0');}catch(e){}")
        pg = ctx.new_page()
        pg.goto(base.rstrip('/') + ('/mobile.html' if mobile else '/desktop.html'), wait_until='load')
        pg.wait_for_timeout(2400)
        pg.evaluate("""() => { const w=document.getElementById('bwWelcome'); if(w){const x=w.querySelector('[data-bww-close]'); if(x)x.click(); w.hidden=true; w.remove();}
          document.querySelectorAll('.bww-back').forEach(e=>e.remove());
          const fv=document.getElementById('firstVisit'); if(fv) fv.hidden=true;
          const fw=document.querySelector('.first-visit-wrap'); if(fw) fw.style.display='none';
          OneulBam.setViewDate('2026-11-29','22:40'); }""")
        pg.wait_for_timeout(700)
        for nm, tag in (('베가', 'vega'), ('ι Cyg', 'icyg')):
            pg.evaluate("""(n) => { const s = SKY_DATA.stars.find(x => x[0] === n);
              const O = OneulBam, c = O.state.last || O.computeNight();
              const h = Astro.equatorialToHorizontal(s[1], s[2], O.state.site.lat, O.state.site.lon, c.jd);
              LiveSky.setView(h.az, h.alt, 42); }""", nm)
            pg.wait_for_timeout(700)
            card = pg.evaluate("() => { const c=document.getElementById('liveCenterCard'); return {hit:c.classList.contains('is-hit'), txt:c.textContent.trim()}; }")
            print(label, nm, card)
            pg.screenshot(path=str(OUT / ('center-star-v362-%s-%s-%s-card.png' % (host, label, tag))))
        ctx.close()
    br.close()
