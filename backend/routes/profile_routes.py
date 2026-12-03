from flask import Blueprint, jsonify, request

from auth import login_required, public_user, validate_name, validate_prefs, current_user
from database import db_cursor

bp = Blueprint("profile", __name__, url_prefix="/api/profile")


@bp.get("")
@login_required
def get_profile():
    return jsonify(user=public_user(request.atlas_user))


@bp.put("")
@login_required
def update_profile():
    body = request.get_json(silent=True) or {}
    user = request.atlas_user
    errors = {}
    name = user["display_name"]
    if "display_name" in body:
        name, err = validate_name(body.get("display_name"))
        if err:
            errors["display_name"] = err
    diet = body.get("diet_pref", user["diet_pref"])
    allergen = body.get("avoid_allergen", user["avoid_allergen"])
    errors.update(validate_prefs(diet, allergen))
    if errors:
        return jsonify(error="Please correct the highlighted fields.", fields=errors), 400
    # Updates the existing row for the signed-in user only (never inserts a duplicate).
    with db_cursor(commit=True, app_user=user["email"]) as cur:
        cur.execute("UPDATE user_account SET display_name = %s, diet_pref = %s, avoid_allergen = %s WHERE user_id = %s",
                    (name, diet, allergen, user["user_id"]))
    return jsonify(user=public_user(current_user()))
