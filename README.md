# TIMEŒ — Casimir Baseline Physics and Research Repository

**Casimir Baseline Physics and an Experimental Validation Programme**  
Author: [Randy Idaeho](https://orcid.org/0009-0002-4667-1478) · Version 1.0 · 24 December 2026 · Licence: CC BY 4.0 (repository code: MIT)

- **Status:** In review on Zenodo (Quantum Technology Initiative community) — **not peer-reviewed**, **no new experimental data**
- **Reserved DOI:** `10.5281/zenodo.25603739` *(pending publication; this DOI does not resolve until the Zenodo record is published)*
- **Citation metadata:** [`CITATION.cff`](CITATION.cff)

## Overview

This working manuscript establishes the ideal Casimir parallel-plate baseline and outlines a staged sphere–plate experimental validation programme (apparatus validation, conventional baseline reproduction, independent replication, and only then extension testing).

It strictly distinguishes **established Casimir physics** from **unvalidated TIMEŒ hypotheses**. Temporal Vacuum Resonance (TVR), Causal Gravity-Dark Coupling (CGDC), and the Temporal Rocket Equation (TRE) are neither derived nor validated here. The paper presents no new experimental data and makes no propulsion, vacuum-energy extraction, or free-energy claims.

## Scope & planned additions

- Publication of the Zenodo record (`10.5281/zenodo.25603739`) once community review completes
- Dedicated physics documentation and reproducible Python analysis/simulation files (no Casimir simulation code, raw data, or manuscript PDFs are committed to `main` yet)
- An arXiv-ready LaTeX manuscript (`quant-ph`) addressing missing derivations, real-material/roughness/temperature corrections, calibration, uncertainty and artefact budgets, and conservation-law checks

## Repository layout

This repository currently hosts the separate **TIMEŒ OS** Python/Flask application (`app.py`, `auth.py`, `timeoe_api.py`, `timeoe_engine.py`, `api/`, `airbnb_ops/`, `chief_of_staff/`, `forex/`, `portfolio/`, `ui/`, `tests/`, `vercel.json`) under the MIT licence. Those application files are unrelated to the Casimir baseline calculations in the manuscript.

<details>
<summary>TIMEŒ OS software setup (separate application code)</summary>

Run locally with:

```bash
python -m pip install -r requirements.txt
python app.py
```

Environment configuration template: `.env.example`. Command and event routes under `/timeoe/*` verify a Supabase Auth JWT (`Authorization: Bearer <access-token>`) and authorise access via `businesses.owner_id` or `memberships`; `/timeoe/worker` authorises with `TIMEOE_WORKER_SECRET`. GitHub webhooks to `/webhooks/github` verify `X-Hub-Signature-256` with `GITHUB_WEBHOOK_SECRET` (HMAC-SHA256). Keep `SUPABASE_SERVICE_ROLE_KEY` server-side only and never commit secrets.

</details>

## TIMEŒ CHAMBER API

The TIMEŒ CHAMBER workspace stores temporal-analysis chambers, versioned scenario inputs, evidence labels and simulation-run records.

After applying `supabase/migrations/20261225000100_timeoe_chamber.sql`, the authenticated API is available under `/timeoe/chamber`:

- `GET /health` — service readiness (does not verify database connectivity)
- `GET /chambers` — list the authenticated user's chambers
- `POST /chambers` — create a chamber (`title`, optional `description`, optional `business_id`)
- `GET /chambers/<chamber_id>` — read a chamber and its scenarios
- `POST /chambers/<chamber_id>/scenarios` — create a scenario with `historical`, `forecast`, `causal`, or `counterfactual` mode
- `POST /scenarios/<scenario_id>/runs` — queue a simulation-run record
- `GET /scenarios/<scenario_id>/runs` — list run records
- `GET /scenarios/<scenario_id>/runs/<run_id>/trace` — retrieve and verify the HAUNTRACE trace linked to a run
- Supabase Edge Function `POST https://yauaylftivkrhtaiepnu.supabase.co/functions/v1/timeoe-chamber-worker` — process the authenticated user's queued runs

User routes require a valid Supabase Auth bearer token and use the caller JWT with database RLS. The Edge Function also requires a valid Supabase Auth JWT and uses the caller's RLS-scoped access; it does not expose or require a service-role key. Apply the migration before using persistent endpoints.

The append-only `timeoe_execution_traces` table is also provisioned for HAUNTRACE audit envelopes. It has RLS enabled, no anonymous grants, and authenticated owner-only `SELECT`/`INSERT`; ordinary users cannot update or delete traces. The storage schema is ready, but the HAUNTRACE runtime/API bridge is still being implemented and traces are not yet created automatically by simulation runs. Until a shared business-membership model is added to this CHAMBER project, the personal owner UUID is the tenant scope for traces.

The deployed `timeoe-chamber-worker` Edge Function supports bounded descriptive processing for historical scenarios: it counts events and orders valid timestamps. Forecast, causal and counterfactual runs are moved to `WAITING` until validated mode-specific models and evaluation protocols exist. Invoke it with `POST` and the signed-in user's Supabase access token in the `Authorization: Bearer` header; the optional JSON body accepts `{"limit":5}` (maximum 10). A completed descriptive run does not establish causation or independently verify source evidence. A counterfactual does not change actual history.


HAUNTRACE persistence is provisioned by migrations `20261225210744_timeoe_hauntrace_execution_traces` and `20261225211129_timeoe_hauntrace_simulation_run_link`. Historical runs attempt a descriptive-only HAUNTRACE timeline trace when the private service is configured; the response includes a `hauntrace.status` and, when recorded, a `trace_id`. Forecast, causal and counterfactual runs are not sent to this historical-only agent.

To enable the bridge, set `TIMEOE_HAUNTRACE_URL` and `TIMEOE_HAUNTRACE_SERVICE_TOKEN` on the Flask TIMEŒ service. Deploy the HAUNTRACE Render service with `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, and the same `TIMEOE_HAUNTRACE_SERVICE_TOKEN`. The internal token must remain server-side only. The HAUNTRACE service also validates the caller's Supabase bearer token and writes through that user token so owner RLS applies. Until the service is deployed and these variables are configured, run creation remains available and the trace status is `pending`.

## Support TIMEŒ

If you find our open-source software or baseline research notes and working manuscript useful and would like to support ongoing development, voluntary donations are welcome via Solana.

- **Network:** Solana only (SOL or USDC on Solana)
- **Address:** `G6MHaPZqC5Mes4Yr84pAbc6GcsFAJ8M7NZptUyPcAfuD`
- **Confirmation (optional):** Share your transaction signature with @RandyIdaeho on X or via GitHub (`05TIME/Time-Randy`) so we can acknowledge your support.

**Note:** Please verify the full address and confirm you are sending on the **Solana** network before approving a transfer; funds sent on other networks (such as Ethereum, Base, or Polygon) cannot be recovered. Donations are voluntary contributions toward independent research and software work (not tax-deductible charitable gifts).

## Licence

- **Preprint / working manuscript:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- **Repository code:** MIT (see [`LICENSE`](LICENSE))
