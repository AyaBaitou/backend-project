from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.extensions import db
from app.models import User

settings_bp = Blueprint('settings', __name__)


@settings_bp.route('/profile', methods=['GET'])
@jwt_required()
def get_profile():
    user = User.query.get_or_404(int(get_jwt_identity()))
    return jsonify(user.to_dict()), 200


@settings_bp.route('/profile', methods=['PUT'])
@jwt_required()
def update_profile():
    user = User.query.get_or_404(int(get_jwt_identity()))
    data = request.get_json()
    for field in ['name', 'email']:
        if field in data: setattr(user, field, data[field])
    db.session.commit()
    return jsonify(user.to_dict()), 200


@settings_bp.route('/change-password', methods=['PUT'])
@jwt_required()
def change_password():
    from app import bcrypt
    user = User.query.get_or_404(int(get_jwt_identity()))
    data = request.get_json()
    if not bcrypt.check_password_hash(user.password, data.get('current_password', '')):
        return jsonify({'message': 'Current password is incorrect'}), 400
    user.password = bcrypt.generate_password_hash(data['new_password']).decode('utf-8')
    db.session.commit()
    return jsonify({'message': 'Password updated'}), 200
