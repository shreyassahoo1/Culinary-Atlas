from flask import Blueprint, jsonify, request, session
from mysql.connector import errors as mysql_errors

from auth import (csrf_token, current_user, hash_password, public_user, start_session, validate_email,
                  validate_name, validate_password, validate_prefs, verify_password)
from database import db_cursor

bp = Blueprint("auth", __name__, url_prefix="/api/auth")

LOCK_MINUTES = 15
MAX_FAILED = 5
BAD_LOGIN = "Incorrect e-mail or password."  # same text for unknown e-mail and wrong password


@bp.get("/csrf")
def get_csrf():
    return jsonify(csrf_token=csrf_token())


@bp.get("/me")
def me():
    user = current_user()
    if not user:
        return jsonify(user=None, csrf_token=csrf_token())
    return jsonify(user=public_user(user), csrf_token=csrf_token())


@bp.post("/register")
def register():
    body = request.get_json(silent=True) or {}
    errors = {}
    name, err = validate_name(body.get("display_name"))
    if err:
        errors["display_name"] = err
    email, err = validate_email(body.get("email"))
    if err:
        errors["email"] = err
    password = body.get("password") or ""
    err = validate_password(password)
    if err:
        errors["password"] = err
    elif password != (body.get("confirm_password") or ""):
        errors["confirm_password"] = "Passwords do not match."
    diet, allergen = body.get("diet_pref"), body.get("avoid_allergen")
    errors.update(validate_prefs(diet, allergen))
    if body.get("consent") is not True:
        errors["consent"] = "Please accept the privacy consent to create an account."
    if errors:
        return jsonify(error="Please correct the highlighted fields.", fields=errors), 400

    try:
        with db_cursor(commit=True, app_user=email) as cur:
            cur.execute(
                "INSERT INTO user_account (email, password_hash, display_name, role, diet_pref, avoid_allergen) "
                "VALUES (%s, %s, %s, 'member', %s, %s)",
                (email, hash_password(password), name, diet, allergen))
            uid = cur.lastrowid
            cur.execute("UPDATE user_account SET last_login_at = NOW() WHERE user_id = %s", (uid,))
    except mysql_errors.IntegrityError as exc:
        if exc.errno == 1062:
            return jsonify(error="This e-mail is already registered. Please sign in.",
                           fields={"email": "This e-mail is already registered. Please sign in."}), 409
        raise
    token = start_session(uid)
    return jsonify(user=public_user(current_user()), csrf_token=token), 201


@bp.post("/login")
def login():
    body = request.get_json(silent=True) or {}
    email = (body.get("email") or "").strip().lower()
    password = body.get("password") or ""
    if not email or not password:
        return jsonify(error="Enter your e-mail and password."), 400

    with db_cursor(commit=True, app_user=email) as cur:
        cur.execute(
            "SELECT user_id, password_hash, locked_until, "
            "(locked_until IS NOT NULL AND locked_until > NOW()) AS is_locked, "
            "GREATEST(CEIL(TIMESTAMPDIFF(SECOND, NOW(), locked_until) / 60), 1) AS minutes_left "
            "FROM user_account WHERE email = %s", (email,))
        row = cur.fetchone()

        if row is None:
            verify_password(password, None)  # equalise timing
            return jsonify(error=BAD_LOGIN), 401

        if row["is_locked"]:
            return jsonify(error=f"This account is temporarily locked after too many failed attempts. "
                                 f"Try again in about {int(row['minutes_left'])} minute(s)."), 423

        if row["locked_until"] is not None:  # an earlier lock has expired: start counting afresh
            cur.execute("UPDATE user_account SET failed_logins = 0, locked_until = NULL WHERE user_id = %s",
                        (row["user_id"],))

        if verify_password(password, row["password_hash"]):
            cur.execute("UPDATE user_account SET failed_logins = 0, locked_until = NULL, last_login_at = NOW() "
                        "WHERE user_id = %s", (row["user_id"],))
            ok_uid = row["user_id"]
        else:
            # NOTE: locked_until must be assigned BEFORE failed_logins. MySQL evaluates single-table UPDATE
            # assignments left to right, so the other order would lock one attempt too early.
            cur.execute(
                "UPDATE user_account SET "
                "locked_until = CASE WHEN failed_logins + 1 >= %s THEN NOW() + INTERVAL %s MINUTE ELSE locked_until END, "
                "failed_logins = failed_logins + 1 WHERE user_id = %s",
                (MAX_FAILED, LOCK_MINUTES, row["user_id"]))
            cur.execute("SELECT (locked_until IS NOT NULL AND locked_until > NOW()) AS is_locked "
                        "FROM user_account WHERE user_id = %s", (row["user_id"],))
            if cur.fetchone()["is_locked"]:
                return jsonify(error=f"Too many failed attempts. This account is locked for {LOCK_MINUTES} minutes."), 423
            return jsonify(error=BAD_LOGIN), 401
        ok_uid = row["user_id"]

    token = start_session(ok_uid)
    return jsonify(user=public_user(current_user()), csrf_token=token)


@bp.post("/logout")
def logout():
    session.clear()
    return jsonify(ok=True, csrf_token=csrf_token())
