from app import create_app, db
from app.models import Asset
from datetime import date

app = create_app()

def seed_assets():
    with app.app_context():

        assets = [
            Asset(
                asset_tag="AST-0042",
                name="PowerEdge R750 Server",
                category="Server",
                status="active",
                purchase_date=date(2023, 6, 12),
                purchase_price=12000.00,
                current_value=9500.00,
                location="DC-A · Rack 3",
                serial_number="SN-84X192",
                description="High-performance rack server",
                cost_center_id=None,
                vendor_id=None,
                assigned_to_id=None
            ),

            Asset(
                asset_tag="AST-0089",
                name="Cisco Catalyst 9300",
                category="Networking",
                status="active",
                purchase_date=date(2022, 9, 4),
                purchase_price=8000.00,
                current_value=6000.00,
                location="Floor 2 · MDF",
                serial_number="SN-22K891",
                description="Enterprise network switch",
                cost_center_id=None,
                vendor_id=None,
                assigned_to_id=None
            ),

            Asset(
                asset_tag="AST-0113",
                name="Dell Latitude 5540",
                category="Laptop",
                status="maintenance",
                purchase_date=date(2024, 3, 30),
                purchase_price=1500.00,
                current_value=1100.00,
                location="HR Dept",
                serial_number="SN-47X001",
                description="Business laptop",
                cost_center_id=None,
                vendor_id=None,
                assigned_to_id=None
            ),

            Asset(
                asset_tag="AST-0055",
                name="APC Smart-UPS 3000",
                category="Power",
                status="maintenance",
                purchase_date=date(2021, 1, 10),
                purchase_price=2000.00,
                current_value=900.00,
                location="DC-A · UPS Bay",
                serial_number="SN-99C201",
                description="UPS power backup system",
                cost_center_id=None,
                vendor_id=None,
                assigned_to_id=None
            ),

            Asset(
                asset_tag="AST-0201",
                name="Synology NAS RS3621",
                category="Storage",
                status="active",
                purchase_date=date(2023, 8, 1),
                purchase_price=5000.00,
                current_value=4200.00,
                location="DC-B · Rack 7",
                serial_number="SN-10Z009",
                description="Network attached storage",
                cost_center_id=None,
                vendor_id=None,
                assigned_to_id=None
            ),

            Asset(
                asset_tag="AST-0310",
                name="iPhone 15 Pro (x12)",
                category="Mobile",
                status="active",
                purchase_date=date(2024, 1, 15),
                purchase_price=1200.00,
                current_value=1000.00,
                location="Sales Team",
                serial_number="SN-34P772",
                description="Company mobile devices batch",
                cost_center_id=None,
                vendor_id=None,
                assigned_to_id=None
            ),

            Asset(
                asset_tag="AST-0177",
                name="Palo Alto PA-220",
                category="Security",
                status="active",
                purchase_date=date(2022, 11, 5),
                purchase_price=3000.00,
                current_value=2500.00,
                location="Server Room A",
                serial_number="SN-91A400",
                description="Firewall device",
                cost_center_id=None,
                vendor_id=None,
                assigned_to_id=None
            ),

            Asset(
                asset_tag="AST-0228",
                name="HP LaserJet M507",
                category="Printer",
                status="maintenance",
                purchase_date=date(2021, 3, 18),
                purchase_price=700.00,
                current_value=300.00,
                location="Floor 3 · Print",
                serial_number="SN-77B120",
                description="Office printer",
                cost_center_id=None,
                vendor_id=None,
                assigned_to_id=None
            ),
        ]

        for asset in assets:
            exists = Asset.query.filter_by(asset_tag=asset.asset_tag).first()
            if not exists:
                db.session.add(asset)

        db.session.commit()
        print("✅ Assets seeded successfully!")

if __name__ == "__main__":
    seed_assets()
