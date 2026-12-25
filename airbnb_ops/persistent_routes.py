"""Owner-authenticated persistent Airbnb ledger API.

All queries use the caller's Supabase JWT and database RLS. The legacy
SQLite dashboard remains available until the browser session is wired to
these endpoints; it is not silently treated as durable storage.
"""
from __future__ import annotations

import os
from datetime import date
from decimal import Decimal, InvalidOperation

from flask import Blueprint, jsonify, request
from supabase import create_client

from auth import authenticate_request, unauthorized_response

bp = Blueprint("airbnb_persistent", __name__, url_prefix="/airbnb/persistent")


def _context():
    try:
        owner_id = authenticate_request()
    except PermissionError as exc:
        return None, None, (unauthorized_response(str(exc)), 401)
    except RuntimeError as exc:
        return None, None, (jsonify({"error": str(exc)}), 503)
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        return None, None, (unauthorized_response("missing bearer token"), 401)
    url = (os.getenv("SUPABASE_URL") or "").rstrip("/")
    key = os.getenv("SUPABASE_PUBLISHABLE_KEY") or os.getenv("SUPABASE_ANON_KEY")
    if not url or not key:
        return None, None, (jsonify({"error": "Supabase is not configured"}), 503)
    client = create_client(url, key)
    client.postgrest.auth(token)
    return client, owner_id, None


def _property(client, owner_id):
    rows = (client.table("airbnb_properties").select("*")
            .eq("owner_id", owner_id).order("created_at").limit(1).execute().data or [])
    if rows:
        return rows[0]
    created = client.table("airbnb_properties").insert({
        "owner_id": owner_id,
        "property_name": os.getenv("TIMEOE_PROPERTY_NAME", "Lekki Phase 1 — 2BR"),
        "currency": "NGN",
        "nightly_rate": str(os.getenv("TIMEOE_NIGHTLY_RATE", "150000")),
        "outstanding_obligation": "0",
        "target_monthly_fixed_costs": "0",
    }).execute().data or []
    return created[0] if created else None


@bp.get("/health")
def persistent_health():
    client, owner_id, error = _context()
    if error:
        return error
    try:
        prop = _property(client, owner_id)
        return jsonify({"status": "ready", "storage": "supabase_postgres", "property": prop})
    except Exception:
        return jsonify({"error": "persistent ledger unavailable"}), 503


@bp.get("/overview")
def overview():
    client, owner_id, error = _context()
    if error:
        return error
    try:
        prop = _property(client, owner_id)
        if not prop:
            return jsonify({"error": "property record unavailable"}), 503
        property_id = prop["id"]
        bookings = (client.table("airbnb_bookings").select("*")
                    .eq("owner_id", owner_id).eq("property_id", property_id)
                    .order("check_in").limit(500).execute().data or [])
        expenses = (client.table("airbnb_expenses").select("*")
                    .eq("owner_id", owner_id).eq("property_id", property_id)
                    .order("expense_date", desc=True).limit(500).execute().data or [])
        tasks = (client.table("airbnb_tasks").select("*")
                 .eq("owner_id", owner_id).eq("property_id", property_id)
                 .neq("status", "done").order("due_at").limit(200).execute().data or [])
        inventory = (client.table("airbnb_inventory").select("*")
                     .eq("owner_id", owner_id).eq("property_id", property_id)
                     .order("item").limit(300).execute().data or [])
        maintenance = (client.table("airbnb_maintenance").select("*")
                       .eq("owner_id", owner_id).eq("property_id", property_id)
                       .neq("status", "resolved").order("created_at", desc=True).limit(200).execute().data or [])
        return jsonify({"property": prop, "bookings": bookings, "expenses": expenses,
                        "tasks": tasks, "inventory": inventory, "maintenance": maintenance,
                        "counts": {"bookings": len(bookings), "expenses": len(expenses),
                                   "open_tasks": len(tasks), "inventory_items": len(inventory),
                                   "open_maintenance": len(maintenance)}})
    except Exception:
        return jsonify({"error": "could not load persistent ledger"}), 503


@bp.post("/bookings")
def create_booking():
    client, owner_id, error = _context()
    if error:
        return error
    body = request.get_json(silent=True) or {}
    try:
        start = date.fromisoformat(body["check_in"])
        end = date.fromisoformat(body["check_out"])
        rate = Decimal(str(body["nightly_rate"]))
        fee = Decimal(str(body.get("platform_fee", 0)))
        booking_id = str(body["external_booking_id"]).strip()
        if not booking_id or end <= start or rate < 0 or fee < 0:
            raise ValueError("invalid booking fields")
        prop = _property(client, owner_id)
        row = {"owner_id": owner_id, "property_id": prop["id"],
               "external_booking_id": booking_id,
               "source": body.get("source", "manual"),
               "guest_label": str(body.get("guest_label", ""))[:120],
               "check_in": start.isoformat(), "check_out": end.isoformat(),
               "nightly_rate": str(rate), "platform_fee": str(fee),
               "status": body.get("status", "confirmed"),
               "raw_payload": body.get("raw_payload") if isinstance(body.get("raw_payload"), dict) else {}}
        saved = client.table("airbnb_bookings").upsert(row, on_conflict="owner_id,property_id,external_booking_id").execute().data or []
        return jsonify({"item": saved[0] if saved else None}), 201
    except (KeyError, TypeError, ValueError, InvalidOperation):
        return jsonify({"error": "provide a unique external_booking_id, valid dates, and non-negative rates"}), 400
    except Exception:
        return jsonify({"error": "booking could not be saved"}), 503


@bp.post("/expenses")
def create_expense():
    client, owner_id, error = _context()
    if error:
        return error
    body = request.get_json(silent=True) or {}
    try:
        amount = Decimal(str(body["amount"]))
        expense_id = str(body["external_expense_id"]).strip()
        category = str(body["category"]).strip()
        if not expense_id or not category or amount < 0:
            raise ValueError("invalid expense")
        expense_date = date.fromisoformat(body.get("expense_date", date.today().isoformat()))
        prop = _property(client, owner_id)
        row = {"owner_id": owner_id, "property_id": prop["id"],
               "external_expense_id": expense_id, "category": category[:80],
               "amount": str(amount), "expense_date": expense_date.isoformat(),
               "note": str(body.get("note", ""))[:1000]}
        saved = client.table("airbnb_expenses").upsert(row, on_conflict="owner_id,property_id,external_expense_id").execute().data or []
        return jsonify({"item": saved[0] if saved else None}), 201
    except (KeyError, TypeError, ValueError, InvalidOperation):
        return jsonify({"error": "provide expense ID, category, non-negative amount and valid date"}), 400
    except Exception:
        return jsonify({"error": "expense could not be saved"}), 503
