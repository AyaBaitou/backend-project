from app import create_app, db
from app.models import User, Asset, Vendor
from datetime import datetime, timedelta

app = create_app()

with app.app_context():
    # 1. Create a Test User
    user = User(name="Admin Morocco", email="admin@assetpulse.ma", password="hashed_password", role="admin")
    db.session.add(user)

    # 2. Create a Vendor
    vendor = Vendor(name="Techno Casa", contact_name="Mehdi", email="sales@technocasa.ma")
    db.session.add(vendor)
    db.session.commit() # Save to get IDs

    # 3. Create an Asset (Laptop)
    laptop = Asset(
        asset_tag="LAP-2026-001",
        name="MacBook Pro M3",
        category="Laptop",
        status="active",
        location="Casablanca Office",
        purchase_date=datetime.utcnow(),
        vendor_id=vendor.id,
        assigned_to_id=user.id
    )
    db.session.add(laptop)
    db.session.commit()
    print("Database seeded successfully!")