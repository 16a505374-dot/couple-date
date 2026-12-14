-- v34 · 프로필 사진(아바타) — 유진(a)·은지(b) 각자의 사진 URL 을 방에 함께 저장한다.
-- 빈 문자열('')이면 앱이 기본 일러스트(assets/avatar-bear.png · assets/avatar-rabbit.png)를 보여 준다.
-- (기본값을 ''로 두어 상대의 옛 화면도 그대로 이름·이모지로 동작한다)

alter table public.couple_rooms
  add column if not exists avatar_a text default '';
alter table public.couple_rooms
  add column if not exists avatar_b text default '';

-- 이미 있던 행도 빈 문자열로 채운다 (null 이면 UPDATE 비교/렌더링에서 헷갈리지 않게)
update public.couple_rooms set avatar_a = '' where avatar_a is null;
update public.couple_rooms set avatar_b = '' where avatar_b is null;

-- Realtime: couple_rooms 는 이미 publication 에 들어 있으므로 UPDATE 이벤트로 avatar_a/avatar_b 변경이 전달된다.
-- (앱에서는 avatar_a·avatar_b 를 '읽음 표시만 바뀐 경우' 판별 목록에 넣어, 사진이 바뀌면 바로 다시 그린다)
