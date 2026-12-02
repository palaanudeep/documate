import pytest
from flask import Flask, jsonify
from flask_jwt_extended import create_access_token, jwt_required

from app import get_rate_limit_key, jwt, limiter, register_rate_limit_handler


def _make_app(default_limit="3 per minute", auth_limit="2 per minute"):
    application = Flask(__name__)
    application.config.update(
        TESTING=True,
        JWT_SECRET_KEY="test-jwt-secret-key-32-bytes-min",
        RATELIMIT_DEFAULT=default_limit,
        RATELIMIT_AUTH=auth_limit,
        RATELIMIT_STORAGE_URI="memory://",
        RATELIMIT_HEADERS_ENABLED=True,
        RATELIMIT_ENABLED=True,
    )
    jwt.init_app(application)
    limiter.init_app(application)
    register_rate_limit_handler(application)

    @application.route("/api/ping", methods=["POST"])
    def ping():
        return jsonify({"ok": True})

    @application.route("/api/login", methods=["POST"])
    @limiter.limit(lambda: application.config["RATELIMIT_AUTH"])
    def login():
        return jsonify({"message": "ok"})

    @application.route("/api/protected", methods=["POST"])
    @jwt_required()
    def protected():
        return jsonify({"ok": True})

    return application


@pytest.fixture(scope="module")
def app():
    application = _make_app()
    yield application
    try:
        limiter.reset()
    except Exception:
        pass


@pytest.fixture
def client(app):
    try:
        limiter.reset()
    except Exception:
        pass
    return app.test_client()


def _headers(app, email):
    with app.app_context():
        token = create_access_token(identity=email)
    return {"Authorization": f"Bearer {token}"}


def test_authenticated_user_gets_429_after_n_calls(app, client):
    headers = _headers(app, "ada@example.com")
    for _ in range(3):
        response = client.post("/api/ping", headers=headers)
        assert response.status_code == 200

    blocked = client.post("/api/ping", headers=headers)
    assert blocked.status_code == 429
    assert blocked.is_json
    body = blocked.get_json()
    assert body["error"] == "rate_limit_exceeded"
    assert "Retry-After" in blocked.headers
    assert int(blocked.headers["Retry-After"]) >= 1


def test_rate_limit_is_per_user_not_shared(app, client):
    headers_a = _headers(app, "ada@example.com")
    headers_b = _headers(app, "bob@example.com")

    for _ in range(3):
        assert client.post("/api/ping", headers=headers_a).status_code == 200

    assert client.post("/api/ping", headers=headers_a).status_code == 429
    assert client.post("/api/ping", headers=headers_b).status_code == 200


def test_rate_limit_key_uses_jwt_identity(app):
    with app.test_request_context("/api/ping", headers=_headers(app, "ada@example.com")):
        assert get_rate_limit_key() == "user:ada@example.com"


def test_rate_limit_key_falls_back_to_ip(app):
    with app.test_request_context("/api/login", environ_base={"REMOTE_ADDR": "203.0.113.10"}):
        assert get_rate_limit_key() == "203.0.113.10"


def test_unauthenticated_route_is_limited_by_ip(app, client):
    for _ in range(2):
        response = client.post("/api/login", json={"email": "x@y.com", "password": "nope"})
        assert response.status_code == 200

    blocked = client.post("/api/login", json={"email": "x@y.com", "password": "nope"})
    assert blocked.status_code == 429
    assert blocked.get_json()["error"] == "rate_limit_exceeded"
    assert "Retry-After" in blocked.headers
