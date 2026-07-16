"""Task business logic — CRUD, filtering, pagination, and ordering."""

from datetime import datetime, timezone

from errors import APIError
from extensions import db
from models.task import Task

ALLOWED_PRIORITIES = {"low", "medium", "high"}
ALLOWED_SORT_FIELDS = {"due_date", "priority", "created_at", "title"}
MAX_PER_PAGE = 100
DEFAULT_PER_PAGE = 20


# ── Validation helpers ────────────────────────────────────────────────

def _validate_task_input(data, existing_task=None):
    """Parse and validate task fields from *data*.

    When *existing_task* is provided (update), missing fields fall back
    to the current values.  Returns a clean ``dict`` of values to apply.
    """
    if not isinstance(data, dict):
        raise APIError("JSON body is required")

    # Title
    title = data.get("title", existing_task.title if existing_task else None)
    if not isinstance(title, str) or not title.strip() or len(title.strip()) > 120:
        raise APIError("Title must be 1-120 characters")

    # Description
    description = data.get("description", existing_task.description if existing_task else "")
    if description is not None and not isinstance(description, str):
        raise APIError("Description must be a string")

    # Priority
    priority = data.get("priority", existing_task.priority if existing_task else "medium")
    if not isinstance(priority, str) or priority.lower() not in ALLOWED_PRIORITIES:
        raise APIError("Priority must be low, medium, or high")

    values = {
        "title": title.strip(),
        "description": (description or "").strip(),
        "priority": priority.lower(),
    }

    if "completed" in data:
        if not isinstance(data["completed"], bool):
            raise APIError("Completed must be a boolean")
        values["completed"] = data["completed"]

    if "due_date" in data:
        values["due_date"] = data["due_date"]

    return values


def _apply_values(task, values):
    """Set validated *values* on *task*, including due-date parsing."""
    task.title = values["title"]
    task.description = values["description"]
    task.priority = values["priority"]

    if "completed" in values:
        task.completed = values["completed"]

    if "due_date" in values:
        try:
            task.set_due_date(values["due_date"])
        except ValueError as exc:
            raise APIError(str(exc)) from exc


# ── Ownership guard ───────────────────────────────────────────────────

def _get_owned_task(user_id, task_id):
    """Return a task owned by *user_id*, or raise APIError."""
    task = db.session.get(Task, task_id)
    if not task:
        raise APIError("Task not found", 404)
    if task.user_id != user_id:
        raise APIError("Unauthorized", 403)
    return task


# ── Sorting helper ────────────────────────────────────────────────────

def _build_order_clause(sort_by, sort_order):
    """Return an SQLAlchemy order_by clause list.

    Falls back to the default multi-column ordering when *sort_by* is
    ``None`` or not recognised.
    """
    if sort_by and sort_by in ALLOWED_SORT_FIELDS:
        col = getattr(Task, sort_by)
        direction = col.desc() if sort_order == "desc" else col.asc()
        return [direction, Task.id.asc()]

    # Default: incomplete first → high→medium→low → earliest due date → id
    priority_order = db.case(
        {"high": 0, "medium": 1, "low": 2},
        value=Task.priority,
        else_=3,
    )
    return [
        Task.completed.asc(),
        priority_order,
        Task.due_date.asc().nullslast(),
        Task.id.asc(),
    ]


# ── Public API ────────────────────────────────────────────────────────

def create_task(user_id, data):
    """Validate *data*, persist a new task, and return its dict."""
    values = _validate_task_input(data)
    task = Task(user_id=user_id, completed=False)
    _apply_values(task, values)
    db.session.add(task)
    db.session.commit()
    return task.to_dict()


def get_user_tasks(
    user_id,
    *,
    search=None,
    priority=None,
    status=None,
    page=1,
    per_page=DEFAULT_PER_PAGE,
    sort_by=None,
    sort_order="asc",
):
    """Return a paginated, ordered envelope of task dicts for *user_id*.

    Supports optional server-side filtering by *search*, *priority*, and
    *status* (``completed`` / ``pending``).

    Returns::

        {
            "tasks": [...],
            "page": 1,
            "per_page": 20,
            "total": 42,
        }
    """
    # Clamp pagination values
    page = max(1, page)
    per_page = max(1, min(per_page, MAX_PER_PAGE))

    query = Task.query.filter_by(user_id=user_id)

    if search:
        pattern = f"%{search}%"
        query = query.filter(
            db.or_(Task.title.ilike(pattern), Task.description.ilike(pattern))
        )

    if priority and priority in ALLOWED_PRIORITIES:
        query = query.filter_by(priority=priority)

    if status == "completed":
        query = query.filter_by(completed=True)
    elif status == "pending":
        query = query.filter_by(completed=False)

    # Total count before pagination
    total = query.count()

    # Ordering
    order_clauses = _build_order_clause(sort_by, sort_order)
    query = query.order_by(*order_clauses)

    # Paginate
    tasks = query.offset((page - 1) * per_page).limit(per_page).all()

    return {
        "tasks": [t.to_dict() for t in tasks],
        "page": page,
        "per_page": per_page,
        "total": total,
    }


def update_task(user_id, task_id, data):
    """Validate ownership and input, update the task, and return its dict."""
    task = _get_owned_task(user_id, task_id)
    values = _validate_task_input(data, existing_task=task)
    _apply_values(task, values)
    task.updated_at = datetime.now(timezone.utc)
    db.session.commit()
    return task.to_dict()


def delete_task(user_id, task_id):
    """Validate ownership and delete the task."""
    task = _get_owned_task(user_id, task_id)
    db.session.delete(task)
    db.session.commit()
