# -*- coding: utf-8 -*-
"""v70 「토끼와 흑곰」 교환일기 기간 선택(시작일~종료일) & 달력 연속 색칠 — 실브라우저(390×844) · 실제 Supabase.

  A. 기간 일기 쓰기 (2026-12-10 ~ 2026-12-15, 6일간)
     · 시트 날짜 칸이 시작일 · 종료일 두 칸, 기본 시작일=오늘 · 종료일 비어 있음(하루)
     · 10일~15일을 넣으면 미리보기 「12월 10일(목) ~ 15일(화) · 6일간」
     · 저장 → couple_diaries entry_date=2026-12-10 · end_date=2026-12-15 · 카드에 🗓️ 기간 배지
  B. 달력 연속 색칠
     · 10~15일 여섯 칸 모두 .dy-rng · 같은 배경색(연보라) · 9일/16일은 아님
     · 시작(10일) 왼쪽 둥근 모서리(11px)·오른쪽 4px, 끝(15일) 왼쪽 4px·오른쪽 11px, 가운데 4px
     · 주가 바뀌는 자리(12일 토 → 13일 일)는 이어 붙이지 않고 둥글게 끊는다
     · 칸 사이 3px 틈을 ::after 로 같은 색으로 이어 칠한다 · 범례 「기간 일기」
  C. 날짜 클릭 → 그날(기간) 일기 바로 조회 · 수정 · 삭제
     · 12일 클릭 → 선택 표시 · 「12월 12일 (토) · 이 날의 일기」 필터 바 · 기간 일기 카드 1장
     · 사진 피드의 교환일기(#diaryList)는 전체 유지 · 「↩️ 전체 일기 보기」로 해제
     · ✏️ 고치기 → 시작일·종료일 복원 → 종료일 17일로 늘리면 10~17일 색칠 · DB end_date 반영
     · 「하루로」 → 종료일 비우고 저장 → 하루 일기(end_date='') · 색칠 사라짐
  D. 기존 단일 날짜 일기 100% 호환
     · 종료일 없이 저장 → end_date='' · 기간 배지 없음 · 달력 색칠 아님(기존 점 표시)
     · 12일을 눌러도 기간 일기만 조회되고 하루 일기는 걸러지지 않는다(전체 보기에서 보임)
  E. 달을 넘는 기간(12/28 ~ 1/2) · 월 이동 · 삭제
     · 12월 28~31일 색칠(28일 왼쪽 둥근 시작, 31일은 달 끝에서 둥글게) · 1월 1~2일 색칠(1일 둥근 시작)
     · 1월 1일 클릭 → 그 기간 일기 조회 → 🗑 삭제 → DB 행 삭제 · 색칠 사라짐
  F. 새로고침 유지 — reload 뒤에도 10~15일 색칠 · 카드 2장(기간 1 + 하루 1)
  G. 390px 레이아웃 — 가로 넘침 0 (달력 범례·시트 날짜 두 칸·미리보기·필터 바)
  H. 320px 레이아웃 — 시트 날짜 두 칸·미리보기·달력 넘침 0
  I. 다른 방·실사용 방 무변경 · JS 오류 0

테스트 방(v70testXXXX)은 끝나면 지운다.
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
PORT = 8970
BASE = os.environ.get('CD_BASE', 'http://127.0.0.1:%d/index.html' % PORT)
SHOTS = os.environ.get('CD_SHOTS', '/workspace/tmp/v70shots')
os.makedirs(SHOTS, exist_ok=True)

ROOM = 'v70test%d' % random.randint(1000, 9999)
PIN = '7070'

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


def cell(pg, ds):
    return '#dyCalGrid .dy-cell[data-date="%s"]' % ds


def cls_of(pg, ds):
    return pg.eval_on_selector(cell(pg, ds), 'e => e.className')


def style_of(pg, ds):
    return pg.eval_on_selector(cell(pg, ds), """e => { const s = getComputedStyle(e);
      return { bg: s.backgroundColor, tl: s.borderTopLeftRadius, tr: s.borderTopRightRadius,
               bl: s.borderBottomLeftRadius, br: s.borderBottomRightRadius }; }""")


def after_of(pg, ds):
    return pg.eval_on_selector(cell(pg, ds), """e => { const s = getComputedStyle(e, '::after');
      return { content: s.content, w: s.width, bg: s.backgroundColor, left: s.left, right: s.right }; }""")


def diary_rows():
    return rest('/couple_diaries?select=*&room_code=eq.' + ROOM + '&order=id.asc')


def tab_diary(pg):
    pg.click('button[data-tab="diary"]')
    pg.wait_for_timeout(500)


def open_write(pg):
    pg.click('#dyDiaryWrite')
    pg.wait_for_selector('#sheet.on .diary-sheet', timeout=8000)
    pg.wait_for_timeout(350)


def save_sheet(pg):
    pg.click('.diary-sheet .acts .ok')
    pg.wait_for_timeout(900)
    pg.wait_for_function("document.querySelector('#sheet').classList.contains('on') === false", timeout=8000)
    pg.wait_for_timeout(1800)


def set_dates(pg, start=None, end=None):
    if start is not None:
        pg.fill('.diary-sheet input[aria-label="시작일"]', start)
    if end is not None:
        pg.fill('.diary-sheet input[aria-label="종료일 (선택)"]', end)
    pg.wait_for_timeout(200)


def set_month(pg, y, m):
    for _ in range(40):
        t = pg.inner_text('#dyCalTitle')
        if t.strip() == '%d년 %d월' % (y, m):
            return
        # 표시 중인 달과 목표 달 비교
        pg.evaluate("""(t) => { const b = document.querySelector('#dyCalTitle').textContent.trim();
           const mm = /(\\d+)년 (\\d+)월/.exec(b); if (!mm) return;
           const cur = (+mm[1]) * 12 + (+mm[2]); const go = t;
           const d = go > cur ? 1 : -1;
           document.querySelector(d > 0 ? '#dyCalNext' : '#dyCalPrev').click(); }""",
                    y * 12 + m)
        pg.wait_for_timeout(250)
    raise AssertionError('month not reached')


# ── 방 준비 ───────────────────────────────────────────────────────────
before_other = rest('/couple_diaries?select=room_code&room_code=neq.' + urllib.parse.quote(ROOM))
before_real = rest('/couple_diaries?select=room_code&room_code=eq.' + urllib.parse.quote('토끼와흑곰'))
wipe_room(ROOM)
rest('/couple_rooms', method='POST', body=[{'room_code': ROOM, 'pin': PIN, 'nick_a': '유진',
                                          'nick_b': '은지', 'start_date': '2026-07-18'}],
     prefer='return=representation')
created.append(ROOM)
print('v70 — 교환일기 기간 선택·달력 연속 색칠 점검 (방 %s)' % ROOM)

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
    ok(pg.locator('#dyCalGrid .dy-rng').count() == 0, '기간 일기 없을 땐 색칠 칸 0')

    # ── A. 기간 일기 쓰기 ───────────────────────────────────────────────
    print('\nA. 기간 일기 쓰기 (2026-12-10 ~ 15)')
    open_write(pg)
    d_ins = pg.locator('.diary-sheet input[type="date"]')
    ok(d_ins.count() == 2, '시트에 날짜 입력칸 2개(시작일·종료일)', d_ins.count())
    ok(pg.get_attribute('.diary-sheet input[aria-label="시작일"]', 'type') == 'date' and
       pg.get_attribute('.diary-sheet input[aria-label="종료일 (선택)"]', 'type') == 'date',
       '두 칸 모두 date 입력')
    start0 = pg.input_value('.diary-sheet input[aria-label="시작일"]')
    ok(start0 == '2026-12-21', '새 일기 기본 시작일 = 오늘(2026-12-21)', start0)
    ok(pg.input_value('.diary-sheet input[aria-label="종료일 (선택)"]') == '', '종료일은 기본 비어 있음(하루)')
    sum0 = pg.inner_text('.diary-sheet .fds-txt')
    ok('하루' in sum0 and sum0.startswith('📅'), '미리보기 — 기본은 하루', sum0)
    ok(not pg.is_visible('.diary-sheet .fds-clear'), '종료일 없을 땐 「하루로」 버튼 숨김')

    set_dates(pg, '2026-12-10', '2026-12-15')
    summ = pg.inner_text('.diary-sheet .fds-txt')
    ok(summ == '🗓️ 12월 10일(목) ~ 15일(화) · 6일간', "미리보기 — '12월 10일(목) ~ 15일(화) · 6일간'", summ)
    ok(pg.is_visible('.diary-sheet .fds-clear'), '기간을 넣으면 「하루로」 버튼 보임')
    pg.screenshot(path=SHOTS + '/390-sheet-range.png')

    # 거꾸로 넣으면 경고
    set_dates(pg, '2026-12-15', '2026-12-10')
    ok('종료일이 시작일보다 빨라요' in pg.inner_text('.diary-sheet .fds-txt'), '종료일<시작일이면 시트에서 경고')
    set_dates(pg, '2026-12-10', '2026-12-15')
    pg.fill('.diary-sheet input:not([type="date"])', '제주 여행 6일')
    pg.fill('.diary-sheet textarea', '12월 10일부터 15일까지 제주도에서 함께한 6일')
    save_sheet(pg)
    rows = diary_rows()
    ok(len(rows) == 1 and rows[0]['entry_date'] == '2026-12-10' and rows[0]['end_date'] == '2026-12-15',
       'DB 저장 — entry_date=2026-12-10 · end_date=2026-12-15', rows)
    ok(rows[0]['title'] == '제주 여행 6일' and rows[0]['sender'] == 'a', '제목·작성자 저장', rows[0])
    pg.wait_for_selector('#tabDiaryList .diary', timeout=6000)
    rng_txt = pg.inner_text('#tabDiaryList .diary .d-range')
    ok('12월 10일(목) ~ 15일(화) · 6일간' in rng_txt, '카드 기간 배지 — 12월 10일(목) ~ 15일(화) · 6일간', rng_txt)
    ok('12월 10일 목요일' in pg.inner_text('#tabDiaryList .diary .d-date'), '카드 날짜 라벨은 시작일 그대로')

    # ── B. 달력 연속 색칠 ───────────────────────────────────────────────
    print('\nB. 달력 연속 색칠 (10~15일)')
    ok('dy-rng' not in cls_of(pg, '2026-12-09') and 'dy-rng' not in cls_of(pg, '2026-12-16'),
       '기간 밖 9일·16일은 색칠 안 됨')
    for dd in range(10, 16):
        ok('dy-rng' in cls_of(pg, '2026-12-%02d' % dd), '%d일 색칠(dy-rng)' % dd)
    bgs = {style_of(pg, '2026-12-%02d' % dd)['bg'] for dd in range(11, 16)}
    ok(bgs == {'rgb(237, 228, 255)'}, '11~15일 다섯 칸 모두 같은 연보라 배경', bgs)
    ok(style_of(pg, '2026-12-10')['bg'] == 'rgb(223, 208, 255)', '저장 직후 선택된 10일은 진한 연보라(sel) — 기간 색칠 유지', style_of(pg, '2026-12-10'))
    # 2026-12: 13일(일)이 새 주줄 시작 · 12일(토)이 주줄 끝
    c10, c11, c12 = cls_of(pg, '2026-12-10'), cls_of(pg, '2026-12-11'), cls_of(pg, '2026-12-12')
    c13, c14, c15 = cls_of(pg, '2026-12-13'), cls_of(pg, '2026-12-14'), cls_of(pg, '2026-12-15')
    ok('rng-l' not in c10 and 'rng-r' in c10, '시작 10일 — 왼쪽 둥근 시작 · 오른쪽 이어짐', c10)
    ok('rng-l' in c11 and 'rng-r' in c11, '가운데 11일 — 양쪽 이어짐', c11)
    ok('rng-l' in c12 and 'rng-r' not in c12, '12일(토) — 주줄 끝에서 끊는다', c12)
    ok('rng-l' not in c13 and 'rng-r' in c13, '13일(일) — 새 주줄 시작, 앞줄과 이어 붙이지 않는다', c13)
    ok('rng-l' in c14 and 'rng-r' in c14, '가운데 14일 — 양쪽 이어짐', c14)
    ok('rng-l' in c15 and 'rng-r' not in c15, '끝 15일 — 왼쪽 이어짐 · 오른쪽 둥근 끝', c15)
    s10, s11, s15 = style_of(pg, '2026-12-10'), style_of(pg, '2026-12-11'), style_of(pg, '2026-12-15')
    ok(s10['tl'] == '11px' and s10['tr'] == '4px' and s10['bl'] == '11px' and s10['br'] == '4px',
       '시작 칸 모서리 — 왼쪽 11px · 오른쪽 4px', s10)
    ok(s11['tl'] == '4px' and s11['tr'] == '4px' and s11['bl'] == '4px' and s11['br'] == '4px',
       '가운데 칸 모서리 — 모두 4px', s11)
    ok(s15['tl'] == '4px' and s15['tr'] == '11px' and s15['bl'] == '4px' and s15['br'] == '11px',
       '끝 칸 모서리 — 왼쪽 4px · 오른쪽 11px', s15)
    af10, af15 = after_of(pg, '2026-12-10'), after_of(pg, '2026-12-15')
    ok(af10['content'] not in ('none', '') and af10['w'] == '4px' and af10['bg'] == 'rgb(237, 228, 255)',
       '10일 오른쪽 3px 틈을 같은 색 ::after 로 이어 칠함', af10)
    ok(af15['content'] not in ('none', '') and af15['w'] == '4px', '15일 왼쪽 3px 틈도 이어 칠함', af15)
    ok(after_of(pg, '2026-12-12')['right'] != '4px', '12일(토) 오른쪽은 이어 칠하지 않음(주줄 끝)', after_of(pg, '2026-12-12'))
    ok(pg.locator('#dyCalGrid .dy-rng').count() == 6, '색칠된 칸 정확히 6개', pg.locator('#dyCalGrid .dy-rng').count())
    ok('기간 일기' in pg.inner_text('.dy-cal-foot'), '달력 범례에 「기간 일기」')
    pg.screenshot(path=SHOTS + '/390-calendar-range.png')

    # ── C. 날짜 클릭 → 조회 · 수정 ───────────────────────────────────────
    print('\nC. 날짜 클릭 → 그날(기간) 일기 조회 · 수정')
    pg.click(cell(pg, '2026-12-12'))
    pg.wait_for_timeout(500)
    ok('sel' in cls_of(pg, '2026-12-12'), '12일 클릭 → 선택 표시(sel)')
    ok('dy-rng' in cls_of(pg, '2026-12-12') and 'sel' in cls_of(pg, '2026-12-12'),
       '선택해도 기간 색칠 유지')
    ok('12월 12일 (토) 약속' in pg.inner_text('#dyPlanHead'), '약속 머리말이 12월 12일로 바뀜', pg.inner_text('#dyPlanHead'))
    ok(pg.locator('#tabDiaryList .diary-selbar').count() == 1, '교환일기 필터 바 표시')
    ok('12월 12일 (토) · 이 날의 일기' in pg.inner_text('#tabDiaryList .dsb-txt'),
       '필터 바 — 12월 12일 (토) · 이 날의 일기', pg.inner_text('#tabDiaryList .dsb-txt'))
    ok(pg.locator('#tabDiaryList .diary').count() == 1, '12일을 덮는 기간 일기 1장이 바로 조회됨')
    ok(pg.locator('#tabDiaryList .diary .d-range').count() == 1, '필터된 카드에도 기간 배지')
    ok(pg.locator('#tabDiaryList .diary button[aria-label="일기 고치기"]').count() == 1 and
       pg.locator('#tabDiaryList .diary button[aria-label="일기 지우기"]').count() == 1,
       '필터된 카드에 수정 ✏️ · 삭제 🗑 버튼')
    pg.screenshot(path=SHOTS + '/390-day-filter.png')
    pg.locator('.dy-notes').scroll_into_view_if_needed()
    pg.wait_for_timeout(250)
    pg.screenshot(path=SHOTS + '/390-day-filter-card.png')
    pg.evaluate("() => { const v = document.querySelector('#v-diary'); if (v) v.scrollTop = 0; window.scrollTo(0, 0); }")
    pg.wait_for_timeout(200)

    # ✏️ 고치기 — 시작·종료 복원 확인
    pg.click('#tabDiaryList .diary button[aria-label="일기 고치기"]')
    pg.wait_for_selector('#sheet.on .diary-sheet', timeout=8000)
    pg.wait_for_timeout(350)
    ok(pg.input_value('.diary-sheet input[aria-label="시작일"]') == '2026-12-10' and
       pg.input_value('.diary-sheet input[aria-label="종료일 (선택)"]') == '2026-12-15',
       '고치기 시트 — 저장된 시작일·종료일 복원')
    ok(pg.inner_text('.diary-sheet .fds-txt') == '🗓️ 12월 10일(목) ~ 15일(화) · 6일간', '고치기 시트 미리보기 복원')
    set_dates(pg, None, '2026-12-17')
    ok(pg.inner_text('.diary-sheet .fds-txt') == '🗓️ 12월 10일(목) ~ 17일(목) · 8일간', '종료일 17일로 늘림 — 8일간')
    save_sheet(pg)
    rows = diary_rows()
    ok(rows[0]['entry_date'] == '2026-12-10' and rows[0]['end_date'] == '2026-12-17', 'DB end_date=2026-12-17', rows[0])
    ok('dy-rng' in cls_of(pg, '2026-12-16') and 'dy-rng' in cls_of(pg, '2026-12-17') and
       'dy-rng' not in cls_of(pg, '2026-12-18'), '달력 색칠도 10~17일로 늘어남(18일은 아님)')
    ok('rng-l' in cls_of(pg, '2026-12-17') and 'rng-r' not in cls_of(pg, '2026-12-17'), '새 끝 17일 둥근 끝')
    ok(pg.locator('#tabDiaryList .diary').count() == 1 and
       '~ 17일(목) · 8일간' in pg.inner_text('#tabDiaryList .diary .d-range'),
       '선택한 12일 필터 유지 — 늘어난 10~17일 기간 일기가 그대로 보임',
       pg.inner_text('#tabDiaryList .diary .d-range') if pg.locator('#tabDiaryList .diary').count() else 'no card')

    print('\nC-2. 「하루로」 → 하루 일기로 되돌리기')
    pg.click('#tabDiaryList .diary button[aria-label="일기 고치기"]')
    pg.wait_for_selector('#sheet.on .diary-sheet', timeout=8000)
    pg.wait_for_timeout(350)
    pg.click('.diary-sheet .fds-clear')
    pg.wait_for_timeout(200)
    ok(pg.input_value('.diary-sheet input[aria-label="종료일 (선택)"]') == '', '「하루로」 → 종료일 비워짐')
    ok(pg.inner_text('.diary-sheet .fds-txt') == '📅 12월 10일 목요일 · 하루', '「하루로」 → 미리보기 하루', pg.inner_text('.diary-sheet .fds-txt'))
    save_sheet(pg)
    rows = diary_rows()
    ok(rows[0]['entry_date'] == '2026-12-10' and rows[0]['end_date'] == '', "하루로 저장 → end_date=''", rows[0])
    ok(pg.locator('#dyCalGrid .dy-rng').count() == 0, '달력 기간 색칠 사라짐')
    ok(pg.locator('#tabDiaryList .diary .d-range').count() == 0, '카드 기간 배지 사라짐')
    ok(pg.locator('#tabDiaryList .diary').count() == 1 and '12월 10일 (목) · 이 날의 일기' in pg.inner_text('#tabDiaryList .dsb-txt'),
       '하루로 바꾸면 선택이 시작일 10일로 옮겨가고 그날 일기 1장이 보임', pg.inner_text('#tabDiaryList .dsb-txt'))
    pg.click(cell(pg, '2026-12-12'))
    pg.wait_for_timeout(450)
    ok(pg.locator('#tabDiaryList .diary').count() == 0 and '이 날에 쓴 일기가 없어요' in pg.inner_text('#tabDiaryList'),
       '12일에는 이제 하루 일기(10일)가 안 보이고 빈 안내')
    # 다시 기간으로 되돌리기 (10~15)
    pg.click('#tabDiaryList .diary-selbar .plan-reset')
    pg.wait_for_timeout(400)
    ok(pg.locator('#tabDiaryList .diary-selbar').count() == 0 and pg.locator('#tabDiaryList .diary').count() == 1,
       '「↩️ 전체 일기 보기」 → 필터 해제 · 전체 1장')
    ok(not pg.evaluate("!!document.querySelector('#dyCalGrid .sel')"), '필터 해제하면 날짜 선택도 풀림')
    pg.click('#tabDiaryList .diary button[aria-label="일기 고치기"]')
    pg.wait_for_selector('#sheet.on .diary-sheet', timeout=8000)
    pg.wait_for_timeout(350)
    set_dates(pg, None, '2026-12-15')
    save_sheet(pg)
    rows = diary_rows()
    ok(rows[0]['entry_date'] == '2026-12-10' and rows[0]['end_date'] == '2026-12-15', '다시 10~15일 기간으로 저장', rows[0])
    ok(pg.locator('#dyCalGrid .dy-rng').count() == 6, '다시 6칸 색칠')
    pg.click('#tabDiaryList .diary-selbar .plan-reset')
    pg.wait_for_timeout(400)
    ok(pg.locator('#tabDiaryList .diary-selbar').count() == 0 and not pg.evaluate("!!document.querySelector('#dyCalGrid .sel')"),
       '날짜 선택 해제(전체 보기) — 다음 단일 일기 시험 준비')

    # ── D. 기존 단일 날짜 일기 호환 ─────────────────────────────────────
    print('\nD. 기존 단일 날짜 일기 100% 호환')
    open_write(pg)
    ok(pg.input_value('.diary-sheet input[aria-label="시작일"]') == '2026-12-21', '필터 해제 뒤 새 일기 시작일 = 오늘')
    ok(pg.input_value('.diary-sheet input[aria-label="종료일 (선택)"]') == '', '종료일 비어 있음')
    pg.fill('.diary-sheet input:not([type="date"])', '하루 일기')
    pg.fill('.diary-sheet textarea', '종료일 없이 하루만 쓰는 예전 방식 일기')
    save_sheet(pg)
    rows = diary_rows()
    r_single = [r for r in rows if r['title'] == '하루 일기']
    ok(len(r_single) == 1 and r_single[0]['entry_date'] == '2026-12-21' and r_single[0]['end_date'] == '',
       "하루 일기 — entry_date=2026-12-21 · end_date=''", r_single)
    ok(pg.locator('#tabDiaryList .diary').count() == 1 and '12월 21일 (월) · 이 날의 일기' in pg.inner_text('#tabDiaryList .dsb-txt') and
       '하루 일기' in pg.inner_text('#tabDiaryList'), '저장 뒤 21일 필터에 하루 일기 1장이 보임')
    pg.click('#tabDiaryList .diary-selbar .plan-reset')
    pg.wait_for_timeout(400)
    ok(pg.locator('#tabDiaryList .diary').count() == 2, '전체 일기 2장(기간 1 + 하루 1)')
    single_card = pg.locator('#tabDiaryList .diary', has_text='하루 일기')
    ok(single_card.locator('.d-range').count() == 0, '하루 일기 카드에는 기간 배지 없음')
    ok('dy-rng' not in cls_of(pg, '2026-12-21'), '하루 일기는 기간 색칠 대상 아님')
    ok(pg.locator(cell(pg, '2026-12-21') + ' .mini-badges i.di').count() == 1, '하루 일기는 예전처럼 달력에 점(•)')
    pg.locator('.dy-notes').scroll_into_view_if_needed()
    pg.wait_for_timeout(250)
    pg.screenshot(path=SHOTS + '/390-diary-cards.png')
    pg.evaluate("() => { const v = document.querySelector('#v-diary'); if (v) v.scrollTop = 0; window.scrollTo(0, 0); }")
    pg.wait_for_timeout(200)
    ok('일기' in pg.get_attribute(cell(pg, '2026-12-21'), 'aria-label') and
       '기간 일기' not in pg.get_attribute(cell(pg, '2026-12-21'), 'aria-label'), '하루 일기 aria-label')
    ok('기간 일기' in pg.get_attribute(cell(pg, '2026-12-12'), 'aria-label'), '기간 일기 aria-label')
    # 12일 → 기간 일기만 / 21일 → 하루 일기만
    pg.click(cell(pg, '2026-12-12'))
    pg.wait_for_timeout(450)
    ok(pg.locator('#tabDiaryList .diary').count() == 1 and '제주 여행 6일' in pg.inner_text('#tabDiaryList'),
       '12일 클릭 → 기간 일기 1장만 조회(하루 일기 21일은 제외)')
    pg.click(cell(pg, '2026-12-21'))
    pg.wait_for_timeout(450)
    ok(pg.locator('#tabDiaryList .diary').count() == 1 and '하루 일기' in pg.inner_text('#tabDiaryList'),
       '21일 클릭 → 하루 일기 1장 조회')
    pg.click(cell(pg, '2026-12-21'))   # 선택 해제
    pg.wait_for_timeout(400)
    ok(pg.locator('#tabDiaryList .diary').count() == 2, '같은 날 다시 클릭 → 선택 해제 · 전체 2장')

    # ── E. 달을 넘는 기간 · 월 이동 · 삭제 ──────────────────────────────
    print('\nE. 달을 넘는 기간(12/28~1/2) · 월 이동 · 삭제')
    open_write(pg)
    set_dates(pg, '2026-12-28', '2027-01-02')
    ok(pg.inner_text('.diary-sheet .fds-txt') == '🗓️ 12월 28일(월) ~ 1월 2일(토) · 6일간',
       '달 넘는 기간 미리보기 — 12월 28일(월) ~ 1월 2일(토) · 6일간', pg.inner_text('.diary-sheet .fds-txt'))
    pg.fill('.diary-sheet input:not([type="date"])', '연말 여행')
    pg.fill('.diary-sheet textarea', '12월 28일부터 1월 2일까지')
    save_sheet(pg)
    ok(pg.locator('#dyCalGrid .dy-rng').count() == 10, '12월 안 기간 칸 = 10~15(6) + 28~31(4) = 10칸',
       pg.locator('#dyCalGrid .dy-rng').count())
    ok('rng-l' not in cls_of(pg, '2026-12-28') and 'rng-r' in cls_of(pg, '2026-12-28'), '28일 시작 둥근 왼쪽 · 오른쪽 이어짐')
    ok('rng-l' in cls_of(pg, '2026-12-31') and 'rng-r' not in cls_of(pg, '2026-12-31'),
       '31일은 달 끝(다음 칸은 1월 out 칸) → 오른쪽 둥글게 끊음')
    pg.screenshot(path=SHOTS + '/390-calendar-crossmonth.png')
    pg.click('#dyCalNext')
    pg.wait_for_timeout(500)
    ok(pg.inner_text('#dyCalTitle').strip() == '2027년 1월', '다음 달 2027년 1월로 이동')
    ok('dy-rng' in cls_of(pg, '2027-01-01') and 'dy-rng' in cls_of(pg, '2027-01-02') and
       'dy-rng' not in cls_of(pg, '2027-01-03'), '1월 1~2일만 색칠')
    ok('rng-l' not in cls_of(pg, '2027-01-01'), '1월 1일 — 12월에서 이어 받지 않고 왼쪽 둥근 시작')
    ok('rng-l' in cls_of(pg, '2027-01-02') and 'rng-r' not in cls_of(pg, '2027-01-02'), '1월 2일 둥근 끝')
    pg.screenshot(path=SHOTS + '/390-calendar-jan.png')
    # 1월 1일 클릭 → 기간 일기 조회 → 삭제
    pg.click(cell(pg, '2027-01-01'))
    pg.wait_for_timeout(500)
    ok(pg.locator('#tabDiaryList .diary').count() == 1 and '연말 여행' in pg.inner_text('#tabDiaryList'),
       '1월 1일 클릭 → 연말 여행(기간) 일기 조회')
    ok('1월 1일 (금) · 이 날의 일기' in pg.inner_text('#tabDiaryList .dsb-txt'), '필터 바 — 1월 1일 (금)')
    pg.once('dialog', lambda d: d.accept())
    pg.click('#tabDiaryList .diary button[aria-label="일기 지우기"]')
    pg.wait_for_timeout(2200)
    rows = diary_rows()
    ok(len([r for r in rows if r['title'] == '연말 여행']) == 0 and len(rows) == 2, '🗑 삭제 → DB에서 「연말 여행」 삭제 · 2장 남음', [r['title'] for r in rows])
    ok(pg.locator('#dyCalGrid .dy-rng').count() == 0, '삭제 뒤 1월 색칠 사라짐')
    ok('이 날에 쓴 일기가 없어요' in pg.inner_text('#tabDiaryList'), '삭제 뒤 빈 필터 안내')
    pg.screenshot(path=SHOTS + '/390-day-empty.png')

    # ── F. 새로고침 유지 ────────────────────────────────────────────────
    print('\nF. 새로고침 유지')
    pg.reload()
    wait_enter(pg)
    tab_diary(pg)
    set_month(pg, 2026, 12)
    ok(pg.locator('#dyCalGrid .dy-rng').count() == 6, 'reload 뒤에도 10~15일 6칸 색칠 유지',
       pg.locator('#dyCalGrid .dy-rng').count())
    ok(pg.locator('#tabDiaryList .diary').count() == 2, 'reload 뒤 선택 해제 → 전체 일기 2장(기간 1 + 하루 1)',
       pg.locator('#tabDiaryList .diary').count())
    ok(pg.locator('#tabDiaryList .diary .d-range').count() == 1, '기간 일기 1장만 기간 배지')
    pg.click(cell(pg, '2026-12-14'))
    pg.wait_for_timeout(450)
    ok(pg.locator('#tabDiaryList .diary').count() == 1 and '제주 여행 6일' in pg.inner_text('#tabDiaryList'),
       'reload 뒤에도 14일 클릭 → 기간 일기 조회')
    pg.screenshot(path=SHOTS + '/390-calendar-range-after-reload.png')
    pg.locator('.dy-notes').scroll_into_view_if_needed()
    pg.wait_for_timeout(250)
    pg.screenshot(path=SHOTS + '/390-day-filter-card-after-reload.png')
    pg.evaluate("() => { const v = document.querySelector('#v-diary'); if (v) v.scrollTop = 0; window.scrollTo(0, 0); }")
    pg.wait_for_timeout(200)
    pg.click('#tabDiaryList .diary-selbar .plan-reset')
    pg.wait_for_timeout(350)

    # ── G. 390px 레이아웃 ───────────────────────────────────────────────
    print('\nG. 390px 레이아웃')
    ov = pg.evaluate("""() => {
      const out = {};
      out.doc = document.documentElement.scrollWidth - window.innerWidth;
      const foot = document.querySelector('.dy-cal-foot');
      out.foot = foot ? foot.scrollWidth - foot.clientWidth : 0;
      const bar = document.querySelector('.diary-selbar');
      out.bar = bar ? Math.round(bar.getBoundingClientRect().width) : 0;
      return out; }""")
    ok(ov['doc'] <= 1, '390px 문서 가로 스크롤 0', ov)
    ok(ov['foot'] <= 1, '달력 범례(4개) 가로 넘침 0', ov)
    open_write(pg)
    set_dates(pg, '2026-12-10', '2026-12-15')
    fw = pg.evaluate("""() => {
      const row = document.querySelector('.diary-sheet .f-date-row');
      const ins = [...document.querySelectorAll('.diary-sheet input[type=date]')];
      const sum = document.querySelector('.diary-sheet .f-date-sum');
      const txt = document.querySelector('.diary-sheet .fds-txt');
      return { row: row.scrollWidth - row.clientWidth,
               inp: ins.map(e => e.scrollWidth - e.clientWidth),
               sum: sum.scrollWidth - sum.clientWidth,
               txt: txt.scrollWidth - txt.clientWidth,
               tw: txt.clientWidth, sw: txt.scrollWidth }; }""")
    ok(fw['row'] <= 1 and max(fw['inp']) <= 1, '390px 시트 날짜 두 칸 가로 넘침 0', fw)
    ok(fw['sum'] <= 1 and fw['txt'] <= 1, '390px 미리보기 줄 글자 잘림 0', fw)
    pg.screenshot(path=SHOTS + '/390-sheet-range.png')
    pg.click('.diary-sheet .acts .no')
    pg.wait_for_timeout(300)

    # ── H. 320px 레이아웃 ───────────────────────────────────────────────
    print('\nH. 320px 레이아웃')
    pg.set_viewport_size({'width': 320, 'height': 568})
    pg.wait_for_timeout(450)
    ok(pg.evaluate('document.documentElement.scrollWidth - window.innerWidth') <= 1, '320px 문서 가로 스크롤 0')
    foot320 = pg.evaluate("(() => { const f = document.querySelector('.dy-cal-foot'); return f.scrollWidth - f.clientWidth; })()")
    ok(foot320 <= 1, '320px 달력 범례 넘침 0', foot320)
    pg.click(cell(pg, '2026-12-12'))
    pg.wait_for_timeout(400)
    ok(pg.evaluate('document.documentElement.scrollWidth - window.innerWidth') <= 1, '320px 날짜 선택 필터 바 포함 가로 넘침 0')
    rng320 = pg.evaluate("""() => { const e = document.querySelector('#tabDiaryList .diary .d-range');
      return e ? { sw: e.scrollWidth, cw: e.clientWidth } : null; }""")
    ok(rng320 and rng320['sw'] <= rng320['cw'] + 1, '320px 카드 기간 배지 잘림 0', rng320)
    pg.click('#tabDiaryList .diary-selbar .plan-reset')
    pg.wait_for_timeout(300)
    open_write(pg)
    set_dates(pg, '2026-12-28', '2027-01-02')
    fw320 = pg.evaluate("""() => {
      const row = document.querySelector('.diary-sheet .f-date-row');
      const ins = [...document.querySelectorAll('.diary-sheet input[type=date]')];
      const sum = document.querySelector('.diary-sheet .f-date-sum');
      const txt = document.querySelector('.diary-sheet .fds-txt');
      return { row: row.scrollWidth - row.clientWidth,
               inp: ins.map(e => e.scrollWidth - e.clientWidth),
               sum: sum.scrollWidth - sum.clientWidth,
               txt: txt.scrollWidth - txt.clientWidth, sw: txt.scrollWidth, cw: txt.clientWidth }; }""")
    ok(fw320['row'] <= 1 and max(fw320['inp']) <= 1, '320px 시트 날짜 두 칸 넘침 0', fw320)
    ok(fw320['sum'] <= 1, '320px 미리보기 줄 넘침 0', fw320)
    ok(fw320['txt'] <= 1, '320px 달 넘는 기간 미리보기 글자 잘림 0', fw320)
    pg.screenshot(path=SHOTS + '/320-sheet-range.png')
    ok(pg.evaluate('document.documentElement.scrollWidth - window.innerWidth') <= 1, '320px 시트 열린 채 가로 스크롤 0')
    pg.click('.diary-sheet .acts .no')
    pg.wait_for_timeout(300)
    pg.screenshot(path=SHOTS + '/320-calendar-range.png')

    br.close()

# ── I. 다른 방 무변경 · 오류 ─────────────────────────────────────────
print('\nI. 다른 방 무변경 · JS 오류')
after_other = rest('/couple_diaries?select=room_code&room_code=neq.' + urllib.parse.quote(ROOM))
after_real = rest('/couple_diaries?select=room_code&room_code=eq.' + urllib.parse.quote('토끼와흑곰'))
ok(after_other == before_other, '다른 방 교환일기 행 무변경', (len(before_other), len(after_other)))
ok(after_real == before_real, '실사용 방(토끼와흑곰) 교환일기 무변경', after_real)
ok(len(errors) == 0, 'JS 오류 0', errors[:3])

wipe_room(ROOM)
created.remove(ROOM)
left = rest('/couple_diaries?select=id&room_code=eq.' + ROOM)
rooms_left = rest('/couple_rooms?select=room_code&room_code=eq.' + ROOM)
ok(left == [] and rooms_left == [], '테스트 방 정리 완료', (left, rooms_left))

print('\n실패 %d' % len(fails))
for f in fails:
    print('  ❌', f)
print('스크린샷:', SHOTS)
raise SystemExit(1 if fails else 0)
