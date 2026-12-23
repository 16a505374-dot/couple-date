#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""「토끼와 흑곰」 v74 자체 점검 — 💬 커플 부루마불 실시간 톡 + 이모티콘.

실제 app.js · index.html · style.css · stickers.js · sw.js 를 quickjs 로 그대로 확인한다.

검사 항목
  1) 버전 — index.html 의 모든 자원 ?v=74 (v=73 잔여 0) · sw.js CACHE 'couple-date-v74'
  2) 화면 골격 — 헤더 💬 톡 버튼 · 말풍선 토스트 · 하단 톡 시트(목록·문구 칩·탭·스티커 판·입력·보내기)
       · 보드 아래 톡 바 + 원탭 리액션 3개(😂 ❤️ 😱) · CSS 클래스 정의
  3) 실시간 채널 — 같은 `bluemarble:${code}` 채널에 'chat' · 'chat_log' 브로드캐스트를 등록,
       부르마불 톡은 bmSend('chat', …) 로만 나가고 DB(REST) 쓰기 없음
  4) 함수 실행(quickjs) — bmChatClean(정규화·80자 제한·빈 값·모르는 스티커 거부·mid 자동)
       · bmChatWho(🐻 유진 / 🐰 은지) · bmChatTabDefs(커플 12 · 기본 24 · 리액션) · bmChatLastPreview
  5) 스티커 자산 — stickers.js 의 STICKER_SVG 36종(커플 12 + 기본 24) 이 모두 있고 탭 목록이 그걸 쓴다
  6) 아이폰 키보드 — kbTyping · kbFixInput · focusin 예외에 #bmChatInput 포함 · 입력창 font-size 16px
       (사파리 자동 확대 방지) · 실제 키보드일 때만(bm-kb) 이모티콘 판을 접는다
  7) 구문 — app.js · stickers.js 파싱 오류 없음 · 기존 함수 유지

실제 브라우저 동작 점검은 test/v74-bluemarble-chat-playwright.py 가 한다.
실행: python3 test/v74-logic-sim.py
"""
import json
import os
import re
import sys

import quickjs

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
fails = []
checks = 0


def rd(p):
    with open(os.path.join(ROOT, p), encoding='utf-8') as f:
        return f.read()


def ok(cond, label, extra=''):
    global checks
    checks += 1
    print(('  ✅ ' if cond else '  ❌ ') + label + (('' if cond else ' — ' + str(extra)) if extra != '' else ''))
    if not cond:
        fails.append(label + ((' — ' + str(extra)) if extra != '' else ''))


def fn(name, src, indent='  '):
    try:
        start = src.index(indent + 'function ' + name + '(')
    except ValueError:
        start = src.index(indent + 'async function ' + name + '(')
    i = src.index('{', start)
    depth = 0
    for j in range(i, len(src)):
        if src[j] == '{':
            depth += 1
        elif src[j] == '}':
            depth -= 1
            if depth == 0:
                return src[start:j + 1]
    raise ValueError('unbalanced ' + name)


app = rd('app.js')
html = rd('index.html')
css = rd('style.css')
sw = rd('sw.js')
stickers = rd('stickers.js')

print('[1] 버전 v74')
ok('?v=74' in html and '?v=73' not in html, 'index.html 모든 자원 ?v=74 (v=73 잔여 0)',
   re.findall(r'\?v=7[0-9]', html))
ok(len(re.findall(r'\?v=74', html)) >= 15, 'index.html v=74 꼬리표 15곳 이상', len(re.findall(r'\?v=74', html)))
ok("var CACHE = 'couple-date-v74';" in sw, "sw.js CACHE = 'couple-date-v74'")

print('\n[2] 화면 골격 (index.html · app.js · style.css)')
for s in ['id="bmChatBtn"', 'id="bmChatBadge"', 'id="bmChatToast"', 'id="bmChat"', 'id="bmChatBack"',
          'id="bmChatClose"', 'id="bmChatList"', 'id="bmChatQuick"', 'id="bmChatTabs"', 'id="bmChatSticks"',
          'id="bmChatInput"', 'id="bmChatSend"']:
    ok(s in html, 'index.html — ' + s)
ok('class="bm-cs-input"' in html and 'maxlength="120"' in html and 'enterkeyhint="send"' in html,
   '톡 입력창 — 최대 120자 · enterkeyhint=send')
ok('class="bm-chat-toast" id="bmChatToast" aria-live="polite"' in html, '말풍선 토스트 aria-live=polite')
play = fn('bmPlayHtml', app)
for s in ["id=\"bmChatBar\"", "id=\"bmChatOpen\"", "id=\"bmChatLast\"", "id=\"bmChatUnread\"",
          'data-bm-chatqk="😂"', 'data-bm-chatqk="❤️"', 'data-bm-chatqk="😱"']:
    ok(s in play, 'bmPlayHtml — ' + s)
ok("📤 톡방에 공유" in play, '기존 톡 공유 단추 라벨 정리(📤 톡방에 공유)')
for cls in ['.bm-chatbar{', '.bm-chat-qk{', '.bm-chat-toast{', '.bm-chat-toast.on{', '.ct-card{', '.ct-bub{',
            '.bm-chat{', '.bm-chat.on{', '.bm-chat-sheet{', '.bm-cs-list{', '.bm-cs-quick{', '.bm-cs-chip{',
            '.bm-cs-tabs{', '.bm-cs-stick{', '.bm-cs-emojis{', '.bm-cs-emoji{', '.bm-cs-inrow{', '.bm-cs-input{',
            '.bm-cs-send{', '.bm-cmsg{', '.cm-bub.sticker{', '.bm-chat-badge{']:
    ok(cls in css, 'style.css — ' + cls)
ok('.bm-cs-input{' in css and 'font-size:16px' in css.split('.bm-cs-input{')[1].split('}')[0],
   '입력창 font-size 16px — 아이폰 사파리 자동 확대(화면 튐) 방지')
ok('body.kb-open.bm-kb .bm-chat .bm-cs-sticks{display:none}' in css, '진짜 키보드일 때만 이모티콘 판 접기(bm-kb)')
ok('@media (max-height:380px)' in css, '안드로이드 resizes-content(짧은 높이) 대비')

print('\n[3] 실시간 동기화 — 같은 bluemarble 채널의 chat / chat_log')
conn = fn('bmOnlineConnect', app)
ok("'chat', 'chat_log'" in conn, "bmOnlineConnect 이벤트 목록에 'chat' · 'chat_log' 등록")
ok("'bluemarble:' + (S.code || '')" in app and "ch.on('broadcast', { event: ev }" in conn,
   '기존 bluemarble:${code} 채널 브로드캐스트를 그대로 사용')
onmsg = fn('bmOnlineOnMsg', app)
ok("ev === 'chat'" in onmsg and 'onBmChat(p)' in onmsg, "bmOnlineOnMsg — 'chat' → onBmChat")
ok("ev === 'chat_log'" in onmsg and 'onBmChatLog(p)' in onmsg, "bmOnlineOnMsg — 'chat_log' → onBmChatLog")
emit = fn('bmChatEmit', app)
ok("bmSend('chat', { from: S.me, mid: m.mid, kind: m.kind, text: m.text, sid: m.sid, ts: m.ts, gid: BM.gid || '' })" in emit,
   "bmChatEmit — bmSend('chat', {...}) 로만 전송")
ok("BM.mode !== 'online' || !ON.active || !ON.joined || isSolo()" in emit,
   '온라인 대전이 아니면(혼자 테스트·한 폰·AI) 채널로 보내지 않고 내 화면에만 표시')
block = app[app.index('💬 부루마불 톡 + 이모티콘 (v74)'):app.index('/* 온라인 모드로 들어가기')]
ok('.from(' not in block and 'rest/v1' not in block and 'fetch(' not in block,
   '부루마불 톡 코드는 DB 쓰기 없음 — 브로드캐스트만')
ok("bmSend('chat_log'" in fn('bmChatSendLog', app) and 'bmChatSendLog(p.from)' in fn('onBmSyncRequest', app),
   '재입장(sync_request) 때 최근 톡(chat_log)도 같이 보내 이어서 볼 수 있다')
ok('bmChatTrackGid();' in fn('bmApplySnap', app), '상대가 새 판을 열면(gid 변경) 톡 목록도 새로 시작')
ok('bmChatReset(true)' in fn('bmStart', app) and 'bmChatReset(true)' in fn('bmQuit', app),
   '새 게임·그만두기 때 부루마불 톡 초기화')
ok('bmChatClose(); bmChatStopToast();' in fn('bmHide', app) and 'bmChatClose(); bmChatStopToast();' in fn('bmClose', app),
   '부루마불을 닫으면 톡 시트·말풍선 토스트도 닫힘')
ok("window.__bmChat = function ()" in app, '점검용 window.__bmChat() 상태 노출')

print('\n[4] 함수 실행 (quickjs)')
ctx = quickjs.Context()
ctx.eval('var window = {};' + stickers)
try:
    ctx.eval('(function(){' + '\n'.join([
        'var S = { me: "a" };',
        'var BM_CHAT_MAX = 80;',
        'var BM = { players: [{ name: "유진", em: "🐻" }, { name: "은지", em: "🐰" }] };',
        'var BMC = { list: [], seq: 0, unread: 0 };',
        'function nameOf(side){ return side === "a" ? "유진" : "은지"; }',
        'function emojiOf(side){ return side === "a" ? "🐻" : "🐰"; }',
        'function bmEsc(s){ return String(s); }',
        fn('bmChatSvg', app),
        fn('bmChatWho', app),
        fn('bmChatMid', app),
        fn('bmChatClean', app),
        fn('bmChatTabDefs', app),
        fn('bmChatLastPreview', app),
        'window.__t = { clean: bmChatClean, who: bmChatWho, mid: bmChatMid, defs: bmChatTabDefs, prev: bmChatLastPreview, BMC: BMC, BM: BM };',
        '})();'
    ]))
except Exception as e:
    ok(False, 'quickjs 채팅 함수 로드', e)
    raise

r = ctx.eval("JSON.stringify((function(){ var T=window.__t, o={}; "
             "o.txt = T.clean({ from:'b', kind:'text', text:'  안녕   나는   은지  ', ts: 1700000000000, mid:'m1' }); "
             "o.empty = T.clean({ from:'a', kind:'text', text:'   ' }); "
             "o.nul = T.clean(null); "
             "o.long = T.clean({ from:'a', kind:'text', text: new Array(200).join('가') }).text.length; "
             "o.badSt = T.clean({ from:'a', kind:'sticker', sid:'nope' }); "
             "o.goodSt = T.clean({ from:'a', kind:'sticker', sid:'cb_bear_love', ts: 1 }); "
             "o.badFrom = T.clean({ from:'x', kind:'text', text:'hi', ts: 1 }).from; "
             "o.whoA = T.who('a'); o.whoB = T.who('b'); "
             "var m1 = T.mid(), m2 = T.mid(); o.midDiff = (m1 !== m2) && m1.indexOf('a-') === 0; "
             "o.defs = T.defs().map(function(d){ return { id:d.id, kind:d.kind, n:(d.items||[]).length, label:d.label }; }); "
             "T.BMC.list = [{ from:'b', kind:'sticker', sid:'cb_rab_best' }]; o.prevSt = T.prev(); "
             "T.BMC.list = [{ from:'a', kind:'text', text:'ㅋㅋㅋ' }]; o.prevTx = T.prev(); "
             "return o; })())")
t = json.loads(r)
ok(t['txt']['text'] == '안녕 나는 은지' and t['txt']['from'] == 'b' and t['txt']['kind'] == 'text',
   'bmChatClean — 공백 정리 · 보낸 사람/종류 유지', t['txt'])
ok(t['empty'] is None and t['nul'] is None, '빈 톡 · 잘못된 값은 거부')
ok(t['long'] == 80, '톡 길이 최대 80자로 자름', t['long'])
ok(t['badSt'] is None, '모르는 스티커 id 는 거부(SVG 상수만 허용)')
ok(t['goodSt'] and t['goodSt']['sid'] == 'cb_bear_love' and t['goodSt']['kind'] == 'sticker', '커플 스티커 cb_bear_love 통과')
ok(t['badFrom'] == 'a', '알 수 없는 from 은 a 로 보정')
ok(t['whoA']['em'] == '🐻' and t['whoA']['name'] == '유진' and t['whoA']['idx'] == 0, 'bmChatWho(a) — 🐻 유진', t['whoA'])
ok(t['whoB']['em'] == '🐰' and t['whoB']['name'] == '은지' and t['whoB']['idx'] == 1, 'bmChatWho(b) — 🐰 은지', t['whoB'])
ok(t['midDiff'], '메시지 mid 는 매번 새로 만든다')
dd = {d['id']: d for d in t['defs']}
ok(len(t['defs']) == 3 and dd['couple']['n'] == 12 and dd['basic']['n'] == 24 and dd['emoji']['kind'] == 'emoji',
   '탭 3개 — 🐻🐰 커플 12 · 😊 기본 24 · ⚡ 리액션', t['defs'])
ok('커플 12' in dd['couple']['label'] and '기본 24' in dd['basic']['label'], '탭 이름표', [dd['couple']['label'], dd['basic']['label']])
ok(t['prevSt'] == '🐰 은지: 이모티콘' and t['prevTx'] == '🐻 유진: ㅋㅋㅋ', '톡 바 미리보기 문구', (t['prevSt'], t['prevTx']))

print('\n[5] 스티커 자산')
kn = re.search(r'const STICKER_SVG = (\{.*?\});\n', stickers, re.S)
kc = re.search(r'const COUPLE_STICKER_SVG = (\{.*?\});\n', stickers, re.S)
sv = json.loads(kn.group(1)) if kn else {}
sc = json.loads(kc.group(1)) if kc else {}
ok(len(sv) == 24 and len(sc) == 12 and len(set(sv) | set(sc)) == 36,
   'stickers.js 이모티콘 36종 — 기본 24 + 🐻🐰 커플 12', (len(sv), len(sc)))
ok('cb_bear_love' in sc and 'cb_together' in sc and 'love' in sv and 'wait' in sv, '커플·기본 대표 스티커 SVG 존재')
ok('Object.keys(COUPLE_STICKER_SVG).forEach(function (k) { STICKER_SVG[k] = COUPLE_STICKER_SVG[k]; });' in stickers,
   '커플 스티커가 런타임에 STICKER_SVG 로 합쳐진다(부루마불 톡이 같은 표를 씀)')
ok("if (pack.indexOf(pr[0]) >= 0) couple.push(pr); else basic.push(pr);" in app,
   '부루마불 톡 탭이 톡방 스티커 목록(STICKER_LIST · STICKER_PACK)을 그대로 재사용')
ok('BM_CHAT_CHIPS' in app and app.count("'ㅋㅋㅋㅋ'") >= 1 and "'파산 위기 😱'" in app, '짧은 리액션 문구 칩 정의(ㅋㅋㅋㅋ … 파산 위기 😱)')
ok("'😂', '🥹', '😱', '😡', '🥳', '😎', '🤔', '💸', '🔥', '👏', '❤️', '🙏'" in app, '리액션 이모지 12개')

print('\n[6] 아이폰 키보드 대응')
kb = fn('kbTyping', app)
ok("if (a.id === 'bmChatInput') return true;" in kb, 'kbTyping — #bmChatInput 도 키보드 입력으로 처리')
kf = fn('kbFixInput', app)
ok("actNow.id === 'bmChatInput'" in kf and "closest('.bm-cs-inrow')" in kf, 'kbFixInput — 부루마불 톡 입력줄을 키보드 위로 맞춤')
ok("if (t.id === 'chatInput' || t.id === 'bmChatInput') return;" in app, 'focusin 전역 scrollIntoView 에서 #bmChatInput 제외(화면 튐 방지)')
ok("e.target.id === 'bmChatInput') { try { kbKick(); }" in app, '포커스 시 kbKick() · 블러 시 applyKeyboardLayout()')
ok("actBm.id === 'bmChatInput' && (window.innerHeight - usable) > 100" in app, '실제 키보드가 올라왔을 때만 bm-kb 클래스')
ok("if (appEl && appEl.scrollTop) appEl.scrollTop = 0;" in fn('resetDocScroll', app), 'resetDocScroll — #app 스크롤도 0 으로 되돌림')

print('\n[7] 구문 · 기존 함수')
try:
    quickjs.Context().eval('(function(){' + app + '\n})')
    ok(True, 'app.js 구문 오류 없음')
except Exception as e:
    ok(False, 'app.js 구문 오류 없음', e)
try:
    quickjs.Context().eval('var window = {};' + stickers)
    ok(True, 'stickers.js 구문 오류 없음')
except Exception as e:
    ok(False, 'stickers.js 구문 오류 없음', e)
for f in ['function bmOnlineConnect(', 'function bmOnlineOnMsg(', 'function bmRender(', 'function bmPlayHtml(',
          'function bmOpen(', 'function bmClose(', 'function bmBind(', 'function bmStart(', 'function onBmState(']:
    ok(f in app, '기존 함수 유지 — ' + f)

print('\n검사 %d · 실패 %d' % (checks, len(fails)))
for f in fails:
    print('  ❌', f)
sys.exit(1 if fails else 0)
