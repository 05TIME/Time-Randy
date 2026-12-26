# TIMEŒ Focus-to-Earn backend

This service is the verified activity backend for TimeBanjkee, the Focus-to-Earn module of TIMEŒ.

## Deployed service

- Supabase project: TIMEŒ CHAMBER (`yauaylftivkrhtaiepnu`)
- Edge Function: `timeoe-focus`
- URL: `https://yauaylftivkrhtaiepnu.supabase.co/functions/v1/timeoe-focus`
- Runtime version: deployed v2
- Function-level JWT verification: disabled because the function validates Telegram's signed `initData` itself.
- Required server secret: `TELEGRAM_BOT_TOKEN` (must be configured in Supabase Edge Function secrets; never commit it).

## Database

Migration: `supabase/migrations/20261226000100_timeoe_focus_earn.sql`

Tables:
- `timeoe_focus_accounts`
- `timeoe_focus_sessions`
- `timeoe_focus_events`

All three tables have RLS enabled, explicit deny policies for `anon` and `authenticated`, and service-role-only grants. The browser cannot write session or event rows directly.

## API actions

POST JSON body:
`{ "action": "summary" | "start" | "pause" | "resume" | "cancel" | "complete", "initData": "<raw Telegram WebApp.initData>", "session_id": "<uuid when required>" }`

- `summary`: verified completed session totals and any open session.
- `start`: creates a server-timed session.
- `pause`: adds elapsed server time and pauses.
- `resume`: restarts server timing.
- `cancel`: cancels an unfinished session.
- `complete`: only marks a session complete after at least 1,500 accumulated seconds; sessions longer than six hours are rejected.

## Reward policy status

No points or token balances are issued. The service records verified activity only. Token supply remains TBD; token conversion, emissions, vesting, and claim policy are not implemented. TON testnet is the only approved initial deployment environment.
