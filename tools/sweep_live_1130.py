#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🔭 별너울 실서버 실브라우저 점검 (2026-11-30 낮 12시 회차)

Vercel 실서버(https://parallax-kr.vercel.app)를 모바일 390×844 · 데스크톱 1280×800 으로 열어
  1) 14개 화면 전부 — 콘솔 오류·페이지 예외·4xx/5xx·깨진 이미지·가로 넘침
  2) 하단 탭 / 더보기 메뉴 / 지역(시·도→시·군·구) / 도감 검색·퀴즈 / 사진 갤러리
     / 관측 명소(필터·공식 링크 34) / AI 도우미 / 계산기 / 시각 다이얼 흐름
를 실제로 조작해 확인합니다.

  LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \
  python3 tools/sweep_live_1130.py            # 모바일+데스크톱
  python3 tools/sweep_live_1130.py 390        # 한 폭만
"""
import json
import pathlib
import sys
import time

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'tools' / 'out'
OUT.mkdir(parents=True, exist_ok=True)
UA_M = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
        '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
BASE = 'https://parallax-kr.vercel.app'
EXPECT_VER = '별너울 v3.74'
VIEWS = ['live', 'today', 'skymap', 'catalog', 'spacearchive', 'calendar', 'sites',
         'lab', 'guide', 'science', 'learn', 'records', 'news', 'plan']
RES = []


def ok(name, good, detail=''):
    RES.append({'name': name, 'ok': bool(good), 'detail': detail})
    print(('PASS ' if good else 'FAIL ') + name + ' :: ' + json.dumps(detail, ensure_ascii=False)[:700], flush=True)


def new_page(br, w, h, mobile):
    ctx = br.new_context(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile,
                         locale='ko-KR', timezone_id='Asia/Seoul',
                         user_agent=UA_M if mobile else None, service_workers='block')
    ctx.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');"
                        "localStorage.setItem('bw.deepExt','0');}catch(e){}")
    pg = ctx.new_page()
    errs, fails = [], []

    def on_console(m):
        if m.type == 'error':
            t = m.text
            if 'Failed to load resource' in t or 'net::ERR' in t:
                return
            errs.append('console: ' + t[:220])

    pg.on('console', on_console)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:220]))
    pg.on('response', lambda r: fails.append([r.status, r.url[:130]]) if r.status >= 400 else None)
    return ctx, pg, errs, fails


def kill_intro(pg):
    pg.evaluate("""() => {
      document.querySelectorAll('#bwWelcome, #firstVisit, .first-visit-wrap, .bw-welcome')
        .forEach(e => { e.hidden = true; e.style.display = 'none'; });
    }""")


GEOM = """(view) => {
  const sec = document.querySelector('main > section[data-view="' + view + '"]');
  if (!sec) return {err: 'no section'};
  const W = document.documentElement.clientWidth;
  const over = [];
  for (const el of sec.querySelectorAll('*')) {
    const r = el.getBoundingClientRect(); const st = getComputedStyle(el);
    if (r.width < 2 || r.height < 2 || st.visibility === 'hidden' || st.display === 'none') continue;
    if (r.right > W + 2 && st.position !== 'fixed' && !el.closest('canvas, svg') &&
        !el.classList.contains('hero-glow') && !el.getAttribute('aria-hidden')) {
      let p = el.parentElement, inside = false;
      while (p && p !== document.body) { const ps = getComputedStyle(p);
        if (ps.overflowX === 'auto' || ps.overflowX === 'scroll') { inside = true; break; } p = p.parentElement; }
      if (!inside) over.push([el.tagName, (el.className || '').toString().slice(0, 40), Math.round(r.right)]);
    }
  }
  return {over: over.slice(0, 8), doc: [document.documentElement.scrollWidth, W]};
}"""

IMG = """() => {
  const bad = [];
  for (const im of document.images) {
    if (!im.getAttribute('src')) continue;
    const r = im.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) continue;           // 숨겨진 썸네일 폴백은 제외
    if (im.complete && im.naturalWidth === 0) bad.push([im.currentSrc || im.src, Math.round(r.width)]);
  }
  return bad;
}"""


def run(w, h, mobile):
    tag = f'{w}x{h}'
    with sync_playwright() as p:
        br = p.chromium.launch()
        ctx, pg, errs, fails = new_page(br, w, h, mobile)
        pg.goto(BASE + '/', wait_until='domcontentloaded', timeout=60000)
        pg.wait_for_timeout(3500)
        kill_intro(pg)
        pg.wait_for_timeout(600)

        served = pg.evaluate("() => ({url: location.href, ver: (document.getElementById('appVer')||{}).textContent || '',"
                             " sw: !!(navigator.serviceWorker)})")
        ok(f'[{tag}] 서버 응답·버전', served['ver'] == EXPECT_VER, served)

        allover = []
        for v in VIEWS:
            n0 = len(errs)
            pg.evaluate("(v) => { location.hash = '#' + v; }", v)
            pg.wait_for_timeout(750)
            g = pg.evaluate(GEOM, v)
            bad_img = pg.evaluate(IMG)
            allover += [[v] + x for x in g.get('over', [])]
            ok(f'[{tag}] 화면 {v}', not g.get('err') and g['doc'][0] <= g['doc'][1] + 1
               and not g.get('over') and not bad_img and len(errs) == n0,
               {'doc': g.get('doc'), 'over': g.get('over'), 'img': bad_img, 'errs': errs[n0:]})
        ok(f'[{tag}] 14화면 콘솔·예외 0', not errs, errs[:6])

        # ---------------------------------------------------------------- 하단 탭
        pg.evaluate("() => { location.hash = '#live'; }")
        pg.wait_for_timeout(600)
        tabres = pg.evaluate("""() => {
          const bar = document.getElementById('tabBar');
          if (!bar) return {err: 'no tabBar'};
          const btns = [...bar.querySelectorAll('button, a')].filter(b => b.getBoundingClientRect().height > 4);
          const out = [];
          for (const b of btns) {
            const before = document.body.getAttribute('data-screen');
            b.click();
            out.push([(b.textContent || '').trim().slice(0, 12), before, document.body.getAttribute('data-screen')]);
          }
          return {n: btns.length, out: out};
        }""")
        ok(f'[{tag}] 하단 탭 전환', (not mobile) or (tabres.get('n', 0) >= 3 and not tabres.get('err')),
           tabres if mobile else {'skipped': '데스크톱은 좌측 레일'} )

        # ---------------------------------------------------------------- 더보기
        pg.evaluate("() => { location.hash = '#live'; }")
        pg.wait_for_timeout(500)
        more = pg.evaluate("""() => {
          const b = document.getElementById('btnMore'); if (!b) return {err: 'no btnMore'};
          const m0 = document.getElementById('moreMenu');
          if (m0 && !m0.hidden) m0.hidden = true;   // 앞 단계(하단 탭 '더보기')가 열어 둔 상태를 되돌림
          b.click();
          const m = document.getElementById('moreMenu');
          const vis = m && !m.hidden && m.getBoundingClientRect().height > 10;
          const items = m ? [...m.querySelectorAll('button, a')].map(x => (x.textContent||'').trim().slice(0,16)).filter(Boolean) : [];
          const ver = m ? (m.textContent.match(/별너울 v[0-9.]+/) || [''])[0] : '';
          return {vis: vis, n: items.length, items: items.slice(0, 26), ver: ver, aria: b.getAttribute('aria-expanded')};
        }""")
        ok(f'[{tag}] ☰ 더보기 메뉴', more.get('vis') and more.get('n', 0) >= 10, more)
        pg.keyboard.press('Escape')
        pg.wait_for_timeout(300)

        # ---------------------------------------------------------------- 지역 선택
        pg.evaluate("() => { location.hash = '#today'; }")
        pg.wait_for_timeout(800)
        reg = pg.evaluate("""() => {
          const p = document.getElementById('provinceSelect'), d = document.getElementById('districtSelect');
          if (!p || !d) return {err: 'no select'};
          const pn = p.options.length;
          const idxs = [...p.options].map((o, i) => i).filter(i => i > 0);
          const out = [];
          for (const i of [idxs[0], idxs[Math.floor(idxs.length/2)], idxs[idxs.length-1]]) {
            p.selectedIndex = i; p.dispatchEvent(new Event('change', {bubbles: true}));
            out.push([p.options[i].text, [...d.options].length-1, (document.getElementById('summaryPlace')||{}).textContent || '']);
          }
          return {pn: pn, out: out};
        }""")
        ok(f'[{tag}] 지역 2단계(시·도→시·군·구)', not reg.get('err') and reg.get('pn', 0) >= 16
           and all(x[1] >= 1 for x in reg.get('out', [])), reg)

        # ---------------------------------------------------------------- 도감 검색
        pg.evaluate("() => { location.hash = '#catalog'; }")
        pg.wait_for_timeout(800)
        cat = pg.evaluate("""() => {
          const s = document.getElementById('searchInput');
          if (!s) return {err: 'no search'};
          s.value = 'M42'; s.dispatchEvent(new Event('input', {bubbles: true}));
          return new Promise(res => setTimeout(() => {
            const cards = [...document.querySelectorAll('#catalogGrid > *, .cat-card')].filter(e => e.getBoundingClientRect().height > 4);
            const txt = cards.map(c => (c.textContent||'').trim().slice(0, 40));
            res({n: cards.length, first: txt.slice(0, 3), count: (document.getElementById('catalogCount')||{}).textContent || ''});
          }, 900));
        }""")
        ok(f'[{tag}] 도감 검색 M42', cat.get('n', 0) >= 1 and 'M42' in json.dumps(cat, ensure_ascii=False), cat)

        # 카드 클릭 → 상세 모달 → 사진 갤러리
        card = pg.evaluate("""() => {
          const c = document.querySelector('#catalogGrid .obj-card');
          if (!c) return {err: 'no card'};
          const t = (c.textContent||'').trim().slice(0, 30);
          c.click();
          return new Promise(res => setTimeout(() => {
            const m = document.getElementById('modal');
            const b = document.getElementById('modalBody');
            const imgs = b ? [...b.querySelectorAll('img')].filter(i => i.getBoundingClientRect().height > 20).length : 0;
            const nav = b ? [...b.querySelectorAll('button')].filter(x => /‹|›/.test(x.textContent)).length : 0;
            res({card: t, open: !!m && !m.hidden && m.getBoundingClientRect().height > 40, imgs: imgs, nav: nav,
                 title: b ? (b.innerText||'').trim().replace(/\\s+/g,' ').slice(0, 80) : ''});
          }, 1600));
        }""")
        ok(f'[{tag}] 도감 카드 → 상세(사진 갤러리)', card.get('open') and card.get('imgs', 0) >= 1, card)
        photo = pg.evaluate("""() => {
          const b = document.getElementById('modalBody'); if (!b) return {err: 'no modalBody'};
          const img = b.querySelector('img'); const src0 = img ? img.src : '';
          const nx = [...b.querySelectorAll('button')].find(x => x.textContent.includes('›'));
          if (nx) nx.click();
          return new Promise(r => setTimeout(() => {
            const img2 = b.querySelector('img');
            r({src0: src0.slice(-46), src1: (img2 ? img2.src : '').slice(-46),
               changed: !!img2 && img2.src !== src0});
          }, 900));
        }""")
        ok(f'[{tag}] 사진 갤러리 다음 사진', photo.get('changed'), photo)
        pg.keyboard.press('Escape')
        pg.wait_for_timeout(400)

        # ---------------------------------------------------------------- 관측 명소
        pg.evaluate("() => { location.hash = '#sites'; }")
        pg.wait_for_timeout(900)
        sites = pg.evaluate("""() => {
          const g = document.getElementById('siteGrid');
          const cards = [...g.querySelectorAll(':scope > *')].filter(e => e.getBoundingClientRect().height > 10);
          const links = [...g.querySelectorAll('a.site-link, .site-links a')].filter(a => /^https?:/.test(a.href));
          const ext = links.filter(a => a.target === '_blank' && (a.rel||'').includes('noopener'));
          const all = [...g.querySelectorAll('a')].filter(a => /^https?:/.test(a.getAttribute('href')||''));
          return {cards: cards.length, ext: ext.length, all: all.length,
                  count: (document.getElementById('siteCount')||{}).textContent || '',
                  sample: all.slice(0, 3).map(a => [a.textContent.trim().slice(0,20), a.href.slice(0, 60)])};
        }""")
        ok(f'[{tag}] 명소 34곳 카드·공식 링크', sites.get('cards', 0) == 34 and sites.get('all', 0) >= 34, sites)

        filt = pg.evaluate("""() => {
          const b = document.querySelector('#siteBortles [data-bortle="b2-3"]');
          if (!b) return {err: 'no chip'};
          b.click();
          return new Promise(res => setTimeout(() => {
            const g = document.getElementById('siteGrid');
            const cards = [...g.querySelectorAll(':scope > *')].filter(e => e.getBoundingClientRect().height > 10);
            res({n: cards.length, count: (document.getElementById('siteCount')||{}).textContent || ''});
          }, 700));
        }""")
        ok(f'[{tag}] 명소 Bortle 필터', not filt.get('err') and 0 < filt.get('n', 0) <= 34, filt)
        pg.evaluate("""() => { const b = document.querySelector('#siteBortles [data-bortle="all"]'); if (b) b.click(); }""")

        # ---------------------------------------------------------------- AI 도우미
        ai = pg.evaluate("""() => {
          if (!window.SpaceUI) return {err: 'no SpaceUI'};
          SpaceUI.openAI();
          const d = document.getElementById('aiDrawer');
          return {open: !!d && !d.hidden, badge: (document.getElementById('aiBadge')||{}).textContent || ''};
        }""")
        pg.wait_for_timeout(500)
        t0 = time.time()
        pg.evaluate("""() => {
          const i = document.getElementById('aiInput');
          i.value = '토성 지금 어디 있어?';
          i.dispatchEvent(new Event('input', {bubbles: true}));
          document.getElementById('aiSend').click();
        }""")
        reply = {'txt': ''}
        for _ in range(30):
            pg.wait_for_timeout(1000)
            reply = pg.evaluate("""() => {
              const l = document.getElementById('aiLog');
              const bots = l ? [...l.querySelectorAll('.ai-msg.bot, .ai-bot, .bot')] : [];
              const last = bots.length ? bots[bots.length-1].innerText.trim().replace(/\\s+/g,' ') : '';
              return {txt: last.slice(0, 220), sending: (document.getElementById('aiSend')||{}).disabled};
            }""")
            if reply['txt'] and not reply.get('sending'):
                break
            if time.time() - t0 > 32:
                break
        ok(f'[{tag}] AI 도우미 답변', bool(reply.get('txt')) and ai.get('open'), {'open': ai, 'reply': reply,
                                                                              'sec': round(time.time()-t0, 1)})
        pg.keyboard.press('Escape')
        pg.wait_for_timeout(300)

        # ---------------------------------------------------------------- 계산기(NPF)
        pg.evaluate("() => { location.hash = '#lab'; }")
        pg.wait_for_timeout(800)
        lab = pg.evaluate("""() => {
          const a = document.getElementById('exAperture'), f = document.getElementById('exFocal');
          const npf = document.getElementById('exNpf'), r500 = document.getElementById('exRule500');
          return {npf: npf ? npf.textContent.trim() : '', r500: r500 ? r500.textContent.trim() : '',
                  ap: a ? a.value : '', foc: f ? f.value : ''};
        }""")
        ok(f'[{tag}] 계산기 NPF·500 rule', bool(lab.get('npf')) and bool(lab.get('r500')), lab)

        # ---------------------------------------------------------------- 시각 다이얼
        pg.evaluate("() => { location.hash = '#live'; }")
        pg.wait_for_timeout(900)
        dial = pg.evaluate("""() => {
          const b = document.getElementById('liveTimeBtn');
          if (!b) return {err: 'no liveTimeBtn'};
          b.click();
          return new Promise(res => setTimeout(() => {
            const d = document.getElementById('ltcDial'), ti = document.getElementById('ltcTime');
            res({open: !!d && d.getBoundingClientRect().height > 10, time: ti ? ti.textContent.trim() : '',
                 url: location.hash});
          }, 800));
        }""")
        ok(f'[{tag}] 라이브 시각 다이얼', dial.get('open'), dial)
        pg.keyboard.press('Escape')
        pg.wait_for_timeout(300)

        # ---------------------------------------------------------------- 라이브 하늘 캔버스
        live = pg.evaluate("""() => {
          const c = document.getElementById('liveCanvas');
          if (!c) return {err: 'no canvas'};
          const r = c.getBoundingClientRect();
          return {w: Math.round(r.width), h: Math.round(r.height),
                  chip: (document.getElementById('liveAzVal')||{}).textContent || '',
                  alt: (document.getElementById('liveAltVal')||{}).textContent || ''};
        }""")
        ok(f'[{tag}] 라이브 하늘 캔버스', live.get('w', 0) > 200 and live.get('h', 0) > 200, live)

        # ---------------------------------------------------------------- 센서 (헤드리스: 권한 거부 경로만)
        sens = pg.evaluate("""() => {
          const b = document.getElementById('liveSensorBtn'); if (!b) return {err: 'no sensor btn'};
          b.click();
          return new Promise(r => setTimeout(() => {
            const chip = document.getElementById('liveSensorChip');
            const t = document.body.innerText.split('\uc11c').slice(0, 2).join(' | ').slice(0, 120);
            r({pressed: b.getAttribute('aria-pressed'), chip: chip ? chip.innerText.trim().slice(0, 60) : '', note: t});
          }, 900));
        }""")
        ok(f'[{tag}] 센서 버튼 응답(헤드리스=권한 거부 경로)', not sens.get('err'), sens)

        # ---------------------------------------------------------------- 구름 차트·자료관 갤러리
        pg.evaluate("() => { location.hash = '#today'; }")
        pg.wait_for_timeout(900)
        chart = pg.evaluate("""() => {
          const c = document.getElementById('cloudChart');
          const r = c ? c.getBoundingClientRect() : null;
          return {w: r ? Math.round(r.width) : 0, h: r ? Math.round(r.height) : 0,
                  note: (document.getElementById('cloudNote')||{}).textContent || ''};
        }""")
        ok(f'[{tag}] 구름 차트 렌더', chart.get('w', 0) > 100 and chart.get('h', 0) > 40, chart)

        pg.evaluate("() => { location.hash = '#spacearchive'; }")
        pg.wait_for_timeout(1500)
        gal = pg.evaluate("""() => {
          const s = document.querySelector('main > section[data-view="spacearchive"]');
          const imgs = [...s.querySelectorAll('img')].filter(i => i.getBoundingClientRect().width > 20);
          const loaded = imgs.filter(i => i.complete && i.naturalWidth > 0).length;
          return {imgs: imgs.length, loaded: loaded};
        }""")
        ok(f'[{tag}] 자료관 사진 갤러리', gal.get('imgs', 0) >= 12 and gal.get('loaded', 0) >= 12, gal)

        bad_img = pg.evaluate(IMG)
        ok(f'[{tag}] 깨진 이미지 0', not bad_img, bad_img[:4])
        real_fail = [f for f in fails if not ('text.pollinations.ai' in f[1] and f[0] in (402, 429))]
        ok(f'[{tag}] 4xx/5xx 0 (AI 무료 한도 402 폴백 제외)', not real_fail, real_fail[:8])

        pg.screenshot(path=str(OUT / f'live1130_{tag}.png'), full_page=False)
        br.close()
    ok(f'[{tag}] 가로 넘침 0', not allover, allover[:6])


if __name__ == '__main__':
    which = sys.argv[1:] or ['390', '1280']
    for w in which:
        if w == '390':
            run(390, 844, True)
        elif w == '320':
            run(320, 700, True)
        else:
            run(1280, 800, False)
    bad = [r for r in RES if not r['ok']]
    print('\n==== %d/%d PASS · FAIL %d' % (len(RES) - len(bad), len(RES), len(bad)))
    for r in bad:
        print('  ✗', r['name'], json.dumps(r['detail'], ensure_ascii=False)[:400])
    (OUT / 'sweep_live_1130.json').write_text(json.dumps(RES, ensure_ascii=False, indent=1), encoding='utf-8')
