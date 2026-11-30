import pathlib
from playwright.sync_api import sync_playwright
URL = pathlib.Path('/workspace/astronomy-site/별밤지도.html').as_uri()
OUT = pathlib.Path('/workspace/work')
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport={'width':1180,'height':900})
    pg.goto(URL); pg.wait_for_timeout(3000)
    pg.locator('#cloudPanel').screenshot(path=str(OUT/'cloud-final.png'))
    pg.set_viewport_size({'width':390,'height':844}); pg.wait_for_timeout(500)
    pg.locator('#cloudPanel').screenshot(path=str(OUT/'cloud-final-mobile.png'))
    b.close()
