-- TIMEŒ Focus-to-Earn integration for TIMEŒ CHAMBER.
-- Additive only: existing CHAMBER tables and policies are unchanged.

create table if not exists public.timeoe_focus_accounts (
  telegram_user_id bigint primary key,
  first_name text not null default '',
  username text,
  language_code text,
  first_seen_at timestamptz not null default now(),
  last_seen_at timestamptz not null default now()
);

create table if not exists public.timeoe_focus_sessions (
  id uuid primary key default gen_random_uuid(),
  telegram_user_id bigint not null references public.timeoe_focus_accounts(telegram_user_id) on delete cascade,
  state text not null default 'running' check (state in ('running','paused','completed','cancelled')),
  started_at timestamptz not null default now(),
  last_resumed_at timestamptz,
  accumulated_seconds integer not null default 0 check (accumulated_seconds >= 0),
  duration_seconds integer not null default 0 check (duration_seconds >= 0),
  completed_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  check ((state = 'completed' and completed_at is not null and duration_seconds >= 1500)
      or (state <> 'completed' and completed_at is null))
);

create unique index if not exists timeoe_focus_one_open_session_per_user
  on public.timeoe_focus_sessions(telegram_user_id)
  where state in ('running','paused');

create index if not exists timeoe_focus_sessions_user_created_idx
  on public.timeoe_focus_sessions(telegram_user_id, created_at desc);

create table if not exists public.timeoe_focus_events (
  id uuid primary key default gen_random_uuid(),
  telegram_user_id bigint not null references public.timeoe_focus_accounts(telegram_user_id) on delete cascade,
  session_id uuid references public.timeoe_focus_sessions(id) on delete set null,
  event_type text not null check (event_type in ('session_started','session_paused','session_resumed','session_completed','session_cancelled')),
  payload jsonb not null default '{}'::jsonb,
  recorded_at timestamptz not null default now()
);

create index if not exists timeoe_focus_events_user_recorded_idx
  on public.timeoe_focus_events(telegram_user_id, recorded_at desc);

alter table public.timeoe_focus_accounts enable row level security;
alter table public.timeoe_focus_sessions enable row level security;
alter table public.timeoe_focus_events enable row level security;

revoke all on public.timeoe_focus_accounts from anon, authenticated;
revoke all on public.timeoe_focus_sessions from anon, authenticated;
revoke all on public.timeoe_focus_events from anon, authenticated;
grant all on public.timeoe_focus_accounts to service_role;
grant all on public.timeoe_focus_sessions to service_role;
grant all on public.timeoe_focus_events to service_role;

-- Explicit deny policies make the intended access boundary visible to advisors.
drop policy if exists "focus accounts are service managed" on public.timeoe_focus_accounts;
create policy "focus accounts are service managed" on public.timeoe_focus_accounts
  for all to anon, authenticated using (false) with check (false);
drop policy if exists "focus sessions are service managed" on public.timeoe_focus_sessions;
create policy "focus sessions are service managed" on public.timeoe_focus_sessions
  for all to anon, authenticated using (false) with check (false);
drop policy if exists "focus events are service managed" on public.timeoe_focus_events;
create policy "focus events are service managed" on public.timeoe_focus_events
  for all to anon, authenticated using (false) with check (false);
