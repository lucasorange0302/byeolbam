#!/usr/bin/env python3
"""별너울 보안 점검 — 입력 경로 XSS 주입 · localStorage 손상 · 외부 링크 rel.

각 입력에 <img src=x onerror>·" onmouseover=·javascript: 같은 페이로드를 넣고
① 스크립트가 실제로 실행됐는지(window.__xss) ② DOM에 태그로 살아남았는지 확인한다.
"""
import asyncio, json, os
from playwright.async_api import async_playwright

BASE = os.environ.get('BASE_URL', 'http://127.0.0.1:8765/mobile.html')
PAYLOADS = [
    '<img src=x onerror="window.__xss=1">',
    '"><svg/onload=window.__xss=1>',
    "';window.__xss=1;'",
    '<script>window.__xss=1</script>',
    'javascript:window.__xss=1',
]
results = []


async def probe(pg, label, action, check_js):
    for pl in PAYLOADS:
        await pg.evaluate("() => { window.__xss = 0; }")
        try:
            await action(pg, pl)
        except Exception as e:
            print('  ?? action failed', label, str(e).split('\n')[0][:90], flush=True)
            results.append({'where': label, 'action_error': str(e).split('\n')[0][:120]})
            continue
        await pg.wait_for_timeout(260)
        st = await pg.evaluate(check_js or "() => ({xss: window.__xss, imgs: document.querySelectorAll('img[src=\"x\"], svg[onload]').length})")
        if st.get('xss') or st.get('imgs'):
            results.append({'where': label, 'payload': pl, 'state': st})
            print('  !! XSS', label, pl, st, flush=True)
        else:
            print('  ok', label, flush=True)
        # 페이로드가 남은 상태를 지운다
        await pg.evaluate("() => { document.querySelectorAll('input').forEach(i => { if (i.value.includes('onerror') || i.value.includes('svg')) i.value = ''; }); }")


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, locale='ko-KR')
        pg = await ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)[:200]))
        pg.on('console', lambda m: errs.append('console:' + m.text[:160]) if m.type == 'error' else None)
        await pg.add_init_script("try { localStorage.setItem('bw.welcome.seen','1'); } catch(e) {}")
        await pg.goto(BASE, wait_until='domcontentloaded')
        await pg.wait_for_timeout(800)
        await pg.evaluate("() => { const w = document.querySelector('#bwWelcome'); if (w) w.hidden = true; document.querySelectorAll('[data-bww-close]').forEach(e => e.remove()); }")
        await pg.evaluate("() => { window.__xss = 0; }")

        # 1) 도감 검색
        await pg.evaluate("() => window.__views.go('catalog')")
        await pg.wait_for_timeout(500)

        async def cat_search(pg, pl):
            await pg.fill('#searchInput', pl) if await pg.locator('#searchInput').count() else None
            await pg.wait_for_timeout(200)

        await probe(pg, 'catalog-search', cat_search,
                    "() => ({xss: window.__xss, imgs: document.querySelectorAll('#searchResults img[src=\"x\"], #searchResults svg[onload], #catalogBody img[src=\"x\"]').length, text: (document.querySelector('.search-empty, #searchHint')||{}).innerText||''})")

        # 2) 라이브 하늘 → AI 질문
        await pg.evaluate("() => window.__views.go('live')")
        await pg.wait_for_timeout(500)
        opened = await pg.evaluate("""() => { const d = document.querySelector('#aiDrawer'); if (d) { d.hidden = false; document.body.classList.add('space-lock'); return true; } return false; }""")
        await pg.wait_for_timeout(300)
        if await pg.locator('#aiInput').count():

            async def ai_send(pg, pl):
                await pg.fill('#aiInput', pl)
                await pg.click('#aiSend')
                await pg.wait_for_timeout(600)

            await probe(pg, 'ai-question', ai_send,
                        "() => ({xss: window.__xss, imgs: document.querySelectorAll('#aiLog img[src=\"x\"], #aiLog svg[onload]').length, html: document.querySelector('#aiLog').innerHTML.length})")

        # 3) 관측 로그 (장소·대상·메모)
        await pg.evaluate("() => window.__views.go('plan')")
        await pg.wait_for_timeout(500)
        if await pg.locator('#logPlace').count():

            print('log inputs found', flush=True)

            async def log_add(pg, pl):
                await pg.fill('#logPlace', pl)
                await pg.fill('#logTarget', pl)
                await pg.fill('#logMemo', pl)

                btn = pg.locator('#btnLogSave, #logSave, [data-log-save]').first
                if await btn.count():
                    await btn.click()
                await pg.wait_for_timeout(250)

            await probe(pg, 'obs-log', log_add,
                        "() => ({xss: window.__xss, imgs: document.querySelectorAll('#logList img[src=\"x\"], #obsLog img[src=\"x\"], .log-item img[src=\"x\"]').length})")

        # 4) 피드백 (내용·연락처) — 전송하지 않고 '기기에 저장' 목록만
        await pg.evaluate("() => window.__views.go('live')")
        fb = await pg.evaluate("""() => { const b = document.querySelector('[data-fb-open], #btnFeedback, [data-view-btn="feedback"]'); if (b) { b.click(); return true; } return false; }""")
        await pg.wait_for_timeout(400)
        if await pg.locator('#fbText, textarea[name="message"]').count():
            sel = '#fbText' if await pg.locator('#fbText').count() else 'textarea[name="message"]'

            async def fb_type(pg, pl):
                await pg.fill(sel, pl)
                await pg.wait_for_timeout(150)
                # 제출하지 않고 닫기 (외부 전송 금지)
                await pg.keyboard.press('Escape')

            await probe(pg, 'feedback-text', fb_type,
                        "() => ({xss: window.__xss, imgs: document.querySelectorAll('#fbQueue img[src=\"x\"], .fb-queue img[src=\"x\"]').length})")

        # 5) localStorage 손상 주입 → 새로고침 뒤 화면이 살아 있는지
        poison = {
            'ob.state': '{"dateStr": "<img src=x onerror=window.__xss=1>", "site": null}',
            'ob.sites': 'not-json',
            'ob.log': '[{"place":"<img src=x onerror=window.__xss=1>","target":"x"}]',
            'ob.fb.queue': '[{"t":"<img src=x onerror=window.__xss=1>"}]',
            'ob.settings': '{"red":true,"units":"<img src=x onerror=window.__xss=1>"}',
            'ob.ai.key': '{"gemini":"<img src=x onerror=window.__xss=1>"}',
        }
        await pg.evaluate("""(obj) => { Object.keys(obj).forEach(k => { try { localStorage.setItem(k, obj[k]); } catch(e){} }); }""", poison)
        await pg.reload(wait_until='domcontentloaded')
        await pg.wait_for_timeout(1200)
        st = await pg.evaluate("""() => ({xss: window.__xss, imgs: document.querySelectorAll('img[src="x"]').length,
            alive: !!(window.__views && window.__views.current()), view: window.__views && window.__views.current(),
            title: document.title})""")
        results.append({'where': 'localStorage-poison', 'state': st})
        print('  localStorage poison →', st, flush=True)

        # 6) 외부 링크 rel 점검 (정적 검사)
        rels = await pg.evaluate("""() => [...document.querySelectorAll('a[target="_blank"]')]
            .filter(a => !/noopener|noreferrer/.test(a.rel)).map(a => a.href).slice(0, 10)""")
        print('  target=_blank without rel:', rels, flush=True)
        results.append({'where': 'rel-missing', 'links': rels})
        print('pageerrors:', errs[:8], flush=True)

        json.dump(results, open(os.path.join(os.path.dirname(__file__), '..', '..', 'tmp', 'audit', 'security.json'), 'w'), ensure_ascii=False, indent=1)
        bad = [r for r in results if r.get('state', {}).get('xss') or r.get('state', {}).get('imgs') or r.get('links')]
        print('FINDINGS', len(bad))
        await b.close()

asyncio.run(main())
