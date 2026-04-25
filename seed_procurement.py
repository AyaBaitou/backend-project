from app import create_app, db
from app.models import ProcurementRequest

app = create_app()

with app.app_context():
    if ProcurementRequest.query.count() > 0:
        print("Already has data, clearing first...")
        ProcurementRequest.query.delete()
        db.session.commit()

    records = [
        ProcurementRequest(title='Dell PowerEdge R750 Server (x2)', description='Two rack-mount servers.', quantity=2, estimated_cost=36900.00, status='pending', category='Hardware', requested_by='A. Chen'),
        ProcurementRequest(title='Cisco SmartNet Renewal (3yr)', description='Three-year SmartNet coverage.', quantity=1, estimated_cost=9200.00, status='approved', category='Contract', requested_by='A. Chen'),
        ProcurementRequest(title='iPhone 15 Pro (x12)', description='Fleet refresh for the sales team.', quantity=12, estimated_cost=21480.00, status='approved', category='Mobile', requested_by='K. Davis'),
        ProcurementRequest(title='Windows Server 2025 Licenses (x20)', description='OEM licences for upcoming server rollout.', quantity=20, estimated_cost=12600.00, status='pending', category='Software', requested_by='J. Torres'),
        ProcurementRequest(title='APC UPS Replacement Batteries', description='Replacement battery modules for UPS units.', quantity=8, estimated_cost=2400.00, status='approved', category='Power', requested_by='J. Torres'),
        ProcurementRequest(title='HP LaserJet M507 (x3)', description='Office printers for floors 3-5.', quantity=3, estimated_cost=5100.00, status='rejected', category='Hardware', requested_by='K. Davis'),
        ProcurementRequest(title='Palo Alto Threat Prevention 3yr', description='Threat-prevention subscription renewal.', quantity=1, estimated_cost=8900.00, status='approved', category='Security', requested_by='A. Chen'),
        ProcurementRequest(title='Rack Mounting Rails (x20)', description='Universal rails for new server rack installations.', quantity=20, estimated_cost=1200.00, status='draft', category='Hardware', requested_by='J. Torres'),
    ]

    db.session.add_all(records)
    db.session.commit()
    print(f"Seeded {len(records)} procurement records successfully!")