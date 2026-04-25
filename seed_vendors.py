from app import create_app, db
from app.models import Vendor # Ensure you have a Vendor model
from datetime import datetime

def seed_vendors():
    app = create_app()
    with app.app_context():
        # Optional: Clear existing vendors to avoid duplicates
        # db.session.query(Vendor).delete()

        vendors_data = [
            { "name": "Dell Technologies", "initials": "DT", "category": "Hardware", "status": "Preferred", "color": "#1d4ed8", "assets": 312, "contracts": 5, "spend": 284000, "contact": "Mark Wilson", "email": "mwilson@dell.com", "phone": "+1 800 999 3355", "rating": 5, "since": 2019 },
            { "name": "Cisco Systems", "initials": "CS", "category": "Networking", "status": "Active", "color": "#0891b2", "assets": 87, "contracts": 3, "spend": 152000, "contact": "Sarah Chen", "email": "s.chen@cisco.com", "phone": "+1 800 553 6387", "rating": 4, "since": 2020 },
            { "name": "Microsoft", "initials": "MS", "category": "Software Licenses", "status": "Preferred", "color": "#7c3aed", "assets": 0, "contracts": 8, "spend": 198000, "contact": "Tom Bradley", "email": "t.bradley@microsoft.com", "phone": "+1 800 642 7676", "rating": 4, "since": 2018 },
            { "name": "APC by Schneider", "initials": "AP", "category": "Power Solutions", "status": "Active", "color": "#ea580c", "assets": 28, "contracts": 2, "spend": 43000, "contact": "Lisa Park", "email": "l.park@schneider.com", "phone": "+1 888 289 2722", "rating": 4, "since": 2021 },
            { "name": "Synology", "initials": "SY", "category": "Storage", "status": "Active", "color": "#16a34a", "assets": 14, "contracts": 1, "spend": 28000, "contact": "James Ho", "email": "j.ho@synology.com", "phone": "+1 425 818 1587", "rating": 5, "since": 2022 },
            { "name": "Palo Alto Networks", "initials": "PA", "category": "Security", "status": "Active", "color": "#dc2626", "assets": 12, "contracts": 2, "spend": 89000, "contact": "Nina Torres", "email": "n.torres@paloalto.com", "phone": "+1 408 753 4000", "rating": 4, "since": 2021 },
            { "name": "HP Inc", "initials": "HP", "category": "Printing / Laptops", "status": "Active", "color": "#0284c7", "assets": 156, "contracts": 4, "spend": 67000, "contact": "Chris Lee", "email": "c.lee@hp.com", "phone": "+1 800 474 6836", "rating": 3, "since": 2020 },
            { "name": "Acme Corp", "initials": "AC", "category": "IT Services", "status": "Active", "color": "#d97706", "assets": 0, "contracts": 3, "spend": 34000, "contact": "Alex Johnson", "email": "a.johnson@acme.com", "phone": "+1 212 555 0100", "rating": 4, "since": 2022 },
            { "name": "TechSupport Pro", "initials": "TP", "category": "Maintenance", "status": "Inactive", "color": "#94a3b8", "assets": 0, "contracts": 0, "spend": 0, "contact": "Bob Smith", "email": "bob@techpro.com", "phone": "+1 555 000 1234", "rating": 2, "since": 2020 }
        ]

        for data in vendors_data:
            vendor = Vendor(
                name=data['name'],
                initials=data['initials'],
                category=data['category'],
                status=data['status'],
                color=data['color'],
                assets_count=data['assets'], # Rename based on your model
                contracts_count=data['contracts'],
                ytd_spend=data['spend'],
                contact_person=data['contact'],
                email=data['email'],
                phone=data['phone'],
                rating=data['rating'],
                partnership_since=data['since']
            )
            db.session.add(vendor)
        
        db.session.commit()
        print("Database seeded with vendor data successfully.")

if __name__ == "__main__":
    seed_vendors()