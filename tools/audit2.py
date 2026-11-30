#!/usr/bin/env python3
"""별너울 전 버튼·전 탭·전 모달 실클릭 감사 (4환경).

- 환경: mobile 390×844, desktop 1280×800, landscape 844×390, standalone(노치·display-mode 모사)
- 각 화면(view)마다 보이는 클릭 요소를 실제 마우스/터치로 클릭하고
  콘솔 오류 · 페이지 예외 · 4xx/5xx · 가로 넘침을 기록한다.
- 외부 전송·다운로드·설치·삭제 버튼은 건너뛰고 목록에 남긴다.
"""
import asyncio, json, os, sys
from playwright.async_api import async_playwright

BASE = os.environ.get('BASE_URL', 'http://127.0.0.1:8765/mobile.html')
OUT = os.path.join(os.path.dirname(__file__), '..', '..', 'tmp', 'audit')
os.makedirs(OUT, exist_ok=True)

VIEWS = ['today', 'skymap', 'live', 'catalog', 'spacearchive', 'calendar',
         'sites', 'lab', 'guide', 'science', 'learn', 'news', 'plan']

SKIP_TEXT = ['보내기', '전송', '다운로드', '내보내기', '설치', '삭제', '초기화',
             '복사', '인쇄', '공유', '카카오', 'GPS', '정확한 위치', '알림 받기',
             '전체 삭제', '사진 더 보기', '더 보기']

CLICKABLE_JS = """(view) => {
  const sec = document.querySelector('main > section[data-view="' + view + '"]');
  if (!sec) return [];
  const sel = 'button, [role="tab"], .chip, .unit-head, .learn-unit-head, .sit-head, ' +
              'summary, .cat-card, .cookie-open, .news-card, .tl-item, .acc-head, [role="button"]';
  const out = [];
  const all = sec.querySelectorAll(sel);
  all.forEach((el, i) => {
    const r = el.getBoundingClientRect();
    const st = getComputedStyle(el);
    if (el.disabled) return;
    if (st.display === 'none' || st.visibility === 'hidden' || r.width < 2 || r.height < 2) return;
    const t = (el.innerText || el.textContent || '').trim().slice(0, 40);
    if (!el.id) el.setAttribute('data-audit', String(i));
    out.push({ key: el.id ? ('#' + el.id) : ('[data-audit="' + i + '"]'), text: t,
               tag: el.tagName.toLowerCase() });
  });
  return out;
}"""


async def close_overlays(page):
    for _ in range(3):
        try:
            opened = await page.evaluate("""() => [...document.querySelectorAll('.modal:not([hidden]), .sheet:not([hidden]), .lightbox:not([hidden]), dialog[open], .sm[hidden]')]
               .filter(e => { const r = e.getBoundingClientRect(); return r.width > 10 && getComputedStyle(e).visibility !== 'hidden' && !e.hidden; }).length""")
        except Exception:
            opened = 0
        if not opened:
            return
        await page.keyboard.press('Escape')
        await page.wait_for_timeout(90)


GET_ITEM = """([view, idx]) => {
  const sec = document.querySelector('main > section[data-view="' + view + '"]');
  if (!sec) return null;
  const sel = 'button, [role="tab"], .chip, .unit-head, .learn-unit-head, .sit-head, ' +
              'summary, .cat-card, .cookie-open, .news-card, .tl-item, .acc-head, [role="button"]';
  const all = [...sec.querySelectorAll(sel)].filter(el => {
    const r = el.getBoundingClientRect(), st = getComputedStyle(el);
    return !el.disabled && st.display !== 'none' && st.visibility !== 'hidden' && r.width >= 2 && r.height >= 2;
  });
  const el = all[idx];
  if (!el) return null;
  el.scrollIntoView({block: 'center', inline: 'nearest'});
  const r = el.getBoundingClientRect();
  return {x: r.left + Math.min(r.width / 2, 30), y: r.top + r.height / 2,
          text: (el.innerText || '').trim().slice(0, 30), tag: el.tagName.toLowerCase(),
          n: all.length};
}"""


async def count_items(page, view):
    return await page.evaluate("""(view) => {
      const sec = document.querySelector('main > section[data-view="' + view + '"]');
      if (!sec) return 0;
      const sel = 'button, [role="tab"], .chip, .unit-head, .learn-unit-head, .sit-head, ' +
                  'summary, .cat-card, .cookie-open, .news-card, .tl-item, .acc-head, [role="button"]';
      return [...sec.querySelectorAll(sel)].filter(el => {
        const r = el.getBoundingClientRect(), st = getComputedStyle(el);
        return !el.disabled && st.display !== 'none' && st.visibility !== 'hidden' && r.width >= 2 && r.height >= 2;
      }).length;
    }""", view)


async def close_overlays(page):
    for _ in range(3):
        try:
            opened = await page.evaluate("""() => [...document.querySelectorAll('.modal, .sheet, .lightbox, dialog[open]')]
               .filter(e => { const r = e.getBoundingClientRect(); return !e.hidden && r.width > 10 && getComputedStyle(e).visibility !== 'hidden' && getComputedStyle(e).display !== 'none'; }).length""")
        except Exception:
            opened = 0
        if not opened:
            return
        await page.keyboard.press('Escape')
        await page.wait_for_timeout(80)


async def click_one(page, bag, view, idx, text_hint):
    before = len(bag['err'])
    it = await page.evaluate(GET_ITEM, [view, idx])
    if not it:
        return 'gone', None
    try:
        await page.mouse.click(it['x'], it['y'])
    except Exception as e:
        bag['deadclick'].append([view, it['text'][:24], str(e)[:80]])
        return 'dead', it['text']
    await page.wait_for_timeout(70)
    await close_overlays(page)
    if len(bag['err']) > before:
        bag['err'][-1]['where'] = view + ' :: ' + it['text'][:26].replace('\n', ' ')
    return 'ok', it['text']


async def run_env(p, cfg, results):
    name = cfg['name']
    browser = await p.chromium.launch()
    ctx = await browser.new_context(viewport={'width': cfg['w'], 'height': cfg['h']},
                                    device_scale_factor=2, is_mobile=cfg.get('mobile', False),
                                    has_touch=cfg.get('touch', False),
                                    locale='ko-KR', timezone_id='Asia/Seoul')
    if cfg.get('standalone'):
        await ctx.add_init_script("""
          Object.defineProperty(navigator, 'standalone', {get: () => true});
        """)
    page = await ctx.new_page()
    if cfg.get('standalone'):
        cdp = await ctx.new_cdp_session(page)
        try:
            await cdp.send('Emulation.setEmulatedMedia', {'features': [
                {'name': 'display-mode', 'value': 'standalone'},
                {'name': 'prefers-reduced-motion', 'value': 'no-preference'}]})
        except Exception as e:
            print('cdp', e, flush=True)
    bag = {'err': [], 'console': [], 'bad': [], 'forced': [], 'deadclick': []}
    page.on('console', lambda m: (bag['console'].append(m.type + ': ' + m.text[:200]),
                                  bag['err'].append({'kind': 'console', 'text': m.text[:300]}) if m.type == 'error' else None))
    page.on('pageerror', lambda e: bag['err'].append({'kind': 'pageerror', 'text': str(e)[:300]}))
    page.on('response', lambda r: bag['bad'].append([r.status, r.url[:160]]) if r.status >= 400 else None)

    url = BASE
    if cfg['name'] == 'desktop1280':
        url = BASE.replace('mobile.html', 'desktop.html')
    env = {'env': name, 'url': url, 'views': {}, 'clicks': 0, 'skipped': []}
    await page.goto(url, wait_until='domcontentloaded', timeout=30000)
    await page.wait_for_timeout(600)

    for view in VIEWS:
        await page.evaluate("v => window.__views && window.__views.go(v)", view)
        await page.wait_for_timeout(450)
        over = await page.evaluate("""() => {
          const de = document.documentElement, w = window.innerWidth, bad = [];
          document.querySelectorAll('main > section[data-view]:not([hidden]) *').forEach(e => {
            const r = e.getBoundingClientRect();
            if (r.width > 0 && (r.right > w + 1.5 || r.left < -1.5)) {
              const cs = getComputedStyle(e);
              if (cs.position === 'fixed' || cs.visibility === 'hidden' || cs.opacity === '0') return;
              let p = e.parentElement, inside = false;
              while (p && p !== document.body) { const ps = getComputedStyle(p); if (ps.overflowX === 'auto' || ps.overflowX === 'scroll') { inside = true; break; } p = p.parentElement; }
              if (inside) return;
              bad.push([e.tagName.toLowerCase(), (e.className || '').toString().slice(0, 40), Math.round(r.left), Math.round(r.right)]);
            }
          });
          return {doc: de.scrollWidth, win: w, over: bad.slice(0, 6), total: bad.length};
        }""")
        errs0 = len(bag['err'])
        total = await count_items(page, view)
        cap = int(os.environ.get('CAP', '40'))
        test = list(range(min(total, cap)))
        print('  view', view, 'items', total, 'test', len(test), flush=True)
        clicked, skipped = 0, 0
        for idx in test:
            it = await page.evaluate(GET_ITEM, [view, idx])
            if not it:
                continue
            if any(k in it['text'] for k in SKIP_TEXT):
                env['skipped'].append([view, it['text'][:26].replace('\n', ' ')])
                skipped += 1
                continue
            r, txt = await click_one(page, bag, view, idx, it['text'])
            if r == 'ok':
                clicked += 1
            await page.evaluate("v => window.__views && window.__views.go(v)", view)
            await page.wait_for_timeout(60)
        env['clicks'] += clicked
        env['views'][view] = {'clickables': total, 'tested': len(test), 'clicked': clicked,
                              'overflow': over, 'errors': bag['err'][errs0:][:8]}
    env['errors'] = bag['err'][:30]
    env['bad'] = [b for b in bag['bad'] if 'favicon' not in b[1]][:15]
    env['forced'] = bag['forced'][:20]
    env['deadclick'] = bag['deadclick'][:20]
    results.append(env)
    await ctx.close()
    await browser.close()


async def main():
    envs = [
        {'name': 'mobile390', 'w': 390, 'h': 844, 'mobile': True, 'touch': True},
        {'name': 'desktop1280', 'w': 1280, 'h': 800},
        {'name': 'landscape844', 'w': 844, 'h': 390, 'mobile': True, 'touch': True},
        {'name': 'standalone390', 'w': 390, 'h': 844, 'mobile': True, 'touch': True, 'standalone': True},
    ]
    only = sys.argv[1].split(',') if len(sys.argv) > 1 else None
    results = []
    async with async_playwright() as p:
        for cfg in envs:
            if only and cfg['name'] not in only:
                continue
            await run_env(p, cfg, results)
    path = os.path.join(OUT, 'click-audit.json')
    json.dump(results, open(path, 'w'), ensure_ascii=False, indent=1)
    tc = 0
    for r in results:
        print('==', r['env'], 'clicks', r['clicks'], 'errors', len(r['errors']), 'bad', len(r['bad']), 'dead', len(r['deadclick']))
        tc += r['clicks']
        for v, d in r['views'].items():
            if d['errors'] or d['overflow']['total']:
                print('  ', v, 'click', d['clicked'], '/', d['tested'], 'doc', d['overflow']['doc'], 'win', d['overflow']['win'], 'over', d['overflow']['total'])
            for e in d['errors'][:3]:
                print('     ERR', e)
            for o in d['overflow']['over'][:3]:
                print('     OVER', o)
        for e in r['errors'][:5]:
            print('   TOPERR', e)
    print('total clicks', tc, '· saved', path)


asyncio.run(main())
