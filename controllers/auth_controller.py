"""Authentication business logic — registration, login, and token validation."""

import re

from flask_jwt_extended import create_access_token, create_refresh_token

from errors import APIError
from extensions import db
from models.user import User

# Simplified RFC 5322 email pattern — covers the vast majority of real addresses.
_EMAIL_RE = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")

_MIN_PASSWORD_LENGTH = 8


def _validate_email(email):
    """Return a cleaned email or raise APIError."""
    if not isinstance(email, str) or not email.strip():
        raise APIError("A valid email is required")
    email = email.strip().lower()
    if not _EMAIL_RE.match(email):
        raise APIError("Email format is invalid")
    return email


def _validate_password(password):
    """Enforce minimum strength requirements or raise APIError."""
    if not isinstance(password, str) or len(password) < _MIN_PASSWORD_LENGTH:
        raise APIError(f"Password must be at least {_MIN_PASSWORD_LENGTH} characters")
    if not re.search(r"[A-Z]", password):
        raise APIError("Password must contain at least one uppercase letter")
    if not re.search(r"\d", password):
        raise APIError("Password must contain at least one digit")
    return password


def register_user(data):
    """Validate input, create a new user, and return a success dict.

    Raises ``APIError`` on invalid input or duplicate email.
    """
    if not isinstance(data, dict):
        raise APIError("JSON body is required")

    email = _validate_email(data.get("email"))
    password = _validate_password(data.get("password"))

    if User.query.filter_by(email=email).first():
        raise APIError("Email is already in use", 409)

    user = User(email=email)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    return {"message": "User registered", "user": user.to_dict()}


def authenticate_user(data):
    """Validate credentials and return JWT access + refresh tokens.

    Raises ``APIError`` on invalid input or bad credentials.
    """
    if not isinstance(data, dict):
        raise APIError("JSON body is required")

    email = _validate_email(data.get("email"))
    password = _validate_password(data.get("password"))

    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password):
        raise APIError("Invalid email or password", 401)

    identity = str(user.id)
    access_token = create_access_token(identity=identity)
    refresh_token = create_refresh_token(identity=identity)
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "user": user.to_dict(),
    }


def refresh_access_token(user_id):
    """Issue a fresh access token for an already-authenticated user."""
    user = db.session.get(User, user_id)
    if not user:
        raise APIError("User not found", 404)
    return {
        "access_token": create_access_token(identity=str(user.id)),
    }


def get_current_user(user_id):
    """Return the user profile for the given id, or raise APIError."""
    user = db.session.get(User, user_id)
    if not user:
        raise APIError("User not found", 404)
    return user.to_dict()
