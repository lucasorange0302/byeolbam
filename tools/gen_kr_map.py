#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""🗺️ 전국 관측 지수 지도 — 시·도 윤곽 자료 생성 (v3.143)

`kr-map-data.js` 를 만듭니다. 손으로 고치지 말고 이 스크립트를 다시 돌리세요.

자료
  · 시·도 경계(2013) — 통계청(KOSTAT) 기준 시·도 GeoJSON 을 단순화한 공개본
    (github.com/southkorea/southkorea-maps, `kostat/2013/json/skorea_provinces_geo_simple.json`)
  · 제주·울릉도는 그 자료에 그대로 들어 있고, 독도는 너무 작아 빠져 있어
    지도에서 점으로 따로 표시합니다(좌표 37.2425 / 131.8667 — 동도).
  · 바깥 지도 타일을 쓰지 않습니다 — 좌표(lon,lat)만 담아 두고 화면(SVG)에서
    메르카토르로 직접 투영합니다. 그래서 레드라이트·오프라인·단일 파일판에서도 같습니다.

단순화
  · Douglas–Peucker 0.012° (약 1.3 km) · 좌표 2자리(1.1 km) — 390px 폭 지도에서 0.1px
    차이라 눈에 띄지 않으면서 파일은 절반 아래로 줄어듭니다.
  · 점 6개 미만이거나 넓이 0.0012 deg² 미만인 섬은 뺍니다(지도에 점 하나로 찍히는 잔섬).
"""
import json
import math
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = pathlib.Path(__file__).resolve().parent / 'fixtures' / 'kr-provinces-2013.geojson'
OUT = ROOT / 'kr-map-data.js'

TOL = 0.012           # 도 단위 (약 1.3 km — 390px 지도에서 0.1px)
MIN_PTS = 6
MIN_AREA = 0.0012     # deg² (약 13 km²)

# 2013 시·도 코드 → 이 앱의 이름(짧은 이름은 지도 이름표)
NAMES = {
    '11': ('서울특별시', '서울'),
    '21': ('부산광역시', '부산'),
    '22': ('대구광역시', '대구'),
    '23': ('인천광역시', '인천'),
    '24': ('광주광역시', '광주'),
    '25': ('대전광역시', '대전'),
    '26': ('울산광역시', '울산'),
    '29': ('세종특별자치시', '세종'),
    '31': ('경기도', '경기'),
    '32': ('강원특별자치도', '강원'),
    '33': ('충청북도', '충북'),
    '34': ('충청남도', '충남'),
    '35': ('전북특별자치도', '전북'),
    '36': ('전라남도', '전남'),
    '37': ('경상북도', '경북'),
    '38': ('경상남도', '경남'),
    '39': ('제주특별자치도', '제주'),
}


def perp(p, a, b):
    ax, ay = a
    bx, by = b
    px, py = p
    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return math.hypot(px - ax, py - ay)
    t = ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def dp(points, tol):
    if len(points) < 3:
        return points
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        i, j = stack.pop()
        best, idx = -1.0, -1
        for k in range(i + 1, j):
            d = perp(points[k], points[i], points[j])
            if d > best:
                best, idx = d, k
        if best > tol and idx > 0:
            keep[idx] = True
            stack.append((i, idx))
            stack.append((idx, j))
    return [points[k] for k in range(len(points)) if keep[k]]


def area(ring):
    s = 0.0
    for i in range(len(ring) - 1):
        s += ring[i][0] * ring[i + 1][1] - ring[i + 1][0] * ring[i][1]
    return abs(s) / 2.0


def main():
    raw = json.loads(SRC.read_text(encoding='utf-8'))
    out = []
    total_in = total_out = 0
    for f in raw['features']:
        code = str(f['properties']['code'])
        name, short = NAMES[code]
        g = f['geometry']
        polys = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
        rings = []
        for poly in polys:
            ring = [(round(p[0], 2), round(p[1], 2)) for p in poly[0]]
            total_in += len(ring)
            if len(ring) < MIN_PTS or area(ring) < MIN_AREA:
                continue
            if len(ring) > 8:
                ring = dp(ring, TOL)
            # 2자리로 줄이면 이웃 점이 같아질 수 있습니다 — 붙은 점은 하나로
            dedup = [ring[0]]
            for q in ring[1:]:
                if q != dedup[-1]:
                    dedup.append(q)
            ring = dedup
            # 첫 점 == 끝 점(닫힌 고리) 유지
            if ring[0] != ring[-1]:
                ring.append(ring[0])
            if len(ring) < 3:
                continue
            rings.append([[x, y] for x, y in ring])
            total_out += len(ring)
        out.append({'code': code, 'name': name, 'short': short, 'polys': rings})

    body = json.dumps({'provinces': out}, ensure_ascii=False, separators=(',', ':'))
    text = (
        '/* 자동 생성 — tools/gen_kr_map.py (직접 고치지 마세요)\n'
        '   전국 관측 지수 지도(v3.143)의 시·도 윤곽. 좌표는 (경도, 위도) 도 단위이고,\n'
        '   화면에서 메르카토르로 투영합니다 — 바깥 지도 타일을 쓰지 않습니다.\n'
        '   출처: 통계청 2013 시·도 경계(단순화 공개본) · 울릉도 포함 · 독도는 점으로 따로. */\n'
        'window.KR_MAP = ' + body + ';\n')
    OUT.write_text(text, encoding='utf-8')
    print('provinces', len(out), '· points', total_in, '→', total_out,
          '·', round(len(text.encode('utf-8')) / 1024, 1), 'KB')


if __name__ == '__main__':
    main()
