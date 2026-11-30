#!/usr/bin/env python3
"""별너울 퀴즈 — 온라인 랭킹 · 내 기기 최고 기록 검증.

검사 항목
  1  인트로: 종목별 '내 기기 최고 기록' + 온라인 TOP 20 카드가 뜨는지
  2  종목(범위·난이도·문제 수)을 바꾸면 랭킹 카드가 그 종목으로 바뀌는지
  3  '전체 도감' 옆에 '(확장 성도·Gaia 미포함)' 고지가 보이는지
  4  퀴즈 완료 → 걸린 시간 표시 · 내 기기 최고 기록 저장
  5  부적절한 닉네임이 거부되는지 (서버 요청 없이)
  6  정상 닉네임 등록 → Supabase INSERT · TOP 20 반영 · 내 순위 표시
  7  새로고침 뒤에도 랭킹·내 최고 기록이 유지되는지
  8  콘솔 오류 0건

  python3 tools/quiz_rank_check.py                 # 로컬(mobile.html)
  python3 tools/quiz_rank_check.py --desktop
"""
import functools
import http.server
import json
import pathlib
import socketserver
import sys
import threading
import time

from playwright.sync_api import sync_playwright

BASE = pathlib.Path(__file__).resolve().parent.parent
UA_M = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
        '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
UA_D = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) '
        'Chrome/126.0 Safari/537.36')


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def local_server():
    handler = functools.partial(Quiet, directory=str(BASE))
    srv = socketserver.ThreadingTCPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, 'http://127.0.0.1:%d/' % srv.server_address[1]


def _txt(page, sel):
    try:
        return page.inner_text(sel, timeout=2500) if page.locator(sel).count() else ''
    except Exception:
        return ''


def run(desktop=False):
    srv, root = local_server()
    page_url = root + ('desktop.html' if desktop else 'mobile.html')
    out = []
    ok_count = 0
    fail = []

    def check(name, cond, detail=''):
        nonlocal ok_count
        out.append(('OK  ' if cond else 'FAIL') + '  ' + name + (('  · ' + str(detail)) if detail else ''))
        if cond:
            ok_count += 1
        else:
            fail.append(name + (('  · ' + str(detail)) if detail else ''))

    try:
        _run(desktop, root, page_url, check, out, fail)
    except Exception as e:
        out.append('FAIL  예외: ' + str(e).splitlines()[0])
        fail.append('예외')
    srv.shutdown()
    print('\n'.join(out))
    print('\n%d/%d 통과' % (ok_count, ok_count + len(fail)))
    return 0 if not fail else 1


def _run(desktop, root, page_url, check, out, fail):
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        ctx = b.new_context(viewport={'width': 390, 'height': 844} if not desktop else {'width': 1440, 'height': 900},
                            user_agent=UA_M if not desktop else UA_D,
                            locale='ko-KR', timezone_id='Asia/Seoul')
        page = ctx.new_page()
        page.add_init_script("try{localStorage.setItem('bw.welcome.seen','1');}catch(e){}")
        errors = []
        page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
        page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
        reqs = []
        page.on('request', lambda r: reqs.append(r.url) if 'quiz_scores' in r.url else None)

        page.goto(page_url, wait_until='domcontentloaded')
        page.wait_for_timeout(1200)
        if page.is_visible('#bwWelcome'):
            page.click('#bwWelcome [data-bww-close]:not(.bww-back)')
            page.wait_for_timeout(500)
        if page.is_visible('#tabQuiz'):
            pass
        elif page.is_visible('a.tab-item[data-nav="catalog"]'):
            page.click('a.tab-item[data-nav="catalog"]')
        else:
            page.click('a.nav-link[data-nav="catalog"]')
        page.wait_for_timeout(400)
        page.click('#tabQuiz')
        page.wait_for_selector('#quizShell .quiz-intro', timeout=15000)
        page.wait_for_timeout(2500)

        # 1) 인트로 — 내 최고 기록 줄 · 랭킹 카드
        best_txt = _txt(page, '#quizBest')
        check('인트로: 내 기기 최고 기록 줄', '내 기기 최고 기록' in best_txt, best_txt[:80])
        rank_txt = page.inner_text('#quizRank')
        check('인트로: 온라인 랭킹 카드', '온라인 전체 랭킹' in rank_txt, rank_txt[:120].replace('\n', ' | '))
        check('인트로: 종목 표시', '대표 도감 · 쉬움 · 10문제' in rank_txt, rank_txt.split('\n')[1] if '\n' in rank_txt else '')

        # 3) 전체 도감 고지
        note = page.inner_text('.quiz-scopes [data-scope="3"]')
        check("'전체 도감' 확장 성도·Gaia 미포함 고지", '확장 성도·Gaia 미포함' in note, note.replace('\n', ' '))

        # 2) 종목 전환 → 랭킹 카드 종목도 바뀜
        page.click('.quiz-diffs [data-level="3"]')
        page.wait_for_timeout(300)
        page.click('.quiz-counts [data-count="5"]')
        page.wait_for_timeout(300)
        page.click('.quiz-scopes [data-scope="3"]')
        page.wait_for_timeout(3000)
        rank_txt2 = page.inner_text('#quizRank')
        check('종목 전환: 카드 종목 갱신', '전체 도감 · 어려움 · 5문제' in rank_txt2, rank_txt2.split('\n')[0:2])

        # 4) 퀴즈 완료
        page.click('#quizStart')
        page.wait_for_selector('#quizShell .quiz-play', timeout=15000)
        total = page.evaluate('window.ByeolQuiz.state.qs.length')
        t_start = time.time()
        for i in range(total):
            page.wait_for_selector('.quiz-opt', timeout=10000)
            page.click('.quiz-opt >> nth=0')
            page.wait_for_selector('#qfNext', timeout=10000)
            page.wait_for_timeout(320)
            page.click('#qfNext')
            page.wait_for_timeout(160)
        page.wait_for_selector('#quizShell .quiz-done', timeout=15000)
        dur_txt = page.inner_text('.quiz-dur')
        check('결과: 걸린 시간 표시', '걸린 시간' in dur_txt, dur_txt)
        check('결과: 내 기기 최고 기록 저장', page.evaluate('!!window.ByeolQuiz.bestRec(3,3,5)'),
              page.evaluate('JSON.stringify(window.ByeolQuiz.bestRec(3,3,5))'))
        check('결과: 닉네임 입력 폼', page.is_visible('#quizNick'))
        check('결과: 랭킹 카드(등록 전)', '온라인 전체 랭킹' in page.inner_text('#quizRank'))

        # 5) 부적절한 닉네임
        n_before = len(reqs)
        page.fill('#quizNick', '시발별')
        page.click('#quizNickSend')
        page.wait_for_timeout(600)
        msg = page.inner_text('#quizNickMsg')
        check('부적절 단어 거부', '쓸 수 없는' in msg, msg)
        check('부적절 단어 — 서버 요청 없음', len(reqs) == n_before, len(reqs) - n_before)

        # 5b) 빈 닉네임 · 긴 닉네임(검사 함수 직접)
        page.fill('#quizNick', '   ')
        page.click('#quizNickSend')
        page.wait_for_timeout(400)
        check('빈 닉네임 거부', '입력' in page.inner_text('#quizNickMsg'), page.inner_text('#quizNickMsg'))
        long_chk = page.evaluate("window.ByeolQuiz.checkNick('x'.repeat(17))")
        check('17자 닉네임 거부', long_chk['ok'] is False, long_chk)
        ok_chk = page.evaluate("window.ByeolQuiz.checkNick('  별너울러버  ')")
        check('앞뒤 공백 정리', ok_chk['ok'] is True and ok_chk['value'] == '별너울러버', ok_chk)

        # 6) 정상 등록
        nick = '검증별%d' % (int(time.time()) % 1000)
        page.fill('#quizNick', nick)
        page.click('#quizNickSend')
        page.wait_for_timeout(2500)
        sent = page.inner_text('#quizRank')
        out.append('   (등록 후 상태: %s)' % _txt(page, '#quizNickMsg').replace('\n', ' '))
        out.append('   (등록 후 카드: %s)' % sent.replace('\n', ' | ')[:200])
        check('등록: 성공 안내 + 내 기록', '등록 완료' not in sent and nick in sent, sent[:160].replace('\n', ' | '))
        check('등록: 내 행 강조(is-me)', page.locator('.qr-row.is-me').count() >= 1,
              page.locator('.qr-row').count())
        sent_line = _txt(page, '.quiz-sent') or '(없음)'
        check('등록: 순위 표시', '위' in sent_line, sent_line)
        check('등록: Supabase POST 1회', sum(1 for u in reqs if u.rstrip('/').endswith('quiz_scores')) >= 1, len(reqs))

        # 7) 새로고침 → 유지
        page.reload(wait_until='domcontentloaded')
        page.wait_for_timeout(1000)
        if page.is_visible('#bwWelcome'):
            page.click('#bwWelcome [data-bww-close]:not(.bww-back)')
            page.wait_for_timeout(400)
        if not page.is_visible('#tabQuiz'):
            if page.is_visible('a.tab-item[data-nav="catalog"]'):
                page.click('a.tab-item[data-nav="catalog"]')
            else:
                page.click('a.nav-link[data-nav="catalog"]')
        page.wait_for_timeout(400)
        page.click('#tabQuiz')
        page.wait_for_selector('#quizShell .quiz-intro', timeout=15000)
        page.click('.quiz-scopes [data-scope="3"]')
        page.wait_for_timeout(300)
        page.click('.quiz-diffs [data-level="3"]')
        page.wait_for_timeout(300)
        page.click('.quiz-counts [data-count="5"]')
        page.wait_for_timeout(3000)
        after = page.inner_text('#quizRank')
        best_after = page.inner_text('#quizBest')
        check('새로고침: TOP 20 에 내 기록 유지', nick in after, after[:200].replace('\n', ' | '))
        check('새로고침: 내 최고 기록 유지', '최고 기록' in best_after and '아직 없음' not in best_after, best_after)

        # 콘솔 오류
        real = [e for e in errors if 'Failed to load resource' not in e]
        check('콘솔 오류 0건', len(real) == 0, real[:3])
        if errors:
            out.append('   (콘솔 원문: %s)' % errors[:6])

        page.screenshot(path=str(BASE / 'tools' / 'out' / ('quiz_rank_%s.png' % ('desktop' if desktop else 'mobile'))),
                        full_page=False)
        b.close()

if __name__ == '__main__':
    sys.exit(run('--desktop' in sys.argv))
