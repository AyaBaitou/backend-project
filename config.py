import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY     = os.environ.get('SECRET_KEY',     'dev-secret-key-change-in-production-32chars!')
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY', 'dev-jwt-secret-key-change-in-production-32c!')

    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL', 'SQLALCHEMY_DATABASE_URI = "postgresql+psycopg://openpg:openpgpwd@localhost/asset_management_db"' \
    '')
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    JWT_ACCESS_TOKEN_EXPIRES = 86400
    JWT_TOKEN_LOCATION = ['headers']
    JWT_HEADER_NAME    = 'Authorization'
    JWT_HEADER_TYPE    = 'Bearer'

    MAIL_SERVER         = 'smtp.gmail.com'
    MAIL_PORT           = 587
    MAIL_USE_TLS        = True
    MAIL_USERNAME       = os.environ.get('MAIL_EMAIL')
    MAIL_PASSWORD       = os.environ.get('MAIL_PASSWORD')
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_EMAIL')