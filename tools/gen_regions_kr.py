#!/usr/bin/env python3
"""전국 시·도 → 시·군·구 2단계 지역 데이터(regions-kr.js) 생성기.

원본
  tools/regions_src.json   Wikidata(2026-11 기준)에서 받은 기초자치단체 목록
                           (QLever SPARQL: 대한민국 하위 2단계 행정구역, 좌표·인구)
  - 2026-07-01 시행 행정구역을 반영합니다:
      · 전남광주통합특별시(광주광역시 + 전라남도 통합) — 5개 자치구 + 22개 시·군
      · 인천광역시 2군 9구 (제물포구·영종구·서해구·검단구 신설)
  - 폐지된 행정구역(청원군, 남제주군·북제주군, 인천 중구·동구·서구)은 제외합니다.

Bortle 등급
  실제 광공해 측정값이 아니라, 시·군·구 인구와 인구가 많은 도시까지의 거리로
  하늘 밝기를 근사한 **추정치**입니다. 사이트의 기존 관측지 46곳(도시 26 + 명소 20)이
  쓰던 Bortle 값을 기준으로 회귀해 눈금을 맞췄습니다(평균 오차 약 0.5등급).
"""
import json, math, os, pathlib

BASE = pathlib.Path(__file__).resolve().parent.parent
SRC = pathlib.Path(__file__).resolve().parent / 'regions_src.json'
OUT = BASE / 'regions-kr.js'

# 시·도 (2026-11 기준 16개) — id, 표시 이름, 짧은 이름, 대표 좌표
PROVINCES = [
    ('seoul',      '서울특별시',          '서울',   37.5665, 126.9780),
    ('busan',      '부산광역시',          '부산',   35.1796, 129.0756),
    ('daegu',      '대구광역시',          '대구',   35.8714, 128.6014),
    ('incheon',    '인천광역시',          '인천',   37.4563, 126.7052),
    ('daejeon',    '대전광역시',          '대전',   36.3504, 127.3845),
    ('ulsan',      '울산광역시',          '울산',   35.5384, 129.3114),
    ('sejong',     '세종특별자치시',      '세종',   36.4800, 127.2890),
    ('gyeonggi',   '경기도',              '경기',   37.2636, 127.0286),
    ('gangwon',    '강원특별자치도',      '강원',   37.8813, 127.7300),
    ('chungbuk',   '충청북도',            '충북',   36.6424, 127.4890),
    ('chungnam',   '충청남도',            '충남',   36.6583, 126.6728),
    ('jeonbuk',    '전북특별자치도',      '전북',   35.8242, 127.1480),
    ('jeonnam',    '전남광주통합특별시',  '광주·전남', 35.1595, 126.8526),
    ('gyeongbuk',  '경상북도',            '경북',   36.5684, 128.7294),
    ('gyeongnam',  '경상남도',            '경남',   35.2280, 128.6811),
    ('jeju',       '제주특별자치도',      '제주',   33.4996, 126.5312),
]
PROV_NAME = {p[1]: p for p in PROVINCES}
# Wikidata 부모 이름 → 위 id (별칭 포함)
PARENT_ALIAS = {
    '서울특별시': 'seoul', '부산광역시': 'busan', '대구광역시': 'daegu',
    '인천광역시': 'incheon', '대전광역시': 'daejeon', '울산광역시': 'ulsan',
    '경기도': 'gyeonggi', '강원특별자치도': 'gangwon', '충청북도': 'chungbuk',
    '충청남도': 'chungnam', '전북특별자치도': 'jeonbuk',
    '전남광주통합특별시': 'jeonnam', '경상북도': 'gyeongbuk',
    '경상남도': 'gyeongnam', '제주특별자치도': 'jeju',
}
# 제외: 폐지·중복·비행정 항목
DROP = {
    'incheon': {'중구', '동구', '서구', '황청포구'},
    'chungbuk': {'청원군'},
    'jeju': {'남제주군', '북제주군'},
    'gyeongnam': {'울산광역시'},
}
# 인구 보정(원본에 인구가 없는 곳) — 2026년 행정안전부 주민등록 기준 근사
POP_FIX = {
    ('incheon', '제물포구'): 100288, ('incheon', '영종구'): 126145,
    ('incheon', '서해구'): 405633, ('incheon', '검단구'): 229920,
    ('ulsan', '남구'): 320000, ('ulsan', '북구'): 220000, ('ulsan', '중구'): 210000,
    ('ulsan', '동구'): 160000, ('ulsan', '울주군'): 220000,
    ('daejeon', '서구'): 480000, ('daejeon', '유성구'): 350000,
    ('daejeon', '중구'): 230000, ('daejeon', '동구'): 220000, ('daejeon', '대덕구'): 170000,
    ('jeonnam', '동구'): 90000, ('jeonnam', '서구'): 280000, ('jeonnam', '남구'): 210000,
    ('jeonnam', '북구'): 430000, ('jeonnam', '광산구'): 400000,
    ('daegu', '중구'): 80000, ('daegu', '동구'): 340000, ('daegu', '서구'): 160000,
    ('daegu', '남구'): 140000, ('daegu', '북구'): 430000, ('daegu', '수성구'): 430000,
    ('daegu', '달서구'): 540000, ('daegu', '달성군'): 250000, ('daegu', '군위군'): 24000,
    ('busan', '해운대구'): 390000, ('busan', '부산진구'): 350000,
    ('busan', '사하구'): 300000, ('busan', '북구'): 280000,
}
# 원본에 없는 항목 보충 (좌표는 구청·시청 소재지)
EXTRA = {
    'incheon': [('영종구', 37.4906, 126.5539, 126145)],
    'sejong': [('세종특별자치시', 36.4800, 127.2890, 386000)],
}


def parse_point(s):
    """'POINT(126.978 37.5665)' → (lat, lon)"""
    body = s[s.find('(') + 1:s.find(')')]
    lon, lat = body.split()
    return float(lat), float(lon)


def hav_km(a1, o1, a2, o2):
    r = 6371.0
    p1, p2 = math.radians(a1), math.radians(a2)
    dp, dl = p2 - p1, math.radians(o2 - o1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def kind_of(name):
    if name.endswith('구'):
        return '구'
    if name.endswith('군'):
        return '군'
    if name.endswith('시'):
        return '시'
    return '시'


def main():
    src = json.load(open(SRC, encoding='utf-8'))
    rows = src['rows']

    # 부모·이름으로 묶고, 행정구역 유형이 있는 항목만 남깁니다.
    grouped = {}
    for r in rows:
        pid = PARENT_ALIAS.get(r.get('parent') or '')
        if not pid:
            continue
        name = r['label']
        if name in DROP.get(pid, ()):
            continue
        key = (pid, name)
        cur = grouped.get(key)
        pop = float(r['pop']) if r.get('pop') else None
        if cur is None:
            grouped[key] = {'name': name, 'coord': r['coord'], 'pop': pop,
                            'types': {r.get('type') or ''}}
        else:
            cur['types'].add(r.get('type') or '')
            if pop and not cur['pop']:
                cur['pop'] = pop

    GOOD = {'대한민국의 군', '대한민국의 시', '서울특별시의 구', '대한민국의 자치구',
            '부산광역시의 구', '인천광역시의 구', '대구광역시의 구', '광주광역시의 구',
            '대전광역시의 구', '울산광역시의 구', '2단계 행정 구역', '특례시', '대도시',
            '인구 10만 명 이상 도시', '행정시', '대한민국의 광역시'}
    districts = {}
    for (pid, name), r in grouped.items():
        if not (r['types'] & GOOD):
            continue
        lat, lon = parse_point(r['coord'])
        districts.setdefault(pid, []).append(
            {'name': name, 'lat': lat, 'lon': lon, 'pop': r['pop'] or 0})

    # 보충 항목
    for pid, extra in EXTRA.items():
        have = {d['name'] for d in districts.get(pid, [])}
        for name, lat, lon, pop in extra:
            if name not in have:
                districts.setdefault(pid, []).append({'name': name, 'lat': lat, 'lon': lon, 'pop': pop})

    for pid, items in districts.items():
        for d in items:
            fix = POP_FIX.get((pid, d['name']))
            if fix:
                d['pop'] = fix
            if not d['pop']:
                d['pop'] = 200000 if d['name'].endswith('구') else (
                    80000 if d['name'].endswith('시') else 25000)

    # ---------------------------------------------------------------- Bortle
    sources = []
    for pid, items in districts.items():
        for d in items:
            sources.append((d['lat'], d['lon'], float(d['pop'])))

    def glow(lat, lon):
        return sum(p / (hav_km(lat, lon, s[0], s[1]) + 9.0) ** 2.6 for s, p in
                   ((s, s[2]) for s in sources))

    # 기존 관측지 46곳의 Bortle 값을 기준으로 눈금을 맞춥니다.
    ref = src.get('reference', [])
    xs, ys = [], []
    for r in ref:
        xs.append(math.log10(max(glow(r['lat'], r['lon']), 1e-9)))
        ys.append(float(r['bortle']))
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    intercept = my - slope * mx

    def bortle_at(lat, lon):
        v = intercept + slope * math.log10(max(glow(lat, lon), 1e-9))
        return int(max(2, min(9, round(v))))

    # ------------------------------------------------------------- 조립·정렬
    provinces = []
    for pid, name, short, plat, plon in PROVINCES:
        items = districts.get(pid, [])
        order = {'시': 1, '군': 2, '구': 3}
        items.sort(key=lambda d: (order[kind_of(d['name'])], d['name']))
        out = []
        for d in items:
            out.append({
                'name': d['name'],
                'lat': round(d['lat'], 4),
                'lon': round(d['lon'], 4),
                'bortle': bortle_at(d['lat'], d['lon']),
                'kind': kind_of(d['name']),
                'pop': int(d['pop']),
            })
        provinces.append({
            'id': pid, 'name': name, 'short': short,
            'lat': round(plat, 4), 'lon': round(plon, 4),
            'bortle': bortle_at(plat, plon),
            'districts': out,
        })

    total = sum(len(p['districts']) for p in provinces)
    payload = {
        'meta': {
            'updated': '2026-11-27',
            'provinces': len(provinces),
            'districts': total,
            'source': 'Wikidata 행정구역(2026-11) · 2026-07-01 시행 기준',
            'note': 'Bortle는 인구·도시 거리 기반 추정치입니다 (관측지 46곳 기준 보정).',
        },
        'provinces': provinces,
    }
    js = ('/* 자동 생성 — tools/gen_regions_kr.py (직접 고치지 마세요) */\n'
          'window.KR_REGIONS = ' + json.dumps(payload, ensure_ascii=False, separators=(',', ':')) + ';\n')
    open(OUT, 'w', encoding='utf-8').write(js)
    print('regions-kr.js:', round(len(js.encode()) / 1024, 1), 'KB ·',
          len(provinces), '개 시·도 ·', total, '개 시·군·구')
    for p in provinces:
        print('  %-16s %3d  Bortle %d' % (p['name'], len(p['districts']), p['bortle']))


if __name__ == '__main__':
    main()
