import json
import logging
import os
import secrets
import uuid
from datetime import timedelta
from pathlib import Path

from flask import Flask, g, jsonify, request, send_from_directory
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_migrate import Migrate
from dotenv import load_dotenv

from errors import APIError, register_error_handlers
from extensions import db
from routes.auth import auth_bp
from routes.task import task_bp

load_dotenv()


def _origins(value):
    if isinstance(value, str):
        return [origin.strip() for origin in value.split(",") if origin.strip()]
    return value or []


# ── Structured JSON log formatter ─────────────────────────────────────
class JSONFormatter(logging.Formatter):
    """Emit each log record as a single JSON line for machine parsing."""

    def format(self, record):
        entry = {
            "time": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "message": record.getMessage(),
            "logger": record.name,
        }
        request_id = getattr(g, "request_id", None) if has_request_context() else None
        if request_id:
            entry["request_id"] = request_id
        if record.exc_info and record.exc_info[0]:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry)


def has_request_context():
    """Check if we're inside a Flask request context."""
    try:
        from flask.globals import request_ctx
        return request_ctx._get_current_object() is not None
    except (RuntimeError, AttributeError):
        return False


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    database_path = Path(app.instance_path) / "tasks.db"

    app.config.from_mapping(
        SQLALCHEMY_DATABASE_URI=os.getenv(
            "DATABASE_URL", f"sqlite:///{database_path.as_posix()}"
        ),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        # A random fallback keeps local development usable without committing a secret.
        # Set JWT_SECRET_KEY in deployed environments so tokens survive restarts.
        JWT_SECRET_KEY=os.getenv("JWT_SECRET_KEY") or secrets.token_hex(32),
        JWT_ACCESS_TOKEN_EXPIRES=timedelta(hours=1),
        JWT_REFRESH_TOKEN_EXPIRES=timedelta(
            days=int(os.getenv("JWT_REFRESH_TOKEN_EXPIRES_DAYS", "30"))
        ),
        CORS_ORIGINS=_origins(os.getenv("CORS_ORIGINS", "")),
    )
    if test_config:
        app.config.update(test_config)
        app.config["CORS_ORIGINS"] = _origins(app.config.get("CORS_ORIGINS"))

    os.makedirs(app.instance_path, exist_ok=True)

    # ── Extensions ────────────────────────────────────────────────────
    db.init_app(app)
    JWTManager(app)
    Migrate(app, db, directory="migrations")

    # ── Rate limiter ──────────────────────────────────────────────────
    storage_uri = os.getenv("RATELIMIT_STORAGE_URI", "memory://")
    limiter = Limiter(
        get_remote_address,
        app=app,
        storage_uri=storage_uri,
        default_limits=[],  # no global limit; we apply per-blueprint
    )
    # Store on app so blueprints can access it
    app.limiter = limiter

    # ── CORS ──────────────────────────────────────────────────────────
    if app.config["CORS_ORIGINS"]:
        CORS(
            app,
            resources={
                r"/auth/*": {"origins": app.config["CORS_ORIGINS"]},
                r"/tasks/*": {"origins": app.config["CORS_ORIGINS"]},
            },
        )

    # ── Error handlers ────────────────────────────────────────────────
    register_error_handlers(app)

    # ── Request ID tracing ────────────────────────────────────────────
    @app.before_request
    def assign_request_id():
        g.request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex

    @app.after_request
    def echo_request_id(response):
        request_id = getattr(g, "request_id", None)
        if request_id:
            response.headers["X-Request-ID"] = request_id
        return response

    # ── Request logging ───────────────────────────────────────────────
    if not app.testing:
        handler = logging.StreamHandler()
        handler.setFormatter(JSONFormatter())
        app.logger.handlers = [handler]
        app.logger.setLevel(logging.INFO)

    @app.before_request
    def log_request():
        if not app.testing:
            app.logger.info(
                "%s %s", request.method, request.path,
            )

    # ── Security headers ──────────────────────────────────────────────
    @app.after_request
    def add_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline'; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; "
            "img-src 'self' data:; "
            "connect-src 'self'"
        )
        return response

    # ── Blueprints ────────────────────────────────────────────────────
    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(task_bp, url_prefix="/tasks")

    # Apply rate limits to auth blueprint
    limiter.limit("5/minute")(auth_bp)

    # ── Top-level routes ──────────────────────────────────────────────
    @app.get("/")
    def home():
        return send_from_directory(app.root_path, "index.html")

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok"})

    @app.cli.command("init-db")
    def init_db():
        """Create database tables for a quick local start."""
        with app.app_context():
            db.create_all()
        print("Database initialized.")

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "0") == "1")
