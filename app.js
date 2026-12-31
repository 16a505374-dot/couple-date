/* ══════════════════════════════════════════════════════════════
   우리 둘이 데이트 — app.js
   Supabase(무료) + GitHub Pages. 모든 사용자 입력은 textContent 로만
   렌더링하고, 이모티콘 SVG 는 코드에 박힌 신뢰 상수만 innerHTML 로 넣는다.
   ══════════════════════════════════════════════════════════════ */
(function () {
  'use strict';

  /* ── Supabase 프로젝트 (공개 publishable/anon 키) ── */
  var SB_URL = 'https://njydvqnzdfuecffandoj.supabase.co';
  var SB_KEY = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Im5qeWR2cW56ZGZ1ZWNmZmFuZG9qIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTcyMjU5MzksImV4cCI6MjExMjgwMTkzOX0.FPFg3Aa5L7PxBHAjquo_qsVbaenABv91PKgBZBHADwE';
  var BUCKET = 'couple-photos';
  /* v60 — 톡 목록을 한 번에 받는 개수 (최신 것부터). 500개를 넘겨도 새 톡이 밀리지 않는다. */
  var MSG_FETCH = 500;
  var NS = 'http://www.w3.org/2000/svg';
  /* 톡에 남길 수 있는 공감 이모지 (말풍선을 톡 치면 이 바가 뜬다) */
  var REACTIONS = ['❤️', '🥰', '👍', '😂', '😮', '🥺'];

  function safeRoomKey(code) {
    var s = String(code || 'room');
    var h = 0;
    for (var i = 0; i < s.length; i++) {
      h = ((h << 5) - h) + s.charCodeAt(i);
      h |= 0;
    }
    var hex = Math.abs(h).toString(16);
    while (hex.length < 8) hex = '0' + hex;
    return 'r_' + hex;
  }
  /* 웹 푸시(VAPID) 공개키 — 잠금화면 알림용. 짝이 되는 비공개키는 Supabase Edge Function Secrets 에만 있다. */
  var VAPID_PUBLIC_KEY = 'BOH7Jg_4ZkzoRPuue1Zp9998f7x_US0FMAM2WRmB7BaWCm18HGmPG844PIjRhcWxAN5xYWs-rCTAlx3WkJWa2qg';

  var sb = (window.supabase && window.supabase.createClient) /* CDN 로드 후 재시도함 */
    ? window.supabase.createClient(SB_URL, SB_KEY, { auth: { persistSession: false, autoRefreshToken: false } })
    : null;

  /* ── 상태 ── */
  var S = {
    room: null, code: '', pin: '', me: 'a', tab: 'home',
    msgs: [], feed: [], comments: [], bucket: [], mapRows: [], diaries: [], plans: [],
    msgsLoaded: false,   /* v60 — 톡 목록을 한 번이라도 온전히 불러왔는지 (불러오기 전에는 절대 알림하지 않는다) */
    feedFilter: 'all', feedMode: 'photo', calY: 0, calM: 0, chan: null, booted: false, stickerOpen: false,
    dyY: 0, dyM: -1, dyDate: '', replyTo: null, spell: null
  };

  /* ── 작은 도우미 ── */
  function $(s) { return document.querySelector(s); }
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }
  function pad2(n) { return String(n).padStart(2, '0'); }
  function todayStr() { var d = new Date(); return d.getFullYear() + '-' + pad2(d.getMonth() + 1) + '-' + pad2(d.getDate()); }
  function parseYMD(s) {
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s || '');
    if (!m) return null;
    return new Date(+m[1], +m[2] - 1, +m[3]);
  }
  function ymd(d) { return d.getFullYear() + '-' + pad2(d.getMonth() + 1) + '-' + pad2(d.getDate()); }
  function addDays(s, n) { var d = parseYMD(s); if (!d) return ''; d.setDate(d.getDate() + n); return ymd(d); }
  function dayDiff(a, b) {
    var A = parseYMD(a), B = parseYMD(b);
    if (!A || !B) return null;
    return Math.round((B - A) / 86400000);
  }
  function timeStr(iso) {
    var d = new Date(iso);
    if (isNaN(d)) return '';
    var h = d.getHours(), m = d.getMinutes();
    var ap = h < 12 ? '오전' : '오후';
    var hh = h % 12; if (hh === 0) hh = 12;
    return ap + ' ' + hh + ':' + pad2(m);
  }
  function dayKey(iso) { var d = new Date(iso); return ymd(d); }
  function dayLabel(iso) {
    var d = new Date(iso);
    var t = todayStr(), k = ymd(d);
    if (k === t) return '오늘';
    var y = parseYMD(t); y.setDate(y.getDate() - 1);
    if (k === ymd(y)) return '어제';
    var dow = ['일', '월', '화', '수', '목', '금', '토'][d.getDay()];
    return d.getFullYear() + '년 ' + (d.getMonth() + 1) + '월 ' + d.getDate() + '일 ' + dow + '요일';
  }
  var toastTimer = null;
  function toast(msg) {
    var t = $('#toast');
    t.textContent = msg;
    t.classList.add('on');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { t.classList.remove('on'); }, 2400);
  }

  /* ── 저장/세션 ──
     localStorage · sessionStorage · 1년 쿠키 세 곳에 같이 적고,
     읽을 때는 localStorage → 쿠키 → sessionStorage 순으로 되살린다.
     아이폰·아이패드에서는 홈 화면에 추가한 앱과 사파리가 저장 공간을 따로 쓰는
     경우가 있어 한 곳만 믿으면 자동 로그인이 풀린다(은지님 아이패드 증상). */
  var SESS_MAX_AGE = 31536000; /* 1년 */
  function cookieGet(name) {
    try {
      var m = document.cookie.match(new RegExp('(?:^|;\\s*)' + name + '=([^;]*)'));
      return m ? m[1] : '';
    } catch (e) { return ''; }
  }
  function cookieSet(name, val, maxAge) {
    try {
      var s = name + '=' + val + '; path=/; max-age=' + (maxAge == null ? SESS_MAX_AGE : maxAge) + '; SameSite=Lax';
      if (location.protocol === 'https:') s += '; Secure';
      document.cookie = s;
    } catch (e) {}
  }
  function safeDecode(s) {
    var v = String(s == null ? '' : s);
    for (var i = 0; i < 2; i++) {          /* 한 번 더 감싸 인코딩된 경우까지 */
      if (v.indexOf('%') < 0) break;
      try { var d = decodeURIComponent(v); if (d === v) break; v = d; } catch (e) { break; }
    }
    return v.trim();
  }
  function parseQueryLoose(str) {
    var out = {};
    String(str || '').replace(/^[?#]+/, '').split('&').forEach(function (kv) {
      if (!kv) return;
      var i = kv.indexOf('=');
      var k = safeDecode(i < 0 ? kv : kv.slice(0, i)).toLowerCase();
      var v = safeDecode(i < 0 ? '' : kv.slice(i + 1).replace(/\+/g, ' '));
      if (k && !Object.prototype.hasOwnProperty.call(out, k)) out[k] = v;
    });
    return out;
  }
  /* 링크에 실린 방 코드·PIN — %ED%86%A0… 처럼 인코딩된 형태와 원본 한글 모두 받는다 */
  function sessionFromUrl() {
    var q = {};
    try {
      var a = parseQueryLoose(location.search);
      var b = parseQueryLoose(location.hash);
      Object.keys(b).forEach(function (k) { if (!Object.prototype.hasOwnProperty.call(a, k)) a[k] = b[k]; });
      try {
        new URLSearchParams(location.search).forEach(function (v, k) {
          var kk = String(k || '').toLowerCase();
          if (!Object.prototype.hasOwnProperty.call(a, kk) && v) a[kk] = String(v).trim();
        });
      } catch (e2) {}
      q = a;
    } catch (e) {}
    var me = String(q.me || '').toLowerCase();
    return {
      code: String(q.room || q.code || '').trim(),
      pin: String(q.pin || '').trim(),
      me: (me === 'a' || me === 'b') ? me : ''
    };
  }
  /* 주소창에 방 코드·PIN 을 남긴다 — 이 상태로 홈 화면에 추가하면
     아이콘 자체가 로그인 링크가 되고, 즐겨찾기·새 탭에서도 자동 로그인된다. */
  function syncSessionToUrl(d) {
    try {
      if (!d || !d.code || !d.pin) return;
      if (!/^https?:$/.test(location.protocol)) return;
      var p = new URLSearchParams(location.search || '');
      if (p.get('room') === d.code && p.get('pin') === d.pin && p.get('me') === d.me) return;
      p.set('room', d.code);
      p.set('pin', d.pin);
      p.set('me', d.me);
      history.replaceState(null, '', location.pathname + '?' + p.toString() + (location.hash || ''));
    } catch (e) {}
  }
  function persistSession(code, pin, me, opts) {
    var d = { code: String(code || '').trim(), pin: String(pin || '').trim(), me: (me === 'b' ? 'b' : 'a') };
    if (!d.code || !d.pin) return;
    try {
      localStorage.setItem('cd_room', d.code);
      localStorage.setItem('cd_pin', d.pin);
      localStorage.setItem('cd_me', d.me);
    } catch (e) { /* private mode */ }
    try {
      sessionStorage.setItem('cd_sess', JSON.stringify(d));
      sessionStorage.setItem('cd_room', d.code);
      sessionStorage.setItem('cd_pin', d.pin);
      sessionStorage.setItem('cd_me', d.me);
    } catch (e) {}
    try {
      cookieSet('cd_sess', encodeURIComponent(JSON.stringify(d)));
      cookieSet('cd_r', encodeURIComponent(d.code));
      cookieSet('cd_p', encodeURIComponent(d.pin));
      cookieSet('cd_m', encodeURIComponent(d.me));
    } catch (e) {}
    if (!(opts && opts.noUrl)) syncSessionToUrl(d);
  }
  function saveSession(keep) {
    if (keep === false) { clearSession(); return; }
    persistSession(S.code, S.pin, S.me);
  }
  function loadSession() {
    var r = { code: '', pin: '', me: 'a' }, got = false;
    try {
      r.code = (localStorage.getItem('cd_room') || '').trim();
      r.pin = (localStorage.getItem('cd_pin') || '').trim();
      r.me = (localStorage.getItem('cd_me') || 'a').trim();
      got = !!(r.code && r.pin);
    } catch (e) {}
    if (!got) {                                     /* 2순위: 쿠키(JSON) */
      try {
        var raw = cookieGet('cd_sess');
        if (raw) {
          var p = JSON.parse(safeDecode(raw));
          if (p && p.code && p.pin) {
            r.code = String(p.code).trim();
            r.pin = String(p.pin).trim();
            r.me = (p.me === 'b' ? 'b' : 'a');
            got = true;
          }
        }
      } catch (e) {}
    }
    if (!got) {                                     /* 3순위: 쿠키(낱개) */
      var cc = safeDecode(cookieGet('cd_r')), cp = safeDecode(cookieGet('cd_p'));
      if (cc && cp) {
        r.code = cc; r.pin = cp;
        r.me = safeDecode(cookieGet('cd_m')) === 'b' ? 'b' : 'a';
        got = true;
      }
    }
    if (!got) {                                     /* 4순위: sessionStorage */
      try {
        var sj = sessionStorage.getItem('cd_sess');
        if (sj) {
          var q = JSON.parse(sj);
          if (q && q.code && q.pin) {
            r.code = String(q.code).trim();
            r.pin = String(q.pin).trim();
            r.me = (q.me === 'b' ? 'b' : 'a');
            got = true;
          }
        }
      } catch (e) {}
    }
    if (r.me !== 'b') r.me = 'a';
    return r;
  }
  function clearSession() {
    try { localStorage.removeItem('cd_room'); localStorage.removeItem('cd_pin'); localStorage.removeItem('cd_me'); } catch (e) {}
    try {
      sessionStorage.removeItem('cd_sess'); sessionStorage.removeItem('cd_room');
      sessionStorage.removeItem('cd_pin'); sessionStorage.removeItem('cd_me');
    } catch (e) {}
    try { cookieSet('cd_sess', '', 0); cookieSet('cd_r', '', 0); cookieSet('cd_p', '', 0); cookieSet('cd_m', '', 0); } catch (e) {}
    /* 주소창에 남은 값도 지운다 (다음에 열 때 자동 로그인되지 않게) */
    try {
      if (/^https?:$/.test(location.protocol)) {
        var p = new URLSearchParams(location.search || '');
        ['room', 'pin', 'me'].forEach(function (k) { p.delete(k); });
        var qs = p.toString();
        history.replaceState(null, '', location.pathname + (qs ? '?' + qs : '') + (location.hash || ''));
      }
    } catch (e) {}
  }
  function nickOf(side) {
    if (!S.room) return side === 'a' ? '나' : '자기';
    return (side === 'a' ? (S.room.nick_a || '나') : (S.room.nick_b || '자기'));
  }
  /* ── 이름 + 동물 이모지 ──
     저장은 지금처럼 nick_a / nick_b 문자열 그대로 쓴다 (DB 컬럼 추가 없이
     상대의 옛 앱에서도 이름이 그대로 보이게). 이름 끝에 이모지가 붙어 있으면
     ('은지 🐰') 그 이모지를 같이 쓰고, 없으면 기본 이모지(🐰/🐻)를 붙인다. */
  var ANIMAL_PRESETS = ['🐰', '🐻', '🦊', '🐶', '🐱', '🐣', '🐨', '🦁', '🐷', '🐹', '🐯', '🐼'];
  function defaultEmoji(side) { return side === 'a' ? '🐰' : '🐻'; }
  function splitNick(raw) {
    var s = String(raw == null ? '' : raw).trim();
    var emoji = '';
    /* 끝에 붙은 이모지(서게이트 쌍·기호·ZWJ 결합)를 떼어 낸다 */
    var m = s.match(/\s*((?:[\uD800-\uDBFF][\uDC00-\uDFFF]|[\u2600-\u27BF\u2B00-\u2BFF]|\uFE0F|\u200D)+)$/);
    if (m) {
      emoji = m[1].replace(/[\uFE0F\u200D]/g, '').trim();
      s = s.slice(0, s.length - m[0].length).trim();
    }
    return { name: s, emoji: emoji };
  }
  function nameOf(side) {
    var p = splitNick(nickOf(side));
    if (p.name) return p.name;
    return side === 'a' ? '나' : '자기';
  }
  function emojiOf(side) {
    var p = splitNick(nickOf(side));
    return p.emoji || defaultEmoji(side);
  }
  function nickLine(side) { return emojiOf(side) + ' ' + nameOf(side); }
  function partnerSide() { return S.me === 'a' ? 'b' : 'a'; }

  /* ── 프로필 사진(아바타) ──
     couple_rooms.avatar_a / avatar_b 에 사진 URL 을 저장한다. 비어 있으면
     기본 일러스트(유진=흑곰, 은지=토끼)를 쓴다. 값이 없던 v33 이전 화면도
     그대로 이름·동물 이모지로 동작한다. */
  var DEFAULT_AVATAR = { a: './assets/avatar-bear.png', b: './assets/avatar-rabbit.png' };
  function sideKey(side) { return side === 'b' ? 'b' : 'a'; }
  function avatarUrl(side) {
    var k = sideKey(side);
    var v = S.room ? String(S.room['avatar_' + k] || '').trim() : '';
    return v || DEFAULT_AVATAR[k];
  }
  /* 톡 말풍선 옆 프로필 원 — 사진이 안 뜨면 그 사람의 동물 이모지로 되돌아간다.
     v37 — 이 원을 톡 치면 그 사람의 '프로필 사진' 시트가 열린다(카톡에서 프사를
     누르면 프로필이 열리는 것과 같은 동작). 이어지는 톡의 .who 는 CSS 로
     visibility:hidden 이라 눌리지 않으므로, 묶음의 첫 말풍선에서만 열린다. */
  function avatarNode(side) {
    var box = el('div', 'who');
    box.setAttribute('aria-label', nickLine(side) + ' 프로필 사진 열기');
    box.setAttribute('role', 'button');
    box.setAttribute('tabindex', '0');
    box.title = nickLine(side) + ' 프로필 사진';
    box.addEventListener('click', function (e) {
      e.stopPropagation();
      openAvatarSheet(side);
    });
    box.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' || e.key === ' ' || e.key === 'Spacebar') {
        e.preventDefault();
        openAvatarSheet(side);
      }
    });
    var im = el('img');
    im.alt = '';
    im.loading = 'lazy';
    im.decoding = 'async';
    im.addEventListener('error', function () {
      if (im.__fellBack) return;
      im.__fellBack = true;
      box.textContent = emojiOf(side);
    });
    im.src = avatarUrl(side);
    box.appendChild(im);
    return box;
  }

  /* ══════════════ 입장 (v63 — 새 방 만들기 · 기존 방은 두 사람 이름 불러오기) ══════════════
     · 처음 켠 사용자: 「새 커플 방 만들기」에서 내 이름·상대 이름·방 코드·PIN·처음 만난 날을
       직접 적어 couple_rooms 에 방을 만들고 바로 들어간다 (기본 이름 유진/은지 없음).
     · 기존 방: 방 코드·PIN 을 넣으면 그 방의 실제 두 사람 이름(nick_a/nick_b)을 읽어와
       「나는 누구?」 버튼에 보여 주고, 본인을 골라야 들어간다.
     · 저장된 자동로그인(쿠키·링크 ?room=..&pin=..&me=a/b)은 예전처럼 곧바로 들어간다. */
  var GATE = { mode: 'create', room: null, roleChosen: false, lookupSeq: 0, lookupTimer: null, busy: false };

  /* ══════════════ 🧪 혼자 테스트 방 (v64 — 1인 체험) ══════════════
     상대방 없이도 혼자서 앱 전체를 둘러볼 수 있게 하는 격리된 임시 방.
     · 방 코드는 'solo-' + 무작위 12자, PIN 도 무작위 4자리 — 추측할 수 없고 다른 커플 방과 섞이지 않는다.
     · 권한은 일반 사용자(me=a) 하나뿐이다. 운영자·관리자 역할이나 다른 방을 읽는 코드는 만들지 않는다
       (모든 요청은 지금 들어가 있는 방의 room_code 로만 좁혀진다).
     · 정식 커플 방으로 바꾸려면 설정 ⚙️ 의 「정식 커플 방 만들기」 또는 상단 띠의 「정식 방 →」.
     · 방 코드가 'solo-' 로 시작하는지는 사용자가 새 방을 만들 때 막아 둔다 (표시가 섞이지 않게). */
  var SOLO_PREFIX = 'solo-';
  function isSoloCode(code) { return String(code == null ? '' : code).trim().toLowerCase().indexOf(SOLO_PREFIX) === 0; }
  function isSolo() { return isSoloCode(S.code); }
  function soloRandomCode() {
    var chars = 'abcdefghijklmnopqrstuvwxyz0123456789';
    var buf = null;
    try { if (window.crypto && window.crypto.getRandomValues) { buf = new Uint8Array(16); window.crypto.getRandomValues(buf); } } catch (e) {}
    var out = '';
    for (var i = 0; i < 12; i++) {
      var n = buf ? buf[i] : Math.floor(Math.random() * 256);
      out += chars.charAt(n % chars.length);
    }
    return SOLO_PREFIX + out;
  }
  function soloRandomPin() { return String(1000 + Math.floor(Math.random() * 9000)); }
  /* 혼자 테스트 중이면 상단 띠를 보여 주고, 아니면 숨긴다 */
  function applySoloUi() {
    var solo = isSolo();
    try { document.body.classList.toggle('solo-mode', solo); } catch (e) {}
    var bar = $('#soloBar');
    if (bar) bar.hidden = !solo;
  }
  /* 혼자 테스트 방을 나가고 정식 커플 방을 만들러 입장 화면으로 (테스트 방 기록은 지우지 않는다) */
  function leaveRoom() {
    clearSession();
    if (S.chan) { try { sb.removeChannel(S.chan); } catch (e) {} }
    location.reload();
  }
  function soloToOfficial() {
    if (!window.confirm('혼자 테스트 방을 나가고 정식 커플 방을 만들까요?\n지금 테스트 방의 기록은 지워지지 않고 그대로 남아요.')) return;
    try { localStorage.setItem('cd_prefill_name', nameOf(S.me)); } catch (e) {}
    leaveRoom();
  }

  function gateSetMode(mode, opts) {
    opts = opts || {};
    GATE.mode = mode === 'enter' ? 'enter' : 'create';
    var isCreate = GATE.mode === 'create';
    var tc = $('#gateTabCreate'), te = $('#gateTabEnter');
    if (tc) { tc.classList.toggle('on', isCreate); tc.setAttribute('aria-selected', isCreate ? 'true' : 'false'); }
    if (te) { te.classList.toggle('on', !isCreate); te.setAttribute('aria-selected', !isCreate ? 'true' : 'false'); }
    var fc = $('#gateCreateForm'), fe = $('#gateEnterForm');
    if (fc) fc.hidden = !isCreate;
    if (fe) fe.hidden = isCreate;
    var sub = $('#gateSub');
    if (sub) sub.innerHTML = isCreate ? '둘만의 방을 만들고<br>서로의 이름을 정해 보세요' : '우리 방 코드와 PIN만 알면<br>둘만의 공간이 열려요';
    if (opts.keepErr !== true) $('#gateErr').textContent = '';
    if (isCreate) {
      if (opts.focus !== false) setTimeout(function () { var n = $('#crMyName'); if (n && !n.value) n.focus(); }, 220);
    } else {
      gateLookup();
      if (opts.focus !== false) setTimeout(function () {
        var roomEl = $('#inRoom'), pinEl = $('#inPin');
        if (roomEl && !roomEl.value) roomEl.focus();
        else if (pinEl && !pinEl.value) pinEl.focus();
      }, 220);
    }
  }

  function gateRoleParts(room, side) {
    var raw = room ? (side === 'a' ? room.nick_a : room.nick_b) : '';
    var p = splitNick(raw || '');
    return {
      name: p.name || (side === 'a' ? '나' : '상대방'),
      emoji: p.emoji || defaultEmoji(side)
    };
  }

  function renderGateRoles(room, keepChoice) {
    var pa = gateRoleParts(room, 'a'), pb = gateRoleParts(room, 'b');
    var ra = $('#roleAName'), rb = $('#roleBName'), ea = $('#roleAEm'), eb = $('#roleBEm');
    if (ra) ra.textContent = pa.name;
    if (rb) rb.textContent = pb.name;
    if (ea) ea.textContent = pa.emoji;
    if (eb) eb.textContent = pb.emoji;
    var hint = $('#roleHint');
    if (hint) {
      hint.classList.toggle('ok', !!room);
      hint.textContent = room ? '두 사람의 이름을 불러왔어요 — 본인 이름을 눌러 주세요' : '방 코드와 PIN을 입력하면 두 사람의 이름을 불러와요';
    }
    if (!keepChoice) {
      GATE.roleChosen = false;
      var a = $('#roleA'), b = $('#roleB');
      if (a) a.classList.remove('on');
      if (b) b.classList.remove('on');
    }
  }

  function showGate(msg, opts) {
    opts = opts || {};
    $('#gate').hidden = false;
    $('#hdr').hidden = true;
    $('#views').hidden = true;
    $('#nav').hidden = true;
    var sbBar = $('#soloBar');
    if (sbBar) sbBar.hidden = true;
    try { document.body.classList.remove('solo-mode'); } catch (e) {}
    var s = loadSession();
    var roomEl = $('#inRoom'), pinEl = $('#inPin');
    if (roomEl && !roomEl.value) roomEl.value = s.code || '';
    if (pinEl && !pinEl.value) pinEl.value = s.pin || '';
    var hasSaved = !!(roomEl && roomEl.value && pinEl && pinEl.value);
    GATE.room = null;
    GATE.roleChosen = false;
    renderGateRoles(null, false);
    if (hasSaved) {
      /* 자동로그인이 안 돼 입장 화면으로 돌아온 경우 — 저장된 사람으로 미리 골라 둔다 */
      GATE.roleChosen = true;
      setGateRole(s.me || S.me || 'a');
    }
    gateSetMode(opts.mode || (hasSaved ? 'enter' : 'create'), { keepErr: true, focus: !hasSaved });
    $('#gateErr').textContent = msg || '';
    /* v64 — 혼자 테스트 방에서 「정식 커플 방 만들기」로 돌아오면 내 이름을 미리 채워 준다 */
    if (!hasSaved) {
      try {
        var pf = localStorage.getItem('cd_prefill_name');
        if (pf) {
          localStorage.removeItem('cd_prefill_name');
          var myEl = $('#crMyName');
          if (myEl && !myEl.value) myEl.value = pf;
        }
      } catch (e) {}
    }
    /* 방 코드·PIN 이 이미 채워져 있으면 키보드를 올리지 않는다 (아이패드에서 화면을 가리지 않게) */
    if (hasSaved) setTimeout(function () { var n = $('#inPin'); if (n && n.value) n.blur(); }, 60);
  }
  function hideGate() {
    $('#gate').hidden = true;
    $('#boot').hidden = true;
    $('#hdr').hidden = false;
    $('#views').hidden = false;
    $('#nav').hidden = false;
    applySoloUi();
  }
  function setGateRole(role, opts) {
    S.me = role === 'b' ? 'b' : 'a';
    if (!(opts && opts.soft)) GATE.roleChosen = true;
    var a = $('#roleA'), b = $('#roleB');
    if (a) a.classList.toggle('on', !!GATE.roleChosen && S.me === 'a');
    if (b) b.classList.toggle('on', !!GATE.roleChosen && S.me === 'b');
  }
  /* 방 코드·PIN 이 이미 채워져 있으면 이름을 누르는 한 번으로 바로 들어간다
     (은지님이 아이패드에서 들어올 때 주소를 외울 필요가 없게) */
  var gateQuickAt = 0;
  function gateQuickEnter() {
    var roomEl = $('#inRoom'), pinEl = $('#inPin'), btn = $('#btnEnter'), gate = $('#gate');
    if (!gate || gate.hidden || !roomEl || !pinEl || !btn) return;
    if (!roomEl.value.trim() || !pinEl.value.trim()) return;
    if (btn.disabled) return;
    if (Date.now() - gateQuickAt < 1500) return;
    gateQuickAt = Date.now();
    setTimeout(function () { if (!$('#gate').hidden && !btn.disabled) btn.click(); }, 160);
  }

  /* 방 코드·PIN 으로 방을 확인한다 — 있으면 그 방의 실제 두 사람 이름을 돌려준다 */
  async function gateFetchRoom(code, pin) {
    code = (code || '').trim().toLowerCase();
    pin = String(pin || '').trim();
    if (!code) return { ok: false, msg: '방 코드를 입력해 주세요' };
    if (!pin) return { ok: false, msg: 'PIN을 입력해 주세요' };
    if (!sb) return { ok: false, msg: '네트워크 연결을 확인해 주세요 (앱 로딩 실패)' };
    var res;
    try {
      res = await sb.from('couple_rooms').select('*').eq('room_code', code).maybeSingle();
    } catch (e) {
      return { ok: false, msg: '연결 오류: ' + (e && e.message ? e.message : e) };
    }
    if (res.error) return { ok: false, msg: '연결 오류: ' + res.error.message };
    if (!res.data) return { ok: false, msg: '「' + code + '」 방이 없어요. 코드를 확인하거나 새로 만들어 주세요' };
    if (String(res.data.pin).trim() !== pin) return { ok: false, msg: 'PIN이 맞지 않아요' };
    return { ok: true, room: res.data, code: code, pin: pin };
  }

  /* 「기존 방 들어가기」 — 입력이 멈추면 방을 확인해 두 사람 이름을 버튼에 채운다 */
  function gateLookup() {
    if (GATE.mode !== 'enter') return;
    $('#gateErr').textContent = '';      /* 입력을 고치면 예전 오류 문구는 지운다 */
    var code = (($('#inRoom') && $('#inRoom').value) || '').trim();
    var pin = (($('#inPin') && $('#inPin').value) || '').trim();
    clearTimeout(GATE.lookupTimer);
    GATE.lookupSeq++;
    if (!code || !pin) {
      GATE.room = null;
      renderGateRoles(null, false);
      return;
    }
    var seq = GATE.lookupSeq;
    GATE.lookupTimer = setTimeout(async function () {
      var vr = await gateFetchRoom(code, pin);
      if (seq !== GATE.lookupSeq || GATE.mode !== 'enter') return;   /* 그사이 입력이 바뀌었으면 버린다 */
      if (!vr.ok) {
        GATE.room = null;
        renderGateRoles(null, GATE.roleChosen);
        return;
      }
      GATE.room = vr.room;
      renderGateRoles(vr.room, GATE.roleChosen);
      if (GATE.roleChosen) setGateRole(S.me);
    }, 320);
  }

  async function gateSubmitEnter(e) {
    if (e) e.preventDefault();
    var btn = $('#btnEnter');
    if (btn.disabled) return;
    var code = $('#inRoom').value, pin = $('#inPin').value;
    $('#gateErr').textContent = '';
    btn.disabled = true; btn.textContent = '확인 중…';
    try {
      var vr = await gateFetchRoom(code, pin);
      if (!vr.ok) { $('#gateErr').textContent = vr.msg; return; }
      GATE.room = vr.room;
      if (!GATE.roleChosen) {
        /* 두 사람 이름을 먼저 보여 주고 본인을 고르게 한다 (엉뚱한 사람으로 들어가지 않게) */
        renderGateRoles(vr.room, false);
        $('#gateErr').textContent = '본인 이름을 눌러 주세요';
        return;
      }
      renderGateRoles(vr.room, true);
      setGateRole(S.me);
      btn.textContent = '들어가는 중…';
      var res = await enterRoom(code, pin, S.me);
      if (!res.ok) $('#gateErr').textContent = res.msg;
    } catch (err) {
      $('#gateErr').textContent = '연결 오류: ' + (err && err.message ? err.message : err);
    } finally {
      btn.disabled = false; btn.textContent = '들어가기';
    }
  }

  async function gateSubmitCreate(e) {
    if (e) e.preventDefault();
    if (GATE.busy) return;
    var btn = $('#btnGateCreate');
    var myName = ($('#crMyName').value || '').trim();
    var ptName = ($('#crPartnerName').value || '').trim();
    var c = ($('#crRoom').value || '').trim().toLowerCase();
    var p = ($('#crPin').value || '').trim();
    var sd = ($('#crStart').value || '').trim();
    $('#gateErr').textContent = '';
    if (!myName) { $('#gateErr').textContent = '내 이름을 입력해 주세요'; $('#crMyName').focus(); return; }
    if (!ptName) { $('#gateErr').textContent = '상대방 이름을 입력해 주세요'; $('#crPartnerName').focus(); return; }
    if (myName === ptName) { $('#gateErr').textContent = '두 사람이 서로 다른 이름으로 적어 주세요'; $('#crPartnerName').focus(); return; }
    if (!/^[a-z0-9-]{3,32}$/.test(c)) { $('#gateErr').textContent = '방 코드는 영문 소문자·숫자·- 로 3~32자예요'; $('#crRoom').focus(); return; }
    if (isSoloCode(c)) { $('#gateErr').textContent = 'solo- 로 시작하는 코드는 혼자 테스트 전용이라 정식 방에는 쓸 수 없어요'; $('#crRoom').focus(); return; }
    if (!/^\d{4}$/.test(p)) { $('#gateErr').textContent = 'PIN은 숫자 4자리로 정해 주세요'; $('#crPin').focus(); return; }
    if (!sb) { $('#gateErr').textContent = '네트워크 연결을 확인해 주세요 (앱 로딩 실패)'; return; }
    GATE.busy = true;
    btn.disabled = true; btn.textContent = '방을 만드는 중…';
    try {
      var exists = await sb.from('couple_rooms').select('room_code').eq('room_code', c).maybeSingle();
      if (exists.error) throw new Error(exists.error.message);
      if (exists.data) { $('#gateErr').textContent = '이미 있는 방 코드예요 — 다른 코드로 정해 주세요'; $('#crRoom').focus(); return; }
      var r = await sb.from('couple_rooms').insert({
        room_code: c, pin: p,
        nick_a: myName, nick_b: ptName,
        start_date: sd || '', last_period: '', cycle_len: 28, period_len: 5
      });
      if (r.error) throw new Error(r.error.message);
      setGateRole('a');
      var res = await enterRoom(c, p, 'a', { auto: true, welcome: '우리 방이 만들어졌어요 💕' });
      if (!res.ok) showGate(res.msg, { mode: 'enter' });
    } catch (err) {
      $('#gateErr').textContent = '만들기 실패: ' + (err && err.message ? err.message : err);
    } finally {
      GATE.busy = false;
      btn.disabled = false; btn.textContent = '우리 방 만들고 시작하기';
    }
  }

  /* 🧪 「혼자 테스트하기 (1인 체험)」 — 상대방 없이 바로 들어간다.
     couple_rooms 에 추측할 수 없는 임시 방(solo-…)을 하나 만들고 그 방의 일반 사용자(me=a)로 입장한다. */
  async function gateStartSolo() {
    if (GATE.busy) return;
    var btn = $('#btnSoloTest');
    $('#gateErr').textContent = '';
    if (!sb) { $('#gateErr').textContent = '네트워크 연결을 확인해 주세요 (앱 로딩 실패)'; return; }
    GATE.busy = true;
    if (btn) { btn.disabled = true; btn.classList.add('busy'); }
    try {
      var code = '', pin = '';
      for (var t = 0; t < 5; t++) {
        code = soloRandomCode(); pin = soloRandomPin();
        var ex = await sb.from('couple_rooms').select('room_code').eq('room_code', code).maybeSingle();
        if (ex.error) throw new Error(ex.error.message);
        if (!ex.data) break;
        code = '';
      }
      if (!code) throw new Error('테스트 방 코드를 만들지 못했어요. 다시 눌러 주세요');
      var r = await sb.from('couple_rooms').insert({
        room_code: code, pin: pin,
        nick_a: '테스터', nick_b: '테스트 짝꿍',
        start_date: todayStr(), last_period: '', cycle_len: 28, period_len: 5
      });
      if (r.error) throw new Error(r.error.message);
      setGateRole('a');
      var res = await enterRoom(code, pin, 'a', { auto: true, welcome: '🧪 혼자 테스트 방에 들어왔어요 — 마음껏 둘러봐요!' });
      if (!res.ok) showGate(res.msg, { mode: 'enter' });
    } catch (err) {
      $('#gateErr').textContent = '혼자 테스트 시작 실패: ' + (err && err.message ? err.message : err);
    } finally {
      GATE.busy = false;
      if (btn) { btn.disabled = false; btn.classList.remove('busy'); }
    }
  }

  async function enterRoom(code, pin, role, opts) {
    opts = opts || {};
    code = (code || '').trim().toLowerCase();
    pin = String(pin || '').trim();
    if (!code) return { ok: false, msg: '방 코드를 입력해 주세요' };
    if (!pin) return { ok: false, msg: 'PIN을 입력해 주세요' };
    if (!sb) return { ok: false, msg: '네트워크 연결을 확인해 주세요 (앱 로딩 실패)' };
    var res = await sb.from('couple_rooms').select('*').eq('room_code', code).maybeSingle();
    if (res.error) return { ok: false, msg: '연결 오류: ' + res.error.message };
    if (!res.data) return { ok: false, msg: '「' + code + '」 방이 없어요. 코드를 확인하거나 새로 만들어 주세요' };
    if (String(res.data.pin).trim() !== pin) return { ok: false, msg: 'PIN이 맞지 않아요' };
    S.room = res.data; S.code = code; S.pin = pin; S.me = (role === 'b' ? 'b' : 'a');
    S.replyTo = null;
    S.msgsLoaded = false;      /* v60 — 이 방의 톡을 다시 불러올 때까지는 알림 금지 */
    nfLoad();                  /* v60 — 기기에 저장해 둔 '이미 알림 낸 톡' 워터마크를 읽는다 */
    var chk = $('#chkAuto');
    saveSession(opts.auto ? true : (!chk || chk.checked));
    hideGate();
    setTab('home');
    await loadAll();
    subscribe();
    subscribeCall();            /* 혼자 테스트 방이면 subscribeCall 이 스스로 쉰다 (통화·접속 상대 없음) */
    startMsgPoll();
    updateAlertBtn();
    if (!isSolo()) refreshPushSubscription();   /* v64 — 혼자 테스트 방은 알림을 보낼 상대가 없어 푸시를 구독하지 않는다 */
    if (!isSolo() && isAlertOn() && pushSupported() && Notification.permission === 'default') {
      setTimeout(function () {
        toast('🔔 잠금화면 알림을 받으려면 오른쪽 🔔 을 한 번 눌러 주세요');
      }, 2600);
    }
    if (opts.welcome) toast(opts.welcome);
    else if (S.room.start_date) toast('다시 만나서 반가워요 💕');
    return { ok: true };
  }

  /* ══════════════ 데이터 로드 ══════════════ */
  async function loadAll() {
    try {
      await loadAllOnce();
    } catch (e) {
      /* 첫 요청이 튕기는 경우가 있어 한 번 더 */
      await new Promise(function (r) { setTimeout(r, 700); });
      try { await loadAllOnce(); }
      catch (e2) { toast('데이터를 못 불러왔어요: ' + (e2.message || e2)); }
    }
  }

  async function loadAllOnce() {
    var code = S.code;
    var q = await Promise.all([
      /* v60 — 예전에는 오래된 순(ascending) 500개를 받아, 톡이 500개를 넘으면
         새 톡이 아예 안 불러와지고 폴링이 그 뒤 톡을 '새 톡'으로 착각했다.
         최신 500개(내림차순)를 받아 뒤집는다. */
      sb.from('couple_messages').select('*').eq('room_code', code).order('id', { ascending: false }).limit(MSG_FETCH),
      sb.from('couple_feed').select('*').eq('room_code', code).order('id', { ascending: false }).limit(120),
      sb.from('couple_comments').select('*').eq('room_code', code).order('id', { ascending: true }).limit(2000),
      sb.from('couple_bucket').select('*').eq('room_code', code).order('id', { ascending: true }),
      sb.from('couple_map').select('*').eq('room_code', code),
      sb.from('couple_diaries').select('*').eq('room_code', code).order('id', { ascending: false }).limit(300),
      sb.from('couple_plans').select('*').eq('room_code', code).order('plan_date', { ascending: true }).order('id', { ascending: true }).limit(400)
    ]);
    S.msgs = (q[0].data || []).slice().reverse();   /* 내림차순으로 받은 걸 다시 오래된 순으로 */
    S.feed = (q[1].data || []);
    S.comments = (q[2].data || []);
    S.bucket = (q[3].data || []);
    S.mapRows = (q[4].data || []);
    S.diaries = (q[5].data || []);
    S.plans = (q[6].data || []);
    /* 교환일기(couple_diaries)·약속(couple_plans) 테이블이 아직 없는 예전 DB 에서도
       앱 전체가 멈추지 않게 그 두 오류만 넘긴다 */
    var errs = q.filter(function (r, i) { return r.error && i !== 5 && i !== 6; });
    if (errs.length) { throw new Error(errs[0].error.message || 'fetch failed'); }
    initFeedSeen();   /* v54 — 첫 실행에서 지난 사진이 배지로 뜨지 않게 */
    S.msgsLoaded = true;
    nfBase(S.msgs);   /* v60 — 방금 불러온 톡은 전부 '이미 본 것' — 예전 톡 알림 폭탄 방지 */
    renderAll();
  }

  async function reloadFeed() {
    var r = await sb.from('couple_feed').select('*').eq('room_code', S.code).order('id', { ascending: false }).limit(120);
    if (!r.error) {
      S.feed = r.data || [];
      initFeedSeen();
      renderFeed(); renderHome();
      if (S.tab === 'map') { try { renderMap(); } catch (e) {} }   /* v76 — 지도 상세·다녀온 도시 칩의 사진·일기 수 갱신 */
      if (S.tab === 'feed' && !document.hidden) markFeedSeen(); else syncAppBadge();
    }
  }
  async function reloadComments() {
    var r = await sb.from('couple_comments').select('*').eq('room_code', S.code).order('id', { ascending: true }).limit(2000);
    if (!r.error) { S.comments = r.data || []; renderFeed(); }
  }
  async function reloadBucket() {
    var r = await sb.from('couple_bucket').select('*').eq('room_code', S.code).order('id', { ascending: true });
    if (!r.error) { S.bucket = r.data || []; renderBucket(); }
  }
  async function reloadMap() {
    var r = await sb.from('couple_map').select('*').eq('room_code', S.code);
    if (!r.error) { S.mapRows = r.data || []; renderMap(); renderHome(); }
  }
  async function reloadRoom() {
    var r = await sb.from('couple_rooms').select('*').eq('room_code', S.code).maybeSingle();
    if (!r.error && r.data) { S.room = r.data; renderAll(); refreshAvatarSheet(); }
  }
  async function reloadPlans() {
    var r = await sb.from('couple_plans').select('*').eq('room_code', S.code)
      .order('plan_date', { ascending: true }).order('id', { ascending: true }).limit(400);
    if (!r.error) { S.plans = r.data || []; renderPlanCalendar(); renderPlanList(); }
  }

  /* ══════════════ 알림 & 연결 유지 ══════════════ */
  var pollTimer = null;
  var pollTick = 0;
  var audioCtx = null;
  function isAlertOn() {
    try { return localStorage.getItem('cd_alert') !== '0'; } catch (e) { return true; }
  }
  function setAlertOn(v) {
    try { localStorage.setItem('cd_alert', v ? '1' : '0'); } catch (e) {}
    updateAlertBtn();
  }
  function updateAlertBtn() {
    var b = $('#hAlert');
    if (!b) return;
    var on = isAlertOn();
    b.textContent = on ? '🔔' : '🔕';
    b.setAttribute('aria-label', on ? '톡 알림 켜짐 (누르면 끄기)' : '톡 알림 꺼짐 (누르면 켜기)');
    b.style.opacity = on ? '1' : '0.55';
    /* 켜져는 있는데 알림 권한/구독이 아직이면 빨간 점으로 한 번 눌러 달라고 알린다 (혼자 테스트 방은 제외) */
    var need = !isSolo() && on && pushSupported() && (typeof Notification === 'undefined' || Notification.permission !== 'granted');
    b.classList.toggle('need', !!need);
  }
  function playChime() {
    try {
      var AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      if (!audioCtx) audioCtx = new AC();
      if (audioCtx.state === 'suspended') audioCtx.resume();
      var now = audioCtx.currentTime;
      [660, 880].forEach(function (freq, idx) {
        var osc = audioCtx.createOscillator();
        var gain = audioCtx.createGain();
        osc.type = 'sine';
        osc.frequency.value = freq;
        gain.gain.setValueAtTime(0.001, now + idx * 0.09);
        gain.gain.exponentialRampToValueAtTime(0.12, now + idx * 0.09 + 0.02);
        gain.gain.exponentialRampToValueAtTime(0.001, now + idx * 0.09 + 0.22);
        osc.connect(gain); gain.connect(audioCtx.destination);
        osc.start(now + idx * 0.09); osc.stop(now + idx * 0.09 + 0.24);
      });
    } catch (e) {}
  }
  /* ══════════════ 알림 중복 방지 · 한 건으로 묶기 (v60) ══════════════
     2026-12-15 20:55 제보: 은지님의 **예전 톡 여러 개**가 한꺼번에 잠금화면 알림으로 떴다.
     원인 — 톡 목록(S.msgs)이 아직 비어 있는 순간(첫 로드 전 · 로드 실패)에
     pollNewMsgs 가 마지막 id 를 0 으로 잡고 '가장 오래된 100개'를 새 톡으로 착각해
     상대 톡 40건에 알림을 쐈다.
     고침 — ① 기기에 '여기까지는 이미 본 톡' 워터마크(id)를 남기고 그보다 큰 id 만 알림,
              ② 첫 로드에서는 알림 없이 지금 있는 톡을 기준선으로만 잡고,
              ③ 톡 목록을 다 불러오기 전에는 폴링 자체를 하지 않고,
              ④ 0.3초 안에 온 여러 건은 알림 1건(최신 톡 + 외 N건)으로 묶어 띄운다. */
  var NF = { wm: 0, ids: {}, order: [], pending: [], timer: null, shown: 0, loaded: false };
  var NF_TAG = 'couple-chat';   /* 잠금화면에서 같은 칸을 덮어쓰는 tag (sw.js 의 push 와 같은 값) */
  var NF_MAX_AGE = 60 * 60 * 1000;   /* 1시간보다 오래 전에 쓰인 톡은 알림하지 않는다(시계 오차 감안) */
  function nfKey() { return 'cd_nf_' + S.code + '_' + S.me; }
  function nfLoad() {
    NF.wm = 0; NF.ids = {}; NF.order = []; NF.pending = []; NF.timer = null; NF.shown = 0; NF.loaded = true;
    try {
      var j = JSON.parse(localStorage.getItem(nfKey()) || 'null');
      if (j) {
        NF.wm = Number(j.wm) || 0;
        (j.ids || []).forEach(function (id) {
          id = Number(id);
          if (id > 0) { NF.ids[id] = true; NF.order.push(id); }
        });
      }
    } catch (e) {}
    /* v59 까지는 '읽음 위치'(cd_seen_*)만 남겼다 — 첫 업데이트 직후에도 그 값을
       워터마크로 써서 이미 읽은 톡이 알림으로 되살아나지 않게 한다 */
    try { var seen = getSeenId(); if (seen > NF.wm) NF.wm = seen; } catch (e) {}
  }
  function nfSave() {
    try { localStorage.setItem(nfKey(), JSON.stringify({ wm: NF.wm, ids: NF.order.slice(-300) })); } catch (e) {}
  }
  /* 첫 로드 — 방금 불러온 톡은 전부 '이미 본 것'. 알림은 한 건도 띄우지 않는다. */
  function nfBase(msgs) {
    var max = NF.wm;
    (msgs || []).forEach(function (m) { var id = Number(m && m.id) || 0; if (id > max) max = id; });
    if (max > NF.wm) NF.wm = max;
    nfSave();
  }
  /* 이 톡에 알림을 띄워야 하나? — 띄우기로 했으면 바로 '알림함'으로 기록한다 */
  function nfAccept(m) {
    if (!m || m.sender === S.me) return false;
    var id = Number(m.id) || 0;
    if (id <= 0) return false;
    if (NF.ids[id]) return false;                 /* 이미 알림을 띄운 톡 */
    if (id <= NF.wm) return false;                /* 이미 불러온/읽은 톡 — 예전 톡 폭탄의 핵심 방어 */
    var t = new Date(m && m.created_at).getTime();
    if (isFinite(t) && (Date.now() - t) > NF_MAX_AGE) return false;   /* 한참 전 톡은 조용히 */
    NF.ids[id] = true;
    NF.order.push(id);
    if (NF.order.length > 400) { var old = NF.order.splice(0, NF.order.length - 300); old.forEach(function (x) { delete NF.ids[x]; }); }
    if (id > NF.wm) NF.wm = id;
    nfSave();
    return true;
  }
  function nfPreview(m) {
    if (!m) return '';
    if (m.kind === 'sticker') return '귀여운 이모티콘을 보냈어요';
    if (m.kind === 'photo') return '사진을 보냈어요 📷';
    return String(m.text || '');
  }
  /* 0.3초 동안 들어온 알림을 모아 한 건으로 띄운다 (여러 개가 폭탄처럼 쌓이지 않게) */
  function nfQueue(m) {
    NF.pending.push(m);
    if (NF.timer) return;
    NF.timer = setTimeout(nfFlush, 320);
  }
  function nfFlush() {
    if (NF.timer) { clearTimeout(NF.timer); NF.timer = null; }
    var list = NF.pending;
    NF.pending = [];
    if (!list.length) return;
    var latest = list[list.length - 1];
    var extra = list.length - 1;
    var body = nfPreview(latest) + (extra > 0 ? ' · 외 ' + extra + '건' : '');
    playChime();
    try { if (navigator.vibrate) navigator.vibrate([70, 40, 70]); } catch (e) {}
    if (S.tab !== 'chat' || document.hidden) toast('💬 ' + nameOf(latest.sender) + ': ' + body.slice(0, 34));
    if (!document.hidden) return;                  /* 앱을 보고 있으면 소리·토스트만 */
    if (!('Notification' in window) || Notification.permission !== 'granted') return;
    var title = nameOf(latest.sender) + ' · 토끼와 흑곰';
    var opts = {
      body: body, icon: 'icon-192.png', badge: 'icon-192.png',
      tag: NF_TAG, renotify: true, data: { url: './' }
    };
    NF.shown++;
    function fallback() { try { new Notification(title, opts); } catch (e) {} }
    /* 서비스워커의 showNotification 을 쓰면 같은 tag 로 한 칸을 덮어쓴다(iOS 는 new Notification 의 tag 를 무시) */
    try {
      if (navigator.serviceWorker && navigator.serviceWorker.ready && navigator.serviceWorker.ready.then) {
        navigator.serviceWorker.ready.then(function (reg) {
          if (reg && typeof reg.showNotification === 'function') return reg.showNotification(title, opts);
          fallback();
        }).catch(fallback);
        return;
      }
    } catch (e) {}
    fallback();
  }
  function notifyPartnerMsg(m) {
    if (!m || m.sender === S.me || !isAlertOn()) return;
    if (!nfAccept(m)) return;      /* 이미 본 톡 · 예전 톡 · 이미 알림 낸 톡은 조용히 넘어간다 */
    nfQueue(m);
  }

  /* ══════════════ 웹 푸시 (아이폰 잠금화면 알림) ══════════════ */
  function pushSupported() {
    return ('serviceWorker' in navigator) && ('PushManager' in window) && ('Notification' in window);
  }
  function urlBase64ToUint8Array(base64String) {
    var padding = '='.repeat((4 - (base64String.length % 4)) % 4);
    var base64 = (base64String + padding).replace(/-/g, '+').replace(/_/g, '/');
    var raw = atob(base64);
    var out = new Uint8Array(raw.length);
    for (var i = 0; i < raw.length; i++) out[i] = raw.charCodeAt(i);
    return out;
  }
  async function swRegistration() {
    try { return await navigator.serviceWorker.ready; } catch (e) { return null; }
  }
  async function savePushSub(sub) {
    if (!sb || !S.code || !sub) return;
    if (isSolo()) return;                    /* v64 — 혼자 테스트 방은 알림 구독을 저장하지 않는다 */
    var j = (sub.toJSON ? sub.toJSON() : sub) || {};
    var keys = j.keys || {};
    if (!j.endpoint || !keys.p256dh || !keys.auth) return;
    var r = await sb.from('couple_push_subs').upsert({
      endpoint: j.endpoint,
      room_code: S.code,
      sender: S.me,
      p256dh: keys.p256dh,
      auth: keys.auth,
      updated_at: new Date().toISOString()
    }, { onConflict: 'endpoint' });
    if (r.error) throw new Error(r.error.message);
  }
  async function subscribePush() {
    if (isSolo()) return false;              /* v64 — 혼자 테스트 방에는 알릴 상대가 없다 */
    if (!pushSupported()) return false;
    if (Notification.permission === 'default') {
      try { await Notification.requestPermission(); } catch (e) {}
    }
    if (Notification.permission !== 'granted') return false;
    var reg = await swRegistration();
    if (!reg || !reg.pushManager) return false;
    var sub = await reg.pushManager.getSubscription();
    if (!sub) {
      sub = await reg.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: urlBase64ToUint8Array(VAPID_PUBLIC_KEY)
      });
    }
    await savePushSub(sub);
    return true;
  }
  async function unsubscribePush() {
    var reg = await swRegistration();
    if (!reg || !reg.pushManager) return;
    var sub = await reg.pushManager.getSubscription();
    if (!sub) return;
    var endpoint = sub.endpoint;
    try { await sub.unsubscribe(); } catch (e) {}
    if (sb) { try { await sb.from('couple_push_subs').delete().eq('endpoint', endpoint); } catch (e) {} }
  }
  function refreshPushSubscription() {
    if (isSolo()) return;
    if (!pushSupported() || Notification.permission !== 'granted') return;
    subscribePush().catch(function () {});
  }
  /* 상대방 잠금화면으로 알림을 보낸다(실패해도 채팅은 그대로). */
  function sendPushToPartner(kind, text) {
    if (!sb || !S.code || isSolo()) return;
    var body = kind === 'sticker' ? '귀여운 이모티콘을 보냈어요'
      : kind === 'photo' ? '사진을 보냈어요 📷'
      : kind === 'reaction' ? (text || '톡에 공감했어요')
      : (text || '새로운 톡이 도착했어요');
    try {
      fetch(SB_URL + '/functions/v1/send-push', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', apikey: SB_KEY, Authorization: 'Bearer ' + SB_KEY },
        body: JSON.stringify({
          room_code: S.code,
          sender: S.me,
          title: nameOf(S.me) + ' · 토끼와 흑곰',
          body: String(body).slice(0, 160)
        })
      }).catch(function () {});
    } catch (e) {}
  }
  function startMsgPoll() {
    if (pollTimer) clearInterval(pollTimer);
    pollTimer = setInterval(function () {
      if (!document.hidden && S.code && sb) pollNewMsgs();
    }, 3500);
  }
  async function pollNewMsgs() {
    if (!sb || !S.code) return;
    /* v60 — 톡 목록을 아직 한 번도 다 불러오지 못했다면 새 톡을 찾지 않고,
       최신 톡을 다시 받아 조용히 기준선만 잡는다.
       (예전에는 이 순간 마지막 id 가 0 이라 '가장 오래된 100개'를 새 톡으로 착각했다) */
    if (!S.msgsLoaded) { refetchMsgs('recover'); return; }
    pollTick++;
    if (pollTick % 3 === 0) {
      refreshLastRead();
      await refetchMsgs('poll');
      return;
    }
    var lastId = S.msgs.length ? S.msgs[S.msgs.length - 1].id : 0;
    var r = await sb.from('couple_messages').select('*').eq('room_code', S.code).gt('id', lastId).order('id', { ascending: true }).limit(100);
    if (!r.error && r.data && r.data.length) {
      var added = [];
      r.data.forEach(function (m) {
        if (!S.msgs.some(function (x) { return x.id === m.id; })) { S.msgs.push(m); added.push(m); }
      });
      if (added.length) {
        renderChat(true);
        renderHome();
        updateChatBadge();
        if (S.tab === 'chat' && !document.hidden) markChatSeen();
        added.filter(function (m) { return m.sender !== S.me; }).forEach(notifyPartnerMsg);
      }
    }
  }
  document.addEventListener('visibilitychange', function () {
    if (!document.hidden && S.code) {
      pollNewMsgs();
      subscribe();
      subscribeCall();
      if (ON.active && !isSolo()) { bmOnlineConnect(); if (bmOverlayOpen()) bmSend('sync_request', { from: S.me }); }
      if (call.state === 'active' || call.state === 'connecting') playRemoteAudio(0);
      if (S.tab === 'home') wxSync(false);   /* 돌아왔을 때 15분이 지났으면 날씨도 새로 */
      /* v54 — 홈 화면 아이콘 숫자를 실제 안 읽은 개수로 다시 맞춘다 */
      if (S.tab === 'feed') markFeedSeen(); else syncAppBadge(true);
    }
  });
  window.addEventListener('pageshow', function () {
    if (S.code) { pollNewMsgs(); subscribe(); subscribeCall(); if (ON.active && !isSolo() && bmOverlayOpen()) bmOnlineConnect(); syncAppBadge(true); }
  });
  window.addEventListener('online', function () {
    if (S.code) { pollNewMsgs(); subscribe(); subscribeCall(); if (ON.active && !isSolo() && bmOverlayOpen()) bmOnlineConnect(); syncAppBadge(true); }
  });
  window.addEventListener('focus', function () {
    if (S.code && !document.hidden) syncAppBadge(true);
  });

  /* ══════════════ 실시간 ══════════════ */
  function subscribe() {
    if (S.chan) { try { sb.removeChannel(S.chan); } catch (e) {} }
    var f = 'room_code=eq.' + S.code;
    var ch = sb.channel('couple-room-' + S.code);
    ch.on('postgres_changes', { event: 'INSERT', schema: 'public', table: 'couple_messages', filter: f }, function (p) {
      if (p && p.new && !S.msgs.some(function (m) { return m.id === p.new.id; })) {
        S.msgs.push(p.new);
        renderChat(true);
        renderHome();
        updateChatBadge();
        if (S.tab === 'chat' && !document.hidden) markChatSeen();
        notifyPartnerMsg(p.new);
      }
    })
      .on('postgres_changes', { event: 'DELETE', schema: 'public', table: 'couple_messages', filter: f }, function () { refetchMsgs('delete'); })
      .on('postgres_changes', { event: 'UPDATE', schema: 'public', table: 'couple_messages', filter: f }, function () { refetchMsgs('update'); })
      .on('postgres_changes', { event: '*', schema: 'public', table: 'couple_feed', filter: f }, function () { reloadFeed(); })
      .on('postgres_changes', { event: '*', schema: 'public', table: 'couple_comments', filter: f }, function () { reloadComments(); })
      .on('postgres_changes', { event: '*', schema: 'public', table: 'couple_bucket', filter: f }, function () { reloadBucket(); })
      .on('postgres_changes', { event: '*', schema: 'public', table: 'couple_map', filter: f }, function () { reloadMap(); })
      .on('postgres_changes', { event: '*', schema: 'public', table: 'couple_diaries', filter: f }, function () { reloadDiaries(); })
      .on('postgres_changes', { event: '*', schema: 'public', table: 'couple_plans', filter: f }, function () { reloadPlans(); })
      .on('postgres_changes', { event: 'UPDATE', schema: 'public', table: 'couple_rooms', filter: f }, function (p) {
        var n = (p && p.new) || {}, prev = S.room;
        var onlyRead = !!prev && ['room_code', 'pin', 'nick_a', 'nick_b', 'avatar_a', 'avatar_b', 'start_date', 'last_period', 'cycle_len', 'period_len', 'love_days', 'period_days', 'score_a', 'score_b', 'birth_a', 'birth_b', 'region_a', 'region_b'].every(function (k) {
          return n[k] == null || JSON.stringify(n[k]) === JSON.stringify(prev[k]);
        });
        if (onlyRead) {           /* 상대가 톡을 읽은 것뿐이면 화면을 다시 그리지 않고 '1' 만 지운다 */
          S.room.last_read_a = n.last_read_a || null;
          S.room.last_read_b = n.last_read_b || null;
          updateReadMarks();
        } else {
          reloadRoom();
        }
      })
      .subscribe(function (status) {
        if (status === 'CHANNEL_ERROR' || status === 'TIMED_OUT') {
          setTimeout(function () { subscribe(); }, 4000);
        }
      });
    S.chan = ch;
  }
  async function refetchMsgs(reason, _unused) {
    var prev = S.msgs.slice();
    /* v60 — 최신 것부터 받아 뒤집는다(오래된 500개를 받으면 500개를 넘길 때 새 톡이 밀린다) */
    var r = await sb.from('couple_messages').select('*').eq('room_code', S.code).order('id', { ascending: false }).limit(MSG_FETCH);
    if (r.error) return;
    var next = (r.data || []).slice().reverse();
    if (!S.msgsLoaded) {   /* 첫 로드가 실패했던 경우 — 알림 없이 기준선만 잡고 화면을 맞춘다 */
      S.msgs = next;
      S.msgsLoaded = true;
      nfBase(next);
      renderChat(false);
      renderHome();
      updateChatBadge();
      return;
    }
    var justMe = (Date.now() - (S.justActedAt || 0)) < 2500;
    if (!justMe && prev.length) {
      var prevMap = {};
      prev.forEach(function (m) { prevMap[m.id] = m; });
      var nextIds = {};
      next.forEach(function (m) { nextIds[m.id] = true; });
      var deletedPartner = prev.some(function (m) { return !nextIds[m.id] && m.sender !== S.me; });
      var updatedPartner = next.some(function (m) { return prevMap[m.id] && prevMap[m.id].text !== m.text && m.sender !== S.me; });
      var addedPartner = next.filter(function (m) { return !prevMap[m.id] && m.sender !== S.me; });
      /* 상대가 공감을 남겼거나 취소했을 때 (톡 수정 알림과 구분) */
      var reactedPartner = null;
      next.forEach(function (m) {
        var p = prevMap[m.id];
        if (!p) return;
        var was = reactionsOf(p)[partnerSide()] || '';
        var now = reactionsOf(m)[partnerSide()] || '';
        if (was !== now) reactedPartner = { emoji: now };
      });
      if (deletedPartner || reason === 'delete') {
        toast('🗑️ ' + nameOf(partnerSide()) + '님이 톡을 삭제했어요');
        if (isAlertOn()) playChime();
      } else if (updatedPartner) {
        toast('✏️ ' + nameOf(partnerSide()) + '님이 톡을 수정했어요');
        if (isAlertOn()) playChime();
      } else if (reactedPartner) {
        toast(reactedPartner.emoji
          ? reactedPartner.emoji + ' ' + nameOf(partnerSide()) + '님이 톡에 공감했어요'
          : '💔 ' + nameOf(partnerSide()) + '님이 공감을 취소했어요');
        if (isAlertOn()) playChime();
      } else if (reason === 'update') {
        toast('✏️ ' + nameOf(partnerSide()) + '님이 톡을 수정했어요');
        if (isAlertOn()) playChime();
      }
      if (addedPartner.length) addedPartner.forEach(notifyPartnerMsg);
    }
    S.msgs = next;
    /* 바뀐 게 없으면 다시 그리지 않는다 — 폴링마다 화면이 깜박이거나 열어 둔 공감 바가 닫히지 않게 */
    var same = prev.length === next.length;
    if (same) {
      for (var i = 0; i < next.length; i++) {
        var pv = prev[i];
        if (!pv || pv.id !== next[i].id || pv.text !== next[i].text || pv.kind !== next[i].kind ||
            JSON.stringify(reactionsOf(pv)) !== JSON.stringify(reactionsOf(next[i]))) { same = false; break; }
      }
    }
    if (same) { updateChatBadge(); return; }
    /* 읽던 위치에서 화면이 튀지 않게 — 이미 맨 아래를 보고 있을 때만 따라 내려간다 */
    var sc = $('#chatScroll');
    var nearBottom = !sc || (sc.scrollHeight - sc.scrollTop - sc.clientHeight < 140);
    renderChat(reason === 'poll' ? false : nearBottom);
    renderHome();
    updateChatBadge();
    if (S.tab === 'chat' && !document.hidden) markChatSeen();
  }

  /* ══════════════ 탭 ══════════════ */
  var TAB_META = {
    home: { em: '🐰🐻', title: '토끼와 흑곰' },
    chat: { em: '💬', title: '톡' },
    feed: { em: '📸', title: '피드' },
    diary: { em: '📅', title: '다이어리' },
    cycle: { em: '🌸', title: '주기' },
    map: { em: '🗺️', title: '여행 지도' }
  };
  function setTab(tab) {
    closeReactionBar();
    resetDocScroll();                   /* 탭을 옮길 때 iOS 가 밀어 올린 스크롤을 남기지 않는다 */
    if (sheetOpenNow()) closeSheet();   /* 탭을 옮기면 열려 있던 시트는 접는다 */
    /* 톡을 떠나면 키보드를 내리고 탭바를 되살린다 */
    if (tab !== 'chat' && document.activeElement === $('#chatInput')) $('#chatInput').blur();
    S.tab = tab;
    document.body.setAttribute('data-tab', tab);
    ['home', 'chat', 'feed', 'diary', 'cycle', 'map'].forEach(function (t) {
      $('#v-' + t).classList.toggle('on', t === tab);
    });
    Array.prototype.forEach.call(document.querySelectorAll('#nav button'), function (b) {
      b.classList.toggle('on', b.getAttribute('data-tab') === tab);
    });
    var m = TAB_META[tab];
    $('#hEmoji').textContent = tab === 'home' ? (emojiOf('a') + emojiOf('b')) : m.em;
    $('#hTitle').textContent = tab === 'chat' ? (nameOf(partnerSide()) + '와의 톡') : m.title;
    if (tab === 'chat') { renderChat(true); markChatSeen(); showReactHint(); }
    if (tab === 'feed') { renderFeed(); markFeedSeen(); }
    if (tab === 'diary') { renderDiaryTab(); }
    if (tab === 'cycle') { renderCycle(); }
    if (tab === 'map') { renderMap(); }
    if (tab === 'home') { renderHome(); }
    updateHeaderPill();
    if (window.requestAnimationFrame) requestAnimationFrame(resetDocScroll);
  }
  function updateHeaderPill() {
    var pill = $('#hPill');
    if (!S.room || !S.room.start_date) { pill.textContent = 'D-day'; return; }
    var d = dayDiff(S.room.start_date, todayStr());
    if (d == null) { pill.textContent = 'D-day'; return; }
    var n = d + 1;
    pill.textContent = 'D+' + n;
  }

  /* ══════════════ ❄️ 겨울 눈 내림 (v58) ══════════════ */
  /* 「우리」 탭 카드의 ❄️ 눈 칩이나 설정의 스위치로 켜고 끈다.
     · 캔버스 한 장을 #app 안에 깔고 작은 눈송이 30~40개만 천천히 흘린다 (은은하게)
     · pointer-events:none 이라 어떤 터치도 가로채지 않는다 (톡·지도·게임 다 그대로)
     · 켜고 끈 선택은 기기에 남기고, 처음 한 번은 겨울(12·1·2월)에만 조용히 켜 둔다
     · 앱이 뒤로 가면 멈추고 돌아오면 다시 흐른다 (배터리·발열) */
  var SNOW_KEY = 'cd_snow_v58';
  var SNOW = {
    on: false, cv: null, ctx: null, raf: 0, last: 0,
    w: 0, h: 0, dpr: 1, flakes: [], dots: null, flk: null, built: false
  };
  function snowPref() {
    try {
      var v = localStorage.getItem(SNOW_KEY);
      if (v === '1') return true;
      if (v === '0') return false;
    } catch (e) {}
    /* 움직임을 줄여 달라는 설정이면 켜지 않는다 */
    if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return false;
    var m = new Date().getMonth() + 1;
    return m === 12 || m <= 2;
  }
  function snowSave(on) { try { localStorage.setItem(SNOW_KEY, on ? '1' : '0'); } catch (e) {} }
  /* 눈송이 그림은 64px 스프라이트로 한 번만 그려 두고 크기만 바꿔 찍는다 (매 프레임 그라데이션 금지) */
  function snowSprite(kind) {
    var sp = document.createElement('canvas');
    sp.width = sp.height = 64;
    var c = sp.getContext('2d');
    if (!c) return sp;
    if (kind === 0) {
      var g = c.createRadialGradient(32, 32, 0, 32, 32, 31);
      g.addColorStop(0, 'rgba(255,255,255,0.95)');
      g.addColorStop(0.36, 'rgba(232,242,255,0.72)');
      g.addColorStop(0.62, 'rgba(176,204,238,0.42)');
      g.addColorStop(1, 'rgba(176,204,238,0)');
      c.fillStyle = g;
      c.beginPath(); c.arc(32, 32, 31, 0, 6.2832); c.fill();
    } else {
      /* 흰 살 + 옅은 파란 테두리 — 흰 배경에서도 핑크 카드 위에서도 보인다 */
      var i, a;
      c.lineCap = 'round';
      for (var pass = 0; pass < 2; pass++) {
        c.strokeStyle = pass ? 'rgba(255,255,255,0.95)' : 'rgba(150,186,230,0.5)';
        c.lineWidth = pass ? 2.6 : 5.4;
        for (i = 0; i < 3; i++) {
          a = Math.PI * i / 3;
          c.beginPath();
          c.moveTo(32 - Math.cos(a) * 26, 32 - Math.sin(a) * 26);
          c.lineTo(32 + Math.cos(a) * 26, 32 + Math.sin(a) * 26);
          c.stroke();
        }
      }
      c.fillStyle = 'rgba(255,255,255,0.98)';
      c.beginPath(); c.arc(32, 32, 5.5, 0, 6.2832); c.fill();
    }
    return sp;
  }
  function snowFlake(w, h, scatter) {
    var kind = Math.random() < 0.2 ? 1 : 0;
    return {
      kind: kind,
      x: Math.random() * w,
      y: scatter ? Math.random() * h : -14 - Math.random() * 70,
      r: kind ? 2.1 + Math.random() * 1.5 : 1.0 + Math.random() * 1.6,
      vy: 9 + Math.random() * 14,                 /* 아주 천천히 */
      vx: -5 + Math.random() * 10,
      sway: 3 + Math.random() * 7,
      ph: Math.random() * 6.2832,
      sw: 0.5 + Math.random() * 0.9,
      a: 0.26 + Math.random() * 0.38,
      rot: Math.random() * 6.2832,
      spin: (Math.random() < 0.5 ? -1 : 1) * (0.25 + Math.random() * 0.6)
    };
  }
  function snowBuild() {
    var n = Math.max(16, Math.min(44, Math.round(SNOW.w * SNOW.h / 9000)));
    var arr = [];
    for (var i = 0; i < n; i++) arr.push(snowFlake(SNOW.w, SNOW.h, true));
    SNOW.flakes = arr;
  }
  function snowResize() {
    var cv = SNOW.cv;
    if (!cv) return;
    var r = cv.getBoundingClientRect();
    var w = Math.round(r.width || window.innerWidth || 390);
    var h = Math.round(r.height || window.innerHeight || 844);
    var dpr = Math.min(2, window.devicePixelRatio || 1);
    if (w === SNOW.w && h === SNOW.h && dpr === SNOW.dpr && SNOW.ctx) return;
    cv.width = Math.round(w * dpr);
    cv.height = Math.round(h * dpr);
    var ctx = cv.getContext('2d');
    if (!ctx) return;
    if (ctx.setTransform) ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    SNOW.ctx = ctx; SNOW.w = w; SNOW.h = h; SNOW.dpr = dpr;
    if (!SNOW.built) { snowBuild(); SNOW.built = true; }
  }
  function snowFrame(now) {
    SNOW.raf = 0;
    if (!SNOW.on || !SNOW.ctx) return;
    var ctx = SNOW.ctx, w = SNOW.w, h = SNOW.h;
    var dt = SNOW.last ? Math.min(0.05, (now - SNOW.last) / 1000) : 0;
    SNOW.last = now;
    ctx.clearRect(0, 0, w, h);
    for (var i = 0; i < SNOW.flakes.length; i++) {
      var f = SNOW.flakes[i];
      f.ph += f.sw * dt;
      f.y += f.vy * dt;
      f.x += (f.vx + Math.sin(f.ph) * f.sway) * dt;
      f.rot += f.spin * dt;
      if (f.y - 18 > h) {
        var nf = snowFlake(w, h, false);
        nf.x = Math.random() * w;
        SNOW.flakes[i] = nf;
        continue;
      }
      if (f.x < -26) f.x = w + 20; else if (f.x > w + 26) f.x = -20;
      var s = f.r * 6;
      ctx.globalAlpha = f.a;
      if (f.kind) {
        if (ctx.save) {
          ctx.save();
          ctx.translate(f.x, f.y);
          ctx.rotate(f.rot);
          ctx.drawImage(SNOW.flk, -s / 2, -s / 2, s, s);
          ctx.restore();
        } else {
          ctx.drawImage(SNOW.flk, f.x - s / 2, f.y - s / 2, s, s);
        }
      } else {
        ctx.drawImage(SNOW.dots, f.x - s / 2, f.y - s / 2, s, s);
      }
    }
    ctx.globalAlpha = 1;
    if (SNOW.on) SNOW.raf = requestAnimationFrame(snowFrame);
  }
  function snowRun() {
    if (!SNOW.on || SNOW.raf) return;
    SNOW.last = 0;
    SNOW.raf = requestAnimationFrame(snowFrame);
  }
  function snowPause() {
    if (SNOW.raf) { cancelAnimationFrame(SNOW.raf); SNOW.raf = 0; }
    SNOW.last = 0;
    if (SNOW.ctx) SNOW.ctx.clearRect(0, 0, SNOW.w, SNOW.h);
  }
  function snowStart() {
    SNOW.on = true;
    if (!SNOW.cv) {
      var cv = document.createElement('canvas');
      cv.id = 'snow';
      cv.setAttribute('aria-hidden', 'true');
      (document.getElementById('app') || document.body).appendChild(cv);
      SNOW.cv = cv;
    }
    SNOW.cv.hidden = false;
    if (!SNOW.dots) { SNOW.dots = snowSprite(0); SNOW.flk = snowSprite(1); }
    snowResize();
    if (!SNOW.built) { snowBuild(); SNOW.built = true; }
    snowRun();
  }
  function snowStop() {
    SNOW.on = false;
    snowPause();
    if (SNOW.cv) SNOW.cv.hidden = true;
  }
  function snowApply(on) {
    if (on) snowStart(); else snowStop();
    syncSnowUi();
  }
  function snowToggle() {
    var on = !SNOW.on;
    snowSave(on);
    snowApply(on);
    toast(on ? '❄️ 눈이 내려요 — 다시 누르면 그쳐요' : '❄️ 눈을 그쳤어요');
  }
  function syncSnowUi() {
    Array.prototype.forEach.call(document.querySelectorAll('[data-snow]'), function (b) {
      b.classList.toggle('on', SNOW.on);
      b.setAttribute('aria-pressed', SNOW.on ? 'true' : 'false');
    });
    Array.prototype.forEach.call(document.querySelectorAll('.snow-state'), function (l) {
      l.textContent = SNOW.on ? '켜짐' : '꺼짐';
      l.classList.toggle('on', SNOW.on);
    });
  }
  function snowInit() {
    window.addEventListener('resize', function () { if (SNOW.on) snowResize(); }, { passive: true });
    window.addEventListener('orientationchange', function () { if (SNOW.on) setTimeout(snowResize, 300); }, { passive: true });
    document.addEventListener('visibilitychange', function () {
      if (!SNOW.on) return;
      if (document.hidden) snowPause(); else snowRun();
    });
    window.addEventListener('pagehide', function () { if (SNOW.on) snowPause(); });
    window.addEventListener('pageshow', function () { if (SNOW.on) snowRun(); });
    snowApply(snowPref());       /* 저장해 둔 선택(없으면 겨울이면 켜짐) */
  }

  /* ══════════════ 🎄 시즌·기념일 카운트다운 (v58) ══════════════ */
  /* 처음 만난 날의 100·200·300일 같은 기념일, 해마다 돌아오는 시즌(크리스마스·새해…),
     서로의 생일을 한 줄기로 모아 「가장 가까운 하나」를 작은 칩으로 보여 준다. */
  var SEASON_EVENTS = [
    { md: '01-01', em: '🎆', label: '새해 첫날' },
    { md: '02-14', em: '💝', label: '밸런타인데이' },
    { md: '03-14', em: '🍬', label: '화이트데이' },
    { md: '05-05', em: '🎈', label: '어린이날' },
    { md: '11-11', em: '🍫', label: '빼빼로데이' },
    { md: '12-25', em: '🎄', label: '크리스마스' }
  ];
  var DOW_KR = ['일', '월', '화', '수', '목', '금', '토'];
  function seasonLabel(em, label, days) {
    if (days === 0) return em + ' ' + label + ' 오늘!';
    if (days === 1) return em + ' ' + label + ' 내일!';
    return em + ' ' + label + ' D-' + days;
  }
  function upcomingEvents() {
    var t = todayStr(), y = Number(t.slice(0, 4)), out = [];
    SEASON_EVENTS.forEach(function (e) {
      var date = y + '-' + e.md;
      if (date < t) date = (y + 1) + '-' + e.md;
      var d = dayDiff(t, date);
      if (d == null) return;
      out.push({ em: e.em, label: e.label, date: date, days: d, kind: 'season' });
    });
    if (S.room && S.room.start_date) {
      var n = (dayDiff(S.room.start_date, t) || 0) + 1;
      MILESTONES.forEach(function (m) {
        if (m.n < n) return;
        out.push({ em: '🎉', label: m.label, date: addDays(S.room.start_date, m.n - 1), days: m.n - n, kind: 'milestone' });
      });
    }
    ['a', 'b'].forEach(function (side) {
      var b = birthOf(side);
      if (!b) return;
      var nb = nextBirthday(b);
      if (!nb) return;
      out.push({ em: '🎂', label: nameOf(side) + ' 생일', date: nb.date, days: nb.days, kind: 'bday' });
    });
    out.sort(function (p, q) {
      if (p.days !== q.days) return p.days - q.days;
      if (p.kind !== q.kind) return p.kind === 'season' ? -1 : 1;
      return 0;
    });
    return out;
  }
  function seasonBadge() {
    var ev = upcomingEvents()[0];
    if (!ev) return null;
    var b = el('button', 'bday-chip season-chip' + (ev.days === 0 ? ' today' : ''));
    b.type = 'button';
    b.id = 'seasonChip';
    b.setAttribute('aria-label', '다가오는 시즌·기념일 보기');
    b.appendChild(el('b', null, seasonLabel(ev.em, ev.label, ev.days)));
    b.addEventListener('click', openSeasonSheet);
    return b;
  }
  function snowChip() {
    var b = el('button', 'bday-chip snow-chip' + (SNOW.on ? ' on' : ''));
    b.type = 'button';
    b.id = 'snowChip';
    b.setAttribute('data-snow', '1');
    b.setAttribute('aria-pressed', SNOW.on ? 'true' : 'false');
    b.setAttribute('aria-label', '겨울 눈 내리기');
    b.appendChild(el('span', 'sn-em', '❄️'));
    b.appendChild(el('span', 'sn-lb', '눈'));
    b.addEventListener('click', snowToggle);
    return b;
  }
  function seasonDateText(date) {
    var d = parseYMD(date);
    if (!d) return date || '';
    return (d.getMonth() + 1) + '.' + pad2(d.getDate()) + ' (' + DOW_KR[d.getDay()] + ')';
  }
  function openSeasonSheet() {
    var body = $('#sheetBody');
    body.textContent = '';
    body.appendChild(el('h3', null, '🎄 다가오는 시즌 · 기념일'));
    var list = el('ul', 'bucket-list season-list');
    upcomingEvents().slice(0, 6).forEach(function (ev) {
      var li = el('li', 'bucket-item');
      li.appendChild(el('span', 'sd-em', ev.em));
      li.appendChild(el('span', 't', ev.label + ' · ' + seasonDateText(ev.date)));
      var right = el('span', 'sd-d' + (ev.days <= 1 ? ' soon' : ''),
        ev.days === 0 ? '오늘!' : (ev.days === 1 ? '내일' : 'D-' + ev.days));
      li.appendChild(right);
      list.appendChild(li);
    });
    body.appendChild(list);
    var note = el('p', null, '처음 만난 날 기준 기념일과, 해마다 돌아오는 시즌·생일을 가까운 순서로 모았어요.');
    note.style.cssText = 'font-size:11.5px;color:#8d97a3;line-height:1.45;margin:10px 2px 4px';
    body.appendChild(note);
    openSheet();
  }

  /* ══════════════ 렌더: 전체 ══════════════ */
  function renderAll() {
    updateFeedFilterLabels();
    renderHome(); renderChat(false); renderFeed(); renderDiary(); renderDiaryTab(); renderCycle(); renderMap();
    $('#hEmoji').textContent = S.tab === 'home' ? (emojiOf('a') + emojiOf('b')) : (TAB_META[S.tab] || TAB_META.home).em;
    $('#hTitle').textContent = S.tab === 'chat' ? (nameOf(partnerSide()) + '와의 톡') : (TAB_META[S.tab] || TAB_META.home).title;
    updateHeaderPill();
    /* 입장 화면이 열려 있을 때만(방 밖) 두 사람 이름을 그대로 — 안에 있을 때는 가려져 있다 */
    if (!$('#gate').hidden && S.room) renderGateRoles(S.room, GATE.roleChosen);
  }

  /* ══════════════ ☀️ 우리 동네 실시간 날씨 (v42 · Open-Meteo 무료 API) ══════════════ */
  /* 설정에서 고른 두 사람의 동네(korea-map.js 도시 id)를 위·경도로 바꿔
     현재 기온 · 오늘 최저/최고 · 강수확률을 받아 온다.
     · 앱을 열거나 「우리」 탭으로 올 때, 15분이 지났을 때, 🔄 를 눌렀을 때 최신화
     · 네트워크가 없어도 마지막으로 받은 값을 기기에 남겨 카드가 비지 않게 한다 */
  var WX_TTL = 15 * 60 * 1000;
  var WX_STORE = 'cd_wx_v42';
  var WX = { a: null, b: null, at: 0, key: '~', busy: false, err: '' };
  var WX_CODE = {
    0: ['☀️', '맑음'], 1: ['🌤️', '대체로 맑음'], 2: ['⛅', '구름 조금'], 3: ['☁️', '흐림'],
    45: ['🌫️', '안개'], 48: ['🌫️', '안개'],
    51: ['🌦️', '약한 이슬비'], 53: ['🌦️', '이슬비'], 55: ['🌧️', '센 이슬비'],
    56: ['🌧️', '어는 이슬비'], 57: ['🌧️', '어는 이슬비'],
    61: ['🌦️', '약한 비'], 63: ['🌧️', '비'], 65: ['🌧️', '강한 비'],
    66: ['🌧️', '어는 비'], 67: ['🌧️', '어는 비'],
    71: ['🌨️', '약한 눈'], 73: ['🌨️', '눈'], 75: ['🌨️', '많은 눈'], 77: ['🌨️', '싸락눈'],
    80: ['🌦️', '약한 소나기'], 81: ['🌧️', '소나기'], 82: ['⛈️', '센 소나기'],
    85: ['🌨️', '눈 소나기'], 86: ['🌨️', '센 눈 소나기'],
    95: ['⛈️', '천둥번개'], 96: ['⛈️', '천둥번개·우박'], 99: ['⛈️', '천둥번개·우박']
  };
  /* 시·도 순서 — 설정 드롭다운 묶음 순서 */
  var WX_PROV_ORDER = ['11', '21', '22', '23', '24', '25', '26', '29', '31', '32', '33', '34', '35', '36', '37', '38', '39'];

  function wxCity(id) {
    if (!id || !window.KOREA_MAP || !KOREA_MAP.cities) return null;
    for (var i = 0; i < KOREA_MAP.cities.length; i++) {
      if (KOREA_MAP.cities[i].id === id) return KOREA_MAP.cities[i];
    }
    return null;
  }
  function wxRegionId(side) {
    if (!S.room) return '';
    return String((side === 'b' ? S.room.region_b : S.room.region_a) || '');
  }
  function wxRegion(side) { return wxCity(wxRegionId(side)); }
  function wxKey() { return [S.code || '', wxRegionId('a'), wxRegionId('b')].join('|'); }
  function wxInfo(code) {
    var v = WX_CODE[Number(code)];
    return v ? { em: v[0], tx: v[1] } : { em: '🌡️', tx: '날씨' };
  }
  function wxStamp(ms) {
    if (!ms) return '';
    var d = new Date(ms);
    return pad2(d.getHours()) + ':' + pad2(d.getMinutes());
  }
  function wxLoadCache() {
    try {
      var j = JSON.parse(localStorage.getItem(WX_STORE) || 'null');
      if (!j || j.key !== wxKey()) return;
      WX.a = j.a || null; WX.b = j.b || null; WX.at = Number(j.at) || 0; WX.key = j.key;
    } catch (e) {}
  }
  function wxSaveCache() {
    try {
      localStorage.setItem(WX_STORE, JSON.stringify({ key: WX.key, at: WX.at, a: WX.a, b: WX.b }));
    } catch (e) {}
  }
  /* 동네 선택 드롭다운 — 시·도별로 묶고, 광역시처럼 도시가 하나뿐이면 바로 넣는다 */
  function wxSelect(current) {
    var sel = document.createElement('select');
    sel.className = 'wx-sel';
    var none = document.createElement('option');
    none.value = '';
    none.textContent = '동네를 골라 주세요';
    sel.appendChild(none);
    if (!window.KOREA_MAP) return sel;
    var provs = {};
    (KOREA_MAP.provinces || []).forEach(function (p) { provs[p.code] = p; });
    WX_PROV_ORDER.forEach(function (code) {
      var p = provs[code];
      if (!p) return;
      var list = (KOREA_MAP.cities || []).filter(function (c) { return c.prov === code; });
      if (!list.length) return;
      var addOpt = function (parent, c) {
        var o = document.createElement('option');
        o.value = c.id;
        o.textContent = '📍 ' + c.name;
        if (c.id === current) o.selected = true;
        parent.appendChild(o);
      };
      if (list.length === 1 && list[0].name === p.short) {
        addOpt(sel, list[0]);
        return;
      }
      var g = document.createElement('optgroup');
      g.label = p.name;
      list.forEach(function (c) { addOpt(g, c); });
      sel.appendChild(g);
    });
    return sel;
  }

  async function wxFetch() {
    var ra = wxRegion('a'), rb = wxRegion('b');
    if (!ra && !rb) return;
    var key = wxKey();
    var lats = [], lngs = [], sides = [];
    if (ra) { lats.push(ra.lat); lngs.push(ra.lng); sides.push('a'); }
    if (rb) { lats.push(rb.lat); lngs.push(rb.lng); sides.push('b'); }
    WX.busy = true; WX.err = '';
    renderWeather();
    try {
      var url = 'https://api.open-meteo.com/v1/forecast?latitude=' + lats.join(',') +
        '&longitude=' + lngs.join(',') +
        '&current=temperature_2m,weather_code' +
        '&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max' +
        '&timezone=Asia%2FSeoul&forecast_days=1';
      var res = await fetch(url, { cache: 'no-store' });
      if (!res.ok) throw new Error('HTTP ' + res.status);
      var j = await res.json();
      var arr = Array.isArray(j) ? j : [j];
      var got = { a: null, b: null };
      sides.forEach(function (side, idx) {
        var d = arr[idx];
        if (!d || !d.current || !d.daily || d.current.temperature_2m == null) return;
        got[side] = {
          temp: Math.round(Number(d.current.temperature_2m)),
          code: Number(d.current.weather_code),
          min: Math.round(Number(d.daily.temperature_2m_min[0])),
          max: Math.round(Number(d.daily.temperature_2m_max[0])),
          pop: d.daily.precipitation_probability_max[0] == null ? null : Math.round(Number(d.daily.precipitation_probability_max[0])),
          time: d.current.time || ''
        };
      });
      if (!got.a && !got.b) throw new Error('empty');
      WX.a = got.a; WX.b = got.b; WX.key = key; WX.at = Date.now();
      wxSaveCache();
    } catch (e) {
      /* 실패해도 직전 값을 그대로 두고 안내만 남긴다 */
      WX.err = (navigator.onLine === false) ? '인터넷이 끊겨 있어요' : '날씨를 못 불러왔어요';
    }
    WX.busy = false;
    if (WX.key === key) WX.key = key;
    renderWeather();
  }
  /* force=true 면 15분이 안 지났어도 다시 받는다 */
  function wxSync(force) {
    var has = !!(wxRegion('a') || wxRegion('b'));
    if (!has) {
      WX.a = null; WX.b = null; WX.at = 0; WX.err = ''; WX.key = wxKey();
      renderWeather();
      return;
    }
    if (!WX.busy && WX.key !== wxKey()) wxLoadCache();
    if (WX.key !== wxKey()) { WX.a = null; WX.b = null; WX.at = 0; WX.err = ''; WX.key = wxKey(); }
    if (WX.busy) { renderWeather(); return; }
    if (force || !WX.at || (Date.now() - WX.at) > WX_TTL) { wxFetch(); return; }
    renderWeather();
  }
  function renderWeather() {
    var host = $('#weatherCard');
    if (!host) return;
    host.textContent = '';
    var cityA = wxRegion('a'), cityB = wxRegion('b');
    var box = el('div', 'wx-card');

    var head = el('div', 'wx-head');
    head.appendChild(el('b', null, '☀️ 오늘 우리 동네 날씨'));
    var fresh = el('button', 'wx-fresh' + (WX.busy ? ' on' : ''), WX.busy ? '⏳ 최신화 중' : '🔄 새로고침');
    fresh.type = 'button';
    fresh.addEventListener('click', function () { if (!WX.busy) wxSync(true); });
    head.appendChild(fresh);
    box.appendChild(head);

    if (!cityA && !cityB) {
      var tip = el('button', 'wx-empty');
      tip.type = 'button';
      tip.appendChild(el('b', null, '📍 동네 설정하기'));
      tip.appendChild(el('span', null, '설정에서 두 사람 동네를 고르면 지금 기온·최저/최고·강수확률이 여기 바로 뜨지'));
      tip.addEventListener('click', openSettings);
      box.appendChild(tip);
    } else {
      [['a', cityA], ['b', cityB]].forEach(function (pair) {
        var side = pair[0], city = pair[1];
        var data = (WX.key === wxKey()) ? (side === 'b' ? WX.b : WX.a) : null;
        var row = el('div', 'wx-row' + (city ? '' : ' unset'));
        row.appendChild(el('span', 'wx-em', emojiOf(side)));
        var who = el('div', 'wx-who');
        who.appendChild(el('b', null, nameOf(side)));
        who.appendChild(el('span', null, city ? city.name : '동네 미설정'));
        row.appendChild(who);
        if (!city) {
          var set = el('button', 'wx-set', '📍 동네 설정하기');
          set.type = 'button';
          set.addEventListener('click', openSettings);
          row.appendChild(set);
          box.appendChild(row);
          return;
        }
        if (!data) {
          row.appendChild(el('span', 'wx-wait', WX.busy ? '불러오는 중…' : '—'));
          box.appendChild(row);
          return;
        }
        var info = wxInfo(data.code);
        var main = el('div', 'wx-main');
        main.appendChild(el('b', null, data.temp + '°'));
        main.appendChild(el('span', 'wx-ico', info.em));
        main.appendChild(el('span', 'wx-tx', info.tx));
        row.appendChild(main);
        var meta = el('div', 'wx-meta');
        meta.appendChild(el('span', null, '최저 ' + data.min + '° · 최고 ' + data.max + '°'));
        if (data.pop != null) meta.appendChild(el('span', 'wx-pop', '☔ ' + data.pop + '%'));
        row.appendChild(meta);
        box.appendChild(row);
      });
    }

    var foot = el('div', 'wx-foot');
    var line;
    if (WX.err) line = '⚠️ ' + WX.err + ' · 잠시 뒤 🔄 로 다시 시도해 줘';
    else if (!cityA && !cityB) line = '동네를 고르면 바로 떠요 · 설정 ⚙️ 에서 바꿀 수 있어요';
    else if (WX.at) line = '기준 ' + wxStamp(WX.at) + ' · 15분마다 자동 최신화';
    else line = '실시간 날씨를 준비하고 있어요';
    foot.appendChild(el('span', null, line));
    box.appendChild(foot);
    host.appendChild(box);
  }

  /* ══════════════ 홈 ══════════════ */
  function renderHome() {
    var card = $('#ddayCard');
    card.textContent = '';
    var box = el('div', 'dday-card');

    var names = el('div', 'names');
    names.appendChild(el('span', null, nickLine('a')));
    names.appendChild(el('span', null, '·'));
    names.appendChild(el('span', null, nickLine('b')));
    box.appendChild(names);

    /* 🎄 가장 가까운 시즌·기념일 D-day + 🎂 생일 + ❄️ 눈 토글 (v58) — 카드 안 작은 칩 한 줄 */
    var chips = el('div', 'bdays');
    var sb = seasonBadge();
    if (sb) chips.appendChild(sb);
    birthdayChipEls().forEach(function (c) { chips.appendChild(c); });
    chips.appendChild(snowChip());

    if (S.room && S.room.start_date) {
      var d = dayDiff(S.room.start_date, todayStr());
      var n = (d == null ? 0 : d + 1);
      var big = el('div', 'big');
      big.appendChild(el('b', null, n + '일'));
      big.appendChild(el('span', null, '째 함께하는 중'));
      box.appendChild(big);
      box.appendChild(el('div', 'cap', '처음 만난 날 ' + S.room.start_date.replace(/-/g, '.') + ' · D+' + n));
      box.appendChild(chips);
      var eb = el('button', 'edit', '✏️ 처음 만난 날 바꾸기');
      eb.type = 'button';
      eb.addEventListener('click', openSettings);
      box.appendChild(eb);
    } else {
      var big2 = el('div', 'big');
      big2.appendChild(el('b', null, 'D-day'));
      big2.appendChild(el('span', null, '를 채워볼까요?'));
      box.appendChild(big2);
      box.appendChild(el('div', 'cap', '우리가 처음 만난 날을 알려주면 함께한 날을 세어줄게요'));
      box.appendChild(chips);
      var eb2 = el('button', 'edit', '📅 처음 만난 날 정하기');
      eb2.type = 'button';
      eb2.addEventListener('click', openSettings);
      box.appendChild(eb2);
    }
    card.appendChild(box);

    $('#stMsgs').textContent = String(S.msgs.length);
    $('#stPhotos').textContent = String(S.feed.length);
    var visited = S.mapRows.filter(function (r) { return r.visited; });
    $('#stCities').textContent = String(visited.length);

    renderBucket();
    renderMilestones();
    renderFortune();
    renderGameCard();
    renderAnalyzeCard();
    wxSync(false);          /* ☀️ 동네 날씨 — 처음·15분 경과·동네 변경 때만 실제로 받아 온다 */
    updateHeaderPill();
    updateChatBadge();
  }

  function renderBucket() {
    var list = $('#bucketList');
    list.textContent = '';
    var done = S.bucket.filter(function (b) { return b.done; }).length;
    $('#bucketMore').textContent = S.bucket.length ? done + ' / ' + S.bucket.length + ' 완료' : '';
    if (!S.bucket.length) {
      list.appendChild(el('li', 'empty', '아직 비어 있어요. 둘이서 꼭 해보고 싶은 걸 적어봐요 ✍️'));
      return;
    }
    S.bucket.forEach(function (b) {
      var li = el('li', 'bucket-item' + (b.done ? ' done' : ''));
      var chk = el('button', 'chk', b.done ? '✓' : '');
      chk.type = 'button';
      chk.setAttribute('aria-label', '완료 표시');
      chk.addEventListener('click', function () { toggleBucket(b); });
      var t = el('span', 't', b.title);
      t.addEventListener('click', function () { toggleBucket(b); });
      var del = el('button', 'del', '✕');
      del.type = 'button';
      del.setAttribute('aria-label', '삭제');
      del.addEventListener('click', function () { deleteBucket(b); });
      li.appendChild(chk); li.appendChild(t); li.appendChild(del);
      list.appendChild(li);
    });
  }

  var MILESTONES = [
    { n: 100, label: '100일' }, { n: 200, label: '200일' }, { n: 300, label: '300일' },
    { n: 365, label: '1주년' }, { n: 500, label: '500일' }, { n: 730, label: '2주년' },
    { n: 1000, label: '1000일' }, { n: 1095, label: '3주년' }, { n: 1825, label: '5주년' }
  ];
  function renderMilestones() {
    var list = $('#milestoneList');
    list.textContent = '';
    if (!S.room || !S.room.start_date) {
      list.appendChild(el('li', 'empty', '처음 만난 날을 정하면 기념일을 세어드려요'));
      return;
    }
    var n = (dayDiff(S.room.start_date, todayStr()) || 0) + 1;
    var upcoming = MILESTONES.filter(function (m) { return m.n >= n; }).slice(0, 3);
    if (!upcoming.length) { list.appendChild(el('li', 'empty', '다음 기념일을 준비 중이에요')); return; }
    upcoming.forEach(function (m) {
      var left = m.n - n;
      var date = addDays(S.room.start_date, m.n - 1);
      var li = el('li', 'bucket-item');
      li.appendChild(el('span', 'chk', '🎉'));
      var t = el('span', 't', m.label + ' · ' + date.replace(/-/g, '.'));
      li.appendChild(t);
      li.appendChild(el('span', 'del', left === 0 ? '오늘!' : left + '일 남음'));
      list.appendChild(li);
    });
  }

  /* ══════════════ 톡 ══════════════ */
  function renderChat(scroll) {
    var list = $('#chatList');
    closeReactionBar();
    list.textContent = '';
    if (!S.msgs.length) {
      list.appendChild(el('div', 'empty', '첫 톡을 보내보세요 💌'));
    }
    var last = '';
    S.msgs.forEach(function (m, i) {
      var k = dayKey(m.created_at);
      var newDay = k !== last;
      if (newDay) {
        var sep = el('div', 'day-sep');
        sep.appendChild(el('span', null, dayLabel(m.created_at)));
        list.appendChild(sep);
        last = k;
      }
      /* 같은 사람이 10분 안에 이어서 보낸 톡은 한 묶음 → 이름과 시간을 한 번만 찍는다 */
      var prev = newDay ? null : S.msgs[i - 1];
      var next = S.msgs[i + 1];
      var same = !!prev && prev.sender === m.sender && inSameTalkGroup(prev, m);
      var tail = !next || next.sender !== m.sender ||
        dayKey(next.created_at) !== k || !inSameTalkGroup(m, next);
      list.appendChild(msgNode(m, { same: same, tail: tail }));
    });
    updateReadMarks();
    if (scroll) scrollChatBottom();
  }
  function inSameTalkGroup(a, b) {
    var ta = new Date(a.created_at).getTime(), tb = new Date(b.created_at).getTime();
    if (!isFinite(ta) || !isFinite(tb)) return true;
    return Math.abs(tb - ta) <= 10 * 60 * 1000;
  }
  function scrollChatBottom() {
    var sc = $('#chatScroll');
    if (sc) sc.scrollTop = sc.scrollHeight + 200;
  }

  /* ══════════════ 톡 입력창 · 키보드 ══════════════ */
  /* 아이폰은 키보드가 올라와도 레이아웃 높이가 그대로여서 입력창이 키보드에 가린다.
     visualViewport 높이를 #app 높이로 써서 입력창을 키보드 바로 위에 붙이고,
     그동안은 하단 탭바(.nav)를 감춰 톡 화면이 키보드 위를 꽉 쓰게 한다.

     v36 — 키보드가 올라오는 도중에 잰 값이 그대로 굳어서 입력창이 키보드 위로 120~150px
     붕 뜨던 문제를 고쳤다. 예전에는 vv.offsetTop 을 --app-top 으로, vv.height 를 --app-h 로
     넣었는데, 애니메이션 중간 프레임에서 잰 두 값이 함께 틀어지면 앱이 위로 밀리고
     아래가 비어 버렸다. 이제는
       · top 은 늘 0 (문서 스크롤을 계속 0 으로 되돌린다)
       · 높이는 "재기 → 실제로 그려진 입력창 아랫끝을 다시 재서 어긋난 만큼 보정"하는 닫힌 고리
       · focus 뒤 0·50·120·220·350·500·700ms 에 한 번씩 다시 맞춰 애니메이션이 끝난 뒤 값을 잡는다 */
  var kbOpen = false, kbBase = 0, kbFix = 0, kbTop = 0, kbSeen = -1;
  var kbTimers = [];
  function kbTyping() {
    var a = document.activeElement;
    if (!a) return false;
    if (a.id === 'chatInput') return true;
    if (a.id === 'bmChatInput') return true;   /* v74 — 부루마불 톡 입력창 */
    /* 시트 안 입력창(톡 수정, 이름 쓰기 등)에 커서가 있을 때도 같은 처리를 해서
       시트가 키보드 뒤로 숨거나 화면 중간을 막지 않게 한다. */
    if (!/^(INPUT|TEXTAREA)$/.test(a.tagName)) return false;
    var sh = $('#sheet');
    return !!(sh && sh.classList.contains('on') && sh.contains(a));
  }
  /* iOS 가 키보드를 닫은 뒤·홈으로 나갔다 돌아온 뒤에도 문서를 위로 밀어 올린 상태를 남기는
     일이 있다 — 상단 헤더가 화면 밖으로 잘리고 탭바 아래에 흰 여백이 남는 원인이라,
     화면이 바뀔 때마다 문서 스크롤을 확실히 0 으로 되돌린다. */
  function resetDocScroll() {
    try {
      if ((window.pageYOffset || 0) !== 0 || (window.scrollY || 0) !== 0) window.scrollTo(0, 0);
      if (document.documentElement && document.documentElement.scrollTop) document.documentElement.scrollTop = 0;
      if (document.body && document.body.scrollTop) document.body.scrollTop = 0;
      /* v74 — iOS 가 입력창 포커스 때 #app(overflow:hidden)을 밀어 올리는 경우까지 되돌린다 */
      var appEl = document.getElementById('app');
      if (appEl && appEl.scrollTop) appEl.scrollTop = 0;
    } catch (e) {}
  }
  /* 키보드 위로 보이는 화면 높이 (visualViewport 가 없으면 window 기준) */
  function kbVisible() {
    var vv = window.visualViewport;
    return Math.round((vv ? vv.height : window.innerHeight) || 0);
  }
  function kbApplyHeight() {
    var root = document.documentElement;
    if (!kbOpen) {
      root.style.removeProperty('--app-h');
      root.style.removeProperty('--sheet-max');
      return;
    }
    var h = Math.max(200, Math.round(kbBase + kbFix));
    root.style.setProperty('--app-h', h + 'px');
    /* 시트는 키보드 위 보이는 높이 안에서만 — visualViewport.height - 20px */
    root.style.setProperty('--sheet-max', Math.max(200, Math.round(kbVisible() - 20)) + 'px');
  }
  function kbApplyTop() {
    var root = document.documentElement;
    if (!kbOpen || !kbTop) { root.style.removeProperty('--app-top'); return; }
    root.style.setProperty('--app-top', Math.round(kbTop) + 'px');
  }
  /* 실제로 그려진 입력창 아랫끝을 키보드 위 끝에 맞춘다.
     높이를 재는 값이 어떤 이유로 틀어져도(중간 프레임 측정·안드로이드 리사이즈 등)
     이 보정이 마지막에 입력창을 키보드에 딱 붙인다.
     기준은 "보이는 화면의 위 끝(vv.offsetTop) + 키보드 위까지의 높이(vv.height)". */
  function kbFixInput() {
    var bar = $('.chat-input');
    if (!bar) return;
    /* v74 — 부루마불 톡 입력줄: 톡 탭이 열려 있지 않아도 이 줄의 아랫끝을 키보드 위에 맞춘다 */
    var actNow = document.activeElement;
    if (actNow && actNow.id === 'bmChatInput') {
      var row = actNow.closest ? actNow.closest('.bm-cs-inrow') : null;
      if (!row) return;
      var rf = row.getBoundingClientRect();
      if (!rf.height) return;
      for (var k = 0; k < 4; k++) {
        var vvk = window.visualViewport;
        var wantK = Math.round(((vvk && vvk.offsetTop) || 0) + kbVisible());
        var botK = Math.round(row.getBoundingClientRect().bottom);
        var gapK = Math.round(botK - wantK);
        if (!isFinite(gapK) || !wantK) return;
        if (Math.abs(gapK) < 2) return;
        if (Math.abs(gapK) > 420) return;
        kbFix = Math.max(-420, Math.min(420, kbFix - gapK));
        kbApplyHeight();
      }
      return;
    }
    /* ✨ v57 — 맞춤법 칩이 입력줄 아래에 떠 있으면 칩의 아랫끝이 키보드에 닿아야 한다.
       입력창을 기준으로 잡으면 칩 높이만큼 앱이 길어져 칩이 키보드 밑으로 사라진다. */
    var chip = $('#spellChip');
    if (chip && !chip.hidden && chip.getBoundingClientRect().height) bar = chip;
    /* 톡 화면이 화면에 떠 있을 때만 의미가 있다 — 다른 탭에서는 톡 입력창이 숨겨져
       getBoundingClientRect 가 0 이라 이 보정이 앱 높이를 망가뜨렸다 (v40 iOS 시트 버그). */
    var chatView = $('#v-chat');
    if (chatView && !chatView.classList.contains('on')) return;
    var act = document.activeElement;
    var shNow = $('#sheet');
    if (act && shNow && shNow.classList.contains('on') && shNow.contains(act)) return;
    var first = bar.getBoundingClientRect();
    if (!first.height) return;
    for (var i = 0; i < 4; i++) {
      var vv = window.visualViewport;
      var want = Math.round(((vv && vv.offsetTop) || 0) + kbVisible());
      var bottom = Math.round(bar.getBoundingClientRect().bottom);
      var gap = Math.round(bottom - want);
      if (!isFinite(gap) || !want) return;
      if (Math.abs(gap) < 2) return;
      if (Math.abs(gap) > 420) return;      /* 말이 안 되는 값은 버린다 */
      kbFix = Math.max(-420, Math.min(420, kbFix - gap));
      kbApplyHeight();
    }
  }
  /* 시트(설정·약속·일기 등)의 아랫변이 키보드 위 끝에 오도록 앱 높이를 닫힌 고리로 보정한다 */
  function kbFixSheet() {
    var sh = $('#sheet');
    if (!sh || !sheetOpenNow()) return;
    if (!sh.getBoundingClientRect().height) return;
    for (var i = 0; i < 4; i++) {
      var vv = window.visualViewport;
      var want = Math.round(((vv && vv.offsetTop) || 0) + kbVisible());
      var bottom = Math.round(sh.getBoundingClientRect().bottom);
      if (!isFinite(bottom) || !want) return;
      var gap = Math.round(bottom - want);
      if (Math.abs(gap) < 2) return;
      if (Math.abs(gap) > 520) return;
      kbFix = Math.max(-520, Math.min(520, kbFix - gap));
      kbApplyHeight();
    }
  }
  /* 시트 안 입력창이 키보드에 가리지 않게 시트 본문을 그 자리에서 스크롤한다
     (fixed 로 띄워진 시트라 scrollIntoView 가 조상 스크롤을 못 찾는 경우가 있다) */
  function sheetScrollToField(t) {
    var body = $('#sheetBody'), sh = $('#sheet');
    if (!body || !sh || !t || !sheetOpenNow() || !sh.contains(t)) return;
    var br = body.getBoundingClientRect();
    var tr = t.getBoundingClientRect();
    if (!br.height || !tr.height) return;
    var vv = window.visualViewport;
    var kbTop = vv ? (vv.offsetTop + vv.height) : window.innerHeight;
    var visibleBottom = Math.min(br.bottom, kbTop);
    var pad = 16;
    var delta = 0;
    if (tr.bottom > visibleBottom - pad) delta = tr.bottom - (visibleBottom - pad);
    else if (tr.top < br.top + pad) delta = tr.top - (br.top + pad);
    if (delta) {
      /* keep it gentle: one small step, then let the browser keep scrolling if needed */
      body.scrollTop = Math.max(0, body.scrollTop + delta);
    }
  }
  function sheetScrollToFieldSoon() {
    var a = document.activeElement;
    if (!a || !/^(INPUT|TEXTAREA)$/.test(a.tagName)) return;
    sheetScrollToField(a);
  }
  /* 헤더가 화면 위로 잘려 올라갔으면 아래로 되돌린다 (v35 의 --app-top 이 남긴 증상).
     보이는 화면의 위 끝은 vv.offsetTop 이므로 거기에 헤더 위 끝을 맞춘다. */
  function kbFixHeader() {
    var hdr = $('#hdr');
    if (!hdr || hdr.hidden) return;
    var vv = window.visualViewport;
    var want = Math.round((vv && vv.offsetTop) || 0);
    for (var i = 0; i < 3; i++) {
      var top = Math.round(hdr.getBoundingClientRect().top);
      var gap = top - want;
      if (!isFinite(gap)) return;
      if (Math.abs(gap) < 2) return;
      if (Math.abs(gap) > 420) return;
      kbTop -= gap;
      kbApplyTop();
    }
  }
  /* 키보드가 열린 동안의 레이아웃을 한 번 맞춘다 — 여러 번 불려도 안전하다 */
  function applyKeyboardLayout() {
    if (!kbTyping()) { kbSetOpen(false); return; }
    var vv = window.visualViewport;
    /* visualViewport 가 없으면 키보드 높이를 알 수 없으니 탭바만이라도 감춘다 */
    if (!vv) { kbSetOpen(true); return; }
    var usable = kbVisible();
    if (!usable || usable < 200) return;           /* 아직 안 올라왔거나 잰 값이 이상하다 */
    /* v74 — 부루마불 톡 입력창일 때 실제 키보드가 화면을 가리면(아이폰) 이모티콘 판을 접는다.
       데스크톱·키보드 없는 환경에서는 visualViewport 높이가 그대로라 bm-kb 가 붙지 않는다. */
    try {
      var actBm = document.activeElement;
      var realKb = !!(actBm && actBm.id === 'bmChatInput' && (window.innerHeight - usable) > 100);
      document.body.classList.toggle('bm-kb', realKb);
    } catch (e) {}
    /* 잰 높이가 바뀌었으면(=키보드가 아직 움직이는 중) 그 값을 새 기준으로 삼는다 */
    if (usable !== kbSeen) { kbSeen = usable; kbBase = usable; kbFix = 0; }
    if (!kbOpen) { kbTop = 0; kbSetOpen(true); }
    resetDocScroll();
    kbApplyHeight();
    kbFixHeader();
    if (sheetOpenNow()) kbFixSheet();
    kbFixInput();
    kbApplyHeight();
    /* 시트 안 입력창이면 키보드 위로 보이게 본문을 스크롤 */
    if (sheetOpenNow()) sheetScrollToFieldSoon();
  }
  /* 옛 이름 유지 — 다른 곳에서 불러도 같은 일을 한다 */
  function queueKeyboardLayout() { applyKeyboardLayout(); }
  function kbSetOpen(on) {
    var root = document.documentElement, body = document.body;
    if (on === kbOpen) {
      if (!on) { root.style.removeProperty('--app-h'); root.style.removeProperty('--app-top'); root.style.removeProperty('--sheet-max'); body.classList.remove('bm-kb'); fitAppHeight(); }
      return;
    }
    kbOpen = on;
    body.classList.toggle('kb-open', on);
    if (!on) body.classList.remove('bm-kb');   /* v74 — 부루마불 톡 시트: 진짜 키보드가 올라왔을 때만 이모티콘 판을 접는다 */
    /* 키보드가 내려가면 화면 높이·위치를 원래대로 되돌린다 — 예전엔 이 값이 남아
       앱이 화면보다 길어지고 아래에 빈 시트가 비치는 일이 있었다. */
    if (!on) {
      kbSeen = -1; kbBase = 0; kbFix = 0; kbTop = 0;
      root.style.removeProperty('--app-h');
      root.style.removeProperty('--app-top');
      root.style.removeProperty('--sheet-max');
      fitAppHeight();
      resetDocScroll();
      /* iOS 는 키보드가 다 내려온 다음에 문서를 밀어 올린 상태를 남기기도 한다 */
      setTimeout(resetDocScroll, 120);
      setTimeout(resetDocScroll, 360);
    }
  }
  /* 키보드가 올라오는 동안 잰 값은 틀리기 쉽다 — 애니메이션이 끝난 뒤까지 몇 번 더 맞춘다 */
  function kbKick() {
    for (var i = 0; i < kbTimers.length; i++) clearTimeout(kbTimers[i]);
    kbTimers = [];
    var delays = [0, 50, 120, 220, 350, 500, 700];
    for (var j = 0; j < delays.length; j++) {
      kbTimers.push(setTimeout(function () {
        applyKeyboardLayout();
        if (S.tab === 'chat') scrollChatBottom();
      }, delays[j]));
    }
  }
  function setupKeyboardLayout() {
    var inp = $('#chatInput');
    if (!inp || inp.__kbWired) return;
    inp.__kbWired = true;
    inp.addEventListener('focus', function () {
      /* 키보드가 다 올라온 뒤 한 번 더 맞추고, 방금 온 톡까지 보이게 내린다 */
      kbKick();
    });
    inp.addEventListener('blur', function () {
      setTimeout(function () {
        applyKeyboardLayout();
        resetDocScroll();
        if (S.tab === 'chat') scrollChatBottom();
      }, 80);
      /* 키보드가 완전히 내려온 뒤에도 문서가 밀린 채 남는 경우가 있어 한 번 더 맞춘다 */
      setTimeout(resetDocScroll, 320);
    });
    var vv = window.visualViewport;
    if (vv) {
      vv.addEventListener('resize', function () { applyKeyboardLayout(); });
      vv.addEventListener('scroll', function () { applyKeyboardLayout(); });
    }
    window.addEventListener('resize', function () { if (kbTyping()) applyKeyboardLayout(); });
    window.addEventListener('orientationchange', function () { setTimeout(applyKeyboardLayout, 250); });
  }
  /* 화면 높이를 px 로도 잡아 둔다 — iPadOS 15 처럼 100dvh 가 없는 브라우저에서도 화면을 꽉 채우게 */
  function fitAppHeight() {
    if (kbOpen) return;                 /* 키보드 처리 중에는 그쪽 값이 우선 */
    var h = window.innerHeight || 0;
    if (!h || h < 240) return;
    document.documentElement.style.setProperty('--app-h', h + 'px');
    resetDocScroll();                   /* 화면 높이를 다시 잡을 때 밀린 문서 스크롤도 함께 되돌린다 */
  }
  function setupViewportFit() {
    fitAppHeight();
    window.addEventListener('resize', function () { setTimeout(fitAppHeight, 60); });
    window.addEventListener('orientationchange', function () { setTimeout(fitAppHeight, 260); });
    var vv = window.visualViewport;
    if (vv) vv.addEventListener('resize', function () { setTimeout(fitAppHeight, 80); });
    document.addEventListener('visibilitychange', function () {
      if (!document.hidden && !kbOpen) {
        setTimeout(fitAppHeight, 150);
        setTimeout(resetDocScroll, 260);
      }
    });
    /* 홈 화면 앱이 다시 앞으로 나올 때(iOS bfcache 복귀 포함)도 밀린 스크롤을 되돌린다 */
    window.addEventListener('pageshow', function () {
      fitAppHeight();
      setTimeout(resetDocScroll, 120);
    });
    /* 어떤 입력창이든 키보드에 가리지 않게 그 칸을 화면 가운데로 올린다 (아이패드 입장 카드·설정 시트) */
    document.addEventListener('focusin', function (e) {
      var t = e.target;
      if (!t || !/^(INPUT|TEXTAREA)$/.test(t.tagName) || t.type === 'checkbox') return;
      /* 톡 입력창은 applyKeyboardLayout 이 키보드 위에 직접 맞춘다.
         여기서 scrollIntoView 를 부르면 iOS 가 화면을 한 번 더 밀어 올려
         입력창이 키보드 위로 붕 뜨는 원인이 되므로 건너뛴다. */
      if (t.id === 'chatInput' || t.id === 'bmChatInput') return;
      var sh = $('#sheet');
      var inSheet = !!(sh && sh.classList.contains('on') && sh.contains(t));
      var focusScroll = function (smooth) {
        if (!t.isConnected) return;
        try { t.scrollIntoView({ block: 'center', inline: 'nearest', behavior: smooth ? 'smooth' : 'auto' }); } catch (err) {}
        if (inSheet) sheetScrollToField(t);
      };
      /* 키보드가 올라오기 시작하는 150ms, 애니메이션이 끝나는 400ms, 한 번 더 650ms */
      setTimeout(function () { focusScroll(true); }, 150);
      setTimeout(function () { focusScroll(false); }, 400);
      setTimeout(function () { focusScroll(false); }, 650);
    });
  }
  /* 공감 기능을 한 번만 알려주는 힌트 */
  function showReactHint() {
    if (!S.msgs.length) return;
    try {
      if (localStorage.getItem('cd_react_hint') === '1') return;
      localStorage.setItem('cd_react_hint', '1');
    } catch (e) { return; }
    setTimeout(function () { toast('💗 말풍선을 톡 치면 하트로 공감할 수 있어요'); }, 900);
  }
  function msgNode(m, opts) {
    var mine = m.sender === S.me;
    var same = !!(opts && opts.same);
    var tail = !opts || opts.tail !== false;
    var wrap = el('div', 'msg ' + (mine ? 'me' : 'you') + (same ? ' same' : ''));
    wrap.setAttribute('data-mid', String(m.id));
    /* 아바타에는 그 사람의 프로필 사진을 동그랗게 — 내 톡에도 내 사진이 보인다 */
    wrap.appendChild(avatarNode(m.sender));
    var col = el('div', 'col');
    /* 이름표는 양쪽 모두 — 첫 톡에만 (이어지는 톡은 묶음으로) */
    if (!same) col.appendChild(el('div', 'nm', nameOf(m.sender)));
    /* ↩️ 카톡식 인용 — 내가 답장한 원본을 말풍선 위에 회색 박스로 붙인다 */
    var quoted = replyPreview(m);
    if (quoted) col.appendChild(quoteNode(quoted));
    if (m.kind === 'sticker') {
      var b = el('div', 'bubble sticker');
      var svg = (window.STICKER_SVG && Object.prototype.hasOwnProperty.call(window.STICKER_SVG, m.sticker_id))
        ? window.STICKER_SVG[m.sticker_id] : (window.STICKER_SVG ? window.STICKER_SVG.love : '');
      b.innerHTML = svg; /* 신뢰 상수만 */
      attachMsgActions(b, m);
      col.appendChild(b);
    } else if (m.kind === 'photo') {
      var pb = el('div', 'bubble photo');
      var pimg = el('img');
      pimg.src = m.text || '';
      pimg.alt = '보낸 사진';
      pimg.loading = 'lazy';
      pb.appendChild(pimg);
      pb.addEventListener('click', function () {
        if (pb.__suppressClick) return; /* 꾹 눌러 공감 바를 띄운 직후 */
        openMsgPhoto(m);
      });
      attachMsgActions(pb, m, { tap: false }); /* 톡 치면 사진 크게 보기, 꾹 누르면 공감·수정 메뉴 */
      col.appendChild(pb);
    } else {
      var tb = el('div', 'bubble', m.text || '');
      attachMsgActions(tb, m);
      col.appendChild(tb);
    }
    var badges = reactionBadges(m);
    if (badges) col.appendChild(badges);
    if (tail) {
      var tm = el('div', 'tm');
      if (mine) {
        /* 카톡처럼 '1' — 상대가 읽으면 사라진다 */
        var rmk = el('span', 'rmk', '1');
        rmk.setAttribute('data-at', m.created_at || '');
        if (isReadByPartner(m)) rmk.hidden = true;
        tm.appendChild(rmk);
      }
      tm.appendChild(document.createTextNode(timeStr(m.created_at)));
      col.appendChild(tm);
    }
    wrap.appendChild(col);
    return wrap;
  }
  /* 말풍선을 톡 치거나(tap) 꾹 누르면 공감 바를 띄운다. 내 톡이면 바 끝 ⋯ 로 수정·삭제 메뉴.
     v48 — 옆으로 45px 넘게 밀면 카톡처럼 바로 인용 답장이 걸린다(스와이프 답장).
     세로 스크롤·꾹 누르기·톡 치기와 부딪히지 않게 수평 이동이 확실해질 때만 스와이프로 본다. */
  var SWIPE_MAX = 56, SWIPE_GO = 45;
  function attachMsgActions(node, m, opts) {
    var tapPick = !(opts && opts.tap === false);
    var timer = null;
    var fired = false;
    var sw = null;            /* 진행 중인 스와이프 상태(없으면 null) */

    function swGhost(side) {
      var row = node.closest ? node.closest('.msg') : null;
      if (!row) return null;
      var g = el('span', 'swipe-reply', '↩️');
      g.setAttribute('aria-hidden', 'true');
      var rr = row.getBoundingClientRect(), br = node.getBoundingClientRect();
      var top = (br.top - rr.top) + br.height / 2 - 15;
      g.style.top = Math.max(1, top) + 'px';
      if (side === 'left') g.style.left = Math.max(1, br.left - rr.left - 36) + 'px';
      else g.style.right = Math.max(1, rr.right - br.right - 36) + 'px';
      row.appendChild(g);
      void g.offsetWidth;      /* 등장 트랜지션을 위해 한 번 레이아웃을 돌린다 */
      g.classList.add('on');
      return g;
    }
    function swSnapBack() {
      node.style.transition = 'transform .2s cubic-bezier(.2,.75,.3,1)';
      node.style.transform = '';
      setTimeout(function () { node.style.transition = ''; }, 240);
    }
    function swReset(animate) {
      if (!sw) return;
      if (sw.ghost && sw.ghost.parentNode) sw.ghost.parentNode.removeChild(sw.ghost);
      if (animate && sw.h) swSnapBack();
      else { node.style.transition = ''; node.style.transform = ''; }
      sw = null;
    }
    function swStart(x, y) {
      clearTimeout(timer);
      sw = { x: x, y: y, dx: 0, h: false, ready: false, ghost: null };
    }
    function swMove(x, y) {
      if (!sw) return;
      var dx = x - sw.x, dy = y - sw.y;
      sw.dx = dx;
      if (!sw.h) {
        if (Math.abs(dx) < 8 || Math.abs(dx) < Math.abs(dy) * 1.15) return;  /* 세로 스크롤·살짝 움직임은 그대로 */
        sw.h = true;
        clearTimeout(timer);                     /* 꾹 누르기 취소 */
        sw.ghost = swGhost(dx > 0 ? 'left' : 'right');
        node.style.transition = 'none';
      }
      var move = Math.max(-SWIPE_MAX, Math.min(SWIPE_MAX, dx * 0.62));
      node.style.transform = 'translateX(' + move + 'px)';
      var ready = Math.abs(dx) >= SWIPE_GO;
      if (ready !== sw.ready) {
        sw.ready = ready;
        if (sw.ghost) sw.ghost.classList.toggle('ready', ready);
        if (ready) { try { if (navigator.vibrate) navigator.vibrate(10); } catch (e) {} }
      }
    }
    function swEnd() {
      if (!sw) return;
      var go = sw.h && Math.abs(sw.dx) >= SWIPE_GO;
      var wasH = sw.h;
      var target = m;
      swReset(true);
      if (wasH) {
        /* 스와이프 직후의 click 이 공감 바를 또 띄우지 않게 */
        node.__suppressClick = true;
        setTimeout(function () { node.__suppressClick = false; }, go ? 520 : 320);
      }
      if (go) startReply(target);
    }

    node.addEventListener('touchstart', function (e) {
      fired = false;
      var t = e.touches && e.touches[0];
      if (t) swStart(t.clientX, t.clientY);
      else clearTimeout(timer);
      timer = setTimeout(function () {
        if (sw && sw.h) return;                  /* 스와이프 중이면 꾹 누르기는 취소 */
        fired = true;
        node.__suppressClick = true;
        setTimeout(function () { node.__suppressClick = false; }, 700);
        try { if (navigator.vibrate) navigator.vibrate(20); } catch (err) {}
        openReactionBar(node, m);
      }, 420);
    }, { passive: true });
    node.addEventListener('touchmove', function (e) {
      var t = e.touches && e.touches[0];
      if (t) swMove(t.clientX, t.clientY);
      else clearTimeout(timer);
    }, { passive: true });
    node.addEventListener('touchend', function () {
      clearTimeout(timer);
      swEnd();
    });
    node.addEventListener('touchcancel', function () {
      clearTimeout(timer);
      swReset(true);
    });
    /* PC 브라우저에서는 마우스로 끌어도 같은 스와이프가 되게(터치는 touch 이벤트만 쓴다) */
    node.addEventListener('pointerdown', function (e) {
      if (e.pointerType !== 'mouse') return;
      fired = false;
      swStart(e.clientX, e.clientY);
    });
    node.addEventListener('pointermove', function (e) {
      if (e.pointerType !== 'mouse') return;
      if (!sw || !e.buttons) return;
      swMove(e.clientX, e.clientY);
    });
    node.addEventListener('pointerup', function (e) {
      if (e.pointerType !== 'mouse') return;
      swEnd();
    });
    node.addEventListener('pointercancel', function (e) {
      if (e.pointerType !== 'mouse') return;
      swReset(true);
    });
    node.addEventListener('contextmenu', function (e) {
      e.preventDefault();
      clearTimeout(timer);
      swReset(true);
      openReactionBar(node, m);
    });
    node.addEventListener('click', function () {
      if (node.__suppressClick) { node.__suppressClick = false; fired = false; return; }
      if (fired) { fired = false; return; }
      if (!tapPick) return;
      openReactionBar(node, m);
    });
  }

  /* ── ↩️ 카톡식 답장 (v40) ──
     말풍선을 420ms 꾹 누르거나 내 톡의 ⋯ 메뉴에서 「답장」을 고르면,
     입력창 위에 인용 프리뷰가 뜨고 보낼 때 reply_to {id, sender, text} 가 함께 저장된다.
     답장 말풍선 위에는 원본을 회색 박스로 붙여 카톡처럼 맥락을 바로 보여 준다. */
  function replyRaw(m) {
    var r = m && m.reply_to;
    if (typeof r === 'string') { try { r = JSON.parse(r); } catch (e) { r = null; } }
    if (!r || typeof r !== 'object' || Array.isArray(r)) return null;
    if (r.id == null && !r.text) return null;
    return r;
  }
  function snapText(m) {
    if (!m) return '';
    if (m.kind === 'photo') return '📷 사진';
    if (m.kind === 'sticker') return '😊 이모티콘';
    return String(m.text || '').slice(0, 140);
  }
  function replyPreview(m) {
    var r = replyRaw(m);
    if (!r) return null;
    var id = Number(r.id) || 0;
    var orig = null;
    S.msgs.forEach(function (x) { if (Number(x.id) === id) orig = x; });
    var sender = (orig && orig.sender) || r.sender || 'a';
    var text = orig ? snapText(orig) : String(r.text || '');
    return { id: id, sender: sender, text: text || '(삭제된 톡)', gone: !orig };
  }
  function quoteNode(q) {
    var qn = el('button', 'quote' + (q.gone ? ' gone' : ''));
    qn.type = 'button';
    qn.setAttribute('aria-label', '답장한 원본 톡 보기');
    qn.appendChild(el('b', null, q.sender === S.me ? '나' : nameOf(q.sender)));
    qn.appendChild(el('span', null, q.text));
    qn.addEventListener('click', function (e) {
      e.preventDefault();
      e.stopPropagation();
      flashMsg(q.id);
    });
    return qn;
  }
  function flashMsg(id) {
    var node = null;
    var nodes = document.querySelectorAll('#chatList .msg');
    Array.prototype.forEach.call(nodes, function (n) {
      if (n.getAttribute('data-mid') === String(id)) node = n;
    });
    if (!node) { toast('원본 톡을 찾지 못했어요 (지워졌을 수 있어요)'); return; }
    try { node.scrollIntoView({ block: 'center', behavior: 'smooth' }); } catch (e) {}
    node.classList.remove('flash');
    void node.offsetWidth;
    node.classList.add('flash');
    setTimeout(function () { node.classList.remove('flash'); }, 1300);
  }
  function startReply(m) {
    if (!m) return;
    S.replyTo = { id: m.id, sender: m.sender, text: snapText(m) };
    renderReplyBar();
    var inp = $('#chatInput');
    if (inp) {
      inp.focus();
      setTimeout(function () {
        try { inp.setSelectionRange(inp.value.length, inp.value.length); } catch (e) {}
        applyKeyboardLayout();
        scrollChatBottom();
      }, 80);
    }
  }
  function cancelReply() {
    S.replyTo = null;
    renderReplyBar();
  }
  function renderReplyBar() {
    var bar = $('#replyBar');
    if (!bar) return;
    var r = S.replyTo;
    if (!r) { bar.hidden = true; return; }
    var who = $('#replyWho');
    if (who) who.textContent = (r.sender === S.me ? '나에게' : nameOf(r.sender) + '에게') + ' 답장';
    var pv = $('#replyPrev');
    if (pv) pv.textContent = r.text || '';
    bar.hidden = false;
  }

  /* ── 공감(reactions) : {a:'❤️', b:'🥰'} 처럼 사람별 이모지 하나 ── */
  function reactionsOf(m) {
    var r = (m && m.reactions) || null;
    var out = {};
    if (!r || typeof r !== 'object' || Array.isArray(r)) return out;
    ['a', 'b'].forEach(function (side) {
      if (typeof r[side] === 'string' && r[side]) out[side] = r[side];
    });
    return out;
  }
  /* 말풍선 아래에 다는 공감 배지 (둘이 같은 이모지면 '❤️ 2') */
  function reactionBadges(m) {
    var rr = reactionsOf(m);
    var groups = [];
    ['a', 'b'].forEach(function (side) {
      var em = rr[side];
      if (!em) return;
      var g = null;
      groups.forEach(function (x) { if (x.emoji === em) g = x; });
      if (!g) { g = { emoji: em, sides: [] }; groups.push(g); }
      g.sides.push(side);
    });
    if (!groups.length) return null;
    var box = el('div', 'reacts');
    groups.forEach(function (g) {
      var byMe = g.sides.indexOf(S.me) !== -1;
      var pill = el('button', 'react' + (byMe ? ' mine' : ''), g.emoji + (g.sides.length > 1 ? ' ' + g.sides.length : ''));
      pill.type = 'button';
      var names = g.sides.map(function (s) { return nickLine(s); }).join(', ');
      pill.title = names;
      pill.setAttribute('aria-label', names + ' 공감 ' + g.emoji);
      pill.addEventListener('click', function (e) {
        e.preventDefault();
        e.stopPropagation();
        openReactionBar(pill, m);
      });
      box.appendChild(pill);
    });
    return box;
  }
  var reactBarEl = null, reactScrimEl = null, reactAnchor = null, reactOpenedAt = 0;
  function closeReactionBar() {
    if (reactBarEl && reactBarEl.parentNode) reactBarEl.parentNode.removeChild(reactBarEl);
    if (reactScrimEl && reactScrimEl.parentNode) reactScrimEl.parentNode.removeChild(reactScrimEl);
    reactBarEl = null;
    reactScrimEl = null;
    reactAnchor = null;
  }
  function openReactionBar(anchor, m) {
    /* 꾹 누르기(timer)와 contextmenu 가 겹쳐 두 번 뜨는 것 방지 */
    if (reactAnchor === anchor && Date.now() - reactOpenedAt < 500) return;
    closeReactionBar();
    var mine = m.sender === S.me;
    var cur = reactionsOf(m)[S.me] || '';
    var bar = el('div', 'react-bar');
    bar.setAttribute('role', 'group');
    bar.setAttribute('aria-label', '톡에 공감 남기기');
    REACTIONS.forEach(function (em) {
      var b = el('button', 'rb' + (cur === em ? ' on' : ''), em);
      b.type = 'button';
      b.setAttribute('aria-label', '공감 ' + em + (cur === em ? ' (한 번 더 누르면 취소)' : ''));
      b.addEventListener('click', function (e) {
        e.preventDefault();
        e.stopPropagation();
        toggleReaction(m, em);
      });
      bar.appendChild(b);
    });
    bar.appendChild(el('span', 'rb-sep'));
    var rep = el('button', 'rb rb-reply', '↩️');
    rep.type = 'button';
    rep.setAttribute('aria-label', '답장 달기');
    rep.addEventListener('click', function (e) {
      e.preventDefault();
      e.stopPropagation();
      closeReactionBar();
      startReply(m);
    });
    bar.appendChild(rep);
    if (mine) {
      var more = el('button', 'rb rb-more', '⋯');
      more.type = 'button';
      more.setAttribute('aria-label', '톡 수정·삭제');
      more.addEventListener('click', function (e) {
        e.preventDefault();
        e.stopPropagation();
        closeReactionBar();
        openMsgMenu(m);
      });
      bar.appendChild(more);
    }
    var scrim = el('div', 'react-scrim');
    scrim.addEventListener('click', function (e) { e.stopPropagation(); closeReactionBar(); });
    document.body.appendChild(scrim);
    document.body.appendChild(bar);
    reactBarEl = bar;
    reactScrimEl = scrim;
    reactAnchor = anchor;
    reactOpenedAt = Date.now();
    /* 말풍선 위쪽에 띄우고, 자리가 없으면 아래쪽 (헤더는 가리지 않는다) */
    var r = anchor.getBoundingClientRect();
    var bw = bar.offsetWidth, bh = bar.offsetHeight;
    var vw = window.innerWidth, vh = window.innerHeight;
    var sc = $('#chatScroll');
    var areaTop = sc ? sc.getBoundingClientRect().top + 4 : 8;
    var left = Math.round(r.left + r.width / 2 - bw / 2);
    left = Math.max(10, Math.min(vw - bw - 10, left));
    var top = Math.round(r.top - bh - 9);
    var above = top >= areaTop;
    if (!above) top = Math.round(Math.min(vh - bh - 10, r.bottom + 9));
    bar.style.left = left + 'px';
    bar.style.top = Math.max(areaTop, top) + 'px';
    bar.classList.add(above ? 'above' : 'below');
  }
  /* 같은 이모지를 한 번 더 → 취소, 다른 이모지 → 교체 */
  async function toggleReaction(m, emoji) {
    if (!sb || !S.code) return;
    closeReactionBar();
    var live = null;
    S.msgs.forEach(function (x) { if (x.id === m.id) live = x; });
    live = live || m;
    var cur = reactionsOf(live);
    var next = {};
    if (cur.a) next.a = cur.a;
    if (cur.b) next.b = cur.b;
    var undo = next[S.me] === emoji;
    if (undo) delete next[S.me];
    else next[S.me] = emoji;
    S.justActedAt = Date.now();
    var r = await sb.from('couple_messages').update({ reactions: next }).eq('id', m.id);
    if (r.error) { toast('공감을 남기지 못했어요: ' + r.error.message); return; }
    live.reactions = next;
    renderChat(false);
    if (!undo) {
      try { if (navigator.vibrate) navigator.vibrate(18); } catch (e) {}
      sendPushToPartner('reaction', emoji + ' 톡에 공감했어요');
    }
  }
  /* 톡으로 받은 사진 크게 보기 */
  function openMsgPhoto(m) {
    var body = $('#sheetBody');
    body.textContent = '';
    var img = el('img');
    img.src = m.text || '';
    img.alt = '보낸 사진';
    img.style.cssText = 'width:100%;border-radius:16px;max-height:68vh;object-fit:contain;background:#fff';
    body.appendChild(img);
    var cap = el('p', null, nameOf(m.sender) + ' · ' + timeStr(m.created_at));
    cap.style.cssText = 'font-size:12px;color:#9a8b92;margin:10px 2px 0;font-weight:700';
    body.appendChild(cap);
    var acts = el('div', 'acts');
    var close = el('button', 'no', '닫기');
    close.type = 'button';
    close.addEventListener('click', closeSheet);
    acts.appendChild(close);
    body.appendChild(acts);
    openSheet();
  }
  function seenKey() { return 'cd_seen_' + S.code + '_' + S.me; }
  function getSeenId() {
    try { return Number(localStorage.getItem(seenKey()) || 0); } catch (e) { return 0; }
  }
  function markChatSeen() {
    if (!S.msgs.length) { updateChatBadge(); return; }
    var maxId = S.msgs[S.msgs.length - 1].id || 0;
    try { localStorage.setItem(seenKey(), String(maxId)); } catch (e) {}
    updateChatBadge();
    pushReadReceipt();
  }

  /* ══════════════ 🏠 홈 화면 아이콘 숫자 배지 (v54) ══════════════
     iOS 16.4+ 홈 화면 웹앱(PWA)은 navigator.setAppBadge(n) 로 아이콘에
     빨간 숫자를 띄우고 clearAppBadge() 로 지운다. 숫자는 '내가 아직 안 본
     상대의 톡 + 피드 새 글' 이다. 앱을 꺼 두어도 sw.js 가 push 마다 카운터를
     +1 해서 같은 캐시(couple-badge-v1)에 적어 두므로 숫자가 이어지고,
     앱이 열리면 여기서 실제 개수로 다시 맞춘다.
     ⚠ 홈 화면에 추가한 웹앱에서만 아이콘 숫자가 보인다(사파리 탭은 안 보임). */
  var BADGE_CACHE = 'couple-badge-v1';
  var BADGE_KEY = './__badge';
  var BADGE_MAX = 99;
  var lastBadgeApplied = -1;

  function appBadgeSupported() {
    return (typeof navigator !== 'undefined' &&
      (typeof navigator.setAppBadge === 'function' || typeof navigator.clearAppBadge === 'function')) ||
      (typeof navigator !== 'undefined' && !!navigator.serviceWorker);
  }
  /* v55 — 창에서 navigator.setAppBadge 를 못 쓰거나 거절당하는 환경(일부 iOS)은
     서비스워커에게 숫자를 맡긴다. sw.js 가 badge-set 을 받아 같은 카운터를 맞춘다. */
  function postBadgeToSW(n) {
    try {
      if (typeof navigator === 'undefined' || !navigator.serviceWorker) return false;
      var send = function (reg) {
        var t = navigator.serviceWorker.controller || (reg && reg.active);
        if (!t || !t.postMessage) return false;
        t.postMessage({ type: 'badge-set', count: n });
        return true;
      };
      if (send(navigator.serviceWorker)) return true;
      var ready = navigator.serviceWorker.ready;
      if (ready && ready.then) {
        ready.then(function (reg) { send(reg); }).catch(function () {});
        return true;
      }
    } catch (e) {}
    return false;
  }
  /* sw.js 와 같은 캐시에 카운터를 적어 둔다 — 다음 push 가 이 숫자에 +1 */
  function badgeCacheWrite(n) {
    if (typeof caches === 'undefined' || !caches.open) return;
    caches.open(BADGE_CACHE).then(function (c) {
      return c.put(BADGE_KEY, new Response(String(n), { headers: { 'Content-Type': 'text/plain' } }));
    }).catch(function () {});
  }
  function feedSeenKey() { return 'cd_feed_seen_' + S.code + '_' + S.me; }
  function getFeedSeenId() {
    try { return Number(localStorage.getItem(feedSeenKey()) || 0); } catch (e) { return 0; }
  }
  /* v54 이전에는 피드를 읽었는지 기록하지 않았다 — 처음 한 번은 지금 피드를
     '이미 본 것'으로 두어, 업데이트하자마자 지난 사진 수십 장이 배지로 뜨지 않게 한다 */
  function initFeedSeen() {
    try { if (localStorage.getItem(feedSeenKey()) != null) return; } catch (e) { return; }
    var maxId = 0;
    S.feed.forEach(function (p) { if (p.sender !== S.me && Number(p.id) > maxId) maxId = Number(p.id); });
    try { localStorage.setItem(feedSeenKey(), String(maxId)); } catch (e) {}
  }
  function markFeedSeen() {
    var maxId = getFeedSeenId();
    S.feed.forEach(function (p) { if (p.sender !== S.me && Number(p.id) > maxId) maxId = Number(p.id); });
    if (maxId > 0) { try { localStorage.setItem(feedSeenKey(), String(maxId)); } catch (e) {} }
    syncAppBadge(true);
  }
  function chatUnreadCount() {
    var seen = getSeenId();
    return S.msgs.filter(function (m) { return m.sender !== S.me && Number(m.id) > seen; }).length;
  }
  function feedUnreadCount() {
    var seen = getFeedSeenId();
    return S.feed.filter(function (p) { return p.sender !== S.me && Number(p.id) > seen; }).length;
  }
  function appBadgeCount() {
    if (!S.code) return 0;
    return Math.min(BADGE_MAX, chatUnreadCount() + feedUnreadCount());
  }
  /* 홈 화면 아이콘 숫자를 실제 안 읽은 개수로 맞춘다. force 면 같은 숫자라도 다시 적용
     (iOS 는 앱을 여는 순간 배지를 지우는 경우가 있어, 돌아올 때마다 다시 적는다) */
  function syncAppBadge(force) {
    if (!S.code) return;
    var n = appBadgeCount();
    if (!force && n === lastBadgeApplied) return;
    lastBadgeApplied = n;
    badgeCacheWrite(n);
    if (!appBadgeSupported()) return;
    try {
      if (n > 0) {
        if (typeof navigator.setAppBadge === 'function') {
          var p = navigator.setAppBadge(n);
          if (p && p.catch) p.catch(function () { postBadgeToSW(n); });
        } else postBadgeToSW(n);
      } else if (typeof navigator.clearAppBadge === 'function') {
        var p2 = navigator.clearAppBadge();
        if (p2 && p2.catch) p2.catch(function () { postBadgeToSW(0); });
      } else postBadgeToSW(0);
    } catch (e) { postBadgeToSW(n); }
  }

  /* ── 읽음 표시 (카톡식 '1') ──
     내가 톡 탭을 보고 있는 동안 couple_rooms.last_read_<나> 에
     화면에 있는 가장 최근 톡의 created_at 을 적는다.
     둘 다 DB/서버 시각이라 기기 시계 차이에 흔들리지 않는다. */
  var lastReadSent = '', lastReadSentAt = 0;
  function readColOf(side) { return 'last_read_' + (side === 'b' ? 'b' : 'a'); }
  function partnerReadIso() {
    if (!S.room) return '';
    return S.room[readColOf(partnerSide())] || '';
  }
  function isReadByPartner(m) {
    if (isSolo()) return true;            /* v64 — 혼자 테스트 방에는 상대가 없으니 읽음 표시(1)를 띄우지 않는다 */
    var iso = partnerReadIso();
    if (!iso) return false;
    var t = new Date(iso).getTime(), c = new Date(m && m.created_at).getTime();
    if (!isFinite(t) || !isFinite(c)) return false;
    return t >= c;
  }
  function updateReadMarks() {
    var iso = partnerReadIso();
    var t = isSolo() ? Infinity : (iso ? new Date(iso).getTime() : 0);   /* v64 — 혼자 테스트 방은 항상 읽음 처리해 1을 숨김 */
    var nodes = document.querySelectorAll('#chatList .tm .rmk');
    Array.prototype.forEach.call(nodes, function (n) {
      var c = new Date(n.getAttribute('data-at') || '').getTime();
      n.hidden = !!(t && isFinite(c) && t >= c);
    });
  }
  function pushReadReceipt(force) {
    if (!sb || !S.code || !S.room || !S.msgs.length) return;
    if (isSolo()) return;                 /* v64 — 혼자 테스트 방은 읽음 시각을 보낼 상대가 없다 */
    if (document.hidden || S.tab !== 'chat') return;
    var newest = S.msgs[S.msgs.length - 1];
    var at = newest && newest.created_at;
    if (!at || at === lastReadSent) return;
    var now = Date.now();
    if (!force && now - lastReadSentAt < 5000) return;
    lastReadSent = at;
    lastReadSentAt = now;
    var col = readColOf(S.me);
    var patch = {};
    patch[col] = at;
    try {
      sb.from('couple_rooms').update(patch).eq('room_code', S.code).then(function (r) {
        if (!r.error && S.room) S.room[col] = at;
      }, function () {});
    } catch (e) {}
  }
  async function refreshLastRead() {
    if (!sb || !S.code || !S.room) return;
    var r = await sb.from('couple_rooms').select('last_read_a,last_read_b').eq('room_code', S.code).maybeSingle();
    if (r.error || !r.data) return;
    var a = r.data.last_read_a || null, b = r.data.last_read_b || null;
    if ((S.room.last_read_a || null) === a && (S.room.last_read_b || null) === b) return;
    S.room.last_read_a = a;
    S.room.last_read_b = b;
    updateReadMarks();
  }
  function updateChatBadge() {
    var seen = getSeenId();
    var unread = S.msgs.filter(function (m) { return m.sender !== S.me && Number(m.id) > seen; }).length;
    var b = $('#chatBadge');
    if (b) {
      b.textContent = unread > 99 ? '99+' : String(unread);
      b.hidden = unread <= 0 || S.tab === 'chat';
    }
    syncAppBadge();   /* 홈 화면 아이콘 숫자도 같이 맞춘다 (v54) */
  }
  function openMsgMenu(m) {
    var body = $('#sheetBody');
    body.textContent = '';
    body.className = 'city-detail';
    body.appendChild(el('h3', null, m.kind === 'sticker' ? '😊 이모티콘 관리' : (m.kind === 'photo' ? '📷 보낸 사진' : '✏️ 보낸 톡 수정 · 삭제')));
    var inp = null;
    if (m.kind === 'text' || !m.kind) {
      var fd = el('div', 'g-field');
      inp = el('input', 'g-input');
      /* iOS 키보드가 주소·연락처 칸으로 오인해 '자동 완성 연락처'를 띄우지 않게 */
      inp.type = 'text';
      inp.name = 'chat_message_edit';
      inp.setAttribute('autocomplete', 'off');
      inp.setAttribute('autocorrect', 'off');
      inp.setAttribute('autocapitalize', 'off');
      inp.setAttribute('spellcheck', 'true');
      inp.setAttribute('enterkeyhint', 'send');
      inp.value = m.text || '';
      inp.placeholder = '수정할 내용을 입력하세요';
      fd.appendChild(inp);
      /* ✨ 맞춤법 교정 (v56) — 보낸 톡을 고칠 때도 바로 다듬는다.
         누르면 입력칸이 교정문으로 바뀌고, [되돌리기] 로 원래 문장을 살릴 수 있다. */
      var spBtn = el('button', 'btn-ghost sp-edit-btn', '✨ 맞춤법 교정');
      spBtn.type = 'button';
      var spNote = el('div', 'sp-note');
      spNote.hidden = true;
      var spTxt = el('span');
      var spUndo = el('button', 'sp-undo', '되돌리기');
      spUndo.type = 'button';
      spNote.appendChild(spTxt);
      spNote.appendChild(spUndo);
      var spBefore = null;
      spBtn.addEventListener('click', function () {
        var v = inp.value || '';
        if (!v.trim()) { toast('수정할 내용을 입력해 주세요'); return; }
        if (!window.Spell) { toast('맞춤법 엔진을 불러오지 못했어요'); return; }
        var r = window.Spell.check(v);
        if (!r.changed) { toast('✨ 맞춤법이 맞아요'); return; }
        if (spBefore === null) spBefore = v;
        inp.value = r.out;
        spTxt.textContent = '✨ ' + r.count + '곳을 다듬었어요';
        spNote.hidden = false;
        try { inp.setSelectionRange(inp.value.length, inp.value.length); } catch (e) {}
        sheetScrollToFieldSoon();
      });
      spUndo.addEventListener('click', function () {
        if (spBefore === null) return;
        inp.value = spBefore;
        spBefore = null;
        spNote.hidden = true;
      });
      fd.appendChild(spBtn);
      fd.appendChild(spNote);
      body.appendChild(fd);
    }
    /* ↩️ 답장 — 시트 메뉴에서도 바로 고를 수 있게 (v40) */
    var repBtn = el('button', 'btn-ghost', '↩️ 이 톡에 답장 달기');
    repBtn.type = 'button';
    repBtn.style.marginBottom = '10px';
    repBtn.addEventListener('click', function () {
      closeSheet();
      startReply(m);
    });
    body.appendChild(repBtn);

    var acts = el('div', 'acts');
    var doSave = null;
    if (m.kind === 'text' || !m.kind) {
      doSave = async function () {
        var v = (inp.value || '').trim();
        if (!v) { toast('내용을 입력해 주세요'); return; }
        S.justActedAt = Date.now();
        var r = await sb.from('couple_messages').update({ text: v }).eq('id', m.id);
        if (r.error) { toast('수정 실패: ' + r.error.message); return; }
        m.text = v;
        closeSheet();
        renderChat(false);
        toast('✏️ 톡을 수정했어요');
      };
      var saveBtn = el('button', 'btn-primary', '수정 저장');
      saveBtn.type = 'button';
      saveBtn.addEventListener('click', doSave);
      acts.appendChild(saveBtn);
      inp.addEventListener('keydown', function (e) {
        if (e.key === 'Enter') { e.preventDefault(); doSave(); }
      });
    }
    var delBtn = el('button', 'btn-primary danger', m.kind === 'photo' ? '이 사진 삭제하기' : '이 톡 삭제하기');
    delBtn.type = 'button';
    delBtn.addEventListener('click', async function () {
      S.justActedAt = Date.now();
      var r = await sb.from('couple_messages').delete().eq('id', m.id);
      if (r.error) { toast('삭제 실패: ' + r.error.message); return; }
      if (m.kind === 'photo') {
        var pIdx = String(m.text || '').indexOf('/couple-photos/');
        if (pIdx >= 0) {
          var pPath = decodeURIComponent(String(m.text).slice(pIdx + '/couple-photos/'.length).split('?')[0]);
          try { await sb.storage.from(BUCKET).remove([pPath]); } catch (e) { /* 파일은 남아도 톡은 지워짐 */ }
        }
      }
      S.msgs = S.msgs.filter(function (x) { return x.id !== m.id; });
      closeSheet();
      renderChat(false);
      renderHome();
      toast('🗑️ 톡을 삭제했어요');
    });
    acts.appendChild(delBtn);
    body.appendChild(acts);
    /* 어떤 경우에도 닫을 수 있게 취소 버튼을 한 줄 더 둔다 (✕ 버튼은 시트 오른쪽 위에 늘 있음) */
    var acts2 = el('div', 'acts');
    var cancelBtn = el('button', 'no', '취소');
    cancelBtn.type = 'button';
    cancelBtn.addEventListener('click', closeSheet);
    acts2.appendChild(cancelBtn);
    body.appendChild(acts2);
    openSheet();
    /* 시트가 아직 열려 있을 때만 커서를 넣는다 — 이미 닫렸으면 키보드가 뒤늦게 올라오지 않게 */
    if (inp) {
      var seq = sheetSeq;
      setTimeout(function () {
        if (seq !== sheetSeq || !sheetOpenNow()) return;
        inp.focus();
      }, 200);
    }
  }
  async function sendMessage(kind, text, stickerId) {
    if (!sb || !S.code) return;
    var rep = S.replyTo ? { id: S.replyTo.id, sender: S.replyTo.sender, text: S.replyTo.text } : null;
    var row = { room_code: S.code, sender: S.me, kind: kind, text: text || null, sticker_id: stickerId || null };
    if (rep) row.reply_to = rep;
    var r = await sb.from('couple_messages').insert(row).select().single();
    if (r.error) { toast('전송 실패: ' + r.error.message); return; }
    if (rep) cancelReply();
    if (!S.msgs.some(function (m) { return m.id === r.data.id; })) {
      S.msgs.push(r.data);
      renderChat(true);
      renderHome();
    }
    sendPushToPartner(kind, text);
  }
  /* 톡창에서 고른 앨범 사진을 피드와 같은 버킷/압축으로 올리고 사진 톡으로 보낸다 */
  async function sendPhotoMessage(file) {
    if (!sb || !S.code) return;
    try {
      toast('📷 사진 보내는 중…');
      var blob = await compressImage(file, 1200);
      var path = safeRoomKey(S.code) + '/' + Date.now() + '-' + Math.random().toString(36).slice(2, 8) + '.jpg';
      var up = await sb.storage.from(BUCKET).upload(path, blob, { contentType: 'image/jpeg', upsert: false });
      if (up.error) throw new Error('사진 업로드 실패: ' + up.error.message);
      var pub = sb.storage.from(BUCKET).getPublicUrl(path);
      await sendMessage('photo', pub.data.publicUrl, null);
      toast('📷 사진을 보냈어요');
    } catch (e) {
      toast(String((e && e.message) || e));
    }
  }
  function buildStickerTray() {
    var tray = $('#stickerTray');
    tray.textContent = '';
    /* v55 — 맨 앞에 놓인 「토끼 & 흑곰」 스티커 팩 이름표 */
    var pack = window.STICKER_PACK;
    if (pack && pack.title) tray.appendChild(el('div', 'tray-sep', pack.title));
    (window.STICKER_LIST || []).forEach(function (pair) {
      var b = el('button');
      b.type = 'button';
      b.setAttribute('aria-label', pair[1]);
      b.innerHTML = window.STICKER_SVG[pair[0]];
      b.addEventListener('click', function () {
        sendMessage('sticker', null, pair[0]);
        tray.hidden = true;
        S.stickerOpen = false;
      });
      tray.appendChild(b);
    });
  }

  /* ══════════════ 피드 ══════════════ */
  function commentsOf(feedId) {
    return S.comments.filter(function (c) { return Number(c.feed_id) === Number(feedId); });
  }
  function renderFeed() {
    var list = $('#feedList');
    list.textContent = '';
    var rows = S.feed.filter(function (p) {
      if (S.feedFilter === 'all') return true;
      return p.sender === S.feedFilter;
    });
    if (!rows.length) {
      list.appendChild(el('div', 'empty', '아직 사진이 없어요. 오늘의 순간을 남겨봐요 📷'));
      return;
    }
    /* v76 — 한 번에 올린 📚 여행 앨범(album_id)은 한 묶음 카드로, 낱장 사진은 그대로 */
    feedGroups(rows).forEach(function (g) {
      if (g.album) list.appendChild(albumNode(g.album, g.items));
      else list.appendChild(postNode(g.items[0]));
    });
  }
  /* 피드 목록을 앨범 묶음 단위로 — 처음 나온 순서를 지키고, 한 앨범의 사진은 업로드 순으로 */
  function feedGroups(rows) {
    var groups = [], byId = {};
    (rows || []).forEach(function (p) {
      var aid = p.album_id || '';
      if (!aid) { groups.push({ album: '', items: [p] }); return; }
      if (!byId[aid]) { byId[aid] = { album: aid, items: [] }; groups.push(byId[aid]); }
      byId[aid].items.push(p);
    });
    groups.forEach(function (g) { if (g.album) g.items.sort(function (a, b) { return Number(a.id) - Number(b.id); }); });
    return groups;
  }
  function albumDateLabel(items) {
    var p = items && items[items.length - 1];
    if (!p || !p.created_at) return '';
    var d = new Date(p.created_at);
    if (isNaN(d)) return '';
    return (d.getMonth() + 1) + '월 ' + d.getDate() + '일';
  }
  function albumNode(aid, items) {
    var first = items[0] || {};
    var art = el('article', 'post album');
    art.setAttribute('data-album', aid);
    var head = el('div', 'alb-head');
    head.appendChild(el('b', 'alb-title', '📚 ' + (first.album_title || '여행 앨범')));
    var meta = items.length + '장 · ' + nameOf(first.sender) + (albumDateLabel(items) ? ' · ' + albumDateLabel(items) : '');
    head.appendChild(el('span', 'alb-meta', meta));
    art.appendChild(head);
    /* 📍 연결된 지역 — 앨범 전체가 한 지역이면 배지 하나 */
    var cid = '';
    var sameCity = items.every(function (p) { var id = feedCityId(p); return id && id === feedCityId(first); });
    if (sameCity) cid = feedCityId(first);
    if (cid) art.appendChild(el('span', 'reg-chip', '📍 ' + cityNameOf(cid)));
    var grid = el('div', 'alb-grid n' + Math.min(4, Math.max(1, items.length)));
    items.forEach(function (p, i) {
      var b = el('button', 'alb-ph');
      b.type = 'button';
      b.setAttribute('aria-label', '앨범 사진 ' + (i + 1) + ' / ' + items.length + ' 크게 보기');
      var im = document.createElement('img');
      im.src = p.photo_url || '';
      im.alt = '우리 여행 앨범 사진';
      im.loading = 'lazy';
      b.appendChild(im);
      b.addEventListener('click', function () { openLightbox(p, items); });
      grid.appendChild(b);
    });
    art.appendChild(grid);
    if (first.caption) {
      var cap = el('p', 'cap');
      cap.appendChild(document.createTextNode(first.caption));
      art.appendChild(cap);
    }
    return art;
  }
  function postNode(p) {
    var art = el('article', 'post');
    var img = el('img', 'ph');
    img.src = p.photo_url || '';
    img.alt = '우리 사진';
    img.loading = 'lazy';
    img.addEventListener('click', function () { openLightbox(p); });
    art.appendChild(img);

    var body = el('div', 'body');
    var acts = el('div', 'actions');
    var likes = Array.isArray(p.likes) ? p.likes : [];
    var likeBtn = el('button', 'like' + (likes.indexOf(S.me) >= 0 ? ' on' : ''), (likes.indexOf(S.me) >= 0 ? '♥ ' : '♡ ') + likes.length);
    likeBtn.type = 'button';
    likeBtn.addEventListener('click', function () { toggleLike(p); });
    var cs = commentsOf(p.id);
    var cmtBtn = el('button', 'cmt', '💬 ' + cs.length);
    cmtBtn.type = 'button';
    cmtBtn.addEventListener('click', function () {
      var inp = art.querySelector('.cin input');
      if (inp) inp.focus();
    });
    acts.appendChild(likeBtn); acts.appendChild(cmtBtn);
    acts.appendChild(el('span', 'meta', p.created_at ? (new Date(p.created_at).getMonth() + 1) + '월 ' + new Date(p.created_at).getDate() + '일 · ' + nameOf(p.sender) : ''));
    body.appendChild(acts);

    var regC = feedCityOf(p);   /* v76 — 연결된 지역 배지 */
    if (regC) body.appendChild(el('span', 'reg-chip', '📍 ' + regC.name));
    var cap = el('p', 'cap');
    cap.appendChild(el('b', null, nameOf(p.sender)));
    cap.appendChild(document.createTextNode(p.caption || ''));
    body.appendChild(cap);

    if (cs.length) {
      var cl = el('div', 'clist');
      cs.forEach(function (c) {
        var line = el('div', 'c');
        line.appendChild(el('b', null, nameOf(c.sender)));
        line.appendChild(document.createTextNode(c.text || ''));
        cl.appendChild(line);
      });
      body.appendChild(cl);
    }

    var cin = el('div', 'cin');
    var inp = el('input');
    inp.placeholder = '댓글 달기';
    inp.maxLength = 200;
    var btn = el('button', null, '등록');
    btn.type = 'button';
    var submit = function () {
      var v = (inp.value || '').trim();
      if (!v) return;
      inp.value = '';
      addComment(p.id, v);
    };
    btn.addEventListener('click', submit);
    inp.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); submit(); } });
    cin.appendChild(inp); cin.appendChild(btn);
    body.appendChild(cin);
    art.appendChild(body);
    return art;
  }
  async function toggleLike(p) {
    var likes = Array.isArray(p.likes) ? p.likes.slice() : [];
    var i = likes.indexOf(S.me);
    if (i >= 0) likes.splice(i, 1); else likes.push(S.me);
    p.likes = likes;
    renderFeed();
    var r = await sb.from('couple_feed').update({ likes: likes }).eq('id', p.id);
    if (r.error) toast('좋아요 실패: ' + r.error.message);
  }
  async function addComment(feedId, text) {
    var r = await sb.from('couple_comments').insert({ feed_id: feedId, room_code: S.code, sender: S.me, text: text });
    if (r.error) { toast('댓글 실패: ' + r.error.message); return; }
    await reloadComments();
  }

  function compressImage(file, maxSide) {
    return new Promise(function (resolve, reject) {
      if (!/^image\//.test(file.type || '')) { reject(new Error('사진 파일만 올릴 수 있어요')); return; }
      var url = URL.createObjectURL(file);
      var im = new Image();
      im.onload = function () {
        try {
          var w = im.naturalWidth, h = im.naturalHeight;
          var scale = Math.min(1, maxSide / Math.max(w, h));
          var cw = Math.max(1, Math.round(w * scale)), ch = Math.max(1, Math.round(h * scale));
          var cv = document.createElement('canvas');
          cv.width = cw; cv.height = ch;
          var ctx = cv.getContext('2d');
          ctx.drawImage(im, 0, 0, cw, ch);
          cv.toBlob(function (blob) {
            URL.revokeObjectURL(url);
            if (!blob) { reject(new Error('사진 변환 실패')); return; }
            resolve(blob);
          }, 'image/jpeg', 0.82);
        } catch (e) { URL.revokeObjectURL(url); reject(e); }
      };
      im.onerror = function () { URL.revokeObjectURL(url); reject(new Error('사진을 읽을 수 없어요')); };
      im.src = url;
    });
  }

  function openPhotoSheet(file) {
    var body = $('#sheetBody');
    body.textContent = '';
    body.appendChild(el('h3', null, '📸 사진 올리기'));
    var preview = el('img');
    preview.style.cssText = 'width:100%;border-radius:14px;margin-bottom:12px;max-height:46vh;object-fit:contain;background:#f4f6f8';
    var url = URL.createObjectURL(file);
    preview.src = url;
    body.appendChild(preview);

    var f = el('div', 'f');
    f.appendChild(el('label', null, '한 줄 코멘트'));
    var cap = el('textarea');
    cap.placeholder = '오늘의 순간을 적어봐요 (예: 경주 첨성대 야경 🌙)';
    cap.maxLength = 300;
    f.appendChild(cap);
    body.appendChild(f);

    /* 📍 v76 — 이 사진을 지도 어느 지역에 연결할지 (빈 값이면 글에서 지명을 찾아 자동으로) */
    var fCity = el('div', 'f');
    fCity.appendChild(el('label', null, '📍 여행 지역 (선택)'));
    var citySel = citySelectNode('photoCity', '');
    fCity.appendChild(citySel);
    body.appendChild(fCity);

    var acts = el('div', 'acts');
    var no = el('button', 'no', '취소');
    no.type = 'button';
    no.addEventListener('click', function () { URL.revokeObjectURL(url); closeSheet(); });
    var ok = el('button', 'ok', '올리기');
    ok.type = 'button';
    ok.addEventListener('click', async function () {
      ok.disabled = true; ok.textContent = '올리는 중…';
      try {
        await uploadPhoto(file, (cap.value || '').trim(), citySel.value || '');
        URL.revokeObjectURL(url);
        closeSheet();
        toast('사진을 올렸어요 💞');
      } catch (e) {
        ok.disabled = false; ok.textContent = '올리기';
        toast('실패: ' + (e.message || e));
      }
    });
    acts.appendChild(no); acts.appendChild(ok);
    body.appendChild(acts);
    openSheet();
  }

  /* v76 — couple_feed 한 줄 넣기. city_id·album_id·album_title 컬럼이 아직 없는 옛 DB 에서도
     사진이 저장되도록, 그 컬럼 오류가 나면 그 컬럼들만 빼고 다시 넣는다. */
  function feedInsertRow(row) {
    return sb.from('couple_feed').insert(row).then(function (r) {
      if (r.error && /city_id|album_id|album_title/i.test(r.error.message || '')) {
        var slim = {};
        Object.keys(row).forEach(function (k) { if (k !== 'city_id' && k !== 'album_id' && k !== 'album_title') slim[k] = row[k]; });
        return sb.from('couple_feed').insert(slim);
      }
      return r;
    });
  }
  async function uploadPhoto(file, caption, cityId) {
    var blob = await compressImage(file, 1400);
    var path = safeRoomKey(S.code) + '/' + Date.now() + '-' + Math.random().toString(36).slice(2, 8) + '.jpg';
    var up = await sb.storage.from(BUCKET).upload(path, blob, { contentType: 'image/jpeg', upsert: false });
    if (up.error) throw new Error('사진 업로드 실패: ' + up.error.message);
    var pub = sb.storage.from(BUCKET).getPublicUrl(path);
    var ins = await feedInsertRow({
      room_code: S.code, sender: S.me, photo_url: pub.data.publicUrl, caption: caption || '', likes: [],
      city_id: cityId || ''
    });
    if (ins.error) throw new Error(ins.error.message);
    await reloadFeed();
  }

  /* ══════════ 📚 v76 — 여러 장을 한 번에 올리는 「여행 앨범」 ══════════
     · 피드의 「📚 여행 앨범」·다이어리 탭의 「📚 여행 앨범」 버튼 → 사진 여러 장을 한 번에 고른다
     · 앨범 이름·한 줄 코멘트·여행한 날·📍 지역을 정해 한 번에 업로드 (album_id 로 묶는다)
     · 같은 album_id 사진은 피드에서 한 장의 앨범 카드(격자)로 보이고, 누르면 좌우로 넘겨 볼 수 있다 */
  var ALBUM_MAX = 20;
  function openAlbumSheet(fileList) {
    var files = Array.prototype.slice.call(fileList || []).filter(function (f) { return /^image\//.test(f.type || ''); });
    if (!files.length) { toast('사진 파일만 고를 수 있어요'); return; }
    var cut = 0;
    if (files.length > ALBUM_MAX) { cut = files.length - ALBUM_MAX; files = files.slice(0, ALBUM_MAX); }
    var urls = files.map(function (f) { return URL.createObjectURL(f); });
    function cleanupUrls() { urls.forEach(function (u) { try { URL.revokeObjectURL(u); } catch (e) {} }); }

    var body = $('#sheetBody');
    body.textContent = '';
    body.className = '';
    body.classList.add('album-sheet');
    var wrap = el('div', 'album-wrap');
    var h = el('h3', null, '📚 여행 앨범 올리기');
    wrap.appendChild(h);
    wrap.appendChild(el('p', 'alb-sub', files.length + '장을 한 묶음 여행 앨범으로 한 번에 올려요' + (cut ? ' (최대 ' + ALBUM_MAX + '장 · ' + cut + '장은 빼고)' : '')));

    var pv = el('div', 'alb-pick-grid');
    files.forEach(function (f, i) {
      var t = el('div', 'alb-pick');
      var im = document.createElement('img');
      im.src = urls[i]; im.alt = '고른 사진 ' + (i + 1);
      t.appendChild(im);
      t.appendChild(el('span', 'alb-pick-n', String(i + 1)));
      pv.appendChild(t);
    });
    wrap.appendChild(pv);

    var f1 = el('div', 'f');
    f1.appendChild(el('label', null, '앨범 이름'));
    var inTitle = document.createElement('input');
    inTitle.id = 'albumTitle';
    inTitle.placeholder = '예: 경주 1박 2일';
    inTitle.maxLength = 40;
    f1.appendChild(inTitle);
    wrap.appendChild(f1);

    var f2 = el('div', 'f');
    f2.appendChild(el('label', null, '여행한 날'));
    var inDate = document.createElement('input');
    inDate.id = 'albumDate';
    inDate.type = 'date';
    inDate.value = todayStr();
    f2.appendChild(inDate);
    wrap.appendChild(f2);

    var f3 = el('div', 'f');
    f3.appendChild(el('label', null, '📍 여행 지역 (선택)'));
    var citySel = citySelectNode('albumCity', '');
    f3.appendChild(citySel);
    var hint = el('p', 'alb-city-hint');
    hint.hidden = true;
    f3.appendChild(hint);
    wrap.appendChild(f3);

    var f4 = el('div', 'f');
    f4.appendChild(el('label', null, '한 줄 코멘트'));
    var cap = el('textarea');
    cap.id = 'albumCaption';
    cap.placeholder = '이 여행은 어땠나요? (예: 첨성대 야경이 최고였던 경주 여행 🌙)';
    cap.maxLength = 300;
    f4.appendChild(cap);
    wrap.appendChild(f4);
    /* 제목·코멘트에 지역 이름이 보이면(예: '경주') 아직 안 골랐을 때 조용히 알려 주고 골라 준다 */
    function albumCityHint() {
      var c = autoCityByText((inTitle.value || '') + ' ' + (cap.value || ''));
      if (c && !citySel.value) {
        citySel.value = c.id;
        hint.textContent = '📍 글에서 「' + c.name + '」을(를) 찾아 지역을 골랐어요';
        hint.hidden = false;
      } else if (citySel.value) {
        var picked = cityById(citySel.value);
        hint.textContent = '📍 ' + (picked ? picked.name : '') + ' 지역에 연결돼요';
        hint.hidden = false;
      } else { hint.hidden = true; }
    }
    inTitle.addEventListener('input', albumCityHint);
    cap.addEventListener('input', albumCityHint);
    citySel.addEventListener('change', albumCityHint);

    var acts = el('div', 'acts');
    var no = el('button', 'no', '취소');
    no.type = 'button';
    no.addEventListener('click', function () { cleanupUrls(); closeSheet(); });
    var ok = el('button', 'ok', '📚 ' + files.length + '장 올리기');
    ok.type = 'button';
    ok.addEventListener('click', async function () {
      var cid = citySel.value || '';
      var city = cityById(cid);
      var title = (inTitle.value || '').trim() || ((city ? city.name : '여행') + ' 앨범');
      var caption = (cap.value || '').trim();
      var albumId = 'alb' + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
      var madeAt = albumCreatedAt(inDate.value);     /* 고른 「여행한 날」을 사진 날짜로 — 피드 표시·다녀온 날 연결에 쓰인다 */
      ok.disabled = true; no.disabled = true;
      var done = 0;
      try {
        for (var i = 0; i < files.length; i++) {
          ok.textContent = '올리는 중… (' + (i + 1) + '/' + files.length + ')';
          await uploadAlbumPhoto(files[i], { caption: caption, cityId: cid, albumId: albumId, albumTitle: title, createdAt: madeAt });
          done++;
        }
        cleanupUrls();
        closeSheet();
        toast('📚 여행 앨범 ' + done + '장을 올렸어요 💞');
        await reloadFeed();
      } catch (e) {
        ok.disabled = false; no.disabled = false;
        ok.textContent = '📚 ' + (files.length - done) + '장 더 올리기';
        toast(done ? (done + '장까지 올렸어요 · ' + (e.message || e)) : ('실패: ' + (e.message || e)));
        if (done) reloadFeed();
      }
    });
    acts.appendChild(no); acts.appendChild(ok);
    wrap.appendChild(acts);
    wrap.appendChild(el('p', 'dg-note', '고른 사진은 모두 한 앨범으로 묶여 피드에 격자 카드로 보여요. 지도에서 그 지역을 누르면 이 앨범 사진도 함께 모여요.'));
    body.appendChild(wrap);
    openSheet();
  }
  /* 「여행한 날」 YYYY-MM-DD → 그날 낮 12시(이 기기 시간) ISO. 잘못된 날짜면 '' (DB 기본값 now()) */
  function albumCreatedAt(ds) {
    if (!isYMD(ds)) return '';
    var d = parseYMD(ds); if (!d) return '';
    d.setHours(12, 0, 0, 0);
    return d.toISOString();
  }
  async function uploadAlbumPhoto(file, opts) {
    opts = opts || {};
    var blob = await compressImage(file, 1400);
    var path = safeRoomKey(S.code) + '/' + Date.now() + '-' + Math.random().toString(36).slice(2, 8) + '.jpg';
    var up = await sb.storage.from(BUCKET).upload(path, blob, { contentType: 'image/jpeg', upsert: false });
    if (up.error) throw new Error('사진 업로드 실패: ' + up.error.message);
    var pub = sb.storage.from(BUCKET).getPublicUrl(path);
    var row = {
      room_code: S.code, sender: S.me, photo_url: pub.data.publicUrl, caption: opts.caption || '', likes: [],
      city_id: opts.cityId || '', album_id: opts.albumId || '', album_title: opts.albumTitle || ''
    };
    if (opts.createdAt) row.created_at = opts.createdAt;
    var ins = await feedInsertRow(row);
    if (ins.error) throw new Error(ins.error.message);
  }

  /* v76 — 사진 크게 보기. list(같은 앨범 사진들)가 함께 오면 ‹ › 로 넘겨 보고,
     📍 지역 연결 버튼으로 이 사진의 지도 지역을 바꿀 수 있다. */
  function openLightbox(p, list) {
    var items = (Array.isArray(list) && list.length) ? list : [p];
    var idx = 0;
    for (var i0 = 0; i0 < items.length; i0++) if (items[i0] && Number(items[i0].id) === Number(p.id)) { idx = i0; break; }
    var cur = items[idx] || p;
    var body = $('#sheetBody');
    body.textContent = '';
    body.className = '';
    body.classList.add('lightbox-sheet');
    if (items.length > 1) {
      var nav = el('div', 'lb-nav');
      var prev = el('button', 'lb-prev', '‹');
      prev.type = 'button'; prev.setAttribute('aria-label', '이전 사진');
      prev.disabled = idx <= 0;
      prev.addEventListener('click', function () { if (idx > 0) openLightbox(items[idx - 1], items); });
      var cnt = el('span', 'lb-count', (idx + 1) + ' / ' + items.length);
      var next = el('button', 'lb-next', '›');
      next.type = 'button'; next.setAttribute('aria-label', '다음 사진');
      next.disabled = idx >= items.length - 1;
      next.addEventListener('click', function () { if (idx < items.length - 1) openLightbox(items[idx + 1], items); });
      nav.appendChild(prev); nav.appendChild(cnt); nav.appendChild(next);
      body.appendChild(nav);
      if (cur.album_title) body.appendChild(el('div', 'lb-alb', '📚 ' + cur.album_title));
    }
    var img = el('img');
    img.src = cur.photo_url || '';
    img.style.cssText = 'width:100%;border-radius:14px;max-height:46vh;object-fit:contain;background:#fff';
    body.appendChild(img);
    /* 📍 연결된 지역 — 누르면 이 사진의 지역을 바꿀 수 있다 */
    var regRow = el('div', 'lb-regrow');
    var regC = feedCityOf(cur);
    var regBtn = el('button', 'reg-chip lb-regbtn', regC ? ('📍 ' + regC.name + ' ▾') : '📍 지역 연결하기');
    regBtn.type = 'button';
    regBtn.id = 'lbCityBtn';
    regBtn.addEventListener('click', function () {
      openCityPick(cur.city_id || '', function (cid) {
        updateFeedCity(cur, cid).then(function (ok) {
          openLightbox(cur, albumPeers(cur));
          if (ok) toast(cid ? ('📍 ' + cityNameOf(cid) + ' 지역에 연결했어요') : '지역 연결을 해제했어요');
        });
      });
    });
    regRow.appendChild(regBtn);
    body.appendChild(regRow);
    if (cur.caption) {
      var c = el('p', null, cur.caption);
      c.style.cssText = 'font-size:14px;line-height:1.5;margin:12px 2px;white-space:pre-wrap';
      body.appendChild(c);
    }
    var acts = el('div', 'acts lb-acts');
    var likes = Array.isArray(cur.likes) ? cur.likes : [];
    var likeBtn = el('button', 'like' + (likes.indexOf(S.me) >= 0 ? ' on' : ''), (likes.indexOf(S.me) >= 0 ? '♥ ' : '♡ ') + likes.length);
    likeBtn.type = 'button';
    likeBtn.id = 'lbLike';
    likeBtn.addEventListener('click', function () { toggleLike(cur); openLightbox(cur, items); });
    var del = el('button', 'danger', '이 사진 삭제');
    del.type = 'button';
    del.addEventListener('click', async function () {
      if (!confirm('이 사진을 피드에서 지울까요?')) return;
      var r = await sb.from('couple_feed').delete().eq('id', cur.id);
      if (r.error) { toast('삭제 실패: ' + r.error.message); return; }
      var idxp = String(cur.photo_url || '').indexOf('/couple-photos/');
      if (idxp >= 0) {
        var path = decodeURIComponent(cur.photo_url.slice(idxp + '/couple-photos/'.length).split('?')[0]);
        try { await sb.storage.from(BUCKET).remove([path]); } catch (e) { /* 파일은 남아도 피드는 지워짐 */ }
      }
      closeSheet(); await reloadFeed(); toast('지웠어요');
    });
    var close = el('button', 'no', '닫기');
    close.type = 'button';
    close.addEventListener('click', closeSheet);
    acts.appendChild(likeBtn); acts.appendChild(del); acts.appendChild(close);
    body.appendChild(acts);
    openSheet();
  }
  /* 사진의 📍 지역을 저장 — city_id 컬럼이 없는 옛 DB 면 알려 주고 false */
  async function updateFeedCity(p, cityId) {
    var r = await sb.from('couple_feed').update({ city_id: cityId || '' }).eq('id', p.id);
    if (r.error) { toast('지역 연결 실패: ' + r.error.message); return false; }
    p.city_id = cityId || '';
    await reloadFeed();
    return true;
  }
  /* 📍 지역 고르기 시트 — 검색어로 90개 시·군을 좁혀 고른다 */
  function openCityPick(cur, onPick) {
    var body = $('#sheetBody');
    body.textContent = '';
    body.className = '';
    body.classList.add('city-pick-sheet');
    body.appendChild(el('h3', null, '📍 지역 연결'));
    body.appendChild(el('p', 'dg-note', '이 사진이 어느 지역의 추억인지 골라 두면, 지도에서 그 지역을 누를 때 함께 모여요.'));
    var search = document.createElement('input');
    search.id = 'cpSearch';
    search.type = 'search';
    search.placeholder = '지역 이름 검색 (예: 경주, 안동)';
    search.autocomplete = 'off';
    search.className = 'cp-search';
    body.appendChild(search);
    var list = el('div', 'cp-list');
    function addItem(id, name) {
      var b = el('button', 'cp-item' + ((cur || '') === id ? ' on' : ''), name);
      b.type = 'button';
      b.setAttribute('data-cp', id);
      b.addEventListener('click', function () { onPick(id); });
      list.appendChild(b);
    }
    addItem('', '연결 안 함');
    kmapCities().forEach(function (c) { addItem(c.id, c.name); });
    body.appendChild(list);
    search.addEventListener('input', function () {
      var q = String(search.value || '').trim();
      Array.prototype.forEach.call(list.querySelectorAll('.cp-item'), function (b) {
        var id = b.getAttribute('data-cp');
        b.hidden = !!(q && (!id || b.textContent.indexOf(q) < 0));   /* 검색 중에는 「연결 안 함」 도 숨긴다 */
      });
    });
    openSheet();
  }

  /* ══════════════ 주기 ══════════════ */
  function cycleCalc(dateStr, opts) {
    if (!S.room) return null;
    var anchor = periodAnchor();
    if (!anchor) return null;
    var cl = Math.max(20, Math.min(45, Number(S.room.cycle_len) || 28));
    var pl = Math.max(2, Math.min(10, Number(S.room.period_len) || 5));
    var diff = dayDiff(anchor, dateStr);
    if (diff == null || diff < 0) return null;
    /* 지난 날은 자동 예측을 칠하지 않는다 — 실제로 생리한 날만 사용자가 직접 기록한다.
       (예상은 오늘·앞으로만, 기록은 과거에도) */
    if (!(opts && opts.allowPast) && String(dateStr) < todayStr()) return null;
    var idx = ((diff % cl) + cl) % cl;
    var ovu = cl - 14;
    var phase = 'safe', until = 0;
    if (idx < pl) phase = 'period';
    else if (idx === ovu) phase = 'ovul';
    else if (idx >= ovu - 5 && idx <= ovu + 1) phase = 'fertile';
    else phase = 'safe';
    var cycleDay = idx + 1;
    until = (cl - idx) % cl;
    if (until === 0) until = cl;
    return { phase: phase, idx: idx, cycleDay: cycleDay, cl: cl, pl: pl, ovu: ovu, untilPeriod: until };
  }
  var PHASE_LABEL = { period: '생리 기간', ovul: '배란일', fertile: '가임기', safe: '안전한 날' };
  var PHASE_COLOR = { period: 'var(--pink)', ovul: 'var(--purple)', fertile: 'var(--orange)', safe: 'var(--mint)' };
  /* 날짜 시트에서 보여 줄 다정한 말 (⚠️ 조심해야 하는 날 · 💚 안전한 날) */
  var PHASE_FACE = {
    period: '🌸 생리 기간',
    ovul: '⚠️ 배란일 · 조심해야 하는 날',
    fertile: '⚠️ 조심해야 하는 날(가임기)',
    safe: '💚 비교적 안전한 날'
  };

  /* ══════════ 🌸 생리한 날 직접 기록 (couple_rooms.period_days) ══════════
     { "YYYY-MM-DD": true } — 사용자가 직접 체크한 실제 생리일.
     예상(자동 계산)과 달리 지난 날짜에도 그대로 보인다. */
  function periodMap() {
    var v = S.room && S.room.period_days;
    if (!v) return {};
    if (typeof v === 'string') { try { v = JSON.parse(v); } catch (e) { return {}; } }
    if (Array.isArray(v)) {
      var o = {};
      v.forEach(function (d) { if (d) o[String(d).slice(0, 10)] = true; });
      return o;
    }
    return (typeof v === 'object') ? v : {};
  }
  function isPeriodDay(ds) { return !!periodMap()[ds]; }
  /* 예상 계산의 기준일 — 직접 기록한 생리일이 있으면 그중 가장 최근 '연속된 날들의 첫날',
     기록이 없으면 설정한 마지막 생리 시작일. */
  function periodAnchor() {
    var lp = (S.room && S.room.last_period) || '';
    var map = periodMap();
    var keys = Object.keys(map).filter(function (k) { return /^\d{4}-\d{2}-\d{2}$/.test(k); }).sort();
    if (!keys.length) return lp;
    var start = keys[keys.length - 1];
    for (var i = 0; i < 10; i++) {
      var prev = addDays(start, -1);
      if (prev && map[prev]) start = prev; else break;
    }
    return (start > lp) ? start : lp;
  }

  /* ══════════ 💗 사랑한 날 (couple_rooms.love_days) ══════════
     { "YYYY-MM-DD": { protect: true|false } } — 기록된 날 = 사랑한 날,
     protect = 🛡️ 피임했어요 배지. 양쪽 기기는 couple_rooms 실시간으로 맞춘다. */
  function loveMap() {
    var v = S.room && S.room.love_days;
    if (!v) return {};
    if (typeof v === 'string') { try { v = JSON.parse(v); } catch (e) { return {}; } }
    if (Array.isArray(v)) {                      /* 배열로 저장된 경우도 받아 준다 */
      var o = {};
      v.forEach(function (d) { if (d) o[String(d).slice(0, 10)] = {}; });
      return o;
    }
    return (typeof v === 'object') ? v : {};
  }
  function isLoveDay(ds) { return !!(loveMap()[ds]); }
  function isLoveProtected(ds) {
    var e = loveMap()[ds];
    if (!e || typeof e !== 'object') return false;
    return !!(e.protect || e.p || e.protected);
  }
  function loveMonthCounts(y, m) {
    var map = loveMap(), n = 0, prot = 0, pre = y + '-' + pad2(m + 1) + '-';
    Object.keys(map).forEach(function (k) {
      if (String(k).indexOf(pre) === 0) { n++; if (isLoveProtected(k)) prot++; }
    });
    return { n: n, prot: prot };
  }
  function renderLoveBanner() {
    var wrap = $('#cycLove');
    if (!wrap) return;
    wrap.textContent = '';
    var nowD = new Date();
    var y = S.calY || nowD.getFullYear(), m = (S.calY ? S.calM : nowD.getMonth());
    var lc = loveMonthCounts(y, m);
    if (!lc.n) {
      var mute = el('span', 'lv-pill mute', '🤍 ' + (m + 1) + '월 사랑한 날 — 아직 없어요');
      wrap.appendChild(mute);
      return;
    }
    var pill = el('span', 'lv-pill');
    pill.appendChild(el('span', null, '💗'));
    pill.appendChild(el('b', null, (m + 1) + '월 사랑한 날 ' + lc.n + '번'));
    wrap.appendChild(pill);
    if (lc.prot) wrap.appendChild(el('span', 'lv-prot', '🛡️ ' + lc.prot));
  }

  function renderCycle() {
    var hero = $('#cycHero');
    hero.textContent = '';
    var box = el('div', 'cyc-hero');
    if (!S.room || !periodAnchor()) {
      box.appendChild(el('div', 'ph-label', '아직 기록이 없어요'));
      box.appendChild(el('div', 'ph-name', '생리 시작일을 알려줘'));
      box.appendChild(el('div', 'ph-desc', '마지막 생리 시작일을 넣거나, 달력에서 실제로 생리한 날을 직접 찍어 주세요. 그 날을 기준으로 앞으로의 생리 기간·가임기·배란일(예상)을 알려줄게요.'));
    } else {
      var c = cycleCalc(todayStr());
      if (!c) {
        box.appendChild(el('div', 'ph-label', '오늘'));
        box.appendChild(el('div', 'ph-name', '기록 시작 전'));
        box.appendChild(el('div', 'ph-desc', '마지막 생리 시작일이 오늘 이후예요. 날짜를 확인해 주세요.'));
      } else {
        box.appendChild(el('div', 'ph-label', '오늘 · 주기 ' + c.cycleDay + '일차'));
        var name = el('div', 'ph-name', PHASE_LABEL[c.phase]);
        name.style.color = PHASE_COLOR[c.phase];
        box.appendChild(name);
        var desc = '';
        if (c.phase === 'period') desc = '생리 ' + (c.idx + 1) + '일차 (예상)이에요. 따뜻하게 챙겨줘 💗';
        else if (c.phase === 'ovul') desc = '배란 예상일이에요. 임신 가능성이 가장 높은 날!';
        else if (c.phase === 'fertile') desc = '가임기(예상)예요. 배란일까지 ' + (c.ovu - c.idx) + '일 남았어요.';
        else desc = '다음 생리까지 ' + c.untilPeriod + '일 남았어요(예상). 지금은 비교적 안전한 날 🌿';
        box.appendChild(el('div', 'ph-desc', desc));

        var bar = el('div', 'ph-bar');
        var segs = [
          { w: c.pl / c.cl, c: 'var(--pink)' },
          { w: Math.max(1, c.ovu - 5 - c.pl) / c.cl, c: 'var(--mint)' },
          { w: 7 / c.cl, c: 'var(--orange)' },
          { w: Math.max(1, c.cl - c.ovu - 2) / c.cl, c: 'var(--mint)' }
        ];
        segs.forEach(function (s) {
          var i = el('i');
          i.style.flex = String(Math.max(0.02, s.w));
          i.style.background = s.c;
          bar.appendChild(i);
        });
        box.appendChild(bar);
      }
    }
    hero.appendChild(box);

    $('#inLastPeriod').value = (S.room && S.room.last_period) || '';
    $('#inCycle').value = (S.room && S.room.cycle_len) || 28;
    $('#inPeriod').value = (S.room && S.room.period_len) || 5;

    renderCalendar();
  }

  function renderCalendar() {
    if (!S.calY) { var now = new Date(); S.calY = now.getFullYear(); S.calM = now.getMonth(); }
    var y = S.calY, m = S.calM;
    $('#calTitle').textContent = y + '년 ' + (m + 1) + '월';
    var grid = $('#calGrid');
    grid.textContent = '';

    var first = new Date(y, m, 1);
    var startDow = first.getDay();
    var daysInMonth = new Date(y, m + 1, 0).getDate();
    var today = todayStr();
    var prevDays = startDow;
    var rows = Math.ceil((startDow + daysInMonth) / 7) * 7;
    var lmap = loveMap();

    for (var i = 0; i < rows; i++) {
      var dayNum = i - prevDays + 1;
      if (dayNum < 1 || dayNum > daysInMonth) {
        grid.appendChild(el('div', 'cal-cell out', ''));
        continue;
      }
      var ds = y + '-' + pad2(m + 1) + '-' + pad2(dayNum);
      var cell = el('div', 'cal-cell', String(dayNum));
      var rec = isPeriodDay(ds);
      var c = cycleCalc(ds);
      if (rec) {
        /* 🌸 직접 기록한 실제 생리일 — 진한 핑크 + 꽃 배지 */
        cell.classList.add('period', 'logged');
        var pb = el('span', 'per-badge', '🌸');
        pb.setAttribute('aria-label', '직접 기록한 생리일');
        cell.appendChild(pb);
      } else if (c) {
        /* 예상 — 오늘·앞으로만, 연한 색 */
        cell.classList.add('pred');
        if (c.phase === 'period') cell.classList.add('period');
        else if (c.phase === 'ovul') cell.classList.add('ovul');
        else if (c.phase === 'fertile') cell.classList.add('fertile');
        else cell.classList.add('safe');
      }
      if (ds === today) cell.classList.add('today');
      if (lmap[ds]) {                     /* 💗 사랑한 날 — 오른쪽 위 하트 배지 */
        var lv = lmap[ds], prot = !!(lv && typeof lv === 'object' && (lv.protect || lv.p || lv.protected));
        cell.classList.add('love');
        var badge = el('span', 'love-badge' + (prot ? ' prot' : ''), prot ? '💗🛡' : '💗');
        badge.setAttribute('aria-label', prot ? '사랑한 날 · 피임 기록 있음' : '사랑한 날');
        cell.appendChild(badge);
      }
      cell.addEventListener('click', (function (dateStr) {
        return function () { openDaySheet(dateStr); };
      })(ds));
      grid.appendChild(cell);
    }
    if (!(S.room && periodAnchor())) {
      var note = el('div', 'empty', '아래에서 마지막 생리 시작일을 저장하면 예상 날짜가 색으로 입혀져요');
      note.style.gridColumn = '1 / -1';
      grid.appendChild(note);
    }
    renderLoveBanner();
  }

  function openDaySheet(ds) {
    var body = $('#sheetBody');
    body.textContent = '';
    var d = parseYMD(ds);
    body.appendChild(el('h3', null, (d.getMonth() + 1) + '월 ' + d.getDate() + '일 · ' + ['일', '월', '화', '수', '목', '금', '토'][d.getDay()] + '요일'));
    var c = cycleCalc(ds);
    var recDay = isPeriodDay(ds);
    var phase = el('p', 'day-phase');
    if (recDay) {
      phase.textContent = '🌸 생리 기간 · 내가 직접 기록한 날';
      phase.style.color = 'var(--pink)';
    } else if (c) {
      phase.textContent = '예상 · ' + PHASE_FACE[c.phase] + '  ›  주기 ' + c.cycleDay + '일차';
      phase.style.color = PHASE_COLOR[c.phase];
    } else if (String(ds) < todayStr()) {
      phase.textContent = '이 날은 생리 기록이 없어요';
      phase.style.color = '#9aa4b1';
    } else {
      phase.textContent = '아직 주기 기록 범위 밖이에요';
      phase.style.color = '#9aa4b1';
    }
    body.appendChild(phase);

    /* 🌸 이 날 생리했어요 — 자동 예상과 상관없이 실제 기록 */
    var pcard = el('button', 'love-card period-card' + (recDay ? ' on' : ''));
    pcard.type = 'button';
    pcard.setAttribute('aria-pressed', recDay ? 'true' : 'false');
    pcard.appendChild(el('span', 'lc-em', recDay ? '🌸' : '🌷'));
    var ptx = el('span', 'lc-tx');
    ptx.appendChild(el('b', null, recDay ? '생리한 날 · 기록됨' : '이 날 생리했어요'));
    ptx.appendChild(el('span', null, recDay
      ? '내가 직접 남긴 기록이에요 · 다시 누르면 지워져요'
      : '자동 예상과 상관없이 실제로 생리한 날을 남겨요'));
    pcard.appendChild(ptx);
    pcard.addEventListener('click', function () { togglePeriodDay(ds, !recDay); });
    body.appendChild(pcard);

    /* 💗 사랑한 날 토글 */
    var on = isLoveDay(ds), prot = isLoveProtected(ds);
    var card = el('button', 'love-card' + (on ? ' on' : ''));
    card.type = 'button';
    card.setAttribute('aria-pressed', on ? 'true' : 'false');
    card.appendChild(el('span', 'lc-em', on ? '💗' : '🤍'));
    var tx = el('span', 'lc-tx');
    tx.appendChild(el('b', null, on ? '사랑한 날 · 기록됨' : '사랑한 날'));
    tx.appendChild(el('span', null, on ? '이 날을 둘만의 밤으로 남겨뒀어요' : '둘만의 밤을 남겨둘까요?'));
    card.appendChild(tx);
    card.addEventListener('click', function () { toggleLoveDay(ds, !on, on ? prot : false); });
    body.appendChild(card);

    if (on) {
      var chips = el('div', 'love-chips');
      var c1 = el('button', 'love-chip' + (!prot ? ' on' : ''), '💕 그냥 기록만');
      c1.type = 'button';
      c1.addEventListener('click', function () { toggleLoveDay(ds, true, false); });
      var c2 = el('button', 'love-chip' + (prot ? ' on' : ''), '🛡️ 피임했어요');
      c2.type = 'button';
      c2.addEventListener('click', function () { toggleLoveDay(ds, true, true); });
      chips.appendChild(c1); chips.appendChild(c2);
      body.appendChild(chips);
      body.appendChild(el('p', 'love-tip', prot
        ? '🛡️ 피임한 날로 표시됐어요. 달력에서 하트와 함께 표시돼요.'
        : '💗 둘만의 밤을 남겼어요. 피임한 날이면 🛡️ 피임했어요를 골라 주세요.'));
    }

    var acts = el('div', 'acts wrap');
    var ok = el('button', 'ok', '🌸 이 날을 생리 시작일로');
    ok.type = 'button';
    ok.addEventListener('click', async function () {
      await saveCycle({ last_period: ds });
      closeSheet();
    });
    /* 종료일 — 최근 시작일부터 이 날까지를 실제 생리일로 한 번에 채운다 */
    var endBtn = el('button', 'end', '🌸 이 날을 생리 종료일로');
    endBtn.type = 'button';
    endBtn.addEventListener('click', function () { setPeriodEnd(ds); });
    var no = el('button', 'no', '닫기');
    no.type = 'button';
    no.addEventListener('click', closeSheet);
    acts.appendChild(ok); acts.appendChild(endBtn); acts.appendChild(no);
    body.appendChild(acts);
    openSheet();
  }

  /* 🌸 종료일로 정할 때의 시작일 — 고른 날부터 거슬러 올라가 가장 가까운
     생리 기록(연속된 날들의 첫날) 또는 마지막 생리 시작일(last_period)을 쓴다. */
  function periodStartForEnd(ds) {
    var map = periodMap();
    var lp = (S.room && S.room.last_period) || '';
    var cand = '', cur = ds;
    for (var i = 0; i < 400 && cur; i++) {
      if (map[cur]) { cand = cur; break; }
      cur = addDays(cur, -1);
    }
    if (cand) {
      for (var j = 0; j < 10; j++) {
        var prev = addDays(cand, -1);
        if (prev && map[prev]) cand = prev; else break;
      }
    }
    if (lp && lp <= ds && (!cand || lp > cand)) cand = lp;
    return cand;
  }
  function shortMD(ds) {
    var d = parseYMD(ds);
    return d ? ((d.getMonth() + 1) + '/' + d.getDate()) : ds;
  }
  /* 🌸 이 날을 생리 종료일로 — 시작일부터 고른 날까지 실제 생리일로 채운다 */
  async function setPeriodEnd(ds) {
    if (String(ds) > todayStr()) { toast('아직 오지 않은 날은 생리 종료일로 정할 수 없어요'); return; }
    var start = periodStartForEnd(ds);
    if (!start) {
      toast('먼저 생리 시작일이 필요해요 — 시작한 날을 눌러 「이 날을 생리 시작일로」를 골라 주세요');
      return;
    }
    var span = dayDiff(start, ds) + 1;
    if (!(span > 0)) { toast('생리 종료일은 시작일보다 앞설 수 없어요'); return; }
    var map = Object.assign({}, periodMap());
    var cur = start;
    for (var i = 0; i < span; i++) { map[cur] = true; cur = addDays(cur, 1); }
    var patch = { period_days: map };
    if (span >= 2 && span <= 7) patch.period_len = span;
    var saved = await saveCycle(patch, { silent: true });
    if (!saved) return;
    openDaySheet(ds);
    toast('🌸 ' + shortMD(start) + '~' + shortMD(ds) + ' ' + span + '일을 생리 기간으로 채웠어요'
      + (patch.period_len ? ' · 생리 기간 ' + patch.period_len + '일로 저장' : ''));
  }

  async function togglePeriodDay(ds, on) {
    var map = Object.assign({}, periodMap());
    if (!on) delete map[ds];
    else map[ds] = true;
    var saved = await saveCycle({ period_days: map }, { silent: true });
    if (!saved) return;
    var anchor = periodAnchor();
    openDaySheet(ds);
    if (!on) { toast('🌸 생리 기록을 지웠어요'); return; }
    /* 이 기록이 기준일이 되면 예상일도 그 날부터 다시 계산된다 */
    toast(anchor === ds ? '🌸 생리한 날로 기록했어요 · 이 날부터 예상일을 다시 계산할게요'
      : '🌸 생리한 날로 기록했어요');
  }

  async function toggleLoveDay(ds, on, protect) {
    var map = Object.assign({}, loveMap());
    if (!on) delete map[ds];
    else map[ds] = { protect: !!protect };
    var saved = await saveCycle({ love_days: map }, { silent: true });
    if (!saved) return;
    openDaySheet(ds);
    toast(!on ? '💗 기록을 지웠어요'
      : (protect ? '🛡️ 사랑한 날 · 피임으로 기록했어요' : '💗 사랑한 날로 기록했어요'));
  }

  async function saveCycle(patch, opts) {
    opts = opts || {};
    if (!S.code) return false;
    var row = {
      room_code: S.code,
      pin: S.pin,
      nick_a: S.room.nick_a || '나',
      nick_b: S.room.nick_b || '자기',
      start_date: S.room.start_date || '',
      last_period: S.room.last_period || '',
      cycle_len: Number(S.room.cycle_len) || 28,
      period_len: Number(S.room.period_len) || 5,
      love_days: loveMap(),
      period_days: periodMap(),
      updated_at: new Date().toISOString()
    };
    Object.keys(patch).forEach(function (k) { row[k] = patch[k]; });
    var r = await sb.from('couple_rooms').update(row).eq('room_code', S.code);
    if (r.error && /region_[ab]|birth_[ab]|love_days|period_days/i.test(r.error.message || '')) {
      /* 아직 마이그레이션이 안 닿은 DB 에서도 나머지 설정은 저장되게 — 새 컬럼만 빼고 한 번 더 */
      var slim = Object.assign({}, row);
      ['region_a', 'region_b', 'birth_a', 'birth_b', 'love_days', 'period_days', 'avatar_a', 'avatar_b'].forEach(function (k) { delete slim[k]; });
      r = await sb.from('couple_rooms').update(slim).eq('room_code', S.code);
      if (!r.error) {
        r.error = null;
        toast('이 기기 DB 에는 새 항목이 없어 일부만 저장했어요');
      }
    }
    if (r.error) { toast('저장 실패: ' + r.error.message); return false; }
    S.room = Object.assign({}, S.room, row);
    renderAll();
    if (!opts.silent) toast('저장했어요');
    return true;
  }

  /* ══════════════ 지도 ══════════════ */
  var LABEL_POS = {
    seoul: [0, -15], incheon: [-22, 18], suwon: [20, 18], chuncheon: [0, -13], gangneung: [2, 20],
    pyeongchang: [-4, 21], cheongju: [0, -13], daejeon: [2, 21], sejong: [-14, -12], taean: [0, -13],
    gwangju: [0, -13], jeonju: [0, 21], gunsan: [0, -13], mokpo: [0, -13], haenam: [0, 21],
    suncheon: [0, -13], yeosu: [-2, 21], gurye: [-18, -8], namhae: [0, -13], tongyeong: [-14, 14],
    geoje: [20, 14], jinju: [0, 21], busan: [22, 6], ulsan: [18, -12], gyeongju: [0, 21],
    pohang: [6, -13], daegu: [0, -13], andong: [0, -13], jeju: [0, 21]
  };
  function svgEl(tag, attrs) {
    var n = document.createElementNS(NS, tag);
    if (attrs) Object.keys(attrs).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    return n;
  }
  var mapBuilt = false;
  function buildMap() {
    if (mapBuilt || !window.KOREA_MAP) return;
    var svg = $('#koreaSvg');
    svg.setAttribute('viewBox', '0 0 ' + KOREA_MAP.width + ' ' + KOREA_MAP.height);
    svg.textContent = '';
    var gP = svgEl('g', { 'class': 'provs' });
    KOREA_MAP.provinces.forEach(function (p) {
      var path = svgEl('path', { d: p.d, 'class': 'prov', 'data-code': p.code });
      path.setAttribute('vector-effect', 'non-scaling-stroke');
      var t = svgEl('title');
      t.textContent = p.name;
      path.appendChild(t);
      gP.appendChild(path);
    });
    svg.appendChild(gP);

    var gC = svgEl('g', { 'class': 'cities' });
    KOREA_MAP.cities.forEach(function (c) {
      var g = svgEl('g', { 'class': 'city', 'data-id': c.id, tabindex: '0', role: 'button' });
      var hit = svgEl('circle', { cx: c.x, cy: c.y, r: 14, 'class': 'hit' });
      var halo = svgEl('circle', { cx: c.x, cy: c.y, r: 7.2, 'class': 'halo' });
      var lbl = svgEl('text', { x: c.x, y: c.y, 'class': 'lbl' });
      var pos = LABEL_POS[c.id] || [0, 14];
      var dx = pos[0], dy = pos[1];
      lbl.setAttribute('x', String(c.x + dx));
      lbl.setAttribute('y', String(c.y + dy));
      lbl.textContent = c.name;
      var mag = svgEl('text', { x: c.x, y: c.y + 4, 'class': 'magnet' });
      mag.textContent = '🧲';
      mag.style.display = 'none';
      g.appendChild(hit); g.appendChild(halo); g.appendChild(mag); g.appendChild(lbl);
      g.addEventListener('click', function () { onCity(c); });
      g.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onCity(c); } });
      gC.appendChild(g);
    });
    svg.appendChild(gC);
    mapBuilt = true;
  }

  /* ══════════ 🔍 지도 확대·이동 (v55) ══════════
     지도 글씨가 작다 → 두 손가락 핀치, 확대 상태에서 한 손가락 드래그,
     우측 상단 + / − / 1x 버튼으로 svg 를 CSS transform 으로 키우고 옮긴다.
     1x 에서는 v54 처럼 제주 서귀포까지 한 화면에 다 들어온다. */
  var MAP_Z_MIN = 1, MAP_Z_MAX = 3.2, MAP_Z_STEP = 1.35, MAP_DRAG_GO = 8;
  var mapV = { z: 1, x: 0, y: 0, w: 0, h: 0, ox: 0, oy: 0, s: 1, suppressUntil: 0 };
  var mapPtrs = {}, mapPinch = null, mapPan = null, mapWired = false;

  function mapWrap() { return document.querySelector('.map-stage .map-wrap'); }

  /* 지도 칸 실제 크기와, viewBox(560×830)가 들어앉은 자리(ox·oy·s)를 잰다.
     지도 탭이 아직 화면에 없으면 크기가 0 이라 false 를 돌려주고 나중에 다시 잰다. */
  function mapMeasure() {
    var wrap = mapWrap();
    if (!wrap || !window.KOREA_MAP) return false;
    var w = wrap.clientWidth, h = wrap.clientHeight;
    if (w < 40 || h < 40) return false;
    var vw = KOREA_MAP.width, vh = KOREA_MAP.height;
    var s = Math.min(w / vw, h / vh);
    mapV.w = w; mapV.h = h; mapV.s = s;
    mapV.ox = (w - vw * s) / 2;
    mapV.oy = (h - vh * s) / 2;
    return true;
  }

  /* 확대한 지도가 빈 화면으로 흘러가지 않게 이동 범위를 잡는다 —
     지도가 화면보다 크면 끝을 붙이고, 작으면 가운데에 둔다 */
  function mapClamp(z, x, y) {
    var cw = KOREA_MAP.width * mapV.s * z, ch = KOREA_MAP.height * mapV.s * z;
    var lx = x + z * mapV.ox, ly = y + z * mapV.oy;
    if (cw >= mapV.w) lx = Math.min(0, Math.max(mapV.w - cw, lx));
    else lx = (mapV.w - cw) / 2;
    if (ch >= mapV.h) ly = Math.min(0, Math.max(mapV.h - ch, ly));
    else ly = (mapV.h - ch) / 2;
    return { x: lx - z * mapV.ox, y: ly - z * mapV.oy };
  }

  function mapButtons() {
    var zin = $('#mapZoomIn'), zout = $('#mapZoomOut'), zr = $('#mapZoomReset');
    var at1 = mapV.z <= MAP_Z_MIN + 0.001;
    if (zr) zr.hidden = at1;
    if (zout) zout.disabled = at1;
    if (zin) zin.disabled = mapV.z >= MAP_Z_MAX - 0.001;
    var stage = document.querySelector('.map-stage');
    if (stage) stage.setAttribute('data-zoom', mapV.z.toFixed(2));
  }

  function mapApply() {
    var svg = $('#koreaSvg');
    if (!svg) return;
    if (!mapV.w || !mapV.h) mapMeasure();
    if (!mapV.w) return;
    var c = mapClamp(mapV.z, mapV.x, mapV.y);
    mapV.x = c.x; mapV.y = c.y;
    svg.style.transform = 'translate(' + mapV.x.toFixed(2) + 'px,' + mapV.y.toFixed(2) + 'px) scale(' + mapV.z.toFixed(4) + ')';
    mapButtons();
  }

  /* (cx, cy) 지도 칸 좌표에 있던 곳이 그 자리에 그대로 있도록 확대·축소한다 */
  function mapZoomTo(z2, cx, cy) {
    if (!mapV.w && !mapMeasure()) return;
    z2 = Math.max(MAP_Z_MIN, Math.min(MAP_Z_MAX, z2));
    if (typeof cx !== 'number' || typeof cy !== 'number') { cx = mapV.w / 2; cy = mapV.h / 2; }
    var kx = (cx - mapV.x) / mapV.z, ky = (cy - mapV.y) / mapV.z;
    mapV.z = z2;
    mapV.x = cx - z2 * kx;
    mapV.y = cy - z2 * ky;
    mapApply();
  }
  function mapZoomBy(f) { mapZoomTo(mapV.z * f); }
  function mapZoomReset() {
    mapV.z = 1; mapV.x = 0; mapV.y = 0;
    mapApply();
  }
  /* 방금 확대·이동 제스처였으면 도시 핀 톡으로 보지 않는다 (8px 넘게 움직였을 때) */
  function mapGestureBusy() { return mapV.suppressUntil > Date.now(); }

  function mapPoint(e) {
    var wrap = mapWrap();
    var r = wrap ? wrap.getBoundingClientRect() : { left: 0, top: 0 };
    return { x: e.clientX - r.left, y: e.clientY - r.top };
  }
  function mapDist(a, b) { var dx = a.x - b.x, dy = a.y - b.y; return Math.sqrt(dx * dx + dy * dy); }
  function mapMid(a, b) { return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 }; }
  function mapPtrCount() { return Object.keys(mapPtrs).length; }
  function mapHold(ms) { mapV.suppressUntil = Date.now() + ms; }

  function mapDown(e) {
    if (!mapWrap()) return;
    if (!mapV.w) mapMeasure();
    mapPtrs[e.pointerId] = mapPoint(e);
    var n = mapPtrCount();
    if (n >= 2) {
      var ids = Object.keys(mapPtrs);
      var a = mapPtrs[ids[0]], b = mapPtrs[ids[1]];
      mapPan = null;
      /* 두 손가락 — 처음 거리와 가운데 점을 기억해 두고 그 비율만큼 키운다 */
      mapPinch = { d0: Math.max(1, mapDist(a, b)), z0: mapV.z, tx0: mapV.x, ty0: mapV.y, mid0: mapMid(a, b) };
      mapHold(400);
    } else if (n === 1) {
      var p = mapPtrs[e.pointerId];
      mapPinch = null;
      mapPan = { x0: p.x, y0: p.y, tx0: mapV.x, ty0: mapV.y, moved: 0 };
    }
  }

  function mapMove(e) {
    if (!mapPtrs[e.pointerId]) return;
    mapPtrs[e.pointerId] = mapPoint(e);
    var n = mapPtrCount();
    if (mapPinch && n >= 2) {
      var ids = Object.keys(mapPtrs);
      var a = mapPtrs[ids[0]], b = mapPtrs[ids[1]];
      var d = Math.max(1, mapDist(a, b)), mid = mapMid(a, b);
      var z2 = Math.max(MAP_Z_MIN, Math.min(MAP_Z_MAX, mapPinch.z0 * d / mapPinch.d0));
      var kx = (mapPinch.mid0.x - mapPinch.tx0) / mapPinch.z0;
      var ky = (mapPinch.mid0.y - mapPinch.ty0) / mapPinch.z0;
      mapV.z = z2;
      mapV.x = mid.x - z2 * kx;
      mapV.y = mid.y - z2 * ky;
      mapHold(400);
      mapApply();
      return;
    }
    if (mapPan && n === 1) {
      var p = mapPtrs[e.pointerId];
      var dx = p.x - mapPan.x0, dy = p.y - mapPan.y0;
      var dist = Math.sqrt(dx * dx + dy * dy);
      if (dist > mapPan.moved) mapPan.moved = dist;
      if (dist > MAP_DRAG_GO) mapHold(400);
      /* 1x 에서는 드래그해도 지도를 옮기지 않는다 — 한눈에 보기 자리를 잃지 않게 */
      if (mapV.z > MAP_Z_MIN + 0.001) {
        mapV.x = mapPan.tx0 + dx;
        mapV.y = mapPan.ty0 + dy;
        mapApply();
      }
    }
  }

  function mapUp(e) {
    if (!mapPtrs[e.pointerId]) return;
    delete mapPtrs[e.pointerId];
    var n = mapPtrCount();
    if (mapPinch && n < 2) {
      mapPinch = null;
      mapHold(350);
    }
    if (n === 1) {
      /* 핀치에서 손가락 하나를 떼면 남은 손가락으로 바로 드래그를 잇는다 */
      var ids = Object.keys(mapPtrs);
      var p = mapPtrs[ids[0]];
      mapPan = { x0: p.x, y0: p.y, tx0: mapV.x, ty0: mapV.y, moved: 0 };
    } else if (n === 0) {
      if (mapPan && mapPan.moved > MAP_DRAG_GO) mapHold(350);
      mapPan = null;
    }
    mapApply();
  }

  function initMapZoom() {
    if (mapWired) return;
    var wrap = mapWrap();
    if (!wrap) return;
    mapWired = true;
    wrap.addEventListener('pointerdown', mapDown);
    /* 손가락이 지도 밖으로 나가도 계속 따라오도록 move·up 은 창에서 받는다
       (setPointerCapture 를 쓰면 도시 핀의 click 대상이 바뀌어 핀 톡이 죽는다) */
    window.addEventListener('pointermove', mapMove);
    window.addEventListener('pointerup', mapUp);
    window.addEventListener('pointercancel', mapUp);
    wrap.addEventListener('wheel', function (e) {
      if (!mapV.w && !mapMeasure()) return;
      e.preventDefault();
      var pt = mapPoint(e);
      mapZoomTo(mapV.z * Math.exp(-(e.deltaY || 0) * 0.0018), pt.x, pt.y);
    }, { passive: false });
    wrap.addEventListener('dblclick', function (e) {
      if (e.target && e.target.closest && e.target.closest('.city')) return;
      var pt = mapPoint(e);
      if (mapV.z > MAP_Z_MIN + 0.001) mapZoomReset();
      else mapZoomTo(mapV.z * 1.7, pt.x, pt.y);
    });
    var zin = $('#mapZoomIn'), zout = $('#mapZoomOut'), zr = $('#mapZoomReset');
    if (zin) zin.addEventListener('click', function () { mapZoomBy(MAP_Z_STEP); });
    if (zout) zout.addEventListener('click', function () { mapZoomBy(1 / MAP_Z_STEP); });
    if (zr) zr.addEventListener('click', mapZoomReset);
    window.addEventListener('resize', function () { if (mapMeasure()) mapApply(); });
    window.addEventListener('orientationchange', function () { if (mapMeasure()) mapApply(); });
    mapButtons();
    /* 자체 점검용 — 배포 화면에는 영향이 없다 */
    window.__mapZoom = function () { return { z: mapV.z, x: mapV.x, y: mapV.y, w: mapV.w, h: mapV.h }; };
  }

  function mapRowOf(cityId) {
    for (var i = 0; i < S.mapRows.length; i++) {
      if (S.mapRows[i].city_id === cityId) return S.mapRows[i];
    }
    return null;
  }

  /* ══════════════ 🗺️ 마그넷 지도 × 사진·일기 연결 (v76) ══════════════
     · 사진(couple_feed.city_id)·교환일기(couple_diaries.city_id)에 지역(시·군 id)을 직접 연결한다.
     · 직접 연결하지 않은 예전 사진·일기도 지도 상세에서 모아 볼 수 있게,
       글에 지역 이름·가이드 명소가 있거나 다녀온 날(couple_map.visited_at)과 같은 날이면 조용히 추정해 연결한다. */
  var CITY_POST_OK = ['에서', '에는', '에도', '으로', '까지', '부터', '보다', '처럼', '같이', '근처', '여행', '쯤', '쪽', '시', '군', '역', '앞', '바다',
    '에', '은', '는', '이', '가', '을', '를', '의', '도', '로', '와', '과', '만'];
  var CITY_AMBIG = { '부여': 1, '공주': 1, '동해': 1, '원주': 1, '상주': 1, '양산': 1, '진도': 1, '보은': 1, '화성': 1, '고성': 1, '영주': 1, '완도': 1, '신안': 1, '이천': 1, '사천': 1, '김천': 1, '영동': 1 };
  var CITY_TOKENS = {};
  function kmapCities() { return (window.KOREA_MAP && window.KOREA_MAP.cities) || []; }
  function cityById(id) {
    if (!id) return null;
    var list = kmapCities();
    for (var i = 0; i < list.length; i++) if (list[i].id === id) return list[i];
    return null;
  }
  function cityNameOf(id) { var c = cityById(id); return c ? c.name : ''; }
  /* 지명 + 조사 「로/으로」 (경주로 · 안동으로) */
  function cityWithRo(name) {
    var t = String(name || '');
    if (!t) return '';
    var code = t.charCodeAt(t.length - 1);
    var batchim = (code >= 0xAC00 && code <= 0xD7A3) && ((code - 0xAC00) % 28) !== 0;
    return t + (batchim ? '으로' : '로');
  }
  function isHangulch(ch) { return /[가-힣]/.test(ch || ''); }
  function cityTokens(c) {
    if (!c) return [];
    if (CITY_TOKENS[c.id]) return CITY_TOKENS[c.id];
    var out = [{ t: c.name, amb: !!CITY_AMBIG[c.name] }];
    var g = (window.CITY_GUIDES || {})[c.id];
    if (g && g.spots && g.spots.length) {
      g.spots.forEach(function (sp) {
        String(sp).split(/[·,/()]/).forEach(function (part) {
          var t = part.replace(/\s+/g, ' ').trim();
          if (t.length >= 2) out.push({ t: t, amb: false });
        });
      });
    }
    var seen = {}, res = [];
    out.forEach(function (x) { if (!x.t || seen[x.t]) return; seen[x.t] = 1; res.push(x); });
    CITY_TOKENS[c.id] = res;
    return res;
  }
  /* 글에서 이 도시의 이름(또는 가이드 명소)을 찾으면 true.
     · 앞 글자가 한글이면 다른 낱말 속 글자(수원화성 속 '화성')로 보고 넘긴다.
     · '부여·공주·동해'처럼 흔한 낱말과 겹치는 두 글자 지명은 뒤에 조사·지명꼴이 붙거나 끊겨야 인정한다. */
  function textHasCity(text, c) {
    var s = String(text || '');
    if (!s) return false;
    var toks = cityTokens(c);
    for (var k = 0; k < toks.length; k++) {
      var t = toks[k].t, from = 0, idx;
      while ((idx = s.indexOf(t, from)) >= 0) {
        from = idx + 1;
        if (idx > 0 && isHangulch(s.charAt(idx - 1))) continue;
        if (toks[k].amb) {
          var rest = s.slice(idx + t.length);
          if (rest && isHangulch(rest.charAt(0))) {
            var okPost = false;
            for (var p = 0; p < CITY_POST_OK.length; p++) if (rest.indexOf(CITY_POST_OK[p]) === 0) { okPost = true; break; }
            if (!okPost) continue;
          }
        }
        return true;
      }
    }
    return false;
  }
  function autoCityByText(text) {
    var list = kmapCities();
    for (var i = 0; i < list.length; i++) if (textHasCity(text, list[i])) return list[i];
    return null;
  }
  /* 사진·일기가 이 도시에 연결됐는지 — 'link'(직접 연결) · 'text'(이야기 속 지명) · 'date'(다녀온 날) · '' */
  function feedCityMatch(p, c) {
    if (!p || !c) return '';
    if (p.city_id) return p.city_id === c.id ? 'link' : '';
    if (textHasCity(p.caption || '', c)) return 'text';
    var row = mapRowOf(c.id);
    if (row && row.visited && row.visited_at && p.created_at && dayKey(p.created_at) === String(row.visited_at).slice(0, 10)) return 'date';
    return '';
  }
  function diaryCityMatch(d, c) {
    if (!d || !c) return '';
    if (d.city_id) return d.city_id === c.id ? 'link' : '';
    if (textHasCity((d.title || '') + ' ' + (d.body || ''), c)) return 'text';
    var row = mapRowOf(c.id);
    if (row && row.visited && row.visited_at && diaryCovers(d, row.visited_at)) return 'date';
    return '';
  }
  function feedCityId(p) {
    if (!p) return '';
    if (p.city_id) return cityById(p.city_id) ? p.city_id : '';
    var c = autoCityByText(p.caption || '');
    return c ? c.id : '';
  }
  function diaryCityId(d) {
    if (!d) return '';
    if (d.city_id) return cityById(d.city_id) ? d.city_id : '';
    var c = autoCityByText((d.title || '') + ' ' + (d.body || ''));
    return c ? c.id : '';
  }
  function feedCityOf(p) { var id = feedCityId(p); return id ? cityById(id) : null; }
  function diaryCityOf(d) { var id = diaryCityId(d); return id ? cityById(id) : null; }
  /* 이 지역에 연결된 사진·일기를 최신순으로 모아 돌려준다 */
  function cityMemories(c) {
    var photos = (S.feed || []).filter(function (p) { return !!feedCityMatch(p, c); })
      .sort(function (a, b) { return Number(b.id) - Number(a.id); });
    var diaries = (S.diaries || []).filter(function (d) { return !!diaryCityMatch(d, c); })
      .sort(function (a, b) {
        var x = String(a.entry_date || ''), y = String(b.entry_date || '');
        if (x !== y) return x < y ? 1 : -1;
        return Number(b.id) - Number(a.id);
      });
    return { photos: photos, diaries: diaries };
  }
  /* 같은 여행 앨범(album_id)에 묶인 사진들 — 업로드 순 */
  function albumPeers(p) {
    if (!p || !p.album_id) return null;
    var list = (S.feed || []).filter(function (x) { return x.album_id === p.album_id; })
      .sort(function (a, b) { return Number(a.id) - Number(b.id); });
    return list.length > 1 ? list : null;
  }
  /* 시·도별 묶음 <select> — 여행 앨범·교환일기·사진의 📍 지역 연결 */
  function citySelectNode(id, selected) {
    var sel = document.createElement('select');
    if (id) sel.id = id;
    var o0 = document.createElement('option');
    o0.value = ''; o0.textContent = '📍 지역 연결 안 함';
    sel.appendChild(o0);
    var provs = (window.KOREA_MAP && window.KOREA_MAP.provinces) || [];
    var byProv = {};
    kmapCities().forEach(function (c) { (byProv[c.prov] = byProv[c.prov] || []).push(c); });
    provs.forEach(function (p) {
      var list = byProv[p.code];
      if (!list || !list.length) return;
      var g = document.createElement('optgroup');
      g.label = p.short + ' · ' + p.name;
      list.forEach(function (c) {
        var o = document.createElement('option');
        o.value = c.id; o.textContent = c.name;
        g.appendChild(o);
      });
      sel.appendChild(g);
    });
    sel.value = selected && cityById(selected) ? selected : '';
    return sel;
  }
  /* 도시 상세 시트 안 — 이 지역에 연결된 사진·교환일기 모아 보기 */
  function cityMemoriesBox(c) {
    var mem = cityMemories(c);
    var box = el('div', 'cd-mem');
    var head = el('div', 'cd-mem-head');
    head.appendChild(el('b', 'cd-mem-ttl', '📸 이 지역의 사진·일기'));
    head.appendChild(el('span', 'cd-mem-cnt', '사진 ' + mem.photos.length + '장 · 일기 ' + mem.diaries.length + '편'));
    box.appendChild(head);
    if (mem.photos.length) {
      var grid = el('div', 'cd-mem-grid');
      mem.photos.forEach(function (p) {
        var b = el('button', 'cd-mem-ph');
        b.type = 'button';
        b.setAttribute('aria-label', '이 지역 사진 크게 보기');
        var im = document.createElement('img');
        im.src = p.photo_url || '';
        im.alt = '이 지역 사진';
        im.loading = 'lazy';
        b.appendChild(im);
        if (p.album_title) b.appendChild(el('span', 'cd-mem-alb', '📚 ' + p.album_title));
        b.addEventListener('click', function () { openLightbox(p, albumPeers(p)); });
        grid.appendChild(b);
      });
      box.appendChild(grid);
    }
    if (mem.diaries.length) {
      var dl = el('div', 'cd-mem-diaries');
      mem.diaries.forEach(function (d) {
        var it = el('button', 'cd-mem-diary');
        it.type = 'button';
        it.appendChild(el('span', 'cd-md-top', (d.sender === 'a' ? '🐻' : '🐰') + ' ' + nameOf(d.sender) + ' · ' + diaryDateLabel(d.entry_date)));
        it.appendChild(el('b', 'cd-md-title', d.title || '교환일기'));
        var bt = String(d.body || '').replace(/\s+/g, ' ').trim();
        if (bt) it.appendChild(el('span', 'cd-md-body', bt.length > 64 ? bt.slice(0, 64) + '…' : bt));
        it.addEventListener('click', function () { openCityDiary(d, c); });
        dl.appendChild(it);
      });
      box.appendChild(dl);
    }
    if (!mem.photos.length && !mem.diaries.length) {
      var em = el('p', 'cd-mem-empty', '아직 이 지역에 연결된 사진·일기가 없어요.\n피드 사진·여행 앨범이나 교환일기에서 📍 지역을 연결하면 여기에 모여요.');
      em.style.whiteSpace = 'pre-line';
      box.appendChild(em);
    }
    return box;
  }
  /* 도시 상세에서 일기 한 편을 펼쳐 보는 시트 */
  function openCityDiary(d, c) {
    var body = $('#sheetBody');
    body.textContent = '';
    body.className = '';
    body.classList.add('city-diary-sheet');
    var head = el('div', 'cd-dy-head');
    head.appendChild(el('span', 'em', d.sender === 'a' ? '🐻' : '🐰'));
    var hb = el('div');
    hb.appendChild(el('b', null, d.title || '교환일기'));
    hb.appendChild(el('span', null, nameOf(d.sender) + ' · ' + diaryDateLabel(d.entry_date) + (c ? ' · 📍 ' + c.name : '')));
    head.appendChild(hb);
    body.appendChild(head);
    var badges = (String(d.mood || '') + ' ' + (d.weather || '')).trim();
    if (badges) body.appendChild(el('div', 'cd-dy-badge', badges));
    var rg = diaryRange(d);
    if (rg.ranged) body.appendChild(el('p', 'cd-dy-range', '🗓️ ' + diaryRangeShort(rg.start, rg.end) + ' · ' + rg.days + '일간'));
    body.appendChild(el('p', 'cd-dy-body', d.body || ''));
    var acts = el('div', 'acts');
    var back = el('button', 'no', '← ' + (c ? cityWithRo(c.name) : '돌아가기'));
    back.type = 'button';
    back.addEventListener('click', function () { if (c) openCitySheet(c); else closeSheet(); });
    var close = el('button', 'ok', '닫기');
    close.type = 'button';
    close.addEventListener('click', closeSheet);
    acts.appendChild(back); acts.appendChild(close);
    body.appendChild(acts);
    openSheet();
  }
  function renderMap() {
    if (!window.KOREA_MAP) return;
    buildMap();
    msPaintMapReleased();          /* v73 — 에즈워즈 출시 마그넷 지역 강조 (온라인 전용 포함) */
    var visitedIds = {};
    S.mapRows.forEach(function (r) { if (r.visited) visitedIds[r.city_id] = r; });

    Array.prototype.forEach.call(document.querySelectorAll('#koreaSvg .city'), function (g) {
      var id = g.getAttribute('data-id');
      var on = !!visitedIds[id];
      g.classList.toggle('visited', on);
      var mag = g.querySelector('.magnet');
      var halo = g.querySelector('.halo');
      if (mag) mag.style.display = on ? '' : 'none';
      if (halo) halo.setAttribute('r', on ? '9' : '7.2');
    });

    var provCount = {};
    KOREA_MAP.cities.forEach(function (c) {
      if (visitedIds[c.id]) provCount[c.prov] = (provCount[c.prov] || 0) + 1;
    });
    Array.prototype.forEach.call(document.querySelectorAll('#koreaSvg .prov'), function (p) {
      var code = p.getAttribute('data-code');
      var n = provCount[code] || 0;
      p.classList.remove('visited-1', 'visited-2', 'visited-3');
      if (n === 1) p.classList.add('visited-1');
      else if (n === 2) p.classList.add('visited-2');
      else if (n >= 3) p.classList.add('visited-3');
    });

    var cities = KOREA_MAP.cities.filter(function (c) { return visitedIds[c.id]; });
    /* v54 — 큰 통계 카드 대신 뽑기 바 옆 '다녀온 도시 N/90' 배지 하나만 */
    var pv = $('#mapVisited');
    if (pv) pv.textContent = cities.length + '/' + KOREA_MAP.cities.length + ' 도시';

    var chips = $('#visitChips');
    chips.textContent = '';
    if (!cities.length) {
      chips.appendChild(el('div', 'empty', '지도에서 도시를 콕 찍어보세요 🧲'));
    }
    cities.forEach(function (c) {
      var row = visitedIds[c.id];
      var mem = cityMemories(c), mn = mem.photos.length + mem.diaries.length;
      var chip = el('button', 'visit-chip', '🧲 ' + c.name + (mn ? ' 📸' + mn : '') + (row.memo ? ' · ' + row.memo.slice(0, 14) : ''));
      chip.type = 'button';
      chip.addEventListener('click', function () { openCitySheet(c); });
      chips.appendChild(chip);
    });
    /* v55 — 지도 칸 크기가 잡힌 뒤 확대 상태를 다시 맞춘다 (탭을 열 때 크기가 0 이었다) */
    mapMeasure();
    mapApply();
    renderSlot();
    renderHome();
    /* v73 — 마그넷 출시·매장 탭을 보고 있는 중에 방문 도시가 바뀌면 「수집 완료」 배지도 다시 */
    if (MS.built && MS.sub === 'stores') msRenderList();
  }

  /* ══════════════ 🧲 에즈워즈 지도 마그넷 출시·매장 (v73) ══════════════
     · 여행 탭 안 서브탭: 🗺️ 자석 지도 ↔ 🧲 마그넷 출시·매장
     · 자석 지도에서는 에즈워즈가 출시한 지도 마그넷 지역(64개 지역 67종 중 지도에 있는 56개 도시)을
       앰버 핀으로 강조하고 범례 칩으로 켜고 끈다
     · 마그넷 출시·매장 탭: 판매 유형(전체 · 온라인 · 오프라인) · 권역 필터 · 실시간 검색 ·
       공식 상품 링크(에즈워즈 홈페이지 / 네이버 스마트스토어) · 매장별 [주소 복사] · [네이버지도] ·
       이미 지도에서 모은 도시는 「✅ 수집 완료」 배지
     · 데이터: magnet-stores.js 의 MAGNET_STORES
       (에즈워즈 공식 홈페이지 카탈로그 62종 + 텀블벅 1~8차 66종 + 당진 = 67종, 공지 2026.10.19) */
  var MS = { sub: 'map', mode: 'all', area: '전체', q: '', rel: true, built: false };

  function magnetBook() { return window.MAGNET_STORES || null; }
  function msNorm(s) { return String(s == null ? '' : s).toLowerCase().replace(/\s+/g, ''); }
  function msStoreCount(data) {
    var n = 0;
    (data.regions || []).forEach(function (r) { n += (r.stores || []).length; });
    return n;
  }
  /* 상품(지도 마그넷) 수 — 묶음 지역(대구·군위, 울릉·독도, 제주·서귀포)은 url 목록 길이만큼 */
  function msBuyLinks(r) {
    if (!r) return [];
    if (r.urls && r.urls.length) return r.urls.slice();
    if (r.url) return [{ name: r.name, url: r.url }];
    return [];
  }
  function msBuyCount(r) { return r.urls && r.urls.length ? r.urls.length : 1; }
  function msProductCount(data) {
    var n = 0;
    (data.regions || []).forEach(function (r) { n += msBuyCount(r); });
    return n;
  }
  function msShopUrl(data) { return (data && data.onlineUrl) || 'https://smartstore.naver.com/aswas'; }
  /* 권역 칩 — 오프라인/전체는 매장 수, 온라인 모드는 지역 수 */
  function msAreaChips(data, mode) {
    var online = mode === 'online';
    var out = [{ key: '전체', label: '전체', n: online ? data.regions.length : msStoreCount(data) }];
    (data.areas || []).forEach(function (a) {
      var n = 0, c = 0;
      data.regions.forEach(function (r) {
        if (r.area !== a) return;
        if (mode === 'offline' && !(r.stores || []).length) return;
        c++;
        n += online ? 1 : (r.stores || []).length;
      });
      if (c) out.push({ key: a, label: a, n: n, regions: c });
    });
    return out;
  }
  /* 검색어(q) · 권역(area) · 판매 유형(mode)으로 출시 지역을 추린다.
     mode: 'all' 전체 / 'online' 온라인 판매만(전 지역) / 'offline' 오프라인 매장이 있는 지역만
     도시·권역 이름이 걸리면 그 지역 매장을 전부, 아니면 매장명·주소·힌트에서 걸린 것만 */
  function msFilterRegions(q, area, mode) {
    var data = magnetBook();
    if (!data) return [];
    var nq = msNorm(q);
    mode = mode || 'all';
    var out = [];
    data.regions.forEach(function (r) {
      if (area && area !== '전체' && r.area !== area) return;
      if (mode === 'offline' && !(r.stores || []).length) return;
      var extraHit = nq && (msNorm((r.onlineOnly ? '온라인 전용 오프라인 미입점 ' : '') + (r.batch || '')).indexOf(nq) >= 0);
      var regionHit = !nq || msNorm(r.name).indexOf(nq) >= 0 || msNorm(r.area).indexOf(nq) >= 0 || extraHit;
      var stores = regionHit ? (r.stores || []).slice() : (r.stores || []).filter(function (s) {
        return msNorm(s.name + ' ' + (s.addr || '') + ' ' + (s.hint || '')).indexOf(nq) >= 0;
      });
      if (mode === 'online') {
        if (regionHit) out.push({ region: r, stores: [] });
        return;
      }
      if (mode === 'offline') {
        if (stores.length) out.push({ region: r, stores: stores });
        return;
      }
      if (stores.length || (r.onlineOnly && regionHit)) out.push({ region: r, stores: stores });
    });
    return out;
  }
  function msRegionsForCity(cityId) {
    var data = magnetBook();
    if (!data || !cityId) return [];
    return data.regions.filter(function (r) { return (r.cityIds || []).indexOf(cityId) >= 0; });
  }
  /* 지도(KOREA_MAP 도시 id)에 표시할 출시 마그넷 도시 — 56곳 */
  function msReleasedCityIds() {
    var data = magnetBook();
    var on = {};
    if (!data) return on;
    data.regions.forEach(function (r) {
      (r.cityIds || []).forEach(function (id) { on[id] = r; });
    });
    return on;
  }
  /* 이 지역이 우리 지도에서 이미 「수집 완료」인지 — couple_map 방문 도시와 맞춘다 */
  function msVisitedFor(r) {
    var ids = r.cityIds || [];
    for (var i = 0; i < ids.length; i++) {
      var row = mapRowOf(ids[i]);
      if (row && row.visited) return true;
    }
    return false;
  }
  function msNaverUrl(r, s) {
    /* 주소가 있으면 「매장명 + 도로명 주소」로, 없으면(제주·작은별) 「지역명 + 매장명」으로 검색 */
    var q = s.addr ? (s.name + ' ' + s.addr) : (r.name + ' ' + s.name);
    return 'https://map.naver.com/p/search/' + encodeURIComponent(q);
  }
  function msCopyFallback(txt) {
    try {
      var ta = document.createElement('textarea');
      ta.value = txt;
      ta.setAttribute('readonly', '');
      ta.style.position = 'fixed'; ta.style.left = '-9999px'; ta.style.top = '0';
      document.body.appendChild(ta);
      ta.select();
      var ok = document.execCommand('copy');
      document.body.removeChild(ta);
      return !!ok;
    } catch (e) { return false; }
  }
  function msCopyText(txt) {
    try {
      if (navigator.clipboard && navigator.clipboard.writeText && window.isSecureContext) {
        return navigator.clipboard.writeText(txt).then(function () { return true; }, function () { return msCopyFallback(txt); });
      }
    } catch (e) {}
    return Promise.resolve(msCopyFallback(txt));
  }
  /* 지도 위 출시 마그넷 강조 — #v-map.rel-on + 도시 .released */
  function msPaintMapReleased() {
    var data = magnetBook();
    if (!data) return;
    var rel = msReleasedCityIds();
    var view = $('#v-map');
    if (view) view.classList.toggle('rel-on', !!MS.rel);
    Array.prototype.forEach.call(document.querySelectorAll('#koreaSvg .city'), function (g) {
      g.classList.toggle('released', !!rel[g.getAttribute('data-id')]);
    });
    var tog = $('#mapRelToggle');
    if (tog) {
      tog.classList.toggle('on', !!MS.rel);
      tog.setAttribute('aria-pressed', MS.rel ? 'true' : 'false');
    }
  }
  function msBuildModes() {
    var data = magnetBook();
    var box = $('#msModes');
    if (!data || !box) return;
    box.textContent = '';
    var defs = [
      { key: 'all', label: '전체', n: String(data.regions.length), aria: '전체 출시 지역 보기' },
      { key: 'online', label: '온라인', n: msProductCount(data) + '종', aria: '온라인 판매 전체 지역 보기' },
      { key: 'offline', label: '오프라인', n: msStoreCount(data) + '곳', aria: '오프라인 매장 있는 지역만 보기' }
    ];
    defs.forEach(function (d) {
      var b = el('button', 'ms-mode' + (d.key === MS.mode ? ' on' : ''));
      b.type = 'button';
      b.setAttribute('role', 'tab');
      b.setAttribute('data-mode', d.key);
      b.setAttribute('aria-selected', d.key === MS.mode ? 'true' : 'false');
      b.setAttribute('aria-label', d.aria);
      b.appendChild(document.createTextNode(d.label));
      b.appendChild(el('span', 'n', d.n));
      b.addEventListener('click', function () {
        if (MS.mode === d.key) return;
        MS.mode = d.key;
        Array.prototype.forEach.call(box.querySelectorAll('.ms-mode'), function (x) {
          var on = x.getAttribute('data-mode') === MS.mode;
          x.classList.toggle('on', on);
          x.setAttribute('aria-selected', on ? 'true' : 'false');
        });
        msBuildChips();
        msRenderList();
      });
      box.appendChild(b);
    });
  }
  function msBuildChips() {
    var data = magnetBook();
    var box = $('#msChips');
    if (!data || !box) return;
    box.textContent = '';
    msAreaChips(data, MS.mode).forEach(function (c) {
      var b = el('button', 'ms-chip' + (c.key === MS.area ? ' on' : ''));
      b.type = 'button';
      b.setAttribute('role', 'tab');
      b.setAttribute('aria-selected', c.key === MS.area ? 'true' : 'false');
      b.setAttribute('data-area', c.key);
      b.appendChild(document.createTextNode(c.label));
      b.appendChild(el('span', 'n', String(c.n)));
      b.addEventListener('click', function () {
        MS.area = c.key;
        Array.prototype.forEach.call(box.querySelectorAll('.ms-chip'), function (x) {
          var on = x.getAttribute('data-area') === MS.area;
          x.classList.toggle('on', on);
          x.setAttribute('aria-selected', on ? 'true' : 'false');
        });
        msRenderList();
      });
      box.appendChild(b);
    });
  }
  function msRenderList() {
    var data = magnetBook();
    var list = $('#msList');
    if (!data || !list) return;
    var rows = msFilterRegions(MS.q, MS.area, MS.mode);
    var totalStores = 0, totalProds = 0, offRegions = 0;
    rows.forEach(function (x) {
      totalStores += x.stores.length;
      totalProds += msBuyCount(x.region);
      if ((x.region.stores || []).length) offRegions++;
    });

    var cnt = $('#msCount');
    if (cnt) {
      cnt.textContent = '';
      var q = String(MS.q || '').trim();
      var scope = MS.area === '전체' ? '전체' : MS.area;
      var head = q ? '🔍 ' : '📍 ';
      if (q) cnt.appendChild(el('b', null, '‘' + q + '’'));
      cnt.appendChild(document.createTextNode(q ? ' 검색 결과 ' : ' '));
      if (!q) cnt.appendChild(el('b', null, scope));
      cnt.appendChild(document.createTextNode(' '));
      if (MS.mode === 'online') {
        cnt.appendChild(el('b', null, rows.length + '개 지역 · ' + totalProds + '종'));
        cnt.appendChild(document.createTextNode(' 온라인 판매' + (q ? (MS.area === '전체' ? '' : ' (' + scope + ')') : '')));
      } else if (MS.mode === 'offline') {
        cnt.appendChild(el('b', null, rows.length + '개 지역 · ' + totalStores + '곳'));
        cnt.appendChild(document.createTextNode(' 오프라인 매장' + (q ? (MS.area === '전체' ? '' : ' (' + scope + ')') : '')));
      } else {
        cnt.appendChild(el('b', null, rows.length + '개 지역 · 온라인 ' + totalProds + '종'));
        cnt.appendChild(document.createTextNode(' · 오프라인 매장 ' + totalStores + '곳 (' + offRegions + '개 지역)' + (q && MS.area !== '전체' ? ' (' + scope + ')' : '')));
      }
    }

    list.textContent = '';
    if (!rows.length) {
      list.appendChild(el('div', 'ms-empty', '😢 찾는 매장이 없어요\n지역 이름(예: 안동·울산)이나 매장 이름(예: 하회)을 다르게 입력해 보세요'));
      return;
    }

    var showBuy = MS.mode !== 'offline';
    var showStores = MS.mode !== 'online';
    rows.forEach(function (x) {
      var r = x.region;
      var sec = el('section', 'ms-city');
      sec.setAttribute('data-region', r.key);
      var head = el('div', 'ms-city-h');
      head.appendChild(el('b', 'ms-city-n', r.name));
      head.appendChild(el('span', 'ms-badge rel', '🧲 출시'));
      if (r.onlineOnly) head.appendChild(el('span', 'ms-badge onl', '🛒 온라인 전용'));
      if (r.batch8) head.appendChild(el('span', 'ms-badge b8', '🆕 8차'));
      else if (r.batch7) head.appendChild(el('span', 'ms-badge new', '🆕 7차 신상'));
      if (msVisitedFor(r)) head.appendChild(el('span', 'ms-badge got', '✅ 수집 완료'));
      var cTxt = MS.mode === 'online'
        ? (msBuyCount(r) + '종')
        : ((r.onlineOnly && !x.stores.length) ? '온라인' : (x.stores.length + '곳'));
      head.appendChild(el('span', 'ms-city-c', cTxt));
      sec.appendChild(head);

      /* 🛒 온라인 구매 줄 — 공식 홈페이지 상품 페이지 · 네이버 스마트스토어 */
      if (showBuy) {
        var brow = el('article', 'ms-buy');
        var btx = el('div', 'ms-store-tx');
        var links = msBuyLinks(r);
        btx.appendChild(el('b', 'ms-store-n', (r.onlineOnly && !(r.stores || []).length) ? '오프라인 미입점 · 온라인 구매' : '🛒 온라인 구매'));
        btx.appendChild(el('span', 'ms-store-a hint', (r.batch ? r.batch + ' 출시 · ' : '') +
          (links.length ? '에즈워즈 공식 홈페이지·스마트스토어에서 살 수 있어요' : '에즈워즈 스마트스토어에서 살 수 있어요')));
        brow.appendChild(btx);
        var bacts = el('div', 'ms-store-acts');
        links.forEach(function (lk) {
          var pa = el('a', 'ms-act copy', links.length > 1 ? (lk.name + ' 보기') : '상품 보기');
          pa.href = lk.url;
          pa.target = '_blank';
          pa.rel = 'noopener noreferrer';
          pa.setAttribute('aria-label', r.name + ' ' + lk.name + ' 지도 마그넷 공식 상품 보기');
          bacts.appendChild(pa);
        });
        var sa = el('a', 'ms-act shop', '스마트스토어');
        sa.href = msShopUrl(data);
        sa.target = '_blank';
        sa.rel = 'noopener noreferrer';
        sa.setAttribute('aria-label', r.name + ' 스마트스토어에서 보기');
        bacts.appendChild(sa);
        brow.appendChild(bacts);
        sec.appendChild(brow);
      }

      if (showStores) x.stores.forEach(function (s) {
        var row = el('article', 'ms-store');
        var tx = el('div', 'ms-store-tx');
        tx.appendChild(el('b', 'ms-store-n', s.name));
        if (s.addr) tx.appendChild(el('span', 'ms-store-a', s.addr));
        else if (s.hint) tx.appendChild(el('span', 'ms-store-a hint', '위치 힌트: ' + s.hint + ' · 도로명 주소는 공식 공지에 미표기'));
        else tx.appendChild(el('span', 'ms-store-a none', '주소는 공식 공지에 미표기 — 매장명으로 지도에서 검색돼요'));
        row.appendChild(tx);

        var acts = el('div', 'ms-store-acts');
        if (s.addr) {
          var cp = el('button', 'ms-act copy', '주소 복사');
          cp.type = 'button';
          cp.setAttribute('aria-label', s.name + ' 주소 복사');
          cp.addEventListener('click', function () {
            msCopyText(s.addr).then(function (ok) {
              toast(ok ? '📋 주소를 복사했어요 — 네이버지도에 붙여넣어도 돼요' : '주소를 복사하지 못했어요');
            });
          });
          acts.appendChild(cp);
        }
        var a = el('a', 'ms-act map', '네이버지도');
        a.href = msNaverUrl(r, s);
        a.target = '_blank';
        a.rel = 'noopener noreferrer';
        a.setAttribute('aria-label', s.name + ' 네이버지도에서 보기');
        acts.appendChild(a);
        row.appendChild(acts);
        sec.appendChild(row);
      });
      list.appendChild(sec);
    });
  }
  function msPaintChipOn() {
    var box = $('#msChips');
    if (!box) return;
    Array.prototype.forEach.call(box.querySelectorAll('.ms-chip'), function (x) {
      var on = x.getAttribute('data-area') === MS.area;
      x.classList.toggle('on', on);
      x.setAttribute('aria-selected', on ? 'true' : 'false');
    });
  }
  /* 🗺️ 자석 지도 ↔ 🧲 마그넷 출시·매장 서브탭 전환 */
  function msSetSub(sub, opts) {
    var view = $('#v-map');
    if (!view) return;
    MS.sub = sub === 'stores' ? 'stores' : 'map';
    view.classList.toggle('stores', MS.sub === 'stores');
    Array.prototype.forEach.call(view.querySelectorAll('.map-subtab'), function (b) {
      var on = b.getAttribute('data-sub') === MS.sub;
      b.classList.toggle('on', on);
      b.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    if (MS.sub === 'stores') msRenderList();
    else renderMap();
    if (!(opts && opts.keepScroll)) { try { view.scrollTop = 0; } catch (e) {} }
  }
  /* 도시 상세 시트의 「매장 보기」 — 그 지역 이름으로 검색한 출시·매장 탭으로 바로 */
  function msJumpRegion(key) {
    var data = magnetBook();
    if (!data) return;
    var r = null;
    data.regions.forEach(function (x) { if (x.key === key) r = x; });
    if (!r) return;
    MS.mode = 'all';
    var mbox = $('#msModes');
    if (mbox) Array.prototype.forEach.call(mbox.querySelectorAll('.ms-mode'), function (x) {
      var on = x.getAttribute('data-mode') === MS.mode;
      x.classList.toggle('on', on);
      x.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    msBuildChips();
    MS.area = '전체';
    MS.q = r.name;
    var inp = $('#msSearch');
    if (inp) inp.value = r.name;
    var clr = $('#msClear');
    if (clr) clr.hidden = !MS.q;
    msPaintChipOn();
    msSetSub('stores');
  }
  function msInit() {
    var data = magnetBook();
    if (!data) return;
    MS.built = true;
    var offCnt = 0, onlCnt = 0;
    (data.regions || []).forEach(function (r) { if (r.onlineOnly) onlCnt++; else offCnt++; });
    var prodCnt = msProductCount(data);
    var meta = $('#msMeta');
    if (meta) meta.textContent = '온라인 판매 ' + data.regions.length + '개 지역(' + prodCnt + '종) · 오프라인 매장 ' + offCnt + '개 지역 ' + msStoreCount(data) + '곳 (온라인 전용 ' + onlCnt + '개 지역)';
    var warn = $('#msWarn');
    if (warn) warn.textContent = '⚠️ 매장별 재고는 방문 전 전화 확인을 권장해요';
    var src = $('#msSrc');
    if (src) src.textContent = '출처: 에즈워즈 공식 홈페이지(aswas.co.kr) · 공식 공지 2026.10.19 · 텀블벅 1~8차 (2026.12.22 조회)';
    var subCnt = $('#mapSubStoresCnt');
    if (subCnt) subCnt.textContent = String(data.regions.length);
    var relNote = $('#mapRelNote');
    if (relNote) relNote.textContent = '🧲 에즈워즈 지도 마그넷 출시 ' + data.regions.length + '개 지역(' + prodCnt + '종) · 지도에 보이는 ' + Object.keys(msReleasedCityIds()).length + '곳을 강조했어요';
    msBuildModes();
    msBuildChips();

    Array.prototype.forEach.call(document.querySelectorAll('.map-subtab'), function (b) {
      b.addEventListener('click', function () { msSetSub(b.getAttribute('data-sub')); });
    });
    var tog = $('#mapRelToggle');
    if (tog) tog.addEventListener('click', function () {
      MS.rel = !MS.rel;
      msPaintMapReleased();
      toast(MS.rel ? '🧲 출시 마그넷 지역을 지도에 표시했어요' : '출시 마그넷 표시를 껐어요');
    });
    var inp = $('#msSearch'), clr = $('#msClear');
    if (inp) {
      inp.addEventListener('input', function () {
        MS.q = inp.value || '';
        if (clr) clr.hidden = !MS.q;
        msRenderList();
      });
      inp.addEventListener('keydown', function (e) {
        if (e.key === 'Escape') { inp.value = ''; MS.q = ''; if (clr) clr.hidden = true; msRenderList(); }
      });
    }
    if (clr) clr.addEventListener('click', function () {
      if (inp) { inp.value = ''; inp.focus(); }
      MS.q = ''; clr.hidden = true; msRenderList();
    });
  }

  /* ══════════════ 📸 여행 지도 공유 카드 (v62) ══════════════
     지금 지도(다녀온 권역 색 + 자석 핀)를 1080×1440 PNG 한 장으로 그려
     미리보기 모달에서 외부 공유·저장하거나, 은지와 쓰는 톡으로 바로 보낸다.
     · 지도는 화면의 SVG 를 그림으로 굽지 않고 KOREA_MAP 좌표로 캔버스에 직접 그린다
       (SVG 를 data URL 로 굽는 방식은 아이폰 사파리에서 빈 칸이 되는 일이 있다)
     · 카드 폭 1080 은 폰에서 약 39% 크기로 보이므로 글씨를 크게 잡는다 */
  var SHARE_W = 1080, SHARE_H = 1440;
  var SHARE_VB = [98, 0, 432, 820];          /* 카드에 담는 지도 범위 (원본 viewBox 560×830 안) */
  var SHARE_FONT = '"Noto Sans CJK KR","Pretendard","Apple SD Gothic Neo","Noto Sans KR","Malgun Gothic",system-ui,sans-serif';
  var SHARE_FILL = { 0: '#eef3f8', 1: '#cfe6ff', 2: '#a8d2fb', 3: '#7fbcf7' };
  var SHARE_LINE = { 0: '#dfe5ec', 1: '#a9cdf4', 2: '#7fb8ef', 3: '#5aa5e8' };
  var SHARE = { cv: null, url: '', name: '', busy: false };

  function shFont(g, px, weight) { g.font = (weight || 800) + ' ' + px + 'px ' + SHARE_FONT; }
  function shRoundPath(g, x, y, w, h, r) {
    var rr = Math.min(r, w / 2, h / 2);
    g.beginPath();
    g.moveTo(x + rr, y);
    g.arcTo(x + w, y, x + w, y + h, rr);
    g.arcTo(x + w, y + h, x, y + h, rr);
    g.arcTo(x, y + h, x, y, rr);
    g.arcTo(x, y, x + w, y, rr);
    g.closePath();
  }
  function shCard(g, x, y, w, h, r, fill, line, lw) {
    shRoundPath(g, x, y, w, h, r);
    if (fill) { g.fillStyle = fill; g.fill(); }
    if (line) { g.strokeStyle = line; g.lineWidth = lw || 2; g.stroke(); }
  }
  function shTxt(g, s, x, y, px, weight, color, align) {
    shFont(g, px, weight);
    g.fillStyle = color;
    g.textAlign = align || 'left';
    g.fillText(s, x, y);
    g.textAlign = 'left';
  }

  /* 반도 — 시·도는 다녀온 도시 수에 따라 3단계로 진하게, 다녀온 도시는 자석 핀으로 */
  function shDrawKorea(g, box, visited) {
    var M = window.KOREA_MAP;
    if (!M) return;
    var VB = SHARE_VB;
    var s = Math.min(box.w / VB[2], box.h / VB[3]);
    var ox = box.x + (box.w - VB[2] * s) / 2;
    var oy = box.y + (box.h - VB[3] * s) / 2;
    g.save();
    g.translate(ox - VB[0] * s, oy - VB[1] * s);
    g.scale(s, s);

    var cnt = {};
    M.cities.forEach(function (c) { if (visited[c.id]) cnt[c.prov] = (cnt[c.prov] || 0) + 1; });

    /* 1) 땅 — 시·도 경계 그대로 */
    M.provinces.forEach(function (p) {
      var n = Math.min(3, cnt[p.code] || 0);
      var path = new Path2D(p.d);
      g.fillStyle = SHARE_FILL[n];
      g.fill(path);
      g.strokeStyle = SHARE_LINE[n];
      g.lineWidth = 2.2 / s;
      g.lineJoin = 'round';
      g.stroke(path);
    });

    /* 2) 아직 안 가본 도시 — 작은 흰 점 (멀리서 보면 옅은 결) */
    M.cities.forEach(function (c) {
      if (visited[c.id]) return;
      g.beginPath();
      g.arc(c.x, c.y, 3.2, 0, 6.2832);
      g.fillStyle = '#ffffff';
      g.fill();
      g.strokeStyle = '#c9d3de';
      g.lineWidth = 1.3 / s;
      g.stroke();
    });

    /* 3) 다녀온 도시 — 자석 핀 */
    M.cities.forEach(function (c) {
      if (!visited[c.id]) return;
      var r = 9.6;
      g.beginPath();
      g.arc(c.x, c.y + 1.4, r + 1.6, 0, 6.2832);
      g.fillStyle = 'rgba(31,111,214,.18)';
      g.fill();
      g.beginPath();
      g.arc(c.x, c.y, r, 0, 6.2832);
      g.fillStyle = '#ffffff';
      g.fill();
      g.strokeStyle = '#2f8ef0';
      g.lineWidth = 2.4 / s;
      g.stroke();
      /* 자석 모양 — 이모지 대신 직접 그려 어느 기기에서나 같게 보이게 */
      g.save();
      g.translate(c.x, c.y + 0.4);
      g.strokeStyle = '#f2434f';
      g.lineCap = 'round';
      g.lineJoin = 'round';
      g.lineWidth = 3.6;
      g.beginPath();
      g.arc(0, 0.1, 4.0, Math.PI, 0);
      g.stroke();
      g.beginPath();
      g.moveTo(-4.0, 0.1); g.lineTo(-4.0, 3.1);
      g.moveTo(4.0, 0.1); g.lineTo(4.0, 3.1);
      g.stroke();
      g.restore();
    });
    g.restore();
  }

  /* 카드 한 장 그리기 — 1080×1440 */
  function drawMapShareCard() {
    var M = window.KOREA_MAP;
    var cv = document.createElement('canvas');
    cv.width = SHARE_W; cv.height = SHARE_H;
    var g = cv.getContext('2d');
    g.textBaseline = 'middle';

    var visited = {};
    (S.mapRows || []).forEach(function (r) { if (r.visited) visited[r.city_id] = r; });
    var cities = M ? M.cities.filter(function (c) { return visited[c.id]; }) : [];
    var total = M ? M.cities.length : 90;
    var dday = 0;
    if (S.room && S.room.start_date) {
      var dd = dayDiff(S.room.start_date, todayStr());
      if (dd != null) dday = dd + 1;
    }
    var nmA = nameOf('a'), nmB = nameOf('b');
    var pct = total ? Math.round(cities.length / total * 100) : 0;

    /* ── 바탕 ── */
    var bg = g.createLinearGradient(0, 0, 260, SHARE_H);
    bg.addColorStop(0, '#f7fbff');
    bg.addColorStop(0.52, '#eaf3ff');
    bg.addColorStop(1, '#dcebfd');
    g.fillStyle = bg;
    g.fillRect(0, 0, SHARE_W, SHARE_H);
    var glow = g.createRadialGradient(1010, 30, 10, 1010, 30, 620);
    glow.addColorStop(0, 'rgba(255,122,154,.30)');
    glow.addColorStop(1, 'rgba(255,122,154,0)');
    g.fillStyle = glow;
    g.fillRect(0, 0, SHARE_W, 780);
    var glow2 = g.createRadialGradient(110, 1390, 10, 110, 1390, 560);
    glow2.addColorStop(0, 'rgba(47,142,240,.18)');
    glow2.addColorStop(1, 'rgba(47,142,240,0)');
    g.fillStyle = glow2;
    g.fillRect(0, 820, SHARE_W, 620);

    /* ── 머리 ── */
    shFont(g, 30, 800);
    var chipW = g.measureText('🐰 토끼와 흑곰').width + 56;
    g.save();
    g.shadowColor = 'rgba(40,90,150,.10)';
    g.shadowBlur = 16;
    g.shadowOffsetY = 4;
    shCard(g, 60, 56, chipW, 62, 31, '#ffffff', '#e6effb', 2);
    g.restore();
    shTxt(g, '🐰 토끼와 흑곰', 88, 88, 30, 800, '#ff5a7a');
    shTxt(g, todayStr().replace(/-/g, '.'), 1020, 88, 26, 700, '#9aacbf', 'right');
    shTxt(g, '우리 여행 지도', 60, 178, 34, 800, '#3b82f6');
    shTxt(g, nmA + ' ♥ ' + nmB, 60, 252, 74, 900, '#191f28');

    /* ── 지도 판 ── */
    g.save();
    g.shadowColor = 'rgba(40,90,150,.14)';
    g.shadowBlur = 34;
    g.shadowOffsetY = 10;
    shCard(g, 48, 306, 566, 1050, 46, '#ffffff', null, 0);
    g.restore();
    shRoundPath(g, 48, 306, 566, 1050, 46);
    g.strokeStyle = '#dceaf9';
    g.lineWidth = 2;
    g.stroke();
    /* 지도 칸 안쪽 — 아주 옅은 바다색 */
    g.save();
    shRoundPath(g, 72, 330, 518, 1002, 34);
    g.clip();
    var sea = g.createLinearGradient(0, 330, 0, 1332);
    sea.addColorStop(0, '#f2f9ff');
    sea.addColorStop(1, '#e7f3ff');
    g.fillStyle = sea;
    g.fillRect(72, 330, 518, 1002);
    shDrawKorea(g, { x: 72, y: 330, w: 518, h: 1002 }, visited);
    g.restore();
    /* 지도 아래 한 줄 — 자석 개수·권역 색 안내 */
    shTxt(g, '🧲 자석 ' + cities.length + '개 · 다녀온 권역은 진하게', 331, 1310, 21, 700, '#9db4c9', 'center');

    /* ── 숫자 세 줄 ── */
    shCard(g, 646, 306, 376, 410, 40, '#ffffff', '#dceaf9', 2);
    var statRows = [
      [dday ? 'D+' + dday : 'D-day', '함께한 날'],
      [cities.length + '/' + total, '다녀온 도시'],
      [pct + '%', '지도 달성률']
    ];
    statRows.forEach(function (row, i) {
      var cy = 306 + 68 + i * 137;
      shTxt(g, row[0], 678, cy, 50, 900, '#1d4f80');
      shTxt(g, row[1], 990, cy + 2, 25, 800, '#8fa3b8', 'right');
      if (i < 2) {
        g.beginPath();
        g.moveTo(678, cy + 68);
        g.lineTo(990, cy + 68);
        g.strokeStyle = '#edf3fa';
        g.lineWidth = 2;
        g.stroke();
      }
    });

    /* ── 다녀온 도시 목록 ── */
    shTxt(g, '📍 다녀온 도시', 646, 782, 30, 800, '#e0526f');
    if (cities.length) {
      var MAXC = 14;
      var list = cities.map(function (c) { return c.name; });
      var extra = 0;
      if (list.length > MAXC) { extra = list.length - MAXC; list = list.slice(0, MAXC); }
      if (extra) list.push('외 ' + extra + '곳');
      var cx = 646, cy2 = 826, rowH = 62, gapX = 12, gapY = 12, padX = 24, maxX = 1022;
      shFont(g, 27, 800);
      list.forEach(function (txt) {
        var w = Math.min(376, g.measureText(txt).width + padX * 2);
        if (cx + w > maxX) { cx = 646; cy2 += rowH + gapY; }
        shCard(g, cx, cy2, w, rowH, rowH / 2, '#ffffff', '#d8e8fb', 2);
        shTxt(g, txt, cx + padX, cy2 + rowH / 2 + 1, 27, 800, '#2f6fb8');
        cx += w + gapX;
      });
    } else {
      shTxt(g, '아직 0곳이에요', 646, 840, 27, 800, '#8fa3b8');
      shTxt(g, '지도에서 도시를 콕 찍어', 646, 884, 24, 700, '#a8b6c6');
      shTxt(g, '자석을 붙여 보세요', 646, 922, 24, 700, '#a8b6c6');
    }

    /* ── 발치 ── */
    shTxt(g, '🐰 토끼와 흑곰 · 둘만 쓰는 커플 지도', 60, 1404, 22, 700, '#9aacbf');
    shTxt(g, '16a505374-dot.github.io/couple-date', 1020, 1404, 22, 700, '#9aacbf', 'right');
    return cv;
  }

  /* 미리보기 모달 */
  function openMapShare() {
    var cv;
    try { cv = drawMapShareCard(); } catch (e) { toast('지도 카드를 만들지 못했어요'); return; }
    SHARE.cv = cv;
    SHARE.name = '토끼와흑곰_여행지도_' + todayStr().replace(/-/g, '') + '.png';
    try { SHARE.url = cv.toDataURL('image/png'); } catch (e) { toast('지도 카드를 만들지 못했어요'); return; }
    var img = $('#shareImg');
    if (img) img.src = SHARE.url;
    var ov = $('#shareOv');
    if (ov) { ov.hidden = false; ov.setAttribute('aria-hidden', 'false'); }
    document.body.classList.add('share-open');
  }
  function closeMapShare() {
    var ov = $('#shareOv');
    if (ov) { ov.hidden = true; ov.setAttribute('aria-hidden', 'true'); }
    document.body.classList.remove('share-open');
    var img = $('#shareImg');
    if (img) img.removeAttribute('src');
  }
  function shareCardBlob() {
    return new Promise(function (res) {
      if (!SHARE.cv) return res(null);
      if (SHARE.cv.toBlob) SHARE.cv.toBlob(function (b) { res(b); }, 'image/png');
      else res(null);
    });
  }
  function shareCardDownload(blob) {
    try {
      var url = URL.createObjectURL(blob);
      var a = document.createElement('a');
      a.href = url;
      a.download = SHARE.name || '토끼와흑곰_여행지도.png';
      document.body.appendChild(a);
      a.click();
      setTimeout(function () {
        try { URL.revokeObjectURL(url); } catch (e) {}
        if (a.parentNode) a.parentNode.removeChild(a);
      }, 4000);
      toast('📥 이미지를 저장했어요 (사진 앱 · 다운로드 폴더)');
    } catch (e) {
      toast('저장이 막혔어요 — 미리보기 이미지를 길게 눌러 저장해 주세요');
    }
  }
  /* 📤 외부 공유 — 아이폰·안드로이드는 공유 시트, 안 되면 파일 저장 */
  async function shareCardOut() {
    var blob = await shareCardBlob();
    if (!blob) { toast('지도 카드를 만들지 못했어요'); return; }
    var file = null;
    try { file = new File([blob], SHARE.name || 'map.png', { type: 'image/png' }); } catch (e) { file = null; }
    if (file && navigator.share && navigator.canShare) {
      var can = false;
      try { can = navigator.canShare({ files: [file] }); } catch (e) { can = false; }
      if (can) {
        try {
          await navigator.share({
            files: [file],
            title: '우리 여행 지도',
            text: nameOf('a') + ' ♥ ' + nameOf('b') + ' 여행 지도'
          });
          return;
        } catch (err) {
          if (err && err.name === 'AbortError') return;   /* 사용자가 공유를 그만둠 */
        }
      }
    }
    shareCardDownload(blob);
  }
  /* PNG → JPEG (톡 사진과 같은 형식·크기로 올린다) */
  function cardJpegBlob(png) {
    return new Promise(function (res) {
      var img = new Image();
      img.onload = function () {
        try {
          var c2 = document.createElement('canvas');
          c2.width = img.width; c2.height = img.height;
          var g2 = c2.getContext('2d');
          g2.fillStyle = '#ffffff';
          g2.fillRect(0, 0, c2.width, c2.height);
          g2.drawImage(img, 0, 0);
          if (c2.toBlob) c2.toBlob(function (b) { res(b); }, 'image/jpeg', 0.92);
          else res(png);
        } catch (e) { res(png); }
      };
      img.onerror = function () { res(png); };
      img.src = URL.createObjectURL(png);
    });
  }
  /* 💬 우리 톡에 보내기 — 톡 사진과 같은 버킷·같은 메시지 형식으로 올린다 */
  async function sendCardToChat() {
    if (SHARE.busy) return;
    if (!sb || !S.code) { toast('톡을 아직 못 열었어요. 잠시 뒤 다시 해 주세요'); return; }
    SHARE.busy = true;
    var btn = $('#shareChat');
    if (btn) { btn.disabled = true; btn.textContent = '⏳ 보내는 중…'; }
    try {
      var png = await shareCardBlob();
      if (!png) throw new Error('지도 카드를 만들지 못했어요');
      var jpg = await cardJpegBlob(png);
      var path = safeRoomKey(S.code) + '/' + Date.now() + '-' + Math.random().toString(36).slice(2, 8) + '.jpg';
      var up = await sb.storage.from(BUCKET).upload(path, jpg, { contentType: 'image/jpeg', upsert: false });
      if (up.error) throw new Error('사진 업로드 실패: ' + up.error.message);
      var pub = sb.storage.from(BUCKET).getPublicUrl(path);
      await sendMessage('photo', pub.data.publicUrl, null);
      closeMapShare();
      setTab('chat');
      /* 톡을 처음 열면 0.9초 뒤 공감 안내 토스트가 뜨므로, 그 뒤에 확인 문구를 띄운다 */
      setTimeout(function () { toast('💬 우리 톡에 여행 지도를 보냈어요'); }, 1100);
    } catch (e) {
      toast(String((e && e.message) || e));
    } finally {
      SHARE.busy = false;
      if (btn) { btn.disabled = false; btn.textContent = '💬 우리 톡에 보내기'; }
    }
  }
  function initMapShare() {
    var open = $('#mapShareBtn');
    if (open) open.addEventListener('click', function () { openMapShare(); });
    var x = $('#shareX');
    if (x) x.addEventListener('click', closeMapShare);
    var ov = $('#shareOv');
    if (ov) {
      ov.addEventListener('click', function (e) { if (e.target === ov) closeMapShare(); });
    }
    var go = $('#shareGo');
    if (go) go.addEventListener('click', function () { shareCardOut(); });
    var chat = $('#shareChat');
    if (chat) chat.addEventListener('click', function () { sendCardToChat(); });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && $('#shareOv') && !$('#shareOv').hidden) closeMapShare();
    });
  }

  /* ══════════════ 🎲 안 가본 도시 랜덤 여행지 룰렛 (v48) ══════════════ */
  /* 90개 도시 중 아직 자석 핀이 안 꽂힌 곳들만 후보로 뽑는다.
     룰렛이 1.35초 돌다 멈추면 당첨 도시 카드 + 지도 핀 반짝 → 약속/재뽑기/상세 한 번에. */
  var SLOT = { pick: null, spinning: false, timer: null, flashTimer: null, hintTimer: null };
  function provShortOf(code) {
    var out = '';
    (KOREA_MAP.provinces || []).forEach(function (p) { if (p.code === code) out = p.short || p.name || ''; });
    return out;
  }
  /* '전남 여수' 처럼 권역까지 붙인 이름 — 약속 장소 칸에 그대로 들어간다 */
  function cityFullName(c) {
    if (!c) return '';
    var s = provShortOf(c.prov);
    return (s && s !== c.name) ? s + ' ' + c.name : c.name;
  }
  /* ══════════ v53 · 🏞️🍽️🎉 도시 여행 가이드 ══════════
     90개 시·군의 명소·지역 음식·축제를 city-guides.js 의 CITY_GUIDES 에서 읽어
     뽑기 결과 카드와 도시 상세 시트에 같은 3줄로 그린다. */
  function cityGuideOf(c) {
    if (!c) return null;
    var g = (window.CITY_GUIDES || {})[c.id];
    if (!g) return null;
    var hasSpot = !!(g.spots && g.spots.length);
    var hasFood = !!(g.foods && g.foods.length);
    if (!hasSpot && !hasFood && !g.fest) return null;
    return g;
  }
  function guideRow(kind, label, text) {
    var row = el('div', 'sg-row');
    row.setAttribute('data-kind', kind);
    row.appendChild(el('span', 'sg-k', label));
    row.appendChild(el('span', 'sg-v', text));
    return row;
  }
  function buildGuide(c, cls) {
    var g = cityGuideOf(c);
    if (!g) return null;
    var box = el('div', cls || 'slot-guide');
    if (g.spots && g.spots.length) box.appendChild(guideRow('spots', '🏞️ 가볼 만한 곳', g.spots.join(' · ')));
    if (g.foods && g.foods.length) box.appendChild(guideRow('foods', '🍽️ 꼭 먹을 음식', g.foods.join(' · ')));
    if (g.fest) box.appendChild(guideRow('fest', '🎉 대표 축제', g.fest));
    return box;
  }
  /* 뽑기 카드 안의 가이드 자리(#slotGuide)를 비우거나 채운다 */
  function slotPaintGuide(c) {
    var box = $('#slotGuide');
    if (!box) return;
    box.textContent = '';
    var fresh = buildGuide(c);
    if (!fresh) { box.hidden = true; return; }
    while (fresh.firstChild) box.appendChild(fresh.firstChild);
    box.hidden = false;
  }
  function slotVisitedMap() {
    var on = {};
    (S.mapRows || []).forEach(function (r) { if (r.visited) on[r.city_id] = true; });
    return on;
  }
  function slotPool() {
    if (!window.KOREA_MAP) return [];
    var on = slotVisitedMap();
    return KOREA_MAP.cities.filter(function (c) { return !on[c.id]; });
  }
  function slotCityEl() { return $('#slotCity'); }
  function slotPaintProv(c) {
    var p = $('#slotProv');
    if (!p) return;
    var s = c ? provShortOf(c.prov) : '';
    p.textContent = s;
    p.hidden = !s || (c && s === c.name);
  }
  /* 뽑힌 도시를 결과 카드에 그대로 반영(반짝임·힌트 없이) */
  function slotPaintPick(c) {
    var win = $('#slotWindow');
    var city = slotCityEl();
    if (!win || !city) return;
    win.classList.remove('idle', 'spin', 'hit');
    city.textContent = c.name;
    slotPaintProv(c);
    var acts = $('#slotActs');
    if (acts) acts.hidden = false;
  }
  function slotFlashPin(c) {
    var g = document.querySelector('#koreaSvg .city[data-id="' + c.id + '"]');
    if (!g) return false;
    Array.prototype.forEach.call(document.querySelectorAll('#koreaSvg .city.slot-hit'), function (x) { x.classList.remove('slot-hit'); });
    void g.getBoundingClientRect();
    g.classList.add('slot-hit');
    clearTimeout(SLOT.flashTimer);
    SLOT.flashTimer = setTimeout(function () { g.classList.remove('slot-hit'); }, 6400);
    return true;
  }
  function slotPinVisible(c) {
    var g = document.querySelector('#koreaSvg .city[data-id="' + c.id + '"]');
    var view = $('#v-map');
    if (!g || !view) return false;
    var gr = g.getBoundingClientRect(), vr = view.getBoundingClientRect();
    return gr.top >= vr.top + 6 && gr.bottom <= vr.bottom - 6;
  }
  function slotTick(i) {
    if (!SND.sfxOn) return;
    var c = sndCtx();
    if (!c) return;
    sndBeep(880 + (i % 4) * 70, c.currentTime + 0.001, 0.035, 0.12, 'triangle');
  }
  function slotReduced() {
    try { return !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches); } catch (e) { return false; }
  }
  function renderSlot() {
    var card = $('#slotCard');
    if (!card || !window.KOREA_MAP) return;
    var pool = slotPool();
    var cnt = $('#slotPool');
    if (cnt) cnt.textContent = pool.length ? ('안 가본 도시 ' + pool.length + '곳') : '90곳 모두 방문';
    var btn = $('#slotBtn');
    var city = slotCityEl();
    var hint = $('#slotHint');
    var acts = $('#slotActs');
    if (!pool.length) {
      SLOT.pick = null;
      card.classList.add('done');
      var win = $('#slotWindow');
      if (win) win.classList.remove('idle', 'spin', 'hit');
      if (city) city.textContent = '🎉 다 가봤어요';
      slotPaintProv(null);
      slotPaintGuide(null);
      if (btn) btn.disabled = true;
      if (acts) acts.hidden = true;
      if (hint) {
        hint.hidden = false;
        hint.textContent = '모든 도시에 자석이 꽂혀 있어요. 지도에서 한 곳을 눌러 방문을 취소하면 다시 뽑을 수 있어요.';
      }
      return;
    }
    card.classList.remove('done');
    if (btn) btn.disabled = false;
    if (SLOT.pick) { slotPaintPick(SLOT.pick); slotPaintGuide(SLOT.pick); return; }
    var w2 = $('#slotWindow');
    if (w2) w2.classList.add('idle');
    if (city) city.textContent = '다음 여행지는?';
    slotPaintProv(null);
    slotPaintGuide(null);
    if (acts) acts.hidden = true;
    if (hint) hint.hidden = true;
  }
  function slotShowResult(c) {
    SLOT.pick = c;
    slotPaintPick(c);
    slotPaintGuide(c);
    var win = $('#slotWindow');
    if (win) win.classList.add('hit');
    var hint = $('#slotHint');
    slotFlashPin(c);
    if (hint) {
      /* 핀이 화면에 안 보이면 어디를 내려야 하는지 살짝 알려 준다 */
      hint.hidden = slotPinVisible(c);
      hint.textContent = '🧲 지도를 조금 내리면 ' + c.name + ' 핀이 반짝여요';
    }
  }
  function slotFinish(c) {
    SLOT.spinning = false;
    var btn = $('#slotBtn');
    if (btn) btn.disabled = false;
    slotShowResult(c);
    try { sfxFanfare(false); } catch (e) {}
    try { if (navigator.vibrate) navigator.vibrate([12, 40, 18]); } catch (e) {}
    toast('🎲 ' + cityFullName(c) + ' 어때요?');
  }
  function slotSpin() {
    if (SLOT.spinning || !window.KOREA_MAP) return;
    var pool = slotPool();
    if (!pool.length) { renderSlot(); return; }
    var win = $('#slotWindow');
    var city = slotCityEl();
    if (!win || !city) return;
    SLOT.spinning = true;
    var btn = $('#slotBtn');
    if (btn) btn.disabled = true;
    win.classList.remove('idle', 'hit');
    win.classList.add('spin');
    var acts = $('#slotActs');
    if (acts) acts.hidden = true;
    var hint = $('#slotHint');
    if (hint) hint.hidden = true;
    slotPaintGuide(null);
    city.textContent = '';
    slotPaintProv(null);
    /* 같은 도시가 연달아 나오지 않게 방금 뽑은 곳은 후보에서 잠시 뺀다 */
    if (pool.length > 1 && SLOT.pick) {
      var rest = pool.filter(function (c) { return c.id !== SLOT.pick.id; });
      if (rest.length) pool = rest;
    }
    var winner = pool[Math.floor(Math.random() * pool.length)];
    var dur = slotReduced() ? 300 : 1350;
    var t0 = Date.now();
    var ticks = 0;
    (function step() {
      var t = Math.min(1, (Date.now() - t0) / dur);
      var c = (t >= 1) ? winner : pool[Math.floor(Math.random() * pool.length)];
      city.textContent = c.name;
      slotPaintProv(c);
      if (t < 1) slotTick(ticks++);
      if (t >= 1) { slotFinish(winner); return; }
      var gap = 44 + 118 * Math.pow(t, 2.1);   /* 점점 느려지며 멈춘다 */
      SLOT.timer = setTimeout(step, gap);
    })();
  }
  function slotOpenPlan() {
    if (!SLOT.pick) return;
    openPlanSheet(null, todayStr(), {
      place: cityFullName(SLOT.pick),
      title: SLOT.pick.name + ' 여행',
      afterSave: function () { setTab('diary'); }
    });
  }
  function slotOpenDetail() {
    if (!SLOT.pick) return;
    openCitySheet(SLOT.pick);
  }

  function onCity(c) {
    if (mapGestureBusy()) return;   /* v55 — 방금 확대·이동 제스처였으면 핀 톡으로 보지 않는다 */
    var row = mapRowOf(c.id);
    if (row && row.visited) { openCitySheet(c); return; }
    setVisited(c, true, null, '');
  }

  async function setVisited(c, visited, memo, visitedAt) {
    var payload = {
      room_code: S.code, city_id: c.id, city_name: c.name,
      visited: !!visited, memo: memo || '', visited_at: visitedAt || '',
      updated_at: new Date().toISOString()
    };
    var r = await sb.from('couple_map').upsert(payload, { onConflict: 'room_code,city_id' });
    if (r.error) { toast('저장 실패: ' + r.error.message); return; }
    await reloadMap();
    if (visited) toast('🧲 ' + c.name + ' 자석을 꽂았어요!');
    else toast(c.name + ' 방문을 취소했어요');
  }

  function openCitySheet(c) {
    var body = $('#sheetBody');
    body.textContent = '';
    body.className = '';
    body.classList.add('city-detail');
    var row = mapRowOf(c.id) || {};
    var seen = !!row.visited;
    var head = el('div', 'cd-head');
    head.appendChild(el('span', 'em', seen ? '🧲' : '📍'));
    var hb = el('div');
    hb.appendChild(el('b', null, c.name));
    hb.appendChild(el('span', null, ' · ' + (seen ? '다녀온 도시' : '아직 안 가본 도시')));
    head.appendChild(hb);
    body.appendChild(head);

    /* 🏞️🍽️🎉 이 도시에서 뭘 보고 뭘 먹고 언제 가면 좋은지 (v53) */
    var guide = buildGuide(c, 'city-guide');
    if (guide) body.appendChild(guide);

    /* 🧲 v73 — 에즈워즈 지도 마그넷 출시 지역이면 오프라인 매장/온라인 전용 안내를 바로 보여 준다 */
    var msr = msRegionsForCity(c.id);
    if (msr.length) {
      var mcnt = 0;
      msr.forEach(function (r) { mcnt += r.stores.length; });
      var mb = el('div', 'cd-magnet');
      mb.appendChild(el('span', 'cd-magnet-tx', mcnt > 0
        ? ('🧲 에즈워즈 지도 마그넷 출시 지역 · 오프라인 매장 ' + mcnt + '곳')
        : '🧲 에즈워즈 지도 마그넷 출시 지역 · 온라인 전용 (오프라인 미입점)'));
      var mbtn = el('button', 'cd-magnet-btn', mcnt > 0 ? '매장 보기' : '안내 보기');
      mbtn.type = 'button';
      mbtn.addEventListener('click', function () {
        closeSheet();
        msJumpRegion(msr[0].key);
      });
      mb.appendChild(mbtn);
      body.appendChild(mb);
    }

    /* 📸 v76 — 이 지역에 연결된 사진·교환일기 모아 보기 */
    body.appendChild(cityMemoriesBox(c));

    if (!seen) {
      var nn = el('p', 'dg-note', '🎲 랜덤 뽑기로 만난 도시예요. 다녀온 뒤에 여기에 날짜와 추억을 남기면 지도에 자석이 꽂혀요.');
      nn.style.margin = '0 2px 12px';
      body.appendChild(nn);
    }

    var prev = el('p', null, row.memo || '');
    if (row.memo) {
      var q = el('div', 'card');
      q.style.marginBottom = '12px';
      q.appendChild(el('div', null, '🧲 ' + row.memo));
      body.appendChild(q);
    }

    var f1 = el('div', 'f');
    f1.appendChild(el('label', null, '추억 메모'));
    var memo = el('textarea');
    memo.placeholder = '여기서 뭐 했는지 적어봐요 (예: 첨성대 야경, 월정교 산책)';
    memo.value = row.memo || '';
    memo.maxLength = 200;
    f1.appendChild(memo);
    body.appendChild(f1);

    var f2 = el('div', 'f');
    f2.appendChild(el('label', null, '다녀온 날'));
    var when = el('input');
    when.type = 'date';
    when.value = row.visited_at || (row.updated_at ? String(row.updated_at).slice(0, 10) : todayStr());
    f2.appendChild(when);
    body.appendChild(f2);

    var acts = el('div', 'acts');
    var del = el('button', 'danger', '방문 취소');
    del.type = 'button';
    del.addEventListener('click', async function () {
      closeSheet();
      await setVisited(c, false, '', '');
    });
    var ok = el('button', 'ok', seen ? '저장' : '다녀온 도시로 기록');
    ok.type = 'button';
    ok.addEventListener('click', async function () {
      await setVisited(c, true, memo.value.trim(), when.value);
      closeSheet();
    });
    acts.appendChild(seen ? del : ok);
    if (seen) acts.appendChild(ok);
    body.appendChild(acts);
    openSheet();
  }

  /* ══════════════ 시트 공통 ══════════════ */
  /* 시트를 열고 닫을 때마다 번호를 올린다 — 늦게 도착한 포커스/지연 작업이
     이미 닫힌 시트를 다시 건드리지 않게 하는 표시로 쓴다. */
  var sheetSeq = 0;
  function sheetOpenNow() { return $('#sheet').classList.contains('on'); }
  function openSheet() {
    sheetSeq++;
    /* 톡 입력창에 커서가 있으면 먼저 키보드를 내린다 — 시트가 키보드에 깔리지 않게 */
    var a = document.activeElement;
    if (a && a.id === 'chatInput' && a.blur) a.blur();
    $('#sheet').classList.add('on');
    $('#backdrop').classList.add('on');
    document.body.classList.add('sheet-open');
    try { $('#sheet').scrollTop = 0; $('#sheetBody').scrollTop = 0; } catch (e) {}
    queueKeyboardLayout();
  }
  function closeSheet() {
    sheetSeq++;
    avSheetSide = null;
    avSheetPaint = null;
    $('#sheet').classList.remove('on');
    $('#backdrop').classList.remove('on');
    $('#sheetBody').className = '';
    document.body.classList.remove('sheet-open');
    var sh = $('#sheet');
    if (sh) sh.style.removeProperty('transform');
    /* 시트 안 입력창에 커서가 있었으면 키보드도 함께 내린다 (톡 입력창은 그대로 둔다) */
    var a = document.activeElement;
    if (a && a !== document.body && sh && sh.contains(a) && a.blur) a.blur();
    queueKeyboardLayout();
    setTimeout(function () { if (!kbOpen) fitAppHeight(); }, 80);
    /* 닫힌 뒤에는 내용도 비워 둔다 (숨은 입력창이 남지 않게) */
    setTimeout(function () {
      if (sheetOpenNow()) return;
      var b = $('#sheetBody');
      if (b) { b.textContent = ''; b.className = ''; }
    }, 340);
  }

  /* ══════════════ 설정 / 방 만들기 / 사용법 ══════════════ */
  /* 설정 시트의 '이름 + 동물 이모지' 칸 — 저장하면 '이름 🐰' 형태로 nick_a/nick_b 에 한 번에 들어간다
     (DB 컬럼을 늘리지 않아도 되고, 상대의 옛 화면에서도 이름이 그대로 보인다) */
  function nameEmojiField(host, side) {
    var row = el('div', 'name-row');
    var inp = el('input');
    inp.value = nameOf(side);
    inp.maxLength = 12;
    inp.placeholder = side === 'a' ? '나' : '자기';
    row.appendChild(inp);
    host.appendChild(row);
    var chips = el('div', 'emoji-chips');
    var picked = emojiOf(side);
    var chipEls = [];
    ANIMAL_PRESETS.forEach(function (em) {
      var c = el('button', 'emoji-chip' + (em === picked ? ' on' : ''), em);
      c.type = 'button';
      c.setAttribute('aria-label', '동물 이모지 ' + em);
      c.addEventListener('click', function () {
        picked = em;
        chipEls.forEach(function (n) { n.classList.toggle('on', n === c); });
      });
      chipEls.push(c);
      chips.appendChild(c);
    });
    host.appendChild(chips);
    return {
      value: function () {
        var nm = (inp.value || '').trim() || (side === 'a' ? '나' : '자기');
        return nm + ' ' + picked;
      }
    };
  }

  /* 설정 시트의 '프로필 사진' 칸 — 고르면 바로 400px 로 줄여 올리고 방에 저장한다.
     저장되면 상대 폰에도 Realtime 으로 바로 바뀐다. */
  async function uploadAvatar(side, file) {
    if (!sb || !S.code) throw new Error('연결을 확인해 주세요');
    var blob = await compressImage(file, 400);
    var path = safeRoomKey(S.code) + '/avatar-' + sideKey(side) + '-' + Date.now() + '-' +
      Math.random().toString(36).slice(2, 8) + '.jpg';
    var up = await sb.storage.from(BUCKET).upload(path, blob, { contentType: 'image/jpeg', upsert: false });
    if (up.error) throw new Error('사진 업로드 실패: ' + up.error.message);
    var pub = sb.storage.from(BUCKET).getPublicUrl(path);
    var url = (pub && pub.data && pub.data.publicUrl) || '';
    if (!url) throw new Error('사진 주소를 받지 못했어요');
    return url;
  }
  async function setAvatar(side, url) {
    var key = 'avatar_' + sideKey(side);
    var patch = {};
    patch[key] = String(url || '');
    var r = await sb.from('couple_rooms').update(patch).eq('room_code', S.code);
    if (r.error) throw new Error(r.error.message);
    if (S.room) S.room[key] = patch[key];
    renderAll();
  }
  function avatarField(host, side) {
    var row = el('div', 'av-row');
    var prev = el('div', 'av-prev');
    var im = el('img');
    im.src = avatarUrl(side);
    im.alt = nickLine(side) + ' 프로필 사진';
    prev.appendChild(im);
    row.appendChild(prev);

    var col = el('div', 'av-col');
    var file = el('input');
    file.type = 'file';
    file.accept = 'image/*';
    file.style.display = 'none';
    var pick = el('button', 'btn-ghost av-pick', '📷 사진 변경');
    pick.type = 'button';
    pick.addEventListener('click', function () { file.click(); });
    var reset = el('button', 'btn-ghost av-reset', '🎨 기본 캐릭터로 되돌리기');
    reset.type = 'button';
    reset.addEventListener('click', async function () {
      reset.disabled = true;
      try {
        await setAvatar(side, '');
        im.src = avatarUrl(side);
        toast('🎨 기본 캐릭터로 되돌렸어요');
      } catch (e) {
        toast('실패: ' + ((e && e.message) || e));
      }
      reset.disabled = false;
    });
    file.addEventListener('change', async function () {
      var f = file.files && file.files[0];
      file.value = '';
      if (!f) return;
      pick.disabled = true;
      pick.textContent = '올리는 중…';
      try {
        var url = await uploadAvatar(side, f);
        await setAvatar(side, url);
        im.src = url;
        toast('📷 프로필 사진을 바꿨어요');
      } catch (e) {
        toast(String((e && e.message) || e));
      }
      pick.disabled = false;
      pick.textContent = '📷 사진 변경';
    });
    col.appendChild(pick);
    col.appendChild(reset);
    row.appendChild(col);
    row.appendChild(file);
    host.appendChild(row);
    host.appendChild(el('p', 'av-hint', '동그랗게 꽉 차게 잘려 보여요. 바꾸면 상대 폰에도 바로 보여요.'));
  }

  /* ══════════════ 톡방 아바타 → 프로필 사진 시트 (v37) ══════════════ */
  /* 톡방에서 말풍선 옆 아바타(.who)를 톡 치면 열린다. 지금 사진을 120px 원으로
     크게 보여 주고, 그 자리에서 앨범 사진으로 바꾸거나 기본 일러스트로 되돌린다.
     저장은 설정 시트와 똑같은 길(uploadAvatar → couple_rooms.avatar_a/b)을 쓰므로
     사진을 바꾸면 톡 아바타 전부와 설정 미리보기까지 바로 같이 바뀐다. */
  var avSheetSide = null;
  var avSheetPaint = null;
  function hasCustomAvatar(side) {
    return !!(S.room && String(S.room['avatar_' + sideKey(side)] || '').trim());
  }
  /* 상대 폰에서 사진이 바뀌면(Realtime) 시트를 연 채로 미리보기도 따라 바뀐다 */
  function refreshAvatarSheet() {
    if (avSheetSide && avSheetPaint && sheetOpenNow()) {
      try { avSheetPaint(); } catch (e) {}
    }
  }
  function openAvatarSheet(side) {
    var sd = sideKey(side);
    var body = $('#sheetBody');
    body.textContent = '';
    body.className = 'av-sheet';

    body.appendChild(el('h3', null, emojiOf(sd) + ' ' + nameOf(sd) + ' 프로필 사진'));

    var big = el('div', 'av-big');
    var em = el('span', 'av-big-em', emojiOf(sd));
    var im = el('img');
    im.alt = '';
    im.decoding = 'async';
    im.addEventListener('error', function () { im.hidden = true; em.hidden = false; });
    big.appendChild(em);
    big.appendChild(im);
    body.appendChild(big);

    var cap = el('p', 'av-cap');
    body.appendChild(cap);

    var acts = el('div', 'av-acts');
    var file = el('input');
    file.type = 'file';
    file.accept = 'image/*';
    file.style.display = 'none';

    var pick = el('button', 'btn-primary', '📷 앨범에서 사진 변경');
    pick.type = 'button';
    pick.addEventListener('click', function () { file.click(); });

    var reset = el('button', 'btn-ghost', '🎨 기본 일러스트로 되돌리기');
    reset.type = 'button';

    var close = el('button', 'btn-ghost', '닫기');
    close.type = 'button';
    close.addEventListener('click', closeSheet);

    function paint() {
      var custom = hasCustomAvatar(sd);
      em.hidden = true;
      im.hidden = false;
      im.src = avatarUrl(sd);
      cap.textContent = custom
        ? '지금은 올린 사진을 쓰고 있어요'
        : '지금은 기본 일러스트(' + emojiOf(sd) + ')를 쓰고 있어요';
      reset.hidden = !custom;
    }

    file.addEventListener('change', async function () {
      var f = file.files && file.files[0];
      file.value = '';
      if (!f) return;
      var label = pick.textContent;
      pick.disabled = true;
      pick.textContent = '올리는 중…';
      try {
        var url = await uploadAvatar(sd, f);
        await setAvatar(sd, url);       /* S.room 갱신 + renderAll() → 톡 아바타 전부 즉시 반영 */
        paint();
        toast('📷 ' + nameOf(sd) + ' 프로필 사진을 바꿨어요');
      } catch (e) {
        toast(String((e && e.message) || e));
      }
      pick.disabled = false;
      pick.textContent = label;
    });

    reset.addEventListener('click', async function () {
      reset.disabled = true;
      try {
        await setAvatar(sd, '');
        paint();
        toast('🎨 기본 일러스트로 되돌렸어요');
      } catch (e) {
        toast('실패: ' + ((e && e.message) || e));
      }
      reset.disabled = false;
    });

    acts.appendChild(pick);
    acts.appendChild(reset);
    acts.appendChild(close);
    acts.appendChild(file);
    body.appendChild(acts);
    body.appendChild(el('p', 'av-note', '동그랗게 꽉 차게 잘려 보여요. 바꾸면 상대 폰에도 바로 보여요.'));

    avSheetSide = sd;
    avSheetPaint = paint;
    paint();
    openSheet();
  }

  function openSettings() {
    var body = $('#sheetBody');
    body.textContent = '';
    body.appendChild(el('h3', null, isSolo() ? '⚙️ 혼자 테스트 방 설정' : '⚙️ 우리 방 설정'));

    /* v64 — 혼자 테스트 방 안내 · 정식 커플 방으로 전환 */
    if (isSolo()) {
      var soloBox = el('div', 'solo-note');
      soloBox.appendChild(el('b', null, '🧪 지금은 혼자 테스트 중이에요'));
      soloBox.appendChild(el('p', null, '상대방 없이 이 기기에서만 쓰는 임시 테스트 방이에요. 일반 사용자 권한으로 동작하고 다른 커플 방의 기록은 보이지 않아요.'));
      var soloGo = el('button', 'btn-ghost solo-go', '💕 정식 커플 방 만들기 (전환)');
      soloGo.type = 'button';
      soloGo.addEventListener('click', soloToOfficial);
      soloBox.appendChild(soloGo);
      body.appendChild(soloBox);
    }

    var f0 = el('div', 'f');
    f0.appendChild(el('label', null, isSolo() ? '방 코드 (혼자 테스트용 임시 코드)' : '방 코드 (둘만 아는 주소)'));
    var codeIn = el('input');
    codeIn.value = S.code;
    codeIn.readOnly = true;
    codeIn.style.background = '#f2f4f6';
    f0.appendChild(codeIn);
    body.appendChild(f0);

    var fA = el('div', 'f');
    fA.appendChild(el('label', null, '내 이름 · 동물 (' + (S.me === 'a' ? 'A' : 'B') + ')'));
    var meSide = S.me;
    var nA = nameEmojiField(fA, meSide);
    body.appendChild(fA);

    var fB = el('div', 'f');
    fB.appendChild(el('label', null, '상대 이름 · 동물 (' + (S.me === 'a' ? 'B' : 'A') + ')'));
    var youSide = partnerSide();
    var nB = nameEmojiField(fB, youSide);
    body.appendChild(fB);

    var fAva = el('div', 'f');
    fAva.appendChild(el('label', null, '내 프로필 사진'));
    /* 여기 아래 avatarField 는 설정 시트용. 톡방 아바타를 누르면 열리는
       프로필 사진 시트(openAvatarSheet)는 같은 uploadAvatar/setAvatar 를 쓴다. */
    avatarField(fAva, meSide);
    body.appendChild(fAva);

    var fAva2 = el('div', 'f');
    fAva2.appendChild(el('label', null, '상대 프로필 사진 (' + nameOf(youSide) + ')'));
    avatarField(fAva2, youSide);
    body.appendChild(fAva2);

    var f1 = el('div', 'f');
    f1.appendChild(el('label', null, '처음 만난 날'));
    var start = el('input');
    start.type = 'date';
    start.value = S.room.start_date || '';
    f1.appendChild(start);
    var quick = el('div');
    quick.style.cssText = 'display:flex;gap:6px;margin-top:6px';
    /* v61 — .btn-ghost 가 width:100% 라 flex:0 0 auto 로 두면 두 버튼이 각각 100% 폭을
       차지해 시트가 오른쪽으로 삐져나갔다(설정 시트 가로 722px). 같은 줄에서 반씩 나눈다. */
    var qToday = el('button', 'btn-ghost', '오늘로');
    qToday.type = 'button';
    qToday.style.cssText = 'padding:8px;font-size:12.5px;flex:1 1 0;width:auto;min-width:0';
    qToday.addEventListener('click', function () { start.value = todayStr(); });
    var qClear = el('button', 'btn-ghost', '비우기');
    qClear.type = 'button';
    qClear.style.cssText = 'padding:8px;font-size:12.5px;flex:1 1 0;width:auto;min-width:0';
    qClear.addEventListener('click', function () { start.value = ''; });
    quick.appendChild(qToday); quick.appendChild(qClear);
    f1.appendChild(quick);
    body.appendChild(f1);

    /* 🎂 생년월일 — 띠·별자리 궁합과 생일 D-day (v40) */
    var fB1 = el('div', 'f');
    fB1.appendChild(el('label', null, '🎂 내 생년월일 (' + nameOf(meSide) + ')'));
    var birthMe = el('input');
    birthMe.type = 'date';
    birthMe.max = todayStr();
    birthMe.value = birthOf(meSide);
    fB1.appendChild(birthMe);
    body.appendChild(fB1);

    var fB2 = el('div', 'f');
    fB2.appendChild(el('label', null, '🎂 상대 생년월일 (' + nameOf(youSide) + ')'));
    var birthYou = el('input');
    birthYou.type = 'date';
    birthYou.max = todayStr();
    birthYou.value = birthOf(youSide);
    fB2.appendChild(birthYou);
    body.appendChild(fB2);

    var bNote = el('p', null, '생년월일을 넣으면 「오늘의 커플 운세」가 띠(12간지)·별자리까지 맞춰 더 정밀해지고, 우리 탭에 서로의 생일 D-day 가 보여요.');
    bNote.style.cssText = 'font-size:11.5px;color:#8d97a3;line-height:1.45;margin:-6px 2px 12px';
    body.appendChild(bNote);

    /* 📍 동네 — 「우리」 탭 실시간 날씨 카드 (v42) */
    var fRegA = el('div', 'f');
    fRegA.appendChild(el('label', null, '📍 내 동네 (' + nameOf(meSide) + ')'));
    var regMe = wxSelect(wxRegionId(meSide));
    fRegA.appendChild(regMe);
    body.appendChild(fRegA);

    var fRegB = el('div', 'f');
    fRegB.appendChild(el('label', null, '📍 상대 동네 (' + nameOf(youSide) + ')'));
    var regYou = wxSelect(wxRegionId(youSide));
    fRegB.appendChild(regYou);
    body.appendChild(fRegB);

    var rNote = el('p', null, '동네를 고르면 「우리」 탭에 지금 기온·오늘 최저/최고·강수확률이 뜨고 15분마다 자동으로 최신화돼요.');
    rNote.style.cssText = 'font-size:11.5px;color:#8d97a3;line-height:1.45;margin:-6px 2px 12px';
    body.appendChild(rNote);

    /* ❄️ 겨울 눈 내림 — 화면 위로 작은 눈송이 (v58) */
    var fSnow = el('div', 'f snow-set');
    var snowRow = el('div', 'snow-row');
    snowRow.appendChild(el('span', 'snow-lb', '❄️ 겨울 눈 내리기'));
    snowRow.appendChild(el('span', 'snow-state', SNOW.on ? '켜짐' : '꺼짐'));
    var snowSw = el('button', 'snow-sw' + (SNOW.on ? ' on' : ''));
    snowSw.type = 'button';
    snowSw.setAttribute('data-snow', '1');
    snowSw.setAttribute('aria-pressed', SNOW.on ? 'true' : 'false');
    snowSw.setAttribute('aria-label', '겨울 눈 내리기');
    snowSw.addEventListener('click', snowToggle);
    snowRow.appendChild(snowSw);
    fSnow.appendChild(snowRow);
    var sNote = el('p', null, '켜 두면 화면 위로 작은 눈송이가 천천히 내려요(터치는 그대로). 12·1·2월에는 처음부터 조용히 내립니다.');
    sNote.style.cssText = 'font-size:11.5px;color:#8d97a3;line-height:1.45;margin:7px 2px 0';
    fSnow.appendChild(sNote);
    body.appendChild(fSnow);

    var f2 = el('div', 'f');
    f2.appendChild(el('label', null, 'PIN (둘만 아는 4자리)'));
    var pin = el('input');
    pin.value = S.pin;
    pin.inputMode = 'numeric';
    pin.maxLength = 8;
    f2.appendChild(pin);
    body.appendChild(f2);

    /* 혼자 테스트 방은 상대가 없으니 초대 링크를 만들지 않는다 (정식 커플 방으로 바꿔야 생긴다) */
    if (!isSolo()) {
      var share = el('button', 'btn-ghost', '🔗 우리 방 링크 복사');
      share.type = 'button';
      share.style.marginBottom = '10px';
      share.addEventListener('click', async function () {
        /* 받는 사람(자기)이 바로 열리도록 방 코드·PIN·화면까지 링크에 담는다.
           링크를 열면 자동 로그인되고, 그 상태로 홈 화면에 추가하면 계속 유지된다. */
        var url = location.origin + location.pathname +
          '?room=' + encodeURIComponent(S.code) +
          '&pin=' + encodeURIComponent(S.pin) +
          '&me=' + partnerSide();
        try {
          await navigator.clipboard.writeText(url);
          toast('로그인 링크를 복사했어요 — 자기한테 보내주세요');
        } catch (e) {
          toast(url);
        }
      });
      body.appendChild(share);
    }

    /* (2027-01-01) 방 안 설정에서도 도움말·문의·개인정보처리방침으로 갈 수 있게 */
    var infoRow = el('div');
    infoRow.style.cssText = 'margin:2px 0 8px;font-size:12.5px;color:#8d97a3;line-height:1.6';
    infoRow.appendChild(el('span', null, '앱 정보 · 문의: '));
    var aSup2 = el('a', null, '도움말·문의');
    aSup2.href = 'support.html';
    aSup2.style.cssText = 'color:#e0396b;font-weight:700;text-decoration:underline';
    var aPri2 = el('a', null, '개인정보처리방침');
    aPri2.href = 'privacy-policy.html';
    aPri2.style.cssText = 'color:#e0396b;font-weight:700;text-decoration:underline';
    infoRow.appendChild(aSup2);
    infoRow.appendChild(el('span', null, ' · '));
    infoRow.appendChild(aPri2);
    body.appendChild(infoRow);

    var acts = el('div', 'acts');
    var out = el('button', 'danger', '나가기');
    out.type = 'button';
    out.addEventListener('click', leaveRoom);
    var ok = el('button', 'ok', '저장');
    ok.type = 'button';
    ok.addEventListener('click', async function () {
      var patch = { start_date: start.value || '' };
      if (pin.value.trim()) patch.pin = pin.value.trim();
      patch['nick_' + meSide] = nA.value();
      patch['nick_' + youSide] = nB.value();
      patch['birth_' + meSide] = birthMe.value || '';
      patch['birth_' + youSide] = birthYou.value || '';
      patch['region_' + meSide] = regMe.value || '';
      patch['region_' + youSide] = regYou.value || '';
      if (patch.pin) S.pin = patch.pin;
      if (patch.nick_a) S.room.nick_a = patch.nick_a;
      if (patch.nick_b) S.room.nick_b = patch.nick_b;
      saveSession();
      closeSheet();
      await saveCycle(patch);
    });
    acts.appendChild(out); acts.appendChild(ok);
    body.appendChild(acts);
    openSheet();
  }

  function openHelp() {
    var body = $('#sheetBody');
    body.textContent = '';
    body.appendChild(el('h3', null, '💡 사용법'));
    var items = [
      ['💬 톡', '메시지 앱처럼 바로 대화하고, 😊 버튼으로 12종 이모티콘을 보낼 수 있어요. 입력창 안 ✨ 를 누르면 보내기 전에 맞춤법·띄어쓰기를 다듬어 주고(원래 문장 → 교정 문장, [적용] 을 눌러야 바뀌어요), 보낸 톡도 ⋯ 로 수정할 때 ✨ 맞춤법 교정을 쓸 수 있어요. 말풍선을 톡 치면 ❤️·🥰·👍 같은 공감을 남길 수 있고, 같은 걸 한 번 더 누르면 취소돼요.'],
      ['📸 피드', '사진과 한 줄 코멘트를 올리고 좋아요·댓글로 반응해요.'],
      ['🌸 주기', '마지막 생리 시작일과 주기를 넣으면 생리·가임기·배란일·안전한 날이 달력에 색으로 나와요. 예상일은 입력한 기록으로 계산한 참고용이라 의학적 진단이나 피임 보증이 아니에요 — 피임·건강 관리는 의사와 상담해 주세요.'],
      ['🗺️ 지도', '도시를 콕 찍으면 자석이 꽂히고 권역이 색칠돼요. 다시 찍으면 메모와 다녀온 날을 남길 수 있어요.'],
      ['📞 무료통화', '상단 📞 을 누르면 둘만 음성통화가 걸려요. 처음 한 번만 마이크를 허용하면 되고 통화료는 없어요. 상대가 앱을 열어 둔 상태에서만 바로 벨이 울리고, 앱을 닫아 두었으면 잠금화면에 「📞 무료통화 요청이 왔어요」 알림만 가요 — 알림을 보고 앱을 연 뒤 다시 걸어 주세요.'],
      ['📱 홈 화면', '아이폰 사파리는 공유 → 홈 화면에 추가, 안드로이드는 크롬 메뉴 → 홈 화면에 추가를 누르면 앱처럼 열려요.']
    ];
    items.forEach(function (it) {
      var d = el('div');
      d.style.cssText = 'margin-bottom:14px';
      var b = el('b', null, it[0]);
      b.style.cssText = 'font-size:14px;display:block;margin-bottom:3px';
      var p = el('p', null, it[1]);
      p.style.cssText = 'font-size:13px;color:#6b7684;line-height:1.55;margin:0';
      d.appendChild(b); d.appendChild(p);
      body.appendChild(d);
    });
    /* (2027-01-01) 앱 안에서도 고객지원·개인정보처리방침 페이지로 갈 수 있게 */
    var foot = el('div');
    foot.style.cssText = 'margin:2px 0 6px;font-size:12.5px;color:#8d97a3;line-height:1.6';
    foot.appendChild(el('span', null, '앱 정보 · 문의: '));
    var aSup = el('a', null, '도움말·문의');
    aSup.href = 'support.html';
    aSup.style.cssText = 'color:#e0396b;font-weight:700;text-decoration:underline';
    var aPri = el('a', null, '개인정보처리방침');
    aPri.href = 'privacy-policy.html';
    aPri.style.cssText = 'color:#e0396b;font-weight:700;text-decoration:underline';
    foot.appendChild(aSup);
    foot.appendChild(el('span', null, ' · '));
    foot.appendChild(aPri);
    body.appendChild(foot);
    var acts = el('div', 'acts');
    var ok = el('button', 'ok', '확인');
    ok.type = 'button';
    ok.addEventListener('click', closeSheet);
    acts.appendChild(ok);
    body.appendChild(acts);
    openSheet();
  }

  /* ══════════════ 무료 음성통화 (WebRTC + Supabase Realtime Broadcast) ══════════════
     · 시그널링: 방별 Realtime 채널 `call:r_xxxxxxxx` 의 broadcast
       (invite / accept / decline / busy / offer / answer / ice / hangup)
     · 음성은 브라우저끼리 P2P(WebRTC)로 오가서 서버 요금이 없다.
       v38 — P2P 가 막히는 대칭형 NAT(한국 5G/LTE·CGNAT)에서는 무료 TURN 중계로 넘어간다.
     · 상대가 앱을 닫아 두면 Realtime 을 못 받으므로 잠금화면 푸시로 알린다.
       (아이폰 홈 화면 앱은 CallKit 이 없어 벨이 울리진 않고, 알림을 보고 들어와 다시 걸어야 한다) */
  var CALL_RING_MS = 45000;
  /* 통화 벨이 도는 동안 잠금화면 알림을 5초 간격으로 다시 울린다(최대 4번).
     아이폰 흄 화면 앱은 CallKit 이 없어 벨이 울리지 않으므로, 상대가 앱을 닫아 두었을 때
     알림 한 번만 보고 지나치지 않게 여러 번 울려 준다. sw.js 의 renotify 로 매번 진동한다. */
  var CALL_PUSH_EVERY_MS = 5000;
  var CALL_PUSH_MAX = 4;
  var CALL_PUSH_TEXT = [
    '📞 무료통화 요청이 왔어요! 앱을 열어 받아 주세요',
    '📞 아직 벨이 울리고 있어요 — 앱을 열어 받아 주세요',
    '📞 통화 요청이 계속 울려요! 받아 줄 수 있나요?',
    '📞 마지막 벨이에요 — 지금 앱을 열면 받을 수 있어요'
  ];

  /* ── TURN 중계 (v38) ─────────────────────────────────────────────────────────
     이동통신사 5G/LTE 는 대칭형 NAT(CGNAT)라 두 폰이 서로의 공인 IP 로 못 들어간다.
     그때는 TURN(RFC 5766)이 음성 패킷을 대신 중계해야 통화가 뚫린다.
     아래 두 곳은 2026-12-14 실제 브라우저에서 릴레이 후보 생성 + 데이터 통과까지 확인했다.
       · QuickBlox 공개 TURN — IPv4 릴레이, TCP 3478 왕복 141ms 로 가장 빨랐다.
       · evan-brass 공개 TURN — 443 TLS 까지 열려 있어, 3478 이 막힌 망(회사·학교 와이파이)의 마지막 길.
     통신사가 UDP 3478 을 열어 주면 그 경로(가장 빠름)를, 막으면 TCP·TLS 로 알아서 내려간다. */
  var TURN_FREE = {
    qb: { username: 'quickblox', credential: 'baccb97ba2d92d71e26eb9886da5f1e0' },
    eb: { username: 'guest', credential: 'password' }
  };
  /* Metered.ca 무료 플랜(월 20GB)을 쓰고 싶으면 여기에 앱 이름과 API 키만 넣으면 된다.
     비워 두면 위 공개 TURN 만으로 동작하고, 채워 두면 통화 직전에 최신 자격증명을 받아
     목록 맨 앞에 붙인다(자격증명이 만료되지 않게). */
  var TURN_METERED = { app: '', key: '', at: 0, busy: false };
  var TURN_SERVERS = [
    { urls: 'turn:turn.quickblox.com:3478?transport=udp', username: TURN_FREE.qb.username, credential: TURN_FREE.qb.credential },
    { urls: 'turn:turn.quickblox.com:3478?transport=tcp', username: TURN_FREE.qb.username, credential: TURN_FREE.qb.credential },
    { urls: 'turns:turn.evan-brass.net:443?transport=tcp', username: TURN_FREE.eb.username, credential: TURN_FREE.eb.credential },
    { urls: 'turn:turn.evan-brass.net:3478?transport=tcp', username: TURN_FREE.eb.username, credential: TURN_FREE.eb.credential },
    { urls: 'turn:turn.evan-brass.net:3478?transport=udp', username: TURN_FREE.eb.username, credential: TURN_FREE.eb.credential }
  ];
  /* STUN 은 내 공인 IP·NAT 종류를 알아보는 용도(직통 경로), TURN 은 막혔을 때의 중계 경로 */
  var CALL_ICE = {
    iceServers: [
      { urls: 'stun:stun.l.google.com:19302' },
      { urls: 'stun:stun1.l.google.com:19302' },
      { urls: 'stun:stun2.l.google.com:19302' },
      { urls: 'stun:stun3.l.google.com:3478' },
      { urls: 'stun:stun.cloudflare.com:3478' },
      { urls: 'stun:global.stun.twilio.com:3478' }
    ].concat(TURN_SERVERS),
    iceCandidatePoolSize: 2,
    bundlePolicy: 'max-bundle'
  };
  var call = {
    chan: null, joined: false, peerOnline: false,
    state: 'idle', role: null, peer: null,
    pc: null, local: null, remote: null,
    callId: '', startedAt: 0, timer: null,
    muted: false, pendingIce: [],
    inviteTimer: null, retryTimer: null, pushTimer: null, ringTimer: null, ringCtx: null,
    audioPlaying: false, unlocked: false, iceRetry: false, iceTimer: null,
    cands: { host: 0, srflx: 0, relay: 0 }, actx: null, waNode: null
  };

  function callEl(id) { return document.getElementById(id); }
  function callChannelName() { return 'call:' + safeRoomKey(S.code); }

  /* ── 통화 소리 (iOS·iPadOS 무음 버그 대응) ──
     iOS/iPadOS 사파리는 "사용자 제스처" 안에서 그 오디오 요소로 한 번이라도 소리를 내야
     나중에 WebRTC 로 들어오는 상대 음성을 재생해 준다. 제스처 밖(ontrack·시그널링 콜백)
     에서 부른 play() 는 조용히 무시되어 '연결됐는데 소리가 없는' 상태가 된다.
     → 버튼을 누르는 그 순간 무음 WAV 로 파이프라인을 미리 열어 두고(unlock),
       상대 음성이 도착하면 다시 play() 한다. */
  var silentWavUrl = '';
  function silentWav() {
    if (silentWavUrl) return silentWavUrl;
    try {
      var sr = 8000, n = 1600;                       /* 0.2초 무음 */
      var buf = new ArrayBuffer(44 + n * 2);
      var v = new DataView(buf);
      var str = function (off, s) { for (var i = 0; i < s.length; i++) v.setUint8(off + i, s.charCodeAt(i)); };
      str(0, 'RIFF'); v.setUint32(4, 36 + n * 2, true); str(8, 'WAVE');
      str(12, 'fmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
      v.setUint32(24, sr, true); v.setUint32(28, sr * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true);
      str(36, 'data'); v.setUint32(40, n * 2, true);
      silentWavUrl = URL.createObjectURL(new Blob([buf], { type: 'audio/wav' }));
    } catch (e) { silentWavUrl = ''; }
    return silentWavUrl;
  }
  function ensureAudioEl() {
    var au = callEl('remoteAudio');
    if (!au) return null;
    if (!au.__cdWired) {
      au.__cdWired = true;
      au.playsInline = true;
      au.setAttribute('playsinline', '');
      au.setAttribute('webkit-playsinline', '');
      au.autoplay = true;
      au.volume = 1;
      au.addEventListener('playing', function () { call.audioPlaying = true; setCallSoundUi(); });
      au.addEventListener('pause', function () { call.audioPlaying = false; setCallSoundUi(); });
    }
    return au;
  }
  function sharedAudioCtx() {
    try {
      var AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return null;
      if (!call.actx) call.actx = new AC();
      if (call.actx.state === 'suspended' && call.actx.resume) {
        var r = call.actx.resume();
        if (r && r.catch) r.catch(function () {});
      }
      return call.actx;
    } catch (e) { return null; }
  }
  /* 제스처 안에서 부른다 — 오디오 요소·오디오 컨텍스트 둘 다 열어 둔다 */
  function unlockCallAudio() {
    var au = ensureAudioEl();
    if (au) {
      try {
        au.muted = false;
        au.volume = 1;
        if (!au.srcObject) {
          if (!au.getAttribute('src')) { var u = silentWav(); if (u) au.src = u; }
          au.loop = true;
          var pr = au.play();
          if (pr && pr.catch) pr.catch(function () {});
        }
      } catch (e) {}
    }
    var ctx = sharedAudioCtx();
    if (ctx) {
      try {
        var buf = ctx.createBuffer(1, 1, 22050);
        var src = ctx.createBufferSource();
        src.buffer = buf; src.connect(ctx.destination); src.start(0);
      } catch (e) {}
      call.unlocked = true;
    }
  }
  /* 통화를 못 하게 됐을 때 열어 둔 무음 재생을 돌려놓는다 (음악·다른 소리를 막지 않게) */
  function releaseSilentAudio() {
    var au = callEl('remoteAudio');
    if (!au || au.srcObject) return;
    try { au.pause(); au.loop = false; if (au.getAttribute('src')) au.removeAttribute('src'); } catch (e) {}
  }
  function attachRemoteStream(stream) {
    var au = ensureAudioEl();
    if (!au || !stream) return;
    try {
      au.loop = false;
      if (au.getAttribute('src')) au.removeAttribute('src');
      au.muted = false;
      au.volume = 1;
      au.srcObject = stream;
    } catch (e) {}
    playRemoteAudio(0);
  }
  function playRemoteAudio(retry) {
    var au = ensureAudioEl();
    if (!au || !au.srcObject) return;
    var pr = null;
    try { pr = au.play(); } catch (e) { pr = null; }
    var check = function () {
      call.audioPlaying = !au.paused;
      setCallSoundUi();
      if (!call.audioPlaying && (retry || 0) < 4) {
        setTimeout(function () { playRemoteAudio((retry || 0) + 1); }, 600);
      }
    };
    if (pr && pr.then) {
      pr.then(check).catch(function () {
        call.audioPlaying = false;
        setCallSoundUi();
        if ((retry || 0) < 4) setTimeout(function () { playRemoteAudio((retry || 0) + 1); }, 600);
      });
    } else {
      setTimeout(check, 120);
    }
  }
  /* 오디오 요소로 소리가 나오지 않을 때의 마지막 수단 — 상대 음성을 Web Audio 로 바로 스피커에 보낸다 */
  function routeViaWebAudio(stream) {
    try {
      var ctx = sharedAudioCtx();
      if (!ctx || !stream) return false;
      if (call.waNode) { try { call.waNode.disconnect(); } catch (e) {} call.waNode = null; }
      var src = ctx.createMediaStreamSource(stream);
      var gain = ctx.createGain();
      gain.gain.value = 1;
      src.connect(gain);
      gain.connect(ctx.destination);
      call.waNode = src;
      return true;
    } catch (e) { return false; }
  }
  /* 사용자가 누르는 「소리 켜기」 — 제스처 안에서 다시 재생을 시도한다 */
  function fixCallSound() {
    unlockCallAudio();
    var au = ensureAudioEl();
    var stream = au && au.srcObject;
    if (!stream) { toast('아직 상대 소리가 오지 않았어요'); return; }
    playRemoteAudio(0);
    setTimeout(function () {
      var a = callEl('remoteAudio');
      if (a && a.paused && routeViaWebAudio(stream)) {
        try { a.pause(); } catch (e) {}
        toast('🔊 소리를 켰어요');
      } else if (a && !a.paused) {
        toast('🔊 소리가 나오고 있어요');
      }
      setCallSoundUi();
    }, 500);
  }
  function setCallNet(t) {
    var n = callEl('callNet');
    if (n) n.textContent = t || '';
  }
  function netText() {
    var c = call.cands || { host: 0, srflx: 0, relay: 0 };
    return '네트워크 확인 중… (직접 ' + (c.host || 0) + ' · 공인 ' + (c.srflx || 0) + ' · 중계 ' + (c.relay || 0) + ')';
  }
  function setCallSoundUi() {
    var n = callEl('callSound');
    var au = callEl('remoteAudio');
    var hasRemote = !!(call.remote || (au && au.srcObject));
    if (n) {
      if (call.audioPlaying) n.textContent = '🔊 상대 목소리를 받는 중';
      else if (hasRemote) n.textContent = '🔇 소리가 막혀 있어요 — 「소리 켜기」를 눌러 주세요';
      else if (call.state === 'active') n.textContent = '상대 목소리를 기다리는 중…';
      else n.textContent = '';
    }
    var b = callEl('callFix');
    if (b) b.hidden = !(call.state === 'connecting' || call.state === 'active');
  }
  async function openMic() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return null;
    try {
      return await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true }
      });
    } catch (e1) {
      /* 아이패드·일부 기기는 향상 옵션을 거절한다 — 가장 단순한 조건으로 한 번 더 */
      try { return await navigator.mediaDevices.getUserMedia({ audio: true }); } catch (e2) { return null; }
    }
  }
  function ipadLike() {
    var ua = navigator.userAgent || '';
    return /iPad/.test(ua) || (/Macintosh/.test(ua) && (navigator.maxTouchPoints || 0) > 1);
  }
  function isIOSLike() {
    var ua = navigator.userAgent || '';
    return /iPad|iPhone|iPod/.test(ua) || (/Macintosh/.test(ua) && (navigator.maxTouchPoints || 0) > 1);
  }
  function micFailText() {
    if (ipadLike()) return '마이크를 켤 수 없어요. 아이패드 설정 › Safari › 마이크에서 허용해 주세요';
    if (isIOSLike()) return '마이크를 켤 수 없어요. 아이폰 설정 › Safari › 마이크에서 허용해 주세요';
    return '마이크를 켤 수 없어요. 주소창 옆에서 마이크 권한을 허용해 주세요';
  }
  function sameCall(p) { return !p.call_id || !call.callId || String(p.call_id) === String(call.callId); }

  /* ── 시그널링 채널 ── */
  function subscribeCall() {
    if (!sb || !S.code) return;
    if (isSolo()) return;                     /* v64 — 혼자 테스트 방은 통화·접속 상대가 없어 채널을 열지 않는다 */
    if (call.chan && call.joined) return;
    if (call.chan) { try { sb.removeChannel(call.chan); } catch (e) {} call.chan = null; }
    var ch = sb.channel(callChannelName(), { config: { broadcast: { self: false } } });
    ['invite', 'accept', 'decline', 'busy', 'offer', 'answer', 'ice', 'hangup'].forEach(function (ev) {
      ch.on('broadcast', { event: ev }, function (msg) { onCallSignal(ev, msg); });
    });
    ch.on('presence', { event: 'sync' }, function () { syncPeerOnline(ch); });
    ch.subscribe(function (status) {
      if (status === 'SUBSCRIBED') {
        call.joined = true;
        try { var trk = ch.track({ side: S.me, at: Date.now() }); if (trk && trk.catch) trk.catch(function () {}); } catch (e) {}
        setTimeout(function () { syncPeerOnline(ch); }, 700);
      } else if (status === 'CHANNEL_ERROR' || status === 'TIMED_OUT' || status === 'CLOSED') {
        call.joined = false;
        call.peerOnline = false;
        setTimeout(function () { if (S.code) subscribeCall(); }, 3500);
      }
    });
    call.chan = ch;
  }

  /* 상대가 지금 앱에 들어와 있는지 (presence) */
  function syncPeerOnline(ch) {
    try {
      var st = (ch && ch.presenceState) ? ch.presenceState() : {};
      var want = partnerSide();
      var found = false;
      Object.keys(st || {}).forEach(function (k) {
        (st[k] || []).forEach(function (m) { if (m && m.side === want) found = true; });
      });
      call.peerOnline = found;
    } catch (e) { call.peerOnline = false; }
    updateCallNote();
  }

  function ensureCallChan() {
    subscribeCall();
    if (call.joined) return Promise.resolve(true);
    return new Promise(function (resolve) {
      var waited = 0;
      var iv = setInterval(function () {
        waited += 150;
        if (call.joined || waited >= 3500) { clearInterval(iv); resolve(!!call.joined); }
      }, 150);
    });
  }

  function callSupported() {
    return !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.RTCPeerConnection);
  }

  function sendCall(event, extra) {
    var payload = { from: S.me, to: partnerSide(), call_id: call.callId, at: Date.now() };
    if (extra) Object.keys(extra).forEach(function (k) { payload[k] = extra[k]; });
    if (!call.chan) return false;
    try {
      var pr = call.chan.send({ type: 'broadcast', event: event, payload: payload });
      if (pr && pr.catch) pr.catch(function () {});   /* 연결이 끊긴 순간의 거절을 조용히 */
      return true;
    } catch (e) { return false; }
  }

  function onCallSignal(event, msg) {
    var p = (msg && msg.payload) || {};
    if (!p.from || p.from === S.me) return;      /* 내가 보낸 신호는 무시 */
    if (p.to && p.to !== S.me) return;           /* 나에게 온 신호만 */
    switch (event) {
      case 'invite': onInvite(p); break;
      case 'accept': onAcceptSignal(p); break;
      case 'decline': onDeclineSignal(p); break;
      case 'busy': onBusySignal(p); break;
      case 'offer': onOfferSignal(p); break;
      case 'answer': onAnswerSignal(p); break;
      case 'ice': onIceSignal(p); break;
      case 'hangup': onHangupSignal(p); break;
    }
  }

  /* ── 통화 화면 ── */
  function setCallStateText(t) { var n = callEl('callState'); if (n) n.textContent = t; }

  function startCallTimer() {
    if (call.timer) { clearInterval(call.timer); call.timer = null; }
    call.startedAt = Date.now();
    var paint = function () {
      var sec = Math.max(0, Math.floor((Date.now() - call.startedAt) / 1000));
      var n = callEl('callTimer');
      if (n) n.textContent = pad2(Math.floor(sec / 60)) + ':' + pad2(sec % 60);
    };
    paint();
    call.timer = setInterval(paint, 1000);
  }

  function setMuteUi() {
    var b = callEl('callMute');
    if (!b) return;
    b.classList.toggle('off', !!call.muted);
    var em = b.querySelector('.em'), lb = b.querySelector('.lb');
    if (em) em.textContent = call.muted ? '🔇' : '🎙️';
    if (lb) lb.textContent = call.muted ? '음소거됨' : '음소거';
    b.setAttribute('aria-pressed', call.muted ? 'true' : 'false');
  }

  function updateCallNote() {
    var n = callEl('callNote');
    if (!n) return;
    if (call.state === 'incoming') n.textContent = '받기를 누르면 마이크가 켜져요';
    else if (call.state === 'active') n.textContent = '';
    else if (call.state === 'connecting') n.textContent = '연결 중이에요…';
    else if (call.state === 'outgoing') {
      n.textContent = call.peerOnline
        ? '상대가 받기를 누르면 연결돼요'
        : '상대가 앱을 열어 두지 않았어요 · 잠금화면 알림을 보냈어요';
    } else n.textContent = '';
  }

  function openCallUi(mode) {
    var ov = callEl('callOv');
    if (!ov) return;
    ensureAudioEl();
    call.audioPlaying = false;
    call.iceRetry = false;
    call.cands = { host: 0, srflx: 0, relay: 0 };
    setCallNet('');
    setCallSoundUi();
    var accept = callEl('callAccept'), decline = callEl('callDecline');
    var end = callEl('callEnd'), mute = callEl('callMute'), timer = callEl('callTimer');
    var ava = callEl('callAva'), who = callEl('callWho');
    if (who) who.textContent = nameOf(call.peer || partnerSide());
    if (ava) ava.textContent = '📞';
    if (accept) accept.hidden = mode !== 'incoming';
    if (decline) decline.hidden = mode !== 'incoming';
    if (end) end.hidden = mode === 'incoming';
    if (mute) mute.hidden = mode === 'incoming';
    if (timer) { timer.hidden = mode === 'incoming'; timer.textContent = '00:00'; }
    setMuteUi();
    ov.hidden = false;
    ov.classList.add('on');
    ov.classList.toggle('ringing', mode === 'incoming');
    ov.setAttribute('aria-hidden', 'false');
    setCallStateText(mode === 'incoming' ? '음성통화를 걸었어요' : (mode === 'active' ? '통화 중' : '발신 중…'));
    updateCallNote();
    if (mode !== 'incoming') startCallTimer();
    try { $('#hCall').classList.add('busy'); } catch (e) {}
  }

  function closeCallUi() {
    var ov = callEl('callOv');
    if (!ov) return;
    ov.classList.remove('on', 'ringing');
    ov.setAttribute('aria-hidden', 'true');
    ov.hidden = true;
    try { $('#hCall').classList.remove('busy'); } catch (e) {}
  }

  /* ── 벨소리 · 진동 ── */
  function ringBurst() {
    try {
      var ctx = sharedAudioCtx() || call.ringCtx;
      if (!ctx) return;
      call.ringCtx = ctx;
      if (ctx.state === 'suspended' && ctx.resume) {
        var rr = ctx.resume();
        if (rr && rr.catch) rr.catch(function () {});
      }
      var t0 = ctx.currentTime;
      [0, 0.46].forEach(function (off) {
        var osc = ctx.createOscillator(), g = ctx.createGain();
        osc.type = 'sine';
        osc.frequency.setValueAtTime(880, t0 + off);
        osc.frequency.setValueAtTime(660, t0 + off + 0.18);
        g.gain.setValueAtTime(0.0001, t0 + off);
        g.gain.exponentialRampToValueAtTime(0.16, t0 + off + 0.03);
        g.gain.exponentialRampToValueAtTime(0.0001, t0 + off + 0.38);
        osc.connect(g); g.connect(ctx.destination);
        osc.start(t0 + off); osc.stop(t0 + off + 0.4);
      });
    } catch (e) {}
  }
  function startRing() {
    stopRing();
    ringBurst();
    call.ringTimer = setInterval(ringBurst, 1800);
  }
  function stopRing() {
    if (call.ringTimer) { clearInterval(call.ringTimer); call.ringTimer = null; }
    var ov = callEl('callOv');
    if (ov) ov.classList.remove('ringing');
  }

  function notifyIncoming() {
    try { if (navigator.vibrate) navigator.vibrate([400, 200, 400, 200, 400]); } catch (e) {}
    if (document.hidden && 'Notification' in window && Notification.permission === 'granted') {
      try {
        new Notification('📞 ' + nameOf(call.peer) + '님의 무료 음성통화', {
          body: '앱을 열어 받아 주세요', icon: 'icon-192.png', tag: 'cd-call'
        });
      } catch (e) {}
    }
  }

  /* ── WebRTC 연결 ── */
  /* Metered.ca 무료 플랜 자격증명을 받아 온다 (TURN_METERED 를 채 뒀을 때만 동작).
     통화 직전에 한 번만, 최대 1.2초만 기다리고 넘어간다 — 못 받아도 아래 공개 TURN 이 있다. */
  function ensureTurnServers(timeoutMs) {
    if (!TURN_METERED.app || !TURN_METERED.key || !window.fetch) return Promise.resolve(false);
    if (TURN_METERED.busy) return Promise.resolve(false);
    if (TURN_METERED.at && (Date.now() - TURN_METERED.at) < 3600 * 1000) return Promise.resolve(false);
    TURN_METERED.busy = true;
    var url = 'https://' + TURN_METERED.app + '.metered.live/api/v1/turn/credentials?apiKey=' + encodeURIComponent(TURN_METERED.key);
    var got = fetch(url, { cache: 'no-store' }).then(function (r) { return r.ok ? r.json() : null; }).then(function (list) {
      if (!Array.isArray(list) || !list.length) return false;
      var stunOnly = CALL_ICE.iceServers.filter(function (s) { return !s.username && !s.credential; });
      CALL_ICE.iceServers = stunOnly.concat(list);
      TURN_METERED.at = Date.now();
      console.log('[통화] Metered TURN 자격증명 ' + list.length + '개 받았어요');
      return true;
    }).catch(function () { return false; });
    var timer = new Promise(function (res) { setTimeout(function () { res(false); }, timeoutMs || 1200); });
    return Promise.race([got, timer]).then(function (v) { TURN_METERED.busy = false; return v; });
  }

  function setupPeer() {
    if (call.pc) return call.pc;
    if (!window.RTCPeerConnection) return null;
    var pc;
    try { pc = new RTCPeerConnection(CALL_ICE); } catch (e) { return null; }
    call.pc = pc;
    call.cands = { host: 0, srflx: 0, relay: 0 };
    if (call.local) {
      call.local.getTracks().forEach(function (t) { try { pc.addTrack(t, call.local); } catch (e) {} });
    }
    pc.addEventListener('track', function (ev) {
      var stream = (ev.streams && ev.streams[0]) ? ev.streams[0] : null;
      if (!stream) {
        if (!call.remote) call.remote = new MediaStream();
        try { call.remote.addTrack(ev.track); } catch (e) {}
        stream = call.remote;
      }
      call.remote = stream;
      attachRemoteStream(stream);
    });
    pc.addEventListener('icecandidate', function (ev) {
      if (!ev.candidate) {
        /* 후보 수집 끝 — 화면 상태를 실제로 확인된 것으로 맞춘다 */
        if (call.cands.relay) console.log('[통화] TURN 중계(relay) 후보 ' + call.cands.relay + '개 수집 완료');
        else console.warn('[통화] relay 후보 없음 — TURN 서버에 붙지 못했어요(P2P 직통만 시도)');
        if (call.state === 'connecting') setCallNet(netText());
        return;
      }
      var c = ev.candidate, raw = c.candidate || '';
      if (/ typ relay/.test(raw)) {
        call.cands.relay++;
        console.log('[통화] relay 후보(중계): ' + (c.protocol || '') + ' ' + (c.address || '') + ':' + (c.port || '') +
          (c.relatedAddress ? ' ← ' + c.relatedAddress : ''));
      }
      else if (/ typ srflx/.test(raw)) call.cands.srflx++;
      else if (/ typ host/.test(raw)) call.cands.host++;
      var json = c.toJSON ? c.toJSON() : { candidate: raw, sdpMid: c.sdpMid, sdpMLineIndex: c.sdpMLineIndex };
      sendCall('ice', { candidate: json });
      if (call.state === 'connecting') setCallNet(netText());
    });
    pc.addEventListener('icegatheringstatechange', function () {
      if (pc.iceGatheringState === 'gathering' && call.state === 'connecting') setCallNet('네트워크 확인 중…');
    });
    pc.addEventListener('iceconnectionstatechange', function () { onPeerState(pc); });
    pc.addEventListener('connectionstatechange', function () { onPeerState(pc); });
    return pc;
  }

  function onPeerState(pc) {
    var conn = pc.connectionState || '';
    var ice = pc.iceConnectionState || '';
    var ok = conn === 'connected' || conn === 'completed' || ice === 'connected' || ice === 'completed';
    if (ok) {
      if (call.iceTimer) { clearTimeout(call.iceTimer); call.iceTimer = null; }
      markCallActive();
      return;
    }
    var failed = conn === 'failed' || ice === 'failed';
    var lost = conn === 'disconnected' || ice === 'disconnected';
    if (failed) {
      /* 셀룰러에서 잠깐 막히는 경우가 있어 한 번은 다시 잡아 본다 */
      if (!call.iceRetry && pc.restartIce) {
        call.iceRetry = true;
        try { pc.restartIce(); } catch (e) {}
        setCallNet('네트워크 때문에 연결이 안 돼요 · 다시 잡는 중…');
        if (call.iceTimer) clearTimeout(call.iceTimer);
        call.iceTimer = setTimeout(function () { failCall(); }, 6000);
        return;
      }
      failCall();
      return;
    }
    if (lost) {
      setCallNet('연결이 잠깐 끊겼어요 · 다시 잡는 중…');
      if (call.iceTimer) clearTimeout(call.iceTimer);
      call.iceTimer = setTimeout(function () {
        var p = call.pc;
        if (p && ((p.connectionState || p.iceConnectionState) === 'connected')) return;
        failCall();
      }, 8000);
      return;
    }
    if (call.state === 'connecting') setCallNet(netText());
  }

  function failCall() {
    toast('통화 연결이 안 돼요 · 와이파이/데이터를 확인하고 다시 걸어 주세요');
    sendCall('hangup', {});
    cleanupCall();
  }

  function markCallActive() {
    if (call.state === 'active') { playRemoteAudio(0); return; }
    call.state = 'active';
    setCallStateText('통화 중');
    var ava = callEl('callAva'); if (ava) ava.textContent = '🎧';
    updateCallNote();
    setCallNet('음성 연결됨');
    if (call.inviteTimer) { clearTimeout(call.inviteTimer); call.inviteTimer = null; }
    if (call.iceTimer) { clearTimeout(call.iceTimer); call.iceTimer = null; }
    playRemoteAudio(0);
    setCallSoundUi();
    if (call.pc) logSelectedPath(call.pc);
  }

  /* 실제로 선택된 ICE 경로가 P2P 직통인지 TURN 중계인지 콘솔과 화면에 남긴다 */
  function logSelectedPath(pc) {
    try {
      if (!pc.getStats) return;
      var pr = pc.getStats(null);
      if (!pr || !pr.then) return;
      pr.then(function (rep) {
        var kind = '', proto = '', addr = '';
        try {
          rep.forEach(function (s) {
            if (s.type !== 'candidate-pair') return;
            if (s.state !== 'succeeded' && !s.selected) return;
            if (s.selected === false) return;
            var lc = rep.get ? rep.get(s.localCandidateId) : null;
            if (lc && lc.candidateType) { kind = lc.candidateType; proto = lc.protocol || ''; addr = lc.address || ''; }
          });
        } catch (e) {}
        console.log('[통화] 연결 경로: ' + (kind || '알 수 없음') + (proto ? ' / ' + proto : '') + (addr ? ' / ' + addr : '') +
          ' | 수집 후보 직접 ' + call.cands.host + ' · 공인 ' + call.cands.srflx + ' · 중계 ' + call.cands.relay);
        if (kind === 'relay') setCallNet('음성 연결됨 · TURN 중계');
        else if (kind === 'srflx' || kind === 'prflx') setCallNet('음성 연결됨 · 직접 연결');
      }).catch(function () {});
    } catch (e) {}
  }

  async function flushIce(pc) {
    var q = call.pendingIce.splice(0);
    for (var i = 0; i < q.length; i++) {
      try { await pc.addIceCandidate(new RTCIceCandidate(q[i])); } catch (e) {}
    }
  }

  /* ── 발신 ── */
  async function startCall() {
    if (!sb || !S.code) { toast('방에 들어간 뒤에 통화할 수 있어요'); return; }
    if (isSolo()) { toast('🧪 혼자 테스트 방에는 통화할 상대가 없어요. 정식 커플 방에서 쓸 수 있어요'); return; }
    if (call.state !== 'idle') { toast('지금 통화 중이에요'); return; }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      toast('이 브라우저에서는 음성통화를 쓸 수 없어요');
      return;
    }
    if (!callSupported()) { toast('이 브라우저에서는 음성통화를 쓸 수 없어요'); return; }
    var stream = await openMic();
    if (!stream) {
      releaseSilentAudio();
      toast(micFailText());
      return;
    }
    call.local = stream;
    call.role = 'caller';
    call.peer = partnerSide();
    call.callId = S.me + '-' + Date.now();
    call.state = 'outgoing';
    call.muted = false;
    call.pendingIce = [];
    openCallUi('outgoing');
    playChime();
    await ensureCallChan();
    ensureTurnServers(1200);   /* Metered 를 설정해 두었을 때만 실제로 돈다 — 기다리지 않고 넘긴다 */
    var sent = sendCall('invite', {});
    sendPushToPartner('text', CALL_PUSH_TEXT[0]);
    /* 상대가 앱을 닫아 둔 경우 알림이 한 번만 울리고 마는 일이 없도록,
       받기 전(벨이 도는 동안) 5초마다 최대 4번까지 다시 울린다.
       받기(connecting)·거절·끊기로 상태가 바뀌면 바로 멈춘다. */
    if (call.pushTimer) { clearInterval(call.pushTimer); call.pushTimer = null; }
    var pushTries = 1;
    call.pushTimer = setInterval(function () {
      if (call.state !== 'outgoing' || pushTries >= CALL_PUSH_MAX) {
        clearInterval(call.pushTimer);
        call.pushTimer = null;
        return;
      }
      sendPushToPartner('text', CALL_PUSH_TEXT[pushTries] || CALL_PUSH_TEXT[1]);
      pushTries++;
    }, CALL_PUSH_EVERY_MS);
    if (!sent) toast('연결이 불안정해요 · 잠금화면 알림은 보냈어요');
    /* 상대 폰의 Realtime 이 잠깐 끊겨 있어도 걸리도록 두 번까지 다시 부른다 */
    if (call.retryTimer) clearInterval(call.retryTimer);
    var tries = 0;
    call.retryTimer = setInterval(function () {
      if (call.state !== 'outgoing' || tries >= 2) { clearInterval(call.retryTimer); call.retryTimer = null; return; }
      tries++;
      sendCall('invite', {});
    }, 6000);
    if (call.inviteTimer) clearTimeout(call.inviteTimer);
    call.inviteTimer = setTimeout(function () {
      if (call.state === 'outgoing') {
        toast(nameOf(call.peer) + '님이 받지 않았어요');
        cleanupCall();
      }
    }, CALL_RING_MS);
  }

  /* ── 수신 ── */
  function onInvite(p) {
    if (call.state === 'incoming' && String(p.call_id) === String(call.callId)) return; /* 같은 요청 중복 */
    if (call.state !== 'idle') { sendCall('busy', { call_id: p.call_id, to: p.from }); return; }
    call.state = 'incoming';
    call.role = 'callee';
    call.peer = p.from || partnerSide();
    call.callId = p.call_id || (call.peer + '-' + Date.now());
    call.pendingIce = [];
    openCallUi('incoming');
    startRing();
    notifyIncoming();
    if (call.inviteTimer) clearTimeout(call.inviteTimer);
    call.inviteTimer = setTimeout(function () {
      if (call.state === 'incoming') {
        sendCall('decline', {});
        cleanupCall();
        toast('통화 요청이 끊겼어요');
      }
    }, CALL_RING_MS);
  }

  async function acceptCall() {
    if (call.state !== 'incoming') return;
    stopRing();
    if (!callSupported()) {
      toast('이 브라우저에서는 음성통화를 쓸 수 없어요');
      sendCall('decline', {});
      cleanupCall();
      return;
    }
    var stream = await openMic();
    if (!stream) {
      releaseSilentAudio();
      toast('마이크를 켤 수 없어서 받을 수 없어요 · ' + micFailText());
      sendCall('decline', {});
      cleanupCall();
      return;
    }
    call.local = stream;
    call.state = 'connecting';
    call.muted = false;
    setCallStateText('연결 중…');
    setCallNet('네트워크 확인 중…');
    setCallSoundUi();
    var accept = callEl('callAccept'), decline = callEl('callDecline');
    var end = callEl('callEnd'), mute = callEl('callMute'), timer = callEl('callTimer');
    if (accept) accept.hidden = true;
    if (decline) decline.hidden = true;
    if (end) end.hidden = false;
    if (mute) mute.hidden = false;
    if (timer) timer.hidden = false;
    setMuteUi();
    updateCallNote();
    startCallTimer();
    playChime();
    await ensureTurnServers(1200);   /* 받는 쪽도 TURN 목록을 먼저 맞춰 둔다 */
    sendCall('accept', {});
    if (call.inviteTimer) clearTimeout(call.inviteTimer);
    call.inviteTimer = setTimeout(function () {
      if (call.state === 'connecting') {
        toast('연결이 잘 안 돼요. 다시 걸어 주세요');
        cleanupCall();
      }
    }, 20000);
  }

  /* ── 신호 처리 ── */
  async function onAcceptSignal(p) {
    if (call.state !== 'outgoing' || call.role !== 'caller') return;
    if (!sameCall(p)) return;
    if (call.inviteTimer) { clearTimeout(call.inviteTimer); call.inviteTimer = null; }
    if (call.pushTimer) { clearInterval(call.pushTimer); call.pushTimer = null; }   /* 받았으니 벨 그만 */
    call.state = 'connecting';
    setCallStateText('연결 중…');
    updateCallNote();
    var pc = setupPeer();
    if (!pc) { toast('이 브라우저에서는 음성통화를 쓸 수 없어요'); sendCall('hangup', {}); cleanupCall(); return; }
    try {
      var offer = await pc.createOffer({});
      await pc.setLocalDescription(offer);
      sendCall('offer', { sdp: { type: pc.localDescription.type, sdp: pc.localDescription.sdp } });
    } catch (e) {
      toast('통화를 연결하지 못했어요');
      sendCall('hangup', {});
      cleanupCall();
    }
  }

  async function onOfferSignal(p) {
    if (call.role !== 'callee' || call.state !== 'connecting') return;
    if (!sameCall(p) || !p.sdp) return;
    var pc = setupPeer();
    if (!pc) return;
    try {
      await pc.setRemoteDescription(new RTCSessionDescription(p.sdp));
      await flushIce(pc);
      var ans = await pc.createAnswer();
      await pc.setLocalDescription(ans);
      sendCall('answer', { sdp: { type: pc.localDescription.type, sdp: pc.localDescription.sdp } });
    } catch (e) {
      toast('통화를 연결하지 못했어요');
      sendCall('hangup', {});
      cleanupCall();
    }
  }

  async function onAnswerSignal(p) {
    if (call.role !== 'caller' || !call.pc || !p.sdp) return;
    if (!sameCall(p)) return;
    if (call.pc.signalingState === 'stable') return;
    try {
      await call.pc.setRemoteDescription(new RTCSessionDescription(p.sdp));
      await flushIce(call.pc);
    } catch (e) {}
  }

  async function onIceSignal(p) {
    if (!p.candidate || !sameCall(p)) return;
    if (!call.pc || !call.pc.remoteDescription) { call.pendingIce.push(p.candidate); return; }
    try { await call.pc.addIceCandidate(new RTCIceCandidate(p.candidate)); } catch (e) {}
  }

  function onDeclineSignal(p) {
    if (!sameCall(p) || call.state === 'idle') return;
    toast(nameOf(call.peer) + '님이 통화를 거절했어요');
    cleanupCall();
  }

  function onBusySignal(p) {
    if (!sameCall(p) || call.state === 'idle') return;
    toast(nameOf(call.peer) + '님이 지금 통화 중이에요');
    cleanupCall();
  }

  function onHangupSignal(p) {
    if (!sameCall(p) || call.state === 'idle') return;
    if (call.state === 'active') toast(nameOf(call.peer) + '님이 통화를 끊었어요');
    cleanupCall();
  }

  /* ── 종료 · 정리 ── */
  function cleanupCall() {
    stopRing();
    if (call.inviteTimer) { clearTimeout(call.inviteTimer); call.inviteTimer = null; }
    if (call.retryTimer) { clearInterval(call.retryTimer); call.retryTimer = null; }
    if (call.pushTimer) { clearInterval(call.pushTimer); call.pushTimer = null; }
    if (call.timer) { clearInterval(call.timer); call.timer = null; }
    if (call.pc) {
      try { call.pc.close(); } catch (e) {}
      call.pc = null;
    }
    if (call.local) {
      try {
        call.local.getTracks().forEach(function (t) { try { t.stop(); } catch (e) {} });
      } catch (e) {}
      call.local = null;
    }
    call.remote = null;
    call.audioPlaying = false;
    call.iceRetry = false;
    call.cands = { host: 0, srflx: 0, relay: 0 };
    if (call.iceTimer) { clearTimeout(call.iceTimer); call.iceTimer = null; }
    if (call.waNode) { try { call.waNode.disconnect(); } catch (e) {} call.waNode = null; }
    var au = callEl('remoteAudio');
    if (au) {
      try { au.pause(); } catch (e) {}
      try { au.loop = false; au.srcObject = null; if (au.getAttribute('src')) au.removeAttribute('src'); } catch (e) {}
    }
    call.pendingIce = [];
    call.state = 'idle';
    call.role = null;
    call.peer = null;
    call.callId = '';
    call.muted = false;
    setCallNet('');
    setCallSoundUi();
    closeCallUi();
  }

  /* 콘솔 진단 — 통화를 걸지 않고 ICE 후보만 모아 본다.
     Safari 콘솔에서 `cdIceTest()` 를 치면 relay(중계)·srflx(공인)·host 후보가 찍히고,
     window.__iceLast 에 마지막 결과가 남는다. relay 가 0개면 TURN 이 막힌 것. */
  window.cdIceTest = function () {
    var out = { host: [], srflx: [], relay: [], startedAt: Date.now() };
    if (!window.RTCPeerConnection) { console.warn('[통화진단] WebRTC 없음'); return out; }
    var pc;
    try { pc = new RTCPeerConnection(CALL_ICE); } catch (e) { console.warn('[통화진단] 생성 실패', e); return out; }
    try { pc.createDataChannel('diag'); } catch (e) {}
    window.__iceLast = out;
    pc.onicecandidate = function (ev) {
      if (!ev.candidate) {
        out.doneMs = Date.now() - out.startedAt;
        console.log('[통화진단] 끝 — 직접 ' + out.host.length + ' · 공인 ' + out.srflx.length + ' · 중계 ' + out.relay.length +
          ' (' + out.doneMs + 'ms)');
        if (!out.relay.length) console.warn('[통화진단] relay 후보가 없어요 — TURN 서버에 붙지 못했습니다');
        try { pc.close(); } catch (e) {}
        return;
      }
      var raw = ev.candidate.candidate || '';
      var t = / typ relay/.test(raw) ? 'relay' : / typ srflx/.test(raw) ? 'srflx' : 'host';
      out[t].push(raw);
      if (t === 'relay') console.log('[통화진단] relay: ' + raw);
    };
    pc.createOffer({ offerToReceiveAudio: true }).then(function (o) { return pc.setLocalDescription(o); })
      .catch(function (e) { console.warn('[통화진단] offer 실패', e); });
    setTimeout(function () { try { pc.close(); } catch (e) {} }, 12000);
    return out;
  };

  function hangUp() {
    if (call.state === 'incoming') {
      sendCall('decline', {});
      toast('통화를 거절했어요');
      cleanupCall();
      return;
    }
    if (call.state !== 'idle') sendCall('hangup', {});
    cleanupCall();
  }

  function toggleMute() {
    if (!call.local) return;
    call.muted = !call.muted;
    try {
      call.local.getAudioTracks().forEach(function (t) { t.enabled = !call.muted; });
    } catch (e) {}
    setMuteUi();
    toast(call.muted ? '🔇 마이크를 껐어요' : '🎙️ 마이크를 켰어요');
  }

  /* ══════════════ 이벤트 ══════════════ */
  function bind() {
    setGateRole('a', { soft: true });
    Array.prototype.forEach.call(document.querySelectorAll('.role-pick button'), function (b) {
      b.addEventListener('click', function () {
        if (GATE.mode !== 'enter') return;
        setGateRole(b.getAttribute('data-role'));
        gateQuickEnter();            /* 방 코드·PIN 이 채워져 있으면 본인 이름 한 번으로 입장 */
      });
    });
    /* v63 — 입장 게이트 탭 · 새 방 만들기 · 기존 방 들어가기 */
    Array.prototype.forEach.call(document.querySelectorAll('.g-tab'), function (b) {
      b.addEventListener('click', function () { gateSetMode(b.getAttribute('data-mode')); });
    });
    $('#gateCreateForm').addEventListener('submit', gateSubmitCreate);
    $('#gateEnterForm').addEventListener('submit', gateSubmitEnter);
    /* v64 — 혼자 테스트하기 (1인 체험) · 상단 띠의 정식 방 전환 */
    var soloBtn = $('#btnSoloTest');
    if (soloBtn) soloBtn.addEventListener('click', gateStartSolo);
    var soloBarBtn = $('#soloBarBtn');
    if (soloBarBtn) soloBarBtn.addEventListener('click', soloToOfficial);
    $('#inRoom').addEventListener('input', gateLookup);
    $('#inPin').addEventListener('input', gateLookup);
    $('#inRoom').addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); $('#inPin').focus(); } });
    var help1 = $('#btnHelp'), help2 = $('#btnHelpEnter');
    if (help1) help1.addEventListener('click', openHelp);
    if (help2) help2.addEventListener('click', openHelp);
    /* 첫 손길에서 오디오 컨텍스트를 열어 둔다 — 앱을 켜 둔 채 오는 전화·톡 알림음이 나게 */
    var wake = function () {
      document.removeEventListener('pointerdown', wake, true);
      document.removeEventListener('touchstart', wake, true);
      try { sharedAudioCtx(); } catch (e) {}
    };
    document.addEventListener('pointerdown', wake, true);
    document.addEventListener('touchstart', wake, true);
    $('#hSettings').addEventListener('click', openSettings);
    /* 무료 음성통화 */
    $('#hCall').addEventListener('click', function () { unlockCallAudio(); startCall(); });
    $('#callAccept').addEventListener('click', function () { unlockCallAudio(); acceptCall(); });
    var fixSound = $('#callFix');
    if (fixSound) fixSound.addEventListener('click', function () { fixCallSound(); });
    $('#callDecline').addEventListener('click', function () { hangUp(); });
    $('#callEnd').addEventListener('click', function () { hangUp(); });
    $('#callMute').addEventListener('click', function () { toggleMute(); });
    $('#hAlert').addEventListener('click', function () {
      if (isSolo()) { toast('🧪 혼자 테스트 방에는 알림을 보낼 상대가 없어요. 정식 커플 방에서 켤 수 있어요'); return; }
      var needPerm = isAlertOn() && pushSupported() && (typeof Notification !== 'undefined' && Notification.permission !== 'granted');
      var next = needPerm ? true : !isAlertOn();
      setAlertOn(next);
      if (next) {
        playChime();
        subscribePush().then(function (ok) {
          updateAlertBtn();
          syncAppBadge(true);   /* v54 — 알림을 허용해야 iOS 가 아이콘 숫자를 보여 준다 */
          if (ok) toast('🔔 잠금화면 알림까지 켰어요');
          else {
            var ios = isIOSLike();
            var standalone = window.navigator.standalone || (window.matchMedia && window.matchMedia('(display-mode: standalone)').matches);
            if (ios && !standalone) toast((ipadLike() ? '아이패드는' : '아이폰은') + ' 홈 화면에 추가한 앱에서 알림을 켤 수 있어요');
            else toast('🔔 새 톡 알림을 켰어요 (알림 권한을 허용해 주세요)');
          }
        }).catch(function () { toast('🔔 새 톡 알림을 켰어요'); });
      } else {
        unsubscribePush();
        toast('🔕 새 톡 알림을 껐어요');
      }
    });

    Array.prototype.forEach.call(document.querySelectorAll('#nav button'), function (b) {
      b.addEventListener('click', function () { setTab(b.getAttribute('data-tab')); });
    });
    Array.prototype.forEach.call(document.querySelectorAll('.stat[data-jump]'), function (b) {
      b.addEventListener('click', function () { setTab(b.getAttribute('data-jump')); });
    });

    /* ✨ 맞춤법 자동 미리보기 (v57) — 유진님 요청:
       "메세지 입력하세요 아래 작게 있어주면 안 되나, 걸리적거리지 않고 클릭 안 해도 되게"
       · 입력창 안의 ✨ 버튼은 없앴다 (입력칸은 원래 폭 그대로).
       · 타이핑하는 동안(140ms 디바운스) 조용히 교정문을 준비해 두고,
         교정할 게 있으면 입력줄 바로 아래에 아주 작은 한 줄 칩으로만 띄운다.
       · 교정할 게 없거나 입력창이 비면 완전히 숨겨서 자리도 차지하지 않는다.
       · 칩을 톡 치면 입력창이 교정문으로 바뀌고 칩은 닫힌다. */
    var spellTimer = null, spellDone = null;   /* spellDone: 방금 적용한 결과 — 같은 문장을 다시 띄우지 않는다 */

    function spellHide() {
      S.spell = null;
      var c = $('#spellChip');
      var was = !!(c && !c.hidden);
      if (c) { c.hidden = true; c.removeAttribute('data-count'); }
      document.body.classList.remove('spell-on');
      if (was) applyKeyboardLayout();      /* 한 줄 빠진 만큼 앱 판 높이를 다시 맞춘다 */
    }
    function spellShow(r) {
      var c = $('#spellChip'), tx = $('#spellChipTx');
      if (!c || !tx) return;
      S.spell = { orig: r.orig, out: r.out, count: r.count, spans: r.spans };
      tx.innerHTML = window.Spell.highlight(r.orig, r.out, r.spans);
      c.setAttribute('data-count', String(r.count));
      c.setAttribute('aria-label', '맞춤법 ' + r.count + '곳 교정: ' + r.out + ' — 톡 치면 바로 적용해요');
      var was = !c.hidden;
      c.hidden = false;
      document.body.classList.add('spell-on');
      if (!was) {
        applyKeyboardLayout();
        if (S.tab === 'chat') scrollChatBottom();   /* 칩이 한 줄 차지한 만큼 대화를 아래로 */
      }
    }
    /* 입력창 글자로 교정문을 다시 계산한다. 바뀔 곳이 없으면 칩을 내린다. */
    function spellRun() {
      var inp = $('#chatInput');
      if (!inp || !window.Spell) return;
      var v = inp.value || '';
      if (!v.trim()) { spellHide(); return; }
      if (spellDone !== null && v === spellDone) { spellHide(); return; }
      var r = window.Spell.check(v);
      if (!r.changed) { spellHide(); return; }
      spellShow(r);
    }
    function spellLater(ms) {
      clearTimeout(spellTimer);
      spellTimer = setTimeout(spellRun, ms == null ? 140 : ms);
    }
    /* 한글은 조합 중(composition)에 input 이 여러 번 온다 — 그때는 건드리지 않고,
       글자가 확정된 뒤에 한 번만 본다 (조합 중에 값을 바꾸면 커서가 튄다). */
    $('#chatInput').addEventListener('compositionstart', function () { clearTimeout(spellTimer); });
    $('#chatInput').addEventListener('compositionend', function () { spellLater(60); });
    $('#chatInput').addEventListener('input', function (e) {
      if (e && (e.isComposing || e.inputType === 'insertCompositionText')) return;
      if (spellDone !== null && $('#chatInput').value !== spellDone) spellDone = null;
      spellLater();
    });
    /* 칩을 톡 치면 바로 적용 — 입력창은 계속 포커스를 잡고 있어 키보드가 내려가지 않는다 */
    if ($('#spellChip')) {
      var chipApply = function (e) {
        if (e) { e.preventDefault(); e.stopPropagation(); }
        var s = S.spell, inp = $('#chatInput');
        if (!s || !inp) return;
        inp.value = s.out;
        spellDone = s.out;
        spellHide();
        try { inp.focus({ preventScroll: true }); } catch (err) { try { inp.focus(); } catch (e2) {} }
        try { inp.setSelectionRange(inp.value.length, inp.value.length); } catch (err2) {}
        toast('✨ 맞춤법을 다듬었어요');
      };
      $('#spellChip').addEventListener('pointerdown', function (e) { e.preventDefault(); });
      $('#spellChip').addEventListener('mousedown', function (e) { e.preventDefault(); });
      $('#spellChip').addEventListener('click', chipApply);
    }
    /* 입력창을 떠나면 대기 중이던 계산은 버린다 */
    $('#chatInput').addEventListener('blur', function () { clearTimeout(spellTimer); });

    /* 톡 */
    var send = function () {
      var inp = $('#chatInput');
      var v = (inp.value || '').trim();
      if (!v) return;
      spellHide();
      inp.value = '';
      sendMessage('text', v, null);
    };
    $('#chatSend').addEventListener('click', send);
    $('#chatInput').addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); send(); } });
    if ($('#replyCancel')) $('#replyCancel').addEventListener('click', function () { cancelReply(); });
    $('#stickerBtn').addEventListener('click', function () {
      var tray = $('#stickerTray');
      S.stickerOpen = !S.stickerOpen;
      tray.hidden = !S.stickerOpen;
      /* 이모티콘 판을 열면 키보드는 내려서 둘이 자리를 나눠 쓴다 */
      if (S.stickerOpen && document.activeElement === $('#chatInput')) $('#chatInput').blur();
      if (S.stickerOpen) scrollChatBottom();
    });
    setupKeyboardLayout();
    $('#chatPhotoBtn').addEventListener('click', function () { $('#chatPhotoFile').click(); });
    $('#chatPhotoFile').addEventListener('change', function (e) {
      var f = e.target.files && e.target.files[0];
      e.target.value = '';
      if (f) sendPhotoMessage(f);
    });

    /* 피드 */
    $('#btnNewPhoto').addEventListener('click', function () { $('#photoFile').click(); });
    $('#photoFile').addEventListener('change', function (e) {
      var f = e.target.files && e.target.files[0];
      e.target.value = '';
      if (f) openPhotoSheet(f);
    });
    /* 📚 v76 — 여행 앨범: 사진 여러 장을 한 번에 고른다 (피드·다이어리 탭에서 같은 파일 입력을 연다) */
    function pickAlbumFiles() { var inp = $('#albumFile'); if (inp) inp.click(); }
    if ($('#btnNewAlbum')) $('#btnNewAlbum').addEventListener('click', pickAlbumFiles);
    if ($('#dyAlbumBtn')) $('#dyAlbumBtn').addEventListener('click', pickAlbumFiles);
    if ($('#albumFile')) $('#albumFile').addEventListener('change', function (e) {
      var fs = e.target.files ? Array.prototype.slice.call(e.target.files) : [];
      e.target.value = '';
      if (fs.length) openAlbumSheet(fs);
    });
    Array.prototype.forEach.call(document.querySelectorAll('#feedTabs span'), function (s) {
      s.addEventListener('click', function () {
        S.feedFilter = s.getAttribute('data-f');
        Array.prototype.forEach.call(document.querySelectorAll('#feedTabs span'), function (x) { x.classList.remove('on'); });
        s.classList.add('on');
        renderFeed();
      });
    });
    /* 피드 세그먼트 (📸 사진 피드 ↔ 📖 교환일기) */
    Array.prototype.forEach.call(document.querySelectorAll('#feedSeg button'), function (b) {
      b.addEventListener('click', function () { setFeedMode(b.getAttribute('data-m')); });
    });
    if ($('#btnNewDiary')) $('#btnNewDiary').addEventListener('click', function () { openDiarySheet(null); });

    /* 📅 다이어리 탭 (v40) */
    if ($('#dyCalPrev')) $('#dyCalPrev').addEventListener('click', function () { shiftDyMonth(-1); });
    if ($('#dyCalNext')) $('#dyCalNext').addEventListener('click', function () { shiftDyMonth(1); });
    if ($('#dyCalToday')) $('#dyCalToday').addEventListener('click', function () {
      var n = new Date();
      S.dyY = n.getFullYear(); S.dyM = n.getMonth(); S.dyDate = todayStr();
      renderPlanCalendar(); renderPlanList(); renderDiary();
    });
    if ($('#dyPlanAdd')) $('#dyPlanAdd').addEventListener('click', function () { openPlanSheet(null); });
    if ($('#dyDiaryWrite')) $('#dyDiaryWrite').addEventListener('click', function () { openDiarySheet(null, S.dyDate || ''); });
    /* 🗺️ 지도 — 🎲 다음 여행지 랜덤 뽑기 (v48) */
    if ($('#slotBtn')) $('#slotBtn').addEventListener('click', slotSpin);
    if ($('#slotAgain')) $('#slotAgain').addEventListener('click', slotSpin);
    if ($('#slotPlan')) $('#slotPlan').addEventListener('click', slotOpenPlan);
    if ($('#slotDetail')) $('#slotDetail').addEventListener('click', slotOpenDetail);
    if ($('#chatAnalyze')) $('#chatAnalyze').addEventListener('click', openTalkReport);
    bindGame();
    bindLot();
    updateSndBtns();
    /* ☀️ 날씨 — 앱을 켜 둔 채 15분이 넘으면 「우리」 탭에서 조용히 다시 받아 온다 */
    setInterval(function () {
      if (!S.code || document.hidden || S.tab !== 'home') return;
      if (WX.busy || !WX.at) return;
      if (Date.now() - WX.at > WX_TTL) wxFetch();
    }, 60 * 1000);

    /* 주기 */
    $('#calPrev').addEventListener('click', function () { shiftMonth(-1); });
    $('#calNext').addEventListener('click', function () { shiftMonth(1); });
    $('#calToday').addEventListener('click', function () { var n = new Date(); S.calY = n.getFullYear(); S.calM = n.getMonth(); renderCalendar(); });
    $('#cycSave').addEventListener('click', function () {
      var lp = $('#inLastPeriod').value || '';
      var cl = Math.max(20, Math.min(45, Number($('#inCycle').value) || 28));
      var pl = Math.max(2, Math.min(10, Number($('#inPeriod').value) || 5));
      saveCycle({ last_period: lp, cycle_len: cl, period_len: pl });
    });
    $('#cycToday').addEventListener('click', function () {
      $('#inLastPeriod').value = todayStr();
      saveCycle({ last_period: todayStr() });
    });

    /* 버킷 */
    $('#bucketAddBtn').addEventListener('click', addBucket);
    $('#bucketInput').addEventListener('keydown', function (e) {
      if (e.key === 'Enter') { e.preventDefault(); addBucket(); }
    });

    /* 시트 */
    setupSheetGuards();
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') { closeReactionBar(); closeSheet(); }
    });
    /* 공감 바는 톡 목록을 굴리거나 화면이 바뀌면 닫는다 */
    $('#chatScroll').addEventListener('scroll', closeReactionBar, { passive: true });
    window.addEventListener('resize', closeReactionBar);
  }

  /* ── 시트 닫기 보강 (v33) ──
     ✕ 버튼, 드래그 바 쓸어내리기, 바깥 배경 탭, 톡 입력창 포커스 — 어느 쪽으로도
     시트가 확실히 닫히게 한다. 특히 아이폰 키보드가 올라와 시트가 화면 중간을 가로막아도
     ✕ 와 취소 버튼이 항상 눌린다. */
  function setupSheetGuards() {
    var sheet = $('#sheet');
    var grab = $('#sheetGrab');
    var xBtn = $('#sheetClose');
    var backdrop = $('#backdrop');

    if (xBtn) xBtn.addEventListener('click', function (e) {
      e.preventDefault(); e.stopPropagation(); closeSheet();
    });
    if (backdrop) backdrop.addEventListener('click', closeSheet);

    /* 드래그 바를 아래로 쓸어내리면 닫힌다 (조금 따라 내려와 손맛이 나게) */
    if (grab && sheet) {
      var startY = 0, dy = 0, dragging = false;
      grab.addEventListener('touchstart', function (e) {
        if (!e.touches || !e.touches[0]) return;
        dragging = true; dy = 0; startY = e.touches[0].clientY;
        sheet.style.transition = 'none';
      }, { passive: true });
      grab.addEventListener('touchmove', function (e) {
        if (!dragging || !e.touches || !e.touches[0]) return;
        dy = Math.max(0, e.touches[0].clientY - startY);
        if (dy > 0) sheet.style.transform = 'translateY(' + Math.min(dy, 160) + 'px)';
      }, { passive: true });
      var endDrag = function () {
        if (!dragging) return;
        dragging = false;
        sheet.style.transition = '';
        sheet.style.removeProperty('transform');
        if (dy > 34) closeSheet();
      };
      grab.addEventListener('touchend', endDrag);
      grab.addEventListener('touchcancel', endDrag);
    }

    /* 톡 입력창에 커서가 들어가면(=키보드가 올라오면) 열려 있던 시트는 자동으로 닫는다 */
    document.addEventListener('focusin', function (e) {
      var t = e.target;
      if (t && t.id === 'chatInput' && sheetOpenNow()) closeSheet();
    });
    var vv = window.visualViewport;
    if (vv) {
      vv.addEventListener('resize', function () {
        if (!sheetOpenNow() || !kbOpen) return;
        var a = document.activeElement;
        if (!a || a === document.body) return;
        if (sheet.contains(a)) return;      /* 시트 안 입력창이면 시트를 키보드 위로 올린다 */
        closeSheet();
      });
    }
  }

  function shiftMonth(delta) {
    var m = S.calM + delta, y = S.calY;
    if (m < 0) { m = 11; y--; }
    if (m > 11) { m = 0; y++; }
    S.calM = m; S.calY = y;
    renderCalendar();
  }

  async function addBucket() {
    var inp = $('#bucketInput');
    var v = (inp.value || '').trim();
    if (!v) return;
    inp.value = '';
    var r = await sb.from('couple_bucket').insert({ room_code: S.code, title: v, done: false });
    if (r.error) { toast('추가 실패: ' + r.error.message); return; }
    await reloadBucket();
  }
  async function toggleBucket(b) {
    var r = await sb.from('couple_bucket').update({ done: !b.done }).eq('id', b.id);
    if (r.error) { toast('실패: ' + r.error.message); return; }
    await reloadBucket();
  }
  async function deleteBucket(b) {
    var r = await sb.from('couple_bucket').delete().eq('id', b.id);
    if (r.error) { toast('실패: ' + r.error.message); return; }
    await reloadBucket();
  }

  /* ══════════════════════════════════════════════════════════════
     v39 — 📖 교환일기 · ⚖️ AI 톡 분석 · 🔮 오늘의 커플 운세 · 🎮 팡!
     ══════════════════════════════════════════════════════════════ */

  function waitMs(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }

  /* ── 문자열 → 32bit 해시 · 시드 난수 (운세를 '오늘 하루는 늘 같은 값'으로) ── */
  function hash32(str) {
    var h = 2166136261, s = String(str || '');
    for (var i = 0; i < s.length; i++) {
      h ^= s.charCodeAt(i);
      h = Math.imul(h, 16777619);
    }
    return h >>> 0;
  }
  function seededRandom(seed) {
    var a = seed >>> 0;
    return function () {
      a = (a + 0x6D2B79F5) >>> 0;
      var t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  function pickOne(arr, rnd) { return arr[Math.floor(rnd() * arr.length) % arr.length]; }
  function timeMs(iso) {
    var t = Date.parse(String(iso || ''));
    if (!isNaN(t)) return t;
    var m = /^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2}):(\d{2})/.exec(String(iso || ''));
    if (!m) return NaN;
    return Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5], +m[6]);
  }
  function fmtNum(n) { return Number(n || 0).toLocaleString('ko-KR'); }

  /* ══════════════ 📖 커플 교환일기 ══════════════ */
  var MOODS = [
    { k: '🥰', lb: '설렘' }, { k: '😊', lb: '행복' }, { k: '😴', lb: '피곤' },
    { k: '🥺', lb: '서운' }, { k: '🔥', lb: '열정' }
  ];
  var WEATHERS = ['☀️', '⛅', '🌧️', '❄️'];

  function diaryDateLabel(ds) {
    var d = parseYMD(ds || '');
    if (!d) return String(ds || '');
    var dow = ['일', '월', '화', '수', '목', '금', '토'][d.getDay()];
    return (d.getMonth() + 1) + '월 ' + d.getDate() + '일 ' + dow + '요일';
  }
  /* 🗓️ 기간 일기 (v70) — entry_date(시작일) ~ end_date(종료일).
     end_date 가 비었거나 시작일과 같거나 거꾸로면 예전처럼 '하루' 일기로 안전하게 읽는다.
     기존 단일 날짜 일기(end_date 없음/'' )와 100% 호환. */
  var DIARY_RANGE_MAX = 366;   /* 한 일기의 기간은 최대 1년 */
  function isYMD(s) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(String(s || ''))) return false;
    var d = parseYMD(s);
    return !!d && ymd(d) === String(s);   /* 2026-13-99 같은 망가진 날짜 거르기 */
  }
  function diaryRange(d) {
    var s = String((d && d.entry_date) || '');
    var e = String((d && d.end_date) || '');
    if (!isYMD(s)) return { start: s, end: s, days: 1, ranged: false };
    if (!isYMD(e) || e <= s) return { start: s, end: s, days: 1, ranged: false };
    var n = dayDiff(s, e);
    if (n == null || n < 1) return { start: s, end: s, days: 1, ranged: false };
    if (n >= DIARY_RANGE_MAX) e = addDays(s, DIARY_RANGE_MAX - 1);
    return { start: s, end: e, days: dayDiff(s, e) + 1, ranged: true };
  }
  function diaryCovers(d, ds) {
    if (!ds) return false;
    var r = diaryRange(d);
    if (!isYMD(r.start)) return false;
    return r.start <= ds && ds <= r.end;
  }
  function diaryRangeShort(s, e) {
    var a = parseYMD(s || ''), b = parseYMD(e || '');
    if (!a || !b) return '';
    var D7 = ['일', '월', '화', '수', '목', '금', '토'];
    var lbl = function (x, withMonth) {
      return (withMonth ? (x.getMonth() + 1) + '월 ' : '') + x.getDate() + '일(' + D7[x.getDay()] + ')';
    };
    var dm = (a.getMonth() !== b.getMonth() || a.getFullYear() !== b.getFullYear());
    return lbl(a, true) + ' ~ ' + lbl(b, dm);
  }
  /* 일기가 걸친 모든 날(기간 일기는 시작~종료 사이 모든 날)을 한 번씩 훑는다 */
  function diaryForEachDay(d, fn) {
    var r = diaryRange(d);
    if (!isYMD(r.start)) return;
    if (!r.ranged) { fn(r.start); return; }
    var cur = r.start;
    for (var i = 0; i < r.days; i++) { fn(cur); cur = addDays(cur, 1); }
  }
  function moodIndex(k) {
    for (var i = 0; i < MOODS.length; i++) if (MOODS[i].k === k) return i;
    return -1;
  }
  function diaryHearts(d) {
    var h = d && d.hearts ? d.hearts : {};
    if (typeof h === 'string') { try { h = JSON.parse(h); } catch (e) { h = {}; } }
    return (h && typeof h === 'object' && !Array.isArray(h)) ? h : {};
  }
  function diaryComments(d) {
    var c = d && d.comments;
    if (typeof c === 'string') { try { c = JSON.parse(c); } catch (e) { c = []; } }
    return Array.isArray(c) ? c : [];
  }
  function heartCount(h) {
    var n = 0;
    Object.keys(h || {}).forEach(function (k) { if (h[k]) n++; });
    return n;
  }
  /* 피드 필터 이름 — '내 사진 / 자기 사진' 은 폰마다 뒤집혀 헷갈려서
     그 사람의 동물(이모지)로 부른다. 이모지를 바꾼 방은 그 동물 이름으로. */
  var ANIMAL_NAME = {
    '🐻': '흑곰', '🐰': '토끼', '🦊': '여우', '🐶': '강아지', '🐱': '고양이', '🐣': '병아리',
    '🐨': '코알라', '🦁': '사자', '🐷': '돼지', '🐹': '햄스터', '🐯': '호랑이', '🐼': '판다'
  };
  function photoFilterLabel(side) {
    var em = emojiOf(side);
    return em + ' ' + (ANIMAL_NAME[em] || nameOf(side)) + ' 사진';
  }
  function updateFeedFilterLabels() {
    var a = $('#feedTabA'), b = $('#feedTabB');
    if (a) a.textContent = photoFilterLabel('a');
    if (b) b.textContent = photoFilterLabel('b');
  }
  function setFeedMode(m) {
    S.feedMode = (m === 'diary') ? 'diary' : 'photo';
    var v = $('#v-feed');
    if (v) v.setAttribute('data-m', S.feedMode);
    Array.prototype.forEach.call(document.querySelectorAll('#feedSeg button'), function (b) {
      b.classList.toggle('on', b.getAttribute('data-m') === S.feedMode);
    });
    var np = $('#btnNewPhoto'), nd = $('#btnNewDiary');
    if (np) np.hidden = S.feedMode !== 'photo';
    if (nd) nd.hidden = S.feedMode !== 'diary';
    if (S.feedMode === 'diary') renderDiary(); else renderFeed();
  }
  function renderDiary() {
    var hosts = [$('#diaryList'), $('#tabDiaryList')].filter(Boolean);
    if (!hosts.length) return;
    var rows = (S.diaries || []).slice().sort(function (x, y) {
      var a = String(x.entry_date || ''), b = String(y.entry_date || '');
      if (a !== b) return a < b ? 1 : -1;
      return Number(y.id) - Number(x.id);
    });
    hosts.forEach(function (list) {
      /* v70 — 다이어리 탭에서 날짜를 고르면 그날(또는 그날을 덮는 기간)의 일기만 보여 준다.
         사진 피드의 교환일기(#diaryList)는 날짜 선택과 상관없이 늘 전체를 보여 준다. */
      var isTab = list.id === 'tabDiaryList';
      var sel = isTab ? (S.dyDate || '') : '';
      var show = sel ? rows.filter(function (d) { return diaryCovers(d, sel); }) : rows;
      list.textContent = '';
      if (sel) {
        var bar = el('div', 'diary-selbar');
        bar.appendChild(el('span', 'dsb-txt', '📅 ' + mdLabel(sel) + ' (' + shortDow(sel) + ') · 이 날의 일기'));
        var back = el('button', 'plan-reset', '↩️ 전체 일기 보기');
        back.type = 'button';
        back.addEventListener('click', function () {
          S.dyDate = '';
          renderPlanCalendar(); renderPlanList(); renderDiary();
        });
        bar.appendChild(back);
        list.appendChild(bar);
      }
      if (!show.length) {
        var em = el('div', 'empty', sel
          ? '이 날에 쓴 일기가 없어요.\n「✍️ 일기 쓰기」로 ' + mdLabel(sel) + ' 이야기를 남겨 볼까요? 📖'
          : '아직 교환일기가 없어요.\n오늘 하루를 한 장씩 남겨 보세요 📖');
        em.style.whiteSpace = 'pre-wrap';
        list.appendChild(em);
        return;
      }
      show.forEach(function (d) { list.appendChild(diaryNode(d)); });
    });
  }
  function diaryNode(d) {
    var heart = diaryHearts(d);
    var cs = diaryComments(d);
    var mi = moodIndex(d.mood);
    var art = el('article', 'diary' + (mi >= 0 ? ' mood-' + mi : ''));

    var top = el('div', 'd-top');
    top.appendChild(el('span', 'd-auth', nickLine(d.sender)));
    top.appendChild(el('span', 'd-date', diaryDateLabel(d.entry_date)));
    var badges = String(d.mood || '') + (d.weather ? ' ' + d.weather : '');
    if (badges.trim()) top.appendChild(el('span', 'd-badges', badges.trim()));
    if (d.sender === S.me) {
      var tools = el('div', 'd-tools');
      var ed = el('button', null, '✏️');
      ed.type = 'button';
      ed.setAttribute('aria-label', '일기 고치기');
      ed.addEventListener('click', function () { openDiarySheet(d); });
      tools.appendChild(ed);
      var rm = el('button', null, '🗑');
      rm.type = 'button';
      rm.setAttribute('aria-label', '일기 지우기');
      rm.addEventListener('click', function () { deleteDiary(d); });
      tools.appendChild(rm);
      top.appendChild(tools);
    }
    art.appendChild(top);
    var regD = diaryCityOf(d);   /* v76 — 연결된 지역 배지 */
    if (regD) art.appendChild(el('span', 'reg-chip', '📍 ' + regD.name));

    /* 🗓️ 기간 일기면 시작~종료 배지 한 줄 (v70) */
    var rgD = diaryRange(d);
    if (rgD.ranged) {
      var rng = el('div', 'd-range');
      rng.appendChild(el('span', 'd-range-ic', '🗓️'));
      rng.appendChild(document.createTextNode(diaryRangeShort(rgD.start, rgD.end) + ' · ' + rgD.days + '일간'));
      art.appendChild(rng);
    }

    if (d.title) art.appendChild(el('h3', 'd-title', d.title));
    art.appendChild(el('p', 'd-body', d.body || ''));

    var foot = el('div', 'd-foot');
    if (d.created_at) foot.appendChild(el('span', 'd-tm', timeStr(d.created_at)));
    var hb = el('button', 'd-heart' + (heart[S.me] ? ' on' : ''), '❤️ ' + heartCount(heart));
    hb.type = 'button';
    hb.setAttribute('aria-label', '하트');
    hb.addEventListener('click', function () { toggleDiaryHeart(d); });
    foot.appendChild(hb);

    var cb = el('button', 'd-cmt', '💬 ' + cs.length);
    cb.type = 'button';
    cb.addEventListener('click', function () {
      var inp = art.querySelector('.d-cin input');
      if (inp) inp.focus();
    });
    foot.appendChild(cb);
    art.appendChild(foot);

    if (cs.length) {
      var cl = el('div', 'd-comments');
      cs.forEach(function (c) {
        var line = el('div', 'dc');
        line.appendChild(el('b', null, nameOf(c.sender)));
        line.appendChild(document.createTextNode(c.text || ''));
        cl.appendChild(line);
      });
      art.appendChild(cl);
    }

    var cin = el('div', 'd-cin');
    var inp = el('input');
    inp.placeholder = '한 줄 답장';
    inp.maxLength = 200;
    inp.autocomplete = 'off';
    var btn = el('button', null, '등록');
    btn.type = 'button';
    var submit = function () {
      var v = (inp.value || '').trim();
      if (!v) return;
      inp.value = '';
      addDiaryComment(d, v);
    };
    btn.addEventListener('click', submit);
    inp.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); submit(); } });
    cin.appendChild(inp); cin.appendChild(btn);
    art.appendChild(cin);
    return art;
  }
  async function toggleDiaryHeart(d) {
    var now = diaryHearts(d), next = {};
    Object.keys(now).forEach(function (k) { if (now[k]) next[k] = true; });
    if (next[S.me]) delete next[S.me]; else next[S.me] = true;
    if (!next.a && !next.b) next = {};
    d.hearts = next;
    renderDiary();
    var r = await sb.from('couple_diaries').update({ hearts: next, updated_at: new Date().toISOString() }).eq('id', d.id);
    if (r.error) toast('하트 실패: ' + r.error.message);
  }
  async function addDiaryComment(d, text) {
    var cs = diaryComments(d).slice();
    cs.push({ id: Date.now(), sender: S.me, text: text, at: new Date().toISOString() });
    var r = await sb.from('couple_diaries').update({ comments: cs, updated_at: new Date().toISOString() }).eq('id', d.id);
    if (r.error) { toast('답장 실패: ' + r.error.message); return; }
    d.comments = cs;
    renderDiary();
  }
  async function deleteDiary(d) {
    var ok = window.confirm('이 일기를 지울까요? 되돌릴 수 없어요');
    if (!ok) return;
    var r = await sb.from('couple_diaries').delete().eq('id', d.id);
    if (r.error) { toast('삭제 실패: ' + r.error.message); return; }
    toast('🗑 일기를 지웠어요');
    reloadDiaries();
  }
  async function reloadDiaries() {
    var r = await sb.from('couple_diaries').select('*').eq('room_code', S.code).order('id', { ascending: false }).limit(300);
    if (!r.error) {
      S.diaries = r.data || []; renderDiary(); renderPlanCalendar();
      if (S.tab === 'map') { try { renderMap(); } catch (e) {} }   /* v76 — 지도 상세의 일기 수 갱신 */
    }
  }

  /* ══════════════ 📅 다이어리 탭 (v40) ══════════════ */
  /* 미니 달력(약속·일기 있는 날에 점) + 다가오는 약속 리스트 + 교환일기.
     약속은 couple_plans 테이블에 방 단위로 저장돼서 상대 폰에도 실시간으로 뜬다. */
  var DOW = ['일', '월', '화', '수', '목', '금', '토'];
  function shortDow(ds) { var d = parseYMD(ds); return d ? DOW[d.getDay()] : ''; }
  /* 🔴 대한민국 관공서 공휴일 (v42) — 우주항공청 월력요항·관공서의 공휴일에 관한 규정 기준.
     2026년 4월 30일 개정으로 노동절(5.1)·제헌절(7.17)이 공휴일에 더해졌고,
     대체공휴일 규칙(제3조): 국경일·노동절·어린이날·부처님오신날·기독탄신일은 토·일과 겹치면,
     설날·추석 연휴는 일요일과 겹치면 그 다음 첫 평일이 대체공휴일. 신정·현충일·선거일은 대체 없음. */
  var HOLIDAYS = {
    '2026-01-01': ['신정', '신정'],
    '2026-02-16': ['설날 연휴', '설연휴'],
    '2026-02-17': ['설날', '설날'],
    '2026-02-18': ['설날 연휴', '설연휴'],
    '2026-03-01': ['삼일절', '삼일절'],
    '2026-03-02': ['삼일절 대체공휴일', '삼일절 대체'],
    '2026-05-01': ['노동절', '노동절'],
    '2026-05-05': ['어린이날', '어린이날'],
    '2026-05-24': ['부처님오신날', '부처님'],
    '2026-05-25': ['부처님오신날 대체공휴일', '부처님 대체'],
    '2026-06-03': ['전국동시지방선거', '지방선거'],
    '2026-06-06': ['현충일', '현충일'],
    '2026-07-17': ['제헌절', '제헌절'],
    '2026-08-15': ['광복절', '광복절'],
    '2026-08-17': ['광복절 대체공휴일', '광복절 대체'],
    '2026-09-24': ['추석 연휴', '추석연휴'],
    '2026-09-25': ['추석', '추석'],
    '2026-09-26': ['추석 연휴', '추석연휴'],
    '2026-10-03': ['개천절', '개천절'],
    '2026-10-05': ['개천절 대체공휴일', '개천절 대체'],
    '2026-10-09': ['한글날', '한글날'],
    '2026-12-25': ['크리스마스(기독탄신일)', '성탄절'],
    '2027-01-01': ['신정', '신정'],
    '2027-02-05': ['설날 연휴', '설연휴'],
    '2027-02-06': ['설날', '설날'],
    '2027-02-07': ['설날 연휴', '설연휴'],
    '2027-02-08': ['설날 대체공휴일', '설날 대체'],
    '2027-03-01': ['삼일절', '삼일절'],
    '2027-05-01': ['노동절', '노동절'],
    '2027-05-03': ['노동절 대체공휴일', '노동절 대체'],
    '2027-05-05': ['어린이날', '어린이날'],
    '2027-05-13': ['부처님오신날', '부처님'],
    '2027-06-06': ['현충일', '현충일'],
    '2027-07-17': ['제헌절', '제헌절'],
    '2027-07-19': ['제헌절 대체공휴일', '제헌절 대체'],
    '2027-08-15': ['광복절', '광복절'],
    '2027-08-16': ['광복절 대체공휴일', '광복절 대체'],
    '2027-09-14': ['추석 연휴', '추석연휴'],
    '2027-09-15': ['추석', '추석'],
    '2027-09-16': ['추석 연휴', '추석연휴'],
    '2027-10-03': ['개천절', '개천절'],
    '2027-10-04': ['개천절 대체공휴일', '개천절 대체'],
    '2027-10-09': ['한글날', '한글날'],
    '2027-10-11': ['한글날 대체공휴일', '한글날 대체'],
    '2027-12-25': ['크리스마스(기독탄신일)', '성탄절'],
    '2027-12-27': ['성탄절 대체공휴일', '성탄절 대체']
  };
  function holidayOf(ds) {
    var h = HOLIDAYS[String(ds || '')];
    return h ? { name: h[0], short: h[1] } : null;
  }
  /* 그 달에 있는 공휴일을 "25일 성탄절 · 27일 성탄절 대체" 처럼 */
  function monthHolidayLine(y, mo) {
    var pre = y + '-' + pad2(mo + 1) + '-';
    var parts = [];
    Object.keys(HOLIDAYS).sort().forEach(function (ds) {
      if (ds.indexOf(pre) !== 0) return;
      parts.push(Number(ds.slice(8, 10)) + '일 ' + HOLIDAYS[ds][1]);
    });
    return parts.join(' · ');
  }
  /* 🗓️ 약속 색상 태그 (v42) — couple_plans.color 키와 화면 색을 한 곳에 모아 둔다 */
  var PLAN_COLORS = {
    pink: { hex: '#ef4b78', soft: '#ffe9ef', dark: '#b8164a', name: '핑크' },
    blue: { hex: '#3b82f6', soft: '#e8f1ff', dark: '#1d4ed8', name: '블루' },
    mint: { hex: '#10b981', soft: '#e3f8f0', dark: '#047857', name: '민트' },
    amber: { hex: '#f59e0b', soft: '#fff4dc', dark: '#a16207', name: '옐로우' },
    purple: { hex: '#8b5cf6', soft: '#f2ecff', dark: '#6d28d9', name: '퍼플' },
    orange: { hex: '#f97316', soft: '#ffefe3', dark: '#c2410c', name: '오렌지' }
  };
  var PLAN_COLOR_KEYS = ['pink', 'blue', 'mint', 'amber', 'purple', 'orange'];
  function planColorKey(p) {
    var k = p && String(p.color || '');
    return (k && PLAN_COLORS[k]) ? k : 'pink';   /* ''·모르는 값은 핑크로 안전하게 */
  }
  /* ⏰ 약속 시간 (v51) — DB 에는 'HH:MM'(24시간) 한 가지로만 저장한다.
     빈 값/null 이면 종일·미정. 옛 행(v50 이전)은 plan_time 자체가 없어 null 로 온다. */
  function planTimeKey(t) {
    var m = /^(\d{1,2}):(\d{2})$/.exec(String(t == null ? '' : t).trim());
    if (!m) return '';
    var h = Number(m[1]), mi = Number(m[2]);
    if (h > 23 || mi > 59) return '';
    return pad2(h) + ':' + pad2(mi);
  }
  /* 화면용 — '18:30' → '오후 6:30', '09:00' → '오전 9:00' */
  function planTimeText(t) {
    var k = planTimeKey(t);
    if (!k) return '';
    var h = Number(k.slice(0, 2)), mi = k.slice(3, 5);
    var ap = h < 12 ? '오전' : '오후';
    var hh = h % 12; if (hh === 0) hh = 12;
    return ap + ' ' + hh + ':' + mi;
  }
  /* 정렬용 — 시간 없는 약속(종일·미정)은 '99:99' 로 그날 맨 뒤 */
  function planTimeSort(t) {
    var k = planTimeKey(t);
    return k || '99:99';
  }
  /* 같은 날 약속 정렬 — 시간 있는 것부터 시간순, 종일·미정은 뒤, 같은 시간이면 만든 순 */
  function planSortRows(rows) {
    return (rows || []).slice().sort(function (a, b) {
      var da = String(a.plan_date || ''), db = String(b.plan_date || '');
      if (da !== db) return da < db ? -1 : 1;
      var ka = planTimeSort(a.plan_time), kb = planTimeSort(b.plan_time);
      if (ka !== kb) return ka < kb ? -1 : 1;
      return Number(a.id) - Number(b.id);
    });
  }
  /* 🗓️ 기간 약속 (v72) — plan_date(시작일) ~ end_date(종료일).
     end_date 가 비었거나 시작일과 같거나 거꾸로면 예전처럼 '하루' 약속으로 안전하게 읽는다.
     기존 단일 날짜 약속(end_date 없음/'')과 100% 호환. */
  var PLAN_RANGE_MAX = 366;   /* 한 약속의 기간은 최대 1년 */
  function planRange(p) {
    var s = String((p && p.plan_date) || '');
    var e = String((p && p.end_date) || '');
    if (!isYMD(s)) return { start: s, end: s, days: 1, ranged: false };
    if (!isYMD(e) || e <= s) return { start: s, end: s, days: 1, ranged: false };
    var n = dayDiff(s, e);
    if (n == null || n < 1) return { start: s, end: s, days: 1, ranged: false };
    if (n >= PLAN_RANGE_MAX) e = addDays(s, PLAN_RANGE_MAX - 1);
    return { start: s, end: e, days: dayDiff(s, e) + 1, ranged: true };
  }
  function planCovers(p, ds) {
    if (!ds) return false;
    var r = planRange(p);
    if (!isYMD(r.start)) return false;
    return r.start <= ds && ds <= r.end;
  }
  /* 약속이 걸친 모든 날(기간 약속은 시작~종료 사이 모든 날)을 한 번씩 훑는다 */
  function planForEachDay(p, fn) {
    var r = planRange(p);
    if (!isYMD(r.start)) return;
    if (!r.ranged) { fn(r.start); return; }
    var cur = r.start;
    for (var i = 0; i < r.days; i++) { fn(cur); cur = addDays(cur, 1); }
  }
  function planColorOfDay(ds) {
    var rows = S.plans || [];
    for (var i = 0; i < rows.length; i++) {
      if (planCovers(rows[i], ds)) return planColorKey(rows[i]);
    }
    return '';
  }
  function mdLabel(ds) {
    var d = parseYMD(ds);
    if (!d) return String(ds || '');
    return (d.getMonth() + 1) + '월 ' + d.getDate() + '일';
  }
  function planDaysMap() {
    var m = {};
    (S.plans || []).forEach(function (p) { planForEachDay(p, function (ds) { m[ds] = (m[ds] || 0) + 1; }); });
    return m;
  }
  /* v72 — 기간 약속이 덮는 날마다 그날을 덮는 첫 기간 약속의 id·색. 달력에 같은 색 띠(pl-bar)를
     이어 그리는 데 쓴다. 기간 약속이 아닌 하루 약속은 예전처럼 점(•)으로 표시한다. */
  function planRangeLeads() {
    var lead = {};
    (S.plans || []).forEach(function (p) {
      var r = planRange(p);
      if (!r.ranged) return;
      for (var i = 0; i < r.days; i++) {
        var ds = addDays(r.start, i);
        if (!lead[ds]) lead[ds] = { id: p.id, color: planColorKey(p) };
      }
    });
    return lead;
  }
  /* v72 — 하루짜리(기간 아님) 약속 수 — 달력 점(•) 표시용 */
  function planSingleDaysMap() {
    var m = {};
    (S.plans || []).forEach(function (p) {
      if (planRange(p).ranged) return;
      var ds = String(p.plan_date || '');
      if (isYMD(ds)) m[ds] = (m[ds] || 0) + 1;
    });
    return m;
  }
  function diaryDaysMap() {
    var m = {};
    (S.diaries || []).forEach(function (d) { diaryForEachDay(d, function (ds) { m[ds] = true; }); });
    return m;
  }
  /* v70 — 기간 일기가 덮는 날. 달력에서 같은 색 띠로 이어 칠하는 데 쓴다. */
  function diaryRangeDaysMap() {
    var m = {};
    (S.diaries || []).forEach(function (d) {
      if (!diaryRange(d).ranged) return;
      diaryForEachDay(d, function (ds) { m[ds] = true; });
    });
    return m;
  }
  /* v49 — 달력 날짜 칸에 띄울 '그날 쓴 사람'. 그 날짜의 일기·약속 sender 를 모아
     a·b 를 한 번씩만 남긴다(같은 사람이 여러 개 써도 아이콘은 1개, 둘 다면 둘 다).
     sender 가 비어 있는 v48 이전 옛 글은 누가 썼는지 알 수 없어 넣지 않는다. */
  function authDaysMap() {
    var m = {};
    function add(ds, side) {
      if (!ds || (side !== 'a' && side !== 'b')) return;
      var rec = m[ds] || (m[ds] = { a: false, b: false });
      rec[side] = true;
    }
    (S.diaries || []).forEach(function (d) { diaryForEachDay(d, function (ds) { add(ds, d.sender); }); });
    (S.plans || []).forEach(function (p) { planForEachDay(p, function (ds) { add(ds, p.sender); }); });
    return m;
  }
  function authSides(rec) {
    if (!rec) return [];
    return ['a', 'b'].filter(function (s) { return rec[s]; });
  }
  function dyInitCal() {
    if (S.dyM < 0 || S.dyM > 11) { var n = new Date(); S.dyY = n.getFullYear(); S.dyM = n.getMonth(); }
  }
  function shiftDyMonth(n) {
    dyInitCal();
    var d = new Date(S.dyY, S.dyM + n, 1);
    S.dyY = d.getFullYear(); S.dyM = d.getMonth();
    renderPlanCalendar(); renderPlanList();
  }
  function renderDiaryTab() {
    dyInitCal();
    renderPlanCalendar();
    renderPlanList();
    renderDiary();
    renderDiarySeason();
  }
  /* 🎄 다이어리 상단 — 가장 가까운 시즌·기념일 칩 (v58) */
  function renderDiarySeason() {
    var box = $('#dySeason');
    if (!box) return;
    box.textContent = '';
    var ev = upcomingEvents()[0];
    if (!ev) return;
    var chip = el('button', 'dy-season-chip' + (ev.days === 0 ? ' today' : ''),
      seasonLabel(ev.em, ev.label, ev.days) + ' · ' + seasonDateText(ev.date));
    chip.type = 'button';
    chip.setAttribute('aria-label', '다가오는 시즌·기념일 보기');
    chip.addEventListener('click', openSeasonSheet);
    box.appendChild(chip);
  }
  function renderPlanCalendar() {
    var grid = $('#dyCalGrid');
    if (!grid) return;
    dyInitCal();
    var y = S.dyY, mo = S.dyM;
    var title = $('#dyCalTitle');
    if (title) title.textContent = y + '년 ' + (mo + 1) + '월';
    grid.textContent = '';
    var startPad = new Date(y, mo, 1).getDay();
    var daysInMonth = new Date(y, mo + 1, 0).getDate();
    var prevDays = new Date(y, mo, 0).getDate();
    var pm = planDaysMap(), dm = diaryDaysMap(), am = authDaysMap(), rgm = diaryRangeDaysMap();
    var plLead = planRangeLeads(), psm = planSingleDaysMap();
    var today = todayStr();
    var cells = [];
    var i, d;
    for (i = startPad - 1; i >= 0; i--) cells.push({ d: new Date(y, mo - 1, prevDays - i), out: true });
    for (d = 1; d <= daysInMonth; d++) cells.push({ d: new Date(y, mo, d), out: false });
    for (var k = 1; cells.length % 7; k++) cells.push({ d: new Date(y, mo + 1, k), out: true });
    cells.forEach(function (c, ci) {
      var key = ymd(c.d);
      var dw = c.d.getDay();
      var hol = holidayOf(key);
      var cls = 'cal-cell dy-cell' + (c.out ? ' out' : '') + (key === today ? ' today' : '') + (S.dyDate === key ? ' sel' : '') +
        (dw === 0 ? ' sun' : (dw === 6 ? ' sat' : '')) + (hol ? ' hol' : '');
      if (pm[key]) cls += ' has-plan';
      /* v70 — 기간 일기 연속 색칠: 이 칸이 기간에 덮이고, 같은 주줄의 앞/뒤 칸도
         같은 기간에 덮였으면 모서리를 펴서 한 줄 띠처럼 이어 준다.
         줄이 바뀌면(일→토 또는 월→일) 거기서 둥근 끝으로 끊어 준다. */
      var inRange = !c.out && !!rgm[key];
      if (inRange) {
        var col = ci % 7;
        var prevOn = col > 0 && !cells[ci - 1].out && !!rgm[ymd(cells[ci - 1].d)];
        var nextOn = col < 6 && ci + 1 < cells.length && !cells[ci + 1].out && !!rgm[ymd(cells[ci + 1].d)];
        cls += ' dy-rng' + (prevOn ? ' rng-l' : '') + (nextOn ? ' rng-r' : '');
      }
      /* v72 — 기간 약속 연속 띠: 이 칸을 덮는 첫 기간 약속이 있고, 같은 주줄의 앞/뒤 칸을
         같은 약속이 덮으면 띠를 이어 준다. 줄이 바뀌면 거기서 둥근 끝으로 끊는다. */
      var pLead = !c.out ? plLead[key] : null;
      var pConnL = false, pConnR = false;
      if (pLead) {
        var pcol = ci % 7;
        var pPrev = pcol > 0 && !cells[ci - 1].out ? plLead[ymd(cells[ci - 1].d)] : null;
        var pNext = pcol < 6 && ci + 1 < cells.length && !cells[ci + 1].out ? plLead[ymd(cells[ci + 1].d)] : null;
        pConnL = !!pPrev && String(pPrev.id) === String(pLead.id);
        pConnR = !!pNext && String(pNext.id) === String(pLead.id);
        cls += ' pl-rng' + (pConnL ? ' pl-l' : '') + (pConnR ? ' pl-r' : '');
      }
      var sides = authSides(am[key]);
      if (sides.length) cls += ' has-auth';
      var cell = el('button', cls);
      cell.type = 'button';
      cell.setAttribute('data-date', key);
      cell.setAttribute('aria-label', mdLabel(key) + (hol ? ' ' + hol.name : '') + (pm[key] ? ' 약속 ' + pm[key] + '개' : '') + (dm[key] ? (inRange ? ' 기간 일기' : ' 일기') : '') +
        (sides.length ? ' 쓴 사람 ' + sides.map(function (s) { return nameOf(s); }).join('·') : ''));
      if (sides.length) {
        /* v49 — 그날 쓴 사람의 동물 이모지(🐻/🐰). 390px 폰에서 칸 폭이 42px 남짓이라
           두 자리 날짜 + 둘 다 쓴 날도 넘치지 않게 숫자 아래 한 줄로 붙인다. */
        cell.appendChild(el('span', 'dy-num', String(c.d.getDate())));
        var au = el('span', 'dy-auth');
        au.setAttribute('aria-hidden', 'true');
        sides.forEach(function (s) { au.appendChild(el('i', null, emojiOf(s))); });
        cell.appendChild(au);
      } else {
        cell.appendChild(el('span', 'dy-num', String(c.d.getDate())));
      }
      if (hol) cell.appendChild(el('span', 'dy-hol', hol.short));
      if (pm[key]) {
        var pc = PLAN_COLORS[planColorOfDay(key) || 'pink'];
        cell.style.setProperty('--pl-soft', pc.soft);
      }
      /* v72 — 기간 약속이 덮는 날은 선택한 색상 태그 그대로 아래쪽에 연속 띠를 그린다 */
      if (pLead) {
        var pbar = el('span', 'pl-bar' + (pConnL ? ' pl-l' : '') + (pConnR ? ' pl-r' : ''));
        pbar.setAttribute('aria-hidden', 'true');
        pbar.style.background = PLAN_COLORS[pLead.color || 'pink'].hex;
        cell.appendChild(pbar);
      }
      if (psm[key] || dm[key]) {
        var bw = el('span', 'mini-badges');
        if (psm[key]) {
          var dot = el('i', 'pl');
          var pk = planColorOfDay(key);
          dot.style.background = PLAN_COLORS[pk || 'pink'].hex;
          bw.appendChild(dot);
        }
        if (dm[key]) bw.appendChild(el('i', 'di'));
        cell.appendChild(bw);
      }
      if (pm[key] > 1) cell.appendChild(el('span', 'dy-cnt', String(pm[key])));
      cell.addEventListener('click', function () {
        S.dyDate = (S.dyDate === key) ? '' : key;
        if (c.out) { S.dyY = c.d.getFullYear(); S.dyM = c.d.getMonth(); }
        renderPlanCalendar(); renderPlanList(); renderDiary();
      });
      grid.appendChild(cell);
    });
    renderHolidayNote(y, mo);
  }
  /* 🔴 달력 아래 — 선택한 날이 공휴일이면 이름 배지, 늘 「12/25 약속 바로 쓰기」 버튼 */
  function renderHolidayNote(y, mo) {
    var host = $('#dyHoliday');
    if (!host) return;
    host.textContent = '';
    var hol = S.dyDate ? holidayOf(S.dyDate) : null;
    var line = el('div', 'dh-row');
    if (hol) {
      line.appendChild(el('span', 'dh-badge', '🔴 ' + mdLabel(S.dyDate) + ' (' + shortDow(S.dyDate) + ') · ' + hol.name));
    } else if (S.dyDate) {
      line.appendChild(el('span', 'dh-badge plain', '📅 ' + mdLabel(S.dyDate) + ' (' + shortDow(S.dyDate) + ')'));
    } else {
      var mline = monthHolidayLine(y, mo);
      if (!mline) return;
      line.appendChild(el('span', 'dh-badge plain', '🔴 이달 공휴일 · ' + mline));
    }
    host.appendChild(line);
    if (S.dyDate) {
      var ds = parseYMD(S.dyDate);
      var lbl = ds ? ((ds.getMonth() + 1) + '/' + ds.getDate()) : '';
      var quick = el('button', 'dh-add', '＋ ' + lbl + ' 약속 바로 쓰기');
      quick.type = 'button';
      quick.addEventListener('click', function () { openPlanSheet(null, S.dyDate, { focusTitle: true }); });
      host.appendChild(quick);
    }
  }
  /* D-day 배지 — 기간 약속이 오늘을 끼고 있으면 「진행 중」 (v72) */
  function planDdayLabel(p) {
    var rg = (typeof p === 'string') ? { start: p, end: p, ranged: false } : planRange(p);
    var today = todayStr();
    if (rg.ranged && rg.start <= today && today <= rg.end) return '진행 중';
    var n = dayDiff(today, rg.start);
    if (n == null) return '';
    if (n === 0) return '오늘';
    if (n === 1) return '내일';
    if (n > 1) return 'D-' + n;
    return 'D+' + Math.abs(n);
  }
  function renderPlanList() {
    var host = $('#dyPlanList');
    if (!host) return;
    host.textContent = '';
    var head = $('#dyPlanHead');
    var today = todayStr();
    var rows;
    if (S.dyDate) {
      if (head) head.textContent = '🗓️ ' + mdLabel(S.dyDate) + ' (' + shortDow(S.dyDate) + ') 약속';
      var back = el('button', 'plan-reset', '↩️ 다가오는 약속 보기');
      back.type = 'button';
      back.addEventListener('click', function () {
        S.dyDate = '';
        renderPlanCalendar();
        renderPlanList();
        renderDiary();
      });
      host.appendChild(back);
      /* v51 — 같은 날이면 시간순(종일·미정은 뒤) */
      /* v72 — 그날 하루 약속 + 그날을 덮는 기간 약속 모두 */
      rows = planSortRows((S.plans || []).filter(function (p) { return planCovers(p, S.dyDate); }));
    } else {
      if (head) head.textContent = '🗓️ 다가오는 약속';
      /* v72 — 오늘 이후 시작하는 약속 + 오늘이 기간 안에 있는 진행 중 약속 */
      rows = planSortRows((S.plans || []).filter(function (p) {
        var rg = planRange(p);
        return isYMD(rg.start) && rg.end >= today;
      }));
    }
    if (!rows.length) {
      host.appendChild(el('div', 'empty', S.dyDate
        ? '이 날은 아직 약속이 없어요. 「＋ 약속/일정 추가」로 잡아 볼까요? 🗓️'
        : '아직 잡힌 약속이 없어요. 「＋ 약속/일정 추가」로 첫 약속을 잡아 봐요 🗓️'));
      return;
    }
    rows.forEach(function (p) { host.appendChild(planNode(p)); });
  }
  function planNode(p) {
    var card = el('div', 'plan-card');
    var ck = planColorKey(p);
    var col = PLAN_COLORS[ck];
    card.setAttribute('data-color', ck);
    var dd = parseYMD(p.plan_date);
    var left = el('div', 'pc-date');
    left.appendChild(el('b', null, dd ? String(dd.getDate()) : '?'));
    left.appendChild(el('span', null, dd ? (dd.getMonth() + 1) + '월 ' + shortDow(p.plan_date) : ''));
    card.appendChild(left);

    var body = el('div', 'pc-body');
    var top = el('div', 'pc-top');
    top.appendChild(el('span', 'pc-author', nickLine(p.sender)));
    top.appendChild(el('b', 'pc-title', p.title || '약속'));
    if (ck !== 'pink') top.appendChild(el('span', 'pc-tag', col.name));
    var lbl = planDdayLabel(p);
    if (lbl) top.appendChild(el('span', 'pc-dd' + ((lbl === '오늘' || lbl === '진행 중') ? ' today' : ''), lbl));
    body.appendChild(top);
    /* 🗓️ 기간 약속이면 시작~종료 배지 한 줄 (v72) — 날짜를 골라 본 목록이면 몇 일째인지도 */
    var rgP = planRange(p);
    if (rgP.ranged) {
      var rtxt = diaryRangeShort(rgP.start, rgP.end) + ' · ' + rgP.days + '일간';
      if (S.dyDate && S.dyDate >= rgP.start && S.dyDate <= rgP.end) {
        rtxt += ' · ' + (dayDiff(rgP.start, S.dyDate) + 1) + '일째';
      }
      var prng = el('div', 'pc-range');
      prng.appendChild(el('span', 'pc-range-ic', '🗓️'));
      prng.appendChild(el('span', 'pc-range-txt', rtxt));
      body.appendChild(prng);
    }
    /* ⏰ 시간이 적힌 약속만 한 줄 (v51) */
    var tm = planTimeText(p.plan_time);
    if (tm) body.appendChild(el('div', 'pc-time', '⏰ ' + tm));
    if (p.place) body.appendChild(el('div', 'pc-place', '📍 ' + p.place));
    if (p.memo) body.appendChild(el('div', 'pc-memo', p.memo));

    var foot = el('div', 'pc-foot');
    var edit = el('button', 'pc-btn', '✏️');
    edit.type = 'button';
    edit.setAttribute('aria-label', '약속 고치기');
    edit.addEventListener('click', function (e) { e.stopPropagation(); openPlanSheet(p); });
    foot.appendChild(edit);
    var del = el('button', 'pc-btn danger', '🗑');
    del.type = 'button';
    del.setAttribute('aria-label', '약속 지우기');
    del.addEventListener('click', function (e) { e.stopPropagation(); deletePlan(p); });
    foot.appendChild(del);
    body.appendChild(foot);
    card.appendChild(body);
    card.addEventListener('click', function () { openPlanSheet(p); });
    return card;
  }

  /* 약속 추가/고치기 시트 — opts.focusTitle 이면 제목 칸에 바로 커서
     opts.place · opts.title 로 지도 랜덤 뽑기에서 도시를 미리 채워 넣는다. */
  function whoChips(current, onPick) {
    var row = el('div', 'who-row');
    var btns = [];
    ['a', 'b'].forEach(function (side) {
      var b = el('button', 'who-chip' + (side === current ? ' on' : ''));
      b.type = 'button';
      b.setAttribute('aria-pressed', side === current ? 'true' : 'false');
      b.setAttribute('aria-label', '작성자 ' + nickLine(side));
      b.appendChild(el('span', 'em', emojiOf(side)));
      b.appendChild(document.createTextNode(nameOf(side)));
      b.addEventListener('click', function () {
        btns.forEach(function (x) { x.classList.remove('on'); x.setAttribute('aria-pressed', 'false'); });
        b.classList.add('on');
        b.setAttribute('aria-pressed', 'true');
        onPick(side);
      });
      btns.push(b);
      row.appendChild(b);
    });
    return row;
  }
  function openPlanSheet(p, presetDate, opts) {
    opts = opts || {};
    var body = $('#sheetBody');
    body.textContent = '';
    var wrap = el('div', 'plan-sheet');
    wrap.appendChild(el('h3', null, p ? '✏️ 약속 고치기' : '🗓️ 약속/일정 추가'));

    /* 🐻/🐰 누구 약속인지 — 기본은 나, 필요하면 상대 이름으로도 남길 수 있다 (v48) */
    var fWho = el('div', 'f');
    fWho.appendChild(el('label', null, '누구 약속인가요?'));
    var sender = (p && p.sender) || S.me;
    fWho.appendChild(whoChips(sender, function (s) { sender = s; }));
    wrap.appendChild(fWho);

    /* 🗓️ 날짜 (v72) — 시작일 ~ 종료일. 종료일을 비우거나 시작일과 같게 두면
       예전처럼 하루 약속(plan_date 하나)으로 저장된다. */
    var f1 = el('div', 'f');
    f1.appendChild(el('label', null, '날짜 — 기간으로도 고를 수 있어요'));
    var pInit = planRange(p || {});
    var fDateRow = el('div', 'f-date-row');
    var cS = el('div', 'fd-cell');
    cS.appendChild(el('span', 'fd-lb', '시작일'));
    var inDate = document.createElement('input');
    inDate.type = 'date';
    inDate.setAttribute('aria-label', '시작일');
    inDate.value = (p && p.plan_date) || presetDate || S.dyDate || todayStr();
    cS.appendChild(inDate);
    fDateRow.appendChild(cS);
    fDateRow.appendChild(el('span', 'fd-tilde', '~'));
    var cE = el('div', 'fd-cell');
    cE.appendChild(el('span', 'fd-lb', '종료일 (선택)'));
    var inEnd = document.createElement('input');
    inEnd.type = 'date';
    inEnd.setAttribute('aria-label', '종료일 (선택)');
    inEnd.value = pInit.ranged ? pInit.end : '';
    cE.appendChild(inEnd);
    fDateRow.appendChild(cE);
    f1.appendChild(fDateRow);
    /* 고른 기간을 한 줄로 미리 보여 준다 — 「12월 10일(목) ~ 15일(화) · 6일간」 */
    var fSum = el('div', 'f-date-sum');
    var fSumTxt = el('span', 'fds-txt');
    var fSumClr = el('button', 'fds-clear', '하루로');
    fSumClr.type = 'button';
    fSumClr.setAttribute('aria-label', '종료일 비우기 (하루만)');
    fSum.appendChild(fSumTxt);
    fSum.appendChild(fSumClr);
    f1.appendChild(fSum);
    function readPlanRange() {
      var s = inDate.value || '';
      var e = inEnd.value || '';
      if (s && e && e < s) return { start: s, end: e, bad: true, days: 0, ranged: true };
      var useE = (s && e && e > s) ? e : '';
      var days = useE ? (dayDiff(s, useE) + 1) : 1;
      return { start: s, end: useE, bad: false, days: days, ranged: !!useE };
    }
    function paintPlanRange() {
      var r = readPlanRange();
      fSum.classList.toggle('bad', !!r.bad);
      if (r.bad) {
        fSumTxt.textContent = '⚠️ 종료일이 시작일보다 빨라요';
        fSumClr.hidden = true;
        return;
      }
      if (!r.start) { fSumTxt.textContent = '📅 시작일을 골라 주세요'; fSumClr.hidden = true; return; }
      if (r.ranged) {
        fSumTxt.textContent = '🗓️ ' + diaryRangeShort(r.start, r.end) + ' · ' + r.days + '일간';
        fSumClr.hidden = false;
      } else {
        fSumTxt.textContent = '📅 ' + diaryDateLabel(r.start) + ' · 하루';
        fSumClr.hidden = true;
      }
    }
    inDate.addEventListener('input', paintPlanRange);
    inDate.addEventListener('change', paintPlanRange);
    inEnd.addEventListener('input', paintPlanRange);
    inEnd.addEventListener('change', paintPlanRange);
    fSumClr.addEventListener('click', function () { inEnd.value = ''; paintPlanRange(); });
    paintPlanRange();
    var quick = el('div');
    quick.style.cssText = 'display:flex;gap:6px;margin-top:6px';
    [['오늘', 0], ['내일', 1], ['다음 주', 7]].forEach(function (pair) {
      var b = el('button', 'btn-ghost', pair[0]);
      b.type = 'button';
      b.style.cssText = 'padding:8px;font-size:12.5px;flex:1';
      b.addEventListener('click', function () {
        var ns = addDays(todayStr(), pair[1]);
        var cur = readPlanRange();
        if (cur.ranged && !cur.bad && isYMD(inDate.value) && isYMD(inEnd.value)) {
          /* 기간을 고른 상태면 기간 길이를 그대로 두고 통째로 옮긴다 */
          var delta = dayDiff(inDate.value, ns);
          inDate.value = ns;
          if (delta != null) inEnd.value = addDays(inEnd.value, delta);
        } else {
          inDate.value = ns;
        }
        paintPlanRange();
      });
      quick.appendChild(b);
    });
    f1.appendChild(quick);
    wrap.appendChild(f1);

    /* ⏰ 시간 (v51) — 선택 사항. 비워 두면 종일·미정으로 저장된다.
       390px 시트 폭에서도 날짜 칩과 같은 줄을 꽉 채우고, 시간 칸이 남는 폭을 다 쓴다. */
    var fT = el('div', 'f');
    fT.appendChild(el('label', null, '⏰ 시간 (안 써도 돼요)'));
    var tRow = el('div', 'f-time-row');
    var inTime = document.createElement('input');
    inTime.type = 'time';
    inTime.step = 300;                 /* 5분 단위 */
    inTime.setAttribute('aria-label', '약속 시간');
    inTime.value = planTimeKey(p && p.plan_time);
    tRow.appendChild(inTime);
    var tClear = el('button', 'f-time-clear', '종일/미정');
    tClear.type = 'button';
    tClear.setAttribute('aria-label', '시간 비우기 (종일·미정)');
    tRow.appendChild(tClear);
    fT.appendChild(tRow);
    var tChips = el('div', 'f-time-chips');
    var tChipBtns = [];
    [['12:00', '점심 12:00'], ['18:30', '저녁 6:30'], ['20:00', '밤 8:00']].forEach(function (pair) {
      var b = el('button', null, pair[1]);
      b.type = 'button';
      b.setAttribute('data-time', pair[0]);
      b.addEventListener('click', function () {
        inTime.value = pair[0];
        markTimeChips();
      });
      tChipBtns.push(b);
      tChips.appendChild(b);
    });
    fT.appendChild(tChips);
    function markTimeChips() {
      var v = planTimeKey(inTime.value);
      tChipBtns.forEach(function (b) {
        var on = v && b.getAttribute('data-time') === v;
        b.classList.toggle('on', !!on);
        b.setAttribute('aria-pressed', on ? 'true' : 'false');
      });
      tClear.classList.toggle('on', !v);
      tClear.setAttribute('aria-pressed', v ? 'false' : 'true');
    }
    tClear.addEventListener('click', function () { inTime.value = ''; markTimeChips(); });
    inTime.addEventListener('change', markTimeChips);
    inTime.addEventListener('input', markTimeChips);
    markTimeChips();
    wrap.appendChild(fT);

    var f2 = el('div', 'f');
    f2.appendChild(el('label', null, '무슨 약속?'));
    var inTitle = document.createElement('input');
    inTitle.type = 'text';
    inTitle.placeholder = '예: 경주 나들이, 은지 생일 저녁';
    inTitle.maxLength = 60;
    inTitle.value = (p && p.title) || opts.title || '';
    f2.appendChild(inTitle);
    wrap.appendChild(f2);

    /* 🎨 색상 태그 — 달력 점·카드 색에 그대로 반영된다 */
    var fC = el('div', 'f');
    fC.appendChild(el('label', null, '🎨 색상 태그'));
    var picked = planColorKey(p || {});
    var palette = el('div', 'pc-palette');
    PLAN_COLOR_KEYS.forEach(function (k) {
      var col = PLAN_COLORS[k];
      var sw = el('button', 'pc-sw' + (k === picked ? ' on' : ''));
      sw.type = 'button';
      sw.setAttribute('data-color', k);
      sw.setAttribute('aria-label', col.name);
      sw.setAttribute('aria-pressed', k === picked ? 'true' : 'false');
      sw.style.setProperty('--sw', col.hex);
      sw.title = col.name;
      sw.addEventListener('click', function () {
        picked = k;
        Array.prototype.forEach.call(palette.querySelectorAll('.pc-sw'), function (x) {
          var on = x.getAttribute('data-color') === k;
          x.classList.toggle('on', on);
          x.setAttribute('aria-pressed', on ? 'true' : 'false');
        });
      });
      palette.appendChild(sw);
    });
    fC.appendChild(palette);
    wrap.appendChild(fC);

    var f3 = el('div', 'f');
    f3.appendChild(el('label', null, '장소 (안 써도 돼요)'));
    var inPlace = document.createElement('input');
    inPlace.type = 'text';
    inPlace.placeholder = '예: 황리단길, 집 앞';
    inPlace.maxLength = 60;
    inPlace.value = (p && p.place) || opts.place || '';
    f3.appendChild(inPlace);
    wrap.appendChild(f3);

    var f4 = el('div', 'f');
    f4.appendChild(el('label', null, '메모 (안 써도 돼요)'));
    var inMemo = document.createElement('textarea');
    inMemo.placeholder = '몇 시에 만날지, 준비할 것 같은 것';
    inMemo.style.minHeight = '76px';
    inMemo.value = (p && p.memo) || '';
    f4.appendChild(inMemo);
    wrap.appendChild(f4);

    var acts = el('div', 'acts');
    var cancel = el('button', 'no', '취소');
    cancel.type = 'button';
    cancel.addEventListener('click', closeSheet);
    var save = el('button', 'ok', p ? '고치기' : '추가');
    save.type = 'button';
    save.addEventListener('click', async function () {
      var title = (inTitle.value || '').trim();
      var rng = readPlanRange();
      if (!rng.start) { toast('시작일을 골라 주세요'); return; }
      if (rng.bad) { toast('종료일은 시작일보다 뒤여야 해요'); inEnd.focus(); return; }
      if (rng.days > PLAN_RANGE_MAX) { toast('기간은 최대 1년까지 고를 수 있어요'); inEnd.focus(); return; }
      if (!title) { toast('무슨 약속인지 적어 주세요'); inTitle.focus(); return; }
      save.disabled = true;
      var row = {
        plan_date: rng.start,
        end_date: rng.ranged ? rng.end : '',      /* '' = 하루만 (단일 날짜) */
        plan_time: planTimeKey(inTime.value),   /* '' = 종일·미정 (v51) */
        title: title,
        place: (inPlace.value || '').trim(),
        memo: (inMemo.value || '').trim(),
        color: picked,
        sender: sender,
        updated_at: new Date().toISOString()
      };
      var r;
      if (p) r = await sb.from('couple_plans').update(row).eq('id', p.id);
      else {
        row.room_code = S.code;
        row.sender = sender;      /* 시트에서 고른 작성자 그대로 저장 */
        r = await sb.from('couple_plans').insert(row);
      }
      if (r.error && /color/i.test(r.error.message || '')) {
        /* color 컬럼이 아직 없는 DB 에서도 약속 자체는 저장되게 */
        delete row.color;
        if (p) r = await sb.from('couple_plans').update(row).eq('id', p.id);
        else r = await sb.from('couple_plans').insert(row);
      }
      if (r.error && /plan_time/i.test(r.error.message || '')) {
        /* plan_time 컬럼이 아직 없는 DB(v51 이전) 에서도 약속은 저장되게 */
        delete row.plan_time;
        if (p) r = await sb.from('couple_plans').update(row).eq('id', p.id);
        else r = await sb.from('couple_plans').insert(row);
      }
      if (r.error && /end_date/i.test(r.error.message || '')) {
        /* end_date 컬럼이 아직 없는 옛 DB 에서도 약속은 저장되게 (v70 일기 end_date 와 같은 방식) */
        delete row.end_date;
        if (p) r = await sb.from('couple_plans').update(row).eq('id', p.id);
        else r = await sb.from('couple_plans').insert(row);
      }
      save.disabled = false;
      if (r.error) { toast('저장 실패: ' + r.error.message); return; }
      closeSheet();
      toast(p ? '✏️ 약속을 고쳤어요' : (rng.ranged ? '🗓️ ' + rng.days + '일간의 약속을 잡았어요' : '🗓️ 약속을 잡았어요'));
      var pEnd = row.end_date || row.plan_date;
      if (!(S.dyDate && S.dyDate >= row.plan_date && S.dyDate <= pEnd)) S.dyDate = row.plan_date;
      renderPlanCalendar();
      renderPlanList();
      renderDiary();          /* v70 — 날짜 선택에 따라 교환일기도 같은 날짜로 걸러 보여 준다 */
      await reloadPlans();
      if (opts.afterSave) { try { opts.afterSave(); } catch (e) {} }
    });
    acts.appendChild(cancel); acts.appendChild(save);
    wrap.appendChild(acts);
    wrap.appendChild(el('p', 'dg-note', '종료일을 고르면 시작일부터 그날까지 달력에 같은 색 띠로 이어 보여요. 비워 두면 하루만 잡혀요. 시간을 비워 두면 종일·미정으로 잡히고, 같은 날 약속은 시간순으로 정리돼요. 잡아 둔 약속은 둘 다 보고 고칠 수 있어요.'));

    body.appendChild(wrap);
    openSheet();
    if (opts.focusTitle && !p) {
      setTimeout(function () {
        try { inTitle.focus(); sheetScrollToFieldSoon(); } catch (e) {}
      }, 260);
    }
  }
  async function deletePlan(p) {
    var ok = window.confirm('이 약속을 지울까요?');
    if (!ok) return;
    var r = await sb.from('couple_plans').delete().eq('id', p.id);
    if (r.error) { toast('삭제 실패: ' + r.error.message); return; }
    toast('🗑 약속을 지웠어요');
    await reloadPlans();
  }

  /* 일기 쓰기/고치기 시트 */
  function openDiarySheet(d, presetDate) {
    var bodyNode = $('#sheetBody');
    bodyNode.textContent = '';
    var wrap = el('div', 'diary-sheet');
    wrap.appendChild(el('h3', null, d ? '✏️ 교환일기 고치기' : '✍️ 오늘의 교환일기'));

    /* 🐻/🐰 누가 쓴 일기인지 — 기본은 나, 상대 이름으로도 남길 수 있다 (v48) */
    var fWho = el('div', 'f');
    fWho.appendChild(el('label', null, '누가 쓴 일기인가요?'));
    var sender = (d && d.sender) || S.me;
    fWho.appendChild(whoChips(sender, function (s) { sender = s; }));
    wrap.appendChild(fWho);

    /* 🗓️ 날짜 (v70) — 시작일 ~ 종료일. 종료일을 비우거나 시작일과 같게 두면
       예전처럼 하루 일기(entry_date 하나)로 저장된다. */
    var f1 = el('div', 'f');
    f1.appendChild(el('label', null, '날짜 — 기간으로도 고를 수 있어요'));
    var dInit = diaryRange(d || {});
    var fDateRow = el('div', 'f-date-row');
    var cS = el('div', 'fd-cell');
    cS.appendChild(el('span', 'fd-lb', '시작일'));
    var inDate = document.createElement('input');
    inDate.type = 'date';
    inDate.setAttribute('aria-label', '시작일');
    inDate.value = (d && d.entry_date) || presetDate || todayStr();
    cS.appendChild(inDate);
    fDateRow.appendChild(cS);
    fDateRow.appendChild(el('span', 'fd-tilde', '~'));
    var cE = el('div', 'fd-cell');
    cE.appendChild(el('span', 'fd-lb', '종료일 (선택)'));
    var inEnd = document.createElement('input');
    inEnd.type = 'date';
    inEnd.setAttribute('aria-label', '종료일 (선택)');
    inEnd.value = dInit.ranged ? dInit.end : '';
    cE.appendChild(inEnd);
    fDateRow.appendChild(cE);
    f1.appendChild(fDateRow);
    /* 고른 기간을 한 줄로 미리 보여 준다 — 「12월 10일(목) ~ 15일(화) · 6일간」 */
    var fSum = el('div', 'f-date-sum');
    var fSumTxt = el('span', 'fds-txt');
    var fSumClr = el('button', 'fds-clear', '하루로');
    fSumClr.type = 'button';
    fSumClr.setAttribute('aria-label', '종료일 비우기 (하루만)');
    fSum.appendChild(fSumTxt);
    fSum.appendChild(fSumClr);
    f1.appendChild(fSum);
    function readDiaryRange() {
      var s = inDate.value || '';
      var e = inEnd.value || '';
      if (s && e && e < s) return { start: s, end: e, bad: true, days: 0, ranged: true };
      var useE = (s && e && e > s) ? e : '';
      var days = useE ? (dayDiff(s, useE) + 1) : 1;
      return { start: s, end: useE, bad: false, days: days, ranged: !!useE };
    }
    function paintDiaryRange() {
      var r = readDiaryRange();
      fSum.classList.toggle('bad', !!r.bad);
      if (r.bad) {
        fSumTxt.textContent = '⚠️ 종료일이 시작일보다 빨라요';
        fSumClr.hidden = true;
        return;
      }
      if (!r.start) { fSumTxt.textContent = '📅 시작일을 골라 주세요'; fSumClr.hidden = true; return; }
      if (r.ranged) {
        fSumTxt.textContent = '🗓️ ' + diaryRangeShort(r.start, r.end) + ' · ' + r.days + '일간';
        fSumClr.hidden = false;
      } else {
        fSumTxt.textContent = '📅 ' + diaryDateLabel(r.start) + ' · 하루';
        fSumClr.hidden = true;
      }
    }
    inDate.addEventListener('input', paintDiaryRange);
    inDate.addEventListener('change', paintDiaryRange);
    inEnd.addEventListener('input', paintDiaryRange);
    inEnd.addEventListener('change', paintDiaryRange);
    fSumClr.addEventListener('click', function () { inEnd.value = ''; paintDiaryRange(); });
    paintDiaryRange();
    wrap.appendChild(f1);

    var f2 = el('div', 'f');
    f2.appendChild(el('label', null, '오늘의 기분'));
    var moodRow = el('div', 'mood-row');
    var mood = (d && d.mood) || MOODS[0].k;
    var moodBtns = [];
    MOODS.forEach(function (m) {
      var b = el('button', 'mood-chip' + (m.k === mood ? ' on' : ''));
      b.type = 'button';
      b.appendChild(el('span', 'em', m.k));
      b.appendChild(document.createTextNode(m.lb));
      b.addEventListener('click', function () {
        mood = m.k;
        moodBtns.forEach(function (x) { x.classList.remove('on'); });
        b.classList.add('on');
      });
      moodBtns.push(b);
      moodRow.appendChild(b);
    });
    f2.appendChild(moodRow);
    wrap.appendChild(f2);

    var f3 = el('div', 'f');
    f3.appendChild(el('label', null, '날씨'));
    var wRow = el('div', 'mood-row');
    var weather = (d && d.weather) || '';
    var wBtns = [];
    WEATHERS.forEach(function (w) {
      var b = el('button', 'wchip' + (w === weather ? ' on' : ''), w);
      b.type = 'button';
      b.setAttribute('aria-label', '날씨 ' + w);
      b.addEventListener('click', function () {
        weather = (weather === w) ? '' : w;
        wBtns.forEach(function (x) { x.classList.remove('on'); });
        if (weather === w) b.classList.add('on');
      });
      wBtns.push(b);
      wRow.appendChild(b);
    });
    f3.appendChild(wRow);
    wrap.appendChild(f3);

    var f4 = el('div', 'f');
    f4.appendChild(el('label', null, '제목'));
    var inTitle = document.createElement('input');
    inTitle.placeholder = '오늘을 한 줄로 (예: 같이 라면 끓인 날)';
    inTitle.maxLength = 60;
    inTitle.value = (d && d.title) || '';
    f4.appendChild(inTitle);
    wrap.appendChild(f4);

    var f5 = el('div', 'f');
    f5.appendChild(el('label', null, '오늘의 이야기'));
    var inBody = document.createElement('textarea');
    inBody.placeholder = '오늘 있었던 일, 고마웠던 순간, 서운했던 마음까지 편하게 적어 봐요';
    inBody.style.minHeight = '120px';
    inBody.value = (d && d.body) || '';
    f5.appendChild(inBody);
    wrap.appendChild(f5);

    /* 📍 v76 — 이 일기를 지도 어느 지역에 연결할지 (빈 값이면 글에서 지명을 찾아 자동으로) */
    var f6 = el('div', 'f');
    f6.appendChild(el('label', null, '📍 여행 지역 (선택)'));
    var citySel = citySelectNode('dyCity', (d && d.city_id) || '');
    f6.appendChild(citySel);
    wrap.appendChild(f6);

    var acts = el('div', 'acts');
    var cancel = el('button', 'no', '취소');
    cancel.type = 'button';
    cancel.addEventListener('click', closeSheet);
    var save = el('button', 'ok', d ? '고치기' : '남기기');
    save.type = 'button';
    save.addEventListener('click', async function () {
      var rng = readDiaryRange();
      if (!rng.start) { toast('시작일을 골라 주세요'); inDate.focus(); return; }
      if (rng.bad) { toast('종료일은 시작일보다 뒤여야 해요'); inEnd.focus(); return; }
      if (rng.days > DIARY_RANGE_MAX) { toast('기간은 최대 1년까지 고를 수 있어요'); inEnd.focus(); return; }
      var row = {
        entry_date: rng.start,
        end_date: rng.ranged ? rng.end : '',      /* '' = 하루만 (단일 날짜) */
        mood: mood,
        weather: weather,
        title: (inTitle.value || '').trim(),
        body: (inBody.value || '').trim(),
        sender: sender,
        city_id: citySel.value || '',      /* v76 — 연결한 지역(시·군 id) */
        updated_at: new Date().toISOString()
      };
      if (!row.title && !row.body) { toast('제목이나 이야기를 적어 주세요'); return; }
      save.disabled = true;
      var r;
      if (d) r = await sb.from('couple_diaries').update(row).eq('id', d.id);
      else {
        row.room_code = S.code;
        row.sender = sender;      /* 시트에서 고른 작성자 그대로 저장 */
        r = await sb.from('couple_diaries').insert(row);
      }
      if (r.error && /end_date/i.test(r.error.message || '')) {
        /* end_date 컬럼이 아직 없는 옛 DB 에서도 일기는 저장되게 (v42 color · v51 plan_time 과 같은 방식) */
        delete row.end_date;
        if (d) r = await sb.from('couple_diaries').update(row).eq('id', d.id);
        else r = await sb.from('couple_diaries').insert(row);
      }
      if (r.error && /city_id/i.test(r.error.message || '')) {
        /* city_id 컬럼이 아직 없는 옛 DB 에서도 일기는 저장되게 (v76) */
        delete row.city_id;
        if (d) r = await sb.from('couple_diaries').update(row).eq('id', d.id);
        else r = await sb.from('couple_diaries').insert(row);
      }
      save.disabled = false;
      if (r.error) { toast('저장 실패: ' + r.error.message); return; }
      closeSheet();
      toast(d ? '✏️ 일기를 고쳤어요' : (rng.ranged ? '📖 ' + rng.days + '일간의 일기를 남겼어요' : '📖 오늘의 일기를 남겼어요'));
      if (S.tab === 'feed' && S.feedMode !== 'diary') setFeedMode('diary');
      if (S.tab === 'diary') {
        var rEnd = row.end_date || row.entry_date;
        if (!(S.dyDate && S.dyDate >= row.entry_date && S.dyDate <= rEnd)) S.dyDate = row.entry_date;
        renderPlanCalendar(); renderPlanList();
      }
      reloadDiaries();
    });
    acts.appendChild(cancel); acts.appendChild(save);
    wrap.appendChild(acts);
    wrap.appendChild(el('p', 'dg-note', '종료일을 고르면 시작일부터 그날까지 달력에 같은 색으로 이어서 칠해져요. 비워 두면 하루만 기록돼요. 쓴 일기는 둘 다 보고, 서로 하트와 한 줄 답장을 남길 수 있어요.'));

    bodyNode.appendChild(wrap);
    openSheet();
  }

  /* ══════════════ ⚖️ AI 톡 분석 리포트 (클라이언트에서 즉시 계산) ══════════════ */
  var AFF_WORDS = [
    { k: '사랑', re: /사랑/g },
    { k: '보고싶', re: /보고\s?싶/g },
    { k: '좋아', re: /좋아/g },
    { k: '고마워', re: /고마(워|웠|움|와)|고맙/g },
    { k: '히히', re: /히히|히힣|호호/g },
    { k: 'ㅋㅋ', re: /ㅋ{2,}/g },
    { k: '하트', re: /[❤♥💕💗💖💘💓💞]/g }
  ];
  var SORE_RE = /서운|삐[짐지첬]|섭섭|미안|화나|짜증|싫어|토라|속상/g;
  function avgOf(arr) {
    if (!arr || !arr.length) return null;
    var s = 0;
    for (var i = 0; i < arr.length; i++) s += arr[i];
    return s / arr.length;
  }
  function fmtReply(m) {
    if (m == null) return '모름';
    if (m < 1) return '1분 안';
    if (m < 60) return Math.round(m) + '분';
    return (m / 60).toFixed(1) + '시간';
  }
  function tempMood(t) {
    if (t >= 95) return { em: '🍯', txt: '꿀 떨어지는 중' };
    if (t >= 88) return { em: '💞', txt: '심장이 방울방울' };
    if (t >= 78) return { em: '🫶', txt: '포근한 온기' };
    if (t >= 68) return { em: '🌊', txt: '잔잔한 호수' };
    if (t >= 56) return { em: '⛅', txt: '살짝 흐림' };
    return { em: '🌈', txt: '비 갠 뒤 무지개' };
  }
  function analyzeTalk() {
    var all = (S.msgs || []).filter(function (m) { return m.kind === 'text' || m.kind === 'photo'; });
    var list = all.slice(-200);
    var R = {
      n: list.length, cnt: { a: 0, b: 0 }, photo: { a: 0, b: 0 },
      emoji: { a: 0, b: 0 }, kw: {}, sore: { a: 0, b: 0 }, reply: { a: [], b: [] }
    };
    AFF_WORDS.forEach(function (k) { R.kw[k.k] = { a: 0, b: 0 }; });
    var prev = null;
    list.forEach(function (m) {
      var side = m.sender === 'b' ? 'b' : 'a';
      R.cnt[side]++;
      if (m.kind === 'photo') R.photo[side]++;
      var text = String(m.text || '');
      var em = text.match(/[\u{1F000}-\u{1FAFF}\u2600-\u27BF\u2B00-\u2BFF]/gu);
      if (em) R.emoji[side] += em.length;
      AFF_WORDS.forEach(function (k) {
        var mm = text.match(k.re);
        if (mm) R.kw[k.k][side] += mm.length;
      });
      var sm = text.match(SORE_RE);
      if (sm) R.sore[side] += sm.length;
      if (prev && prev.sender !== m.sender) {
        var gap = (timeMs(m.created_at) - timeMs(prev.created_at)) / 60000;
        if (gap >= 0 && gap <= 180) R.reply[side].push(gap);
      }
      prev = m;
    });
    R.avg = { a: avgOf(R.reply.a), b: avgOf(R.reply.b) };
    var wt = function (side) {
      return R.kw['사랑'][side] * 2 + R.kw['보고싶'][side] * 2 + R.kw['좋아'][side] +
        R.kw['고마워'][side] * 1.5 + R.kw['히히'][side] + R.kw['ㅋㅋ'][side] * 0.4 + R.kw['하트'][side];
    };
    R.affW = { a: wt('a'), b: wt('b') };
    R.sweet = R.affW.a === R.affW.b ? null : (R.affW.a > R.affW.b ? 'a' : 'b');

    var total = Math.max(1, R.n);
    var bal = 1 - Math.abs(R.cnt.a - R.cnt.b) / total;
    var affDensity = Math.min(1, (R.affW.a + R.affW.b) / Math.max(8, total * 0.5));
    var sp = [];
    if (R.avg.a != null) sp.push(R.avg.a);
    if (R.avg.b != null) sp.push(R.avg.b);
    var avgAll = sp.length ? sp.reduce(function (x, y) { return x + y; }, 0) / sp.length : null;
    var speedScore = avgAll == null ? 0.5 : Math.max(0, Math.min(1, 1 - (avgAll / 120)));
    var sorePen = Math.min(1, (R.sore.a + R.sore.b) / Math.max(6, total * 0.2));
    var t = 58 + bal * 14 + affDensity * 18 + speedScore * 9 - sorePen * 9;
    R.temp = Math.round(Math.max(41, Math.min(99.9, t)) * 10) / 10;
    R.mood = tempMood(R.temp);

    /* 과실(?) — 서운하다고 말한 쪽이 아니라 '그 말을 듣게 한 쪽'의 몫으로 센다 */
    var slow = function (m) { return m != null && m > 60 ? 1 : 0; };
    var fa = 1 + R.sore.b * 2 + slow(R.avg.a) + (R.cnt.a < R.cnt.b * 0.5 ? 1 : 0);
    var fb = 1 + R.sore.a * 2 + slow(R.avg.b) + (R.cnt.b < R.cnt.a * 0.5 ? 1 : 0);
    R.fault = { a: Math.round(fa / (fa + fb) * 100), b: 0 };
    R.fault.b = 100 - R.fault.a;
    R.topKw = Object.keys(R.kw).map(function (k) {
      return { k: k, a: R.kw[k].a, b: R.kw[k].b, n: R.kw[k].a + R.kw[k].b };
    }).filter(function (x) { return x.n > 0; }).sort(function (x, y) { return y.n - x.n; });
    return R;
  }
  function talkVerdictSweet(R) {
    var nm = function (s) { return emojiOf(s) + ' ' + nameOf(s); };
    if (!R.n) return '아직 분석할 톡이 없어요. 한 마디라도 먼저 보내 볼까요? 💌';
    if (R.affW.a === 0 && R.affW.b === 0) {
      return '두 사람 다 애정 표현은 아끼는 타입! 대신 ' + fmtNum(R.n) + '개의 톡으로 계속 이어가고 있어요. 오늘은 “고마워” 한 마디 어때요?';
    }
    if (!R.sweet) return '둘 다 다정왕 🏆 공동 수상! 표현하는 방식만 다를 뿐 온도는 똑같아요.';
    var other = R.sweet === 'a' ? 'b' : 'a';
    return nm(R.sweet) + '님이 오늘의 다정왕 🏆 — 애정 표현 ' + Math.round(R.affW[R.sweet]) +
      '점 vs ' + Math.round(R.affW[other]) + '점. ' + nm(other) + '님은 내일 역전 노려볼까요? 😆';
  }
  function talkVerdictFault(R) {
    var hi = R.fault.a >= R.fault.b ? 'a' : 'b';
    var lo = hi === 'a' ? 'b' : 'a';
    if (R.sore.a + R.sore.b === 0) {
      return '오늘은 서운함이 한 번도 안 나왔어요. 과실 0% · 평화로운 하루 ☮️ 이대로만 가요!';
    }
    var line = nameOf(hi) + ' ' + R.fault[hi] + '% : ' + nameOf(lo) + ' ' + R.fault[lo] +
      '% — ‘서운·미안’ 신호 ' + (R.sore.a + R.sore.b) + '번과 답장 텀을 참고한 재미 계산이에요. 진짜 재판이 아니니 안심! 😉';
    return line;
  }
  function talkPrescription(R) {
    var a = nameOf('a'), b = nameOf('b');
    if (R.sore.a + R.sore.b >= 3 || R.temp < 65) {
      return '오늘은 결론을 내기보다 “내가 그때 이래서 서운했어”까지만 말해 보세요. 잘잘못 대신 마음을 먼저 꺼내면 10분이면 풀려요.';
    }
    if (Math.abs(R.cnt.a - R.cnt.b) > Math.max(6, R.n * 0.35)) {
      var quiet = R.cnt.a < R.cnt.b ? a : b;
      return quiet + '님 톡이 오늘 유독 짧아요. “오늘 어땠어?” 한 줄만 보내면 대화 지분이 금방 반반이 돼요.';
    }
    if (R.avg.a != null && R.avg.b != null && Math.abs(R.avg.a - R.avg.b) > 30) {
      return '답장 속도 차이가 조금 있어요. 서두르라는 게 아니라, 바쁠 땐 “이따 답할게 💌” 한 마디만 남겨 두면 오해가 사라져요.';
    }
    return '지금 리듬이 좋아요. 오늘은 고맙다고 느낀 순간 하나를 골라 그대로 말해 주세요 — 그 한 마디가 내일 온도를 또 올려요.';
  }
  /* ⚖️ 판결을 톡방에 한 통의 톡으로 — 유진님 요청 (#14070):
     "사랑의 판결하고 톡방에 정리해서 공유가 가능하게 해줘"
     리포트 카드의 판결(온도·다정왕·과실·지분·처방)을 여섯 줄로 줄여
     지금 우리 톡방에 새 톡으로 올린다. 계산은 폰 안에서 끝나고,
     [공유]를 눌렀을 때만 이 글 한 통이 둘의 톡방으로 간다. */
  function talkShareText(R) {
    var nm = function (s) { return emojiOf(s) + ' ' + nameOf(s); };
    var L = [];
    L.push('⚖️ 사랑의 판결 · 최근 톡 ' + fmtNum(R.n) + '개');
    L.push('🌡️ 사랑 온도 ' + R.temp.toFixed(1) + '℃ ' + R.mood.em + ' ' + R.mood.txt);
    if (R.sweet) {
      var other = R.sweet === 'a' ? 'b' : 'a';
      L.push('🏆 다정왕: ' + nm(R.sweet) + ' — 애정 ' + Math.round(R.affW[R.sweet]) + '점 vs ' +
        Math.round(R.affW[other]) + '점');
    } else if (R.affW.a > 0) {
      L.push('🏆 다정왕: 공동 수상! 애정 ' + Math.round(R.affW.a) + '점 vs ' + Math.round(R.affW.b) + '점');
    } else {
      L.push('🏆 다정왕: 아직 0점 vs 0점 — 오늘은 표현이 없었어요 😅');
    }
    if (R.sore.a + R.sore.b > 0) {
      L.push('⚖️ 과실(?): ' + nameOf('a') + ' ' + R.fault.a + '% : ' + nameOf('b') + ' ' + R.fault.b +
        '% (재미로 보는 계산이에요 😉)');
    } else {
      L.push('⚖️ 과실(?): 0% : 0% — 오늘은 평화 ☮️');
    }
    var total = Math.max(1, R.cnt.a + R.cnt.b);
    var pa = Math.round(R.cnt.a / total * 100);
    L.push('📊 대화 지분: ' + nameOf('a') + ' ' + pa + '% : ' + nameOf('b') + ' ' + (100 - pa) + '%');
    L.push('💊 처방전: ' + talkPrescription(R));
    return L.join('\n');
  }

  function openTalkReport() {
    if (!S.msgs || S.msgs.length < 3) { toast('톡이 3개는 쌓여야 분석할 수 있어요'); return; }
    var R = analyzeTalk();
    var bodyNode = $('#sheetBody');
    bodyNode.textContent = '';
    bodyNode.className = 'talk-rep';

    var hero = el('div', 'tr-hero');
    hero.appendChild(el('div', 'tr-lb', '⚖️ 오늘의 사랑 온도 · 최근 톡 ' + fmtNum(R.n) + '개'));
    var tp = el('div', 'tr-temp');
    tp.appendChild(el('b', null, R.temp.toFixed(1)));
    tp.appendChild(el('span', null, '℃'));
    hero.appendChild(tp);
    hero.appendChild(el('div', 'tr-mood', R.mood.em + ' ' + R.mood.txt));
    var bar = el('div', 'tr-bar');
    var fill = el('i');
    fill.style.width = Math.max(6, Math.min(100, R.temp)) + '%';
    bar.appendChild(fill);
    hero.appendChild(bar);
    bodyNode.appendChild(hero);

    /* 대화 지분율 */
    var total = Math.max(1, R.cnt.a + R.cnt.b);
    var pa = Math.round(R.cnt.a / total * 100), pb = 100 - pa;
    bodyNode.appendChild(el('h4', null, '💬 대화 지분율'));
    var shareBox = el('div', 'tr-box');
    var sh = el('div', 'tr-share');
    var ia = el('i', 'a'), ib = el('i', 'b');
    ia.style.width = pa + '%'; ib.style.width = pb + '%';
    sh.appendChild(ia); sh.appendChild(ib);
    shareBox.appendChild(sh);
    var lg = el('div', 'tr-legend');
    var la = el('div');
    la.appendChild(el('b', null, pa + '% · ' + emojiOf('a') + ' ' + nameOf('a')));
    la.appendChild(document.createTextNode('톡 ' + fmtNum(R.cnt.a) + '개'));
    var lb = el('div');
    lb.style.textAlign = 'right';
    lb.appendChild(el('b', null, pb + '% · ' + emojiOf('b') + ' ' + nameOf('b')));
    lb.appendChild(document.createTextNode('톡 ' + fmtNum(R.cnt.b) + '개'));
    lg.appendChild(la); lg.appendChild(lb);
    shareBox.appendChild(lg);
    shareBox.appendChild(el('div', 'tr-row', ''));
    var rows = [
      ['📷 사진', fmtNum(R.photo.a) + '장', fmtNum(R.photo.b) + '장'],
      ['😀 이모지', fmtNum(R.emoji.a) + '개', fmtNum(R.emoji.b) + '개'],
      ['⏱ 평균 답장', fmtReply(R.avg.a), fmtReply(R.avg.b)]
    ];
    rows.forEach(function (r) {
      var line = el('div', 'tr-row');
      line.appendChild(el('span', null, r[0]));
      line.appendChild(el('span', null, r[1] + '  :  ' + r[2]));
      shareBox.appendChild(line);
    });
    bodyNode.appendChild(shareBox);

    /* 애정 표현 Top */
    bodyNode.appendChild(el('h4', null, '💗 애정 표현 Top'));
    if (!R.topKw.length) {
      bodyNode.appendChild(el('p', 'tr-note', '아직 애정 단어가 안 보여요. 하트 하나만 보내도 바로 잡혀요!'));
    } else {
      var chips = el('div', 'tr-chips');
      R.topKw.slice(0, 7).forEach(function (x) {
        var c = el('span', 'tr-chip');
        c.appendChild(document.createTextNode(x.k + ' '));
        c.appendChild(el('b', null, '×' + x.n));
        chips.appendChild(c);
      });
      bodyNode.appendChild(chips);
    }

    /* 판결 */
    bodyNode.appendChild(el('h4', null, '🏆 오늘의 다정왕'));
    var v1 = el('div', 'tr-verdict');
    v1.appendChild(el('b', null, '다정왕 판정'));
    v1.appendChild(document.createTextNode(talkVerdictSweet(R)));
    bodyNode.appendChild(v1);

    var v2 = el('div', 'tr-verdict warn');
    v2.appendChild(el('b', null, '⚖️ 과실(?) 비율'));
    v2.appendChild(document.createTextNode(talkVerdictFault(R)));
    bodyNode.appendChild(v2);

    var v3 = el('div', 'tr-verdict cure');
    v3.appendChild(el('b', null, '💊 화해 처방전'));
    v3.appendChild(document.createTextNode(talkPrescription(R)));
    bodyNode.appendChild(v3);

    /* 💬 판결을 톡방에 올리기 (v57) — 누르면 여섯 줄 요약이 새 톡으로 올라가고 리포트가 닫힌다 */
    var shareBtn = el('button', 'tr-share-btn', '💬 톡방에 판결 결과 공유하기');
    shareBtn.type = 'button';
    shareBtn.addEventListener('click', async function () {
      if (shareBtn.disabled) return;
      if (!S.code || !sb) { toast('톡방에 연결하고 나서 공유할 수 있어요'); return; }
      shareBtn.disabled = true;
      shareBtn.textContent = '톡방에 올리는 중…';
      var keepReply = S.replyTo;
      S.replyTo = null;                       /* 판결문은 어떤 톡도 인용하지 않고 보낸다 */
      var before = (S.msgs || []).length;
      try { await sendMessage('text', talkShareText(R), null); } catch (e) { /* 실패는 아래에서 갈린다 */ }
      S.replyTo = keepReply;
      if ((S.msgs || []).length <= before) {  /* 전송 실패 — 버튼을 되돌려 다시 시도할 수 있게 */
        shareBtn.disabled = false;
        shareBtn.textContent = '💬 톡방에 판결 결과 공유하기';
        return;
      }
      closeSheet();
      setTab('chat');
      scrollChatBottom();
      toast('⚖️ 판결을 톡방에 올렸어요 — 같이 보세요');
    });
    bodyNode.appendChild(shareBtn);

    var again = el('button', 'tr-again', '🔄 다시 분석하기');
    again.type = 'button';
    again.addEventListener('click', async function () { await refetchMsgs('poll'); openTalkReport(); });
    bodyNode.appendChild(again);
    bodyNode.appendChild(el('p', 'tr-note', '이 리포트는 둘만의 톡을 이 폰 안에서만 계산해요. 공유 버튼을 눌렀을 때만 이 요약 한 통이 우리 톡방에 올라가요 🔒'));

    openSheet();
  }

  /* ══════════════ 🎂 생년월일 · 띠 · 별자리 (v40) ══════════════ */
  /* 설정에서 넣은 두 사람의 생년월일(couple_rooms.birth_a / birth_b)로
     띠(12간지)·양력 별자리를 찾아 궁합 점수와 생일 D-day 를 계산한다.
     계산은 전부 폰 안에서만 하고, 날짜가 바뀌면 자연히 새 값이 된다. */
  var ZODIAC_NAMES = ['쥐', '소', '호랑이', '토끼', '용', '뱀', '말', '양', '원숭이', '닭', '개', '돼지'];
  var ZODIAC_EMOJI = ['🐭', '🐮', '🐯', '🐰', '🐲', '🐍', '🐴', '🐑', '🐵', '🐔', '🐶', '🐷'];
  /* 삼합(三合) · 육합(六合) · 충(沖) — 12간지 궁합의 기본 */
  var ZODIAC_TRIAD = [[0, 4, 8], [1, 5, 9], [2, 6, 10], [3, 7, 11]];
  var ZODIAC_YUKHAP = [[0, 1], [2, 11], [3, 10], [4, 9], [5, 8], [6, 7]];
  var ZODIAC_CHUNG = [[0, 6], [1, 7], [2, 8], [3, 9], [4, 10], [5, 11]];
  /* 양력 별자리 시작일 (월·일을 4자리 수로) */
  var SIGN_STARTS = [
    { from: 120, n: '물병자리', el: '공기', em: '♒' },
    { from: 219, n: '물고기자리', el: '물', em: '♓' },
    { from: 321, n: '양자리', el: '불', em: '♈' },
    { from: 420, n: '황소자리', el: '흙', em: '♉' },
    { from: 521, n: '쌍둥이자리', el: '공기', em: '♊' },
    { from: 622, n: '게자리', el: '물', em: '♋' },
    { from: 723, n: '사자자리', el: '불', em: '♌' },
    { from: 823, n: '처녀자리', el: '흙', em: '♍' },
    { from: 923, n: '천칭자리', el: '공기', em: '♎' },
    { from: 1023, n: '전갈자리', el: '물', em: '♏' },
    { from: 1123, n: '사수자리', el: '불', em: '♐' },
    { from: 1222, n: '염소자리', el: '흙', em: '♑' }
  ];
  var EL_ORDER = ['불', '흙', '공기', '물'];
  /* 원소 궁합 — 키는 EL_ORDER(불·흙·공기·물) 순서로 정렬한 'a-b' */
  var EL_BOND = {
    '불-불': { pts: 8, lb: '같은 불 기운 — 뜨겁게 통하지만 가끔 부딪혀요' },
    '흙-흙': { pts: 8, lb: '같은 흙 기운 — 말없이도 편안한 사이' },
    '공기-공기': { pts: 8, lb: '같은 공기 기운 — 대화가 끊이지 않는 사이' },
    '물-물': { pts: 8, lb: '같은 물 기운 — 마음이 깊이 통하는 사이' },
    '불-흙': { pts: 7, lb: '흙이 불을 품어 주는 사이' },
    '불-공기': { pts: 10, lb: '공기가 불을 살리는 사이 — 같이 있으면 더 빛나요' },
    '불-물': { pts: 2, lb: '불과 물 — 부딪히면 크게 타는 날, 말을 고르세요' },
    '흙-공기': { pts: 4, lb: '공기와 흙 — 속도가 달라 서로 기다려 줘야 해요' },
    '흙-물': { pts: 10, lb: '물이 흙을 적시는 사이 — 서로를 키워 주는 인연' },
    '공기-물': { pts: 6, lb: '공기와 물 — 마음은 닿지만 표현이 달라요' }
  };
  function birthOf(side) {
    var v = S.room ? String(S.room[side === 'b' ? 'birth_b' : 'birth_a'] || '') : '';
    return parseYMD(v) ? v : '';
  }
  function zodiacIndexOf(year) { return ((Number(year) - 4) % 12 + 12) % 12; }
  function zodiacOf(birth) {
    var d = parseYMD(birth);
    if (!d) return null;
    var i = zodiacIndexOf(d.getFullYear());
    return { i: i, n: ZODIAC_NAMES[i], em: ZODIAC_EMOJI[i], year: d.getFullYear() };
  }
  function signOfDate(birth) {
    var d = parseYMD(birth);
    if (!d) return null;
    var md = (d.getMonth() + 1) * 100 + d.getDate();
    var out = SIGN_STARTS[SIGN_STARTS.length - 1];        /* 1/1~1/19 는 염소자리 */
    for (var i = 0; i < SIGN_STARTS.length; i++) {
      if (md >= SIGN_STARTS[i].from) out = SIGN_STARTS[i];
    }
    return out;
  }
  function zodiacPairIn(pairs, a, b) {
    for (var i = 0; i < pairs.length; i++) {
      var p = pairs[i];
      if ((p[0] === a && p[1] === b) || (p[0] === b && p[1] === a)) return true;
    }
    return false;
  }
  function sameTriad(a, b) {
    for (var i = 0; i < ZODIAC_TRIAD.length; i++) {
      var g = ZODIAC_TRIAD[i];
      if (g.indexOf(a) >= 0 && g.indexOf(b) >= 0) return true;
    }
    return false;
  }
  function zodiacBond(a, b) {
    if (a === b) return { pts: 8, k: 'same', lb: '같은 띠 — 닮아서 편하고, 가끔 고집이 부딪혀요' };
    if (zodiacPairIn(ZODIAC_YUKHAP, a, b)) return { pts: 12, k: 'yukhap', lb: '육합의 짝 — 서로를 채워 주는 인연이에요' };
    if (sameTriad(a, b)) return { pts: 14, k: 'triad', lb: '삼합의 인연 — 말이 잘 통하고 함께 있으면 편해요' };
    if (zodiacPairIn(ZODIAC_CHUNG, a, b)) return { pts: 0, k: 'chung', lb: '충하는 띠 — 오늘은 말보다 행동으로 다가가요' };
    return { pts: 6, k: 'ok', lb: '무난한 띠 궁합 — 한 발씩 물러서면 더 좋아요' };
  }
  function elementBond(a, b) {
    var ia = EL_ORDER.indexOf(a), ib = EL_ORDER.indexOf(b);
    if (ia > ib) { var t = a; a = b; b = t; }
    return EL_BOND[a + '-' + b] || { pts: 5, lb: '무난한 기운' };
  }
  function coupleBirth() {
    var A = birthOf('a'), B = birthOf('b');
    if (!A || !B) return null;
    var za = zodiacOf(A), zb = zodiacOf(B);
    var sa = signOfDate(A), sb = signOfDate(B);
    if (!za || !zb || !sa || !sb) return null;
    return { A: A, B: B, za: za, zb: zb, sa: sa, sb: sb,
      z: zodiacBond(za.i, zb.i), e: elementBond(sa.el, sb.el) };
  }
  /* 다음 생일까지 남은 날 (오늘이 생일이면 0) */
  function nextBirthday(birth) {
    var b = parseYMD(birth);
    if (!b) return null;
    var t = parseYMD(todayStr());
    var y = t.getFullYear();
    var cand = new Date(y, b.getMonth(), b.getDate());
    if (ymd(cand) < todayStr()) cand = new Date(y + 1, b.getMonth(), b.getDate());
    var days = dayDiff(todayStr(), ymd(cand));
    return { date: ymd(cand), days: days, md: pad2(b.getMonth() + 1) + '.' + pad2(b.getDate()) };
  }
  function bdayShort(birth) {
    var nb = nextBirthday(birth);
    if (!nb) return '';
    if (nb.days === 0) return '생일 오늘!';
    if (nb.days === 1) return '생일 내일!';
    return '생일 D-' + nb.days;
  }
  function birthdayChipEls() {
    var rows = [];
    ['a', 'b'].forEach(function (side) {
      var b = birthOf(side);
      if (!b) return;
      var nb = nextBirthday(b);
      var chip = el('span', 'bday-chip' + (side === S.me ? ' me' : '') + (nb && nb.days === 0 ? ' today' : ''));
      chip.appendChild(el('b', null, '🎂 ' + emojiOf(side) + ' ' + nameOf(side)));
      chip.appendChild(document.createTextNode(' ' + bdayShort(b)));
      chip.title = nameOf(side) + ' 생일 ' + b.slice(5).replace('-', '.') + (nb ? ' · ' + nb.date.replace(/-/g, '.') : '');
      rows.push(chip);
    });
    return rows;
  }
  function birthdayChips() {
    var rows = birthdayChipEls();
    if (!rows.length) return null;
    var wrap = el('div', 'bdays');
    rows.forEach(function (r) { wrap.appendChild(r); });
    return wrap;
  }

  /* ══════════════ 🔮 오늘의 커플 운세 ══════════════ */
  var FORTUNE_COLORS = [
    { n: '코랄 핑크', c: '#ff7a90' }, { n: '라벤더', c: '#b39ddb' }, { n: '민트 그린', c: '#5fd3a8' },
    { n: '버터 옐로', c: '#ffd76e' }, { n: '스카이 블루', c: '#7cc4ff' }, { n: '체리 레드', c: '#f4536d' },
    { n: '피치', c: '#ffab76' }, { n: '샴페인', c: '#e8d6a8' }, { n: '포레스트', c: '#6fae7c' }
  ];
  var FORTUNE_ITEMS = [
    '🧣 목도리', '☕ 따뜻한 라떼', '🧸 곰인형', '🍓 딸기 디저트', '🎧 좋아하는 노래',
    '📷 필름 카메라', '🕯️ 향초', '🧦 보들보들 양말', '🍫 초콜릿 한 조각', '🎀 리본 머리핀',
    '🌷 튤립 한 송이', '🔥 손난로'
  ];
  var FORTUNE_DATES = [
    '포장마차 어묵 먹기', '한강 야경 산책', '집에서 라면 끓여 먹기', '즉석사진 부스에서 네 컷',
    '전시회 한 곳 훑기', '편의점 디저트 투어', '노래방 30분 떼창', '주말 아침 팬케이크 만들기',
    '버스킹 구경하다 커피 한 잔', '동네 빵집 원탑 찾기', '야구장 응원석에서 치킨', '온천 반나절'
  ];
  var FORTUNE_LINES = [
    '먼저 손 내밀면 오늘은 다 내 편이 돼요',
    '사소한 칭찬 한 마디가 하루를 바꿔요',
    '고민은 반으로, 기쁨은 두 배로 늘어나는 날',
    '오늘은 사과보다 애교가 잘 먹혀요',
    '하고 싶었던 말, 오늘은 꼭 해 보세요',
    '돈보다 시간을 같이 쓰는 게 남는 날',
    '한 번 더 안아 주면 서운함이 녹아요',
    '미뤄 둔 약속을 잡기 좋은 날',
    '맛있는 걸 먹으면 운이 따라와요',
    '작은 실수는 웃어넘기면 오히려 복이 돼요',
    '오늘의 선택이 다음 주의 데이트를 바꿔요',
    '기분이 가라앉으면 산책이 약이 돼요',
    '연락 한 통이 관계의 온도를 올려요',
    '같이 웃은 일이 오래 기억에 남아요'
  ];
  var FORTUNE_TIPS = [
    '오늘은 먼저 안아 주는 쪽이 이겨요',
    '사과는 짧게, 애정은 길게 말해 보세요',
    '둘이 같은 걸 먹으면 기분이 맞춰져요',
    '서운한 건 그날 안에 꺼내 두면 내일이 편해요',
    '사진 한 장 남겨 두면 일주일 뒤에 또 웃게 돼요',
    '상대의 말을 한 번 더 듣고 대답하면 오해가 줄어요',
    '작은 선물보다 함께 있는 시간이 오늘의 약이에요'
  ];
  function dailyFortune() {
    var day = todayStr();
    var rnd = seededRandom(hash32(String(S.code || '') + '|' + day + '|v40'));
    var cb = coupleBirth();
    var dayPts = 22 + Math.floor(rnd() * 25);            /* 그날의 기운 22~46 */
    var score = 68 + Math.floor(rnd() * 31);
    /* 생년월일이 있으면 띠(삼합·육합·충) + 별자리 원소 + 그날 기운을 합쳐 58~99점 */
    if (cb) score = Math.max(58, Math.min(99, 34 + cb.z.pts + cb.e.pts + dayPts));
    var color = pickOne(FORTUNE_COLORS, rnd);
    var item = pickOne(FORTUNE_ITEMS, rnd);
    var date = pickOne(FORTUNE_DATES, rnd);
    var lineA = pickOne(FORTUNE_LINES, rnd);
    var lineB = pickOne(FORTUNE_LINES, rnd);
    if (lineB === lineA) lineB = FORTUNE_LINES[(FORTUNE_LINES.indexOf(lineA) + 7) % FORTUNE_LINES.length];
    var advice = '';
    if (cb) advice = cb.z.lb + '. ' + cb.e.lb + '. ' + pickOne(FORTUNE_TIPS, rnd);
    return { day: day, score: score, color: color, item: item, date: date, lineA: lineA, lineB: lineB,
      cb: cb, dayPts: dayPts, advice: advice };
  }
  function fortuneText(F) {
    var out = '🔮 ' + (Number(F.day.slice(5, 7)) + '월 ' + Number(F.day.slice(8, 10)) + '일') + ' 우리 커플 운세\n' +
      '오늘의 궁합 ' + F.score + '점\n';
    if (F.cb) {
      out += emojiOf('a') + ' ' + nameOf('a') + ' ' + F.cb.za.year + '년 ' + F.cb.za.n + '띠 ' + F.cb.za.em +
        ' · ' + F.cb.sa.em + ' ' + F.cb.sa.n + '\n' +
        emojiOf('b') + ' ' + nameOf('b') + ' ' + F.cb.zb.year + '년 ' + F.cb.zb.n + '띠 ' + F.cb.zb.em +
        ' · ' + F.cb.sb.em + ' ' + F.cb.sb.n + '\n' +
        '띠 궁합 · ' + F.cb.z.lb + '\n' +
        '별자리 궁합 · ' + F.cb.e.lb + '\n';
    }
    out += '행운 컬러 ' + F.color.n + ' · 행운 아이템 ' + F.item + '\n' +
      '추천 데이트 ' + F.date + '\n' +
      emojiOf('a') + ' ' + nameOf('a') + ': ' + F.lineA + '\n' +
      emojiOf('b') + ' ' + nameOf('b') + ': ' + F.lineB;
    if (F.advice) out += '\n오늘의 한마디: ' + F.advice;
    return out;
  }
  function renderFortune() {
    var host = $('#fortuneCard');
    if (!host) return;
    host.textContent = '';
    var F = dailyFortune();
    var box = el('section', 'fortune');
    var head = el('div', 'fo-head');
    head.appendChild(el('span', null, '🔮 오늘의 커플 운세'));
    var d = parseYMD(F.day);
    head.appendChild(el('span', 'fo-date', d ? (d.getMonth() + 1) + '월 ' + d.getDate() + '일' : ''));
    box.appendChild(head);

    var sc = el('div', 'fo-score');
    sc.appendChild(el('b', null, String(F.score)));
    sc.appendChild(el('span', null, '점'));
    var cm = F.score >= 92 ? '오늘은 손잡고 다녀요'
      : F.score >= 84 ? '기분 좋은 하루'
      : F.score >= 76 ? '무난하고 포근한 날'
      : F.score >= 66 ? '천천히 가도 좋은 날'
      : '오늘은 서로 배려가 필요해요';
    sc.appendChild(el('em', null, cm));
    box.appendChild(sc);
    var bar = el('div', 'fo-bar');
    var fill = el('i');
    fill.style.width = F.score + '%';
    bar.appendChild(fill);
    box.appendChild(bar);

    /* 🎂 띠 · 별자리 — 두 사람 생년월일을 넣었을 때만 */
    if (F.cb) {
      var zb = el('div', 'fo-birth');
      [['a', F.cb.za, F.cb.sa], ['b', F.cb.zb, F.cb.sb]].forEach(function (row) {
        var side = row[0], z = row[1], s = row[2];
        var line = el('div', 'fb-row');
        line.appendChild(el('span', 'fb-who', emojiOf(side) + ' ' + nameOf(side)));
        line.appendChild(el('span', 'fb-zod', z.year + '년 ' + z.n + '띠 ' + z.em));
        line.appendChild(el('span', 'fb-sign', s.em + ' ' + s.n));
        var nb = nextBirthday(birthOf(side));
        if (nb) line.appendChild(el('span', 'fb-dd' + (nb.days === 0 ? ' today' : ''), nb.days === 0 ? '🎂 오늘!' : '🎂 D-' + nb.days));
        zb.appendChild(line);
      });
      var b1 = el('div', 'fb-bond');
      b1.appendChild(el('span', null, '띠 궁합 · ' + F.cb.z.lb));
      zb.appendChild(b1);
      var b2 = el('div', 'fb-bond el');
      b2.appendChild(el('span', null, '별자리 궁합 · ' + F.cb.e.lb));
      zb.appendChild(b2);
      box.appendChild(zb);
    }

    var rows = el('div', 'fo-rows');
    var r1 = el('div');
    r1.appendChild(el('span', null, '행운 컬러'));
    var dot = el('i');
    dot.style.background = F.color.c;
    r1.appendChild(dot);
    r1.appendChild(el('b', null, F.color.n));
    rows.appendChild(r1);
    var r2 = el('div');
    r2.appendChild(el('span', null, '행운 아이템'));
    r2.appendChild(el('b', null, F.item));
    rows.appendChild(r2);
    var r3 = el('div');
    r3.appendChild(el('span', null, '추천 데이트'));
    r3.appendChild(el('b', null, F.date));
    rows.appendChild(r3);
    box.appendChild(rows);

    var lines = el('div', 'fo-lines');
    var p1 = el('p');
    p1.appendChild(el('b', null, emojiOf('a') + ' ' + nameOf('a')));
    p1.appendChild(document.createTextNode(F.lineA));
    lines.appendChild(p1);
    var p2 = el('p');
    p2.appendChild(el('b', null, emojiOf('b') + ' ' + nameOf('b')));
    p2.appendChild(document.createTextNode(F.lineB));
    lines.appendChild(p2);
    box.appendChild(lines);

    if (F.advice) {
      var adv = el('div', 'fo-advice');
      adv.appendChild(el('strong', null, '💌 오늘의 한마디'));
      adv.appendChild(el('p', null, F.advice));
      box.appendChild(adv);
    } else {
      /* 생년월일이 없으면 넣는 길을 카드 안에서 바로 보여 준다 */
      var hint = el('button', 'fo-hint');
      hint.type = 'button';
      hint.appendChild(el('b', null, '🎂 생년월일을 넣으면 띠·별자리까지 맞춰 봐요'));
      hint.appendChild(el('span', null, '설정에서 두 사람 생일을 넣으면 궁합이 더 정밀해지고, 생일 D-day 도 함께 보여드려요'));
      hint.addEventListener('click', openSettings);
      box.appendChild(hint);
    }

    var cp = el('button', 'fo-share', '📋 오늘의 운세 복사하기');
    cp.type = 'button';
    cp.addEventListener('click', function () {
      var txt = fortuneText(F);
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(txt).then(function () { toast('📋 복사했어요. 자기한테 붙여 보내요'); },
          function () { toast('복사가 막혔어요. 길게 눌러 복사해 주세요'); });
      } else {
        toast('길게 눌러 복사해 주세요');
      }
    });
    box.appendChild(cp);
    host.appendChild(box);
  }

  /* ══════════════ 🎵 「토끼와 흑곰 팡!」 소리 (v42 · Web Audio 100% 자체 합성) ══════════════ */
  /* 외부 MP3 없이 오실레이터로 만든다. iOS 사파리는 사용자 터치 전에는 소리를 막으므로
     게임 화면 첫 터치(pointerdown·touchstart·click)에서 AudioContext 를 resume/unlock 한다. */
  var SND = {
    ctx: null, sfxGain: null, bgmGain: null, master: null,
    bgmOn: true, sfxOn: true,
    playing: false, step: 0, nextAt: 0, timer: null, hatBuf: null,
    bmPlaying: false, bmStep: 0, bmNextAt: 0, bmTimer: null,   /* v67: 부루마불 전용 BGM 루프 */
    kickPending: false   /* v50: 앱을 나갔다 돌아와 첫 제스처를 기다리는 중 */
  };
  (function () {
    try {
      var j = JSON.parse(localStorage.getItem('cd_snd_v42') || 'null');
      if (j) { SND.bgmOn = j.bgm !== false; SND.sfxOn = j.sfx !== false; }
    } catch (e) {}
  })();
  function sndSavePrefs() {
    try { localStorage.setItem('cd_snd_v42', JSON.stringify({ bgm: SND.bgmOn, sfx: SND.sfxOn })); } catch (e) {}
  }
  /* 음이름 → 주파수 (A4=440Hz). 멜로디·베이스를 이름으로 적어 두기 위해 */
  var NOTE_FREQ = {};
  (function () {
    var names = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'];
    for (var oct = 1; oct <= 7; oct++) {
      for (var i = 0; i < 12; i++) {
        var midi = (oct + 1) * 12 + i;
        NOTE_FREQ[names[i] + oct] = 440 * Math.pow(2, (midi - 69) / 12);
      }
    }
  })();
  function sndCtx(force) {
    var AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return null;
    if (!SND.ctx) {
      if (!audioCtx) audioCtx = new AC();
      SND.ctx = audioCtx;
      SND.master = audioCtx.createGain();
      SND.master.gain.value = 1;
      SND.master.connect(audioCtx.destination);
      SND.sfxGain = audioCtx.createGain();
      SND.sfxGain.gain.value = 0.32;
      SND.sfxGain.connect(SND.master);
      SND.bgmGain = audioCtx.createGain();
      SND.bgmGain.gain.value = 0.0001;
      SND.bgmGain.connect(SND.master);
      /* v50 — 잠겼다 풀리는 순간을 놓치지 않게 상태 변화를 듣는다 */
      try { SND.ctx.onstatechange = sndOnState; } catch (e) {}
    }
    if (force || SND.ctx.state !== 'running') sndResume(force);   /* suspended·interrupted 모두 깨운다 */
    return SND.ctx;
  }
  function sndUnlock(force) {
    var c = sndCtx(force);     /* sndCtx 가 잠긴 상태(suspended·interrupted)면 resume 까지 한다 */
    if (!c) return;
    /* iOS: 무음 버퍼를 한 번 재생해야 잠금이 확실히 풀린다 */
    try {
      var b = c.createBuffer(1, 1, 22050);
      var s = c.createBufferSource();
      s.buffer = b;
      s.connect(c.destination);
      s.start(0);
    } catch (e) {}
  }

  /* ── v50: 앱을 나갔다 돌아오면 소리 자동 복구 ────────────────────────────────
     iOS 사파리·홈 화면 앱은 백그라운드로 나가면 AudioContext 를 'suspended' 또는
     'interrupted' 로 잠근다. 복귀 직후의 resume() 은 제스처 없이는 거절되거나 곧바로
     다시 잠기므로, 한 번 풀고 마는 once 잠금을 두지 않고 제스처마다 상태를 보고 다시
     깨운다. 사용자가 🔇 로 직접 끈 설정(bgmOn/sfxOn)은 나갔다 와도 건드리지 않는다. */
  /* resume 은 비동기 — 지금 running 인지만 돌려주고 실패(reject)는 삼킨다.
     force=true 면 상태가 running 이어도 한 번 더 깨운다(복귀 후 첫 제스처용). */
  function sndResume(force) {
    if (!SND.ctx) return false;
    if (!force && SND.ctx.state === 'running') return true;
    try {
      var p = SND.ctx.resume();
      if (p && typeof p.then === 'function') p.then(null, function () {});
    } catch (e) {}
    return false;
  }
  /* 지금 BGM 이 울려야 하는 곳 — 'bm'(부루마불 화면 열림) | 'pang'(흑곰팡 진행 중) | ''(없음)
     v67: 부루마불에도 BGM 을 넣으면서 한 화면에서 한 곡만 깔끔하게 울리도록 한곳에서 고른다.
     · 부루마불 오버레이가 열려 있으면 부루마불 BGM (열 때·닫을 때·복귀할 때·제스처마다 다시 확인)
     · 흑곰팡은 진행 중이고 부루마불에 잠깐 비켜 주지 않았을 때만 (G.paused) */
  function sndBgmMode() {
    if (!SND.bgmOn) return '';
    if (typeof bmOverlayOpen === 'function' && bmOverlayOpen()) return 'bm';
    if (typeof G !== 'undefined' && G && G.on && G.started && !G.paused) return 'pang';
    return '';
  }
  /* 원하는 BGM 한 곡만 울리게 맞춘다 — 곡이 바뀌면 앞 곡은 끄고 새 곡을 처음부터 건다.
     잠긴 동안 쌓여 있던 예약 시각(nextAt)이 과거가 되어 있어 그대로 두면 복귀 순간
     여러 음이 한꺼번에 터지므로 시작할 때 step·nextAt 을 늘 새로 잡는다. */
  function sndEnsureBgm() {
    var want = sndBgmMode();
    if (want === 'bm') {
      if (SND.playing || SND.timer) bgmStop(false);
      if (!SND.bmPlaying || !SND.bmTimer) {
        SND.bmPlaying = false; if (SND.bmTimer) { clearInterval(SND.bmTimer); SND.bmTimer = null; }
        bmBgmStart();
      }
      return;
    }
    if (want === 'pang') {
      if (SND.bmPlaying || SND.bmTimer) bmBgmStop(false);
      if (!SND.playing || !SND.timer) {
        SND.playing = false; if (SND.timer) { clearInterval(SND.timer); SND.timer = null; }
        bgmStart();
      }
      return;
    }
    if (SND.playing || SND.timer) bgmStop(false);
    if (SND.bmPlaying || SND.bmTimer) bmBgmStop(false);
  }
  /* AudioContext 상태 변화 — running 으로 돌아온 순간 지금 울려야 할 BGM 을 다시 건다 */
  function sndOnState() {
    if (!SND.ctx) return;
    if (SND.ctx.state === 'running') {
      sndEnsureBgm();
    } else {
      if (SND.timer) { clearInterval(SND.timer); SND.timer = null; }       /* 잠긴 동안 예약만 멈춘다 */
      if (SND.bmTimer) { clearInterval(SND.bmTimer); SND.bmTimer = null; }
    }
  }
  /* 나갈 때(hidden·pagehide): BGM 소리만 정리하고 켜 둔 설정은 그대로 둔다 */
  function sndPause() {
    if (SND.playing || SND.timer) bgmStop(false);
    if (SND.bmPlaying || SND.bmTimer) bmBgmStop(false);
    SND.kickPending = true;      /* 돌아온 뒤 첫 제스처에서 한 번 더 깨운다 */
  }
  /* 돌아올 때(visible·pageshow·focus): resume 시도 + 지금 울려야 할 BGM 재시작 */
  function sndRevive() {
    var running = sndResume();
    if (running) sndEnsureBgm();
  }
  /* 제스처(pointerdown·pointerup·touchend·touchstart·click·keydown): 상태가 running 이 아니면 매번 다시 깨운다.
     v67: iOS 는 '진짜 사용자 동작'으로 인정하는 순간(touchend·pointerup·click)에만 AudioContext 를 깨운다.
     그래서 누르는 순간(pointerdown·touchstart)과 떼는 순간(pointerup·touchend·click) 모두에서 확인한다. */
  function sndGesture(e) {
    if (!SND.ctx) return;                 /* 아직 소리를 한 번도 안 쓴 화면이면 만들지 않는다 */
    var t = e && e.target;
    if (t && t.closest && t.closest('#sndBgm, #sndSfx, #bmBgm, #bmSnd, #lotSndSfx')) {
      return;   /* 소리 버튼은 제 핸들러가 직접 깨우고 끄므로 여기서 BGM 을 먼저 켜지 않는다 */
    }
    if (SND.kickPending) {
      /* iOS 는 돌아온 뒤 상태를 running 이라고 해 놓고 실제로는 조용히 죽여 두기도 한다.
         복귀 후 첫 제스처에서는 상태와 상관없이 resume + 무음 버퍼로 한 번 더 깨운다. */
      SND.kickPending = false;
      sndUnlock(true);
      if (SND.ctx.state === 'running') sndEnsureBgm();
      return;
    }
    if (SND.ctx.state === 'running') {
      /* 상태는 살아 있는데 루프만 꺼져 있으면 여기서도 되살린다 */
      sndEnsureBgm();
      return;
    }
    sndUnlock();                          /* resume + iOS 무음 버퍼 재생 */
  }
  function sndBindRecovery() {
    var opts = { passive: true, capture: true };
    /* 소리 복구는 덤 — 화면에 무슨 일이 있어도 앱 초기화를 막지 않는다 */
    try {
      ['pointerdown', 'pointerup', 'touchend', 'touchstart', 'click', 'keydown'].forEach(function (ev) {
        document.addEventListener(ev, sndGesture, opts);
      });
      document.addEventListener('visibilitychange', function () {
        if (document.hidden) sndPause(); else sndRevive();
      });
    } catch (e) {}
    try {
      window.addEventListener('pagehide', sndPause);
      ['pageshow', 'focus'].forEach(function (ev) {
        window.addEventListener(ev, function () { sndRevive(); });
      });
    } catch (e) {}
  }
  sndBindRecovery();

  function sndBeep(freq, at, dur, vol, type, dest) {
    var c = SND.ctx;
    if (!c || !freq) return;
    var o = c.createOscillator(), g = c.createGain();
    o.type = type || 'sine';
    o.frequency.setValueAtTime(freq, at);
    g.gain.setValueAtTime(0.0001, at);
    g.gain.exponentialRampToValueAtTime(Math.max(0.0003, vol), at + 0.014);
    g.gain.exponentialRampToValueAtTime(0.0001, at + dur);
    o.connect(g);
    g.connect(dest || SND.sfxGain);
    o.start(at);
    o.stop(at + dur + 0.03);
  }
  /* ① 블록 교체 — 짧은 스와이프(whoosh) + 가벼운 톡 */
  function sfxSwap() {
    if (!SND.sfxOn) return;
    var c = sndCtx();
    if (!c) return;
    var t = c.currentTime;
    var len = Math.floor(c.sampleRate * 0.16);
    var buf = c.createBuffer(1, len, c.sampleRate);
    var d = buf.getChannelData(0);
    for (var i = 0; i < len; i++) {
      var k = 1 - i / len;
      d[i] = (Math.random() * 2 - 1) * k * k;
    }
    var src = c.createBufferSource();
    src.buffer = buf;
    var bp = c.createBiquadFilter();
    bp.type = 'bandpass';
    bp.Q.value = 1.2;
    bp.frequency.setValueAtTime(850, t);
    bp.frequency.exponentialRampToValueAtTime(2800, t + 0.13);
    var g = c.createGain();
    g.gain.value = 0.5;
    src.connect(bp); bp.connect(g); g.connect(SND.sfxGain);
    src.start(t);
    sndBeep(920, t + 0.01, 0.09, 0.18, 'triangle');
  }
  /* ② 매치 — 콤보가 올라갈수록 도-미-솔-시-도 로 음이 높아진다 */
  var SFX_SCALE = [523.25, 659.25, 783.99, 987.77, 1046.5, 1318.51];
  function sfxMatch(combo) {
    if (!SND.sfxOn) return;
    var c = sndCtx();
    if (!c) return;
    var t = c.currentTime + 0.005;
    var n = Math.min(SFX_SCALE.length - 1, Math.max(0, (combo || 1) - 1));
    var f = SFX_SCALE[n];
    sndBeep(f, t, 0.3, 0.5, 'sine');
    sndBeep(f * 2, t + 0.006, 0.2, 0.16, 'sine');
    sndBeep(f * 1.5, t + 0.06, 0.22, 0.16, 'triangle');
    if (combo >= 2) sndBeep(f * 3, t + 0.09, 0.18, 0.1, 'sine');
  }
  /* ③ 무효 교체 — 귀여운 「뾱」 (내려가는 보잉) */
  function sfxBounce() {
    if (!SND.sfxOn) return;
    var c = sndCtx();
    if (!c) return;
    var t = c.currentTime;
    var o = c.createOscillator(), g = c.createGain(), o2 = c.createOscillator(), g2 = c.createGain();
    o.type = 'sine';
    o.frequency.setValueAtTime(780, t);
    o.frequency.exponentialRampToValueAtTime(230, t + 0.19);
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(0.5, t + 0.02);
    g.gain.exponentialRampToValueAtTime(0.0001, t + 0.24);
    o.connect(g); g.connect(SND.sfxGain);
    o2.type = 'triangle';
    o2.frequency.setValueAtTime(1180, t);
    o2.frequency.exponentialRampToValueAtTime(300, t + 0.17);
    g2.gain.setValueAtTime(0.18, t);
    g2.gain.exponentialRampToValueAtTime(0.0001, t + 0.2);
    o2.connect(g2); g2.connect(SND.sfxGain);
    o.start(t); o.stop(t + 0.27);
    o2.start(t); o2.stop(t + 0.23);
  }
  /* ④ 스테이지 종료/신기록 팡파르 */
  function sfxFanfare(big) {
    if (!SND.sfxOn) return;
    var c = sndCtx();
    if (!c) return;
    var t = c.currentTime + 0.03;
    var seq = big ? [523.25, 659.25, 783.99, 1046.5, 1318.51]
      : [523.25, 659.25, 783.99, 1046.5];
    seq.forEach(function (f, i) {
      var at = t + i * 0.11;
      sndBeep(f, at, 0.34, 0.42, 'triangle');
      sndBeep(f * 2, at, 0.2, 0.12, 'sine');
    });
    if (big) {
      var last = t + seq.length * 0.11 + 0.1;
      sndBeep(1046.5, last, 0.7, 0.44, 'triangle');
      sndBeep(1567.98, last, 0.6, 0.18, 'sine');
      sndBeep(2093, last + 0.06, 0.5, 0.12, 'sine');
    }
  }
  /* ⑤ 특수 블록(줄무늬·별) 폭발 — 낮게 깔리는 붐 + 반짝 */
  function sfxSpecial() {
    if (!SND.sfxOn) return;
    var c = sndCtx();
    if (!c) return;
    var t = c.currentTime;
    var o = c.createOscillator(), g = c.createGain();
    o.type = 'sawtooth';
    o.frequency.setValueAtTime(190, t);
    o.frequency.exponentialRampToValueAtTime(58, t + 0.34);
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(0.4, t + 0.02);
    g.gain.exponentialRampToValueAtTime(0.0001, t + 0.4);
    var lp = c.createBiquadFilter();
    lp.type = 'lowpass';
    lp.frequency.value = 1300;
    o.connect(lp); lp.connect(g); g.connect(SND.sfxGain);
    o.start(t); o.stop(t + 0.44);
    sndBeep(1318.51, t + 0.02, 0.3, 0.28, 'sine');
    sndBeep(1760, t + 0.09, 0.26, 0.18, 'sine');
  }
  /* ⑤-1 🧙‍♀️ 마녀 대폭발 — 묵직한 저음 + 노이즈 + 마법 반짝 */
  function sfxWitch() {
    if (!SND.sfxOn) return;
    var c = sndCtx();
    if (!c) return;
    var t = c.currentTime;
    var o = c.createOscillator(), g = c.createGain();
    o.type = 'sine';
    o.frequency.setValueAtTime(125, t);
    o.frequency.exponentialRampToValueAtTime(34, t + 0.8);
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(0.8, t + 0.03);
    g.gain.exponentialRampToValueAtTime(0.0001, t + 0.92);
    o.connect(g); g.connect(SND.sfxGain);
    o.start(t); o.stop(t + 0.96);
    var len = Math.floor(c.sampleRate * 0.5);
    var buf = c.createBuffer(1, len, c.sampleRate);
    var d = buf.getChannelData(0);
    for (var i = 0; i < len; i++) {
      var k = 1 - i / len;
      d[i] = (Math.random() * 2 - 1) * k * k * k;
    }
    var src = c.createBufferSource();
    src.buffer = buf;
    var lp = c.createBiquadFilter();
    lp.type = 'lowpass';
    lp.frequency.setValueAtTime(3200, t);
    lp.frequency.exponentialRampToValueAtTime(320, t + 0.5);
    var ng = c.createGain();
    ng.gain.value = 0.5;
    src.connect(lp); lp.connect(ng); ng.connect(SND.sfxGain);
    src.start(t);
    [1568, 2093, 2637].forEach(function (f, i) { sndBeep(f, t + 0.06 + i * 0.05, 0.42, 0.14, 'sine'); });
  }
  /* ⑥ 레벨업 — 올라가는 아르페지오 */
  function sfxLevelUp(lv) {
    if (!SND.sfxOn) return;
    var c = sndCtx();
    if (!c) return;
    var t = c.currentTime + 0.02;
    var seq = [523.25, 659.25, 783.99, 1046.5, 1318.51, 1567.98];
    seq.forEach(function (f, i) {
      sndBeep(f, t + i * 0.075, 0.32, 0.34, 'triangle');
      sndBeep(f * 2, t + i * 0.075, 0.18, 0.1, 'sine');
    });
    var end = t + seq.length * 0.075 + 0.04;
    sndBeep(2093, end, 0.55, 0.16, 'sine');
    sndBeep(1046.5, end, 0.5, 0.3, 'triangle');
  }
  /* ⑦ v52 — 🪙 하트 코인: 반짝이는 세 음 */
  function sfxCoin() {
    if (!SND.sfxOn) return;
    var c = sndCtx();
    if (!c) return;
    var t = c.currentTime + 0.01;
    sndBeep(1318.51, t, 0.16, 0.42, 'triangle');
    sndBeep(1760, t + 0.06, 0.2, 0.32, 'sine');
    sndBeep(2637, t + 0.11, 0.22, 0.16, 'sine');
  }
  /* ⑧ v52 — 💓 심장 박동: 복권 당첨 두 칸이 먼저 드러날 때 두근두근 (쿵-쿵 · 쿵-쿵) */
  function sfxHeart() {
    if (!SND.sfxOn) return;
    var c = sndCtx();
    if (!c) return;
    var t = c.currentTime + 0.01;
    [0, 0.26, 0.66, 0.92].forEach(function (off, k) {
      var o = c.createOscillator(), g = c.createGain();
      o.type = 'sine';
      o.frequency.setValueAtTime(96, t + off);
      o.frequency.exponentialRampToValueAtTime(42, t + off + 0.2);
      g.gain.setValueAtTime(0.0001, t + off);
      g.gain.exponentialRampToValueAtTime(k % 2 === 0 ? 0.6 : 0.42, t + off + 0.018);
      g.gain.exponentialRampToValueAtTime(0.0001, t + off + 0.28);
      o.connect(g); g.connect(SND.sfxGain);
      o.start(t + off); o.stop(t + off + 0.32);
    });
  }
  /* ⑨ v52 — 🎉 복권 당첨: 올라가는 팡파르 + 코인 */
  function sfxWin() {
    if (!SND.sfxOn) return;
    var c = sndCtx();
    if (!c) return;
    var t = c.currentTime + 0.02;
    [783.99, 1046.5, 1318.51, 1567.98].forEach(function (f, i) {
      sndBeep(f, t + i * 0.075, 0.3, 0.34, 'triangle');
      sndBeep(f * 2, t + i * 0.075, 0.18, 0.1, 'sine');
    });
    sndBeep(2093, t + 0.34, 0.5, 0.16, 'sine');
    sfxCoin();
  }
  /* ⑩ v52 — 아이템 사용: 묵직한 「퉁」 + 반짝 */
  function sfxItem() {
    if (!SND.sfxOn) return;
    var c = sndCtx();
    if (!c) return;
    var t = c.currentTime + 0.01;
    var o = c.createOscillator(), g = c.createGain();
    o.type = 'square';
    o.frequency.setValueAtTime(230, t);
    o.frequency.exponentialRampToValueAtTime(78, t + 0.16);
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(0.34, t + 0.015);
    g.gain.exponentialRampToValueAtTime(0.0001, t + 0.2);
    o.connect(g); g.connect(SND.sfxGain);
    o.start(t); o.stop(t + 0.24);
    sndBeep(1567.98, t + 0.05, 0.22, 0.22, 'sine');
  }

  /* ── 배경음(BGM): 8마디(64개 8분음표) 루프 — 부드러운 마림바·신스 ── */
  var BGM_BPM = 108;
  /* 8분음표 64칸. '-' 는 쉼표. C 장조 펜타토닉 중심의 경쾌한 아케이드 퍼즐 멜로디 */
  var BGM_MELODY = [
    'E5', '-', 'G5', 'A5', 'G5', '-', 'E5', '-',
    'D5', '-', 'E5', 'G5', 'E5', '-', 'D5', '-',
    'C5', '-', 'E5', 'G5', 'A5', '-', 'G5', 'E5',
    'D5', '-', 'C5', 'D5', 'E5', '-', '-', '-',
    'A5', '-', 'G5', 'E5', 'D5', '-', 'E5', 'G5',
    'A5', '-', 'C6', 'A5', 'G5', '-', 'E5', 'D5',
    'C5', 'E5', 'G5', 'A5', 'G5', 'E5', 'D5', 'C5',
    'G4', '-', 'A4', '-', 'C5', '-', '-', '-'
  ];
  var BGM_BASS = ['C2', 'G2', 'A2', 'F2', 'C2', 'G2', 'F2', 'G2'];
  function bgmStepDur() { return 60 / BGM_BPM / 2; }
  function bgmHat(at, vol, dest) {
    var c = SND.ctx;
    if (!c) return;
    if (!SND.hatBuf) {
      var len = Math.floor(c.sampleRate * 0.05);
      SND.hatBuf = c.createBuffer(1, len, c.sampleRate);
      var d = SND.hatBuf.getChannelData(0);
      for (var i = 0; i < len; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / len, 3);
    }
    var s = c.createBufferSource();
    s.buffer = SND.hatBuf;
    var hp = c.createBiquadFilter();
    hp.type = 'highpass';
    hp.frequency.value = 7000;
    var g = c.createGain();
    g.gain.value = vol;
    s.connect(hp); hp.connect(g); g.connect(dest || SND.bgmGain);
    s.start(at);
  }
  function bgmNote(freq, at, dur, vol, type, dest) {
    if (!freq || !SND.ctx) return;
    var c = SND.ctx;
    var out = dest || SND.bgmGain;
    var o = c.createOscillator(), g = c.createGain();
    o.type = type || 'triangle';
    o.frequency.value = freq;
    g.gain.setValueAtTime(0.0001, at);
    g.gain.exponentialRampToValueAtTime(Math.max(0.0003, vol), at + 0.02);
    g.gain.exponentialRampToValueAtTime(0.0001, at + dur);
    o.connect(g); g.connect(out);
    o.start(at); o.stop(at + dur + 0.03);
    /* 마림바 느낌의 3배음 — 아주 짧게 */
    var o2 = c.createOscillator(), g2 = c.createGain();
    o2.type = 'sine';
    o2.frequency.value = freq * 3;
    g2.gain.setValueAtTime(0.0001, at);
    g2.gain.exponentialRampToValueAtTime(vol * 0.22, at + 0.01);
    g2.gain.exponentialRampToValueAtTime(0.0001, at + dur * 0.35);
    o2.connect(g2); g2.connect(out);
    o2.start(at); o2.stop(at + dur * 0.4);
  }
  function bgmScheduleStep(step, at) {
    var d = bgmStepDur();
    var m = BGM_MELODY[step % BGM_MELODY.length];
    if (m && m !== '-') bgmNote(NOTE_FREQ[m], at, d * 1.6, 0.5, 'triangle');
    if (step % 8 === 0 || step % 8 === 4) {
      var bar = Math.floor(step / 8);
      bgmNote(NOTE_FREQ[BGM_BASS[bar % BGM_BASS.length]], at, d * 2.3, 0.42, 'sine');
    }
    if (step % 2 === 1) bgmHat(at, 0.06);
  }
  function bgmPump() {
    var c = SND.ctx;
    if (!c || !SND.playing) return;
    if (c.state !== 'running') return;   /* v50: interrupted·suspended 동안에는 예약하지 않는다 */
    var ahead = c.currentTime + 0.45;
    var guard = 0;
    while (SND.nextAt < ahead && guard++ < 32) {
      bgmScheduleStep(SND.step, SND.nextAt);
      SND.nextAt += bgmStepDur();
      SND.step = (SND.step + 1) % BGM_MELODY.length;
    }
  }
  function bgmStart() {
    if (!SND.bgmOn) return;
    var c = sndCtx();
    if (!c) return;
    if (SND.playing) return;
    if (SND.bmPlaying) bmBgmStop(false);
    SND.playing = true;
    SND.step = 0;
    SND.nextAt = c.currentTime + 0.1;
    var now = c.currentTime;
    SND.bgmGain.gain.cancelScheduledValues(now);
    SND.bgmGain.gain.setValueAtTime(Math.max(0.0001, SND.bgmGain.gain.value), now);
    SND.bgmGain.gain.linearRampToValueAtTime(0.34, now + 0.6);
    if (SND.timer) clearInterval(SND.timer);
    SND.timer = setInterval(bgmPump, 130);
    bgmPump();
  }
  function bgmStop(fade) {
    if (!SND.ctx) { SND.playing = false; return; }
    var c = SND.ctx;
    SND.playing = false;
    if (SND.timer) { clearInterval(SND.timer); SND.timer = null; }
    var now = c.currentTime;
    try {
      SND.bgmGain.gain.cancelScheduledValues(now);
      SND.bgmGain.gain.setValueAtTime(Math.max(0.0001, SND.bgmGain.gain.value), now);
      SND.bgmGain.gain.linearRampToValueAtTime(0.0001, now + (fade ? 0.25 : 0.06));
    } catch (e) {}
  }
  /* ── 🎲 부루마불 BGM: 밝고 경쾌한 여행 보드 루프 (v67) — 8마디 64개 8분음표 ──
     흑곰팡 BGM 과 같은 WebAudio 합성(삼각파 마림바 멜로디 + 통통 튀는 베이스 + 셰이커·쿵)이지만
     더 빠른 126BPM · 도(C) 장조 마칭 느낌으로 보드 위를 신나게 달리는 분위기를 낸다. */
  var BM_BGM_BPM = 126;
  var BM_BGM_MELODY = [
    'G5', '-', 'E5', 'G5', 'C6', '-', 'B5', 'G5',
    'A5', '-', 'E5', 'A5', 'C6', '-', 'B5', 'A5',
    'F5', '-', 'C5', 'F5', 'A5', '-', 'G5', 'F5',
    'G5', '-', 'D5', 'G5', 'B5', '-', 'D6', '-',
    'E6', '-', 'D6', 'C6', 'G5', '-', 'E5', 'G5',
    'A5', '-', 'C6', 'A5', 'E5', '-', 'A5', 'C6',
    'B5', '-', 'G5', 'D5', 'G5', '-', 'B5', 'D6',
    'C6', '-', 'G5', 'E5', 'C5', '-', '-', '-'
  ];
  var BM_BGM_BASS = ['C3', 'A2', 'F2', 'G2', 'C3', 'A2', 'G2', 'C3'];
  function bmBgmStepDur() { return 60 / BM_BGM_BPM / 2; }
  function bmBgmKick(at, vol) {
    var c = SND.ctx;
    if (!c) return;
    var o = c.createOscillator(), g = c.createGain();
    o.type = 'sine';
    o.frequency.setValueAtTime(140, at);
    o.frequency.exponentialRampToValueAtTime(46, at + 0.11);
    g.gain.setValueAtTime(0.0001, at);
    g.gain.exponentialRampToValueAtTime(Math.max(0.0003, vol), at + 0.012);
    g.gain.exponentialRampToValueAtTime(0.0001, at + 0.14);
    o.connect(g); g.connect(SND.bgmGain);
    o.start(at); o.stop(at + 0.16);
  }
  function bmBgmScheduleStep(step, at) {
    var d = bmBgmStepDur(), len = BM_BGM_MELODY.length;
    var m = BM_BGM_MELODY[step % len];
    if (m && m !== '-') {
      bgmNote(NOTE_FREQ[m], at, d * 1.5, 0.44, 'triangle');
      bgmNote(NOTE_FREQ[m] * 2, at, d * 0.7, 0.06, 'sine');
    }
    var bar = Math.floor(step / 8) % BM_BGM_BASS.length;
    var root = NOTE_FREQ[BM_BGM_BASS[bar]];
    if (step % 8 === 0 || step % 8 === 4) {
      bgmNote(root, at, d * 2.2, 0.42, 'sine');
      bmBgmKick(at, 0.18);
    }
    if (step % 4 === 2) bgmNote(root * 1.5, at, d * 1.2, 0.2, 'triangle');
    if (step % 2 === 1) bgmHat(at, 0.055);
  }
  function bmBgmPump() {
    var c = SND.ctx;
    if (!c || !SND.bmPlaying) return;
    if (c.state !== 'running') return;
    var ahead = c.currentTime + 0.45, guard = 0;
    while (SND.bmNextAt < ahead && guard++ < 32) {
      bmBgmScheduleStep(SND.bmStep, SND.bmNextAt);
      SND.bmNextAt += bmBgmStepDur();
      SND.bmStep = (SND.bmStep + 1) % BM_BGM_MELODY.length;
    }
  }
  function bmBgmStart() {
    if (!SND.bgmOn) return;
    var c = sndCtx();
    if (!c) return;
    if (SND.bmPlaying) return;
    if (SND.playing) bgmStop(false);
    SND.bmPlaying = true;
    SND.bmStep = 0;
    SND.bmNextAt = c.currentTime + 0.1;
    var now = c.currentTime;
    try {
      SND.bgmGain.gain.cancelScheduledValues(now);
      SND.bgmGain.gain.setValueAtTime(Math.max(0.0001, SND.bgmGain.gain.value), now);
      SND.bgmGain.gain.linearRampToValueAtTime(0.3, now + 0.5);
    } catch (e) {}
    if (SND.bmTimer) clearInterval(SND.bmTimer);
    SND.bmTimer = setInterval(bmBgmPump, 130);
    bmBgmPump();
  }
  function bmBgmStop(fade) {
    if (!SND.ctx) { SND.bmPlaying = false; return; }
    var c = SND.ctx;
    SND.bmPlaying = false;
    if (SND.bmTimer) { clearInterval(SND.bmTimer); SND.bmTimer = null; }
    var now = c.currentTime;
    try {
      SND.bgmGain.gain.cancelScheduledValues(now);
      SND.bgmGain.gain.setValueAtTime(Math.max(0.0001, SND.bgmGain.gain.value), now);
      SND.bgmGain.gain.linearRampToValueAtTime(0.0001, now + (fade ? 0.25 : 0.06));
    } catch (e) {}
  }
  function updateSndBtns() {
    var b = $('#sndBgm'), s = $('#sndSfx');
    if (b) {
      b.classList.toggle('off', !SND.bgmOn);
      b.textContent = SND.bgmOn ? '🎵 BGM' : '🔇 BGM';
      b.setAttribute('aria-pressed', SND.bgmOn ? 'true' : 'false');
    }
    if (s) {
      s.classList.toggle('off', !SND.sfxOn);
      s.textContent = SND.sfxOn ? '🔊 효과음' : '🔈 효과음';
      s.setAttribute('aria-pressed', SND.sfxOn ? 'true' : 'false');
    }
    /* v52 — 복권 화면의 효과음 버튼도 같은 상태를 보여 준다 */
    var ls = $('#lotSndSfx');
    if (ls) {
      ls.classList.toggle('off', !SND.sfxOn);
      ls.textContent = SND.sfxOn ? '🔊 효과음' : '🔈 효과음';
      ls.setAttribute('aria-pressed', SND.sfxOn ? 'true' : 'false');
    }
    /* v67 — 부루마불 상단 바의 🎵 BGM · 🔊 효과음 버튼도 같은 설정을 보여 준다 */
    var bb = $('#bmBgm'), bs = $('#bmSnd');
    if (bb) {
      bb.classList.toggle('off', !SND.bgmOn);
      bb.textContent = SND.bgmOn ? '🎵 BGM' : '🔇 BGM';
      bb.setAttribute('aria-pressed', SND.bgmOn ? 'true' : 'false');
    }
    if (bs) {
      bs.classList.toggle('off', !SND.sfxOn);
      bs.textContent = SND.sfxOn ? '🔊 효과음' : '🔈 효과음';
      bs.setAttribute('aria-pressed', SND.sfxOn ? 'true' : 'false');
    }
  }

  /* ══════════════ 🎟️ 커플 복권 + 🪙 하트 코인 상점 (v52) ══════════════
     · 복권 6칸 중 같은 그림 2칸이 당첨. 손가락으로 은박을 긁어 65% 넘기면 자동 오픈.
     · 당첨 그림(6종)마다 하트 코인 액수가 다르고, 코인은 이 기기 localStorage 에만 저장한다
       (DB 스키마는 건드리지 않는다 — 은지 폰과는 각자 모은다).
     · 코인으로 흑곰팡 아이템(🖤 흑곰 폭탄 · 🧙‍♀️ 토끼마녀 폭탄 · ⏱️ +3수)을 사서
       판 위 퀵 바에서 1탭으로 쓴다.
     · 하루 무료 3장 + 🐻 흑곰팡 1,500점마다 보너스 1장(최대 3장 보관). */
  var LOT_FREE = 3;              /* 하루 무료 복권 */
  var LOT_BONUS_MAX = 3;         /* 모아 둘 수 있는 보너스 복권 */
  var LOT_PANG_SCORE = 1500;     /* 흑곰팡 한 판에서 이 점수를 넘기면 보너스 1장 */
  var LOT_REVEAL_PCT = 65;       /* 이만큼 긁으면 오픈 */
  var LOT_PAIR_PCT = 55;         /* 당첨 두 칸이 각각 이만큼 드러나면 심장 박동 */
  var LOT_BRUSH = 30;            /* 손가락 브러시 지름(px) */
  var LOT_HOLD_MAX = 9;          /* 아이템 종류별 최대 보유 */
  /* 복권 그림 6종 = 팡 블록 일러스트 그대로 (토끼·흑곰·하트·딸기·별·리본) */
  var LOT_SYM = [
    { art: 'assets/tile-0.png', name: '토끼', coins: 20, tier: '토끼 럭키', w: 26 },
    { art: 'assets/tile-1.png', name: '흑곰', coins: 35, tier: '흑곰 꿀단지', w: 22 },
    { art: 'assets/tile-2.png', name: '하트', coins: 50, tier: '하트 두근두근', w: 18 },
    { art: 'assets/tile-3.png', name: '딸기', coins: 65, tier: '딸기 스윗', w: 14 },
    { art: 'assets/tile-4.png', name: '별', coins: 100, tier: '별빛 잭팟', w: 12 },
    { art: 'assets/tile-5.png', name: '리본', coins: 150, tier: '리본 대박', w: 8 }
  ];
  var LOT_MSG = [
    '토끼가 두 마리! 가볍게 럭키한 한 장이에요',
    '흑곰이 두 마리! 꿀단지가 통째로 터졌어요',
    '하트가 두 개! 두근두근 당첨이에요',
    '딸기가 두 알! 달콤한 코인이 쌓여요',
    '별이 두 개! 오늘은 별빛 잭팟이에요',
    '리본이 두 개! 오늘 제일 큰 대박이에요'
  ];
  /* 상점 3종 — 흑곰팡에서 바로 쓰는 아이템 */
  var LOT_ITEM = [
    { id: 'bear', name: '흑곰 폭탄', price: 40, art: 'assets/bomb-bear.png',
      lb: '흑곰', desc: '보드에 흑곰 폭탄 즉시 투하 · 한 줄 통째로 쾅!' },
    { id: 'witch', name: '토끼마녀 폭탄', price: 90, art: 'assets/bomb-witch.png',
      lb: '마녀', desc: '3×3 + 같은 블록 전부 대폭발!' },
    { id: 'moves', name: '+3수 추가', price: 60, art: '', em: '⏱️',
      lb: '+3수', desc: '남은 이동 +3회 즉시 충전 (타임어택은 +5초)' }
  ];
  var LOT = {
    key: '', coins: 0, inv: { bear: 0, witch: 0, moves: 0 },
    day: '', used: 0, bonus: 0, total: 0, best: 0,
    cells: [], pair: 0, started: false, revealed: false, glow: false, spent: false, heartAt: 0,
    w: 0, h: 0, gw: 0, gh: 0, grid: null, dpr: 1, drawn: 0, tickAt: 0
  };
  var LOT_ART = {};
  (function lotPreload() {
    if (typeof Image === 'undefined') return;     /* quickjs 점검 스크립트에서는 그림 없이도 돈다 */
    ['avatar-rabbit', 'avatar-bear', 'pang-icon'].forEach(function (n) {
      var im = new Image();
      im.onload = function () {
        LOT_ART[n] = im;
        /* 아직 한 번도 안 긁은 카드면 커플 일러스트까지 다시 그린다 */
        if (LOT.started && !LOT.drawn) lotFoilPaint();
      };
      im.src = 'assets/' + n + '.png?v=52';
    });
  })();

  function lotById(id) { return document.getElementById(id); }
  function lotKey() { return 'cd_lot52_' + safeRoomKey(S.code || 'room') + '_' + (S.me === 'b' ? 'b' : 'a'); }
  function lotEnsure() {
    var k = lotKey();
    if (LOT.key === k) { lotRollDay(); return; }
    LOT.key = k;
    var j = null;
    try { j = JSON.parse(localStorage.getItem(k) || 'null'); } catch (e) { j = null; }
    LOT.coins = j && j.coins > 0 ? Math.floor(j.coins) : 0;
    LOT.inv = { bear: 0, witch: 0, moves: 0 };
    if (j && j.inv) ['bear', 'witch', 'moves'].forEach(function (t) {
      LOT.inv[t] = Math.max(0, Math.min(LOT_HOLD_MAX, Math.floor(j.inv[t] || 0)));
    });
    LOT.day = j && typeof j.day === 'string' ? j.day : '';
    LOT.used = j && j.used > 0 ? Math.floor(j.used) : 0;
    LOT.bonus = j && j.bonus > 0 ? Math.min(LOT_BONUS_MAX, Math.floor(j.bonus)) : 0;
    LOT.total = j && j.total > 0 ? Math.floor(j.total) : 0;
    LOT.best = j && j.best > 0 ? Math.floor(j.best) : 0;
    lotRollDay();
  }
  function lotSave() {
    try {
      localStorage.setItem(LOT.key || lotKey(), JSON.stringify({
        coins: LOT.coins, inv: LOT.inv, day: LOT.day, used: LOT.used,
        bonus: LOT.bonus, total: LOT.total, best: LOT.best
      }));
    } catch (e) {}
  }
  function lotRollDay() {
    var t = todayStr();
    if (LOT.day !== t) { LOT.day = t; LOT.used = 0; lotSave(); }
  }
  function lotFreeLeft() { lotEnsure(); return Math.max(0, LOT_FREE - LOT.used); }
  function lotTickets() { return lotFreeLeft() + LOT.bonus; }
  function lotTakeTicket() {
    lotEnsure();
    if (LOT.used < LOT_FREE) { LOT.used++; lotSave(); lotSync(); return 'free'; }
    if (LOT.bonus > 0) { LOT.bonus--; lotSave(); lotSync(); return 'bonus'; }
    return '';
  }
  function lotAddCoins(n) {
    lotEnsure();
    LOT.coins = Math.max(0, LOT.coins + Math.round(n || 0));
    lotSave(); lotSync();
  }
  /* 🐻 흑곰팡 한 판이 끝날 때 — 1,500점을 넘기면 보너스 복권 1장 */
  function lotGrantBonus(n) {
    lotEnsure();
    if (LOT.bonus >= LOT_BONUS_MAX) return false;
    LOT.bonus = Math.min(LOT_BONUS_MAX, LOT.bonus + (n || 1));
    lotSave(); lotSync();
    return true;
  }
  function lotTakeItem(kind) {
    lotEnsure();
    if (!LOT.inv[kind]) return false;
    LOT.inv[kind]--;
    lotSave(); lotSync();
    return true;
  }

  /* ── 카드 한 장 뽑기: 같은 그림 2칸 + 서로 다른 그림 4칸 ── */
  function lotPickPair() {
    var tot = 0, i;
    for (i = 0; i < LOT_SYM.length; i++) tot += LOT_SYM[i].w;
    var r = Math.random() * tot;
    for (i = 0; i < LOT_SYM.length; i++) { r -= LOT_SYM[i].w; if (r < 0) return i; }
    return 0;
  }
  function lotRoll() {
    var pair = lotPickPair(), others = [], i;
    for (i = 0; i < LOT_SYM.length; i++) if (i !== pair) others.push(i);
    for (i = others.length - 1; i > 0; i--) {            /* 나머지 4칸은 서로 다른 그림 — 두 쌍이 생기지 않게 */
      var j = Math.floor(Math.random() * (i + 1));
      var t = others[i]; others[i] = others[j]; others[j] = t;
    }
    var cells = [pair, pair].concat(others.slice(0, 4));
    for (i = cells.length - 1; i > 0; i--) {
      var k = Math.floor(Math.random() * (i + 1));
      var tmp = cells[i]; cells[i] = cells[k]; cells[k] = tmp;
    }
    LOT.cells = cells;
    LOT.pair = pair;
    return cells;
  }

  /* ── 긁힌 면적 계산용 격자 (캔버스 픽셀 대신 눈금으로 — 가볍고 검증이 쉽다) ── */
  function lotGridReset() {
    var cv = lotById('lotFoil');
    LOT.w = cv ? Math.max(1, Math.round(cv.clientWidth)) : 320;
    LOT.h = cv ? Math.max(1, Math.round(cv.clientHeight)) : 300;
    LOT.gw = 30;
    LOT.gh = Math.max(8, Math.round(LOT.gw * LOT.h / LOT.w));
    LOT.grid = new Uint8Array(LOT.gw * LOT.gh);
    LOT.drawn = 0;
    LOT.tickAt = 0;
  }
  function lotMarkDot(x, y, r) {
    if (!LOT.grid) return;
    var cw = LOT.w / LOT.gw, ch = LOT.h / LOT.gh;
    var c0 = Math.max(0, Math.floor((x - r) / cw)), c1 = Math.min(LOT.gw - 1, Math.floor((x + r) / cw));
    var r0 = Math.max(0, Math.floor((y - r) / ch)), r1 = Math.min(LOT.gh - 1, Math.floor((y + r) / ch));
    for (var gy = r0; gy <= r1; gy++) {
      for (var gx = c0; gx <= c1; gx++) {
        var dx = (gx + 0.5) * cw - x, dy = (gy + 0.5) * ch - y;
        if (dx * dx + dy * dy > r * r) continue;
        var gi = gy * LOT.gw + gx;
        if (!LOT.grid[gi]) { LOT.grid[gi] = 1; LOT.drawn++; }
      }
    }
  }
  /* 선분 위를 일정 간격으로 찍어 손가락 궤적 전체를 칠한다 */
  function lotMarkLine(x0, y0, x1, y1, r) {
    var dx = x1 - x0, dy = y1 - y0;
    var dist = Math.sqrt(dx * dx + dy * dy);
    var step = Math.max(3, r * 0.6);
    var n = Math.max(1, Math.ceil(dist / step));
    for (var i = 0; i <= n; i++) lotMarkDot(x0 + dx * i / n, y0 + dy * i / n, r);
  }
  function lotPct() {
    var n = LOT.gw * LOT.gh;
    if (!n || !LOT.grid) return 0;
    return Math.round((LOT.drawn / n) * 1000) / 10;
  }
  function lotCellPct(i) {
    if (!LOT.grid || i < 0 || i > 5) return 0;
    var cols = LOT.gw / 3, rows = LOT.gh / 2;
    var cx = i % 3, cy = Math.floor(i / 3);
    var x0 = Math.round(cx * cols), x1 = Math.round((cx + 1) * cols);
    var y0 = Math.round(cy * rows), y1 = Math.round((cy + 1) * rows);
    var hit = 0, tot = 0;
    for (var y = y0; y < y1; y++) {
      for (var x = x0; x < x1; x++) { tot++; if (LOT.grid[y * LOT.gw + x]) hit++; }
    }
    return tot ? Math.round((hit / tot) * 1000) / 10 : 0;
  }
  function lotPairPct() {
    var a = -1, b = -1, i;
    for (i = 0; i < 6; i++) {
      if (LOT.cells[i] !== LOT.pair) continue;
      if (a < 0) a = i; else if (b < 0) b = i;
    }
    if (a < 0 || b < 0) return 0;
    return Math.min(lotCellPct(a), lotCellPct(b));
  }

  /* ── 은박(포일) 그리기 — 로즈골드 + 커플 일러스트 ── */
  function lotRoundRect(x, rx, ry, rw, rh, r) {
    x.beginPath();
    x.moveTo(rx + r, ry);
    x.lineTo(rx + rw - r, ry); x.quadraticCurveTo(rx + rw, ry, rx + rw, ry + r);
    x.lineTo(rx + rw, ry + rh - r); x.quadraticCurveTo(rx + rw, ry + rh, rx + rw - r, ry + rh);
    x.lineTo(rx + r, ry + rh); x.quadraticCurveTo(rx, ry + rh, rx, ry + rh - r);
    x.lineTo(rx, ry + r); x.quadraticCurveTo(rx, ry, rx + r, ry);
    x.closePath();
  }
  function lotStar(x, cx, cy, r, fill) {
    x.save();
    x.beginPath();
    for (var i = 0; i < 8; i++) {
      var ang = (Math.PI / 4) * i - Math.PI / 2;
      var rad = i % 2 ? r * 0.36 : r;
      var px = cx + Math.cos(ang) * rad, py = cy + Math.sin(ang) * rad;
      if (i === 0) x.moveTo(px, py); else x.lineTo(px, py);
    }
    x.closePath();
    x.fillStyle = fill || 'rgba(255,255,255,.8)';
    x.fill();
    x.restore();
  }
  function lotArt(x, img, cx, cy, size, rot, alpha) {
    if (!img) return;
    x.save();
    x.globalAlpha = alpha;
    x.translate(cx, cy);
    if (rot) x.rotate(rot);
    lotRoundRect(x, -size / 2, -size / 2, size, size, size * 0.3);
    x.clip();                                   /* 네모 난 사진 배경이 보이지 않게 둥글게 */
    try { x.drawImage(img, -size / 2, -size / 2, size, size); } catch (e) {}
    x.restore();
  }
  function lotFoilPaint() {
    var cv = lotById('lotFoil');
    if (!cv) return;
    /* 화면에 안 붙어 크기가 0 이면 손대지 않는다 — LOT.w/h 를 망가뜨리면 면적 계산이 틀어진다 */
    var w = Math.max(1, Math.round(cv.clientWidth));
    var h = Math.max(1, Math.round(cv.clientHeight));
    if (w < 40 || h < 40) return;
    LOT.w = w; LOT.h = h;
    var dpr = LOT.dpr = Math.min(2, Math.max(1, window.devicePixelRatio || 1));
    cv.width = Math.round(w * dpr);
    cv.height = Math.round(h * dpr);
    var x = cv.getContext('2d');
    if (!x) return;
    x.setTransform(dpr, 0, 0, dpr, 0, 0);
    x.clearRect(0, 0, w, h);
    /* ① 로즈골드 그라데이션 */
    var g = x.createLinearGradient(0, 0, w * 0.85, h);
    g.addColorStop(0, '#ffd6e8');
    g.addColorStop(0.26, '#f2a6c6');
    g.addColorStop(0.5, '#ffe0b6');
    g.addColorStop(0.74, '#eba0c4');
    g.addColorStop(1, '#ffcba6');
    x.fillStyle = g;
    x.fillRect(0, 0, w, h);
    /* ② 대각선 광택 밴드 */
    for (var i = -2; i < 7; i++) {
      var bx = i * (w / 3.2);
      x.beginPath();
      x.moveTo(bx, 0); x.lineTo(bx + w * 0.14, 0);
      x.lineTo(bx + w * 0.14 - h * 0.42, h); x.lineTo(bx - h * 0.42, h);
      x.closePath();
      x.fillStyle = (i % 2 === 0) ? 'rgba(255,255,255,0.22)' : 'rgba(255,255,255,0.09)';
      x.fill();
    }
    /* ③ 금속 점결 (아주 옅은 점 — 은박 느낌) */
    x.fillStyle = 'rgba(255,255,255,0.16)';
    for (var d = 0; d < 520; d++) {
      var dx = ((d * 71) % 100) / 100 * w, dy = ((d * 37) % 100) / 100 * h;
      x.fillRect(dx, dy, 1.2, 1.2);
    }
    /* ④ 반짝이 */
    for (var s = 0; s < 24; s++) {
      var sx = ((s * 97) % 100) / 100 * w, sy = ((s * 61) % 100) / 100 * h;
      var r = 2.5 + ((s * 37) % 5);
      lotStar(x, sx, sy, r, 'rgba(255,255,255,' + (0.34 + (s % 4) * 0.11).toFixed(2) + ')');
    }
    /* ⑤ 가장자리 비네트 — 가운데가 밝게 보이도록 살짝 눌러 준다 */
    var vg = x.createRadialGradient(w * 0.5, h * 0.45, Math.min(w, h) * 0.18, w * 0.5, h * 0.5, Math.max(w, h) * 0.72);
    vg.addColorStop(0, 'rgba(214,110,155,0)');
    vg.addColorStop(1, 'rgba(196,86,133,0.32)');
    x.fillStyle = vg;
    x.fillRect(0, 0, w, h);
    /* ⑤-1 토끼·흑곰 얼굴을 은은하게 (커플 테마) */
    lotArt(x, LOT_ART['avatar-rabbit'], w * 0.13, h * 0.18, Math.min(66, w * 0.21), -0.16, 0.46);
    lotArt(x, LOT_ART['avatar-bear'], w * 0.87, h * 0.2, Math.min(66, w * 0.21), 0.15, 0.46);
    lotArt(x, LOT_ART['avatar-rabbit'], w * 0.11, h * 0.84, Math.min(48, w * 0.16), 0.12, 0.3);
    lotArt(x, LOT_ART['avatar-bear'], w * 0.89, h * 0.82, Math.min(48, w * 0.16), -0.12, 0.3);
    /* ⑥ 가운데 커플 배지 */
    var bw = Math.min(w * 0.76, 250), bh = Math.min(66, h * 0.22);
    var bxx = (w - bw) / 2, byy = (h - bh) / 2;
    lotRoundRect(x, bxx, byy, bw, bh, 18);
    x.fillStyle = 'rgba(255,255,255,0.74)';
    x.fill();
    x.strokeStyle = 'rgba(255,255,255,0.96)';
    x.lineWidth = 1.5;
    x.stroke();
    var icSize = Math.min(44, bh - 18);
    if (LOT_ART['pang-icon']) {
      x.save();
      lotRoundRect(x, bxx + 9, byy + (bh - icSize) / 2, icSize, icSize, 12);
      x.clip();
      try { x.drawImage(LOT_ART['pang-icon'], bxx + 9, byy + (bh - icSize) / 2, icSize, icSize); } catch (e) {}
      x.restore();
      lotRoundRect(x, bxx + 9, byy + (bh - icSize) / 2, icSize, icSize, 12);
      x.strokeStyle = 'rgba(255,255,255,0.9)'; x.lineWidth = 1.2; x.stroke();
    }
    x.textAlign = 'left';
    x.textBaseline = 'middle';
    x.fillStyle = '#a3265b';
    x.font = '900 13.5px -apple-system, system-ui, "Helvetica Neue", sans-serif';
    x.fillText('토끼와 흑곰', bxx + icSize + 20, byy + bh * 0.38);
    x.fillStyle = 'rgba(163,38,91,0.68)';
    x.font = '800 9px -apple-system, system-ui, "Helvetica Neue", sans-serif';
    x.fillText('LUCKY COUPLE TICKET', bxx + icSize + 20, byy + bh * 0.66);
  }

  /* ── 복권 화면 뼈대 (한 번만 만든다) ── */
  function lotBuild() {
    var host = lotById('lotBody');
    if (!host || host.getAttribute('data-built')) return;
    host.setAttribute('data-built', '1');
    host.textContent = '';
    var head = el('div', 'lot-head');
    head.appendChild(el('b', 'lot-tick', '🎟️ 오늘 무료 3/3장'));
    head.firstChild.id = 'lotTickTop';
    host.appendChild(head);
    host.appendChild(el('p', 'lot-sub', '6칸 중 같은 그림 2칸이 나오면 당첨! 긁어서 🪙 하트 코인을 모아요.'));
    var card = el('div', 'lot-card');
    card.id = 'lotCard';
    var grid = el('div', 'lot-grid');
    grid.id = 'lotGrid';
    grid.setAttribute('role', 'group');
    grid.setAttribute('aria-label', '복권 6칸');
    card.appendChild(grid);
    var cv = document.createElement('canvas');
    cv.className = 'lot-foil';
    cv.id = 'lotFoil';
    cv.setAttribute('aria-label', '은박을 긁는 화면');
    card.appendChild(cv);
    var emp = el('div', 'lot-empty');
    emp.id = 'lotEmpty';
    emp.hidden = true;
    card.appendChild(emp);
    var hint = el('div', 'lot-hint', '✋ 손가락으로 긁어 주세요 · 65% 넘으면 오픈!');
    hint.id = 'lotHint';
    card.appendChild(hint);
    host.appendChild(card);

    var res = el('div', 'lot-result');
    res.id = 'lotResult';
    res.hidden = true;
    res.setAttribute('aria-live', 'polite');
    host.appendChild(res);

    var acts = el('div', 'lot-acts');
    var sweep = el('button', 'lot-btn sweep', '⚡ 쓱 긁기');
    sweep.type = 'button'; sweep.id = 'lotSweep';
    sweep.setAttribute('data-bound', '1');
    sweep.addEventListener('click', lotSweepAll);
    acts.appendChild(sweep);
    var next = el('button', 'lot-btn next', '🎟️ 한 장 더');
    next.type = 'button'; next.id = 'lotNext'; next.hidden = true;
    next.setAttribute('data-bound', '1');
    next.addEventListener('click', lotNextCard);
    acts.appendChild(next);
    host.appendChild(acts);

    var shop = el('div', 'lot-shop');
    shop.id = 'lotShop';
    var sh = el('div', 'lot-sh-head');
    sh.appendChild(el('h3', null, '🪙 하트 코인 상점'));
    sh.appendChild(el('span', null, '흑곰팡에서 1탭으로 쓰는 아이템'));
    shop.appendChild(sh);
    var list = el('div');
    list.id = 'lotShopList';
    LOT_ITEM.forEach(function (it) {
      var row = el('div', 'lot-item');
      row.setAttribute('data-item', it.id);
      if (it.art) {
        var im = document.createElement('img');
        im.src = it.art + '?v=52';
        im.alt = '';
        im.draggable = false;
        row.appendChild(im);
      } else {
        row.appendChild(el('span', 'li-em', it.em || '⏱️'));
      }
      var tx = el('div', 'li-tx');
      tx.appendChild(el('b', null, it.name));
      tx.appendChild(el('span', null, it.desc));
      var hv = el('i', 'li-have', '보유 0개');
      hv.id = 'lotHave-' + it.id;
      tx.appendChild(hv);
      row.appendChild(tx);
      var buy = el('button', null, '🪙 ' + it.price);
      buy.type = 'button';
      buy.id = 'lotBuy-' + it.id;
      buy.setAttribute('aria-label', it.name + ' ' + it.price + '코인에 사기');
      buy.addEventListener('click', function () { lotBuy(it.id); });
      row.appendChild(buy);
      list.appendChild(row);
    });
    shop.appendChild(list);
    host.appendChild(shop);
    host.appendChild(el('p', 'lot-foot',
      '코인과 아이템은 이 폰에 저장돼요(방·사람별). 🐻 흑곰팡에서 한 판에 1,500점을 넘기면 보너스 복권 +1장 — 하루 무료 3장과 따로 모여요(최대 3장).'));
  }

  /* ── 화면 상태 맞추기 (코인·복권 수·상점 버튼·퀵 바) ── */
  function lotSync() {
    lotEnsure();
    var coins = fmtNum(LOT.coins);
    ['gameCoins', 'lotCoins'].forEach(function (id) {
      var n = lotById(id);
      if (n) n.textContent = '🪙 ' + coins;
    });
    var free = lotFreeLeft(), ticket = lotTickets();
    var top = lotById('lotTickTop');
    if (top) {
      top.textContent = ticket > 0
        ? ('🎟️ 오늘 무료 ' + free + '/' + LOT_FREE + '장' + (LOT.bonus ? ' · 보너스 ' + LOT.bonus + '장' : ''))
        : '🎟️ 오늘 복권을 다 썼어요';
      top.classList.toggle('low', ticket === 0);
    }
    LOT_ITEM.forEach(function (it) {
      var have = lotById('lotHave-' + it.id);
      if (have) have.textContent = '보유 ' + LOT.inv[it.id] + '개';
      var buy = lotById('lotBuy-' + it.id);
      if (buy) buy.disabled = LOT.inv[it.id] >= LOT_HOLD_MAX;
    });
    renderQuickBar();
  }
  function lotCoinPulse() {
    ['gameCoins', 'lotCoins'].forEach(function (id) {
      var n = lotById(id);
      if (!n) return;
      n.classList.remove('hit');
      void n.offsetWidth;
      n.classList.add('hit');
      setTimeout(function () { n.classList.remove('hit'); }, 520);
    });
  }

  /* ── 카드 한 장 깔기 ── */
  function lotDeal() {
    lotBuild();
    lotEnsure();
    var grid = lotById('lotGrid');
    var card = lotById('lotCard');
    if (!grid || !card) return false;
    var cells = lotRoll();
    grid.textContent = '';
    cells.forEach(function (t, i) {
      var c = el('div', 'lot-cell');
      c.setAttribute('data-i', String(i));
      var im = document.createElement('img');
      im.src = LOT_SYM[t].art + '?v=52';
      im.alt = LOT_SYM[t].name;
      im.draggable = false;
      c.appendChild(im);
      c.appendChild(el('span', 'lc-pt', '🪙 ' + LOT_SYM[t].coins));
      grid.appendChild(c);
    });
    var emp = lotById('lotEmpty');
    if (emp) emp.hidden = true;
    var cv = lotById('lotFoil');
    if (cv) cv.classList.remove('gone');
    card.classList.remove('glow', 'locked', 'empty');
    LOT.started = true;
    LOT.revealed = false;
    LOT.glow = false;
    LOT.spent = false;
    lotGridReset();
    lotFoilPaint();
    var hint = lotById('lotHint');
    if (hint) hint.classList.remove('gone');
    var res = lotById('lotResult');
    if (res) { res.hidden = true; res.textContent = ''; }
    var sweep = lotById('lotSweep');
    if (sweep) sweep.hidden = false;
    var next = lotById('lotNext');
    if (next) next.hidden = true;
    lotBindFoil();
    lotSync();
    return true;
  }
  function lotNoTicket() {
    var grid = lotById('lotGrid');
    if (grid) grid.textContent = '';
    var card0 = lotById('lotCard');
    if (card0) card0.classList.add('empty');
    var cv = lotById('lotFoil');
    if (cv) cv.classList.add('gone');
    var emp = lotById('lotEmpty');
    if (emp) {
      emp.hidden = false;
      emp.textContent = '';
      emp.appendChild(el('b', null, '오늘 복권을 다 썼어요'));
      emp.appendChild(el('span', null, '🐻 흑곰팡에서 한 판에 1,500점을 넘기면 보너스 복권 +1장 (최대 3장)'));
      emp.appendChild(el('span', null, '무료 3장은 내일 0시에 다시 채워져요'));
    }
    var sweep = lotById('lotSweep');
    if (sweep) sweep.hidden = true;
    var next = lotById('lotNext');
    if (next) next.hidden = true;
    var hint = lotById('lotHint');
    if (hint) hint.classList.add('gone');
    LOT.started = false;
    LOT.revealed = false;
    lotSync();
  }

  /* ── 긁기: PointerEvent + setPointerCapture (아이폰 사파리 포함) ── */
  function lotBindFoil() {
    var cv = lotById('lotFoil');
    if (!cv || cv.getAttribute('data-bound')) return;
    cv.setAttribute('data-bound', '1');
    var drawing = false, lx = 0, ly = 0, ctx = null;
    function pos(e) {
      var r = cv.getBoundingClientRect();
      return { x: e.clientX - r.left, y: e.clientY - r.top };
    }
    function paint(p) {
      if (!ctx) return;
      ctx.globalCompositeOperation = 'destination-out';
      ctx.lineCap = 'round';
      ctx.lineJoin = 'round';
      ctx.lineWidth = LOT_BRUSH;
      ctx.beginPath();
      ctx.arc(p.x, p.y, LOT_BRUSH / 2, 0, Math.PI * 2);
      ctx.fillStyle = '#000';
      ctx.fill();
    }
    cv.addEventListener('pointerdown', function (e) {
      if (!LOT.started || LOT.revealed) return;
      if (!lotBegin()) return;
      e.preventDefault();
      sndUnlock();
      try { if (cv.setPointerCapture) cv.setPointerCapture(e.pointerId); } catch (err) {}
      drawing = true;
      ctx = cv.getContext('2d');
      if (ctx) ctx.setTransform(LOT.dpr, 0, 0, LOT.dpr, 0, 0);
      var p = pos(e);
      lx = p.x; ly = p.y;
      paint(p);
      lotMarkDot(p.x, p.y, LOT_BRUSH / 2);
      lotScratchTick(true);
    });
    cv.addEventListener('pointermove', function (e) {
      if (!drawing || !LOT.started || LOT.revealed) return;
      if (e.cancelable) e.preventDefault();
      var p = pos(e);
      var dx = p.x - lx, dy = p.y - ly;
      if (dx * dx + dy * dy < 3) return;
      if (ctx) {
        ctx.globalCompositeOperation = 'destination-out';
        ctx.lineCap = 'round';
        ctx.lineJoin = 'round';
        ctx.lineWidth = LOT_BRUSH;
        ctx.beginPath();
        ctx.moveTo(lx, ly);
        ctx.lineTo(p.x, p.y);
        ctx.strokeStyle = '#000';
        ctx.stroke();
      }
      lotMarkLine(lx, ly, p.x, p.y, LOT_BRUSH / 2);
      lx = p.x; ly = p.y;
      lotScratchTick(false);
    });
    function stop(e) {
      if (!drawing) return;
      drawing = false;
      if (e && e.pointerId != null) { try { if (cv.releasePointerCapture) cv.releasePointerCapture(e.pointerId); } catch (err) {} }
      lotScratchTick(true);
    }
    cv.addEventListener('pointerup', stop);
    cv.addEventListener('pointercancel', stop);
    cv.addEventListener('pointerleave', function () { if (drawing) lotScratchTick(true); });
  }
  /* 긁기 시작 = 그때 복권 1장 소모 */
  function lotBegin() {
    if (LOT.spent) return true;
    if (!LOT.started || LOT.revealed) return false;
    if (!lotTakeTicket()) {
      toast('🎟️ 오늘 복권을 다 썼어요 · 흑곰팡 1,500점마다 보너스 1장!');
      return false;
    }
    LOT.spent = true;
    var sweep = lotById('lotSweep');
    if (sweep) sweep.textContent = '⚡ 쓱 긁기';
    return true;
  }
  function lotScratchTick(force) {
    if (!LOT.started || LOT.revealed) return;
    var now = Date.now();
    if (!force && now - LOT.tickAt < 80) return;
    LOT.tickAt = now;
    if (!LOT.glow && lotPairPct() >= LOT_PAIR_PCT) {
      LOT.glow = true;
      lotHeartFx();
    }
    if (lotPct() >= LOT_REVEAL_PCT) lotReveal();
  }
  /* 💓 당첨 두 칸이 먼저 드러났을 때 — 테두리 반짝 + 심장 박동 */
  function lotHeartFx() {
    var card = lotById('lotCard');
    if (card) {
      card.classList.remove('glow');
      void card.offsetWidth;
      card.classList.add('glow');
      setTimeout(function () { card.classList.remove('glow'); }, 1200);
    }
    var grid = lotById('lotGrid');
    if (grid) {
      for (var i = 0; i < 6; i++) {
        if (LOT.cells[i] !== LOT.pair) continue;
        var n = grid.children[i];
        if (n) n.classList.add('on');
      }
    }
    LOT.heartAt = Date.now();      /* 점검용 — 심장 박동이 실제로 울린 시각 */
    sfxHeart();
    try { if (navigator.vibrate) navigator.vibrate([16, 70, 16]); } catch (e) {}
  }
  function lotSweepAll() {
    if (!LOT.started || LOT.revealed) return;
    if (!lotBegin()) return;
    if (LOT.grid) { LOT.grid.fill(1); LOT.drawn = LOT.gw * LOT.gh; }
    if (!LOT.glow) { LOT.glow = true; lotHeartFx(); }
    var cv = lotById('lotFoil');
    if (cv) cv.classList.add('gone');
    setTimeout(function () { lotReveal(); }, 380);
  }
  function lotReveal() {
    if (!LOT.started || LOT.revealed) return;
    LOT.revealed = true;
    LOT.started = false;
    var cv = lotById('lotFoil');
    if (cv) cv.classList.add('gone');
    var card = lotById('lotCard');
    if (card) card.classList.add('locked');
    var hint = lotById('lotHint');
    if (hint) hint.classList.add('gone');
    var grid = lotById('lotGrid');
    if (grid) {
      for (var i = 0; i < 6; i++) {
        if (LOT.cells[i] !== LOT.pair) continue;
        var n = grid.children[i];
        if (n) n.classList.add('on');
      }
    }
    lotResolve();
  }
  function lotResolve() {
    lotEnsure();
    var sym = LOT_SYM[LOT.pair];
    var gain = sym.coins;
    LOT.total += 1;
    if (gain > LOT.best) LOT.best = gain;
    LOT.coins += gain;
    lotSave();
    sfxWin();
    var res = lotById('lotResult');
    if (res) {
      res.textContent = '';
      var art = document.createElement('img');
      art.className = 'lr-art';
      art.src = sym.art + '?v=52';
      art.alt = '';
      art.draggable = false;
      res.appendChild(art);
      res.appendChild(el('span', 'lr-tier', sym.tier + ' · ' + sym.name + ' 2칸!'));
      var line = el('span', 'lr-coin');
      line.appendChild(document.createTextNode('🪙 하트 코인 '));
      line.appendChild(el('b', null, '+' + fmtNum(gain)));
      res.appendChild(line);
      res.appendChild(el('span', 'lr-msg', LOT_MSG[LOT.pair] || ''));
      res.hidden = false;
    }
    var sweep = lotById('lotSweep');
    if (sweep) sweep.hidden = true;
    var left = lotTickets();
    var next = lotById('lotNext');
    if (next) {
      next.hidden = false;
      next.textContent = left > 0 ? ('🎟️ 한 장 더 (' + left + '장)') : '🎟️ 오늘은 여기까지';
      next.disabled = left <= 0;
    }
    lotSync();
    lotCoinPulse();
  }
  function lotNextCard() {
    if (lotTickets() <= 0) {
      toast('🎟️ 오늘 복권을 다 썼어요 · 흑곰팡 1,500점마다 보너스 1장!');
      lotSync();
      return;
    }
    lotDeal();
    var body = lotById('lotBody');
    if (body) body.scrollTop = 0;
  }
  /* ── 상점 구매 ── */
  function lotBuy(id) {
    lotEnsure();
    var it = null, i;
    for (i = 0; i < LOT_ITEM.length; i++) if (LOT_ITEM[i].id === id) it = LOT_ITEM[i];
    if (!it) return;
    if (LOT.inv[id] >= LOT_HOLD_MAX) { toast('📦 ' + it.name + '은(는) ' + LOT_HOLD_MAX + '개까지 쌓을 수 있어요'); return; }
    if (LOT.coins < it.price) {
      toast('🪙 코인이 ' + fmtNum(it.price - LOT.coins) + '개 모자라요 · 복권을 더 긁어요!');
      return;
    }
    LOT.coins -= it.price;
    LOT.inv[id]++;
    lotSave();
    sfxCoin();
    toast('🛍️ ' + it.name + ' 구매 완료 · 흑곰팡 퀵 바에 담았어요');
    lotSync();
    lotCoinPulse();
    var have = lotById('lotHave-' + id);
    if (have) { have.classList.remove('on'); void have.offsetWidth; have.classList.add('on'); }
  }
  /* ── 흑곰팡 퀵 바 (보유 아이템 1탭 사용) ── */
  function renderQuickBar() {
    var host = lotById('gameQuick');
    if (!host) return;
    var show = !!(G && G.on && G.started);
    host.hidden = !show;
    host.textContent = '';
    if (!show) return;
    LOT_ITEM.forEach(function (it) {
      var n = LOT.inv[it.id] || 0;
      var b = el('button', 'gq' + (n ? '' : ' empty'));
      b.type = 'button';
      b.setAttribute('data-item', it.id);
      b.setAttribute('aria-label', it.name + ' 사용 (' + n + '개)');
      if (it.art) {
        var im = document.createElement('img');
        im.src = it.art + '?v=52';
        im.alt = '';
        im.draggable = false;
        b.appendChild(im);
      } else {
        b.appendChild(el('span', 'gq-em', it.em || '⏱️'));
      }
      b.appendChild(el('span', 'gq-lb', it.lb));
      b.appendChild(el('span', 'gq-n' + (n ? '' : ' zero'), '×' + n));
      b.addEventListener('click', function () { gUseItem(it.id); });
      host.appendChild(b);
    });
  }

  /* ── 복권 화면 열기/닫기 ── */
  function openLot(focusShop) {
    lotBuild();
    lotEnsure();
    if (G && G.on) { if (G.started) pauseGame(); else closeGame(); }
    var ov = lotById('lotOv');
    if (!ov) return;
    ov.hidden = false;
    ov.setAttribute('aria-hidden', 'false');
    updateSndBtns();
    if (!LOT.started && !LOT.revealed) {
      if (lotTickets() > 0) lotDeal(); else lotNoTicket();
    } else if (LOT.started && !LOT.revealed && !LOT.drawn) {
      /* 아직 한 번도 안 긁은 카드 — 크기가 바뀌었을 수 있으니 은박을 다시 그린다 */
      lotGridReset();
      lotFoilPaint();
    }
    lotSync();
    if (focusShop) {
      /* 화면 안쪽(#lotBody)만 굴린다 — 바깥 페이지까지 스크롤되면 아래가 하얗게 비친다 */
      setTimeout(function () {
        var s = lotById('lotShop'), body = lotById('lotBody');
        if (s && body) body.scrollTop = Math.max(0, s.offsetTop - 10);
      }, 80);
    }
  }
  function closeLot() {
    var ov = lotById('lotOv');
    if (!ov) return;
    ov.hidden = true;
    ov.setAttribute('aria-hidden', 'true');
    renderGameCard();
  }
  function bindLot() {
    var ov = lotById('lotOv');
    if (!ov) return;
    var close = lotById('lotClose');
    if (close) close.addEventListener('click', closeLot);
    Array.prototype.forEach.call(document.querySelectorAll('#gameSwitch button[data-gm]'), function (b) {
      b.addEventListener('click', function () {
        var gm = b.getAttribute('data-gm');
        if (gm === 'lot') openLot();
        else if (gm === 'bm') { /* 🎲 부루마불 — bmBind 가 연다(v65) */ }
        else { toast('🐻 흑곰팡은 이 화면이에요'); }
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll('#lotSwitch button[data-gm]'), function (b) {
      b.addEventListener('click', function () {
        if (b.getAttribute('data-gm') !== 'pang') return;
        closeLot();
        reopenGame();
      });
    });
    var sfs = lotById('lotSndSfx');
    if (sfs) sfs.addEventListener('click', function () {
      SND.sfxOn = !SND.sfxOn;
      sndSavePrefs(); updateSndBtns(); sndUnlock();
      if (SND.sfxOn) sfxCoin();
      toast(SND.sfxOn ? '🔊 효과음 켜짐' : '🔈 효과음 꺼짐');
    });
    var sweep = lotById('lotSweep');
    if (sweep && !sweep.getAttribute('data-bound')) {
      sweep.setAttribute('data-bound', '1');
      sweep.addEventListener('click', lotSweepAll);
    }
    var nextBtn = lotById('lotNext');
    if (nextBtn && !nextBtn.getAttribute('data-bound')) {
      nextBtn.setAttribute('data-bound', '1');
      nextBtn.addEventListener('click', lotNextCard);
    }
    /* 화면이 돌아가거나 커지면 아직 안 긁은 카드의 은박을 다시 그린다 */
    window.addEventListener('resize', function () {
      if (ov.hidden || !LOT.started || LOT.drawn) return;
      lotGridReset();
      lotFoilPaint();
    });
  }

  /* ══════════════ 🎮 미니게임 「토끼와 흑곰 팡!」 ══════════════ */
  /* v69 — 최고점·최고 레벨 자동 저장 값(아래 gSaveBest) */
  var gSaveTimer = null, gSavePending = null, gBestSent = { code: '', score: 0, lv: 0 };
  var G = {
    R: 7, C: 7, N: 49,
    TYPES: ['🐰', '🐻', '💖', '🍓', '⭐', '🎀'],
    grid: [], spec: [], cells: [], score: 0, moves: 30, mode: 'moves', left: 60,
    on: false, started: false, paused: false, busy: false, sel: -1, combo: 0, timer: null, down: -1,
    sx: 0, sy: 0, swiped: false, lv: 1, lastSwap: -1
  };
  /* ── 레벨 · 점수 배율 (v42) ── */
  var G_START_MOVES = 30;
  var G_LV_TARGETS = [500, 1200, 2200, 3400, 4800, 6400, 8200, 10200, 12400, 14800, 17400, 20200];
  var G_LV_MULT = [1, 1.2, 1.5, 1.8, 2, 2.2, 2.5, 2.8, 3, 3.2, 3.5, 4];
  var G_MULT_MAX = 4.5;          /* v69: 배율 상한 — Lv.14 부터 ×4.5 로 고정 */
  var G_INT_MAX = 2147483647;    /* Supabase couple_rooms.score/level 은 integer(4바이트) 상한 */

  /* ══════════════ 📅 v76 흑곰팡 주간 목표 미션 & 하트 코인 보상 ══════════════
     · 매주 월요일 00:00(이 기기 시간)에 새로 시작 — 주 시작일(월요일 YYYY-MM-DD)을 주차 키로 쓴다
     · 이 폰·이 방·이 사람별 localStorage (cd_wk76_<방>_<a|b>) — 복권·하트 코인과 같은 방식
     · 목표를 채우면 [받기] 로 🪙 하트 코인 보상을 한 번만 받는다 (lotAddCoins)
     · 기록: 한 판 끝(gEnd) → 판 수·최고점·누적점·최고 레벨 / 블록 터뜨리기(gResolve·gDetonate) → 개수 */
  var WK_MISSIONS = [
    { id: 'play3', em: '🎮', title: '흑곰팡 3판 즐기기', goal: 3, unit: '판', coin: 15, get: function () { return WK.plays; } },
    { id: 'best1500', em: '⭐', title: '한 판에 1,500점 넘기기', goal: 1500, unit: '점', coin: 20, get: function () { return WK.best; } },
    { id: 'total6000', em: '💖', title: '이번 주 누적 6,000점', goal: 6000, unit: '점', coin: 30, get: function () { return WK.total; } },
    { id: 'lv3', em: '🎉', title: '한 판에서 Lv.3 도달', goal: 3, unit: 'Lv', coin: 25, get: function () { return WK.maxLv; } },
    { id: 'clear120', em: '🧩', title: '블록 120개 터뜨리기', goal: 120, unit: '개', coin: 20, get: function () { return WK.cleared; } }
  ];
  var WK = { key: '', week: '', plays: 0, best: 0, total: 0, maxLv: 0, cleared: 0, claimed: {}, saveTimer: null };
  function wkMonday(ds) {
    var d = parseYMD(ds); if (!d) d = new Date();
    d.setDate(d.getDate() - ((d.getDay() + 6) % 7));
    return ymd(d);
  }
  function wkKey() { return 'cd_wk76_' + safeRoomKey(S.code || 'room') + '_' + (S.me === 'b' ? 'b' : 'a'); }
  function wkEnsure() {
    var k = wkKey(), wk = wkMonday(todayStr());
    if (WK.key === k && WK.week === wk) return;
    WK.key = k; WK.week = wk;
    WK.plays = 0; WK.best = 0; WK.total = 0; WK.maxLv = 0; WK.cleared = 0; WK.claimed = {};
    var j = null;
    try { j = JSON.parse(localStorage.getItem(k) || 'null'); } catch (e) { j = null; }
    if (j && j.week === wk) {
      WK.plays = Math.max(0, Math.floor(j.plays || 0));
      WK.best = Math.max(0, Math.floor(j.best || 0));
      WK.total = Math.max(0, Math.floor(j.total || 0));
      WK.maxLv = Math.max(0, Math.floor(j.maxLv || 0));
      WK.cleared = Math.max(0, Math.floor(j.cleared || 0));
      WK.claimed = (j.claimed && typeof j.claimed === 'object') ? j.claimed : {};
    }
  }
  function wkSave() {
    if (!WK.key) return;
    try {
      localStorage.setItem(WK.key, JSON.stringify({
        week: WK.week, plays: WK.plays, best: WK.best, total: WK.total, maxLv: WK.maxLv, cleared: WK.cleared, claimed: WK.claimed
      }));
    } catch (e) {}
  }
  function wkScheduleSave() {
    if (WK.saveTimer) return;
    WK.saveTimer = setTimeout(function () { WK.saveTimer = null; wkSave(); }, 350);
  }
  function wkMission(id) {
    for (var i = 0; i < WK_MISSIONS.length; i++) if (WK_MISSIONS[i].id === id) return WK_MISSIONS[i];
    return null;
  }
  function wkDone(m) { return !!m && m.get() >= m.goal; }
  function wkClaimable() {
    return WK_MISSIONS.filter(function (m) { return wkDone(m) && !WK.claimed[m.id]; });
  }
  function wkAddCleared(n) {
    if (!G.on || !G.started) return;
    wkEnsure();
    if (!(n > 0)) return;
    WK.cleared = Math.min(9999, WK.cleared + Math.floor(n));
    wkScheduleSave();
  }
  function wkRecordRun(score, lv) {
    wkEnsure();
    var sc = Math.max(0, Math.floor(Number(score) || 0)), l = Math.max(0, Math.floor(Number(lv) || 0));
    WK.plays += 1;
    WK.total = Math.min(99999999, WK.total + sc);
    WK.best = Math.max(WK.best, sc);
    WK.maxLv = Math.max(WK.maxLv, l);
    wkSave();
    return wkClaimable().length;
  }
  function wkClaim(id) {
    wkEnsure();
    var m = wkMission(id);
    if (!m) return false;
    if (!wkDone(m)) { toast('아직 목표를 다 채우지 않았어요'); return false; }
    if (WK.claimed[id]) { toast('이미 받은 보상이에요'); return false; }
    WK.claimed[id] = true;
    wkSave();
    try { lotAddCoins(m.coin); } catch (e) {}
    toast('🪙 하트 코인 +' + m.coin + '개 · ' + m.title + ' 달성!');
    wkPaint();
    return true;
  }
  function wkClaimAll() {
    wkEnsure();
    var list = wkClaimable(), got = 0;
    if (!list.length) { toast('받을 보상이 없어요'); return 0; }
    list.forEach(function (m) { WK.claimed[m.id] = true; got += m.coin; });
    wkSave();
    try { lotAddCoins(got); } catch (e) {}
    toast('🎁 주간 미션 보상 🪙 하트 코인 +' + got + '개를 받았어요!');
    wkPaint();
    return got;
  }
  function wkRangeText() {
    var s = wkMonday(todayStr()), e = addDays(s, 6);
    var a = parseYMD(s), b = parseYMD(e);
    return (a.getMonth() + 1) + '/' + a.getDate() + ' ~ ' + (b.getMonth() + 1) + '/' + b.getDate();
  }
  function wkPaint() {
    if (typeof document === 'undefined') return;
    wkEnsure();
    var doneN = 0, clN = wkClaimable().length;
    WK_MISSIONS.forEach(function (m) { if (wkDone(m)) doneN++; });
    var cnt = document.getElementById('gameWeekCount');
    if (cnt) cnt.textContent = doneN + '/' + WK_MISSIONS.length;
    var bar = document.getElementById('gameWeekBar');
    if (bar) bar.style.width = Math.round(doneN / WK_MISSIONS.length * 100) + '%';
    var rw = document.getElementById('gameWeekReward');
    if (rw) { rw.hidden = clN === 0; rw.textContent = '🎁 ' + clN; }
    var btn = document.getElementById('gameWeekBtn');
    if (btn) btn.classList.toggle('has', clN > 0);
    var range = document.getElementById('weekRange');
    if (range) range.textContent = wkRangeText();
    var coins = document.getElementById('weekCoins');
    if (coins) { try { lotEnsure(); coins.textContent = '🪙 ' + fmtNum(LOT.coins) + ' 하트 코인'; } catch (e) {} }
    var host = document.getElementById('weekList');
    if (!host) return;
    host.textContent = '';
    WK_MISSIONS.forEach(function (m) {
      var cur = m.get(), done = wkDone(m), claimed = !!WK.claimed[m.id];
      var pct = Math.max(0, Math.min(100, Math.round(cur / m.goal * 100)));
      var row = el('div', 'wk-row' + (done ? ' done' : '') + (claimed ? ' claimed' : ''));
      row.setAttribute('data-wk', m.id);
      var top = el('div', 'wk-top');
      top.appendChild(el('span', 'wk-em', m.em));
      var tt = el('div', 'wk-tt');
      tt.appendChild(el('b', 'wk-title', m.title));
      tt.appendChild(el('span', 'wk-prog', fmtNum(Math.min(cur, m.goal)) + ' / ' + fmtNum(m.goal) + m.unit + ' · 🪙 ' + m.coin));
      top.appendChild(tt);
      var act = el('button', 'wk-btn' + (claimed ? ' claimed' : (done ? ' ready' : '')), claimed ? '✅ 받음' : (done ? '받기' : '진행 중'));
      act.type = 'button';
      act.setAttribute('data-wk-claim', m.id);
      if (!done || claimed) act.disabled = true;
      top.appendChild(act);
      row.appendChild(top);
      var pb = el('div', 'wk-bar');
      var pi = el('i');
      pi.style.width = pct + '%';
      pb.appendChild(pi);
      row.appendChild(pb);
      host.appendChild(row);
    });
  }
  function wkOpen() {
    var ov = document.getElementById('weekOv');
    if (!ov) return;
    wkPaint();
    ov.hidden = false;
    ov.setAttribute('aria-hidden', 'false');
  }
  function wkClose() {
    var ov = document.getElementById('weekOv');
    if (!ov) return;
    ov.hidden = true;
    ov.setAttribute('aria-hidden', 'true');
  }
  function wkBind() {
    var btn = document.getElementById('gameWeekBtn');
    if (btn) btn.addEventListener('click', wkOpen);
    var x = document.getElementById('weekClose');
    if (x) x.addEventListener('click', wkClose);
    var ok = document.getElementById('weekOk');
    if (ok) ok.addEventListener('click', wkClose);
    var list = document.getElementById('weekList');
    if (list) list.addEventListener('click', function (ev) {
      var t = ev.target;
      while (t && t !== list) {
        if (t.getAttribute && t.getAttribute('data-wk-claim')) { wkClaim(t.getAttribute('data-wk-claim')); return; }
        t = t.parentNode;
      }
    });
    var ov = document.getElementById('weekOv');
    if (ov) ov.addEventListener('click', function (ev) { if (ev.target === ov) wkClose(); });
  }
  function gTarget(lv) {
    if (lv <= G_LV_TARGETS.length) return G_LV_TARGETS[lv - 1];
    /* v69: Lv.13+ 는 점진적 2차 증가 — 20200 + 3000*d + 750*d*(d-1) (d = lv-12)
       목표 상승폭이 배율보다 빠르게 커져 고레벨에서 이동이 무한히 늘어나지 않는다 */
    var d = lv - G_LV_TARGETS.length;
    return G_LV_TARGETS[G_LV_TARGETS.length - 1] + 3000 * d + 750 * d * (d - 1);
  }
  function gMult(lv) {
    var n = Math.max(1, lv || G.lv || 1);
    if (n <= G_LV_MULT.length) return G_LV_MULT[n - 1];
    return Math.min(G_MULT_MAX, G_LV_MULT[G_LV_MULT.length - 1] + (n - G_LV_MULT.length) * 0.3);
  }
  /* ── v69: 최고점·최고 레벨 중간 자동 저장 ──
     · 예전에는 한 판이 끝나는 gEnd 에서만 DB에 저장했는데, 레벨업 보상 폭주로
       판이 끝나지 않거나 중간에 닫으면 기록이 남지 않았다.
     · gSaveBest() 는 지금 점수·레벨이 DB 최고 기록보다 크면 저장한다.
       · 호출: 레벨업(gLevelCheck) · 게임 닫기(closeGame) · 복권 갔다 오기(pauseGame)
               · 앱 숨김(visibilitychange hidden) · 페이지 이탈(pagehide) · 한 판 끝(gEnd)
       · 짧은 시간에 여러 번 불려도 debounce(700ms)로 묶고, 이미 보낸 값보다 클 때만 DB에 쓴다.
       · 점수는 Postgres integer 상한(2,147,483,647)을 넘지 않게 잘라 저장한다. */
  function gClampInt(n, min) {
    var v = Math.floor(Number(n));
    if (!isFinite(v)) v = min || 0;
    return Math.max(min || 0, Math.min(G_INT_MAX, v));
  }
  function gBestKeys() {
    return { score: S.me === 'b' ? 'score_b' : 'score_a', lv: S.me === 'b' ? 'level_b' : 'level_a' };
  }
  function gBestBaseline() {
    var keys = gBestKeys();
    G.bestBefore = gClampInt(S.room && S.room[keys.score], 0);
    G.bestLvBefore = gClampInt(S.room && S.room[keys.lv], 1) || 1;
    gBestSent = { code: S.code || '', score: 0, lv: 0 };
  }
  function gFlushBest() {
    if (gSaveTimer) { clearTimeout(gSaveTimer); gSaveTimer = null; }
    var upd = gSavePending;
    gSavePending = null;
    if (!upd || !S.code || !sb || typeof sb.from !== 'function') return;
    var code = S.code;
    sb.from('couple_rooms').update(upd).eq('room_code', code).then(function (r) {
      if (r && r.error && /level_[ab]/i.test(r.error.message || '')) {
        /* level 컬럼이 아직 없는 DB 에서도 점수는 저장 */
        var slim = {};
        if (upd.score_a != null) slim.score_a = upd.score_a;
        if (upd.score_b != null) slim.score_b = upd.score_b;
        if (slim.score_a != null || slim.score_b != null) {
          sb.from('couple_rooms').update(slim).eq('room_code', code).then(function () {}, function () {});
        }
      } else if (r && r.error) {
        toast('최고점 저장 실패: ' + r.error.message);
      }
    }, function () {});
  }
  function gSaveBest(immediate) {
    if (!S.code || !S.room) return false;
    var keys = gBestKeys();
    var curScore = gClampInt(G.score, 0), curLv = gClampInt(G.lv, 1);
    if (gBestSent.code !== S.code) gBestSent = { code: S.code, score: 0, lv: 0 };
    var baseScore = Math.max(gClampInt(S.room[keys.score], 0), gBestSent.score);
    var baseLv = Math.max(gClampInt(S.room[keys.lv], 1), gBestSent.lv);
    var gotScore = curScore > baseScore, gotLv = curLv > baseLv;
    if (!gotScore && !gotLv) return false;
    if (!gSavePending) gSavePending = {};
    if (gotScore) {
      gSavePending[keys.score] = curScore;
      gBestSent.score = curScore;
      S.room[keys.score] = curScore;
    }
    if (gotLv) {
      gSavePending[keys.lv] = curLv;
      gBestSent.lv = curLv;
      S.room[keys.lv] = curLv;
    }
    if (immediate) gFlushBest();
    else if (!gSaveTimer) gSaveTimer = setTimeout(gFlushBest, 700);
    return true;
  }
  /* ── 기본 블록 6종 일러스트 (v46) ──
     G.TYPES 와 1:1 — 0 토끼 · 1 흑곰 · 2 하트 · 3 딸기 · 4 별 · 5 리본.
     이모지 대신 bomb-bear/bomb-witch 와 같은 파스텔 SD 아이콘을 쓴다. */
  var G_TILE_V = '46';
  var G_TILE_SRC = G.TYPES.map(function (_, i) { return 'assets/tile-' + i + '.png?v=' + G_TILE_V; });
  /* 손가락으로 밀면(Swipe) 그 방향 옆 블록과 바로 자리를 바꾸는 거리 (px) */
  var G_SWIPE = 24;
  function gIdx(r, c) { return r * G.C + c; }
  function gRow(i) { return Math.floor(i / G.C); }
  function gCol(i) { return i % G.C; }
  function gAdjacent(a, b) {
    return (Math.abs(gRow(a) - gRow(b)) + Math.abs(gCol(a) - gCol(b))) === 1;
  }
  function gRandType() { return Math.floor(Math.random() * G.TYPES.length); }
  function gBuildCells() {
    var board = $('#gameBoard');
    if (!board) return;
    board.textContent = '';
    G.cells = [];
    for (var i = 0; i < G.N; i++) {
      var c = el('div', 'gb');
      c.setAttribute('data-i', String(i));
      /* 블록 무늬는 이모지 글자 대신 일러스트 한 장 — 슬라이드 애니메이션이
         이 span 을 통째로 움직이므로 안에 img 를 넣어 둔다 */
      var em = el('span', 'gb-em', '');
      var tile = document.createElement('img');
      tile.className = 'gb-tile';
      tile.alt = '';
      tile.setAttribute('aria-hidden', 'true');
      tile.draggable = false;
      tile.decoding = 'async';
      em.appendChild(tile);
      c.appendChild(em);
      /* 🖤 흑곰 · 🧙‍♀️ 마녀 폭탄용 일러스트 (필요할 때만 보인다) */
      var art = document.createElement('img');
      art.className = 'gb-art';
      art.alt = '';
      art.setAttribute('aria-hidden', 'true');
      art.draggable = false;
      c.appendChild(art);
      board.appendChild(c);
      G.cells.push(c);
    }
    if (!G.spec.length) gClearSpecs();
  }
  function gClearSpecs() {
    G.spec = new Array(G.N);
    for (var i = 0; i < G.N; i++) G.spec[i] = null;
  }
  function gPaint() {
    for (var i = 0; i < G.N; i++) {
      var c = G.cells[i];
      if (!c) continue;
      var em = c.firstChild;
      var t = G.grid[i];
      if (t == null) {
        c.classList.add('blank');
        c.classList.remove('sel');
      } else {
        var ti = em && em.firstChild;
        var src = G_TILE_SRC[t];
        if (ti && src && ti.getAttribute('src') !== src) ti.setAttribute('src', src);
        c.classList.remove('blank');
      }
      var sp = G.spec[i];
      var isBear = (sp === 'bear-r' || sp === 'bear-c');
      var isWitch = (sp === 'witch');
      c.classList.toggle('sp-bear', isBear);
      c.classList.toggle('sp-bear-r', sp === 'bear-r');
      c.classList.toggle('sp-bear-c', sp === 'bear-c');
      c.classList.toggle('sp-witch', isWitch);
      /* 폭탄은 이모지 대신 일러스트로 */
      var art = c.querySelector('.gb-art');
      if (art) {
        var src = isBear ? 'assets/bomb-bear.png' : (isWitch ? 'assets/bomb-witch.png' : '');
        if (src) {
          if (art.getAttribute('src') !== src) art.setAttribute('src', src);
          art.style.display = 'block';
        } else {
          art.style.display = 'none';
        }
      }
      if (em) em.style.display = (t == null || isBear || isWitch) ? 'none' : '';
    }
  }
  function gFormsMatchAt(i, t) {
    var r = gRow(i), c = gCol(i);
    if (c >= 2 && G.grid[i - 1] === t && G.grid[i - 2] === t) return true;
    if (r >= 2 && G.grid[i - G.C] === t && G.grid[i - G.C * 2] === t) return true;
    return false;
  }
  function gNewGrid() {
    for (var attempt = 0; attempt < 80; attempt++) {
      G.grid = new Array(G.N);
      gClearSpecs();
      for (var i = 0; i < G.N; i++) {
        var t, guard = 0;
        do { t = gRandType(); guard++; } while (guard < 26 && gFormsMatchAt(i, t));
        G.grid[i] = t;
      }
      if (!gFindMatches().length && gHasMove()) return true;
    }
    return false;
  }
  function gFindMatches() {
    var hit = {}, r, c, run, k;
    for (r = 0; r < G.R; r++) {
      run = 1;
      for (c = 1; c <= G.C; c++) {
        var same = c < G.C && G.grid[gIdx(r, c)] != null && G.grid[gIdx(r, c)] === G.grid[gIdx(r, c - 1)];
        if (same) run++;
        else {
          if (run >= 3) for (k = c - run; k < c; k++) hit[gIdx(r, k)] = true;
          run = 1;
        }
      }
    }
    for (c = 0; c < G.C; c++) {
      run = 1;
      for (r = 1; r <= G.R; r++) {
        var same2 = r < G.R && G.grid[gIdx(r, c)] != null && G.grid[gIdx(r, c)] === G.grid[gIdx(r - 1, c)];
        if (same2) run++;
        else {
          if (run >= 3) for (k = r - run; k < r; k++) hit[gIdx(k, c)] = true;
          run = 1;
        }
      }
    }
    return Object.keys(hit).map(Number);
  }
  function gSwapMakesMatch(a, b) {
    var t = G.grid[a]; G.grid[a] = G.grid[b]; G.grid[b] = t;
    var ok = gFindMatches().length > 0;
    t = G.grid[a]; G.grid[a] = G.grid[b]; G.grid[b] = t;
    return ok;
  }
  function gHasMove() {
    for (var r = 0; r < G.R; r++) {
      for (var c = 0; c < G.C; c++) {
        var i = gIdx(r, c);
        if (c + 1 < G.C && gSwapMakesMatch(i, i + 1)) return true;
        if (r + 1 < G.R && gSwapMakesMatch(i, i + G.C)) return true;
      }
    }
    return false;
  }
  function gCellAnim(i, cls, ms) {
    var c = G.cells[i];
    if (!c) return;
    c.classList.remove(cls);
    void c.offsetWidth;
    c.classList.add(cls);
    setTimeout(function () { c.classList.remove(cls); }, ms || 320);
  }
  /* 게임 판 위에 뜨는 글자 — +30 · COMBO x2! · 안내 문구가 겹겹이 떠오른다 */
  function sfxFloat(text, kind) {
    var host = $('#gameFloat');
    if (!host) return;
    var s = el('span', 'fl' + (kind ? ' fl-' + kind : ''), text);
    s.style.setProperty('--dx', ((Math.random() * 26) - 13).toFixed(0) + 'px');
    host.appendChild(s);
    setTimeout(function () { if (s.parentNode) s.parentNode.removeChild(s); }, 950);
    while (host.children.length > 4) host.removeChild(host.firstChild);
  }
  /* ── 블록이 실제로 옆 칸으로 미끄러지는 애니메이션 (FLIP식 translate) ──
     두 칸의 이모지만 상대 칸으로 옮겨 그린 뒤, 데이터를 바꾸고 transform 을 지우면
     화면에는 끊김 없이 자리가 바뀐 것처럼 보인다. */
  function gSlideMove(a, b, bounce) {
    var ca = G.cells[a], cb = G.cells[b];
    if (!ca || !cb) return Promise.resolve();
    var ra = ca.getBoundingClientRect(), rb = cb.getBoundingClientRect();
    var dx = rb.left - ra.left, dy = rb.top - ra.top;
    var dur = bounce ? 210 : 160;
    var ease = bounce ? 'cubic-bezier(.34,1.56,.64,1)' : 'cubic-bezier(.45,.05,.25,1)';
    var emA = ca.firstChild, emB = cb.firstChild;
    if (emA) {
      emA.style.transition = 'transform ' + dur + 'ms ' + ease;
      emA.style.transform = 'translate(' + dx + 'px,' + dy + 'px) scale(1.12)';
      emA.style.zIndex = '2';
    }
    if (emB) {
      emB.style.transition = 'transform ' + dur + 'ms ' + ease;
      emB.style.transform = 'translate(' + (-dx) + 'px,' + (-dy) + 'px) scale(.92)';
    }
    return new Promise(function (r) { setTimeout(r, dur); });
  }
  function gSlideReset(a, b) {
    [a, b].forEach(function (i) {
      var c = G.cells[i];
      var em = c && c.firstChild;
      if (!em) return;
      em.style.transition = 'none';
      em.style.transform = '';
      em.style.zIndex = '';
    });
  }
  function gSlideResetAll() {
    for (var i = 0; i < G.N; i++) gSlideReset(i, i);
  }
  /* ── 매치 순간 반짝임 파티클 + 퍼지는 링 ── */
  function gBurst(i, count) {
    var layer = $('#gameFx');
    var cell = G.cells[i];
    if (!layer || !cell) return;
    var lr = layer.getBoundingClientRect();
    var cr = cell.getBoundingClientRect();
    var cx = cr.left - lr.left + cr.width / 2;
    var cy = cr.top - lr.top + cr.height / 2;
    var glyphs = ['✨', '⭐', '💖', '🌟', '💫'];
    var ring = document.createElement('span');
    ring.className = 'fx-ring';
    ring.style.left = cx + 'px';
    ring.style.top = cy + 'px';
    layer.appendChild(ring);
    setTimeout(function () { if (ring.parentNode) ring.parentNode.removeChild(ring); }, 560);
    var n = count || 6;
    for (var k = 0; k < n; k++) {
      var p = document.createElement('span');
      p.className = 'fx-p';
      p.textContent = glyphs[(Math.random() * glyphs.length) | 0];
      var ang = (Math.PI * 2 * k / n) + Math.random() * 0.5;
      var dist = 24 + Math.random() * 34;
      p.style.left = cx + 'px';
      p.style.top = cy + 'px';
      p.style.fontSize = (9 + Math.random() * 6).toFixed(1) + 'px';
      p.style.setProperty('--tx', (Math.cos(ang) * dist).toFixed(1) + 'px');
      p.style.setProperty('--ty', (Math.sin(ang) * dist - 12).toFixed(1) + 'px');
      layer.appendChild(p);
      (function (node) {
        setTimeout(function () { if (node.parentNode) node.parentNode.removeChild(node); }, 620);
      })(p);
    }
  }
  function gHud() {
    var sc = $('#gameScore'), mv = $('#gameMoves'), lb = $('#gameMovesLb'), cb = $('#gameCombo');
    if (!sc) return;
    sc.textContent = fmtNum(G.score);
    if (G.mode === 'time') {
      var l = Math.max(0, G.left);
      mv.textContent = Math.floor(l / 60) + ':' + pad2(l % 60);
      lb.textContent = '남은 시간';
      mv.parentNode.classList.toggle('hot', l <= 10);
    } else {
      mv.textContent = String(Math.max(0, G.moves));
      lb.textContent = '남은 수';
      mv.parentNode.classList.toggle('hot', G.moves <= 5);
    }
    cb.textContent = 'x' + Math.max(1, G.combo);
    /* Lv. 배지 · 배율 · 다음 레벨까지 게이지 */
    var lvEl = $('#gameLv'), multEl = $('#gameMult'), bar = $('#gameLvBar'), nextEl = $('#gameLvNext');
    if (lvEl) lvEl.textContent = 'Lv.' + G.lv;
    var mult = gMult();
    if (multEl) multEl.textContent = '×' + mult.toFixed(1);
    var prev = G.lv <= 1 ? 0 : gTarget(G.lv - 1);
    var goal = gTarget(G.lv);
    var pct = goal > prev ? Math.round(((G.score - prev) / (goal - prev)) * 100) : 0;
    if (bar) bar.style.width = Math.max(0, Math.min(100, pct)) + '%';
    if (nextEl) nextEl.textContent = fmtNum(Math.max(0, goal - G.score)) + '점 더!';
  }
  function gBestLine() {
    var a = Number((S.room && S.room.score_a) || 0), b = Number((S.room && S.room.score_b) || 0);
    if (!a && !b) return '아직 기록이 없어요 · 첫 판의 주인공이 되어봐요!';
    var la = Number((S.room && S.room.level_a) || 1), lb = Number((S.room && S.room.level_b) || 1);
    return '최고점 ' + emojiOf('a') + ' ' + nameOf('a') + ' Lv.' + la + ' · ' + fmtNum(a) + '점  |  ' +
      emojiOf('b') + ' ' + nameOf('b') + ' Lv.' + lb + ' · ' + fmtNum(b) + '점';
  }
  function gBoardRows(withMe) {
    var wrap = document.createDocumentFragment();
    var a = Number((S.room && S.room.score_a) || 0), b = Number((S.room && S.room.score_b) || 0);
    var la = Number((S.room && S.room.level_a) || 1), lb = Number((S.room && S.room.level_b) || 1);
    var win = a === b ? null : (a > b ? 'a' : 'b');
    [['a', a, la], ['b', b, lb]].forEach(function (pair) {
      var side = pair[0], pt = pair[1], lv = pair[2];
      var row = el('div', 'go-row' + (win === side && pt > 0 ? ' win' : '') + (withMe && side === S.me ? ' me' : ''));
      row.appendChild(el('span', 'go-em', emojiOf(side)));
      row.appendChild(el('span', 'go-nm', nameOf(side) + (withMe && side === S.me ? ' (나)' : '')));
      row.appendChild(el('span', 'go-pt', 'Lv.' + lv + ' · ' + fmtNum(pt) + '점' + (win === side && pt > 0 ? ' 🏆' : '')));
      wrap.appendChild(row);
    });
    return wrap;
  }
  function renderGameCard() {
    var host = $('#gameCard');
    if (!host) return;
    host.textContent = '';
    var btn = el('button', 'mini-card game');
    btn.type = 'button';
    btn.addEventListener('click', openGame);
    /* v46 — 검은 🎮 이모지 대신 게임 전용 일러스트 아이콘 */
    var ic = document.createElement('img');
    ic.className = 'mc-em mc-art';
    ic.src = 'assets/pang-icon.png?v=46';
    ic.alt = '';
    ic.setAttribute('aria-hidden', 'true');
    ic.draggable = false;
    btn.appendChild(ic);
    var tx = el('span', 'mc-tx');
    tx.appendChild(el('b', null, '토끼와 흑곰 팡!'));
    tx.appendChild(el('span', null, '흑곰팡 3매치 퍼즐 · 🎲 커플 부루마불 여행 보드'));
    var vs = el('span', 'mc-versus');
    var a = Number((S.room && S.room.score_a) || 0), b = Number((S.room && S.room.score_b) || 0);
    var la = Number((S.room && S.room.level_a) || 1), lb = Number((S.room && S.room.level_b) || 1);
    if (!a && !b) {
      vs.appendChild(el('span', 'w', '🏆 첫 기록의 주인공을 노려봐요'));
    } else {
      var lead = a === b ? null : (a > b ? 'a' : 'b');
      if (lead) {
        vs.appendChild(el('span', null, '🏆 1등: '));
        vs.appendChild(el('b', null, nameOf(lead) + ' (Lv.' + (lead === 'a' ? la : lb) + ' · ' + fmtNum(lead === 'a' ? a : b) + '점)'));
        var other = lead === 'a' ? 'b' : 'a';
        vs.appendChild(el('span', null, ' vs ' + nameOf(other) + ' (Lv.' + (other === 'a' ? la : lb) + ' · ' + fmtNum(other === 'a' ? a : b) + '점)'));
      } else {
        vs.appendChild(el('span', 'w', '🤝 동점! ' + fmtNum(a) + '점으로 팽팽해요'));
      }
    }
    tx.appendChild(vs);
    /* v52 — 이 폰에 모은 하트 코인과 남은 복권 (복권·상점으로 이어지는 입구) */
    if (S.code) {
      tx.appendChild(el('span', 'mc-coin', '🪙 ' + fmtNum(LOT.coins) + ' 하트 코인 · 🎟️ 복권 ' + lotTickets() + '장'));
    }
    btn.appendChild(tx);
    btn.appendChild(el('span', 'mc-go', '놀기'));
    host.appendChild(btn);
  }
  function renderAnalyzeCard() {
    var host = $('#analyzeCard');
    if (!host) return;
    host.textContent = '';
    var btn = el('button', 'mini-card talk');
    btn.type = 'button';
    btn.addEventListener('click', openTalkReport);
    btn.appendChild(el('span', 'mc-em', '⚖️'));
    var tx = el('span', 'mc-tx');
    tx.appendChild(el('b', null, 'AI 톡 분석 · 사랑의 판결'));
    tx.appendChild(el('span', null, '최근 톡 ' + fmtNum(Math.min(200, S.msgs.length)) + '개로 보는 오늘의 온도·다정왕'));
    btn.appendChild(tx);
    btn.appendChild(el('span', 'mc-go', '분석'));
    host.appendChild(btn);
  }

  function openGame() {
    var ov = $('#gameOv');
    if (!ov) return;
    if (!G.cells.length) gBuildCells();
    G.on = true;
    G.started = false;
    G.paused = false;
    G.busy = false;
    G.score = 0; G.moves = G_START_MOVES; G.left = 60; G.combo = 0; G.sel = -1; G.down = -1; G.swiped = false;
    G.lv = 1; G.lastSwap = -1;
    if (G.timer) { clearInterval(G.timer); G.timer = null; }
    gSlideResetAll();
    gNewGrid();
    gPaint();
    $('#gameStart').hidden = false;
    $('#gameOver').hidden = true;
    $('#gameBest').textContent = gBestLine();
    $('#gameScore').textContent = '0';
    updateSndBtns();
    gHud();
    renderQuickBar();
    if (S.code) lotSync();          /* 전환 바의 🪙 코인을 지금 값으로 */
    try { wkEnsure(); wkPaint(); } catch (e) {}   /* v76 — 주간 목표 미션 진행도 */
    ov.hidden = false;
    ov.setAttribute('aria-hidden', 'false');
  }
  function closeGame() {
    if (G.started) gSaveBest(true);   /* v69: 판을 닫아도 중간 최고점을 남긴다 */
    G.on = false; G.started = false; G.paused = false; G.busy = false; G.sel = -1; G.down = -1;
    renderQuickBar();
    if (G.timer) { clearInterval(G.timer); G.timer = null; }
    try { sndEnsureBgm(); } catch (e) {}   /* 게임 화면을 벗어나면 배경음은 바로 멈춘다 (v67: 화면에 맞는 BGM 만) */
    gSlideResetAll();
    var ov = $('#gameOv');
    if (!ov) return;
    ov.hidden = true;
    ov.setAttribute('aria-hidden', 'true');
    renderGameCard();
  }
  function gStart(mode) {
    G.mode = mode === 'time' ? 'time' : 'moves';
    G.score = 0; G.moves = G_START_MOVES; G.left = 60; G.combo = 0; G.sel = -1; G.down = -1; G.swiped = false;
    G.lv = 1; G.lastSwap = -1;
    G.busy = false; G.started = true; G.paused = false;
    gBestBaseline();                  /* v69: 이번 판 시작 시점의 최고 기록을 따로 기억 */
    if (G.timer) { clearInterval(G.timer); G.timer = null; }
    gSlideResetAll();
    gNewGrid();
    gPaint();
    $('#gameStart').hidden = true;
    $('#gameOver').hidden = true;
    updateSndBtns();
    sndUnlock();                   /* 이 터치가 iOS 오디오 잠금을 푸는 순간 */
    try { sndEnsureBgm(); } catch (e) {}
    gHud();
    renderQuickBar();
    gTimeTimerStart();
  }
  /* ⚡60초 타임어택 시계 — 복권 화면에 다녀오면 멈췄던 자리에서 다시 건다 */
  function gTimeTimerStart() {
    if (G.timer) { clearInterval(G.timer); G.timer = null; }
    if (G.mode !== 'time') return;
    G.timer = setInterval(function () {
      if (!G.on || !G.started) return;
      G.left--;
      if (G.left <= 0) { G.left = 0; gHud(); gEnd(); return; }
      gHud();
    }, 1000);
  }
  /* 🎟️ 복권 화면으로 잠깐 비켜 줄 때 — 판·점수·남은 수는 그대로 두고 소리와 시계만 멈춘다 */
  function pauseGame() {
    if (!G.on) return;
    gSaveBest(true);                  /* v69: 복권 화면으로 잠깐 비킬 때도 중간 기록 저장 */
    if (G.timer) { clearInterval(G.timer); G.timer = null; }
    G.paused = true;
    try { sndEnsureBgm(); } catch (e) {}
    var ov = $('#gameOv');
    if (ov) { ov.hidden = true; ov.setAttribute('aria-hidden', 'true'); }
    renderQuickBar();
  }
  /* 돌아왔을 때 — 새 판을 깔지 않고 하던 판을 그대로 이어 준다 */
  function reopenGame() {
    var ov = $('#gameOv');
    if (!ov) return;
    if (!G.on) { openGame(); return; }
    G.paused = false;
    ov.hidden = false;
    ov.setAttribute('aria-hidden', 'false');
    updateSndBtns();
    gHud();
    renderQuickBar();
    try { sndUnlock(); sndEnsureBgm(); } catch (e) {}
    if (G.mode === 'time' && G.started) gTimeTimerStart();
  }
  function gSetSel(i) {
    G.sel = i;
    for (var k = 0; k < G.N; k++) G.cells[k] && G.cells[k].classList.toggle('sel', k === i);
    if (i >= 0) {
      var c = G.cells[i];
      if (c) { c.classList.remove('swap'); void c.offsetWidth; c.classList.add('swap'); }
    }
  }
  function gClearSel() {
    G.sel = -1;
    for (var k = 0; k < G.N; k++) G.cells[k] && G.cells[k].classList.remove('sel');
  }
  function gIdxFromPoint(x, y) {
    var node = document.elementFromPoint(x, y);
    while (node && node !== document.body) {
      if (node.classList && node.classList.contains('gb')) return Number(node.getAttribute('data-i'));
      node = node.parentNode;
    }
    return -1;
  }
  /* 시작 칸 + 밀린 방향(20~30px)으로 갈 칸을 정한다. 판 밖이면 -1 */
  function gSwipeTarget(from, dx, dy) {
    if (from < 0 || from >= G.N) return -1;
    if (Math.abs(dx) < G_SWIPE && Math.abs(dy) < G_SWIPE) return -1;
    if (Math.abs(dx) >= Math.abs(dy)) {
      var c = gCol(from) + (dx > 0 ? 1 : -1);
      if (c < 0 || c >= G.C) return -1;
      return gIdx(gRow(from), c);
    }
    var r = gRow(from) + (dy > 0 ? 1 : -1);
    if (r < 0 || r >= G.R) return -1;
    return gIdx(r, gCol(from));
  }
  function gCollapse() {
    for (var c = 0; c < G.C; c++) {
      var write = G.R - 1;
      for (var r = G.R - 1; r >= 0; r--) {
        var i = gIdx(r, c);
        if (G.grid[i] != null) {
          if (write !== r) {
            G.grid[gIdx(write, c)] = G.grid[i];
            G.spec[gIdx(write, c)] = G.spec[i];
            G.grid[i] = null;
            G.spec[i] = null;
          }
          write--;
        }
      }
      for (var r2 = write; r2 >= 0; r2--) {
        G.grid[gIdx(r2, c)] = gRandType();
        G.spec[gIdx(r2, c)] = null;
      }
    }
  }
  /* ── 매치 묶음(가로·세로 줄) — 특수 블록을 만들 위치를 찾는 데 쓴다 ── */
  function gMatchGroups() {
    var groups = [], r, c, run, k, cells;
    for (r = 0; r < G.R; r++) {
      run = 1;
      for (c = 1; c <= G.C; c++) {
        var same = c < G.C && G.grid[gIdx(r, c)] != null && G.grid[gIdx(r, c)] === G.grid[gIdx(r, c - 1)];
        if (same) run++;
        else {
          if (run >= 3) {
            cells = [];
            for (k = c - run; k < c; k++) cells.push(gIdx(r, k));
            groups.push({ cells: cells, dir: 'h' });
          }
          run = 1;
        }
      }
    }
    for (c = 0; c < G.C; c++) {
      run = 1;
      for (r = 1; r <= G.R; r++) {
        var same2 = r < G.R && G.grid[gIdx(r, c)] != null && G.grid[gIdx(r, c)] === G.grid[gIdx(r - 1, c)];
        if (same2) run++;
        else {
          if (run >= 3) {
            cells = [];
            for (k = r - run; k < r; k++) cells.push(gIdx(k, c));
            groups.push({ cells: cells, dir: 'v' });
          }
          run = 1;
        }
      }
    }
    return groups;
  }
  /* 4개 → 🖤 흑곰 폭탄(한 줄) · 5개 또는 ㄱ·ㄴ자(T/L) → 🧙‍♀️ 토끼마녀 폭탄 */
  function gPlanSpecials() {
    var groups = gMatchGroups();
    var inH = {}, inV = {};
    groups.forEach(function (gp) {
      gp.cells.forEach(function (i) { if (gp.dir === 'h') inH[i] = true; else inV[i] = true; });
    });
    var out = [], used = {};
    groups.forEach(function (gp) {
      gp.cells.forEach(function (i) {
        if (used[i] || !(inH[i] && inV[i])) return;
        used[i] = true;
        out.push({ i: i, kind: 'witch' });
      });
    });
    groups.forEach(function (gp) {
      if (gp.cells.length < 4) return;
      var pivot = -1;
      if (G.lastSwap >= 0 && gp.cells.indexOf(G.lastSwap) >= 0) pivot = G.lastSwap;
      if (pivot < 0) pivot = gp.cells[Math.floor(gp.cells.length / 2)];
      if (used[pivot]) return;
      used[pivot] = true;
      out.push({ i: pivot, kind: gp.cells.length >= 5 ? 'witch' : (gp.dir === 'h' ? 'bear-r' : 'bear-c') });
    });
    return out;
  }
  /* 터지는 칸에 특수 블록이 있으면 줄·3x3 까지 함께 터뜨린다 */
  /* 터지는 칸에 폭탄이 있으면 그 범위까지 함께 터뜨린다 (연쇄 폭발 포함)
     · bear-r / bear-c : 🖤 흑곰 폭탄 — 가로/세로 한 줄 통째로
     · witch            : 🧙‍♀️ 토끼마녀 폭탄 — 3x3 + 같은 종류 블록 전체 */
  function gExpandClears(seed) {
    var set = {}, queue = [], detonated = 0, bears = 0, witches = 0;
    seed.forEach(function (i) {
      if (!set[i]) { set[i] = true; queue.push(i); }
    });
    var guard = 0;
    while (queue.length && guard++ < 800) {
      var i = queue.shift();
      var sp = G.spec[i];
      if (!sp) continue;
      G.spec[i] = null;
      detonated++;
      var add = [];
      if (sp === 'bear-r' || sp === 'row') {
        bears++;
        for (var c = 0; c < G.C; c++) add.push(gIdx(gRow(i), c));
      } else if (sp === 'bear-c' || sp === 'col') {
        bears++;
        for (var r = 0; r < G.R; r++) add.push(gIdx(r, gCol(i)));
      } else if (sp === 'witch' || sp === 'star') {
        witches++;
        for (var dr = -1; dr <= 1; dr++) {
          for (var dc = -1; dc <= 1; dc++) {
            var rr = gRow(i) + dr, cc = gCol(i) + dc;
            if (rr >= 0 && rr < G.R && cc >= 0 && cc < G.C) add.push(gIdx(rr, cc));
          }
        }
        /* 같은 종류 블록 전체도 마법으로 소탕 */
        var selfType = G.grid[i];
        if (selfType != null) {
          for (var j0 = 0; j0 < G.N; j0++) if (G.grid[j0] === selfType) add.push(j0);
        }
      }
      add.forEach(function (j) {
        if (G.grid[j] == null) return;
        if (!set[j]) { set[j] = true; queue.push(j); }
      });
    }
    return { cells: Object.keys(set).map(Number), detonated: detonated, bears: bears, witches: witches };
  }
  /* 화면 흔들림 · 🧙‍♀️ 마녀 대폭발 배너 */
  function gShakeFx(strong) {
    var stage = document.querySelector('.game-stage');
    if (!stage) return;
    stage.classList.remove('shake', 'shake-strong');
    void stage.offsetWidth;
    stage.classList.add(strong ? 'shake-strong' : 'shake');
    setTimeout(function () { stage.classList.remove('shake', 'shake-strong'); }, 560);
  }
  function gWitchFx(n) {
    var stage = document.querySelector('.game-stage');
    if (stage) {
      var b = el('div', 'witch-banner');
      b.appendChild(el('span', 'wb-em', '🧙‍♀️'));
      b.appendChild(el('b', null, '마녀 대폭발!'));
      if (n > 1) b.appendChild(el('span', 'wb-sub', '×' + n + ' 연쇄'));
      stage.appendChild(b);
      setTimeout(function () { if (b.parentNode) b.parentNode.removeChild(b); }, 1500);
    }
    sfxFloat('🧙‍♀️ 마녀 대폭발!', 'combo');
    gShakeFx(true);
    for (var i = 0; i < G.N; i += 3) gBurst(i, 3);
  }
  /* 폭탄 발동 — 한 줄 / 3x3 + 같은 종류 소탕 · 대량 점수 · 연쇄 폭발 */
  async function gDetonate(seeds) {
    if (!G.on) return;
    try {
      G.combo++;
      G.lastSwap = -1;
      var ex = gExpandClears(seeds);
      var cleared = ex.cells.filter(function (i) { return G.grid[i] != null; });
      var mult = gMult();
      var gain = Math.round((cleared.length * 12 + ex.bears * 40 + ex.witches * 90) * (1 + (G.combo - 1) * 0.4) * mult);
      G.score += gain;
      try { wkAddCleared(cleared.length); } catch (e) {}   /* v76 — 주간 미션: 블록 터뜨린 개수 */
      sfxFloat('+' + gain, 'score');
      if (ex.witches) gWitchFx(ex.witches);
      else { sfxSpecial(); sfxFloat('🖤 흑곰 폭탄!', 'pop'); }
      sfxMatch(G.combo);
      gHud();
      cleared.forEach(function (i) { gCellAnim(i, 'pop', 300); gBurst(i, 6); });
      await waitMs(240);
      cleared.forEach(function (i) { G.grid[i] = null; G.spec[i] = null; });
      gPaint();
      await waitMs(60);
      gCollapse();
      gPaint();
      for (var i2 = 0; i2 < G.N; i2++) if (G.grid[i2] != null) gCellAnim(i2, 'drop', 240);
      await waitMs(180);
      await gLevelCheck();
      if (!G.on) return;
      await gResolve();
      if (!G.on) return;
      G.combo = 0;
      G.lastSwap = -1;
      gHud();
    } finally {
      G.busy = false;   /* v69: 어떤 예외가 나도 보드가 영구히 잠기지 않게 */
    }
  }
  /* 폭탄을 두 번 톡(더블 탭) 하면 바로 발동 */
  async function gBombTap(i) {
    if (G.busy || !G.started || !G.on) return;
    if (!G.spec[i]) return;
    G.busy = true;
    try {
      if (G.mode === 'moves') { G.moves = Math.max(0, G.moves - 1); gHud(); }
      await gDetonate([i]);
      if (!G.on) return;
      G.busy = true;                   /* gDetonate 의 finally 가 풀어 준 잠금을 이어 잡는다 */
      if (!gHasMove()) await gShuffle();
      if (!G.on) return;
      if (G.mode === 'moves' && G.moves <= 0) gEnd();
    } finally {
      G.busy = false;
    }
  }
  /* ══════════════ 🪙 v52: 상점 아이템을 판에서 1탭 사용 ══════════════ */
  /* 흑곰 폭탄은 「그 줄에 같은 블록이 제일 많은 칸」, 토끼마녀 폭탄은 「제일 많은 종류의
     가운데 칸」에 놓아 한 번에 최대한 터지게 한다. */
  function gBombPlan(kind) {
    var i, k, t, bestI = -1, bestN = -1, bestDir = 'bear-r';
    if (kind === 'witch') {
      var counts = [0, 0, 0, 0, 0, 0];
      for (i = 0; i < G.N; i++) { t = G.grid[i]; if (t != null && counts[t] != null) counts[t]++; }
      var want = -1, wantN = -1;
      for (t = 0; t < counts.length; t++) if (counts[t] > wantN) { wantN = counts[t]; want = t; }
      var cand = [];
      for (i = 0; i < G.N; i++) if (G.grid[i] === want) cand.push(i);
      if (!cand.length) return null;
      cand.sort(function (a, b) {
        return (Math.abs(gRow(a) - 3) + Math.abs(gCol(a) - 3)) - (Math.abs(gRow(b) - 3) + Math.abs(gCol(b) - 3));
      });
      return { i: cand[0], dir: 'witch' };
    }
    for (i = 0; i < G.N; i++) {
      t = G.grid[i];
      if (t == null) continue;
      var rc = 0, cc = 0;
      for (k = 0; k < G.C; k++) if (G.grid[gIdx(gRow(i), k)] === t) rc++;
      for (k = 0; k < G.R; k++) if (G.grid[gIdx(k, gCol(i))] === t) cc++;
      if (rc > bestN) { bestN = rc; bestI = i; bestDir = 'bear-r'; }
      if (cc > bestN) { bestN = cc; bestI = i; bestDir = 'bear-c'; }
    }
    if (bestI < 0) return null;
    return { i: bestI, dir: bestDir };
  }
  async function gUseItem(kind) {
    lotEnsure();
    if (!G.on) return;
    if (!G.started) { toast('🎮 게임을 시작하면 아이템을 쓸 수 있어요'); return; }
    if (G.busy) return;
    if (!LOT.inv[kind]) { toast('🪙 상점에서 아이템을 먼저 사 주세요'); openLot(true); return; }
    if (kind === 'moves') {
      lotTakeItem('moves');
      if (G.mode === 'time') { G.left += 5; sfxFloat('⏱️ 시간 +5초!', 'combo'); }
      else { G.moves += 3; sfxFloat('⏱️ 이동 +3회!', 'combo'); }
      sfxItem();
      gHud();
      return;
    }
    var plan = gBombPlan(kind);
    if (!plan) { toast('놓을 자리가 없어요'); return; }
    lotTakeItem(kind);
    G.busy = true;
    try {
      G.spec[plan.i] = plan.dir;
      gPaint();
      gCellAnim(plan.i, 'made', 360);
      sfxItem();
      sfxFloat(kind === 'witch' ? '🧙‍♀️ 토끼마녀 폭탄 투하!' : '🖤 흑곰 폭탄 투하!', 'pop');
      await waitMs(260);
      if (!G.on) return;
      await gDetonate([plan.i]);
      if (!G.on) return;
      G.busy = true;                 /* gDetonate 의 finally 가 풀어 준 잠금을 이어 잡는다 */
      if (!gHasMove()) await gShuffle();
      if (!G.on) return;
      if (G.mode === 'moves' && G.moves <= 0) gEnd();
    } finally {
      G.busy = false;
    }
  }

  async function gResolve() {
    var m = gFindMatches();
    var guard = 0;
    while (m.length && guard++ < 40) {     /* v69: 안전 반복 상한 — 어떤 판에서도 무한 루프 없음 */
      if (!G.on) return;
      G.combo++;
      /* ① 터질 칸 계산 — 4개·ㄱ자 매치는 특수 블록을 남기고, 특수 블록이 섞이면 줄·3x3 으로 번진다 */
      var specials = gPlanSpecials();
      var keep = {};
      specials.forEach(function (s) { keep[s.i] = true; });
      var ex = gExpandClears(m);
      var cleared = ex.cells.filter(function (i) { return !keep[i] && G.grid[i] != null; });
      if (!cleared.length) {
        /* v69: 3×3·4×4 처럼 교차 칸이 매치를 전부 덮어 터질 칸이 없으면
           폭탄을 만들지 않고 매치 전체를 통째로 터뜨린다 (무한 루프 방지) */
        specials = [];
        keep = {};
        cleared = ex.cells.filter(function (i) { return G.grid[i] != null; });
      }
      var mult = gMult();
      var gain = Math.round((cleared.length * 10 + ex.bears * 40 + ex.witches * 90) * (1 + (G.combo - 1) * 0.5) * mult);
      G.score += gain;
      try { wkAddCleared(cleared.length); } catch (e) {}   /* v76 — 주간 미션: 블록 터뜨린 개수 */
      sfxFloat('+' + gain, 'score');
      if (G.combo > 1) sfxFloat('COMBO x' + G.combo + (mult > 1 ? ' ×' + mult.toFixed(1) : '') + '!', 'combo');
      else if (mult > 1) sfxFloat('Lv.' + G.lv + ' ×' + mult.toFixed(1), 'pop');
      else sfxFloat('팡!', 'pop');
      if (ex.witches) { gWitchFx(ex.witches); sfxWitch(); }
      else if (ex.bears) { sfxSpecial(); sfxFloat('🖤 흑곰 폭탄!', 'pop'); }
      sfxMatch(G.combo);
      gHud();
      cleared.forEach(function (i) { gCellAnim(i, 'pop', 300); gBurst(i, G.combo > 1 ? 7 : 5); });
      await waitMs(215);
      cleared.forEach(function (i) { G.grid[i] = null; G.spec[i] = null; });
      /* ② 새 폭탄을 그 자리에 남긴다 */
      specials.forEach(function (s) {
        if (G.grid[s.i] == null) G.grid[s.i] = gRandType();
        G.spec[s.i] = s.kind;
        gCellAnim(s.i, 'made', 340);
      });
      if (specials.length) {
        var witchMade = specials.some(function (s) { return s.kind === 'witch'; });
        sfxFloat(witchMade ? '🧙‍♀️ 토끼마녀 폭탄 탄생!' : '🖤 흑곰 폭탄 탄생!', 'pop');
      }
      gPaint();
      await waitMs(60);
      gCollapse();
      gPaint();
      for (var i2 = 0; i2 < G.N; i2++) if (G.grid[i2] != null) gCellAnim(i2, 'drop', 240);
      await waitMs(180);
      await gLevelCheck();          /* ③ 목표 점수를 넘으면 LEVEL UP */
      if (!G.on) return;
      m = gFindMatches();
    }
    if (m.length && G.on) {
      /* v69: 상한에 닿아도 터지지 않은 매치를 남기지 않는다 (보드 정리) */
      var rest = m.filter(function (i) { return G.grid[i] != null; });
      rest.forEach(function (i) { G.grid[i] = null; G.spec[i] = null; });
      gPaint();
      gCollapse();
      gPaint();
    }
    G.combo = 0;
    G.lastSwap = -1;
    gHud();
  }
  /* 레벨 목표 점수(gTarget)를 넘으면 레벨업 — 이동 리필 + 배율 상승 */
  async function gLevelCheck() {
    var guard = 0;
    while (G.on && G.score >= gTarget(G.lv) && guard++ < 6) {
      G.lv++;
      /* v69: Lv.2 +7 · Lv.3 +6 · Lv.4~12 +5 · Lv.13+ 부터는 3레벨마다 +5 (Lv.13,16,19…) */
      var bonus;
      if (G.lv <= 12) bonus = Math.max(5, 8 - G.lv + 1);
      else bonus = ((G.lv - 13) % 3 === 0) ? 5 : 0;
      var label;
      if (G.mode === 'time') {
        if (bonus > 0) { G.left += 15; label = '시간 +15초'; }
        else label = '고레벨 구간 · 보너스 없음';
      } else {
        G.moves += bonus;
        label = bonus > 0 ? '이동 +' + bonus + '회' : '고레벨 구간 · 보너스 없음';
      }
      gHud();
      gSaveBest(false);              /* v69: 레벨업 때도 중간 최고점 저장 (debounce) */
      sfxLevelUp(G.lv);
      gLevelUpFx(G.lv, label);
      await waitMs(350);
    }
  }
  function gLevelUpFx(lv, label) {
    var stage = document.querySelector('.game-stage');
    if (!stage) return;
    var d = el('div', 'lvup');
    d.appendChild(el('span', 'lv-em', '🎉'));
    d.appendChild(el('b', null, 'LEVEL UP!'));
    d.appendChild(el('span', 'lv-sub', 'Lv.' + lv + ' · ' + label + ' · 점수 ×' + gMult(lv).toFixed(1)));
    stage.appendChild(d);
    sfxFloat('🎉 LEVEL UP! Lv.' + lv, 'combo');
    for (var i = 0; i < G.N; i += 6) gBurst(i, 4);
    setTimeout(function () { if (d.parentNode) d.parentNode.removeChild(d); }, 1400);
  }
  async function gShuffle() {
    sfxFloat('🔀 막혀서 섞는 중…', 'hint');
    for (var i = 0; i < G.N; i++) gCellAnim(i, 'drop', 260);
    await waitMs(210);
    if (!G.on) return;
    gNewGrid();
    gPaint();
    await waitMs(160);
  }
  async function gDoSwap(a, b) {
    if (G.busy || !G.started || !G.on) return;
    if (G.grid[a] == null || G.grid[b] == null) return;
    if (!gAdjacent(a, b)) return;
    G.busy = true;
    try {
      gClearSel();
      G.lastSwap = b;               /* 방금 옮긴 칸 — 4개·5개 매치의 특수 블록이 여기에 생긴다 */
      sfxSwap();
      /* ① 선택한 블록이 살짝 커지며 옆 칸으로 미끄러진다 */
      await gSlideMove(a, b);
      if (!G.on) { gSlideReset(a, b); return; }
      /* ② 미끄러진 그림이 곰 데이터가 되어 자리를 바꾼다 (폭탄도 함께 따라간다) */
      var t = G.grid[a]; G.grid[a] = G.grid[b]; G.grid[b] = t;
      var ts = G.spec[a]; G.spec[a] = G.spec[b]; G.spec[b] = ts;
      gSlideReset(a, b);
      gPaint();
      /* ③ 폭탄을 다른 칸과 바꾸면 바로 발동 — 🖤 한 줄 / 🧙‍♀️ 3x3+같은 종류 */
      var bombs = [];
      if (G.spec[a]) bombs.push(a);
      if (G.spec[b]) bombs.push(b);
      if (bombs.length) {
        if (G.mode === 'moves') { G.moves = Math.max(0, G.moves - 1); gHud(); }
        await gDetonate(bombs);
        if (!G.on) return;
        G.busy = true;               /* gDetonate 의 finally 가 풀어 준 잠금을 이어 잡는다 */
        if (!gHasMove()) await gShuffle();
        if (!G.on) return;
        if (G.mode === 'moves' && G.moves <= 0) gEnd();
        return;
      }
      if (!gFindMatches().length) {
        /* ③ 안 터지는 교체 — 「뾱」 소리와 함께 튕기며 제자리로 */
        sfxBounce();
        sfxFloat('😅 여긴 안 터져요', 'hint');
        gCellAnim(a, 'bad', 300); gCellAnim(b, 'bad', 300);
        await waitMs(110);
        await gSlideMove(a, b, true);
        t = G.grid[a]; G.grid[a] = G.grid[b]; G.grid[b] = t;
        gSlideReset(a, b);
        gPaint();
        await waitMs(90);
        return;
      }
      if (G.mode === 'moves') { G.moves = Math.max(0, G.moves - 1); gHud(); }
      await gResolve();
      if (!G.on) return;
      if (!gHasMove()) await gShuffle();
      if (!G.on) return;
      if (G.mode === 'moves' && G.moves <= 0) gEnd();
    } finally {
      G.busy = false;   /* v69: 어떤 예외가 나도 보드가 영구히 잠기지 않게 */
    }
  }
  async function gEnd() {
    if (!G.started) return;
    G.started = false;
    G.busy = true;
    if (G.timer) { clearInterval(G.timer); G.timer = null; }
    bgmStop(true);
    var key = S.me === 'b' ? 'score_b' : 'score_a';
    var lvKey = S.me === 'b' ? 'level_b' : 'level_a';
    /* v69: 이번 판을 시작할 때의 최고 기록과 비교 (중간 자동 저장이 S.room 을 먼저 올려도 신기록 판정 유지) */
    var before = G.bestBefore != null ? G.bestBefore : gClampInt(S.room && S.room[key], 0);
    var beforeLv = G.bestLvBefore != null ? G.bestLvBefore : (gClampInt(S.room && S.room[lvKey], 1) || 1);
    var isNew = G.score > before;
    var lvNew = G.lv > beforeLv;
    sfxFanfare(isNew || lvNew);    /* 최고기록·최고 레벨 갱신이면 더 길게 */
    gSaveBest(true);               /* v69: 최고점·최고 레벨을 지금 바로 DB에 (정수 상한 가드 포함) */
    $('#gameOverTitle').textContent = (isNew || lvNew) ? '🎉 신기록!' : '한 판 끝!';
    $('#gameOverScore').textContent = fmtNum(gClampInt(G.score, 0));
    var lvLine = $('#gameOverLv');
    if (lvLine) {
      lvLine.textContent = 'Lv.' + G.lv + ' 도달' + (lvNew ? ' · 최고 레벨 갱신!' : (beforeLv > 1 ? ' · 최고 Lv.' + beforeLv : ''));
    }
    var msg;
    var mine = Number((S.room && S.room[key]) || 0);
    var other = Number((S.room && S.room[S.me === 'b' ? 'score_a' : 'score_b']) || 0);
    var otherName = nameOf(partnerSide());
    if (G.score === 0) msg = '블록을 하나도 못 터뜨렸어요 😅 다음 판엔 꼭!';
    else if (isNew) msg = '내 최고점을 넘었어요! ' + (other > mine ? otherName + '님 기록까지 ' + fmtNum(other - mine) + '점 남았어요' : '이미 ' + otherName + '님보다 앞서요 🏆');
    else if (other > G.score) msg = otherName + '님 최고점까지 ' + fmtNum(other - G.score) + '점! 한 판 더면 넘어요';
    else msg = '오늘도 좋은 판이었어요. 최고점은 ' + fmtNum(before) + '점!';
    /* v52 — 한 판에 1,500점을 넘기면 🎟️ 보너스 복권 1장 */
    if (G.score >= LOT_PANG_SCORE) {
      if (lotGrantBonus(1)) msg += ' · 🎟️ 보너스 복권 +1장!';
      else msg += ' · 🎟️ 보너스 복권은 이미 ' + LOT_BONUS_MAX + '장 가득!';
    }
    /* v76 — 📅 주간 목표 미션 기록 (판 수·최고점·누적점·최고 레벨) */
    try {
      var wkNew = wkRecordRun(G.score, G.lv);
      if (wkNew > 0) msg += ' · 📅 주간 미션 보상 ' + wkNew + '개를 받을 수 있어요!';
      wkPaint();
    } catch (e) {}
    $('#gameOverMsg').textContent = msg;
    var board = $('#gameOverBoard');
    board.textContent = '';
    board.appendChild(gBoardRows(true));
    $('#gameOver').hidden = false;
    gHud();
    renderQuickBar();
    renderGameCard();
    G.busy = false;
  }
  function bindGame() {
    var board = $('#gameBoard');
    if (!board) return;
    wkBind();     /* 📅 v76 주간 목표 미션 버튼·시트 */
    /* 🎵 iOS 사파리: 게임 화면을 포함한 모든 터치에서 AudioContext 잠금을 다시 푸는 일은
       v50 전역 처리(sndBindRecovery — pointerdown·touchstart·keydown)가 맡는다. */
    var bgmBtn = $('#sndBgm'), sfxBtn = $('#sndSfx');
    if (bgmBtn) bgmBtn.addEventListener('click', function () {
      SND.bgmOn = !SND.bgmOn;
      sndSavePrefs(); updateSndBtns(); sndUnlock();
      try { sndEnsureBgm(); } catch (e) {}
      if (SND.bgmOn) sfxFloat('🎵 배경음 켜짐', 'hint');
      else sfxFloat('🔇 배경음 꺼짐', 'hint');
    });
    if (sfxBtn) sfxBtn.addEventListener('click', function () {
      SND.sfxOn = !SND.sfxOn;
      sndSavePrefs(); updateSndBtns(); sndUnlock();
      if (SND.sfxOn) sfxSwap();
      sfxFloat(SND.sfxOn ? '🔊 효과음 켜짐' : '🔈 효과음 꺼짐', 'hint');
    });
    /* 앱을 숨기면 배경음을 멈추고 돌아오면 게임 중일 때만 다시 켜는 일은
       v50 전역 처리(sndPause / sndRevive / sndOnState)가 맡는다. */
    board.addEventListener('pointerdown', function (e) {
      if (!G.on || !G.started || G.busy) return;
      var i = gIdxFromPoint(e.clientX, e.clientY);
      if (i < 0) return;
      e.preventDefault();
      G.down = i;
      G.sx = e.clientX; G.sy = e.clientY; G.swiped = false;
      /* 손가락이 판 밖으로 빠져나가도 움직임을 놓치지 않게 포인터를 붙잡아 둔다 */
      try { if (board.setPointerCapture) board.setPointerCapture(e.pointerId); } catch (err) {}
      if (G.sel >= 0 && G.sel !== i && gAdjacent(G.sel, i)) {
        var a = G.sel;
        G.down = -1;
        gDoSwap(a, i);
        return;
      }
      if (G.sel === i) {
        /* 같은 칸을 다시 톡 = 더블 탭 → 폭탄 발동 */
        if (G.spec[i]) { G.down = -1; gClearSel(); gBombTap(i); return; }
        gClearSel();
        return;
      }
      gSetSel(i);
    });
    /* 블록을 누른 채 24px 넘게 밀면 즉시 그 방향으로 교체 — 캔디크러쉬식 스와이프 */
    board.addEventListener('pointermove', function (e) {
      if (!G.on || !G.started || G.busy) return;
      if (G.down < 0 || G.swiped) return;
      var dx = e.clientX - G.sx, dy = e.clientY - G.sy;
      var to = gSwipeTarget(G.down, dx, dy);
      if (to < 0) return;
      var from = G.down;
      G.swiped = true;
      G.down = -1;
      gClearSel();
      try { if (navigator.vibrate) navigator.vibrate(8); } catch (err) {}
      gDoSwap(from, to);
    });
    board.addEventListener('pointerup', function (e) {
      if (!G.on || !G.started || G.busy) return;
      var from = G.down;
      G.down = -1;
      if (G.swiped) { G.swiped = false; return; }
      if (from < 0) return;
      var i = gIdxFromPoint(e.clientX, e.clientY);
      if (i >= 0 && i !== from && gAdjacent(from, i)) {
        gClearSel();
        gDoSwap(from, i);
      }
    });
    board.addEventListener('pointercancel', function () { G.down = -1; G.swiped = false; });
    var closeBtn = $('#gameClose');
    if (closeBtn) closeBtn.addEventListener('click', closeGame);
    var again = $('#gameAgain');
    if (again) again.addEventListener('click', function () { $('#gameOver').hidden = true; $('#gameStart').hidden = false; openGame(); gStart(G.mode); });
    var quit = $('#gameQuit');
    if (quit) quit.addEventListener('click', closeGame);
    Array.prototype.forEach.call(document.querySelectorAll('#gameStart .gs-btn[data-mode]'), function (b) {
      b.addEventListener('click', function () { gStart(b.getAttribute('data-mode')); });
    });
    /* v69: 앱을 숨기거나 페이지를 벗어나는 순간에도 지금까지의 최고점을 남긴다 */
    document.addEventListener('visibilitychange', function () {
      if (document.visibilityState === 'hidden' && G.on) gSaveBest(true);
    });
    window.addEventListener('pagehide', function () {
      if (G.on) gSaveBest(true);
    });
  }

  /* ══════════════ 🎲 커플 부루마불 — 우리 둘 여행 보드 (v65 · 100% 국내 여행지 테마 v66) ══════════════
     「뚜벅이 야구장」 부루마불의 🔥 레이지 충전 주사위를 커플 앱의 여행 테마로 새로 담았다.
     · 28칸 여행 보드: 🧳 여행 출발(출발) · 국내 대표 여행지 10 · 숨은 국내 알짜 여행지 10 ·
       👑 국내 황금 여행지 2(설악산 공룡능선·울릉도·독도) · 🗝️ 여행 황금열쇠×1 · ✨ 찬스 카드×1(돈·이동·하트 코인 이벤트 덱 · v76) · 🏝️ 무인도(2턴 갇힘 · 주사위 더블이면 탈출 · v75) ·
       🚄 KTX 환승역(원하는 여행지로 이동) · 💰 여행 적금. (v66 — 해외 도시를 모두 빼고 100% 국내 22곳)
     · 땅을 사면 🏕️ 글램핑장 → 🏠 여행 숙소 → 🏨 리조트(3단계)까지 짓고 통행료가 오른다.
     · 상대 여행지에 들어가면 통행료를 내고 💞 애정 미션을 하나 해요.
     · 주사위 단추를 꾹 눌러 100% 차오르면 🔥 MAX RAGE! 불꽃·하트 폭발 + 보너스 +2칸.
       짧게 탭하면 누른 만큼(15~35%)만 차오르고 가볍게 굴러간다.
     · 모드: 🐻🐰 같이 하기(2인 한 폰 번갈아) · 📱 각자 폰으로 실시간 같이 하기(2폰 Online · v66) ·
       🤖 AI 짝꿍과 대결(1인). 혼자 테스트 방에서는 한 폰·AI 대결만.
     · 게임 중 Supabase 에는 아무것도 쓰지 않는다. 「💬 톡에 공유」를 누를 때만 지금 방 톡으로
       결과 한 줄을 보낸다(기존 sendMessage 그대로). 하트 코인은 승자 +30 · 패자 +10. */
  var BM_N = 28;
  var BM_START_CASH = 10000000;
  var BM_WIN_CASH = 30000000;       /* v69 — 🏆 보유 금액(빚 차감) 3,000만 원 돌파 시 즉시 승리 */
  var BM_PASS = 1500000;            /* v67: 물가 상승에 맞춰 출발 통과 지원금 150만원 */
  var BM_MAX_LV = 3;
  var BM_UPG = [
    { lv: 0, icon: '🚩', name: '땅 인수', toll: 1.0, cost: 0 },
    { lv: 1, icon: '🏕️', name: '글램핑장', toll: 1.5, cost: 0.45 },
    { lv: 2, icon: '🏠', name: '여행 숙소', toll: 2.1, cost: 0.7 },
    { lv: 3, icon: '🏨', name: '리조트', toll: 3.0, cost: 1.0 }
  ];
  var BM_AI_RESERVE = 1500000;
  /* v67 — 자금 부족 구제: 땅·숙소 매각(총 투자금의 70%) + 커플 긴급 대출(1회 300만원 · 최대 2회 · 10% 이자) */
  var BM_SALE_RATE = 0.7;
  /* v68 — 땅값 30% 인하: 통행료는 새 매입가에 맞춰 자동 계산 (일반 20% · 🏝️ 특수 관광지 35%) */
  var BM_TOLL_RATE = 0.2;
  var BM_GOLD_TOLL_RATE = 0.35;
  var BM_LOAN_AMT = 3000000;
  var BM_LOAN_MAX = 2;
  var BM_LOAN_DEBT = 3300000;
  function bmLoanDebt() { return BM_LOAN_DEBT; }
  /* v68 — 땅값 30% 인하: 100% 국내 여행지 22곳, 출발(0번)부터 시계방향 4개 라인을 따라
     갈수록 비싸지는 오름차순 가격표 (매입가 = 기본 통행료의 5배 → 일반 20%, 🏝️ 특수 관광지 35%).
     · 1라인 1~6번   근교·소도시 40 → 55 → 65 → 70 → 85만원
     · 2라인 8~13번  인기 여행지 100 → 105 → 110 → 125 → 135만원
     · 3라인 15~20번 대표 명소 145 → 155 → 🏝️ 195(울릉도·독도) → 170 → 175 → 180만원
     · 4라인 22~27번 프리미엄 190 → 195 → 210 → 🏝️ 265(설악산 공룡능선) → 280 → 295만원
     🏝️ 특수 관광지(구 황금 여행지)는 건물 증축 없이 땅만 매입하고, 한 사람이 2곳 보유하면 통행료 2배.
     통행료는 price 에서 자동 계산하므로(toll 필드 없음) 땅값을 바꾸면 통행료·증축비·매각가가 함께 움직인다. */
  var BM_PLACES = {
    busan:      { nm: '해운대', sub: '부산', full: '부산 해운대', flag: '🇰🇷', t: 1, sc: 'sea', color: '#2f7fd4', price: 400000, tip: '밤바다와 해변이 반짝이는 부산 대표 여행지' },
    daegu:      { nm: '동성로', sub: '대구', full: '대구 동성로', flag: '🇰🇷', t: 1, sc: 'city', color: '#e0693a', price: 550000, tip: '쇼핑·카페·맛집이 모인 대구 한복판' },
    andong:     { nm: '하회마을', sub: '안동', full: '안동 하회마을', flag: '🇰🇷', t: 1, sc: 'hanok', color: '#b8862f', price: 650000, tip: '강이 감싸 도는 고즈넉한 한옥마을' },
    jinju:      { nm: '진주 남강', sub: '진주', full: '진주 남강', flag: '🇰🇷', t: 1, sc: 'river', color: '#3f8f7a', price: 850000, tip: '남강 유등과 성곽이 어우러진 야경 명소' },
    geoje:      { nm: '거제', sub: '바람의언덕', full: '거제 바람의언덕', flag: '🇰🇷', t: 1, sc: 'hill', color: '#2a9d8f', price: 700000, tip: '풍차와 바다가 내려다보이는 언덕' },
    yeosu:      { nm: '여수', sub: '밤바다', full: '여수 밤바다', flag: '🇰🇷', t: 1, sc: 'sea', color: '#1f6fa8', price: 1000000, tip: '케이블카와 밤바다가 낭만가득' },
    gyeongju:   { nm: '한옥마을', sub: '경주', full: '경주 한옥마을', flag: '🇰🇷', t: 1, sc: 'hanok', color: '#c26a3d', price: 1050000, tip: '첨성대와 한옥이 있는 천년 고도' },
    gangneung:  { nm: '안목해변', sub: '강릉', full: '강릉 안목해변', flag: '🇰🇷', t: 1, sc: 'sea', color: '#2b8fb8', price: 1100000, tip: '커피거리와 동해 바다' },
    sokcho:     { nm: '영금정', sub: '속초', full: '속초 영금정', flag: '🇰🇷', t: 1, sc: 'sea', color: '#2e7fa8', price: 1250000, tip: '동해 일출이 아름다운 바위 언덕' },
    jeju:       { nm: '일출봉', sub: '제주', full: '제주 성산일출봉', flag: '🇰🇷', t: 1, sc: 'hill', color: '#1e9e8a', price: 1350000, tip: '바다 위로 솟은 제주 대표 일출 명소' },
    chuncheon:  { nm: '남이섬', sub: '춘천', full: '춘천 남이섬', flag: '🇰🇷', t: 2, sc: 'field', color: '#4a9e5c', price: 1450000, tip: '가로수길이 예쁜 섬 데이트 코스' },
    jeonju:     { nm: '한옥마을', sub: '전주', full: '전주 한옥마을', flag: '🇰🇷', t: 2, sc: 'hanok', color: '#a4623a', price: 1550000, tip: '한복 입고 걷기 좋은 한옥 골목' },
    seoul:      { nm: '남산타워', sub: '서울', full: '서울 남산서울타워', flag: '🇰🇷', t: 2, sc: 'city', color: '#5c6bd6', price: 1700000, tip: '남산 케이블카와 야경이 반짝이는 서울 대표 데이트 코스' },
    pohang:     { nm: '호미곶', sub: '포항', full: '포항 호미곶', flag: '🇰🇷', t: 2, sc: 'sea', color: '#2f8fb0', price: 1750000, tip: '한반도 첫 해가 뜨는 상생의 손과 등대' },
    namhae:     { nm: '독일마을', sub: '남해', full: '남해 독일마을', flag: '🇰🇷', t: 2, sc: 'hill', color: '#3a9e78', price: 1800000, tip: '초록 언덕 위 이국적인 집들과 남해 바다' },
    damyang:    { nm: '죽녹원', sub: '담양', full: '담양 죽녹원', flag: '🇰🇷', t: 2, sc: 'field', color: '#5aa646', price: 1900000, tip: '대나무 숲길을 걷는 초록 힐링 코스' },
    pyeongchang:{ nm: '대관령', sub: '평창', full: '평창 대관령', flag: '🇰🇷', t: 2, sc: 'field', color: '#4f86c6', price: 1950000, tip: '양떼목장과 구름 위 풍차 언덕' },
    taean:      { nm: '안면도', sub: '태안', full: '태안 안면도', flag: '🇰🇷', t: 2, sc: 'sea', color: '#2a8fa8', price: 2100000, tip: '소나무 숲과 서해 낙조가 어우러진 섬' },
    tongyeong:  { nm: '동피랑', sub: '통영', full: '통영 동피랑', flag: '🇰🇷', t: 2, sc: 'hill', color: '#d47a4a', price: 2800000, tip: '벽화 골목과 바다 전망이 포인트' },
    gapyeong:   { nm: '자라섬', sub: '가평', full: '가평 자라섬', flag: '🇰🇷', t: 2, sc: 'field', color: '#3f9b62', price: 2950000, tip: '캠핑·글램핑 성지, 강변 산책로' },
    ulleung:    { nm: '울릉도', sub: '독도', full: '울릉도·독도', flag: '🇰🇷', t: 'g', sc: 'sea', color: '#d4a017', price: 1950000, tip: '동해 끝 푸른 섬, 울릉도와 독도 — 땅만 매입하는 특수 관광지' },
    seorak:     { nm: '공룡능선', sub: '설악산', full: '설악산 공룡능선', flag: '🇰🇷', t: 'g', sc: 'hill', color: '#c9a227', price: 2650000, tip: '구름 위로 이어진 국내 최고의 능선 — 땅만 매입하는 특수 관광지' }
  };
  /* 28칸 배치 — 0 출발(bottom-right) → 7 무인도(bottom-left) → 14 KTX 환승역(top-left) → 21 적금(top-right) → 27
     v67: 특수 관광지(🏝️)는 17번(울릉도·독도)과 25번(설악산 공룡능선) — 3라인과 4라인의 잭팟 칸. */
  var BM_DEF = [
    { t: 'start' },
    { t: 'p', s: 'busan' }, { t: 'p', s: 'daegu' }, { t: 'key' },
    { t: 'p', s: 'andong' }, { t: 'p', s: 'geoje' }, { t: 'p', s: 'jinju' },
    { t: 'cancel' },
    { t: 'p', s: 'yeosu' }, { t: 'p', s: 'gyeongju' }, { t: 'p', s: 'gangneung' }, { t: 'chance' },
    { t: 'p', s: 'sokcho' }, { t: 'p', s: 'jeju' },
    { t: 'transit' },
    { t: 'p', s: 'chuncheon' }, { t: 'p', s: 'jeonju' }, { t: 'g', s: 'ulleung' },
    { t: 'p', s: 'seoul' }, { t: 'p', s: 'pohang' }, { t: 'p', s: 'namhae' },
    { t: 'savings' },
    { t: 'p', s: 'damyang' }, { t: 'p', s: 'pyeongchang' }, { t: 'p', s: 'taean' },
    { t: 'g', s: 'seorak' }, { t: 'p', s: 'tongyeong' }, { t: 'p', s: 'gapyeong' }
  ];
  var BM_KEYS = [
    { t: '🗺️ 다음 여행지 공짜 뽑기!', d: '여행 경품에 당첨돼 <b>+80만원</b>을 받았어요.', amt: 800000, k: 'plus' },
    { t: '💞 사랑 고백 미션', d: '상대에게 “사랑해” 세 번 말하기 성공! 보너스 <b>+50만원</b>.', amt: 500000, k: 'plus' },
    { t: '📸 인생샷 건졌어요', d: '둘 다 마음에 드는 사진 성공! <b>+40만원</b>.', amt: 400000, k: 'plus' },
    { t: '🎡 놀이공원 자유이용권', d: '퍼레이드가 최고였어요! 추억 보너스 <b>+36만원</b>.', amt: 360000, k: 'plus' },
    { t: '🍜 현지 맛집 발견', d: '줄 서서 먹은 국수 한 그릇! 맛집 보너스 <b>+30만원</b>.', amt: 300000, k: 'plus' },
    { t: '🎫 액티비티 후기 당첨', d: '래프팅 후기 공모에 당첨돼 <b>+24만원</b>.', amt: 240000, k: 'plus' },
    { t: '💞 어깨 주물러 주기 미션', d: '상대 어깨 주물러 주기 성공! <b>+20만원</b>.', amt: 200000, k: 'plus' },
    { t: '🛍️ 기념품 쇼핑', d: '선물 사느라 <b>-24만원</b>을 썼어요.', amt: -240000, k: 'minus' },
    { t: '🏨 숙소 조식 업그레이드', d: '조식 뷔페로 업그레이드! <b>-20만원</b>.', amt: -200000, k: 'minus' },
    { t: '🚕 기차역 택시비', d: '기차역까지 택시를 탔어요 <b>-16만원</b>.', amt: -160000, k: 'minus' },
    { t: '☔ 여행지 소나기', d: '우산 사느라 <b>-10만원</b>.', amt: -100000, k: 'minus' },
    { t: '🍦 길거리 간식', d: '아이스크림 하나 나눠 먹고 <b>-4만원</b>.', amt: -40000, k: 'minus' },
    { t: '💌 숙소 깜짝 이벤트', d: '투숙객 이벤트에 당첨돼 <b>+60만원</b>!', amt: 600000, k: 'plus' },
    { t: '🧳 캐리어 파손', d: '캐리어 수리비 <b>-30만원</b>.', amt: -300000, k: 'minus' },
    /* v76 — 국내 여행 테마 황금열쇠 10장 추가 (총 24장) */
    { t: '🚄 KTX 조기 예매 할인', d: '미리 예매해 운 좋게 할인표를 샀어요. <b>+18만원</b>.', amt: 180000, k: 'plus' },
    { t: '🍊 제주 감귤 한 상자', d: '산지 직송 감귤이 도착했어요! <b>+12만원</b>.', amt: 120000, k: 'plus' },
    { t: '♨️ 온천 리조트 이용권', d: '커플 온천권 당첨! <b>+32만원</b>.', amt: 320000, k: 'plus' },
    { t: '🏕️ 글램핑 바비큐 세트', d: '숙소 바비큐 세트가 무료로 나왔어요. <b>+26만원</b>.', amt: 260000, k: 'plus' },
    { t: '🎆 불꽃축제 명당 자리', d: '불꽃축제 명당을 잡았어요! <b>+22만원</b>.', amt: 220000, k: 'plus' },
    { t: '📷 필름카메라 현상 실패', d: '소중한 사진이 흐릿하게… <b>-9만원</b>.', amt: -90000, k: 'minus' },
    { t: '🅿️ 주차비 폭탄', d: '관광지 주차비가 생각보다 비쌌어요. <b>-8만원</b>.', amt: -80000, k: 'minus' },
    { t: '🎟️ 축제 입장권 재구매', d: '표를 잃어버려 다시 샀어요. <b>-14만원</b>.', amt: -140000, k: 'minus' },
    { t: '🍲 시장 먹거리 지출', d: '시장 구경하다 먹거리 지출 <b>-7만원</b>.', amt: -70000, k: 'minus' },
    { t: '🧴 선크림·모기약 구입', d: '여행 필수품 챙기느라 <b>-5만원</b>.', amt: -50000, k: 'minus' }
  ];
  /* ✨ v76 — 찬스 카드 (11번 칸). 국내 여행 테마 이벤트 20장:
     · k:'plus' | 'minus' — 돈을 벌거나 쓴다 (amt)
     · k:'move' — 칸 이동 (to: 칸 번호로 이동 · move: 그만큼 앞으로)
     · k:'coin' — 🪙 하트 코인 보상 (coin)
     찬스 칸은 11번이므로 to: 7(무인도) 14(KTX 환승역) 21(여행 적금) 3(황금열쇠) 0(출발), move: 5(→16 전주)가
     서로 다른 다음 장면으로 이어진다. (황금열쇠 덱에는 이동 카드가 없어 카드가 끝없이 이어지지 않는다) */
  var BM_CHANCE = [
    { k: 'plus', t: '🚄 KTX 조기 예매 성공', d: '미리 잡아 둔 KTX 할인표! <b>+15만원</b>', amt: 150000 },
    { k: 'plus', t: '🏨 호텔 조식 무료 업그레이드', d: '호텔 조식이 무료로 떨어졌어요. <b>+20만원</b>', amt: 200000 },
    { k: 'plus', t: '🎟️ 테마파크 자유이용권 당첨', d: '경품 이벤트에 당첨! <b>+30만원</b>', amt: 300000 },
    { k: 'plus', t: '💳 숙소 캐시백', d: '숙소 카드 캐시백이 들어왔어요. <b>+35만원</b>', amt: 350000 },
    { k: 'plus', t: '🍊 지역 특산품 택배', d: '고향에서 보내 준 특산품! <b>+12만원</b>', amt: 120000 },
    { k: 'plus', t: '🎁 여행지 축제 경품', d: '축제 룰렛에서 경품 당첨! <b>+25만원</b>', amt: 250000 },
    { k: 'plus', t: '📸 인생샷 스튜디오 쿠폰', d: '커플 스튜디오 쿠폰을 받았어요. <b>+18만원</b>', amt: 180000 },
    { k: 'plus', t: '🥩 숙소 바비큐 파티', d: '숙소 바비큐가 무료로 준비됐어요. <b>+22만원</b>', amt: 220000 },
    { k: 'minus', t: '🌧️ 갑자기 쏟아진 소나기', d: '우산과 우비를 샀어요. <b>-9만원</b>', amt: -90000 },
    { k: 'minus', t: '🚕 야간 택시비', d: '막차를 놓쳐 택시를 탔어요. <b>-15만원</b>', amt: -150000 },
    { k: 'minus', t: '🧳 캐리어 바퀴 수리', d: '수하물 수리비 <b>-12만원</b>', amt: -120000 },
    { k: 'minus', t: '🍜 맛집 웨이팅 → 룸서비스', d: '웨이팅이 길어 호텔 룸서비스를 시켰어요. <b>-20만원</b>', amt: -200000 },
    { k: 'minus', t: '🩹 트레킹 발목 물집', d: '약국에서 파스와 반창고 구입 <b>-6만원</b>', amt: -60000 },
    { k: 'minus', t: '🅿️ 주차비 정산 실수', d: '주차비를 두 번 냈어요. <b>-8만원</b>', amt: -80000 },
    { k: 'move', t: '⛈️ 배편 결항 · 무인도 표류', d: '태풍으로 배가 끊겨 <b>🏝️ 무인도</b>로 흘러갔어요!', to: 7 },
    { k: 'move', t: '🚄 KTX 환승역 매표소', d: 'KTX 환승역(<b>14번</b>)으로 이동해 원하는 여행지를 골라요!', to: 14 },
    { k: 'move', t: '💰 여행 적금 만기 안내', d: '여행 적금(<b>21번</b>) 창구로 이동! 이자가 차곡차곡!', to: 21 },
    { k: 'move', t: '🗝️ 반짝이는 황금열쇠 발견', d: '여행 황금열쇠(<b>3번</b>) 칸으로 이동!', to: 3 },
    { k: 'move', t: '🗺️ 여행 첫날로 돌아가기', d: '출발점(<b>🧳 여행 출발</b>)으로 이동!', to: 0 },
    { k: 'move', t: '🚌 관광 셔틀버스 무료 탑승', d: '셔틀버스를 타고 <b>5칸 앞으로</b> 이동!', move: 5 },
    { k: 'coin', t: '🪙 여행 중 하트 코인 보너스', d: '오늘의 커플 미션 보상! <b>하트 코인 +5개</b>', coin: 5 },
    { k: 'coin', t: '💖 커플 사진 인기 폭발', d: '사진이 인기를 끌어 <b>하트 코인 +3개</b>', coin: 3 },
    { k: 'coin', t: '🎉 함께 만든 추억 보너스', d: '둘 다 즐거웠어요! <b>하트 코인 +4개</b>', coin: 4 }
  ];
  var BM_SAVINGS = [
    { t: '여행 적금 만기!', d: '꼬박꼬박 모은 적금이 만기됐어요. <b>+60만원</b>.', amt: 600000 },
    { t: '카드 캐시백', d: '여행 카드 캐시백 <b>+44만원</b>.', amt: 440000 },
    { t: '적금 중도 해지', d: '급한 지출로 적금을 깼어요. <b>-40만원</b>.', amt: -400000 },
    { t: '할부 수수료', d: '할부 수수료 <b>-30만원</b>.', amt: -300000 }
  ];
  var BM_MISSIONS = [
    '오늘 제일 고마웠던 일 한 가지 말해주기',
    '10초 꼭 안아주기',
    '서로의 최애 여행지 하나씩 말해보기',
    '다음 데이트 때 먹고 싶은 메뉴 말해주기',
    '오늘 상대의 멋진 점 3가지 칭찬하기',
    '함께 가고 싶은 여행지 하나 약속하기',
    '손 꼭 잡고 10초 세기',
    '상대 이름 부르며 “사랑해” 한 번',
    '최근에 제일 웃겼던 일 같이 웃기',
    '둘 다 좋아하는 사진 한 장 같이 보기'
  ];

  function bmEsc(s) {
    return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }
  function bmNum(n) { try { return Number(n || 0).toLocaleString('ko-KR'); } catch (e) { return String(n || 0); } }
  function bmWon(n) {
    var v = Math.abs(Number(n) || 0);
    if (v >= 10000) return (v % 10000 === 0 ? (v / 10000) : (v / 10000).toFixed(1)) + '만';
    return bmNum(v) + '원';
  }
  function bmSleep(ms) { return new Promise(function (res) { setTimeout(res, ms); }); }
  /* 보드 위 칸 자리 — 반시계 방향: 아래(오른쪽→왼쪽) → 왼쪽(아래→위) → 위(왼쪽→오른쪽) → 오른쪽(위→아래) */
  function bmPos(i) {
    if (i < 8) return [7, 7 - i];
    if (i < 14) return [7 - (i - 7), 0];
    if (i < 22) return [0, i - 14];
    return [i - 21, 7];
  }
  function bmOwnerColor(p) { return p === 1 ? '#ff9c8a' : '#6fd3ff'; }
  function bmOwnerTag(p) { return p === 1 ? '토끼' : '흑곰'; }

  function bmInfo(i) {
    var d = BM_DEF[i];
    if (d.t === 'p' || d.t === 'g') {
      var pl = BM_PLACES[d.s], gold = d.t === 'g';
      return { kind: gold ? 'gold' : 'st', tier: pl.t, id: d.s, name: pl.nm, sub: pl.sub, full: pl.full,
        flag: pl.flag, sc: pl.sc, color: pl.color, price: pl.price,
        toll: Math.round(pl.price * (gold ? BM_GOLD_TOLL_RATE : BM_TOLL_RATE)), tip: pl.tip };
    }
    if (d.t === 'key') return { kind: 'key', name: '여행 황금열쇠', short: '황금열쇠', full: '🗝️ 여행 황금열쇠', em: '🗝️', color: '#ffd282' };
    if (d.t === 'chance') return { kind: 'chance', name: '찬스 카드', short: '찬스', full: '✨ 찬스 카드 (돈·이동·하트 코인 이벤트)', em: '✨', color: '#ff9ecb' };
    if (d.t === 'cancel') return { kind: 'cancel', name: '무인도', short: '무인도', full: '🏝️ 무인도(2턴 갇힘 · 주사위 더블이면 탈출)', em: '🏝️', color: '#7fb8ff' };
    if (d.t === 'transit') return { kind: 'transit', name: 'KTX 환승역', short: '환승', full: '🚄 KTX 환승역', em: '🚄', color: '#c7a6ff' };
    if (d.t === 'savings') return { kind: 'savings', name: '여행 적금', short: '적금', full: '💰 여행 적금', em: '💰', color: '#ffb3a7' };
    return { kind: 'start', name: '여행 출발', short: '출발', full: '🧳 여행 출발', em: '🧳', color: '#7ee2a8' };
  }
  function bmOwnerIdx(own) {
    if (!own) return -1;
    var v = own.p;
    if (v === 'a') return 0;
    if (v === 'b') return 1;
    var n = Number(v);
    return (n === 0 || n === 1) ? n : -1;
  }
  /* 소유자 표기 정규화 — 번호·문자열('0'/'1')·역할('a'/'b')이 섞여도 늘 {p:0|1, lv:0~3} 로 맞춘다.
     v67: 내 땅인데 번호 비교가 어긋나 통행료·재매입처럼 동작하던 문제를 원천 차단한다. */
  function bmNormOwners(o) {
    var out = {};
    if (!o || typeof o !== 'object') return out;
    Object.keys(o).forEach(function (k) {
      var ow = o[k];
      if (!ow) return;
      var cp = bmOwnerIdx(ow);
      if (cp < 0) return;
      var info = bmInfo(Number(k));
      var lv = (info && info.kind === 'st') ? Math.max(0, Math.min(BM_MAX_LV, Number(ow.lv) || 0)) : 0;
      out[String(k)] = { p: cp, lv: lv };
    });
    return out;
  }
  /* 🏝️ 특수 관광지 보유 수 — 한 사람이 2곳 보유하면 통행료 ×2, 3곳이면 ×3 */
  function bmGoldCount(p) {
    var n = 0, cp = Number(p);
    for (var i = 0; i < BM_N; i++) {
      var own = BM.owners[i];
      if (own && bmInfo(i).kind === 'gold' && bmOwnerIdx(own) === cp) n++;
    }
    return n;
  }
  function bmOwnerGoldCount(p) { return Math.max(1, bmGoldCount(p)); }
  function bmNickName(p) {
    var em = BM.players[p] ? BM.players[p].em : '';
    var nm = BM.players[p] ? BM.players[p].name : '';
    return em + ' ' + nm;
  }
  function bmBuildCost(i) {
    var info = bmInfo(i), own = BM.owners[i];
    if (!own || info.kind !== 'st' || (Number(own.lv) || 0) >= BM_MAX_LV) return 0;
    return Math.round(info.price * BM_UPG[(Number(own.lv) || 0) + 1].cost);
  }
  function bmTollOf(i) {
    var info = bmInfo(i), own = BM.owners[i];
    if (!own) return 0;
    if (info.kind === 'gold') {
      /* 🏝️ 특수 관광지 — 증축 없음, 대신 한 사람이 모은 관광지 수만큼 통행료가 배로 (1곳 ×1 · 2곳 ×2) */
      return Math.round(info.toll * bmOwnerGoldCount(bmOwnerIdx(own)));
    }
    var lv = Math.max(0, Math.min(BM_MAX_LV, Number(own.lv) || 0));
    return Math.round(info.toll * BM_UPG[lv].toll);
  }
  function bmUpgBadge(own, info) {
    if (!own) return '';
    if (info && info.kind === 'gold') {
      var n = bmOwnerGoldCount(bmOwnerIdx(own));
      return '🏝️' + (n > 1 ? '×' + n : '');
    }
    var lv = Math.max(0, Math.min(BM_MAX_LV, Number(own.lv) || 0));
    if (lv === 0) return '🚩';
    var s = '';
    for (var k = 1; k <= lv; k++) s += BM_UPG[k].icon;
    return s;
  }
  function bmUpgLadder(info, cur) {
    if (info.kind === 'gold') {
      return '<div class="bm-upg none"><span class="gonly">🏝️ <b>특수 관광지</b> — 증축 불가 · 땅만 매입<br>보유 수 비례 통행료 (1곳 ×1 · 2곳 ×2 · 단독 통행료 '
        + bmWon(info.toll) + '원)</span></div>';
    }
    var out = '<div class="bm-upg">';
    for (var k = 0; k <= BM_MAX_LV; k++) {
      var u = BM_UPG[k];
      var cls = 'stp' + (k === cur ? ' now' : (k === cur + 1 ? ' next' : (k < cur ? ' done' : '')));
      out += '<span class="' + cls + '"><i>' + u.icon + '</i><b>' + bmEsc(u.name) + '</b>'
        + '<em>' + bmWon(Math.round(info.toll * u.toll)) + '</em></span>';
    }
    return out + '</div>';
  }
  function bmUpgCum(info, fromLv, toLv) {
    var s = 0;
    for (var k = fromLv + 1; k <= toLv; k++) {
      if (k < 1 || k > BM_MAX_LV) continue;
      s += Math.round(info.price * BM_UPG[k].cost);
    }
    return s;
  }
  function bmUpgMax(info, fromLv, cash, base) {
    if (!info || info.kind !== 'st') return fromLv;
    var top = fromLv;
    for (var k = fromLv + 1; k <= BM_MAX_LV; k++) {
      if ((base || 0) + bmUpgCum(info, fromLv, k) <= cash) top = k; else break;
    }
    return top;
  }
  function bmAiTarget(info, fromLv, cash, base) {
    if (!info || info.kind !== 'st') return fromLv;
    return bmUpgMax(info, fromLv, cash - BM_AI_RESERVE, base);
  }
  /* 단계 사다리 카드 — owned=true 면 '증축' 맥락: 0단계(내 땅)에는 땅값·'인수' 같은 매입 문구를 쓰지 않는다 */
  function bmUpgPick(info, fromLv, maxLv, sel, owned) {
    var out = '<div class="bm-upg pick">';
    for (var k = 0; k <= BM_MAX_LV; k++) {
      var u = BM_UPG[k], cls = 'stp', attrs = '', ct = '';
      if (k === fromLv) cls += ' now';
      else if (k < fromLv) cls += ' done';
      else if (k > maxLv) cls += ' off';
      else if (k <= sel) cls += ' sel';
      else cls += ' av';
      if (k > fromLv && k <= maxLv) attrs = ' data-bm-lv="' + k + '" role="button" aria-pressed="' + (k <= sel ? 'true' : 'false') + '"';
      var stepNm = u.name;
      if (k === 0) {
        if (owned) {
          stepNm = '내 땅';
          ct = (fromLv > 0) ? '완공' : '보유 중';
        } else {
          ct = '땅값 ' + bmWon(info.price) + '원';
        }
      } else if (k < fromLv) ct = '완공';
      else if (k === fromLv) ct = '지금 단계';
      else ct = (k > maxLv ? '🔒 ' : '+') + bmWon(Math.round(info.price * u.cost)) + '원';
      out += '<span class="' + cls + '"' + attrs + '>'
        + '<i>' + u.icon + '</i><b>' + bmEsc(stepNm) + '</b>'
        + '<em>' + bmWon(Math.round(info.toll * u.toll)) + '</em>'
        + '<span class="ct">' + ct + '</span></span>';
    }
    return out + '</div>';
  }
  function bmBuySum(info, fromLv, sel, base) {
    var build = bmUpgCum(info, fromLv, sel), tot = (base || 0) + build;
    var t0 = Math.round(info.toll * BM_UPG[fromLv].toll);
    var t1 = Math.round(info.toll * BM_UPG[sel].toll);
    var html = '<div class="bm-buysum" id="bmBuySum">';
    if (base && build) html += '<span class="frm">땅값 ' + bmWon(base) + '원 + 건설비 ' + bmWon(build) + '원</span><br>';
    else if (base) html += '<span class="frm">땅값 ' + bmWon(base) + '원</span><br>';
    else if (build) html += '<span class="frm">증축 차액 ' + bmWon(build) + '원</span><br>';
    html += '합계 <b class="tot">' + bmWon(tot) + '원</b> · 통행료 <b class="tl">' + bmWon(t0) + '원'
      + (sel > fromLv ? ' → ' + bmWon(t1) + '원' : '') + '</b>';
    return html + '</div>';
  }
  function bmUpAttr(t, root, name) {
    while (t && t !== root) {
      if (t.hasAttribute && t.hasAttribute(name)) return t.getAttribute(name);
      t = t.parentNode;
    }
    return null;
  }
  /* 매입 · 증축 팝업 — 고른 목표 단계(0~3)를 돌려주고, 취소하면 -1.
     v67: 내 땅에 다시 도착하면 '내 땅 증축'으로 명확히 — 땅값은 이미 냈고 다음 단계 '차액'만 낸다. */
  function bmBuyDeal(p, i) {
    var el = bmModalEl();
    var pl = BM.players[p], info = bmInfo(i), own = BM.owners[i];
    var isBuy = !own;
    var fromLv = isBuy ? 0 : Math.max(0, Math.min(BM_MAX_LV, Number(own.lv) || 0));
    var base = isBuy ? info.price : 0;
    var maxLv = bmUpgMax(info, fromLv, pl.cash, base);
    var sel = isBuy ? 0 : Math.min(fromLv + 1, maxLv);
    if (sel < fromLv) sel = fromLv;

    function mainLabel() {
      var icons = '';
      for (var k = fromLv + 1; k <= sel; k++) icons += BM_UPG[k].icon;
      if (isBuy) {
        if (sel <= 0) return '🏷️ ' + bmEsc(info.name) + ' 인수 · ' + bmWon(base) + '원';
        return '🏷️ 인수 + ' + icons + (sel > 1 ? ' ' + sel + '단계' : '') + ' 건설 · '
          + bmWon(base + bmUpgCum(info, fromLv, sel)) + '원';
      }
      if (sel <= fromLv) return '그냥 두기';
      return BM_UPG[sel].icon + ' ' + bmEsc(BM_UPG[sel].name) + ' 증축' + (sel - fromLv > 1 ? '까지' : '')
        + ' +' + bmWon(bmUpgCum(info, fromLv, sel)) + '원';
    }
    function bodyHtml() {
      var head;
      if (isBuy) {
        head = '<p><b>' + bmEsc(info.flag + ' ' + info.full) + '</b><br>'
          + (info.kind === 'gold' ? '🏝️ 특수 관광지 · ' : (info.tier === 1 ? '국내 대표 여행지 · ' : '숨은 국내 알짜 여행지 · '))
          + '매입가 <b>' + bmWon(info.price) + '원</b> · 통행료 ' + bmWon(info.toll) + '원</p>'
          + '<p class="bm-tip">' + bmEsc(info.tip) + '</p>'
          + '<p class="bm-multihint">👇 원하는 단계까지 누르면 <b>땅값 + 숙소 건설비를 한 번에</b> 냅니다.</p>';
      } else {
        head = '<p><b>' + bmEsc(info.name) + '</b>은(는) <b>이미 내 여행지</b>예요 · 지금 <b>' + BM_UPG[fromLv].icon + ' '
          + bmEsc(BM_UPG[fromLv].name) + '</b> 단계 (통행료 <b>' + bmWon(bmTollOf(i)) + '원</b>)</p>'
          + '<p class="bm-multihint">땅값은 <b>이미 냈어요</b>. 다시 사는 게 아니라 <b>다음 단계 증축 차액</b>만 냅니다. 올리고 싶은 단계까지 누르면 <b>한 번에</b> 지어요.</p>';
      }
      return head + bmUpgPick(info, fromLv, maxLv, sel, !isBuy) + bmBuySum(info, fromLv, sel, base);
    }
    function render() {
      var ttl = isBuy ? ('🏷️ ' + bmEsc(info.name) + ' 매입') : ('🏗️ 내 땅 증축 · ' + bmEsc(info.name));
      bmModalOpen(ttl, bodyHtml(),
        [{ label: mainLabel(), cls: 'main' }, { label: isBuy ? '안 사기' : '나중에', cls: 'ghost' }], 'pick');
      /* 📱 2폰 대전 — 상대 폰에도 같은 매입·증축 안내를 띄운다 */
      bmOnlineMirrorModal(ttl, '<p><b>' + bmEsc(pl.em + ' ' + pl.name) + '</b>님이 <b>' + bmEsc(info.flag + ' ' + info.full) + '</b>'
        + (isBuy ? '을(를) 매입' : ' 내 땅을 증축') + '할 단계를 고르는 중이에요.</p>');
    }
    return new Promise(function (resolve) {
      el.onclick = function (ev) {
        var lv = bmUpAttr(ev.target, el, 'data-bm-lv');
        if (lv !== null) {
          var k = Number(lv);
          if (!isNaN(k) && k > fromLv && k <= maxLv) { sel = k; render(); }
          return;
        }
        var pick = bmUpAttr(ev.target, el, 'data-bm-pick');
        if (pick === null) return;
        el.onclick = null;
        bmModalClose();
        resolve(Number(pick) === 0 ? sel : -1);
      };
      render();
    });
  }
  function bmLog(text) {
    BM.log.unshift(String(text));
    if (BM.log.length > 40) BM.log.length = 40;
  }

  /* ── 여행지 칸 미니 일러스트 (땅 색 위에 풍경 실루엣) ── */
  function bmPicSvg(info) {
    var c = info.color || '#2f7fd4', sc = info.sc || 'sea';
    var s = '<svg viewBox="0 0 46 13" preserveAspectRatio="none" aria-hidden="true">'
      + '<rect width="46" height="13" fill="' + c + '"/>'
      + '<rect y="9.6" width="46" height="3.4" fill="#000" opacity=".18"/>';
    if (sc === 'sea') {
      s += '<circle cx="35.5" cy="3.7" r="2.3" fill="#fff" opacity=".9"/>'
        + '<path d="M0 9.8 Q5.75 7.4 11.5 9.8 T23 9.8 T34.5 9.8 T46 9.8 V13 H0 Z" fill="#fff" opacity=".34"/>'
        + '<path d="M13 6.8 l4.4 -2.6 v2.6 z" fill="#fff" opacity=".8"/><rect x="13" y="7" width="5" height=".8" fill="#fff" opacity=".8"/>';
    } else if (sc === 'hill') {
      s += '<circle cx="8" cy="3.4" r="2.1" fill="#fff" opacity=".85"/>'
        + '<path d="M-1 13 L11 4.6 L19 10.4 L27 2.8 L39 13 Z" fill="#fff" opacity=".34"/>'
        + '<path d="M18 13 L31 5.4 L47 13 Z" fill="#000" opacity=".18"/>';
    } else if (sc === 'hanok') {
      s += '<path d="M5 7.2 Q23 0.8 41 7.2 L39 8.8 H7 Z" fill="#fff" opacity=".86"/>'
        + '<rect x="9" y="8.8" width="1.6" height="3.2" fill="#fff" opacity=".55"/>'
        + '<rect x="35.4" y="8.8" width="1.6" height="3.2" fill="#fff" opacity=".55"/>'
        + '<rect x="17" y="8.8" width="1.2" height="3.2" fill="#fff" opacity=".4"/>'
        + '<rect x="27.8" y="8.8" width="1.2" height="3.2" fill="#fff" opacity=".4"/>';
    } else if (sc === 'city') {
      s += '<rect x="3" y="6" width="5.4" height="7" fill="#fff" opacity=".36"/>'
        + '<rect x="10" y="3.2" width="6.4" height="9.8" fill="#fff" opacity=".55"/>'
        + '<rect x="18" y="5.2" width="5" height="7.8" fill="#fff" opacity=".32"/>'
        + '<rect x="24.6" y="2" width="7" height="11" fill="#fff" opacity=".6"/>'
        + '<rect x="33" y="5.6" width="5.4" height="7.4" fill="#fff" opacity=".38"/>'
        + '<rect x="40" y="4" width="5" height="9" fill="#fff" opacity=".5"/>';
    } else if (sc === 'snow') {
      s += '<path d="M-1 13 L11 4.2 L20 10.6 L29 2.2 L40 13 Z" fill="#fff" opacity=".5"/>'
        + '<path d="M11 4.2 L14.6 6.8 L11 8 L7.4 6.8 Z" fill="#fff" opacity=".95"/>'
        + '<path d="M29 2.2 L32.8 5.6 L29 6.8 L25.2 5.6 Z" fill="#fff" opacity=".95"/>'
        + '<circle cx="6" cy="2.6" r=".7" fill="#fff"/><circle cx="20" cy="2.4" r=".6" fill="#fff"/><circle cx="42" cy="3" r=".7" fill="#fff"/>';
    } else if (sc === 'tower') {
      s += '<path d="M23 0.8 L25.2 6.4 L26.4 12.8 H19.6 L20.8 6.4 Z" fill="#fff" opacity=".88"/>'
        + '<rect x="17.4" y="6.2" width="11.2" height="1" fill="#fff" opacity=".9"/>'
        + '<rect x="15.6" y="10.2" width="14.8" height="1" fill="#fff" opacity=".8"/>'
        + '<path d="M20.8 12.8 Q23 9.8 25.2 12.8" fill="none" stroke="#000" stroke-opacity=".28" stroke-width="1.1"/>';
    } else if (sc === 'river') {
      s += '<circle cx="36" cy="3.4" r="2.1" fill="#fff" opacity=".88"/>'
        + '<path d="M2 8.2 H44" stroke="#fff" stroke-opacity=".85" stroke-width="1"/>'
        + '<path d="M0 11 Q5.75 9.4 11.5 11 T23 11 T34.5 11 T46 11" fill="none" stroke="#fff" stroke-opacity=".4" stroke-width="1"/>'
        + '<circle cx="13" cy="6.4" r="1.2" fill="#fff" opacity=".9"/><circle cx="20" cy="6.4" r="1.2" fill="#fff" opacity=".75"/><circle cx="27" cy="6.4" r="1.2" fill="#fff" opacity=".6"/>';
    } else {
      s += '<circle cx="37" cy="3.6" r="2" fill="#fff" opacity=".86"/>'
        + '<path d="M8 13 L12 5.4 L16 13 Z" fill="#fff" opacity=".55"/>'
        + '<path d="M17 13 L21 7 L25 13 Z" fill="#fff" opacity=".4"/>'
        + '<path d="M26 13 L30 4.6 L34 13 Z" fill="#fff" opacity=".5"/>';
    }
    return '<span class="pic">' + s + '</svg></span>';
  }

  /* ── 보드 중앙 밤하늘 여행 지도 일러스트(은은하게 — 글씨 가독성은 지킨다) ── */
  function bmCenterArt() {
    var stars = '';
    for (var i = 0; i < 26; i++) {
      var x = (i * 37 + 11) % 200, y = (i * 53 + 7) % 200, r = (i % 4) * 0.3 + 0.5;
      stars += '<circle cx="' + x + '" cy="' + y + '" r="' + r.toFixed(1) + '" fill="#fff8e1" opacity="' + (0.16 + (i % 3) * 0.12).toFixed(2) + '"/>';
    }
    return '<div class="bm-sky" aria-hidden="true"><svg viewBox="0 0 200 200" preserveAspectRatio="xMidYMid slice">'
      + '<defs><linearGradient id="bmSkyG" x1="0" y1="0" x2="0" y2="1">'
      + '<stop offset="0" stop-color="#241c52"/><stop offset=".55" stop-color="#352769"/><stop offset="1" stop-color="#5b2f6e"/></linearGradient>'
      + '<radialGradient id="bmSunG" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="#ffe9b0" stop-opacity=".55"/><stop offset="1" stop-color="#ffe9b0" stop-opacity="0"/></radialGradient></defs>'
      + '<rect width="200" height="200" fill="url(#bmSkyG)"/>' + stars
      + '<circle cx="154" cy="34" r="13" fill="url(#bmSunG)"/><circle cx="154" cy="34" r="8" fill="#fff3c4" opacity=".75"/>'
      + '<path d="M18 44 q7 -9 15 -3 q6 -8 14 0 q7 0 7 6 h-40 q0 -3 4 -3z" fill="#fff" opacity=".16"/>'
      + '<path d="M132 66 q5 -6 11 -2 q5 -6 11 0 q5 0 5 4 h-30 q0 -2 3 -2z" fill="#fff" opacity=".12"/>'
      + '<path d="M14 168 Q80 60 186 120" fill="none" stroke="#ffd9a0" stroke-opacity=".5" stroke-width="1.6" stroke-dasharray="4 5" stroke-linecap="round"/>'
      + '<path d="M146 96 l16 -8 -4 10 9 7 -11 -2 -5 10 -2 -11 -10 -1z" fill="#ffe4b0" opacity=".85" transform="rotate(24 152 100)"/>'
      + '<g opacity=".42"><path d="M46 92 a12 12 0 1 1 24 0 q0 8 -8 14 h-8 q-8 -6 -8 -14z" fill="#ffb6cd"/><path d="M54 110 h8 l2 5 h-12z" fill="#ffd282"/><path d="M52 92 q6 -8 12 0" stroke="#fff" stroke-width="1" fill="none"/></g>'
      + '<path d="M0 200 L0 176 L28 146 L48 168 L72 136 L98 170 L118 150 L146 182 L168 158 L200 190 L200 200 Z" fill="#1b1640" opacity=".72"/>'
      + '<path d="M72 136 L79 143 L72 147 L65 143 Z" fill="#fff" opacity=".35"/><path d="M28 146 L34 152 L28 156 L22 152 Z" fill="#fff" opacity=".28"/>'
      + '<path d="M0 190 q25 -8 50 0 t50 0 t50 0 t50 0 v10 h-200z" fill="#4a3a8a" opacity=".55"/>'
      + '<path d="M104 62 c-3 -4 -9 -2 -9 3 c0 4 6 8 9 11 c3 -3 9 -7 9 -11 c0 -5 -6 -7 -9 -3z" fill="#ff8fb0" opacity=".5"/>'
      + '</svg></div>';
  }

  /* ── 주사위 (진짜 정육면체 3D 큐브) ── */
  function bmDieFace(n) {
    var PIPS = { 1: [4], 2: [0, 8], 3: [0, 4, 8], 4: [0, 2, 6, 8], 5: [0, 2, 4, 6, 8], 6: [0, 2, 3, 5, 6, 8] };
    var v = Math.max(1, Math.min(6, Number(n) || 1)), on = PIPS[v], s = '';
    for (var i = 0; i < 9; i++) s += '<b' + (on.indexOf(i) >= 0 ? ' class="on"' : '') + '></b>';
    return s;
  }
  var BM_DIE_ROT = { 1: [0, 0], 2: [0, 180], 3: [0, 270], 4: [0, 90], 5: [270, 0], 6: [90, 0] };
  var BM_DIE_TILT = [-9, 15];
  function bmDieTiltOf(n) {
    var r = BM_DIE_ROT[Math.max(1, Math.min(6, Number(n) || 1))] || [0, 0];
    return [r[0] + BM_DIE_TILT[0], r[1] + BM_DIE_TILT[1]];
  }
  function bmDieRot(n) {
    var t = bmDieTiltOf(n);
    return 'rotateX(' + t[0] + 'deg) rotateY(' + t[1] + 'deg)';
  }
  function bmDieCube(n) {
    var s = '<span class="bm-cube" style="transform:' + bmDieRot(n) + '">';
    for (var k = 1; k <= 6; k++) s += '<i class="fc f' + k + '">' + bmDieFace(k) + '</i>';
    return s + '</span>';
  }
  function bmCubeSpin(cube) {
    var ax = 0, ay = 0, timer = 0, stopped = false;
    cube.style.transition = 'transform .12s linear';
    function tick() {
      if (stopped) return;
      ax += 210 + Math.random() * 230;
      ay += 250 + Math.random() * 280;
      var az = Math.random() * 52 - 26;
      cube.style.transform = 'rotateX(' + ax + 'deg) rotateY(' + ay + 'deg) rotateZ(' + az + 'deg)';
      timer = setTimeout(tick, 104);
    }
    tick();
    return {
      stop: function () { stopped = true; if (timer) clearTimeout(timer); timer = 0; },
      land: function (n) {
        stopped = true; if (timer) clearTimeout(timer); timer = 0;
        var t2 = bmDieTiltOf(n);
        var fx = t2[0] + 360 * Math.round((ax - t2[0]) / 360);
        var fy = t2[1] + 360 * Math.round((ay - t2[1]) / 360);
        cube.style.transition = 'transform .3s cubic-bezier(.2,1.6,.36,1)';
        cube.style.transform = 'rotateX(' + fx + 'deg) rotateY(' + fy + 'deg) rotateZ(0deg)';
      }
    };
  }

  /* ── 상태 ── */
  function bmBlank() {
    return {
      phase: 'setup', mode: 'local', turn: 0, dice: [1, 1], dbl: 0, busy: false, over: false, winner: -1,
      players: [], owners: {}, log: [], rageBonus: 0, forceDice: 0, forceCard: null, gid: '', rev: 0, ts: 0,
      mission: null,   /* v67: 💞 애정 미션 — 마지막 미션을 보드 아래 카드에 계속 보여 준다 */
      reason: '', kind: ''   /* v69: 승리 사유(🏆 보유 금액 3,000만 원 돌파! …) · 승리 종류(cash | bankrupt) */
    };
  }
  var BM = bmBlank();
  var bmFrom = '';                 /* 어디서 열었나 — 'game' | 'lot' | '' */

  /* ══════════════ 📱 각자 폰으로 실시간 같이 하기 (v66) — Supabase Realtime Broadcast + Presence ══════════════
     · 채널 `bluemarble:${S.code}` 하나로만 주고받는다. DB 마이그레이션 없음 · 게임 중 DB 쓰기 없음.
     · 지금 차례인 사람(actor)의 폰이 규칙을 진행하며 매 동작마다 전체 스냅샷(state)·주사위(roll)·
       연출(fx)·안내 팝업(modal)을 브로드캐스트한다. 상대 폰은 스냅샷을 그대로 적용해 같은 보드·
       지갑·로그·연출을 보여 주고, 자기 차례가 될 때까지 주사위 단추를 잠근다.
     · 새로고침·재입장: localStorage 백업(cd_bm_on_v1_<방>)으로 바로 이어 열고,
       sync_request → sync_state 로 상대의 최신 스냅샷을 받아 맞춘다(rev·ts 비교).
     · 혼자 테스트 방(solo-)에서는 채널을 열지 않고 온라인 모드를 잠근다. */
  function bmOnKey() { return 'cd_bm_on_v1_' + (S.code || ''); }
  var ON = {
    chan: null, joined: false, active: false, peerOnline: false, applying: false, mirroring: false,
    quiet: false, infoOpen: false, resultOpen: false, mirrorDice: false, pending: null,
    retryT: 0, lastPeerAt: 0, lobbyHint: '', finishRx: 0
  };
  function bmMyIdx() { return S.me === 'b' ? 1 : 0; }
  function bmIsMyTurn() {
    if (BM.mode === 'online') return BM.turn === bmMyIdx();
    if (BM.mode === 'ai') return !(BM.players[BM.turn] && BM.players[BM.turn].ai);
    return true;
  }
  function bmTurnText() {
    var p = BM.players || [];
    if (BM.over) return '🏆 ' + ((p[BM.winner] && p[BM.winner].name) || '') + ' 우승!';
    if (!p[BM.turn]) return '';
    var cur = p[BM.turn];
    if (BM.mode === 'online') {
      if (BM.turn === bmMyIdx()) return '🎲 ' + cur.em + ' ' + cur.name + '님 차례예요!';
      return cur.em + ' ' + cur.name + '님 차례예요...';
    }
    return cur.em + ' ' + cur.name + ' 차례';
  }
  function bmOnChanName() { return 'bluemarble:' + (S.code || ''); }
  function bmPresenceText() {
    if (isSolo()) return '🧪 혼자 테스트 중';
    if (!ON.joined) return '🟡 연결 중…';
    if (ON.peerOnline) return '🟢 ' + nameOf(partnerSide()) + '님 접속 중';
    return '⏳ 상대방 대기 중';
  }
  function bmUpdatePresenceUi() {
    var t = bmPresenceText();
    var els = document.querySelectorAll('[data-bm-presence]');
    for (var i = 0; i < els.length; i++) if (els[i].textContent !== t) els[i].textContent = t;
    var hint = document.getElementById('bmLobbyHint');
    if (hint) hint.textContent = ON.lobbyHint || '';
  }
  function bmOnlineConnect() {
    if (!sb || !S.code || isSolo()) return;
    if (ON.chan && ON.joined) return;
    if (ON.chan) { try { sb.removeChannel(ON.chan); } catch (e) {} ON.chan = null; ON.joined = false; }
    var ch = sb.channel(bmOnChanName(), { config: { broadcast: { self: false }, presence: { key: S.me } } });
    ['hello', 'sync_request', 'sync_state', 'state', 'roll', 'fx', 'modal', 'bye', 'mission', 'finish', 'over', 'chat', 'chat_log'].forEach(function (ev) {
      ch.on('broadcast', { event: ev }, function (msg) { bmOnlineOnMsg(ev, msg); });
    });
    ch.on('presence', { event: 'sync' }, function () { bmOnlinePresence(ch); });
    ch.subscribe(function (status) {
      if (status === 'SUBSCRIBED') {
        ON.joined = true;
        try { var tr = ch.track({ side: S.me, name: nameOf(S.me), at: Date.now() }); if (tr && tr.catch) tr.catch(function () {}); } catch (e) {}
        bmUpdatePresenceUi();
        if (ON.active) {
          bmSend('hello', { from: S.me, gid: BM.gid || '', playing: BM.mode === 'online' && BM.phase === 'play' });
          setTimeout(function () { if (ON.active) bmSend('sync_request', { from: S.me }); }, 350);
        }
      } else if (status === 'CHANNEL_ERROR' || status === 'TIMED_OUT' || status === 'CLOSED') {
        ON.joined = false; ON.peerOnline = false;
        bmUpdatePresenceUi();
        clearTimeout(ON.retryT);
        ON.retryT = setTimeout(function () {
          var ov = document.getElementById('bmOv');
          if (ov && !ov.hidden && !isSolo() && S.code) bmOnlineConnect();
        }, 3500);
      }
    });
    ON.chan = ch;
  }
  function bmOnlineDisconnect() {
    clearTimeout(ON.retryT);
    if (ON.chan) { try { sb.removeChannel(ON.chan); } catch (e) {} }
    ON.chan = null; ON.joined = false; ON.peerOnline = false;
    bmUpdatePresenceUi();
  }
  function bmOnlinePresence(ch) {
    try {
      var st = (ch && ch.presenceState) ? ch.presenceState() : {};
      var want = partnerSide(), found = false;
      Object.keys(st || {}).forEach(function (k) {
        (st[k] || []).forEach(function (m) { if (m && m.side === want) found = true; });
      });
      ON.peerOnline = found;
    } catch (e) { ON.peerOnline = false; }
    if (ON.peerOnline) ON.lastPeerAt = Date.now();
    bmUpdatePresenceUi();
  }
  function bmSend(ev, payload) {
    if (!ON.chan) return false;
    try {
      var pr = ON.chan.send({ type: 'broadcast', event: ev, payload: payload || {} });
      if (pr && pr.catch) pr.catch(function () {});
      return true;
    } catch (e) { return false; }
  }
  function bmSnap() {
    var p = (BM.players || []).map(function (pl) {
      return { name: pl.name, em: pl.em, ai: !!pl.ai, cash: pl.cash, pos: pl.pos, skip: pl.skip || 0, debt: Math.max(0, Math.round(Number(pl.debt) || 0)), loans: Math.max(0, Math.floor(Number(pl.loans) || 0)) };
    });
    return {
      v: 1, gid: BM.gid || '', rev: BM.rev || 0, ts: BM.ts || Date.now(),
      mode: 'online', phase: BM.phase, turn: BM.turn,
      dice: (BM.dice || [1, 1]).slice(), dbl: BM.dbl || 0,
      over: !!BM.over, winner: BM.winner == null ? -1 : BM.winner,
      reason: BM.reason || '', kind: BM.kind || '',
      players: p, owners: bmNormOwners(BM.owners || {}), log: (BM.log || []).slice(0, 40),
      mission: BM.mission ? { mid: BM.mission.mid || '', from: Number(BM.mission.from) || 0, to: Number(BM.mission.to) || 0,
        text: BM.mission.text || '', place: BM.mission.place || '', done: !!BM.mission.done } : null
    };
  }
  function bmSnapOk(s) {
    return !!(s && s.v === 1 && s.mode === 'online' && Array.isArray(s.players) && s.players.length === 2 && (s.phase === 'play' || s.phase === 'lobby'));
  }
  function bmNormMission(m) {
    if (!m || typeof m !== 'object' || !m.text) return null;
    return { mid: String(m.mid || ''), from: m.from === 1 || m.from === '1' || m.from === 'b' ? 1 : 0,
      to: m.to === 1 || m.to === '1' || m.to === 'b' ? 1 : 0, text: String(m.text), place: String(m.place || ''), done: !!m.done };
  }
  function bmSaveBackup(s) {
    try {
      if (!s || s.over || s.phase !== 'play') return;
      localStorage.setItem(bmOnKey(), JSON.stringify(s));
    } catch (e) {}
  }
  function bmClearBackup() { try { localStorage.removeItem(bmOnKey()); } catch (e) {} }
  function bmLoadBackup() {
    try {
      var raw = localStorage.getItem(bmOnKey());
      if (!raw) return null;
      var s = JSON.parse(raw);
      return (bmSnapOk(s) && s.phase === 'play' && !s.over) ? s : null;
    } catch (e) { return null; }
  }
  function bmApplySnap(s, render) {
    if (!bmSnapOk(s)) return false;
    ON.applying = true;
    var wasOver = !!BM.over, prevGid = BM.gid || '', prevPos = [];
    try {
      for (var q = 0; q < (BM.players || []).length; q++) prevPos.push(BM.players[q].pos);
      BM.mode = 'online'; BM.phase = s.phase === 'lobby' ? 'lobby' : 'play';
      BM.gid = s.gid || ''; BM.rev = s.rev || 0; BM.ts = s.ts || 0;
      BM.turn = s.turn === 1 ? 1 : 0; BM.dice = (s.dice || [1, 1]).slice(); BM.dbl = s.dbl || 0;
      BM.over = !!s.over; BM.winner = s.winner == null ? -1 : s.winner;
      BM.reason = s.reason ? String(s.reason) : ''; BM.kind = s.kind ? String(s.kind) : '';
      BM.busy = false; BM.rageBonus = 0; BM.forceDice = 0;
      BM.players = s.players.map(function (pl) {
        return { name: pl.name, em: pl.em, ai: !!pl.ai, cash: pl.cash, pos: pl.pos, skip: pl.skip || 0,
          debt: Math.max(0, Math.round(Number(pl.debt) || 0)), loans: Math.max(0, Math.floor(Number(pl.loans) || 0)) };
      });
      BM.owners = bmNormOwners(s.owners || {});
      BM.mission = bmNormMission(s.mission);
      BM.log = (s.log || []).slice(0, 40);
      if (BM.over) bmClearBackup(); else bmSaveBackup(s);
    } finally { ON.applying = false; }
    try { bmChatTrackGid(); } catch (e) {}   /* v74 — 상대가 새 판을 열면(gid 변경) 부루마불 톡도 새로 시작 */
    if (ON.resultOpen && (BM.gid !== prevGid || !BM.over)) { try { bmModalClose(); } catch (e) {} ON.resultOpen = false; }
    if (render === false) {
      bmPlaceTokens(); bmPaintLog();
      try {
        for (var i = 0; i < BM.players.length; i++) {
          if (prevPos[i] !== BM.players[i].pos) { bmTokHop(i); if (i === BM.turn) bmCellHit(BM.players[i].pos); }
        }
        if (BM.players[BM.turn]) bmSfx(BM.players[BM.turn].pos === 0 ? 'salary' : 'step');
      } catch (e) {}
    } else {
      bmRender();
      if (BM.over && !wasOver && ON.active) {
        setTimeout(function () { if (BM.over) bmResultModal(); }, 320);
      }
    }
    return true;
  }
  /* 내 쪽에서 상태가 바뀔 때마다 스냅샷을 만들어 보낸다 (차례인 사람의 폰에서만 불린다) */
  function bmOnlineSync(opts) {
    if (!ON.active || ON.applying || ON.mirroring) return;
    if (BM.mode !== 'online' || BM.phase !== 'play') return;
    opts = opts || {};
    BM.rev = (BM.rev || 0) + 1;
    BM.ts = Date.now();
    var snap = bmSnap();
    if (!BM.over) bmSaveBackup(snap); else bmClearBackup();
    bmSend('state', { from: S.me, snap: snap, render: opts.render !== false, walk: opts.walk == null ? null : opts.walk, reset: !!opts.reset });
  }
  function bmOnlineMirrorModal(title, body) {
    if (BM.mode !== 'online' || !ON.active || ON.applying || ON.mirroring) return;
    bmSend('modal', { from: S.me, title: title, body: body, gid: BM.gid || '' });
  }
  function bmOnlineOnMsg(ev, msg) {
    var p = (msg && msg.payload) || {};
    if (p.from && p.from === S.me) return;
    if (p.to && p.to !== S.me) return;
    if (ev === 'hello') { bmOnlinePresence(ON.chan); return; }
    if (ev === 'bye') { onBmBye(p); return; }
    if (ev === 'sync_request') { onBmSyncRequest(p); return; }
    if (ev === 'sync_state') { onBmSyncState(p); return; }
    if (ev === 'state') { onBmState(p); return; }
    if (ev === 'roll') { onBmRoll(p); return; }
    if (ev === 'fx') { onBmFx(p); return; }
    if (ev === 'modal') { onBmModal(p); return; }
    if (ev === 'mission') { onBmMission(p); return; }
    if (ev === 'finish' || ev === 'over') { onBmFinish(p, ev); return; }
    if (ev === 'chat') { onBmChat(p); return; }
    if (ev === 'chat_log') { onBmChatLog(p); return; }
  }
  /* v69 — 승리(finish / over) 브로드캐스트: state 스냅샷이 늦거나 빠져도 상대 폰에 똑같은 승리 화면을 띄운다 */
  function onBmFinish(p, ev) {
    if (!ON.active || BM.mode !== 'online' || BM.phase !== 'play') return;
    if (!BM.players || BM.players.length < 2) return;
    if (p.gid && BM.gid && p.gid !== BM.gid) return;
    ON.finishRx = (ON.finishRx || 0) + 1;
    var w = Number(p.winner) === 1 ? 1 : 0;
    BM.over = true; BM.winner = w;
    if (p.reason) BM.reason = String(p.reason);
    if (p.kind) BM.kind = String(p.kind);
    BM.busy = false;
    try { bmClearBackup(); } catch (e) {}
    try { bmRender(); } catch (e) {}
    if (!ON.resultOpen) {
      setTimeout(function () { if (BM.over && !ON.resultOpen && BM.winner === w) bmResultModal(); }, ev === 'over' ? 80 : 200);
    }
  }
  function bmOverlayOpen() { var ov = document.getElementById('bmOv'); return !!(ov && !ov.hidden); }
  function onBmSyncRequest(p) {
    if (!bmOverlayOpen()) return;
    if (BM.mode === 'online' && BM.phase === 'play' && ON.active) {
      bmSend('sync_state', { from: S.me, to: p.from, snap: bmSnap() });
      bmChatSendLog(p.from);   /* v74 — 새로고침·재입장한 상대에게 최근 부루마불 톡도 같이 보낸다 */
    } else if (BM.mode === 'online' && BM.phase === 'lobby') {
      bmSend('sync_state', { from: S.me, to: p.from, snap: null });
      bmChatSendLog(p.from);
    }
  }
  function onBmSyncState(p) {
    if (!bmOverlayOpen()) return;
    if (BM.mode === 'local' || BM.mode === 'ai') return;   /* 개인 대결 중엔 방해하지 않는다 */
    var s = p.snap;
    if (!s) {
      if (ON.active && BM.mode === 'online' && BM.phase === 'play' && !BM.over) {
        bmSend('state', { from: S.me, snap: bmSnap(), render: true, reset: false });
      } else if (BM.mode === 'online' && BM.phase === 'lobby') {
        ON.lobbyHint = '⏳ ' + nameOf(partnerSide()) + '님은 아직 시작한 판이 없어요 — 「🎲 새 게임 시작」을 눌러 보세요';
        bmUpdatePresenceUi();
      }
      return;
    }
    if (!bmSnapOk(s) || s.phase !== 'play') return;
    var haveGame = (ON.active && BM.mode === 'online' && BM.phase === 'play' && BM.gid);
    if (!haveGame) {
      ON.active = true; ON.lobbyHint = '';
      bmApplySnap(s, true);
      toast('📱 ' + nameOf(partnerSide()) + '님의 판에 합류했어요');
      return;
    }
    var mine = bmSnap();
    if (s.gid === mine.gid) {
      if (s.rev >= mine.rev) bmApplySnap(s, true);
      else bmSend('state', { from: S.me, to: p.from, snap: mine, render: true, reset: false });
      return;
    }
    if (s.over) { bmSend('state', { from: S.me, to: p.from, snap: mine, render: true, reset: false }); return; }
    if ((s.ts || 0) > (mine.ts || 0)) {
      ON.active = true;
      bmApplySnap(s, true);
      toast('📱 ' + nameOf(partnerSide()) + '님의 판에 합류했어요');
    } else {
      bmSend('state', { from: S.me, to: p.from, snap: mine, render: true, reset: false });
    }
  }
  function onBmState(p) {
    if (!bmOverlayOpen()) return;
    if (BM.mode === 'local' || BM.mode === 'ai') return;
    var s = p.snap;
    if (!bmSnapOk(s) || s.phase !== 'play') return;
    var haveGame = (ON.active && BM.mode === 'online' && BM.phase === 'play' && BM.gid);
    if (haveGame && !p.reset) {
      if (s.gid === BM.gid && s.rev <= (BM.rev || 0)) return;            /* 이미 아는 상태 */
      if (s.gid !== BM.gid && (s.ts || 0) < (BM.ts || 0)) return;        /* 내 판이 더 최신 */
    }
    if (ON.mirrorDice && p.render !== false) { ON.pending = p; return; }
    var wasMenu = !haveGame;
    ON.active = true;
    if (ON.infoOpen) { bmModalClose(); ON.infoOpen = false; }
    if (!bmApplySnap(s, p.render !== false)) return;
    if (wasMenu) toast('📱 ' + nameOf(partnerSide()) + '님이 시작한 부루마불 판에 합류했어요');
  }
  function onBmRoll(p) {
    if (!ON.active || BM.mode !== 'online' || BM.phase !== 'play') return;
    if (p.gid && BM.gid && p.gid !== BM.gid) return;
    if (ON.infoOpen) { bmModalClose(); ON.infoOpen = false; }
    try { bmRageCancel(); } catch (e) {}
    bmSfx('roll');
    ON.mirrorDice = true;
    bmDiceShow(p.d1, p.d2, p.bonus || 0, p.lbl || '').then(function () {
      ON.mirrorDice = false;
      var pend = ON.pending; ON.pending = null;
      if (pend) onBmState(pend);
    });
  }
  function onBmFx(p) {
    if (!ON.active) return;
    if (p.gid && BM.gid && p.gid !== BM.gid) return;
    if (p.kind === 'rage') {
      ON.mirroring = true;
      try { bmRageBlast(p.p, !!p.full); } finally { ON.mirroring = false; }
      return;
    }
    if (p.kind === 'buy' || p.kind === 'toast') {
      if (ON.infoOpen) { bmModalClose(); ON.infoOpen = false; }
      if (p.text) toast(p.text);
      if (p.cell != null) bmCellHit(p.cell);
    }
  }
  function onBmModal(p) {
    if (!ON.active || BM.mode !== 'online' || BM.phase !== 'play') return;
    if (BM.turn === bmMyIdx()) return;           /* 이미 내 차례로 넘어왔으면 지난 안내는 띄우지 않는다 */
    var el2 = bmModalEl();
    if (!el2) return;
    bmModalOpen(p.title || '', p.body || '', [{ label: '확인', cls: 'main' }]);
    ON.infoOpen = true;
    el2.onclick = function (ev) {
      var pick = bmUpAttr(ev.target, el2, 'data-bm-pick');
      if (pick === null) return;
      el2.onclick = null; bmModalClose(); ON.infoOpen = false;
    };
  }
  function onBmBye(p) {
    if (!ON.active) return;
    if (ON.infoOpen) { bmModalClose(); ON.infoOpen = false; }
    if (BM.mode === 'online') toast('👋 ' + nameOf(p.from === 'b' ? 'b' : 'a') + '님이 부루마불을 나갔어요');
  }
  /* 💞 애정 미션 카드 — '다 했어요' 완료 표시를 상대 폰과 맞춘다 */
  function onBmMission(p) {
    if (!BM.mission) return;
    if (p.mid && BM.mission.mid && p.mid !== BM.mission.mid) return;
    BM.mission.done = !!p.done;
    bmRenderMission();
    try { if (BM.mode === 'online' && !BM.over && BM.phase === 'play') bmSaveBackup(bmSnap()); } catch (e) {}
  }
  function bmMissionDone() {
    if (!BM.mission || BM.mission.done) return;
    BM.mission.done = true;
    try { bmSfx('key'); } catch (e) {}
    bmRenderMission();
    if (BM.mode === 'online' && ON.active) {
      /* 완료 표시는 가벼운 broadcast 로만 주고받는다 — 게임 상태 스냅샷(rev)은 건드리지 않는다 */
      bmSend('mission', { from: S.me, mid: BM.mission.mid || '', done: true, gid: BM.gid || '' });
      try { if (!BM.over && BM.phase === 'play') bmSaveBackup(bmSnap()); } catch (e) {}
    }
  }

  /* ══════════════ 💬 부루마불 톡 + 이모티콘 (v74) ══════════════
     · 부루마불이 쓰는 `bluemarble:${code}` 채널의 'chat' 브로드캐스트 하나로 두 폰이 바로 주고받는다(DB 쓰기 없음).
     · 보내면 보드 위 말풍선 토스트로 몇 초간 뜨고, ↕ 톡 시트에서 누적 대화를 다시 본다.
     · 이모티콘은 톡방의 🐻🐰 커플 스티커 12종 + 기본 이모티콘 24종 SVG(stickers.js)를 그대로 쓴다.
     · 혼자 테스트 방(solo-)에서는 채널 없이 내 화면에서만 동작한다. */
  var BM_CHAT_MAX = 80;
  var BM_CHAT_CHIPS = ['ㅋㅋㅋㅋ', '대박!', '좋아!', '아니야!', '한 번만 봐줘 🥺', '파산 위기 😱', '돈 내놔 💸', '화이팅!', '고마워 💕', '미안해 🙏'];
  var BM_CHAT_EMOJI = ['😂', '🥹', '😱', '😡', '🥳', '😎', '🤔', '💸', '🔥', '👏', '❤️', '🙏'];
  var BMC = { open: false, tab: 'couple', list: [], unread: 0, seq: 0, gid: '', built: false, toastQ: [], toastBusy: false, toastT: 0 };

  function bmChatWho(from) {
    var side = from === 'b' ? 'b' : 'a';
    var idx = side === 'b' ? 1 : 0;
    var pl = BM.players && BM.players[idx];
    return { side: side, idx: idx, name: (pl && pl.name) || nameOf(side), em: (pl && pl.em) || emojiOf(side) };
  }
  function bmChatSvg(sid) {
    try {
      if (sid && window.STICKER_SVG && Object.prototype.hasOwnProperty.call(window.STICKER_SVG, sid)) return window.STICKER_SVG[sid];
    } catch (e) {}
    return '';
  }
  function bmChatMid() { BMC.seq = (BMC.seq || 0) + 1; return S.me + '-' + Date.now().toString(36) + '-' + BMC.seq; }
  function bmChatClean(p) {
    if (!p || typeof p !== 'object') return null;
    var kind = p.kind === 'sticker' ? 'sticker' : 'text';
    var m = {
      mid: String(p.mid || '').slice(0, 64),
      from: p.from === 'b' ? 'b' : 'a',
      kind: kind,
      text: kind === 'text' ? String(p.text == null ? '' : p.text).replace(/\s+/g, ' ').trim().slice(0, BM_CHAT_MAX) : '',
      sid: kind === 'sticker' ? String(p.sid || '').slice(0, 48) : '',
      ts: Number(p.ts) || Date.now()
    };
    if (!m.mid) m.mid = 'r' + m.ts.toString(36) + Math.floor(Math.random() * 1679616).toString(36);
    if (kind === 'sticker') { if (!bmChatSvg(m.sid)) return null; }
    else if (!m.text) return null;
    return m;
  }
  function bmChatStopToast() {
    clearTimeout(BMC.toastT);
    BMC.toastQ = []; BMC.toastBusy = false;
    var host = document.getElementById('bmChatToast');
    if (host) { host.innerHTML = ''; host.classList.remove('on'); host.classList.remove('out'); }
  }
  function bmChatReset(closeSheet) {
    BMC.list = []; BMC.unread = 0;
    bmChatStopToast();
    if (closeSheet) bmChatClose();
    bmChatPaintList(false);
    bmChatPaintBar();
  }
  function bmChatTrackGid() {
    var g = BM.gid || '';
    if (BMC.gid !== g) {
      var had = !!BMC.gid;
      BMC.gid = g;
      if (had) { BMC.list = []; BMC.unread = 0; bmChatStopToast(); bmChatPaintList(false); bmChatPaintBar(); }
    }
  }
  function bmChatFind(mid) {
    for (var i = 0; i < BMC.list.length; i++) if (BMC.list[i].mid === mid) return true;
    return false;
  }
  function bmChatPush(m, opts) {
    m = bmChatClean(m); if (!m || bmChatFind(m.mid)) return false;
    BMC.list.push(m);
    if (BMC.list.length > 60) BMC.list = BMC.list.slice(-60);
    var mine = m.from === S.me;
    if (!mine && !BMC.open) BMC.unread = Math.min(99, (BMC.unread || 0) + 1);
    bmChatPaintList();
    bmChatPaintBar();
    var toast = opts && opts.toast != null ? !!opts.toast : !BMC.open;
    if (toast && bmOverlayOpen()) bmChatToastQ(m);
    return true;
  }
  function bmChatEmit(m) {
    if (BM.mode !== 'online' || !ON.active || !ON.joined || isSolo()) return;
    bmSend('chat', { from: S.me, mid: m.mid, kind: m.kind, text: m.text, sid: m.sid, ts: m.ts, gid: BM.gid || '' });
  }
  function bmChatSendText(text) {
    var t = String(text == null ? '' : text).replace(/\s+/g, ' ').trim().slice(0, BM_CHAT_MAX);
    if (!t) return false;
    var m = { mid: bmChatMid(), from: S.me, kind: 'text', text: t, sid: '', ts: Date.now() };
    bmChatPush(m, { toast: true });
    bmChatEmit(m);
    try { bmSfx('step'); } catch (e) {}
    return true;
  }
  function bmChatSendSticker(sid) {
    if (!bmChatSvg(sid)) return false;
    var m = { mid: bmChatMid(), from: S.me, kind: 'sticker', text: '', sid: sid, ts: Date.now() };
    bmChatPush(m, { toast: true });
    bmChatEmit(m);
    try { bmSfx('key'); } catch (e) {}
    return true;
  }
  function onBmChat(p) {
    if (!bmOverlayOpen()) return;
    if (p.gid && BM.gid && p.gid !== BM.gid) return;
    var m = bmChatClean(p); if (!m) return;
    bmChatPush(m, { toast: !BMC.open });
  }
  function bmChatSendLog(to) {
    if (!to || !BMC.list.length) return;
    bmSend('chat_log', { from: S.me, to: to, gid: BM.gid || '', list: BMC.list.slice(-30) });
  }
  function onBmChatLog(p) {
    if (!bmOverlayOpen()) return;
    if (p.gid && BM.gid && p.gid !== BM.gid) return;
    var arr = Array.isArray(p.list) ? p.list : [];
    for (var i = 0; i < arr.length; i++) {
      var m = bmChatClean(arr[i]);
      if (m) bmChatPush(m, { toast: false });
    }
  }
  function bmChatLastPreview() {
    if (!BMC.list.length) return '';
    var m = BMC.list[BMC.list.length - 1], w = bmChatWho(m.from);
    if (m.kind === 'sticker') return w.em + ' ' + w.name + ': 이모티콘';
    return w.em + ' ' + w.name + ': ' + m.text;
  }
  function bmChatPaintBadge() {
    var b = document.getElementById('bmChatBadge');
    if (b) { b.hidden = !BMC.unread; b.textContent = BMC.unread > 9 ? '9+' : String(BMC.unread || 0); }
  }
  function bmChatPaintBar() {
    var last = document.getElementById('bmChatLast');
    if (last) last.textContent = bmChatLastPreview() || '톡 · 이모티콘 보내기';
    var un = document.getElementById('bmChatUnread');
    if (un) { un.hidden = !BMC.unread; un.textContent = BMC.unread > 9 ? '9+' : String(BMC.unread || 0); }
    bmChatPaintBadge();
  }
  function bmChatMsgHtml(m) {
    var w = bmChatWho(m.from), mine = m.from === S.me;
    var d = new Date(m.ts || Date.now());
    var hh = ('0' + d.getHours()).slice(-2) + ':' + ('0' + d.getMinutes()).slice(-2);
    var bub = m.kind === 'sticker'
      ? '<div class="cm-bub sticker">' + bmChatSvg(m.sid) + '</div>'
      : '<div class="cm-bub">' + bmEsc(m.text) + '</div>';
    return '<div class="bm-cmsg ' + (mine ? 'me' : 'you') + ' p' + w.idx + '" data-mid="' + bmEsc(m.mid) + '">'
      + '<div class="cm-who"><b>' + bmEsc(w.em + ' ' + w.name) + '</b><em>' + hh + '</em></div>' + bub + '</div>';
  }
  function bmChatPaintList(scroll) {
    var list = document.getElementById('bmChatList'); if (!list) return;
    if (!BMC.list.length) {
      list.innerHTML = '<p class="bm-cs-empty">아직 나눈 톡이 없어요<br>🐻🐰 이모티콘이나 짧은 톡을 보내 보세요!</p>';
      return;
    }
    list.innerHTML = BMC.list.map(bmChatMsgHtml).join('');
    if (scroll !== false) list.scrollTop = list.scrollHeight + 200;
  }
  function bmChatTabDefs() {
    var pack = (window.STICKER_PACK && Array.isArray(window.STICKER_PACK.ids)) ? window.STICKER_PACK.ids : [];
    var all = Array.isArray(window.STICKER_LIST) ? window.STICKER_LIST : [];
    var couple = [], basic = [];
    all.forEach(function (pr) {
      if (!pr || !bmChatSvg(pr[0])) return;
      if (pack.indexOf(pr[0]) >= 0) couple.push(pr); else basic.push(pr);
    });
    return [
      { id: 'couple', label: '🐻🐰 커플 ' + couple.length, kind: 'sticker', items: couple },
      { id: 'basic', label: '😊 기본 ' + basic.length, kind: 'sticker', items: basic },
      { id: 'emoji', label: '⚡ 리액션', kind: 'emoji', items: [] }
    ];
  }
  function bmChatPaintTabs() {
    var tabs = document.getElementById('bmChatTabs');
    var defs = bmChatTabDefs();
    var cur = null;
    for (var i = 0; i < defs.length; i++) if (defs[i].id === BMC.tab) cur = defs[i];
    if (!cur) { cur = defs[0]; BMC.tab = cur.id; }
    if (tabs) {
      tabs.innerHTML = defs.map(function (t) {
        var on = t.id === BMC.tab;
        return '<button type="button" role="tab" aria-selected="' + (on ? 'true' : 'false') + '" class="bm-cs-tab' + (on ? ' on' : '') + '" data-bm-chattab="' + t.id + '">' + bmEsc(t.label) + '</button>';
      }).join('');
    }
    var grid = document.getElementById('bmChatSticks'); if (!grid) return;
    if (cur.kind === 'emoji') {
      grid.innerHTML = '<div class="bm-cs-emojis">' + BM_CHAT_EMOJI.map(function (e) {
        return '<button type="button" class="bm-cs-emoji" data-bm-chatemj="' + bmEsc(e) + '" aria-label="' + bmEsc(e) + ' 보내기">' + e + '</button>';
      }).join('') + '</div>';
    } else {
      grid.innerHTML = cur.items.map(function (pr) {
        return '<button type="button" class="bm-cs-stick" data-bm-chatst="' + bmEsc(pr[0]) + '" aria-label="' + bmEsc(pr[1]) + '">' + bmChatSvg(pr[0]) + '</button>';
      }).join('');
    }
  }
  function bmChatBuild() {
    if (BMC.built) return;
    var q = document.getElementById('bmChatQuick');
    if (!q) return;
    q.innerHTML = BM_CHAT_CHIPS.map(function (t) {
      return '<button type="button" class="bm-cs-chip" data-bm-chatqk="' + bmEsc(t) + '">' + bmEsc(t) + '</button>';
    }).join('');
    BMC.built = true;
    bmChatPaintTabs();
    bmChatPaintList(false);
  }
  function bmChatOpen() {
    bmChatBuild();
    var host = document.getElementById('bmChat'); if (!host || !BMC.built) return;
    BMC.open = true; BMC.unread = 0;
    host.hidden = false; host.classList.add('on'); host.setAttribute('aria-hidden', 'false');
    bmChatPaintList();
    bmChatPaintBar();
    bmUpdatePresenceUi();
    try { resetDocScroll(); } catch (e) {}
  }
  function bmChatClose() {
    var host = document.getElementById('bmChat');
    if (host) { host.hidden = true; host.classList.remove('on'); host.setAttribute('aria-hidden', 'true'); }
    var was = BMC.open;
    BMC.open = false;
    var inp = document.getElementById('bmChatInput');
    if (inp && document.activeElement === inp) { try { inp.blur(); } catch (e) {} }
    if (was) { try { applyKeyboardLayout(); } catch (e) {} }
  }
  function bmChatToastQ(m) {
    BMC.toastQ.push(m);
    if (BMC.toastQ.length > 4) BMC.toastQ = BMC.toastQ.slice(-4);
    if (!BMC.toastBusy) bmChatToastNext();
  }
  function bmChatToastNext() {
    var host = document.getElementById('bmChatToast');
    if (!host || !bmOverlayOpen()) { BMC.toastBusy = false; if (host) { host.innerHTML = ''; host.classList.remove('on', 'out'); } return; }
    var m = BMC.toastQ.shift();
    if (!m) { BMC.toastBusy = false; host.innerHTML = ''; host.classList.remove('on', 'out'); return; }
    BMC.toastBusy = true;
    var w = bmChatWho(m.from), mine = m.from === S.me;
    var bub = m.kind === 'sticker'
      ? '<div class="ct-bub sticker p' + w.idx + '">' + bmChatSvg(m.sid) + '</div>'
      : '<div class="ct-bub p' + w.idx + '">' + bmEsc(m.text) + '</div>';
    host.innerHTML = '<div class="ct-card ' + (mine ? 'me' : 'you') + ' p' + w.idx + '">'
      + '<span class="ct-who">' + bmEsc(w.em + ' ' + w.name) + '</span>' + bub + '</div>';
    host.classList.remove('on', 'out');
    void host.offsetWidth;
    host.classList.add('on');
    clearTimeout(BMC.toastT);
    BMC.toastT = setTimeout(function () {
      host.classList.remove('on'); host.classList.add('out');
      BMC.toastT = setTimeout(function () {
        host.classList.remove('out');
        bmChatToastNext();
      }, 220);
    }, 2200);
  }
  /* 온라인 모드로 들어가기 — 백업이 있으면 이어 열고, 없으면 로비(대기 화면) */
  function bmOnlineEnter() {
    if (isSolo()) { toast('🧪 혼자 테스트 모드에선 한 폰·AI 대결만 할 수 있어요'); return; }
    if (!ON.joined) bmOnlineConnect();
    ON.active = true; ON.lobbyHint = '';
    if (BM.mode === 'online' && BM.phase === 'play' && BM.gid && !BM.over) {
      bmRender(); bmSend('sync_request', { from: S.me }); return;
    }
    var b = bmLoadBackup();
    if (b) {
      bmApplySnap(b, true);
      toast('📱 지난 판을 이어서 열었어요 — 상대 상태를 확인하는 중…');
      bmSend('sync_request', { from: S.me });
      return;
    }
    BM = bmBlank(); BM.mode = 'online'; BM.phase = 'lobby';
    var emA = emojiOf('a') || '🐻', emB = emojiOf('b') || '🐰';
    if (emA === emB) { emA = '🐻'; emB = '🐰'; }
    BM.players = [
      { name: nameOf('a'), em: emA, ai: false, cash: BM_START_CASH, pos: 0, skip: 0 },
      { name: nameOf('b'), em: emB, ai: false, cash: BM_START_CASH, pos: 0, skip: 0 }
    ];
    bmRender();
    bmSend('sync_request', { from: S.me });
  }
  function bmOnlineLeave() { ON.active = false; ON.lobbyHint = ''; ON.mirrorDice = false; ON.pending = null; }
  function bmLobbyHtml() {
    var na = nameOf('a'), nb = nameOf('b');
    return '<div class="bm-menu bm-lobby">'
      + '<div class="bm-hero">'
      + '<div class="bm-hero-art" aria-hidden="true"><span>📱</span><i>🎲</i></div>'
      + '<h3>각자 폰으로 실시간 같이 하기</h3>'
      + '<p class="bm-hero-sub">두 사람이 각자 자기 휴대폰으로 이 화면을 열고 같은 방에 있으면, 같은 보드를 보며 차례대로 주사위를 굴려요.</p>'
      + '</div>'
      + '<div class="bm-oncard"><b data-bm-presence>' + bmEsc(bmPresenceText()) + '</b>'
      + '<span>' + bmEsc(na) + ' vs ' + bmEsc(nb) + ' · ' + bmEsc(na) + '님이 먼저 굴려요</span>'
      + '<em id="bmLobbyHint">' + bmEsc(ON.lobbyHint || '') + '</em></div>'
      + '<button type="button" class="bm-mode main" id="bmOnlineStart"><span class="me" aria-hidden="true">🎲</span>'
      + '<span class="mt">새 게임 시작</span><span class="md">누르는 순간 상대 폰에도 같은 판이 열려요</span></button>'
      + '<button type="button" class="bm-mode" id="bmOnlineRefresh"><span class="me" aria-hidden="true">🔄</span>'
      + '<span class="mt">상대 판 확인</span><span class="md">상대가 이미 시작한 판이 있으면 그 판에 합류해요</span></button>'
      + '<button type="button" class="bm-mode" id="bmOnlineBack"><span class="me" aria-hidden="true">⬅</span>'
      + '<span class="mt">모드 선택으로</span><span class="md">한 폰 같이 하기 · AI 대결</span></button>'
      + '</div>';
  }

  /* ── 화면 ── */
  function bmMenuHtml() {
    var na = nameOf('a'), nb = nameOf('b');
    var meN = nameOf(S.me), palN = nameOf(partnerSide());
    var solo = isSolo();
    return '<div class="bm-menu">'
      + '<div class="bm-hero">'
      + '<div class="bm-hero-art" aria-hidden="true"><span>🎲</span><i>🇰🇷</i></div>'
      + '<h3>커플 부루마불</h3>'
      + '<p class="bm-hero-sub">우리 둘 여행 보드 · 🐻 흑곰과 🐰 토끼가 🇰🇷 국내 여행지 22곳을 사 모아요</p>'
      + '</div>'
      + '<button type="button" class="bm-mode main" data-bm-mode="local"><span class="me" aria-hidden="true">' + bmEsc(emojiOf('a')) + bmEsc(emojiOf('b')) + '</span>'
      + '<span class="mt">같이 하기 <em>2인 한 폰</em></span><span class="md">' + bmEsc(na) + ' · ' + bmEsc(nb) + ' 번갈아 주사위 굴리기</span></button>'
      + '<button type="button" class="bm-mode' + (solo ? ' off' : '') + '" data-bm-mode="online"' + (solo ? ' aria-disabled="true"' : '') + '><span class="me" aria-hidden="true">📱</span>'
      + '<span class="mt">각자 폰으로 실시간 같이 하기 <em>2폰</em></span><span class="md"' + (solo ? '' : ' data-bm-presence') + '>' + bmEsc(solo ? '🧪 혼자 테스트 모드에선 한 폰·AI 대결만 할 수 있어요' : bmPresenceText()) + '</span></button>'
      + '<button type="button" class="bm-mode" data-bm-mode="ai"><span class="me" aria-hidden="true">🤖</span>'
      + '<span class="mt">AI 짝꿍과 대결 <em>1인</em></span><span class="md">' + bmEsc(meN) + ' vs ' + bmEsc(palN) + ' AI — 혼자서도 바로!</span></button>'
      + '<div class="bm-rules"><b>📜 놀이 방법</b><ul>'
      + '<li>🏆 <b>목표: 3,000만원 이상 또는 상대 파산</b> — 보유 금액(긴급 대출 빚은 차감)이 3,000만원을 넘으면 바로 승리!</li>'
      + '<li>🧳 출발을 지날 때마다 여행자금 <b>150만원</b>! 시작 자금은 1,000만원.</li>'
      + '<li>🏷️ 여행지에 도착하면 땅을 사고, 🏕️ 글램핑장 → 🏠 여행 숙소 → 🏨 리조트(3단계)까지 지어요. 통행료가 쑥쑥!</li>'
      + '<li>💞 상대 여행지에 들어가면 통행료를 내고 애정 미션 하나를 해요.</li>'
      + '<li>🇰🇷 100% 국내 여행지 — 국내 대표 10곳 · 숨은 알짜 10곳 · 🏝️ 특수 관광지 2곳(설악산 공룡능선 · 울릉도·독도).</li>'
      + '<li>🗝️ 여행 황금열쇠 · 💰 여행 적금 · 🏝️ 무인도(2턴 갇힘 · 차례마다 주사위를 굴려 <b>더블</b>이 나오면 탈출!) · 🚄 KTX 환승역(원하는 여행지로 이동).</li>'
      + '<li>🔥 주사위 단추를 <b>꾹 눌러</b> 게이지 100% <b>MAX RAGE!</b> → 불꽃·하트 폭발 + <b>보너스 +2칸</b>. 짧게 탭하면 가볍게 굴러가요.</li>'
      + '<li>📱 각자 폰으로 실시간 같이 하기 — 한쪽이 새 게임을 시작하면 상대 폰에도 같은 판이 바로 열려요.</li>'
      + '</ul></div>'
      + '</div>';
  }
  function bmOwnLegendHtml() {
    var cnt = [0, 0];
    for (var i = 0; i < BM_N; i++) { var o = BM.owners[i]; if (o && cnt[o.p] !== undefined) cnt[o.p]++; }
    var lg = [0, 1].map(function (k) {
      var pl = BM.players[k]; if (!pl) return '';
      return '<span class="lg p' + k + '"><i aria-hidden="true"></i><b>' + bmEsc(pl.em + ' ' + pl.name) + '</b><em>' + cnt[k] + '곳</em></span>';
    }).join('');
    return '<div class="bm-legend" aria-label="여행지 주인 안내">' + lg + '<span class="hint">테두리 색 = 주인</span></div>';
  }
  /* 💞 애정 미션 카드 (v67) — 보드·로고 아래 빈 공간에 계속 보이는 전용 배너.
     상대 여행지에 들어가 새 미션이 뜨기 전까지 남아 있고, '✓ 다 했어요' 로 완료 표시도 할 수 있다. */
  function bmMissionHtml() {
    var m = BM.mission;
    if (!m) {
      return '<div class="bm-mcard empty" id="bmMissionCard">'
        + '<div class="mc-top"><b class="mc-ttl">💞 애정 미션</b></div>'
        + '<p class="mc-none">상대 여행지에 들어가면 이곳에 미션이 떠서 계속 볼 수 있어요</p></div>';
    }
    var fp = BM.players[m.from], tp = BM.players[m.to];
    var fromTxt = fp ? (fp.em + ' ' + fp.name) : '여행자';
    var toTxt = tp ? (tp.em + ' ' + tp.name) : '여행자';
    return '<div class="bm-mcard' + (m.done ? ' done' : '') + '" id="bmMissionCard" data-mid="' + bmEsc(m.mid) + '">'
      + '<div class="mc-top"><b class="mc-ttl">💞 애정 미션</b>'
      + '<span class="mc-route">' + bmEsc(fromTxt) + ' → ' + bmEsc(toTxt) + (m.place ? ' · ' + bmEsc(m.place) : '') + '</span></div>'
      + '<p class="mc-text">' + bmEsc(m.text) + '</p>'
      + (m.done
        ? '<span class="mc-done on">✓ 완료!</span>'
        : '<button type="button" class="mc-done" id="bmMissionDone">✓ 다 했어요</button>')
      + '</div>';
  }
  function bmRenderMission() {
    var host = document.getElementById('bmMissionSlot');
    if (!host) return;
    host.innerHTML = bmMissionHtml();
  }
  /* v75 — 내 차례일 때 🏝️ 무인도에 갇혀 있으면 탈출 주사위 단추로 안내 */
  function bmRollBtnLabel() {
    var cur = BM.players && BM.players[BM.turn];
    return (cur && cur.skip > 0) ? '🏝️ 탈출 주사위 굴리기' : '🎲 주사위 굴리기';
  }
  function bmPlayHtml() {
    var p = BM.players || [];
    var me = BM.turn;
    var mine = bmIsMyTurn();
    var overTxt = bmEsc(bmTurnText());
    var wallets = p.map(function (pl, idx) {
      var debt = Math.max(0, Math.round(Number(pl.debt) || 0));
      return '<div class="bm-wal p' + (idx === 1 ? 1 : 0) + (idx === me ? ' on' : '') + '"><b>' + bmEsc(pl.em + ' ' + pl.name) + '</b><span>' + bmWon(pl.cash) + '</span>'
        + (debt > 0 ? '<i class="bm-wdebt">💳 -' + bmWon(debt) + '</i>' : '') + '</div>';
    }).join('');
    var logs = BM.log.slice(0, 3).map(function (t) { return '<p>' + bmEsc(t) + '</p>'; }).join('');
    var btnTxt = BM.over ? '게임 끝' : (mine ? bmRollBtnLabel() : (BM.mode === 'online' && p[me] ? ('⏳ ' + p[me].em + ' ' + p[me].name + '님 차례...') : '⏳ 상대 차례'));
    var dis = (BM.busy || BM.over || !mine) ? ' disabled' : '';
    var center = '<div class="bm-center">'
      + bmCenterArt()
      + '<div class="bm-turn" id="bmTurnTxt">' + overTxt + '</div>'
      + '<div class="bm-dices" id="bmDices"><span class="bm-die" id="bmDie0" role="img" aria-label="주사위 ' + BM.dice[0] + '">' + bmDieCube(BM.dice[0]) + '</span><span class="bm-die" id="bmDie1" role="img" aria-label="주사위 ' + BM.dice[1] + '">' + bmDieCube(BM.dice[1]) + '</span></div>'
      + '<div class="bm-rollbox" id="bmRollBox">'
      + '<span class="bm-rage-meter" aria-hidden="true"><i id="bmRageFill"></i></span>'
      + '<span class="bm-rage-max" id="bmRageMax" aria-hidden="true">🔥 MAX RAGE!</span>'
      + '<button type="button" class="bm-roll" id="bmRoll"' + dis + '>' + btnTxt + '</button>'
      + '</div>'
      + '<div class="bm-wallets">' + wallets + '</div>'
      + '<div class="bm-logbox" id="bmLogBox">' + logs + '</div>'
      + '</div>';
    var note = (BM.mode === 'ai') ? '🤖 AI 짝꿍과 대결 중 · 내 차례에만 주사위를 굴려요'
      : (BM.mode === 'online' ? ('📱 각자 폰 실시간 대전 · <span data-bm-presence>' + bmEsc(bmPresenceText()) + '</span> · 내 차례에만 굴려요')
        : '👥 2인 한 폰 · 차례가 되면 폰을 넘겨 주세요');
    var chatbar = '<div class="bm-chatbar" id="bmChatBar">'
      + '<button type="button" class="bm-chat-open" id="bmChatOpen" aria-label="부루마불 톡 · 이모티콘 열기"><span class="ic" aria-hidden="true">💬</span>'
      + '<span class="last" id="bmChatLast">' + bmEsc(bmChatLastPreview() || '톡 · 이모티콘 보내기') + '</span>'
      + '<span class="unread" id="bmChatUnread"' + (BMC.unread ? '' : ' hidden') + '>' + bmEsc(BMC.unread > 9 ? '9+' : String(BMC.unread || '')) + '</span></button>'
      + '<button type="button" class="bm-chat-qk" data-bm-chatqk="😂" aria-label="😂 보내기">😂</button>'
      + '<button type="button" class="bm-chat-qk" data-bm-chatqk="❤️" aria-label="❤️ 보내기">❤️</button>'
      + '<button type="button" class="bm-chat-qk" data-bm-chatqk="😱" aria-label="😱 보내기">😱</button>'
      + '</div>';
    return '<div class="bm-play">'
      + bmOwnLegendHtml()
      + '<div class="bm-board" id="bmBoard">' + bmBoardHtml() + center + '</div>'
      + '<div class="bm-goalbar" id="bmGoal">🏆 목표: 3,000만원 이상 또는 상대 파산</div>'
      + chatbar
      + '<div class="bm-foot">'
      + '<button type="button" id="bmShare">📤 톡방에 공유</button>'
      + '<button type="button" id="bmRestart">🔄 새 게임</button>'
      + '<button type="button" class="danger" id="bmQuit">그만두기</button>'
      + '</div>'
      + '<p class="bm-note">' + note + '</p>'
      + '<div class="bm-mission-slot" id="bmMissionSlot">' + bmMissionHtml() + '</div>'
      + '</div>';
  }
  function bmBoardHtml() {
    var html = '';
    for (var i = 0; i < BM_N; i++) {
      var info = bmInfo(i), own = BM.owners[i], pos = bmPos(i);
      var cls = 'bm-cell';
      if (info.kind === 'st' && info.tier === 1) cls += ' t1';
      if (info.kind === 'gold') cls += ' gold';
      if (info.kind === 'start' || info.kind === 'cancel' || info.kind === 'transit' || info.kind === 'savings') cls += ' corner';
      if (own) cls += ' p' + own.p + ' own';
      var body = '', tip = '';
      if (info.kind === 'st' || info.kind === 'gold') {
        var sub = own ? bmUpgBadge(own, info) : bmWon(info.price);
        var subCls = 'pr' + (own ? (' p' + own.p + ' lv' + (info.kind === 'gold' ? ' gold' : '')) : '');
        var ownerNm = own && BM.players[own.p] ? (BM.players[own.p].em + ' ' + BM.players[own.p].name) : '';
        tip = own
          ? (info.full + ' · ' + ownerNm + ' · ' + (info.kind === 'gold' ? ('🏝️ 특수 관광지 (증축 불가 · 보유 수 비례 통행료 ×' + bmOwnerGoldCount(bmOwnerIdx(own)) + ')') : BM_UPG[Math.min(BM_MAX_LV, Number(own.lv) || 0)].name) + ' · 통행료 ' + bmWon(bmTollOf(i)) + '원')
          : (info.full + (info.kind === 'gold' ? ' · 🏝️ 특수 관광지(증축 불가 · 보유 수 비례 통행료)' : '') + ' · 매입가 ' + bmWon(info.price) + '원 · 통행료 ' + bmWon(info.toll) + '원');
        body = bmPicSvg(info)
          + '<span class="nm' + (info.name.length >= 4 ? ' long' : '') + '">' + bmEsc(info.name) + '</span>'
          + (own ? '<span class="ot">' + bmEsc(bmOwnerTag(own.p)) + '</span>' : '<span class="pk">' + bmEsc(info.kind === 'gold' ? '🏝️' + info.sub : info.sub) + '</span>')
          + '<span class="' + subCls + '" title="' + bmEsc(tip) + '">' + sub + '</span>';
      } else {
        body = '<span class="em">' + info.em + '</span><span class="sp">' + bmEsc(info.short) + '</span>';
        tip = info.full;
      }
      html += '<div class="' + cls + '" data-bm-cell="' + i + '"' + (own ? ' data-own="' + own.p + '"' : '') + ' title="' + bmEsc(tip) + '" style="grid-row:' + (pos[0] + 1) + ';grid-column:' + (pos[1] + 1) + '">'
        + '<i class="bar" style="background:' + (own ? bmOwnerColor(own.p) : info.color) + '"></i>' + body + '</div>';
    }
    var players = (BM.players || []).map(function (pl, idx) {
      return '<span class="bm-tok ' + (idx === 1 ? 'p1' : 'p0') + '" data-bm-tok="' + idx + '">' + bmEsc(pl.em) + '</span>';
    }).join('');
    html += '<div class="bm-toks" id="bmToks">' + players + '</div>';
    return html;
  }
  function bmPlaceTokens() {
    var box = document.getElementById('bmToks');
    if (!box || !BM.players) return;
    var occ = {};
    for (var q = 0; q < BM.players.length; q++) occ[BM.players[q].pos || 0] = 1;
    var cells = document.querySelectorAll('[data-bm-cell]');
    for (var c2 = 0; c2 < cells.length; c2++) {
      cells[c2].classList.toggle('here', !!occ[Number(cells[c2].getAttribute('data-bm-cell'))]);
    }
    for (var idx = 0; idx < BM.players.length; idx++) {
      var el2 = box.querySelector('[data-bm-tok="' + idx + '"]');
      if (!el2) continue;
      var rc = bmPos(BM.players[idx].pos || 0);
      el2.style.left = (((rc[1] + 0.5) / 8 * 100) + (idx === 0 ? -3.0 : 3.0)) + '%';
      el2.style.top = (((rc[0] + 0.5) / 8 * 100) + 2.4) + '%';
    }
  }
  function bmFit() {
    var b = document.getElementById('bmBoard');
    if (!b) return;
    var w = b.clientWidth || 0;   /* 안쪽 여백 10 + 칸 사이 14(2×7) 를 뺀 8칸 한 칸의 실제 크기 */
    if (w > 0) b.style.setProperty('--cs', (Math.max(24, (w - 24) / 8)).toFixed(2) + 'px');
  }
  function bmRender() {
    var body = document.getElementById('bmBody');
    if (!body) return;
    try { bmRageCancel(); } catch (e) {}
    body.innerHTML = BM.phase === 'play' ? bmPlayHtml() : (BM.phase === 'lobby' ? bmLobbyHtml() : bmMenuHtml());
    var roll = document.getElementById('bmRoll');
    if (roll) bindBmRageBtn(roll);
    bmPlaceTokens();
    bmFit();
    bmUpdateSndBtn();
    bmUpdatePresenceUi();
    bmChatPaintBar();
  }
  function bmSync() { bmRender(); }

  /* ── 모달 ── */
  function bmModalEl() {
    var el2 = document.getElementById('bmModal');
    return el2;
  }
  function bmModalOpen(title, body, buttons, rowCls) {
    var el2 = bmModalEl();
    if (!el2) return;
    var btns = (buttons || []).map(function (b, i) {
      return '<button type="button" data-bm-pick="' + i + '" class="' + (b.cls || '') + '"' + (b.dis ? ' disabled' : '') + '>' + b.label + '</button>';
    }).join('');
    el2.innerHTML = '<div class="bm-card"><h4>' + title + '</h4><div class="bm-mbody">' + body + '</div><div class="row' + (rowCls ? ' ' + rowCls : '') + '">' + btns + '</div></div>';
    el2.classList.add('on');
  }
  function bmModalClose() {
    var el2 = bmModalEl();
    if (el2) { el2.onclick = null; el2.classList.remove('on'); el2.classList.remove('bm-mapmode'); el2.innerHTML = ''; }
    var board = document.getElementById('bmBoard');
    if (board) {
      board.classList.remove('bm-picking');
      var ps = board.querySelectorAll('.bm-cell.pickable');
      for (var c = 0; c < ps.length; c++) ps[c].classList.remove('pickable');
    }
  }
  function bmAsk(title, body, buttons) {
    /* 📱 2폰 대전 — 내 화면에 뜺는 안내·선택 팝업을 상대 폰에도 같은 내용으로 보낸다 */
    if (BM.mode === 'online' && ON.active && !ON.applying && !ON.mirroring && !ON.quiet) {
      bmSend('modal', { from: S.me, title: title, body: body, gid: BM.gid || '' });
    }
    return new Promise(function (resolve) {
      var el2 = bmModalEl();
      if (!el2) { resolve(0); return; }
      bmModalOpen(title, body, buttons);
      el2.onclick = function (ev) {
        var pick = bmUpAttr(ev.target, el2, 'data-bm-pick');
        if (pick === null) return;
        el2.onclick = null;
        bmModalClose();
        resolve(Number(pick));
      };
    });
  }

  /* ── 소리 (흑곰팡 효과음 설정 SND.sfxOn 을 따른다) ── */
  function bmSfx(kind) {
    if (!SND.sfxOn) return;
    var c = null;
    try { c = sndCtx(); } catch (e) { c = null; }
    if (!c) return;
    var t = c.currentTime + 0.01;
    try {
      if (kind === 'roll') {
        [523.25, 659.25, 783.99, 659.25].forEach(function (f, i) { sndBeep(f, t + i * 0.07, 0.07, 0.16, 'square'); });
      } else if (kind === 'land') {
        sndBeep(196, t, 0.16, 0.34, 'triangle');
        sndBeep(783.99, t + 0.05, 0.2, 0.2, 'sine');
      } else if (kind === 'step') {
        sndBeep(880, t, 0.05, 0.1, 'triangle');
      } else if (kind === 'buy') {
        [523.25, 659.25, 783.99].forEach(function (f, i) { sndBeep(f, t + i * 0.06, 0.18, 0.26, 'triangle'); });
      } else if (kind === 'pay') {
        sndBeep(392, t, 0.14, 0.24, 'triangle');
        sndBeep(293.66, t + 0.09, 0.18, 0.2, 'triangle');
      } else if (kind === 'key') {
        [1046.5, 1318.51, 1567.98].forEach(function (f, i) { sndBeep(f, t + i * 0.06, 0.16, 0.2, 'sine'); });
      } else if (kind === 'salary') {
        [659.25, 880, 1108.73].forEach(function (f, i) { sndBeep(f, t + i * 0.06, 0.18, 0.24, 'triangle'); });
      } else if (kind === 'rage') {
        var o = c.createOscillator(), g = c.createGain();
        o.type = 'sawtooth';
        o.frequency.setValueAtTime(120, t);
        o.frequency.exponentialRampToValueAtTime(880, t + 0.34);
        g.gain.setValueAtTime(0.0001, t);
        g.gain.exponentialRampToValueAtTime(0.32, t + 0.03);
        g.gain.exponentialRampToValueAtTime(0.0001, t + 0.42);
        o.connect(g); g.connect(SND.sfxGain);
        o.start(t); o.stop(t + 0.46);
        sndBeep(1567.98, t + 0.3, 0.3, 0.3, 'triangle');
        sndBeep(2093, t + 0.34, 0.34, 0.2, 'sine');
      } else if (kind === 'start') {
        [523.25, 659.25, 783.99, 1046.5].forEach(function (f, i) { sndBeep(f, t + i * 0.07, 0.24, 0.26, 'triangle'); });
      } else if (kind === 'win') {
        [783.99, 1046.5, 1318.51, 1567.98].forEach(function (f, i) { sndBeep(f, t + i * 0.08, 0.3, 0.32, 'triangle'); });
        sndBeep(2093, t + 0.36, 0.5, 0.16, 'sine');
      }
    } catch (e) {}
  }
  function bmUpdateSndBtn() {
    updateSndBtns();
  }

  /* ── 주사위 굴림 연출 ── */
  function bmSparkBurst(box, label, dbl) {
    if (!box) return;
    var fx = document.createElement('span');
    fx.className = 'bm-fx' + (dbl ? ' dbl' : '');
    fx.setAttribute('aria-hidden', 'true');
    var glow = document.createElement('span');
    glow.className = 'bm-glow';
    glow.setAttribute('aria-hidden', 'true');
    box.appendChild(glow);
    var html = '<span class="w"></span><i class="bigstar">★</i><span class="rg a"></span><span class="rg b"></span>' + (dbl ? '<span class="rg c"></span>' : '');
    var n = dbl ? 26 : 20;
    for (var i = 0; i < n; i++) {
      var kind = '', ch = '';
      if (i % 4 === 1) { kind = ' hr'; ch = '❤'; }
      else if (i % 4 === 3) { kind = ' st'; ch = '★'; }
      html += '<i class="sp' + kind + '" style="--a:' + Math.round(i * (360 / n) + (i % 3) * 7) + 'deg; --d:' + (54 + (i % 4) * 17) + 'px">' + ch + '</i>';
    }
    if (label) {
      /* v75 — 긴 무인도 문구는 두 줄로 줄바꿈하되, 끝의 「3 + 3 = 6」 계산식은 통째로 붙여 둔다 */
      var lab = String(label).replace(/(\d+(?: \+ \d+)+ = \d+)$/, '<span class="nw">$1</span>');
      html += '<em' + (String(label).length > 16 ? ' class="long"' : '') + '>' + lab + '</em>';
    }
    fx.innerHTML = html;
    box.appendChild(fx);
    setTimeout(function () {
      if (fx.parentNode) fx.parentNode.removeChild(fx);
      if (glow.parentNode) glow.parentNode.removeChild(glow);
    }, 1080);
  }
  function bmBoardWave() {
    var b = document.getElementById('bmBoard');
    if (!b) return;
    var w = document.createElement('span');
    w.className = 'bm-wave';
    w.setAttribute('aria-hidden', 'true');
    b.appendChild(w);
    setTimeout(function () { if (w.parentNode) w.parentNode.removeChild(w); }, 720);
  }
  function bmDiceShow(d1, d2, bonus, customLbl) {
    return new Promise(function (resolve) {
      var box = document.getElementById('bmDices');
      var e0 = document.getElementById('bmDie0'), e1 = document.getElementById('bmDie1');
      var btn = document.getElementById('bmRoll');
      var dbl = (d1 === d2);
      var alive = function () { return !!(e0 && e1 && e0.isConnected && e1.isConnected); };
      if (!box || !e0 || !e1) { resolve(); return; }
      var c0 = e0.querySelector('.bm-cube'), c1 = e1.querySelector('.bm-cube');
      var s0 = c0 ? bmCubeSpin(c0) : null, s1 = c1 ? bmCubeSpin(c1) : null;
      e0.classList.remove('land'); e1.classList.remove('land');
      e0.classList.add('rolling'); e1.classList.add('rolling');
      box.classList.add('roll');
      var ctr = box.parentNode;
      if (ctr && ctr.classList) ctr.classList.add('rolling');
      if (btn) { btn.classList.add('rolling'); btn.textContent = '🎲 또르르…'; }
      setTimeout(function () {
        if (!alive()) {
          if (s0) s0.stop(); if (s1) s1.stop();
          box.classList.remove('roll');
          var c2 = box.parentNode;
          if (c2 && c2.classList) c2.classList.remove('rolling');
          resolve(); return;
        }
        if (s0) s0.land(d1); if (s1) s1.land(d2);
        e0.setAttribute('aria-label', '주사위 ' + d1);
        e1.setAttribute('aria-label', '주사위 ' + d2);
        e0.classList.remove('rolling'); e1.classList.remove('rolling');
        e0.classList.add('land'); e1.classList.add('land');
        box.classList.remove('roll');
        var ctr2 = box.parentNode;
        if (ctr2 && ctr2.classList) ctr2.classList.remove('rolling');
        var sum = d1 + d2 + (bonus || 0);
        var lbl;
        if (customLbl) lbl = customLbl;                        /* v75 — 🏝️ 무인도 탈출 결과 문구 */
        else if (bonus) lbl = '🔥 ' + d1 + ' + ' + d2 + ' + ' + bonus + ' = ' + sum;
        else if (dbl) lbl = '🎉 더블! ' + d1 + ' + ' + d2 + ' = ' + sum;
        else lbl = '🎲 ' + d1 + ' + ' + d2 + ' = ' + sum;
        bmSparkBurst(box, lbl, dbl || !!bonus);
        bmSfx('land');
        if (dbl) setTimeout(function () { bmSfx('key'); }, 130);
        bmBoardWave();
        var b = document.getElementById('bmBoard');
        if (b) {
          b.classList.remove('shake', 'flash'); void b.offsetWidth;
          b.classList.add('shake', 'flash');
          setTimeout(function () { if (b.classList) b.classList.remove('flash'); }, 520);
          setTimeout(function () { if (b.classList) b.classList.remove('shake'); }, 440);
        }
        if (dbl) {
          setTimeout(function () {
            if (!alive()) return;
            e0.classList.remove('land'); e1.classList.remove('land');
            void e0.offsetWidth;
            e0.classList.add('land'); e1.classList.add('land');
          }, 200);
        }
        setTimeout(function () {
          if (e0) e0.classList.remove('land');
          if (e1) e1.classList.remove('land');
          if (btn) { btn.classList.remove('rolling'); btn.textContent = '🚄 이동 중…'; }
          resolve();
        }, dbl ? 430 : 380);
      }, 780);
    });
  }
  function bmTokHop(idx) {
    var box = document.getElementById('bmToks');
    if (!box) return;
    var el2 = box.querySelector('[data-bm-tok="' + idx + '"]');
    if (!el2) return;
    el2.classList.remove('hop');
    void el2.offsetWidth;
    el2.classList.add('hop');
    setTimeout(function () { if (el2 && el2.classList) el2.classList.remove('hop'); }, 380);
  }
  function bmCellHit(pos) {
    var c = document.querySelector('.bm-cell[data-bm-cell="' + pos + '"]');
    if (!c) return;
    c.classList.remove('hit');
    void c.offsetWidth;
    c.classList.add('hit');
    setTimeout(function () { if (c && c.classList) c.classList.remove('hit'); }, 420);
  }

  /* ── 🔥 레이지(Rage) 충전 주사위 ──
     꾹 누르면 0→1100ms 동안 0→100% 차오르고(노랑 → 주황 → 붉은 불꽃 MAX),
     100% 도달 뒤 손을 떼면 🔥 MAX RAGE! 불꽃·하트 폭발 + 보너스 +2칸.
     짧게 탭하면 15~35%에서 가벼운 링·스파크만 있고 바로 굴러간다(MAX·화면 흔들림·합성음 없음). */
  var BM_RAGE_MS = 1100;
  var BM_RAGE_TAP_MIN = 0.15;
  var BM_RAGE_TAP_MAX = 0.35;
  var bmRage = { on: false, hold: false, p: 0, t0: 0, dur: BM_RAGE_MS, raf: 0, rafType: 'raf', maxed: false };
  function bmRageNow() { return (typeof performance !== 'undefined' && performance.now) ? performance.now() : Date.now(); }
  function bmRageTick(fn) { try { bmRage.rafType = 'raf'; return requestAnimationFrame(fn); } catch (e) { bmRage.rafType = 'to'; return setTimeout(fn, 16); } }
  function bmRageStopTick(id) { if (!id) return; if (bmRage.rafType === 'to') { try { clearTimeout(id); } catch (e) {} } else { try { cancelAnimationFrame(id); } catch (e) {} } }
  function bmRageEls() {
    return {
      box: document.getElementById('bmRollBox'),
      btn: document.getElementById('bmRoll'),
      fill: document.getElementById('bmRageFill'),
      board: document.getElementById('bmBoard')
    };
  }
  function bmRageMix(a, b, t) {
    return 'rgb(' + Math.round(a[0] + (b[0] - a[0]) * t) + ',' + Math.round(a[1] + (b[1] - a[1]) * t) + ',' + Math.round(a[2] + (b[2] - a[2]) * t) + ')';
  }
  function bmRagePaint(p) {
    var els = bmRageEls();
    p = Math.max(0, Math.min(1, p));
    bmRage.p = p;
    var pct = Math.round(p * 100);
    var top, bot;
    if (p < 0.55) {
      var t1 = p / 0.55;
      top = bmRageMix([247, 217, 163], [255, 190, 77], t1);
      bot = bmRageMix([233, 185, 107], [255, 140, 32], t1);
    } else {
      var t2 = (p - 0.55) / 0.45;
      top = bmRageMix([255, 190, 77], [255, 84, 54], t2);
      bot = bmRageMix([255, 140, 32], [190, 26, 16], t2);
    }
    var r1 = bmRage.on && p >= 0.02 && p < 0.4;
    var r2 = bmRage.on && p >= 0.4 && p < 0.78;
    var r3 = bmRage.on && p >= 0.78;
    if (els.box) {
      els.box.classList.toggle('charging', bmRage.on);
      els.box.classList.toggle('max', bmRage.on && p >= 0.999);
      els.box.classList.toggle('r1', r1); els.box.classList.toggle('r2', r2); els.box.classList.toggle('r3', r3);
    }
    if (els.fill) els.fill.style.width = pct + '%';
    if (els.board) {
      els.board.classList.toggle('raging', bmRage.on);
      els.board.classList.toggle('r1', r1); els.board.classList.toggle('r2', r2); els.board.classList.toggle('r3', r3);
    }
    if (els.btn) {
      if (bmRage.on) {
        els.btn.style.background = 'linear-gradient(180deg,' + top + ',' + bot + ')';
        els.btn.style.borderColor = p >= 0.55 ? '#ff6b3a' : '#f0b85a';
        els.btn.style.color = p >= 0.5 ? '#fff8ec' : '#20180a';
        els.btn.style.boxShadow = (p >= 0.999)
          ? '0 0 0 3px rgba(255,240,180,.85), 0 0 26px rgba(255,60,20,.95), 0 0 48px rgba(255,120,20,.6)'
          : '0 0 0 ' + (1 + p * 2).toFixed(1) + 'px rgba(255,190,80,' + (0.18 + p * 0.4).toFixed(2) + '), 0 0 ' + Math.round(10 + p * 22) + 'px rgba(255,' + Math.round(150 - p * 80) + ',' + Math.round(50 - p * 30) + ',' + (0.35 + p * 0.5).toFixed(2) + ')';
        var label = pct >= 100 ? '🔥 MAX! 손 떼면 발사' : ('🔥 레이지 ' + pct + '%');
        if (els.btn.textContent !== label) els.btn.textContent = label;
      } else {
        els.btn.style.background = ''; els.btn.style.borderColor = ''; els.btn.style.color = ''; els.btn.style.boxShadow = '';
      }
    }
  }
  function bmRageClearVisual() {
    var els = bmRageEls();
    if (els.box) els.box.classList.remove('charging', 'max', 'r1', 'r2', 'r3');
    if (els.board) els.board.classList.remove('raging', 'r1', 'r2', 'r3');
    if (els.fill) els.fill.style.width = '0%';
    if (els.btn) { els.btn.style.background = ''; els.btn.style.borderColor = ''; els.btn.style.color = ''; els.btn.style.boxShadow = ''; }
  }
  function bmRageCan() {
    if (BM.phase !== 'play' || BM.over || BM.busy) return false;
    var btn = document.getElementById('bmRoll');
    return !!(btn && !btn.disabled);
  }
  function bmRageStart() {
    if (bmRage.on) return;
    if (!bmRageCan()) return;
    bmRage.on = true; bmRage.hold = true; bmRage.maxed = false;
    bmRage.t0 = bmRageNow();
    bmRage.dur = BM_RAGE_MS;
    try { sndUnlock(); } catch (e) {}
    bmRagePaint(0);
    bmRageStopTick(bmRage.raf); bmRage.raf = 0;
    bmRage.raf = bmRageTick(bmRageStep);
  }
  function bmRageTap() {
    if (bmRage.on) return;
    if (!bmRageCan()) return;
    var p = BM_RAGE_TAP_MIN + Math.random() * (BM_RAGE_TAP_MAX - BM_RAGE_TAP_MIN);
    bmRage.on = true; bmRage.hold = false; bmRage.maxed = false;
    bmRage.t0 = bmRageNow();
    try { sndUnlock(); } catch (e) {}
    bmRagePaint(p);
    bmRageFire(p, false);
  }
  function bmRageStep() {
    bmRage.raf = 0;
    if (!bmRage.on) return;
    var p = Math.min(1, (bmRageNow() - bmRage.t0) / bmRage.dur);
    if (p >= 1) bmRage.maxed = true;
    bmRagePaint(p);
    if (p >= 1) return;
    bmRage.raf = bmRageTick(bmRageStep);
  }
  function bmRageRelease() {
    if (!bmRage.on || !bmRage.hold) return;
    var p = bmRage.p;
    if (p < BM_RAGE_TAP_MIN) p = BM_RAGE_TAP_MIN + Math.random() * (BM_RAGE_TAP_MAX - BM_RAGE_TAP_MIN);
    bmRageFire(p, bmRage.maxed || p >= 0.999);
  }
  function bmRageCancel() {
    if (!bmRage.on) return;
    bmRage.on = false; bmRage.hold = false; bmRage.maxed = false; bmRage.p = 0;
    bmRageStopTick(bmRage.raf); bmRage.raf = 0;
    bmRageClearVisual();
    var btn = document.getElementById('bmRoll');
    if (btn && BM.phase === 'play' && !BM.over && !BM.busy && !btn.classList.contains('rolling')) {
      var mine = bmIsMyTurn();
      btn.textContent = mine ? bmRollBtnLabel()
        : (BM.mode === 'online' && BM.players[BM.turn] ? ('⏳ ' + BM.players[BM.turn].em + ' ' + BM.players[BM.turn].name + '님 차례...') : '⏳ 상대 차례');
    }
  }
  function bmRageFire(p, full) {
    if (!bmRage.on) return;
    full = !!full || !!bmRage.maxed || p >= 0.999;
    p = Math.max(0.15, Math.min(1, Number(p) || bmRage.p || 0.15));
    bmRage.p = p;
    bmRage.on = false; bmRage.hold = false; bmRage.maxed = false;
    bmRageStopTick(bmRage.raf); bmRage.raf = 0;
    bmRageClearVisual();
    bmRageBlast(p, full);
    if (BM.phase !== 'play' || BM.busy || BM.over) return;
    BM.rageBonus = full ? 2 : 0;          /* 🔥 MAX RAGE 보너스 — 주사위 합 +2칸 */
    bmRoll();
  }
  function bmRageBlast(p, full) {
    full = !!full;
    p = Math.max(0.15, Math.min(1, p || 1));
    var board = document.getElementById('bmBoard');
    if (!board) return;
    /* 📱 2폰 대전 — 상대 폰에서도 같은 🔥 MAX RAGE 폭발 연출 */
    if (BM.mode === 'online' && ON.active && !ON.mirroring && !ON.applying) {
      bmSend('fx', { from: S.me, kind: 'rage', full: !!full, p: p, gid: BM.gid || '' });
    }
    var old = board.querySelector('.bm-rage-fx');
    if (old && old.parentNode) old.parentNode.removeChild(old);
    var fx = document.createElement('div');
    fx.className = 'bm-rage-fx ' + (full ? 'full' : 'light');
    fx.setAttribute('aria-hidden', 'true');
    var html = '';
    if (full) {
      html += '<span class="rf-flash"></span><span class="rf-ring"></span><span class="rf-ring b"></span>';
      var n = Math.round(16 + p * 16);
      for (var i = 0; i < n; i++) {
        var a = Math.round(i * (360 / n) + (i % 3) * 5);
        var d = Math.round(46 + (i % 4) * 20 + p * 18);
        var kind = '', ch = '';
        if (i % 5 === 1) { kind = ' fl'; ch = '🔥'; }
        else if (i % 5 === 3) { kind = ' hr'; ch = '💖'; }
        html += '<i class="rf-sp' + kind + '" style="--a:' + a + 'deg; --d:' + d + 'px; --dl:' + ((i % 3) * 0.03).toFixed(2) + 's">' + ch + '</i>';
      }
      html += '<em class="rf-badge">🔥 MAX RAGE!</em><i class="rf-bonus">보너스 +2칸!</i>';
    } else {
      if (p >= 0.3) html += '<span class="rf-ring b"></span>';
      var m = Math.round(4 + p * 8);
      for (var j = 0; j < m; j++) {
        var aj = Math.round(j * (360 / m) + (j % 2) * 11);
        var dj = Math.round(26 + (j % 3) * 10 + p * 14);
        html += '<i class="rf-sp" style="--a:' + aj + 'deg; --d:' + dj + 'px; --dl:' + ((j % 2) * 0.02).toFixed(2) + 's"></i>';
      }
    }
    fx.innerHTML = html;
    board.appendChild(fx);
    if (full) {
      board.classList.remove('impact'); void board.offsetWidth; board.classList.add('impact');
      var shell = document.querySelector('.bm-shell');
      if (shell && shell.classList) {
        shell.classList.remove('bm-screen-shake'); void shell.offsetWidth; shell.classList.add('bm-screen-shake');
        setTimeout(function () { if (shell.classList) shell.classList.remove('bm-screen-shake'); }, 340);
      }
      setTimeout(function () { if (board.classList) board.classList.remove('impact'); }, 400);
      try { bmSfx('rage'); } catch (e) {}
      try { if (navigator.vibrate) navigator.vibrate([18, 26, 34]); } catch (e) {}
    }
    setTimeout(function () { if (fx.parentNode) fx.parentNode.removeChild(fx); }, full ? 1250 : 820);
  }
  function bindBmRageBtn(btn) {
    if (!btn || btn.__rageBound) return;
    btn.__rageBound = true;
    var pid = null, lastUp = 0;
    function down(ev) {
      if (btn.disabled) return;
      if (ev && ev.type === 'pointerdown') {
        if (ev.pointerType === 'mouse' && ev.button !== 0) return;
        pid = ev.pointerId;
        try { if (btn.setPointerCapture && pid !== undefined) btn.setPointerCapture(pid); } catch (e) {}
      }
      lastUp = Date.now();
      bmRageStart();
    }
    function up(ev) {
      if (ev && ev.type === 'pointerup' && pid !== null && ev.pointerId !== undefined && ev.pointerId !== pid) return;
      pid = null; lastUp = Date.now();
      bmRageRelease();
    }
    function cancel(ev) { pid = null; lastUp = Date.now(); bmRageCancel(); }
    btn.addEventListener('pointerdown', down);
    btn.addEventListener('pointerup', up);
    btn.addEventListener('pointercancel', cancel);
    btn.addEventListener('pointerleave', function (ev) {
      if (ev && ev.pointerType === 'mouse' && bmRage.on && bmRage.hold) cancel(ev);
    });
    btn.addEventListener('click', function (ev) {
      if (ev && ev.preventDefault) ev.preventDefault();
      if (Date.now() - lastUp < 700) return;
      if (btn.disabled) return;
      bmRageTap();
    });
    if (typeof window.PointerEvent === 'undefined') {
      btn.addEventListener('touchstart', function () { lastUp = Date.now(); bmRageStart(); }, { passive: true });
      btn.addEventListener('touchend', function () { lastUp = Date.now(); bmRageRelease(); }, { passive: true });
      btn.addEventListener('touchcancel', function () { lastUp = Date.now(); bmRageCancel(); }, { passive: true });
    }
  }

  /* ── 게임 시작 ── */
  function bmStart(mode, again) {
    if (mode === 'online' && isSolo()) { toast('🧪 혼자 테스트 모드에선 한 폰·AI 대결만 할 수 있어요'); return; }
    BM = bmBlank();
    try { BMC.gid = ''; bmChatReset(true); } catch (e) {}   /* v74 — 새 판이면 부루마불 톡도 새로 시작 */
    BM.mode = mode === 'ai' ? 'ai' : (mode === 'online' ? 'online' : 'local');
    BM.phase = 'play';
    var emA = emojiOf('a') || '🐻', emB = emojiOf('b') || '🐰';
    if (emA === emB) { emA = '🐻'; emB = '🐰'; }
    if (BM.mode === 'online') {
      /* 📱 2폰 대전 새 판 — 새 gid를 만들고 상대 폰에도 같은 판을 연다 */
      BM.gid = 'g' + Date.now().toString(36) + Math.random().toString(36).slice(2, 7);
      BM.rev = 0; BM.ts = Date.now();
      BMC.gid = BM.gid;
      BM.players = [
        { name: nameOf('a'), em: emA, ai: false, cash: BM_START_CASH, pos: 0, skip: 0 },
        { name: nameOf('b'), em: emB, ai: false, cash: BM_START_CASH, pos: 0, skip: 0 }
      ];
      BM.turn = 0; BM.log = [];
      bmLog('🎲 커플 부루마불 시작! 여행자금 ' + bmNum(BM_START_CASH) + '원');
      bmLog(again ? '🔄 새 게임! 판을 처음부터 다시 시작해요' : '📱 각자 폰 실시간 대전! 차례가 되면 주사위를 굴려요');
      try { sndUnlock(); } catch (e) {}
      try { sndEnsureBgm(); } catch (e) {}
      bmSfx('start');
      ON.active = true; ON.lobbyHint = '';
      if (ON.infoOpen) { bmModalClose(); ON.infoOpen = false; }
      if (!ON.joined) bmOnlineConnect();
      bmRender();
      bmOnlineSync({ render: true, reset: true });
      return;
    }
    if (BM.mode === 'ai') {
      var mySide = S.me === 'b' ? 'b' : 'a', pal = mySide === 'a' ? 'b' : 'a';
      var myEm = emojiOf(mySide) || '🐻', palEm = emojiOf(pal) || '🐰';
      if (myEm === palEm) palEm = myEm === '🐻' ? '🐰' : '🐻';
      BM.players = [
        { name: nameOf(mySide), em: myEm, ai: false, cash: BM_START_CASH, pos: 0, skip: 0 },
        { name: nameOf(pal) + ' AI', em: '🤖', ai: true, cash: BM_START_CASH, pos: 0, skip: 0 }
      ];
    } else {
      BM.players = [
        { name: nameOf('a'), em: emA, ai: false, cash: BM_START_CASH, pos: 0, skip: 0 },
        { name: nameOf('b'), em: emB, ai: false, cash: BM_START_CASH, pos: 0, skip: 0 }
      ];
    }
    BM.turn = 0;
    BM.log = [];
    bmLog('🎲 커플 부루마불 시작! 여행자금 ' + bmNum(BM_START_CASH) + '원');
    if (again) bmLog('🔄 새 게임! 판을 처음부터 다시 시작해요');
    else bmLog('💡 주사위 단추를 꾹 누르면 🔥 MAX RAGE 보너스 +2칸!');
    try { sndUnlock(); } catch (e) {}
    try { sndEnsureBgm(); } catch (e) {}
    bmSfx('start');
    bmRender();
    bmMaybeAI();
  }

  function bmRoll() {
    if (BM.phase !== 'play' || BM.busy || BM.over) return;
    if (BM.mode === 'online' && !bmIsMyTurn()) return;     /* 상대 차례에는 굴릴 수 없다 */
    var p = BM.turn, pl = BM.players[p];
    if (!pl) return;
    var island = pl.skip > 0;                  /* v75 — 🏝️ 무인도에 갇힌 차례 */
    BM.busy = true;
    try { sndUnlock(); } catch (e) {}
    var bonus = island ? 0 : (BM.rageBonus || 0); BM.rageBonus = 0;
    var fd = BM.forceDice; BM.forceDice = 0;   /* 점검용(__bmForceDice)으로 지정한 눈이 있으면 그 눈을 쓴다 */
    var d1 = fd ? fd[0] : 1 + Math.floor(Math.random() * 6), d2 = fd ? fd[1] : 1 + Math.floor(Math.random() * 6);
    var dbl = (d1 === d2);
    var total = d1 + d2 + bonus;
    BM.dice = [d1, d2];
    var islandLbl = '', left = 0;
    if (island) {
      /* v75 — 🏝️ 무인도: 일반 턴과 똑같이 주사위를 굴리고(애니메이션·효과음·결과 연출·상대 폰 동기화)
         · 더블 → 탈출 성공! 그 눈만큼 이동하고 더블 규칙대로 한 번 더
         · 아니면 → 탈출 실패, 남은 턴을 안내하고 상대 차례로 */
      if (dbl) {
        pl.skip = 0;
        islandLbl = '🏝️✨ 더블! 무인도 탈출 성공! ' + d1 + ' + ' + d2 + ' = ' + (d1 + d2);
        bmLog('🏝️✨ ' + pl.name + ' ' + d1 + ' + ' + d2 + ' 더블! 무인도 탈출 성공!');
      } else {
        left = Math.max(0, pl.skip - 1);
        pl.skip = left;
        islandLbl = '🏝️ 탈출 실패 · ' + (left > 0 ? ('남은 ' + left + '턴') : '다음 턴 출발!');
        bmLog('🏝️ ' + pl.name + ' ' + d1 + ' + ' + d2 + ' — 무인도 탈출 실패' + (left > 0 ? (' (남은 ' + left + '턴)') : ' · 다음 턴부터 출발!'));
      }
    } else {
      bmLog('🎲 ' + pl.name + ' ' + d1 + ' + ' + d2 + ' = ' + (d1 + d2) + (bonus ? ' (🔥 MAX 보너스 +' + bonus + ')' : ''));
    }
    bmPaintLog();
    bmSfx('roll');
    if (BM.mode === 'online' && ON.active) {
      bmSend('roll', { from: S.me, p: p, d1: d1, d2: d2, bonus: bonus, dbl: dbl, total: total, gid: BM.gid || '',
        island: island ? 1 : 0, escaped: (island && dbl) ? 1 : 0, left: left, lbl: islandLbl });
    }
    if (island) {
      bmDiceShow(d1, d2, 0, islandLbl).then(function () {
        if (BM.over) { BM.busy = false; return; }
        if (dbl) {
          return bmWalk(p, d1 + d2).then(function () {
            if (BM.over) return;
            return bmLand(p);
          }).then(function () {
            if (BM.over) { BM.busy = false; return; }
            BM.dbl++;
            if (BM.dbl >= 3) { bmLog('더블 3번! 이번 턴은 여기까지'); BM.dbl = 0; bmNextTurn(); return; }
            bmLog('더블! 한 번 더 굴려요'); BM.busy = false; bmRender(); bmOnlineSync({ render: true }); bmMaybeAI();
          });
        }
        BM.dbl = 0;
        if (pl.ai) return bmSleep(420).then(function () { bmNextTurn(); });
        return bmAsk('🏝️ 무인도 — 탈출 실패',
          '<p>주사위 <b>' + d1 + ' + ' + d2 + '</b>… 아쉽게도 더블이 아니에요!</p>'
          + (left > 0
            ? '<p><b>' + bmEsc(pl.name) + '</b>은(는) 아직 <b>무인도</b>에 갇혀 있어요. <b>남은 ' + left + '턴</b> — 다음 차례에 다시 더블에 도전!</p>'
            : '<p>마지막 한 턴을 보냈어요. <b>다음 턴부터 출발</b>할 수 있어요!</p>'),
          [{ label: '확인', cls: 'main' }]).then(function () { bmNextTurn(); });
      }).catch(function () {
        BM.busy = false;
        bmLog('⚠️ 이번 수를 마무리하지 못했어요. 주사위를 다시 눌러 주세요');
        bmRender();
      });
      return;
    }
    var again = dbl;
    bmDiceShow(d1, d2, bonus).then(function () {
      if (BM.over) return;
      return bmWalk(p, total);
    }).then(function () {
      if (BM.over) return;
      return bmLand(p);
    }).then(function () {
      if (BM.over) { BM.busy = false; return; }
      if (again) {
        BM.dbl++;
        if (BM.dbl >= 3) { bmLog('더블 3번! 이번 턴은 여기까지'); BM.dbl = 0; bmNextTurn(); return; }
        bmLog('더블! 한 번 더 굴려요'); BM.busy = false; bmRender(); bmOnlineSync({ render: true }); bmMaybeAI(); return;
      }
      BM.dbl = 0;
      bmNextTurn();
    }).catch(function () {
      BM.busy = false;
      bmLog('⚠️ 이번 수를 마무리하지 못했어요. 주사위를 다시 눌러 주세요');
      bmRender();
    });
  }
  function bmPaintLog() {
    var box = document.getElementById('bmLogBox');
    if (!box) return;
    box.innerHTML = BM.log.slice(0, 3).map(function (t) { return '<p>' + bmEsc(t) + '</p>'; }).join('');
    var txt = document.getElementById('bmTurnTxt');
    if (txt && BM.players[BM.turn]) txt.textContent = bmTurnText();
    var wals = document.querySelectorAll('.bm-wal');
    for (var i = 0; i < wals.length; i++) {
      var sp = wals[i].querySelector('span');
      if (sp && BM.players[i]) sp.textContent = bmWon(BM.players[i].cash);
      wals[i].classList.toggle('on', i === BM.turn);
    }
  }
  function bmWalk(p, steps) {
    var pl = BM.players[p];
    var chain = Promise.resolve();
    for (var s = 0; s < Math.max(1, steps); s++) {
      chain = chain.then(function () {
        if (BM.over) return;          /* v69: 걷는 중에 승리가 확정되면 남은 걸음을 멈춘다 */
        pl.pos = (pl.pos + 1) % BM_N;
        if (pl.pos === 0) {
          /* 🧳 출발 통과 — 대출 빚이 있으면 지원금에서 먼저 자동 상환한다 (v67) */
          var due = Math.max(0, Math.round(Number(pl.debt) || 0));
          if (due > 0) {
            var repay = Math.min(due, BM_PASS);
            pl.debt = due - repay;
            var rest = BM_PASS - repay;
            pl.cash += rest;
            bmLog('🧳 ' + pl.name + ' 여행 출발 통과 · 💳 긴급 대출 ' + bmWon(repay) + '원 자동 상환'
              + (pl.debt > 0 ? ' (남은 빚 ' + bmWon(pl.debt) + '원)' : ' — 빚 완료!') + (rest > 0 ? ' · 여행자금 +' + bmWon(rest) + '원' : ''));
          } else {
            pl.cash += BM_PASS;
            bmLog('🧳 ' + pl.name + ' 여행 출발 통과 · 여행자금 ' + bmWon(BM_PASS) + '원');
          }
          /* v69: 출발 지원금(또는 빚 상환)으로 보유 금액 3,000만 원을 넘으면 즉시 승리 */
          if (bmCheckCashWin(p)) { bmPlaceTokens(); return; }
        }
        bmPlaceTokens();
        bmPaintLog();
        bmTokHop(p);
        bmCellHit(pl.pos);
        bmSfx(pl.pos === 0 ? 'salary' : 'step');
        if (BM.mode === 'online' && ON.active) bmOnlineSync({ render: false, walk: p });
        return bmSleep(165);
      });
    }
    return chain;
  }
  function bmToastFx(text) {
    toast(text);
    if (BM.mode === 'online' && ON.active) bmSend('fx', { from: S.me, kind: 'toast', text: text, gid: BM.gid || '' });
  }
  /* ── 🏠 매각 · 💳 커플 긴급 대출 (v67) ─────────────────────────────── */
  function bmInvested(i) {
    var info = bmInfo(i), own = BM.owners[i];
    if (!info || !own || (info.kind !== 'st' && info.kind !== 'gold')) return 0;
    return info.price + (info.kind === 'st' ? bmUpgCum(info, 0, Math.max(0, Math.min(BM_MAX_LV, Number(own.lv) || 0))) : 0);
  }
  function bmSellPrice(i) { return Math.round(bmInvested(i) * BM_SALE_RATE); }
  function bmLoanLeft(pl) { return Math.max(0, BM_LOAN_MAX - Math.floor(Number(pl && pl.loans) || 0)); }
  function bmRaiseMax(p) {
    var sum = bmLoanLeft(BM.players[p]) * BM_LOAN_AMT;
    for (var i = 0; i < BM_N; i++) {
      var own = BM.owners[i];
      if (own && bmOwnerIdx(own) === Number(p)) sum += bmSellPrice(i);
    }
    return sum;
  }
  function bmSellTile(p, i, quiet) {
    var pl = BM.players[p], info = bmInfo(i), own = BM.owners[i];
    if (!pl || !own || bmOwnerIdx(own) !== Number(p)) return 0;
    var price = bmSellPrice(i);
    if (price <= 0) return 0;
    var lv = (info.kind === 'st') ? Math.max(0, Math.min(BM_MAX_LV, Number(own.lv) || 0)) : 0;
    pl.cash += price;
    delete BM.owners[i];
    bmLog('🏠 ' + pl.name + ' ' + info.name + ' 매각 (+' + bmWon(price) + '원' + (lv >= 2 ? ' · ' + BM_UPG[lv].icon + BM_UPG[lv].name + ' 포함' : '') + ')');
    if (!quiet) { try { bmSfx('pay'); } catch (e) {} }
    return price;
  }
  function bmTakeLoan(p, quiet) {
    var pl = BM.players[p];
    if (!pl || bmLoanLeft(pl) <= 0) return false;
    pl.loans = Math.floor(Number(pl.loans) || 0) + 1;
    pl.debt = Math.max(0, Math.round(Number(pl.debt) || 0)) + BM_LOAN_DEBT;
    pl.cash += BM_LOAN_AMT;
    bmLog('💳 ' + pl.name + ' 긴급 여행 대출 +' + bmWon(BM_LOAN_AMT) + '원 (갚을 돈 ' + bmWon(BM_LOAN_DEBT) + ' ×' + pl.loans + ' · 출발 통과 시 자동 상환)');
    if (!quiet) { try { bmSfx('salary'); } catch (e) {} }
    return true;
  }
  /* 💸 통행료·자금 부족 구제 — 매각·대출로 채울 수 있으면 모달, 없으면 파산 (2폰은 상대 화면에도 안내) */
  function bmRescueDeal(p, need, why, to) {
    var el = bmModalEl();
    var pl = BM.players[p];
    if (!el || !pl) return Promise.resolve(pl ? pl.cash >= need : false);
    var needAmt = Math.max(0, Math.round(need));
    function render() {
      var short = Math.max(0, needAmt - pl.cash);
      var canRaise = pl.cash + bmRaiseMax(p) >= needAmt;
      var tiles = [];
      for (var k = 0; k < BM_N; k++) {
        var ow = BM.owners[k];
        if (!ow || bmOwnerIdx(ow) !== Number(p)) continue;
        var inf = bmInfo(k);
        if (inf.kind !== 'st' && inf.kind !== 'gold') continue;
        tiles.push({ i: k, inf: inf, lv: Number(ow.lv) || 0, price: bmSellPrice(k) });
      }
      tiles.sort(function (a, b) { return a.price - b.price; });
      var html = '<p><b>' + bmEsc(why || '통행료') + ' ' + bmWon(needAmt) + '원</b>이 필요한데 지금 여행자금은 <b>' + bmWon(pl.cash) + '원</b>이에요.</p>'
        + '<p class="bm-multihint">부족액 <b>' + bmWon(short) + '원</b> — 🏠 내 땅·숙소를 팔거나(총 투자금의 70%) 💳 긴급 대출로 채워요. 채우면 통행료를 내고 게임을 계속해요!</p>';
      html += '<div class="bm-rescue-sec"><b class="rs-ttl">💳 커플 긴급 대출</b>';
      if (bmLoanLeft(pl) > 0) {
        html += '<button type="button" class="bm-loanbtn" data-bm-loan="1">💳 긴급 대출 +' + bmWon(BM_LOAN_AMT) + '원 받기<em>남은 기회 ' + bmLoanLeft(pl) + '/' + BM_LOAN_MAX + ' · 갚을 돈 +' + bmWon(BM_LOAN_DEBT) + '원</em></button>';
      } else {
        html += '<span class="rs-none">대출 한도를 모두 썼어요 (' + BM_LOAN_MAX + '/' + BM_LOAN_MAX + ')</span>';
      }
      if ((Number(pl.debt) || 0) > 0) html += '<span class="rs-debt">지금 빚 ' + bmWon(pl.debt) + '원 · 출발 칸을 지날 때 지원금에서 자동 상환</span>';
      html += '</div>';
      html += '<div class="bm-rescue-sec"><b class="rs-ttl">🏠 내 땅·숙소 팔기 <small>총 투자금의 70%</small></b>';
      if (!tiles.length) html += '<span class="rs-none">팔 수 있는 땅이 없어요</span>';
      else {
        html += '<div class="bm-selllist">';
        tiles.forEach(function (t) {
          var badge = t.inf.kind === 'gold' ? '🏝️' : (t.lv ? BM_UPG[t.lv].icon : '🚩');
          html += '<button type="button" data-bm-sell="' + t.i + '"><b>' + bmEsc(t.inf.flag + ' ' + t.inf.name) + '</b>'
            + '<i>' + badge + '</i><span>+' + bmWon(t.price) + '원</span></button>';
        });
        html += '</div>';
      }
      html += '</div>';
      var btns;
      if (pl.cash >= needAmt) {
        btns = [{ label: '✅ ' + bmEsc(why || '통행료') + ' 내기 · ' + bmWon(needAmt) + '원', cls: 'main' }];
      } else if (!canRaise) {
        btns = [{ label: '🏳️ 파산하기 (더 모을 수 없어요)', cls: 'main' }];
      } else {
        btns = [{ label: '아직 ' + bmWon(short) + '원 부족해요', cls: 'main', dis: true }];
      }
      bmModalOpen('💸 여행 자금이 부족해요!', html, btns, 'pick');
      bmOnlineMirrorModal('💸 여행 자금이 부족해요!', '<p><b>' + bmEsc(bmNickName(p)) + '</b>님이 <b>' + bmEsc(why || '통행료') + ' '
        + bmWon(needAmt) + '원</b>을 마련하려고 내 땅을 팔거나 긴급 대출을 받는 중이에요.<br>지금 여행자금 <b>' + bmWon(pl.cash) + '원</b></p>');
    }
    function sync() {
      try { bmRender(); } catch (e) {}
      if (BM.mode === 'online' && ON.active) bmOnlineSync({ render: true });
      render();
    }
    return new Promise(function (resolve) {
      el.onclick = function (ev) {
        var sell = bmUpAttr(ev.target, el, 'data-bm-sell');
        if (sell !== null) {
          var si = Number(sell);
          if (!isNaN(si) && bmSellTile(p, si)) sync();
          return;
        }
        if (bmUpAttr(ev.target, el, 'data-bm-loan') !== null) {
          if (bmTakeLoan(p)) sync();
          return;
        }
        var pickIdx = bmUpAttr(ev.target, el, 'data-bm-pick');
        if (pickIdx === null) return;
        el.onclick = null;
        bmModalClose();
        if (pl.cash >= needAmt) { resolve(true); return; }
        resolve(false);   /* 더 모을 수 없음 → 파산 */
      };
      render();
    });
  }
  function bmRaiseFor(p, need, why, to) {
    var pl = BM.players[p];
    if (!pl) return Promise.resolve(false);
    if (pl.cash >= need) return Promise.resolve(true);
    if (pl.ai) {
      /* 🤖 AI 는 사람 없이 스스로: 싼 땅부터 팔고, 모자라면 긴급 대출 */
      return bmSleep(420).then(function () {
        var guard = 0;
        while (pl.cash < need && guard++ < 40) {
          var best = -1, bestPrice = Infinity;
          for (var i = 0; i < BM_N; i++) {
            var ow = BM.owners[i];
            if (ow && bmOwnerIdx(ow) === Number(p)) {
              var sp = bmSellPrice(i);
              if (sp < bestPrice) { bestPrice = sp; best = i; }
            }
          }
          if (best >= 0) { bmSellTile(p, best, true); continue; }
          if (bmLoanLeft(pl) > 0) { bmTakeLoan(p, true); continue; }
          break;
        }
        return pl.cash >= need;
      });
    }
    return bmRescueDeal(p, need, why, to);
  }
  function bmCharge(from, to, amount, why) {
    var a = BM.players[from];
    amount = Math.max(0, Math.round(amount));
    if (!a) return Promise.resolve();
    return bmPay(from, to, amount, why);
  }
  function bmPay(from, to, amount, why) {
    var a = BM.players[from], b = (to >= 0 ? BM.players[to] : null);
    amount = Math.max(0, Math.round(amount));
    if (!a || amount <= 0) return Promise.resolve(true);
    /* 자기 자신에게 내는 돈은 없다 (내 땅 통행료 방어) */
    if (b && (b === a || Number(to) === Number(from))) return Promise.resolve(true);
    return bmRaiseFor(from, amount, why, to).then(function (ok) {
      if (!ok) { bmBankrupt(from); return false; }
      a.cash -= amount;
      if (b) b.cash += amount;
      bmLog('💸 ' + a.name + ' → ' + (b ? b.name : '은행') + ' ' + bmWon(amount) + '원' + (why ? ' (' + why + ')' : ''));
      bmSfx('pay');
      /* v69: 통행료·환불 수입으로 어느 쪽이든 3,000만 원을 넘으면 즉시 승리 */
      if (bmCheckCashWin()) return true;
      if (BM.mode === 'online' && ON.active) bmOnlineSync({ render: true });
      if (a.cash < 0) bmBankrupt(from);
      return true;
    });
  }
  function bmNetWorth(p) {
    var pl = BM.players[p];
    if (!pl) return 0;
    var v = Math.max(0, Number(pl.cash) || 0) - Math.max(0, Math.round(Number(pl.debt) || 0));
    for (var i = 0; i < BM_N; i++) {
      var own = BM.owners[i];
      if (!own || bmOwnerIdx(own) !== Number(p)) continue;
      var info = bmInfo(i);
      if (info.kind === 'gold') v += info.price;
      else if (info.kind === 'st') v += info.price + bmUpgCum(info, 0, Math.max(0, Math.min(BM_MAX_LV, Number(own.lv) || 0)));
    }
    return v;
  }
  /* v69 — 🏆 보유 금액 3,000만 원 돌파 승리 규칙
     · 보유 현금(긴급 대출 빚이 있으면 cash - debt, 빚이 없으면 cash)이 30,000,000원 이상이 되면 즉시 승리. */
  function bmNetCash(pl) {
    if (!pl) return 0;
    return Math.max(0, Math.round(Number(pl.cash) || 0)) - Math.max(0, Math.round(Number(pl.debt) || 0));
  }
  function bmWin(winnerIdx, reason, kind) {
    if (BM.over) return false;
    var idx = Number(winnerIdx) === 1 ? 1 : 0;
    var pl = BM.players && BM.players[idx];
    if (!pl) return false;
    var reasonTxt = String(reason || (pl.name + ' 우승!'));
    if (reasonTxt.indexOf('🏆') === 0) reasonTxt = reasonTxt.replace(/^🏆\s*/, '');
    BM.over = true; BM.winner = idx; BM.kind = kind || 'win';
    BM.reason = '🏆 ' + reasonTxt;
    bmLog(BM.reason);
    try { lotAddCoins(30); } catch (e) {}
    bmSfx('win');
    BM.busy = false;
    try { bmRender(); } catch (e) {}
    if (BM.mode === 'online' && ON.active) {
      bmOnlineSync({ render: true });
      /* state 스냅샷(over·winner·reason)과 함께 finish / over 이벤트를 보내
         상대 폰에서도 상태가 유실되지 않고 같은 승리 화면이 뜨게 한다 */
      var fin = { from: S.me, winner: idx, reason: BM.reason, kind: BM.kind, gid: BM.gid || '' };
      bmSend('finish', fin);
      bmSend('over', fin);
    }
    setTimeout(function () { if (BM.over && BM.winner === idx) bmResultModal(); }, 320);
    return true;
  }
  /* 어느 플레이어든(또는 only 한 명만) 보유 금액이 3,000만 원을 넘었으면 즉시 승리 처리 */
  function bmCheckCashWin(only) {
    if (BM.over || BM.phase !== 'play') return false;
    var list = (only === undefined || only === null) ? [0, 1] : [Number(only)];
    for (var k = 0; k < list.length; k++) {
      var idx = list[k], pl = BM.players && BM.players[idx];
      if (!pl) continue;
      if (bmNetCash(pl) >= BM_WIN_CASH) {
        return bmWin(idx, '보유 금액 3,000만 원 돌파! ' + pl.name + ' 승리!', 'cash');
      }
    }
    return false;
  }
  function bmBankrupt(idx) {
    if (BM.over) return;
    var other = 1 - idx;
    BM.players[idx].cash = 0;
    bmWin(other, BM.players[idx].name + ' 여행자금 소진! ' + BM.players[other].name + ' 우승!', 'bankrupt');
  }
  function bmResultModal() {
    if (ON.resultOpen) return;     /* state · finish · over 가 겹쳐도 결과 팝업은 한 번만 */
    ON.resultOpen = true;
    var w = BM.winner;
    var rows = BM.players.map(function (pl, k) {
      var val = bmNetWorth(k);
      return '<div class="bm-nwrow' + (k === w ? ' win' : '') + '"><b>' + bmEsc(pl.em + ' ' + pl.name) + '</b><span>' + (val < 0 ? '-' : '') + bmWon(val) + '원</span></div>';
    }).join('');
    /* 결과 팝업은 양쪽 폰이 각자 띄우므로 브로드캐스트하지 않는다 */
    ON.quiet = true;
    var title = BM.reason ? bmEsc(BM.reason) : ('🏆 ' + bmEsc(BM.players[w].name) + ' 우승!');
    var wem = bmEsc(BM.players[w].em + ' ' + BM.players[w].name);
    var lead = (BM.kind === 'cash')
      ? '<p>' + wem + '님이 <b>보유 금액 3,000만 원</b>을 돌파해 승리했어요!<br>🪙 하트 코인 <b>30개</b>를 받았습니다!</p>'
      : '<p>' + wem + '이(가) 여행지 쟁탈전에서 이겼어요.<br>🪙 하트 코인 <b>30개</b>를 받았습니다!</p>';
    var pr = bmAsk(title,
      lead
      + '<p class="bm-nwcap">최종 순자산 (여행자금 + 여행지·숙소 가치)</p>' + rows,
      [{ label: '한 번 더', cls: 'main' }, { label: '💬 톡에 공유', cls: 'share' }, { label: '그만두기', cls: 'ghost' }]
    );
    ON.quiet = false;
    pr.then(function (i) {
      ON.resultOpen = false;
      if (i === 0) bmStart(BM.mode);
      else if (i === 1) bmShareToChat();
      else bmQuit();
    });
  }
  function bmLand(p) {
    var pl = BM.players[p], i = pl.pos, info = bmInfo(i), own = BM.owners[i];
    if (info.kind === 'start') {
      bmLog('🧳 ' + pl.name + ' 여행 출발점 도착');
      return Promise.resolve();
    }
    if (info.kind === 'key') {
      var c = BM_KEYS[Math.floor(Math.random() * BM_KEYS.length)];
      return bmCardModal(p, '🗝️ 여행 황금열쇠', c).then(function () { return bmSettle(p, c.amt, '여행 황금열쇠'); });
    }
    if (info.kind === 'chance') {
      /* v76 — ✨ 찬스 카드: 돈(행운·불운) · 이동 · 하트 코인이 섞인 국내 여행 이벤트 덱 */
      var ci = BM.forceCard; BM.forceCard = null;
      var cc = (ci != null && BM_CHANCE[Number(ci)]) ? BM_CHANCE[Number(ci)] : BM_CHANCE[Math.floor(Math.random() * BM_CHANCE.length)];
      return bmCardModal(p, '✨ 찬스 카드', cc).then(function () { return bmApplyCard(p, cc, '찬스 카드'); });
    }
    if (info.kind === 'savings') {
      var s = BM_SAVINGS[Math.floor(Math.random() * BM_SAVINGS.length)];
      return bmCardModal(p, '💰 여행 적금', s).then(function () { return bmSettle(p, s.amt, '여행 적금'); });
    }
    if (info.kind === 'cancel') {
      pl.skip = 2;
      bmLog('🏝️ ' + pl.name + ' 무인도에 갇혔어요! 2턴 동안 주사위 더블이 나와야 탈출');
      if (pl.ai) return bmSleep(360);
      return bmAsk('🏝️ 무인도', '<p>갑자기 배가 좌초돼 <b>무인도</b>에 갇혔어요!<br><b>' + bmEsc(pl.name) + '</b>은(는) <b>2턴</b> 동안 무인도에서 쉬어가요.<br>차례가 되면 주사위를 굴려 <b>더블</b>이 나오면 바로 탈출!</p>', [{ label: '확인', cls: 'main' }]);
    }
    if (info.kind === 'transit') {
      if (pl.ai) {
        var cands = [];
        for (var k = 0; k < BM_N; k++) {
          var inf = bmInfo(k);
          if ((inf.kind === 'st' || inf.kind === 'gold') && !BM.owners[k]) cands.push(k);
        }
        if (!cands.length) {
          for (var k2 = 0; k2 < BM_N; k2++) {
            var inf2 = bmInfo(k2);
            if (inf2.kind === 'st' || inf2.kind === 'gold') cands.push(k2);
          }
        }
        var pick = cands[Math.floor(Math.random() * cands.length)];
        if (pick === undefined) return Promise.resolve();
        pl.pos = pick;
        bmPlaceTokens();
        bmLog('🚄 ' + pl.name + ' KTX 환승역에서 ' + bmInfo(pick).name + ' 이동');
        return bmLand(p);
      }
      return bmTransitPick(p);
    }
    /* 여행지 · 특수 관광지(🏝️) */
    if (!own) {
      var canBuy = pl.cash >= info.price;
      var isGold = info.kind === 'gold';
      var goldNote = isGold
        ? '<p>🏝️ <b>특수 관광지</b>는 건물 증축 없이 <b>땅만 매입</b>해요. 단독 통행료가 <b>' + bmWon(info.toll) + '원</b>으로 세고, 이 관광지를 <b>2곳 보유하면 통행료 2배</b>가 돼요!</p>'
        : '';
      if (pl.ai) {
        return bmSleep(420).then(function () {
          if (!canBuy || pl.cash < info.price * 1.25 || pl.cash - info.price < BM_AI_RESERVE) {
            bmLog(pl.name + '은(는) ' + info.name + '을(를) 사지 않았어요');
            return Promise.resolve();
          }
          return bmBuy(p, i, isGold ? 0 : bmAiTarget(info, 0, pl.cash, info.price));
        });
      }
      if (!canBuy) {
        bmLog(pl.name + '은(는) 잔액이 모자라 ' + info.name + ' 매입을 못 했어요 (' + bmWon(pl.cash) + ')');
        return bmAsk('🏷️ 잔액 부족', '<p><b>' + bmEsc(info.flag + ' ' + info.full) + '</b> 매입가가 <b>' + bmWon(info.price) + '원</b>인데 지금 여행자금은 <b>' + bmWon(pl.cash) + '원</b>이에요.<br>다음에 여유가 생기면 사요.</p>', [{ label: '확인', cls: 'main' }]);
      }
      if (isGold) {
        var gbody = '<p><b>' + bmEsc(info.flag + ' ' + info.full) + '</b><br>🏝️ 특수 관광지 · 매입가 <b>' + bmWon(info.price) + '원</b> · 통행료 <b>' + bmWon(info.toll) + '원</b></p>'
          + '<p class="bm-tip">' + bmEsc(info.tip) + '</p>' + goldNote;
        return bmAsk('🏝️ ' + bmEsc(info.name), gbody,
          [{ label: '매입하기 · ' + bmWon(info.price) + '원', cls: 'main' }, { label: '안 사기', cls: 'ghost' }]).then(function (pick) {
            if (pick === 0) return bmBuy(p, i, 0);
            bmLog(pl.name + '은(는) ' + info.name + '을(를) 사지 않았어요');
            return Promise.resolve();
          });
      }
      return bmBuyDeal(p, i).then(function (target) {
        if (target < 0) { bmLog(pl.name + '은(는) ' + info.name + '을(를) 사지 않았어요'); return Promise.resolve(); }
        return bmBuy(p, i, target);
      });
    }
    /* 내 땅인지 정규화해서 먼저 판단 — 내 땅이면 절대 통행료·애정 미션이 뜨지 않는다 (v67) */
    var ownP = bmOwnerIdx(own);
    var curP = Number(p);
    if (ownP === curP) {
      var curLv = (info.kind === 'st') ? Math.max(0, Math.min(BM_MAX_LV, Number(own.lv) || 0)) : 0;
      if (info.kind !== 'st' || curLv >= BM_MAX_LV) {
        /* 최고 단계(리조트 · 특수 관광지)는 매입/증축 팝업 없이 완성 안내만 남기고 바로 다음 턴 */
        var doneToast = (info.kind === 'gold') ? '🏝️ 이미 보유한 내 관광지! (증축 불가)' : '🏨 내 최고급 리조트! (완성)';
        bmLog((info.kind === 'gold')
          ? ('🏝️ ' + pl.name + ' 내 특수 관광지 ' + info.name + ' 도착 — 이미 보유한 내 관광지! (증축 불가 · 통행료 ' + bmWon(bmTollOf(i)) + '원)')
          : ('🏨 ' + pl.name + ' 내 최고급 리조트! ' + info.name + ' (완성 · 통행료 ' + bmWon(bmTollOf(i)) + '원)'));
        if (pl.ai) return bmSleep(260);
        bmToastFx(doneToast);
        return Promise.resolve();
      }
      var nextU = BM_UPG[curLv + 1];
      var nextCost = bmUpgCum(info, curLv, curLv + 1);
      if (pl.ai) {
        return bmSleep(360).then(function () {
          var to = bmAiTarget(info, curLv, pl.cash, 0);
          if (to > curLv) return bmBuy(p, i, to);
          bmLog('🤖 ' + pl.name + ' 예비비 부족으로 ' + info.name + ' ' + nextU.name + ' 보류');
          return Promise.resolve();
        });
      }
      if (pl.cash < nextCost) {
        bmLog(pl.name + '은(는) 잔액 부족으로 ' + nextU.name + '을 못 지었어요 (' + bmWon(nextCost) + '원 필요)');
        return bmAsk('🪙 잔액 부족', '<p><b>' + bmEsc(info.name) + '</b>은(는) <b>이미 내 여행지</b>예요. ' + nextU.icon + ' ' + bmEsc(nextU.name) + '에는 <b>' + bmWon(nextCost) + '원</b>이 필요한데 지금 여행자금은 <b>' + bmWon(pl.cash) + '원</b>이에요.<br>다음에 여유가 생기면 지어요.</p>' + bmUpgPick(info, curLv, curLv, curLv, true), [{ label: '확인', cls: 'main' }]);
      }
      return bmBuyDeal(p, i).then(function (target) {
        if (target < 0) { bmLog(pl.name + '은(는) ' + info.name + ' 건설을 다음 기회로 미뤘어요'); return Promise.resolve(); }
        return bmBuy(p, i, target);
      });
    }
    /* 상대 여행지(ownP !== curP) — 통행료 + 💞 애정 미션 */
    var toll = bmTollOf(i);
    var ownLv = (info.kind === 'st') ? Math.max(0, Math.min(BM_MAX_LV, Number(own.lv) || 0)) : 0;
    var gcnt = (info.kind === 'gold') ? bmOwnerGoldCount(ownP) : 1;
    var stageTxt = (info.kind === 'gold')
      ? ' (🏝️ 특수 관광지' + (gcnt > 1 ? ' ×' + gcnt : '') + ')'
      : (ownLv ? ' (' + BM_UPG[ownLv].icon + ' ' + bmEsc(BM_UPG[ownLv].name) + ')' : '');
    var mission = BM_MISSIONS[Math.floor(Math.random() * BM_MISSIONS.length)];
    /* 💞 애정 미션은 상대 땅에 들어갔을 때만 — 보드 아래 카드에 다음 미션까지 계속 보인다 */
    if (!pl.ai) {
      BM.mission = { mid: 'm' + Date.now().toString(36) + Math.random().toString(36).slice(2, 6),
        from: curP, to: ownP, text: mission, place: info.name, done: false };
    }
    var tbody = '<p><b>' + bmEsc(info.flag + ' ' + info.full) + '</b>은(는) <b>' + bmEsc(BM.players[ownP].em + ' ' + BM.players[ownP].name) + '</b>의 여행지예요.'
      + stageTxt + '<br>통행료 <b>' + bmWon(toll) + '원</b>을 냅니다.</p>'
      + '<div class="bm-mission"><b>💞 애정 미션</b>' + bmEsc(mission) + '</div>';
    if (pl.ai) {
      bmLog('💸 ' + pl.name + ' ' + info.name + ' 통행료 ' + bmWon(toll) + '원 (통행료 대신 💞 ' + mission + ')');
      return bmSleep(380).then(function () { return bmCharge(p, ownP, toll, info.name + ' 통행료'); });
    }
    return bmAsk('💸 통행료', tbody, [{ label: '통행료 내기 · ' + bmWon(toll) + '원', cls: 'main' }]).then(function () {
      bmLog('💞 ' + pl.name + ' 애정 미션: ' + mission);
      return bmCharge(p, ownP, toll, info.name + ' 통행료');
    });
  }
  function bmCardModal(p, title, card) {
    var isChance = title.indexOf('찬스') >= 0;
    bmSfx(title.indexOf('황금열쇠') >= 0 ? 'key' : (isChance ? 'buy' : 'salary'));
    var gain = card.coin ? ('하트 코인 +' + card.coin + '개') : (card.to != null ? '이동' : (card.move ? ('+' + card.move + '칸') : ((card.amt >= 0 ? '+' : '') + bmWon(card.amt) + '원')));
    if (BM.mode === 'ai' && BM.players[p].ai) {
      bmLog(title + ' — ' + card.t + ' (' + gain + ')');
      return bmSleep(320);
    }
    var body;
    if (isChance) {
      var kcl = card.k === 'minus' ? ' minus' : (card.k === 'move' ? ' move' : (card.k === 'coin' ? ' coin' : ' plus'));
      var klb = card.k === 'minus' ? '🌧️ 불운 이벤트' : (card.k === 'move' ? '🚌 이동 이벤트' : (card.k === 'coin' ? '🪙 보너스 이벤트' : '🍀 행운 이벤트'));
      body = '<div class="bm-chc' + kcl + '"><span class="chc-k">' + klb + '</span>'
        + '<b class="chc-t">' + bmEsc(card.t) + '</b><p class="chc-d">' + card.d + '</p></div>';
    } else {
      body = '<p><b>' + bmEsc(card.t) + '</b><br>' + card.d + '</p>';
    }
    return bmAsk(title, body, [{ label: '확인', cls: 'main' }]);
  }
  function bmSettle(p, amt, why) {
    if (amt >= 0) {
      BM.players[p].cash += amt; bmLog('💰 ' + BM.players[p].name + ' +' + bmWon(amt) + ' (' + why + ')');
      if (bmCheckCashWin(p)) return Promise.resolve();   /* v69: 카드·적금 수입으로 3,000만 원 돌파 → 즉시 승리 */
      if (BM.mode === 'online' && ON.active) bmOnlineSync({ render: true });
      return Promise.resolve();
    }
    return bmCharge(p, -1, -amt, why);
  }
  /* v76 — ✨ 찬스 카드 효과: 🪙 하트 코인 보상 · 이동(칸) · 이동(앞으로 N칸) · 돈(정산) */
  function bmApplyCard(p, card, why) {
    var pl = BM.players[p];
    if (!card || !pl) return Promise.resolve();
    var label = why || '찬스 카드';
    if (card.coin) {
      try { lotAddCoins(card.coin); } catch (e) {}
      bmLog('🪙 ' + pl.name + ' ' + label + ' — 「' + card.t + '」 하트 코인 +' + card.coin + '개');
      try { bmRender(); } catch (e) {}
      return Promise.resolve();
    }
    if (card.to != null) {
      var to = ((Number(card.to) % BM_N) + BM_N) % BM_N;
      pl.pos = to;
      bmPlaceTokens();
      bmLog('✨ ' + pl.name + ' ' + label + ' — 「' + card.t + '」 ' + bmInfo(to).name + ' 칸으로 이동');
      return Promise.resolve().then(function () { if (!BM.over) return bmLand(p); })
        .then(function () { if (BM.mode === 'online' && ON.active && !BM.over) bmOnlineSync({ render: true }); });
    }
    if (card.move) {
      bmLog('✨ ' + pl.name + ' ' + label + ' — 「' + card.t + '」 ' + card.move + '칸 앞으로!');
      return bmWalk(p, card.move).then(function () {
        if (BM.over) return;
        return bmLand(p);
      }).then(function () { if (BM.mode === 'online' && ON.active && !BM.over) bmOnlineSync({ render: true }); });
    }
    return bmSettle(p, card.amt || 0, label);
  }
  function bmBuy(p, i, toLv) {
    p = Number(p);
    var info = bmInfo(i), own = BM.owners[i], pl = BM.players[p];
    if (!info || !pl || (info.kind !== 'st' && info.kind !== 'gold')) return Promise.resolve();
    var want = (toLv === undefined || toLv === null) ? null : Math.max(0, Math.min(BM_MAX_LV, Number(toLv) || 0));
    var ownP = bmOwnerIdx(own);
    if (!own) {
      /* 빈 땅 — 땅값(+ 고른 단계 건설비)을 한 번만 낸다. 특수 관광지(🏝️)는 땅만 매입(lv 0 고정) */
      var lv0 = (info.kind === 'st' && want) ? want : 0;
      var build0 = bmUpgCum(info, 0, lv0);
      var total0 = info.price + build0;
      pl.cash -= total0;
      BM.owners[i] = { p: p, lv: lv0 };
      bmSfx('buy');
      if (info.kind === 'gold') {
        var gc = bmGoldCount(p);
        bmLog('🏝️ ' + pl.name + ' ' + info.name + ' 특수 관광지 매입 (' + bmWon(info.price) + '원 · 증축 불가'
          + (gc > 1 ? ' · 관광지 ' + gc + '곳 보유 → 통행료 ×' + gc : '') + ')');
      } else if (lv0 > 0) {
        var ic0 = '';
        for (var a = 1; a <= lv0; a++) ic0 += BM_UPG[a].icon;
        bmLog(ic0 + ' ' + pl.name + ' ' + info.name + ' 인수+' + lv0 + '단계 건설! (' + bmWon(total0) + '원 · 통행료 ' + bmWon(bmTollOf(i)) + '원)');
      } else {
        bmLog('🏷️ ' + pl.name + ' ' + info.name + ' 매입 (' + bmWon(info.price) + '원)');
      }
      if (pl.cash < 0) bmBankrupt(p);
    } else if (ownP === p && info.kind === 'st' && (Number(own.lv) || 0) < BM_MAX_LV) {
      /* 내 땅 증축 — 땅값은 절대 다시 받지 않고 '다음 단계 차액'만 낸다 */
      var from = Math.max(0, Math.min(BM_MAX_LV, Number(own.lv) || 0));
      var lv = (want === null) ? from + 1 : want;
      if (lv > BM_MAX_LV) lv = BM_MAX_LV;
      if (lv > from) {
        var cost = bmUpgCum(info, from, lv);
        var ic = '';
        for (var k2 = from + 1; k2 <= lv; k2++) ic += BM_UPG[k2].icon;
        pl.cash -= cost;
        own.lv = lv; own.p = p;
        bmSfx('buy');
        if (lv - from === 1) bmLog(ic + ' ' + pl.name + ' ' + info.name + ' ' + BM_UPG[lv].name + ' 증축! (차액 ' + bmWon(cost) + '원 · 통행료 ' + bmWon(bmTollOf(i)) + '원)');
        else bmLog(ic + ' ' + pl.name + ' ' + info.name + ' ' + (from >= 1 ? from + '→' + lv : '1~' + lv) + '단계 증축! (차액 ' + bmWon(cost) + '원 · 통행료 ' + bmWon(bmTollOf(i)) + '원)');
        if (pl.cash < 0) bmBankrupt(p);
      }
    } else if (ownP !== p) {
      bmLog('🚫 ' + pl.name + ' ' + info.name + '은(는) ' + ((BM.players[ownP] && BM.players[ownP].name) || '상대') + '의 여행지라 살 수 없어요');
    }
    /* ownP === p 이고 이미 최고 단계(리조트·특수 관광지)면 아무 일도 없다 — 다시 사기 없음 */
    try { bmRender(); } catch (e) {}
    if (BM.mode === 'online' && ON.active) {
      bmOnlineSync({ render: true });
      if (!BM.over) bmSend('fx', { from: S.me, kind: 'buy', cell: i, text: BM.log[0] || '', gid: BM.gid || '' });
    }
    return Promise.resolve();
  }
  function bmTransitPick(p) {
    var el2 = bmModalEl();
    var pl = BM.players[p], curP = Number(p);
    var view = 'list';   /* v68: 'list' 목록 보기 · 'map' 🗺️ 보드 지도에서 직접 탭해 선택 */
    var done = false;

    /* v68 — 지도 보기: 보드를 가리지 않도록 팝업을 아래쪽 컴팩트 바(bm-mapmode)로 접고,
       보드의 여행지 칸(일반 20 + 🏝️ 특수 관광지 2 = 22곳)에 초록 테두리(pickable)를 켜서 직접 탭하게 한다.
       탭한 칸은 목록에서 고른 것과 똑같이 환승 → 그 칸의 매입·증축·통행료 흐름으로 이어진다. */
    function renderView() {
      if (!el2) return;
      var onMap = (view === 'map');
      var cash = '<div class="bm-trcash" id="bmTransitCash"><span>💰 내 보유 자금</span><b>' + bmWon(pl.cash) + '원</b>'
        + ((Number(pl.debt) || 0) > 0 ? '<small>💳 빚 ' + bmWon(pl.debt) + '원</small>' : '')
        + '<button type="button" class="bm-trmapbtn" data-bm-trmap="' + (onMap ? 'list' : 'map') + '">'
        + (onMap ? '📋 목록 보기' : '🗺️ 지도 보기') + '</button></div>';
      var body;
      if (onMap) {
        body = cash
          + '<p class="bm-trhint bm-trmaphint">🗺️ <b>보드에서 가고 싶은 여행지 칸을 직접 탭</b>하세요 — 초록 테두리 칸으로 바로 환승!<br>빈 땅 💰 매입 · 내 땅 🏗️ 증축 · 상대 땅 💸 통행료</p>';
      } else {
        var btns = '';
        for (var i = 0; i < BM_N; i++) {
          var info = bmInfo(i);
          if (info.kind !== 'st' && info.kind !== 'gold') continue;
          var own = BM.owners[i], ownP = bmOwnerIdx(own);
          var em = '', cls = '', mark = '';
          if (!own) {
            var can = pl.cash >= info.price;
            em = (can ? '💰 매입 ' : '🔒 잔액부족 · 매입 ') + bmWon(info.price) + '원';
            if (info.kind === 'gold') mark = ' 🏝️';
            if (!can) cls = ' class="off"';
          } else if (ownP === curP) {
            if (info.kind === 'gold') { em = '🏝️ 내 관광지 · 이미 보유'; mark = ' 🏝️'; }
            else {
              var lv = Math.max(0, Math.min(BM_MAX_LV, Number(own.lv) || 0));
              if (lv >= BM_MAX_LV) em = '🏨 내 리조트 · 완성';
              else {
                var diff = bmUpgCum(info, lv, lv + 1);
                em = '🏗️ 증축 ' + (pl.cash >= diff ? '+' : '🔒 +') + bmWon(diff) + '원 · ' + BM_UPG[lv + 1].name;
                if (pl.cash < diff) cls = ' class="off"';
              }
            }
          } else {
            var gcnt = (info.kind === 'gold') ? bmOwnerGoldCount(ownP) : 1;
            em = '💸 ' + bmEsc(bmOwnerTag(ownP)) + ' 통행료 ' + bmWon(bmTollOf(i)) + '원' + (gcnt > 1 ? ' ×' + gcnt : '');
            mark = info.kind === 'gold' ? ' 🏝️' : '';
            cls = ' class="opp p' + ownP + '"';
          }
          btns += '<button type="button" data-bm-transit="' + i + '"' + cls + '><b>' + bmEsc(info.flag + ' ' + info.name) + mark + '</b>'
            + '<em>' + em + '</em></button>';
        }
        body = cash
          + '<p class="bm-trhint">어디든 골라 바로 이동해요 — 💰 빈 땅은 매입가, 🏗️ 내 땅은 증축 차액, 💸 상대 땅은 통행료!</p>'
          + '<div class="bm-chips">' + btns + '</div>';
      }
      bmModalOpen(onMap ? '🚄 KTX 환승역 · 🗺️ 지도에서 선택' : '🚄 KTX 환승역', body, [{ label: '취소', cls: 'ghost' }]);
      el2.classList.toggle('bm-mapmode', onMap);
      var board = document.getElementById('bmBoard');
      if (board) {
        board.classList.toggle('bm-picking', onMap);
        var cs = board.querySelectorAll('[data-bm-cell]');
        for (var c = 0; c < cs.length; c++) {
          var ci = Number(cs[c].getAttribute('data-bm-cell'));
          var inf = bmInfo(ci);
          cs[c].classList.toggle('pickable', onMap && (inf.kind === 'st' || inf.kind === 'gold'));
        }
      }
      if (onMap) { var bb = document.getElementById('bmBody'); if (bb) bb.scrollTop = 0; }
      bmOnlineMirrorModal('🚄 KTX 환승역', '<p><b>' + bmEsc(bmNickName(p)) + '</b>님이 '
        + (onMap ? '🗺️ 보드 지도에서 ' : 'KTX 환승역에서 ') + '이동할 여행지를 고르는 중이에요.<br>보유 자금 <b>' + bmWon(pl.cash) + '원</b></p>');
    }

    return new Promise(function (resolve) {
      function cleanup() {
        document.removeEventListener('click', onDocClick);
        if (el2) { el2.classList.remove('bm-mapmode'); el2.onclick = null; }
        var board = document.getElementById('bmBoard');
        if (board) {
          board.classList.remove('bm-picking');
          var ps = board.querySelectorAll('.bm-cell.pickable');
          for (var c = 0; c < ps.length; c++) ps[c].classList.remove('pickable');
        }
      }
      function finish(pick) {
        if (done) return;
        done = true;
        cleanup();
        bmModalClose();
        if (pick === null) {
          bmLog('🚄 ' + BM.players[p].name + ' 환승을 취소했어요');
          resolve();
          return;
        }
        var pk = Number(pick);
        if (isNaN(pk)) { resolve(); return; }
        BM.players[p].pos = pk;
        bmPlaceTokens();
        bmLog('🚄 ' + BM.players[p].name + ' ' + bmInfo(pk).name + '으로 이동');
        bmLand(p).then(function () { resolve(); });
      }
      /* 🗺️ 지도 보기 — 보드의 여행지 칸을 직접 탭하면 그 칸으로 환승 (칸은 탭해도 아래 보드가 그대로 보인다) */
      function onDocClick(ev) {
        if (done) return;
        if (!el2 || !el2.classList.contains('on')) { done = true; cleanup(); return; }
        if (view !== 'map') return;
        var t = ev.target;
        while (t && t !== document && t !== el2) {
          if (t.getAttribute && t.getAttribute('data-bm-cell') !== null) {
            if (t.classList && t.classList.contains('pickable')) finish(Number(t.getAttribute('data-bm-cell')));
            return;
          }
          t = t.parentNode;
        }
      }
      document.addEventListener('click', onDocClick);
      if (!el2) { done = true; document.removeEventListener('click', onDocClick); resolve(); return; }
      el2.onclick = function (ev) {
        if (done) return;
        var mp = bmUpAttr(ev.target, el2, 'data-bm-trmap');
        if (mp !== null) { view = (mp === 'map') ? 'map' : 'list'; renderView(); return; }
        var tr = bmUpAttr(ev.target, el2, 'data-bm-transit');
        if (tr !== null) { finish(tr); return; }
        if (bmUpAttr(ev.target, el2, 'data-bm-pick') !== null) finish(null);
      };
      renderView();
    });
  }
  function bmNextTurn() {
    BM.busy = false;
    BM.turn = (BM.turn + 1) % 2;
    BM.dbl = 0;
    bmRender();
    if (BM.mode === 'online' && ON.active) bmOnlineSync({ render: true });
    bmMaybeAI();
  }
  function bmMaybeAI() {
    if (BM.phase !== 'play' || BM.over || BM.busy) return;
    var pl = BM.players[BM.turn];
    if (BM.mode === 'ai' && pl && pl.ai) {
      setTimeout(function () { if (BM.phase === 'play' && !BM.over && !BM.busy && BM.players[BM.turn] && BM.players[BM.turn].ai) bmRoll(); }, 760);
    }
  }
  function bmQuit() {
    bmRageCancel();
    if (BM.mode === 'online' && ON.active) {
      bmClearBackup();
      bmSend('bye', { from: S.me });
      bmOnlineLeave();
    }
    try { BMC.gid = ''; bmChatReset(true); } catch (e) {}
    BM = bmBlank();
    bmRender();
  }
  function bmRestartAsk() {
    ON.quiet = true;
    var pr = bmAsk('새 게임', '<p>지금 판을 접고 처음부터 다시 시작할까요?</p>',
      [{ label: '다시 시작', cls: 'main' }, { label: '취소', cls: 'ghost' }]);
    ON.quiet = false;
    pr.then(function (pick) {
      if (pick !== 0) return;
      bmStart(BM.mode, true);
    });
  }
  function bmQuitAsk() {
    ON.quiet = true;
    var pr = bmAsk('그만두기', '<p>게임을 끝내고 모드 선택으로 돌아갑니다.</p>',
      [{ label: '그만두기', cls: 'main' }, { label: '계속', cls: 'ghost' }]);
    ON.quiet = false;
    pr.then(function (pick) {
      if (pick === 0) bmQuit();
    });
  }
  function bmShareText() {
    var p = BM.players;
    if (!p || p.length < 2) return '';
    var count = function (k) { var n = 0; for (var i = 0; i < BM_N; i++) if (BM.owners[i] && BM.owners[i].p === k) n++; return n; };
    if (BM.over) {
      var w = BM.winner, l = 1 - BM.winner;
      return '🎲 커플 부루마불 · 여행지 쟁탈전 결과\n'
        + '🏆 우승: ' + p[w].em + ' ' + p[w].name + ' (여행자금 ' + bmNum(p[w].cash) + '원 · 여행지 ' + count(w) + '곳)\n'
        + p[l].em + ' ' + p[l].name + ': ' + bmNum(p[l].cash) + '원 · 여행지 ' + count(l) + '곳\n'
        + '다음엔 진짜로 여행 가자 💕';
    }
    return '🎲 커플 부루마불 한 판 하는 중!\n'
      + p[0].em + ' ' + p[0].name + ' ' + bmNum(p[0].cash) + '원 · ' + p[1].em + ' ' + p[1].name + ' ' + bmNum(p[1].cash) + '원\n'
      + '지금 ' + p[BM.turn].em + ' ' + p[BM.turn].name + ' 차례 💕';
  }
  var bmShareBusy = false;
  async function bmShareToChat() {
    if (bmShareBusy) return;
    if (!sb || !S.code) { toast('톡을 아직 못 열었어요. 잠시 뒤 다시 해 주세요'); return; }
    if (BM.phase !== 'play') return;
    var txt = bmShareText();
    if (!txt) return;
    bmShareBusy = true;
    try {
      bmHide();
      bmModalClose();
      setTab('chat');
      await sendMessage('text', txt);
      setTimeout(function () { toast('💬 우리 톡에 부루마불 소식을 보냈어요'); }, 900);
    } catch (e) {
      toast(String((e && e.message) || e));
    } finally {
      bmShareBusy = false;
    }
  }
  function bmHide() {
    var ov = document.getElementById('bmOv');
    if (ov) { ov.hidden = true; ov.setAttribute('aria-hidden', 'true'); }
    ON.infoOpen = false; ON.mirrorDice = false; ON.pending = null;
    try { bmChatClose(); bmChatStopToast(); } catch (e) {}
    bmOnlineDisconnect();
    bmFrom = '';
    try { sndEnsureBgm(); } catch (e) {}   /* v67: 부루마불 BGM 정지 */
  }
  function bmOpen(from) {
    var ov = document.getElementById('bmOv');
    if (!ov) return;
    bmFrom = from || '';
    if (from === 'game') { if (G && G.on) { if (G.started) pauseGame(); else closeGame(); } }
    else if (from === 'lot') { closeLot(); }
    try { sndUnlock(); } catch (e) {}     /* v67: 재입장 제스처에서 AudioContext 를 확실히 깨운다 */
    try { bmChatBuild(); } catch (e) {}
    resetDocScroll();   /* v74 — 부루마불을 열 때 밀린 #app 스크롤을 0 으로(헤더가 위로 잘리지 않게) */
    bmRender();
    ov.hidden = false;
    ov.setAttribute('aria-hidden', 'false');
    bmFit();
    resetDocScroll();
    try { sndEnsureBgm(); } catch (e) {} /* v67: 부루마불 BGM 시작 (설정이 켜져 있으면) */
    if (!isSolo()) bmOnlineConnect();
    if (ON.active && BM.mode === 'online' && BM.phase === 'play' && !BM.over) {
      setTimeout(function () { if (ON.joined && bmOverlayOpen()) bmSend('sync_request', { from: S.me }); }, 450);
    }
  }
  function bmClose() {
    var ov = document.getElementById('bmOv');
    if (!ov) return;
    try { bmRageCancel(); } catch (e) {}
    bmModalClose();
    ON.infoOpen = false;
    ON.mirrorDice = false; ON.pending = null;
    try { bmChatClose(); bmChatStopToast(); } catch (e) {}
    bmOnlineDisconnect();
    var was = bmFrom;
    ov.hidden = true; ov.setAttribute('aria-hidden', 'true');
    bmFrom = '';
    if (was === 'lot') { openLot(); }
    else if (was === 'game') { if (G && G.on) reopenGame(); else openGame(); }
    try { sndEnsureBgm(); } catch (e) {}  /* v67: 부루마불 BGM 을 깔끔히 멈춘다 (흑곰팡으로 돌아가면 그 BGM) */
  }
  /* 화면 연결 — 한 번만 문서에 위임한다(다시 그려도 단추가 살아 있게) */
  function bmBind() {
    var close = document.getElementById('bmClose');
    if (close) close.addEventListener('click', bmClose);
    /* v74 — 💬 부루마불 톡 · 이모티콘: 오버레이 안 단추는 위임으로 한 번만 묶는다(다시 그려도 살아 있다) */
    try { bmChatBuild(); } catch (e) {}
    var bmRoot = document.getElementById('bmOv');
    if (bmRoot && !bmRoot.__chatWired) {
      bmRoot.__chatWired = true;
      bmRoot.addEventListener('click', function (ev) {
        var t = ev.target;
        if (!t || !t.closest) return;
        var qk = t.closest('[data-bm-chatqk]');
        if (qk) { bmChatSendText(qk.getAttribute('data-bm-chatqk')); return; }
        var st = t.closest('[data-bm-chatst]');
        if (st) { bmChatSendSticker(st.getAttribute('data-bm-chatst')); return; }
        var em = t.closest('[data-bm-chatemj]');
        if (em) { bmChatSendText(em.getAttribute('data-bm-chatemj')); return; }
        var tb = t.closest('[data-bm-chattab]');
        if (tb) { BMC.tab = tb.getAttribute('data-bm-chattab') || 'couple'; bmChatPaintTabs(); return; }
        var elx = t.closest('#bmChatOpen, #bmChatBtn, #bmChatClose, #bmChatBack, #bmChatSend');
        var idv = elx ? elx.id : '';
        if (idv === 'bmChatOpen' || idv === 'bmChatBtn') { bmChatOpen(); return; }
        if (idv === 'bmChatClose' || idv === 'bmChatBack') { bmChatClose(); return; }
        if (idv === 'bmChatSend') {
          var inp = document.getElementById('bmChatInput');
          if (inp) { if (bmChatSendText(inp.value)) inp.value = ''; }
          return;
        }
      });
      bmRoot.addEventListener('keydown', function (ev) {
        if (!ev.target || ev.target.id !== 'bmChatInput') return;
        if (ev.key === 'Enter' && !ev.isComposing) {
          ev.preventDefault();
          if (bmChatSendText(ev.target.value)) ev.target.value = '';
        }
      });
      /* 아이폰 키보드: 부루마불 톡 입력창이 포커스를 받으면 톡방과 같은 키보드 보정을 돌린다 */
      document.addEventListener('focusin', function (e) {
        if (e.target && e.target.id === 'bmChatInput') { try { kbKick(); } catch (err) {} }
      });
      document.addEventListener('focusout', function (e) {
        if (e.target && e.target.id === 'bmChatInput') {
          setTimeout(function () { try { applyKeyboardLayout(); resetDocScroll(); } catch (err) {} }, 80);
        }
      });
    }
    var snd = document.getElementById('bmSnd');
    if (snd) snd.addEventListener('click', function () {
      SND.sfxOn = !SND.sfxOn;
      try { sndSavePrefs(); } catch (e) {}
      updateSndBtns(); try { sndUnlock(); } catch (e) {}
      if (SND.sfxOn) bmSfx('buy');
      toast(SND.sfxOn ? '🔊 효과음 켜짐' : '🔈 효과음 꺼짐');
    });
    /* v67 — 🎵 BGM 버튼: 부루마불만의 여행 보드 BGM 을 켜고 끈다 (설정은 흑곰팡과 공유 · localStorage 유지) */
    var bgmb = document.getElementById('bmBgm');
    if (bgmb) bgmb.addEventListener('click', function () {
      SND.bgmOn = !SND.bgmOn;
      try { sndSavePrefs(); } catch (e) {}
      try { sndUnlock(); } catch (e) {}
      try { sndEnsureBgm(); } catch (e) {}
      updateSndBtns();
      toast(SND.bgmOn ? '🎵 부루마불 BGM 켜짐' : '🔇 BGM 꺼짐');
    });
    Array.prototype.forEach.call(document.querySelectorAll('#gameSwitch button[data-gm], #lotSwitch button[data-gm]'), function (b) {
      b.addEventListener('click', function () {
        if (b.getAttribute('data-gm') !== 'bm') return;
        var inLot = !!(b.closest && b.closest('#lotSwitch'));
        bmOpen(inLot ? 'lot' : 'game');
      });
    });
    var body = document.getElementById('bmBody');
    if (body) body.addEventListener('click', function (ev) {
      var t = ev.target;
      while (t && t !== body && !(t.getAttribute && (t.getAttribute('data-bm-mode') || t.id === 'bmRestart' || t.id === 'bmQuit' || t.id === 'bmShare'
        || t.id === 'bmOnlineStart' || t.id === 'bmOnlineRefresh' || t.id === 'bmOnlineBack' || t.id === 'bmMissionDone'))) t = t.parentNode;
      if (!t || t === body) return;
      var mode = t.getAttribute && t.getAttribute('data-bm-mode');
      if (mode === 'online') { bmOnlineEnter(); return; }
      if (mode) { if (ON.active) bmOnlineLeave(); bmStart(mode); return; }
      if (t.id === 'bmOnlineStart') { bmStart('online'); return; }
      if (t.id === 'bmOnlineRefresh') { if (!ON.joined) bmOnlineConnect(); ON.lobbyHint = ''; bmSend('sync_request', { from: S.me }); toast('🔄 상대 판을 확인하는 중…'); bmUpdatePresenceUi(); return; }
      if (t.id === 'bmOnlineBack') { bmOnlineLeave(); BM = bmBlank(); bmRender(); return; }
      if (t.id === 'bmRestart') { bmRestartAsk(); return; }
      if (t.id === 'bmQuit') { bmQuitAsk(); return; }
      if (t.id === 'bmShare') { bmShareToChat(); return; }
      if (t.id === 'bmMissionDone') { bmMissionDone(); return; }
    });
    var modal = document.getElementById('bmModal');
    if (modal) modal.addEventListener('click', function (ev) { if (ev.target === modal) { /* 바깥을 눌러도 닫지 않는다 — 실수 방지 */ } });
    window.addEventListener('resize', function () { if (document.getElementById('bmOv') && !document.getElementById('bmOv').hidden) bmFit(); });
    document.addEventListener('keydown', function (e) {
      var ov = document.getElementById('bmOv');
      if (!ov || ov.hidden) return;
      if (e.key === 'Escape') {
        if (document.getElementById('bmModal') && document.getElementById('bmModal').classList.contains('on')) return;
        bmClose();
      }
    });
  }
  /* 점검용 — 다음 굴림의 주사위 눈을 지정한다(테스트에서만 호출 · 화면 단추·일반 놀이에는 관여하지 않는다) */
  if (typeof window !== 'undefined') window.__bmForceDice = function (a, b) {
    var x = Math.max(1, Math.min(6, Number(a) || 1)), y = Math.max(1, Math.min(6, Number(b) || 1));
    if (BM && BM.phase === 'play') BM.forceDice = [x, y];
  };
  /* 점검용(v76) — 다음 ✨ 찬스 카드로 찬스 덱의 idx 번째 카드를 지정한다(테스트에서만) */
  if (typeof window !== 'undefined') window.__bmForceCard = function (idx) {
    if (BM && BM.phase === 'play') BM.forceCard = (idx == null ? null : Number(idx));
  };
  /* 점검용(v76) — 📅 주간 목표 미션 상태 조회·지정 */
  if (typeof window !== 'undefined') window.__wk = function () {
    wkEnsure();
    return {
      week: WK.week, key: WK.key, plays: WK.plays, best: WK.best, total: WK.total, maxLv: WK.maxLv, cleared: WK.cleared,
      claimed: Object.keys(WK.claimed).filter(function (k) { return !!WK.claimed[k]; }),
      missions: WK_MISSIONS.map(function (m) { return { id: m.id, goal: m.goal, cur: m.get(), coin: m.coin, done: wkDone(m), claimed: !!WK.claimed[m.id] }; }),
      coins: (function () { try { lotEnsure(); return LOT.coins; } catch (e) { return null; } })()
    };
  };
  if (typeof window !== 'undefined') window.__wkSet = function (patch) {
    wkEnsure();
    ['plays', 'best', 'total', 'maxLv', 'cleared'].forEach(function (k) { if (patch && patch[k] != null) WK[k] = Math.max(0, Math.floor(Number(patch[k]) || 0)); });
    if (patch && patch.claimed) WK.claimed = patch.claimed;
    wkSave(); wkPaint();
    return window.__wk();
  };
  /* 점검용(v76) — 🗺️ 지도×사진·일기 연결 · 📚 여행 앨범 · 부루마블 덱 상태 */
  if (typeof window !== 'undefined') window.__v76 = {
    cityCount: function () { return kmapCities().length; },
    cityOfText: function (text) { var c = autoCityByText(text); return c ? { id: c.id, name: c.name } : null; },
    cityMemories: function (cityId) {
      var c = cityById(cityId); if (!c) return null;
      var mm = cityMemories(c);
      return { id: c.id, name: c.name,
        photos: mm.photos.map(function (p) { return { id: p.id, caption: p.caption || '', album_id: p.album_id || '', album_title: p.album_title || '', city_id: p.city_id || '', via: feedCityMatch(p, c) }; }),
        diaries: mm.diaries.map(function (d) { return { id: d.id, title: d.title || '', entry_date: d.entry_date || '', city_id: d.city_id || '', via: diaryCityMatch(d, c) }; }) };
    },
    albums: function () {
      return feedGroups(S.feed).filter(function (g) { return !!g.album; }).map(function (g) {
        return { album: g.album, title: g.items[0].album_title || '', n: g.items.length, city_id: g.items[0].city_id || '' };
      });
    },
    chanceDeck: function () { return BM_CHANCE.map(function (c) { return { k: c.k, t: c.t, amt: c.amt == null ? null : c.amt, to: c.to == null ? null : c.to, move: c.move == null ? null : c.move, coin: c.coin == null ? null : c.coin }; }); },
    keyDeck: function () { return BM_KEYS.length; }
  };
  /* 점검용(v67) — 자금 부족·매각·대출 시나리오를 만들기 위해 지갑·소유·위치를 지정한다(테스트에서만 호출) */
  if (typeof window !== 'undefined') window.__bmSet = function (patch) {
    if (!BM || BM.phase !== 'play' || !patch) return false;
    if (Array.isArray(patch.cash)) patch.cash.forEach(function (v, i) { if (BM.players[i] && v != null) BM.players[i].cash = Number(v) || 0; });
    if (Array.isArray(patch.pos)) patch.pos.forEach(function (v, i) { if (BM.players[i] && v != null) BM.players[i].pos = Number(v) || 0; });
    if (Array.isArray(patch.debt)) patch.debt.forEach(function (v, i) { if (BM.players[i] && v != null) BM.players[i].debt = Number(v) || 0; });
    if (Array.isArray(patch.loans)) patch.loans.forEach(function (v, i) { if (BM.players[i] && v != null) BM.players[i].loans = Number(v) || 0; });
    if (Array.isArray(patch.skip)) patch.skip.forEach(function (v, i) { if (BM.players[i] && v != null) BM.players[i].skip = Math.max(0, Number(v) || 0); });
    if (patch.owners) BM.owners = bmNormOwners(patch.owners);
    if (patch.turn != null) BM.turn = Number(patch.turn) === 1 ? 1 : 0;
    if (patch.debt && !Array.isArray(patch.debt)) BM.players.forEach(function (pl) { pl.debt = Number(patch.debt) || 0; });
    if (patch.loans && !Array.isArray(patch.loans)) BM.players.forEach(function (pl) { pl.loans = Number(patch.loans) || 0; });
    try { bmRender(); } catch (e) {}
    if (BM.mode === 'online' && ON.active) { try { bmOnlineSync({ render: true }); } catch (e) {} }
    return true;
  };
  if (typeof window !== 'undefined') window.__bmState = function () {
    return {
      phase: BM.phase, mode: BM.mode, turn: BM.turn, busy: !!BM.busy, over: !!BM.over, winner: BM.winner,
      reason: BM.reason || '', kind: BM.kind || '', goal: BM_WIN_CASH,
      netCash: (BM.players || []).map(bmNetCash),
      dice: BM.dice.slice(), dbl: BM.dbl || 0, gid: BM.gid || '', rev: BM.rev || 0,
      players: (BM.players || []).map(function (p) { return { name: p.name, em: p.em, ai: !!p.ai, cash: p.cash, pos: p.pos, skip: p.skip, debt: p.debt || 0, loans: p.loans || 0 }; }),
      owners: BM.owners, log: BM.log.slice(0, 8),
      mission: BM.mission ? { mid: BM.mission.mid, from: BM.mission.from, to: BM.mission.to, text: BM.mission.text, place: BM.mission.place, done: !!BM.mission.done } : null,
      rage: { on: !!bmRage.on, hold: !!bmRage.hold, p: bmRage.p, maxed: !!bmRage.maxed },
      on: { joined: !!ON.joined, peerOnline: !!ON.peerOnline, active: !!ON.active, infoOpen: !!ON.infoOpen,
        resultOpen: !!ON.resultOpen, mirrorDice: !!ON.mirrorDice, myTurn: bmIsMyTurn(), finishRx: ON.finishRx || 0,
        backup: (function () { try { return !!localStorage.getItem(bmOnKey()); } catch (e) { return false; } })() },
      n: BM_N, def: BM_DEF.length, cells: Object.keys(BM_PLACES).length
    };
  };

  /* 점검용 상태 노출 — v74 부루마불 톡 상태(앱 동작에는 관여하지 않는다) */
  if (typeof window !== 'undefined') window.__bmChat = function () {
    var t = document.getElementById('bmChatToast');
    var h = document.getElementById('bmChat');
    var l = document.getElementById('bmChatLast');
    var list = document.getElementById('bmChatList');
    return {
      open: !!BMC.open, tab: BMC.tab, unread: BMC.unread || 0, count: BMC.list.length, gid: BMC.gid || '',
      list: BMC.list.map(function (m) { return { from: m.from, kind: m.kind, text: m.text, sid: m.sid, ts: m.ts, mid: m.mid }; }),
      toast: t ? { on: t.classList.contains('on'), text: String(t.innerText || '').replace(/\s+/g, ' ').trim(),
        sticker: !!t.querySelector('.ct-bub.sticker'), who: (function () { var w = t.querySelector('.ct-who'); return w ? w.textContent : ''; })() } : null,
      bar: l ? String(l.textContent || '') : '',
      sheet: !!(h && !h.hidden && h.classList.contains('on')),
      sheetScroll: list ? [list.scrollWidth, list.clientWidth] : null,
      tabs: document.getElementById('bmChatTabs') ? document.getElementById('bmChatTabs').children.length : 0,
      sticks: document.querySelectorAll('#bmChatSticks .bm-cs-stick, #bmChatSticks .bm-cs-emoji').length,
      chips: document.querySelectorAll('#bmChatQuick .bm-cs-chip').length
    };
  };

  /* 점검용 상태 노출 — 앱 동작에는 관여하지 않는다 (v58: ❄️ 눈·시즌 D-day) */
  if (typeof window !== 'undefined') window.__snowState = function () {
    var cv = document.getElementById('snow');
    var cs = cv ? getComputedStyle(cv) : null;
    return {
      on: !!SNOW.on,
      canvas: !!cv,
      hidden: cv ? !!cv.hidden : true,
      count: SNOW.flakes.length,
      pointerEvents: cs ? cs.pointerEvents : null,
      zIndex: cs ? cs.zIndex : null,
      w: cv ? Math.round(cv.getBoundingClientRect().width) : 0,
      h: cv ? Math.round(cv.getBoundingClientRect().height) : 0,
      raf: SNOW.raf,
      y0: SNOW.flakes[0] ? Math.round(SNOW.flakes[0].y * 10) / 10 : null,
      pref: (function () { try { return localStorage.getItem(SNOW_KEY); } catch (e) { return null; } }()),
      chip: !!document.getElementById('snowChip'),
      chipOn: (function () { var c = document.getElementById('snowChip'); return !!(c && c.classList.contains('on')); })()
    };
  };
  if (typeof window !== 'undefined') window.__seasonState = function () {
    var chip = document.getElementById('seasonChip');
    return {
      text: chip ? String(chip.textContent || '').trim() : '',
      badge: !!chip,
      diary: (function () { var d = document.querySelector('#dySeason .dy-season-chip'); return d ? String(d.textContent || '').trim() : ''; })(),
      events: upcomingEvents().slice(0, 6).map(function (e) {
        return { label: e.label, date: e.date, days: e.days, kind: e.kind };
      })
    };
  };

  /* 점검용 상태 노출 — 앱 동작에는 관여하지 않는다 (v57: ✨ 입력창 아래 자동 교정 칩 상태) */
  if (typeof window !== 'undefined') window.__spellState = function () {
    var chip = document.getElementById('spellChip');
    var inp = document.getElementById('chatInput');
    return {
      bar: !!(chip && !chip.hidden),          /* v56 이름 그대로 — 이제 칩이 떠 있는지 */
      chip: !!(chip && !chip.hidden),
      chipText: chip ? String(chip.innerText || '').replace(/\s+/g, ' ').trim() : '',
      chipTop: chip ? Math.round(chip.getBoundingClientRect().top) : null,
      inputTop: inp ? Math.round(inp.getBoundingClientRect().top) : null,
      inputBottom: inp ? Math.round(inp.getBoundingClientRect().bottom) : null,
      out: S.spell ? S.spell.out : null,
      count: S.spell ? S.spell.count : 0,
      input: inp ? inp.value : '',
      rules: (window.Spell && window.Spell.rules) ? window.Spell.rules.length : 0
    };
  };

  /* 점검용 상태 노출 — 앱 동작에는 관여하지 않는다 (보드·폭탄·복권 상태를 밖에서 확인할 때만) */
  if (typeof window !== 'undefined') window.__CD = Object.assign(window.__CD || {}, {
    snd: SND, G: G, paint: gPaint, lot: LOT,
    /* v60 점검용 — 알림 워터마크·이번 세션에 띄운 알림 수·대기 중인 묵음 (동작에는 관여하지 않는다) */
    nf: {
      watermark: function () { return NF.wm; },
      notified: function () { return NF.shown; },
      pending: function () { return NF.pending.length; },
      flush: nfFlush,
      accept: nfAccept,
      base: nfBase,
      notify: notifyPartnerMsg,
      poll: pollNewMsgs,
      state: function () { return { wm: NF.wm, ids: NF.order.slice(), shown: NF.shown, loaded: S.msgsLoaded }; }
    },
    lotApi: {
      pct: lotPct, cellPct: lotCellPct, pairPct: lotPairPct, sync: lotSync,
      deal: lotDeal, reveal: lotReveal, sweep: lotSweepAll, mark: lotMarkLine,
      tickets: lotTickets, free: lotFreeLeft, plan: gBombPlan, use: gUseItem
    },
    /* v69 점검용 — 흑곰팡 최고점 저장·레벨 밸런스·3×3 루프 방어 확인 */
    pangApi: {
      saveBest: gSaveBest, levelCheck: gLevelCheck, target: gTarget, mult: gMult,
      resolve: gResolve, swap: gDoSwap, matches: gFindMatches, detonate: gDetonate
    }
  });

  /* ══════════════ 시작 ══════════════ */
  async function init() {
    buildStickerTray();
    initMapZoom();
    initMapShare();     /* 📸 지도 공유 카드 (v62) */
    msInit();           /* 🧲 마그넷 출시·매장 탭 (v73) */
    bmBind();           /* 🎲 커플 부루마불 (v65) */
    bind();
    setupViewportFit();
    snowInit();          /* ❄️ 겨울 눈 — 저장한 선택(없으면 12·1·2월이면 켜짐) */
    /* CDN이 조금 늦게 도착하는 경우 잠깐 기다린다 */
    for (var w = 0; w < 25 && !sb; w++) {
      await new Promise(function (r) { setTimeout(r, 200); });
      if (window.supabase && window.supabase.createClient) {
        sb = window.supabase.createClient(SB_URL, SB_KEY, { auth: { persistSession: false, autoRefreshToken: false } });
      }
    }
    if (!sb) {
      $('#boot').hidden = true;
      showGate('앱 라이브러리를 못 불러왔어요. 새로고침 해주세요');
      return;
    }
    /* 링크·저장소에서 세션을 되살린다 (아이패드 홈 화면 앱은 사파리와 저장소를 따로 쓰기도 한다) */
    var urlSess = sessionFromUrl();
    var saved = loadSession();
    var fromUrl = !!(urlSess.code && urlSess.pin);
    var fromStore = !!(saved.code && saved.pin);
    if (fromUrl) {
      /* 링크로 들어온 순간 세 곳에 먼저 적어 둔다 — 로그인이 성공하든 안 하든 기기에 남는다 */
      saved = { code: urlSess.code, pin: urlSess.pin, me: urlSess.me || saved.me || 'a' };
      persistSession(saved.code, saved.pin, saved.me, { noUrl: true });
      fromStore = true;
    }
    var roomEl = $('#inRoom'), pinEl = $('#inPin');
    if (roomEl) roomEl.value = saved.code || '';
    if (pinEl) pinEl.value = saved.pin || '';
    setGateRole(urlSess.me || saved.me || 'a', { soft: !fromStore });

    if (fromStore) {
      var res = await enterRoom(saved.code, saved.pin, saved.me || 'a', { auto: true });
      if (res.ok) {
        $('#boot').hidden = true;
        return;
      }
      showGate(res.msg || '');
    } else {
      showGate('');
    }
    $('#boot').hidden = true;
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }

  /* iOS Safari/PWA 핀치·더블탭 확대 차단 */
  ['gesturestart', 'gesturechange', 'gestureend'].forEach(function (ev) {
    document.addEventListener(ev, function (e) { e.preventDefault(); }, { passive: false });
  });

  /* PWA 서비스워커 (새 버전 감지 시 자동 새로고침) */
  if ('serviceWorker' in navigator) {
    var refreshing = false;
    navigator.serviceWorker.addEventListener('controllerchange', function () {
      if (!refreshing) { refreshing = true; location.reload(); }
    });
    /* v54 — 알림을 눌러 앱이 열리면 서비스워커가 보내는 배지 재계산 요청 */
    navigator.serviceWorker.addEventListener('message', function (e) {
      var d = (e && e.data) || {};
      if (d.type === 'badge-sync') syncAppBadge(true);
    });
    window.addEventListener('load', function () {
      navigator.serviceWorker.register('sw.js').then(function (reg) {
        if (reg && reg.update) reg.update().catch(function () {});
      }).catch(function () {});
    });
  }
})();
