import sys
sys.path.insert(0,'tools')
import test_v382 as T
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br=p.chromium.launch()
    ctx,pg,errs=T.open_page(br,'https://parallax-kr.vercel.app','#today',viewport=(390,844))
    print('ver', pg.evaluate("document.getElementById('appVer').textContent"))
    print('site', pg.evaluate("JSON.stringify(window.OneulBam.state.site)"))
    # 지금 버튼: 시각을 과거로 바꾼 뒤 지금 누르기
    r = pg.evaluate("""async () => {
      const t = document.getElementById('timeInput');
      t.value = '04:30'; t.dispatchEvent(new Event('input', {bubbles:true})); t.dispatchEvent(new Event('change', {bubbles:true}));
      await new Promise(r=>setTimeout(r,120));
      const before = t.value;
      document.getElementById('btnNow').click();
      await new Promise(r=>setTimeout(r,220));
      return {before: before, after: t.value};
    }""")
    print('now', r)
    print('errs', errs[:3])
    ctx.close(); br.close()
