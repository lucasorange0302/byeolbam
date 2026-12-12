#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PARALLAX — 동양(천상열차분야지도) 별자리 데이터 생성기 (v3.140)

원본 (임의 생성 금지 — 공개·검증된 자료만)
  · Stellarium 공식 저장소 skycultures/korean/index.json
      = 조선 태조 1396년 「천상열차분야지도」 계열 한국 전통 별자리 312성좌(별 1,465개)
      · 각 성좌의 id 접두사가 소속을 알려 줍니다 —
          P## = 자미원(紫微垣) · S## = 태미원(太微垣) · H## = 천시원(天市垣)
          ##A~ = 28수(二十八宿)의 각 수와 그 안의 성좌 (01=각수 … 28=진수)
      · 이름은 common_name.native 그대로 (한글 + 한자)
  · Stellarium skycultures/korean/description.md — 각 성좌의 전통 설명(영문)과 삼원·28수 구조
  · 좌표: d3-celestial stars.6.json / stars.8.json (우리 data.js 별과 같은 출처)
          없는 HIP은 HYG v4.1(hypgdata)에서 채웁니다.
  · 서양 대응: HYG v4.1 의 con(IAU 약자) 다수결 → 없으면 d3 별자리 경계 중심 최근접

출력
  astronomy-site/data-eastern.js
    window.SKY_EASTERN = { meta, stars, cons, groups, notes }

검증 로그
  tools/out/eastern_log.txt — 매칭·제외된 HIP/선분을 그대로 남깁니다.

사용: python3 astronomy-site/tools/gen_eastern_data.py
"""
import csv
import json
import math
import os
import re
import statistics
import pathlib

BASE = pathlib.Path(__file__).resolve().parent.parent
SRC = pathlib.Path(__file__).resolve().parent / 'src' / 'skycultures'
OUT_JS = BASE / 'data-eastern.js'
LOG = pathlib.Path(__file__).resolve().parent / 'out' / 'eastern_log.txt'
HYG = BASE.parent / 'downloads' / 'space-archive' / 'data' / 'catalogs' / 'HYG-hygdata_v41.csv'
D3_6 = pathlib.Path(__file__).resolve().parent / 'source' / 'stars.6.json'
D3_8 = pathlib.Path(__file__).resolve().parent / 'source' / 'stars.8.json'
DATA_JS = BASE / 'data.js'
VERSION = '2026-12-12.4'

# ---------------------------------------------------------------- 삼원 · 28수
GROUPS = {
    'jami':   ('자미원', '紫微垣', 'Purple Forbidden Enclosure', '삼원'),
    'taemi':  ('태미원', '太微垣', 'Supreme Palace Enclosure', '삼원'),
    'cheonsi': ('천시원', '天市垣', 'Heavenly Market Enclosure', '삼원'),
}
MANSIONS = [
    ('각', '角', 'Horn', '청룡'), ('항', '亢', 'Neck', '청룡'), ('저', '氐', 'Root', '청룡'),
    ('방', '房', 'Room', '청룡'), ('심', '心', 'Heart', '청룡'), ('미', '尾', 'Tail', '청룡'),
    ('기', '箕', 'Winnowing Basket', '청룡'),
    ('두', '斗', 'Dipper', '현무'), ('우', '牛', 'Ox', '현무'), ('여', '女', 'Girl', '현무'),
    ('허', '虛', 'Emptiness', '현무'), ('위', '危', 'Rooftop', '현무'), ('실', '室', 'Encampment', '현무'),
    ('벽', '壁', 'Wall', '현무'),
    ('규', '奎', 'Legs', '백호'), ('루', '婁', 'Bond', '백호'), ('위', '胃', 'Stomach', '백호'),
    ('묘', '昴', 'Hairy Head', '백호'), ('필', '畢', 'Net', '백호'), ('자', '觜', 'Turtle Beak', '백호'),
    ('삼', '參', 'Three Stars', '백호'),
    ('정', '井', 'Well', '주작'), ('귀', '鬼', 'Ghost', '주작'), ('류', '柳', 'Willow', '주작'),
    ('성', '星', 'Star', '주작'), ('장', '張', 'Extended Net', '주작'), ('익', '翼', 'Wings', '주작'),
    ('진', '軫', 'Chariot', '주작'),
]
DIR_ORDER = ['청룡', '현무', '백호', '주작']
DIR_HANJA = {'청룡': '靑龍', '현무': '玄武', '백호': '白虎', '주작': '朱雀'}


def group_of(cid):
    tag = cid.split()[-1]
    if tag.startswith('P'):
        return 'jami'
    if tag.startswith('S'):
        return 'taemi'
    if tag.startswith('H'):
        return 'cheonsi'
    m = re.match(r'^(\d{2})', tag)
    return 'm%s' % m.group(1) if m else 'etc'


# ---------------------------------------------------------------- 유래(전통) 설명
# 312성좌 전부의 유래·뜻은 tools/east_notes.py 의 EAST_NOTES 에 있습니다(v3.142).
# 이름(한자)의 뜻과 전통 천문학에서 맡은 역할만 적었고, 지어낸 이야기는 없습니다.
from east_notes import EAST_NOTES as NOTES           # noqa: E402  (같은 폴더)

MAJOR_RANK1 = {'P05', 'P06', 'P01', 'P37', 'P41', 'P17', 'S01', 'S02', 'H01', 'H02', '09A', '09E'}
for i in range(28):
    MAJOR_RANK1.add('%02dA' % (i + 1))
# 두 번째로 중요한 성좌 — 각 수의 B 성좌와 널리 알려진 것
MAJOR_RANK2 = {'P27', 'P31', 'P33', 'P34', 'S08', 'S10', 'S16', 'H05', 'H06', 'H08', 'H12',
               'P21', 'P22', 'P23', 'P28', 'S04', 'S05', 'S07'}


# ---------------------------------------------------------------- 입력
def load_sources():
    idx_path = SRC / 'korean_index.json'
    if not idx_path.exists():
        raise SystemExit('korean_index.json 이 없습니다 — Stellarium skycultures/korean 에서 받아 두세요')
    data = json.loads(idx_path.read_text(encoding='utf-8'))
    stars = {}
    for p in (D3_8, D3_6):
        for f in json.loads(p.read_text(encoding='utf-8'))['features']:
            ra, dec = f['geometry']['coordinates']
            stars[int(f['id'])] = (float(ra) % 360, float(dec), float(f['properties']['mag']))
    hyg = {}
    with open(HYG, encoding='utf-8', newline='') as f:
        for row in csv.DictReader(f):
            if not row.get('hip'):
                continue
            hip = int(row['hip'])
            if hip in hyg:
                continue
            hyg[hip] = (float(row['ra']), float(row['dec']), float(row['mag']), row['con'] or '')
    # DSO:M31 같은 항목(플레이아데스·안드로메다은하)은 전체 도감 좌표를 씁니다
    dso = {}
    cat_path = BASE / 'data-catalog.js'
    if cat_path.exists():
        txt = cat_path.read_text(encoding='utf-8')
        mm = re.search(r'window\.SPACE_CATALOG = (\{.*\});', txt, re.S)
        if mm:
            for it in json.loads(mm.group(1)).get('items', []):
                if it.get('ra') in (None, '') or it.get('dec') in (None, ''):
                    continue
                dso[it['i']] = (float(it['ra']), float(it['dec']), float(it.get('m') or 6))
    # 우리 data.js 별 이름 (좌표로 짝지음) — 대표 별 이름 표시용
    ours = []
    m = re.search(r'const stars = \[(.*?)\n  \];', DATA_JS.read_text(encoding='utf-8'), re.S)
    if m:
        for nm, rah, dec in re.findall(r"\['((?:[^'\\]|\\.)+)',\s*([-\d.]+),\s*([-\d.]+)", m.group(1)):
            ours.append((nm.replace("\\'", "'"), float(rah) * 15.0, float(dec)))
    return data, stars, hyg, ours, dso


def nearest_our_star(ra, dec, ours, limit=0.05):
    best, bd = None, 9e9
    for nm, ora, odec in ours:
        dra = abs(((ora - ra + 540) % 360) - 180) * math.cos(math.radians(dec))
        d = math.hypot(dra, odec - dec)
        if d < bd:
            best, bd = nm, d
    return best if bd <= limit else None


def ang_sep(ra1, dec1, ra2, dec2):
    a1, d1, a2, d2 = map(math.radians, (ra1, dec1, ra2, dec2))
    return math.degrees(math.acos(max(-1, min(1, math.sin(d1) * math.sin(d2) +
                                               math.cos(d1) * math.cos(d2) * math.cos(a1 - a2)))))


def best_month(raH):
    m = round(3 + (raH - 10) / 2.0)
    return ((m - 1) % 12) + 1


def season_of(month):
    return '봄' if 3 <= month <= 5 else '여름' if 6 <= month <= 8 else '가을' if 9 <= month <= 11 else '겨울'


def fmt_ra(ra_deg):
    h = (ra_deg % 360) / 15.0
    hh = int(h)
    mm = int(round((h - hh) * 60))
    if mm == 60:
        hh, mm = (hh + 1) % 24, 0
    return '%02dh %02dm' % (hh, mm)


def fmt_dec(dec):
    s = '+' if dec >= 0 else '−'
    a = abs(dec)
    dd = int(a)
    mm = int(round((a - dd) * 60))
    if mm == 60:
        dd, mm = dd + 1, 0
    return '%s%d° %02d′' % (s, dd, mm)


# ---------------------------------------------------------------- 빌드
def build():
    data, d3, hyg, ours, dso = load_sources()
    cons_src = data['constellations']
    log = []
    log.append('원본: Stellarium skycultures/korean/index.json — 성좌 %d개' % len(cons_src))

    # 동양 별자리 별 목록 — 쓰이는 HIP 전부
    used = []
    seen = set()
    for c in cons_src:
        for line in c.get('lines', []):
            for h in line:
                if h not in seen:
                    seen.add(h)
                    used.append(h)
    coords, missing, src_count = {}, [], {'d3': 0, 'hyg': 0, 'dso': 0}
    for h in used:
        if isinstance(h, str) and h.startswith('DSO:'):
            # 성단·은하를 성좌의 「별」로 쓰는 전통 표기 (예: 23B 적시 = 프레세페)
            key = h.split(':', 1)[1]
            if key in dso:
                coords[h] = dso[key]
                src_count['dso'] += 1
            else:
                missing.append(h)
            continue
        if h in d3:
            ra, dec, mag = d3[h]
            src_count['d3'] += 1
        elif h in hyg:
            ra, dec, mag, _ = hyg[h]
            src_count['hyg'] += 1
        else:
            missing.append(h)
            continue
        coords[h] = (ra, dec, mag)
    log.append('쓰인 별·천체 %d개 — 좌표 확인 %d (d3 %d · HYG %d · DSO %d) · 좌표 없음 %d'
               % (len(used), len(coords), src_count['d3'], src_count['hyg'], src_count['dso'], len(missing)))
    if missing:
        log.append('좌표를 찾지 못한 HIP: %s' % missing)

    order = [h for h in used if h in coords]
    index = {h: i for i, h in enumerate(order)}
    star_names = {}
    for h in order:
        if isinstance(h, str):
            star_names[h] = {'M31': '안드로메다은하', 'M44': '프레세페성단', 'M7': '프톨레마이오스성단'}.get(h.split(':', 1)[1], '')
        else:
            star_names[h] = nearest_our_star(coords[h][0], coords[h][1], ours) or ''
    stars = [[h, round(coords[h][0], 4), round(coords[h][1], 4), round(coords[h][2], 2), star_names[h]] for h in order]

    # 서양 별자리 메타 (이름·중심)
    dcon = {}
    m = re.search(r'const constellations = \[(.*?)\n  \];', DATA_JS.read_text(encoding='utf-8'), re.S)
    if m:
        for blk in re.findall(r"\{ name: '([^']+)', en: '([^']+)', abbr: '([^']+)'.*?raH: ([-\d.]+), decD: ([-\d.]+)", m.group(1), re.S):
            dcon[blk[2]] = {'ko': blk[0], 'en': blk[1], 'ra': float(blk[3]) * 15, 'dec': float(blk[4])}

    out, dropped_lines, point_only = [], 0, 0
    used_ids = set()      # v3.142 — 성좌 id 가 겹치면(예: H19 女牀·宗大夫) 뒤엣것에 b 를 붙입니다.
    for c in cons_src:
        cid = c['id'].split()[-1]
        if cid in used_ids:
            k = 2
            while cid + chr(ord('a') + k - 1) in used_ids:
                k += 1
            cid = cid + chr(ord('a') + k - 1)
        used_ids.add(cid)
        native = c['common_name']['native']
        ko, hanja = native, ''
        if native.endswith(')'):
            depth, cut = 0, -1
            for i in range(len(native) - 1, -1, -1):
                if native[i] == ')':
                    depth += 1
                elif native[i] == '(':
                    depth -= 1
                    if depth == 0:
                        cut = i
                        break
            if cut > 0:
                ko, hanja = native[:cut].strip(), native[cut + 1:-1].strip()
        en = c['common_name'].get('english', '')
        g = group_of(cid)
        polys, pts, kept, lost = [], [], 0, 0
        for line in c.get('lines', []):
            run = []
            for h in line:
                if h in index:
                    run.append(index[h])
                else:
                    lost += 1
                    if len(run) >= 1:
                        polys.append(run)
                    run = []
            if run:
                polys.append(run)
        # 연속 2개 미만인 조각은 점(이름 자리)으로만 남깁니다
        clean = []
        for run in polys:
            if len(run) >= 2:
                clean.append(run)
                kept += len(run)
                pts.extend(run)
            else:
                pts.extend(run)
        if not clean and not pts:
            # 십이국(十二國)처럼 연결선 없이 이름 자리만 있는 성좌 — 원본 label_positions 를 씁니다
            lp = (c.get('label_positions') or [None])[0]
            if lp:
                lra, ldec = float(lp[0]) * 15.0 % 360, float(lp[1])
                month = best_month(lra / 15.0)
                out.append({'i': cid, 'n': ko, 'h': hanja, 'e': en, 'g': g, 'p': [],
                            'm': 0, 'ra': round(lra, 2), 'dec': round(ldec, 2),
                            'b': '', 'bm': None, 'w': '', 'mo': month,
                            'r': 1 if cid in MAJOR_RANK1 else (2 if cid in MAJOR_RANK2 else 3),
                            'd': NOTES[cid]})
                log.append('  · %s %s — 연결선 없이 이름 자리만 (적경 %.2f°, 적위 %.2f°)' % (cid, native, lra, ldec))
                continue
            dropped_lines += 1
            log.append('  ! 좌표도 이름 자리도 없어 뺀 성좌: %s %s' % (cid, native))
            continue
        if not clean:
            point_only += 1
        # 중심 = 별들의 구면 평균
        vx = vy = vz = 0.0
        for i in pts:
            ra, dec = math.radians(stars[i][1]), math.radians(stars[i][2])
            vx += math.cos(dec) * math.cos(ra)
            vy += math.cos(dec) * math.sin(ra)
            vz += math.sin(dec)
        n = len(pts) or 1
        cra = math.degrees(math.atan2(vy, vx)) % 360
        cdec = math.degrees(math.asin(max(-1, min(1, vz / math.sqrt(vx * vx + vy * vy + vz * vz)))))
        # 가장 밝은 별
        bright, bmag = '', 99
        for i in pts:
            if stars[i][3] < bmag:
                bmag = stars[i][3]
                sid = stars[i][0]
                if isinstance(sid, str):
                    bright = {'M31': '안드로메다은하(M31)', 'M44': '프레세페성단(M44)', 'M7': '프톨레마이오스성단(M7)'}.get(sid, sid)
                else:
                    bright = nearest_our_star(stars[i][1], stars[i][2], ours) or 'HIP %d' % sid
        # 서양 대응 — HYG con 다수결, 없으면 우리 별자리 중심 최근접
        votes = {}
        for i in pts:
            sid = stars[i][0]
            con = '' if isinstance(sid, str) else hyg.get(sid, (0, 0, 0, ''))[3]
            if con:
                votes[con] = votes.get(con, 0) + 1
        west = ''
        if votes:
            west = max(votes.items(), key=lambda kv: kv[1])[0]
        if west not in dcon and dcon:
            west = min(dcon, key=lambda ab: ang_sep(cra, cdec, dcon[ab]['ra'], dcon[ab]['dec']))
        rah = cra / 15.0
        month = best_month(rah)
        rank = 1 if cid in MAJOR_RANK1 else (2 if cid in MAJOR_RANK2 else 3)
        item = {
            'i': cid, 'n': ko, 'h': hanja, 'e': en, 'g': g, 'p': clean,
            'm': len(set(pts)), 'ra': round(cra, 2), 'dec': round(cdec, 2),
            'b': bright, 'bm': round(bmag, 2) if bmag < 99 else None,
            'w': west, 'mo': month, 'r': rank,
        }
        if cid not in NOTES:
            raise SystemExit('유래가 없는 성좌: %s %s — tools/east_notes.py 에 적어 주세요' % (cid, native))
        item['d'] = NOTES[cid]
        out.append(item)
        if lost:
            log.append('  · %s %s — 좌표 없는 HIP %d개 선분 제외' % (cid, native, lost))

    # 그룹 표시 이름
    groups = {}
    for code, (ko, hj, en, kind) in GROUPS.items():
        groups[code] = {'ko': ko, 'hj': hj, 'en': en, 'kind': kind}
    for i, (ko, hj, en, dirn) in enumerate(MANSIONS):
        groups['m%02d' % (i + 1)] = {'ko': ko + '수', 'hj': hj + '宿', 'en': en,
                                    'kind': '28수', 'dir': dirn, 'dirHj': DIR_HANJA[dirn], 'no': i + 1}

    meta = {
        'v': VERSION,
        'src': 'Stellarium skycultures/korean (천상열차분야지도 · 1396)',
        'license': 'Stellarium skyculture data — GPL-2.0-or-later, 원본 별자리 이름·연결선',
        'cons': len(out), 'stars': len(stars),
        'segs': sum(len(p) - 1 for c in out for p in c['p']),
        'points': point_only, 'dropped': dropped_lines,
        'matched': sum(1 for h in used if h in coords), 'unmatched': len(missing),
    }
    log.insert(1, '성좌 %d개 · 별 %d개 · 선분 %d개 (점만 있는 성좌 %d)' % (
        len(out), len(stars), meta['segs'], point_only))
    log.insert(2, '서양 대응 별자리: %d개 성좌에 기록' % sum(1 for c in out if c['w']))

    js = ['/* 자동 생성: tools/gen_eastern_data.py — 손으로 고치지 마세요.',
          '   동양(천상열차분야지도) 별자리 — Stellarium skycultures/korean 을 그대로 옮기고',
          '   HIP 좌표는 우리 성도와 같은 d3-celestial(J2000) / HYG v4.1 을 씁니다.',
          '   stars: [HIP, 적경(도), 적위(도), 등급] · cons.p: 별 index 폴리라인 ·',
          '   g: 소속(jami·taemi·cheonsi·m01~m28) · w: 대응 IAU 약자 · r: 중요도(1~3) */',
          'window.SKY_EASTERN = ' + json.dumps({'meta': meta, 'groups': groups, 'stars': stars, 'cons': out},
                                               ensure_ascii=False, separators=(',', ':')) + ';',
          '']
    OUT_JS.write_text('\n'.join(js), encoding='utf-8')
    LOG.parent.mkdir(parents=True, exist_ok=True)
    LOG.write_text('\n'.join(log) + '\n', encoding='utf-8')

    print('data-eastern.js  %.1f KB' % (OUT_JS.stat().st_size / 1024))
    print('  성좌 %d · 별 %d · 선분 %d · 점만 %d · 좌표없음 %d' % (
        len(out), len(stars), meta['segs'], point_only, len(missing)))
    print('  서양 대응 있음 %d / %d' % (sum(1 for c in out if c['w']), len(out)))
    print('  로그:', LOG)
    # 콘솔에 소속 분포
    from collections import Counter
    print('  소속 분포:', dict(Counter(c['g'][0] for c in out)))
    print('  등급 분포:', dict(Counter(c['r'] for c in out)))


if __name__ == '__main__':
    build()
