

from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from app.extensions import db
from app.models import ComplianceRecord
from datetime import datetime, date


compliance_bp = Blueprint('compliance', __name__)

@compliance_bp.route('/summary', methods=['GET'])
@jwt_required()
def compliance_summary():
    records = ComplianceRecord.query.all()
    total        = len(records)
    compliant    = sum(1 for r in records if r.status == 'compliant')
    non_compliant = sum(1 for r in records if r.status == 'non_compliant')
    pending      = sum(1 for r in records if r.status == 'pending')
    expired      = sum(1 for r in records if r.status == 'expired')
    overdue      = sum(
        1 for r in records
        if r.due_date and r.status != 'compliant'
        and r.due_date < date.today()
    )
    score = round((compliant / total) * 100) if total > 0 else 0

    return jsonify({
        'total': total,
        'compliant': compliant,
        'non_compliant': non_compliant,
        'pending': pending,
        'expired': expired,
        'score': score,
        'overdue': overdue,
    }), 200


@compliance_bp.route('/run-audit', methods=['POST'])
@jwt_required()
def run_audit():
    records = ComplianceRecord.query.all()
    today   = date.today()
    results = []
    new_records = []

    # Group records by standard and evaluate each
    from itertools import groupby
    standards_map: dict[str, list] = {}
    for r in records:
        standards_map.setdefault(r.standard or 'Other', []).append(r)

    for standard, recs in standards_map.items():
        total      = len(recs)
        compliant  = [r for r in recs if r.status == 'compliant']
        non_comp   = [r for r in recs if r.status == 'non_compliant']
        expired    = [r for r in recs if r.status == 'expired']
        overdue    = [r for r in recs if r.due_date and r.due_date < today and r.status != 'compliant']

        if non_comp:
            result = 'fail'
            desc   = f'{len(non_comp)} non-compliant record(s) out of {total}'
        elif expired or overdue:
            result = 'warn'
            desc   = f'{len(expired or overdue)} expired/overdue record(s) out of {total}'
        else:
            result = 'pass'
            desc   = f'All {total} record(s) compliant'

        results.append({
            'check_name':        f'{standard} Compliance Check',
            'standard':          standard,
            'result':            result,
            'desc':              desc,
            'records_affected':  len(non_comp) + len(expired),
            'created_records':   [],
        })

    passed = sum(1 for r in results if r['result'] == 'pass')
    failed = sum(1 for r in results if r['result'] == 'fail')
    warned = sum(1 for r in results if r['result'] == 'warn')
    score  = round((passed / len(results)) * 100) if results else 0

    return jsonify({
        'audit_date': datetime.utcnow().isoformat(),        'total_checks':  len(results),
        'passed':        passed,
        'failed':        failed,
        'warned':        warned,
        'score':         score,
        'results':       results,
        'new_records':   new_records,
    }), 200
@compliance_bp.route('/', methods=['GET'])
@jwt_required()
def list_compliance():
    status   = request.args.get('status')
    standard = request.args.get('standard')
    q = ComplianceRecord.query
    if status:   q = q.filter_by(status=status)
    if standard: q = q.filter_by(standard=standard)
    return jsonify([r.to_dict() for r in q.all()]), 200


@compliance_bp.route('/<int:record_id>', methods=['GET'])
@jwt_required()
def get_compliance(record_id):
    return jsonify(ComplianceRecord.query.get_or_404(record_id).to_dict()), 200


@compliance_bp.route('/', methods=['POST'])
@jwt_required()
def create_compliance():
    data   = request.get_json()
    record = ComplianceRecord(**{k: v for k, v in data.items() if hasattr(ComplianceRecord, k)})
    db.session.add(record)
    db.session.commit()
    return jsonify(record.to_dict()), 201


@compliance_bp.route('/<int:record_id>', methods=['PUT'])
@jwt_required()
def update_compliance(record_id):
    record = ComplianceRecord.query.get_or_404(record_id)
    data   = request.get_json()
    for k, v in data.items():
        if hasattr(record, k): setattr(record, k, v)
    db.session.commit()
    return jsonify(record.to_dict()), 200


@compliance_bp.route('/<int:record_id>', methods=['DELETE'])
@jwt_required()
def delete_compliance(record_id):
    record = ComplianceRecord.query.get_or_404(record_id)
    db.session.delete(record)
    db.session.commit()
    return jsonify({'message': 'Deleted'}), 200
