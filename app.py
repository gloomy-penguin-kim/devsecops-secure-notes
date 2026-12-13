
import os
from datetime import datetime, timedelta, timezone
from sqlalchemy.exc import OperationalError, SQLAlchemyError, IntegrityError
from secrets import token_hex

import sqlite3 


from dotenv import load_dotenv
from flask import Flask, jsonify, request
from flask_jwt_extended import (
    JWTManager,
    create_access_token,
    jwt_required, 
    get_jwt_identity,
    get_jwt
)

from werkzeug.exceptions import HTTPException
from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)
from models import db, User, Note, RevokedToken
from security_events import emit_security_event

from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

limiter = Limiter(get_remote_address)
 
DUMMY_PASSWORD_HASH = generate_password_hash(
    token_hex(32)
)

load_dotenv()  



def is_duplicate_username(error: IntegrityError) -> bool:
    original = error.orig

    # PostgreSQL / psycopg
    if getattr(original, "sqlstate", None) == "23505":
        diagnostic = getattr(original, "diag", None)

        return (
            getattr(diagnostic, "table_name", None)
            == "users"
            and getattr(diagnostic, "constraint_name", None)
            == "users_username_key"
        )

    # SQLite
    if isinstance(original, sqlite3.IntegrityError):
        return (
            getattr(original, "sqlite_errorcode", None)
            == sqlite3.SQLITE_CONSTRAINT_UNIQUE
            and str(original)
            == "UNIQUE constraint failed: users.username"
        )

    return False


def create_app(test_config=None): 
    environment = os.getenv("APP_ENV", "production")

    if environment not in {"development", "testing", "production"}:
        raise ValueError(f"Unknown APP_ENV: {environment}")

    app = Flask(__name__) 

    app.config.update(
        APP_ENV=environment,
        SQLALCHEMY_DATABASE_URI=os.getenv(
            "DATABASE_URL",
            "sqlite:////tmp/securenotes-dev.db"
            if environment == "development"
            else None
        ),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        JWT_SECRET_KEY=os.getenv("JWT_SECRET_KEY"),
        JWT_ACCESS_TOKEN_EXPIRES=timedelta(minutes=30),
        MAX_CONTENT_LENGTH=64 * 1024, 
        RATELIMIT_STORAGE_URI=os.getenv("RATELIMIT_STORAGE_URI"),
        SQLALCHEMY_ENGINE_OPTIONS={
            "pool_pre_ping": True,
            "pool_recycle": 300,
            "hide_parameters": True
        },
    )

    if test_config:
        app.config.update(test_config)

    if not app.config["SQLALCHEMY_DATABASE_URI"]:
        raise RuntimeError("DATABASE_URL is required") 
        
    if app.config["TESTING"] or app.config["APP_ENV"] == "testing":
        app.config["RATELIMIT_STORAGE_URI"] = "memory://"

    jwt_secret = app.config["JWT_SECRET_KEY"]

    if not jwt_secret:
        raise RuntimeError("JWT_SECRET_KEY is required")

    if (
        not isinstance(jwt_secret, str)
        or not jwt_secret.strip()
        or len(jwt_secret.encode("utf-8")) < 32
    ):
        raise RuntimeError(
            "JWT_SECRET_KEY must contain at least 32 bytes"
        )        
    

    limiter.init_app(app)
    db.init_app(app)
    jwt = JWTManager(app)


    @jwt.unauthorized_loader
    def missing_token_callback(reason):
        return jsonify(
            error="authentication_required",
            message="A valid authentication token is required."
        ), 401


    @jwt.invalid_token_loader
    def invalid_token_callback(reason):
        return jsonify(
            error="invalid_token",
            message="The authentication token is invalid."
        ), 422


    @jwt.expired_token_loader
    def expired_token_callback(jwt_header, jwt_payload): 
        return jsonify(
            error="token_expired",
            message=f"The access token has expired."
        ), 401


    @jwt.revoked_token_loader
    def revoked_token_callback(jwt_header, jwt_payload):
        return jsonify(
            error="token_revoked",
            message="The authentication token has been revoked."
        ), 401 
    
    @app.errorhandler(429)
    def handle_rate_limit(error):
        emit_security_event(
            "rate_limit.exceeded",
            "request_limit"
        )

        return jsonify(
            error="rate_limit_exceeded",
            message="Too many requests. Please try again later."
        ), 429

    @jwt.token_in_blocklist_loader
    def is_token_revoked(jwt_header, jwt_payload):
        jti = jwt_payload["jti"]

        return db.session.get(
            RevokedToken, jti
        ) is not None

    @app.after_request
    def add_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        response.headers["Cache-Control"] = "no-store"
        return response

    # Database operational failures
    @app.errorhandler(OperationalError)
    def handle_database_unavailable(error):
        db.session.rollback()
        app.logger.exception("Database operational failure")

        emit_security_event(
            "database.operation_failed",
            "database_unavailable"
        ) 
        return jsonify(
            error="Service Unavailable",
            message="The database is temporarily unavailable. "
                    "Please try again later."
        ), 503

    # Other database errors
    @app.errorhandler(SQLAlchemyError)
    def handle_database_error(error):
        db.session.rollback()
        app.logger.exception("Database error")
        emit_security_event(
            "database.operation_failed",
            "database_error"
        )
        return jsonify(
            error="Internal Server Error",
            message="A database operation could not be completed."
        ), 500 

    # HTTP errors: 400, 404, 405, 422, 429, etc.
    @app.errorhandler(HTTPException)
    def handle_http_error(error):
        return jsonify(
            error=error.name,
            message=error.description
        ), error.code

    # Any other unexpected application error
    @app.errorhandler(Exception)
    def handle_unexpected_error(error):
        app.logger.exception("Unhandled application error")

        return jsonify(
            error="Internal Server Error",
            message="An unexpected server error occurred."
        ), 500

    @app.get("/health")
    def health():
        return jsonify(status="healthy")

    @app.post("/register")
    @limiter.limit("20 per hour") 
    def register():
        data = request.get_json(silent=True)

        if not isinstance(data, dict):
            return jsonify(error="Invalid JSON"), 400

        username = data.get("username")
        password = data.get("password")

        if not isinstance(username, str):
            return jsonify(error="Invalid username"), 400

        if not isinstance(password, str):
            return jsonify(error="Invalid password"), 400

        username = username.strip()

        if not 3 <= len(username) <= 80:
            return jsonify(error="Invalid username length"), 400

        if not 12 <= len(password) <= 128:
            return jsonify(error="Invalid password length"), 400

        if not (
            3 <= len(username) <= 80
            and 12 <= len(password) <= 128
        ):
            emit_security_event(
                "auth.login_failed",
                "invalid_request"
            )
            return jsonify(error="Invalid credentials"), 401
        
        user = User(
            username=username,
            password_hash=generate_password_hash(password)
        )

        try:
            db.session.add(user)
            db.session.commit()

        except IntegrityError as error:
            db.session.rollback()

            if is_duplicate_username(error):
                return jsonify(
                    error="Username unavailable"
                ), 409

            raise

        return jsonify(id=user.id), 201 
    

    @app.post("/login")
    @limiter.limit("5 per minute")
    def login():
        data = request.get_json(silent=True)

        if not isinstance(data, dict):
            return jsonify(error="Invalid JSON"), 400

        username = data.get("username")
        password = data.get("password")
        
        if not (
            isinstance(username, str)
            and isinstance(password, str)
            and 3 <= len(username) <= 80
            and 12 <= len(password) <= 128
        ):
            emit_security_event(
                "auth.login_failed",
                "invalid_request"
            )
            return jsonify(error="Invalid credentials"), 401
        
        user = User.query.filter_by(
            username=username
        ).first()

        password_hash = (
            user.password_hash
            if user is not None
            else DUMMY_PASSWORD_HASH
        )

        password_valid = check_password_hash(
            password_hash, password
        )

        if user is None or not password_valid:
            emit_security_event(
                "auth.login_failed",
                "invalid_credentials"
            ) 
            return jsonify(error="Invalid credentials"), 401 

        token = create_access_token(identity=str(user.id)) 

        emit_security_event(
            "auth.login_success",
            "credentials_verified"
        )

        return jsonify(access_token=token) 
    

    @app.get("/notes")
    @jwt_required()
    def get_notes():
        user_id = int(get_jwt_identity())

        notes = Note.query.filter_by(
            user_id=user_id
        ).all()

        return jsonify([note.to_dict() for note in notes])


    @app.post("/notes")
    @jwt_required()
    @limiter.limit("30 per minute")
    def create_note():
        data = request.get_json(silent=True)

        if not isinstance(data, dict):
            return jsonify(error="Invalid JSON"), 400

        content = data.get("content")

        if not isinstance(content, str) or \
                not 1 <= len(content.strip()) <= 5000:
            return jsonify(error="Invalid content"), 400

        note = Note(
            user_id=int(get_jwt_identity()),
            content=content.strip()
        )

        db.session.add(note)
        db.session.commit()

        return jsonify(note.to_dict()), 201


    @app.put("/notes/<int:note_id>")
    @jwt_required()
    def update_note(note_id):
        note = Note.query.filter_by(
            id=note_id,
            user_id=int(get_jwt_identity())
        ).first()

        if note is None:
            emit_security_event(
                "authz.note_denied",
                "resource_unavailable"
            )

            return jsonify(
                error="Not Found",
                message="Note unavailable."
            ), 404

        data = request.get_json(silent=True)

        if not isinstance(data, dict):
            return jsonify(error="Invalid JSON"), 400

        content = data.get("content")

        if not isinstance(content, str) or \
                not 1 <= len(content.strip()) <= 5000:
            return jsonify(error="Invalid content"), 400

        note.content = content.strip()
        db.session.commit()

        return jsonify(note.to_dict())
    

    @app.delete("/notes/<int:note_id>")
    @jwt_required()
    def delete_note(note_id):
        note = Note.query.filter_by(
            id=note_id,
            user_id=int(get_jwt_identity())
        ).first()

        if note is None:
            emit_security_event(
                "authz.note_denied",
                "resource_unavailable"
            )

            return jsonify(
                error="Not Found",
                message="Note unavailable."
            ), 404

        db.session.delete(note)
        db.session.commit()

        return "", 204
    
    @app.delete("/logout")
    @jwt_required()
    def logout():
        token = get_jwt()

        revoked_token = RevokedToken(
            jti=token["jti"],
            expires_at=datetime.fromtimestamp(
                token["exp"],
                tz=timezone.utc
            )
        )

        db.session.add(revoked_token)
        db.session.commit()

        emit_security_event(
            "auth.logout",
            "token_revoked"
        )

        return jsonify(message="Logged out"), 200 
 

    @app.cli.command("init-db")
    def init_db():
        db.create_all()
        print("Database initialized")

    return app