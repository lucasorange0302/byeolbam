#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PARALLAX v3.110 — 내장 도감(data-catalog.js) 한국어 이름·거리·설명 보강

하는 일
  1) 메시에 110종 — 한국어 이름(ko)·영문/카탈로그명(en)·종류(t)·별자리(c)·거리(d)·설명(x)
     을 tools/ko_catalog_3110.py 의 표로 채웁니다. M40·M73·M102 처럼 종류가 잘못 적힌
     항목도 바로잡습니다.
  2) 유명 NGC/IC·콜드웰 천체 — 이름·거리·설명을 채우고, 내장 목록에 없던 유명 천체
     (불꽃 성운 NGC 2024, 장미 성운 NGC 2237, 페르세우스 h·χ 성단 등)는 확장 목록
     (assets/data/catalog/)의 실제 좌표를 그대로 가져와 내장 목록에 넣습니다. 인터넷이
     없어도, 확장 목록을 받기 전에도 검색·표시됩니다.
  3) 밝은 별 387종 — 한국어 이름(고유 이름이 없으면 「<별자리> <그리스 문자>」)과
     거리·분광형이 들어간 설명을 채웁니다.
  4) 설명(x)이 비어 있던 항목은 확장 목록의 한국어 설명을 그대로 가져오고, 그것도 없으면
     종류·별자리·등급·거리로 한국어 설명을 만듭니다.

  python3 tools/enrich_catalog_3110.py            # 적용
  python3 tools/enrich_catalog_3110.py --check    # 적용하지 않고 개수만 확인
"""
import glob
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ko_catalog_3110 as K  # noqa: E402

CAT = ROOT / 'data-catalog.js'
GEN_STAMP = '2026-12-08 17:10'


def load():
    src = CAT.read_text(encoding='utf-8')
    head = '/* 자동 생성: 공개 카탈로그(OpenNGC·HYG·d3-celestial)에서 추출. 좌표·등급은 원본 값. */\n'
    assert src.startswith('/*')
    m = re.search(r'window\.SPACE_CATALOG = ', src)
    data = json.loads(src[m.end():].rstrip().rstrip(';'))
    return head, data


def load_chunks():
    out = {}
    for f in sorted(glob.glob(str(ROOT / 'assets/data/catalog/c*.json'))):
        for o in json.load(open(f, encoding='utf-8'))['items']:
            out[o['i']] = o
    return out


def has_ko(s):
    return bool(re.search(r'[가-힣]', s or ''))


def norm_num(v):
    return re.sub(r'\s+', '', str(v or ''))


def messier_en(n, en):
    ngc = K.MESSIER_NGC.get(n, '')
    if en and not re.fullmatch(r'M\d+', en) and en != ngc:
        return (en + ' · ' + ngc) if ngc else en
    return ngc or en


def star_name(o, hyg):
    """별의 한국어 이름 — 고유 이름 표 → 없으면 Bayer 표기(「<별자리> <그리스 문자>」).

    Bayer 표기는 HYG 의 `bayer` 값(`Alp`·`The1`·`Ups-4`)을 씁니다. Bayer 가 없으면
    Flamsteed 번호로 「<별자리> 50번 별」처럼 적습니다 — 영문 번호만 남기지 않으려는 것입니다.
    """
    i = o['i']
    if i in K.STAR_KO:
        return K.STAR_KO[i]
    m = re.fullmatch(r'([A-Z][a-zA-Z]{1,2})(?:-?(\d))?\s([A-Z][a-zA-Z]{2})', i)
    if m and m.group(1) in K.GREEK:
        con = K.CON_KO.get(m.group(3), '')
        num = (' ' + m.group(2)) if m.group(2) else ''
        return (con + ' ' + K.GREEK[m.group(1)] + num).strip()
    h = hyg.get(i)
    if h:
        con = h.get('con')
        bay = (h.get('bayer') or '').strip()
        bm = re.fullmatch(r'([A-Z][a-z]{1,2})-?(\d)?', bay)
        if bm and bm.group(1) in K.GREEK and con in K.CON_KO:
            num = (' ' + bm.group(2)) if bm.group(2) else ''
            return K.CON_KO[con] + ' ' + K.GREEK[bm.group(1)] + num
        fl = (h.get('flam') or '').strip()
        if fl and con in K.CON_KO:
            return K.CON_KO[con] + ' ' + fl + '번 별'
    return ''


def star_desc(o):
    c = K.CON_KO.get(o.get('c') or '', '')
    bits = []
    mag = o.get('m')
    bits.append((c + ' 방향의 ' if c else '') + '항성')
    if mag is not None:
        bits.append('겉보기 등급 %+.2f등' % mag)
    d = o.get('d')
    if d:
        bits.append('지구에서 약 %s광년' % format(int(round(d)), ','))
    tail = ''
    sp = o.get('_spect')
    if sp:
        tail = ' 분광형은 %s입니다.' % sp
    return ', '.join(bits) + '.' + tail


def object_desc(o):
    """이름·설명이 없는 NGC/IC 항목의 한국어 설명."""
    c = K.CON_KO.get(o.get('c') or '', '')
    t = o.get('t') or ''
    bits = [(c + ' 방향의 ' if c else '') + K.TYPE_KO.get(t, '천체')]
    if o.get('m') is not None:
        bits.append('겉보기 등급 %.1f등' % o['m'])
    if o.get('s'):
        s = o['s']
        bits.append('겉보기 크기 %s' % (('%.1f°' % (s / 60)) if s >= 60 else ('%d′' % round(s))))
    d = o.get('d')
    if d:
        bits.append('지구에서 약 %s' % (('%.0f만 광년' % (d / 1e4)) if d >= 1e6 else ('%s광년' % format(int(d), ','))))
    head = ', '.join(bits) + '.'
    note = K.TYPE_NOTE.get(t, '')
    return (head + (' ' + note if note else '')).strip()


def main(argv):
    check = '--check' in argv
    head, data = load()
    items = data['items']
    by_id = {o['i']: o for o in items}
    chunks = load_chunks()

    # HYG — 분광형·Bayer 표기를 위해 필요한 별만 읽습니다.
    hyg = {}
    hyg_csv = ROOT.parent / 'downloads/space-archive/data/catalogs/HYG-hygdata_v41.csv'
    if hyg_csv.exists():
        import csv
        with open(hyg_csv, encoding='utf-8', newline='') as f:
            for r in csv.DictReader(f):
                p = (r.get('proper') or '').strip()
                if p and p not in hyg:
                    hyg[p] = r

    stat = {'messier': 0, 'famous': 0, 'added': 0, 'stars': 0, 'x_chunk': 0, 'x_gen': 0}

    # ---------------------------------------------------------------- 1) 메시에
    for n, ko, en, t, c, d, x in K.MESSIER:
        key = 'M%d' % n
        o = by_id.get(key)
        if not o:
            o = next((q for q in items if q.get('M') == key), None)
        if not o:
            print('!! 메시에 %d 를 찾지 못했습니다' % n)
            continue
        o['ko'] = ko
        o['en'] = messier_en(n, en)
        o['t'] = t
        o['c'] = c
        o['d'] = d
        o['x'] = x
        o['M'] = key
        stat['messier'] += 1

    # ------------------------------------------------------- 2) 유명 NGC/IC
    for key, ko, en, d, x in K.FAMOUS:
        o = by_id.get(key)
        if not o:
            src = chunks.get(key)
            if not src or typeof_ra(src) is None:
                print('!! %s — 확장 목록에도 없어 건너뜁니다' % key)
                continue
            o = {
                'i': key, 'k': 'd', 'ko': ko, 'en': en, 't': src.get('t'),
                'ra': src.get('ra'), 'dec': src.get('dec'), 'm': src.get('m'),
                'c': src.get('c'), 'd': d if d else src.get('d'),
                's': src.get('s'), 'M': src.get('M') or '', 'x': x,
            }
            items.append(o)
            by_id[key] = o
            stat['added'] += 1
        else:
            if not chunks.get(key):
                pass
            o['ko'] = ko
            o['en'] = en
            if d:
                o['d'] = d
            if x:
                o['x'] = x
            stat['famous'] += 1

    # --------------------------------------------------------------- 3) 별
    for o in items:
        if o.get('t') not in ('star', 'var'):
            continue
        h = hyg.get(o['i']) or {}
        if h.get('spect'):
            o['_spect'] = h['spect'].strip()
        name = star_name(o, hyg)
        if name and not has_ko(o.get('ko')):
            o['ko'] = name
            stat['stars'] += 1
        if not o.get('en') and h.get('proper'):
            o['en'] = h['proper']
        if o.get('t') == 'var':
            o['x'] = star_desc(o) + ' 밝기가 주기적으로 변하는 변광성입니다.'
        else:
            o['x'] = star_desc(o)

    # ------------------------------------------- 4) 빈 설명·거리 채우기
    for o in items:
        if o.get('k') != 'd':
            continue
        if not has_ko(o.get('ko')):
            src = chunks.get(o['i'])
            if src and src.get('ko') and has_ko(src['ko']):
                o['ko'] = src['ko']
        if not o.get('x'):
            src = chunks.get(o['i'])
            if src and src.get('x'):
                o['x'] = src['x']
                stat['x_chunk'] += 1
            else:
                o['x'] = object_desc(o)
                stat['x_gen'] += 1
        if o.get('d') is None:
            src = chunks.get(o['i'])
            if src and src.get('d'):
                o['d'] = src['d']

    # ---------------------------------------------------- 5) 정리·저장
    for o in items:
        o.pop('_spect', None)
    data['meta']['count'] = len(items)
    data['meta']['generated'] = GEN_STAMP
    data['meta']['sources'] = ['OpenNGC (CC BY-SA 4.0)', 'd3-celestial Messier (BSD)',
                               'HYG Database v4.1 (CC BY-SA 2.5)', 'NASA NSSDC 팩트시트']

    ms = [o for o in items if o.get('M')]
    blank_ko = [o for o in items if not has_ko(o.get('ko'))]
    blank_x = [o for o in items if not o.get('x')]
    print('항목', len(items), '· 메시에', len(ms))
    print('메시에 보강', stat['messier'], '· 유명 보강', stat['famous'], '· 새로 추가', stat['added'])
    print('별 이름', stat['stars'], '· 설명(확장 목록)', stat['x_chunk'], '· 설명(생성)', stat['x_gen'])
    print('한국어 이름 없는 항목', len(blank_ko), [o['i'] for o in blank_ko][:8])
    print('설명 없는 항목', len(blank_x))
    if check:
        return 0

    out = head + 'window.SPACE_CATALOG = ' + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';\n'
    CAT.write_text(out, encoding='utf-8')
    print('저장', CAT.relative_to(ROOT), '%.1f KB' % (len(out.encode()) / 1024))
    return 0


def typeof_ra(o):
    ra = o.get('ra')
    return ra if isinstance(ra, (int, float)) else None


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
