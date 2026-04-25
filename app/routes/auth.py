from flask import Blueprint, request, jsonify
from flask_cors import cross_origin
from app import db, mail, bcrypt
from flask_mail import Message
from flask_jwt_extended import create_access_token, create_refresh_token, jwt_required, get_jwt_identity
import random
import string
import requests as http_requests
from datetime import datetime, timedelta
from app.models import User

auth_bp = Blueprint('auth', __name__)
otp_storage = {}
reset_tokens = {}
def generate_otp():
    return ''.join(random.choices(string.digits, k=6))
def generate_reset_token():
    return ''.join(random.choices(string.ascii_letters + string.digits, k=32))
def build_user_payload(user):
    return {
        'id': user.id,
        'email': user.email,
        'name': user.name,                         
        'first_name': user.first_name,
        'last_name': user.last_name,
        'role': user.role,
        'department': getattr(user, 'department', ''),
        'is_active': user.is_active,
        'date_joined': user.created_at.isoformat() if user.created_at else None  # ← fixed
    }


@auth_bp.route('/register', methods=['POST'])
def register():
    data = request.get_json()
    if not data or not data.get('email') or not data.get('password'):
        return jsonify({'error': 'Email and password are required'}), 400
    email    = data.get('email').lower().strip()
    password = data.get('password')
    if User.query.filter_by(email=email).first():
        return jsonify({'error': 'Email already registered'}), 409
    new_user = User(
        email=email,
        password=bcrypt.generate_password_hash(password).decode('utf-8'),
        first_name=data.get('first_name', ''),
        last_name=data.get('last_name', ''),
        # ↑ name is a @property — DO NOT pass it here
        role=data.get('role', 'viewer'),
        department=data.get('department', ''),
        is_active=True,
    )
    db.session.add(new_user)
    db.session.commit()
    access_token  = create_access_token(identity=new_user.id)
    refresh_token = create_refresh_token(identity=new_user.id)
    return jsonify({
        'access':  access_token,
        'refresh': refresh_token,
        'user':    build_user_payload(new_user)
    }), 201

@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    if not data or not data.get('email') or not data.get('password'):
        return jsonify({'error': 'Email and password are required'}), 400
    email = data.get('email').lower().strip()
    password = data.get('password')
    user = User.query.filter_by(email=email).first()
    if not user or not bcrypt.check_password_hash(user.password, password):
        return jsonify({'error': 'Invalid email or password'}), 401
    if not user.is_active:
        return jsonify({'error': 'Account is deactivated'}), 403
    access_token = create_access_token(identity=user.id)
    refresh_token = create_refresh_token(identity=user.id)
    return jsonify({
        'access': access_token,
        'refresh': refresh_token,
        'user': build_user_payload(user)
    }), 200


@auth_bp.route('/refresh', methods=['POST'])
@jwt_required(refresh=True)
def refresh():
    current_user_id = get_jwt_identity()
    access_token = create_access_token(identity=current_user_id)
    return jsonify({'access': access_token}), 200


# ==================== GOOGLE SSO CALLBACK ====================

@auth_bp.route('/sso-callback', methods=['POST'])
def sso_callback():
    data = request.get_json()
    provider = data.get('provider')
    token    = data.get('token')  # Google access_token from implicit flow
    if not provider or not token:
        return jsonify({'error': 'Provider and token are required'}), 400
    if provider == 'google':
        # Verify the access_token with Google's tokeninfo endpoint
        google_resp = http_requests.get(
            'https://www.googleapis.com/oauth2/v3/tokeninfo',
            params={'access_token': token},
            timeout=10
        )
        if google_resp.status_code != 200:
            return jsonify({'error': 'Invalid or expired Google token'}), 401

        google_data = google_resp.json()

        # Reject tokens not issued for the app's client ID
        expected_client_id = '775805698782-mkipuovgmf9echflrabedokj11urljqh.apps.googleusercontent.com'
        if google_data.get('aud') != expected_client_id:
            return jsonify({'error': 'Token audience mismatch'}), 401

        email      = google_data.get('email', '').lower().strip()
        first_name = google_data.get('given_name', '')
        last_name  = google_data.get('family_name', '')

        if not email:
            return jsonify({'error': 'Could not retrieve email from Google'}), 401

        # Find existing user or create one automatically
        user = User.query.filter_by(email=email).first()

        if not user:
            user = User(
                email=email,
                password='',   # SSO users have no local password
                first_name=first_name,
                last_name=last_name,
                name=f"{data.get('first_name', '')} {data.get('last_name', '')}".strip(), 
                role='user',
                department='',
                is_active=True
            )
            db.session.add(user)
            db.session.commit()

        if not user.is_active:
            return jsonify({'error': 'Account is deactivated'}), 403

        access_token  = create_access_token(identity=user.id)
        refresh_token = create_refresh_token(identity=user.id)

        return jsonify({
            'access': access_token,
            'refresh': refresh_token,
            'user': build_user_payload(user)
        }), 200

    return jsonify({'error': f'Unsupported provider: {provider}'}), 400


# ==================== PASSWORD RESET ROUTES ====================

@auth_bp.route('/password-reset/request', methods=['POST', 'OPTIONS'])
def request_password_reset():
    if request.method == 'OPTIONS':
        return jsonify({'status': 'ok'}), 200
    
    data = request.get_json()
    
    if not data or not data.get('email'):
        return jsonify({'error': 'Email is required'}), 400
    
    email = data.get('email').lower().strip()
    user = User.query.filter_by(email=email).first()
    
    if not user:
        return jsonify({'message': 'If an account exists, a reset code has been sent'}), 200
    
    otp = generate_otp()
    otp_storage[email] = {
        'otp': otp,
        'expires': datetime.utcnow() + timedelta(minutes=10),
        'attempts': 0
    }
    
    try:
        msg = Message(
            subject='AssetPulse Password Reset Code',
            sender='noreply@assetpulse.com',
            recipients=[email],
            body=f'Your password reset code is: {otp}\n\nThis code expires in 10 minutes.',
            html=f'''
                <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto;">
                    <h2 style="color: #4f46e5;">AssetPulse Password Reset</h2>
                    <p>Your password reset code is:</p>
                    <div style="background: #f3f4f6; padding: 20px; text-align: center; font-size: 32px; font-weight: bold; letter-spacing: 8px; color: #1f2937; border-radius: 8px; margin: 20px 0;">
                        {otp}
                    </div>
                    <p style="color: #6b7280; font-size: 14px;">This code expires in 10 minutes.</p>
                    <p style="color: #6b7280; font-size: 12px; margin-top: 30px;">If you didn't request this reset, please ignore this email.</p>
                </div>
            '''
        )
        mail.send(msg)
    except Exception as e:
        print(f"Failed to send email: {e}")
        return jsonify({
            'message': 'Reset code sent successfully',
            'debug_otp': otp  # REMOVE IN PRODUCTION
        }), 200
    
    return jsonify({'message': 'Reset code sent successfully'}), 200

@auth_bp.route('/password-reset/verify-otp', methods=['POST', 'OPTIONS'])
def verify_reset_otp():
    if request.method == 'OPTIONS':
        return jsonify({'status': 'ok'}), 200
    
    data = request.get_json()
    
    if not data or not data.get('email') or not data.get('otp'):
        return jsonify({'error': 'Email and OTP are required'}), 400
    
    email = data.get('email').lower().strip()
    otp   = data.get('otp').strip()
    
    if email not in otp_storage:
        return jsonify({'error': 'No reset code found. Please request a new one.'}), 400
    
    stored_data = otp_storage[email]
    
    if datetime.utcnow() > stored_data['expires']:
        del otp_storage[email]
        return jsonify({'error': 'Reset code has expired. Please request a new one.'}), 400
    
    if stored_data['otp'] != otp:
        stored_data['attempts'] += 1
        if stored_data['attempts'] >= 5:
            del otp_storage[email]
            return jsonify({'error': 'Too many failed attempts. Please request a new code.'}), 400
        return jsonify({'error': 'Invalid reset code'}), 400
    
    reset_token = generate_reset_token()
    reset_tokens[reset_token] = {
        'email': email,
        'expires': datetime.utcnow() + timedelta(minutes=30)
    }
    del otp_storage[email]
    
    return jsonify({'resetToken': reset_token}), 200


@auth_bp.route('/password-reset/reset', methods=['POST', 'OPTIONS'])
def reset_password():
    if request.method == 'OPTIONS':
        return jsonify({'status': 'ok'}), 200
    
    data = request.get_json()
    
    if not data or not data.get('resetToken') or not data.get('newPassword'):
        return jsonify({'error': 'Reset token and new password are required'}), 400
    
    reset_token  = data.get('resetToken')
    new_password = data.get('newPassword')
    
    if len(new_password) < 8:
        return jsonify({'error': 'Password must be at least 8 characters long'}), 400
    if not any(c.isupper() for c in new_password):
        return jsonify({'error': 'Password must contain at least one uppercase letter'}), 400
    if not any(c.islower() for c in new_password):
        return jsonify({'error': 'Password must contain at least one lowercase letter'}), 400
    if not any(c.isdigit() for c in new_password):
        return jsonify({'error': 'Password must contain at least one number'}), 400
    
    if reset_token not in reset_tokens:
        return jsonify({'error': 'Invalid or expired reset token'}), 400
    
    token_data = reset_tokens[reset_token]
    
    if datetime.utcnow() > token_data['expires']:
        del reset_tokens[reset_token]
        return jsonify({'error': 'Reset token has expired. Please start over.'}), 400
    
    email = token_data['email']
    user  = User.query.filter_by(email=email).first()
    
    if not user:
        return jsonify({'error': 'User not found'}), 404
    user.password_hash = bcrypt.generate_password_hash(new_password).decode('utf-8')
    db.session.commit()
    del reset_tokens[reset_token]
    return jsonify({'message': 'Password updated successfully'}), 200