#!/usr/bin/env python3
"""하늘 전체 도감 확장 데이터 생성기 (2026-11-27)

원본(추측·창작 없음):
  downloads/space-archive/data/catalogs/OpenNGC-NGC.csv   (OpenNGC, CC BY-SA 4.0)
  downloads/space-archive/data/catalogs/OpenNGC-addendum.csv
  downloads/space-archive/data/catalogs/HYG-hygdata_v41.csv (HYG v4.1, CC BY-SA 2.5)
  downloads/space-archive/data/nasa/exoplanets-recent.csv   (NASA/IPAC 확정 외계행성)
  downloads/space-archive/data/nasa/exoplanets-hosts-ra-dec.csv (모항성 좌표, 2026-11-27 조회)

출력:
  assets/data/catalog/manifest.json   전체 목록·청크 정보
  assets/data/catalog/index.json      검색·필터·정렬용 압축 색인 (지연 로딩)
  assets/data/catalog/cNN.json        상세 정보 청크 (800개씩)
"""
import csv, json, math, os, re, sys, pathlib

BASE = pathlib.Path(__file__).resolve().parent.parent
ARCH = BASE.parent / 'downloads' / 'space-archive' / 'data'
OUT = BASE / 'assets' / 'data' / 'catalog'
CHUNK = 800

TYPE_MAP = {
    'G': 'G', 'GPair': 'GPair', 'GTrpl': 'GTrpl', 'GGroup': 'GGroup',
    'OCl': 'OCl', 'GCl': 'GCl', 'PN': 'PN', 'Neb': 'Neb', 'EmN': 'EmN',
    'RfN': 'RfN', 'HII': 'HII', 'SNR': 'SNR', 'Cl+N': 'Cl+N', 'DrkN': 'DrkN',
    '*Ass': '*Ass', '*': 'star', '**': 'dstar', 'Nova': 'star', 'Other': 'Other',
}
SKIP = {'Dup', 'NonEx'}

TYPE_DESC = {
    'G': '은하', 'GPair': '은하쌍', 'GTrpl': '은하삼중', 'GGroup': '은하군',
    'OCl': '산개성단', 'GCl': '구상성단', 'PN': '행성상성운', 'Neb': '성운',
    'EmN': '방출성운', 'RfN': '반사성운', 'HII': '전리수소영역', 'SNR': '초신성잔해',
    'Cl+N': '성단과 성운', 'DrkN': '암흑성운', '*Ass': '성협', 'star': '항성',
    'dstar': '이중성', 'Other': '기타 천체', 'exo': '외계행성계',
}
CON_KO = {
    'And': '안드로메다', 'Ant': '공기펌프', 'Aps': '극락조', 'Aqr': '물병', 'Aql': '독수리',
    'Ara': '제단', 'Ari': '양', 'Aur': '마차부', 'Boo': '목동', 'Cae': '조각칼',
    'Cam': '기린', 'Cnc': '게', 'CVn': '사냥개', 'CMa': '큰개', 'CMi': '작은개',
    'Cap': '염소', 'Car': '용골', 'Cas': '카시오페이아', 'Cen': '켄타우루스', 'Cep': '케페우스',
    'Cet': '고래', 'Cha': '카멜레온', 'Cir': '컴퍼스', 'Col': '비둘기', 'Com': '머리털',
    'CrA': '남쪽왕관', 'CrB': '북쪽왕관', 'Crv': '까마귀', 'Crt': '컵', 'Cru': '남십자',
    'Cyg': '백조', 'Del': '돌고래', 'Dor': '황새치', 'Dra': '용', 'Equ': '조랑말',
    'Eri': '에리다누스', 'For': '화학로', 'Gem': '쌍둥이', 'Gru': '두루미', 'Her': '헤르쿨레스',
    'Hor': '시계', 'Hya': '바다뱀', 'Hyi': '물뱀', 'Ind': '인디언', 'Lac': '도마뱀',
    'Leo': '사자', 'LMi': '작은사자', 'Lep': '토끼', 'Lib': '천칭', 'Lup': '늑대',
    'Lyn': '살쾡이', 'Lyr': '거문고', 'Men': '테이블산', 'Mic': '현미경', 'Mon': '외뿔소',
    'Mus': '파리', 'Nor': '직각자', 'Oct': '팔분의', 'Oph': '뱀주인', 'Ori': '오리온',
    'Pav': '공작', 'Peg': '페가수스', 'Per': '페르세우스', 'Phe': '불사조', 'Pic': '화가',
    'Psc': '물고기', 'PsA': '남쪽물고기', 'Pup': '고물', 'Pyx': '나침반', 'Ret': '그물',
    'Sge': '화살', 'Sgr': '궁수', 'Sco': '전갈', 'Scl': '조각가', 'Sct': '방패',
    'Ser': '뱀', 'Sex': '육분의', 'Tau': '황소', 'Tel': '망원경', 'Tri': '삼각형',
    'TrA': '남쪽삼각형', 'Tuc': '큰부리새', 'UMa': '큰곰', 'UMi': '작은곰', 'Vel': '돛',
    'Vir': '처녀', 'Vol': '날치', 'Vul': '여우', 'Se1': '뱀꼬리', 'Se2': '뱀머리',
}


def con_name(con):
    if not con:
        return ''
    ko = CON_KO.get(con)
    return (ko + '자리') if ko else (con + '자리')


TYPE_NOTE = {
    'G': '수백억 개의 별이 모인 거대한 별의 도시입니다.',
    'GPair': '중력으로 묶여 서로를 도는 두 은하입니다.',
    'GTrpl': '세 은하가 중력으로 묶인 작은 무리입니다.',
    'GGroup': '여러 은하가 모인 은하군입니다.',
    'OCl': '같은 가스 구름에서 태어난 젊은 별들이 느슨하게 모여 있습니다.',
    'GCl': '수십만 개의 늙은 별이 공 모양으로 빽빽하게 모여 있습니다.',
    'PN': '태양 같은 별이 생애 끝에 뿜어낸 가스 껍질입니다.',
    'Neb': '가스와 먼지가 모여 별이 태어나거나 별이 죽은 흔적을 보여 줍니다.',
    'EmN': '뜨거운 별의 빛을 받아 스스로 빛나는 가스 구름입니다.',
    'RfN': '근처 별의 빛을 반사해 푸르게 보이는 먼지 구름입니다.',
    'HII': '뜨거운 젊은 별이 수소를 이온화해 붉게 빛나는 별의 요람입니다.',
    'SNR': '별이 폭발하고 남은 가스가 수천 년에 걸쳐 퍼지는 중입니다.',
    'Cl+N': '성단과 그 주변 성운이 한자리에 겹친 천체입니다.',
    'DrkN': '뒤쪽 별빛을 가로막아 검게 보이는 차가운 먼지 구름입니다.',
    '*Ass': '중력으로 묶이지 않은 채 같은 곳을 함께 움직이는 젊은 별들의 무리입니다.',
    'star': '스스로 빛을 내는 별입니다.',
    'dstar': '두 별이 서로를 도는 쌍성계입니다.',
    'Other': '여러 천체가 겹쳐 보이거나 분류가 특이한 대상입니다.',
}


def ra_to_deg(s):
    s = (s or '').strip()
    m = re.match(r'(\d{1,2}):(\d{1,2}):(\d{1,2}(?:\.\d+)?)', s)
    if not m:
        return None
    h, mi, se = float(m.group(1)), float(m.group(2)), float(m.group(3))
    return round((h + mi / 60 + se / 3600) * 15, 4)


def dec_to_deg(s):
    s = (s or '').strip()
    m = re.match(r'([+-]?)(\d{1,2}):(\d{1,2}):(\d{1,2}(?:\.\d+)?)', s)
    if not m:
        return None
    sign = -1 if m.group(1) == '-' else 1
    d, mi, se = float(m.group(2)), float(m.group(3)), float(m.group(4))
    return round(sign * (d + mi / 60 + se / 3600), 4)


def num(s):
    try:
        v = float(s)
        return v
    except (TypeError, ValueError):
        return None


def fmt_size(arcmin):
    if arcmin is None:
        return ''
    if arcmin >= 60:
        return '%.1f°' % (arcmin / 60)
    if arcmin >= 10:
        return '%d′' % round(arcmin)
    return '%.1f′' % arcmin


def fmt_ly(ly):
    if ly is None:
        return ''
    if ly >= 1e8:
        return '%.1f억 광년' % (ly / 1e8)
    if ly >= 1e4:
        return '%s만 광년' % format(int(round(ly / 1e4)), ',')
    return '%s광년' % format(int(round(ly)), ',')


def clean_name(s):
    return re.sub(r'\s+', ' ', (s or '').strip())


def openngc_rows():
    rows = []
    for fn in ('OpenNGC-NGC.csv', 'OpenNGC-addendum.csv'):
        p = ARCH / 'catalogs' / fn
        with open(p, encoding='utf-8', newline='') as f:
            for r in csv.DictReader(f, delimiter=';'):
                rows.append(r)
    return rows


def make_openngc_objects():
    out = []
    for r in openngc_rows():
        raw_type = (r.get('Type') or '').strip()
        if raw_type in SKIP:
            continue
        t = TYPE_MAP.get(raw_type)
        if not t:
            continue
        name = clean_name(r.get('Name'))
        if not name:
            continue
        ra = ra_to_deg(r.get('RA'))
        dec = dec_to_deg(r.get('Dec'))
        if ra is None or dec is None:
            continue
        m = num(r.get('V-Mag'))
        if m is None:
            m = num(r.get('B-Mag'))
        if m is not None and (m <= 0 or m > 40):
            m = None
        size = num(r.get('MajAx'))
        if size is not None and (size <= 0 or size > 1000):
            size = None
        con = clean_name(r.get('Const')) or None
        mess = (r.get('M') or '').strip()
        M = None
        if mess:
            try:
                M = 'M%d' % int(float(mess))
            except ValueError:
                M = None
        ident = M if M else name
        # 별(항성) 이름은 OpenNGC에서 NGC 번호로만 남으므로 중복을 피하려고 id를 그대로 씁니다.
        common = clean_name((r.get('Common names') or '').split(',')[0])
        d = None
        de = 0
        z = num(r.get('Redshift'))
        if z is not None and z > 0.0005:
            d = z * 299792.458 / 70.0 * 3.2616e6
            de = 1
        out.append({
            'i': ident, 'ko': None, 'en': (common or name) if common else None,
            't': t, 'ra': ra, 'dec': dec, 'm': None if m is None else round(m, 2),
            'c': con, 's': None if size is None else round(size, 1),
            'M': M, 'd': None if d is None else int(round(d)), 'de': de,
            'src': 'openngc',
        })
    return out


def make_stars():
    p = ARCH / 'catalogs' / 'HYG-hygdata_v41.csv'
    out = []
    with open(p, encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            if r.get('id') == '0':
                continue
            mag = num(r.get('mag'))
            if mag is None or mag > 6.0:
                continue
            dist = num(r.get('dist'))
            if not dist or dist <= 0 or dist > 3000:
                continue
            ra = num(r.get('ra'))
            dec = num(r.get('dec'))
            if ra is None or dec is None:
                continue
            proper = clean_name(r.get('proper'))
            bayer = clean_name(r.get('bayer'))
            hip = clean_name(r.get('hip'))
            hd = clean_name(r.get('hd'))
            con = clean_name(r.get('con')) or None
            if proper:
                ident = '별 ' + proper
                en = proper
            elif bayer and con:
                ident = '별 %s %s' % (bayer, con)
                en = '%s %s' % (bayer, con)
            elif hip:
                ident = 'HIP %s' % hip
                en = 'HIP %s' % hip
            elif hd:
                ident = 'HD %s' % hd
                en = 'HD %s' % hd
            else:
                continue
            spect = clean_name(r.get('spect'))
            ly = dist * 3.26156
            out.append({
                'i': ident, 'ko': None, 'en': en, 't': 'star',
                'ra': round(ra * 15, 4), 'dec': round(dec, 4),
                'm': round(mag, 2), 'c': con, 's': None,
                'M': None, 'd': int(round(ly)), 'de': 0,
                'spect': spect or None, 'src': 'hyg',
            })
    return out


def make_exoplanet_hosts():
    planets = {}
    with open(ARCH / 'nasa' / 'exoplanets-recent.csv', encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            host = (r.get('hostname') or '').strip()
            if not host:
                continue
            planets.setdefault(host, []).append(r)
    out = []
    with open(ARCH / 'nasa' / 'exoplanets-hosts-ra-dec.csv', encoding='utf-8', newline='') as f:
        seen = set()
        for r in csv.DictReader(f):
            host = (r.get('hostname') or '').strip()
            if not host or host in seen:
                continue
            seen.add(host)
            ra, dec = num(r.get('ra')), num(r.get('dec'))
            if ra is None or dec is None:
                continue
            pcs = num(r.get('sy_dist'))
            ly = pcs * 3.26156 if pcs else None
            plist = planets.get(host, [])
            out.append({
                'i': host, 'ko': None, 'en': host, 't': 'exo',
                'ra': round(ra, 4), 'dec': round(dec, 4), 'm': None,
                'c': None, 's': None, 'M': None,
                'd': None if ly is None else int(round(ly)), 'de': 0,
                'npl': len(plist) or None, 'src': 'exo',
            })
    return out


def build():
    objs = make_openngc_objects()
    stars = make_stars()
    exo = make_exoplanet_hosts()

    # 같은 위치(5″ 격자)에 있는 항성·외계행성계는 한 번만 담습니다.
    def gridkey(o):
        return (round(o['ra'] * 720), round(o['dec'] * 720))

    seen_ids = set()
    seen_pos = {}
    merged = []

    def add(o, allow_pos=True):
        if o['i'] in seen_ids:
            return False
        if allow_pos:
            k = gridkey(o)
            if k in seen_pos:
                return False
            seen_pos[k] = o['i']
        seen_ids.add(o['i'])
        merged.append(o)
        return True

    # 밝고 유명한 순으로 앞 청크에 오도록 정렬합니다.
    def rank(o):
        if o.get('M'):
            return (0, 0, 0)
        if o['t'] in ('exo',):
            return (3, 0, 0)
        if o['t'] == 'star':
            return (2, o['m'] if o['m'] is not None else 99, 0)
        return (1, o['m'] if o['m'] is not None else 99, 0)

    objs.sort(key=lambda o: (rank(o), o['i']))
    for o in objs:
        add(o, allow_pos=False)
    stars.sort(key=lambda o: (o['m'], o['d'] or 99999))
    for o in stars:
        add(o)
    exo.sort(key=lambda o: (-(o['npl'] or 0), o['i']))
    for o in exo:
        add(o)

    # 정렬: 메시에 → 밝은 심우주 → 항성 → 외계행성계 (각 그룹 안은 밝기/이름)
    merged.sort(key=lambda o: (rank(o), o['m'] if o['m'] is not None else 99, o['i']))

    # 설명문 생성 (실제 필드에서만)
    for o in merged:
        parts = []
        con = con_name(o['c'])
        if o['t'] == 'exo':
            n = o.get('npl')
            s = '외계행성 %d개를 거느린 별' % n if n and n > 1 else '외계행성이 확인된 별'
            if o.get('d'):
                s += '. 지구에서 약 %s' % fmt_ly(o['d'])
            parts.append(s + '입니다. NASA 외계행성 아카이브의 확정 행성 목록에서 좌표를 가져왔습니다.')
        elif o['t'] == 'star':
            s = (con + ' 방향의 항성') if con else '항성'
            if o.get('spect'):
                s += ', 분광형 %s' % o['spect']
            if o['m'] is not None:
                s += ', 겉보기 등급 %.2f등' % o['m']
            if o.get('d'):
                s += '. 지구에서 약 %s' % fmt_ly(o['d'])
            parts.append(s + '입니다. HYG 항성 목록(6등급보다 밝은 별)에서 가져왔습니다.')
        else:
            s = (con + ' 방향의 ' if con else '') + TYPE_DESC.get(o['t'], '천체')
            if o.get('en'):
                s += ' (%s)' % o['en']
            if o['m'] is not None:
                s += ', 겉보기 등급 %.2f등' % o['m']
            if o.get('s'):
                s += ', 겉보기 크기 %s' % fmt_size(o['s'])
            if o.get('d'):
                s += '. 적색편이로 계산한 거리는 약 %s(추정)' % fmt_ly(o['d'])
            parts.append(s + '. ' + TYPE_NOTE.get(o['t'], ''))
        o['x'] = ''.join(parts).strip()

    chunks = [merged[i:i + CHUNK] for i in range(0, len(merged), CHUNK)]
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob('c*.json'):
        old.unlink()

    manifest = {
        'version': '2026-11-27.1', 'total': len(merged), 'chunkSize': CHUNK,
        'chunks': [], 'sources': [
            'OpenNGC (CC BY-SA 4.0) — NGC/IC 전체',
            'HYG Database v4.1 (CC BY-SA 2.5) — 6등급보다 밝은 별',
            'NASA/IPAC 외계행성 아카이브 — 확정 행성 모항성 좌표',
        ],
    }
    rows = []
    for idx, ch in enumerate(chunks):
        fn = 'c%02d.json' % idx
        payload = {'n': len(ch), 'items': []}
        for o in ch:
            item = {'i': o['i']}
            if o.get('ko'):
                item['ko'] = o['ko']
            if o.get('en') and o['en'] != o['i']:
                item['en'] = o['en']
            item['t'] = o['t']
            item['ra'] = o['ra']
            item['dec'] = o['dec']
            if o['m'] is not None:
                item['m'] = o['m']
            if o.get('c'):
                item['c'] = o['c']
            if o.get('s'):
                item['s'] = o['s']
            if o.get('M'):
                item['M'] = o['M']
            if o.get('d'):
                item['d'] = o['d']
            if o.get('de'):
                item['de'] = 1
            if o.get('x'):
                item['x'] = o['x']
            payload['items'].append(item)
        (OUT / fn).write_text(json.dumps(payload, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
        manifest['chunks'].append({'file': fn, 'n': len(ch)})
        for o in ch:
            rows.append([o['i'], o['t'],
                         o['m'], o['c'],
                         o['s'], o['M'],
                         o['en'] if (o.get('en') and o['en'] != o['i']) else None])

    index = {'v': manifest['version'], 'n': len(merged), 'row': ['i', 't', 'm', 'c', 's', 'M', 'en'], 'items': rows}
    (OUT / 'index.json').write_text(json.dumps(index, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    (OUT / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding='utf-8')

    size_i = (OUT / 'index.json').stat().st_size
    size_c = sum((OUT / c['file']).stat().st_size for c in manifest['chunks'])
    print('objects', len(merged), 'chunks', len(chunks))
    print('index %.1f KB, chunks %.1f KB' % (size_i / 1024, size_c / 1024))
    print('stars', sum(1 for o in merged if o['t'] == 'star'),
          'exo', sum(1 for o in merged if o['t'] == 'exo'),
          'messier', sum(1 for o in merged if o.get('M')))


if __name__ == '__main__':
    build()
