# -*- coding: utf-8 -*-
"""v60 — sw.js 의 push 핸들러가 같은 tag 로 한 칸만 남기는지 (잠금화면에 쌓이지 않게).

CDP 로 실제 push 를 배달하면 headless Chromium 이 죽어서, sw.js 소스를 페이지에
그대로 실행해 push 이벤트만 직접 넣어 본다(같은 코드·같은 콜백).
"""
import functools
import os
import threading
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

os.environ['LD_LIBRARY_PATH'] = ('/workspace/.local/chromelibs-root/usr/lib/x86_64-linux-gnu:'
                                 '/workspace/.local/chromelibs-root/lib/x86_64-linux-gnu')
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8942
fails = []


class _Q(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


srv = ThreadingHTTPServer(('127.0.0.1', PORT), functools.partial(_Q, directory=ROOT))
srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start()


def ok(c, label, extra=''):
    print(('  ✅ ' if c else '  ❌ ') + label, '' if c else extra)
    if not c:
        fails.append(label)


SRC = open(os.path.join(ROOT, 'sw.js'), encoding='utf-8').read()

HARNESS = """(src) => {
  const shown = [];
  const calls = [];
  // sw.js 가 self.addEventListener / self.registration.showNotification 을 그대로 쓰도록 흉내
  window.registration = {
    showNotification: function (title, opts) { shown.push({ title: title, body: opts.body, tag: opts.tag, renotify: opts.renotify }); return Promise.resolve(); },
    getNotifications: function () { return Promise.resolve([]); }
  };
  window.__shown = shown;
  (0, eval)(src);
  window.__push = function (payload, at) {
    const ev = new Event('push');
    ev.data = { json: function () { return payload; }, text: function () { return JSON.stringify(payload); } };
    ev.waitUntil = function (p) { window.__wait = p; };
    window.dispatchEvent(ev);
  };
  return true;
}"""

with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={'width': 390, 'height': 844})
    pg = ctx.new_page()
    pg.on('pageerror', lambda e: print('   pageerror:', e))
    pg.goto('http://127.0.0.1:%d/README.md' % PORT)
    pg.evaluate(HARNESS, SRC)

    print('\n[1] 푸시 1건')
    pg.evaluate("""() => window.__push({title:'은지 · 토끼와 흑곰', body:'첫 번째 톡', tag:'couple-chat', url:'./'})""")
    pg.wait_for_timeout(400)
    shown = pg.evaluate('() => window.__shown.slice()')
    ok(len(shown) == 1, '알림 1건', shown)
    ok(shown and shown[0]['tag'] == 'couple-chat', 'tag = couple-chat (같은 칸)', shown)
    ok(shown and shown[0]['renotify'] is True, '첫 푸시는 소리·진동 있음(renotify true)', shown)

    print('\n[2] 같은 tag 로 3초 안에 또 (연달아 온 톡)')
    pg.evaluate("""() => window.__push({title:'은지 · 토끼와 흑곰', body:'두 번째 톡', tag:'couple-chat', url:'./'})""")
    pg.wait_for_timeout(400)
    shown = pg.evaluate('() => window.__shown.slice()')
    ok(len(shown) == 2, '두 번째도 알림은 뜬다', shown)
    ok(shown and shown[-1]['tag'] == 'couple-chat', '같은 tag → 잠금화면 한 칸을 덮어쓴다', shown)
    ok(shown and shown[-1]['renotify'] is False, '3초 안의 연속 푸시는 조용히 내용만 갱신', shown)

    print('\n[3] 3초 뒤 또 (새 소식)')
    pg.wait_for_timeout(3300)
    pg.evaluate("""() => window.__push({title:'은지 · 토끼와 흑곰', body:'세 번째 톡', tag:'couple-chat', url:'./'})""")
    pg.wait_for_timeout(400)
    shown = pg.evaluate('() => window.__shown.slice()')
    ok(shown and shown[-1]['renotify'] is True, '3초가 지나면 다시 소리·진동', shown[-1:])
    ok(all(s['tag'] == 'couple-chat' for s in shown), '모든 알림이 같은 tag', [s['tag'] for s in shown])
    br.close()

print('\n' + ('✅ 서비스워커 push 점검 통과' if not fails else '❌ 실패: %s' % fails))
