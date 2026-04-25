from flask import Flask, app
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_bcrypt import Bcrypt
from flask_jwt_extended import JWTManager
from flask_cors import CORS
from config import Config
from flask_mail import Mail

mail    = Mail()
db      = SQLAlchemy()
migrate = Migrate()
bcrypt  = Bcrypt()
jwt     = JWTManager()

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    app.config['JWT_TOKEN_LOCATION'] = ['headers']
    app.config['JWT_HEADER_NAME']    = 'Authorization'
    app.config['JWT_HEADER_TYPE']    = 'Bearer'

    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    mail.init_app(app)
    bcrypt.init_app(app)

    @jwt.user_identity_loader
    def user_identity_lookup(user):
        return str(user) if not isinstance(user, str) else user

    CORS(
        app,
        resources={r"/api/*": {"origins": "http://localhost:4200"}},
        allow_headers=["Content-Type", "Authorization"],
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        supports_credentials=True,
        expose_headers=["Content-Type", "Authorization"],
    )

    with app.app_context():
        from app import models
        from app.routes.auth        import auth_bp
        from app.routes.assets      import assets_bp
        from app.routes.maintenance import maintenance_bp
        from app.routes.procurement import procurement_bp
        from app.routes.reports     import reports_bp
        from app.routes.analytics import analytics_bp
        from app.routes.cost_center import cost_center_bp
        from app.routes.vendors     import bp as vendors_bp
        from app.routes.warranties  import warranties_bp   
        from app.routes.compliance  import compliance_bp   
        from .routes.ai import ai_bp
        from app.routes.dashboard import dashboard_bp

        app.register_blueprint(dashboard_bp, url_prefix='/api/dashboard')
        app.register_blueprint(ai_bp, url_prefix='/api/ai') 
        app.register_blueprint(auth_bp,        url_prefix='/api/auth')
        app.register_blueprint(assets_bp,      url_prefix='/api/assets')
        app.register_blueprint(maintenance_bp, url_prefix='/api/maintenance')
        app.register_blueprint(procurement_bp, url_prefix='/api/procurement')
        app.register_blueprint(analytics_bp,   url_prefix='/api/analytics')
        app.register_blueprint(reports_bp,     url_prefix='/api/reports')
        app.register_blueprint(cost_center_bp, url_prefix='/api/cost-centers')
        app.register_blueprint(vendors_bp,     url_prefix='/api/vendors')
        app.register_blueprint(warranties_bp,  url_prefix='/api/warranties')  
        app.register_blueprint(compliance_bp,   url_prefix='/api/compliance')  
    return app