from datetime import datetime, timezone

from dateutil import parser as dateutil_parser

from extensions import db


class Task(db.Model):
    """A user-owned task with priority, due date, and completion status."""

    __table_args__ = (
        db.CheckConstraint(
            "priority IN ('low', 'medium', 'high')",
            name="ck_task_priority_values",
        ),
        db.Index("ix_task_user_completed", "user_id", "completed"),
    )

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, default="")
    priority = db.Column(db.String(10), nullable=False, default="medium")
    due_date = db.Column(db.DateTime)
    completed = db.Column(db.Boolean, default=False, nullable=False)
    user_id = db.Column(
        db.Integer, db.ForeignKey("user.id"), nullable=False, index=True
    )
    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationship
    user = db.relationship("User", backref=db.backref("tasks", lazy=True))

    def __repr__(self):
        return f"<Task {self.id}: {self.title!r}>"

    # ── Due-date helpers ──────────────────────────────────────────────

    def set_due_date(self, date_str):
        """Parse and store an ISO date or datetime, or clear the due date."""
        if date_str in (None, ""):
            self.due_date = None
            return

        if not isinstance(date_str, str):
            raise ValueError("Due date must be an ISO date or datetime")

        try:
            self.due_date = dateutil_parser.parse(date_str)
        except (ValueError, TypeError, OverflowError) as error:
            raise ValueError("Due date must be an ISO date or datetime") from error

    def get_due_date_str(self, fmt="%Y-%m-%d"):
        """Return the due date as a formatted string, or ``None``."""
        return self.due_date.strftime(fmt) if self.due_date else None

    # ── Serialisation ─────────────────────────────────────────────────

    def to_dict(self):
        """Convert to a JSON-safe dictionary."""
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "priority": self.priority,
            "due_date": self.get_due_date_str() if self.due_date else None,
            "completed": self.completed,
            "created_at": (
                self.created_at.isoformat() if self.created_at else None
            ),
            "updated_at": (
                self.updated_at.isoformat() if self.updated_at else None
            ),
        }
