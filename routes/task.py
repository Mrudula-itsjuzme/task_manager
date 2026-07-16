"""Task CRUD routes — all endpoints require JWT authentication."""

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity

from controllers.task_controller import (
    create_task,
    get_user_tasks,
    update_task,
    delete_task,
)
from errors import APIError

task_bp = Blueprint("task", __name__)


def _current_user_id():
    """Extract the integer user id from the JWT, or raise APIError."""
    try:
        return int(get_jwt_identity())
    except (TypeError, ValueError):
        raise APIError("Invalid token", 401)


def _int_param(name, default):
    """Parse an integer query parameter, returning *default* on failure."""
    try:
        return int(request.args.get(name, default))
    except (TypeError, ValueError):
        return default


@task_bp.route("/", methods=["POST"])
@jwt_required()
def create():
    task = create_task(_current_user_id(), request.get_json(silent=True))
    return jsonify({"message": "Task created", "task": task}), 201


@task_bp.route("/", methods=["GET"])
@jwt_required()
def index():
    result = get_user_tasks(
        _current_user_id(),
        search=request.args.get("search"),
        priority=request.args.get("priority"),
        status=request.args.get("status"),
        page=_int_param("page", 1),
        per_page=_int_param("per_page", 20),
        sort_by=request.args.get("sort_by"),
        sort_order=request.args.get("sort_order", "asc"),
    )
    return jsonify(result), 200


@task_bp.route("/<int:id>", methods=["PUT", "PATCH"])
@jwt_required()
def update(id):
    task = update_task(_current_user_id(), id, request.get_json(silent=True))
    return jsonify({"message": "Task updated", "task": task}), 200


@task_bp.route("/<int:id>", methods=["DELETE"])
@jwt_required()
def remove(id):
    delete_task(_current_user_id(), id)
    return jsonify({"message": "Task deleted"}), 200
