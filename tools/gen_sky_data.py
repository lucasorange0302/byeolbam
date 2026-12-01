#!/usr/bin/env python3
"""오늘밤별 — 별·별자리 데이터 생성기.

공개 카탈로그만 사용해 data.js 의 `stars` / `constellations` 블록을 다시 만든다.
좌표를 손으로 지어내지 않는다.

원본 (tools/source/ 에 내려받아 두거나, 없으면 아래 URL에서 받는다)
  · d3-celestial  data/stars.6.json        — HIP 번호별 J2000 적경/적위, 등급, B−V 색지수
  · d3-celestial  data/stars.8.json        — 별자리 선에 쓰이는 6등급 이하 별 보충
  · d3-celestial  data/starnames.json      — HIP → 고유명(한국어 포함)·바이어 문자·플램스티드 번호·소속 별자리
  · d3-celestial  data/constellations.json — 별자리 한국어/영문 이름, 약자, 라벨 위치, 중요도(rank)
  · d3-celestial  data/constellations.bounds.json — 별자리 경계(면적 계산용)
  · Stellarium     skycultures/modern/index.json  — 별자리 연결선(HIP 번호 목록)

  v3.93 — 별자리 연결선을 Stellarium 의 **기본 서양식(modern)** 에서 가져옵니다.
  예전에는 신규 IAU 스틱 피겨(modern_iau)를 썼는데, 스텔라리움 앱·웹의 기본 화면과
  선 모양이 달랐습니다(예: 큰부리새자리 Tuc 가 modern 은 「110130–114996–1599」 두 줄,
  modern_iau 는 여섯 별의 고리). 남현님이 스텔라리움과 나란히 놓고 비교해 제보했습니다.

사용:  python3 astronomy-site/tools/gen_sky_data.py
"""
import json, math, os, re, sys, urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, 'source')
ROOT = os.path.dirname(BASE)
DATA_JS = os.path.join(ROOT, 'data.js')

URLS = {
    'stars.6.json': 'https://raw.githubusercontent.com/ofrohn/d3-celestial/master/data/stars.6.json',
    'stars.8.json': 'https://raw.githubusercontent.com/ofrohn/d3-celestial/master/data/stars.8.json',
    'starnames.json': 'https://raw.githubusercontent.com/ofrohn/d3-celestial/master/data/starnames.json',
    'constellations.json': 'https://raw.githubusercontent.com/ofrohn/d3-celestial/master/data/constellations.json',
    'constellations.bounds.json': 'https://raw.githubusercontent.com/ofrohn/d3-celestial/master/data/constellations.bounds.json',
    'stellarium-modern.json': 'https://raw.githubusercontent.com/Stellarium/stellarium/master/skycultures/modern/index.json',
}

MAG_LIMIT = 5.0          # 맨눈 한계 너머 5등급까지 (약 1,600개)


def load(name):
    os.makedirs(SRC, exist_ok=True)
    path = os.path.join(SRC, name)
    if not os.path.exists(path):
        print('  ↓', name)
        urllib.request.urlretrieve(URLS[name], path)
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def clean(s):
    return (s or '').replace('\u2005', ' ').replace('\u2009', ' ').strip()


def js_str(s):
    return (s or '').replace('\\', '\\\\').replace("'", "\\'")


def tidy_var(s):
    return re.sub(r'^([A-Z]{1,2})0+(\d+)$', r'\1\2', s or '')


# ------------------------------------------------------------------ 별자리 설명
DESC = {
    'And': '안드로메다은하(M31)가 있는 가을 별자리. 페가수스 사각형의 알페라츠에서 미라크·알마크로 이어지는 사슬이 몸통입니다.',
    'Ant': '18세기 라카유가 만든 남쪽의 흐린 별자리. 가장 밝은 별도 4.2등급이라 도심에서는 거의 보이지 않습니다.',
    'Aps': '남십자자리 남쪽의 작은 남반구 별자리. 3.8등급 알파별 하나만 눈에 띕니다.',
    'Aqr': '황도대 별자리. 물병자리 유성우의 복사점이며, 2026년에는 명왕성이 이 별자리 부근에 있습니다.',
    'Aql': '여름 대삼각형의 꼭짓점 알타이르와 양옆의 알샤인·타라제드가 독수리의 머리를 이룹니다.',
    'Ara': '전갈자리 남쪽, 은하수에 걸친 작은 별자리. 제단 모양입니다.',
    'Ari': '황도대의 첫 별자리. 하말·셰라탄·메사르팀 세 별이 양의 뿔을 만듭니다.',
    'Aur': '오각형 모양으로, 카펠라가 겨울 하늘에서 가장 밝은 별 중 하나입니다. M36·M37·M38 산개성단이 나란히 있습니다.',
    'Boo': '아르크투루스가 봄 하늘의 길잡이입니다. 북두칠성 손잡이를 따라가면 닿습니다.',
    'Cae': '에리다누스자리 서쪽의 희미한 남쪽 별자리. 조각칼 모양입니다.',
    'Cam': '카시오페이아와 큰곰 사이를 채우는 북쪽의 긴 별자리. 밝은 별은 적습니다.',
    'Cnc': '황도대에서 가장 흐린 별자리이지만, 프레세페 산개성단(M44)이 맨눈으로 안개 덩어리처럼 보입니다.',
    'CVn': '사냥개 두 마리. 소용돌이은하 M51과 구상성단 M3이 있습니다.',
    'CMa': '시리우스가 밤하늘 전체에서 가장 밝은 별입니다. 겨울 은하수의 남쪽 끝에 자리합니다.',
    'CMi': '프로키온과 고메이사 두 별이 만드는 작은 겨울 별자리입니다.',
    'Cap': '황도대 별자리로 모양은 흐린 삼각형. 2026~2027년에는 해왕성이 이 부근을 지납니다.',
    'Car': '옛 아르고호 배의 용골. 카노푸스가 밤하늘에서 두 번째로 밝은 별입니다.',
    'Cas': 'W자 모양이 북쪽 하늘에서 1년 내내 보입니다. 은하수가 지나가 쌍안경으로 별밭을 훑기 좋습니다.',
    'Cen': '알파 센타우리는 태양계에서 가장 가까운 항성계, 오메가 센타우리는 하늘에서 가장 큰 구상성단입니다.',
    'Cep': '카시오페이아 옆의 집 모양. 세페이드 변광성의 원형인 δ Cephei가 있습니다.',
    'Cet': '물병자리 남쪽의 거대한 바다 괴물. 미라(ο Cet)는 대표적인 장주기 변광성입니다.',
    'Cha': '남극 근처의 작은 별자리. 밝은 별이 거의 없어 깊은하늘 촬영 대상입니다.',
    'Cir': '센타우루스 옆의 작은 남쪽 별자리. 알파별이 3.2등급입니다.',
    'Col': '노아의 방주에서 나온 비둘기. 큰개자리 남쪽입니다.',
    'Com': '별은 적지만 머리털자리 은하단과 검은눈은하(M64)가 유명합니다.',
    'CrA': '궁수자리 남쪽의 반원. 은하수에 걸쳐 있어 산개성단이 많습니다.',
    'CrB': '알펙카를 꼭짓점으로 한 반원. R 코로나에 보레알리스는 재발신성으로 유명합니다.',
    'Crv': '사자자리 남쪽의 네 별 사각형. 봄 하늘에서 처녀자리를 찾는 길잡이입니다.',
    'Crt': '까마귀자리 옆의 작은 컵 모양 별자리입니다.',
    'Cru': '남반구 하늘의 상징. 미모사·가크룩스와 함께 어두운 석탄자루가 있습니다.',
    'Cyg': '여름 대삼각형의 데네브를 꼭짓점으로 한 북십자. 북아메리카 성운과 백조자리 X-1이 있습니다.',
    'Del': '작은 마름모를 이루는 별 네 개. 여름 은하수 옆에서 찾기 쉽습니다.',
    'Dor': '대마젤란은하의 대부분이 이 별자리에 들어 있습니다.',
    'Dra': '작은곰자리를 감싸는 긴 별자리. 북두칠성과 작은곰 사이에 있습니다.',
    'Equ': '페가수스 사각형 안쪽의 작은 별 네 개로 이루어진 조랑말입니다.',
    'Eri': '하늘에서 여섯 번째로 큰 별자리. 아케르나르가 남쪽 끝을 이룹니다.',
    'For': '에리다누스자리 서쪽의 흐린 별자리. 작은 은하가 많이 모여 있습니다.',
    'Gem': '카스토르와 폴룩스가 나란히 빛납니다. 12월 쌍둥이자리 유성우의 복사점입니다.',
    'Gru': '남쪽 물고기자리 아래의 남쪽 별자리. 2등급 별이 있어 찾기 쉽습니다.',
    'Her': '여름 하늘의 큰 별자리. 구상성단 M13이 대표 대상입니다.',
    'Hor': '에리다누스자리 남쪽의 작은 별자리입니다.',
    'Hya': '하늘에서 가장 넓은 별자리. 밝은 별은 알파르드 하나뿐입니다.',
    'Hyi': '남극 부근의 긴 별자리. 2등급 별 하나가 전부입니다.',
    'Ind': '두루미자리와 공작자리 사이의 흐린 남쪽 별자리입니다.',
    'Lac': '백조자리와 안드로메다 사이의 작은 지그재그 모양입니다.',
    'Leo': '레굴루스를 머리로 한 낫 모양. 11월 사자자리 유성우의 복사점입니다.',
    'LMi': '사자자리 위의 흐린 별자리입니다.',
    'Lep': '오리온자리 남쪽, 사냥꾼의 발밑에 있는 토끼입니다.',
    'Lib': '전갈자리의 집게에서 갈라져 나온 황도대 별자리입니다.',
    'Lup': '전갈자리와 센타우루스 사이, 은하수에 걸친 별자리입니다.',
    'Lyn': '큰곰과 마차부 사이의 흐린 별자리. 3월 살쾡이자리 유성우의 복사점입니다.',
    'Lyr': '베가가 여름 대삼각형의 꼭짓점. 고리성운(M57)과 4월 거문고자리 유성우가 있습니다.',
    'Men': '남극 가까운 희미한 별자리. 대마젤란은하의 일부가 걸칩니다.',
    'Mic': '염소자리 남쪽의 작은 별자리입니다.',
    'Mon': '오리온과 큰개 사이의 큰 별자리. 장미성운과 크리스마스트리 성단이 있습니다.',
    'Mus': '남십자자리 남쪽의 작은 별자리입니다.',
    'Nor': '전갈자리와 제단자리 사이의 흐린 별자리입니다.',
    'Oct': '남극점을 감싸는 별자리. 8월 팔분의자리 유성우의 복사점입니다.',
    'Oph': '황도가 지나가는 13번째 별자리. 여름 은하수 중심부와 겹칩니다.',
    'Ori': '겨울 하늘의 중심. 베텔게우스·리겔과 오리온 대성운(M42), 삼태성이 있습니다.',
    'Pav': '공작. 1.9등급 알파별 하나가 남쪽 하늘에서 눈에 띕니다.',
    'Peg': '가을 사각형의 주인. 51 Pegasi에서 태양 이외 항성 주위의 첫 외계행성이 발견되었습니다.',
    'Per': '알골(식변광성)과 이중성단이 대표. 8월 페르세우스 유성우의 복사점입니다.',
    'Phe': '에리다누스자리 남쪽의 남반구 별자리입니다.',
    'Pic': '용골자리 서쪽의 흐린 별자리. 화가자리 베타의 먼지 원반이 유명합니다.',
    'Psc': '황도대 별자리로 춘분점이 이 안에 있습니다. 2027년 해왕성이 이곳에서 충을 맞습니다.',
    'PsA': '포말하우트가 이 별자리의 알파별입니다. 가을 남쪽 하늘에서 눈에 띕니다.',
    'Pup': '옛 아르고호 배의 고물. 은하수에 걸쳐 산개성단이 많습니다.',
    'Pyx': '고물자리 옆의 작은 별자리. 나침반 모양입니다.',
    'Ret': '남쪽 하늘의 작은 마름모. 은하수가 지나갑니다.',
    'Sge': '독수리자리와 여우자리 사이의 작은 화살 모양 별자리입니다.',
    'Sgr': '은하수 중심 방향. 찻주전자 모양으로, 여름철 은하수 관측의 최적지입니다.',
    'Sco': '안타레스를 심장으로 한 여름 남쪽 하늘의 상징입니다.',
    'Scl': '고래자리 남쪽. 남쪽 은하극 방향이라 희미한 은하가 많습니다.',
    'Sct': '여름 은하수 한가운데의 작은 별자리. 야생오리 성단(M11)이 있습니다.',
    'Ser': '뱀주인자리가 잡은 뱀. 머리와 꼬리가 나뉘어 있고 독수리 성운(M16)이 있습니다.',
    'Sex': '사자자리 남쪽의 흐린 별자리입니다.',
    'Tau': '알데바란과 플레이아데스·히아데스. 11월 황소자리 유성우의 복사점입니다.',
    'Tel': '남쪽왕관과 인디언자리 사이의 흐린 별자리입니다.',
    'Tri': '양자리와 페르세우스 사이의 작은 삼각형. 나선은하 M33이 있습니다.',
    'TrA': '남십자자리와 제단자리 사이의 작은 삼각형입니다.',
    'Tuc': '큰부리새. 소마젤란은하가 이 별자리 안에 있습니다.',
    'UMa': '북두칠성. 봄 저녁 북쪽 하늘의 길잡이이며, 국자 손잡이 끝이 아르크투루스를 가리킵니다.',
    'UMi': '폴라리스를 국자 끝으로 한 작은곰. 북극점을 가리키는 별자리입니다.',
    'Vel': '옛 아르고호 배의 돛. 은하수에 걸친 큰 별자리입니다.',
    'Vir': '스피카가 봄 하늘 남쪽에 빛납니다. 처녀자리 은하단이 유명합니다.',
    'Vol': '용골자리 남쪽의 흐린 남반구 별자리입니다.',
    'Vul': '백조자리 남쪽의 작은 별자리. 아령성운(M27)이 있습니다.',
}

GREEK = {
    'alf': 'α', 'bet': 'β', 'gam': 'γ', 'del': 'δ', 'eps': 'ε', 'zet': 'ζ', 'eta': 'η',
    'the': 'θ', 'iot': 'ι', 'kap': 'κ', 'lam': 'λ', 'mu': 'μ', 'nu': 'ν', 'xi': 'ξ',
    'omi': 'ο', 'pi': 'π', 'rho': 'ρ', 'sig': 'σ', 'tau': 'τ', 'ups': 'υ', 'phi': 'φ',
    'chi': 'χ', 'psi': 'ψ', 'ome': 'ω',
}


def greek_from_name(name):
    """'alf' 같은 3문자 코드가 오면 그리스 문자로."""
    n = (name or '').strip()
    if n in GREEK:
        return GREEK[n]
    return n


# ------------------------------------------------------------------ 별자리 선
def build():
    stars6 = load('stars.6.json')['features']
    stars8 = load('stars.8.json')['features']
    names = load('starnames.json')
    cons_meta = load('constellations.json')['features']
    bounds = load('constellations.bounds.json')['features']
    stell = load('stellarium-modern.json')['constellations']

    # HIP → 기본 정보
    hip = {}
    for f in stars8:           # 8등급까지 먼저 깔고 6등급으로 덮어쓴다
        ra, dec = f['geometry']['coordinates']
        pr = f['properties']
        hip[int(f['id'])] = {'ra': float(ra) % 360, 'dec': float(dec), 'mag': float(pr['mag']),
                             'bv': float(pr['bv']) if pr.get('bv') not in (None, '') else None}
    for f in stars6:
        ra, dec = f['geometry']['coordinates']
        pr = f['properties']
        hip[int(f['id'])] = {'ra': float(ra) % 360, 'dec': float(dec), 'mag': float(pr['mag']),
                             'bv': float(pr['bv']) if pr.get('bv') not in (None, '') else None}

    # 별자리 메타: 약자 → {ko, en, rank, labelRAdeg}
    meta = {}
    for f in cons_meta:
        ab = f['id']
        p = f['properties']
        if ab in meta:      # 뱀자리(Ser)가 머리/꼬리로 두 번 나온다
            continue
        meta[ab] = {'ko': clean(p.get('ko')), 'en': clean(p.get('en') or p.get('name')),
                    'rank': int(p.get('rank') or 3),
                    'labelRAdeg': float(f['geometry']['coordinates'][0]),
                    'labelDec': float(f['geometry']['coordinates'][1])}

    # 별자리 선 (Stellarium 현대 별자리 그림)
    con_lines = []          # [(abbr, [[hip,...], ...])]
    for c in stell:
        ab = c['id'].split()[-1]
        con_lines.append((ab, c['lines']))

    # 넣을 별 집합: 밝은 별 + 별자리 선에 쓰인 별
    keep = set(h for h, s in hip.items() if s['mag'] <= MAG_LIMIT)
    for ab, lines in con_lines:
        for line in lines:
            for h in line:
                keep.add(h)
    missing = [h for h in keep if h not in hip]
    if missing:
        sys.exit('좌표를 찾지 못한 HIP: %s' % missing[:10])

    # 기존 data.js 의 한국어 고유명을 좌표로 이어받는다(이름 호환 유지)
    # v3.93 — 예전 정규식은 줄 끝을 `]` 로 끝내야 했는데, 지금 저장 형식은 등급·B−V 가
    # 더 붙은 5칸(`['이름',ra,dec,mag,bv]` / bv 가 null)이라 **한 줄도 잡지 못했습니다**.
    # 그래서 재생성하면 「아르크투루스 → 아크투루스」처럼 d3-celestial 표기로 38개 이름이
    # 바뀌고, app.js 가 이름으로 찾는 밝은 별(아르크투루스 등)을 못 찾아 초기 화면 고르기에서
    # 오류가 났습니다. 이름·좌표·등급 앞 세 값만 읽도록 고쳐 기존 이름을 그대로 이어받습니다.
    existing = []
    if os.path.exists(DATA_JS):
        src = open(DATA_JS, encoding='utf-8').read()
        m = re.search(r'const stars = \[(.*?)\n  \];', src, re.S)
        if m:
            for row in re.findall(r"\['((?:[^'\\]|\\.)+)',\s*([-\d.]+),\s*([-\d.]+)", m.group(1)):
                existing.append((row[0], float(row[1]), float(row[2])))
            print('  기존 이름 %d개 이어받기' % len(existing))
    legacy = {}
    for nm, raH, dec in existing:
        ra = raH * 15.0
        best, bd = None, 9e9
        for h, s in hip.items():
            if h not in keep:
                continue
            d = math.hypot((s['ra'] - ra) * math.cos(math.radians(dec)), s['dec'] - dec)
            if d < bd:
                best, bd = h, d
        if best is not None and bd < 0.05:
            legacy[best] = nm

    # 이름 짓기
    ordered = sorted(keep)
    used = {}
    rows = []
    # v3.93 — 기존 이름(legacy)이 있는 별의 이름을, 새로 들어온 별의 d3 표기가 먼저
    #    가져가지 않도록 막습니다. (예: modern_iau 때만 연결선에 쓰였던 별이 빠지면서
    #    그 d3 표기가 있던 5.1등 별이 「알 샤라시프」를 가져가 4.5등 별이 「알 샤라시프 ²」가 됨)
    #    그런 별은 바이어·플램스티드 표기로 이름을 짓습니다.
    legacy_names = set(legacy.values())
    for h in ordered:
        s = hip[h]
        info = names.get(str(h), {})
        ko = clean(info.get('ko'))
        if ko and ko in legacy_names and legacy.get(h) != ko:
            ko = ''
        if h in legacy:
            nm = legacy[h]
        elif ko:
            nm = ko
        else:
            bayer = greek_from_name(clean(info.get('bayer')))
            flam = clean(info.get('flam'))
            var = tidy_var(clean(info.get('var')))
            c = clean(info.get('c'))
            if bayer and c:
                nm = '%s %s' % (bayer, c)
            elif flam and c:
                nm = '%s %s' % (flam, c)
            elif var and c:
                nm = '%s %s' % (var, c)
            else:
                nm = 'HIP %d' % h
        base, k = nm, 2
        while nm in used:
            nm = '%s %s' % (base, '²' if k == 2 else str(k))
            k += 1
        used[nm] = h
        rows.append((nm, s['ra'], s['dec'], s['mag'], s['bv'], h))

    idx = {r[5]: i for i, r in enumerate(rows)}
    # 적경 정렬(0h→24h)로 보기 좋게
    order = sorted(range(len(rows)), key=lambda i: rows[i][1])
    remap = {old: new for new, old in enumerate(order)}
    rows = [rows[i] for i in order]
    idx = {h: remap[i] for h, i in idx.items()}

    # 별자리 객체
    out_cons = []
    for ab, lines in con_lines:
        if ab not in meta:
            print('  ! 메타 없음', ab)
            continue
        m = meta[ab]
        segs = []
        pts = []
        for line in lines:
            hs = [h for h in line if h in idx]
            for a, b in zip(hs, hs[1:]):
                segs.append([idx[a], idx[b]])
            pts.extend(hs)
        if not segs:
            continue
        # 라벨 위치: d3-celestial 값이 선 중심에서 25° 넘게 벗어나면 선 중심을 쓴다
        vec = [0, 0, 0]
        seen = set()
        for h in pts:
            if h in seen:
                continue
            seen.add(h)
            s = hip[h]
            a, d = math.radians(s['ra']), math.radians(s['dec'])
            vec[0] += math.cos(d) * math.cos(a)
            vec[1] += math.cos(d) * math.sin(a)
            vec[2] += math.sin(d)
        cra = math.degrees(math.atan2(vec[1], vec[0])) % 360
        cdec = math.degrees(math.asin(vec[2] / (math.sqrt(sum(v * v for v in vec)) or 1)))
        lra = m['labelRAdeg'] % 360
        ldec = m['labelDec']
        sep = math.degrees(math.acos(max(-1, min(1,
            math.sin(math.radians(ldec)) * math.sin(math.radians(cdec)) +
            math.cos(math.radians(ldec)) * math.cos(math.radians(cdec)) *
            math.cos(math.radians(lra - cra))))))
        if sep > 25:
            lra, ldec = cra, cdec
        out_cons.append({
            'abbr': ab, 'name': m['ko'], 'en': m['en'], 'rank': m['rank'],
            'raH': round(lra / 15.0, 3), 'decD': round(ldec, 1),
            'lines': segs, 'hips': pts,
        })

    # 면적·순위 (경계 다각형의 구면 면적)
    area = {}
    for f in bounds:
        ab = f['id']
        total = 0.0
        g = f['geometry']
        polys = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
        for poly in polys:
            for ring in poly:
                # 0h 경계를 넘는 변은 경도를 이어 붙여(unwrap) 계산한다
                rr = [ring[0]]
                for pt in ring[1:]:
                    lon, lat = float(pt[0]), float(pt[1])
                    prev = rr[-1][0]
                    while lon - prev > 180:
                        lon -= 360
                    while lon - prev < -180:
                        lon += 360
                    rr.append([lon, lat])
                if rr[0] != rr[-1]:
                    rr.append(rr[0])
                for (x1, y1), (x2, y2) in zip(rr, rr[1:]):
                    total += math.radians(x2 - x1) * (2 + math.sin(math.radians(y1)) + math.sin(math.radians(y2)))
        area[ab] = abs(total) / 2 * (180 / math.pi) ** 2
    ranking = sorted(area, key=lambda a: -area[a])

    # 가장 밝은 별 · 계절
    def brightest(ab):
        cand = [(s['mag'], h) for h, s in hip.items()
                if clean(names.get(str(h), {}).get('c')) == ab and s['mag'] <= 6.2]
        if not cand:
            return None, None
        mag, h = min(cand)
        info = names.get(str(h), {})
        nm = clean(info.get('ko')) or ('%s %s' % (greek_from_name(clean(info.get('bayer'))), ab))
        return clean(nm) or ('HIP %d' % h), mag

    def season_of(raH):
        # 21시(KST)에 남중 고도가 가장 높은 달 = 가장 잘 보이는 달
        best_m, best_alt = 1, -99
        lat = math.radians(35.5)
        for mo in range(1, 13):
            # 태양 황경 근사 → 적경
            n = (mo - 1) * 30.4 + 15
            lam = math.radians((n - 79.5) * 0.9856 + 0.0)
            ra_sun = math.degrees(math.atan2(math.cos(math.radians(23.44)) * math.sin(lam), math.cos(lam))) % 360
            lst = (ra_sun + 9 * 15) % 360      # 21시 지방항성시 ≈ 태양적경 + 9h
            ha = math.radians(((lst - raH * 15 + 540) % 360) - 180)
            dec = 0  # 근사: 적위는 별자리 라벨 값 사용
            alt = math.degrees(math.asin(math.cos(dec) * math.cos(ha)))
            if alt > best_alt:
                best_alt, best_m = alt, mo
        return best_m

    for c in out_cons:
        ab = c['abbr']
        c['area'] = int(round(area.get(ab, 0)))
        c['areaRank'] = ranking.index(ab) + 1 if ab in ranking else None
        nm, mag = brightest(ab)
        c['bright'] = nm
        c['brightMag'] = mag
        bm = season_of(c['raH'])
        c['bestMonth'] = bm
        c['season'] = ('겨울' if bm in (12, 1, 2) else '봄' if bm in (3, 4, 5)
                       else '여름' if bm in (6, 7, 8) else '가을')
        c['desc'] = DESC.get(ab, '')

    # ------------------------------------------------------------- JS 출력
    L = []
    L.append('  /* ------------------------------------------------- 전천 지도용 별 목록 */')
    L.append('  // [이름, 적경(시간), 적위(도), 등급, B−V 색지수]')
    L.append('  // 출처: d3-celestial(HYG 기반) J2000 카탈로그, 등급 %.1f 이하 + 별자리 선에 쓰인 별. 자동 생성(tools/gen_sky_data.py).' % MAG_LIMIT)
    L.append('  const stars = [')
    chunk = []
    for nm, ra, dec, mag, bv, h in rows:
        chunk.append("['%s',%.4f,%.4f,%.2f,%s]" % (js_str(nm), ra / 15.0, dec, mag,
                                                  ('%.2f' % bv) if bv is not None else 'null'))
        if len(chunk) == 6:
            L.append('    ' + ', '.join(chunk) + ',')
            chunk = []
    if chunk:
        L.append('    ' + ', '.join(chunk))
    L.append('  ];')
    L.append('')
    L.append('  /* ------------------------------------------------------- 별자리 88종 */')
    L.append("  // name: 한국어, en: 영어, abbr: IAU 약자, rank: 1(대표)~3(세부), raH/decD: 이름 위치,")
    L.append('  // lines: 위 stars 배열의 인덱스 쌍, areaRank: 면적 순위, bestMonth: 가장 잘 보이는 달')
    L.append('  const constellations = [')
    for c in sorted(out_cons, key=lambda x: x['name']):
        L.append("    { name: '%s', en: '%s', abbr: '%s', rank: %d, raH: %.3f, decD: %.1f, area: %d, areaRank: %d,"
                 % (js_str(c['name']), js_str(c['en']), c['abbr'], c['rank'], c['raH'], c['decD'], c['area'], c['areaRank'] or 0))
        L.append("      bright: '%s', brightMag: %s, season: '%s', bestMonth: %d,"
                 % (js_str(c['bright']), ('%.2f' % c['brightMag']) if c['brightMag'] is not None else 'null', c['season'], c['bestMonth']))
        L.append("      desc: '%s'," % js_str(c['desc']))
        segs = c['lines']
        parts = []
        for a, b in segs:
            parts.append('[%d,%d]' % (a, b))
        body = ', '.join(parts)
        L.append('      lines: [' + body + '] },')
    L.append('  ];')
    new_block = '\n'.join(L)

    src = open(DATA_JS, encoding='utf-8').read()
    start = src.index('  /* ------------------------------------------------- 전천 지도용 별 목록 */')
    end = src.index('  /* --------------------------------------------------------- 2026~2027 천문 캘린더 */')
    src = src[:start] + new_block + '\n\n' + src[end:]
    open(DATA_JS, 'w', encoding='utf-8').write(src)

    print('별 %d개 · 별자리 %d개 · data.js 갱신' % (len(rows), len(out_cons)))
    print('등급 %.1f 이하: %d개' % (MAG_LIMIT, sum(1 for r in rows if r[3] <= MAG_LIMIT)))
    names_no_desc = [c['abbr'] for c in out_cons if not c['desc']]
    if names_no_desc:
        print('! 설명 없는 별자리', names_no_desc)
    no_line = [c for c in out_cons if len(c['lines']) < 2]
    if no_line:
        print('! 선이 거의 없는 별자리', [(c['abbr'], len(c['lines'])) for c in no_line])


if __name__ == '__main__':
    build()
