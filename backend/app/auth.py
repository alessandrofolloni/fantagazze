from datetime import timedelta
from functools import wraps

import jwt
from flask import current_app, g, jsonify, request

from .models import User, db, utcnow


def make_token(user):
    payload = {"sub": str(user.id), "tv": user.token_version, "exp": utcnow() + timedelta(days=current_app.config["TOKEN_DAYS"])}
    return jwt.encode(payload, current_app.config["SECRET_KEY"], algorithm="HS256")


def _current_user():
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return None
    try:
        payload = jwt.decode(header[7:], current_app.config["SECRET_KEY"], algorithms=["HS256"])
    except jwt.PyJWTError:
        return None
    user = db.session.get(User, int(payload["sub"]))
    # dopo un cambio o un reset della password i vecchi accessi non valgono più
    if user and payload.get("tv", 0) != user.token_version:
        return None
    return user


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = _current_user()
        if not user:
            return jsonify(error="Devi accedere"), 401
        g.user = user
        return fn(*args, **kwargs)

    return wrapper


def admin_required(fn):
    @wraps(fn)
    @login_required
    def wrapper(*args, **kwargs):
        if not g.user.is_admin:
            return jsonify(error="Solo per l'admin"), 403
        return fn(*args, **kwargs)

    return wrapper


def superadmin_required(fn):
    """Solo il proprietario dell'app (email in ADMIN_EMAILS), non gli altri admin."""
    @wraps(fn)
    @login_required
    def wrapper(*args, **kwargs):
        if not g.user.is_superadmin:
            return jsonify(error="Solo il proprietario dell'app può farlo"), 403
        return fn(*args, **kwargs)

    return wrapper


def scorer_required(fn):
    @wraps(fn)
    @login_required
    def wrapper(*args, **kwargs):
        if not (g.user.is_admin or g.user.is_scorer):
            return jsonify(error="Non sei abilitato allo scout"), 403
        return fn(*args, **kwargs)

    return wrapper
