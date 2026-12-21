-- 「토끼와 흑곰」 v70 — 🗓️ 교환일기 기간(시작일 ~ 종료일)
-- 적용 대상: Supabase 프로젝트 couple-date (njydvqnzdfuecffandoj)
--
-- couple_diaries.end_date — 기간 일기의 마지막 날('YYYY-MM-DD').
--   · entry_date = 시작일, end_date = 종료일. 둘 사이의 모든 날이 "그 일기"로 묶인다.
--   · 빈 문자열('') = 기간 없음(하루만, entry_date 하루). v69 이전 행은 전부 '' 로 채워져
--     기존 단일 날짜 일기와 100% 그대로 호환된다. 데이터 UPDATE 없음.
--   · 종료일이 시작일과 같거나 비어 있으면 앱이 '' 로 저장한다(단일 날짜).

alter table public.couple_diaries
  add column if not exists end_date text not null default '';

comment on column public.couple_diaries.end_date is
  '📖 기간 교환일기 종료일 YYYY-MM-DD — 빈 값이면 하루(entry_date)만';

-- 새 컬럼도 테이블 단위 권한을 그대로 따라간다 (anon/authenticated 는 이미 전체 권한 보유).
grant select, insert, update, delete on public.couple_diaries to anon, authenticated;
