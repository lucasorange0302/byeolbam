#!/usr/bin/env python3
"""NASA Image Library 후보 필터 프로토타입 — gallery.js 의 relevant() 규칙을 파이썬으로 재현해
실제 응답으로 검증한다."""
import json, re, sys, urllib.parse, urllib.request

BAD = re.compile(r"""(
    las\s*vegas | nevada | casino | downtown | city\b | airport | aerial |
    aircraft | airplane | bomber | fighter | turret | missile | rocket | launch | liftoff |
    hangar | assembly | clean\s*room | facility | building | museum | exhibit | library | booth |
    crew\b | astronaut | spacecraft | capsule\b | space\s*station |
    history\s*of |
    artist | illustration | "artist's concept" | concept | artwork | painting | drawing | sketch |
    diagram | chart\b | infographic | poster | logo | banner | emblem |
    rendering | simulated | simulation | computer[- ]generated |
    portrait | selfie | people | team\b | press\b | briefing | conference | ceremony | award |
    headquarters | portrait | cockpit | wing\b | engine | wind\s*tunnel
)""", re.I | re.X)

ASTRO = re.compile(r"""(
    nebula | galaxy | galaxies | cluster | star\b | stars\b | stellar | supernova | remnant |
    pulsar | quasar | comet | asteroid | meteor | planet | moon\b | cosmic | universe |
    astronom | telescope | hubble | webb | jwst | spitzer | chandra | galex | herschel |
    observatory | infrared | ultraviolet | x-ray | radio\b | light-year | parsec |
    deep field | sky\b | eclipse | occultation | photosphere | corona | disk\b |
    messier | ngc | ic\b | magellanic | milky way |
    jupiter | saturn | mars\b | venus | mercury | uranus | neptune | pluto | ceres |
    europa | ganymede | callisto | io\b | titan | enceladus | triton
)""", re.I | re.X)

TELESCOPE = re.compile(r'(hubble|webb|jwst|spitzer|chandra|galex|herschel|observatory|telescope|stsc|eso)', re.I)
ADMIN = re.compile(r'^(ARC|HQ|KSC|JSC|LRC|SSC|DFRC|AFRC|GRC|LaRC)-', re.I)


def word_match(text, token):
    return re.search(r'(^|[^a-z0-9])' + re.escape(token) + r'([^a-z0-9]|$)', text, re.I) is not None


def api(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'byeolneoul/1.0'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def search(q, n=10):
    u = ('https://images-api.nasa.gov/search?media_type=image&page_size=%d&q=%s'
         % (n, urllib.parse.quote(q)))
    return api(u)['collection']['items']


GENERIC = set('nebula galaxy galaxies cluster star stars stellar planetary supernova remnant '
              'infrared ultraviolet light x ray cosmic deep field sky'.split())


def anchors(q):
    toks = [t for t in re.split(r'\s+', q.lower()) if len(t) > 2]
    return [t for t in toks if t not in GENERIC] or toks


def judge(md, q):
    title = md.get('title') or ''
    desc = md.get('description') or ''
    kw = ' '.join(md.get('keywords') or [])
    text = ' '.join([title, desc, kw])
    low = text.lower()
    why = []
    if not title:
        return False, 'no title'
    if ADMIN.match(str(md.get('nasa_id') or '')):
        return False, 'admin id'
    m = BAD.search(low)
    if m:
        return False, 'bad:' + m.group(0)
    if not ASTRO.search(low):
        return False, 'not astro'
    toks = [t for t in re.split(r'\s+', q.lower()) if len(t) > 2]
    if not toks:
        return False, 'no token'
    if not all(word_match(low, t) for t in toks):
        return False, 'token miss'
    anc = anchors(q)
    if not any(word_match((title + ' ' + kw).lower(), t) for t in anc):
        return False, 'not subject'
    return True, 'ok' + (' +tel' if TELESCOPE.search(low) else '')


def run(queries):
    for q in queries:
        print('\n########', q)
        try:
            items = search(q, 10)
        except Exception as e:
            print('  !', e)
            continue
        keep = 0
        for it in items:
            md = it['data'][0]
            ok, why = judge(md, q)
            if ok:
                keep += 1
                print('  ✓ %-30s %s' % ((md.get('title') or '')[:52], why))
            else:
                print('  ✗ %-30s %s | %s' % ((md.get('title') or '')[:52], why,
                                             (md.get('description') or '')[:60].replace('\n', ' ')))
        print('  → 채택 %d / %d' % (keep, len(items)))


if __name__ == '__main__':
    run(sys.argv[1:] or ['Vega', 'Orion Nebula', 'Messier 42', 'Andromeda Galaxy', 'Pleiades'])
