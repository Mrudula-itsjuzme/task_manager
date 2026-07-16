"""Authentication routes — register, login, token refresh, and introspection."""

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity

from controllers.auth_controller import (
    register_user,
    authenticate_user,
    refresh_access_token,
    get_current_user,
)
from errors import APIError

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/", methods=["GET"])
def auth_home():
    return jsonify({"message": "Welcome to the Auth API!"})


@auth_bp.route("/register", methods=["POST"])
def register():
    result = register_user(request.get_json(silent=True))
    return jsonify(result), 201


@auth_bp.route("/login", methods=["POST"])
def login():
    result = authenticate_user(request.get_json(silent=True))
    return jsonify(result), 200


@auth_bp.route("/refresh", methods=["POST"])
@jwt_required(refresh=True)
def refresh():
    """Exchange a valid refresh token for a new access token."""
    try:
        user_id = int(get_jwt_identity())
    except (TypeError, ValueError):
        raise APIError("Invalid token", 401)
    return jsonify(refresh_access_token(user_id)), 200


@auth_bp.route("/me", methods=["GET"])
@jwt_required()
def me():
    """Return the profile of the currently authenticated user."""
    try:
        user_id = int(get_jwt_identity())
    except (TypeError, ValueError):
        raise APIError("Invalid token", 401)
    return jsonify(get_current_user(user_id)), 200
