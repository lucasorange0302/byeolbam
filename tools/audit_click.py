#!/usr/bin/env python3
"""별너울 전 버튼·전 탭·전 모달 실클릭 감사 (4환경).

- 환경: mobile 390×844, desktop 1280×800, landscape 844×390, standalone(노치 모사)
- 각 화면(view)마다 보이는 클릭 요소를 하나씩 실제 클릭하고
  콘솔 오류 / 페이지 예외 / 4xx·5xx / 가로 넘침을 기록한다.
- 위험한 클릭(외부 전송·다운로드·설치·삭제)은 건너뛰고 목록에 남긴다.
"""
import asyncio, json, os, sys
from playwright.async_api import async_playwright

BASE = os.environ.get('BASE_URL', 'http://127.0.0.1:8765/index.html')
OUT = os.path.join(os.path.dirname(__file__), '..', '..', 'tmp', 'audit')
os.makedirs(OUT, exist_ok=True)

VIEWS = ['today', 'skymap', 'live', 'catalog', 'spacearchive', 'calendar',
         'sites', 'lab', 'guide', 'science', 'learn', 'news', 'plan']

SKIP_TEXT = ['보내기', '전송', '다운로드', '내보내기', '설치', '삭제', '초기화',
             '복사', '인쇄', '공유', '카카오', 'GPS', '정확한 위치', '알림']

# 클릭 대상: 화면 안의 버튼·칩·탭·접이식 머리·카드 등
CLICKABLE_JS = """(view) => {
  const sec = document.querySelector('main > section[data-view="' + view + '"]');
  if (!sec) return [];
  const sel = 'button, [role="tab"], .chip, .unit-head, .learn-unit-head, .sit-head, ' +
              'summary, .cat-card, .cookie-open, .news-card, .tl-item, .acc-head';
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
               tag: el.tagName.toLowerCase(), dis: r.width });
  });
  return out;
}"""


async def click_and_check(page, bag, view, item, idx):
    sel = item['key']
    errs_before = len(bag['err'])
    try:
        loc = page.locator(sel).first
        if await loc.count() == 0:
            return 'missing'
        await loc.scroll_into_view_if_needed(timeout=900)
        await loc.click(timeout=1200)
        await page.wait_for_timeout(120)
    except Exception as e:
        # 가려짐·사라짐은 오류가 아니라 상태 변화일 수 있음
        msg = str(e).split('\n')[0][:120]
        bag['clickskipped'].append([view, item['text'], msg])
        await page.keyboard.press('Escape')
        await page.wait_for_timeout(80)
        return 'skip'
    # 열린 모달/시트 닫기
    for _ in range(3):
        try:
            opened = await page.evaluate("""() => {
              const els = [...document.querySelectorAll('.modal:not([hidden]), .sheet:not([hidden]), .lightbox:not([hidden]), dialog[open]')];
              return els.filter(e => { const r = e.getBoundingClientRect(); return r.width > 10 && getComputedStyle(e).visibility !== 'hidden'; }).length;
            }""")
        except Exception:
            opened = 0
        if not opened:
            break
        await page.keyboard.press('Escape')
        await page.wait_for_timeout(120)
    if len(bag['err']) > errs_before:
        bag['err'][-1]['where'] = view + ' :: ' + item['text'][:30] + ' ' + sel
    return 'ok'


async def run_env(p, cfg, results):
    name = cfg['name']
    browser = await p.chromium.launch(args=['--force-color-profile=srgb'])
    ctx = await browser.new_context(viewport={'width': cfg['w'], 'height': cfg['h']},
                                    device_scale_factor=2, is_mobile=cfg.get('mobile', False),
                                    has_touch=cfg.get('touch', False),
                                    locale='ko-KR', timezone_id='Asia/Seoul')
    if cfg.get('standalone'):
        await ctx.add_init_script("""
          Object.defineProperty(navigator, 'standalone', {get: () => true});
          window.matchMedia = (function (orig) {
            return function (q) {
              if (q.indexOf('display-mode: standalone') >= 0) return {matches: true, media: q, addEventListener(){}, removeEventListener(){}, addListener(){}, removeListener(){}} ;
              return orig.call(window, q);
            };
          })(window.matchMedia);
        """)
    page = await ctx.new_page()
    bag = {'err': [], 'console': [], 'bad': [], 'clickskipped': []}
    page.on('console', lambda m: (bag['console'].append(m.type + ': ' + m.text[:200]),
                                  bag['err'].append({'kind': 'console', 'text': m.text[:300]}) if m.type == 'error' else None))
    page.on('pageerror', lambda e: bag['err'].append({'kind': 'pageerror', 'text': str(e)[:300]}))
    page.on('response', lambda r: bag['bad'].append([r.status, r.url[:160]]) if r.status >= 400 else None)

    env = {'env': name, 'views': {}, 'clicks': 0, 'skipped': []}
    await page.goto(BASE, wait_until='domcontentloaded', timeout=30000)
    await page.wait_for_timeout(400)

    for view in VIEWS:
        await page.evaluate("v => window.__views && window.__views.go(v)", view)
        await page.wait_for_timeout(600)
        # 넘침 측정
        over = await page.evaluate("""() => {
          const de = document.documentElement;
          const w = window.innerWidth;
          const bad = [];
          document.querySelectorAll('main > section[data-view]:not([hidden]) *').forEach(e => {
            const r = e.getBoundingClientRect();
            if (r.width > 0 && (r.right > w + 1.5 || r.left < -1.5)) {
              const cs = getComputedStyle(e);
              if (cs.position === 'fixed' || cs.visibility === 'hidden' || cs.opacity === '0') return;
              // 가로 스크롤 컨테이너 안의 내용은 넘침이 아님
              let p = e.parentElement, inside = false;
              while (p && p !== document.body) { const ps = getComputedStyle(p); if (ps.overflowX === 'auto' || ps.overflowX === 'scroll') { inside = true; break; } p = p.parentElement; }
              if (inside) return;
              bad.push([e.tagName.toLowerCase(), (e.className || '').toString().slice(0, 50), Math.round(r.left), Math.round(r.right)]);
            }
          });
          return {doc: de.scrollWidth, win: w, over: bad.slice(0, 6)};
        }""")
        errs0 = len(bag['err'])
        items = await page.evaluate(CLICKABLE_JS, view)
        # 같은 종류의 카드는 앞의 4개만 눌러 시간을 지킨다
        seen = {}
        capped = []
        for it in items:
            k = (it['tag'], it['text'][:12])
            seen[k] = seen.get(k, 0) + 1
            if seen[k] <= 4:
                capped.append(it)
        items = capped
        print('  view', view, 'items', len(items), flush=True)
        clicked = 0
        for it in items:
            if any(s in it['text'] for s in SKIP_TEXT):
                env['skipped'].append([view, it['text'][:30]])
                continue
            r = await click_and_check(page, bag, view, it, clicked)
            if clicked % 10 == 0:
                print('    clicked', clicked, flush=True)
            if r == 'ok':
                clicked += 1
            await page.evaluate("v => window.__views && window.__views.go(v)", view)
            await page.wait_for_timeout(120)
        env['clicks'] += clicked
        env['views'][view] = {
            'clickables': len(items), 'clicked': clicked,
            'overflow': over, 'errors': bag['err'][errs0:][:8]
        }

    env['errors'] = bag['err'][:25]
    env['consoleWarn'] = [c for c in bag['console'] if c.startswith('warning')][:8]
    env['bad'] = [b for b in bag['bad'] if 'favicon' not in b[1]][:15]
    env['skipped'] += bag['clickskipped'][:10]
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
    only = sys.argv[1] if len(sys.argv) > 1 else None
    results = []
    async with async_playwright() as p:
        for cfg in envs:
            if only and only != cfg['name']:
                continue
            await run_env(p, cfg, results)
    path = os.path.join(OUT, 'click-audit.json')
    json.dump(results, open(path, 'w'), ensure_ascii=False, indent=1)
    tc = 0
    for r in results:
        print('==', r['env'], 'clicks', r['clicks'], 'errors', len(r['errors']), 'bad', len(r['bad']))
        tc += r['clicks']
        for v, d in r['views'].items():
            if d['errors'] or d['overflow']['over'] or d['overflow']['doc'] > d['overflow']['win'] + 1:
                print('  ', v, 'click', d['clicked'], '/', d['clickables'], 'doc', d['overflow']['doc'], 'win', d['overflow']['win'])
                for e in d['errors'][:3]:
                    print('     ERR', e)
                for o in d['overflow']['over'][:3]:
                    print('     OVER', o)
    print('total clicks', tc, '· saved', path)


asyncio.run(main())
