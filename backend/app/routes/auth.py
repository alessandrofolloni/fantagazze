import re

from flask import Blueprint, current_app, g, jsonify, request

from .. import ledger, security
from ..auth import login_required, make_token
from ..models import User, db

bp = Blueprint("auth", __name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@bp.post("/prova")
def prova_login():
    """Modalità prova: entra direttamente come admin, senza password."""
    if not current_app.config.get("PROVA"):
        return jsonify(error="Non disponibile"), 404
    from ..prova import prova_user

    user = prova_user()
    return jsonify(token=make_token(user), user=user.to_dict())


def _invite_ok(code):
    invite = current_app.config["INVITE_CODE"]
    # maiuscole e spazi non contano: "gazze bulls 27" vale come "GAZZEBULLS27"
    return not invite or "".join((code or "").split()).upper() == "".join(invite.split()).upper()


@bp.post("/check-invite")
def check_invite():
    if security.too_many("invite"):
        return security.blocked_response()
    """Prima di registrarsi: il codice è giusto? Se sì la pagina chiede conferma, perché la squadra non si cambia."""
    code = (request.get_json(silent=True) or {}).get("invite_code")
    if not _invite_ok(code):
        return jsonify(error="Codice squadra non valido"), 400
    return jsonify(ok=True, team_name=current_app.config["TEAM_NAME"])


@bp.post("/register")
def register():
    if security.too_many("register"):
        return security.blocked_response()
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    name = (data.get("name") or "").strip()
    password = data.get("password") or ""

    if not _invite_ok(data.get("invite_code")):
        return jsonify(error="Codice squadra non valido"), 400
    if not EMAIL_RE.match(email):
        return jsonify(error="Email non valida"), 400
    if not 2 <= len(name) <= 40:
        return jsonify(error="Il nome deve avere tra 2 e 40 caratteri"), 400
    if len(password) < 8:
        return jsonify(error="La password deve avere almeno 8 caratteri"), 400
    if User.query.filter_by(email=email).first():
        return jsonify(error="Email già registrata"), 409

    user = User(email=email, name=name, is_admin=email in current_app.config["ADMIN_EMAILS"])
    user.set_password(password)
    db.session.add(user)
    db.session.flush()
    ledger.move(user, current_app.config["STARTING_POINTS"], "start", "Punti di partenza")
    db.session.commit()
    return jsonify(token=make_token(user), user=user.to_dict()), 201


@bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    if security.too_many("login", (data.get("email") or "").strip().lower()):
        return security.blocked_response()
    user = User.query.filter_by(email=(data.get("email") or "").strip().lower()).first()
    if not user or not user.check_password(data.get("password") or ""):
        return jsonify(error="Email o password errati"), 401
    return jsonify(token=make_token(user), user=user.to_dict())


@bp.post("/password")
@login_required
def change_password():
    if security.too_many("login", f"pw:{g.user.id}"):
        return security.blocked_response()
    data = request.get_json(silent=True) or {}
    if not g.user.check_password(data.get("current") or ""):
        return jsonify(error="Password attuale errata"), 400
    if len(data.get("new") or "") < 8:
        return jsonify(error="La nuova password deve avere almeno 8 caratteri"), 400
    g.user.set_password(data["new"])
    db.session.commit()
    return jsonify(ok=True)
