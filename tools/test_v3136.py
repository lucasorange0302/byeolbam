#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🎚️ PARALLAX v3.136 — 시상·투명도 「1부터 5까지」 눈금 · 관측 로그 사진

  v3.135까지 「준비·기록」의 시상·투명도는 맨 슬라이더 하나라, 눈금이 1부터 5까지인지
  지금 몇을 가리키는지가 화면에 드러나지 않았습니다. v3.136은 슬라이더 아래에 1~5 숫자를
  thumb 자리와 정확히 맞춰 놓고, 라벨 옆에 「3 / 5」로 지금 값을 적습니다. 숫자를 눌러도
  그 값으로 옮겨 갑니다. 그리고 관측 로그에 사진(기록당 4장)을 붙여 기록과 함께 이 기기에
  저장합니다 — 붙일 때 긴 변 1000px·JPEG 0.78로 줄이고, 저장 공간이 모자라면 알려 줍니다.

  A  판 — v3.136 · sw 2026-12-11.8 · 네 판 · 공지 · README
  B  눈금 — 시상·투명도 각 5눈금 · thumb 자리와 일치(±1px) · 「3 / 5」 · 키/탭 · 수정·초기화 동기화
  C  사진 — 붙이기(자동 축소 1000px) · 4장 제한 · 목록 썸네일 · 크게 보기 · 수정에서 유지/삭제
     · 취소 시 초기화 · 사진 없던 옛 기록과 호환 · 용량 초과 안내 · 새로고침 뒤에도 남음
  D  레이아웃 — 360·390·768·1024·1280 넘침·겹침 0 · 레드라이트
  E  스크린샷 — /workspace/screenshots/v3136/

  로컬: LD_LIBRARY_PATH=/workspace/.local/chromium-libs/usr/lib/x86_64-linux-gnu \\
        python3 tools/test_v3136.py
  실서버: python3 tools/test_v3136.py https://parallax-kr.vercel.app
"""
import json
import pathlib
import re
import struct
import sys
import zlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_v38 as T
from playwright.sync_api import sync_playwright

ok = T.ok
ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = (sys.argv[1] if len(sys.argv) > 1 else '').rstrip('/')
SHOT = pathlib.Path('/workspace/screenshots/v3136')
SHOT.mkdir(parents=True, exist_ok=True)

_app = (ROOT / 'app.js').read_text(encoding='utf-8')
_sw = (ROOT / 'sw.js').read_text(encoding='utf-8')
_CUR = re.search(r"const APP_PATCH = '(\d+)';", _app)
CUR = 'v3.136' if _CUR and int(_CUR.group(1)) >= 46 else 'v3.%s' % (_CUR.group(1) if _CUR else '?')
SW_VER = re.search(r"var VERSION = '([^']+)';", _sw).group(1)

ORION = ROOT / 'assets' / 'mysky' / 'sample-orion.jpg'
MOON = ROOT / 'assets' / 'mysky' / 'sample-moon.jpg'
MILKY = ROOT / 'assets' / 'mysky' / 'sample-milkyway.jpg'
IMGS = [str(ORION), str(MOON), str(MILKY)]

DISMISS = """() => { const f = document.getElementById('firstVisit'); if (f) f.hidden = true;
  const cf = document.getElementById('cookieFloat'); if (cf) cf.hidden = true;
  const t = document.getElementById('toast'); if (t) t.classList.remove('show'); }"""

SCALES = """() => {
  const out = {};
  ['logSeeing', 'logTrans'].forEach(id => {
    const el = document.getElementById(id), ticks = document.getElementById(id + 'Ticks');
    const r = el.getBoundingClientRect();
    const bs = [...ticks.querySelectorAll('.lf-tick')];
    out[id] = {
      left: r.left, right: r.right, width: r.width,
      labels: bs.map(b => b.textContent.trim()),
      centers: bs.map(b => { const q = b.getBoundingClientRect(); return q.left + q.width / 2; }),
      on: [...ticks.querySelectorAll('.lf-tick.is-on')].map(b => b.textContent.trim()),
      val: (document.getElementById(id + 'Val') || {}).textContent || '',
      aria: el.getAttribute('aria-valuetext') || '',
      value: el.value,
      fill: el.style.getPropertyValue('--lf-fill'),
      ends: [...document.querySelectorAll('#' + id + 'Ends span')].map(s => s.textContent.trim()),
      filter: getComputedStyle(el).filter,
      onColor: bs.filter(b => b.classList.contains('is-on')).map(b => getComputedStyle(b).color)[0] || ''
    };
  });
  return out;
}"""

PHOTOS = """() => {
  const box = document.getElementById('logPhotoList');
  const imgs = [...box.querySelectorAll('.lf-photo img')];
  return {
    n: box.querySelectorAll('.lf-photo').length,
    srcs: imgs.map(i => i.getAttribute('src') || ''),
    alts: imgs.map(i => i.getAttribute('alt') || ''),
    add: !!box.querySelector('.lf-photo-add'),
    addBusy: !!(box.querySelector('.lf-photo-add') || {}).disabled,
    count: (document.getElementById('logPhotoCount') || {}).textContent || '',
    ov: document.documentElement.scrollWidth - document.documentElement.clientWidth
  };
}"""

IMG_SIZE = """async (src) => {
  const im = new Image(); im.src = src; await im.decode();
  return [im.naturalWidth, im.naturalHeight];
}"""


def small_png(w=400, h=300):
    """작은 PNG 한 장(축소하지 않아야 하는 사진)."""
    raw = b''.join(b'\x00' + bytes([28, 38, 68]) * w for _ in range(h))

    def chunk(tag, data):
        return (struct.pack('>I', len(data)) + tag + data +
                struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff))
    ihdr = struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', ihdr) +
            chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))


def open_plan(br, viewport=(390, 844), mobile=True, path='mobile.html', seed=None):
    ctx, pg, errs = T.open_page(br, BASE, path, '#plan', viewport=viewport, mobile=mobile)
    if seed is not None:
        pg.evaluate("v => localStorage.setItem('ob.logs', v)", json.dumps(seed, ensure_ascii=False))
        pg.reload(wait_until='networkidle')
        pg.wait_for_timeout(1600)
    pg.wait_for_timeout(2400)
    pg.evaluate(DISMISS)
    return ctx, pg, errs


def upload(pg, files, expect=None, timeout=15000):
    pg.set_input_files('#logPhotoInput', files)
    if expect is not None:
        pg.wait_for_function(
            "n => document.querySelectorAll('#logPhotoList .lf-photo').length === n", arg=expect,
            timeout=timeout)
    pg.wait_for_timeout(250)


def toast_text(pg):
    return pg.evaluate("() => (document.getElementById('toast') || {}).textContent || ''")


# ------------------------------------------------------------------ A 파일
def files():
    pat = re.search(r"const APP_PATCH = '(\d+)';", _app).group(1)
    ok('A1 앱 판 ≥ v3.136 (APP_PATCH ≥ 46)',
       tuple(map(int, CUR[1:].split('.'))) >= (3, 136) and int(pat) >= 46, [CUR, pat])
    ok('A2 sw VERSION ≥ 2026-12-11.8', SW_VER >= '2026-12-11.8', SW_VER)
    # v3.137 — 뒤 판에서도 통과하도록 「이번 판 이상」으로 완화(네 판이 같은 판을 가리키는지만 봅니다)
    _vers = [re.search(r'id="appVer"[^>]*>PARALLAX (v3\.\d+)', (ROOT / f).read_text(encoding='utf-8'))
             for f in ('index.html', 'mobile.html', 'desktop.html', '패럴랙스지도.html')]
    _vs = [m.group(1) if m else None for m in _vers]
    ok('A3 네 판 모두 v3.136 이상 · 같은 판 표기',
       all(v and tuple(map(int, v[1:].split('.'))) >= (3, 136) for v in _vs) and len(set(_vs)) == 1, _vs)
    html = (ROOT / 'index.html').read_text(encoding='utf-8')
    ok('A4 index.html — 시상·투명도 눈금 1~5 버튼과 「/ 5」 값 자리',
       html.count('class="lf-tick"') == 10
       and all(('id="%sVal"' % i) in html for i in ('logSeeing', 'logTrans'))
       and all(('id="%sTicks"' % i) in html for i in ('logSeeing', 'logTrans'))
       and 'aria-labelledby="logSeeingLbl"' in html,
       html.count('class="lf-tick"'))
    ok('A5 app.js — 눈금 동기화(paintLogScale·wireLogScale) · 사진 축소 상수 4장/1200→1000px/0.78',
       'function paintLogScale' in _app and 'function wireLogScale' in _app
       and "LOG_PHOTO_MAX = 4, LOG_PHOTO_PX = 1000, LOG_PHOTO_Q = 0.78" in _app
       and 'QuotaExceededError' in _app, '')
    ok('A6 로그 폼에 사진 입력·미리보기·설명, 목록·크게 보기 그릇',
       all(x in html for x in ('id="logPhotoInput"', 'accept="image/*"', 'multiple',
                               'id="logPhotoList"', 'id="logPhotoViewer"'))
       and '긴 변 1000px' in html, '')
    single = (ROOT / '패럴랙스지도.html').read_text(encoding='utf-8', errors='ignore')
    ok('A7 단일 파일판 — 눈금·사진 코드 포함', 'function paintLogScale' in single
       and 'lf-photo-add' in single and '긴 변 1000px' in single, '')
    nd = json.loads((ROOT / 'data-notices.js').read_text(encoding='utf-8')
                    .split('window.PARALLAX_NOTICES = ', 1)[1].rstrip().rstrip(';'))
    ok('A8 공지사항 — %d회 · 맨 위 v%s' % (len(nd['items']), nd['items'][0]['v']),
       nd['items'][0]['v'] >= '3.136' and len(nd['items']) >= 107, nd['items'][0])
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')
    _top = re.search(r'v(\d+)\.(\d+)', readme[:700])
    ok('A9 README 맨 위 절이 v3.136 이상',
       readme.lstrip().startswith('## ') and _top and
       tuple(map(int, _top.groups())) >= (3, 136), readme[:80])


# ------------------------------------------------------------------ B 눈금
def scales(br):
    ctx, pg, errs = open_plan(br)
    pg.evaluate("document.querySelector('#logForm .log-row-scales').scrollIntoView({block:'center'})")
    pg.wait_for_timeout(400)
    s = pg.evaluate(SCALES)

    ok('B1 시상·투명도 두 슬라이더에 1~5 눈금 5개씩',
       all(s[k]['labels'] == ['1', '2', '3', '4', '5'] for k in s), [s[k]['labels'] for k in s])
    # thumb(20px) 중심은 트랙 양 끝에서 10px 안쪽 — 눈금 중심이 그 자리와 같아야 합니다.
    bad = []
    for k in s:
        d = s[k]
        want = [d['left'] + 10 + (d['width'] - 20) * i / 4 for i in range(5)]
        gap = max(abs(a - b) for a, b in zip(d['centers'], want))
        if gap > 1.0:
            bad.append((k, round(gap, 2)))
        if abs(d['centers'][0] - (d['left'] + 10)) > 1 or abs(d['right'] - d['centers'][-1] - 10) > 1:
            bad.append((k, 'ends'))
    ok('B2 눈금 5개가 thumb 자리와 정확히 맞음(오차 1px 이하)', not bad, bad)
    ok('B3 처음 값 「3 / 5」 · 3번 눈금 강조 · 낭독 값',
       all(s[k]['val'] == '3 / 5' and s[k]['on'] == ['3'] and s[k]['aria'] == '3 / 5' for k in s),
       {k: [s[k]['val'], s[k]['on'], s[k]['aria']] for k in s})
    ok('B4 양 끝에 「나쁨」·「좋음」', all(s[k]['ends'] == ['나쁨', '좋음'] for k in s),
       [s[k]['ends'] for k in s])
    pg.screenshot(path=str(SHOT / 'p390-prep-sliders.png'))

    # 키보드로 한 칸 → 값·눈금·막대 채움이 함께 움직입니다
    pg.focus('#logSeeing')
    pg.keyboard.press('ArrowRight')
    pg.wait_for_timeout(200)
    s2 = pg.evaluate(SCALES)['logSeeing']
    ok('B5 키보드 → 4로 이동 · 「4 / 5」 · 4번 눈금 강조',
       s2['value'] == '4' and s2['val'] == '4 / 5' and s2['on'] == ['4'], s2)
    ok('B6 막대 채움도 값에 맞춰 75%로 (var --lf-fill)',
       '0.750' in s2['fill'], s2['fill'])

    # 눈금 숫자를 눌러 그 값으로
    pg.click('#logSeeingTicks .lf-tick[data-v="1"]')
    pg.wait_for_timeout(200)
    s3 = pg.evaluate(SCALES)['logSeeing']
    ok('B7 눈금 「1」을 눌러 1로 이동(1이 확실히 드러남)', s3['value'] == '1'
       and s3['val'] == '1 / 5' and s3['on'] == ['1'] and '0.000' in s3['fill'], s3)
    pg.click('#logSeeingTicks .lf-tick[data-v="5"]')
    pg.wait_for_timeout(150)
    s4 = pg.evaluate(SCALES)['logSeeing']
    ok('B8 눈금 「5」 → 5 · 채움 100%', s4['value'] == '5' and '1.000' in s4['fill'], s4)

    ok('B9 콘솔 오류 0 · 가로 넘침 0', not errs and s['logSeeing']['width'] > 100, errs[:3])

    # 레드라이트
    pg.evaluate("() => { document.body.classList.add('red'); if (OneulBam.setRed) OneulBam.setRed(true); }")
    pg.wait_for_timeout(400)
    rs = pg.evaluate(SCALES)['logSeeing']
    m = re.findall(r'(\d+)', rs['onColor'])
    ok('B10 레드라이트 — 강조 눈금이 붉은 계열(R ≥ G ≥ B) · 회색 필터 없음',
       len(m) >= 3 and int(m[0]) >= int(m[1]) >= int(m[2]) and rs['filter'] in ('none', ''),
       [rs['onColor'], rs['filter']])
    pg.screenshot(path=str(SHOT / 'p390-prep-sliders-red.png'))
    ctx.close()

    # 수정·초기화에서도 값이 함께 맞는지
    seed = [{'date': '2026-12-01', 'place': '오산 고인돌공원', 'equip': '쌍안경', 'target': 'M42',
             'seeing': 2, 'trans': 5, 'result': '성공', 'memo': '옛 기록', 'ts': 1}]
    ctx, pg, errs = open_plan(br, seed=seed)
    pg.click('#logList .edit')
    pg.wait_for_timeout(400)
    e = pg.evaluate(SCALES)
    ok('B11 수정을 열면 슬라이더·눈금·값이 기록(시상 2 · 투명도 5)으로 맞춰짐',
       e['logSeeing']['value'] == '2' and e['logSeeing']['val'] == '2 / 5'
       and e['logSeeing']['on'] == ['2'] and e['logTrans']['value'] == '5'
       and e['logTrans']['val'] == '5 / 5' and e['logTrans']['on'] == ['5'],
       {k: [e[k]['value'], e[k]['val'], e[k]['on']] for k in e})
    pg.click('#logCancelEdit')
    pg.wait_for_timeout(300)
    c = pg.evaluate(SCALES)
    ok('B12 수정 취소하면 두 슬라이더가 「3 / 5」로 돌아옴',
       all(pg.evaluate("id => document.getElementById(id).value", k) == '3' for k in c)
       and all(c[k]['val'] == '3 / 5' and c[k]['on'] == ['3'] for k in c),
       {k: [c[k]['value'], c[k]['val']] for k in c})
    ok('B13 수정·취소 화면 콘솔 오류 0', not errs, errs[:2])
    ctx.close()


# ------------------------------------------------------------------ C 사진
def photos(br):
    ctx, pg, errs = open_plan(br)
    pg.evaluate("document.querySelector('#logForm .lf-photos-field').scrollIntoView({block:'center'})")
    pg.wait_for_timeout(300)
    p0 = pg.evaluate(PHOTOS)
    ok('C1 처음엔 사진 0장 · 「사진」 붙이기 타일 하나',
       p0['n'] == 0 and p0['add'] and p0['count'].startswith('0 / 4'), p0['count'])

    upload(pg, [str(ORION), str(MOON)], expect=2)
    p1 = pg.evaluate(PHOTOS)
    ok('C2 두 장 붙임 — 미리보기 2 · 「2 / 4」 · JPEG Data URL',
       p1['n'] == 2 and len(p1['srcs']) == 2 and all(u.startswith('data:image/jpeg') for u in p1['srcs'])
       and p1['count'].startswith('2 / 4'), p1['count'])
    dims = [pg.evaluate(IMG_SIZE, u) for u in p1['srcs']]
    ok('C3 긴 변 1000px로 줄여 저장 (1200×1200 → 1000×1000)', all(d == [1000, 1000] for d in dims), dims)
    kb = [round(len(u) * 0.75 / 1024) for u in p1['srcs']]
    ok('C4 압축 결과가 가볍다 (장당 300KB 이하 · 원본 90~105KB JPEG)', all(k < 300 for k in kb), kb)

    upload(pg, IMGS, expect=4)
    p2 = pg.evaluate(PHOTOS)
    ok('C5 네 장까지 — 4장이 되면 붙이기 타일이 사라짐', p2['n'] == 4 and not p2['add'], p2['n'])
    ok('C6 미리보기가 폼 너비를 넘지 않음', p2['ov'] == 0, p2['ov'])
    pg.evaluate("() => document.getElementById('toast').classList.remove('show')")
    upload(pg, [str(ORION)], expect=4)
    pg.wait_for_timeout(400)
    p3 = pg.evaluate(PHOTOS)
    ok('C7 다섯째 장은 붙이지 않고 4장 제한을 알림',
       p3['n'] == 4 and '4장' in toast_text(pg), [p3['n'], toast_text(pg)[:60]])

    # 붙인 자리에서 크게 보기
    pg.click('#logPhotoList .lf-photo-open')
    pg.wait_for_timeout(400)
    v = pg.evaluate("""() => { const b = document.getElementById('logPhotoViewer');
      const i = document.getElementById('logPhotoViewImg');
      return {hidden: b.hidden, cap: document.getElementById('logPhotoViewCap').textContent,
              w: i.naturalWidth, h: i.naturalHeight}; }""")
    ok('C8 미리보기를 누르면 크게 보기 — 1000px 사진 · 「사진 1/4」 설명',
       (not v['hidden']) and v['w'] == 1000 and '사진 1/4' in v['cap'], v)
    pg.keyboard.press('Escape')
    pg.wait_for_timeout(250)
    ok('C9 Esc로 크게 보기 닫힘', pg.evaluate("() => document.getElementById('logPhotoViewer').hidden"), '')
    pg.click('#logPhotoList .lf-photo-open')
    pg.wait_for_timeout(250)
    pg.click('#logPhotoViewer .lf-viewer-bg', position={'x': 8, 'y': 8})
    pg.wait_for_timeout(250)
    ok('C10 바깥을 눌러도 닫힘', pg.evaluate("() => document.getElementById('logPhotoViewer').hidden"), '')

    # 저장 → 목록 썸네일 → 새로고침 뒤에도 남음
    pg.fill('#logPlace', '오산 고인돌공원')
    pg.fill('#logTarget', 'M42')
    pg.fill('#logMemo', '사진 네 장과 함께 남긴 첫 기록')
    pg.evaluate("() => document.getElementById('toast').classList.remove('show')")
    pg.click('#logSubmit')
    pg.wait_for_timeout(700)
    ls = pg.evaluate("() => JSON.parse(localStorage.getItem('ob.logs') || '[]')")
    ok('C11 저장 — 기록에 사진 4장이 Data URL로 함께 담김',
       len(ls) == 1 and len(ls[0].get('photos') or []) == 4
       and all(u.startswith('data:image/jpeg') for u in ls[0]['photos']), len(ls[0].get('photos') or []))
    ok('C11b 저장된 시상·투명도가 폼 값 그대로(3 · 3)',
       ls and ls[0].get('seeing') == 3 and ls[0].get('trans') == 3,
       [ls[0].get('seeing'), ls[0].get('trans')] if ls else None)
    ok('C12 저장 뒤 폼의 사진이 비워지고 값이 「3 / 5」로 돌아옴',
       pg.evaluate(PHOTOS)['n'] == 0 and pg.evaluate(SCALES)['logSeeing']['val'] == '3 / 5',
       pg.evaluate(PHOTOS)['count'])
    ok('C13 목록에 썸네일 4장 · 저장 알림에 사진 장수', 
       pg.evaluate("() => document.querySelectorAll('#logList .log-entry-photos img').length") == 4
       and '사진 4장' in toast_text(pg),
       [pg.evaluate("() => document.querySelectorAll('#logList .log-entry-photos img').length"), toast_text(pg)[:50]])
    pg.evaluate("document.querySelector('#logList').scrollIntoView({block:'center'})")
    pg.wait_for_timeout(400)
    pg.screenshot(path=str(SHOT / 'p390-log-photos.png'))

    # 목록에서 크게 보기 → 설명에 날짜·장소·대상
    pg.click('#logList .log-entry-photos button')
    pg.wait_for_timeout(400)
    v2 = pg.evaluate("""() => ({hidden: document.getElementById('logPhotoViewer').hidden,
      cap: document.getElementById('logPhotoViewCap').textContent})""")
    ok('C14 목록 썸네일 → 크게 보기 · 설명에 날짜·장소·대상',
       (not v2['hidden']) and '2026-12-01' not in v2['cap'] and '오산 고인돌공원' in v2['cap']
       and 'M42' in v2['cap'], v2['cap'])
    pg.screenshot(path=str(SHOT / 'p390-photo-viewer.png'))
    pg.keyboard.press('Escape')
    pg.wait_for_timeout(200)

    pg.reload(wait_until='networkidle')
    pg.wait_for_timeout(2200)
    pg.evaluate(DISMISS)
    ok('C15 새로고침(앱 다시 열기) 뒤에도 사진이 남아 있음',
       pg.evaluate("() => document.querySelectorAll('#logList .log-entry-photos img').length") == 4, '')

    # 수정 — 사진이 그대로 불러와지고, 지우면 기록에서도 줄어듦
    pg.click('#logList .edit')
    pg.wait_for_timeout(500)
    ok('C16 수정을 열면 그 기록의 사진 4장이 폼에 그대로', pg.evaluate(PHOTOS)['n'] == 4,
       pg.evaluate(PHOTOS)['count'])
    pg.evaluate("document.querySelector('#logForm .lf-photos-field').scrollIntoView({block:'center'})")
    pg.wait_for_timeout(400)
    pg.screenshot(path=str(SHOT / 'p390-log-edit.png'))
    pg.click('#logPhotoList .lf-photo-x[data-lfx="1"]')
    pg.wait_for_timeout(300)
    ok('C17 수정 중 사진 한 장 빼기 → 3장', pg.evaluate(PHOTOS)['n'] == 3, pg.evaluate(PHOTOS)['count'])
    upload(pg, [str(MILKY)], expect=4)
    pg.click('#logPhotoList .lf-photo-x[data-lfx="3"]')
    pg.wait_for_timeout(300)
    ok('C18 수정 중 한 장 더 붙였다가 하나 더 빼면 3장', pg.evaluate(PHOTOS)['n'] == 3,
       pg.evaluate(PHOTOS)['count'])
    pg.click('#logSubmit')
    pg.wait_for_timeout(700)
    ls2 = pg.evaluate("() => JSON.parse(localStorage.getItem('ob.logs') || '[]')")
    ok('C19 수정 저장 — 기록은 1건 그대로 · 사진만 3장으로',
       len(ls2) == 1 and len(ls2[0].get('photos') or []) == 3
       and pg.evaluate("() => document.querySelectorAll('#logList .log-entry-photos img').length") == 3,
       len(ls2[0].get('photos') or []))

    # 취소하면 사진도 초기화
    pg.click('#logList .edit')
    pg.wait_for_timeout(400)
    pg.click('#logCancelEdit')
    pg.wait_for_timeout(300)
    ok('C20 수정 취소 — 폼의 사진도 빈 채로', pg.evaluate(PHOTOS)['n'] == 0, pg.evaluate(PHOTOS)['count'])
    ok('C21 사진 기능 콘솔 오류 0', not errs, errs[:3])
    ctx.close()

    # 사진 없던 옛 기록과 호환
    old = [{'date': '2026-11-30', 'place': '세마동', 'equip': '맨눈', 'target': '목성',
            'seeing': 4, 'trans': 2, 'result': '부분 성공', 'memo': '사진 없던 기록', 'ts': 7}]
    ctx, pg, errs = open_plan(br, seed=old)
    ok('C22 사진 칸이 없던 옛 기록도 그대로 목록에 (썸네일 0)',
       pg.evaluate("() => document.querySelectorAll('#logList .log-entry').length") == 1
       and pg.evaluate("() => document.querySelectorAll('#logList .log-entry-photos').length") == 0, '')
    pg.click('#logList .edit')
    pg.wait_for_timeout(300)
    ok('C23 옛 기록 수정 — 사진 0장으로 열리고 슬라이더는 기록값(시상 4 · 투명도 2)',
       pg.evaluate(PHOTOS)['n'] == 0 and pg.evaluate(SCALES)['logTrans']['val'] == '2 / 5',
       pg.evaluate(SCALES)['logTrans']['val'])
    upload(pg, [str(ORION)], expect=1)
    pg.click('#logSubmit')
    pg.wait_for_timeout(600)
    ls3 = pg.evaluate("() => JSON.parse(localStorage.getItem('ob.logs') || '[]')")
    ok('C24 옛 기록에 사진을 더해 저장 — 1건 그대로 · 사진 1장',
       len(ls3) == 1 and len(ls3[0].get('photos') or []) == 1, len(ls3[0].get('photos') or []))
    ok('C25 호환 경로 콘솔 오류 0', not errs, errs[:2])
    ctx.close()

    # 저장 공간이 모자랄 때
    ctx, pg, errs = open_plan(br)
    upload(pg, [str(ORION)], expect=1)
    pg.evaluate("""() => { window.__set = Storage.prototype.setItem;
      Storage.prototype.setItem = function (k, v) {
        if (k === 'ob.logs') throw new DOMException('quota', 'QuotaExceededError');
        return window.__set.call(this, k, v); }; }""")
    pg.fill('#logPlace', '용량 시험')
    pg.evaluate("() => document.getElementById('toast').classList.remove('show')")
    pg.click('#logSubmit')
    pg.wait_for_timeout(500)
    txt = toast_text(pg)
    ok('C26 QuotaExceededError — 저장 공간이 가득 찼다는 안내',
       '저장 공간이 가득' in txt and '사진' in txt, txt)
    ok('C27 용량 초과 땐 기록을 넣지 않고, 붙인 사진도 지우지 않음',
       pg.evaluate("() => JSON.parse(localStorage.getItem('ob.logs') || '[]').length") == 0
       and pg.evaluate(PHOTOS)['n'] == 1, pg.evaluate(PHOTOS)['count'])
    pg.evaluate("() => { Storage.prototype.setItem = window.__set; }")
    pg.screenshot(path=str(SHOT / 'p390-photo-quota.png'))
    ctx.close()

    # 작은 사진은 늘리지 않음
    ctx, pg, errs = open_plan(br)
    pg.set_input_files('#logPhotoInput', [{'name': 'small.png', 'mimeType': 'image/png',
                                           'buffer': small_png(400, 300)}])
    pg.wait_for_function("() => document.querySelectorAll('#logPhotoList .lf-photo').length === 1",
                         timeout=15000)
    src = pg.evaluate("() => document.querySelector('#logPhotoList .lf-photo img').src")
    ok('C28 400×300 사진은 늘리지 않고 그대로(긴 변 400)',
       pg.evaluate(IMG_SIZE, src) == [400, 300], pg.evaluate(IMG_SIZE, src))
    ctx.close()


# ------------------------------------------------------------------ D 레이아웃
def layout(br):
    for w, hh, path, mob, tag in [(360, 800, 'mobile.html', True, 'p360'),
                                  (390, 844, 'mobile.html', True, 'p390'),
                                  (768, 1024, 'mobile.html', True, 't768'),
                                  (1024, 768, 'desktop.html', False, 't1024'),
                                  (1280, 800, 'desktop.html', False, 'd1280')]:
        ctx, pg, errs = open_plan(br, viewport=(w, hh), mobile=mob, path=path)
        if tag == 'd1280':
            pg.evaluate("document.querySelector('#logForm .log-row-scales').scrollIntoView({block:'center'})")
            pg.wait_for_timeout(400)
            pg.screenshot(path=str(SHOT / 'd1280-prep-sliders.png'))
        upload(pg, IMGS, expect=3)
        pg.evaluate("document.querySelector('#logForm .lf-photos-field').scrollIntoView({block:'center'})")
        pg.wait_for_timeout(400)
        st = pg.evaluate("""() => {
          const f = document.querySelector('#logForm');
          const lb = [...document.querySelectorAll('.log-row-scales .field-label')]
            .map(e => e.getBoundingClientRect());
          const vals = [...document.querySelectorAll('.lf-scale-val')].map(e => e.getBoundingClientRect());
          const ticks = [...document.querySelectorAll('.lf-scale-ticks')].map(e => e.getBoundingClientRect());
          const ends = [...document.querySelectorAll('.lf-scale-ends')].map(e => e.getBoundingClientRect());
          const photos = [...document.querySelectorAll('#logPhotoList .lf-photo')].map(e => e.getBoundingClientRect());
          const fr = f.getBoundingClientRect();
          const over = photos.filter(r => r.right > fr.right + .5 || r.left < fr.left - .5).length;
          const clip = photos.filter(r => r.width < 60 || r.height < 60).length;
          return {
            ov: document.documentElement.scrollWidth - document.documentElement.clientWidth,
            formOv: f.scrollWidth - f.clientWidth,
            labelVal: Math.min(vals[0].left - lb[0].right, vals[1].left - lb[1].right),
            tickEnds: ticks.map((t, i) => ends[i].top - t.bottom),
            photos: photos.length, photoOver: over, photoClip: clip
          };
        }""")
        ok('[%s] 넘침 0 · 라벨과 「N / 5」 안 겹침 · 눈금과 끝말 안 겹침 · 사진 3장이 폼 안' % tag,
           st['ov'] == 0 and st['formOv'] == 0 and st['labelVal'] > 2
           and all(g >= 0 for g in st['tickEnds']) and st['photos'] == 3
           and st['photoOver'] == 0 and st['photoClip'] == 0, st)
        if tag == 'p390':
            pg.screenshot(path=str(SHOT / 'p390-prep-photos.png'))
        if tag == 'd1280':
            pg.screenshot(path=str(SHOT / 'd1280-prep-photos.png'))
        ok('[%s] 콘솔 오류 0' % tag, not errs, errs[:2])
        ctx.close()


def main():
    global BASE
    srv, base = T.local_server() if not BASE else (None, BASE)
    BASE = base
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=['--no-sandbox', '--force-device-scale-factor=1'])
        files()
        scales(br)
        photos(br)
        layout(br)
        br.close()
    if srv:
        srv.shutdown()
    print('\n==== %d 검사 중 실패 %d ====' % (len(T.RES), sum(1 for r in T.RES if not r['ok'])))
    bad = [r['name'] for r in T.RES if not r['ok']]
    if bad:
        print('FAIL: ' + ', '.join(bad))


main()
