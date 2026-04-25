# app/routes/analytics.py

from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required
from sqlalchemy import func, text
from app import db
from app.models import Asset, MaintenanceRecord, ComplianceRecord
from flask import Blueprint, jsonify, request
from datetime import datetime

analytics_bp = Blueprint('analytics', __name__)


# ── /api/analytics/summary ────────────────────────────────────────────────────

@analytics_bp.route('/summary', methods=['GET'])
@jwt_required()
def get_summary():
    total_assets   = db.session.query(func.count(Asset.id)).scalar() or 0
    active_assets  = db.session.query(func.count(Asset.id)).filter(Asset.status == 'active').scalar() or 0
    in_maintenance = db.session.query(func.count(Asset.id)).filter(Asset.status == 'maintenance').scalar() or 0
    total_value    = db.session.query(func.coalesce(func.sum(Asset.purchase_price), 0)).scalar() or 0

    return jsonify({
        'total_assets':   total_assets,
        'active_assets':  active_assets,
        'in_maintenance': in_maintenance,
        'total_value':    float(total_value),
    }), 200


# ── /api/analytics/assets-by-category ────────────────────────────────────────

@analytics_bp.route('/assets-by-category', methods=['GET'])
@jwt_required()
def get_assets_by_category():
    rows = (
        db.session.query(Asset.category, func.count(Asset.id).label('count'))
        .filter(Asset.category.isnot(None))
        .group_by(Asset.category)
        .order_by(func.count(Asset.id).desc())
        .all()
    )
    return jsonify([{'category': r.category, 'count': r.count} for r in rows]), 200


# ── /api/analytics/assets-by-status ──────────────────────────────────────────

@analytics_bp.route('/assets-by-status', methods=['GET'])
@jwt_required()
def get_assets_by_status():
    rows = (
        db.session.query(Asset.status, func.count(Asset.id).label('count'))
        .filter(Asset.status.isnot(None))
        .group_by(Asset.status)
        .order_by(func.count(Asset.id).desc())
        .all()
    )
    return jsonify([{'status': r.status, 'count': r.count} for r in rows]), 200


# ── /api/analytics/maintenance-costs ─────────────────────────────────────────

@analytics_bp.route('/maintenance-costs', methods=['GET'])
@jwt_required()
def get_maintenance_costs():
    rows = db.session.execute(text("""
        SELECT
            date_trunc('month', scheduled_date)::text AS month,
            COALESCE(SUM(cost), 0)                    AS total
        FROM maintenance_records
        WHERE scheduled_date IS NOT NULL
        GROUP BY 1
        ORDER BY 1
    """)).fetchall()
    return jsonify([{'month': r.month, 'total': float(r.total)} for r in rows]), 200


# ── /api/analytics/asset-value-trend ─────────────────────────────────────────

@analytics_bp.route('/asset-value-trend', methods=['GET'])
@jwt_required()
def get_asset_value_trend():
    rows = db.session.execute(text("""
        SELECT
            date_trunc('month', purchase_date)::text AS month,
            COALESCE(SUM(purchase_price), 0)         AS total
        FROM assets
        WHERE purchase_date IS NOT NULL
        GROUP BY 1
        ORDER BY 1
    """)).fetchall()
    return jsonify([{'month': r.month, 'total': float(r.total)} for r in rows]), 200

@analytics_bp.route('/reports', methods=['POST'])
@jwt_required()
def save_report():
    data = request.get_json()

    if not data.get('name') or not data.get('type'):
        return jsonify({'error': 'name and type are required'}), 400

    report = GeneratedReport(
        name=data['name'],
        report_type=data['type'],
        format=data.get('format', 'PDF'),
        date_from=data.get('dateFrom'),
        date_to=data.get('dateTo'),
        department=data.get('department'),
        status_filter=data.get('status'),
        notes=data.get('notes'),
        generated_at=datetime.utcnow(),
    )
    db.session.add(report)
    db.session.commit()
    return jsonify({'id': report.id, 'message': 'Report saved'}), 201
# ── /api/analytics/compliance-overview ───────────────────────────────────────

@analytics_bp.route('/compliance-overview', methods=['GET'])
@jwt_required()
def get_compliance_overview():
    rows = (
        db.session.query(ComplianceRecord.status, func.count(ComplianceRecord.id).label('count'))
        .filter(ComplianceRecord.status.isnot(None))
        .group_by(ComplianceRecord.status)
        .order_by(func.count(ComplianceRecord.id).desc())
        .all()
    )
    return jsonify([{'status': r.status, 'count': r.count} for r in rows]), 200