# Asset Management — Flask Backend

## Project Structure

```
asset_management_backend/
├── app/
│   ├── __init__.py          # App factory
│   ├── models/
│   │   └── __init__.py      # All DB models
│   └── routes/
│       ├── auth.py          # /api/auth
│       ├── assets.py        # /api/assets
│       ├── analytics.py     # /api/analytics
│       ├── compliance.py    # /api/compliance
│       ├── cost_center.py   # /api/cost-centers
│       ├── dashboard.py     # /api/dashboard
│       ├── lifecycle.py     # /api/lifecycle
│       ├── maintenance.py   # /api/maintenance
│       ├── procurement.py   # /api/procurement
│       ├── reports.py       # /api/reports
│       ├── settings.py      # /api/settings
│       ├── vendors.py       # /api/vendors
│       └── warranties.py    # /api/warranties
├── config.py
├── run.py
├── requirements.txt
└── .env
```

---

## Setup

### 1. Create the database in pgAdmin
- Right-click **Databases** → **Create** → name it `asset_management_db`

### 2. Configure `.env`
```env
FLASK_ENV=development
SECRET_KEY=your-secret-key
JWT_SECRET_KEY=your-jwt-secret
DATABASE_URL=postgresql://postgres:YOUR_PASSWORD@localhost/asset_management_db
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Run the app (creates all tables automatically)
```bash
python run.py
```

---

## API Endpoints

### Auth  `/api/auth`
| Method | Endpoint              | Description        |
|--------|-----------------------|--------------------|
| POST   | /register             | Register user      |
| POST   | /login                | Login → JWT token  |
| GET    | /me                   | Current user info  |
| GET    | /users                | List all users     |
| PUT    | /users/:id            | Update user        |
| DELETE | /users/:id            | Delete user        |

### Assets  `/api/assets`
| Method | Endpoint              | Description            |
|--------|-----------------------|------------------------|
| GET    | /                     | List (filter/search)   |
| GET    | /:id                  | Get with relations     |
| POST   | /                     | Create asset           |
| PUT    | /:id                  | Update asset           |
| DELETE | /:id                  | Delete asset           |
| GET    | /categories           | List categories        |

### Analytics  `/api/analytics`
| Method | Endpoint              | Description            |
|--------|-----------------------|------------------------|
| GET    | /summary              | KPI summary            |
| GET    | /assets-by-category   | Grouped by category    |
| GET    | /assets-by-status     | Grouped by status      |
| GET    | /maintenance-costs    | Monthly costs          |
| GET    | /asset-value-trend    | Value over time        |
| GET    | /compliance-overview  | Compliance stats       |

### Dashboard  `/api/dashboard`
| Method | Endpoint              | Description             |
|--------|-----------------------|-------------------------|
| GET    | /overview             | Full dashboard KPIs     |
| GET    | /recent-assets        | Last 10 assets          |
| GET    | /upcoming-maintenance | Upcoming scheduled jobs |

### All other modules (same CRUD pattern)
- `/api/compliance`   — GET, POST, PUT, DELETE
- `/api/cost-centers` — GET, POST, PUT, DELETE
- `/api/lifecycle`    — GET, POST, PUT, DELETE
- `/api/maintenance`  — GET, POST, PUT, DELETE
- `/api/procurement`  — GET, POST, PUT, DELETE + PATCH /approve + PATCH /reject
- `/api/reports`      — GET /assets, /maintenance, /procurement, /compliance
- `/api/settings`     — GET/PUT /profile, PUT /change-password
- `/api/vendors`      — GET, POST, PUT, DELETE
- `/api/warranties`   — GET (supports ?expiring_soon=true), POST, PUT, DELETE

---

## Authentication (Angular)

All protected routes require:
```
Authorization: Bearer <token>
```

In your Angular `auth.interceptor.ts`, attach the token from localStorage:
```typescript
const token = localStorage.getItem('token');
if (token) {
  request = request.clone({
    setHeaders: { Authorization: `Bearer ${token}` }
  });
}
```

---

## Models Overview

| Model              | Key Fields                                          |
|--------------------|-----------------------------------------------------|
| User               | name, email, password, role                        |
| Asset              | asset_tag, name, category, status, purchase_price  |
| CostCenter         | code, name, budget                                 |
| Vendor             | name, contact_name, email, phone                   |
| MaintenanceRecord  | asset_id, title, type, status, cost                |
| Warranty           | asset_id, provider, start_date, end_date           |
| LifecycleEvent     | asset_id, event_type, event_date                   |
| ProcurementRequest | title, quantity, estimated_cost, status            |
| ComplianceRecord   | asset_id, standard, status, due_date               |
