"""
app/routes/ai.py
AssetGuard AI — matches exact models.py schema
Endpoints (registered at /api/ai):
  POST /api/ai/chat      → conversational AI with live DB context + actions
  GET  /api/ai/insights  → AI-generated insights from real DB data
  GET  /api/ai/health    → quick sanity check
  GET  /api/ai/debug     → snapshot debug
"""

from flask              import Blueprint, request, jsonify, current_app
from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity
from app                import db
from app.models         import (
    Asset, MaintenanceRecord, Warranty, LifecycleEvent,
    ProcurementRequest, ComplianceRecord, Vendor, CostCenter, User
)
from datetime           import datetime, date
from groq               import Groq, RateLimitError, APIError
import json, os, traceback

from app.routes import warranties

ai_bp = Blueprint("ai", __name__)
MODEL = "llama-3.1-8b-instant"   # ← fixed: was lowercase `model`, now MODEL everywhere

def get_groq():
    api_key = os.getenv("GROQ_API_KEY", "")
    if not api_key:
        raise ValueError("GROQ_API_KEY is not set in environment variables")
    return Groq(api_key=api_key)


# ── Helpers ───────────────────────────────────────────────────────────────────
def safe(label: str, fn):
    try:
        return fn()
    except Exception as e:
        current_app.logger.warning(f"[snapshot:{label}] {e}")
        return {"error": str(e)}


def parse_date(val):
    if not val:
        return None
    try:
        return date.fromisoformat(str(val)[:10])
    except Exception:
        return None


def to_float(val, default=0.0):
    try:
        return float(val)
    except Exception:
        return default


def to_int(val, default=1):
    try:
        return int(val)
    except Exception:
        return default


def _find_asset(name_or_tag: str):
    """Find Asset by asset_tag (exact) or name (case-insensitive partial)."""
    if not name_or_tag:
        return None
    asset = Asset.query.filter(Asset.asset_tag.ilike(name_or_tag)).first()
    if not asset:
        asset = Asset.query.filter(Asset.name.ilike(f"%{name_or_tag}%")).first()
    return asset


# ── Data snapshot using SQLAlchemy ORM ───────────────────────────────────────
def build_snapshot() -> dict:

    def assets_snap():
        all_assets = Asset.query.all()
        by_status, by_category = {}, {}
        total_purchase = total_current = 0.0
        for a in all_assets:
            by_status[a.status]     = by_status.get(a.status, 0) + 1
            by_category[a.category] = by_category.get(a.category, 0) + 1
            total_purchase += float(a.purchase_price  or 0)
            total_current  += float(a.current_value   or 0)
        recently = Asset.query.order_by(Asset.created_at.desc()).limit(5).all()
        highest  = Asset.query.filter(Asset.current_value.isnot(None)) \
                              .order_by(Asset.current_value.desc()).limit(5).all()
        return {
            "total":                len(all_assets),
            "total_purchase_value": round(total_purchase, 2),
            "total_current_value":  round(total_current, 2),
            "by_status":   [{"status": k, "n": v} for k, v in by_status.items()],
            "by_category": [{"category": k, "n": v} for k, v in by_category.items()],
            "recently_added": [
                {"id": a.id, "asset_tag": a.asset_tag, "name": a.name,
                 "category": a.category, "status": a.status,
                 "purchase_price": float(a.purchase_price or 0),
                 "created_at": a.created_at.isoformat()} for a in recently],
            "highest_value": [
                {"id": a.id, "asset_tag": a.asset_tag, "name": a.name,
                 "current_value": float(a.current_value or 0),
                 "status": a.status} for a in highest],
        }

    def maintenance_snap():
        records = MaintenanceRecord.query.all()
        by_status, by_type = {}, {}
        total_cost, overdue, upcoming = 0.0, [], []
        today = date.today()
        for r in records:
            by_status[r.status]          = by_status.get(r.status, 0) + 1
            by_type[r.maintenance_type]  = by_type.get(r.maintenance_type, 0) + 1
            total_cost += float(r.cost or 0)
            if r.scheduled_date and r.status not in ('Completed', 'Cancelled'):
                entry = {"id": r.id, "asset_id": r.asset_id,
                         "title": r.title,
                         "scheduled_date": r.scheduled_date.isoformat()}
                if r.scheduled_date < today:
                    overdue.append(entry)
                elif (r.scheduled_date - today).days <= 7:
                    upcoming.append(entry)
        return {
            "total":      len(records),
            "by_status":  [{"status": k, "n": v} for k, v in by_status.items()],
            "by_type":    [{"type": k, "n": v}    for k, v in by_type.items()],
            "total_cost": round(total_cost, 2),
            "overdue":    overdue[:10],
            "upcoming_7d": upcoming[:10],
        }

    def warranty_snap():
        warranties = Warranty.query.all()
        today, expired, exp_90 = date.today(), 0, []
        for w in warranties:
            if w.end_date:
                if w.end_date < today:
                    expired += 1
                elif (w.end_date - today).days <= 90:
                    exp_90.append({
                        "id": w.id,
                        "asset_name": w.asset.name if w.asset else "Unknown",
                        "provider": w.provider,
                        "end_date": w.end_date.isoformat()})
        return {
            "total": len(warranties), "expired": expired,
            "expiring_90d": len(exp_90), "expiring_soon": exp_90[:8],
        }
    
    def warranty_snap():
        warranties = Warranty.query.all()
    today, expired, exp_90 = date.today(), 0, []
    for w in warranties:
        if w.end_date:
            if w.end_date < today:
                expired += 1
            elif (w.end_date - today).days <= 90:
                exp_90.append({
                    "id": w.id,
                    #  guard against missing relationship
                    "asset_name": w.asset.name if w.asset else "Unknown",
                    "provider": w.provider,
                    "end_date": w.end_date.isoformat()
                })
    return {
        "total": len(warranties), "expired": expired,
        "expiring_90d": len(exp_90), "expiring_soon": exp_90[:8],
    }

    def vendor_snap():
        vendors = Vendor.query.all()
        by_status = {}
        for v in vendors:
            by_status[v.status] = by_status.get(v.status, 0) + 1
        top = sorted(vendors,
                     key=lambda v: sum(c.value or 0 for c in v.contracts),
                     reverse=True)[:5]
        return {
            "total":     len(vendors),
            "by_status": [{"status": k, "n": v} for k, v in by_status.items()],
            "top_by_spend": [
                {"id": v.id, "name": v.name, "status": v.status,
                 "contracts": len(v.contracts),
                 "total_value": sum(c.value or 0 for c in v.contracts)} for v in top],
        }

    def procurement_snap():
        reqs = ProcurementRequest.query.all()
        by_status, pending_val = {}, 0.0
        for r in reqs:
            by_status[r.status] = by_status.get(r.status, 0) + 1
            if r.status == 'pending':
                pending_val += float(r.estimated_cost or 0)
        recent = ProcurementRequest.query \
                     .order_by(ProcurementRequest.created_at.desc()).limit(5).all()
        return {
            "total": len(reqs),
            "pending": by_status.get('pending', 0),
            "pending_value": round(pending_val, 2),
            "by_status": [{"status": k, "n": v} for k, v in by_status.items()],
            "recent": [{"id": r.id, "title": r.title, "category": r.category,
                        "estimated_cost": float(r.estimated_cost or 0),
                        "status": r.status} for r in recent],
        }

    def compliance_snap():
        records = ComplianceRecord.query.all()
        by_status, non_compliant, pending, overdue = {}, 0, 0, []
        today = date.today()
        for r in records:
            by_status[r.status] = by_status.get(r.status, 0) + 1
            if r.status == 'non_compliant': non_compliant += 1
            if r.status == 'pending':       pending += 1
            if r.due_date and r.due_date < today and r.status != 'compliant':
                overdue.append({"id": r.id, "title": r.title, "standard": r.standard,
                                "due_date": r.due_date.isoformat(), "status": r.status})
        return {
            "total": len(records), "non_compliant": non_compliant, "pending": pending,
            "by_status": [{"status": k, "n": v} for k, v in by_status.items()],
            "overdue": overdue[:8],
        }

    def lifecycle_snap():
        total  = LifecycleEvent.query.count()
        events = LifecycleEvent.query \
                     .order_by(LifecycleEvent.event_date.desc()).limit(20).all()
        by_type = {}
        for e in events:
            by_type[e.event_type] = by_type.get(e.event_type, 0) + 1
        return {
            "total":   total,
            "by_type": [{"type": k, "n": v} for k, v in by_type.items()],
            "recent": [{"asset_id": e.asset_id,
                        "asset_name": e.asset.name if e.asset else "Unknown",
                        "event_type": e.event_type,
                        "event_date": e.event_date.isoformat() if e.event_date else None,
                        "performed_by": e.performed_by} for e in events[:8]],
        }

    def cost_center_snap():
        centers = CostCenter.query.all()
        return {
            "total": len(centers),
            "total_budget": float(sum(c.budget or 0 for c in centers)),
            "list": [{"id": c.id, "name": c.name, "code": c.code,
                      "budget": float(c.budget or 0),
                      "asset_count": len(c.assets),
                      "assets_value": sum(float(a.current_value or 0) for a in c.assets)
                      } for c in centers[:10]],
        }

    def users_snap():
        users = User.query.all()
        by_role, by_dept = {}, {}
        for u in users:
            by_role[u.role] = by_role.get(u.role, 0) + 1
            if u.department:
                by_dept[u.department] = by_dept.get(u.department, 0) + 1
        return {
            "total":         len(users),
            "by_role":       [{"role": k, "n": v} for k, v in by_role.items()],
            "by_department": [{"department": k, "n": v} for k, v in by_dept.items()],
        }

    return {
        "generated_at":     datetime.utcnow().isoformat(),
        "assets":           safe("assets",      assets_snap),
        "maintenance":      safe("maintenance",  maintenance_snap),
        "warranties":       safe("warranties",   warranty_snap),
        "vendors":          safe("vendors",      vendor_snap),
        "procurement":      safe("procurement",  procurement_snap),
        "compliance":       safe("compliance",   compliance_snap),
        "lifecycle_events": safe("lifecycle",    lifecycle_snap),
        "cost_centers":     safe("cost_centers", cost_center_snap),
        "users":            safe("users",        users_snap),
    }


def serialize(obj) -> str:
    def _default(o):
        if isinstance(o, (datetime, date)):
            return o.isoformat()
        return str(o)
    return json.dumps(obj, indent=2, default=_default)


# ── TOOL DEFINITIONS ──────────────────────────────────────────────────────────
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "create_maintenance_record",
            "description": (
                "Create a new maintenance / work order for an asset. "
                "Call this when the user wants to schedule maintenance, log a service, "
                "or create a work order. Find the asset by name or asset_tag."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "asset_name":       {"type": "string",  "description": "Asset name or asset_tag to look up"},
                    "title":            {"type": "string",  "description": "Short task title"},
                    "description":      {"type": "string",  "description": "Details of the work"},
                    "maintenance_type": {"type": "string",  "description": "Preventive | Corrective | Inspection | Emergency"},
                    "scheduled_date":   {"type": "string",  "description": "YYYY-MM-DD"},
                    "technician":       {"type": "string",  "description": "Technician name"},
                    "cost":             {"type": "number",  "description": "Estimated cost in USD"},
                },
                "required": ["asset_name", "title", "maintenance_type", "scheduled_date"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_asset_status",
            "description": (
                "Update an asset's status. "
                "Valid statuses: active | inactive | disposed | maintenance. "
                "Also logs a lifecycle event automatically."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "asset_name":  {"type": "string", "description": "Asset name or asset_tag"},
                    "status":      {"type": "string", "description": "active | inactive | disposed | maintenance"},
                    "location":    {"type": "string", "description": "New location (optional)"},
                    "description": {"type": "string", "description": "Reason for the change"},
                },
                "required": ["asset_name", "status"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_asset",
            "description": (
                "Register a brand new asset. "
                "Auto-generates a unique asset_tag. "
                "Also logs an 'acquired' lifecycle event."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "name":           {"type": "string",  "description": "Full asset name"},
                    "category":       {"type": "string",  "description": "Server | Laptop | Networking | Mobile | Power | Storage | Other"},
                    "status":         {"type": "string",  "description": "active | inactive | maintenance"},
                    "location":       {"type": "string",  "description": "Physical location"},
                    "serial_number":  {"type": "string",  "description": "Serial number"},
                    "purchase_price": {"type": "number",  "description": "Purchase price in USD"},
                    "purchase_date":  {"type": "string",  "description": "YYYY-MM-DD"},
                    "description":    {"type": "string",  "description": "Notes or description"},
                },
                "required": ["name", "category", "status"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_procurement_request",
            "description": (
                "Submit a procurement / purchase request. "
                "Call when the user wants to buy something or request equipment."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "title":          {"type": "string",  "description": "Request title"},
                    "description":    {"type": "string",  "description": "What is needed and why"},
                    "category":       {"type": "string",  "description": "Hardware | Software | Services | Other"},
                    "quantity":       {"type": "number",  "description": "Quantity (default 1)"},
                    "estimated_cost": {"type": "number",  "description": "Total estimated cost in USD"},
                    "requested_by":   {"type": "string",  "description": "Name of requester"},
                },
                "required": ["title", "category", "estimated_cost"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_compliance_record",
            "description": (
                "Create a compliance record or audit task. "
                "Call when the user wants to log a compliance item, audit, or regulatory task."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "title":      {"type": "string", "description": "Compliance item title"},
                    "standard":   {"type": "string", "description": "ISO27001 | GDPR | SOC2 | PCI-DSS | HIPAA | Other"},
                    "status":     {"type": "string", "description": "pending | compliant | non_compliant"},
                    "due_date":   {"type": "string", "description": "YYYY-MM-DD"},
                    "notes":      {"type": "string", "description": "Additional notes"},
                    "asset_name": {"type": "string", "description": "Related asset name (optional)"},
                },
                "required": ["title", "standard", "due_date"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "log_lifecycle_event",
            "description": (
                "Log a lifecycle event for an asset. "
                "Call when an asset is deployed, transferred, retired, or disposed."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "asset_name":   {"type": "string", "description": "Asset name or asset_tag"},
                    "event_type":   {"type": "string", "description": "acquired | deployed | transferred | retired | disposed"},
                    "description":  {"type": "string", "description": "Details about the event"},
                    "performed_by": {"type": "string", "description": "Who performed it"},
                    "event_date":   {"type": "string", "description": "YYYY-MM-DD (defaults to today)"},
                },
                "required": ["asset_name", "event_type", "performed_by"],
            },
        },
    },
]


# ── TOOL EXECUTORS (SQLAlchemy ORM — matches your models exactly) ─────────────
def execute_tool(tool_name: str, args: dict) -> dict:
    try:
        dispatch = {
            "create_maintenance_record":  _create_maintenance,
            "update_asset_status":        _update_asset_status,
            "create_asset":               _create_asset,
            "create_procurement_request": _create_procurement,
            "create_compliance_record":   _create_compliance,
            "log_lifecycle_event":        _log_lifecycle,
        }
        fn = dispatch.get(tool_name)
        if not fn:
            return {"success": False, "error": f"Unknown tool: {tool_name}"}
        return fn(args)
    except Exception as e:
        current_app.logger.error(f"[Tool:{tool_name}] {e}\n{traceback.format_exc()}")
        db.session.rollback()
        return {"success": False, "error": str(e)}


def _create_maintenance(args: dict) -> dict:
    asset = _find_asset(args.get("asset_name", ""))
    if not asset:
        candidates = Asset.query.filter(
            Asset.name.ilike(f"%{args.get('asset_name','')[:4]}%")
        ).limit(5).all()
        hint = ", ".join(f"{a.name} ({a.asset_tag})" for a in candidates)
        return {"success": False,
                "error": f"Asset '{args.get('asset_name')}' not found. Similar: {hint or 'none found'}"}

    record = MaintenanceRecord(
        asset_id         = asset.id,
        title            = args.get("title", "Maintenance Task"),
        description      = args.get("description", ""),
        maintenance_type = args.get("maintenance_type", "Preventive"),
        status           = "Scheduled",
        scheduled_date   = parse_date(args.get("scheduled_date")),
        technician       = args.get("technician", ""),
        cost             = to_float(args.get("cost", 0)),
        created_at       = datetime.utcnow(),
    )
    db.session.add(record)
    db.session.commit()

    return {
        "success":    True,
        "action":     "create_maintenance_record",
        "record_id":  record.id,
        "asset_name": asset.name,
        "asset_tag":  asset.asset_tag,
        "message":    (f"✅ Maintenance record **#{record.id}** created for "
                       f"**{asset.name}** ({asset.asset_tag}), "
                       f"scheduled {args.get('scheduled_date')}."),
        "data":       record.to_dict(),
    }


def _update_asset_status(args: dict) -> dict:
    asset = _find_asset(args.get("asset_name", ""))
    if not asset:
        return {"success": False,
                "error": f"Asset '{args.get('asset_name')}' not found."}

    old_status   = asset.status
    asset.status = args["status"].lower()
    if args.get("location"):
        asset.location = args["location"]
    asset.updated_at = datetime.utcnow()

    event_map = {
        "active":      "deployed",
        "inactive":    "retired",
        "disposed":    "disposed",
        "maintenance": "transferred",
    }
    event = LifecycleEvent(
        asset_id     = asset.id,
        event_type   = event_map.get(asset.status, "transferred"),
        description  = (args.get("description") or
                        f"Status changed from {old_status} to {asset.status} via AI assistant."),
        event_date   = date.today(),
        performed_by = "AI Assistant",
        created_at   = datetime.utcnow(),
    )
    db.session.add(event)
    db.session.commit()

    return {
        "success":    True,
        "action":     "update_asset_status",
        "record_id":  asset.id,
        "asset_name": asset.name,
        "asset_tag":  asset.asset_tag,
        "message":    (f"✅ **{asset.name}** ({asset.asset_tag}) "
                       f"status updated: {old_status} → **{asset.status}**."),
        "data":       asset.to_dict(),
    }


def _create_asset(args: dict) -> dict:
    prefix   = (args.get("category") or "AST")[:3].upper()
    count    = Asset.query.count() + 1
    tag      = f"{prefix}-{str(count).zfill(4)}"
    while Asset.query.filter_by(asset_tag=tag).first():
        count += 1
        tag    = f"{prefix}-{str(count).zfill(4)}"

    asset = Asset(
        asset_tag      = tag,
        name           = args["name"],
        category       = args.get("category", "Other"),
        status         = args.get("status", "active").lower(),
        location       = args.get("location", ""),
        serial_number  = args.get("serial_number", ""),
        purchase_price = to_float(args.get("purchase_price", 0)),
        purchase_date  = parse_date(args.get("purchase_date")),
        description    = args.get("description", "Created via AI assistant."),
        created_at     = datetime.utcnow(),
        updated_at     = datetime.utcnow(),
    )
    db.session.add(asset)
    db.session.flush()

    event = LifecycleEvent(
        asset_id     = asset.id,
        event_type   = "acquired",
        description  = "Asset registered via AI assistant.",
        event_date   = date.today(),
        performed_by = "AI Assistant",
        created_at   = datetime.utcnow(),
    )
    db.session.add(event)
    db.session.commit()

    return {
        "success":    True,
        "action":     "create_asset",
        "record_id":  asset.id,
        "asset_name": asset.name,
        "asset_tag":  tag,
        "message":    (f"✅ Asset **\"{asset.name}\"** registered with tag "
                       f"**{tag}** (ID #{asset.id})."),
        "data":       asset.to_dict(),
    }


def _create_procurement(args: dict) -> dict:
    req = ProcurementRequest(
        title          = args["title"],
        description    = args.get("description", ""),
        category       = args.get("category", "Hardware"),
        quantity       = to_int(args.get("quantity", 1)),
        estimated_cost = to_float(args.get("estimated_cost", 0)),
        status         = "pending",
        requested_by   = args.get("requested_by", "AI Assistant"),
        created_at     = datetime.utcnow(),
        updated_at     = datetime.utcnow(),
    )
    db.session.add(req)
    db.session.commit()

    cost = float(req.estimated_cost or 0)
    return {
        "success":   True,
        "action":    "create_procurement_request",
        "record_id": req.id,
        "message":   (f"✅ Procurement request **#{req.id} \"{req.title}\"** "
                      f"submitted — estimated cost **${cost:,.2f}**."),
        "data":      req.to_dict(),
    }


def _create_compliance(args: dict) -> dict:
    asset_id = None
    if args.get("asset_name"):
        asset = _find_asset(args["asset_name"])
        if asset:
            asset_id = asset.id

    record = ComplianceRecord(
        title        = args["title"],
        standard     = args.get("standard", "Other"),
        status       = args.get("status", "pending"),
        due_date     = parse_date(args.get("due_date")),
        notes        = args.get("notes", "Created via AI assistant."),
        asset_id     = asset_id,
        created_at   = datetime.utcnow(),
    )
    db.session.add(record)
    db.session.commit()

    return {
        "success":   True,
        "action":    "create_compliance_record",
        "record_id": record.id,
        "message":   (f"✅ Compliance record **#{record.id} \"{record.title}\"** "
                      f"({record.standard}) created — due {args.get('due_date')}."),
        "data":      record.to_dict(),
    }


def _log_lifecycle(args: dict) -> dict:
    asset = _find_asset(args.get("asset_name", ""))
    if not asset:
        return {"success": False,
                "error": f"Asset '{args.get('asset_name')}' not found."}

    event = LifecycleEvent(
        asset_id     = asset.id,
        event_type   = args.get("event_type", "transferred"),
        description  = args.get("description", ""),
        performed_by = args.get("performed_by", "AI Assistant"),
        event_date   = parse_date(args.get("event_date")) or date.today(),
        created_at   = datetime.utcnow(),
    )
    db.session.add(event)
    db.session.commit()

    return {
        "success":    True,
        "action":     "log_lifecycle_event",
        "record_id":  event.id,
        "asset_name": asset.name,
        "asset_tag":  asset.asset_tag,
        "message":    (f"✅ Lifecycle event **{event.event_type}** logged for "
                       f"**{asset.name}** ({asset.asset_tag}) on {event.event_date}."),
        "data":       event.to_dict(),
    }


# ── POST /api/ai/chat ─────────────────────────────────────────────────────────
@ai_bp.route("/chat", methods=["POST", "OPTIONS"])
def ai_chat():
    if request.method == "OPTIONS":
        return jsonify({}), 200

    try:
        verify_jwt_in_request(optional=True)
        get_jwt_identity()
    except Exception:
        pass

    body     = request.get_json(force=True, silent=True) or {}
    messages = body.get("messages", [])
    if not messages:
        return jsonify({"content": "No messages provided."}), 400

    try:
        snapshot = build_snapshot()
        data_str = serialize(snapshot)
    except Exception as e:
        data_str = f"(DB snapshot unavailable: {e})"

    system_prompt = f"""You are AssetGuard AI, the intelligent assistant embedded in AssetPulse — an IT asset management platform.

You are both a conversational assistant AND an action-taker. Handle every message naturally depending on what the user needs.

## TYPE 1 — QUESTIONS & CONVERSATION (answer directly, NO tools)
Answer these using the live snapshot below or your general knowledge:
- Asset counts, values, categories, statuses       → use snapshot numbers
- Maintenance status, overdue tasks, upcoming work → use snapshot data
- Warranty expiries, compliance gaps, vendor spend → use snapshot data
- "What should I focus on today?" / "Give me a summary" → analyse snapshot and prioritise
- General IT, finance, compliance, asset management questions → answer from knowledge
- Explanations: "What is ISO 27001?", "How does depreciation work?" → answer helpfully
- Greetings, small talk, follow-up questions       → respond naturally and friendly
- "What can you do?" → explain your capabilities

## TYPE 2 — ACTIONS (call the right tool immediately)
Only use a tool when the user explicitly wants to CREATE, UPDATE, or LOG something:
- "Schedule maintenance for X"          → create_maintenance_record
- "Mark / set asset X as inactive"      → update_asset_status
- "Add / register a new laptop"         → create_asset
- "Submit a purchase request for X"     → create_procurement_request
- "Create a compliance record for GDPR" → create_compliance_record
- "Log that asset X was deployed"       → log_lifecycle_event

## LIVE DATABASE SNAPSHOT
{data_str}

## RULES
1. NEVER call a tool to answer a question — answer directly from the snapshot.
2. ALWAYS call the tool when the user asks to do / create / update / log something.
3. Use EXACT figures from the snapshot — real names, tags, counts, dollar values.
4. Asset status is ALWAYS lowercase: active | inactive | disposed | maintenance.
5. After a successful action, confirm with the record ID and asset tag.
6. If an asset is not found for an action, list similar names from the snapshot.
7. Format money as "$12,450", dates as "Apr 15, 2025".
8. Be concise but friendly. Use bullet points for lists, **bold** for key values.
9. Today: {datetime.utcnow().strftime('%Y-%m-%d')}.
"""

    try:
        client = get_groq()

        # ── First Groq call ───────────────────────────────────────────────────
        try:
            response = client.chat.completions.create(
                model       = MODEL,
                max_tokens  = 1024,
                tools       = TOOLS,
                tool_choice = "auto",
                messages    = [{"role": "system", "content": system_prompt}] + messages,
            )
        except RateLimitError as e:
            current_app.logger.warning(f"[AI chat] Rate limit hit on first call: {e}")
            return jsonify({
                "content": (
                    "⚠️ The AI service has reached its rate limit for today. "
                    "Please try again in a few minutes."
                )
            }), 429
        except APIError as e:
            current_app.logger.error(f"[AI chat] Groq API error on first call: {e}")
            return jsonify({"content": f"⚠️ AI service error: {str(e)}"}), 502

        msg          = response.choices[0].message
        tool_results = []
        executed     = []

        if msg.tool_calls:
            for tc in msg.tool_calls:
                args   = json.loads(tc.function.arguments)
                result = execute_tool(tc.function.name, args)
                executed.append(result)
                tool_results.append({
                    "tool_call_id": tc.id,
                    "role":         "tool",
                    "name":         tc.function.name,
                    "content":      json.dumps(result),
                })

            # ── Follow-up Groq call after tool execution ──────────────────────
            try:
                followup = client.chat.completions.create(
                    model      = MODEL,
                    max_tokens = 1024,
                    messages   = (
                        [{"role": "system", "content": system_prompt}]
                        + messages
                        + [{"role": "assistant", "content": msg.content or "",
                            "tool_calls": msg.tool_calls}]
                        + tool_results
                    ),
                )
            except RateLimitError as e:
                current_app.logger.warning(f"[AI chat] Rate limit hit on follow-up call: {e}")
                # Tools already ran successfully — return their results with a notice
                success_msgs = [r["message"] for r in executed if r.get("success") and r.get("message")]
                content = "\n".join(success_msgs) if success_msgs else "Actions completed."
                content += "\n\n⚠️ AI summary unavailable — rate limit reached. Try again in a few minutes."
                return jsonify({
                    "content":       content,
                    "actions_taken": [r for r in executed if r.get("success")],
                    "errors":        [r for r in executed if not r.get("success")],
                })
            except APIError as e:
                current_app.logger.error(f"[AI chat] Groq API error on follow-up: {e}")
                return jsonify({"content": f"⚠️ AI service error: {str(e)}"}), 502

            return jsonify({
                "content":       followup.choices[0].message.content,
                "actions_taken": [r for r in executed if r.get("success")],
                "errors":        [r for r in executed if not r.get("success")],
            })

        return jsonify({"content": msg.content or "I could not generate a response."})

    except Exception as e:
        current_app.logger.error(f"[AI chat] Unexpected error: {e}\n{traceback.format_exc()}")
        return jsonify({"content": f"⚠️ Unexpected error: {str(e)}"}), 500


# ── GET /api/ai/insights ──────────────────────────────────────────────────────
@ai_bp.route("/insights", methods=["GET", "OPTIONS"])
def ai_insights():
    if request.method == "OPTIONS":
        return jsonify({}), 200

    try:
        snapshot = build_snapshot()
        data_str = serialize(snapshot)
    except Exception as e:
        current_app.logger.error(f"[AI insights] snapshot failed: {e}")
        return jsonify({"error": f"DB snapshot failed: {e}"}), 500

    prompt = f"""You are an AI analyst for AssetPulse, an IT asset management platform.
Analyse the LIVE database snapshot and return 4-6 specific, actionable insights.

DATA SNAPSHOT:
{data_str}

Return ONLY a raw JSON array — no markdown, no explanation, just the array.
Each item must have EXACTLY these fields:
  id          : "ai-001", "ai-002" ... (sequential)
  type        : "prediction" | "anomaly" | "optimization" | "risk"
  severity    : "info" | "warning" | "critical"
  title       : max 8 words, reference real asset names or numbers from the data
  description : 1-2 sentences with SPECIFIC real numbers from the snapshot
  impact      : short phrase with real dollar or count figures
  confidence  : integer 75-97
  action      : 2-4 word call-to-action string
  timestamp   : {int(datetime.utcnow().timestamp() * 1000)}
  metric      : {{"label": "short label", "value": "real value from data", "trend": "up"|"down"|"stable"}}

Rules:
- All data must come from the snapshot. Never invent numbers.
- Mix types: at least one risk, one optimization, one prediction.
- Order: critical first.
"""

    try:
        client = get_groq()

        try:
            response = client.chat.completions.create(
                model      = MODEL,
                max_tokens = 2048,
                messages   = [{"role": "user", "content": prompt}],
            )
        except RateLimitError as e:
            current_app.logger.warning(f"[AI insights] Rate limit hit: {e}")
            return jsonify({
                "error": "AI rate limit reached. Please try again in a few minutes."
            }), 429
        except APIError as e:
            current_app.logger.error(f"[AI insights] Groq API error: {e}")
            return jsonify({"error": f"AI service error: {str(e)}"}), 502

        raw      = response.choices[0].message.content.strip()
        raw      = raw.replace("```json", "").replace("```", "").strip()
        insights = json.loads(raw)
        return jsonify({"insights": insights})

    except json.JSONDecodeError as e:
        current_app.logger.error(f"[AI insights] JSON parse error: {e}")
        return jsonify({"error": f"Failed to parse AI response: {e}"}), 500
    except Exception as e:
        current_app.logger.error(f"[AI insights] Unexpected error: {e}\n{traceback.format_exc()}")
        return jsonify({"error": str(e)}), 500


# ── GET /api/ai/health ────────────────────────────────────────────────────────
@ai_bp.route("/health", methods=["GET"])
def ai_health():
    checks = {"model": MODEL, "groq_key_set": bool(os.getenv("GROQ_API_KEY"))}
    try:
        Asset.query.count()
        checks["db"] = "connected"
        checks["status"] = "ok"
        return jsonify(checks)
    except Exception as e:
        checks["db"] = str(e)
        checks["status"] = "error"
        return jsonify(checks), 500


# ── GET /api/ai/debug ─────────────────────────────────────────────────────────
@ai_bp.route("/debug", methods=["GET"])
def ai_debug():
    try:
        snapshot = build_snapshot()
        return jsonify({
            "ok":          True,
            "keys":        list(snapshot.keys()),
            "asset_count": snapshot.get("assets", {}).get("total", 0),
            "maint_count": snapshot.get("maintenance", {}).get("total", 0),
        })
    except Exception as e:
        return jsonify({"ok": False, "error": str(e), "trace": traceback.format_exc()})