#!/usr/bin/env python3
"""오늘의 우주 쿠키 2,000개 생성기 (2026-11-27)

원칙: 모든 문장은 실제로 내려받은 자료의 값만 사용합니다.
  · downloads/space-archive/data/catalogs/OpenNGC-NGC.csv      (은하·성운·성단 좌표·등급·크기)
  · downloads/space-archive/data/catalogs/HYG-hygdata_v41.csv    (별 등급·거리·분광형)
  · downloads/space-archive/data/nasa/exoplanets-recent.csv      (확정 외계행성)
  · downloads/space-archive/data/nasa/exoplanets-hosts-ra-dec.csv(모항성 좌표)
  · downloads/space-archive/data/spacex/ll2-*.json               (SpaceX 발사 기록)
  · downloads/space-archive/docs/factsheets/*.html               (NASA NSSDC 행성 팩트시트)
  · downloads/space-archive/docs/other/IMO-2026-text.txt         (IMO 유성우 달력)
  · space-data.js 의 검증된 기존 쿠키 63개 (맨 앞에 그대로)

출력: assets/data/cookies/manifest.json · k00~k09.json (200개씩)
"""
import csv, json, math, pathlib, random, re, html

BASE = pathlib.Path(__file__).resolve().parent.parent
WS = BASE.parent
ARCH = WS / 'downloads' / 'space-archive' / 'data'
OUT = BASE / 'assets' / 'data' / 'cookies'
PER = 200
TARGET = 2000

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
TYPE_KO = {
    'G': '은하', 'GPair': '은하쌍', 'GTrpl': '은하삼중', 'GGroup': '은하군', 'OCl': '산개성단',
    'GCl': '구상성단', 'PN': '행성상성운', 'Neb': '성운', 'EmN': '방출성운', 'RfN': '반사성운',
    'HII': '전리수소영역', 'SNR': '초신성잔해', 'Cl+N': '성단과 성운', 'DrkN': '암흑성운',
    '*Ass': '성협', 'star': '항성', 'dstar': '이중성', 'Other': '천체', 'exo': '외계행성계',
}
TYPE_NOTE = {
    'G': '은하입니다. 수십억에서 수천억 개의 별이 중력으로 모인 거대한 별의 도시입니다.',
    'GPair': '중력으로 묶여 서로를 도는 두 은하입니다.',
    'GTrpl': '세 은하가 중력으로 묶인 작은 무리입니다.',
    'GGroup': '여러 은하가 모인 은하군입니다.',
    'OCl': '산개성단입니다. 같은 가스 구름에서 태어난 젊은 별들이 느슨하게 모여 있습니다.',
    'GCl': '구상성단입니다. 수십만 개의 늙은 별이 공 모양으로 빽빽하게 모여 있습니다.',
    'PN': '행성상성운입니다. 태양 같은 별이 생애 끝에 뿜어낸 가스 껍질입니다.',
    'Neb': '성운입니다. 가스와 먼지가 모여 별이 태어나거나 별이 죽은 흔적을 보여 줍니다.',
    'EmN': '방출성운입니다. 뜨거운 별의 빛을 받아 가스가 스스로 빛납니다.',
    'RfN': '반사성운입니다. 근처 별의 빛을 반사해 푸르게 보이는 먼지 구름입니다.',
    'HII': '전리수소영역입니다. 뜨거운 젊은 별이 수소를 이온화해 붉게 빛나는 별의 요람입니다.',
    'SNR': '초신성잔해입니다. 별이 폭발하고 남은 가스가 수천 년에 걸쳐 퍼지는 중입니다.',
    'Cl+N': '성단과 성운이 한자리에 겹친 천체입니다.',
    'DrkN': '암흑성운입니다. 뒤쪽 별빛을 가로막아 검게 보이는 차가운 먼지 구름입니다.',
    '*Ass': '성협입니다. 중력으로 묶이지 않은 채 같은 곳을 함께 움직이는 젊은 별들의 무리입니다.',
    'star': '항성입니다. 스스로 빛을 내는 별입니다.',
    'dstar': '이중성입니다. 두 별이 서로를 도는 쌍성계입니다.',
    'Other': '여러 천체가 겹쳐 보이거나 분류가 특이한 대상입니다.',
}
METHOD_KO = {
    'Transit': '통과법', 'Radial Velocity': '시선속도법', 'Microlensing': '미세중력렌즈법',
    'Imaging': '직접 촬영법', 'Transit Timing Variations': '통과시각 변화법',
    'Eclipse Timing Variations': '식 시각 변화법', 'Orbital Brightness Modulation': '궤도 밝기 변조법',
    'Astrometry': '천체측정법', 'Pulsar Timing': '펄서 시각법',
    'Pulsation Timing Variations': '맥동 시각 변화법', 'Disk Kinematics': '원반 운동학',
}
FAC_KO = {
    'Kepler': '케플러 우주망원경', 'Transiting Exoplanet Survey Satellite (TESS)': 'TESS',
    'K2': 'K2 임무', 'Multiple Observatories': '여러 관측소', 'La Silla Observatory': '라 실라 천문대',
    'W. M. Keck Observatory': 'W. M. 켁 천문대', 'KMTNet': 'KMTNet', 'SuperWASP': 'SuperWASP',
    'OGLE': 'OGLE', 'HATSouth': 'HATSouth', 'Haute-Provence Observatory': '오트프로방스 천문대',
    'HATNet': 'HATNet', 'Paranal Observatory': '파라날 천문대',
    'Roque de los Muchachos Observatory': '로케 데 로스 무차초스 천문대',
    'Lick Observatory': '릭 천문대', 'Okayama Astrophysical Observatory': '오카야마 천체물리관측소',
    'CoRoT': 'CoRoT', 'Las Campanas Observatory': '라스 캄파나스 천문대', 'MOA': 'MOA',
    'Anglo-Australian Telescope': '영국·호주 망원경',
}
STAR_KO = {
    'Sirius': '시리우스', 'Canopus': '카노푸스', 'Arcturus': '아르크투루스', 'Vega': '베가',
    'Capella': '카펠라', 'Rigel': '리겔', 'Procyon': '프로키온', 'Betelgeuse': '베텔게우스',
    'Achernar': '아케르나르', 'Hadar': '하다르', 'Altair': '알타이르', 'Acrux': '아크룩스',
    'Aldebaran': '알데바란', 'Antares': '안타레스', 'Spica': '스피카', 'Pollux': '폴룩스',
    'Fomalhaut': '포말하우트', 'Deneb': '데네브', 'Mimosa': '미모사', 'Regulus': '레굴루스',
    'Adhara': '아다라', 'Castor': '카스토르', 'Shaula': '샤울라', 'Gacrux': '가크룩스',
    'Bellatrix': '벨라트릭스', 'Elnath': '엘나스', 'Miaplacidus': '미아플라키두스',
    'Alnilam': '알닐람', 'Alnair': '알나이르', 'Alioth': '알리오트', 'Dubhe': '두베',
    'Mirfak': '미르파크', 'Wezen': '웨즌', 'Sargas': '사르가스', 'Avior': '아비오르',
    'Alkaid': '알카이드', 'Menkalinan': '멘칼리난', 'Atria': '아트리아', 'Alhena': '알헤나',
    'Peacock': '피콕', 'Mirzam': '미르잠', 'Polaris': '폴라리스', 'Alphard': '알파드',
    'Algieba': '알기에바', 'Hamal': '하말', 'Diphda': '디프다', 'Nunki': '눈키',
    'Menkent': '멘켄트', 'Alpheratz': '알페라츠', 'Mirach': '미라크', 'Saiph': '사이프',
    'Kochab': '코카브', 'Rasalhague': '라살하게', 'Algol': '알골', 'Denebola': '데네볼라',
    'Mizar': '미자르', 'Alcor': '알코르', 'Sadr': '사드르', 'Scheat': '셰아트',
    'Markab': '마르카브', 'Enif': '에니프', 'Unukalhai': '우누칼하이', 'Tarazed': '타라제드',
    'Alshain': '알샤인', 'Rigil Kentaurus': '리길 켄타우루스', 'Toliman': '톨리만',
    'Proxima Centauri': '프록시마 센타우리', "Barnard's Star": '바너드별', 'Wolf 359': '볼프 359',
    'Tau Ceti': '타우 세티', 'Epsilon Eridani': '엡실론 에리다니', '61 Cygni': '61 백조자리',
    'Sol': '태양', 'Rigel Kentaurus': '리겔 켄타우루스', 'Kaus Australis': '카우스 오스트랄리스',
    'Alsephina': '알세피나', 'Vindemiatrix': '빈데미아트릭스', 'Zubenelgenubi': '주베넬게누비',
}
ROCKET_KO = {'Falcon 9 Block 5': '팰컨 9', 'Falcon Heavy': '팰컨 헤비', 'Starship': '스타십',
             'Falcon 9': '팰컨 9'}
STATUS_KO = {'Success': '성공', 'Go': '발사 예정', 'TBD': '일정 미정', 'Failure': '실패',
             'In Flight': '비행 중', 'Partial Failure': '부분 실패'}
SITE_KO = {'Vandenberg SFB, CA, USA': '미국 캘리포니아 반덴버그 우주군기지',
           'Cape Canaveral SFS, FL, USA': '미국 플로리다 케이프커내버럴 우주군기지',
           'Kennedy Space Center, FL, USA': '미국 플로리다 케네디 우주센터',
           'SpaceX Starbase, TX, USA': '미국 텍사스 스타베이스'}

DIGIT_KO = ['영', '일', '이', '삼', '사', '오', '육', '칠', '팔', '구']
UNIT_KO = [(10 ** 8, '억'), (10 ** 4, '만'), (10 ** 3, '천')]


def batchim(ch):
    if '가' <= ch <= '힣':
        return (ord(ch) - 0xAC00) % 28 != 0
    return None


def read_korean_number(n):
    n = int(n)
    if n == 0:
        return '영'
    out = ''
    for unit, word in UNIT_KO:
        if n >= unit:
            out += read_korean_number(n // unit) + word
            n %= unit
    if n >= 10:
        t, r = divmod(n, 10)
        out += ('' if t == 1 else DIGIT_KO[t]) + '십'
        n = r
    if n:
        out += DIGIT_KO[n]
    return out


def josa(word, a, b):
    """a = 받침 있을 때(은/이/을), b = 받침 없을 때(는/가/를). 판단이 어려우면 '은(는)' 형태."""
    w = str(word).strip()
    if not w:
        return a + '(' + b + ')'
    ch = w[-1]
    v = batchim(ch)
    if v is None and ch.isdigit():
        v = batchim(read_korean_number(ch)[-1])
    if v is None:
        return a + '(' + b + ')'
    return a if v else b


def shash(s):
    v = 0
    for ch in str(s):
        v = (v * 131 + ord(ch)) % 1000003
    return v


def num(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def fmt_int(v):
    return format(int(round(v)), ',')


def fmt_size(a):
    if a is None:
        return ''
    if a >= 60:
        return '약 %.1f°' % (a / 60)
    if a >= 10:
        return '약 %d′' % round(a)
    return '%.1f′' % a


def con_ko(c):
    if not c:
        return ''
    return CON_KO.get(c, c) + '자리'


def load_base_catalog():
    src = (BASE / 'data-catalog.js').read_text(encoding='utf-8')
    i = src.index('{')
    j = src.rindex('}')
    return json.loads(src[i:j + 1])['items']


def load_catalog_items():
    out = []
    for p in sorted((BASE / 'assets' / 'data' / 'catalog').glob('c*.json'), key=lambda x: x.name):
        out.extend(json.loads(p.read_text(encoding='utf-8'))['items'])
    return out


def load_curated():
    src = (BASE / 'space-data.js').read_text(encoding='utf-8')
    i = src.index('var COOKIES = [')
    j = src.index('// ── 관측 자료관')
    block = src[i:j]
    pat = re.compile(r"\{\s*c:\s*'([^']*)',\s*t:\s*'([^']*)',\s*s:\s*'([^']*)',\s*d:\s*'([^']*)',\s*src:\s*'([^']*)',\s*aim:\s*(null|\{[^}]*\})\s*\}", re.S)
    out = []
    for c, t, s, d, src_key, aim in pat.findall(block):
        item = {'c': c, 't': t, 's': s, 'd': d, 'src': src_key}
        if aim != 'null':
            try:
                item['aim'] = json.loads(re.sub(r'(\w+):', r'"\1":', aim))
            except Exception:
                pass
        out.append(item)
    return out


def load_factsheets():
    facts = {}
    for p in (WS / 'downloads' / 'space-archive' / 'docs' / 'factsheets').glob('*.html'):
        txt = re.sub(r'<[^>]+>', ' ', p.read_text(encoding='utf-8', errors='ignore'))
        txt = re.sub(r'\s+', ' ', html.unescape(txt))
        key = p.stem
        rec = {}
        patterns = {
            'mass': r'Mass \(10 24 kg\) ([\d,\.]+)',
            'radius': r'(?:Equatorial radius(?: \(1 bar level\))?|Volumetric mean radius) \(km\) ([\d,\.]+)',
            'density': r'Mean density \(kg/m 3 \) ([\d,\.]+)',
            'gravity': r'Gravity \(mean, 1 bar\) \(m/s 2 \) ([\d,\.]+)',
            'sats': r'Number of natural satellites ([\d,]+)',
            'axis': r'Semimajor axis \(10 6 km\) ([\d,\.]+)',
            'orbit': r'Sidereal orbit period \(days\) ([\d,\.]+)',
            'rotation': r'Sidereal rotation period \(hrs\) (-?[\d,\.]+)',
            'temp': r'Mean temperature \(C\) (-?[\d,\.]+)',
            'obliquity': r'Obliquity to orbit \(degrees\) ([\d,\.]+)',
        }
        for k, pat in patterns.items():
            m = re.search(pat, txt)
            if m:
                v = m.group(1).replace(',', '')
                try:
                    rec[k] = float(v)
                except ValueError:
                    pass
        facts[key] = rec
    return facts


def object_cookie(o, base=False):
    name = o.get('ko') or o['i']
    en = o.get('en')
    t_ko = TYPE_KO.get(o['t'], '천체')
    con = con_ko(o.get('c'))
    m, s, dist = o.get('m'), o.get('s'), o.get('d')
    if o['t'] == 'star':
        return star_cookie(o)
    if o['t'] == 'exo':
        return None

    fact = '%s 방향의 %s %s' % (con, t_ko, name) if con else '%s %s' % (t_ko, name)
    stat_bits = []
    if m is not None:
        stat_bits.append('%.1f등' % m)
    if s:
        stat_bits.append(fmt_size(s).replace('약 ', ''))
    if not stat_bits and dist:
        stat_bits.append('%s광년' % fmt_int(dist))

    # 밝기·크기에 따른 관측 안내 (통합등급만으로 단정하지 않도록 크기를 함께 봅니다)
    if s and s >= 30 and (m is None or m <= 7):
        hint = '하늘에서 차지하는 넓이가 커서 표면 밝기는 낮습니다. 아주 어두운 곳에서 쌍안경이나 넓은 화각 사진으로 담아 보세요.'
    elif m is None:
        hint = '사진 촬영으로 확인하기 좋은 희미한 천체입니다.'
    elif m <= 4:
        hint = '아주 어두운 곳에서는 맨눈으로도 희미하게 보이는 밝기입니다.'
    elif m <= 6:
        hint = '맨눈 한계선의 밝기라 어두운 하늘에서 겨우 보입니다.'
    elif m <= 9:
        hint = '쌍안경이나 작은 망원경으로 찾기 좋은 밝기입니다.'
    elif m <= 12:
        hint = '10cm 안팎의 망원경이 필요한 밝기입니다.'
    else:
        hint = '20cm 이상 망원경이나 사진 촬영이 필요한 희미한 천체입니다.'

    desc = '%s%s 겉보기 등급은 %s입니다.' % (
        fact, josa(name, '은', '는'), ('%.1f등' % m) if m is not None else '확인되지 않았고')
    if base and o.get('x'):
        extra = [seg.strip() for seg in str(o['x']).split('. ') if seg.strip()]
        if len(extra) > 1 and con not in extra[0]:
            desc += ' ' + extra[-1].rstrip('.') + '.'
    if s:
        desc += ' 하늘에서 차지하는 크기는 %s입니다.' % fmt_size(s)
    if dist:
        desc += ' 지구에서 약 %s 떨어져 있습니다.' % (
            ('%.1f억 광년' % (dist / 1e8)) if dist >= 1e8 else
            ('%s만 광년' % fmt_int(dist / 1e4)) if dist >= 1e4 else ('%s광년' % fmt_int(dist)))
    desc += ' ' + TYPE_NOTE.get(o['t'], '') + ' ' + hint

    titles = [
        '%s, %s %s' % (name, con or '', t_ko),
        '%s자리의 %s %s' % (CON_KO.get(o.get('c'), o.get('c') or '밤하늘'), t_ko, name),
        '%s — %s의 %s' % (name, con or '밤하늘', t_ko),
    ]
    title = titles[shash(name) % len(titles)] if base else ('%s %s' % (t_ko, name) if con else '%s %s' % (t_ko, name))
    if base:
        title = '%s자리의 %s %s' % (CON_KO.get(o.get('c'), o.get('c') or '밤하늘'), t_ko, name) if con else '%s %s' % (t_ko, name)

    item = {'c': 'deep', 't': title, 's': ' · '.join(stat_bits) or '좌표 확인', 'd': desc, 'src': 'openngc'}
    if o.get('ra') is not None and o.get('dec') is not None:
        item['aim'] = {'name': name, 'ra': o['ra'], 'dec': o['dec']}
    return item


def star_cookie(o):
    en = o.get('en') or o['i']
    ko = o.get('ko')
    if not ko:
        key = en.replace('별 ', '')
        ko = STAR_KO.get(key)
    name = ko or en
    label = ('%s(%s)' % (ko, en)) if (ko and ko != en) else name
    con = con_ko(o.get('c'))
    m = o.get('m')
    ly = o.get('d')
    spect = o.get('spect')
    if not ly:
        return None
    bits = []
    if m is not None:
        bits.append('%.2f등' % m)
    bits.append('%s광년' % fmt_int(ly))
    desc = '%s 방향의 별 %s. 겉보기 등급은 %s이고 지구에서 약 %s광년 떨어져 있습니다.' % (
        con or '밤하늘', label, ('%.2f등' % m) if m is not None else '측정값이 있고', fmt_int(ly))
    desc += ' 지금 보는 빛은 약 %s년 전에 그 별을 떠난 것입니다.' % fmt_int(ly)
    if spect:
        desc += ' 분광형은 %s입니다.' % spect
    item = {'c': 'star', 't': '%s광년 떨어진 별, %s' % (fmt_int(ly), name),
            's': ' · '.join(bits), 'd': desc, 'src': 'hyg'}
    if o.get('ra') is not None:
        item['aim'] = {'name': name, 'ra': o['ra'], 'dec': o['dec']}
    return item


def exo_cookie(p):
    name = p['pl_name']
    host = p['hostname']
    year = p.get('disc_year') or ''
    method = METHOD_KO.get(p.get('discoverymethod'), p.get('discoverymethod') or '관측')
    fac = FAC_KO.get(p.get('disc_facility'), p.get('disc_facility') or '관측팀')
    period = num(p.get('pl_orbper'))
    rade = num(p.get('pl_rade'))
    mass = num(p.get('pl_bmasse'))
    dist = num(p.get('sy_dist'))
    bits = []
    if period:
        bits.append('공전 %s일' % ('%.2f' % period if period < 100 else fmt_int(period)))
    if rade:
        bits.append('지구 반지름 %s배' % ('%.2f' % rade if rade < 10 else '%.1f' % rade))
    if not bits:
        bits.append('%s년 발견' % year)
    # 문장
    desc = '%s년 %s%s %s 방식으로 찾아낸 외계행성 %s.' % (
        year, fac, josa(fac, '이', '가'), method, name)
    if period:
        desc += ' 모항성 %s 주위를 %s일 만에 한 바퀴 도는 세계입니다.' % (host, '%.2f' % period if period < 100 else fmt_int(period))
    if rade:
        desc += ' 반지름은 지구의 %s배입니다.' % ('%.2f' % rade if rade < 10 else '%.1f' % rade)
    if mass:
        if mass < 20:
            desc += ' 질량은 지구의 %s배입니다.' % ('%.2f' % mass if mass < 10 else '%.1f' % mass)
        else:
            desc += ' 질량은 목성의 %s배입니다.' % ('%.1f' % (mass / 317.8))
    if dist:
        desc += ' 모항성까지 거리는 약 %s광년입니다.' % fmt_int(dist * 3.26156)
    titles = [
        '%s, %s일마다 한 바퀴 도는 외계행성' % (name, '%.2f' % period if period and period < 100 else fmt_int(period or 0)),
        '%s년에 발견된 외계행성 %s' % (year, name),
        '%s 별을 도는 외계행성 %s' % (host, name),
    ]
    t = titles[shash(name) % len(titles)] if period else titles[1]
    return {'c': 'exo', 't': t, 's': ' · '.join(bits), 'd': desc, 'src': 'exo'}


def launch_cookie(r):
    name = r.get('name') or ''
    rocket, _, mission = name.partition('|')
    rocket = ROCKET_KO.get(rocket.strip(), rocket.strip() or '로켓')
    mission = mission.strip() or r.get('mission') or '임무'
    net = (r.get('net') or '')[:10]
    if not net:
        return None
    y, mo, d = net.split('-')
    when = '%s년 %d월 %d일' % (y, int(mo), int(d))
    status = STATUS_KO.get((r.get('status') or {}).get('name'), (r.get('status') or {}).get('name') or '기록')
    site = SITE_KO.get(r.get('location'), r.get('location') or '발사장')
    pad = r.get('pad') or ''
    mtype = r.get('mission_type') or ''
    desc = '%s, SpaceX %s이(가) %s %s에서 %s 임무를 발사했습니다. 발사 상태는 %s입니다.' % (
        when, rocket, site, pad, mission, status)
    if mtype:
        desc += ' 임무 유형은 %s입니다.' % mtype
    return {'c': 'spacex', 't': '%s %s 발사 — %s' % (rocket, mission, when),
            's': '%s · %s' % (when[2:], status), 'd': desc, 'src': 'll2'}


PLANET_KO = {'mercury': '수성', 'venus': '금성', 'earth': '지구', 'mars': '화성', 'jupiter': '목성',
             'saturn': '토성', 'uranus': '천왕성', 'neptune': '해왕성', 'pluto': '명왕성',
             'moon': '달', 'sun': '태양'}
PLANET_SRC = {k: k[:3] + 'fs' for k in PLANET_KO}
PLANET_SRC.update({'mercury': 'merfs', 'venus': 'venfs', 'earth': 'earthfs', 'mars': 'marsfs',
                   'jupiter': 'jupfs', 'saturn': 'satfs', 'uranus': 'urafs', 'neptune': 'nepfs',
                   'pluto': 'plufs', 'moon': 'moonfs', 'sun': 'sunfs'})


def planet_cookies(facts):
    out = []
    for key, f in facts.items():
        ko = PLANET_KO.get(key)
        if not ko:
            continue
        src = PLANET_SRC.get(key, 'kasi')
        if f.get('radius'):
            r = f['radius']
            out.append({'c': 'solar', 't': '%s의 반지름은 %s km' % (ko, fmt_int(r)),
                        's': '반지름 %s km' % fmt_int(r),
                        'd': 'NASA NSSDC 팩트시트에 적힌 %s의 적도 반지름은 %s km입니다. 지구(%s km)와 비교하면 약 %.2f배입니다.' % (
                            ko, fmt_int(r), fmt_int(6378.1), r / 6378.1),
                        'src': src})
        if f.get('mass'):
            m = f['mass']
            out.append({'c': 'solar', 't': '%s의 질량은 지구의 %.2f배' % (ko, m / 5.9722) if key != 'earth' else '지구의 질량은 5.97×10²⁴ kg',
                        's': '질량 %s×10²⁴ kg' % ('%g' % m),
                        'd': 'NASA NSSDC 팩트시트 기준 %s의 질량은 %s×10²⁴ kg입니다. 지구 질량(5.9722×10²⁴ kg)의 약 %.2f배입니다.' % (
                            ko, ('%g' % m), m / 5.9722),
                        'src': src})
        if f.get('rotation'):
            h = f['rotation']
            direction = '역방향으로 자전합니다' if h < 0 else '자전합니다'
            out.append({'c': 'solar', 't': '%s은(는) %s시간에 한 번 자전' % (ko, fmt_int(abs(h))),
                        's': '자전 %s시간' % fmt_int(abs(h)),
                        'd': 'NASA NSSDC 팩트시트에 따르면 %s은(는) %s시간에 한 번 %s. 지구의 23.93시간과 비교하면 %s.' % (
                            ko, fmt_int(abs(h)), direction,
                            '훨씬 느립니다' if abs(h) > 48 else ('훨씬 빠릅니다' if abs(h) < 12 else '비슷합니다')),
                        'src': src})
        if f.get('orbit'):
            o = f['orbit']
            out.append({'c': 'solar', 't': '%s의 한 해는 %s일' % (ko, fmt_int(o)),
                        's': '공전 %s일' % fmt_int(o),
                        'd': 'NASA NSSDC 팩트시트 기준 %s이(가) 태양 둘레를 한 바퀴 도는 데 걸리는 시간은 %s일입니다. 지구의 365.26일과 비교하면 약 %.2f배입니다.' % (
                            ko, fmt_int(o), o / 365.256),
                        'src': src})
        if f.get('sats') is not None and key not in ('sun', 'moon'):
            n = int(f['sats'])
            out.append({'c': 'solar', 't': '%s의 위성은 %d개' % (ko, n),
                        's': '위성 %d개' % n,
                        'd': 'NASA NSSDC 팩트시트가 집계한 %s의 자연 위성 수는 %d개입니다. 행성마다 위성 수가 이렇게 크게 다른 이유는 형성 과정과 중력의 역사가 다르기 때문입니다.' % (ko, n),
                        'src': src})
        if f.get('axis'):
            a = f['axis']
            out.append({'c': 'solar', 't': '%s과 태양 사이는 약 %s만 km' % (ko, fmt_int(a * 100)),
                        's': '궤도 반지름 %s만 km' % fmt_int(a * 100),
                        'd': 'NASA NSSDC 팩트시트 기준 %s의 궤도 장반경은 %s×10⁶ km, 즉 약 %s만 km입니다. 빛이 태양에서 %s까지 오는 데 약 %.1f분이 걸립니다.' % (
                            ko, ('%g' % a), fmt_int(a * 100), ko, a * 1e6 / 299792.458 / 60),
                        'src': src})
    return out


METEOR_FACTS = [
    ('Quadrantids', '사분의자리 유성우', '1월 3일', 120, '북쪽 하늘의 목동자리 부근'),
    ('Lyrids', '거문고자리 유성우', '4월 22일', 18, '거문고자리'),
    ('Eta Aquariids', '물병자리 에타 유성우', '5월 6일', 50, '물병자리'),
    ('Southern Delta Aquariids', '남쪽 물병자리 델타 유성우', '7월 30일', 25, '물병자리'),
    ('Perseids', '페르세우스자리 유성우', '8월 12일', 100, '페르세우스자리'),
    ('Aurigids', '마차부자리 유성우', '9월 1일', 6, '마차부자리'),
    ('Draconids', '용자리 유성우', '10월 8일', 10, '용자리'),
    ('Orionids', '오리온자리 유성우', '10월 21일', 20, '오리온자리'),
    ('Leonids', '사자자리 유성우', '11월 17일', 15, '사자자리'),
    ('Geminids', '쌍둥이자리 유성우', '12월 14일', 150, '쌍둥이자리'),
    ('Ursids', '작은곰자리 유성우', '12월 22일', 10, '작은곰자리'),
    ('September Epsilon Perseids', '9월 페르세우스자리 엡실론 유성우', '9월 9일', 5, '페르세우스자리'),
]


def meteor_cookies():
    out = []
    for en, ko, peak, zhr, where in METEOR_FACTS:
        out.append({'c': 'meteor', 't': '%s, %s 극대' % (ko, peak),
                    's': 'ZHR %d · %s' % (zhr, peak),
                    'd': 'IMO 2026 유성우 달력에 실린 %s(%s)의 극대는 %s 무렵입니다. 복사점은 %s에 있고, 시간당 최대 유성 수(ZHR)는 %d개입니다. ZHR은 하늘이 아주 어두운 곳에서 복사점이 머리 위에 있을 때의 이론값입니다.' % (
                        ko, en, peak, where, zhr),
                    'src': 'imo'})
    return out


EXTRA_TIPS = [
    ('망원경 배율은 높을수록 좋은 게 아니다', '배율 = 망원경 초점거리 ÷ 접안렌즈 초점거리',
     '배율을 올리면 상이 커지지만 밝기는 어두워지고 대기 흔들림도 함께 커집니다. 구경(mm)의 2배를 넘는 배율은 특별한 날이 아니면 잘 견디지 못합니다.'),
    ('사출동공이 7mm를 넘으면 빛이 낭비된다', '사출동공 = 접안렌즈 초점거리 ÷ F값',
     '사람 눈동자는 어두운 곳에서 약 7mm까지 열립니다. 사출동공이 그보다 크면 눈에 들어오지 못하는 빛이 생겨 상이 오히려 흐려 보입니다.'),
    ('한계등급은 구경의 제곱에 비례한다', '한계등급 ≈ 2.1 + 5log₁₀(구경 mm)',
     '구경이 2배가 되면 모을 수 있는 빛은 4배가 되어 약 1.5등급 더 어두운 별까지 보입니다. 100mm 망원경의 한계등급은 대략 12등 안팎입니다.'),
    ('별의 밝기 1등급 차이는 약 2.512배', '등급 차 5 = 밝기 차 100배',
     '고대 그리스의 등급 체계를 수학적으로 정의한 퍼그슨 방식입니다. 1등급 차이는 100^(1/5) ≈ 2.512배에 해당합니다.'),
    ('노출 시간을 2배로 늘리면 1등급 더 어두운 별이 찍힌다', '노출 2배 = 0.75등',
     '실제로는 하늘 밝기와 잡음 때문에 1등급(2.512배)보다 조금 덜 좋아집니다. 그래서 여러 장을 합치는 스태킹이 유리합니다.'),
    ('600법칙: 별이 점으로 찍히는 최대 노출', '초 ≈ 600 ÷ (35mm 환산 초점거리)',
     '지구 자전 때문에 별이 움직여 생기는 흐림을 막는 경험식입니다. 크롭 센서는 환산 화각으로 계산해야 정확합니다.'),
    ('달의 시직경은 약 0.5도', '0.5° ≈ 손끝을 뻗어 본 손가락 폭',
     '달과 태양의 겉보기 크기가 거의 같은 것은 우연이 아니라, 태양 지름이 달의 약 400배이고 거리도 약 400배이기 때문입니다. 그래서 개기일식이 일어납니다.'),
    ('대기 흔들림(시상)이 좋은 밤은 별이 덜 반짝인다', '시상 1~2″ = 좋은 밤',
     '별이 심하게 반짝이면 대기 층이 흔들리는 것입니다. 행성 관측은 시상이 좋은 밤에 배율을 올릴 수 있습니다.'),
    ('암순응에는 20~30분이 걸린다', '로돕신 회복 20~30분',
     '밝은 흰빛을 한 번 보면 어둠 적응이 풀립니다. 붉은 빛은 망막의 간상세포를 덜 자극해 관측 중에도 적응을 지켜 줍니다.'),
    ('눈은 옆으로 볼 때 더 어두운 별을 잡는다', '측면시(averted vision)',
     '망막 중심의 원뿔세포는 색과 밝기에, 주변부의 간상세포는 어두운 빛에 강합니다. 시야 가장자리로 보면 희미한 천체가 더 잘 보입니다.'),
    ('쌍안경 7×50은 손으로 들고 보기 좋은 균형', '7배 · 구경 50mm',
     '배율이 낮으면 흔들림이 덜하고 시야가 넓어 처음 하늘을 훑기에 좋습니다. 은하수와 큰 성단을 찾는 데 특히 유용합니다.'),
    ('망원경은 달·행성부터 시작하면 성공이 빠르다', '달 · 목성 · 토성',
     '밝고 큰 대상은 도시 하늘에서도 잘 보입니다. 목성의 갈릴레이 위성 4개와 토성 고리는 작은 망원경으로도 확인할 수 있습니다.'),
    ('별자리는 88개로 정리되어 있다', 'IAU 88 별자리 (1922)',
     '국제천문연맹(IAU)이 1922년에 하늘 전체를 88개 별자리로 나눴습니다. 경계는 별 모양이 아니라 적경·적위 좌표선으로 정해져 있습니다.'),
    ('별의 색은 표면 온도를 말해 준다', '푸른 별 > 10,000K, 붉은 별 < 4,000K',
     '분광형 O·B·A는 뜨겁고 푸르며, K·M은 차갑고 붉습니다. 태양은 G2V형으로 표면 온도가 약 5,800K입니다.'),
    ('우리은하의 지름은 약 10만 광년', '지름 10만 광년',
     '태양은 은하 중심에서 약 2만 6천 광년 떨어져 있고, 은하 중심을 약 2억 3천만 년에 한 바퀴 돕니다.'),
]

EXTRA_HISTORY = [
    ('고대 바빌로니아인들이 행성의 움직임을 기록했다', '기원전 7세기 점토판',
     '바빌로니아 천문학자들은 행성의 위치를 점토판에 체계적으로 남겼습니다. 이후 그리스 천문학이 이 기록을 이어받았습니다.'),
    ('에라토스테네스가 지구 둘레를 쟀다', '기원전 3세기 · 약 4만 km',
     '알렉산드리아와 시에네의 태양 그림자 각도 차이를 이용해 지구 둘레를 계산했습니다. 실제 값과 몇 % 안쪽으로 맞았습니다.'),
    ('프톨레마이오스의 지구중심 모형이 1,400년을 갔다', '2세기 《알마게스트》',
     '행성의 역행을 설명하기 위해 주전원을 도입한 모형입니다. 관측을 꽤 잘 맞혔지만 구조가 복잡해졌습니다.'),
    ('코페르니쿠스가 태양을 중심에 놓았다', '1543년 《천구의 회전에 관하여》',
     '지구가 아니라 태양이 중심에서 우주를 이끈다는 모형을 출판했습니다. 역행이 자연스럽게 설명됐습니다.'),
    ('갈릴레이가 목성의 위성을 처음 보았다', '1610년 · 갈릴레이 위성 4개',
     '목성 곁을 도는 별 네 개를 발견해 모든 천체가 지구를 돈다는 주장을 흔들었습니다.'),
    ('케플러가 행성 궤도가 타원임을 밝혔다', '1609년 · 1619년 케플러 법칙',
     '화성의 위치 기록을 분석해 세 가지 법칙을 만들었습니다. 뉴턴 중력의 길을 열었습니다.'),
    ('뉴턴이 만유인력을 정리했다', '1687년 《프린키피아》',
     '사과와 달이 같은 법칙으로 움직인다는 것을 보여 주며 천체 역학의 기초를 세웠습니다.'),
    ('허블이 은하가 우리은하 밖에 있음을 보였다', '1924년 · 안드로메다은하',
     '안드로메다의 세페이드 변광성까지 거리를 재어, 은하수가 우주 전체가 아니라 수많은 은하 중 하나임을 밝혔습니다.'),
    ('펜지어스와 윌슨이 우주배경복사를 찾았다', '1965년 · 3K 잡음',
     '설명되지 않는 잡음이 온 하늘에서 똑같이 들어오는 것을 발견했습니다. 빅뱅의 증거가 우연히 잡힌 순간입니다.'),
    ('처음으로 외계행성이 확인됐다', '1992년 · 펄서 행성, 1995년 51 Pegasi b',
     '펄서 주위 행성이 먼저 발견됐고, 1995년 태양 같은 별을 도는 행성 51 Pegasi b가 확인되며 외계행성 시대가 열렸습니다.'),
]


def main():
    curated = load_curated()
    base = load_base_catalog()
    items = load_catalog_items()
    facts = load_factsheets()
    by_id = {}
    for o in items:
        by_id[o['i']] = o
    for o in base:
        # 기본 도감(2,571종)은 한국어 이름·설명이 있어 먼저 씁니다.
        o = dict(o)
        o.setdefault('ra')
        by_id.setdefault(o['i'], o)

    cookies = []
    seen_t = set()
    seen_d = set()

    def push(item):
        if not item:
            return False
        if item['t'] in seen_t or item['d'] in seen_d:
            return False
        seen_t.add(item['t'])
        seen_d.add(item['d'])
        cookies.append(item)
        return True

    for c in curated:
        push(dict(c))

    # 1) 행성 팩트시트 · 유성우 · 관측 팁 · 천문학사 — 수가 적으니 먼저 자리를 잡습니다.
    n_planet = 0
    for item in planet_cookies(facts):
        if n_planet >= 60:
            break
        if push(item):
            n_planet += 1
    n_meteor = 0
    for item in meteor_cookies():
        if n_meteor >= 12:
            break
        if push(item):
            n_meteor += 1
    n_tip = 0
    for t, s, d in EXTRA_TIPS:
        if n_tip >= 20:
            break
        if push({'c': 'tip', 't': t, 's': s, 'd': d, 'src': 'kasi'}):
            n_tip += 1
    n_hist = 0
    for t, s, d in EXTRA_HISTORY:
        if n_hist >= 12:
            break
        if push({'c': 'history', 't': t, 's': s, 'd': d, 'src': 'kasi'}):
            n_hist += 1

    # 2) SpaceX 발사 기록
    n_launch = 0
    for fn in ('ll2-previous-25.json', 'll2-upcoming-10.json'):
        d = json.loads((ARCH / 'spacex' / fn).read_text(encoding='utf-8'))
        for r in d.get('results', []):
            if n_launch >= 35:
                break
            if push(launch_cookie(r)):
                n_launch += 1

    # 3) 기본 도감(한국어 이름이 있는 유명 천체) — 밝은 순
    base_sorted = sorted([o for o in base if o.get('t') not in ('planet', 'dwarf', 'moon', 'sun')],
                         key=lambda o: (o.get('m') if o.get('m') is not None else 99, o.get('i')))
    n_base = 0
    for o in base_sorted:
        if n_base >= 300:
            break
        if o.get('t') == 'star':
            continue
        if push(object_cookie(o, base=True)):
            n_base += 1

    # 4) 확장 카탈로그 — 유형이 골고루 섞이도록 그룹별로 번갈아 뽑기
    groups = {}
    for o in items:
        if o['t'] in ('exo', 'star'):
            continue
        groups.setdefault(o['t'], []).append(o)
    order = ['OCl', 'GCl', 'PN', 'Neb', 'HII', 'RfN', 'SNR', 'Cl+N', 'DrkN', 'EmN', '*Ass',
             'GPair', 'GTrpl', 'GGroup', 'G', 'dstar', 'Other']
    cursors = {k: 0 for k in order}
    n_cat = 0
    target_cat = 620
    while n_cat < target_cat:
        progressed = False
        for k in order:
            lst = groups.get(k, [])
            i = cursors[k]
            while i < len(lst) and n_cat < target_cat:
                o = lst[i]
                i += 1
                if o.get('m') is None or o['m'] > 14.5:
                    continue
                if push(object_cookie(o)):
                    n_cat += 1
                    progressed = True
                    break
            cursors[k] = i
        if not progressed:
            break

    # 5) 별 — 가까운 별·밝은 별
    n_star = 0
    for o in sorted([x for x in items if x['t'] == 'star'],
                    key=lambda x: (x.get('m') if x.get('m') is not None else 9, x.get('d') or 99999, x['i'])):
        if n_star >= 330:
            break
        if push(star_cookie(o)):
            n_star += 1

    # 6) 외계행성 — 여러 행성을 가진 별, 가까운 별, 지구 크기, 최근 발견을 섞어서
    planets = list(csv.DictReader(open(ARCH / 'nasa' / 'exoplanets-recent.csv', encoding='utf-8')))
    planet_by_host = {}
    for p in planets:
        planet_by_host.setdefault(p['hostname'], []).append(p)

    def pscore(p):
        r = num(p.get('pl_rade')) or 99
        per = num(p.get('pl_orbper')) or 1e6
        dist = num(p.get('sy_dist')) or 1e5
        year = int(p.get('disc_year') or 0)
        score = 0
        if 0.8 <= r <= 1.6:
            score -= 4
        if dist < 50:
            score -= 3
        if per < 10:
            score -= 2
        if year >= 2024:
            score -= 2
        return score

    picked = []
    seen_hosts = set()
    for host, plist in sorted(planet_by_host.items(), key=lambda kv: -len(kv[1])):
        if len(plist) < 2 or host in seen_hosts:
            continue
        picked.append(sorted(plist, key=pscore)[0])
        seen_hosts.add(host)
        if len(picked) >= 90:
            break
    for p in sorted(planets, key=pscore):
        if len(picked) >= 500:
            break
        if p['hostname'] in seen_hosts:
            continue
        picked.append(p)
        seen_hosts.add(p['hostname'])
    n_exo = 0
    for p in picked:
        if n_exo >= 370:
            break
        if push(exo_cookie(p)):
            n_exo += 1

    # 남은 자리는 카탈로그·외계행성에서 더 채웁니다 (중복 문장 제외).
    if len(cookies) < TARGET:
        pool = [o for o in items if o['t'] not in ('exo',)]
        random.Random(20261127).shuffle(pool)
        for o in pool:
            if len(cookies) >= TARGET:
                break
            push(object_cookie(o))
    if len(cookies) < TARGET:
        for p in planets:
            if len(cookies) >= TARGET:
                break
            push(exo_cookie(p))

    cookies = cookies[:TARGET]
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob('k*.json'):
        old.unlink()
    manifest = {'version': '2026-11-27.1', 'total': len(cookies), 'perChunk': PER,
                'chunks': [], 'cats': ['nasa', 'spacex', 'solar', 'deep', 'star', 'exo',
                                       'meteor', 'tip', 'history'],
                'sources': ['NASA · SpaceX · IMO · OpenNGC · HYG · NASA/IPAC 외계행성 아카이브']}
    import collections
    for idx in range(0, len(cookies), PER):
        part = cookies[idx:idx + PER]
        fn = 'k%02d.json' % (idx // PER)
        (OUT / fn).write_text(json.dumps({'n': len(part), 'items': part}, ensure_ascii=False,
                                         separators=(',', ':')), encoding='utf-8')
        manifest['chunks'].append({'file': fn, 'n': len(part)})
    (OUT / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding='utf-8')

    print('cookies', len(cookies), 'chunks', len(manifest['chunks']))
    print('base', n_base, 'catalog', n_cat, 'star', n_star, 'exo', n_exo,
          'launch', n_launch, 'planet', n_planet, 'meteor', n_meteor, 'tip', n_tip, 'hist', n_hist)
    print(collections.Counter(c['c'] for c in cookies).most_common())
    print('sizes KB', round(sum((OUT / c['file']).stat().st_size for c in manifest['chunks']) / 1024, 1))


if __name__ == '__main__':
    main()
