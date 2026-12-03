"""Validation, bcrypt, session helpers and decorators."""
import hmac
import re
import secrets
from functools import wraps

import bcrypt
from flask import jsonify, request, session

from constants import ALLERGEN_OPTIONS, DIET_OPTIONS
from database import db_cursor

EMAIL_RE = re.compile(r"^[a-z0-9._%+-]+@[a-z0-9.-]+[.][a-z]{2,}$")  # same rule as CHECK chk_user_email
NAME_RE = re.compile(r"^[A-Za-z][A-Za-z .'\-]*$")
BCRYPT_ROUNDS = 12
# Used so an unknown e-mail costs the same time as a wrong password.
_DUMMY_HASH = bcrypt.hashpw(b"dummy-password-1", bcrypt.gensalt(BCRYPT_ROUNDS))

PUBLIC_COLUMNS = "user_id, email, display_name, role, diet_pref, avoid_allergen, last_login_at, created_at"


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode("utf-8"), bcrypt.gensalt(BCRYPT_ROUNDS)).decode("ascii")


def verify_password(pw: str, stored_hash) -> bool:
    try:
        target = stored_hash.encode("ascii") if stored_hash else _DUMMY_HASH
        ok = bcrypt.checkpw(pw.encode("utf-8"), target)
        return ok and bool(stored_hash)
    except ValueError:
        return False


# ------------------------------------------------------------------ validation (layer 2)
def validate_name(v):
    v = (v or "").strip()
    if not 2 <= len(v) <= 40 or not NAME_RE.match(v):
        return None, "Name must be 2-40 characters: letters, spaces and . ' - only."
    return v, None


def validate_email(v):
    v = (v or "").strip().lower()
    if len(v) > 60 or not EMAIL_RE.match(v):
        return None, "Enter a valid e-mail address (maximum 60 characters)."
    return v, None


def validate_password(v):
    v = v or ""
    if len(v) < 8 or len(v.encode("utf-8")) > 72:
        return "Password must be 8-72 characters."
    if not re.search(r"[A-Za-z]", v) or not re.search(r"\d", v):
        return "Password must contain both letters and digits."
    return None


def validate_prefs(diet, allergen):
    errors = {}
    if diet not in DIET_OPTIONS:
        errors["diet_pref"] = "Choose one of: " + ", ".join(DIET_OPTIONS) + "."
    if allergen not in ALLERGEN_OPTIONS:
        errors["avoid_allergen"] = "Choose one of: " + ", ".join(ALLERGEN_OPTIONS) + "."
    return errors


# ------------------------------------------------------------------ session / CSRF
def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def csrf_ok():
    sent = request.headers.get("X-CSRF-Token", "")
    expected = session.get("csrf", "")
    return bool(expected) and hmac.compare_digest(sent, expected)


def start_session(user_id):
    """New session after sign-in (prevents session fixation) and a fresh CSRF token."""
    session.clear()
    session["uid"] = user_id
    session.permanent = True
    return csrf_token()


def current_user():
    uid = session.get("uid")
    if not uid:
        return None
    with db_cursor() as cur:
        cur.execute(f"SELECT {PUBLIC_COLUMNS} FROM user_account WHERE user_id = %s", (uid,))
        return cur.fetchone()


def login_required(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        user = current_user()
        if user is None:
            session.clear()
            return jsonify(error="Please sign in to continue."), 401
        request.atlas_user = user
        return fn(*a, **kw)
    return wrapper


def role_required(*roles):
    def deco(fn):
        @wraps(fn)
        @login_required
        def wrapper(*a, **kw):
            if request.atlas_user["role"] not in roles:
                return jsonify(error="You do not have permission to do that."), 403
            return fn(*a, **kw)
        return wrapper
    return deco


def public_user(row):
    """Only fields that are safe to send to the browser (no hash, no lock internals)."""
    if not row:
        return None
    return {
        "user_id": row["user_id"], "email": row["email"], "display_name": row["display_name"],
        "role": row["role"], "diet_pref": row["diet_pref"], "avoid_allergen": row["avoid_allergen"],
        "created_at": row["created_at"].isoformat() if row.get("created_at") else None,
    }
