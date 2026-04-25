# app/routes/procurement.py
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app import db
from app.models import ProcurementRequest

procurement_bp = Blueprint('procurement', __name__)

ALLOWED_FIELDS = {
    'title', 'description', 'quantity', 'estimated_cost',
    'status', 'vendor_id', 'cost_center_id',
    'vendor', 'category', 'requested_by', 'requested_by_id'
}


def sanitize(data: dict) -> dict:
    skip = {'id', 'vendor'}  # ← skip vendor string, it's a relationship
    return {k: v for k, v in data.items() if hasattr(ProcurementRequest, k) and k not in skip}


@procurement_bp.route('/', methods=['GET'])
@jwt_required()
def list_requests():
    try:
        status = request.args.get('status')
        q = ProcurementRequest.query
        if status:
            q = q.filter_by(status=status)
        return jsonify([r.to_dict() for r in q.order_by(ProcurementRequest.created_at.desc()).all()]), 200
    except Exception as e:
        print("GET /procurement ERROR:", e)
        return jsonify({'message': str(e)}), 500


@procurement_bp.route('/<int:req_id>', methods=['GET'])
@jwt_required()
def get_request(req_id):
    return jsonify(ProcurementRequest.query.get_or_404(req_id).to_dict()), 200


@procurement_bp.route('/', methods=['POST'])
@jwt_required()
def create_request():
    data = request.get_json() or {}
    try:
        data['requested_by_id'] = int(get_jwt_identity())
        record = ProcurementRequest(**sanitize(data))
        db.session.add(record)
        db.session.commit()
        return jsonify(record.to_dict()), 201
    except Exception as e:
        db.session.rollback()
        print("POST /procurement ERROR:", e)
        return jsonify({'message': str(e)}), 500


@procurement_bp.route('/<int:req_id>', methods=['PUT'])
@jwt_required()
def update_request(req_id):
    record = ProcurementRequest.query.get_or_404(req_id)
    data   = request.get_json() or {}
    try:
        for k, v in sanitize(data).items():
            setattr(record, k, v)
        db.session.commit()
        return jsonify(record.to_dict()), 200
    except Exception as e:
        db.session.rollback()
        print(f"PUT /procurement/{req_id} ERROR:", e)
        return jsonify({'message': str(e)}), 500


@procurement_bp.route('/<int:req_id>/approve', methods=['PATCH'])
@jwt_required()
def approve_request(req_id):
    try:
        record = ProcurementRequest.query.get_or_404(req_id)
        record.status = 'approved'
        db.session.commit()
        return jsonify(record.to_dict()), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 500


@procurement_bp.route('/<int:req_id>/reject', methods=['PATCH'])
@jwt_required()
def reject_request(req_id):
    try:
        record = ProcurementRequest.query.get_or_404(req_id)
        record.status = 'rejected'
        db.session.commit()
        return jsonify(record.to_dict()), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 500


@procurement_bp.route('/<int:req_id>', methods=['DELETE'])
@jwt_required()
def delete_request(req_id):
    try:
        record = ProcurementRequest.query.get_or_404(req_id)
        db.session.delete(record)
        db.session.commit()
        return jsonify({'message': 'Deleted'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 500


@procurement_bp.route('/seed', methods=['POST'])
@jwt_required()
def seed_procurement():
    if ProcurementRequest.query.count() > 0:
        return jsonify({'message': 'Already seeded'}), 200

    user_id = int(get_jwt_identity())

    seed_data = [
        {'title': 'Dell PowerEdge R750 Server (x2)',    'description': 'Two rack-mount servers for the new virtualisation cluster.',         'quantity': 2,  'estimated_cost': 36900.00, 'status': 'pending',  'vendor': 'Dell Technologies',  'category': 'Hardware',  'requested_by': 'A. Chen'},
        {'title': 'Cisco SmartNet Renewal (3yr)',        'description': 'Three-year SmartNet coverage for all core Cisco switching hardware.', 'quantity': 1,  'estimated_cost': 9200.00,  'status': 'approved', 'vendor': 'Cisco Systems',      'category': 'Contract', 'requested_by': 'A. Chen'},
        {'title': 'iPhone 15 Pro (x12)',                 'description': 'Fleet refresh for the sales team — replaces iPhone 12 devices.',      'quantity': 12, 'estimated_cost': 21480.00, 'status': 'approved', 'vendor': 'Apple',              'category': 'Mobile',   'requested_by': 'K. Davis'},
        {'title': 'Windows Server 2025 Licenses (x20)', 'description': 'OEM licences for upcoming server rollout.',                           'quantity': 20, 'estimated_cost': 12600.00, 'status': 'pending',  'vendor': 'Microsoft',          'category': 'Software', 'requested_by': 'J. Torres'},
        {'title': 'APC UPS Replacement Batteries',      'description': 'Replacement battery modules for server room UPS units.',              'quantity': 8,  'estimated_cost': 2400.00,  'status': 'approved', 'vendor': 'APC by Schneider',   'category': 'Power',    'requested_by': 'J. Torres'},
        {'title': 'HP LaserJet M507 (x3)',              'description': 'Office printers for floors 3-5.',                                     'quantity': 3,  'estimated_cost': 5100.00,  'status': 'rejected', 'vendor': 'HP Inc',             'category': 'Hardware', 'requested_by': 'K. Davis'},
        {'title': 'Palo Alto Threat Prevention 3yr',    'description': 'Threat-prevention subscription renewal for PA-220 firewalls.',        'quantity': 1,  'estimated_cost': 8900.00,  'status': 'approved', 'vendor': 'Palo Alto Networks', 'category': 'Security', 'requested_by': 'A. Chen'},
        {'title': 'Rack Mounting Rails (x20)',          'description': 'Universal rails for new server rack installations.',                  'quantity': 20, 'estimated_cost': 1200.00,  'status': 'draft',    'vendor': 'Dell Technologies',  'category': 'Hardware', 'requested_by': 'J. Torres'},
    ]

    for d in seed_data:
        d['requested_by_id'] = user_id
        db.session.add(ProcurementRequest(**sanitize(d)))

    db.session.commit()
    return jsonify({'message': f'Seeded {len(seed_data)} procurement records'}), 201