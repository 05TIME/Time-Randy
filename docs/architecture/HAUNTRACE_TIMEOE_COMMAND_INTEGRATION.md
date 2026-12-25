# HAUNTRACE × TIMEŒ COMMAND integration

## Status

Architecture proposal / integration contract. This document does **not** claim that HAUNTRACE is already running inside TIMEŒ. The current HAUNTRACE repository is a TypeScript deterministic-agent skeleton with a browser Séance viewer; TIMEŒ COMMAND is currently a Python/Flask service with Supabase-backed command, task and event records. A tested cross-runtime adapter is required before runtime integration can be called complete.

## Objective

Use HAUNTRACE as the execution provenance, deterministic replay and tamper-evidence layer for TIMEŒ COMMAND. Keep responsibilities separate:

- TIMEŒ COMMAND owns authentication, authorization, orchestration, business rules, approval gates and external side effects.
- HAUNTRACE owns deterministic execution traces, replay, what-if comparisons and hash-chain verification.
- Supabase remains the persistent system of record for TIMEŒ business data. Trace storage must be access-controlled and must not become a public share link by default.

## Integration boundary

Introduce a versioned, internal adapter between the Python TIMEŒ backend and the TypeScript HAUNTRACE core. The adapter must be private to the backend network/process and must not expose an unauthenticated public endpoint.

Proposed adapter operations:

1. `record_run`: accept a normalized run envelope and return a trace identifier, trace format version and chain head.
2. `verify_trace`: verify the complete recorded chain and return a boolean plus the first invalid step, if any.
3. `replay_run`: replay only against the same versioned agent definition and deterministic inputs; return a replay result and comparison.
4. `what_if`: apply an explicit, recorded intervention to a copy of the original observations; never mutate the original run or business history.
5. `get_trace`: return an authorized trace projection for the TIMEŒ UI.

All operations must validate schema and size limits. The adapter must pin the HAUNTRACE core version and trace schema version. Unknown versions fail closed.

## Normalized trace envelope

Each trace should carry:

- `trace_id`, `schema_version`, `agent_id`, `agent_version`, `command_id`, `task_id`
- deterministic seed and injected-clock parameters
- ordered, minimized observations and state transitions
- selected rule/action identifiers and human-readable decision reasons
- timestamps needed for audit display (wall-clock timestamps kept separate from simulated/injected time)
- parent/previous hash and resulting chain hash per step
- completion status and verification result

Do not put credentials, access tokens, passwords, private keys, raw payment details, or unnecessary personal data in traces. Prefer stable internal IDs and redacted/minimized payloads. Never place sensitive traces in URL fragments or public share links.

## TIMEŒ command lifecycle

1. Authenticate the caller and authorize access to the relevant business as TIMEŒ already does.
2. Normalize the command/task inputs and capture the exact agent and rule versions.
3. Record a run-start envelope before execution.
4. Execute the task through the existing TIMEŒ worker and approval controls.
5. Record each decision/result as a trace step; do not let HAUNTRACE independently trigger external actions.
6. Verify the trace chain before marking the audit status verified.
7. Persist trace metadata and protected trace content with the command/task association.
8. Expose verification state and a redacted explanation in the authenticated command snapshot.
9. Permit replay and what-if only as read-only simulations; label them clearly as simulations.

If trace recording or verification fails, mark the audit state as unavailable/failed and do not claim the run is verified. Whether a business task may continue must be an explicit per-task policy; high-impact or external-effect tasks should fail closed until their audit record is durable.

## Suggested persistence model

Add a migration only after the adapter contract and RLS policies are reviewed:

- `timeoe_agent_traces`: trace metadata, owner/business scope, command/task foreign keys, schema/core versions, chain head, verification state, created timestamp.
- `timeoe_agent_trace_steps`: ordered step records or a protected object-storage pointer, per-step hashes, redaction metadata.
- RLS: business membership/ownership checks consistent with existing TIMEŒ tables; no anonymous access; no cross-business reads.
- Retention and deletion policy: documented per business and legal requirements.

Avoid storing duplicate raw business payloads. If object storage is used, keep buckets private and issue short-lived authorized access only after server-side business authorization.

## API shape (proposed; not implemented)

- `GET /timeoe/commands/<command_id>/traces` — authorized trace metadata.
- `GET /timeoe/traces/<trace_id>` — authorized redacted trace view.
- `POST /timeoe/traces/<trace_id>/verify` — re-run chain verification.
- `POST /timeoe/traces/<trace_id>/replay` — read-only deterministic replay.
- `POST /timeoe/traces/<trace_id>/what-if` — read-only intervention simulation.

Every route must reuse TIMEŒ authentication and business authorization. Do not expose the service-role key or allow client-supplied agent code to execute.

## Acceptance criteria

- Same agent version + same normalized inputs + same seed + same injected clock produces byte-equivalent decision output.
- Replay mismatch is reported, not silently repaired.
- Any modified, missing, reordered or truncated step is detected by verification.
- What-if output is separate from the source trace and cannot update source records.
- Unauthorized users cannot list, read, verify or replay another business's traces.
- Trace payloads contain no secrets and pass schema/size limits.
- Unit, property-based, integration, authorization and migration/RLS tests pass.
- Existing TIMEŒ command behavior and approval gates remain unchanged when audit integration is disabled.

## Implementation sequence

1. **Contract and threat model** — agree trace schema, redaction, failure policy and ownership boundary.
2. **Adapter spike** — call the pinned HAUNTRACE TypeScript core from the Python service in a controlled test harness; prove deterministic run, replay, what-if and verification.
3. **Persistence and RLS** — add private trace tables/storage and migration tests.
4. **Worker instrumentation** — record task lifecycle and decisions without moving side-effect authority out of TIMEŒ.
5. **Authenticated API and UI** — expose verification status, explain-run and read-only replay/what-if.
6. **Hardening** — test tampering, replay drift, version mismatch, malformed/oversized traces, redaction and cross-business isolation.

## Non-goals

- HAUNTRACE does not become the planner, business orchestrator or authorization system.
- A valid hash chain proves internal consistency against the recorded chain; it does not prove that observations are true or that the trace was generated by a trusted agent.
- Replay does not prove a decision was correct.
- What-if does not alter real history or execute real-world actions.
- No production rollout until the adapter and security acceptance criteria pass.
