-- Cover the actor_id foreign key on append-only HAUNTRACE traces.
create index if not exists timeoe_execution_traces_actor_idx
  on public.timeoe_execution_traces (actor_id);
