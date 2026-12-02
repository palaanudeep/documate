import os
import time
from datetime import timedelta
from flask import Flask, jsonify
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager, decode_token
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

ACCESS_EXPIRES = timedelta(hours=1)

basedir = os.path.abspath(os.path.dirname(__file__))
db = SQLAlchemy()
jwt = JWTManager()


def get_rate_limit_key():
    from flask import request
    auth = request.headers.get("Authorization", "")
    if auth.lower().startswith("bearer "):
        token = auth.split(" ", 1)[1].strip()
        if token:
            try:
                identity = decode_token(token).get("sub")
                if identity:
                    return f"user:{identity}"
            except Exception:
                pass
    return get_remote_address() or "anonymous"


def _default_rate_limit():
    from flask import current_app
    return current_app.config.get("RATELIMIT_DEFAULT", "60 per minute")


def _auth_rate_limit():
    from flask import current_app
    return current_app.config.get("RATELIMIT_AUTH", "10 per minute")


limiter = Limiter(
    key_func=get_rate_limit_key,
    default_limits=[_default_rate_limit],
)


def _is_blank(value):
    return value is None or (isinstance(value, str) and not value.strip())


def _is_testing(app):
    if app.config.get("TESTING"):
        return True
    flag = os.getenv("TESTING", "")
    return flag.lower() in {"1", "true", "yes"}


def _require_secrets(app):
    missing = []
    if _is_blank(os.getenv("OPENAI_API_KEY")):
        missing.append("OPENAI_API_KEY")
    if _is_blank(app.config.get("JWT_SECRET_KEY")):
        missing.append("JWT_SECRET_KEY")
    if missing:
        raise RuntimeError(
            "Missing required configuration: "
            + ", ".join(missing)
            + ". Set them in the environment. See .env.example."
        )


def _database_uri():
    return (
        os.getenv("SQLALCHEMY_DATABASE_URI")
        or os.getenv("DATABASE_URI")
        or (
            f'postgresql://{os.getenv("POSTGRES_USER")}:'
            f'{os.getenv("POSTGRES_PASSWORD")}@localhost/documate'
        )
    )


def register_rate_limit_handler(app):
    @app.errorhandler(429)
    def too_many_requests(exc):
        retry_after = getattr(exc, "retry_after", None)
        if retry_after is None:
            try:
                current = limiter.current_limit
                if current is not None:
                    retry_after = max(int(current.reset_at - time.time()), 1)
            except Exception:
                retry_after = None
        elif hasattr(retry_after, "timestamp"):
            retry_after = max(int(retry_after.timestamp() - time.time()), 1)
        response = jsonify({
            "error": "rate_limit_exceeded",
            "message": "Too many requests",
        })
        response.status_code = 429
        if retry_after is not None:
            response.headers["Retry-After"] = str(int(retry_after))
        return response


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        JWT_SECRET_KEY=os.getenv("JWT_SECRET_KEY"),
        JWT_ACCESS_TOKEN_EXPIRES=ACCESS_EXPIRES,
        SECRET_KEY=os.getenv("FLASK_SECRET_KEY"),
        SQLALCHEMY_DATABASE_URI=_database_uri(),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        DEBUG=True,
        RATELIMIT_DEFAULT=os.getenv("RATELIMIT_DEFAULT", "60 per minute"),
        RATELIMIT_AUTH=os.getenv("RATELIMIT_AUTH", "10 per minute"),
        RATELIMIT_STORAGE_URI=os.getenv("RATELIMIT_STORAGE_URI", "memory://"),
        RATELIMIT_HEADERS_ENABLED=True,
    )
    if test_config:
        app.config.update(test_config)
    if _is_testing(app):
        app.config["TESTING"] = True
    else:
        _require_secrets(app)

    CORS(app) if os.getenv("FLASK_ENV") == "development" else None
    db.init_app(app)
    jwt.init_app(app)
    limiter.init_app(app)
    register_rate_limit_handler(app)

    from app.auth.routes import auth
    from app.main.routes import main
    app.register_blueprint(auth)
    app.register_blueprint(main)

    return app
