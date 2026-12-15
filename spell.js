/* ══════════════════════════════════════════════════════════════════════
   ✨ 맞춤법 교정 엔진 (v57)

   브라우저 안에서만 도는 오프라인 규칙 엔진이다.
   · 서버를 부르지 않아서 0.01초 안에 답이 나오고, 비행기 모드·지하철에서도 돈다.
   · 두 사람의 톡이 어디로도 나가지 않는다 (외부 맞춤법 API 는 아래 SPELL_API 참고).
   · 결과는 항상 "제안"이다. 앱은 원래 문장 → 교정 문장을 보여 주고 [적용]을 눌렀을 때만
     입력창을 바꾼다. 그래서 규칙이 과하게 잡아도 사용자가 되돌릴 수 있다.

   구조
     1) 낱말·어미 철자   : 됬→됐, 햇어→했어, 잇어→있어, 금새→금세 …
     2) 되/돼 · 안/않    : 문장에서의 자리(어미/서술)를 보고 고른다
     3) 띄어쓰기         : 할수있어→할 수 있어, 할꺼→할 거, 할께→할게, 이번주→이번 주 …
     4) 마무리           : 겹친 공백·문장부호 앞 공백 정리

   규칙 하나는 {re, to} (문자열 치환) 또는 {re, fn} (받침을 보고 판단) 이다.
   fn 은 (match, p1, p2, …) 를 받는다. 순서가 중요해서 위에서부터 차례로 적용한다.
   ══════════════════════════════════════════════════════════════════════ */
(function (global) {
  'use strict';

  /* ── 한글 음절 분해 (받침 확인·떼기) ───────────────────────────── */
  var JONG = ['', 'ㄱ', 'ㄲ', 'ㄳ', 'ㄴ', 'ㄵ', 'ㄶ', 'ㄷ', 'ㄹ', 'ㄺ', 'ㄻ', 'ㄼ', 'ㄽ', 'ㄾ', 'ㄿ', 'ㅀ',
    'ㅁ', 'ㅂ', 'ㅄ', 'ㅅ', 'ㅆ', 'ㅇ', 'ㅈ', 'ㅊ', 'ㅋ', 'ㅌ', 'ㅍ', 'ㅎ'];
  var SBASE = 0xAC00, SLAST = 0xD7A3;

  function isHangul(ch) {
    if (!ch) return false;
    var c = ch.charCodeAt(0);
    return c >= SBASE && c <= SLAST;
  }
  function jongOf(ch) {
    if (!isHangul(ch)) return '';
    return JONG[(ch.charCodeAt(0) - SBASE) % 28];
  }
  function dropJong(ch) {
    if (!isHangul(ch)) return ch;
    var c = ch.charCodeAt(0) - SBASE;
    return String.fromCharCode(SBASE + (c - (c % 28)));
  }

  /* ── 규칙표 ─────────────────────────────────────────────────────
     re 는 전역(g) 정규식. to 는 치환 문자열, fn 은 함수.
     fn 안에서 받침을 보는 규칙은 "그 글자에 ㄹ 받침이 있을 때만" 같은 조건을 건다. */

  var RULES = [];
  function rule(re, to, why) { RULES.push({ re: re, to: to, why: why }); }
  function ruleFn(re, fn, why) { RULES.push({ re: re, fn: fn, why: why }); }
  /* ㄹ 받침 뒤에만 띄어 쓰는 규칙 (할 때 / 할 거 / 먹을 때 …) */
  function afterRie(re, tail, why) {
    ruleFn(re, function (all, p1) {
      if (jongOf(p1) !== 'ㄹ') return all;
      return p1 + tail;
    }, why);
  }

  /* ═══ 1. 낱말·어미 철자 ═══════════════════════════════════════ */

  /* 유진님이 자주 쓰는 말 (모파지 = "뭐하지") */
  rule(/모파지/g, '뭐하지', '모파지 → 뭐하지');
  rule(/머하지/g, '뭐하지', '머하지 → 뭐하지');

  /* 자주 틀리는 낱말 */
  rule(/몇일/g, '며칠', '몇일 → 며칠');
  rule(/오랫만/g, '오랜만', '오랫만 → 오랜만');
  rule(/금새/g, '금세', '금새 → 금세');
  rule(/웬지/g, '왠지', '웬지 → 왠지');
  rule(/왠일/g, '웬일', '왠일 → 웬일');
  rule(/왠만/g, '웬만', '왠만 → 웬만');
  rule(/설레임/g, '설렘', '설레임 → 설렘');
  rule(/설레이는/g, '설레는', '설레이는 → 설레는');
  rule(/바램/g, '바람', '바램 → 바람');
  rule(/바랬/g, '바랐', '바랬 → 바랐');
  rule(/바래(?=요|여)/g, '바라', '바래요 → 바라요');
  rule(/바래(?=[\s.!?~,]|$)/g, '바라', '바래 → 바라');
  rule(/어의없/g, '어이없', '어의없다 → 어이없다');
  rule(/희안/g, '희한', '희안하다 → 희한하다');
  rule(/역활/g, '역할', '역활 → 역할');
  rule(/갯수/g, '개수', '갯수 → 개수');
  rule(/찌게/g, '찌개', '찌게 → 찌개');
  rule(/떡볶기/g, '떡볶이', '떡볶기 → 떡볶이');
  rule(/가르키/g, '가리키', '가르키다 → 가리키다');
  rule(/예기(?!치)/g, '얘기', '예기 → 얘기 (예기치 못한 은 그대로)');
  rule(/그져/g, '그저', '그져 → 그저');
  rule(/같애/g, '같아', '같애 → 같아');
  rule(/가튼/g, '같은', '가튼 → 같은');

  /* 받침·모음 오타 */
  rule(/됬/g, '됐', '됬 → 됐');
  rule(/됫/g, '됐', '됫 → 됐');
  rule(/됌/g, '됨', '됌 → 됨');
  rule(/됄/g, '될', '됄 → 될');
  rule(/됍/g, '됨', '됍 → 됨');
  rule(/됀/g, '된', '됀 → 된');
  rule(/되여/g, '되어', '되여 → 되어');
  rule(/되였/g, '되었', '되였 → 되었');
  rule(/돼었/g, '되었', '돼었 → 되었');
  rule(/뵈요/g, '봬요', '뵈요 → 봬요');
  rule(/뵈어/g, '봬', '뵈어 → 봬');
  rule(/거에요/g, '거예요', '거에요 → 거예요');
  rule(/거에여/g, '거예요', '거에여 → 거예요');
  rule(/거얘요/g, '거예요', '거얘요 → 거예요');
  rule(/이예요/g, '이에요', '이예요 → 이에요');
  rule(/아니여(?=[\s.!?~,]|$)/g, '아니에요', '아니여 → 아니에요');
  rule(/아니엿/g, '아니었', '아니엿 → 아니었');
  rule(/아니였/g, '아니었', '아니였 → 아니었');
  rule(/함니다/g, '합니다', '함니다 → 합니다');
  rule(/씁니다/g, '습니다', '씁니다 → 습니다');
  rule(/읍니다/g, '습니다', '읍니다 → 습니다');
  rule(/업써/g, '없어', '업써 → 없어');
  rule(/이써(?=[\s.!?~,]|$|요)/g, '있어', '이써 → 있어');
  rule(/해써/g, '했어', '해써 → 했어');
  rule(/어떻해/g, '어떡해', '어떻해 → 어떡해');
  rule(/어떻할/g, '어떡할', '어떻할 → 어떡할');
  rule(/어떡게/g, '어떻게', '어떡게 → 어떻게');
  /* 어케 · 어캐 → 어떻게 (톡에서 자주 쓰는 줄임말). 띄어쓰기는 아래 3번 구역에서
     "어떻게 하시나" 처럼 동사 앞을 띄운다. */
  rule(/어케/g, '어떻게', '어케 → 어떻게');
  rule(/어캐/g, '어떻게', '어캐 → 어떻게');
  rule(/하는대/g, '하는데', '하는대 → 하는데');
  rule(/했는대/g, '했는데', '했는대 → 했는데');
  rule(/되는대/g, '되는데', '되는대 → 되는데');
  rule(/니가/g, '네가', '니가 → 네가');

  /* 맞히다 / 맞추다 — 목적어를 보고 가른다 */
  rule(/(답|정답|문제|답안)(을|를) ?맞추/g, '$1$2 맞히', '답을 맞히다');
  rule(/(시간|약속|옷|박자|입맛|눈)(을|를) ?맞히/g, '$1$2 맞추', '시간을 맞추다');

  /* 겠 / 었 / 했 / 있 — 받침 오타 */
  rule(/겟(?=다|어|어요|습니다|는데|죠|네|지|음|냐|니|을|고)/g, '겠', '하겟다 → 하겠다');
  ruleFn(/([가-힣])엇(?=다|어|어요|습니다|는데|음|죠|네|니)/g, function (all, p1) {
    if (!jongOf(p1)) return all;                 /* 가엇다 처럼 받침 없으면 손대지 않음 */
    return p1 + '었';
  }, '먹엇다 → 먹었다');
  ruleFn(/([가-힣])써(?=[\s.!?~,]|$)/g, function (all, p1) {
    if (jongOf(p1) !== 'ㅆ') return all;          /* 써(쓰다), 해써 는 따로 처리 */
    return p1 + '어';
  }, '갔써 → 갔어');
  rule(/햇(?=어|다|는데|다가|음|죠|네|냐|니|습니다|습|고|지|잖|으면|을|겠|대|던|어요|었)/g, '했', '햇어 → 했어');
  rule(/잇(?=어|었|는|음|다|습니다|으|지|겠|네|냐|니|죠|어요|을)/g, '있', '잇어 → 있어');

  /* ═══ 2. 안/않 · 되/돼 · -야 되 ═══════════════════════════════ */

  /* 않(동사) 자리에 안(부사)이 와야 하는 자리 */
  rule(/않(?=\s?(?:되|돼|해|하|할|했|함|좋|싫|가|갈|먹|봤|봐|왔|와|그|잘))/g, '안', '않 되 → 안 돼');
  /* 안 + 서술어는 띄어 쓴다 (안했어 → 안 했어) */
  rule(/(^|[\s(])안(?=(?:됐|됨|될|했|햇|할|하|해|갔|왔|봤|줬|먹|마셨|잤|좋|많|아프|예쁘|비싸))/g,
    '$1안 ', '안했어 → 안 했어');   /* 되/돼 는 아래 안 되다 규칙이 맡는다 */

  /* 안 되다 — 서술 자리면 "안 돼", 꾸미는 자리면 "안 되" */
  rule(/안돼/g, '안 돼', '안돼 → 안 돼');
  rule(/안되(?=요|여)/g, '안 돼', '안되요 → 안 돼요');
  rule(/안되(?=서)/g, '안 돼', '안되서 → 안 돼서');
  rule(/안되(?=[는고면니까었겠ㅁㄹ지나도려게기함던잖든다])/g, '안 되', '안되는 → 안 되는');
  rule(/안되(?=[\s.!?~ㅋㅎ,]|$)/g, '안 돼', '안되 → 안 돼');

  /* -아야/-어야 되다 */
  rule(/([가-힣])야되(?=요|여)/g, '$1야 돼', '해야되요 → 해야 돼요');
  rule(/([가-힣])야되(?=서)/g, '$1야 돼', '해야되서 → 해야 돼서');
  rule(/([가-힣])야되(?=[는고면니까겠])/g, '$1야 되', '해야되는 → 해야 되는');
  rule(/([가-힣])야되(?=[\s.!?~ㅋㅎ,]|$)/g, '$1야 돼', '해야되 → 해야 돼');

  /* 되 / 돼 */
  rule(/되요/g, '돼요', '되요 → 돼요');
  rule(/되서/g, '돼서', '되서 → 돼서');
  rule(/돼(?=[다고는면니까었겠])/g, '되', '돼다 → 되다');

  /* ═══ 3. 띄어쓰기 ═════════════════════════════════════════════ */

  /* -(으)ㄹ 수 있다/없다 */
  ruleFn(/([가-힣])수(?=있|없)/g, function (all, p1) {
    if (jongOf(p1) !== 'ㄹ') return all;
    return p1 + ' 수 ';
  }, '할수있어 → 할 수 있어');
  /* 볼수도 있어 → 볼 수도 있어 (수 + 조사까지 한 덩어리로 띄운다) */
  ruleFn(/([가-힣])수(도|가|는|밖에)/g, function (all, p1, p2) {
    if (jongOf(p1) !== 'ㄹ') return all;
    return p1 + ' 수' + p2 + ' ';
  }, '할수밖에 → 할 수밖에');

  /* 것 같다 / 줄 알다 */
  rule(/것같/g, '것 같', '것같아 → 것 같아');
  rule(/거같/g, '거 같', '거같아 → 거 같아');
  rule(/줄알/g, '줄 알', '줄알았어 → 줄 알았어');
  rule(/줄몰/g, '줄 몰', '줄몰랐어 → 줄 몰랐어');

  /* 의존명사 — ㄹ 받침 뒤에서만 (그때·이때 같은 한 단어는 건드리지 않는다) */
  afterRie(/([가-힣])때(?=[\s.,!?~에도는]|$)/g, ' 때', '할때 → 할 때');
  afterRie(/([가-힣])텐데/g, ' 텐데', '할텐데 → 할 텐데');
  afterRie(/([가-힣])터(?=[이인]|[\s.!?~,]|$)/g, ' 터', '할터인데 → 할 터인데');
  afterRie(/([가-힣])껄(?=[\s.,!?~]|$)/g, ' 걸', '할껄 → 할 걸');
  afterRie(/([가-힣])꺼(?=[\s.,!?~야같이었임]|$)/g, ' 거', '할꺼야 → 할 거야');
  afterRie(/([가-힣])뿐(?=[\s.,!?~이만]|$)/g, ' 뿐', '할뿐 → 할 뿐');
  afterRie(/([가-힣])바에/g, ' 바에', '할바에 → 할 바에');
  rule(/(는|은|던|을|한|된|인|할|갈|볼|올|줄)것(?=[이다을은이가이도만]|[\s.,!?~]|$)/g, '$1 것', '하는것 → 하는 것');
  rule(/(았|었|했|겠|는|던|을|ㄹ)만큼/g, '$1 만큼', '아는만큼 → 아는 만큼');

  /* 위에서 "할 거"로 띄운 뒤에 붙은 거 같다 (할꺼같아 → 할 거 같아) */
  rule(/거같/g, '거 같', '할꺼같아 → 할 거 같아');
  /* 할거야 / 할거예요 (열거하다·놀거리 같은 낱말은 그대로) */
  afterRie(/([가-힣])거(?=[야예이었임])/g, ' 거', '할거야 → 할 거야');

  /* -할 게 (할께 → 할게, 붙여 쓴다) */
  ruleFn(/([가-힣])께(?=요|[\s.,!?~]|$)/g, function (all, p1) {
    if (jongOf(p1) !== 'ㄹ') return all;          /* 부모님께 같은 높임 조사는 그대로 */
    return p1 + '게';
  }, '할께 → 할게');

  /* 어떻게 하다·되다 — 동사 앞은 띄어 쓴다 (어케하시나 → 어떻게 하시나)
     "어떻게든" 은 동사가 아니라서 건드리지 않는다. */
  rule(/어떻게(?=하|해|했|할|함|합|됨|되|될|돼|보|써|쓸)/g, '어떻게 ', '어떻게해 → 어떻게 해');

  /* 이번 주 / 다음 주 */
  rule(/(이번|다음|지난|저번)주(?=[\s에는도부터말초중,]|$)/g, '$1 주', '이번주 → 이번 주');
  /* 며칠 전에 / 일주일 뒤에 / 한 달 */
  rule(/(한|두|세|네|몇)달/g, '$1 달', '한달 → 한 달');
  rule(/(며칠|일주일|이틀|사흘|하루|열흘|한 달|두 달|세 달|몇 달)(전|뒤|후)(?=[\s에부터는도,]|$)/g, '$1 $2', '며칠전에 → 며칠 전에');

  /* 수량 — 몇 개 / 한 개 */
  rule(/몇(?=(?:개|명|번|시|마리|잔|권|장|대|그릇|살|시간|분|달|해|년|월|가지|군데))/g, '몇 ', '몇개 → 몇 개');
  rule(/(한|두|세|네|다섯|여섯|일곱|여덟|아홉|열)(개(?!골)|명|마리|잔|권|장|그릇|시간|살|가지|군데)/g,
    '$1 $2', '한개 → 한 개');

  /* 내 거 / 네 거 */
  rule(/(내|네|니|제|저|너)꺼/g, function (all, p1) {
    var map = { '내': '내 거', '네': '네 거', '니': '네 거', '제': '제 거', '저': '제 거', '너': '너 거' };
    return map[p1] || all;
  }, '내꺼 → 내 거');

  /* ~대로 (그데로 → 그대로) */
  rule(/([가-힣])데로/g, '$1대로', '마음데로 → 마음대로');

  /* 할려고 → 하려고 (하다·가다·보다·오다·주다·되다 처럼 ㄹ이 어미로 붙은 꼴만) */
  rule(/(할|갈|볼|올|줄|될)려(?=고|면|는|다|구)/g, function (all, p1) {
    var map = { '할': '하', '갈': '가', '볼': '보', '올': '오', '줄': '주', '될': '되' };
    return (map[p1] || p1) + '려';
  }, '할려고 → 하려고');

  /* ═══ 4. 마무리 (공백·문장부호) ═══════════════════════════════ */
  rule(/[ \t]{2,}/g, ' ', '겹친 공백 정리');
  rule(/ ?([!?,])(?![!?,.])/g, function (all) {
    /* 문장부호 앞 공백만 지운다 (ㅋㅋ ! → ㅋㅋ!) */
    return String(all).replace(/^\s+/, '');
  }, '문장부호 앞 공백 정리');
  rule(/^[ \t]+|[ \t]+$/g, '', '앞뒤 공백 정리');

  /* ── 적용 ─────────────────────────────────────────────────── */
  function applyRules(text) {
    var s = text;
    for (var i = 0; i < RULES.length; i++) {
      var r = RULES[i];
      try {
        s = r.fn ? s.replace(r.re, r.fn) : s.replace(r.re, r.to);
      } catch (e) { /* 규칙 하나가 죽어도 나머지는 계속 */ }
    }
    return s;
  }

  /* ── 원문 ↔ 교정문에서 바뀐 자리 찾기 (화면에 굵게 표시) ────────
     글자 단위 LCS. 톡은 짧아서(보통 100자 안팎) 부담이 없다. */
  function diffSpans(a, b) {
    var n = a.length, m = b.length;
    if (!n || !m || n * m > 400000) return [];
    var dp = [], i, j;
    for (i = 0; i <= n; i++) {
      dp.push(new Array(m + 1).fill(0));
    }
    for (i = n - 1; i >= 0; i--) {
      for (j = m - 1; j >= 0; j--) {
        dp[i][j] = a.charCodeAt(i) === b.charCodeAt(j)
          ? dp[i + 1][j + 1] + 1
          : Math.max(dp[i + 1][j], dp[i][j + 1]);
      }
    }
    /* 같은 글자 짝을 따라가며 그 사이(바뀐 구간)를 모은다 */
    var spans = [], gap = null, x = 0, y = 0;
    function flush() {
      if (gap && (gap.aEnd > gap.aStart || gap.bEnd > gap.bStart)) spans.push(gap);
      gap = null;
    }
    while (x < n && y < m) {
      if (a.charAt(x) === b.charAt(y)) {
        flush();
        x++; y++;
      } else {
        if (!gap) gap = { aStart: x, aEnd: x, bStart: y, bEnd: y };
        if (dp[x + 1] && dp[x + 1][y] >= dp[x][y + 1]) { x++; gap.aEnd = x; }
        else { y++; gap.bEnd = y; }
      }
    }
    if (x < n || y < m) {
      if (!gap) gap = { aStart: x, aEnd: n, bStart: y, bEnd: m };
      else { gap.aEnd = n; gap.bEnd = m; }
    }
    flush();
    /* 한 글자만 사이에 두고 떨어진 구간은 한 덩어리로 (읽기 좋게) */
    var merged = [];
    for (i = 0; i < spans.length; i++) {
      var cur = spans[i], prev = merged[merged.length - 1];
      if (prev && cur.aStart - prev.aEnd <= 1 && cur.bStart - prev.bEnd <= 1) {
        prev.aEnd = cur.aEnd; prev.bEnd = cur.bEnd;
      } else {
        merged.push({ aStart: cur.aStart, aEnd: cur.aEnd, bStart: cur.bStart, bEnd: cur.bEnd });
      }
    }
    return merged;
  }

  /* 바뀐 조각을 <mark> 로 감싼 HTML (말풍선·바에 미리보기로 쓴다) */
  function highlight(orig, out, spans) {
    spans = spans || diffSpans(orig, out);
    if (!spans.length) return esc(out);
    var html = '', last = 0;
    for (var i = 0; i < spans.length; i++) {
      html += esc(out.slice(last, spans[i].bStart));
      html += '<mark>' + esc(out.slice(spans[i].bStart, spans[i].bEnd)) + '</mark>';
      last = spans[i].bEnd;
    }
    html += esc(out.slice(last));
    return html;
  }
  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  /* ── 공개 API ─────────────────────────────────────────────────
     check('안되요') → {ok:true, orig, out, spans:[…], count, changed}
     맞춤법 엔진이 할 일이 없으면 out 은 입력과 같다. */
  function check(text) {
    var src = String(text == null ? '' : text);
    if (!src.trim()) return { ok: true, orig: src, out: src, spans: [], count: 0, changed: false, ms: 0 };
    var t0 = (global.performance && global.performance.now) ? global.performance.now() : Date.now();
    var out = applyRules(src);
    var spans = diffSpans(src, out);
    var t1 = (global.performance && global.performance.now) ? global.performance.now() : Date.now();
    return {
      ok: true,
      orig: src,
      out: out,
      spans: spans,
      count: spans.length,
      changed: out !== src,
      ms: Math.round((t1 - t0) * 100) / 100
    };
  }

  var API = {
    check: check,
    apply: applyRules,
    highlight: highlight,
    diffSpans: diffSpans,
    rules: RULES,
    version: 'v57'
  };
  global.Spell = API;
  global.__spellCheck = check;      /* 테스트용 (Playwright 에서 바로 부른다) */
  /* 외부 맞춤법 API — v56 실측 결과 브라우저에서 CORS 로 바로 부를 수 있는 무료 공개 API 가
     없어서(부산대·네이버 검사기는 Cloudflare/CORS 차단, 남는 것은 비공식 래퍼뿐) 쓰지 않는다.
     나중에 쓸 수 있는 엔드포인트가 생기면 여기에 주소를 넣으면 check() 가 먼저 규칙으로 다듬고
     실패하면 그대로 규칙 결과를 돌려준다. 비워 두면 네트워크를 전혀 타지 않는다. */
  global.SPELL_API = '';
})(typeof window !== 'undefined' ? window : this);
