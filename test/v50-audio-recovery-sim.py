#!/usr/bin/env python3
"""「토끼와 흑곰」 v50 자체 점검 — 복귀 시 소리 자동 복구.

실제 app.js 의 소리 모듈(SND 블록: sndCtx·sndUnlock·sndBeep·sfx*·bgm*·v50 복구 헬퍼)을
quickjs 로 그대로 돌리고, iOS 가 AudioContext 를 잠그는 상황을 가짜 AudioContext 로 흉내 낸다.

검사 항목
  1) 나갔다 오면(hidden → visible) resume 을 다시 부르고, 제스처(touchstart)에서 한 번 더 깨워
     BGM 루프가 다시 걸린다 — once(일회성) 잠금이 없다 (여러 번 깨워도 매번 resume)
  2) iOS 'interrupted' 상태에서도 복귀 → 제스처 → running → statechange 로 BGM 재시작
  3) running 으로 돌아올 때 BGM 루프는 항상 하나 (중복 재생 없음) · step/nextAt 초기화
  4) 사용자가 🔇 로 직접 끈 상태(bgmOn=false)면 나갔다 와도 켜지지 않는다 (prefs 유지)
  5) 효과음도 잠긴 상태에서 첫 탭에 살아난다 (재생 직전 resume)
  6) pageshow·focus 복귀, pagehide 정리
  7) 이벤트 바인딩 — pointerdown·touchstart·keydown·visibilitychange·pagehide·pageshow·focus
  8) AudioContext.onstatechange 연결

실행: python3 test/v50-audio-recovery-sim.py
"""
import json

import quickjs

SRC = open('app.js', encoding='utf-8').read()

fails = []
checks = 0


def ok(cond, label, extra=''):
    global checks
    checks += 1
    if not cond:
        fails.append(label + ((' — ' + str(extra)) if extra else ''))


def slice_between(start_marker, end_marker):
    i = SRC.index(start_marker)
    j = SRC.index(end_marker, i)
    return SRC[i:j]


# ── 실제 코드 조각 ──
SND_SRC = slice_between('  var SND = {', '  /* ══════════════ 🎮 미니게임')

STUBS = r"""
/* ── 타이머 ── */
var __timerSeq = 1, __intervals = {};
function setInterval(fn, ms) { var id = __timerSeq++; __intervals[id] = { fn: fn, ms: ms }; return id; }
function clearInterval(id) { delete __intervals[id]; }
function setTimeout(fn, ms) { return 0; }
function clearTimeout(id) {}
function __activeIntervals() { var n = 0; for (var k in __intervals) n++; return n; }
function __tick() { for (var k in __intervals) __intervals[k].fn(); }

/* ── 가짜 Web Audio ── */
var __AC = { resumeCalls: 0, allowResume: true, oscillators: 0, buffers: 0, stateChanges: 0 };
function FP() { this.value = 1; }
FP.prototype.setValueAtTime = function () { return this; };
FP.prototype.exponentialRampToValueAtTime = function () { return this; };
FP.prototype.linearRampToValueAtTime = function () { return this; };
FP.prototype.cancelScheduledValues = function () { return this; };
function FN(ctx) { this.ctx = ctx; this.gain = new FP(); this.frequency = new FP(); this.Q = new FP(); this.type = 'sine'; this.length = 1; }
FN.prototype.connect = function () { return this; };
FN.prototype.disconnect = function () {};
FN.prototype.start = function () { this.started = true; };
FN.prototype.stop = function () {};
FN.prototype.getChannelData = function () { var a = [], n = this.length || 1; for (var i = 0; i < n; i++) a.push(0); return a; };
FN.prototype.setValueAtTime = function () {};
function FakeCtx() {
  this.state = 'suspended';
  this.currentTime = 1;
  this.sampleRate = 44100;
  this.destination = new FN(this);
  this.onstatechange = null;
}
FakeCtx.prototype.__set = function (s) {
  var old = this.state;
  this.state = s;
  if (old !== s) { __AC.stateChanges++; if (this.onstatechange) this.onstatechange(); }
};
FakeCtx.prototype.createGain = function () { return new FN(this); };
FakeCtx.prototype.createOscillator = function () { __AC.oscillators++; return new FN(this); };
FakeCtx.prototype.createBufferSource = function () { return new FN(this); };
FakeCtx.prototype.createBiquadFilter = function () { return new FN(this); };
FakeCtx.prototype.createBuffer = function (ch, len, rate) { __AC.buffers++; var b = new FN(this); b.length = len; return b; };
FakeCtx.prototype.resume = function () {
  var self = this;
  __AC.resumeCalls++;
  if (!__AC.allowResume) return Promise.reject(new Error('gesture required'));
  return new Promise(function (res) { self.__set('running'); res(); });
};
FakeCtx.prototype.suspend = function () { var self = this; return new Promise(function (res) { self.__set('suspended'); res(); }); };
FakeCtx.prototype.lock = function (s) { this.__set(s || 'interrupted'); };

/* ── 화면·저장소 ── */
var __docH = {}, __winH = {};
var document = {
  hidden: false,
  addEventListener: function (ev, fn) { (__docH[ev] = __docH[ev] || []).push(fn); },
  querySelector: function () { return null; }
};
function __fireDoc(ev) { var l = __docH[ev] || []; for (var i = 0; i < l.length; i++) l[i]({ type: ev }); }
function __fireDocTarget(ev, target) { var l = __docH[ev] || []; for (var i = 0; i < l.length; i++) l[i]({ type: ev, target: target }); }
function __fakeBtn() { return { closest: function (sel) { return sel.indexOf('#sndBgm') >= 0 ? this : null; } }; }
function __setHidden(h) { document.hidden = h; __fireDoc('visibilitychange'); }
var window = {
  AudioContext: FakeCtx,
  addEventListener: function (ev, fn) { (__winH[ev] = __winH[ev] || []).push(fn); }
};
function __fireWin(ev) { var l = __winH[ev] || []; for (var i = 0; i < l.length; i++) l[i]({ type: ev }); }
var __LS = {};
var localStorage = {
  getItem: function (k) { return (k in __LS) ? __LS[k] : null; },
  setItem: function (k, v) { __LS[k] = String(v); },
  removeItem: function (k) { delete __LS[k]; }
};
var audioCtx = null;
function $(sel) { return null; }
var G = { on: false, started: false };
function __game(on, started) { G.on = !!on; G.started = !!started; }
"""

HARNESS = r"""
function __drain() { return true; }
"""


def fresh(pref=None):
    """새 quickjs 컨텍스트에 스텁 + 실제 소리 모듈을 올린다. pref 는 cd_snd_v42 JSON."""
    c = quickjs.Context()
    c.eval(STUBS)
    if pref is not None:
        c.eval("__LS['cd_snd_v42'] = %s;" % json.dumps(json.dumps(pref)))
    c.eval(SND_SRC)
    return c


def drain(c, limit=2000):
    for _ in range(limit):
        if not c.execute_pending_job():
            return
    raise SystemExit('대기 중인 작업이 끝나지 않았어요')


# ══════════ 1. 나갔다 복귀 — suspended → visible → touchstart ══════════
c = fresh()
c.eval("__AC.allowResume = false; __game(true, true); sndUnlock();")
drain(c)
ok(c.eval("SND.ctx && SND.ctx.state") == 'suspended', '1) 첫 생성은 iOS 처럼 suspended 로 시작')
ok(c.eval("SND.ctx.onstatechange") is not None, '8) ctx.onstatechange 가 연결돼 있다')
resume0 = c.eval("__AC.resumeCalls")
ok(resume0 >= 1, '1) 잠금 상태에서 sndUnlock 이 resume 을 부른다', resume0)

c.eval("bgmStart();")
ok(c.eval("SND.playing") is True, '1) 게임 시작 시 BGM 루프가 걸린다')
ok(c.eval("__activeIntervals()") == 1, '1) BGM 타이머는 하나')

c.eval("__setHidden(true);")
ok(c.eval("SND.playing") is False, '1) 나갈 때(hidden) BGM 이 멈춘다')
ok(c.eval("SND.kickPending") is True, '1) 나간 뒤에는 복귀 후 첫 제스처를 기다린다')
ok(c.eval("__activeIntervals()") == 0, '1) 나갈 때 타이머도 정리된다')
ok(c.eval("SND.bgmOn") is True, '1) 나가도 사용자가 켜 둔 BGM 설정은 그대로')

r1 = c.eval("__AC.resumeCalls")
c.eval("__setHidden(false);")
drain(c)
r2 = c.eval("__AC.resumeCalls")
ok(r2 > r1, '1) 돌아올 때(visible) resume 을 다시 시도한다', (r1, r2))
ok(c.eval("SND.playing") is False, '1) 아직 제스처 전이라 iOS 가 막으면 무음으로 기다린다')
ok(c.eval("SND.ctx.state") == 'suspended', '1) 이때 상태는 여전히 suspended')

c.eval("__AC.allowResume = true; __fireDoc('touchstart');")
drain(c)
ok(c.eval("SND.ctx.state") == 'running', '1) 첫 제스처에서 resume 이 실제로 풀린다')
ok(c.eval("SND.playing") is True, '1) statechange 로 BGM 이 자동 재시작된다')
ok(c.eval("__activeIntervals()") == 1, '1) 복귀 후에도 BGM 타이머는 하나 (중복 없음)')
ok(c.eval("SND.step") <= 3, '1) 끊긴 예약 시각이 쌓이지 않게 step 을 새로 잡는다', c.eval("SND.step"))

# once 잠금이 없다 — 다시 잠길 때마다 제스처에서 또 resume
rA = c.eval("__AC.resumeCalls")
lock_cycles = 0
for i in range(3):
    c.eval("__AC.allowResume = false; SND.ctx.lock('suspended');")
    c.eval("__AC.allowResume = true; __fireDoc('touchstart');")
    drain(c)
    if c.eval("SND.ctx.state") == 'running':
        lock_cycles += 1
rB = c.eval("__AC.resumeCalls")
ok(lock_cycles == 3, '1) 세 번 다시 잠겨도 세 번 모두 제스처로 풀린다 (once 잠금 없음)', lock_cycles)
ok(rB - rA >= 3, '1) 잠길 때마다 제스처에서 매번 resume 을 부른다', (rA, rB))
ok(c.eval("SND.ctx.state") == 'running', '1) 반복 제스처 뒤 running')
ok(c.eval("__activeIntervals()") == 1, '1) 여러 번 깨워도 BGM 타이머는 하나')

# running 인 동안에는 같은 제스처가 resume 을 더 부르지 않는다
rC = c.eval("__AC.resumeCalls")
c.eval("__fireDoc('pointerdown'); __fireDoc('keydown');")
drain(c)
ok(c.eval("__AC.resumeCalls") == rC, '1) running 이면 제스처가 resume 을 남발하지 않는다')
ok(c.eval("__activeIntervals()") == 1, '1) running 에서 제스처를 여러 번 줘도 BGM 하나')


# ══════════ 2. iOS 'interrupted' → 복귀 ══════════
c = fresh()
c.eval("__AC.allowResume = true; __game(true, true); sndUnlock();")
drain(c)
c.eval("bgmStart();")
ok(c.eval("SND.ctx.state") == 'running', '2) 사전 조건: running + BGM 재생 중')
c.eval("SND.ctx.lock('interrupted');")
ok(c.eval("SND.playing") is True, '2) interrupted 로 잠겨도 사용자 설정은 유지')
ok(c.eval("__activeIntervals()") == 0, '2) 잠긴 동안에는 예약 타이머를 멈춘다')
c.eval("__tick();")
ok(c.eval("SND.playing") is True, '2) 잠긴 동안 pump 가 예약을 밀어 넣지 않는다')

c.eval("__AC.allowResume = false; __setHidden(true); __setHidden(false);")
drain(c)
ok(c.eval("SND.ctx.state") == 'interrupted', '2) 제스처 없이는 interrupted 가 풀리지 않는다(가짜 iOS)')
ok(c.eval("SND.playing") is False, '2) 나갔다 온 뒤 BGM 은 멈춘 채')

c.eval("__AC.allowResume = true; __fireDoc('pointerdown');")
drain(c)
ok(c.eval("SND.ctx.state") == 'running', '2) interrupted → 제스처 → running')
ok(c.eval("SND.playing") is True, '2) onstatechange 가 BGM 을 다시 건다')

# statechange 단독 경로: 루프가 꺼진 채 running 이 되어도 되살아난다
c.eval("SND.playing = false; if (SND.timer) { clearInterval(SND.timer); SND.timer = null; } SND.ctx.lock('interrupted'); SND.ctx.lock('running');")
ok(c.eval("SND.playing") is True, '2) running 으로 돌아오는 순간 BGM 루프가 꺼져 있으면 즉시 재시작')
ok(c.eval("__activeIntervals()") == 1, '2) 재시작해도 타이머는 하나')


# ══════════ 3. 사용자가 🔇 로 끈 경우 — 복귀해도 켜지지 않는다 ══════════
c = fresh(pref={'bgm': False, 'sfx': False})
c.eval("__AC.allowResume = true; __game(true, true); sndUnlock();")
drain(c)
ok(c.eval("SND.bgmOn") is False and c.eval("SND.sfxOn") is False, '3) 저장된 음소거 설정을 읽는다')
c.eval("bgmStart();")
ok(c.eval("SND.playing") is False, '3) BGM 을 끈 상태에서는 루프를 걸지 않는다')
c.eval("__setHidden(true); __setHidden(false);")
drain(c)
ok(c.eval("SND.playing") is False, '3) 껐다가 돌아와도 BGM 이 켜지지 않는다')
c.eval("__fireDoc('touchstart'); __fireDoc('pointerdown'); __fireWin('focus'); __fireWin('pageshow');")
drain(c)
ok(c.eval("SND.playing") is False, '3) 제스처·복귀 이벤트에도 BGM 은 꺼진 채')
ok(c.eval("__activeIntervals()") == 0, '3) BGM 타이머도 생기지 않는다')
ok(c.eval("SND.ctx.state") == 'running', '3) 그래도 AudioContext 는 깨어나 있다(효과음은 따로)')
osc0 = c.eval("__AC.oscillators")
c.eval("sfxMatch(2); sfxSwap(); sfxFanfare(true);")
ok(c.eval("__AC.oscillators") == osc0, '3) 효과음을 끈 상태면 SFX 도 울리지 않는다')
c.eval("SND.ctx.lock('running');")
ok(c.eval("SND.playing") is False, '3) statechange 로 running 이 돼도 켜지지 않는다')
ok(c.eval("SND.bgmOn") is False, '3) 음소거 설정은 그대로 유지')


# ══════════ 4. 효과음 — 잠긴 상태에서 첫 탭에 살아난다 ══════════
c = fresh()
c.eval("__AC.allowResume = false; __game(false, false); sndUnlock();")
drain(c)
c.eval("SND.ctx.lock('interrupted');")
c.eval("__AC.allowResume = true; sfxMatch(1);")
drain(c)
ok(c.eval("SND.ctx.state") == 'running', '4) SFX 재생 직전에 잠금을 확인해 resume 한다')
ok(c.eval("__AC.oscillators") > 0, '4) 첫 탭부터 효과음이 만들어진다')

# interrupted 상태에서 바로 SFX 를 부르는 경우도 resume 시도
c.eval("SND.ctx.lock('interrupted'); __AC.allowResume = false;")
r0 = c.eval("__AC.resumeCalls")
c.eval("sfxBounce();")
drain(c)
ok(c.eval("__AC.resumeCalls") > r0, '4) SFX 직전에도 상태가 running 이 아니면 resume 을 부른다')


# ══════════ 5. pageshow · focus · pagehide ══════════
c = fresh()
c.eval("__AC.allowResume = true; __game(true, true); sndUnlock();")
drain(c)
c.eval("bgmStart();")
ok(c.eval("SND.playing") is True, '5) 사전 조건: BGM 재생 중')
c.eval("__fireWin('pagehide');")
ok(c.eval("SND.playing") is False, '5) pagehide 에서도 BGM 을 정리한다')
ok(c.eval("__activeIntervals()") == 0, '5) pagehide 뒤 타이머 0')
c.eval("SND.ctx.lock('interrupted'); __fireWin('pageshow');")
drain(c)
ok(c.eval("SND.ctx.state") == 'running', '5) pageshow 로 복귀하면 resume')
ok(c.eval("SND.playing") is True, '5) pageshow 복귀 시 BGM 재시작')

c.eval("__setHidden(true);")
ok(c.eval("SND.playing") is False, '5) 다시 나가면 정지')
c.eval("SND.ctx.lock('interrupted'); __fireWin('focus');")
drain(c)
ok(c.eval("SND.ctx.state") == 'running', '5) focus 복귀도 resume')
ok(c.eval("SND.playing") is True, '5) focus 복귀 시 BGM 재시작')
ok(c.eval("__activeIntervals()") == 1, '5) 여러 복귀 이벤트가 겹쳐도 BGM 타이머는 하나')


# ══════════ 6. 처음 열었을 때는 첫 제스처 대기를 걸지 않는다 ══════════
c = fresh()
c.eval("__AC.allowResume = true; __game(true, true); sndUnlock();")
drain(c)
c.eval("__fireWin('pageshow'); __fireWin('focus');")
drain(c)
ok(c.eval("SND.kickPending") is False, '6) 처음 열었을 때(pageshow·focus)는 첫 제스처 대기를 걸지 않는다')
c.eval("__setHidden(true);")
ok(c.eval("SND.kickPending") is True, '6) 실제로 나갔다 왔을 때만 첫 제스처 대기를 건다')


# ══════════ 7. 상태는 running 인데 소리만 죽은 경우(iOS) — 복귀 후 첫 제스처 ══════════
c = fresh()
c.eval("__AC.allowResume = true; __game(true, true); sndUnlock();")
drain(c)
c.eval("bgmStart();")
c.eval("__setHidden(true); __setHidden(false);")
drain(c)
ok(c.eval("SND.ctx.state") == 'running', '7) 사전 조건: 상태는 running')
ok(c.eval("SND.playing") is True, '7) 복귀 즉시 BGM 은 다시 걸린다')
ok(c.eval("SND.kickPending") is True, '7) 복귀 뒤 첫 제스처를 기다린다')
r0 = c.eval("__AC.resumeCalls")
c.eval("__fireDoc('touchstart');")
drain(c)
ok(c.eval("__AC.resumeCalls") > r0, '7) 상태가 running 이어도 복귀 후 첫 제스처에서 한 번 더 깨운다')
ok(c.eval("SND.kickPending") is False, '7) 그 제스처 뒤에는 기다림을 끝낸다')
ok(c.eval("SND.playing") is True and c.eval("__activeIntervals()") == 1, '7) 깨우는 동안 BGM 은 끊기지 않고 하나')


# ══════════ 8. 🔇 버튼을 누른 제스처는 BGM 을 먼저 켜지 않는다 ══════════
c = fresh()
c.eval("__AC.allowResume = true; __game(true, true); sndUnlock();")
drain(c)
c.eval("SND.playing = false; if (SND.timer) { clearInterval(SND.timer); SND.timer = null; }")
c.eval("__fireDocTarget('pointerdown', __fakeBtn());")
drain(c)
ok(c.eval("SND.playing") is False, '8) 🔇 버튼 제스처에서는 BGM 을 먼저 켜지 않는다')
c.eval("__fireDoc('pointerdown');")
drain(c)
ok(c.eval("SND.playing") is True, '8) 일반 터치에서는 BGM 이 되살아난다')


# ══════════ 9. 이벤트 바인딩 확인 ══════════
c = fresh()
for ev in ('pointerdown', 'touchstart', 'keydown', 'visibilitychange'):
    ok(c.eval("(__docH[%s] || []).length" % json.dumps(ev)) >= 1, '9) document 에 %s 리스너' % ev)
for ev in ('pagehide', 'pageshow', 'focus'):
    ok(c.eval("(__winH[%s] || []).length" % json.dumps(ev)) >= 1, '9) window 에 %s 리스너' % ev)


# ══════════ 결과 ══════════
print('v50 소리 복구 점검: %d개 검사' % checks)
if fails:
    print('실패 %d개' % len(fails))
    for f in fails:
        print('  ✗', f)
    raise SystemExit(1)
print('모두 통과 ✅')
