import pathlib
from playwright.sync_api import sync_playwright
URL = pathlib.Path('/workspace/astronomy-site/별밤지도.html').as_uri()
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport={'width':390,'height':844})
    pg.goto(URL); pg.wait_for_timeout(1200)
    pg.click('#btnMore'); pg.wait_for_timeout(300)
    print(pg.evaluate("""() => {
      const m=document.getElementById('moreMenu'); const cs=getComputedStyle(m);
      const w=document.querySelector('.more-wrap'); const wcs=getComputedStyle(w);
      return {pos:cs.position, left:cs.left, right:cs.right, width:cs.width, top:cs.top,
              wrap:{pos:wcs.position,w:w.getBoundingClientRect().width}, menuRect:m.getBoundingClientRect().toJSON(),
              mm: window.matchMedia('(max-width: 820px)').matches};
    }"""))
    b.close()
