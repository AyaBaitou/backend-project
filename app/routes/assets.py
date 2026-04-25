from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from app import db
from app.models import Asset

assets_bp = Blueprint('assets', __name__)

@assets_bp.route('', methods=['GET'])
@jwt_required()
def get_assets():
    assets = Asset.query.all()
    return jsonify([a.to_dict() for a in assets]), 200

@assets_bp.route('/<int:asset_id>', methods=['GET'])
@jwt_required()
def get_asset(asset_id):
    asset = Asset.query.get_or_404(asset_id)
    return jsonify(asset.to_dict()), 200

@assets_bp.route('/', methods=['POST'])
@jwt_required()
def create_asset():
    data = request.get_json()
    try:
        asset = Asset(**{k: v for k, v in data.items() if hasattr(Asset, k) and k != 'id'})
        db.session.add(asset)
        db.session.commit()
        return jsonify(asset.to_dict()), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 500

@assets_bp.route('/<int:asset_id>', methods=['PUT'])
@jwt_required()
def update_asset(asset_id):
    asset = Asset.query.get_or_404(asset_id)
    data = request.get_json()
    try:
        for k, v in data.items():
            if hasattr(asset, k) and k != 'id':
                setattr(asset, k, v)
        db.session.commit()
        return jsonify(asset.to_dict()), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 500

@assets_bp.route('/<int:asset_id>', methods=['DELETE'])
@jwt_required()
def delete_asset(asset_id):
    asset = Asset.query.get_or_404(asset_id)
    try:
        db.session.delete(asset)
        db.session.commit()
        return jsonify({'message': 'Asset deleted'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'message': str(e)}), 500

@assets_bp.route('/categories', methods=['GET'])
@jwt_required()
def categories():
    rows = db.session.query(Asset.category).distinct().filter(Asset.category.isnot(None)).all()
    return jsonify([r[0] for r in rows]), 200