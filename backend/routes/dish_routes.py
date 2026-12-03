from decimal import Decimal

from flask import Blueprint, jsonify, request

from auth import login_required
from constants import DIET_OPTIONS, MISSING
from database import db_cursor
from filtering import allergen_check, list_dishes

bp = Blueprint("dishes", __name__, url_prefix="/api/dishes")


def _num(v):
    if v is None:
        return None
    if isinstance(v, Decimal):
        v = v.normalize()
        return int(v) if v == v.to_integral() else float(v)
    return v


def _diet_from_request(user):
    # A saved account dietary restriction (anything other than "Any") cannot be widened via query params.
    if user["diet_pref"] != "Any":
        diet = request.args.get("diet")
        if diet and diet not in DIET_OPTIONS:
            return None, (jsonify(error="Unknown dietary filter."), 400)
        return user["diet_pref"], None
    diet = request.args.get("diet")
    if diet is None or diet == "":
        return user["diet_pref"], None
    if diet not in DIET_OPTIONS:
        return None, (jsonify(error="Unknown dietary filter."), 400)
    return diet, None


def _listing(limit=None, rotate=False):
    user = request.atlas_user
    diet, bad = _diet_from_request(user)
    if bad:
        return bad
    # The allergen exclusion always comes from the saved account, never from a request parameter.
    with db_cursor() as cur:
        dishes, counts = list_dishes(cur, diet, user["avoid_allergen"], limit=limit, rotate=rotate)
    return jsonify(dishes=dishes, counts=counts, filters={"diet": diet, "avoid_allergen": user["avoid_allergen"]})


@bp.get("")
@login_required
def all_dishes():
    return _listing()


@bp.get("/filtered")
@login_required
def filtered():
    return _listing()


@bp.get("/recommended")
@login_required
def recommended():
    return _listing(limit=4, rotate=True)


@bp.get("/<int:dish_id>")
@login_required
def dish_detail(dish_id):
    user = request.atlas_user
    with db_cursor() as cur:
        cur.execute(
            "SELECT d.dish_id, d.dish_name, d.dish_category, d.food_type, d.traditional_occasion, "
            "c.cuisine_id, c.cuisine_name, c.description AS cuisine_description, c.staple_grain, c.cooking_style, "
            "s.state_id, s.state_name, s.capital, s.primary_language, s.geographic_region, s.climate_profile "
            "FROM dishes d JOIN cuisines c ON c.cuisine_id = d.cuisine_id JOIN states s ON s.state_id = c.state_id "
            "WHERE d.dish_id = %s", (dish_id,))
        dish = cur.fetchone()
        if dish is None:
            return jsonify(error="Dish not found."), 404

        if user["diet_pref"] != "Any" and dish["food_type"] != user["diet_pref"]:
            return jsonify(
                error="restricted",
                restricted=True,
                reason="diet",
                message=(f"This dish is hidden because its food type ({dish['food_type']}) does not match "
                         f"your saved dietary preference ({user['diet_pref']})."),
                diet_pref=user["diet_pref"],
                food_type=dish["food_type"],
            ), 403

        check = allergen_check(cur, dish_id, user["avoid_allergen"])
        if check["status"] in ("conflict", "unverified"):
            if check["status"] == "conflict":
                msg = (f"This dish is hidden because it contains an ingredient listed with your "
                       f"avoided allergen ({user['avoid_allergen']}).")
            else:
                msg = (f"This dish is hidden because the database cannot confirm that all of its ingredients are free "
                       f"of {user['avoid_allergen']} (at least one ingredient's allergen information is unclear).")
            return jsonify(error="restricted", restricted=True, reason=check["status"], message=msg,
                           avoid_allergen=user["avoid_allergen"]), 403

        cur.execute(
            "SELECT i.ingredient_id, i.ingredient_name, i.ingredient_category, di.quantity, di.unit, "
            "di.preparation_form, di.is_optional, i.allergen_info "
            "FROM dish_ingredients di JOIN ingredients i ON i.ingredient_id = di.ingredient_id "
            "WHERE di.dish_id = %s ORDER BY i.ingredient_id", (dish_id,))
        ingredients = [{**r, "quantity": _num(r["quantity"]), "is_optional": bool(r["is_optional"])} for r in cur.fetchall()]

        cur.execute("SELECT recipe_id, preparation_time, cooking_time, servings, cooking_method "
                    "FROM recipes WHERE dish_id = %s", (dish_id,))
        recipe = cur.fetchone()
        if recipe:
            p, c = recipe["preparation_time"], recipe["cooking_time"]
            recipe["total_time"] = p + c if p is not None and c is not None else None

        cur.execute("SELECT heritage_id, festival_or_occasion, cultural_significance, traditional_serving, source_name "
                    "FROM heritage_notes WHERE dish_id = %s", (dish_id,))
        heritage = cur.fetchone()

    diet_pref = user["diet_pref"]
    return jsonify(
        dish={k: dish[k] for k in ("dish_id", "dish_name", "dish_category", "food_type", "traditional_occasion")},
        cuisine={"cuisine_id": dish["cuisine_id"], "cuisine_name": dish["cuisine_name"],
                 "description": dish["cuisine_description"], "staple_grain": dish["staple_grain"],
                 "cooking_style": dish["cooking_style"]},
        state={k: dish[k] for k in ("state_id", "state_name", "capital", "primary_language",
                                    "geographic_region", "climate_profile")},
        ingredients=ingredients, recipe=recipe, heritage=heritage,
        allergen_check=check,
        diet_check={"diet_pref": diet_pref, "food_type": dish["food_type"],
                    "matches": diet_pref == "Any" or diet_pref == dish["food_type"]},
        missing_text=MISSING)
