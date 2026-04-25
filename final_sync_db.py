from app import create_app, db
from app.models import (
    User, Vendor, Asset, ProcurementRequest, 
    LifecycleEvent, MaintenanceRecord, CostCenter
)
from datetime import datetime, date, timedelta

app = create_app()

def sync():
    with app.app_context():
        print("Starting Database Sync...")
        
        try:
            # 1. CLEANING (Hierarchical order to prevent FK violations)
            LifecycleEvent.query.delete()
            MaintenanceRecord.query.delete()
            ProcurementRequest.query.delete()
            Asset.query.delete()
            Vendor.query.delete()
            CostCenter.query.delete()
            User.query.delete()
            db.session.commit()
            print("Database cleaned.")

            # 2. SEED COST CENTER (Required for Assets)
            it_dept = CostCenter(code="IT-001", name="Information Technology", budget=500000.00)
            db.session.add(it_dept)
            db.session.commit()

            # 3. SEED VENDORS
            dell = Vendor(name="Dell Enterprise", email="sales@dell.com", contact_name="John Dell")
            apple = Vendor(name="Apple Inc", email="business@apple.com", contact_name="Steve Jobs")
            db.session.add_all([dell, apple])
            db.session.commit()

            # 4. SEED ASSETS
            server = Asset(
                asset_tag="SRV-2026-001",
                name="Primary Database Server",
                category="Infrastructure",
                status="active",
                location="Casablanca Data Center",
                cost_center_id=it_dept.id,
                vendor_id=dell.id,
                purchase_date=date.today() - timedelta(days=100)
            )
            db.session.add(server)
            db.session.commit()

            # 5. SEED PROCUREMENT (Fixing the 422 error here)
            # We pass the dell OBJECT to the 'vendor' relationship
            proc = ProcurementRequest(
                title="Q3 Laptop Refresh",
                description="10x MacBook Pro for Dev team",
                quantity=10,
                estimated_cost=25000.00,
                status="approved",
                category="Hardware",
                requested_by="Admin User",
                vendor=apple,  # Must be the Vendor OBJECT
                vendor_id=apple.id
            )
            db.session.add(proc)

            # 6. SEED LIFECYCLE
            life = LifecycleEvent(
                asset_id=server.id,
                event_type="acquired",
                description="Server received and racked.",
                event_date=date.today() - timedelta(days=5),
                performed_by="Systems Team"
            )
            db.session.add(life)

            db.session.commit()
            print("--- SYNC SUCCESSFUL ---")
            print("You can now log in and view the synced data.")

        except Exception as e:
            db.session.rollback()
            print(f"SYNC FAILED: {str(e)}")

if __name__ == "__main__":
    sync()