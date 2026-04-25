"""
seed_warranties.py
Run once to populate the warranties table with demo data.

Usage:
    python seed_warranties.py
    # or from Flask shell:
    # from seed_warranties import seed; seed()
"""

from datetime import date, datetime, timedelta


# ── helpers ───────────────────────────────────────────────────────────────────
def _d(days_from_today: int) -> date:
    return date.today() + timedelta(days=days_from_today)


def _past(days_ago: int) -> date:
    return date.today() - timedelta(days=days_ago)


# ── seed data (maps 1-to-1 with the component's mock data) ───────────────────
#
# asset_id values assume assets table already has rows with IDs 1-10.
# Adjust asset_id references to match your real assets.id values.
#
WARRANTY_SEED = [
    {
        "asset_id":     1,          # PowerEdge R750 Server  (AST-0042)
        "provider":     "Dell Technologies",
        "warranty_type": "extended",
        "start_date":   _past(730),
        "end_date":     _d(730),    # ~2 years left → Active
        "contact_info": "1-800-624-9897 | support.dell.com",
        "notes":        "ProSupport Plus 4yr — 24/7 On-site NBD",
    },
    {
        "asset_id":     2,          # Cisco Catalyst 9300  (AST-0089)
        "provider":     "Cisco Systems",
        "warranty_type": "standard",
        "start_date":   _past(3 * 365),
        "end_date":     _d(42),     # 42 days → Expiring
        "contact_info": "1-800-553-2447 | cisco.com/go/support",
        "notes":        "SmartNet 3yr — 8x5 NBD",
    },
    {
        "asset_id":     3,          # Dell Latitude 5540  (AST-0113)
        "provider":     "Dell Technologies",
        "warranty_type": "on_site",
        "start_date":   _past(3 * 365),
        "end_date":     _d(12),     # 12 days → Expiring (critical)
        "contact_info": "1-800-624-9897 | support.dell.com",
        "notes":        "Standard 3yr On-site — Next Business Day",
    },
    {
        "asset_id":     4,          # APC Smart-UPS 3000  (AST-0055)
        "provider":     "APC by Schneider Electric",
        "warranty_type": "standard",
        "start_date":   _past(365),
        "end_date":     _d(28),     # 28 days → Expiring (critical)
        "contact_info": "1-800-800-4272 | apc.com/support",
        "notes":        "Standard 1yr — Replacement",
    },
    {
        "asset_id":     5,          # Synology NAS RS3621  (AST-0201)
        "provider":     "Synology",
        "warranty_type": "extended",
        "start_date":   _past(2 * 365),
        "end_date":     _d(820),    # Active
        "contact_info": "support@synology.com | synology.com/support",
        "notes":        "Extended 5yr — Replacement",
    },
    {
        "asset_id":     6,          # iPhone 15 Pro x12  (AST-0310)
        "provider":     "Apple",
        "warranty_type": "extended",
        "start_date":   _past(365),
        "end_date":     _d(300),    # Active
        "contact_info": "1-800-275-2273 | apple.com/support",
        "notes":        "AppleCare+ 2yr — Accidental Damage",
    },
    {
        "asset_id":     7,          # HP LaserJet M507  (AST-0228)
        "provider":     "HP Inc",
        "warranty_type": "standard",
        "start_date":   _past(2 * 365),
        "end_date":     _past(365), # Expired
        "contact_info": "1-800-474-6836 | hp.com/support",
        "notes":        "Standard 1yr — Parts & Labor",
    },
    {
        "asset_id":     8,          # Palo Alto PA-220  (AST-0177)
        "provider":     "Palo Alto Networks",
        "warranty_type": "extended",
        "start_date":   _past(2 * 365),
        "end_date":     _d(350),    # Active
        "contact_info": "support@paloaltonetworks.com",
        "notes":        "Threat Prevention 3yr — SW + HW",
    },
    {
        "asset_id":     9,          # Dell PowerEdge R650  (AST-0044)
        "provider":     "Dell Technologies",
        "warranty_type": "standard",
        "start_date":   _past(4 * 365),
        "end_date":     _past(120), # Expired
        "contact_info": "1-800-624-9897 | support.dell.com",
        "notes":        "Basic Hardware 3yr — Mail-in Repair",
    },
    {
        "asset_id":     10,         # Cisco ASR 1001-X  (AST-0091)
        "provider":     "Cisco Systems",
        "warranty_type": "standard",
        "start_date":   _past(365),
        "end_date":     _d(61),     # 61 days → Expiring
        "contact_info": "1-800-553-2447 | cisco.com/go/support",
        "notes":        "SmartNet 1yr — 8x5 NBD",
    },
]


def seed(db=None, Warranty=None):
    """
    Can be called two ways:

    1. Standalone (uses app factory):
        python seed_warranties.py

    2. From Flask shell / init script:
        from seed_warranties import seed
        from app.extensions import db
        from app.models import Warranty
        seed(db, Warranty)
    """
    if db is None or Warranty is None:
        # ── auto-bootstrap when run directly ─────────────────────────────────
        try:
            from app import create_app
            from app.extensions import db as _db
            from app.models import Warranty as _W
        except ImportError as e:
            print(f"[seed] Could not import app: {e}")
            print("[seed] Make sure you run this from your project root "
                  "with FLASK_APP set, or pass db + Warranty explicitly.")
            return

        app = create_app()
        with app.app_context():
            _run_seed(_db, _W)
    else:
        _run_seed(db, Warranty)


def _run_seed(db, Warranty):
    existing = Warranty.query.count()
    if existing:
        print(f"[seed] warranties table already has {existing} rows — skipping.")
        return

    for row in WARRANTY_SEED:
        w = Warranty(
            asset_id=row["asset_id"],
            provider=row["provider"],
            warranty_type=row["warranty_type"],
            start_date=row["start_date"],
            end_date=row["end_date"],
            contact_info=row["contact_info"],
            notes=row["notes"],
            created_at=datetime.utcnow(),
        )
        db.session.add(w)

    db.session.commit()
    print(f"[seed] Inserted {len(WARRANTY_SEED)} warranty records ✓")


if __name__ == "__main__":
    seed()