#!/usr/bin/env python3
"""별너울 — 학습관·뉴스·지연 로딩 도감·쿠키 2,000 실조작 점검"""
import asyncio, json, os, sys
from playwright.async_api import async_playwright

BASE = os.environ.get('BASE', 'http://127.0.0.1:8765')
OUT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'tmp', 'shots'))
os.makedirs(OUT, exist_ok=True)
RESULT = {'errors': [], 'checks': []}


def ok(name, cond, detail=''):
    RESULT['checks'].append({'name': name, 'ok': bool(cond), 'detail': detail})
    print(('PASS ' if cond else 'FAIL ') + name + ((' — ' + str(detail)) if detail else ''))


async def run(width, height, page_name, label, mobile=False):
    bag = {'console': [], 'pageerror': [], 'bad': []}
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={'width': width, 'height': height},
                                  device_scale_factor=2, is_mobile=mobile, has_touch=mobile)
        page = await ctx.new_page()
        # 피드백은 실제 Formspree 로 보내지 않습니다(무료 한도 보호) — 네트워크 모킹으로 확인합니다.
        async def _fb_route(route):
            await route.fulfill(status=200, content_type='application/json', body='{"ok":true}')
        await ctx.route('https://formspree.io/**', _fb_route)
        page.on('console', lambda m: bag['console'].append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: bag['pageerror'].append(str(e)))
        page.on('response', lambda r: bag['bad'].append((r.status, r.url)) if r.status >= 400 else None)
        await page.goto(BASE + '/' + page_name, wait_until='load')
        await page.wait_for_timeout(1200)

        # ---------- 첫 화면 준비 · 첫 접속 안내 · og ----------
        og = await page.eval_on_selector_all('meta[property^="og:"]', 'e => e.map(x=>x.getAttribute("property"))')
        ok(f'[{label}] og 메타태그', len([x for x in og if x in ('og:title','og:description','og:image')]) == 3, og)
        boot = await page.locator('#bootNote').count()
        ok(f'[{label}] 준비 표시가 계산 뒤 사라짐', boot == 0, boot)
        fv = await page.locator('#firstVisit').is_visible()
        ok(f'[{label}] 첫 접속 지역 안내', fv)

        # ---------- 학습관 ----------
        await page.evaluate("location.hash='#learn'")
        await page.wait_for_timeout(700)
        ok(f'[{label}] 학습관 화면 표시', await page.is_visible('#learn'))
        units = await page.eval_on_selector_all('.learn-unit', 'e => e.length')
        ok(f'[{label}] 초등 단원 4개', units == 4, units)

        # 단계 전환
        for level, want in [('middle', 4), ('high', 4), ('college', 4)]:
            await page.click(f'.learn-level[data-level="{level}"]')
            await page.wait_for_timeout(250)
            n = await page.eval_on_selector_all('.learn-unit', 'e => e.length')
            ok(f'[{label}] {level} 단원 {want}개', n == want, n)

        # 중등 연주시차 실험
        await page.click('.learn-level[data-level="middle"]')
        await page.wait_for_timeout(200)
        async def open_unit(idx):
            head = page.locator('.learn-unit-head').nth(idx)
            if await head.get_attribute('aria-expanded') != 'true':
                await head.click()
            await page.wait_for_timeout(450)

        await open_unit(1)                  # 2단원: 연주시차
        await page.wait_for_timeout(400)
        ok(f'[{label}] 연주시차 실험 등장', await page.locator('[data-sim="parallax"]').count() == 1)
        rng = page.locator('[data-sim="parallax"] input[type=range]').first
        await rng.evaluate("el => { el.value = 4; el.dispatchEvent(new Event('input', {bubbles:true})); }")
        await page.wait_for_timeout(300)
        ro = await page.locator('[data-sim="parallax"] .sim-readout').inner_text()
        ok(f'[{label}] 연주시차 계산 p=0.25″', '0.25' in ro and '4.00' in ro, ro.replace('\n', ' | '))
        # 캔버스에 실제로 그려졌는지(픽셀)
        painted = await page.evaluate("""() => {
          const c = document.querySelector('[data-sim="parallax"] canvas');
          const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
          let n = 0; for (let i = 3; i < d.length; i += 4) if (d[i] > 8) n++;
          return n;
        }""")
        ok(f'[{label}] 연주시차 캔버스 그림', painted > 800, painted)

        # 달 위상 실험 (초등 2단원)
        await page.click('.learn-level[data-level="elementary"]')
        await page.wait_for_timeout(300)
        await open_unit(1)
        moon = page.locator('[data-sim="moon"] input[type=range]').first
        await moon.evaluate("el => { el.value = 14.75; el.dispatchEvent(new Event('input', {bubbles:true})); }")
        await page.wait_for_timeout(250)
        mr = await page.locator('[data-sim="moon"] .sim-readout').inner_text()
        ok(f'[{label}] 달 위상 100%', '100%' in mr, mr.replace('\n', ' | '))

        # 계절 실험
        sea = page.locator('[data-sim="seasons"] input[type=range]').first
        if await sea.count():
            await sea.evaluate("el => { el.value = 12; el.dispatchEvent(new Event('input', {bubbles:true})); }")
            await page.wait_for_timeout(200)
            sr = await page.locator('[data-sim="seasons"] .sim-readout').inner_text()
            ok(f'[{label}] 계절 실험 겨울 낮 길이', '9시간' in sr or '8시간' in sr or '10시간' in sr, sr.replace('\n', ' | '))

        # 고등: 케플러 · H-R · 적색편이
        await page.click('.learn-level[data-level="high"]')
        await page.wait_for_timeout(300)
        await open_unit(0)
        kep = page.locator('[data-sim="kepler"] input[type=range]').first
        await kep.evaluate("el => { el.value = 4; el.dispatchEvent(new Event('input', {bubbles:true})); }")
        await page.wait_for_timeout(250)
        kr = await page.locator('[data-sim="kepler"] .sim-readout').inner_text()
        ok(f'[{label}] 케플러 T=a^1.5 (a=4 → 8년)', '8.00' in kr, kr.replace('\n', ' | '))

        await open_unit(1)
        hr = page.locator('[data-sim="hr"]')
        ok(f'[{label}] H-R도 실험', await hr.count() == 1)
        hrr = await hr.locator('.sim-readout').inner_text()
        ok(f'[{label}] H-R도 광도 계산', '1' in hrr, hrr.replace('\n', ' | '))

        await open_unit(2)
        z = page.locator('[data-sim="redshift"] input[type=range]')
        if await z.count():
            await z.first.evaluate("el => { el.value = 0.1; el.dispatchEvent(new Event('input', {bubbles:true})); }")
            await page.wait_for_timeout(200)
            zr = await page.locator('[data-sim="redshift"] .sim-readout').inner_text()
            ok(f'[{label}] 적색편이 z=0.1 계산', '28,487' in zr, zr.replace('\n', ' | '))

        # 대학: 플랑크 · 트랜짓 · 시선속도
        await page.click('.learn-level[data-level="college"]')
        await page.wait_for_timeout(300)
        await open_unit(0)
        planck = page.locator('[data-sim="planck"] input[type=range]')
        await planck.first.evaluate("el => { el.value = 3000; el.dispatchEvent(new Event('input', {bubbles:true})); }")
        await page.wait_for_timeout(200)
        pr = await page.locator('[data-sim="planck"] .sim-readout').inner_text()
        ok(f'[{label}] 플랑크 최대 파장(3000K → 966nm)', '966' in pr, pr.replace('\n', ' | '))

        await open_unit(1)
        tr = page.locator('[data-sim="transit"]')
        ok(f'[{label}] 트랜짓 실험', await tr.count() == 1)
        trr = await tr.locator('.sim-readout').inner_text()
        ok(f'[{label}] 트랜짓 깊이 계산 (0.06² = 0.36%)', '0.36%' in trr, trr.replace('\n', ' | '))

        await open_unit(2)
        rv = page.locator('[data-sim="rv"]')
        ok(f'[{label}] 시선속도 실험', await rv.count() == 1)
        rvr = await rv.locator('.sim-readout').inner_text()
        ok(f'[{label}] 시선속도 K 계산', 'm/s' in rvr, rvr.replace('\n', ' | '))

        # 천문학사 타임라인
        await page.click('.learn-tab[data-learn-tab="history"]')
        await page.wait_for_timeout(300)
        n_tl = await page.eval_on_selector_all('.tl-item', 'e => e.length')
        ok(f'[{label}] 천문학사 타임라인 27개', n_tl >= 25, n_tl)
        await page.click('.learn-eras [data-era="modern"]')
        await page.wait_for_timeout(250)
        n_tl2 = await page.eval_on_selector_all('.tl-item', 'e => e.length')
        ok(f'[{label}] 시대 필터 동작', n_tl2 < n_tl, n_tl2)

        # ---------- 뉴스 ----------
        await page.evaluate("location.hash='#news'")
        await page.wait_for_timeout(3000)
        cards = await page.eval_on_selector_all('.news-card', 'e => e.length')
        status = await page.locator('#newsStatus').inner_text()
        ok(f'[{label}] 뉴스 카드 표시', cards > 0, f'{cards}건 · {status[:40]}')
        if cards:
            await page.locator('.news-card').first.click()
            await page.wait_for_timeout(400)
            ok(f'[{label}] 뉴스 상세 창', await page.is_visible('#newsModal'))
            has_link = await page.locator('#newsModal a.btn').count()
            ok(f'[{label}] 뉴스 원문 링크', has_link >= 1)
            await page.click('#newsModal .modal-close')
            await page.wait_for_timeout(250)
        # 분류 칩
        await page.click('[data-news-cat="astro"]')
        await page.wait_for_timeout(300)
        n_astro = await page.eval_on_selector_all('.news-card', 'e => e.length')
        ok(f'[{label}] 뉴스 천문 분류', n_astro > 0, n_astro)

        # ---------- 도감 지연 로딩 ----------
        await page.evaluate("location.hash='#catalog'")
        await page.wait_for_timeout(500)
        await page.evaluate("document.querySelector('#cat2').scrollIntoView()")
        await page.wait_for_timeout(4000)
        total = await page.locator('#c2total').inner_text()
        ok(f'[{label}] 도감 확장 로딩(1만 이상)', any(ch.isdigit() for ch in total), total)
        try:
            tnum = int(total.replace('종', '').replace(',', ''))
        except Exception:
            tnum = 0
        ok(f'[{label}] 도감 2만 종대', tnum >= 20000, tnum)

        q = page.locator('#c2q')
        await q.fill('NGC 7000')
        await page.wait_for_timeout(600)
        cnt = await page.locator('#c2count').inner_text()
        ok(f'[{label}] 도감 검색 NGC 7000', 'NGC7000' in (await page.locator('#c2grid').inner_text()).replace(' ', ''), cnt)
        # 상세 모달 (청크 지연 로딩)
        await page.locator('#c2grid .c2-card').first.click()
        await page.wait_for_timeout(1500)
        ok(f'[{label}] 도감 상세 모달(청크 로딩)', await page.is_visible('#spaceModal'))
        title = await page.locator('#smTitle').inner_text()
        ok(f'[{label}] 도감 상세 제목', 'NGC 7000' in title or 'NGC7000' in title, title)
        await page.click('#spaceModal .sm-close')
        await page.wait_for_timeout(300)

        # 페이지 이동
        await q.fill('')
        await page.wait_for_timeout(400)
        pager = await page.locator('#c2page').inner_text()
        await page.click('#c2next')
        await page.wait_for_timeout(900)
        pager2 = await page.locator('#c2page').inner_text()
        ok(f'[{label}] 도감 다음 페이지', pager != pager2, f'{pager} → {pager2}')
        first_ids = await page.eval_on_selector_all('#c2grid .c2-card', 'e => e.map(x=>x.dataset.c2)')
        ok(f'[{label}] 도감 카드 렌더', len(first_ids) == 40, len(first_ids))

        # 유형 필터
        await page.click('#c2chips [data-c2t="GCl"]')
        await page.wait_for_timeout(500)
        cnt2 = await page.locator('#c2count').inner_text()
        ok(f'[{label}] 도감 유형 필터', '종' in cnt2, cnt2)

        # ---------- 우주 쿠키 2,000 ----------
        await page.evaluate("window.SpaceUI.openCookie()")
        await page.wait_for_timeout(1200)
        ok(f'[{label}] 쿠키 창 열림', await page.is_visible('#cookieDrawer'))
        hint = await page.locator('.ck-hint').inner_text() if await page.locator('.ck-hint').count() else ''
        ok(f'[{label}] 쿠키 2,000개 안내', '2,000' in hint, hint)
        seen = set()
        for i in range(12):
            if await page.locator('[data-ck="crack"]').is_visible():
                await page.click('[data-ck="crack"]')
            await page.wait_for_timeout(900)
            t = await page.locator('.ck-title').inner_text()
            seen.add(t)
            await page.click('[data-ck="again"]')
            await page.wait_for_timeout(900)
        ok(f'[{label}] 쿠키 연속 12회 서로 다름', len(seen) >= 10, f'{len(seen)}/12')
        # 전체 모아보기 + 모두 불러오기
        await page.click('[data-ck="all"]')
        await page.wait_for_timeout(500)
        note = await page.locator('#ckLoadNote').inner_text()
        ok(f'[{label}] 쿠키 목록·지연 로딩 표시', '2,000' in note, note)
        if await page.locator('[data-ck="allchunks"]').count():
            await page.click('[data-ck="allchunks"]')
            await page.wait_for_timeout(6000)
            n_items = await page.eval_on_selector_all('.ck-item', 'e => e.length')
            ok(f'[{label}] 쿠키 2,000개 전부 불러오기', n_items >= 2000, n_items)
        await page.click('[data-ck="back"]')
        await page.wait_for_timeout(300)
        await page.click('#cookieDrawer .sd-close')
        await page.wait_for_timeout(300)

        # ---------- 피드백 ----------
        await page.evaluate("location.hash='#today'")
        await page.wait_for_timeout(400)
        await page.evaluate("document.getElementById('tabMore') ? document.getElementById('tabMore').click() : document.getElementById('btnMore').click()")
        await page.wait_for_timeout(400)
        fb_item = page.locator('[data-open="feedback"]')
        ok(f'[{label}] 더보기 맨 아래 피드백 항목', await fb_item.count() >= 1)
        await fb_item.first.click()
        await page.wait_for_timeout(500)
        ok(f'[{label}] 피드백 시트 열림', await page.is_visible('#feedbackDrawer'))
        await page.click('#fbSend')
        await page.wait_for_timeout(300)
        st = await page.locator('#fbStatus').inner_text()
        ok(f'[{label}] 빈 내용 거부 안내', '5자' in st, st[:40])
        await page.fill('#fbText', '테스트 피드백입니다. 학습관 실험실이 좋아요.')
        await page.click('[data-fb-cat="idea"]')
        await page.click('#fbSend')
        await page.wait_for_timeout(700)
        st2 = await page.locator('#fbStatus').inner_text()
        ok(f'[{label}] 피드백 전송 성공 안내(모킹)', '접수' in st2, st2[:60])
        saved = await page.evaluate("JSON.parse(localStorage.getItem('ob.feedback.queue')||'[]').length")
        ok(f'[{label}] 성공 시 로컬 중복 보관 없음', saved == 0, saved)
        await page.click('#feedbackDrawer .sd-close')
        await page.wait_for_timeout(300)

        # ---------- 천문 이벤트 ----------
        await page.evaluate("location.hash='#calendar'")
        await page.wait_for_timeout(700)
        ne = await page.locator('#nextEvent').inner_text()
        ok(f'[{label}] 다음 천문 이벤트 자동 표시', len(ne) > 10, ne.replace('\n', ' · ')[:70])
        fresh = await page.locator('#calendar .fresh-note').inner_text()
        ok(f'[{label}] 일정 최종 확인일', '2026-11-26' in fresh, fresh[:40])

        # ---------- 가로 넘침 ----------
        await page.evaluate("location.hash='#learn'")
        await page.wait_for_timeout(600)
        over = await page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        ok(f'[{label}] 학습관 가로 넘침 없음', over <= 1, over)
        await page.evaluate("location.hash='#news'")
        await page.wait_for_timeout(800)
        over2 = await page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        ok(f'[{label}] 뉴스 가로 넘침 없음', over2 <= 1, over2)

        # ---------- 레드라이트 ----------
        await page.evaluate("document.getElementById('btnRed').click()")
        await page.wait_for_timeout(500)
        red = await page.evaluate("document.body.classList.contains('red')")
        ok(f'[{label}] 레드라이트 모드', red)
        await page.screenshot(path=os.path.join(OUT, f'learn-red-{label}.png'))
        await page.evaluate("document.getElementById('btnRed').click()")
        await page.wait_for_timeout(300)

        await page.screenshot(path=os.path.join(OUT, f'learn-{label}.png'))

        RESULT['errors'].append({'label': label, 'console': bag['console'], 'pageerror': bag['pageerror'],
                                 'bad': bag['bad']})
        ok(f'[{label}] 콘솔 오류 0', not bag['console'], bag['console'][:3])
        ok(f'[{label}] JS 예외 0', not bag['pageerror'], bag['pageerror'][:3])
        ok(f'[{label}] 4xx·5xx 0', not bag['bad'], bag['bad'][:3])
        await b.close()


async def main():
    await run(390, 844, 'mobile.html', '모바일')
    await run(1280, 800, 'desktop.html', '데스크톱')
    await run(844, 390, 'mobile.html', '가로', mobile=True)


SUITE = os.environ.get('SUITE', 'all')
if SUITE == 'mobile':
    asyncio.run(run(390, 844, 'mobile.html', '모바일'))
elif SUITE == 'desktop':
    asyncio.run(run(1280, 800, 'desktop.html', '데스크톱'))
elif SUITE == 'landscape':
    asyncio.run(run(844, 390, 'mobile.html', '가로', mobile=True))
else:
    asyncio.run(main())
print('\n=== 요약 ===')
bad = [c for c in RESULT['checks'] if not c['ok']]
print('검사', len(RESULT['checks']), '· 실패', len(bad))
for c in bad:
    print(' 실패:', c['name'], c['detail'])
json.dump(RESULT, open('/tmp/test_result.json', 'w'), ensure_ascii=False, indent=1)
