# -*- coding: utf-8 -*-
"""「토끼와 흑곰」 v56 자체 점검 — ✨ 톡 맞춤법 교정 (정적 검사).

  1) 버전 — index.html 의 모든 자원이 ?v=56 · sw.js CACHE 'couple-date-v56' · ?v=55 잔여 0
  2) 배선 — 입력창 안 ✨ 버튼 · 미리보기 바 · 적용/취소 · 수정 시트의 ✨ + 되돌리기
  3) 엔진 — spell.js 규칙 개수·필수 패턴·외부 요청 없음(오프라인)
  4) 회귀 — 지도 확대(v55)·배지(v54)·답장(v40)·공감(v25) 표식이 그대로

실행: python3 test/v56-logic-sim.py
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fails = []


def rd(p):
    with open(os.path.join(ROOT, p), encoding='utf-8') as f:
        return f.read()


def ok(cond, label, extra=''):
    if cond:
        print('  ✅', label)
    else:
        fails.append(label)
        print('  ❌', label, extra)


html, sw, app, css, spell = rd('index.html'), rd('sw.js'), rd('app.js'), rd('style.css'), rd('spell.js')

print('[1] 버전')
vers = re.findall(r'\?v=(\d+)', html)
ok(vers and set(vers) == {'56'}, 'index.html 자원이 전부 ?v=56', sorted(set(vers)))
ok(vers.count('56') >= 14, 'index.html ?v=56 개수', len(vers))
ok('?v=55' not in html, "index.html 에 ?v=55 잔여 없음")
ok("var CACHE = 'couple-date-v56';" in sw, 'sw.js CACHE = couple-date-v56')
ok("'spell.js'" in sw, 'sw.js 프리캐시에 spell.js')
ok('spell.js?v=56' in html, 'spell.js 가 ?v=56 으로 로드')
ok(html.index('spell.js?v=56') < html.index('app.js?v=56'), 'spell.js 가 app.js 보다 먼저 로드')

print('\n[2] 화면 배선')
ok('id="spellBtn"' in html and 'aria-label="맞춤법 교정"' in html, '입력창 ✨ 버튼 + aria-label')
ok('class="ci-wrap"' in html, '입력칸 감싸는 .ci-wrap (입력칸 폭 유지)')
ok('id="spellBar"' in html and 'id="spellApply"' in html and 'id="spellCancel"' in html, '미리보기 바 + 적용/취소')
ok('id="spellOld"' in html and 'id="spellNew"' in html and 'id="spellCount"' in html, '바 안 원래·교정·N곳')
ok(html.index('id="replyBar"') < html.index('id="spellBar"') < html.index('class="chat-input"'),
   '바 순서: 답장 → 맞춤법 → 입력줄')
ok("'✨ 맞춤법 교정'" in app, '수정 시트의 ✨ 맞춤법 교정 버튼')
ok("'sp-note'" in app and "'되돌리기'" in app, '시트의 N곳 안내 + 되돌리기')
ok('function spellHide' in app and 'function spellShow' in app and 'function spellRun' in app, 'spellHide/Show/Run')
ok("$('#spellApply').addEventListener" in app, '[적용] 배선')
ok("$('#chatInput').addEventListener('input', function () { if (S.spell) spellHide(); })" in app,
   '미리보기 뒤 직접 고치면 바를 닫는다')
ok('spell: null' in app, 'S.spell 초기값')
ok('window.Spell.check' in app, '엔진(check) 호출')
ok('window.__spellState' in app, '점검용 __spellState 노출')
ok('맞춤법' in app.split('function openHelp')[1][:2000], '사용법(도움말)에 ✨ 안내')
ok('.spell-bar{' in css and '.chat-input .spell-btn{' in css and '.sp-edit-btn{' in css, 'CSS 세 가지')
ok('.spell-bar[hidden]{display:none' in css, '바 hidden 처리')

print('\n[3] 엔진 (spell.js)')
ok(spell.count('({') >= 0 and 'global.Spell = API' in spell, 'window.Spell 공개')
ok('global.__spellCheck = check' in spell, '테스트용 __spellCheck 공개')
rules = [l for l in spell.split('\n') if re.match(r'\s*(rule|ruleFn|afterRie)\(/', l)]
ok(len(rules) >= 100, '규칙 %d개 (100개 이상)' % len(rules), len(rules))
ok('global.SPELL_API' in spell, '외부 API 자리(비어 있음) 표시')
ok(not re.search(r'\bfetch\s*\(', spell) and 'XMLHttpRequest' not in spell,
   '엔진이 네트워크를 타지 않는다 (오프라인)')
ok('http://' not in spell and 'https://' not in spell, '엔진에 외부 주소 없음')
MUST = ['몇일', '됬', '웬지', '금새', '설레임', '바래', '역활', '갯수', '읍니다', '햇(?=', '잇(?=',
        '안되', '되요', '않(?=', '수(?=있', '것같', '할때', '꺼', '께', '텐데', '뿐', '몇(?=', '데로',
        '할려', '겟(?=', '엇(?=', '써(?=', '모파지']
missing = [m for m in MUST if m not in spell]
ok(not missing, '필수 패턴 %d종 모두 있음' % len(MUST), missing)
ok('diffSpans' in spell and 'highlight' in spell, '바뀐 곳 diff·highlight')
ok('function esc(' in spell, 'HTML 이스케이프 (미리보기 XSS 방지)')
ok('<script' not in spell.lower().replace('<script src="', ''), '엔진 안에 스크립트 주입 없음')

print('\n[4] 회귀 (예전 기능 표식)')
REGRESSION = [
    ('v55 지도 확대', "mapZoomReset" in html),
    ('v55 커플 스티커', 'avatar-bear.png' in sw),
    ('v54 배지', 'badge-sync' in sw),
    ('v40 답장 바', 'id="replyBar"' in html),
    ('v25 공감', "REACTIONS" in app or 'rb-more' in app),
    ('이모티콘 트레이', 'id="stickerTray"' in html),
    ('사진 전송', 'id="chatPhotoFile"' in html),
    ('톡 수정·삭제', 'openMsgMenu' in app),
]
for name, cond in REGRESSION:
    ok(cond, name + ' 그대로')

print('\n결과: %s (%d건 실패)' % ('통과' if not fails else '실패', len(fails)))
for f in fails:
    print('  -', f)
sys.exit(1 if fails else 0)
