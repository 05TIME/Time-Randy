-- Harden authenticated HAUNTRACE trace appends.
-- A trace may use the caller's personal UUID or a business scope attached to
-- a chamber owned by the caller. This matches the current owner-scoped CHAMBER
-- model; shared business membership is not enabled by this schema.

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
    and (
      business_id = (select auth.uid())
      or exists (
        select 1
        from public.timeoe_chambers as chamber
        where chamber.owner_id = (select auth.uid())
          and chamber.business_id = timeoe_execution_traces.business_id
      )
    )
  );
