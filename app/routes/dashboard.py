# app/routes/dashboard.py
from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required
from app.models import Asset, MaintenanceRecord, ProcurementRequest, Warranty
from sqlalchemy import func
from datetime import date, timedelta
import traceback

dashboard_bp = Blueprint('dashboard', __name__)


@dashboard_bp.route('/overview', methods=['GET'])
@jwt_required()
def overview():
    try:
        total_assets        = Asset.query.count()
        active_assets       = Asset.query.filter_by(status='active').count()

        total_value = Asset.query.with_entities(
            func.sum(Asset.current_value)
        ).scalar() or 0

        open_maintenance = MaintenanceRecord.query.filter(
            MaintenanceRecord.status.in_(['scheduled', 'in_progress'])
        ).count()

        pending_procurement = ProcurementRequest.query.filter_by(status='pending').count()

        expiring_warranties = Warranty.query.filter(
            Warranty.end_date <= date.today() + timedelta(days=30),
            Warranty.end_date >= date.today()
        ).count()

        return jsonify({
            'total_assets':        total_assets,
            'active_assets':       active_assets,
            'total_value':         float(total_value),
            'open_maintenance':    open_maintenance,
            'pending_procurement': pending_procurement,
            'expiring_warranties': expiring_warranties,
        }), 200

    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@dashboard_bp.route('/recent-assets', methods=['GET'])
@jwt_required()
def recent_assets():
    try:
        assets = Asset.query.order_by(Asset.created_at.desc()).limit(10).all()
        return jsonify([a.to_dict() for a in assets]), 200
    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@dashboard_bp.route('/upcoming-maintenance', methods=['GET'])
@jwt_required()
def upcoming_maintenance():
    try:
        records = MaintenanceRecord.query.filter(
            MaintenanceRecord.status == 'scheduled',
            MaintenanceRecord.scheduled_date >= date.today()
        ).order_by(MaintenanceRecord.scheduled_date).limit(10).all()
        return jsonify([r.to_dict() for r in records]), 200
    except Exception as e:
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500