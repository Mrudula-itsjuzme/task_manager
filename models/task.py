from extensions import db
from datetime import datetime
from dateutil import parser  # Add this import for flexible date parsing

class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text)
    priority = db.Column(db.String(10), nullable=False)
    due_date = db.Column(db.DateTime)  # DateTime for proper date handling
    completed = db.Column(db.Boolean, default=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Define the relationship to the User model
    user = db.relationship('User', backref=db.backref('tasks', lazy=True))

    def __repr__(self):
        return f'<Task {self.title}>'

    def set_due_date(self, date_str):
        """Parse and store an ISO date or datetime, or clear the due date."""
        if date_str in (None, ''):
            self.due_date = None
            return

        if not isinstance(date_str, str):
            raise ValueError('Due date must be an ISO date or datetime')

        try:
            self.due_date = parser.parse(date_str)
        except (ValueError, TypeError, OverflowError) as error:
            raise ValueError('Due date must be an ISO date or datetime') from error

    def get_due_date_str(self, format="%Y-%m-%d"):
        """Utility method to get due date as string with configurable format"""
        return self.due_date.strftime(format) if self.due_date else None
            
    def to_dict(self):
        """Convert Task object to dictionary for JSON serialization"""
        return {
            'id': self.id,
            'title': self.title,
            'description': self.description,
            'priority': self.priority,
            'due_date': self.get_due_date_str() if self.due_date else None,
            'completed': self.completed,
            'created_at': self.created_at.strftime("%Y-%m-%d %H:%M:%S") if self.created_at else None,
            'updated_at': self.updated_at.strftime("%Y-%m-%d %H:%M:%S") if self.updated_at else None
        }
