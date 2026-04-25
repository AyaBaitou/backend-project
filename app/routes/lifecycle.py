from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from app.extensions import db
from app.models import LifecycleEvent

lifecycle_bp = Blueprint('lifecycle', __name__)


@lifecycle_bp.route('/', methods=['GET'])
@jwt_required()
def list_events():
    asset_id = request.args.get('asset_id', type=int)
    q = LifecycleEvent.query
    if asset_id: q = q.filter_by(asset_id=asset_id)
    return jsonify([e.to_dict() for e in q.order_by(LifecycleEvent.event_date.desc()).all()]), 200


@lifecycle_bp.route('/<int:event_id>', methods=['GET'])
@jwt_required()
def get_event(event_id):
    return jsonify(LifecycleEvent.query.get_or_404(event_id).to_dict()), 200


@lifecycle_bp.route('/', methods=['POST'])
@jwt_required()
def create_event():
    data  = request.get_json()
    event = LifecycleEvent(**{k: v for k, v in data.items() if hasattr(LifecycleEvent, k)})
    db.session.add(event)
    db.session.commit()
    return jsonify(event.to_dict()), 201


@lifecycle_bp.route('/<int:event_id>', methods=['PUT'])
@jwt_required()
def update_event(event_id):
    event = LifecycleEvent.query.get_or_404(event_id)
    data  = request.get_json()
    for k, v in data.items():
        if hasattr(event, k): setattr(event, k, v)
    db.session.commit()
    return jsonify(event.to_dict()), 200


@lifecycle_bp.route('/<int:event_id>', methods=['DELETE'])
@jwt_required()
def delete_event(event_id):
    event = LifecycleEvent.query.get_or_404(event_id)
    db.session.delete(event)
    db.session.commit()
    return jsonify({'message': 'Deleted'}), 200
