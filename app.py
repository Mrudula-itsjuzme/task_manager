import logging
import os
import secrets
from datetime import timedelta
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from flask_jwt_extended import JWTManager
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

    # Catch APIError raised inside route handlers and return JSON.
    # (The errorhandler in errors.py handles it, but this ensures the
    #  blueprint-level propagation works smoothly as well.)

    # ── Request logging ───────────────────────────────────────────────
    if not app.testing:
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s  %(levelname)-8s  %(message)s",
        )

    @app.before_request
    def log_request():
        if not app.testing:
            app.logger.info("%s %s", request.method, request.path)

    # ── Security headers ──────────────────────────────────────────────
    @app.after_request
    def add_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    # ── Blueprints ────────────────────────────────────────────────────
    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(task_bp, url_prefix="/tasks")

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
