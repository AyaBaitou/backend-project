from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from app import db
from app.models import Vendor

bp = Blueprint('vendors', __name__)

# ── Allowed fields for create / update ─────────────────────────────────────────
WRITABLE = {
    'name', 'initials', 'category', 'status', 'color',
    'contact_name', 'email', 'phone', 'address', 'rating', 'since',
}

VALID_STATUSES = {'Active', 'Inactive', 'Preferred'}

def _apply(vendor: Vendor, data: dict):
    """Write allowed fields; reject unknown status values."""
    for key, val in data.items():
        if key not in WRITABLE:
            continue
        if key == 'status' and val not in VALID_STATUSES:
            raise ValueError(f"Invalid status '{val}'. Must be one of {VALID_STATUSES}.")
        setattr(vendor, key, val)

# ── GET / ──────────────────────────────────────────────────────────────────────
@bp.route('/', methods=['GET'])
@jwt_required()
def list_vendors():
    search = request.args.get('search', '').strip()
    status = request.args.get('status', '').strip()
    sort   = request.args.get('sort', 'name')
    q      = Vendor.query

    if search:
        q = q.filter(
            db.or_(
                Vendor.name.ilike(f'%{search}%'),
                Vendor.category.ilike(f'%{search}%'),
            )
        )
    if status and status in VALID_STATUSES:
        q = q.filter(Vendor.status == status)

    if sort == 'rating':
        q = q.order_by(Vendor.rating.desc())
    else:
        q = q.order_by(Vendor.name.asc())

    vendors = q.all()

    # KPI summary for the frontend dashboard
    all_vendors = Vendor.query.all()
    kpis = {
        'total':            len(all_vendors),
        'active':           sum(1 for v in all_vendors if v.status == 'Active'),
        'preferred':        sum(1 for v in all_vendors if v.status == 'Preferred'),
        'inactive':         sum(1 for v in all_vendors if v.status == 'Inactive'),
        'active_contracts': sum(v.contract_count for v in all_vendors if v.status != 'Inactive'),
        'avg_rating':       round(
            sum(v.rating for v in all_vendors) / len(all_vendors), 1
        ) if all_vendors else 0,
    }

    return jsonify({'vendors': [v.to_dict() for v in vendors], 'kpis': kpis}), 200

# ── GET /<id> ──────────────────────────────────────────────────────────────────
@bp.route('/<int:vendor_id>', methods=['GET'])
@jwt_required()
def get_vendor(vendor_id):
    v = Vendor.query.get_or_404(vendor_id)
    return jsonify(v.to_dict(include_relations=True)), 200

# ── POST / ─────────────────────────────────────────────────────────────────────
@bp.route('/', methods=['POST'])
@jwt_required()
def create_vendor():
    data = request.get_json(silent=True) or {}
    if not data.get('name'):
        return jsonify({'error': 'name is required'}), 400

    vendor = Vendor()
    try:
        _apply(vendor, data)
    except ValueError as exc:
        return jsonify({'error': str(exc)}), 422

    db.session.add(vendor)
    db.session.commit()
    return jsonify(vendor.to_dict()), 201

# ── PUT /<id> ──────────────────────────────────────────────────────────────────
@bp.route('/<int:vendor_id>', methods=['PUT'])
@jwt_required()
def update_vendor(vendor_id):
    vendor = Vendor.query.get_or_404(vendor_id)
    data   = request.get_json(silent=True) or {}

    try:
        _apply(vendor, data)
    except ValueError as exc:
        return jsonify({'error': str(exc)}), 422

    db.session.commit()
    return jsonify(vendor.to_dict()), 200

# ── DELETE /<id> ───────────────────────────────────────────────────────────────
@bp.route('/<int:vendor_id>', methods=['DELETE'])
@jwt_required()
def delete_vendor(vendor_id):
    vendor = Vendor.query.get_or_404(vendor_id)
    db.session.delete(vendor)
    db.session.commit()
    return jsonify({'message': 'Deleted'}), 200

# ── PATCH /<id>/status ─────────────────────────────────────────────────────────
@bp.route('/<int:vendor_id>/status', methods=['PATCH'])
@jwt_required()
def set_status(vendor_id):
    vendor = Vendor.query.get_or_404(vendor_id)
    status = (request.get_json(silent=True) or {}).get('status')
    if status not in VALID_STATUSES:
        return jsonify({'error': f"status must be one of {VALID_STATUSES}"}), 422

    vendor.status = status
    db.session.commit()
    return jsonify(vendor.to_dict()), 200