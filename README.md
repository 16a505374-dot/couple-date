# 💑 우리 둘이 데이트

둘만 쓰는 커플 데이트 웹앱. 폰 브라우저(또는 홈 화면에 추가한 앱)에서 열면 두 사람 폰이 **실시간으로 동기화**됩니다.

- 주소: **https://16a505374-dot.github.io/couple-date/**
- 방 코드와 PIN은 따로 알려드려요 (둘만 아는 값이라 이 공개 저장소에는 적지 않았습니다). 설정에서 바꿀 수 있어요.

## 탭 소개

| 탭 | 내용 |
|---|---|
| 🏠 우리 | 함께한 날(D-day), 다가오는 기념일, 버킷리스트 |
| 💬 톡 | 크림·블러시·라벤더 파스텔 톡 — 내 말풍선은 로즈 코랄 그라데이션, 상대는 화이트 카드, 12종 이모티콘 + 📷 사진 보내기, 말풍선을 톡 치면 ❤️·🥰·👍·😂·😮·🥺 공감(토글·교체) |
| 📸 피드 | 인스타 감성 사진 피드 — 좋아요·댓글, 사진은 Supabase Storage에 저장 |
| 🌸 주기 | 생리(핑크)·가임기(주황)·배란일(보라)·안전한 날(민트) 캘린더 |
| 🗺️ 지도 | 대한민국 지도에서 도시를 톡 치면 🧲 자석 핀이 꽂히고 권역이 색칠됨. 다시 치면 메모·다녀온 날 기록 |

## 처음 쓰는 법

1. 위 주소를 폰 사파리(아이폰) / 크롬(안드로이드)으로 엽니다.
2. 방 코드와 PIN을 넣고, 내가 `나`인지 `자기`인지 고릅니다. (한 번 넣으면 기억합니다)
3. **아이폰**: 공유 → 홈 화면에 추가 / **안드로이드**: ⋮ → 홈 화면에 추가 → 앱처럼 실행됩니다.
4. 설정(⚙️)에서 처음 만난 날·이름·PIN을 바꾸고, `🔗 우리 방 링크 복사`로 상대에게 링크를 보내면 됩니다.

## 구조

```
index.html      화면 골격 (톡·피드·주기·지도 5탭)
style.css       디자인 (파스텔 톡 + 인스타 화이트 피드 + 비트윈 주기 컬러)
app.js          상태·Supabase 연동·실시간 구독·렌더링·웹 푸시 구독
stickers.js     12종 SVG 이모티콘 (미니앱 「우리 둘이 데이트」에서 그대로)
korea-map.js    시·도 경계 SVG 경로 + 도시 좌표 (오프라인 생성)
manifest.json   PWA 매니페스트, sw.js 서비스워커(오프라인 캐시 + 잠금화면 푸시)
```

- 백엔드: Supabase 무료 플랜 (프로젝트 `couple-date`, 리전 ap-northeast-2)
- 테이블: `couple_rooms`, `couple_messages`(`reactions jsonb` — `{"a":"❤️","b":"🥰"}` 사람별 공감 하나), `couple_feed`, `couple_comments`, `couple_bucket`, `couple_map`, `couple_push_subs`
- 스토리지: `couple-photos` (public read/insert)
- 실시간: 위 테이블 전부 `supabase_realtime` 발행에 등록
- 클라이언트는 `anon(publishable)` 키만 사용합니다. 서비스 롤 키는 절대 넣지 마세요.
- 접근 통제는 앱 레벨(방 코드 + PIN)입니다. DB 정책은 anon 이 방 단위로 읽고 쓰도록 열려 있으니, **PIN을 아는 사람만 방을 열 수 있다**는 점을 기억하세요.

## 🔔 잠금화면 푸시 알림 (웹 푸시)

앱을 꺼 두어도 상대가 톡을 보내면 아이폰 잠금화면에 알림이 뜹니다.

- Edge Function `send-push` (`supabase/functions/send-push/index.ts`)가 `couple_push_subs`에서 같은 방·상대 구독을 찾아
  RFC 8291(`aes128gcm`)로 암호화해 푸시 서비스(Apple/FCM)로 보냅니다. 만료(404/410) 구독은 자동 삭제.
- VAPID 키: 공개키는 `app.js`의 `VAPID_PUBLIC_KEY`, 비공개키는 Supabase Edge Function Secrets(`VAPID_PRIVATE_KEY`,
  `VAPID_PUBLIC_KEY`, `VAPID_SUBJECT`). 키를 바꾸면 두 곳을 같이 바꿔야 합니다.
- 프론트: 헤더 `🔔`을 켜면 알림 권한 요청 → `pushManager.subscribe` → `couple_push_subs` upsert, 끄면 구독 해제 + 행 삭제.
- 톡을 보내면 자동으로 `send-push`를 호출합니다(제목 `보낸사람 · 토끼와 흑곰`).

**아이폰에서 실제로 받으려면**: iOS 16.4 이상 + 사파리에서 **홈 화면에 추가한 앱**으로 열기 + 헤더 `🔔` 눌러 알림 허용(둘 다 각자 폰에서).

## 지도 데이터

- 시·도 경계: 통계청(KOSTAT) 2013 시·도 경계 간략화 데이터 (`southkorea/southkorea-maps` 배포본)
- 도시 좌표는 직접 입력한 시·군청 소재지 기준이며, 지도는 여행 기록용으로 단순화한 것입니다.
