# app/routes/reports.py
"""
Reports blueprint — powers the Angular ReportsComponent.
All routes query existing models; no new DB table is required.

Register in your app factory:
    from app.routes.reports import reports_bp
    app.register_blueprint(reports_bp, url_prefix='/api/reports')
"""

from datetime import date, datetime
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from sqlalchemy import func
from app.extensions import db
from app.models import Asset, MaintenanceRecord, ProcurementRequest, ComplianceRecord

reports_bp = Blueprint('reports', __name__)


# ── helpers ───────────────────────────────────────────────────────────────────

def _safe_float(val) -> float:
    if val is None:
        return 0.0
    try:
        return float(val)
    except (TypeError, ValueError):
        return 0.0


def _parse_date_filter(param: str) -> date | None:
    """Parse an ISO date string query param; return None if missing/invalid."""
    raw = request.args.get(param)
    if not raw:
        return None
    try:
        return datetime.strptime(raw, '%Y-%m-%d').date()
    except ValueError:
        return None


# ── /assets ───────────────────────────────────────────────────────────────────

@reports_bp.route('/assets', methods=['GET'])
@jwt_required()
def asset_report():
    """
    GET /api/reports/assets
    Optional query params:
        status     — filter by asset status  (active | inactive | disposed | maintenance)
        category   — filter by category name
        from_date  — purchase_date >= from_date  (YYYY-MM-DD)
        to_date    — purchase_date <= to_date    (YYYY-MM-DD)
    """
    q = Asset.query

    status   = request.args.get('status')
    category = request.args.get('category')
    from_dt  = _parse_date_filter('from_date')
    to_dt    = _parse_date_filter('to_date')

    if status:   q = q.filter(Asset.status   == status)
    if category: q = q.filter(Asset.category == category)
    if from_dt:  q = q.filter(Asset.purchase_date >= from_dt)
    if to_dt:    q = q.filter(Asset.purchase_date <= to_dt)

    assets = q.order_by(Asset.name).all()
    return jsonify({
        'count': len(assets),
        'data':  [a.to_dict() for a in assets],
    }), 200


# ── /maintenance ──────────────────────────────────────────────────────────────

@reports_bp.route('/maintenance', methods=['GET'])
@jwt_required()
def maintenance_report():
    """
    GET /api/reports/maintenance
    Optional query params:
        status            — filter by maintenance status
        maintenance_type  — e.g. Preventive | Corrective
        from_date         — created_at >= from_date
        to_date           — created_at <= to_date
    """
    q = MaintenanceRecord.query

    status  = request.args.get('status')
    m_type  = request.args.get('maintenance_type')
    from_dt = _parse_date_filter('from_date')
    to_dt   = _parse_date_filter('to_date')

    if status:  q = q.filter(MaintenanceRecord.status           == status)
    if m_type:  q = q.filter(MaintenanceRecord.maintenance_type == m_type)
    if from_dt: q = q.filter(MaintenanceRecord.scheduled_date   >= from_dt)
    if to_dt:   q = q.filter(MaintenanceRecord.scheduled_date   <= to_dt)

    records    = q.order_by(MaintenanceRecord.scheduled_date.desc()).all()
    total_cost = db.session.query(
        func.sum(MaintenanceRecord.cost)
    ).filter(
        MaintenanceRecord.id.in_([r.id for r in records])
    ).scalar() or 0

    # On-time rate: completed AND completed_date <= scheduled_date
    on_time = sum(
        1 for r in records
        if r.status == 'Completed'
        and r.completed_date
        and r.scheduled_date
        and r.completed_date <= r.scheduled_date
    )

    return jsonify({
        'count':       len(records),
        'total_cost':  _safe_float(total_cost),
        'on_time':     on_time,
        'on_time_pct': round((on_time / len(records)) * 100, 1) if records else 0,
        'data':        [r.to_dict() for r in records],
    }), 200


# ── /warranty ─────────────────────────────────────────────────────────────────

@reports_bp.route('/warranty', methods=['GET'])
@jwt_required()
def warranty_report():
    """
    GET /api/reports/warranty
    Returns assets whose active warranty end_date falls within `days` days.
    Optional query params:
        days (int, default 90) — look-ahead window in days
    """
    from app.models import Warranty
    from datetime import timedelta

    days   = request.args.get('days', 90, type=int)
    today  = date.today()
    cutoff = today + timedelta(days=days)

    # Warranties expiring in the window
    expiring = (
        Warranty.query
        .filter(
            Warranty.end_date >= today,
            Warranty.end_date <= cutoff,
        )
        .order_by(Warranty.end_date)
        .all()
    )

    # Also include already-expired warranties
    expired = (
        Warranty.query
        .filter(Warranty.end_date < today)
        .order_by(Warranty.end_date.desc())
        .all()
    )

    def _w(w) -> dict:
        asset = Asset.query.get(w.asset_id)
        return {
            **w.to_dict(),
            'asset_name':     asset.name        if asset else None,
            'asset_tag':      asset.asset_tag   if asset else None,
            'asset_category': asset.category    if asset else None,
            'days_remaining': (w.end_date - today).days if w.end_date else None,
        }

    return jsonify({
        'expiring_soon': [_w(w) for w in expiring],
        'expired':       [_w(w) for w in expired],
        'count_expiring': len(expiring),
        'count_expired':  len(expired),
        'window_days':    days,
    }), 200


# ── /cost-center ──────────────────────────────────────────────────────────────

@reports_bp.route('/cost-center', methods=['GET'])
@jwt_required()
def cost_center_report():
    """
    GET /api/reports/cost-center
    Aggregated spend grouped by cost centre.
    """
    from app.models import CostCenter

    rows = (
        db.session.query(
            CostCenter.id,
            CostCenter.code,
            CostCenter.name,
            CostCenter.budget,
            func.count(Asset.id).label('asset_count'),
            func.sum(Asset.purchase_price).label('total_purchase'),
            func.sum(Asset.current_value).label('total_value'),
        )
        .outerjoin(Asset, Asset.cost_center_id == CostCenter.id)
        .group_by(CostCenter.id, CostCenter.code, CostCenter.name, CostCenter.budget)
        .order_by(func.sum(Asset.current_value).desc().nullslast())
        .all()
    )

    data = []
    for r in rows:
        budget   = _safe_float(r.budget)
        purchase = _safe_float(r.total_purchase)
        data.append({
            'id':             r.id,
            'code':           r.code,
            'name':           r.name,
            'budget':         budget,
            'asset_count':    r.asset_count or 0,
            'total_purchase': purchase,
            'total_value':    _safe_float(r.total_value),
            'utilisation_pct': round((purchase / budget) * 100, 1) if budget > 0 else None,
        })

    grand_total = sum(d['total_value'] for d in data)
    return jsonify({
        'count':       len(data),
        'grand_total': grand_total,
        'data':        data,
    }), 200


# ── /lifecycle ────────────────────────────────────────────────────────────────

@reports_bp.route('/lifecycle', methods=['GET'])
@jwt_required()
def lifecycle_report():
    """
    GET /api/reports/lifecycle
    Assets enriched with lifecycle event history, grouped by status.
    """
    from app.models import LifecycleEvent

    assets = Asset.query.order_by(Asset.status, Asset.name).all()

    def _enrich(a: Asset) -> dict:
        d = a.to_dict()
        events = (
            LifecycleEvent.query
            .filter_by(asset_id=a.id)
            .order_by(LifecycleEvent.event_date.desc())
            .all()
        )
        d['lifecycle_events'] = [e.to_dict() for e in events]
        d['event_count']      = len(events)
        return d

    data = [_enrich(a) for a in assets]

    # Group counts by status for summary
    status_summary: dict[str, int] = {}
    for a in assets:
        status_summary[a.status] = status_summary.get(a.status, 0) + 1

    return jsonify({
        'count':          len(data),
        'status_summary': status_summary,
        'data':           data,
    }), 200


# ── /procurement ──────────────────────────────────────────────────────────────

@reports_bp.route('/procurement', methods=['GET'])
@jwt_required()
def procurement_report():
    """
    GET /api/reports/procurement
    Optional query params:
        status   — pending | approved | rejected | ordered | received | draft
        from_date / to_date  — filter by created_at
    """
    q = ProcurementRequest.query

    status  = request.args.get('status')
    from_dt = _parse_date_filter('from_date')
    to_dt   = _parse_date_filter('to_date')

    if status:  q = q.filter(ProcurementRequest.status == status)
    if from_dt: q = q.filter(ProcurementRequest.created_at >= from_dt)
    if to_dt:   q = q.filter(ProcurementRequest.created_at <= to_dt)

    reqs  = q.order_by(ProcurementRequest.created_at.desc()).all()
    total = db.session.query(
        func.sum(ProcurementRequest.estimated_cost)
    ).filter(
        ProcurementRequest.id.in_([r.id for r in reqs])
    ).scalar() or 0

    # Status breakdown
    breakdown: dict[str, int] = {}
    for r in reqs:
        breakdown[r.status] = breakdown.get(r.status, 0) + 1

    return jsonify({
        'count':            len(reqs),
        'total_estimated':  _safe_float(total),
        'status_breakdown': breakdown,
        'data':             [r.to_dict() for r in reqs],
    }), 200


# ── /compliance ───────────────────────────────────────────────────────────────

@reports_bp.route('/compliance', methods=['GET'])
@jwt_required()
def compliance_report():
    """
    GET /api/reports/compliance
    Optional query params:
        status   — compliant | non_compliant | pending | expired
        standard — ISO27001 | GDPR | SOC2 | etc.
    """
    q = ComplianceRecord.query

    status   = request.args.get('status')
    standard = request.args.get('standard')

    if status:   q = q.filter(ComplianceRecord.status   == status)
    if standard: q = q.filter(ComplianceRecord.standard == standard)

    records = q.order_by(ComplianceRecord.due_date).all()

    # Summary counts per status
    breakdown: dict[str, int] = {}
    for r in records:
        breakdown[r.status] = breakdown.get(r.status, 0) + 1

    # Overdue = due_date < today AND status != compliant
    today   = date.today()
    overdue = [
        r for r in records
        if r.due_date and r.due_date < today and r.status != 'compliant'
    ]

    return jsonify({
        'count':            len(records),
        'overdue_count':    len(overdue),
        'status_breakdown': breakdown,
        'data':             [r.to_dict() for r in records],
    }), 200