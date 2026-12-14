# -*- coding: utf-8 -*-
"""v39 로직 자체 점검 — DOM 없이 quickjs 로 게임·분석·운세 계산만 실행해 확인한다."""
import json
import os
import quickjs

HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, '..', 'app.js'), encoding='utf-8').read()
start = src.index('  /* ══════════════════════════════════════════════════════════════\n     v39 —')
end = src.index('  /* ══════════════ 시작 ══════════════ */')
block = src[start:end]

HARNESS = r"""
var __log = [];
function $(s) { return null; }
function el(tag, cls, text) { var n = { tag: tag, className: cls || '', textContent: text == null ? '' : text, children: [], style: {}, classList: { add: function(){}, remove: function(){}, toggle: function(){} }, appendChild: function(c){ this.children.push(c); return c; }, setAttribute: function(){} }; return n; }
function toast(m) { __log.push(m); }
function pad2(n) { return String(n).padStart(2, '0'); }
function parseYMD(s) { var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s || ''); return m ? new Date(+m[1], +m[2] - 1, +m[3]) : null; }
function todayStr() { return '2026-12-14'; }
function timeStr() { return ''; }
function emojiOf(s) { return s === 'a' ? '🐻' : '🐰'; }
function nameOf(s) { return s === 'a' ? '유진' : '은지'; }
function avatarUrl() { return ''; }
function document() {}
var S = { code: 'testroom', me: 'a', msgs: [], room: { score_a: 0, score_b: 0 } };
var sb = { from: function () { return { update: function () { return { eq: function () { return { then: function () {} }; } }; }, select: function(){ return {}; } }; } };
""" + block + r"""

/* ── 1) 보드 생성 ─────────────────────────── */
var bad = 0, i;
for (i = 0; i < 300; i++) {
  gNewGrid();
  if (gFindMatches().length) bad++;
  if (!gHasMove()) bad++;
  for (var k = 0; k < G.N; k++) if (G.grid[k] == null) bad++;
}
__log.push('board_gen_bad=' + bad);

/* ── 2) 무작위 플레이 500수 — 매 수마다 터뜨리고 정리 ── */
function pump() {
  var m = gFindMatches();
  var guard = 0;
  while (m.length && guard++ < 50) {
    m.forEach(function (x) { G.grid[x] = null; });
    gCollapse();
    for (var q = 0; q < G.N; q++) if (G.grid[q] == null) throw new Error('빈 칸');
    m = gFindMatches();
  }
  return guard;
}
var moves = 0, maxCascade = 0;
for (var step = 0; step < 500; step++) {
  if (!gHasMove()) { gNewGrid(); continue; }
  var done = false;
  for (var r = 0; r < G.R && !done; r++) {
    for (var c = 0; c < G.C && !done; c++) {
      var a = gIdx(r, c);
      var nb = [];
      if (c + 1 < G.C) nb.push(a + 1);
      if (r + 1 < G.R) nb.push(a + G.C);
      for (var q2 = 0; q2 < nb.length; q2++) {
        if (gSwapMakesMatch(a, nb[q2])) {
          var t = G.grid[a]; G.grid[a] = G.grid[nb[q2]]; G.grid[nb[q2]] = t;
          var casc = pump();
          if (casc > maxCascade) maxCascade = casc;
          moves++;
          done = true;
          break;
        }
      }
    }
  }
  if (!done) break;
}
__log.push('moves=' + moves + ' maxCascade=' + maxCascade);
var filled = 0;
for (i = 0; i < G.N; i++) if (G.grid[i] != null) filled++;
__log.push('filled=' + filled + ' matchesAtRest=' + gFindMatches().length + ' hasMove=' + gHasMove());

/* ── 3) AI 분석 ───────────────────────────── */
S.msgs = [];
var base = Date.UTC(2026, 11, 14, 13, 0, 0);
var script = [
  ['a', '자기야 보고싶어', 0], ['b', '나도 보고싶어 ㅋㅋ', 2], ['a', '사랑해 ❤️', 3],
  ['b', '히히 나도 사랑해', 4], ['a', '고마워 항상', 12], ['b', '서운했어 오늘 연락 없어서', 40],
  ['a', '미안미안', 41], ['b', '괜찮아 좋아', 42], ['a', '좋아 💕', 60], ['b', 'ㅋㅋㅋㅋ 또?', 61]
];
script.forEach(function (s, n) {
  S.msgs.push({ id: n + 1, sender: s[0], kind: 'text', text: s[1], created_at: new Date(base + s[2] * 60000).toISOString() });
});
S.msgs.push({ id: 99, sender: 'b', kind: 'photo', text: '', created_at: new Date(base + 70 * 60000).toISOString() });
var R = analyzeTalk();
__log.push('temp=' + R.temp + ' mood=' + R.mood.txt);
__log.push('cnt=' + R.cnt.a + '/' + R.cnt.b + ' affW=' + R.affW.a.toFixed(1) + '/' + R.affW.b.toFixed(1) + ' sweet=' + R.sweet);
__log.push('reply=' + fmtReply(R.avg.a) + '/' + fmtReply(R.avg.b) + ' fault=' + R.fault.a + '/' + R.fault.b);
__log.push('kw=' + R.topKw.map(function (x) { return x.k + x.n; }).join(','));
__log.push('sweetTxt=' + talkVerdictSweet(R));
__log.push('faultTxt=' + talkVerdictFault(R));
__log.push('cureTxt=' + talkPrescription(R));

/* 빈/짧은 대화에서도 터지지 않는지 */
S.msgs = [];
var R0 = analyzeTalk();
__log.push('empty temp=' + R0.temp + ' sweet=' + talkVerdictSweet(R0) + ' | ' + talkVerdictFault(R0));

/* ── 4) 운세 결정성 ───────────────────────── */
var f1 = dailyFortune(), f2 = dailyFortune();
__log.push('fortune_same=' + (JSON.stringify(f1) === JSON.stringify(f2)) + ' score=' + f1.score + ' color=' + f1.color.n + ' lineA=' + f1.lineA);
S.code = 'other';
var f3 = dailyFortune();
__log.push('fortune_otherRoomDiff=' + (f3.score !== f1.score || f3.lineA !== f1.lineA || f3.item !== f1.item));
"""

ctx = quickjs.Context()
ctx.eval(HARNESS)
print(ctx.get('__log'))
