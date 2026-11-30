#!/usr/bin/env python3
"""확장 성도(하이브리드 1단계) 데이터 생성기 — 로컬 수만 개 별 타일 (2026-11-28)

원본(추측·창작 없음):
  downloads/space-archive/data/catalogs/HYG-hygdata_v41.csv  (HYG v4.1, CC BY-SA 2.5)
    · ra/dec = J2000 적경(시)·적위(도), mag = 겉보기 등급, ci = B−V 색지수
    · comp == 1 (다중성 구성원의 중복 항목 제외), 태양(Sol) 제외

출력:
  assets/data/deep/manifest.json   타일 목록·경계·개수·총량 (지연 로딩 안내)
  assets/data/deep/d-RA-DEC.json   공간 타일 (적경 30° × 적위 15° = 144칸)
  assets/data/deep/names.json      이름 있는 확장 별 색인 (검색용)

타일 좌표 압축 형식:
  {"v":.., "ra0":.., "ra1":.., "dec0":.., "dec1":.., "n":N,
   "s":[[ra도, dec도, 등급, B−V, (이름), (카탈로그 번호)], ...]}

카탈로그 번호(2026-11-28 추가):
  이름(고유명·바이어/플램스티드)이 없는 별도 '확장 성도 별' 대신 실제 번호로 보여 줍니다.
  우선순위 — 고유명/bf 이름 > HIP > HD > HR > HYG id.
  타일에는 짧은 토큰으로 담고(H12345 / D123456 / R1234 / Y1234567), deep.js 가
  읽을 때 'HIP 12345' 처럼 펴서 s.name 에 넣습니다(타일 용량 절약).
"""
import csv
import json
import math
import pathlib

BASE = pathlib.Path(__file__).resolve().parent.parent
SRC = BASE.parent / 'downloads' / 'space-archive' / 'data' / 'catalogs' / 'HYG-hygdata_v41.csv'
OUT = BASE / 'assets' / 'data' / 'deep'

VERSION = '2026-11-28.1'
MAG_MIN = 5.0          # 이미 기본 성도(1,643개, ~5등급)에 있는 별은 뺍니다 — 겹쳐 그리지 않게
MAG_MAX = 12.0         # 12등급까지 ≈ 11만 7천 개 (확대할수록 단계적으로 보입니다)
DEC_BAND = 15          # 적위 15° 띠
RA_SECTOR = 30         # 적경 30° 칸 — 카탈로그 번호까지 담아도 한 칸이 가볍게(≤ 60KB)


def catalog_token(r):
    """실제 천문 카탈로그 번호 — HIP > HD > HR > HYG id 순서, 짧은 토큰으로.
    H12345 → HIP 12345 / D123456 → HD 123456 / R1234 → HR 1234 / Y1234567 → HYG 1234567"""
    for col, tag in (('hip', 'H'), ('hd', 'D'), ('hr', 'R')):
        v = (r.get(col) or '').strip()
        if v and v not in ('0',):
            try:
                return tag + str(int(float(v)))
            except ValueError:
                continue
    v = (r.get('id') or '').strip()
    if v:
        try:
            return 'Y' + str(int(float(v)))
        except ValueError:
            pass
    return ''


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    tiles = {}
    names = []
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
                ra = float(r['ra']) * 15.0          # HYG ra 는 '시간' 단위
                dec = float(r['dec'])
                mag = float(r['mag'])
            except (TypeError, ValueError):
                continue
            if mag <= MAG_MIN or mag > MAG_MAX:
                continue
            if not (-90.0 <= dec <= 90.0):
                continue
            ra %= 360.0
            try:
                ci = float(r['ci']) if r['ci'] not in ('', None) else None
            except ValueError:
                ci = None
            nm = ' '.join((r.get('proper') or '').split())
            bf = ' '.join((r.get('bf') or '').split())
            if not nm and bf:
                nm = bf
            con = (r.get('con') or '').strip()
            sa = int(ra // RA_SECTOR) % (360 // RA_SECTOR)
            db = int((dec + 90.0) // DEC_BAND)
            if db >= int(180 // DEC_BAND):
                db = int(180 // DEC_BAND) - 1
            key = 'd-%d-%d' % (sa, db)
            row = [round(ra, 3), round(dec, 3), round(mag, 2),
                   (round(ci, 2) if ci is not None else None)]
            if nm:
                row.append(nm)
                names.append({'n': nm, 'ra': round(ra, 3), 'dec': round(dec, 3),
                              'm': round(mag, 2), 'c': con, 'hip': (r.get('hip') or '').strip()})
            else:
                row.append('')          # 이름 자리 — 이름이 없으면 비웁니다(카탈로그 번호가 대신 표시)
            cat = catalog_token(r)
            if cat:
                row.append(cat)
            tiles.setdefault(key, []).append(row)
            total += 1

    manifest_tiles = []
    total_bytes = 0
    for key in sorted(tiles):
        sa, db = key.split('-')[1:]
        sa, db = int(sa), int(db)
        stars = sorted(tiles[key], key=lambda x: x[2])
        doc = {
            'v': VERSION,
            'ra0': sa * RA_SECTOR, 'ra1': (sa + 1) * RA_SECTOR,
            'dec0': db * DEC_BAND - 90, 'dec1': (db + 1) * DEC_BAND - 90,
            'n': len(stars),
            's': stars,
        }
        p = OUT / (key + '.json')
        txt = json.dumps(doc, ensure_ascii=False, separators=(',', ':'))
        p.write_text(txt, encoding='utf-8')
        size = p.stat().st_size
        total_bytes += size
        manifest_tiles.append({
            'k': key,
            'ra0': doc['ra0'], 'ra1': doc['ra1'],
            'd0': doc['dec0'], 'd1': doc['dec1'],
            'n': len(stars),
            'b': size,
        })
        tiles[key] = stars

    names.sort(key=lambda x: x['m'])
    npath = OUT / 'names.json'
    ndoc = {'v': VERSION, 'n': len(names), 'items': names}
    npath.write_text(json.dumps(ndoc, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')

    manifest = {
        'v': VERSION,
        'source': 'HYG Database v4.1 (astronexus) — CC BY-SA 2.5',
        'magMin': MAG_MIN, 'magMax': MAG_MAX,
        'count': total,
        'tileRa': RA_SECTOR, 'tileDec': DEC_BAND,
        'tiles': manifest_tiles,
        'names': len(names),
        'bytes': total_bytes + npath.stat().st_size,
    }
    (OUT / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding='utf-8')
    print('별 %d개 · 타일 %d개 · 이름 %d개 · %.1f KB'
          % (total, len(manifest_tiles), len(names), manifest['bytes'] / 1024))


if __name__ == '__main__':
    main()
