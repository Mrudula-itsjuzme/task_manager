"""Centralized error handling for consistent JSON API responses."""

from flask import g, jsonify


class APIError(Exception):
    """Application-level error that maps directly to an HTTP response."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _error_body(message, status_code):
    """Build a standard error dict, attaching the request ID when available."""
    body = {"error": message, "status": status_code}
    request_id = getattr(g, "request_id", None)
    if request_id:
        body["request_id"] = request_id
    return body


def register_error_handlers(app):
    """Attach JSON error handlers to the Flask application."""

    @app.errorhandler(APIError)
    def handle_api_error(error):
        return jsonify(_error_body(error.message, error.status_code)), error.status_code

    @app.errorhandler(400)
    def bad_request(error):
        return jsonify(_error_body("Bad request", 400)), 400

    @app.errorhandler(401)
    def unauthorized(error):
        return jsonify(_error_body("Authentication required", 401)), 401

    @app.errorhandler(403)
    def forbidden(error):
        return jsonify(_error_body("Forbidden", 403)), 403

    @app.errorhandler(404)
    def not_found(error):
        return jsonify(_error_body("Resource not found", 404)), 404

    @app.errorhandler(409)
    def conflict(error):
        return jsonify(_error_body("Resource conflict", 409)), 409

    @app.errorhandler(422)
    def unprocessable(error):
        return jsonify(_error_body("Unprocessable entity", 422)), 422

    @app.errorhandler(429)
    def rate_limited(error):
        return jsonify(_error_body("Too many requests — please slow down", 429)), 429

    @app.errorhandler(500)
    def internal_error(error):
        app.logger.exception("Unhandled server error")
        return jsonify(_error_body("Internal server error", 500)), 500

    # Catch-all for unexpected exceptions that bypass the 500 handler.
    @app.errorhandler(Exception)
    def handle_unexpected(error):
        app.logger.exception("Unexpected exception: %s", error)
        return jsonify(_error_body("Internal server error", 500)), 500
