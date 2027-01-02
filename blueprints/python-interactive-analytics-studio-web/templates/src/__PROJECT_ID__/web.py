"""Create the Flask app with local HTTP protections and actionable errors."""

from hmac import compare_digest
import logging
from logging.handlers import RotatingFileHandler
from secrets import token_hex
import sqlite3

from flask import Flask, Response, abort, render_template, request, session
from sqlalchemy.exc import OperationalError
from werkzeug.exceptions import HTTPException, SecurityError

from . import config
from .config import Settings
from .infrastructure.sqlite_repository import SQLiteRepository
from .routes import analytics_routes
from .theme import load_theme

MESSAGES = {
    400: ("Invalid request", "Reload the page and review the submitted values."),
    404: ("Page or record unavailable", "The record may be outside the current filters."),
    405: ("Action unavailable", "Use the controls in the studio."),
    413: ("Upload too large", "Use a CSV of at most 4 MiB and 20,000 observations."),
    503: ("Database busy", "Wait a moment and try again."),
    500: ("Something went wrong", "Check the local application log for details."),
}


def _log_to_disk(app: Flask, settings: Settings) -> None:
    handler = RotatingFileHandler(settings.data_dir / "application.log", maxBytes=512_000,
                                  backupCount=2, encoding="utf-8", delay=True)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    app.logger.addHandler(handler)
    app.logger.setLevel(logging.INFO)


def create_app(settings: Settings | None = None, *, log_to_disk: bool = True) -> Flask:
    """Initialize the project's database and configure the loopback application."""
    settings = settings or Settings.load()
    repository = SQLiteRepository(settings.data_dir, database=settings.database)
    repository.initialize()
    app = Flask(__name__)
    app.config.update(
        DEBUG=False, SECRET_KEY=token_hex(32), TRUSTED_HOSTS=list(settings.trusted_hosts),
        SESSION_COOKIE_NAME=f"{config.IDENTIFIER}_session", SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Strict", SESSION_COOKIE_SECURE=settings.secure_cookie,
        MAX_CONTENT_LENGTH=5 * 1024 * 1024, MAX_FORM_MEMORY_SIZE=64 * 1024, MAX_FORM_PARTS=8,
        PROPAGATE_EXCEPTIONS=False,
    )
    bundle, palette_css = load_theme()
    app.jinja_env.globals.update(app_name=config.NAME, csrf_token=_csrf_token, palette_bundle=bundle,
                                 app_identifier=config.IDENTIFIER, number=_number)

    @app.get("/palette.css")
    def palette_styles() -> Response:
        return Response(palette_css, mimetype="text/css")

    if log_to_disk:
        _log_to_disk(app, settings)
    app.register_blueprint(analytics_routes(repository))

    @app.before_request
    def verify_submission() -> None:
        if request.routing_exception is not None or request.method in {"GET", "HEAD", "OPTIONS"}:
            return
        expected = session.get("csrf")
        supplied = request.form.get("csrf", "")
        if not expected or not supplied.isascii() or not compare_digest(expected, supplied):
            abort(400)

    @app.after_request
    def protect(response: Response) -> Response:
        response.headers.update({
            "Content-Security-Policy": "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
            "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY",
            "Referrer-Policy": "no-referrer", "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
            "Cache-Control": "no-store",
        })
        return response

    def error_page(status: int, response: Response | None = None) -> Response:
        title, message = MESSAGES.get(status, ("Request could not be completed", "Open the studio to continue."))
        if response is None:
            response = app.response_class(status=status)
        response.set_data(render_template("error.html", title=title, message=message))
        response.content_type = "text/html; charset=utf-8"
        return response

    @app.errorhandler(HTTPException)
    def http_error(error: HTTPException) -> Response:
        return error_page(error.code or 500, error.get_response())

    @app.errorhandler(SecurityError)
    def invalid_host(_error: SecurityError) -> Response:
        return Response("Invalid request.\n", status=400, mimetype="text/plain")

    @app.errorhandler(OperationalError)
    def storage_error(error: OperationalError) -> Response:
        # SQLAlchemy exception text can include query parameters from an uploaded file.
        code = getattr(error.orig, "sqlite_errorcode", 0) or 0
        app.logger.error("SQLite operation failed (code %s)", code)
        return error_page(503 if code & 0xFF in {sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED} else 500)

    return app


def _csrf_token() -> str:
    """Return the token for the current signed browser session."""
    if "csrf" not in session:
        session["csrf"] = token_hex(32)
    return session["csrf"]


def _number(value: object) -> str:
    """Format table values and distinguish unavailable values from zero."""
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:,.2f}".rstrip("0").rstrip(".")
    if isinstance(value, int):
        return f"{value:,}"
    return str(value)
