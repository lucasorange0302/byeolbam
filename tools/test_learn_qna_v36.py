#!/usr/bin/env python3
"""별너울 v3.6 — 학습관 「🤔 왜 그럴까? 천문 Q&A」 코너 검증

  로컬    : python3 tools/test_learn_qna_v36.py
  실서버  : python3 tools/test_learn_qna_v36.py https://parallax-kr.vercel.app/

확인하는 것
  [1] 학습관 탭 3개(교육과정 · 🤔 Q&A · 천문학사) — 코너 전환이 서로를 가리지 않는다
  [2] 올베르스의 역설 카드 — 138억 년 · 빛의 속도 · 팽창 · 적색편이 · 우주배경복사 2.7K · 별의 수명
  [3] Q&A 30개 전부 펼침 — 한 줄 결론 · 쉬운 이유 2~3가지 · (오개념/단원/도감/관련 질문 중 1개 이상)
  [4] 질문 검색 — '올베르스'·'달'·'블랙홀'·'망원경'·없는 말 + 지우기
  [5] 분류 필터 — 전체 30 · 밤하늘 6 · 달·태양 7 · 별 4 · 은하·우주 6 · 관측 7 (필터+검색 동시)
  [6] 모두 펼치기 / 모두 접기
  [7] 더 알아보기 — 관련 학습 단원(#lu-…) 이동, 기존 단원 번호·앵커 그대로
  [8] 더 알아보기 — 관련 도감 천체 모달
  [9] 레드라이트 모드 대비 ≥ 4.5:1
  [10] 모바일 390 · 데스크톱 1280 가로 넘침 0px
  [11] 버전 표기(별너울 v3.72 · release 37) · ?qna= 딥링크
  [12] 콘솔 오류 0건
"""
import sys, re, pathlib, functools, http.server, socketserver, threading

from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else None
SHOTS = pathlib.Path(__file__).resolve().parent / 'out'
SHOTS.mkdir(parents=True, exist_ok=True)

if URL:
    BASE = URL if URL.endswith('/') else URL + '/'
    HOST = re.sub(r'[^a-z0-9]+', '-', BASE.split('//')[1].split('/')[0].lower())
    HOST = 'byeolneoul' if 'vercel' in HOST else ('pages' if 'github' in HOST else HOST)
    srv = None
else:
    PORT = 8796
    ROOT = str(pathlib.Path(__file__).resolve().parent.parent)

    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

    socketserver.ThreadingTCPServer.allow_reuse_address = True
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', PORT), functools.partial(Q, directory=ROOT))
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    BASE = 'http://127.0.0.1:%d/' % PORT
    HOST = 'local'

PASS, FAIL = [], []


def check(name, cond, info=''):
    (PASS if cond else FAIL).append(name)
    print(('  OK   ' if cond else '  FAIL ') + name + (('  ' + str(info)) if info and not cond else ''))


def contrast(rgb1, rgb2):
    def lum(c):
        v = [x / 255 for x in c]
        v = [(x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4) for x in v]
        return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]
    a, b = lum(rgb1), lum(rgb2)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


def parse_rgb(s):
    return tuple(int(float(x)) for x in s[s.find('(') + 1:s.find(')')].split(',')[:3])


def boot(pg, url):
    pg.goto(url, wait_until='load')
    pg.wait_for_timeout(2300)
    pg.evaluate("""() => {
      const fv = document.getElementById('firstVisit');
      if (fv && !fv.hidden) { const k = fv.querySelector('[data-fv="keep"]'); if (k) k.click(); }
      const w = document.getElementById('bwWelcome'); if (w) { const x = w.querySelector('[data-bww-close]'); if (x) x.click(); }
    }""")
    pg.wait_for_timeout(400)


CATS = [('', 30), ('night', 6), ('moonsun', 7), ('star', 4), ('galaxy', 6), ('obs', 7)]


def main():
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True, device_scale_factor=2)
        errs = []
        pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
        pg.on('console', lambda m: errs.append('console: ' + m.text) if m.type == 'error' else None)
        pg.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');localStorage.setItem('ob.regionSeen','1');}catch(e){}")
        boot(pg, BASE + 'mobile.html#learn')

        # ------------------------------------------------ [1] 코너(탭) 전환
        print('\n[1] 학습관 탭 3개 · Q&A 코너')
        tabs = pg.evaluate("""() => Array.from(document.querySelectorAll('.learn-tab')).map(t => ({
          k: t.getAttribute('data-learn-tab'), t: t.textContent.replace(/\\s+/g, ' ').trim() }))""")
        check('탭이 3개다 (교육과정 · Q&A · 천문학사)', [t['k'] for t in tabs] == ['curriculum', 'qna', 'history'], tabs)
        qtab = [t for t in tabs if t['k'] == 'qna']
        check('탭 이름이 「🤔 왜 그럴까? 천문 Q&A」', bool(qtab) and '왜 그럴까' in qtab[0]['t'] and 'Q&A' in qtab[0]['t'], qtab)
        check('처음에는 Q&A 패널이 숨겨져 있다', pg.evaluate("() => document.getElementById('learnQna').hidden"))
        check('처음에는 교육과정 패널이 보인다', pg.evaluate("() => !document.getElementById('learnCurriculum').hidden"))
        pg.click('.learn-tab[data-learn-tab="qna"]')
        pg.wait_for_timeout(600)
        st = pg.evaluate("""() => ({
          qna: !document.getElementById('learnQna').hidden,
          cur: document.getElementById('learnCurriculum').hidden,
          his: document.getElementById('learnHistory').hidden,
          active: document.querySelector('.learn-tab.is-active').getAttribute('data-learn-tab'),
          sel: document.querySelector('.learn-tab[data-learn-tab="qna"]').getAttribute('aria-selected'),
          cards: document.querySelectorAll('#learnQnaBody .qna-card').length,
          note: (document.getElementById('qnaNote') || {}).textContent
        })""")
        check('Q&A 탭을 누르면 Q&A만 보인다', st['qna'] and st['cur'] and st['his'] and st['active'] == 'qna', st)
        check('탭 aria-selected 가 따라온다', st['sel'] == 'true', st['sel'])
        check('질문 카드 30개가 그려졌다', st['cards'] == 30, st['cards'])
        check('상태줄에 질문 30개 표시', '질문 30개' in (st['note'] or ''), st['note'])
        pg.screenshot(path=str(SHOTS / ('qna-v36-%s-list.png' % HOST)))

        # ------------------------------------------------ [2] 올베르스의 역설
        print('\n[2] 올베르스의 역설 — 필수 키워드')
        ob = pg.evaluate("""() => {
          const c = document.getElementById('qa-olbers');
          if (!c) return null;
          const body = c.querySelector('.qna-body');
          if (body.hidden) c.querySelector('.qna-head').click();
          return { q: c.querySelector('.qna-q').textContent, tag: c.querySelector('.qna-tag').textContent,
                   text: c.innerText };
        }""")
        check('첫 카드가 「우주는 왜 별로 둘러싸여 있는데 밤하늘은 어두울까?」', bool(ob) and '우주는 왜 별로 둘러싸여 있는데' in ob['q'], ob and ob['q'])
        check('  태그 「올베르스의 역설」', bool(ob) and '올베르스' in ob['tag'], ob and ob['tag'])
        for kw in ['138억', '빛의 속도', '팽창', '적색편이', '우주배경복사', '2.7K', '수명']:
            check('  키워드 「%s」' % kw, bool(ob) and kw in ob['text'])
        check('  한 줄 결론이 있다', pg.evaluate("() => !!document.querySelector('#qa-olbers .qna-one')"))
        check('  쉬운 이유 3가지', pg.evaluate("() => document.querySelectorAll('#qa-olbers .qna-why li').length") == 3)
        pg.evaluate("() => document.getElementById('qa-olbers').scrollIntoView({block:'start'})")
        pg.wait_for_timeout(350)
        pg.screenshot(path=str(SHOTS / ('qna-v36-%s-olbers.png' % HOST)))
        pg.evaluate("() => document.querySelector('#qa-olbers .qna-head').click()")
        pg.wait_for_timeout(200)

        # ------------------------------------------------ [3] 30개 전부 펼침
        print('\n[3] Q&A 30개 — 펼침 구조')
        ids = pg.evaluate("() => Array.from(document.querySelectorAll('#learnQnaBody .qna-card')).map(c => c.id)")
        check('카드 id 30개가 중복 없이 있다', len(ids) == 30 and len(set(ids)) == 30, len(ids))
        bad = []
        weak = []
        for cid in ids:
            r = pg.evaluate("""(id) => {
              const c = document.getElementById(id);
              c.querySelector('.qna-head').click();
              const body = c.querySelector('.qna-body');
              const out = { open: c.classList.contains('is-open') && !body.hidden,
                            one: (c.querySelector('.qna-one') || {}).textContent || '',
                            whys: Array.from(c.querySelectorAll('.qna-why li')).map(li => (li.querySelector('b') || {}).textContent || ''),
                            ps: Array.from(c.querySelectorAll('.qna-why li p')).map(p => p.textContent.length),
                            go: c.querySelectorAll('.qna-go').length,
                            mis: !!c.querySelector('.qna-mis'),
                            learn: c.querySelectorAll('[data-qlearn]').length,
                            obj: c.querySelectorAll('[data-qobj]').length,
                            rel: c.querySelectorAll('[data-qrel]').length,
                            chars: body.innerText.length,
                            junk: /NaN|undefined|\\[object/.test(body.innerHTML) };
              c.querySelector('.qna-head').click();
              return out;
            }""", cid)
            if not r['open'] or r['junk'] or len(r['one']) < 30 or r['chars'] < 400:
                bad.append((cid, r))
            if not (2 <= len(r['whys']) <= 3) or min(r['ps']) < 20 or not (r['mis'] or r['learn'] or r['obj'] or r['rel']):
                weak.append((cid, len(r['whys']), r['ps'], r['mis'], r['learn'], r['obj'], r['rel']))
        check('30개 모두 펼쳐지고 본문이 400자 이상 · NaN 없음', not bad, bad[:2])
        check('30개 모두 쉬운 이유 2~3가지 + 더 알아보기(오개념/단원/도감/관련 질문)', not weak, weak[:3])

        # ------------------------------------------------ [4] 검색
        print('\n[4] 질문 검색')
        def search(q, wait=520):
            pg.fill('#qnaSearch', q)
            pg.wait_for_timeout(wait)
            return pg.evaluate("""() => ({
              n: document.querySelectorAll('#qnaList .qna-card').length,
              qs: Array.from(document.querySelectorAll('#qnaList .qna-q')).map(e => e.textContent),
              note: (document.getElementById('qnaNote') || {}).textContent,
              clear: !document.getElementById('qnaSearchClear').hidden })""")
        r = search('올베르스')
        check('「올베르스」 → 1개', r['n'] == 1 and '우주는 왜 별로' in (r['qs'][0] if r['qs'] else ''), r)
        check('  지우기 버튼이 보인다', r['clear'])
        r = search('달')
        check('「달」 → 6개 이상', r['n'] >= 6 and any('달은 왜 항상' in q for q in r['qs']), r['n'])
        r = search('블랙홀')
        check('「블랙홀」 → 블랙홀 시간 카드 포함', r['n'] >= 1 and any('시간이 왜 느려질까' in q for q in r['qs']), r['qs'])
        r = search('망원경')
        check('「망원경」 → 배율 카드 포함', r['n'] >= 1 and any('배율' in q for q in r['qs']), r['qs'])
        r = search('반짝')
        check('「반짝」 → 별 반짝임 카드 포함', r['n'] >= 1 and any('반짝' in q for q in r['qs']), r['qs'])
        r = search('없는말zzz')
        check('없는 말 → 0개 + 안내 문구', r['n'] == 0 and pg.evaluate("() => !!document.querySelector('#qnaList .qna-empty')"), r)
        pg.click('#qnaSearchClear')
        pg.wait_for_timeout(400)
        check('지우기 → 다시 30개', pg.evaluate("() => document.querySelectorAll('#qnaList .qna-card').length") == 30)

        # ------------------------------------------------ [5] 분류 필터
        print('\n[5] 분류 필터 — 전체/밤하늘/달·태양/별/은하·우주/관측')
        chips = pg.evaluate("""() => Array.from(document.querySelectorAll('#qnaCats [data-qcat]')).map(c => ({
          k: c.getAttribute('data-qcat'), t: c.textContent.replace(/\\s+/g, ' ').trim() }))""")
        check('분류 칩 6개', [c['k'] for c in chips] == [c[0] for c in CATS], chips)
        for key, want in CATS:
            got = pg.evaluate("""(k) => {
              const b = document.querySelector('#qnaCats [data-qcat="' + k + '"]');
              b.click();
              return { n: document.querySelectorAll('#qnaList .qna-card').length,
                       cats: Array.from(new Set(Array.from(document.querySelectorAll('#qnaList .qna-card')).map(c => c.getAttribute('data-cat')))),
                       chip: b.textContent.replace(/\\s+/g, ' ').trim() };
            }""", key)
            ok = got['n'] == want and (key == '' or got['cats'] == [key])
            check('  %-6s %d개' % (key or '전체', want), ok, got)
        # 필터 + 검색
        pg.evaluate("() => document.querySelector('#qnaCats [data-qcat=\"moonsun\"]').click()")
        pg.wait_for_timeout(250)
        r = search('달')
        check('「달·태양」 + 검색 「달」 → 달 관련만', r['n'] >= 2 and pg.evaluate(
            "() => Array.from(document.querySelectorAll('#qnaList .qna-card')).every(c => c.getAttribute('data-cat') === 'moonsun')"), r['n'])
        pg.click('#qnaSearchClear')
        pg.wait_for_timeout(200)
        pg.evaluate("() => document.querySelector('#qnaCats [data-qcat=\"\"]').click()")
        pg.wait_for_timeout(300)

        # ------------------------------------------------ [6] 모두 펼치기/접기
        print('\n[6] 모두 펼치기 · 모두 접기')
        pg.click('#qnaOpenAll')
        pg.wait_for_timeout(450)
        r = pg.evaluate("""() => ({ open: document.querySelectorAll('#qnaList .qna-card.is-open').length,
                                    label: document.getElementById('qnaOpenAll').textContent.trim() })""")
        check('모두 펼치기 → 30개 열림', r['open'] == 30 and '접기' in r['label'], r)
        pg.click('#qnaOpenAll')
        pg.wait_for_timeout(450)
        r = pg.evaluate("""() => ({ open: document.querySelectorAll('#qnaList .qna-card.is-open').length,
                                    label: document.getElementById('qnaOpenAll').textContent.trim() })""")
        check('모두 접기 → 0개', r['open'] == 0 and '펼치기' in r['label'], r)

        # ------------------------------------------------ [7] 관련 학습 단원
        print('\n[7] 더 알아보기 — 관련 학습 단원')
        pg.evaluate("""() => { const c = document.getElementById('qa-olbers');
          if (!c.classList.contains('is-open')) c.querySelector('.qna-head').click(); }""")
        pg.wait_for_timeout(250)
        pg.click('#qa-olbers [data-qlearn]')
        pg.wait_for_timeout(900)
        r = pg.evaluate("""() => {
          const open = document.querySelector('#learnUnits .learn-unit.is-open');
          return { tab: document.querySelector('.learn-tab.is-active').getAttribute('data-learn-tab'),
                   cur: !document.getElementById('learnCurriculum').hidden,
                   title: open ? open.querySelector('.lu-title').textContent : null,
                   id: open ? open.id : null,
                   body: open ? !open.querySelector('.learn-unit-body').hidden : false }; }""")
        check('단원 버튼 → 교육과정 탭으로 이동하고 단원이 열린다',
              r['tab'] == 'curriculum' and r['cur'] and r['body'], r)
        check('  「허블-르메트르 법칙과 우주 팽창」 단원', bool(r['title']) and '허블-르메트르' in r['title'], r['title'])
        check('  주소 id 가 #lu-… 그대로', bool(r['id']) and bool(re.match(r'^lu-[a-z]+-\d+$', r['id'] or '')), r['id'])
        pg.screenshot(path=str(SHOTS / ('qna-v36-%s-to-unit.png' % HOST)))
        # 기존 단계별 단원 수·앵커 회귀
        counts = {}
        for lv in ['elementary', 'middle', 'high', 'fusion', 'college']:
            pg.evaluate("(lv) => document.querySelector('.learn-level[data-level=\"' + lv + '\"]').click()", lv)
            pg.wait_for_timeout(220)
            counts[lv] = pg.evaluate("() => document.querySelectorAll('#learnUnits .learn-unit').length")
        check('  기존 단원 수 5 / 6 / 15 / 10 / 25 그대로', counts == {'elementary': 5, 'middle': 6, 'high': 15, 'fusion': 10, 'college': 25}, counts)
        # Q&A 안에 다시 들어와도 상태가 살아 있다
        pg.click('.learn-tab[data-learn-tab="qna"]')
        pg.wait_for_timeout(500)
        check('  Q&A 탭으로 돌아와도 카드 30개 유지', pg.evaluate("() => document.querySelectorAll('#qnaList .qna-card').length") == 30)

        # ------------------------------------------------ [8] 관련 도감
        print('\n[8] 더 알아보기 — 관련 도감 천체')
        pg.evaluate("""() => { const c = document.getElementById('qa-olbers');
          if (!c.classList.contains('is-open')) c.querySelector('.qna-head').click(); }""")
        pg.wait_for_timeout(250)
        pg.click('#qa-olbers [data-qobj]')
        pg.wait_for_timeout(700)
        m = pg.evaluate("""() => ({ open: !document.getElementById('modal').hidden,
                                    title: (document.getElementById('modalTitle') || {}).textContent || '' })""")
        check('도감 버튼 → 천체 상세 창이 열린다', m['open'] and '안드로메다' in m['title'], m)
        pg.click('#modalClose')
        pg.wait_for_timeout(400)
        check('  상세 창을 닫을 수 있다', pg.evaluate("() => document.getElementById('modal').hidden"))

        # ------------------------------------------------ [9] 레드라이트 대비
        print('\n[9] 레드라이트 모드 대비')
        pg.evaluate("""() => { const c = document.getElementById('qa-olbers');
          if (!c.classList.contains('is-open')) c.querySelector('.qna-head').click(); }""")
        pg.wait_for_timeout(200)
        # 모바일에서는 헤더의 레드 버튼이 숨겨져 있고, ☰ 더보기와 단축키 R 로 켭니다.
        pg.evaluate("() => document.activeElement && document.activeElement.blur()")
        pg.keyboard.press('r')
        pg.wait_for_timeout(500)
        con = pg.evaluate("""() => {
          const bg = getComputedStyle(document.body).backgroundColor;
          const pick = s => { const e = document.querySelector(s); return e ? getComputedStyle(e).color : null; };
          return { red: document.body.classList.contains('red'), bg: bg,
                   q: pick('#qa-olbers .qna-q'),
                   one: pick('#qa-olbers .qna-one'),
                   why: pick('#qa-olbers .qna-why li p'),
                   mis: pick('#qa-olbers .qna-mis p') }; }""")
        bad_red = {}
        for k in ['q', 'one', 'why', 'mis']:
            if not con[k]:
                bad_red[k] = 'none'
                continue
            ratio = contrast(parse_rgb(con[k]), parse_rgb(con['bg']))
            if ratio < 4.5:
                bad_red[k] = round(ratio, 2)
        check('레드라이트 모드가 켜졌다', con['red'], con['red'])
        check('질문·결론·이유·오개념 본문 대비 ≥ 4.5:1', not bad_red, bad_red)
        pg.evaluate("() => document.getElementById('qa-olbers').scrollIntoView({block:'start'})")
        pg.wait_for_timeout(350)
        pg.screenshot(path=str(SHOTS / ('qna-v36-%s-red.png' % HOST)))
        pg.keyboard.press('r')
        pg.wait_for_timeout(300)

        # ------------------------------------------------ [10] 넘침 (390)
        print('\n[10] 가로 넘침 — 모바일 390')
        pg.evaluate("() => document.querySelector('#qnaOpenAll').scrollIntoView({block:'start'})")
        pg.wait_for_timeout(300)
        ov = pg.evaluate("""() => {
          const cw = document.documentElement.clientWidth;
          const bad = [];
          document.querySelectorAll('#learnQnaBody *').forEach(e => {
            const r = e.getBoundingClientRect();
            if (r.width > 0 && r.right > cw + 1) bad.push((e.className || e.tagName) + ':' + Math.round(r.right));
          });
          return { sw: document.documentElement.scrollWidth, cw: cw,
                   bodySW: document.body.scrollWidth, bad: bad.slice(0, 6) }; }""")
        check('문서 가로 넘침 0px (390)', ov['sw'] == ov['cw'] and ov['bodySW'] <= ov['cw'], ov)
        check('Q&A 안쪽 요소가 화면을 넘지 않는다 (390)', not ov['bad'], ov['bad'])
        check('390 — 카드 30개', pg.evaluate("() => document.querySelectorAll('#qnaList .qna-card').length") == 30)

        # ------------------------------------------------ [11] 버전 · 딥링크
        print('\n[11] 버전 표기 · ?qna= 딥링크')
        ver = pg.evaluate("""() => ({ rel: window.OneulBam ? window.OneulBam.release : null,
                                      label: (document.querySelector('[data-app-version]') || {}).textContent || '' })""")
        check('release 37 · 더보기 「별너울 v3.72」', str(ver['rel']) == '37' and 'v3.7' in ver['label'], ver)
        boot(pg, BASE + 'mobile.html?qna=qa-blackhole-time#learn')
        pg.wait_for_timeout(800)
        r = pg.evaluate("""() => ({
          tab: document.querySelector('.learn-tab.is-active').getAttribute('data-learn-tab'),
          open: (() => { const c = document.getElementById('qa-blackhole-time');
                         return c ? c.classList.contains('is-open') : false; })() })""")
        check('?qna=qa-blackhole-time → Q&A 탭 + 해당 카드 열림', r['tab'] == 'qna' and r['open'], r)

        # ------------------------------------------------ [12] 데스크톱 1280
        print('\n[12] 데스크톱 1280')
        d_errs = []
        dp = b.new_page(viewport={'width': 1280, 'height': 900})
        dp.on('pageerror', lambda e: d_errs.append('pageerror: ' + str(e)))
        dp.on('console', lambda m: d_errs.append('console: ' + m.text) if m.type == 'error' else None)
        dp.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');localStorage.setItem('ob.regionSeen','1');}catch(e){}")
        boot(dp, BASE + 'desktop.html#learn')
        dp.click('.learn-tab[data-learn-tab="qna"]')
        dp.wait_for_timeout(700)
        d = dp.evaluate("""() => {
          const cw = document.documentElement.clientWidth;
          const bad = [];
          document.querySelectorAll('#learnQnaBody *').forEach(e => {
            const r = e.getBoundingClientRect();
            if (r.width > 0 && r.right > cw + 1) bad.push((e.className || e.tagName) + ':' + Math.round(r.right));
          });
          return { cards: document.querySelectorAll('#qnaList .qna-card').length,
                   sw: document.documentElement.scrollWidth, cw: cw, bad: bad.slice(0, 6) }; }""")
        check('데스크톱 — 카드 30개', d['cards'] == 30, d['cards'])
        check('데스크톱 — 가로 넘침 0px', d['sw'] == d['cw'] and not d['bad'], d)
        dp.evaluate("""() => { const c = document.getElementById('qa-moon-face');
          c.querySelector('.qna-head').click(); c.scrollIntoView({block:'start'}); }""")
        dp.wait_for_timeout(500)
        box = dp.evaluate("""() => { const c = document.getElementById('qa-moon-face');
          const b = c.getBoundingClientRect();
          return { w: Math.round(b.width), right: Math.round(b.right) }; }""")
        check('데스크톱 — 카드 폭이 본문 안(>400px)', box['w'] > 400, box)
        dp.screenshot(path=str(SHOTS / ('qna-v36-%s-desktop.png' % HOST)))
        check('데스크톱 콘솔 오류 0건', not d_errs, d_errs[:3])
        dp.close()

        print('\n콘솔 오류:', errs[:5] if errs else 0)
        check('모바일 콘솔 오류 0건', not errs, errs[:4])
        b.close()

    if srv:
        srv.shutdown()
    print('\n통과 %d · 실패 %d' % (len(PASS), len(FAIL)))
    for f in FAIL:
        print('  ✗', f)
    sys.exit(1 if FAIL else 0)


if __name__ == '__main__':
    main()
