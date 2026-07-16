"""Centralized error handling for consistent JSON API responses."""

from flask import jsonify


class APIError(Exception):
    """Application-level error that maps directly to an HTTP response."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def register_error_handlers(app):
    """Attach JSON error handlers to the Flask application."""

    @app.errorhandler(APIError)
    def handle_api_error(error):
        return jsonify({"error": error.message, "status": error.status_code}), error.status_code

    @app.errorhandler(400)
    def bad_request(error):
        return jsonify({"error": "Bad request", "status": 400}), 400

    @app.errorhandler(401)
    def unauthorized(error):
        return jsonify({"error": "Authentication required", "status": 401}), 401

    @app.errorhandler(403)
    def forbidden(error):
        return jsonify({"error": "Forbidden", "status": 403}), 403

    @app.errorhandler(404)
    def not_found(error):
        return jsonify({"error": "Resource not found", "status": 404}), 404

    @app.errorhandler(409)
    def conflict(error):
        return jsonify({"error": "Resource conflict", "status": 409}), 409

    @app.errorhandler(422)
    def unprocessable(error):
        return jsonify({"error": "Unprocessable entity", "status": 422}), 422

    @app.errorhandler(500)
    def internal_error(error):
        app.logger.exception("Unhandled server error")
        return jsonify({"error": "Internal server error", "status": 500}), 500
