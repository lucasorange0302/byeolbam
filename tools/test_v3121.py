#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🚀 PARALLAX v3.121 — 별자리 그림 · HYG 11만 6천 도감 · 학습관 · 실험실 · 탭 스와이프

  A  파일/판 — v3.121 · sw 2026-12-10.1 · 네 판에 conart.js·stars-deep.js·data-conalias.js
  B  데이터 — HYG 116,006 색인(중복 제외 112,608) · 별명(HIP/베가/주베네스하말리) · 별자리 그림 85 · 별칭 88
  C  라이브 — ✨ 별자리 그림 ON/OFF · artDrawn · 천정 통과(방위 뒤집힘) · HUD 「천정」
  D  도감 — 「천칭」→ 별자리 카드 맨 위 · 「백조」→ 고니자리 · 술라파트/거문고자리 베타/주베네스하말리/HIP 91262/HIP 95497 카드 하나 · 전체 도감 135,7xx
  E  상세 — 절대등급 · 다른 이름 · 설명 줄간격 · 컬러 DSS2 사진
  F  학습관 — Q&A 100 · 천문학자별 14명 · 실험실 멈춤 문구 · 케플러 안 잘림 · 적색편이 재생
  G  화면 — 도감 탭 2×2 · 탭바 스와이프 · 넘침 0 · 콘솔 오류 0
  H  실서버(주소를 주면) — 두 주소 v3.121 · sw 2026-12-10.1 · HTTP 200

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3121.py
  실서버: python3 tools/test_v3121.py https://parallax-kr.vercel.app
"""
import json
import pathlib
import re
import sys
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

ok = T.ok
ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = (sys.argv[1] if len(sys.argv) > 1 else '').rstrip('/')
SHOT = pathlib.Path('/workspace/screenshots/v3121')
SHOT.mkdir(parents=True, exist_ok=True)

_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
_html = (ROOT / 'index.html').read_text(encoding='utf-8')
_space = (ROOT / 'space-ui.js').read_text(encoding='utf-8')
_gallery = (ROOT / 'gallery.js').read_text(encoding='utf-8')


def files_and_version():
    # v3.122 — 판 번호를 박아 두면 배포마다 깨지므로 '이번 판 이상' 형식 검사로 바꿨습니다.
    m_patch = re.search(r"const APP_PATCH = '(\d+)'", _app)
    ok('A1 app.js 수정판 v3.122 이상 (APP_PATCH ≥ 32)', bool(m_patch) and int(m_patch.group(1)) >= 32,
       m_patch.group(1) if m_patch else '')
    m_sw = re.search(r"var VERSION = '(\d{4}-\d{2}-\d{2}\.\d+)'", _sw)
    ok('A2 sw VERSION 2026-12-10.1 이상', bool(m_sw) and m_sw.group(1) >= '2026-12-10.1',
       m_sw.group(1) if m_sw else '')
    ok('A3 sw 코어에 conart·stars-deep·data-conalias', './conart.js' in _sw and './stars-deep.js' in _sw and './data-conalias.js' in _sw)
    ok('A4 index.html 스크립트 태그 3종', 'src="conart.js"' in _html and 'src="stars-deep.js"' in _html and 'src="data-conalias.js"' in _html)
    ok('A5 정적 판 표기 v3.122', 'PARALLAX v3.122' in _html)
    ok('A6 data-catalog 은 그대로(원본 보존)', (ROOT / 'data-catalog.js').stat().st_size > 800000)


def data_files():
    meta = json.loads((ROOT / 'assets/data/stars/meta.json').read_text(encoding='utf-8'))
    ok('B1 HYG 116,006 색인', meta['total'] == 116006, meta)
    ok('B2 중복 제외 112,608 · built 9 · 확장 3,389',
       meta['indexed'] == 112608 and meta['duplicatesBuilt'] == 9 and meta['duplicatesExtended'] == 3389, meta['indexed'])
    alias = json.loads((ROOT / 'assets/data/stars/alias.json').read_text(encoding='utf-8'))['items']
    a = alias.get('b:Vega', {}).get('n', [])
    ok('B3 베가 별명(HIP 91262·거문고자리 알파·베가)', 'HIP 91262' in a and '거문고자리 알파' in a and '베가' in a, a)
    s = alias.get('e:별 Sheliak', {}).get('n', [])
    ok('B4 셸리아크 별명(거문고자리 베타)', '거문고자리 베타' in s and 'HIP 92420' in s, s)
    z = alias.get('e:별 Zubeneschamali', {}).get('n', [])
    ok('B5 주베네스하말리 별명', any('주베네스하말리' in x for x in z), z)
    names = json.loads((ROOT / 'assets/data/stars/names.json').read_text(encoding='utf-8'))['rows']
    ok('B6 RR Lyr/RR 리라 이름', any(r[1] == 'RR Lyr' and r[3] == 'RR 리라' for r in names))
    art = json.loads((ROOT / 'assets/data/conart/index.json').read_text(encoding='utf-8'))
    ok('B7 별자리 그림 85종', art['count'] == 85 and len(art['items']) == 85, art['count'])
    ok('B8 오리온 그림 기준점 3', len(art['items'].get('Ori', {}).get('a', [])) == 3)
    ok('B9 별자리 별칭 88', (ROOT / 'data-conalias.js').read_text(encoding='utf-8').count('"ko":') == 88)


def live_art(br, base):
    ctx, pg, errs = T.open_page(br, str(base), 'mobile.html', '#live')
    pg.evaluate("try{localStorage.setItem('bw.live.conArt','1')}catch(e){}")
    pg.reload(wait_until='networkidle')
    pg.wait_for_timeout(2500)
    ok('C1 별자리 그림 스위치 ON(저장)', pg.evaluate("ConArt.on") is True and pg.evaluate("document.querySelector('#liveArtChip').getAttribute('aria-pressed')") == 'true')
    drew = 0
    for _ in range(14):
        drew = pg.evaluate("(OneulBam.live.artDrawn||0)")
        if drew > 0:
            break
        pg.wait_for_timeout(500)
    ok('C2 그림이 실제로 그려짐', drew > 0, drew)
    ok('C3 그림 85종 로드', pg.evaluate("ConArt.ready() && Object.keys(ConArt.item('Ori')||{}).length>0"))
    # OFF
    pg.click('#liveArtChip')
    pg.wait_for_timeout(600)
    drew2 = pg.evaluate("(OneulBam.live.artDrawn||0)")
    ok('C4 OFF 면 그림 0장', pg.evaluate("ConArt.on") is False and drew2 == 0, drew2)
    pg.click('#liveArtChip')
    pg.wait_for_timeout(800)
    # 천정 통과 — 수동 드래그 (고도 85°에서 아래로 밀면 90°를 지나 반대편으로)
    pg.evaluate("(()=>{const L=OneulBam.live;L.sensor=false;L.az=180;L.alt=85;L.roll=0;L.mq=null;L.targetAz=180;L.targetAlt=85;OneulBam.kickLive&&OneulBam.kickLive();})()")
    pg.wait_for_timeout(300)
    pg.evaluate("""(()=>{const st=document.getElementById('liveStage');const cx=195,cy=380;
      function pe(t,x,y){st.dispatchEvent(new PointerEvent(t,{pointerId:9,pointerType:'touch',clientX:x,clientY:y,bubbles:true,cancelable:true,button:0,isPrimary:true}));}
      pe('pointerdown',cx,cy); for(let i=1;i<=24;i++){pe('pointermove',cx,cy+240*i/24);} pe('pointerup',cx,cy+240);})()""")
    pg.wait_for_timeout(400)
    alt = pg.evaluate("OneulBam.live.alt")
    az = pg.evaluate("OneulBam.live.az")
    ok('C5 천정(90°)을 지나 반대편으로 이어짐', alt < 89 and abs(az - 0) < 2 or abs(az - 360) < 2, {'alt': round(alt, 1), 'az': round(az, 1)})
    ok('C6 천정에서 방위가 180° 뒤집혀도 오류 없음', not errs, errs[:2])
    # 화면 HUD 천정 표기
    pg.evaluate("(()=>{const L=OneulBam.live;L.alt=89.6;L.targetAlt=89.6;L.mq=null;OneulBam.redrawLive();})()")
    pg.wait_for_timeout(400)
    chip = pg.evaluate("document.querySelector('#liveAzChip').textContent")
    ok('C7 HUD 천정 표기', '천정' in chip, chip)
    pg.screenshot(path=str(SHOT / 'ph390-live-art-on.png'))
    ctx.close()


def catalog_search(br, base):
    ctx, pg, errs = T.open_page(br, str(base), 'mobile.html', '#catalog')
    tabs = pg.evaluate("[...document.querySelectorAll('.cat-tab')].map(x=>Math.round(x.getBoundingClientRect().top))")
    ok('D1 모바일 도감 서브탭 2×2', len(tabs) == 4 and len(set(tabs)) == 2, tabs)

    def search(q, wait=1200):
        pg.fill('#searchInput', q)
        pg.wait_for_timeout(wait)

    search('천칭', 1500)
    first = pg.evaluate("document.querySelector('#catalogGrid .obj-name') && document.querySelector('#catalogGrid .obj-name').textContent")
    cnt = pg.evaluate("document.querySelector('#catalogCount').textContent")
    ok('D2 「천칭」→ 천칭자리 카드가 맨 위', first and first.startswith('천칭자리') and '별자리 1' in cnt, {'first': first, 'cnt': cnt[:80]})
    ok('D3 별자리 카드를 누르면 상세', pg.evaluate("!!document.querySelector('#catalogGrid [data-con-hit]')"))
    search('백조')
    first = pg.evaluate("document.querySelector('#catalogGrid .obj-name') && document.querySelector('#catalogGrid .obj-name').textContent")
    ok('D4 「백조」→ 고니자리', first and first.startswith('고니자리'), first)
    cases = [('술라파트', '술라파트'), ('거문고자리 베타', '셸리아크'), ('주베네스하말리', '주베네스'), ('HIP 91262', '베가'), ('HIP 95497', 'RR 리라'), ('별 Vega', '베가')]
    for q, want in cases:
        search(q)
        names = pg.evaluate("[...document.querySelectorAll('#catalogGrid .obj-name')].map(x=>x.textContent)")
        cnt = pg.evaluate("document.querySelector('#catalogCount').textContent")
        good = len(names) == 1 and want in names[0]
        ok('D5 「%s」→ 카드 하나 (%s)' % (q, want), good, {'names': names[:3], 'cnt': cnt[:70]})
    search('베가')
    names = pg.evaluate("[...document.querySelectorAll('#catalogGrid .obj-name')].map(x=>x.textContent).slice(0,10)")
    ok('D6 「베가」 중복 카드 없음', len(names) == len(set(names)) and names[0] == '베가', names)
    search('거문고자리', 1500)
    names = pg.evaluate("[...document.querySelectorAll('#catalogGrid .obj-name')].map(x=>x.textContent).slice(0,8)")
    cnt = pg.evaluate("document.querySelector('#catalogCount').textContent")
    ok('D7 「거문고자리」→ 별자리+별 30개', names[0].startswith('거문고자리') and 'HYG 별' in cnt and '30' in cnt, {'names': names[:4], 'cnt': cnt[:90]})
    # v3.122 — 위·아래 두 목록이 하나로 합쳐져, 검색창도 #searchInput 하나입니다.
    pg.fill('#searchInput', 'HIP 91262')
    pg.wait_for_timeout(1400)
    one = pg.evaluate("[...document.querySelectorAll('#catalogGrid .obj-name')].map(x=>x.textContent).slice(0,4)")
    ok('D8 통합 도감 「HIP 91262」→ 베가 하나', one == ['베가'], one)
    pg.fill('#searchInput', '')
    pg.wait_for_timeout(2600)
    total = pg.evaluate("document.querySelector('#c2total').textContent")
    ok('D9 통합 도감 총수 135,7xx (HYG 별 포함)', bool(re.search(r'135,7\d\d', total)), total)
    ok('D10 총수 안내에 116,006', '116,006' in pg.evaluate("document.querySelector('#c2total').title || ''"))
    ok('D11 위·아래 두 목록이 하나 (검색창 하나 · 목록 하나)',
       pg.evaluate("document.querySelectorAll('#searchInput').length === 1 && !document.querySelector('#c2q') && document.querySelectorAll('#catalogGrid').length === 1"))
    ctx.close()


def detail(br, base):
    ctx, pg, errs = T.open_page(br, str(base), 'mobile.html', '#catalog')
    pg.fill('#searchInput', 'HIP 95497')
    pg.wait_for_timeout(1500)
    pg.evaluate("document.querySelector('#catalogGrid .obj-card').click()")
    pg.wait_for_timeout(1000)
    facts = pg.evaluate("[...document.querySelectorAll('#smFacts > div')].map(x=>x.innerText.replace(/\\n/g,' '))")
    ok('E1 절대 등급 +0.61', any('절대 등급' in f and '0.61' in f for f in facts), facts)
    alias = pg.evaluate("document.querySelector('#smAlias') && document.querySelector('#smAlias').textContent")
    ok('E2 「다른 이름」에 HIP/HD', alias and 'HIP 95497' in alias, alias)
    lh = pg.evaluate("getComputedStyle(document.querySelector('#smDesc')).lineHeight")
    fs = pg.evaluate("getComputedStyle(document.querySelector('#smDesc')).fontSize")
    ok('E3 설명 줄간격 1.6 이상', float(lh.replace('px', '')) >= float(fs.replace('px', '')) * 1.6, {'lh': lh, 'fs': fs})
    pg.evaluate("document.querySelector('#spaceModal .sm-close').click()")
    pg.wait_for_timeout(300)
    pg.fill('#searchInput', 'NGC 891')
    pg.wait_for_timeout(1200)
    pg.evaluate("document.querySelector('#catalogGrid .obj-card').click()")
    pg.wait_for_timeout(2200)
    src = pg.evaluate("document.querySelector('#smPhoto img') && document.querySelector('#smPhoto img').src")
    ok('E4 사진이 컬러 DSS2 (hips2fits)', bool(src and 'hips2fits' in src and 'DSS2%2Fcolor' in src), (src or '')[:110])
    ctx.close()


def learn_checks(br, base):
    ctx, pg, errs = T.open_page(br, str(base), 'mobile.html', '#learn')
    cnt = pg.evaluate("LearnQnA.count")
    ok('F1 천문 Q&A 100문항', cnt == 100, cnt)
    ids = pg.evaluate("LearnQnA.questions.map(q=>q.id)")
    ok('F2 Q&A id 중복 없음', len(ids) == len(set(ids)) == 100, len(set(ids)))
    pg.evaluate("document.querySelector('[data-learn-tab=\"qna\"]')?.click()")
    pg.wait_for_timeout(700)
    ok('F3 Q&A 카드 100장', pg.evaluate("document.querySelectorAll('#learnQnaBody .qna-card').length") == 100)
    pg.evaluate("document.querySelector('[data-learn-tab=\"history\"]')?.click()")
    pg.wait_for_timeout(500)
    pg.evaluate("document.querySelector('[data-hview=\"who\"]')?.click()")
    pg.wait_for_timeout(400)
    who = pg.evaluate("[...document.querySelectorAll('#historyTimeline .who-item h4')].map(x=>x.textContent)")
    ok('F4 천문학자별 14명', len(who) == 14 and who[0] == '에라토스테네스', who[:3])
    pg.evaluate("document.querySelector('[data-learn-tab=\"lab\"]')?.click()")
    pg.wait_for_timeout(900)
    pg.evaluate("document.querySelector('[data-lsim=\"mass\"] [data-act=\"play\"]').click()")
    pg.wait_for_timeout(250)
    lbl = pg.evaluate("document.querySelector('[data-lsim=\"mass\"] [data-act=\"play\"]').textContent")
    ok('F5 멈춤 버튼이 「수명 흐름 멈춤」', '수명 흐름 멈춤' in lbl, lbl)
    fit = json.loads(pg.evaluate("JSON.stringify((()=>{const cv=document.querySelector('[data-lsim=\"kepler\"] canvas');const W=cv.parentNode.clientWidth,H=parseInt(cv.style.height);return {a:LabSims.keplerFit(0.8,W,H),b:LabSims.keplerFit(0,W,H),W:W,H:H};})())"))
    a = fit['a']
    ok('F6 케플러 e=0.8 궤도가 캔버스 안', a['minX'] >= 0 and a['maxX'] <= fit['W'] and a['minY'] >= 0 and a['maxY'] <= fit['H'], a)
    pg.evaluate("document.querySelector('[data-lsim=\"redshift\"] [data-act=\"play\"]').click()")
    pg.wait_for_timeout(200)
    z1 = pg.evaluate("document.querySelector('[data-lsim=\"redshift\"] .sim-readout').textContent")
    pg.wait_for_timeout(1400)
    z2 = pg.evaluate("document.querySelector('[data-lsim=\"redshift\"] .sim-readout').textContent")
    ok('F7 적색편이 재생이 실제로 움직임', z1 != z2, [z1[:40], z2[:40]])
    ok('F8 학습관 소개 1~2줄', len(re.sub('<[^>]+>', '', _html.split('id="learn"')[1].split('section-sub">')[1].split('</p>')[0])) < 130)
    ctx.close()


def swipe_checks(br, base):
    ctx, pg, errs = T.open_page(br, str(base), 'mobile.html', '#live')
    def swipe(dx):
        pg.evaluate("""(dx)=>{const bar=document.getElementById('tabBar');const r=bar.getBoundingClientRect();
          const x0=r.left+r.width*(dx<0?0.8:0.2), y=r.top+r.height/2;
          function T(x){return new Touch({identifier:1,target:bar,clientX:x,clientY:y});}
          bar.dispatchEvent(new TouchEvent('touchstart',{touches:[T(x0)],changedTouches:[T(x0)],bubbles:true,cancelable:true}));
          bar.dispatchEvent(new TouchEvent('touchmove',{touches:[T(x0+dx)],changedTouches:[T(x0+dx)],bubbles:true,cancelable:true}));
          bar.dispatchEvent(new TouchEvent('touchend',{touches:[],changedTouches:[T(x0+dx)],bubbles:true,cancelable:true}));}""", dx)
        pg.wait_for_timeout(600)
    swipe(-90)
    v1 = pg.evaluate("location.hash")
    swipe(90)
    v2 = pg.evaluate("location.hash")
    ok('G1 탭바 왼쪽 스와이프 라이브→도감', v1 == '#catalog', v1)
    ok('G2 오른쪽 스와이프로 돌아오기', v2 == '#live', v2)
    # 전천 지도 시간 도크 — 「지금」 칩과 다이얼이 겹치지 않는지 (360·390·320)
    dock_res = []
    for w in (390, 360, 320):
        pg.set_viewport_size({'width': w, 'height': 844})
        pg.evaluate("location.hash='#skymap'")
        pg.wait_for_timeout(500)
        dock_res.append(pg.evaluate("""(()=>{
          const dock=document.querySelector('#skymap .tm-dock'); if(!dock) return true;
          const now=[...dock.querySelectorAll('.tm-chip')].find(c=>c.textContent.trim()==='지금');
          const dial=dock.querySelector('.tm-dial'); if(!now||!dial) return true;
          const a=now.getBoundingClientRect(), d=dial.getBoundingClientRect();
          const overlap = !(a.right<=d.left || d.right<=a.left || a.bottom<=d.top || d.bottom<=a.top);
          return {overlap, gap:+(d.left-a.right).toFixed(1)};
        })()"""))
    ok('G4 지도 도크 「지금」·다이얼 360·390·320 겹침 없음', all((r is True) or (r and not r['overlap'] and r['gap'] >= 4) for r in dock_res), dock_res)

    ov = []
    for w in (390, 360):
        pg.set_viewport_size({'width': w, 'height': 844})
        pg.wait_for_timeout(400)
        ov.append(pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth"))
    ok('G3 390·360 가로 넘침 0', ov == [0, 0], ov)
    ok('G5 콘솔 오류 0', not errs, errs[:3])
    ctx.close()


def server_checks():
    if not BASE:
        return
    for url in (BASE, BASE.replace('parallax-kr.vercel.app', 'byeolneoul.vercel.app') if 'parallax-kr' in BASE else BASE):
        try:
            html = urllib.request.urlopen(url + '/mobile.html', timeout=30).read().decode('utf-8', 'replace')
            sw = urllib.request.urlopen(url + '/sw.js', timeout=30).read().decode('utf-8', 'replace')
            code = 200
        except Exception as e:  # noqa: BLE001
            html, sw, code = '', '', str(e)
        ok('H 주소 %s 200 · v3.122 · sw' % url, code == 200 and 'PARALLAX v3.122' in html and '2026-12-10.2' in sw, code)
    for f in ('stars-deep.js', 'conart.js', 'assets/data/stars/nums.json', 'assets/data/conart/index.json'):
        try:
            r = urllib.request.urlopen(BASE + '/' + f, timeout=30)
            ok('H 자산 %s %s' % (f, r.status), r.status == 200, r.status)
        except Exception as e:  # noqa: BLE001
            ok('H 자산 %s' % f, False, str(e)[:80])


def main():
    files_and_version()
    data_files()
    with sync_playwright() as p:
        br = p.chromium.launch()
        if BASE:
            # 실서버 — 이동이 느리므로 화면 검사는 로컬 서버로 하고 여기서는 서버 확인만
            srv, base = T.local_server()
        else:
            srv, base = T.local_server()
        live_art(br, base)
        catalog_search(br, base)
        detail(br, base)
        learn_checks(br, base)
        swipe_checks(br, base)
        br.close()
        srv.shutdown()
    server_checks()
    passed = sum(1 for r in RES if r['ok'])
    print('\nRESULT %d/%d' % (passed, len(RES)))
    if passed != len(RES):
        print('FAILED:', [r['name'] for r in RES if not r['ok']])


RES = T.RES
if __name__ == '__main__':
    main()
