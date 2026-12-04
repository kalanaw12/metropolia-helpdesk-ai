"""Security headers, rate limits and error pages."""

from flask import jsonify, render_template, request
from flask_wtf.csrf import CSRFError
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
    "font-src 'self'; connect-src 'self'; form-action 'self'; frame-ancestors 'none'; "
    "base-uri 'none'; object-src 'none'"
)
# The API docs page loads Swagger UI from jsDelivr; Swagger UI sets inline styles.
DOCS_CSP = (
    "default-src 'self'; script-src 'self' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; img-src 'self' data:; "
    "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'"
)

ERROR_TEXT = {
    404: ("err_404", "err_404_text"),
    429: ("err_429", "err_429_text"),
}


def init_security(app):
    if app.config.get("TRUST_PROXY"):
        # Behind one reverse proxy (Docker / nginx): take the client IP and scheme from it.
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

    @app.after_request
    def security_headers(response):
        docs = request.path.startswith("/api/v1/docs")
        response.headers.setdefault("Content-Security-Policy", DOCS_CSP if docs else CSP)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        if app.config.get("SESSION_COOKIE_SECURE"):
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
        return response

    @app.errorhandler(HTTPException)
    def http_error(exc):
        if isinstance(exc, CSRFError):
            exc.description = "The form expired or was not sent from this site. Reload the page and try again."
        if request.path.startswith("/api/"):
            body = {"code": exc.code, "status": exc.name, "message": exc.description}
            data = getattr(exc, "data", None)  # validation errors from flask-smorest
            if isinstance(data, dict) and "messages" in data:
                body["errors"] = data["messages"]
            return jsonify(body), exc.code
        from .i18n import t

        heading, text = ERROR_TEXT.get(exc.code, ("err_400", "err_400_text"))
        if exc.code >= 500:
            return render_template("error.html", heading=exc.name, text=""), exc.code
        return render_template("error.html", heading=t(heading), text=t(text)), exc.code
