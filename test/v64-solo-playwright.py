# -*- coding: utf-8 -*-
"""v64 「혼자 테스트하기 (1인 체험)」 점검 — 실브라우저 · 실제 Supabase.

  A. 입장 화면 (390×844)
     1) 첫 화면에 「혼자 테스트하기 (1인 체험)」 버튼 · 일반 사용자 권한 안내가 보인다
     2) 정식 방 만들기에서는 'solo-' 로 시작하는 방 코드를 막는다
     3) 버튼 한 번으로 입장 — couple_rooms 에 solo-<무작위 12자> · PIN 4자리 임시 방이 생기고
        me=a(일반 사용자) 로 들어간다 · 상단 띠에 「혼자 테스트 중 · 일반 사용자 권한」
  B. 혼자여도 모든 기능이 동작한다 (일반 사용자 a)
     톡 · 사진 피드 · 다이어리(약속·교환일기) · 생리 주기 · 자석 지도 · 흑곰팡 게임 · 설정
  C. 혼자 테스트 방 격리
     · 모든 DB 요청이 내 테스트 방(solo-…)으로만 좁혀진다 (다른 방·토끼와흑곰·couple-review 접근 0)
     · 푸시 구독(send-push · couple_push_subs) 0 · 통화·알림은 안내만
     · 새로고침해도 같은 테스트 방으로 자동 입장
  D. 설정 ⚙️ → 「정식 커플 방 만들기 (전환)」 → 입장 화면(새 방 탭 · 내 이름 미리 채움)
     상단 띠 「정식 방 →」 → 입장 화면 · 다시 혼자 테스트를 누르면 새 테스트 방(이전 기록 안 보임)
  E. 320px · 360px 폭 — 입장 화면 · 상단 띠 · 모든 탭 가로 넘침 0
  F. 기존 방(토끼와흑곰 / 0316, couple-review / 2026) 은 그대로 (읽기만 비교)

테스트로 만든 혼자 테스트 방은 끝나면 지운다.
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
PORT = 8935
BASE = 'http://127.0.0.1:%d/index.html' % PORT
SHOTS = '/workspace/tmp/v64shots'
os.makedirs(SHOTS, exist_ok=True)
PHOTO = '/workspace/test-assets/test-photo.jpg'

SB = 'https://njydvqnzdfuecffandoj.supabase.co'
KEY = ('eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Im5qeWR2cW56ZGZ1ZWNmZmFuZG9q'
       'Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTcyMjU5MzksImV4cCI6MjExMjgwMTkzOX0.'
       'FPFg3Aa5L7PxBHAjquo_qsVbaenABv91PKgBZBHADwE')
HDR = {'apikey': KEY, 'Authorization': 'Bearer ' + KEY, 'Content-Type': 'application/json'}
TABLES = ['couple_messages', 'couple_map', 'couple_comments', 'couple_diaries', 'couple_plans',
          'couple_bucket', 'couple_feed', 'couple_push_subs', 'couple_rooms']
fails = []
created = []          # 테스트가 만든 혼자 테스트 방 코드 (정리용)


class _Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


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


def wait_gate(pg):
    pg.wait_for_selector('#gate:not([hidden])', timeout=25000)
    pg.wait_for_timeout(500)


def wait_enter(pg):
    pg.wait_for_selector('#views:not([hidden])', timeout=30000)
    pg.wait_for_timeout(2600)


def overflow_report(pg, selectors):
    return pg.evaluate("""(sels) => {
      const out = [];
      sels.forEach(function (s) {
        document.querySelectorAll(s).forEach(function (e) {
          if (!e || e.hidden) return;
          if (e.offsetParent === null && getComputedStyle(e).position !== 'fixed') return;
          const sw = e.scrollWidth, cw = e.clientWidth;
          if (cw > 0 && sw > cw + 1) out.push({ sel: s, sw: sw, cw: cw, cls: (e.className || '').toString().slice(0, 40) });
        });
      });
      return out;
    }""", list(selectors))


def doc_overflow(pg):
    return pg.evaluate("""() => ({
      docW: document.documentElement.scrollWidth, vw: window.innerWidth,
      bodyW: document.body.scrollWidth, appW: document.getElementById('app').scrollWidth,
      appCW: document.getElementById('app').clientWidth
    })""")


def close_sheet(pg):
    if pg.locator('#sheet.on').count():
        pg.click('#sheetClose')
        pg.wait_for_timeout(400)


def open_game(pg):
    pg.evaluate("() => document.querySelector('#gameCard .mini-card.game') ? document.querySelector('#gameCard .mini-card.game').click() : null")
    pg.wait_for_timeout(900)


def snapshot_room(code):
    """읽기만 — 방 한 줄과 그 방의 기록 개수를 비교용으로 담는다."""
    q = urllib.parse.quote(code)
    row = rest('/couple_rooms?select=*&room_code=eq.' + q)
    counts = {}
    for t in TABLES:
        if t == 'couple_rooms':
            continue
        r = rest('/' + t + '?select=room_code&room_code=eq.' + q)
        counts[t] = len(r or [])
    return json.dumps({'row': row, 'counts': counts}, sort_keys=True, ensure_ascii=False)


BEFORE_EXISTING = snapshot_room('토끼와흑곰')
BEFORE_REVIEW = snapshot_room('couple-review')

errors = []
TABS = [('home', '우리', ['#ddayCard', '#weatherCard', '.stat-row', '#fortuneCard', '#gameCard', '#analyzeCard', '#bucketList', '#milestoneList']),
        ('chat', '톡', ['.chat-top', '#chatList', '.chat-input']),
        ('feed', '피드', ['.feed-head', '#feedList']),
        ('diary', '다이어리', ['.dy-hero', '.mini-cal', '#dyCalGrid', '#tabDiaryList']),
        ('cycle', '주기', ['#cycHero', '.cyc-love', '.cal-card', '.cyc-settings']),
        ('map', '지도', ['.map-bar', '.map-stage', '.map-wrap', '.map-list'])]

with sync_playwright() as p:
    br = p.chromium.launch(args=['--disable-dev-shm-usage', '--mute-audio'])

    # ══════════ A. 입장 화면 — 혼자 테스트하기 ══════════
    print('A. 입장 화면 — 「혼자 테스트하기 (1인 체험)」 (390×844)')
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                         is_mobile=True, has_touch=True, service_workers='block')
    pg = ctx.new_page()
    reqs = []

    def _on_req(r):
        if ('supabase.co/rest/v1' in r.url) or ('supabase.co/functions/v1' in r.url):
            reqs.append({'m': r.method, 'u': r.url, 'b': r.post_data or ''})
    pg.on('request', _on_req)
    pg.on('console', lambda m: errors.append('A console: ' + m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errors.append('A pageerror: ' + str(e)))
    pg.goto(BASE)
    wait_gate(pg)
    ok(pg.is_visible('#btnSoloTest'), '첫 화면에 「혼자 테스트하기」 버튼이 보인다')
    solo_txt = pg.inner_text('#gateSolo')
    ok('혼자 테스트하기' in solo_txt and '1인 체험' in solo_txt, '버튼에 「혼자 테스트하기 · 1인 체험」', solo_txt)
    ok('일반 사용자 권한' in solo_txt, '일반 사용자 권한이라고 안내한다', solo_txt)
    pg.screenshot(path=SHOTS + '/390-gate-solo.png')

    # 정식 방 만들기에서는 solo- 코드를 막는다
    pg.fill('#crMyName', '민수')
    pg.fill('#crPartnerName', '지영')
    pg.fill('#crRoom', 'solo-abc123')
    pg.fill('#crPin', '1234')
    pg.click('#btnGateCreate')
    pg.wait_for_timeout(700)
    ok('solo-' in pg.inner_text('#gateErr') and '혼자 테스트 전용' in pg.inner_text('#gateErr'),
       "정식 방 만들기에서 'solo-' 코드를 막는다", pg.inner_text('#gateErr'))
    pg.screenshot(path=SHOTS + '/390-gate-solo-blocked.png')

    # 한 번에 입장
    pg.goto(BASE)             # 입력값 초기화 (아직 세션 없음)
    wait_gate(pg)
    reqs.clear()
    pg.click('#btnSoloTest')
    wait_enter(pg)
    ok(pg.is_hidden('#gate'), '버튼 한 번으로 입장 화면이 닫히고 바로 들어간다')
    code1 = pg.evaluate("() => localStorage.getItem('cd_room')")
    created.append(code1)
    ok(bool(code1) and code1.startswith('solo-') and len(code1) == 17 and code1[5:].isalnum(),
       '격리된 무작위 테스트 방 코드(solo- + 12자)가 만들어진다', code1)
    ok(pg.evaluate("() => localStorage.getItem('cd_me')") == 'a', '일반 사용자(a)로 들어간다')
    ok('room=' + code1 in pg.url and 'me=a' in pg.url, '주소에도 테스트 방이 남는다', pg.url)
    row = rest('/couple_rooms?select=*&room_code=eq.' + code1)
    ok(len(row) == 1, 'couple_rooms 에 테스트 방이 하나 생겼다', len(row))
    if row:
        r0 = row[0]
        ok(bool(r0.get('pin')) and len(str(r0['pin'])) == 4 and str(r0['pin']).isdigit(),
           'PIN 은 무작위 4자리', r0.get('pin'))
        ok(r0.get('nick_a') == '테스터' and r0.get('nick_b') == '테스트 짝꿍',
           '기본 이름은 테스터 · 테스트 짝꿍', (r0.get('nick_a'), r0.get('nick_b')))
        ok(str(r0.get('pin')) != '0316' and str(r0.get('pin')) != '2026', '기존 방 PIN 과 겹치지 않는다')
    ok(pg.is_visible('#soloBar'), '상단에 「혼자 테스트 중」 띠가 보인다')
    bar_txt = pg.inner_text('#soloBar')
    ok('혼자 테스트 중' in bar_txt and '일반 사용자 권한' in bar_txt, '띠에 혼자 테스트 중 · 일반 사용자 권한 안내', bar_txt)
    ok(pg.evaluate("() => document.body.classList.contains('solo-mode')"), 'body.solo-mode 표시')
    ok(pg.is_visible('#ddayCard .dday-card'), '「우리」 홈이 그려졌다')
    pg.screenshot(path=SHOTS + '/390-solo-home.png')

    # ══════════ B. 혼자서 모든 기능 ══════════
    print('\nB. 혼자여도 모든 탭·기능이 일반 사용자로 동작한다')
    for key, name, extra in TABS:
        pg.click('.nav button[data-tab="%s"]' % key)
        pg.wait_for_timeout(800)
        live = pg.evaluate("() => { const v = document.querySelector('.view.on'); return v ? v.id : '' }")
        ok(live == 'v-' + key, '%s 탭이 열린다' % name, live)
        miss = pg.evaluate("""(sels) => sels.filter(function (s) { const e = document.querySelector(s); return !e; })""", extra)
        ok(not miss, '%s 탭 내용이 그려진다' % name, miss)
        d = doc_overflow(pg)
        ok(d['docW'] <= d['vw'] + 1 and d['appW'] <= d['appCW'] + 1, '%s 탭 가로 넘침 0' % name, d)
        if key in ('home', 'chat', 'diary', 'cycle', 'map'):
            pg.screenshot(path=SHOTS + '/390-solo-%s.png' % key)

    # 톡
    pg.click('.nav button[data-tab="chat"]')
    pg.wait_for_timeout(800)
    CHAT = 'v64 혼자 톡 테스트'
    pg.fill('#chatInput', CHAT)
    pg.click('#chatSend')
    pg.wait_for_timeout(2200)
    ok(pg.evaluate("(s) => [...document.querySelectorAll('#chatList .msg .bubble')].some(b => b.textContent.includes(s))", CHAT),
       '혼자여도 톡 보내기가 동작한다')
    mm = rest('/couple_messages?select=sender,text&room_code=eq.' + code1 + '&order=id.desc&limit=1')
    ok(len(mm) == 1 and mm[0]['sender'] == 'a' and mm[0]['text'] == CHAT, '보낸 톡이 내 테스트 방(a)에만 저장됐다', mm)
    ok(pg.evaluate("() => document.querySelector('#chatList .msg .rmk') ? document.querySelector('#chatList .msg .rmk').hidden : true"),
       '상대가 없으니 읽음 표시는 조용하다')

    # 피드 사진
    pg.click('.nav button[data-tab="feed"]')
    pg.wait_for_timeout(800)
    CAP = 'v64 혼자 사진'
    pg.set_input_files('#photoFile', PHOTO)
    pg.wait_for_selector('#sheet.on', timeout=8000)
    pg.wait_for_timeout(500)
    pg.fill('#sheetBody textarea', CAP)
    pg.evaluate("() => { const b = [...document.querySelectorAll('#sheetBody .acts button')].find(x => x.textContent.includes('올리기')); if (b) b.click(); }")
    pg.wait_for_timeout(4200)
    ff = rest('/couple_feed?select=sender,caption&room_code=eq.' + code1)
    ok(len(ff) >= 1 and ff[0]['caption'] == CAP and ff[0]['sender'] == 'a', '사진 피드 올리기가 동작한다', ff)
    ok(pg.evaluate("() => document.querySelectorAll('#feedList .post').length") >= 1, '피드에 사진 카드가 보인다')

    # 다이어리 — 약속 · 교환일기
    pg.click('.nav button[data-tab="diary"]')
    pg.wait_for_timeout(800)
    ok(pg.eval_on_selector_all('#dyCalGrid > *', 'e => e.length') >= 28, '다이어리 달력이 그려진다')
    pg.click('#dyPlanAdd')
    pg.wait_for_selector('#sheet.on', timeout=6000)
    pg.wait_for_timeout(500)
    pg.fill('#sheetBody input[placeholder^="예: 경주"]', 'v64 혼자 약속')
    pg.evaluate("() => document.querySelector('#sheetBody .acts .ok').click()")
    pg.wait_for_timeout(2200)
    ok('v64 혼자 약속' in pg.inner_text('#dyPlanList'), '약속 추가가 동작한다')
    pg.evaluate("() => { const b = document.getElementById('dyDiaryWrite'); if (b) b.click(); }")
    pg.wait_for_selector('#sheet.on', timeout=6000)
    pg.wait_for_timeout(500)
    pg.fill('#sheetBody input[placeholder^="오늘을 한 줄로"]', 'v64 혼자 일기')
    pg.fill('#sheetBody textarea', '혼자서도 교환일기를 쓸 수 있어요')
    pg.evaluate("() => document.querySelector('#sheetBody .acts .ok').click()")
    pg.wait_for_timeout(2200)
    dd = rest('/couple_diaries?select=sender,title&room_code=eq.' + code1)
    ok(len(dd) >= 1 and dd[0]['title'] == 'v64 혼자 일기' and dd[0]['sender'] == 'a', '교환일기 쓰기가 동작한다', dd)
    ok('v64 혼자 일기' in pg.inner_text('#tabDiaryList'), '쓴 일기가 다이어리에 보인다')

    # 생리 주기
    pg.click('.nav button[data-tab="cycle"]')
    pg.wait_for_timeout(800)
    ok(pg.eval_on_selector_all('#calGrid > *', 'e => e.length') >= 28, '생리 주기 달력이 그려진다')
    today = pg.evaluate("() => { const d = new Date(); const p = n => String(n).padStart(2,'0'); return d.getFullYear()+'-'+p(d.getMonth()+1)+'-'+p(d.getDate()); }")
    pg.fill('#inLastPeriod', today)
    pg.click('#cycSave')
    pg.wait_for_timeout(2200)
    cy = rest('/couple_rooms?select=last_period&room_code=eq.' + code1)
    ok(len(cy) == 1 and cy[0].get('last_period') == today, '생리 주기 저장이 동작한다', cy)

    # 자석 지도
    pg.click('.nav button[data-tab="map"]')
    pg.wait_for_timeout(800)
    ok(pg.eval_on_selector_all('#koreaSvg path', 'e => e.length') >= 10, '전국 자석 지도가 그려진다')
    pg.click('#slotBtn')
    pg.wait_for_timeout(2200)
    slot = pg.inner_text('#slotCity')
    ok(slot and slot != '다음 여행지는?', '랜덤 여행지 룰렛이 뽑힌다 (%s)' % slot)
    pg.screenshot(path=SHOTS + '/390-solo-map-slot.png')

    # 흑곰팡 게임
    pg.click('.nav button[data-tab="home"]')
    pg.wait_for_timeout(700)
    open_game(pg)
    ok(pg.locator('#gameOv:not([hidden])').count() == 1, '흑곰팡 게임이 열린다')
    ok(pg.eval_on_selector_all('#gameBoard .gb', 'e => e.length') >= 49, '게임판 49칸이 그려진다')
    pg.evaluate("() => document.querySelector('#gameStart .gs-btn[data-mode=\"moves\"]').click()")
    pg.wait_for_timeout(1200)
    gm = pg.evaluate("() => ({moves: window.__CD.G.moves, score: window.__CD.G.score})")
    ok(gm['moves'] == 30, '혼자서도 게임이 시작된다', gm)
    pg.screenshot(path=SHOTS + '/390-solo-game.png')
    pg.click('#gameClose')
    pg.wait_for_timeout(600)

    # 무료 통화 · 알림 — 혼자 테스트 방에서는 안내만
    pg.click('#hCall')
    pg.wait_for_timeout(700)
    ok(pg.locator('#callOv[hidden]').count() == 1, '혼자 테스트 방에서는 통화 화면이 열리지 않는다')
    ok('통화할 상대가 없어요' in pg.inner_text('#toast'), '통화 버튼 안내: 통화할 상대가 없어요', pg.inner_text('#toast'))
    pg.wait_for_timeout(2600)
    pg.click('#hAlert')
    pg.wait_for_timeout(700)
    ok('알림을 보낼 상대가 없어요' in pg.inner_text('#toast'), '알림 버튼 안내: 알림을 보낼 상대가 없어요', pg.inner_text('#toast'))
    pg.wait_for_timeout(2600)

    # 설정 시트
    pg.click('#hSettings')
    pg.wait_for_timeout(800)
    ok(pg.locator('#sheet.on').count() == 1, '설정 시트가 열린다')
    stxt = pg.inner_text('#sheet')
    ok('혼자 테스트 방 설정' in stxt, '설정 제목이 「혼자 테스트 방 설정」')
    ok('지금은 혼자 테스트 중이에요' in stxt and '일반 사용자 권한' in stxt, '설정에 혼자 테스트 안내 상자가 있다')
    ok(pg.locator('#sheetBody .solo-go').count() == 1 and '정식 커플 방' in pg.inner_text('#sheetBody .solo-go'),
       '설정에 「정식 커플 방 만들기 (전환)」 버튼이 있다')
    ok(pg.evaluate("() => ![...document.querySelectorAll('#sheetBody button')].some(b => b.textContent.includes('우리 방 링크 복사'))"),
       '혼자 테스트 방에는 초대 링크 버튼이 없다')
    ovs = overflow_report(pg, ['#sheet', '#sheetBody', '#sheetBody .solo-note', '#sheetBody .f', '#sheetBody .acts'])
    ok(len(ovs) == 0, '설정 시트 가로 넘침 0', ovs)
    pg.screenshot(path=SHOTS + '/390-solo-settings.png')
    close_sheet(pg)

    # 새로고침해도 같은 테스트 방으로 자동 입장
    pg.reload()
    wait_enter(pg)
    ok(pg.is_hidden('#gate'), '새로고침해도 입장 화면 없이 이어서 들어간다')
    ok(pg.evaluate("() => localStorage.getItem('cd_room')") == code1, '같은 혼자 테스트 방으로 이어진다')
    ok(pg.is_visible('#soloBar'), '새로고침 후에도 「혼자 테스트 중」 띠가 보인다')

    # ══════════ C. 격리 — 모든 요청이 내 테스트 방에만 ══════════
    print('\nC. 격리 — 다른 방·푸시에 손대지 않는다')
    cap = [r for r in reqs if ('/rest/v1/' in r['u'])]
    others = []
    for r in cap:
        u, b, m = r['u'], r['b'], r['m']
        if ('room_code=eq.' + code1) in u:
            continue
        # 새 행은 본문(room_code)에 내 방 코드가 들어 있어야 한다
        if m in ('POST', 'PATCH', 'PUT', 'DELETE') and code1 in b:
            continue
        if '/storage/v1' in u or '/rest/v1/couple_photos' in u:
            continue
        others.append((m, u[:140]))
    ok(not others, '모든 DB 요청이 내 혼자 테스트 방으로만 좁혀진다', others[:4])
    leak = [r['u'] for r in cap if ('토끼와흑곰' in r['u'] or 'couple-review' in r['u'] or 'send-push' in r['u'] or 'couple_push_subs' in r['u'])]
    ok(not leak, '다른 방(토끼와흑곰·couple-review)·푸시 요청 0건', leak[:3])
    ok(not [r for r in reqs if 'functions/v1' in r['u']], 'send-push(Edge Function) 호출 0건')
    subs = rest('/couple_push_subs?select=endpoint&room_code=eq.' + code1)
    ok(len(subs) == 0, '혼자 테스트 방의 푸시 구독 0건')
    ok(len(errors) == 0, 'A~C 화면 JS 오류 0건', '; '.join(errors[:4]))

    # ══════════ D. 정식 커플 방으로 전환 ══════════
    print('\nD. 설정에서 정식 커플 방으로 전환 · 다시 혼자 테스트')
    pg.click('#hSettings')
    pg.wait_for_timeout(800)
    pg.once('dialog', lambda d: d.accept())
    pg.click('#sheetBody .solo-go')
    wait_gate(pg)
    ok(pg.is_visible('#gateCreateForm') and not pg.is_visible('#gateEnterForm'), '전환하면 입장 화면의 「새 커플 방 만들기」 탭으로 돌아온다')
    ok(pg.is_hidden('#soloBar'), '전환하면 상단 띠가 사라진다')
    ok(pg.evaluate("() => localStorage.getItem('cd_room')") in (None, ''), '테스트 방 세션이 지워진다')
    ok(pg.input_value('#crMyName') == '테스터', '내 이름(테스터)이 새 방 양식에 미리 채워진다', pg.input_value('#crMyName'))
    ok(pg.input_value('#crPartnerName') == '' and pg.input_value('#crRoom') == '', '상대 이름·방 코드는 비어 있다')
    pg.screenshot(path=SHOTS + '/390-gate-after-convert.png')

    pg.click('#btnSoloTest')
    wait_enter(pg)
    code1b = pg.evaluate("() => localStorage.getItem('cd_room')")
    created.append(code1b)
    ok(code1b != code1 and code1b.startswith('solo-'), '다시 누르면 새 혼자 테스트 방이 열린다', code1b)
    pg.click('.nav button[data-tab="chat"]')
    pg.wait_for_timeout(900)
    ok(not pg.evaluate("(s) => [...document.querySelectorAll('#chatList .msg .bubble')].some(b => b.textContent.includes(s))", CHAT),
       '새 테스트 방에는 이전 테스트 방의 톡이 보이지 않는다')

    # 상단 띠 「정식 방 →」
    pg.once('dialog', lambda d: d.accept())
    pg.click('#soloBarBtn')
    wait_gate(pg)
    ok(pg.is_visible('#gateCreateForm') and pg.is_hidden('#soloBar'), '상단 띠 「정식 방 →」 으로도 입장 화면으로 전환')
    ctx.close()

    # ══════════ E. 320px · 360px ══════════
    for W, H in ((320, 700), (360, 800)):
        print('\nE. %dpx 폭 — 입장 화면 · 상단 띠 · 모든 탭' % W)
        e = []
        c = br.new_context(viewport={'width': W, 'height': H}, device_scale_factor=2,
                           is_mobile=True, has_touch=True, service_workers='block')
        q = c.new_page()
        q.on('console', lambda m, b=e: b.append('console: ' + m.text) if m.type == 'error' else None)
        q.on('pageerror', lambda ex, b=e: b.append('pageerror: ' + str(ex)))
        q.goto(BASE)
        wait_gate(q)
        ov1 = overflow_report(q, ['#gate', '.g-card', '.g-tabs', '#gateCreateForm', '#gateSolo', '#btnSoloTest'])
        d = doc_overflow(q)
        ok(len(ov1) == 0 and d['docW'] <= W + 1, '%dpx 입장 화면 가로 넘침 0' % W, (ov1, d))
        q.screenshot(path=SHOTS + '/%d-gate-solo.png' % W)
        q.click('#gateTabEnter')
        q.wait_for_timeout(500)
        ov2 = overflow_report(q, ['#gate', '.g-card', '#gateEnterForm', '#gateSolo', '#btnSoloTest'])
        ok(len(ov2) == 0, '%dpx 기존 방 탭에서도 넘침 0' % W, ov2)

        q.click('#btnSoloTest')
        wait_enter(q)
        codex = q.evaluate("() => localStorage.getItem('cd_room')")
        created.append(codex)
        ok(bool(codex) and codex.startswith('solo-'), '%dpx 에서도 혼자 테스트 입장' % W, codex)
        dbar = overflow_report(q, ['#soloBar', '#hdr', '.nav'])
        ok(len(dbar) == 0, '%dpx 상단 띠·헤더·내비 넘침 0' % W, dbar)
        for key, name, extra in TABS:
            q.click('.nav button[data-tab="%s"]' % key)
            q.wait_for_timeout(750)
            ov = overflow_report(q, ['#soloBar', '#v-' + key, '#views', '.nav'] + extra)
            dd2 = doc_overflow(q)
            ok(len(ov) == 0 and dd2['docW'] <= W + 1 and dd2['appW'] <= dd2['appCW'] + 1,
               '%dpx %s 탭 가로 넘침 0' % (W, name), (ov[:3], dd2))
            q.screenshot(path=SHOTS + '/%d-solo-%s.png' % (W, key))
        ok(len(e) == 0, '%dpx 화면 JS 오류 0건' % W, '; '.join(e[:4]))
        c.close()

    br.close()

# ══════════ F. 기존 방 보존 ══════════
print('\nF. 기존 방 보존 확인 (읽기만)')
ok(snapshot_room('토끼와흑곰') == BEFORE_EXISTING, '기존 방(토끼와흑곰 / 0316)과 그 기록이 그대로다')
ok(snapshot_room('couple-review') == BEFORE_REVIEW, '심사용 방(couple-review / 2026)이 그대로다')

wipe_all()
left = [c for c in created if rest('/couple_rooms?select=room_code&room_code=eq.' + urllib.parse.quote(c))]
ok(not left, '테스트로 만든 혼자 테스트 방을 모두 정리했다', left)

print()
if fails:
    print('실패 %d건: %s' % (len(fails), ', '.join(fails)))
    raise SystemExit(1)
print('OK  v64 혼자 테스트하기 (1인 체험) 점검 통과')
