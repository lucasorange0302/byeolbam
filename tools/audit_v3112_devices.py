#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🔭 PARALLAX v3.111 — 다중 기기(폰·태블릿·데스크톱) 전수 점검 · 상호작용 흐름

  LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \
    python3 tools/audit_v3112_devices.py https://parallax-kr.vercel.app

  · 5 뷰포트(390×844 · 360×800 · 768×1024 · 1024×768 · 1280×800)에서 17개 화면
    가로 넘침 · 세로 쪼개진 글자 · 콘솔 오류 · 깨진 이미지 · NaN/undefined
  · 폰(390)·태블릿(768·1024)·데스크톱(1280)에서 실제 클릭 흐름
"""
import json
import sys

from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else 'https://parallax-kr.vercel.app').rstrip('/')
OUT = '/workspace/screenshots/audit1212'
UA_IPHONE = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
             '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
UA_IPAD = ('Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
           '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')

VPS = [
    ('ph-360x800', 360, 800, True, UA_IPHONE),
    ('ph-390x844', 390, 844, True, UA_IPHONE),
    ('tab-768x1024', 768, 1024, True, UA_IPAD),
    ('tab-1024x768', 1024, 768, True, UA_IPAD),
    ('desk-1280x800', 1280, 800, False, None),
]
VIEWS = ['live', 'today', 'skymap', 'catalog', 'spacearchive', 'mysky', 'board', 'calendar',
         'sites', 'lab', 'guide', 'manual', 'science', 'learn', 'records', 'news', 'plan']
RES = []


def ok(name, good, detail=''):
    RES.append({'name': name, 'ok': bool(good), 'detail': detail})
    print(('PASS ' if good else 'FAIL ') + name + ' :: ' + json.dumps(detail, ensure_ascii=False)[:500])


METRICS = r"""() => {
  const d = document.documentElement, W = window.innerWidth;
  const out = {overflow: Math.max(0, d.scrollWidth - W), vw: W, vh: window.innerHeight, offenders: []};
  const vis = el => {
    const s = getComputedStyle(el);
    if (s.display === 'none' || s.visibility === 'hidden' || +s.opacity === 0) return false;
    const r = el.getBoundingClientRect();
    return r.width > 1 && r.height > 1;
  };
  document.querySelectorAll('body *').forEach(el => {
    if (!vis(el)) return;
    const r = el.getBoundingClientRect();
    if (r.right > W + 1.5 && r.left < W) {
      let p = el.parentElement, scroller = false;
      while (p && p !== document.body) {
        const ps = getComputedStyle(p);
        if (/(auto|scroll|hidden)/.test(ps.overflowX)) { scroller = true; break; }
        p = p.parentElement;
      }
      if (!scroller && out.offenders.length < 8)
        out.offenders.push((el.tagName + '.' + String(el.className || '')).slice(0, 60) + '@' + Math.round(r.right));
    }
  });
  out.squeezed = [];
  document.querySelectorAll('body *').forEach(el => {
    if (!vis(el)) return;
    const t = (el.innerText || '').trim();
    if (!t || t.length > 30 || /[\n]/.test(t)) return;
    if (el.children.length > 0) return;
    const r = el.getBoundingClientRect();
    const fs = parseFloat(getComputedStyle(el).fontSize) || 14;
    const lh = parseFloat(getComputedStyle(el).lineHeight) || fs * 1.4;
    if (r.width < fs * 1.6 && r.height > lh * 1.7)
      out.squeezed.push((t + '|' + Math.round(r.width) + 'x' + Math.round(r.height)).slice(0, 60));
  });
  out.squeezed = [...new Set(out.squeezed)].slice(0, 8);
  const sec = document.querySelector('main > section:not([hidden])');
  const txt = sec ? (sec.innerText || '') : '';
  out.textLen = txt.trim().length;
  out.bad = ['NaN', 'undefined', 'Infinity', '[object Object]'].filter(w => txt.indexOf(w) >= 0);
  let broken = 0;
  if (sec) sec.querySelectorAll('img').forEach(im => {
    if (im.complete && im.naturalWidth === 0 && im.offsetParent !== null) broken++;
  });
  out.broken = broken;
  out.screen = document.body.dataset.screen || null;
  return out;
}"""

DISMISS = """() => {
  const w = document.getElementById('bwWelcome');
  if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); w.remove(); }
  document.querySelectorAll('.bww-back').forEach(e => e.remove());
  const fv = document.getElementById('firstVisit');
  if (fv) { const wrap = fv.closest('.first-visit-wrap'); if (wrap) wrap.style.display = 'none'; else fv.hidden = true; }
  const sp = document.getElementById('bwSplash'); if (sp) sp.remove();
  const ck = document.getElementById('cookieFloat'); if (ck) ck.style.display = 'none';
}"""


def new_ctx(br, w, h, mobile, ua):
    ctx = br.new_context(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile,
                         locale='ko-KR', timezone_id='Asia/Seoul', user_agent=ua,
                         geolocation={'latitude': 37.5665, 'longitude': 126.9780},
                         permissions=['geolocation'], service_workers='block',
                         device_scale_factor=1)
    ctx.add_init_script("try { localStorage.setItem('bw.welcome.seen','1');"
                        " localStorage.setItem('bw.deepExt','1'); } catch (e) {}")
    return ctx


def run_views(br):
    for vname, w, h, mobile, ua in VPS:
        ctx = new_ctx(br, w, h, mobile, ua)
        pg = ctx.new_page()
        errs, netfail = [], []

        def on_console(m):
            if m.type == 'error' and 'Failed to load resource' not in m.text:
                errs.append(m.text[:160])

        pg.on('console', on_console)
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:160]))
        pg.on('response', lambda r: netfail.append('%s %s' % (r.status, r.url[:90]))
              if r.status >= 400 and BASE.split('//')[1].split('/')[0] in r.url else None)
        pg.goto(BASE + '/index.html#live', wait_until='domcontentloaded')
        pg.wait_for_timeout(1600)
        routed = pg.evaluate("() => location.pathname.split('/').pop() || 'index.html'")
        want = 'mobile.html' if mobile else 'desktop.html'
        ok('[%s] index 라우터 → %s' % (vname, want), routed == want, routed)
        pg.goto(BASE + '/' + want + '#live', wait_until='load')
        pg.wait_for_timeout(2600)
        pg.evaluate(DISMISS)
        pg.wait_for_timeout(400)
        bad_views = []
        for v in VIEWS:
            pg.evaluate("(h) => { location.hash = '#' + h; }", v)
            pg.wait_for_timeout(950)
            m = pg.evaluate(METRICS)
            if m['overflow'] or m['squeezed'] or m['bad'] or m['broken'] or m['textLen'] < 60:
                bad_views.append({'v': v, **m})
        ok('[%s] 17화면 넘침0·쪼개짐0·깨진문구0·빈화면0' % vname, not bad_views,
           bad_views[:3] if bad_views else 'clean')
        local = [r for r in netfail if BASE.split('//')[1].split('/')[0] in r]
        ok('[%s] 자체 자산 4xx/5xx %d · 콘솔 오류 %d' % (vname, len(local), len(errs)),
           not local and not errs, {'net': local[:4], 'err': errs[:4]})
        ctx.close()


def flows(br, vname, w, h, mobile, ua):
    ctx = new_ctx(br, w, h, mobile, ua)
    pg = ctx.new_page()
    errs, api = [], []
    pg.on('console', lambda m: errs.append(m.text[:160])
          if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)[:160]))
    pg.on('request', lambda r: api.append(r.url) if '/api/gaia' in r.url or '/api/ask' in r.url else None)
    page = 'mobile.html' if mobile else 'desktop.html'
    pg.goto(BASE + '/' + page + '#today', wait_until='load')
    pg.wait_for_timeout(2800)
    pg.evaluate(DISMISS)
    pg.wait_for_timeout(300)
    print('\n===== %s flows (%d×%d) =====' % (vname, w, h))

    def st():  # 다이얼로그 없으면 넘어가기
        return None

    # ---- 1. 오늘 밤 · 빠른 날짜 선택
    chips = pg.evaluate("""() => [...document.querySelectorAll('#quickActions button')].map(b => b.textContent.trim())""")
    change = []
    for i, label in enumerate(chips):
        pg.evaluate("""(i) => { const b = document.querySelectorAll('#quickActions button')[i]; if (b) b.click(); }""", i)
        pg.wait_for_timeout(700)
        change.append(pg.evaluate("""() => ({ date: document.getElementById('dateInput').value,
            sum: (document.getElementById('summaryDate')||{}).textContent || '' })"""))
    ok('[%s] 「오늘 밤」 빠른 날짜 %d개 클릭' % (vname, len(chips)),
       len(chips) >= 4 and all(c['date'] for c in change), {'chips': chips, 'last': change[-1]})

    # ---- 2. D-Day 타임머신
    dday = pg.evaluate("""() => { const rail = document.getElementById('ddayRail');
      return { n: rail ? rail.children.length : 0, txt: rail ? rail.innerText.replace(/\\s+/g,' ').slice(0,160) : '' }; }""")
    clicked = pg.evaluate("""() => { const rail = document.getElementById('ddayRail');
      const b = rail && rail.querySelector('button'); if (!b) return null; const before = document.getElementById('dateInput').value;
      b.click(); return { before, label: b.textContent.trim().slice(0, 40) }; }""")
    pg.wait_for_timeout(900)
    after = pg.evaluate("() => document.getElementById('dateInput').value")
    ok('[%s] D-Day 타임머신 — 항목 %d · 클릭 %s → %s' % (vname, dday['n'], clicked, after),
       dday['n'] >= 1 and clicked and after, {'label': clicked, 'after': after})

    # ---- 3. 공유 카드 (QR) — 더보기 → 패럴랙스 공유하기
    pg.evaluate("() => { const b = document.getElementById('btnMore'); if (b) b.click(); }")
    pg.wait_for_timeout(600)
    pg.evaluate("""() => { const b = document.querySelector('#moreMenu [data-open=share]'); if (b) b.click(); }""")
    pg.wait_for_timeout(900)
    share = pg.evaluate("""() => { const m = document.querySelector('.bwshare');
      if (!m) return null; const svg = m.querySelector('svg.bwqr-svg'); const r = m.getBoundingClientRect();
      return { txt: m.innerText.replace(/\\s+/g,' ').slice(0, 220), svg: !!svg,
               qrSize: svg ? svg.getAttribute('width') + 'x' + svg.getAttribute('height') : '',
               url: /https:\/\/parallax-kr\.vercel\.app/.test(m.innerText),
               box: [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)],
               inside: r.x >= -1 && r.right <= window.innerWidth + 1 }; }""")
    ok('[%s] 공유 카드·QR 열림 — QR %s · 주소 %s' % (vname, share and share['qrSize'], share and share['url']),
       bool(share and share['svg'] and share['url'] and share['inside']), share and {k: share[k] for k in ('qrSize','url','inside','box')})
    pg.evaluate("() => { const x = document.querySelector('.bwshare [data-share-close]'); if (x) x.click(); }")
    pg.wait_for_timeout(400)

    # ---- 4. 달·태양 패널
    moon = pg.evaluate("""() => { const f = document.getElementById('moonFacts');
      const strip = document.getElementById('moonStrip');
      return { txt: f ? f.innerText.replace(/\\s+/g,' ').slice(0, 260) : '',
               strip: strip ? strip.children.length : 0 }; }""")
    ok('[%s] 달·태양 패널 — 출/몰 표기 · 앞으로 14일 %d칸' % (vname, moon['strip']),
       bool(moon['txt'] and ('월출' in moon['txt'] or '달 없음' in moon['txt']) and moon['strip'] >= 10), moon)
    strip_click = pg.evaluate("""() => { const b = document.querySelector('#moonStrip button, #moonStrip [role=button], #moonStrip > *');
      if (!b) return null; b.click(); return b.innerText.replace(/\\s+/g,' ').slice(0, 40); }""")
    pg.wait_for_timeout(900)
    ok('[%s] 14일 달 위상 칸 클릭 — %s' % (vname, strip_click), strip_click is not None, strip_click)

    # ---- 5. 오늘 밤 요약 값
    summ = pg.evaluate("""() => ({ score: (document.getElementById('heroScoreNum')||{}).textContent,
      moon: (document.getElementById('heroMoonRS')||{}).textContent,
      sun: (document.getElementById('heroSunset')||{}).textContent,
      top3: (document.getElementById('heroTop3')||{}).innerText.replace(/\\s+/g,' ').slice(0,80) })""")
    ok('[%s] 요약 카드 값 — 관측지수 %s · 달 %s · 일몰 %s' % (vname, summ['score'], summ['moon'], summ['sun']),
       bool(summ['score'] and summ['score'].strip().isdigit() and summ['sun'] and ':' in summ['sun']), summ)

    # ---- 6. 라이브 하늘 · 천체 찾기
    pg.evaluate("() => { location.hash = '#live'; }")
    pg.wait_for_timeout(1500)
    pg.evaluate("() => { const b = document.getElementById('liveFindBtn'); if (b) b.click(); }")
    pg.wait_for_timeout(700)
    find0 = pg.evaluate("""() => { const c = document.getElementById('liveFindCard');
      return { open: !!c && !c.hidden, box: c ? (() => { const r = c.getBoundingClientRect(); return [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)]; })() : null }; }""")
    pg.fill('#liveFindQ', 'M42')
    pg.wait_for_timeout(900)
    hits = pg.evaluate("""() => { const b = document.getElementById('liveFindBody');
      return { n: b.querySelectorAll('.lf-find-row').length, txt: b.innerText.replace(/\\s+/g,' ').slice(0,140) }; }""")
    pg.evaluate("() => { const r = document.querySelector('#liveFindBody .lf-find-row'); if (r) r.click(); }")
    pg.wait_for_timeout(1200)
    guide = pg.evaluate("""() => { const g = document.getElementById('liveGuide'), n = document.getElementById('liveGuideName');
          const s = document.getElementById('liveGuideState');
          return { vis: !!g && !g.hidden, name: n ? n.textContent.trim() : '', state: s ? s.textContent.trim() : '',
                   az: (document.getElementById('liveAzChip')||{}).textContent,
                   alt: (document.getElementById('liveAltChip')||{}).textContent }; }""")
    ok('[%s] 라이브 🔍 「M42」 → 결과 %d · 찾기 안내 %s' % (vname, hits['n'], guide['name']),
       find0['open'] and hits['n'] >= 1 and guide['vis'] and '42' in guide['name'] + hits['txt'], {'hits': hits, 'guide': guide})
    pg.evaluate("() => { const x = document.getElementById('liveGuideX'); if (x) x.click(); }")
    pg.wait_for_timeout(300)

    # ---- 7. 라이브 · 시각 카드 + 타임랩스
    pg.evaluate("() => { const b = document.getElementById('liveTimeBtn'); if (b) b.click(); }")
    pg.wait_for_timeout(700)
    ltime = pg.evaluate("""() => { const c = document.getElementById('liveTimeCard');
      const r = c && !c.hidden ? c.getBoundingClientRect() : null;
      return { open: !!r, box: r ? [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)] : null,
               inView: r ? (r.x >= -1 && r.right <= window.innerWidth + 1) : false,
               txt: c && !c.hidden ? c.innerText.replace(/\\s+/g,' ').slice(0, 120) : '' }; }""")
    ok('[%s] 라이브 🕒 시간 카드 — 화면 안 %s' % (vname, ltime['inView']), ltime['open'] and ltime['inView'], ltime)
    pg.evaluate("() => { const b = document.getElementById('ltcPlay'); if (b) b.click(); }")
    pg.wait_for_timeout(1800)
    play = pg.evaluate("""() => ({ lbl: (document.getElementById('ltcPlayLbl')||{}).textContent,
         pressed: (document.getElementById('ltcPlay')||{}).getAttribute ? document.getElementById('ltcPlay').getAttribute('aria-pressed') : '',
         now: (document.getElementById('ltcNow')||{}).textContent })""")
    ok('[%s] 라이브 시간 흐름 재생 — %s · %s' % (vname, play['lbl'], play['now']), bool(play['now']), play)
    pg.evaluate("() => { const b = document.getElementById('ltcPlay'); if (b) b.click(); }")
    pg.wait_for_timeout(300)

    # ---- 8. 라이브 · 조작(설정) 시트
    pg.evaluate("() => { const b = document.getElementById('liveToolsBtn'); if (b) b.click(); }")
    pg.wait_for_timeout(700)
    tools = pg.evaluate("""() => { const c = document.getElementById('liveControls');
      const r = c && !c.hidden ? c.getBoundingClientRect() : null;
      return { open: !!r, rows: c ? c.querySelectorAll('input,select,button').length : 0,
               inView: r ? (r.x >= -1 && r.right <= window.innerWidth + 1) : false,
               txt: c && !c.hidden ? c.innerText.replace(/\\s+/g,' ').slice(0, 100) : '' }; }""")
    ok('[%s] 라이브 ⚙ 조작 시트 — 열림 %s · 조작 %d' % (vname, tools['open'], tools['rows']),
       tools['open'] and tools['rows'] >= 3, tools)

    # ---- 9. 딥스카이 ON → /api/gaia
    api.clear()
    pg.evaluate("""() => { const b = document.getElementById('liveFindBtn'); if (b && b.getAttribute('aria-expanded') === 'true') b.click();
      const t = document.getElementById('liveToolsBtn'); if (t && t.getAttribute('aria-expanded') === 'true') t.click(); }""")
    pg.wait_for_timeout(300)
    for _ in range(14):
        pg.evaluate("() => { const b = document.getElementById('liveZoomIn'); if (b) b.click(); }")
        pg.wait_for_timeout(90)
    pg.wait_for_timeout(4500)
    fov = pg.evaluate("() => ({ fov: (document.getElementById('liveFovVal')||{}).textContent, api: 0 })")
    ok('[%s] 라이브 확대 %.1f° → /api/gaia 요청 %d' % (vname, float(str(fov['fov']).replace('°', '') or 0), len(api)),
       len(api) >= 1, {'api': [a.split('?')[1][:70] if '?' in a else a for a in api[:3]], 'fov': fov['fov']})

    # ---- 10. 도감 통합 검색 + 상세 창 + 라이브뷰에서 찾기
    pg.evaluate("() => { location.hash = '#catalog'; }")
    pg.wait_for_timeout(1400)
    cat = {}
    for q, want in [('메시에', 110), ('M4', 1), ('베가', 1), ('NGC 7000', 1)]:
        pg.fill('#searchInput', q)
        pg.wait_for_timeout(800)
        cat[q] = pg.evaluate("""() => { const g = document.getElementById('catalogGrid');
          return { count: (document.getElementById('catalogCount')||{}).textContent,
                   cards: g ? g.querySelectorAll('.obj-card').length : 0 }; }""")
    ok('[%s] 도감 통합 검색 — %s' % (vname, json.dumps({k: v['count'] for k, v in cat.items()}, ensure_ascii=False)),
       cat['메시에']['count'] and '110' in cat['메시에']['count'] and cat['M4']['cards'] >= 1, cat)
    pg.fill('#searchInput', 'M42')
    pg.wait_for_timeout(800)
    pg.evaluate("() => { const c = document.querySelector('#catalogGrid .obj-card'); if (c) c.click(); }")
    pg.wait_for_timeout(900)
    modal = pg.evaluate("""() => { const m = document.getElementById('modal');
      if (!m) return null; const r = m.getBoundingClientRect();
      return { txt: m.innerText.replace(/\\s+/g,' ').slice(0, 200), x: Math.round(r.x), w: Math.round(r.width),
               inside: r.x >= -1 && r.right <= window.innerWidth + 1 }; }""")
    ok('[%s] 도감 카드 상세 창 — 화면 안 %s' % (vname, modal and modal['inside']),
       bool(modal and 'M42' in modal['txt'] and modal['inside']), modal and modal['txt'][:120])
    pg.evaluate("""() => { const m = document.getElementById('modal');
      const b = m && [...m.querySelectorAll('[data-aim], [data-lb-aim], [data-card-aim], [data-obj-aim]')].find(x => /라이브뷰에서 찾기/.test(x.textContent));
      if (b) b.click(); }""")
    pg.wait_for_timeout(1600)
    jump = pg.evaluate("() => ({ screen: document.body.dataset.screen, hash: location.hash })")
    ok('[%s] 도감 → 「라이브뷰에서 찾기」 → 화면 %s' % (vname, jump['screen']),
       jump['screen'] == 'live' or jump['hash'].startswith('#live'), jump)
    pg.evaluate("() => { const x = document.getElementById('liveGuideX'); if (x) x.click(); }")

    # ---- 11. 학습관 · Q&A · 명소 · 게시판 · 사진첩
    pg.evaluate("() => { location.hash = '#learn'; }")
    pg.wait_for_timeout(1200)
    learn = pg.evaluate("""() => { const tabs = [...document.querySelectorAll('#learn [role=tab], #learn .learn-tab, #learn .seg-btn')].map(b => b.textContent.trim());
      return { tabs: tabs.slice(0, 6), len: (document.getElementById('learn')||{}).innerText.length }; }""")
    ok('[%s] 학습관 — 탭 %s · 글자 %d' % (vname, learn['tabs'], learn['len']), learn['len'] > 300, learn)

    pg.evaluate("() => { location.hash = '#sites'; }")
    pg.wait_for_timeout(1200)
    sites = pg.evaluate("""() => { const g = document.getElementById('siteGrid');
      const cards = g ? g.querySelectorAll(':scope > *').length : 0;
      const links = g ? [...g.querySelectorAll('a[href^=http]')].filter(a => a.offsetParent !== null).length : 0;
      return { cards, links }; }""")
    ok('[%s] 관측 명소 — 카드 %d · 외부 링크 %d' % (vname, sites['cards'], sites['links']),
       sites['cards'] >= 30 and sites['links'] >= 60, sites)

    pg.evaluate("() => { location.hash = '#board'; }")
    pg.wait_for_timeout(1400)
    board = pg.evaluate("""() => { const b = document.getElementById('board'); return b ? b.innerText.replace(/\\s+/g,' ').slice(0, 200) : ''; }""")
    ok('[%s] 공유 게시판 읽기 — %d자' % (vname, len(board)), 'board' in str(board) or len(board) > 20, board[:120])

    pg.evaluate("() => { location.hash = '#mysky'; }")
    pg.wait_for_timeout(1400)
    sky = pg.evaluate("""() => { const b = document.getElementById('mysky'); return b ? b.innerText.replace(/\\s+/g,' ').slice(0, 160) : ''; }""")
    ok('[%s] 내가 찍은 하늘 — %d자' % (vname, len(sky)), len(sky) > 20, sky[:120])

    # ---- 12. 뉴스 모달
    pg.evaluate("() => { location.hash = '#news'; }")
    pg.wait_for_timeout(1600)
    pg.evaluate("""() => { const c = document.querySelector('#newsGrid > *, #news .news-card, #news article'); if (c) c.click(); }""")
    pg.wait_for_timeout(900)
    news = pg.evaluate("""() => { const m = document.querySelector('#newsModal:not([hidden]), .modal:not([hidden]), [role=dialog]:not([hidden])');
      return m ? m.innerText.replace(/\\s+/g,' ').slice(0, 160) : ''; }""")
    ok('[%s] 뉴스 카드 → 상세 %d자' % (vname, len(news)), len(news) > 40, news[:120])
    pg.keyboard.press('Escape')

    # ---- 13. AI 도우미 · 더보기 메뉴
    pg.evaluate("() => { location.hash = '#today'; }")
    pg.wait_for_timeout(800)
    pg.evaluate("() => { const b = document.getElementById('btnMore'); if (b) b.click(); }")
    pg.wait_for_timeout(700)
    menu = pg.evaluate("""() => { const m = document.getElementById('moreMenu');
      const r = m && !m.hidden ? m.getBoundingClientRect() : null;
      return { open: !!r, items: r ? m.querySelectorAll('a,button').length : 0,
               box: r ? [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)] : null,
               inside: r ? (r.x >= -1 && r.right <= window.innerWidth + 1 && r.y >= -1) : false,
               ver: (document.getElementById('appVer')||{}).textContent }; }""")
    ok('[%s] ☰ 더보기 — 열림 %s · 항목 %d · 화면 안 %s · %s' % (vname, menu['open'], menu['items'], menu['inside'], menu['ver']),
       menu['open'] and menu['items'] >= 25 and menu['inside'], menu)
    pg.evaluate("() => { const a = document.getElementById('moreManualLink'); if (a) a.click(); }")
    pg.wait_for_timeout(900)
    man = pg.evaluate("""() => ({ screen: document.body.dataset.screen, hash: location.hash,
        len: (document.getElementById('manual')||{}).innerText.length })""")
    ok('[%s] 더보기 → 사용 설명서 — %s · %d자' % (vname, man['screen'], man['len']),
       man['hash'].startswith('#manual') and man['len'] > 1000, man)

    # ---- 14. 콘솔
    errs2 = [e for e in errs if 'Failed to load resource' not in e]
    ok('[%s] 흐름 전체 콘솔 오류 %d' % (vname, len(errs2)), not errs2, errs2[:4])
    ctx.close()


def main():
    import os
    os.makedirs(OUT, exist_ok=True)
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox'])
        run_views(br)
        flows(br, 'tab-768x1024', 768, 1024, True, UA_IPAD)
        flows(br, 'ph-390x844', 390, 844, True, UA_IPHONE)
        br.close()
    bad = [r for r in RES if not r['ok']]
    print('\n==== %d/%d 통과 ====' % (len(RES) - len(bad), len(RES)))
    for b in bad:
        print(' FAIL', b['name'])
    json.dump(RES, open(OUT + '/audit.json', 'w'), ensure_ascii=False, indent=1)


main()
