# app/routes/warranties.py
from datetime import date, timedelta, datetime

from flask import Blueprint, request, jsonify, make_response
from flask_jwt_extended import jwt_required

from app.extensions import db
from app.models import Warranty

warranties_bp = Blueprint('warranties', __name__)


# ── CORS preflight — must be FIRST, before any @jwt_required route ────────────
@warranties_bp.after_request
def add_cors_headers(response):
    origin = request.headers.get('Origin', '*')
    response.headers['Access-Control-Allow-Origin']  = origin
    response.headers['Access-Control-Allow-Headers'] = 'Content-Type, Authorization'
    response.headers['Access-Control-Allow-Methods'] = 'GET, POST, PUT, PATCH, DELETE, OPTIONS'
    response.headers['Access-Control-Allow-Credentials'] = 'true'
    return response


@warranties_bp.route('/', methods=['OPTIONS'])
@warranties_bp.route('/<int:warranty_id>', methods=['OPTIONS'])
@warranties_bp.route('/stats', methods=['OPTIONS'])
def preflight(**kwargs):
    """Handle CORS preflight for all warranty routes."""
    return make_response('', 200)


# ── helpers ───────────────────────────────────────────────────────────────────
def _parse_date(value):
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


WRITABLE_FIELDS = {
    'asset_id', 'provider', 'warranty_type',
    'start_date', 'end_date', 'contact_info', 'notes',
}


def _apply_payload(obj, data):
    for key, value in data.items():
        if key not in WRITABLE_FIELDS:
            continue
        if key in ('start_date', 'end_date'):
            value = _parse_date(value)
        setattr(obj, key, value)


def _compute_status(w):
    if not w.end_date:
        return 'Active'
    today = date.today()
    if w.end_date < today:
        return 'Expired'
    if (w.end_date - today).days <= 90:
        return 'Expiring'
    return 'Active'


def _days_left(w):
    if not w.end_date:
        return 9999
    return (w.end_date - date.today()).days


def _to_view_dict(w):
    return {
        'id':            w.id,
        'asset_id':      w.asset_id,
        'provider':      w.provider,
        'warranty_type': w.warranty_type,
        'start_date':    w.start_date.isoformat() if w.start_date else None,
        'end_date':      w.end_date.isoformat()   if w.end_date   else None,
        'contact_info':  w.contact_info,
        'notes':         w.notes,
        'created_at':    w.created_at.isoformat() if w.created_at else None,
        'status':        _compute_status(w),
        'days_left':     _days_left(w),
    }


# ── LIST  GET /api/warranties/ ────────────────────────────────────────────────
@warranties_bp.route('/', methods=['GET'])
@jwt_required()
def list_warranties():
    asset_id      = request.args.get('asset_id',      type=int)
    expiring_days = request.args.get('expiring_soon', type=int)
    status_filter = request.args.get('status')

    q = Warranty.query

    if asset_id:
        q = q.filter_by(asset_id=asset_id)

    if expiring_days is not None:
        window = expiring_days if expiring_days > 0 else 30
        cutoff = date.today() + timedelta(days=window)
        q = q.filter(Warranty.end_date <= cutoff, Warranty.end_date >= date.today())

    warranties = q.order_by(Warranty.end_date.asc()).all()

    if status_filter in ('Active', 'Expiring', 'Expired'):
        warranties = [w for w in warranties if _compute_status(w) == status_filter]

    return jsonify([_to_view_dict(w) for w in warranties]), 200


# ── GET ONE  GET /api/warranties/<id> ─────────────────────────────────────────
@warranties_bp.route('/<int:warranty_id>', methods=['GET'])
@jwt_required()
def get_warranty(warranty_id):
    w = db.get_or_404(Warranty, warranty_id)
    return jsonify(_to_view_dict(w)), 200


# ── CREATE  POST /api/warranties/ ─────────────────────────────────────────────
@warranties_bp.route('/', methods=['POST'])
@jwt_required()
def create_warranty():
    data = request.get_json(force=True, silent=True) or {}
    if not data.get('asset_id'):
        return jsonify({'error': 'asset_id is required'}), 422

    w = Warranty(created_at=datetime.utcnow())
    _apply_payload(w, data)
    db.session.add(w)
    db.session.commit()
    return jsonify(_to_view_dict(w)), 201


# ── UPDATE  PUT /api/warranties/<id> ──────────────────────────────────────────
@warranties_bp.route('/<int:warranty_id>', methods=['PUT'])
@jwt_required()
def update_warranty(warranty_id):
    w    = db.get_or_404(Warranty, warranty_id)
    data = request.get_json(force=True, silent=True) or {}
    _apply_payload(w, data)
    db.session.commit()
    return jsonify(_to_view_dict(w)), 200


# ── DELETE  DELETE /api/warranties/<id> ───────────────────────────────────────
@warranties_bp.route('/<int:warranty_id>', methods=['DELETE'])
@jwt_required()
def delete_warranty(warranty_id):
    w = db.get_or_404(Warranty, warranty_id)
    db.session.delete(w)
    db.session.commit()
    return jsonify({'message': 'Deleted', 'id': warranty_id}), 200


# ── STATS  GET /api/warranties/stats ──────────────────────────────────────────
@warranties_bp.route('/stats', methods=['GET'])
@jwt_required()
def warranty_stats():
    all_w    = Warranty.query.all()
    active   = [w for w in all_w if _compute_status(w) == 'Active']
    expiring = [w for w in all_w if _compute_status(w) == 'Expiring']
    expired  = [w for w in all_w if _compute_status(w) == 'Expired']
    return jsonify({
        'total':    len(all_w),
        'active':   len(active),
        'expiring': len(expiring),
        'expired':  len(expired),
    }), 200