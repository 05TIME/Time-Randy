-- Append-only HAUNTRACE execution traces for TIMEŒ CHAMBER.
-- Current CHAMBER authorization is owner-scoped; business_id is a tenant scope
-- label supplied by the authenticated server (business UUID or personal owner UUID).
-- Do not expose service-role credentials to clients.

create table if not exists public.timeoe_execution_traces (
  id uuid primary key default gen_random_uuid(),
  trace_id uuid not null,
  owner_id uuid not null references auth.users(id) on delete cascade,
  actor_id uuid not null references auth.users(id) on delete cascade,
  business_id uuid not null,
  agent_id text not null check (char_length(agent_id) between 1 and 128),
  agent_version text not null check (char_length(agent_version) between 1 and 128),
  command_id text not null check (char_length(command_id) between 1 and 128),
  task_id text null check (task_id is null or char_length(task_id) <= 128),
  schema_version integer not null check (schema_version > 0),
  recorded_at timestamptz not null,
  payload jsonb not null,
  payload_bytes integer not null check (payload_bytes between 1 and 1048576),
  created_at timestamptz not null default now(),
  constraint timeoe_execution_traces_business_trace_unique unique (business_id, trace_id),
  constraint timeoe_execution_traces_actor_owner_check check (actor_id = owner_id)
);

create index if not exists timeoe_execution_traces_owner_recorded_idx
  on public.timeoe_execution_traces (owner_id, recorded_at desc);
create index if not exists timeoe_execution_traces_owner_command_idx
  on public.timeoe_execution_traces (owner_id, command_id);

alter table public.timeoe_execution_traces enable row level security;

revoke all on table public.timeoe_execution_traces from anon, authenticated;
grant select, insert on table public.timeoe_execution_traces to authenticated;

drop policy if exists "owners read own execution traces" on public.timeoe_execution_traces;
create policy "owners read own execution traces"
  on public.timeoe_execution_traces
  for select to authenticated
  using ((select auth.uid()) = owner_id);

drop policy if exists "owners append own execution traces" on public.timeoe_execution_traces;
create policy "owners append own execution traces"
  on public.timeoe_execution_traces
  for insert to authenticated
  with check (
    (select auth.uid()) = owner_id
    and (select auth.uid()) = actor_id
  );

-- Intentionally no UPDATE or DELETE grants/policies: traces are append-only.
