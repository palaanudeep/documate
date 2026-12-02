from flask import Blueprint, jsonify, request
from app import db, jwt, limiter, _auth_rate_limit
from app.models import User
from flask_jwt_extended import create_access_token, jwt_required, current_user

auth = Blueprint("auth", __name__)


@jwt.user_identity_loader
def user_identity_lookup(user):
    if isinstance(user, str):
        return user
    return user.email

@jwt.user_lookup_loader
def user_lookup_callback(_jwt_header, jwt_data):
    identity = jwt_data["sub"]
    return User.query.filter_by(email=identity).one_or_none()

@auth.route("/api/register", methods=["POST"])
@limiter.limit(_auth_rate_limit)
def register():
    try:
        if current_user:
            return jsonify({'message': f'{current_user.email} already logged in'}), 401
        data = request.get_json()
        email = data.get('email', '')
        password = data.get('password', '')
        user = User(email, password)
        db.session.add(user)
        db.session.commit()
        return jsonify({'message': 'registered successfully'})
    except Exception as e:
        return jsonify({'message': 'Server Error'}), 500


@auth.route("/api/login", methods=["POST"])
@limiter.limit(_auth_rate_limit)
def login():
    if current_user:
        return jsonify({'message': f'{current_user.email} already logged in'}), 401
    data = request.get_json()
    email = data.get('email', '')
    password = data.get('password', '')
    user = User.query.filter_by(email=email).one_or_none()
    if not user or not user.check_password(password):
        return jsonify({'message': 'Bad credentials'}), 401
    access_token = create_access_token(identity=user)
    return jsonify({'email': user.email, 'access_token': access_token, 'message': 'Logged in successfully'})


@auth.route("/api/logout")
@jwt_required()
def logout():
    if current_user:
        return jsonify({'message': f'{current_user.email} Logged out successfully'})

