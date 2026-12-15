# -*- coding: utf-8 -*-
"""v60 배포 전 점검 — 예전 톡 알림 폭탄(2026-12-15 20:55 제보) 재발 방지.

  A. 제보 재현 조건
     1) 이미 톡 120개(상대 60 · 나 60)가 있는 방을 처음 열어도 알림은 0건이고,
        워터마크(이미 본 톡 id)가 가장 최신 톡 id 로 잡힌다
     2) 첫 로드가 실패해 톡 목록이 비어 있는 상태에서 폴링이 돌아도 알림 0건
        (v59 까지는 '가장 오래된 100개'를 새 톡으로 착각해 상대 톡 60건을 쐈다)
     3) 그 상태에서 복구되면 알림 없이 조용히 기준선만 잡는다
  B. 진짜 새 톡
     4) 상대가 새 톡 1건 → 알림 정확히 1건(내용 일치), 다시 폴링해도 추가 0건
     5) 상대가 3건 동시 → 알림 1건('외 2건'으로 묶임)
     6) 새로고침해도 예전 톡 알림 0건(워터마크가 기기에 남는다)
     7) 앱을 보고 있을 때는 잠금화면 알림을 만들지 않는다(소리·토스트만)
  C. 회귀 없음 — 톡 전송·탭 이동·콘솔 에러 0건

테스트 방(v60checkXXXX)은 끝나면 지운다. `CD_BASE=` 로 배포본도 같은 점검.
"""
import json
import os
import random
import threading
import urllib.request
import functools
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

os.environ['LD_LIBRARY_PATH'] = ('/workspace/.local/chromelibs-root/usr/lib/x86_64-linux-gnu:'
                                 '/workspace/.local/chromelibs-root/lib/x86_64-linux-gnu')
from playwright.sync_api import sync_playwright

BASE = os.environ.get('CD_BASE', 'http://localhost:8931/index.html')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = '/workspace/tmp/v60shots'
os.makedirs(SHOTS, exist_ok=True)

ROOM = 'v60check%d' % random.randint(1000, 9999)
PIN = '1234'
SB = 'https://njydvqnzdfuecffandoj.supabase.co'
KEY = ('eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Im5qeWR2cW56ZGZ1ZWNmZmFuZG9q'
       'Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTcyMjU5MzksImV4cCI6MjExMjgwMTkzOX0.'
       'FPFg3Aa5L7PxBHAjquo_qsVbaenABv91PKgBZBHADwE')
HDR = {'apikey': KEY, 'Authorization': 'Bearer ' + KEY, 'Content-Type': 'application/json'}
TABLES = ['couple_messages', 'couple_map', 'couple_comments', 'couple_diaries', 'couple_plans',
          'couple_bucket', 'couple_feed', 'couple_push_subs', 'couple_rooms']
fails = []


class _Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


if not BASE.startswith('http://localhost') or ':8931' in BASE:
    _srv = ThreadingHTTPServer(('127.0.0.1', 8931), functools.partial(_Quiet, directory=ROOT))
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
            rest('/' + tbl + '?room_code=eq.' + code, method='DELETE')
        except Exception:
            pass


def seed(code, rows):
    if not rows:
        return []
    return rest('/couple_messages', method='POST', body=rows, prefer='return=representation')


def partner_msg(code, text):
    return seed(code, [{'room_code': code, 'sender': 'b', 'kind': 'text', 'text': text}])[0]


# 앱이 쓰는 알림 창구를 가로채 기록만 남긴다 (실제 알림 권한·서비스워커 대신)
FAKE = r"""
window.__notifs = [];
window.__hidden = false;
try {
  Object.defineProperty(Document.prototype, 'hidden', { configurable: true,
    get: function () { return window.__hidden === true; } });
  Object.defineProperty(Document.prototype, 'visibilityState', { configurable: true,
    get: function () { return window.__hidden ? 'hidden' : 'visible'; } });
} catch (e) {}
window.__setHidden = function (v) {
  window.__hidden = (v === true);
  document.dispatchEvent(new Event('visibilitychange'));
};
function FakeNotification(title, opts) { window.__notifs.push({ title: title, body: (opts || {}).body, tag: (opts || {}).tag }); }
FakeNotification.permission = 'granted';
FakeNotification.requestPermission = function () { return Promise.resolve('granted'); };
window.Notification = FakeNotification;
try {
  Object.defineProperty(navigator, 'serviceWorker', { configurable: true, get: function () {
    return {
      ready: Promise.resolve({ showNotification: function (t, o) {
        window.__notifs.push({ title: t, body: (o || {}).body, tag: (o || {}).tag });
        return Promise.resolve();
      } }),
      controller: null, addEventListener: function () {}, removeEventListener: function () {},
      register: function () { return Promise.resolve({ update: function () { return Promise.resolve(); } }); }
    };
  } });
} catch (e) {}
"""

URL = BASE + '?room=' + ROOM + '&pin=' + PIN + '&me=a'

wipe_room(ROOM)
rest('/couple_rooms', method='POST', body=[{'room_code': ROOM, 'pin': PIN, 'nick_a': '유진',
                                           'nick_b': '은지', 'start_date': '2026-07-18'}],
     prefer='return=representation')
# 제보 당시 방과 같은 모양 — 상대·나 톡이 섞인 기존 대화 120개 (상대 60)
rows = []
for i in range(60):
    rows.append({'room_code': ROOM, 'sender': 'b', 'kind': 'text', 'text': '옛톡 %02d' % i})
    rows.append({'room_code': ROOM, 'sender': 'a', 'kind': 'text', 'text': '내옛톡 %02d' % i})
seed(ROOM, rows)
old_max = rest('/couple_messages?select=id&room_code=eq.' + ROOM + '&order=id.desc&limit=1')[0]['id']
print('v60 — 알림 폭탄 재발 방지 점검 (방 %s · 옛 톡 120개, 최신 id %s)' % (ROOM, old_max))

errors = []
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                         is_mobile=True, has_touch=True, service_workers='block',
                         user_agent=('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
                                     '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'))
    ctx.add_init_script(FAKE)
    pg = ctx.new_page()
    pg.on('console', lambda m: errors.append('console: ' + m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    # 푸시 발송은 이 점검에서 필요 없다 (테스트 방에는 구독자가 없다)
    pg.route('**/functions/v1/send-push', lambda r: r.fulfill(status=200, body='{"ok":true,"sent":0}'))

    # ── 1. 기존 대화가 있는 방을 처음 연다 ────────────────────────
    print('\n[1] 기존 톡 120개가 있는 방을 처음 열 때')
    pg.goto(URL)
    pg.wait_for_selector('#views:not([hidden])', timeout=30000)
    pg.wait_for_timeout(1500)
    st = pg.evaluate('() => window.__CD.nf.state()')
    notifs = pg.evaluate('() => window.__notifs.slice()')
    ok(len(notifs) == 0, '첫 로드에 알림 0건', [n['body'] for n in notifs])
    ok(st['loaded'] is True, '톡 목록을 다 불러왔다', st)
    ok(st['wm'] == old_max, '워터마크 = 최신 톡 id (%s)' % old_max, st['wm'])
    n_chat = pg.eval_on_selector_all('#chatList .bubble', 'els => els.length')
    ok(n_chat > 0, '톡 화면은 그대로 그려진다 (%d개 말풍선)' % n_chat)

    # ── 2. 톡 목록이 빈 상태에서 폴링 (제보 재현 조건) ────────────
    print('\n[2] 첫 로드가 실패해 톡 목록이 비었을 때 폴링해도 조용한가')
    block = {'on': True}

    def msgs_route(route):
        if block['on'] and route.request.method == 'GET':
            route.fulfill(status=503, body='{"message":"blocked for test"}')
        else:
            route.continue_()
    pg2 = ctx.new_page()
    pg2.route('**/rest/v1/couple_messages*', msgs_route)
    pg2.route('**/functions/v1/send-push', lambda r: r.fulfill(status=200, body='{"ok":true,"sent":0}'))
    pg2.goto(URL)
    pg2.wait_for_timeout(500)
    pg2.evaluate('() => window.__setHidden(true)')
    pg2.wait_for_timeout(4000)             # 로드 재시도(2회)가 모두 실패할 때까지
    for _ in range(3):
        pg2.evaluate('() => window.__CD.nf.poll()')
        pg2.wait_for_timeout(700)
    st2 = pg2.evaluate('() => window.__CD.nf.state()')
    n2 = pg2.evaluate('() => window.__notifs.length')
    ok(n2 == 0, '톡 목록이 빈 채로 폴링해도 알림 0건', n2)
    ok(st2['loaded'] is False, '아직 톡 목록은 비어 있다(폴링이 새 톡을 찾지 않음)', st2)

    # ── 3. 복구 — 알림 없이 기준선만 ─────────────────────────────
    print('\n[3] 연결이 돌아오면 알림 없이 조용히 기준선만')
    block['on'] = False
    for _ in range(3):
        pg2.evaluate('() => window.__CD.nf.poll()')
        pg2.wait_for_timeout(900)
    st3 = pg2.evaluate('() => window.__CD.nf.state()')
    n3 = pg2.evaluate('() => window.__notifs.length')
    ok(n3 == 0, '복구되면서 예전 톡 알림이 쏟아지지 않는다', n3)
    ok(st3['loaded'] is True, '복구 후 톡 목록을 불러왔다', st3)
    ok(st3['wm'] >= old_max, '복구 후 워터마크도 최신 톡 이상 (%s)' % st3['wm'])
    pg2.close()

    # ── 4. 진짜 새 톡 1건 ─────────────────────────────────────────
    print('\n[4] 상대가 새 톡 1건 (앱은 잠금화면 = hidden)')
    pg.evaluate('() => window.__setHidden(true)')
    pg.wait_for_timeout(300)
    new1 = partner_msg(ROOM, '오늘 저녁 뭐 먹지?')
    pg.wait_for_timeout(300)
    pg.evaluate('() => window.__CD.nf.poll()')
    pg.wait_for_timeout(1200)
    ns = pg.evaluate('() => window.__notifs.slice()')
    ok(len(ns) == 1, '새 톡 1건 → 알림 정확히 1건', [n['body'] for n in ns])
    ok(ns and ns[0]['body'] == '오늘 저녁 뭐 먹지?', '알림 내용이 그 톡', ns)
    ok(ns and '은지' in (ns[0]['title'] or ''), '알림 제목에 보낸 사람', ns)
    ok(ns and ns[-1]['tag'] == 'couple-chat', 'tag 로 한 칸에 덮어쓴다', ns)
    pg.evaluate('() => window.__CD.nf.poll()')
    pg.wait_for_timeout(1000)
    ok(pg.evaluate('() => window.__notifs.length') == 1, '같은 톡을 다시 폴링해도 추가 알림 0건')

    # ── 5. 3건 동시 → 1건으로 묶임 ───────────────────────────────
    print('\n[5] 상대가 3건을 한꺼번에')
    for t in ['보고싶어', '언제 와?', '기다릴게 🐻']:
        partner_msg(ROOM, t)
    pg.wait_for_timeout(1600)
    pg.evaluate('() => window.__CD.nf.poll()')
    pg.wait_for_timeout(1300)
    ns = pg.evaluate('() => window.__notifs.slice()')
    ok(1 <= len(ns) <= 3, '3건이 와도 알림이 3건을 넘지 않는다 (총 %d건)' % len(ns), [n['body'] for n in ns])
    ok(ns and ns[-1]['body'].startswith('기다릴게 🐻'), '마지막 알림은 최신 톡', ns[-1:])
    last_count = len(ns)
    pg.evaluate('() => window.__CD.nf.poll()')
    pg.wait_for_timeout(900)
    ok(pg.evaluate('() => window.__notifs.length') == last_count, '다시 폴링해도 추가 0건')

    # ── 6. 새로고침 후에도 예전 톡 0건 ───────────────────────────
    print('\n[6] 새로고침 (앱 다시 열기)')
    pg.reload()
    pg.wait_for_selector('#views:not([hidden])', timeout=30000)
    pg.wait_for_timeout(2000)
    ns = pg.evaluate('() => window.__notifs.length')
    st = pg.evaluate('() => window.__CD.nf.state()')
    ok(ns == 0, '다시 열어도 알림 0건', ns)
    ok(st['wm'] >= old_max, '워터마크가 기기에 남아 있다 (%s)' % st['wm'], st['wm'])

    # 재연결(online)·페이지 복귀(pageshow) 때도 예전 톡이 되살아나지 않는가
    pg.evaluate('() => window.__setHidden(true)')
    pg.evaluate("""() => { window.dispatchEvent(new Event('online'));
                            window.dispatchEvent(new Event('pageshow')); }""")
    pg.wait_for_timeout(1500)
    pg.evaluate('() => window.__CD.nf.poll()')
    pg.wait_for_timeout(1200)
    ok(pg.evaluate('() => window.__notifs.length') == 0, '네트워크 재연결·복귀에도 알림 0건')

    # ── 7. 앱을 보고 있으면 잠금화면 알림 없음 ──────────────────
    print('\n[7] 앱을 보고 있을 때 (visible)')
    pg.evaluate('() => window.__setHidden(false)')
    partner_msg(ROOM, '지금 뭐 해?')
    pg.wait_for_timeout(300)
    pg.evaluate('() => window.__CD.nf.poll()')
    pg.wait_for_timeout(1100)
    ok(pg.evaluate('() => window.__notifs.length') == 0, '보고 있으면 알림을 만들지 않는다')
    tx = pg.inner_text('#toast') if pg.query_selector('#toast') else ''
    ok('지금 뭐 해?' in tx, '대신 화면에 토스트로 알려 준다: %r' % tx.strip(), tx)

    # ── 8. 회귀 — 톡 보내기·탭 이동 ─────────────────────────────
    print('\n[8] 회귀 — 톡 보내기 · 탭 이동')
    pg.click('.nav button[data-tab="chat"]')
    pg.wait_for_timeout(600)
    before = pg.eval_on_selector_all('#chatList .bubble', 'els => els.length')
    pg.fill('#chatInput', '나도 보고싶어')
    pg.click('#chatSend')
    pg.wait_for_timeout(1500)
    after = pg.eval_on_selector_all('#chatList .bubble', 'els => els.length')
    ok(after == before + 1, '톡 전송이 그대로 동작 (%d → %d)' % (before, after))
    sent = rest('/couple_messages?select=id,text&room_code=eq.' + ROOM + '&order=id.desc&limit=1')[0]
    ok(sent['text'] == '나도 보고싶어', 'DB 에도 저장됐다', sent)
    pg.click('.nav button[data-tab="home"]')
    pg.wait_for_timeout(700)
    ok(pg.eval_on_selector('#v-home', 'e => e.classList.contains("on")'), '홈 탭으로 돌아온다')
    pg.screenshot(path=SHOTS + '/v60-home.png')

    print('\n[9] 3건이 한 순간에 도착하면 알림 1건으로 묶기')
    pg.reload()
    pg.wait_for_selector('#views:not([hidden])', timeout=30000)
    pg.wait_for_timeout(1500)
    pg.evaluate('() => window.__setHidden(true)')
    before_n = pg.evaluate('() => window.__notifs.length')
    pg.evaluate("""() => {
      const now = new Date().toISOString();
      const top = window.__CD.nf.watermark();
      ['한방1', '한방2', '한방3'].forEach(function (t, i) {
        window.__CD.nf.notify({ id: top + 500 + i, sender: 'b', kind: 'text', text: t, created_at: now });
      });
    }""")
    pg.wait_for_timeout(900)
    ns = pg.evaluate('() => window.__notifs.slice(%d)' % before_n)
    ok(len(ns) == 1, '한 순간에 3건이 와도 알림은 1건', [n['body'] for n in ns])
    ok(ns and ns[0]['body'] == '한방3 · 외 2건', '최신 톡 + 외 2건으로 묶인다', ns)

    print('\n[10] 콘솔 에러')
    ok(len(errors) == 0, '콘솔 에러 0건', errors[:4])
    br.close()

wipe_room(ROOM)
print('\n%s' % ('✅ 전부 통과 (%d개 검사)' % 0 if not fails else '❌ 실패 %d건:' % len(fails)))
for f in fails:
    print('   -', f)
