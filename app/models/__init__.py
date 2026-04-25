from app import db
from datetime import datetime




# ─── User ──────────────────────────────────────────────────────────────────────
class User(db.Model):
    __tablename__ = 'users'

    id         = db.Column(db.Integer, primary_key=True)
    first_name = db.Column(db.String(100))
    last_name  = db.Column(db.String(100))
    department = db.Column(db.String(100))
    name       = db.Column(db.String(200))
    email      = db.Column(db.String(120), unique=True, nullable=False)
    password   = db.Column(db.String(200), nullable=False)
    role       = db.Column(db.String(50), default='viewer')
    is_active  = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def name(self):
        return f"{self.first_name or ''} {self.last_name or ''}".strip()


# ─── Cost Center ───────────────────────────────────────────────────────────────
class CostCenter(db.Model):
    __tablename__ = 'cost_centers'
    id         = db.Column(db.Integer, primary_key=True)
    code       = db.Column(db.String(50), unique=True, nullable=False)
    name       = db.Column(db.String(120), nullable=False)
    budget     = db.Column(db.Numeric(15, 2), default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    assets     = db.relationship('Asset', backref='cost_center', lazy=True)

    def to_dict(self):
        return {
            'id': self.id, 'code': self.code,
            'name': self.name, 'budget': float(self.budget),
            'created_at': self.created_at.isoformat()
        }


# ─── Vendor ────────────────────────────────────────────────────────────────────
class Vendor(db.Model):
    __tablename__ = 'vendors'

    id           = db.Column(db.Integer, primary_key=True)
    name         = db.Column(db.String(120), nullable=False)
    initials     = db.Column(db.String(4))          # e.g. "DT"
    category     = db.Column(db.String(80))          # e.g. "Hardware"
    status       = db.Column(db.String(20), default='Active')  # Active | Inactive | Preferred
    color        = db.Column(db.String(10))          # hex, e.g. "#1d4ed8"
    contact_name = db.Column(db.String(120))
    email        = db.Column(db.String(120))
    phone        = db.Column(db.String(30))
    address      = db.Column(db.Text)
    rating       = db.Column(db.Float, default=0.0)  # 1–5
    since        = db.Column(db.String(4))            # year string, e.g. "2019"
    created_at   = db.Column(db.DateTime, default=datetime.utcnow)

    assets       = db.relationship('Asset', backref='vendor', lazy=True)
    contracts    = db.relationship('Contract', backref='vendor', lazy=True)

    # ── Computed helpers ────────────────────────────────────────────────────────
    @property
    def asset_count(self):
        return len(self.assets)

    @property
    def contract_count(self):
        return len(self.contracts)

    @property
    def ytd_spend(self):
        """Sum of Contract.value for contracts whose period overlaps the current year."""
        from datetime import date
        year_start = date(date.today().year, 1, 1)
        total = sum(
            (c.value or 0)
            for c in self.contracts
            if c.end_date and c.end_date >= year_start
        )
        # Format exactly as the frontend expects: "$284K" / "$1.2M"
        if total >= 1_000_000:
            return f"${total / 1_000_000:.1f}M"
        if total >= 1_000:
            return f"${round(total / 1_000)}K"
        return f"${total:,.0f}"

    def to_dict(self, include_relations=False):
        data = {
            'id':           self.id,
            'name':         self.name,
            'initials':     self.initials or self._auto_initials(),
            'category':     self.category,
            'status':       self.status,
            'color':        self.color or '#1d4ed8',
            'contact':      self.contact_name,   # matches frontend key
            'email':        self.email,
            'phone':        self.phone,
            'address':      self.address,
            'rating':       self.rating,
            'since':        self.since,
            'assets':       self.asset_count,    # integer for the stat row
            'contracts':    self.contract_count,
            'spend':        self.ytd_spend,
            'created_at':   self.created_at.isoformat() if self.created_at else None,
        }
        if include_relations:
            data['asset_list']    = [a.to_dict() for a in self.assets]
            data['contract_list'] = [c.to_dict() for c in self.contracts]
        return data

    def _auto_initials(self):
        """Derive initials from name if not stored explicitly."""
        parts = self.name.split()
        return (parts[0][0] + parts[-1][0]).upper() if len(parts) >= 2 else self.name[:2].upper()
    
#___________________________contract model for vendor___________________________
class Contract(db.Model):
    __tablename__ = 'contracts'
    id = db.Column(db.Integer, primary_key=True)
    vendor_id = db.Column(db.Integer, db.ForeignKey('vendors.id'), nullable=False)
    title = db.Column(db.String(200))
    value = db.Column(db.Float, default=0.0)
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)

    def to_dict(self):
        return {
            'id': self.id,
            'value': self.value,
            'end_date': self.end_date.isoformat() if self.end_date else None
        }
# ─── Asset ─────────────────────────────────────────────────────────────────────
class Asset(db.Model):
    __tablename__ = 'assets'
    id              = db.Column(db.Integer, primary_key=True)
    asset_tag       = db.Column(db.String(100), unique=True, nullable=False)
    name            = db.Column(db.String(200), nullable=False)
    category        = db.Column(db.String(100))
    status          = db.Column(db.String(50), default='active')   # active | inactive | disposed | maintenance
    purchase_date   = db.Column(db.Date)
    purchase_price  = db.Column(db.Numeric(15, 2))
    current_value   = db.Column(db.Numeric(15, 2))
    location        = db.Column(db.String(200))
    serial_number   = db.Column(db.String(200))
    description     = db.Column(db.Text)
    cost_center_id  = db.Column(db.Integer, db.ForeignKey('cost_centers.id'))
    vendor_id       = db.Column(db.Integer, db.ForeignKey('vendors.id'))
    assigned_to_id  = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at      = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at      = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    assigned_to  = db.relationship('User', backref='assigned_assets', foreign_keys=[assigned_to_id])
    maintenance  = db.relationship('MaintenanceRecord', backref='asset', lazy=True)
    warranties   = db.relationship('Warranty', backref='asset', lazy=True)
    lifecycle    = db.relationship('LifecycleEvent', backref='asset', lazy=True)

    def to_dict(self):
        return {
            'id': self.id, 'asset_tag': self.asset_tag,
            'name': self.name, 'category': self.category,
            'status': self.status,
            'purchase_date': self.purchase_date.isoformat() if self.purchase_date else None,
            'purchase_price': float(self.purchase_price) if self.purchase_price else None,
            'current_value': float(self.current_value) if self.current_value else None,
            'location': self.location, 'serial_number': self.serial_number,
            'description': self.description,
            'cost_center_id': self.cost_center_id,
            'vendor_id': self.vendor_id,
            'assigned_to_id': self.assigned_to_id,
            'created_at': self.created_at.isoformat(),
            'updated_at': self.updated_at.isoformat()
        }


# ─── Maintenance ───────────────────────────────────────────────────────────────
class MaintenanceRecord(db.Model):
    __tablename__ = 'maintenance_records'
 
    id               = db.Column(db.Integer,      primary_key=True)
    asset_id         = db.Column(db.Integer,      db.ForeignKey('assets.id'), nullable=True)
    title            = db.Column(db.String(200),  nullable=False)
    description      = db.Column(db.Text,         nullable=True)
    maintenance_type = db.Column(db.String(50),   nullable=False, default='Preventive')
    status           = db.Column(db.String(50),   nullable=False, default='Scheduled')
    scheduled_date   = db.Column(db.Date,         nullable=True)
    completed_date   = db.Column(db.Date,         nullable=True)
    cost             = db.Column(db.Numeric(15,2), nullable=True, default=0)
    technician       = db.Column(db.String(120),  nullable=True)
    created_at       = db.Column(db.DateTime,     default=datetime.utcnow)
 
    def to_dict(self):
        return {
            'id':               self.id,
            'asset_id':         self.asset_id,
            'title':            self.title,
            'description':      self.description or '',
            'maintenance_type': self.maintenance_type,
            'status':           self.status,
            'scheduled_date':   self.scheduled_date.isoformat()   if self.scheduled_date   else '',
            'completed_date':   self.completed_date.isoformat()   if self.completed_date   else '',
            'cost':             float(self.cost)                   if self.cost is not None else 0.0,
            'technician':       self.technician or '',
            'created_at':       self.created_at.isoformat()       if self.created_at       else None,
        }

#_____________generated reports___________________________________________________________________________________________________________
class GeneratedReport(db.Model):
    __tablename__ = 'generated_reports'

    id           = db.Column(db.Integer, primary_key=True)
    name         = db.Column(db.String(255), nullable=False)
    report_type  = db.Column(db.String(64),  nullable=False)
    format       = db.Column(db.String(10),  default='PDF')
    date_from    = db.Column(db.String(20),  nullable=True)
    date_to      = db.Column(db.String(20),  nullable=True)
    department   = db.Column(db.String(128), nullable=True)
    status_filter= db.Column(db.String(64),  nullable=True)
    notes        = db.Column(db.Text,        nullable=True)
    generated_at = db.Column(db.DateTime,    default=datetime.utcnow)
# ─── Warranty ──────────────────────────────────────────────────────────────────
class Warranty(db.Model):
    __tablename__ = 'warranties'
    id           = db.Column(db.Integer, primary_key=True)
    asset_id     = db.Column(db.Integer, db.ForeignKey('assets.id'), nullable=False)
    provider     = db.Column(db.String(120))
    warranty_type = db.Column(db.String(50))   # standard | extended | on_site
    start_date   = db.Column(db.Date)
    end_date     = db.Column(db.Date)
    contact_info = db.Column(db.String(200))
    notes        = db.Column(db.Text)
    created_at   = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id, 'asset_id': self.asset_id,
            'provider': self.provider, 'warranty_type': self.warranty_type,
            'start_date': self.start_date.isoformat() if self.start_date else None,
            'end_date': self.end_date.isoformat() if self.end_date else None,
            'contact_info': self.contact_info, 'notes': self.notes,
            'created_at': self.created_at.isoformat()
        }


# ─── Lifecycle ─────────────────────────────────────────────────────────────────
class LifecycleEvent(db.Model):
    __tablename__ = 'lifecycle_events'
    id          = db.Column(db.Integer, primary_key=True)
    asset_id    = db.Column(db.Integer, db.ForeignKey('assets.id'), nullable=False)
    event_type  = db.Column(db.String(50))   # acquired | deployed | transferred | retired | disposed
    description = db.Column(db.Text)
    event_date  = db.Column(db.Date)
    performed_by = db.Column(db.String(120))
    created_at  = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id, 'asset_id': self.asset_id,
            'event_type': self.event_type, 'description': self.description,
            'event_date': self.event_date.isoformat() if self.event_date else None,
            'performed_by': self.performed_by,
            'created_at': self.created_at.isoformat()
        }


# ─── Procurement ───────────────────────────────────────────────────────────────
class ProcurementRequest(db.Model):
    __tablename__ = 'procurement_requests'
    id              = db.Column(db.Integer, primary_key=True)
    title           = db.Column(db.String(200), nullable=False)
    description     = db.Column(db.Text)
    quantity        = db.Column(db.Integer, default=1)
    estimated_cost  = db.Column(db.Numeric(15, 2))
    status          = db.Column(db.String(50), default='pending')  # pending | approved | rejected | ordered | received | draft
    # Flat string fields for display (no FK required)
    vendor = db.relationship('Vendor', backref='procurement_requests')    
    category        = db.Column(db.String(100))
    requested_by    = db.Column(db.String(120))
    # FK fields (optional)
    requested_by_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    cost_center_id  = db.Column(db.Integer, db.ForeignKey('cost_centers.id'))
    vendor_id = db.Column(db.Integer, db.ForeignKey('vendors.id'))   
    created_at      = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at      = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
 
    requested_by_user = db.relationship('User', backref='procurement_requests', foreign_keys=[requested_by_id])
 
    def to_dict(self):
        return {
            'id':               self.id,
            'title':            self.title,
            'description':      self.description,
            'quantity':         self.quantity,
            'estimated_cost':   float(self.estimated_cost) if self.estimated_cost else None,
            'status':           self.status,
            'vendor':           self.vendor.name if self.vendor else None,
            'category':         self.category,
            'requested_by':     self.requested_by,
            'requested_by_id':  self.requested_by_id,
            'cost_center_id':   self.cost_center_id,
            'vendor_id':        self.vendor_id,
            'created_at':       self.created_at.isoformat() if self.created_at else None,
            'updated_at':       self.updated_at.isoformat() if self.updated_at else None,
        }
 


# ─── Compliance ────────────────────────────────────────────────────────────────
class ComplianceRecord(db.Model):
    __tablename__ = 'compliance_records'
    id           = db.Column(db.Integer, primary_key=True)
    asset_id     = db.Column(db.Integer, db.ForeignKey('assets.id'))
    title        = db.Column(db.String(200), nullable=False)
    standard     = db.Column(db.String(100))    # ISO27001 | GDPR | SOC2 | etc.
    status       = db.Column(db.String(50), default='pending')   # compliant | non_compliant | pending | expired
    due_date     = db.Column(db.Date)
    reviewed_date = db.Column(db.Date)
    notes        = db.Column(db.Text)
    created_at   = db.Column(db.DateTime, default=datetime.utcnow)

    asset = db.relationship('Asset', backref='compliance_records')

    def to_dict(self):
        return {
            'id': self.id, 'asset_id': self.asset_id,
            'title': self.title, 'standard': self.standard,
            'status': self.status,
            'due_date': self.due_date.isoformat() if self.due_date else None,
            'reviewed_date': self.reviewed_date.isoformat() if self.reviewed_date else None,
            'notes': self.notes,
            'created_at': self.created_at.isoformat()
        }
