from flask import Flask, jsonify, request
import os
import jwt
import hashlib
from datetime import datetime, timedelta

app = Flask(__name__)

def verify_email_access(email):
    """Check if email is in allowed list"""
    allowed_emails = os.environ.get('ALLOWED_EMAILS', '').split(',')
    allowed_emails = [email.strip().lower() for email in allowed_emails if email.strip()]
    return email.lower() in allowed_emails

def generate_auth_token(email):
    """Generate JWT token for authenticated user"""
    secret = os.environ.get('AUTH_SECRET', 'default-secret-change-me')
    payload = {
        'email': email,
        'exp': datetime.utcnow() + timedelta(days=30)  # Token expires in 30 days
    }
    return jwt.encode(payload, secret, algorithm='HS256')

def verify_auth_token(token):
    """Verify JWT token and return email if valid"""
    try:
        secret = os.environ.get('AUTH_SECRET', 'default-secret-change-me')
        payload = jwt.decode(token, secret, algorithms=['HS256'])
        return payload['email']
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None

@app.route('/api/auth/check', methods=['POST'])
def check_auth():
    """Check if provided email has access"""
    try:
        data = request.get_json()
        email = data.get('email', '').strip()

        if not email:
            return jsonify({'error': 'Email required'}), 400

        if verify_email_access(email):
            token = generate_auth_token(email)
            return jsonify({
                'success': True,
                'token': token,
                'email': email,
                'message': 'Access granted'
            })
        else:
            return jsonify({
                'success': False,
                'message': 'Access denied - email not authorized'
            }), 403

    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/auth/verify', methods=['POST'])
def verify_token():
    """Verify if token is still valid"""
    try:
        data = request.get_json()
        token = data.get('token', '')

        if not token:
            return jsonify({'error': 'Token required'}), 400

        email = verify_auth_token(token)
        if email:
            return jsonify({
                'valid': True,
                'email': email
            })
        else:
            return jsonify({
                'valid': False,
                'message': 'Token expired or invalid'
            }), 401

    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Vercel serverless function handler
def handler(request):
    with app.test_request_context(request.url, method=request.method, headers=request.headers, data=request.get_data()):
        try:
            response = app.dispatch_request()
            return response
        except Exception as e:
            return jsonify({'error': str(e)}), 500