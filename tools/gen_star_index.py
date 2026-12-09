#!/usr/bin/env python3
"""PARALLAX — HYG 11만 6천 별 검색 색인 생성기 (v3.121)

원본: downloads/space-archive/data/catalogs/HYG-hygdata_v41.csv (HYG v4.1, CC BY-SA 2.5)
      — 확장 성도(assets/data/deep)와 같은 필터: mag 5.0 초과 ~ 12.0 이하, comp==1, Sol 제외 → 116,006개

출력:
  assets/data/stars/nums.json    모든 별의 숫자 색인 (등급·좌표·거리·별자리·HIP/HD/HYG 번호)
  assets/data/stars/names.json   이름이 있는 별 (고유명·바이어/플램스티드·한국어 이름)
  assets/data/stars/alias.json   이미 도감에 있는 별(built 514 + 확장 5,739)의 다른 이름 — 카드 한 번만 뜨게 합칩니다
  assets/data/stars/meta.json    개수·버전·출처

설계:
  · 도감에 이미 있는 별은 nums.json 에 넣지 않습니다(중복 카드 방지). 그 별의 다른 이름은 alias.json 으로
    기존 카드에 붙습니다(한글·영문·HIP/HD·바이어 검색이 모두 통하게).
  · nums.json 의 rows 는 [hyg, hip, hd, ra도, dec도, 등급, 거리(pc), con번호] 정수/소수 배열입니다.
  · names.json 의 rows 는 [hyg, 고유명, bayer/flam 표기, 한국어 이름] 입니다.
"""
import csv
import json
import math
import pathlib
import re

BASE = pathlib.Path(__file__).resolve().parent.parent
SRC = BASE.parent / 'downloads' / 'space-archive' / 'data' / 'catalogs' / 'HYG-hygdata_v41.csv'
OUT = BASE / 'assets' / 'data' / 'stars'
VERSION = '2026-12-10.1'

GREEK = {
    'Alp': ('알파', 'α'), 'Bet': ('베타', 'β'), 'Gam': ('감마', 'γ'), 'Del': ('델타', 'δ'),
    'Eps': ('엡실론', 'ε'), 'Zet': ('제타', 'ζ'), 'Eta': ('에타', 'η'), 'The': ('세타', 'θ'),
    'Iot': ('이오타', 'ι'), 'Kap': ('카파', 'κ'), 'Lam': ('람다', 'λ'), 'Mu': ('뮤', 'μ'),
    'Nu': ('뉴', 'ν'), 'Xi': ('크시', 'ξ'), 'Omi': ('오미크론', 'ο'), 'Pi': ('파이', 'π'),
    'Rho': ('로', 'ρ'), 'Sig': ('시그마', 'σ'), 'Tau': ('타우', 'τ'), 'Ups': ('웁실론', 'υ'),
    'Phi': ('피', 'φ'), 'Chi': ('키', 'χ'), 'Psi': ('프시', 'ψ'), 'Ome': ('오메가', 'ω'),
}


def korean_constellation_names():
    """data.js 의 88별자리에서 약자 → (한국어, 영어, 별칭) 을 읽습니다."""
    txt = (BASE / 'data.js').read_text(encoding='utf-8')
    out = {}
    for m in re.finditer(r"\{ name: '([^']+)', en: '([^']+)', abbr: '([A-Za-z]{3})'", txt):
        out[m.group(3)] = (m.group(1), m.group(2))
    return out


def load_built_stars():
    txt = (BASE / 'data-catalog.js').read_text(encoding='utf-8')
    doc = json.loads(txt.split('window.SPACE_CATALOG = ', 1)[1].rstrip().rstrip(';'))
    return [o for o in doc['items'] if o.get('k') == 's']


def load_ext_stars():
    out = []
    for f in sorted((BASE / 'assets' / 'data' / 'catalog').glob('c*.json')):
        for o in json.loads(f.read_text(encoding='utf-8')).get('items', []):
            if o.get('t') in ('star', 'var', 'dstar'):
                out.append(o)
    return out


def load_js_stars():
    """data.js 의 stars — [이름, raH, dec, mag, B−V]. 한국어 이름 사전."""
    txt = (BASE / 'data.js').read_text(encoding='utf-8')
    i = txt.find('const stars = [')
    j = txt.find('];', i)
    body = txt[i:j]
    rows = []
    for m in re.finditer(r"\['([^']*)',\s*(-?[\d.]+),\s*(-?[\d.]+),\s*(-?[\d.]+),\s*(-?[\d.]+)\]", body):
        rows.append((m.group(1), float(m.group(2)) * 15.0, float(m.group(3)), float(m.group(4))))
    return rows


# HYG 원본에 고유명이 없지만 흔히 쓰는 이름 — 변광성 대표(RR Lyr) 등
EXTRA_NAMES = {
    95201: ('RR Lyr', 'RR 리라'),     # 거문고자리 RR형 변광성의 원형별 (HIP 95497)
}


def norm(s):
    return re.sub(r'[\s\u00a0]+', ' ', str(s or '')).strip().lower()


def bf_parts(bf):
    """'14Gam Lyr' → (14, 'Gam', 'Lyr'). 'Gam1/2And' 같은 표기도 최대한 나눕니다."""
    bf = str(bf or '').strip()
    m = re.match(r'^(\d*)\s*([A-Za-z]{3}\d*(?:/\d)?)\s*([A-Za-z]{3})$', bf)
    if not m:
        return (None, '', '')
    flam = int(m.group(1)) if m.group(1) else None
    return (flam, m.group(2), m.group(3))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cons = []
    con_idx = {}
    con_ko = korean_constellation_names()

    built = load_built_stars()
    ext = load_ext_stars()
    js_stars = load_js_stars()

    # 좌표 매칭용 — 0.02° 안쪽이면 같은 별로 봅니다(도감 생성 때와 같은 기준).
    def near(a_ra, a_dec, b_ra, b_dec, tol=0.02):
        return abs(a_ra - b_ra) < tol and abs(a_dec - b_dec) < tol

    built_used = set()
    ext_used = set()
    alias = {}

    def add_alias(key, names):
        a = alias.setdefault(key, {'n': []})
        for v in names:
            v = str(v or '').strip()
            if v and v not in a['n']:
                a['n'].append(v)

    rows = []
    names = []
    dup_built = dup_ext = 0
    total = 0

    with open(SRC, encoding='utf-8') as fh:
        for r in csv.DictReader(fh):
            if r.get('proper') == 'Sol':
                continue
            try:
                comp = int(r['comp'] or 1)
            except ValueError:
                comp = 1
            if comp != 1:
                continue
            try:
                rah = float(r['ra'])
                dec = float(r['dec'])
                mag = float(r['mag'])
            except (TypeError, ValueError):
                continue
            if not (5.0 < mag <= 12.0) or not (-90.0 <= dec <= 90.0):
                continue
            total += 1
            hyg = int(float(r['id']))
            ra = (rah * 15.0) % 360.0
            hip = int(float(r['hip'])) if (r.get('hip') or '').strip() not in ('', '0') else 0
            hd = int(float(r['hd'])) if (r.get('hd') or '').strip() not in ('', '0') else 0
            con = (r.get('con') or '').strip()
            proper = ' '.join((r.get('proper') or '').split())
            bf = ' '.join((r.get('bf') or '').split())
            flam, bayer, bfcon = bf_parts(bf)
            if con and con not in con_idx:
                con_idx[con] = len(cons)
                cons.append(con)

            ko = ''
            # 1) data.js 의 한국어 이름 — 좌표 0.02° 안쪽
            for nm, sra, sdec, smag in js_stars:
                if near(ra, dec, sra, sdec):
                    if re.search(r'[가-힣]', nm):
                        ko = nm
                    break

            alias_names = []
            cko = con_ko.get(con, ('', ''))[0]
            if cko and (bayer or flam):
                if bayer:
                    g = GREEK.get(re.sub(r'\d.*', '', bayer))
                    if g:
                        alias_names += ['%s %s' % (cko, g[0]), '%s %s' % (cko, g[1])]
                if flam:
                    alias_names.append('%s %d번' % (cko, flam))
            if ko:
                alias_names.append(ko)
            if proper:
                alias_names.append(proper)
            if bf:
                alias_names.append(bf)

            # 2) 이미 도감에 있는 별인지 — 좌표·HIP·이름
            bmatch = None
            for o in built:
                if o.get('_ra') is None:
                    pass
                if near(ra, dec, o['ra'], o['dec']):
                    bmatch = o
                    break
            ematch = None
            if not bmatch:
                for o in ext:
                    if near(ra, dec, o['ra'], o['dec']):
                        ematch = o
                        break
            if bmatch:
                dup_built += 1
                add_alias('b:' + str(bmatch['i']), alias_names + ['HIP %d' % hip if hip else '', 'HD %d' % hd if hd else ''])
                continue
            if ematch:
                dup_ext += 1
                add_alias('e:' + str(ematch['i']), alias_names + ['HIP %d' % hip if hip else '', 'HD %d' % hd if hd else ''])
                continue

            rows.append([hyg, hip, hd, round(ra, 3), round(dec, 3), round(mag, 2),
                         round(float(r['dist'] or 0), 2) if (r.get('dist') or '').strip() else 0,
                         con_idx.get(con, -1)])
            if proper or bf or ko:
                names.append([hyg, proper, bf, ko])
            elif hyg in EXTRA_NAMES:
                names.append([hyg, EXTRA_NAMES[hyg][0], '', EXTRA_NAMES[hyg][1]])

    # ------------------------------------------------------------------
    # 두 번째 패스 — 116k 필터 밖의 밝은 별(내장 514별 등)도 HIP/HD/바이어 별명을 갖게 합니다.
    # (「HIP 91262」·「거문고자리 알파」로 베가를 찾으려면 이 별명이 필요합니다.)
    coord = {}
    def ckey(ra, dec):
        return (int(round(ra * 50)), int(round(dec * 50)))
    for o in built:
        coord.setdefault(ckey(o['ra'], o['dec']), []).append(('b', o))
    for o in ext:
        coord.setdefault(ckey(o['ra'], o['dec']), []).append(('e', o))
    by_name = {}
    for o in built:
        if o.get('en'):
            by_name[norm(o['en'])] = ('b', o)
    for o in ext:
        nm = re.sub(r'^별\s*', '', str(o.get('en') or o.get('i') or ''))
        if nm:
            by_name.setdefault(norm(nm), ('e', o))
    with open(SRC, encoding='utf-8') as fh:
        for r in csv.DictReader(fh):
            if r.get('proper') == 'Sol':
                continue
            try:
                if int(r['comp'] or 1) != 1:
                    continue
                ra = (float(r['ra']) * 15.0) % 360.0
                dec = float(r['dec'])
            except (TypeError, ValueError):
                continue
            if not (-90 <= dec <= 90):
                continue
            proper = ' '.join((r.get('proper') or '').split())
            bf = ' '.join((r.get('bf') or '').split())
            hip = r.get('hip') or ''
            hd = r.get('hd') or ''
            hits = []
            if proper and norm(proper) in by_name:
                hits.append(by_name[norm(proper)])
            if bf and norm(bf) in by_name:
                hits.append(by_name[norm(bf)])
            cx, cy = ckey(ra, dec)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for kind, o in coord.get((cx + dx, cy + dy), []):
                        if near(ra, dec, o['ra'], o['dec'], 0.03):
                            hits.append((kind, o))
            if not hits:
                continue
            alias_names2 = []
            if proper:
                alias_names2.append(proper)
                alias_names2.append('별 ' + proper)
            if bf:
                alias_names2.append(bf)
                flam2, bayer2, bfcon2 = bf_parts(bf)
                cko2 = con_ko.get(bfcon2, ('', ''))[0]
                if cko2 and bayer2:
                    g2 = GREEK.get(re.sub(r'\d.*', '', bayer2))
                    if g2:
                        alias_names2.append('%s %s' % (cko2, g2[0]))
                        alias_names2.append('%s %s' % (cko2, g2[1]))
            if hip and hip not in ('', '0'):
                alias_names2.append('HIP %d' % int(float(hip)))
            if hd and hd not in ('', '0'):
                alias_names2.append('HD %d' % int(float(hd)))
            ko = ''
            for nm, sra, sdec, smag in js_stars:
                if near(ra, dec, sra, sdec, 0.02):
                    if re.search(r'[가-힣]', nm):
                        ko = nm
                    break
            if ko:
                alias_names2.append(ko)
            if norm(proper) == 'zubeneschamali':
                alias_names2.append('주베네스하말리')
            seen_hits = set()
            for kind, o in hits:
                k = kind + ':' + str(o['i'])
                if k in seen_hits:
                    continue
                seen_hits.add(k)
                add_alias(k, alias_names2)

    meta = {
        'v': VERSION,
        'source': 'HYG Database v4.1 (CC BY-SA 2.5)',
        'total': total,
        'indexed': len(rows),
        'named': len(names),
        'duplicatesBuilt': dup_built,
        'duplicatesExtended': dup_ext,
        'cons': cons,
        'generated': '2026-12-10',
    }
    (OUT / 'nums.json').write_text(json.dumps({'v': VERSION, 'n': len(rows), 'rows': rows}, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    (OUT / 'names.json').write_text(json.dumps({'v': VERSION, 'n': len(names), 'rows': names}, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    (OUT / 'alias.json').write_text(json.dumps({'v': VERSION, 'n': len(alias), 'items': alias}, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    (OUT / 'meta.json').write_text(json.dumps(meta, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(json.dumps({k: meta[k] for k in ('total', 'indexed', 'named', 'duplicatesBuilt', 'duplicatesExtended')}, ensure_ascii=False))
    for f in ('nums.json', 'names.json', 'alias.json', 'meta.json'):
        print(f, (OUT / f).stat().st_size)


if __name__ == '__main__':
    main()
