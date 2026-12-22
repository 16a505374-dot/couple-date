# -*- coding: utf-8 -*-
"""v72 「토끼와 흑곰」 약속/일정 기간 선택(시작일~종료일) & 달력 연속 띠 — 실브라우저(390×844) · 실제 Supabase.

  A. 기간 약속 추가 시트
     · 날짜 칸이 시작일 · 종료일 두 칸, 기본 시작일=오늘 · 종료일 비어 있음(하루)
     · 10일~15일을 넣으면 미리보기 「12월 10일(목) ~ 15일(화) · 6일간」 · 「하루로」 버튼
     · 오늘/내일/다음 주 빠른 버튼 — 기간이면 길이 그대로 이동, 하루면 시작일만
     · 거꾸로 넣으면 경고 · 저장 → couple_plans plan_date=2026-12-10 · end_date=2026-12-15 · 파랑
  B. 달력 연속 띠
     · 10~15일 여섯 칸 모두 .pl-rng + .pl-bar(파랑) · 9일/16일은 아님
     · 시작(10일) 왼쪽 1px·오른쪽 -3px, 가운데 양쪽 -3px, 끝(15일) 왼쪽 -3px·오른쪽 1px
     · 주가 바뀌는 자리(12일 토 → 13일 일)는 이어 붙이지 않는다 · 범례 「기간 약속」
  C. 날짜 클릭 조회
     · 12일 클릭 → 「12월 12일 (토) 약속」 · 기간 약속 카드에 🗓️ 배지 · 3일째 · 수정 ✏️ · 삭제 🗑
  D. 두 번째 기간 약속(오늘 진행 중 12/20~25, 퍼플) + 하루 약속(12/30, 옐로우)
     · 다가오는 약속 — 진행 중 기간 약속은 「진행 중」, 끝난 기간 약속은 안 보임, 하루 약속은 기존 점(•)
  E. v70 기간 일기와 공존 — 12/11~14 연보라 배경 위에 파랑 띠 그대로 · 작성자 🐻🐰
  F. 수정 — 종료일 17일로 늘림(8일간) · 「하루로」 → 하루 약속(end_date='') 복귀 · 다시 10~15일
  G. 달을 넘는 기간(12/28 ~ 1/2, 오렌지) · 1월 이동 · 조회 · 삭제
  H. 새로고침 유지
  I. 390px · 320px 레이아웃 — 가로 넘침 0
  J. 다른 방·실사용 방 무변경 · JS 오류 0

테스트 방(v72testXXXX)은 끝나면 지운다.
"""
import atexit
import functools
import json
import os
import random
import threading
import urllib.parse
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

os.environ['LD_LIBRARY_PATH'] = ('/workspace/.local/chromelibs-root/usr/lib/x86_64-linux-gnu:'
                                 '/workspace/.local/chromelibs-root/lib/x86_64-linux-gnu')
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8972
BASE = os.environ.get('CD_BASE', 'http://127.0.0.1:%d/index.html' % PORT)
SHOTS = os.environ.get('CD_SHOTS', '/workspace/tmp/v72shots')
os.makedirs(SHOTS, exist_ok=True)

ROOM = 'v72test%d' % random.randint(1000, 9999)
PIN = '7272'
TODAY = '2026-12-22'

SB = 'https://njydvqnzdfuecffandoj.supabase.co'
KEY = ('eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Im5qeWR2cW56ZGZ1ZWNmZmFuZG9q'
       'Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTcyMjU5MzksImV4cCI6MjExMjgwMTkzOX0.'
       'FPFg3Aa5L7PxBHAjquo_qsVbaenABv91PKgBZBHADwE')
HDR = {'apikey': KEY, 'Authorization': 'Bearer ' + KEY, 'Content-Type': 'application/json'}
TABLES = ['couple_messages', 'couple_map', 'couple_comments', 'couple_diaries', 'couple_plans',
          'couple_bucket', 'couple_feed', 'couple_push_subs', 'couple_rooms']
fails = []
created = []


class _Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


if not os.environ.get('CD_BASE'):
    _srv = ThreadingHTTPServer(('127.0.0.1', PORT), functools.partial(_Quiet, directory=ROOT))
    _srv.daemon_threads = True
    threading.Thread(target=_srv.serve_forever, daemon=True).start()


def ok(cond, label, extra=''):
    if cond:
        print('  ✅', label)
    else:
        fails.append(label + ((' — ' + str(extra)) if extra != '' else ''))
        print('  ❌', label, extra)


def rest(path, method='GET', body=None, prefer=None):
    h = dict(HDR)
    if prefer:
        h['Prefer'] = prefer
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(SB + '/rest/v1' + path, data=data, method=method, headers=h)
    with urllib.request.urlopen(req, timeout=25) as r:
        raw = r.read()
    return json.loads(raw) if raw else None


def wipe_room(code):
    for tbl in TABLES:
        try:
            rest('/' + tbl + '?room_code=eq.' + urllib.parse.quote(code), method='DELETE')
        except Exception as e:
            print('  (정리 실패 %s: %s)' % (tbl, e))


def wipe_all():
    for c in list(created):
        wipe_room(c)


atexit.register(wipe_all)
URL = BASE + '?room=' + ROOM + '&pin=' + PIN + '&me=a'


def wait_enter(pg):
    pg.wait_for_selector('#views:not([hidden])', timeout=30000)
    pg.wait_for_timeout(2600)


def cell(ds):
    return '#dyCalGrid .dy-cell[data-date="%s"]' % ds


def cls_of(pg, ds):
    return pg.eval_on_selector(cell(ds), 'e => e.className')


def has(pg, ds, name):
    """클래스 토큰 정확 매칭 — 'pl-r' 이 'pl-rng' 에 부분 문자열로 속아 통과하지 않게"""
    return name in cls_of(pg, ds).split()


def style_of(pg, ds):
    return pg.eval_on_selector(cell(ds), """e => { const s = getComputedStyle(e);
      return { bg: s.backgroundColor, tl: s.borderTopLeftRadius, tr: s.borderTopRightRadius,
               bl: s.borderBottomLeftRadius, br: s.borderBottomRightRadius }; }""")


def bar_of(pg, ds):
    return pg.eval_on_selector(cell(ds) + ' .pl-bar', """e => { const s = getComputedStyle(e);
      return { bg: s.backgroundColor, left: s.left, right: s.right, h: s.height, w: s.width,
               tl: s.borderTopLeftRadius, tr: s.borderTopRightRadius,
               bl: s.borderBottomLeftRadius, br: s.borderBottomRightRadius }; }""")


def plan_rows():
    return rest('/couple_plans?select=*&room_code=eq.' + ROOM + '&order=id.asc')


def row_by_title(title):
    rows = [r for r in plan_rows() if r.get('title') == title]
    return rows[0] if rows else None


def tab_diary(pg):
    pg.click('button[data-tab="diary"]')
    pg.wait_for_timeout(500)


def open_add(pg):
    pg.click('#dyPlanAdd')
    pg.wait_for_selector('#sheet.on .plan-sheet', timeout=8000)
    pg.wait_for_timeout(350)


def open_edit(pg, title=None):
    if title:
        pg.locator('#dyPlanList .plan-card', has_text=title).locator('button[aria-label="약속 고치기"]').click()
    else:
        pg.locator('#dyPlanList .plan-card button[aria-label="약속 고치기"]').first.click()
    pg.wait_for_selector('#sheet.on .plan-sheet', timeout=8000)
    pg.wait_for_timeout(350)


def save_sheet(pg):
    pg.click('.plan-sheet .acts .ok')
    pg.wait_for_timeout(900)
    pg.wait_for_function("document.querySelector('#sheet').classList.contains('on') === false", timeout=8000)
    pg.wait_for_timeout(1800)


def cancel_sheet(pg):
    pg.click('.plan-sheet .acts .no')
    pg.wait_for_timeout(300)


def set_dates(pg, start=None, end=None):
    if start is not None:
        pg.fill('.plan-sheet input[aria-label="시작일"]', start)
    if end is not None:
        pg.fill('.plan-sheet input[aria-label="종료일 (선택)"]', end)
    pg.wait_for_timeout(200)


def set_title(pg, t):
    pg.fill('.plan-sheet input[placeholder^="예: 경주"]', t)


def pick_color(pg, k):
    pg.click('.plan-sheet .pc-sw[data-color="%s"]' % k)
    pg.wait_for_timeout(120)


def deselect(pg):
    sel = pg.locator('#dyCalGrid .sel')
    if sel.count():
        ds = sel.first.get_attribute('data-date')
        pg.click(cell(ds))
        pg.wait_for_timeout(400)


def set_month(pg, y, m):
    for _ in range(40):
        t = pg.inner_text('#dyCalTitle')
        if t.strip() == '%d년 %d월' % (y, m):
            return
        pg.evaluate("""(t) => { const b = document.querySelector('#dyCalTitle').textContent.trim();
           const mm = /(\\d+)년 (\\d+)월/.exec(b); if (!mm) return;
           const cur = (+mm[1]) * 12 + (+mm[2]); const go = t;
           const d = go > cur ? 1 : -1;
           document.querySelector(d > 0 ? '#dyCalNext' : '#dyCalPrev').click(); }""",
                    y * 12 + m)
        pg.wait_for_timeout(250)
    raise AssertionError('month not reached')


def cards_text(pg):
    return pg.locator('#dyPlanList .plan-card').all_inner_texts()


# ── 방 준비 ───────────────────────────────────────────────────────────
before_other = rest('/couple_plans?select=*&room_code=neq.' + urllib.parse.quote(ROOM) + '&order=id.asc')
before_real = rest('/couple_plans?select=*&room_code=eq.' + urllib.parse.quote('토끼와흑곰') + '&order=id.asc')
before_diaries_real = rest('/couple_diaries?select=*&room_code=eq.' + urllib.parse.quote('토끼와흑곰') + '&order=id.asc')
wipe_room(ROOM)
rest('/couple_rooms', method='POST', body=[{'room_code': ROOM, 'pin': PIN, 'nick_a': '유진',
                                          'nick_b': '은지', 'start_date': '2026-07-18'}],
     prefer='return=representation')
created.append(ROOM)
print('v72 — 약속/일정 기간 선택·달력 연속 띠 점검 (방 %s)' % ROOM)

errors = []
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                         is_mobile=True, has_touch=True, service_workers='block',
                         user_agent=('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
                                     '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'))
    pg = ctx.new_page()
    pg.on('console', lambda m: errors.append('console: ' + m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    pg.goto(URL)
    wait_enter(pg)
    tab_diary(pg)
    set_month(pg, 2026, 12)
    ok(pg.inner_text('#dyCalTitle').strip() == '2026년 12월', '달력 2026년 12월로 이동')
    ok(pg.locator('#dyCalGrid .pl-rng').count() == 0, '기간 약속 없을 땐 띠 칸 0')
    ok('기간 약속' in pg.inner_text('.dy-cal-foot') and pg.locator('.dy-cal-foot i.rp').count() == 1,
       '달력 범례에 「기간 약속」')

    # ── A. 기간 약속 추가 시트 ──────────────────────────────────────────
    print('\nA. 기간 약속 추가 시트 (2026-12-10 ~ 15)')
    open_add(pg)
    d_ins = pg.locator('.plan-sheet input[type="date"]')
    ok(d_ins.count() == 2, '시트에 날짜 입력칸 2개(시작일·종료일)', d_ins.count())
    ok(pg.get_attribute('.plan-sheet input[aria-label="시작일"]', 'type') == 'date' and
       pg.get_attribute('.plan-sheet input[aria-label="종료일 (선택)"]', 'type') == 'date',
       '두 칸 모두 date 입력')
    ok(pg.input_value('.plan-sheet input[aria-label="시작일"]') == TODAY, '새 약속 기본 시작일 = 오늘(2026-12-22)',
       pg.input_value('.plan-sheet input[aria-label="시작일"]'))
    ok(pg.input_value('.plan-sheet input[aria-label="종료일 (선택)"]') == '', '종료일은 기본 비어 있음(하루)')
    sum0 = pg.inner_text('.plan-sheet .fds-txt')
    ok(sum0 == '📅 12월 22일 화요일 · 하루', "미리보기 — 기본은 하루 '📅 12월 22일 화요일 · 하루'", sum0)
    ok(not pg.is_visible('.plan-sheet .fds-clear'), '종료일 없을 땐 「하루로」 버튼 숨김')

    set_dates(pg, '2026-12-10', '2026-12-15')
    summ = pg.inner_text('.plan-sheet .fds-txt')
    ok(summ == '🗓️ 12월 10일(목) ~ 15일(화) · 6일간', "미리보기 — '12월 10일(목) ~ 15일(화) · 6일간'", summ)
    ok(pg.is_visible('.plan-sheet .fds-clear'), '기간을 넣으면 「하루로」 버튼 보임')

    set_dates(pg, '2026-12-15', '2026-12-10')
    ok('종료일이 시작일보다 빨라요' in pg.inner_text('.plan-sheet .fds-txt'), '종료일<시작일이면 시트에서 경고')

    # 빠른 버튼 — 기간이면 길이 그대로 이동
    set_dates(pg, '2026-12-10', '2026-12-15')
    pg.click('.plan-sheet .btn-ghost:has-text("오늘")')
    pg.wait_for_timeout(200)
    ok(pg.input_value('.plan-sheet input[aria-label="시작일"]') == TODAY and
       pg.input_value('.plan-sheet input[aria-label="종료일 (선택)"]') == '2026-12-27',
       '「오늘」 — 기간(6일간) 길이 그대로 12/22~12/27로 이동',
       (pg.input_value('.plan-sheet input[aria-label="시작일"]'), pg.input_value('.plan-sheet input[aria-label="종료일 (선택)"]')))
    ok(pg.inner_text('.plan-sheet .fds-txt') == '🗓️ 12월 22일(화) ~ 27일(일) · 6일간', '빠른 버튼 뒤 미리보기 갱신',
       pg.inner_text('.plan-sheet .fds-txt'))
    pg.click('.plan-sheet .btn-ghost:has-text("내일")')
    pg.wait_for_timeout(200)
    ok(pg.input_value('.plan-sheet input[aria-label="시작일"]') == '2026-12-23' and
       pg.input_value('.plan-sheet input[aria-label="종료일 (선택)"]') == '2026-12-28',
       '「내일」 — 12/23~12/28', (pg.input_value('.plan-sheet input[aria-label="시작일"]'),
                                pg.input_value('.plan-sheet input[aria-label="종료일 (선택)"]')))
    pg.click('.plan-sheet .fds-clear')
    pg.wait_for_timeout(200)
    ok(pg.input_value('.plan-sheet input[aria-label="종료일 (선택)"]') == '' and
       pg.inner_text('.plan-sheet .fds-txt') == '📅 12월 23일 수요일 · 하루',
       '「하루로」 → 종료일 비우고 하루 미리보기', pg.inner_text('.plan-sheet .fds-txt'))
    pg.click('.plan-sheet .btn-ghost:has-text("다음 주")')
    pg.wait_for_timeout(200)
    ok(pg.input_value('.plan-sheet input[aria-label="시작일"]') == '2026-12-29' and
       pg.input_value('.plan-sheet input[aria-label="종료일 (선택)"]') == '',
       '하루 상태에서 「다음 주」 → 시작일 12/29 · 종료일은 빈 채로', pg.input_value('.plan-sheet input[aria-label="시작일"]'))
    ok('12월 29일 화요일 · 하루' in pg.inner_text('.plan-sheet .fds-txt'), '하루 상태 빠른 버튼 미리보기')

    # 다시 10~15일 · 파랑 · 제목
    set_dates(pg, '2026-12-10', '2026-12-15')
    pick_color(pg, 'blue')
    ok('on' in pg.get_attribute('.plan-sheet .pc-sw[data-color="blue"]', 'class'), '색상 태그 블루 선택')
    set_title(pg, '제주 여행 6일')
    pg.screenshot(path=SHOTS + '/390-sheet-range.png')
    save_sheet(pg)
    rA = row_by_title('제주 여행 6일')
    ok(rA is not None and rA['plan_date'] == '2026-12-10' and rA['end_date'] == '2026-12-15',
       'DB 저장 — plan_date=2026-12-10 · end_date=2026-12-15', rA)
    ok(rA and rA['color'] == 'blue' and rA['sender'] == 'a' and rA['plan_time'] == '', '색상·작성자·시간 없음 저장', rA)
    ok('6일간의 약속을 잡았어요' in pg.inner_text('#toast'), '저장 토스트 — 6일간의 약속을 잡았어요', pg.inner_text('#toast'))

    # ── B. 달력 연속 띠 ────────────────────────────────────────────────
    print('\nB. 달력 연속 띠 (10~15일, 파랑)')
    ok('dy-rng' not in cls_of(pg, '2026-12-10'), '기간 약속은 기간 일기 색칠(dy-rng)과 다른 클래스')
    ok(has(pg, '2026-12-09', 'pl-rng') is False and has(pg, '2026-12-16', 'pl-rng') is False,
       '기간 밖 9일·16일은 띠 없음')
    for dd in range(10, 16):
        ok(has(pg, '2026-12-%02d' % dd, 'pl-rng') and
           pg.locator(cell('2026-12-%02d' % dd) + ' .pl-bar').count() == 1,
           '%d일 띠(pl-rng + .pl-bar)' % dd)
    bars = [bar_of(pg, '2026-12-%02d' % dd) for dd in range(10, 16)]
    ok({b['bg'] for b in bars} == {'rgb(59, 130, 246)'}, '10~15일 띠 색 — 선택한 파랑(#3b82f6) 그대로', [b['bg'] for b in bars])
    ok(all(b['h'] == '4px' for b in bars), '띠 높이 4px', [b['h'] for b in bars])
    c10, c11, c12 = cls_of(pg, '2026-12-10'), cls_of(pg, '2026-12-11'), cls_of(pg, '2026-12-12')
    c13, c14, c15 = cls_of(pg, '2026-12-13'), cls_of(pg, '2026-12-14'), cls_of(pg, '2026-12-15')
    ok(has(pg, '2026-12-10', 'pl-rng') and not has(pg, '2026-12-10', 'pl-l') and has(pg, '2026-12-10', 'pl-r'),
       '시작 10일 — 왼쪽 둥근 시작 · 오른쪽 이어짐', c10)
    ok(has(pg, '2026-12-11', 'pl-l') and has(pg, '2026-12-11', 'pl-r'), '가운데 11일 — 양쪽 이어짐', c11)
    ok(has(pg, '2026-12-12', 'pl-l') and not has(pg, '2026-12-12', 'pl-r'), '12일(토) — 주줄 끝에서 끊는다', c12)
    ok(not has(pg, '2026-12-13', 'pl-l') and has(pg, '2026-12-13', 'pl-r'),
       '13일(일) — 새 주줄 시작, 앞줄과 이어 붙이지 않는다', c13)
    ok(has(pg, '2026-12-14', 'pl-l') and has(pg, '2026-12-14', 'pl-r'), '가운데 14일 — 양쪽 이어짐', c14)
    ok(has(pg, '2026-12-15', 'pl-l') and not has(pg, '2026-12-15', 'pl-r'), '끝 15일 — 왼쪽 이어짐 · 오른쪽 둥근 끝', c15)
    b10, b11, b12, b13, b15 = bars[0], bars[1], bars[2], bars[3], bars[5]
    ok(b10['left'] == '1px' and b10['right'] == '-3px' and b10['tl'] == '3px' and b10['tr'] == '0px',
       '10일 띠 — 왼쪽 1px·오른쪽 3px 연장 · 오른쪽만 각진 연결', b10)
    ok(b11['left'] == '-3px' and b11['right'] == '-3px' and b11['tl'] == '0px' and b11['tr'] == '0px',
       '11일 띠 — 양쪽 3px 연장', b11)
    ok(b12['right'] == '1px', '12일(토) 띠 — 오른쪽은 연장하지 않음(주줄 끝)', b12)
    ok(b13['left'] == '1px', '13일(일) 띠 — 왼쪽은 연장하지 않음(새 주줄)', b13)
    ok(b15['left'] == '-3px' and b15['right'] == '1px' and b15['tr'] == '3px', '15일 띠 — 왼쪽 3px 연장 · 오른쪽 둥근 끝', b15)
    ok(pg.locator('#dyCalGrid .pl-rng').count() == 6, '띠 칸 정확히 6개', pg.locator('#dyCalGrid .pl-rng').count())
    ok(style_of(pg, '2026-12-11')['bg'] == 'rgb(232, 241, 255)', '기간 약속 덮인 날 배경 — 약속 소프트 블루(#e8f1ff)',
       style_of(pg, '2026-12-11'))
    ok('has-plan' in cls_of(pg, '2026-12-13'), '기간 약속 덮인 날 has-plan')
    ok('sel' in cls_of(pg, '2026-12-10'), '저장 직후 선택된 10일은 sel 표시 유지')
    ok('약속 1개' in pg.get_attribute(cell('2026-12-13'), 'aria-label'), '기간 중간 날 aria-label 에도 약속 1개',
       pg.get_attribute(cell('2026-12-13'), 'aria-label'))
    pg.screenshot(path=SHOTS + '/390-calendar-range.png')

    # ── C. 날짜 클릭 조회 ──────────────────────────────────────────────
    print('\nC. 날짜 클릭 → 기간 약속 조회 · 수정 · 삭제 버튼')
    pg.click(cell('2026-12-12'))
    pg.wait_for_timeout(500)
    ok('sel' in cls_of(pg, '2026-12-12') and 'pl-rng' in cls_of(pg, '2026-12-12'), '12일 클릭 → 선택 표시 · 띠 유지')
    ok(pg.inner_text('#dyPlanHead').strip() == '🗓️ 12월 12일 (토) 약속', '머리말 — 🗓️ 12월 12일 (토) 약속', pg.inner_text('#dyPlanHead'))
    ok(pg.locator('#dyPlanList .plan-card').count() == 1, '12일을 덮는 기간 약속 1장 조회')
    ok('제주 여행 6일' in pg.inner_text('#dyPlanList .plan-card .pc-title'), '카드 제목 — 제주 여행 6일')
    rngtxt = ' '.join(pg.inner_text('#dyPlanList .plan-card .pc-range').split())
    ok(rngtxt == '🗓️ 12월 10일(목) ~ 15일(화) · 6일간 · 3일째', '카드 기간 배지 — 12월 10일(목) ~ 15일(화) · 6일간 · 3일째', rngtxt)
    ok(pg.get_attribute('#dyPlanList .plan-card', 'data-color') == 'blue' and
       '블루' in pg.inner_text('#dyPlanList .plan-card .pc-tag'), '카드 색상 태그 — 블루')
    ok(pg.locator('#dyPlanList .plan-card button[aria-label="약속 고치기"]').count() == 1 and
       pg.locator('#dyPlanList .plan-card button[aria-label="약속 지우기"]').count() == 1,
       '카드에 수정 ✏️ · 삭제 🗑 버튼')
    pg.screenshot(path=SHOTS + '/390-day-filter.png')
    pg.click(cell('2026-12-16'))
    pg.wait_for_timeout(450)
    ok(pg.locator('#dyPlanList .plan-card').count() == 0 and '이 날은 아직 약속이 없어요' in pg.inner_text('#dyPlanList'),
       '기간 밖 16일 클릭 → 약속 없음 안내')

    # ── D. 두 번째 기간 약속(진행 중) + 하루 약속 ────────────────────────
    print('\nD. 기간 약속 12/20~25(퍼플 · 오늘 진행 중) + 하루 약속 12/30(옐로우)')
    open_add(pg)
    ok(pg.input_value('.plan-sheet input[aria-label="시작일"]') == '2026-12-16', '날짜를 고른 상태에서 추가 — 선택한 날짜(16일)가 시작일로',
       pg.input_value('.plan-sheet input[aria-label="시작일"]'))
    set_dates(pg, '2026-12-20', '2026-12-25')
    pick_color(pg, 'purple')
    set_title(pg, '크리스마스 여행')
    save_sheet(pg)
    rB = row_by_title('크리스마스 여행')
    ok(rB is not None and rB['plan_date'] == '2026-12-20' and rB['end_date'] == '2026-12-25' and rB['color'] == 'purple',
       'DB 저장 — 12/20~25 · 퍼플', rB)
    ok(pg.locator('#dyCalGrid .pl-rng').count() == 12, '12월 띠 칸 = 10~15(6) + 20~25(6) = 12칸', pg.locator('#dyCalGrid .pl-rng').count())
    b20, b25 = bar_of(pg, '2026-12-20'), bar_of(pg, '2026-12-25')
    ok(b20['bg'] == 'rgb(139, 92, 246)' and b25['bg'] == 'rgb(139, 92, 246)', '20~25일 띠 — 퍼플(#8b5cf6)', (b20['bg'], b25['bg']))
    ok(not has(pg, '2026-12-20', 'pl-l') and has(pg, '2026-12-20', 'pl-r'), '20일(일) — 새 주줄 시작, 왼쪽 둥근 시작', cls_of(pg, '2026-12-20'))
    ok(has(pg, '2026-12-25', 'pl-l') and not has(pg, '2026-12-25', 'pl-r'), '25일(금) — 왼쪽 이어짐 · 오른쪽 둥근 끝', cls_of(pg, '2026-12-25'))
    ok(has(pg, '2026-12-22', 'pl-l') and has(pg, '2026-12-22', 'pl-r') and has(pg, '2026-12-22', 'today'),
       '오늘 22일 — 띠 가운데 · today 표시')

    # 하루 약속 (기존 단일 날짜 호환)
    deselect(pg)
    open_add(pg)
    ok(pg.input_value('.plan-sheet input[aria-label="시작일"]') == TODAY, '선택 해제 뒤 추가 — 기본 시작일 오늘')
    set_dates(pg, '2026-12-30', '')
    pick_color(pg, 'amber')
    set_title(pg, '생일 저녁')
    save_sheet(pg)
    rC = row_by_title('생일 저녁')
    ok(rC is not None and rC['plan_date'] == '2026-12-30' and rC['end_date'] == '', "하루 약속 — end_date=''", rC)
    ok('pl-rng' not in cls_of(pg, '2026-12-30') and 'has-plan' in cls_of(pg, '2026-12-30'), '하루 약속은 띠 없음 · has-plan')
    ok(pg.locator(cell('2026-12-30') + ' .mini-badges i.pl').count() == 1, '하루 약속은 예전처럼 달력에 점(•)')
    dot_bg = pg.eval_on_selector(cell('2026-12-30') + ' .mini-badges i.pl', 'e => getComputedStyle(e).backgroundColor')
    ok(dot_bg == 'rgb(245, 158, 11)', '하루 약속 점 — 옐로우(#f59e0b)', dot_bg)
    ok(pg.locator('#dyPlanList .plan-card .pc-range').count() == 0, '하루 약속 카드에는 기간 배지 없음')
    ok(pg.inner_text('#dyPlanList .plan-card .pc-dd') == 'D-8', '하루 약속 D-day — D-8', pg.inner_text('#dyPlanList .plan-card .pc-dd'))

    # 다가오는 약속 — 진행 중 + 하루, 끝난 기간 약속은 제외
    deselect(pg)
    pg.wait_for_timeout(300)
    ok(pg.inner_text('#dyPlanHead').strip() == '🗓️ 다가오는 약속', '선택 해제 → 다가오는 약속')
    txts = cards_text(pg)
    ok(len(txts) == 2, '다가오는 약속 2장 — 진행 중 기간 약속 + 하루 약속(끝난 12/10~15 제외)', [t[:20] for t in txts])
    ok('크리스마스 여행' in txts[0] and '진행 중' in txts[0] and
       '12월 20일(일) ~ 25일(금) · 6일간' in txts[0] and '일째' not in txts[0],
       '진행 중 기간 약속 카드 — 「진행 중」 · 기간 배지(일째 없음)', txts[0] if txts else '')
    ok(pg.locator('#dyPlanList .plan-card').first.locator('.pc-dd.today').count() == 1, '진행 중 배지 today 강조')
    ok('생일 저녁' in txts[1] and 'D-8' in txts[1], '하루 약속 카드 — D-8', txts[1] if len(txts) > 1 else '')
    pg.screenshot(path=SHOTS + '/390-upcoming-list.png')

    # ── E. v70 기간 일기와 공존 ────────────────────────────────────────
    print('\nE. v70 기간 일기와 공존 (12/11~14 연보라 배경 + 파랑 띠)')
    rest('/couple_diaries', method='POST', body=[{'room_code': ROOM, 'sender': 'b', 'entry_date': '2026-12-11',
                                                  'end_date': '2026-12-14', 'mood': '🥰', 'weather': '☀️',
                                                  'title': '기간 일기', 'body': '공존 확인용', 'hearts': {}, 'comments': []}],
         prefer='return=representation')
    pg.reload()
    wait_enter(pg)
    tab_diary(pg)
    set_month(pg, 2026, 12)
    ok('dy-rng' in cls_of(pg, '2026-12-11') and 'pl-rng' in cls_of(pg, '2026-12-11'), '11일 — 기간 일기(dy-rng) + 기간 약속(pl-rng) 둘 다')
    ok('dy-rng' in cls_of(pg, '2026-12-14') and 'dy-rng' not in cls_of(pg, '2026-12-15'), '기간 일기 11~14일만')
    ok(style_of(pg, '2026-12-11')['bg'] == 'rgb(237, 228, 255)', '겹친 날 배경은 기간 일기 연보라(#ede4ff) 유지',
       style_of(pg, '2026-12-11'))
    ok(bar_of(pg, '2026-12-11')['bg'] == 'rgb(59, 130, 246)', '그 위에 기간 약속 파랑 띠 그대로 보임')
    ok(has(pg, '2026-12-12', 'pl-l') and not has(pg, '2026-12-12', 'pl-r'), '겹친 날에도 주줄 경계 끊김 유지')
    ok(pg.locator(cell('2026-12-13') + ' .dy-auth i').count() == 2, '13일 — 🐻(약속 a)·🐰(일기·약속 b) 둘 다 표시')
    mb = pg.eval_on_selector(cell('2026-12-13') + ' .mini-badges', 'e => getComputedStyle(e).bottom')
    ok(mb == '11px', '띠가 있는 날은 점(일기 •)이 띠 위로 살짝 올라감(bottom 11px)', mb)
    pg.screenshot(path=SHOTS + '/390-calendar-coexist.png')

    # ── F. 수정 — 종료일 늘리기 · 하루로 · 되돌리기 ──────────────────────
    print('\nF. 수정 — 종료일 17일로(8일간) · 「하루로」 · 다시 10~15일')
    pg.click(cell('2026-12-12'))
    pg.wait_for_timeout(450)
    open_edit(pg, '제주 여행 6일')
    ok(pg.input_value('.plan-sheet input[aria-label="시작일"]') == '2026-12-10' and
       pg.input_value('.plan-sheet input[aria-label="종료일 (선택)"]') == '2026-12-15',
       '고치기 시트 — 저장된 시작일·종료일 복원')
    ok(pg.inner_text('.plan-sheet .fds-txt') == '🗓️ 12월 10일(목) ~ 15일(화) · 6일간', '고치기 시트 미리보기 복원')
    set_dates(pg, None, '2026-12-17')
    ok(pg.inner_text('.plan-sheet .fds-txt') == '🗓️ 12월 10일(목) ~ 17일(목) · 8일간', '종료일 17일로 늘림 — 8일간')
    save_sheet(pg)
    rA = row_by_title('제주 여행 6일')
    ok(rA['plan_date'] == '2026-12-10' and rA['end_date'] == '2026-12-17', 'DB end_date=2026-12-17', rA)
    ok('pl-rng' in cls_of(pg, '2026-12-16') and 'pl-rng' in cls_of(pg, '2026-12-17') and
       'pl-rng' not in cls_of(pg, '2026-12-18'), '달력 띠도 10~17일로 늘어남(18일은 아님)')
    ok(has(pg, '2026-12-17', 'pl-l') and not has(pg, '2026-12-17', 'pl-r'), '새 끝 17일 둥근 끝')
    ok(pg.locator('#dyPlanList .plan-card').count() == 1 and
       '~ 17일(목) · 8일간 · 3일째' in pg.inner_text('#dyPlanList .plan-card .pc-range'),
       '선택한 12일 필터 유지 — 늘어난 기간의 3일째 그대로', pg.inner_text('#dyPlanList .plan-card .pc-range'))

    print('\nF-2. 「하루로」 → 하루 약속 복귀')
    open_edit(pg, '제주 여행 6일')
    pg.click('.plan-sheet .fds-clear')
    pg.wait_for_timeout(200)
    ok(pg.input_value('.plan-sheet input[aria-label="종료일 (선택)"]') == '', '「하루로」 → 종료일 비워짐')
    ok(pg.inner_text('.plan-sheet .fds-txt') == '📅 12월 10일 목요일 · 하루', '「하루로」 → 미리보기 하루', pg.inner_text('.plan-sheet .fds-txt'))
    save_sheet(pg)
    rA = row_by_title('제주 여행 6일')
    ok(rA['plan_date'] == '2026-12-10' and rA['end_date'] == '', "하루로 저장 → end_date=''", rA)
    ok('pl-rng' not in cls_of(pg, '2026-12-10') and 'pl-rng' not in cls_of(pg, '2026-12-17'), '10·17일 약속 띠 사라짐')
    ok(pg.locator(cell('2026-12-10') + ' .pl-bar').count() == 0 and
       pg.locator(cell('2026-12-10') + ' .mini-badges i.pl').count() == 1, '10일 — 띠 대신 하루 약속 점(•)')
    ok(pg.locator('#dyCalGrid .pl-rng').count() == 6, '12월 띠 칸 — 퍼플 20~25(6)만 남음', pg.locator('#dyCalGrid .pl-rng').count())
    ok('sel' in cls_of(pg, '2026-12-10') and pg.locator('#dyPlanList .plan-card .pc-range').count() == 0,
       '하루로 바꾸면 선택이 시작일 10일로 옮겨가고 카드에서 기간 배지 사라짐')
    # 다시 10~15일로
    open_edit(pg, '제주 여행 6일')
    set_dates(pg, None, '2026-12-15')
    save_sheet(pg)
    rA = row_by_title('제주 여행 6일')
    ok(rA['end_date'] == '2026-12-15' and pg.locator('#dyCalGrid .pl-rng').count() == 12, '다시 10~15일 저장 → 12월 띠 12칸', rA)

    # ── G. 달을 넘는 기간 · 1월 이동 · 삭제 ─────────────────────────────
    print('\nG. 달을 넘는 기간(12/28 ~ 1/2, 오렌지) · 1월 이동 · 삭제')
    deselect(pg)
    open_add(pg)
    set_dates(pg, '2026-12-28', '2027-01-02')
    ok(pg.inner_text('.plan-sheet .fds-txt') == '🗓️ 12월 28일(월) ~ 1월 2일(토) · 6일간',
       '달 넘는 기간 미리보기 — 12월 28일(월) ~ 1월 2일(토) · 6일간', pg.inner_text('.plan-sheet .fds-txt'))
    pick_color(pg, 'orange')
    set_title(pg, '연말 여행')
    save_sheet(pg)
    rD = row_by_title('연말 여행')
    ok(rD is not None and rD['plan_date'] == '2026-12-28' and rD['end_date'] == '2027-01-02' and rD['color'] == 'orange',
       'DB 저장 — 12/28~1/2 · 오렌지', rD)
    ok(pg.locator('#dyCalGrid .pl-rng').count() == 16, '12월 안 띠 칸 = 10~15(6) + 20~25(6) + 28~31(4) = 16칸',
       pg.locator('#dyCalGrid .pl-rng').count())
    b28, b31 = bar_of(pg, '2026-12-28'), bar_of(pg, '2026-12-31')
    ok(b28['bg'] == 'rgb(249, 115, 22)' and b31['bg'] == 'rgb(249, 115, 22)', '28~31일 띠 — 오렌지(#f97316)', (b28['bg'], b31['bg']))
    ok(not has(pg, '2026-12-28', 'pl-l') and has(pg, '2026-12-28', 'pl-r'), '28일 시작 둥근 왼쪽 · 오른쪽 이어짐')
    ok(has(pg, '2026-12-31', 'pl-l') and not has(pg, '2026-12-31', 'pl-r'),
       '31일은 달 끝(다음 칸은 1월 out 칸) → 오른쪽 둥글게 끊음')
    pg.screenshot(path=SHOTS + '/390-calendar-crossmonth.png')
    pg.click('#dyCalNext')
    pg.wait_for_timeout(500)
    ok(pg.inner_text('#dyCalTitle').strip() == '2027년 1월', '다음 달 2027년 1월로 이동')
    ok(pg.locator('#dyCalGrid .pl-rng').count() == 2 and 'pl-rng' in cls_of(pg, '2027-01-01') and
       'pl-rng' in cls_of(pg, '2027-01-02') and 'pl-rng' not in cls_of(pg, '2027-01-03'), '1월 1~2일만 띠')
    ok(not has(pg, '2027-01-01', 'pl-l') and has(pg, '2027-01-01', 'pl-r'),
       '1월 1일 — 12월에서 이어 받지 않고 왼쪽 둥근 시작(금요일 · 같은 주줄)')
    ok(has(pg, '2027-01-02', 'pl-l') and not has(pg, '2027-01-02', 'pl-r'), '1월 2일 둥근 끝')
    pg.screenshot(path=SHOTS + '/390-calendar-jan.png')
    pg.click(cell('2027-01-01'))
    pg.wait_for_timeout(500)
    ok(pg.inner_text('#dyPlanHead').strip() == '🗓️ 1월 1일 (금) 약속', '머리말 — 🗓️ 1월 1일 (금) 약속')
    ok(pg.locator('#dyPlanList .plan-card').count() == 1 and '연말 여행' in pg.inner_text('#dyPlanList .plan-card .pc-title'),
       '1월 1일 클릭 → 연말 여행 조회')
    ok('12월 28일(월) ~ 1월 2일(토) · 6일간 · 5일째' in pg.inner_text('#dyPlanList .plan-card .pc-range'),
       '기간 배지 — 5일째', pg.inner_text('#dyPlanList .plan-card .pc-range'))
    pg.once('dialog', lambda d: d.accept())
    pg.click('#dyPlanList .plan-card button[aria-label="약속 지우기"]')
    pg.wait_for_timeout(2200)
    rD = row_by_title('연말 여행')
    ok(rD is None, '🗑 삭제 → DB에서 「연말 여행」 삭제')
    ok(pg.locator('#dyCalGrid .pl-rng').count() == 0, '삭제 뒤 1월 띠 사라짐')
    ok('이 날은 아직 약속이 없어요' in pg.inner_text('#dyPlanList'), '삭제 뒤 빈 필터 안내')

    # ── H. 새로고침 유지 ────────────────────────────────────────────────
    print('\nH. 새로고침 유지')
    pg.reload()
    wait_enter(pg)
    tab_diary(pg)
    set_month(pg, 2026, 12)
    ok(pg.locator('#dyCalGrid .pl-rng').count() == 12, 'reload 뒤에도 12월 띠 12칸(파랑 6 + 퍼플 6) 유지',
       pg.locator('#dyCalGrid .pl-rng').count())
    ok(bar_of(pg, '2026-12-10')['bg'] == 'rgb(59, 130, 246)' and bar_of(pg, '2026-12-20')['bg'] == 'rgb(139, 92, 246)',
       'reload 뒤에도 약속별 색 유지')
    ok(pg.locator(cell('2026-12-30') + ' .mini-badges i.pl').count() == 1 and 'pl-rng' not in cls_of(pg, '2026-12-30'),
       'reload 뒤 하루 약속 30일 점(•) 유지')
    txts = cards_text(pg)
    ok(len(txts) == 2 and '크리스마스 여행' in txts[0] and '진행 중' in txts[0] and '생일 저녁' in txts[1],
       'reload 뒤 다가오는 약속 — 진행 중 기간 약속 + 하루 약속', [t[:16] for t in txts])
    pg.click(cell('2026-12-12'))
    pg.wait_for_timeout(450)
    ok(pg.locator('#dyPlanList .plan-card').count() == 1 and
       '제주 여행 6일' in pg.inner_text('#dyPlanList .plan-card .pc-title') and
       '3일째' in pg.inner_text('#dyPlanList .plan-card .pc-range'), 'reload 뒤 12일 클릭 → 제주 여행 6일 · 3일째')
    pg.screenshot(path=SHOTS + '/390-calendar-range-after-reload.png')
    deselect(pg)

    # ── I. 390px · 320px 레이아웃 ──────────────────────────────────────
    print('\nI. 390px · 320px 레이아웃')
    ov = pg.evaluate("""() => {
      const out = {};
      out.doc = document.documentElement.scrollWidth - window.innerWidth;
      const foot = document.querySelector('.dy-cal-foot');
      out.foot = foot ? foot.scrollWidth - foot.clientWidth : 0;
      out.footH = foot ? Math.round(foot.getBoundingClientRect().height) : 0;
      return out; }""")
    ok(ov['doc'] <= 1, '390px 문서 가로 스크롤 0', ov)
    ok(ov['foot'] <= 1, '390px 달력 범례(5개) 가로 넘침 0', ov)
    ok(ov['footH'] <= 26, '390px 범례 한 줄 유지', ov)

    open_add(pg)
    set_dates(pg, '2026-12-10', '2026-12-15')
    fw = pg.evaluate("""() => {
      const row = document.querySelector('.plan-sheet .f-date-row');
      const ins = [...document.querySelectorAll('.plan-sheet input[type=date]')];
      const sum = document.querySelector('.plan-sheet .f-date-sum');
      const txt = document.querySelector('.plan-sheet .fds-txt');
      return { row: row.scrollWidth - row.clientWidth,
               inp: ins.map(e => e.scrollWidth - e.clientWidth),
               sum: sum.scrollWidth - sum.clientWidth,
               txt: txt.scrollWidth - txt.clientWidth }; }""")
    ok(fw['row'] <= 1 and max(fw['inp']) <= 1, '390px 시트 날짜 두 칸 가로 넘침 0', fw)
    ok(fw['sum'] <= 1 and fw['txt'] <= 1, '390px 미리보기 줄 글자 잘림 0', fw)
    pg.screenshot(path=SHOTS + '/390-sheet-range.png')
    cancel_sheet(pg)

    pg.click(cell('2026-12-22'))
    pg.wait_for_timeout(450)
    cardw = pg.evaluate("""() => { const e = document.querySelector('#dyPlanList .plan-card .pc-range');
      return e ? { sw: e.scrollWidth, cw: e.clientWidth, t: e.textContent } : null; }""")
    ok(cardw and cardw['sw'] <= cardw['cw'] + 1, '390px 카드 기간 배지(3일째 포함) 잘림 0', cardw)
    pg.screenshot(path=SHOTS + '/390-day-filter-3rd.png')

    pg.set_viewport_size({'width': 320, 'height': 568})
    pg.wait_for_timeout(450)
    ok(pg.evaluate('document.documentElement.scrollWidth - window.innerWidth') <= 1, '320px 문서 가로 스크롤 0')
    foot320 = pg.evaluate("""(() => { const f = document.querySelector('.dy-cal-foot');
      return { ov: f.scrollWidth - f.clientWidth, h: Math.round(f.getBoundingClientRect().height) }; })()""")
    ok(foot320['ov'] <= 1, '320px 달력 범례 넘침 0', foot320)
    ok(foot320['h'] <= 40, '320px 범례가 지나치게 여러 줄로 늘지 않음', foot320)
    ok(pg.evaluate('document.documentElement.scrollWidth - window.innerWidth') <= 1, '320px 날짜 선택 카드 포함 가로 넘침 0')
    cardw320 = pg.evaluate("""() => { const e = document.querySelector('#dyPlanList .plan-card .pc-range');
      return e ? { sw: e.scrollWidth, cw: e.clientWidth, t: e.textContent } : null; }""")
    ok(cardw320 and cardw320['sw'] <= cardw320['cw'] + 1, '320px 카드 기간 배지 잘림 0', cardw320)
    pg.screenshot(path=SHOTS + '/320-day-filter.png')
    deselect(pg)
    open_add(pg)
    set_dates(pg, '2026-12-28', '2027-01-02')
    fw320 = pg.evaluate("""() => {
      const row = document.querySelector('.plan-sheet .f-date-row');
      const ins = [...document.querySelectorAll('.plan-sheet input[type=date]')];
      const sum = document.querySelector('.plan-sheet .f-date-sum');
      const txt = document.querySelector('.plan-sheet .fds-txt');
      return { row: row.scrollWidth - row.clientWidth,
               inp: ins.map(e => e.scrollWidth - e.clientWidth),
               sum: sum.scrollWidth - sum.clientWidth,
               txt: txt.scrollWidth - txt.clientWidth }; }""")
    ok(fw320['row'] <= 1 and max(fw320['inp']) <= 1, '320px 시트 날짜 두 칸 넘침 0', fw320)
    ok(fw320['sum'] <= 1 and fw320['txt'] <= 1, '320px 달 넘는 기간 미리보기 글자 잘림 0', fw320)
    pg.screenshot(path=SHOTS + '/320-sheet-range.png')
    ok(pg.evaluate('document.documentElement.scrollWidth - window.innerWidth') <= 1, '320px 시트 열린 채 가로 스크롤 0')
    cancel_sheet(pg)
    pg.screenshot(path=SHOTS + '/320-calendar-range.png')

    br.close()

# ── J. 다른 방 무변경 · 오류 ─────────────────────────────────────────
print('\nJ. 다른 방 무변경 · JS 오류')
after_other = rest('/couple_plans?select=*&room_code=neq.' + urllib.parse.quote(ROOM) + '&order=id.asc')
after_real = rest('/couple_plans?select=*&room_code=eq.' + urllib.parse.quote('토끼와흑곰') + '&order=id.asc')
after_diaries_real = rest('/couple_diaries?select=*&room_code=eq.' + urllib.parse.quote('토끼와흑곰') + '&order=id.asc')
ok(after_other == before_other, '다른 방 약속 행 무변경', (len(before_other), len(after_other)))
ok(after_real == before_real, '실사용 방(토끼와흑곰) 약속 행 무변경', (len(before_real), len(after_real)))
ok(after_diaries_real == before_diaries_real, '실사용 방(토끼와흑곰) 교환일기 무변경', (len(before_diaries_real), len(after_diaries_real)))
ok(len(errors) == 0, 'JS 오류 0', errors[:3])

wipe_room(ROOM)
created.remove(ROOM)
left = rest('/couple_plans?select=id&room_code=eq.' + ROOM)
leftd = rest('/couple_diaries?select=id&room_code=eq.' + ROOM)
rooms_left = rest('/couple_rooms?select=room_code&room_code=eq.' + ROOM)
ok(left == [] and leftd == [] and rooms_left == [], '테스트 방 정리 완료', (left, leftd, rooms_left))

print('\n실패 %d' % len(fails))
for f in fails:
    print('  ❌', f)
print('스크린샷:', SHOTS)
raise SystemExit(1 if fails else 0)
