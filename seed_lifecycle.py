from app import create_app, db
from app.models import LifecycleEvent, Asset
from datetime import datetime, timedelta

app = create_app()

# ── Event templates keyed by asset status ─────────────────────────────────────
# Each entry is (event_type, description, performed_by, days_ago)

STATUS_EVENTS = {
    "active": [
        ("Acquisition",  "Asset procured and delivered.",                        "Procurement Team", 90),
        ("Deployment",   "Asset configured and deployed to production.",          "IT Support",       75),
        ("Audit",        "Routine physical inventory check completed.",           "Inventory Manager", 30),
    ],
    "in use": [
        ("Acquisition",  "Asset purchased and received.",                         "Procurement Team", 120),
        ("Deployment",   "Asset issued to assigned user.",                        "IT Support",       110),
        ("Maintenance",  "Software updates and health check applied.",            "IT Support",       45),
        ("Audit",        "Asset verified during quarterly audit.",                "Inventory Manager", 10),
    ],
    "maintenance": [
        ("Acquisition",  "Asset procured.",                                       "Procurement Team", 300),
        ("Deployment",   "Asset deployed to department.",                         "IT Support",       285),
        ("Maintenance",  "Scheduled maintenance — hardware inspection.",          "IT Support",       60),
        ("Maintenance",  "Under repair — component replacement in progress.",     "IT Support",       2),
    ],
    "retired": [
        ("Acquisition",  "Asset originally purchased.",                           "Procurement Team", 900),
        ("Deployment",   "Asset deployed to production environment.",             "IT Support",       880),
        ("Maintenance",  "End-of-life maintenance attempt.",                      "IT Support",       200),
        ("Retirement",   "Asset decommissioned. Data migrated and wiped.",        "IT Manager",       30),
    ],
    "critical": [
        ("Acquisition",  "Asset purchased.",                                      "Procurement Team", 400),
        ("Deployment",   "Asset put into service.",                               "IT Support",       385),
        ("Maintenance",  "Emergency repair — critical failure detected.",         "IT Support",       5),
        ("Audit",        "Asset flagged as critical — replacement recommended.",  "IT Manager",       1),
    ],
}

# Fallback for any other status value
DEFAULT_EVENTS = [
    ("Acquisition",  "Asset procured and logged into inventory.",                "Procurement Team", 60),
    ("Deployment",   "Asset configured and handed over.",                        "IT Support",       45),
    ("Audit",        "Asset verified during routine check.",                     "Inventory Manager", 7),
]

# ── Run ────────────────────────────────────────────────────────────────────────

with app.app_context():
    print("Starting lifecycle seed...")

    try:
        # 1. Clear existing lifecycle events only
        deleted = LifecycleEvent.query.delete()
        db.session.commit()
        print(f"  Cleared {deleted} existing lifecycle event(s).")

        # 2. Load all assets
        assets = Asset.query.all()
        if not assets:
            print("  No assets found — run your asset seed first.")
            exit(1)

        print(f"  Found {len(assets)} asset(s). Generating events...")

        # 3. Generate events for every asset based on its status
        events = []
        for asset in assets:
            status = (asset.status or "active").lower()
            templates = STATUS_EVENTS.get(status, DEFAULT_EVENTS)

            for event_type, description, performed_by, days_ago in templates:
                events.append(LifecycleEvent(
                    asset_id=asset.id,
                    event_type=event_type,
                    description=description,
                    event_date=datetime.utcnow().date() - timedelta(days=days_ago),
                    performed_by=performed_by,
                ))

        db.session.add_all(events)
        db.session.commit()

        print(f"  Done! {len(events)} lifecycle events added across {len(assets)} assets.")
        print("  Run: SELECT asset_id, event_type, event_date FROM lifecycle_events ORDER BY asset_id;")

    except Exception as e:
        db.session.rollback()
        print(f"  Seed failed: {e}")