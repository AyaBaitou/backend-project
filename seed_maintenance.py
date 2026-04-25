from app import create_app, db
from app.models import MaintenanceRecord, Asset  # Added Asset model

def seed_maintenance():
    app = create_app()
    
    with app.app_context():
        print("Checking for existing maintenance records...")
        
        if MaintenanceRecord.query.count() > 0:
            print("Maintenance table already has data. Seed aborted.")
            return

        # FIND A VALID ASSET ID
        # We need an asset to link these records to.
        target_asset = Asset.query.first()
        
        if not target_asset:
            print("Error: No assets found in the database.")
            print("You must seed the 'assets' table before seeding maintenance.")
            return

        asset_id = target_asset.id
        print(f"Linking maintenance records to Asset ID: {asset_id} ({target_asset.name})")

        seed_data = [
            {
                'asset_id': asset_id,
                'title': 'UPS battery replacement',
                'description': 'Replace failed UPS batteries in server room A.',
                'maintenance_type': 'Repair',
                'status': 'In Progress',
                'scheduled_date': '2026-04-15',
                'technician': 'J. Torres',
                'cost': 320.00
            },
            {
                'asset_id': asset_id,
                'title': 'Quarterly server PM',
                'description': 'Full preventive maintenance for main production server.',
                'maintenance_type': 'Preventive',
                'status': 'Scheduled',
                'scheduled_date': '2026-04-18',
                'technician': 'K. Davis',
                'cost': 0.00
            },
            {
                'asset_id': asset_id,
                'title': 'Laptop screen replacement',
                'description': 'Cracked display panel — needs full replacement.',
                'maintenance_type': 'Repair',
                'status': 'Overdue',
                'scheduled_date': '2026-04-05',
                'technician': 'M. Nguyen',
                'cost': 180.00
            },
            {
                'asset_id': asset_id,
                'title': 'Firewall rule audit',
                'description': 'Review and tighten PA-220 ruleset before Q2.',
                'maintenance_type': 'Inspection',
                'status': 'In Progress',
                'scheduled_date': '2026-04-16',
                'technician': 'A. Chen',
                'cost': 0.00
            },
            {
                'asset_id': asset_id,
                'title': 'HVAC quarterly PM',
                'description': 'Completed quarterly PM on floor 2 HVAC unit.',
                'maintenance_type': 'Preventive',
                'status': 'Completed',
                'scheduled_date': '2026-04-07',
                'completed_date': '2026-04-07',
                'technician': 'J. Torres',
                'cost': 95.00
            }
        ]

        try:
            for data in seed_data:
                record = MaintenanceRecord(**data)
                db.session.add(record)
            
            db.session.commit()
            print(f"Successfully added {len(seed_data)} records linked to Asset {asset_id}.")
        except Exception as e:
            db.session.rollback()
            print(f"Error during seeding: {e}")

if __name__ == '__main__':
    seed_maintenance()