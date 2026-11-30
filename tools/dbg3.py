import pathlib, json
from playwright.sync_api import sync_playwright
URL = pathlib.Path('/workspace/astronomy-site/별밤지도.html').as_uri()
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport={'width':1280,'height':900})
    pg.goto(URL); pg.wait_for_timeout(2500)
    print(pg.evaluate("""() => {
      const g=document.getElementById('c2grid');
      return {exists: !!g, cards: g?g.children.length:0, first: g&&g.firstElementChild?g.firstElementChild.getAttribute('data-c2'):null};
    }"""))
    pg.evaluate("""() => { const i=document.getElementById('c2q'); i.value='NGC891'; i.dispatchEvent(new Event('input',{bubbles:true})); }""")
    pg.wait_for_timeout(800)
    print(pg.evaluate("""() => {
      const g=document.getElementById('c2grid');
      const c=[...g.querySelectorAll('.c2-card')].slice(0,5).map(x=>x.getAttribute('data-c2')+'|'+x.textContent.replace(/\\s+/g,' ').trim().slice(0,30));
      return {q: document.getElementById('c2q').value, count: g.querySelectorAll('.c2-card').length, sample: c, empty: g.textContent.slice(0,80)};
    }"""))
    b.close()
