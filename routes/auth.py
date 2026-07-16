from flask import Blueprint, jsonify, request
from flask_jwt_extended import create_access_token
from models.user import User
from extensions import db

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/', methods=['GET'])
def auth_home():
    return jsonify({"message": "Welcome to the Auth API!"})

def _credentials(data):
    if not isinstance(data, dict):
        return None, None, (jsonify({'error': 'JSON body is required'}), 400)

    email = data.get('email')
    password = data.get('password')
    if not isinstance(email, str) or not email.strip():
        return None, None, (jsonify({'error': 'A valid email is required'}), 400)
    if not isinstance(password, str) or len(password) < 8:
        return None, None, (jsonify({'error': 'Password must be at least 8 characters'}), 400)

    return email.strip().lower(), password, None


@auth_bp.route('/register', methods=['POST'])
def register():
    email, password, error = _credentials(request.get_json(silent=True))
    if error:
        return error

    existing_user = User.query.filter_by(email=email).first()
    if existing_user:
        return jsonify({'error': 'Email is already in use'}), 409

    user = User(email=email)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    return jsonify({'message': 'User registered'}), 201

@auth_bp.route('/login', methods=['POST'])
def login():
    email, password, error = _credentials(request.get_json(silent=True))
    if error:
        return error

    user = User.query.filter_by(email=email).first()
    if user and user.check_password(password):
        token = create_access_token(identity=str(user.id))
        return jsonify(access_token=token), 200
    return jsonify({'error': 'Invalid email or password'}), 401
