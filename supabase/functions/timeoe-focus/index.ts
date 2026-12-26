import "jsr:@supabase/functions-js/edge-runtime.d.ts";
import { createClient } from "https://esm.sh/@supabase/supabase-js@2";

const cors = {
  "Access-Control-Allow-Origin": "https://time-project-n8er.vercel.app",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};
const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { ...cors, "Content-Type": "application/json" } });
const encoder = new TextEncoder();
const hex = (bytes: ArrayBuffer) => Array.from(new Uint8Array(bytes)).map((b) => b.toString(16).padStart(2, "0")).join("");

async function validateTelegramInitData(raw: string, botToken: string) {
  const params = new URLSearchParams(raw);
  const receivedHash = params.get("hash");
  const userRaw = params.get("user");
  const authDate = Number(params.get("auth_date"));
  if (!receivedHash || !userRaw || !Number.isFinite(authDate)) throw new Error("Telegram initData is incomplete");
  const age = Math.floor(Date.now() / 1000) - authDate;
  if (age < -60 || age > 86400) throw new Error("Telegram initData has expired");

  const checkString = [...params.entries()]
    .filter(([key]) => key !== "hash")
    .map(([key, value]) => `${key}=${value}`)
    .sort()
    .join("\n");

  const tokenKey = await crypto.subtle.importKey("raw", encoder.encode("WebAppData"), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const secret = await crypto.subtle.sign("HMAC", tokenKey, encoder.encode(botToken));
  const dataKey = await crypto.subtle.importKey("raw", secret, { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const expected = hex(await crypto.subtle.sign("HMAC", dataKey, encoder.encode(checkString)));
  if (expected.length !== receivedHash.length) throw new Error("Telegram initData signature is invalid");
  let mismatch = 0;
  for (let i = 0; i < expected.length; i++) mismatch |= expected.charCodeAt(i) ^ receivedHash.charCodeAt(i);
  if (mismatch !== 0) throw new Error("Telegram initData signature is invalid");

  const user = JSON.parse(userRaw);
  if (!Number.isSafeInteger(user.id) || user.id <= 0) throw new Error("Telegram user ID is invalid");
  return user as { id: number; first_name?: string; username?: string; language_code?: string };
}

Deno.serve(async (req: Request) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: cors });
  if (req.method !== "POST") return json({ error: "POST required" }, 405);

  const botToken = Deno.env.get("TELEGRAM_BOT_TOKEN");
  const supabaseUrl = Deno.env.get("SUPABASE_URL");
  const serviceKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? Deno.env.get("SUPABASE_SECRET_KEY");
  if (!botToken || !supabaseUrl || !serviceKey) return json({ error: "Focus service is not configured" }, 503);

  try {
    const body = await req.json();
    if (typeof body.initData !== "string" || body.initData.length > 8192) return json({ error: "Raw Telegram initData is required" }, 400);
    const telegramUser = await validateTelegramInitData(body.initData, botToken);
    const db = createClient(supabaseUrl, serviceKey, { auth: { persistSession: false, autoRefreshToken: false } });
    const now = new Date().toISOString();

    const { error: accountError } = await db.from("timeoe_focus_accounts").upsert({
      telegram_user_id: telegramUser.id,
      first_name: String(telegramUser.first_name ?? "").slice(0, 128),
      username: telegramUser.username ? String(telegramUser.username).slice(0, 64) : null,
      language_code: telegramUser.language_code ? String(telegramUser.language_code).slice(0, 16) : null,
      last_seen_at: now,
    }, { onConflict: "telegram_user_id" });
    if (accountError) throw accountError;

    const action = String(body.action ?? "");
    const userId = telegramUser.id;

    if (action === "summary") {
      const { data, error } = await db.from("timeoe_focus_sessions")
        .select("state,duration_seconds,completed_at").eq("telegram_user_id", userId).eq("state", "completed");
      if (error) throw error;
      const { data: active, error: activeError } = await db.from("timeoe_focus_sessions")
        .select("id,state,accumulated_seconds").eq("telegram_user_id", userId).in("state", ["running", "paused"]).maybeSingle();
      if (activeError) throw activeError;
      const sessions = data ?? [];
      return json({
        ok: true,
        verified_sessions: sessions.length,
        verified_focus_minutes: Math.floor(sessions.reduce((sum, row) => sum + row.duration_seconds, 0) / 60),
        active_session: active ?? null,
        token_rewards_enabled: false,
        focus_points: 0,
      });
    }

    if (action === "start") {
      const { data: active, error: activeError } = await db.from("timeoe_focus_sessions")
        .select("id,state").eq("telegram_user_id", userId).in("state", ["running", "paused"]).maybeSingle();
      if (activeError) throw activeError;
      if (active) return json({ error: "An unfinished focus session already exists", session_id: active.id, state: active.state }, 409);
      const { data: session, error } = await db.from("timeoe_focus_sessions").insert({
        telegram_user_id: userId, state: "running", started_at: now, last_resumed_at: now,
      }).select("id,state,started_at").single();
      if (error) throw error;
      const event = await db.from("timeoe_focus_events").insert({ telegram_user_id: userId, session_id: session.id, event_type: "session_started" });
      if (event.error) throw event.error;
      return json({ ok: true, session });
    }

    if (typeof body.session_id !== "string") return json({ error: "session_id is required" }, 400);
    const { data: session, error: readError } = await db.from("timeoe_focus_sessions")
      .select("*").eq("id", body.session_id).eq("telegram_user_id", userId).maybeSingle();
    if (readError) throw readError;
    if (!session) return json({ error: "Focus session not found" }, 404);
    if (session.state === "completed") return json({ ok: true, session, already_completed: true });

    if (action === "pause" && session.state === "running") {
      const elapsed = Math.max(0, Math.floor((Date.now() - Date.parse(session.last_resumed_at)) / 1000));
      const { data, error } = await db.from("timeoe_focus_sessions").update({
        state: "paused", last_resumed_at: null, accumulated_seconds: session.accumulated_seconds + elapsed, updated_at: now,
      }).eq("id", session.id).eq("state", "running").select("*").single();
      if (error) throw error;
      const event = await db.from("timeoe_focus_events").insert({ telegram_user_id: userId, session_id: session.id, event_type: "session_paused", payload: { accumulated_seconds: data.accumulated_seconds } });
      if (event.error) throw event.error;
      return json({ ok: true, session: data });
    }

    if (action === "resume" && session.state === "paused") {
      const { data, error } = await db.from("timeoe_focus_sessions").update({
        state: "running", last_resumed_at: now, updated_at: now,
      }).eq("id", session.id).eq("state", "paused").select("*").single();
      if (error) throw error;
      const event = await db.from("timeoe_focus_events").insert({ telegram_user_id: userId, session_id: session.id, event_type: "session_resumed" });
      if (event.error) throw event.error;
      return json({ ok: true, session: data });
    }

    if (action === "cancel") {
      const { data, error } = await db.from("timeoe_focus_sessions").update({
        state: "cancelled", last_resumed_at: null, updated_at: now,
      }).eq("id", session.id).in("state", ["running", "paused"]).select("*").single();
      if (error) throw error;
      const event = await db.from("timeoe_focus_events").insert({ telegram_user_id: userId, session_id: session.id, event_type: "session_cancelled" });
      if (event.error) throw event.error;
      return json({ ok: true, session: data });
    }

    if (action === "complete") {
      const live = session.state === "running"
        ? Math.max(0, Math.floor((Date.now() - Date.parse(session.last_resumed_at)) / 1000))
        : 0;
      const duration = session.accumulated_seconds + live;
      if (duration < 1500) return json({ error: "A verified session requires 25 accumulated focus minutes", seconds_remaining: 1500 - duration }, 409);
      if (duration > 21600) return json({ error: "Session exceeds the six-hour verification window" }, 409);
      const { data, error } = await db.from("timeoe_focus_sessions").update({
        state: "completed", duration_seconds: duration, accumulated_seconds: duration,
        last_resumed_at: null, completed_at: now, updated_at: now,
      }).eq("id", session.id).in("state", ["running", "paused"]).select("*").single();
      if (error) throw error;
      const event = await db.from("timeoe_focus_events").insert({ telegram_user_id: userId, session_id: session.id, event_type: "session_completed", payload: { duration_seconds: duration, rewards_enabled: false } });
      if (event.error) throw event.error;
      return json({ ok: true, session: data, token_rewards_enabled: false, focus_points: 0 });
    }

    return json({ error: "Unsupported action or invalid session state" }, 400);
  } catch (error) {
    const message = error instanceof Error ? error.message : "Request failed";
    return json({ error: message }, 400);
  }
});
