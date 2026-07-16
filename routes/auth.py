"""Authentication routes — register, login, and token introspection."""

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity

from controllers.auth_controller import (
    register_user,
    authenticate_user,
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


@auth_bp.route("/me", methods=["GET"])
@jwt_required()
def me():
    """Return the profile of the currently authenticated user."""
    try:
        user_id = int(get_jwt_identity())
    except (TypeError, ValueError):
        raise APIError("Invalid token", 401)
    return jsonify(get_current_user(user_id)), 200
