# app/routes/cost_center.py
"""
Cost Center blueprint — powers the Angular CostCenterComponent.
Extends the basic CRUD routes with dashboard, transactions, and
analytics aggregates the component actually needs.

Register in your app factory:
    from app.routes.cost_center import cost_center_bp
    app.register_blueprint(cost_center_bp, url_prefix='/api/cost-centers')
"""

from datetime import date, datetime, timedelta
from decimal import Decimal
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from sqlalchemy import func, case, extract
from app import db
from app.models import CostCenter, Asset, MaintenanceRecord

cost_center_bp = Blueprint('cost_center', __name__)

# ── helpers ───────────────────────────────────────────────────────────────────

def _f(val) -> float:
    """Convert Decimal / None → float."""
    if val is None:
        return 0.0
    try:
        return float(val)
    except (TypeError, ValueError):
        return 0.0


def _fmt_money(val: float) -> str:
    if val >= 1_000_000:
        return f'${val / 1_000_000:.1f}M'
    if val >= 1_000:
        return f'${val / 1_000:.0f}K'
    return f'${val:.0f}'


def _period_dates(period: str | None) -> tuple[date, date]:
    """Return (start, end) dates for a period string like 'Q1 2025' or 'FY 2025'."""
    today  = date.today()
    if not period:
        # default: current quarter
        q      = (today.month - 1) // 3 + 1
        start  = date(today.year, (q - 1) * 3 + 1, 1)
        end    = today
        return start, end

    parts = period.strip().split()
    if len(parts) == 2:
        label, year_str = parts[0].upper(), parts[1]
        try:
            yr = int(year_str)
        except ValueError:
            return date(today.year, 1, 1), today

        if label == 'FY':
            return date(yr, 1, 1), date(yr, 12, 31)
        if label in ('Q1', 'Q2', 'Q3', 'Q4'):
            q     = int(label[1])
            start = date(yr, (q - 1) * 3 + 1, 1)
            # last day of quarter
            last_month = q * 3
            if last_month == 12:
                end = date(yr, 12, 31)
            else:
                end = date(yr, last_month + 1, 1) - timedelta(days=1)
            return start, end

    return date(today.year, 1, 1), today


# ── CRUD ──────────────────────────────────────────────────────────────────────

@cost_center_bp.route('/', methods=['GET'])
@jwt_required()
def list_cost_centers():
    return jsonify([c.to_dict() for c in CostCenter.query.order_by(CostCenter.name).all()]), 200


@cost_center_bp.route('/<int:cc_id>', methods=['GET'])
@jwt_required()
def get_cost_center(cc_id: int):
    cc   = CostCenter.query.get_or_404(cc_id)
    data = cc.to_dict()

    # Actual spend = sum of current_value of all assets in this cost center
    actual = db.session.query(
        func.sum(Asset.current_value)
    ).filter_by(cost_center_id=cc_id).scalar() or 0

    data['actual_spend']  = _f(actual)
    data['asset_count']   = len(cc.assets)
    data['assets']        = [a.to_dict() for a in cc.assets]
    return jsonify(data), 200


@cost_center_bp.route('/', methods=['POST'])
@jwt_required()
def create_cost_center():
    data = request.get_json(force=True)
    cc   = CostCenter(**{k: v for k, v in data.items() if hasattr(CostCenter, k)})
    db.session.add(cc)
    db.session.commit()
    return jsonify(cc.to_dict()), 201


@cost_center_bp.route('/<int:cc_id>', methods=['PUT'])
@jwt_required()
def update_cost_center(cc_id: int):
    cc   = CostCenter.query.get_or_404(cc_id)
    data = request.get_json(force=True)
    for k, v in data.items():
        if hasattr(cc, k):
            setattr(cc, k, v)
    db.session.commit()
    return jsonify(cc.to_dict()), 200


@cost_center_bp.route('/<int:cc_id>', methods=['DELETE'])
@jwt_required()
def delete_cost_center(cc_id: int):
    cc = CostCenter.query.get_or_404(cc_id)
    db.session.delete(cc)
    db.session.commit()
    return jsonify({'message': 'Deleted'}), 200


# ── /dashboard ────────────────────────────────────────────────────────────────

@cost_center_bp.route('/dashboard', methods=['GET'])
@jwt_required()
def dashboard():
    """
    GET /api/cost-centers/dashboard?period=Q1+2025
    Returns the full payload consumed by the Angular CostCenterComponent:
      summary, categories, trend, alerts, top_assets
    """
    period             = request.args.get('period')
    period_start, period_end = _period_dates(period)

    cost_centers = CostCenter.query.order_by(CostCenter.name).all()

    # ── Per-department budget vs actual ───────────────────────────────────────
    dept_rows = []
    total_budget = 0.0
    total_actual = 0.0
    over_count   = 0

    for cc in cost_centers:
        budget = _f(cc.budget)
        # Actual = total current_value of assets assigned to this cost center
        actual_raw = db.session.query(
            func.sum(Asset.current_value)
        ).filter_by(cost_center_id=cc.id).scalar()
        actual = _f(actual_raw)

        total_budget += budget
        total_actual += actual
        if actual > budget:
            over_count += 1

        dept_rows.append({
            'id':          cc.id,
            'name':        cc.name,
            'code':        cc.code,
            'budget':      budget,
            'actual':      actual,
            'asset_count': Asset.query.filter_by(cost_center_id=cc.id).count(),
        })

    summary = {
        'total_budget':      total_budget,
        'total_actual':      total_actual,
        'budget_remaining':  total_budget - total_actual,
        'over_budget_count': over_count,
        'departments':       dept_rows,
    }

    # ── Category spend breakdown ──────────────────────────────────────────────
    cat_rows = db.session.query(
        Asset.category,
        func.sum(Asset.current_value).label('total'),
    ).filter(Asset.category.isnot(None)).group_by(Asset.category).all()

    cat_total = sum(_f(r.total) for r in cat_rows) or 1
    CAT_COLORS = ['#1d4ed8', '#7c3aed', '#d97706', '#16a34a', '#94a3b8',
                  '#dc2626', '#0284c7', '#0f766e']
    categories = [
        {
            'name':  r.category,
            'pct':   round((_f(r.total) / cat_total) * 100),
            'value': _fmt_money(_f(r.total)),
            'raw':   _f(r.total),
            'color': CAT_COLORS[i % len(CAT_COLORS)],
        }
        for i, r in enumerate(sorted(cat_rows, key=lambda x: _f(x.total), reverse=True))
    ]

    # ── Monthly trend (last 6 months of purchase_price vs budget/6) ───────────
    months_back = 6
    trend       = []
    monthly_budget = total_budget / 12 if total_budget > 0 else 0

    for i in range(months_back - 1, -1, -1):
        d = date.today().replace(day=1) - timedelta(days=i * 30)
        month_label = d.strftime('%b')

        month_actual_raw = db.session.query(
            func.sum(Asset.purchase_price)
        ).filter(
            extract('year',  Asset.purchase_date) == d.year,
            extract('month', Asset.purchase_date) == d.month,
        ).scalar()

        maint_actual_raw = db.session.query(
            func.sum(MaintenanceRecord.cost)
        ).filter(
            extract('year',  MaintenanceRecord.created_at) == d.year,
            extract('month', MaintenanceRecord.created_at) == d.month,
        ).scalar()

        actual_k = round((_f(month_actual_raw) + _f(maint_actual_raw)) / 1000, 1)
        budget_k = round(monthly_budget / 1000, 1)

        trend.append({
            'month':  month_label,
            'budget': budget_k,
            'actual': actual_k,
        })

    # ── Budget alerts ─────────────────────────────────────────────────────────
    alerts = []
    for d_row in dept_rows:
        budget = d_row['budget']
        actual = d_row['actual']
        if budget <= 0:
            continue
        ratio = actual / budget
        pct_str = f'{ratio * 100:.1f}%'
        if ratio > 1.0:
            over_by = actual - budget
            alerts.append({
                'sev':   'critical',
                'title': f"{d_row['name']} over budget by {(ratio - 1) * 100:.1f}%",
                'sub':   f'{_fmt_money(over_by)} over — review discretionary spend',
                'pct':   pct_str,
            })
        elif ratio > 0.85:
            remaining = budget - actual
            alerts.append({
                'sev':   'warning',
                'title': f"{d_row['name']} at {ratio * 100:.0f}% of budget",
                'sub':   f'{_fmt_money(remaining)} remaining for period',
                'pct':   pct_str,
            })

    # ── Top cost assets ───────────────────────────────────────────────────────
    top_assets_raw = (
        Asset.query
        .filter(Asset.current_value.isnot(None))
        .order_by(Asset.current_value.desc())
        .limit(5)
        .all()
    )

    max_val = _f(top_assets_raw[0].current_value) if top_assets_raw else 1

    CAT_KEY_MAP = {
        'Server': 'server', 'Servers': 'server',
        'Networking': 'network', 'Network': 'network',
        'Storage': 'storage', 'Power': 'power',
        'Laptop': 'laptop', 'Laptops': 'laptop',
        'Mobile': 'mobile', 'Printer': 'printer', 'AV': 'av',
    }
    ICON_MAP = {
        'server': 'dns', 'network': 'router', 'storage': 'storage',
        'power': 'bolt', 'laptop': 'laptop', 'mobile': 'smartphone',
        'printer': 'print', 'av': 'videocam',
    }

    top_assets = []
    for a in top_assets_raw:
        cat_key = CAT_KEY_MAP.get(a.category or '', 'server')
        cc_name = a.cost_center.name if a.cost_center else '—'
        val     = _f(a.current_value)
        top_assets.append({
            'id':       a.id,
            'name':     a.name,
            'dept':     cc_name,
            'catKey':   cat_key,
            'icon':     ICON_MAP.get(cat_key, 'dns'),
            'cost':     _fmt_money(val),
            'cost_raw': val,
            'pct':      round((val / max_val) * 100),
        })

    return jsonify({
        'summary':    summary,
        'categories': categories,
        'trend':      trend,
        'alerts':     alerts,
        'top_assets': top_assets,
    }), 200


# ── /transactions ─────────────────────────────────────────────────────────────

@cost_center_bp.route('/transactions', methods=['GET'])
@jwt_required()
def transactions():
    """
    GET /api/cost-centers/transactions
    Builds a transaction feed from MaintenanceRecord + Asset purchase history.
    Optional query params:
        cost_center_id (int)
        type           (purchase | maintenance | contract | license | depreciation)
        q              (search string)
    """
    cc_id    = request.args.get('cost_center_id', type=int)
    tx_type  = request.args.get('type', '').strip()
    q        = request.args.get('q', '').strip().lower()

    results = []

    # ── Maintenance records → transactions ────────────────────────────────────
    mq = MaintenanceRecord.query
    if cc_id:
        mq = mq.join(Asset, Asset.id == MaintenanceRecord.asset_id).filter(
            Asset.cost_center_id == cc_id
        )
    if tx_type and tx_type not in ('maintenance', 'repair'):
        mq = mq.filter(False)   # skip maintenance rows if type filter excludes them

    for r in mq.order_by(MaintenanceRecord.scheduled_date.desc()).limit(50).all():
        asset = Asset.query.get(r.asset_id) if r.asset_id else None
        dept  = asset.cost_center.name if asset and asset.cost_center else '—'
        m_type_map = {
            'Corrective':  'repair',
            'Preventive':  'maintenance',
            'Predictive':  'maintenance',
        }
        t_type = m_type_map.get(r.maintenance_type, 'maintenance')
        icon_map = {
            'repair':      'engineering',
            'maintenance': 'build',
        }
        tx = {
            'id':         r.id,
            'name':       r.title,
            'ref':        f'WO-{r.id:04d}',
            'category':   r.maintenance_type or 'Maintenance',
            'type':       t_type,
            'dept':       dept,
            'date':       r.scheduled_date.strftime('%b %d, %Y') if r.scheduled_date else '—',
            'status':     r.status if r.status in ('Approved','Pending','Rejected','Processed') else 'Approved',
            'amount':     f'${_f(r.cost):,.0f}',
            'amount_raw': _f(r.cost),
            'icon':       icon_map.get(t_type, 'build'),
            'asset_id':   r.asset_id,
        }
        results.append(tx)

    # ── Asset purchases → transactions ────────────────────────────────────────
    aq = Asset.query.filter(Asset.purchase_price.isnot(None))
    if cc_id:
        aq = aq.filter_by(cost_center_id=cc_id)
    if tx_type and tx_type != 'purchase':
        aq = aq.filter(False)

    for a in aq.order_by(Asset.purchase_date.desc()).limit(50).all():
        dept = a.cost_center.name if a.cost_center else '—'
        tx = {
            'id':         a.id + 100_000,   # avoid collision with maintenance IDs
            'name':       a.name,
            'ref':        a.asset_tag,
            'category':   'Purchase',
            'type':       'purchase',
            'dept':       dept,
            'date':       a.purchase_date.strftime('%b %d, %Y') if a.purchase_date else '—',
            'status':     'Approved',
            'amount':     f'${_f(a.purchase_price):,.0f}',
            'amount_raw': _f(a.purchase_price),
            'icon':       'shopping_cart',
            'asset_id':   a.id,
        }
        results.append(tx)

    # ── Search filter ─────────────────────────────────────────────────────────
    if q:
        results = [t for t in results if q in t['name'].lower() or q in t['ref'].lower()]

    # Sort by date desc (string sort works for 'MMM dd, YYYY' — use id as tiebreak)
    results.sort(key=lambda t: t['id'], reverse=True)

    return jsonify(results[:100]), 200