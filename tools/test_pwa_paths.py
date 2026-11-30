#!/usr/bin/env python3
"""PWA 설치 버튼·시트의 갈래별 동작을 확인합니다(로컬 서버용).

    python3 tools/test_pwa_paths.py http://127.0.0.1:8765/

1) Android Chrome · beforeinstallprompt 가 잡힌 경우 → 누르면 바로 prompt()
2) iOS Safari → 공유 버튼 안내 시트
3) 데스크톱 Chrome(프롬프트 없음) → 주소창 설치 아이콘 안내
4) 이미 standalone 으로 실행 중 → "앱으로 실행 중" 표시
5) 외부 API(open-meteo 등) 요청은 서비스 워커가 가로채지 않음(캐시에 안 들어감)
"""
import json
import sys

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8765/'
UA_ANDROID = ('Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) '
              'Chrome/131.0.0.0 Mobile Safari/537.36')
UA_IOS = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 '
          '(KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1')
UA_DESKTOP = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) '
              'Chrome/131.0.0.0 Safari/537.36')

out = {}


def open_page(ctx, url=URL):
    page = ctx.new_page()
    errs = []
    page.on('pageerror', lambda e: errs.append(str(e)))
    page.goto(url, wait_until='load', timeout=45000)
    page.wait_for_timeout(1200)
    return page, errs


with sync_playwright() as p:
    browser = p.chromium.launch()

    # 1) Android + beforeinstallprompt
    ctx = browser.new_context(viewport={'width': 390, 'height': 844}, user_agent=UA_ANDROID, locale='ko-KR')
    page, errs = open_page(ctx)
    res = page.evaluate("""async () => {
        const fake = new Event('beforeinstallprompt');
        let prompted = 0;
        fake.prompt = () => { prompted++; };
        fake.userChoice = Promise.resolve({outcome: 'accepted'});
        window.dispatchEvent(fake);
        const before = {label: document.getElementById('pwaInstallLabel').textContent,
                        note: document.getElementById('pwaInstallNote').textContent,
                        hasPrompt: window.ByeolneoulPWA.hasPrompt()};
        document.getElementById('btnInstall').click();
        await new Promise(r => setTimeout(r, 250));
        return {before, prompted, after: {label: document.getElementById('pwaInstallLabel').textContent,
                badge: !document.getElementById('pwaInstallBadge').hidden,
                sheetShown: !document.getElementById('pwaSheet') || document.getElementById('pwaSheet').hidden === false},
                installed: window.ByeolneoulPWA.isInstalled()};
    }""")
    out['android_prompt'] = res
    out['android_prompt']['pageErrors'] = errs
    ctx.close()

    # 2) iOS Safari
    ctx = browser.new_context(viewport={'width': 390, 'height': 844}, user_agent=UA_IOS, locale='ko-KR')
    page, errs = open_page(ctx)
    out['ios'] = page.evaluate("""async () => {
        const note = document.getElementById('pwaInstallNote').textContent;
        document.getElementById('btnInstall').click();
        await new Promise(r => setTimeout(r, 200));
        const s = document.getElementById('pwaSheet');
        const r = {note, shown: s && !s.hidden, title: document.getElementById('pwaSheetTitle').textContent,
                   steps: [...document.querySelectorAll('#pwaSteps li')].map(li => li.innerText)};
        s.querySelector('[data-pwa-close]').click();
        r.closedByButton = s.hidden;
        return r;
    }""")
    out['ios']['pageErrors'] = errs
    page.screenshot(path='/workspace/work/pwa-4-ios-sheet.png')
    page.evaluate("document.getElementById('btnMore').click()")
    page.wait_for_timeout(300)
    page.screenshot(path='/workspace/work/pwa-5-menu-top.png')
    ctx.close()

    # 3) 데스크톱 Chrome (프롬프트 없음)
    ctx = browser.new_context(viewport={'width': 390, 'height': 844}, user_agent=UA_DESKTOP, locale='ko-KR')
    page, errs = open_page(ctx)
    out['desktop'] = page.evaluate("""async () => {
        document.getElementById('btnInstall').click();
        await new Promise(r => setTimeout(r, 200));
        const s = document.getElementById('pwaSheet');
        const r = {shown: s && !s.hidden, title: (document.getElementById('pwaSheetTitle')||{}).textContent, note: document.getElementById('pwaInstallNote').textContent};
        s.querySelector('[data-pwa-close]').click();
        return r;
    }""")
    out['desktop']['pageErrors'] = errs
    ctx.close()

    # 4) standalone 실행 중
    ctx = browser.new_context(viewport={'width': 390, 'height': 844}, user_agent=UA_IOS, locale='ko-KR')
    ctx.add_init_script("""
        // 홈 화면 앱으로 실행된 상태를 흉내냅니다
        Object.defineProperty(window.navigator, 'standalone', {get: () => true});
        const mm = window.matchMedia;
        window.matchMedia = q => q.includes('display-mode: standalone')
            ? {matches: true, addEventListener(){}, addListener(){}, media: q, onchange: null}
            : mm.call(window, q);
    """)
    page, errs = open_page(ctx)
    out['standalone'] = page.evaluate("""async () => {
        window.ByeolneoulPWA.refresh();
        const r = {label: document.getElementById('pwaInstallLabel').textContent,
                   note: document.getElementById('pwaInstallNote').textContent,
                   badge: !document.getElementById('pwaInstallBadge').hidden,
                   isStandalone: window.ByeolneoulPWA.isStandalone()};
        document.getElementById('btnInstall').click();
        await new Promise(res => setTimeout(res, 150));
        r.toast = (document.getElementById('toast')||{}).textContent;
        const sh = document.getElementById('pwaSheet');
        r.sheetShown = !!sh && !sh.hidden;
        return r;
    }""")
    out['standalone']['pageErrors'] = errs
    page.screenshot(path='/workspace/work/pwa-6-standalone-menu.png')
    ctx.close()

    # 5) 외부 API 는 캐시에 남지 않는지 (같은 출처만 캐시)
    ctx = browser.new_context(viewport={'width': 390, 'height': 844}, user_agent=UA_IOS, locale='ko-KR')
    page, errs = open_page(ctx)
    page.wait_for_timeout(2500)
    out['cache_scope'] = page.evaluate("""async () => {
        const keys = await caches.keys();
        let foreign = [], total = 0, sample = [];
        for (const k of keys) {
            const c = await caches.open(k);
            for (const req of await c.keys()) {
                total++;
                const u = new URL(req.url);
                if (u.origin !== location.origin) foreign.push(req.url);
                else if (sample.length < 6) sample.push(u.pathname);
            }
        }
        return {total, foreign, sample};
    }""")
    out['cache_scope']['pageErrors'] = errs
    # 외부 API 요청이 서비스 워커에게 가로채이지 않는지: 네트워크 응답이 그대로 오는지 확인
    out['external_fetch'] = page.evaluate("""async () => {
        try {
            const r = await fetch('https://api.open-meteo.com/v1/forecast?latitude=37.2&longitude=127.03&hourly=cloud_cover&forecast_days=1', {mode: 'cors'});
            return {ok: r.ok, status: r.status, type: r.type};
        } catch (e) { return {error: String(e)}; }
    }""")
    ctx.close()
    browser.close()

print(json.dumps(out, ensure_ascii=False, indent=2))
