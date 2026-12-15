# -*- coding: utf-8 -*-
"""app.js 의 키보드 레이아웃 블록(v36)을 quickjs 로 실제 실행해
   입력창이 키보드 위에 딱 붙는지 시나리오별로 확인한다."""
import json
import os
import quickjs

HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, '..', 'app.js'), encoding='utf-8').read()
start = src.index('  /* ══════════════ 톡 입력창 · 키보드 ══════════════ */')
end = src.index('  /* 화면 높이를 px 로도 잡아 둔다')
block = src[start:end]

HARNESS = r"""
// ── 최소 DOM/뷰포트 스텁 ─────────────────────────────
var GEO = { appTop: null, appH: null, vvH: 0, vvTop: 0, hdrH: 113, brokenContent: 0 };
var LOG = [];
function num(v) { return parseFloat(v) || 0; }
var rootStyle = {
  props: {},
  setProperty: function (k, v) { this.props[k] = String(v); },
  removeProperty: function (k) { delete this.props[k]; },
  getPropertyValue: function (k) { return this.props[k] || ''; }
};
function appTop() { return num(rootStyle.props['--app-top']); }
function appH() { return rootStyle.props['--app-h'] ? num(rootStyle.props['--app-h']) : 852; }
function barBottom() {
  var top = appTop(), h = appH();
  var content = h;
  if (GEO.brokenContent && h > GEO.brokenContent) content = GEO.brokenContent;  // flex 가 안 늘어나는 고장 모델
  return top + content;
}
var chatInput = {
  __kbWired: false, id: 'chatInput',
  addEventListener: function () {},
  focus: function () { document.activeElement = this; }
};
var hdr = { hidden: false, getBoundingClientRect: function () { return { top: appTop(), bottom: appTop() + GEO.hdrH }; } };
var bar = { getBoundingClientRect: function () { return { top: barBottom() - 53, bottom: barBottom() }; } };
var sheet = { classList: { contains: function () { return false; } }, contains: function () { return false; } };
function $(sel) {
  if (sel === '.chat-input') return bar;
  if (sel === '#hdr') return hdr;
  if (sel === '#spellChip') return chip.hidden ? null : chip;
  if (sel === '#sheet') return sheet;
  if (sel === '#chatInput') return chatInput;
  return null;
}
var bodyClasses = {};
var document = {
  documentElement: { style: rootStyle, scrollTop: 0 },
  body: { style: {}, classList: { toggle: function (c, on) { bodyClasses[c] = !!on; } }, scrollTop: 0 },
  activeElement: null,
  hidden: false,
  addEventListener: function () {}
};
var window = {
  innerHeight: 852,
  pageYOffset: 0, scrollY: 0,
  scrollTo: function () { LOG.push('scrollTo'); },
  addEventListener: function () {},
  visualViewport: null
};
var visualViewport = {
  height: 0, offsetTop: 0,
  addEventListener: function () {}
};
function setVv(h, top) { visualViewport.height = h; visualViewport.offsetTop = top; window.visualViewport = visualViewport; }
var S = { tab: 'chat' };
function sheetOpenNow() { return false; }
/* v57 — ✨ 맞춤법 칩: 앱 판의 맨 아래(=키보드 위)에 붙는 한 줄.
   칩이 떠 있으면 보정 기준은 입력줄이 아니라 칩의 아랫끝이다. */
var chip = {
  hidden: true,
  getBoundingClientRect: function () { return { top: barBottom() - 30, height: 30, bottom: barBottom() }; }
};
var scrollCount = 0;
function fitAppHeight() { rootStyle.removeProperty('--app-h'); rootStyle.removeProperty('--app-top'); LOG.push('fitAppHeight'); }
function scrollChatBottom() { scrollCount++; }
// setTimeout 은 즉시 실행 큐에 넣고 테스트에서 비운다
var TQ = [];
function setTimeout(fn) { TQ.push(fn); return TQ.length; }
function clearTimeout() {}
function flushTimers() { var q = TQ; TQ = []; for (var i = 0; i < q.length; i++) q[i](); }

// ── 테스트 대상 코드 ──────────────────────────────
BLOCK

// ── 시나리오 ──────────────────────────────────────
function reset() {
  if (typeof kbOpen !== 'undefined' && kbOpen) kbSetOpen(false);   // 페이지를 새로 연 것과 같은 상태로
  rootStyle.props = {}; bodyClasses = {}; GEO.brokenContent = 0;
  chatInput.__kbWired = false; document.activeElement = null;
  window.visualViewport = null; TQ = []; scrollCount = 0; LOG = [];
}
function state() {
  return {
    appTop: Math.round(appTop()), appH: Math.round(appH()),
    barBottom: Math.round(barBottom()),
    hdrTop: Math.round(hdr.getBoundingClientRect().top),
    chipBottom: chip.hidden ? null : Math.round(chip.getBoundingClientRect().bottom),
    kbOpen: kbOpen, bodyClass: !!bodyClasses['kb-open'],
    hasAppH: !!(rootStyle.props['--app-h']),
    hasAppTop: !!(rootStyle.props['--app-top'])
  };
}
var OUT = [];
function run(name, vvH, vvTop, prep, ticks) {
  reset();
  setVv(vvH, vvTop);
  if (prep) prep();
  document.activeElement = chatInput;      // 톡 입력창에 커서
  for (var i = 0; i < (ticks || 7); i++) { applyKeyboardLayout(); flushTimers(); }
  var st = state();
  st.kbTopEdge = vvH + vvTop;              // 레이아웃 좌표에서 본 키보드 위 끝
  st.flush = (st.barBottom === st.kbTopEdge);
  st.hdrOk = (st.hdrTop === vvTop);
  OUT.push([name, st]);
}
function openFresh() { /* 아무 값도 안 남은 상태 */ }

run('1 새로 열기 456/0', 456, 0, openFresh);
run('2 v35 처럼 굳은 값(높이419·top-50)', 456, 0, function () {
  rootStyle.setProperty('--app-h', '419px');
  rootStyle.setProperty('--app-top', '-50px');
});
run('3 문서가 54 밀린 채(offsetTop54)', 456, 54, openFresh);
run('4 중간 프레임 306 이 먼저 잡힘', 306, 0, function () {
  rootStyle.setProperty('--app-h', '306px');
});
// 5 애니메이션: 306 → 456 으로 자라는 동안 계속 맞춰도 최종값이 맞는가
reset(); setVv(306, 0); document.activeElement = chatInput;
applyKeyboardLayout();
setVv(380, 0); applyKeyboardLayout();
setVv(456, 0); applyKeyboardLayout(); applyKeyboardLayout();
OUT.push(['5 애니메이션 306→380→456', state()]);

// 6 키보드가 닫히면 원래대로
(function () {
  setVv(456, 0);
  document.activeElement = null;
  applyKeyboardLayout();
  var st = state();
  OUT.push(['6 닫기', st]);
})();

// 7 flex 가 안 늘어나는 고장 모델(내용 419 에서 멈춤) — 보정이 폭주하지 않는가
reset(); setVv(456, 0); GEO.brokenContent = 419; document.activeElement = chatInput;
for (var i = 0; i < 5; i++) applyKeyboardLayout();
OUT.push(['7 고장 모델(내용고정)', state()]);

// 8 v57 ✨ 칩이 떠 있을 때 — 칩 아랫끝이 키보드 위에 닿고 앱이 칩 높이만큼 길어지지 않는가
reset(); setVv(456, 0); chip.hidden = false; document.activeElement = chatInput;
for (var i = 0; i < 5; i++) applyKeyboardLayout();
OUT.push(['8 ✨ 칩이 떠 있을 때', state()]);
chip.hidden = true;

JSON.stringify(OUT);
"""

js = HARNESS.replace('BLOCK', block)
ctx = quickjs.Context()
out = ctx.eval(js)
if isinstance(out, bytes):
    out = out.decode()
rows = json.loads(out)
ok = True
for name, st in rows:
    print(name, '→', json.dumps(st, ensure_ascii=False))
    if name.startswith(('1', '2', '3', '4', '5')):
        want_top = 54 if name.startswith('3') else 0
        if not st.get('flush', True) or not st.get('hdrOk', True) or st['appTop'] != want_top or not st['kbOpen']:
            ok = False
    if name.startswith('8'):
        # 칩이 앱 맨 아래에 붙고(=456), 앱이 칩 높이만큼 길어지지 않아야 한다
        if st.get('chipBottom') != 456 or st['appH'] != 456:
            ok = False
print('RESULT:', 'PASS' if ok else 'FAIL')
