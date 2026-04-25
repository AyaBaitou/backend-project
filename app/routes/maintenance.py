# app/routes/maintenance.py
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from app.extensions import db
from app.models import MaintenanceRecord

maintenance_bp = Blueprint('maintenance', __name__)


@maintenance_bp.route('/', methods=['GET'])
@jwt_required()
def list_maintenance():
    try:
        asset_id = request.args.get('asset_id', type=int)
        status = request.args.get('status')

        q = MaintenanceRecord.query

        if asset_id is not None:
            q = q.filter_by(asset_id=asset_id)
        if status:
            q = q.filter_by(status=status)

        return jsonify([r.to_dict() for r in q.all()]), 200

    except Exception as e:
        print("MAINTENANCE GET ERROR:", str(e))
        return jsonify({"error": str(e)}), 500

@maintenance_bp.route('/<int:record_id>', methods=['GET'])
@jwt_required()
def get_maintenance(record_id):
    return jsonify(MaintenanceRecord.query.get_or_404(record_id).to_dict()), 200


@maintenance_bp.route('/', methods=['POST'])
@jwt_required()
def create_maintenance():
    data = request.get_json()
    
    # Check if asset_id is provided
    if 'asset_id' not in data:
        # If it's missing, try to get the first available asset for now
        from app.models import Asset
        first_asset = Asset.query.first()
        if first_asset:
            data['asset_id'] = first_asset.id
        else:
            return jsonify({'message': 'No asset found to link this work order to'}), 400

    allowed = {'asset_id','title','description','maintenance_type','status',
               'scheduled_date','completed_date','cost','technician'}
    
    try:
        
        record = MaintenanceRecord(**{k: v for k, v in data.items() if k in allowed})
        db.session.add(record)
        db.session.commit()
        return jsonify(record.to_dict()), 201
    except Exception as e:
        db.session.rollback()
        print(f"Error creating record: {e}") # This will show up in your terminal
        return jsonify({'message': str(e)}), 500


@maintenance_bp.route('/<int:record_id>', methods=['PUT'])
@jwt_required()
def update_maintenance(record_id):
    record = MaintenanceRecord.query.get_or_404(record_id)
    data = request.get_json()

    allowed = {'title', 'description', 'maintenance_type', 'status',
               'scheduled_date', 'completed_date', 'cost', 'technician', 'asset_id'}
    
    date_fields = {'scheduled_date', 'completed_date'}

    try:
        for k, v in data.items():
            if k in allowed and hasattr(record, k):
                # Convert empty strings to None for date fields
                if k in date_fields and v == '':
                    v = None
                setattr(record, k, v)
        db.session.commit()
        return jsonify(record.to_dict()), 200
    except Exception as e:
        db.session.rollback()
        print(f"PUT /maintenance/{record_id} ERROR: {e}")
        return jsonify({'message': str(e)}), 500
    
@maintenance_bp.route('/<int:record_id>', methods=['DELETE'])
@jwt_required()
def delete_maintenance(record_id):
    record = MaintenanceRecord.query.get_or_404(record_id)
    db.session.delete(record)
    db.session.commit()
    return jsonify({'message': 'Deleted'}), 200


# ── Seed (run once to populate demo data, remove in production) ────────────
@maintenance_bp.route('/seed', methods=['POST'])
@jwt_required()
def seed_maintenance():
    if MaintenanceRecord.query.count() > 0:
        return jsonify({'message': 'Already seeded'}), 200
    seed_data = [
        {'title':'UPS battery replacement',       'description':'Replace failed UPS batteries in server room A.',         'maintenance_type':'Repair',     'status':'In Progress','scheduled_date':'2025-03-17','technician':'J. Torres', 'cost': 320.00},
        {'title':'Quarterly server PM',           'description':'Full preventive maintenance for main production server.', 'maintenance_type':'Preventive', 'status':'Scheduled',  'scheduled_date':'2025-03-18','technician':'K. Davis',  'cost': 0.00},
        {'title':'Network switch firmware update','description':'Update firmware on all Cisco switches to latest stable.',  'maintenance_type':'Update',     'status':'Scheduled',  'scheduled_date':'2025-03-20','technician':'A. Chen',   'cost': 0.00},
        {'title':'Laptop screen replacement',     'description':'Cracked display panel — needs full replacement.',          'maintenance_type':'Repair',     'status':'Overdue',    'scheduled_date':'2025-03-10','technician':'M. Nguyen', 'cost': 180.00},
        {'title':'HVAC unit inspection',          'description':'Quarterly inspection and filter replacement.',             'maintenance_type':'Inspection', 'status':'Scheduled',  'scheduled_date':'2025-03-22','technician':'J. Torres', 'cost': 0.00},
        {'title':'Firewall rule audit',           'description':'Review and tighten PA-220 ruleset before Q2.',            'maintenance_type':'Inspection', 'status':'In Progress','scheduled_date':'2025-03-16','technician':'A. Chen',   'cost': 0.00},
        {'title':'NAS disk health check',         'description':'Run extended SMART tests on all NAS drives.',             'maintenance_type':'Inspection', 'status':'Overdue',    'scheduled_date':'2025-03-08','technician':'K. Davis',  'cost': 0.00},
        {'title':'HVAC quarterly PM',             'description':'Completed quarterly PM on floor 2 HVAC unit.',            'maintenance_type':'Preventive', 'status':'Completed',  'scheduled_date':'2025-03-07','completed_date':'2025-03-07','technician':'J. Torres','cost': 95.00},
    ]
    for d in seed_data:
        db.session.add(MaintenanceRecord(**d))
    db.session.commit()
    return jsonify({'message': f'Seeded {len(seed_data)} records'}), 201