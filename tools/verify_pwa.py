#!/usr/bin/env python3
"""별너울 PWA 검증 — 모바일 390×844 헤드리스 Chromium으로 라이브(또는 로컬) 사이트를 열어 확인합니다.

    python3 tools/verify_pwa.py https://parallax-kr.vercel.app/
    python3 tools/verify_pwa.py http://127.0.0.1:8765/

확인 항목
  · manifest.webmanifest 200 + JSON 파싱 + 필수 필드
  · sw.js 등록 → navigator.serviceWorker.ready → active, 캐시 이름
  · 아이콘 3종 200 + 실제 픽셀 크기(PNG 헤더)
  · HTML 메타태그(manifest·apple-touch-icon·apple-mobile-web-app-*)
  · ☰ 더보기 메뉴의 [앱으로 설치] 버튼 + 상태 문구 + 안내 시트
  · 콘솔 오류 0건
  · 기존 기능(오늘 밤 요약·행성표·도감·라이브 하늘·지역 선택) 회귀 없음
  · 오프라인 재방문 시 서비스 워커가 화면을 대신 제공
스크린샷은 /workspace/work/pwa-*.png 로 남깁니다.
"""
import json
import pathlib
import struct
import sys
import urllib.request

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else 'https://parallax-kr.vercel.app/'
OUT = pathlib.Path('/workspace/work')
OUT.mkdir(parents=True, exist_ok=True)
report = {'url': URL, 'checks': {}, 'errors': [], 'warnings': []}


def png_size(data: bytes):
    assert data[:8] == b'\x89PNG\r\n\x1a\n', 'PNG 시그니처 아님'
    w, h = struct.unpack('>II', data[16:24])
    return w, h


def http_check(path):
    url = URL.rstrip('/') + '/' + path.lstrip('./')
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            return {'status': r.status, 'len': len(r.read()), 'type': r.headers.get('content-type')}
    except Exception as e:  # noqa: BLE001
        return {'status': None, 'error': str(e)}


def main():
    # ---- 정적 파일 (서비스 워커와 무관한 원본 응답)
    statics = {}
    for p in ['manifest.webmanifest', 'sw.js', 'assets/icons/icon-192.png',
              'assets/icons/icon-512.png', 'assets/icons/apple-touch-icon.png']:
        statics[p] = http_check(p)
        if statics[p].get('status') != 200:
            report['errors'].append(f'{p} HTTP {statics[p]}')
    for p, want in [('assets/icons/icon-192.png', (192, 192)),
                    ('assets/icons/icon-512.png', (512, 512)),
                    ('assets/icons/apple-touch-icon.png', (180, 180))]:
        try:
            with urllib.request.urlopen(URL.rstrip('/') + '/' + p, timeout=20) as r:
                size = png_size(r.read())
            statics[p]['pixels'] = f'{size[0]}×{size[1]}'
            if size != want:
                report['errors'].append(f'{p} 픽셀 {size} ≠ {want}')
        except Exception as e:  # noqa: BLE001
            report['errors'].append(f'{p} 픽셀 확인 실패: {e}')
    report['checks']['static'] = statics

    # ---- manifest 내용
    try:
        with urllib.request.urlopen(URL.rstrip('/') + '/manifest.webmanifest', timeout=20) as r:
            man = json.loads(r.read().decode('utf-8'))
        need = {'name', 'short_name', 'start_url', 'display', 'background_color', 'theme_color', 'icons'}
        missing = need - set(man)
        report['checks']['manifest'] = {k: man.get(k) for k in
                                        ['name', 'short_name', 'start_url', 'scope', 'display',
                                         'background_color', 'theme_color']}
        report['checks']['manifest']['icons'] = man.get('icons')
        if missing:
            report['errors'].append(f'manifest 필수 필드 없음: {sorted(missing)}')
        if man.get('display') != 'standalone':
            report['errors'].append('display != standalone')
        if man.get('theme_color', '').lower() != '#070b14' or man.get('background_color', '').lower() != '#070b14':
            report['warnings'].append('theme/background 색이 #070b14 아님')
    except Exception as e:  # noqa: BLE001
        report['errors'].append(f'manifest 파싱 실패: {e}')

    console = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                                  locale='ko-KR', timezone_id='Asia/Seoul',
                                  user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) '
                                             'AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1')
        page = ctx.new_page()
        page.on('console', lambda m: console.append({'type': m.type, 'text': m.text[:300]})
                if m.type in ('error', 'warning') else None)
        page.on('pageerror', lambda e: console.append({'type': 'pageerror', 'text': str(e)[:300]}))
        page.goto(URL, wait_until='load', timeout=60000)
        page.wait_for_timeout(2500)

        report['checks']['landing'] = page.evaluate("""() => ({
            url: location.href,
            layout: document.documentElement.getAttribute('data-layout'),
            manifest: (document.querySelector('link[rel=manifest]') || {}).href || null,
            appleIcon: (document.querySelector('link[rel=apple-touch-icon]') || {}).href || null,
            appleCapable: (document.querySelector('meta[name=apple-mobile-web-app-capable]') || {}).content || null,
            statusBar: (document.querySelector('meta[name=apple-mobile-web-app-status-bar-style]') || {}).content || null,
            appleTitle: (document.querySelector('meta[name=apple-mobile-web-app-title]') || {}).content || null,
            themeColor: (document.querySelector('meta[name=theme-color]') || {}).content || null,
            title: document.title
        })""")

        # ---- 서비스 워커
        sw = page.evaluate("""async () => {
            if (!('serviceWorker' in navigator)) return {supported: false};
            const reg = await Promise.race([
                navigator.serviceWorker.ready,
                new Promise((_, rej) => setTimeout(() => rej(new Error('ready timeout 20s')), 20000))
            ]).catch(e => ({error: String(e)}));
            if (!reg || reg.error) return {supported: true, error: (reg && reg.error) || 'no registration'};
            const keys = await caches.keys();
            const names = await Promise.all(keys.map(async k => ({name: k, count: (await (await caches.open(k)).keys()).length})));
            return {supported: true, scope: reg.scope, active: !!reg.active, state: reg.active && reg.active.state,
                    controller: !!navigator.serviceWorker.controller, caches: names};
        }""")
        report['checks']['serviceWorker'] = sw
        if not sw.get('active'):
            report['errors'].append(f'서비스 워커 활성 아님: {sw}')

        # manifest 실제 로드(브라우저 관점)
        report['checks']['manifestFetch'] = page.evaluate("""async () => {
            const href = (document.querySelector('link[rel=manifest]') || {}).href;
            if (!href) return {ok: false, why: 'link 없음'};
            const r = await fetch(href, {cache: 'no-store'});
            const j = await r.json().catch(() => null);
            return {ok: r.ok, status: r.status, name: j && j.name, icons: j && j.icons && j.icons.length};
        }""")

        # ---- 기존 기능 회귀 확인
        page.wait_for_timeout(600)
        report['checks']['features'] = page.evaluate("""() => {
            const n = s => document.querySelectorAll(s).length;
            const txt = s => (document.querySelector(s) || {}).textContent || '';
            return {
                provinces: n('#provinceSelect option'),
                districts: n('#districtSelect option'),
                summaryPlace: txt('#summaryPlace').trim(),
                darkWindow: txt('#heroDarkWindow').trim(),
                score: txt('#heroScoreNum').trim(),
                planetRows: n('#planetTable tbody tr'),
                catalogCards: n('#catalogGrid > *'),
                constCards: n('#conGrid > *'),
                siteCards: n('#siteGrid > *'),
                glossary: n('#glossaryList > *'),
                events: n('#eventList > *'),
                liveCanvas: (() => { const c = document.getElementById('liveCanvas'); return c ? {w: c.width, h: c.height} : null; })(),
                skyMapNodes: n('#skyMap > *'),
                installBtn: !!document.getElementById('btnInstall'),
                installLabel: txt('#pwaInstallLabel').trim(),
                installNote: txt('#pwaInstallNote').trim()
            };
        }""")

        # ---- 설치 버튼 · 안내 시트
        page.screenshot(path=str(OUT / 'pwa-1-hero.png'))
        page.evaluate("document.getElementById('btnMore') && document.getElementById('btnMore').click()")
        page.wait_for_timeout(350)
        page.screenshot(path=str(OUT / 'pwa-2-menu.png'))
        report['checks']['installButtonVisible'] = page.evaluate(
            "() => { const b = document.getElementById('btnInstall'); if(!b) return false; const r = b.getBoundingClientRect(); return r.width > 0 && r.height > 0 && !document.getElementById('moreMenu').hidden; }")

        page.evaluate("document.getElementById('btnInstall').click()")
        page.wait_for_timeout(500)
        sheet = page.evaluate("""() => {
            const s = document.getElementById('pwaSheet');
            if (!s) return {shown: false};
            return {shown: !s.hidden, title: (document.getElementById('pwaSheetTitle')||{}).textContent,
                    steps: document.querySelectorAll('#pwaSteps li').length,
                    menuClosed: document.getElementById('moreMenu').hidden};
        }""")
        report['checks']['guideSheet'] = sheet
        if not sheet.get('shown'):
            report['errors'].append('안내 시트가 열리지 않음')
        page.screenshot(path=str(OUT / 'pwa-3-sheet-ios.png'))
        page.evaluate("document.querySelector('#pwaSheet [data-pwa-close]').click()")

        # iOS 안내 문구가 브리프대로인지
        report['checks']['iosGuideText'] = page.evaluate("""() => {
            window.ByeolneoulPWA.showGuide('ios');
            const s = document.getElementById('pwaSheet');
            const t = s ? s.innerText : '';
            document.querySelector('#pwaSheet [data-pwa-close]').click();
            return {hasShare: t.includes('공유'), hasAdd: t.includes('홈 화면에 추가'), shown: s && !s.hidden};
        }""")

        # ---- 오프라인 재방문(서비스 워커 캐시)
        ctx.set_offline(True)
        try:
            page.reload(wait_until='domcontentloaded', timeout=30000)
            page.wait_for_timeout(1500)
            report['checks']['offline'] = page.evaluate("""() => ({
                title: document.title, layout: document.documentElement.getAttribute('data-layout'),
                score: (document.getElementById('heroScoreNum')||{}).textContent,
                planets: document.querySelectorAll('#planetTable tbody tr').length,
                body: document.body.innerText.slice(0, 120)
            })""")
        except Exception as e:  # noqa: BLE001
            report['checks']['offline'] = {'error': str(e)}
            report['errors'].append(f'오프라인 재방문 실패: {e}')
        ctx.set_offline(False)

        browser.close()

    errs = [c for c in console if c['type'] in ('error', 'pageerror')]
    report['console'] = console[:20]
    report['errors'] += [f"console {c['type']}: {c['text']}" for c in errs]

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if report['errors'] else 0


if __name__ == '__main__':
    sys.exit(main())
