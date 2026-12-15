# -*- coding: utf-8 -*-
"""증거 이미지용 스크린샷 3장 (배포본 v61) → tmp/v61shots/ev-*.png"""
import json
import os
import random
import urllib.request

os.environ['LD_LIBRARY_PATH'] = ('/workspace/.local/chromelibs-root/usr/lib/x86_64-linux-gnu:'
                                 '/workspace/.local/chromelibs-root/lib/x86_64-linux-gnu')
from playwright.sync_api import sync_playwright

BASE = 'https://16a505374-dot.github.io/couple-date/index.html'
SHOTS = '/workspace/tmp/v61shots'
ROOM = 'v61shot%d' % random.randint(1000, 9999)
SB = 'https://njydvqnzdfuecffandoj.supabase.co'
KEY = ('eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Im5qeWR2cW56ZGZ1ZWNmZmFuZG9q'
       'Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTcyMjU5MzksImV4cCI6MjExMjgwMTkzOX0.'
       'FPFg3Aa5L7PxBHAjquo_qsVbaenABv91PKgBZBHADwE')
HDR = {'apikey': KEY, 'Authorization': 'Bearer ' + KEY, 'Content-Type': 'application/json'}
TABLES = ['couple_messages', 'couple_map', 'couple_comments', 'couple_diaries', 'couple_plans',
          'couple_bucket', 'couple_feed', 'couple_push_subs', 'couple_rooms']


def rest(path, method='GET', body=None, prefer=None):
    h = dict(HDR)
    if prefer:
        h['Prefer'] = prefer
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(SB + '/rest/v1' + path, data=data, method=method, headers=h)
    with urllib.request.urlopen(req, timeout=25) as r:
        raw = r.read()
    return json.loads(raw) if raw else None


for t in TABLES:
    try:
        rest('/' + t + '?room_code=eq.' + ROOM, method='DELETE')
    except Exception:
        pass
rest('/couple_rooms', method='POST', body=[{'room_code': ROOM, 'pin': '1234', 'nick_a': '유진', 'nick_b': '은지',
                                           'start_date': '2026-07-18'}], prefer='return=representation')
rest('/couple_messages', method='POST', body=[
    {'room_code': ROOM, 'sender': 'b', 'kind': 'text', 'text': '오늘 안동 많이 추워 🥶'},
    {'room_code': ROOM, 'sender': 'a', 'kind': 'text', 'text': '그래도 보고싶어'},
    {'room_code': ROOM, 'sender': 'b', 'kind': 'text', 'text': '나도 ❤️'},
], prefer='return=representation')
URL = BASE + '?room=' + ROOM + '&pin=1234&me=a'

with sync_playwright() as p:
    br = p.chromium.launch(args=['--disable-dev-shm-usage', '--mute-audio'])
    for (W, H) in [(320, 568), (360, 800), (390, 844)]:
        ctx = br.new_context(viewport={'width': W, 'height': H}, device_scale_factor=3, is_mobile=True,
                             has_touch=True, service_workers='block',
                             user_agent=('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
                                         '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'))
        pg = ctx.new_page()
        pg.goto(URL)
        pg.wait_for_selector('#views:not([hidden])', timeout=40000)
        pg.wait_for_timeout(5000)          # 토스트가 사라질 때까지
        pg.screenshot(path='%s/ev-home-%d.png' % (SHOTS, W))
        pg.click('.nav button[data-tab="chat"]')
        pg.wait_for_timeout(1200)
        pg.screenshot(path='%s/ev-chat-%d.png' % (SHOTS, W))
        ctx.close()
    br.close()

for t in TABLES:
    try:
        rest('/' + t + '?room_code=eq.' + ROOM, method='DELETE')
    except Exception:
        pass
print('done')
