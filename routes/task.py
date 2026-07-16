from datetime import datetime

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from extensions import db
from models.task import Task

task_bp = Blueprint('task', __name__)
ALLOWED_PRIORITIES = {'low', 'medium', 'high'}


def _current_user_id():
    try:
        return int(get_jwt_identity())
    except (TypeError, ValueError):
        return None


def _task_input(data, task=None):
    if not isinstance(data, dict):
        return None, {'error': 'JSON body is required'}

    title = data.get('title', task.title if task else None)
    if not isinstance(title, str) or not title.strip() or len(title.strip()) > 120:
        return None, {'error': 'Title must be 1-120 characters'}

    description = data.get('description', task.description if task else '')
    if description is not None and not isinstance(description, str):
        return None, {'error': 'Description must be a string'}

    priority = data.get('priority', task.priority if task else 'medium')
    if not isinstance(priority, str) or priority.lower() not in ALLOWED_PRIORITIES:
        return None, {'error': 'Priority must be low, medium, or high'}

    task_values = {
        'title': title.strip(),
        'description': (description or '').strip(),
        'priority': priority.lower(),
    }
    if 'completed' in data:
        if not isinstance(data['completed'], bool):
            return None, {'error': 'Completed must be a boolean'}
        task_values['completed'] = data['completed']
    if 'due_date' in data:
        task_values['due_date'] = data['due_date']
    return task_values, None


def _apply_task_values(task, values):
    task.title = values['title']
    task.description = values['description']
    task.priority = values['priority']
    if 'completed' in values:
        task.completed = values['completed']
    if 'due_date' in values:
        try:
            task.set_due_date(values['due_date'])
        except ValueError as error:
            return {'error': str(error)}
    return None


def _ordered_tasks(tasks):
    priority_order = {'high': 0, 'medium': 1, 'low': 2}
    return sorted(
        tasks,
        key=lambda task: (
            bool(task.completed),
            priority_order.get(task.priority, 3),
            task.due_date or datetime.max,
            task.id,
        ),
    )

@task_bp.route('/', methods=['POST'])
@jwt_required()
def create_task():
    user_id = _current_user_id()
    values, error = _task_input(request.get_json(silent=True))
    if error:
        return jsonify(error), 400

    task = Task(user_id=user_id, completed=False)
    error = _apply_task_values(task, values)
    if error:
        return jsonify(error), 400

    db.session.add(task)
    db.session.commit()
    return jsonify({'message': 'Task created', 'task': task.to_dict()}), 201

@task_bp.route('/', methods=['GET'])
@jwt_required()
def get_tasks():
    user_id = _current_user_id()
    tasks = Task.query.filter_by(user_id=user_id).all()
    return jsonify([task.to_dict() for task in _ordered_tasks(tasks)]), 200

@task_bp.route('/<int:id>', methods=['PUT', 'PATCH'])
@jwt_required()
def update_task(id):
    user_id = _current_user_id()
    task = Task.query.get_or_404(id)
    if task.user_id != user_id:
        return jsonify({'error': 'Unauthorized'}), 403

    values, error = _task_input(request.get_json(silent=True), task)
    if error:
        return jsonify(error), 400
    error = _apply_task_values(task, values)
    if error:
        return jsonify(error), 400

    db.session.commit()
    return jsonify({'message': 'Task updated', 'task': task.to_dict()}), 200

@task_bp.route('/<int:id>', methods=['DELETE'])
@jwt_required()
def delete_task(id):
    user_id = _current_user_id()
    task = Task.query.get_or_404(id)
    if task.user_id != user_id:
        return jsonify({'error': 'Unauthorized'}), 403

    db.session.delete(task)
    db.session.commit()
    return jsonify({'message': 'Task deleted'}), 200
