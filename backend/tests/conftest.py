import os

os.environ["TESTING"] = "1"
os.environ.setdefault("JWT_SECRET_KEY", "test-jwt-secret")
os.environ.setdefault("FLASK_SECRET_KEY", "test-flask-secret")
