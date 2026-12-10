#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""README.md → data-notices.js — 「공지사항 · 업데이트 기록」 자료 만들기

README 의 `## ... — ...` 절(업데이트 기록)을 버전·날짜·한 줄 제목·요점으로 바꿉니다.
요점은 각 절의 `### ...` 소제목을 그대로 쓰되, 번호(①②)·(v3.xxx) 표기와
검증 절은 빼고 최대 4개만 남깁니다. 소제목이 없는 절은 첫 문단 두 문장을 씁니다.

  python3 tools/make_notices.py            # astronomy-site/data-notices.js 새로 씀
"""
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
README = ROOT / 'README.md'
OUT = ROOT / 'data-notices.js'

VER_RE = re.compile(r'v(\d+)\.(\d+)')
DATE_RE = re.compile(r'^(20\d\d)-(\d\d)-(\d\d)')
NUM_RE = re.compile(r'\((\d+(?:\.\d+)?)\)')
CIRCLED = '①②③④⑤⑥⑦⑧⑨⑩⑪⑫'


def clean(s):
    s = re.sub(r'`([^`]*)`', r'\1', s)
    s = re.sub(r'\*\*([^*]*)\*\*', r'\1', s)
    s = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', s)
    s = re.sub(r'\\([.$*_])', r'\1', s)
    s = s.replace('&amp;', '&')
    s = re.sub(r'남현님(\s*전용)?', '관리자', s)      # 공개 화면 — 이름 대신 역할로
    return re.sub(r'\s+', ' ', s).strip()


def strip_head(s):
    """①·v3.xxx·— 새 기능 같은 머리표를 걷어 냅니다."""
    s = s.strip()
    s = re.sub(r'^[' + CIRCLED + r']\s*', '', s)
    s = re.sub(r'\([^()]*v\d+\.\d+[^()]*\)', '', s)      # (v3.129)·(새 기능 · v3.129) 통째로
    s = re.sub(r'\s*[\(\[]([^()\[\]]*)$', '', s)            # 열린 괄호가 닫히지 않은 채 끝나면 그 조각
    s = s.strip()
    s = re.sub(r'^[①②③④⑤⑥⑦⑧⑨⑩]\s*', '', s)
    s = s.strip(' —·')
    return s

NOISE = re.compile(r'^(새 파일|문구|검증|확인|참고|남긴|점검 방식|테스트|적용|배포|문서|파일 구성|실행 방법|라이브 사이트|기능 전체|정확도|검증 기록)')
LEAD = re.compile(r'^(발견·수정|점검·수정|수정|개선|고침|새 기능|신규|변경|작업)\s*[①-⑩]?\s*[—:]?\s*')
EMOJI = re.compile(r'^[^0-9A-Za-z가-힣]+')


def is_noise(t):
    return bool(NOISE.match(EMOJI.sub('', t).strip()))


def strip_internal(t):
    """내부 사정(제보 번호·첨부 파일 이름·관리자 표시)은 공개 화면에 내보내지 않습니다.

    README 는 작업 기록이라 `(관리자 제보 #19371)` · `(#18266, #18271)` ·
    `(#18514, IMG_2803)` 같은 꼬리표가 붙습니다. 공지사항은 사용자가 읽는 화면이니
    그 꼬리표를 통째로 걷어 내고, 괄호 밖에 남은 번호·파일 이름도 지웁니다(v3.130).
    """
    t = re.sub(r'\s*[\(\[][^\)\]]*(?:#\d{3,}|IMG_[0-9A-Za-z]+|제보)[^\)\]]*[\)\]]', '', t)
    t = re.sub(r'\s*#\d{3,}', '', t)
    t = re.sub(r'\s*IMG_[0-9A-Za-z]+', '', t)
    t = re.sub(r'\s*[\(\[][^\)\]]*관리자[^\)\]]*[\)\]]', '', t)
    t = re.sub(r'\s*[·—,\-]\s*관리자\s*전용', '', t)          # 「… — 관리자 전용」 작업 메모
    t = re.sub(r'\s*관리자\s*전용', '', t)
    t = re.sub(r'\s*[·—,\-]\s*관리자\s*$', '', t)          # 끝에 흘린 역할 이름
    t = re.sub(r'\s*[·—,]\s*$', '', t)
    return t


def clean_point(t):
    t = clean(strip_head(t))
    t = strip_internal(t)                            # 제보 번호·첨부 이름은 뺍니다
    t = re.sub(r'\s*「?v\d+\.\d+」?', '', t)
    t = LEAD.sub('', t)
    t = re.sub(r'^[①②③④⑤⑥⑦⑧⑨⑩]\s*', '', t)
    t = re.sub(r'^\d+[)\]]\s*', '', t)                     # 1) 2) 같은 목록 번호
    t = re.sub(r'^\d+\.\s+', '', t)
    t = re.sub(r'\s*[\(\[]([^()\[\]]*)$', '', t)
    t = t.replace(' — ', ' · ').strip(' —·:;')
    return t


def clean_title(t):
    t = clean(t)
    t = re.sub(r'\bv\d+\.\d+\b\s*', '', t, count=1)     # 제목 앞의 버전은 따로 보여 줍니다
    t = re.sub(r'\s*「v\d+\.\d+」', '', t)
    t = re.sub(r'\s*수정판\s*[「』『"]?\s*[」』『"]?', '', t)
    t = re.sub(r'[「『]\s*[」』]', '', t)                       # 빈 괄호
    t = re.sub(r'[\s·,—-]*[「『」』(\[]+\s*$', '', t)            # 끝에 남은 괄호 조각
    t = re.sub(r'\s*\(남현님[^)]*\)', '', t)
    t = t.strip(' —·')
    if len(t) > 96:
        cut = t[:96]
        p = cut.rfind(' · ')
        t = (cut[:p] if p > 40 else cut).rstrip(' ·') + ' …'
    return t


def parse():
    text = README.read_text(encoding='utf-8')
    lines = text.split('\n')
    heads = [(i, l) for i, l in enumerate(lines) if l.startswith('## ')]
    items = []
    for k, (i, h) in enumerate(heads):
        body_end = heads[k + 1][0] if k + 1 < len(heads) else len(lines)
        body = lines[i + 1:body_end]
        head = h[3:].strip()
        m = DATE_RE.match(head)
        if not m:
            continue
        date = '%s-%s-%s' % (m.group(1), m.group(2), m.group(3))
        rest = head[m.end():].strip(' —-·')
        vm = VER_RE.search(rest)
        ver = ('%s.%s' % (vm.group(1), vm.group(2))) if vm else ''
        nm = NUM_RE.search(rest)
        num = nm.group(1) if nm else ''
        # 제목 = — 뒤
        title = rest
        if '—' in rest:
            title = rest.split('—', 1)[1]
        elif ' - ' in rest:
            title = rest.split(' - ', 1)[1]
        title = clean_title(strip_internal(title))
        # 요점 = ### 소제목
        pts = []
        for l in body:
            if l.startswith('### '):
                raw = l[4:]
                if is_noise(clean(strip_head(raw))):
                    continue
                t = clean_point(raw)
                if len(t) < 4 or is_noise(t):
                    continue
                pts.append(t)
        pts = pts[:4]
        if not pts:
            # 소제목이 없으면 첫 문단의 문장
            para = []
            for l in body:
                s = l.strip()
                if not s:
                    if para:
                        break
                    continue
                if s.startswith(('|', '```', '>')):
                    continue
                para.append(s)
            t = clean(' '.join(para))
            pts = [x.strip() for x in re.split(r'(?<=다\.)\s+|(?<=\.)\s+(?=[A-Z가-힣])', t) if x.strip()][:3]
        items.append({'date': date, 'v': ver, 'n': num, 'title': title, 'points': pts,
                      'head': clean(head)})
    return items


def main():
    items = parse()
    # README 는 최신이 위 — 그대로 두고 i 를 매깁니다(화면도 최신이 위).
    for k, it in enumerate(items):
        it['i'] = k
    data = {'generated': items[0]['date'] if items else '', 'items': items}
    js = ('/* data-notices.js — README.md 에서 자동 생성(tools/make_notices.py).\n'
          '   「공지사항 · 업데이트 기록」 화면이 읽습니다. 생성 %s · %d개 */\n'
          'window.PARALLAX_NOTICES = %s;\n' % (data['generated'], len(items),
                                               json.dumps(data, ensure_ascii=False, indent=1)))
    OUT.write_text(js, encoding='utf-8')
    print('wrote', OUT, len(items), 'items', round(len(js) / 1024, 1), 'KB')
    for it in items[:6]:
        print(' ', it['v'] or '—', it['date'], '|', it['title'][:50], '|', len(it['points']), 'pts')


if __name__ == '__main__':
    main()
