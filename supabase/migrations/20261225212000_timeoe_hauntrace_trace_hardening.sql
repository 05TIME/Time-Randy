-- Harden authenticated HAUNTRACE trace appends.
-- Until shared business membership is implemented, trace scope is the caller's
-- own UUID. This prevents an authenticated client from claiming another tenant.

alter table public.timeoe_execution_traces
  add constraint timeoe_execution_traces_payload_size_check
  check (octet_length(payload::text) between 1 and 1048576);

drop policy if exists "owners append own execution traces" on public.timeoe_execution_traces;
create policy "owners append own execution traces"
  on public.timeoe_execution_traces
  for insert to authenticated
  with check (
    (select auth.uid()) = owner_id
    and (select auth.uid()) = actor_id
    and business_id = (select auth.uid())
  );
