"""Backend dietary + strict allergen exclusion, enforced in SQL (never in the browser).

Rules (see the Strict Allergen Exclusion spec):
  * A dish is excluded if ANY of its ingredients (optional ones included) lists the avoided allergen.
  * An ingredient whose allergen_info is missing, blank, or neither "No major allergen" nor a
    recognised allergen label (e.g. "Check local allergen labelling") is UNKNOWN. A dish with an
    unknown ingredient is never presented as safe while an allergen filter is active.
  * Matching is case-insensitive on whole labels (split on ; or ,), not substrings.
  * Dietary filter uses dishes.food_type exactly as stored (no inference). Both filters are ANDed.
"""
from constants import DIET_OPTIONS, KNOWN_ALLERGEN_TOKENS, NO_ALLERGEN_TEXT

NORM = "REPLACE(REPLACE(REPLACE(LOWER(TRIM(i.allergen_info)), ', ', ','), '; ', ','), ';', ',')"


def _known_sql():
    parts = [f"{NORM} = %s"] + [f"FIND_IN_SET(%s, {NORM}) > 0" for _ in KNOWN_ALLERGEN_TOKENS]
    return "(" + " OR ".join(parts) + ")", [NO_ALLERGEN_TEXT] + list(KNOWN_ALLERGEN_TOKENS)


def ingredient_flags_sql():
    """SQL snippets (+ params) giving per-ingredient `conflict` and `unknown` flags for an allergen."""
    known, kparams = _known_sql()
    conflict = f"(i.allergen_info IS NOT NULL AND FIND_IN_SET(%s, {NORM}) > 0)"
    unknown = f"(i.allergen_info IS NULL OR TRIM(i.allergen_info) = '' OR NOT {known})"
    return conflict, unknown, kparams


def safe_dish_condition(allergen):
    """Returns (sql, params): a predicate on alias `d` that is true only for dishes safe under `allergen`."""
    if allergen in (None, "", "None"):
        return "1 = 1", []
    conflict, unknown, kparams = ingredient_flags_sql()
    sql = ("NOT EXISTS (SELECT 1 FROM dish_ingredients di JOIN ingredients i ON i.ingredient_id = di.ingredient_id "
           f"WHERE di.dish_id = d.dish_id AND ({conflict} OR {unknown}))")
    return sql, [allergen.lower()] + kparams


def diet_condition(diet):
    if diet in (None, "", "Any"):
        return "1 = 1", []
    if diet not in DIET_OPTIONS:
        raise ValueError("invalid diet")
    return "d.food_type = %s", [diet]


LIST_SELECT = ("SELECT d.dish_id, d.dish_name, d.dish_category, d.food_type, c.cuisine_name, s.state_name "
               "FROM dishes d JOIN cuisines c ON c.cuisine_id = d.cuisine_id JOIN states s ON s.state_id = c.state_id ")


def list_dishes(cur, diet, allergen, limit=None, rotate=False):
    """Dishes matching the diet AND safe under the allergen filter, plus counts for the UI."""
    d_sql, d_params = diet_condition(diet)
    a_sql, a_params = safe_dish_condition(allergen)
    order = "ORDER BY MOD(d.dish_id + DAYOFYEAR(CURDATE()), 17), d.dish_id" if rotate else "ORDER BY d.dish_id"
    sql = f"{LIST_SELECT} WHERE {d_sql} AND {a_sql} {order}"
    params = d_params + a_params
    if limit:
        sql += " LIMIT %s"
        params = params + [int(limit)]
    cur.execute(sql, params)
    dishes = cur.fetchall()

    cur.execute(f"SELECT COUNT(*) AS n FROM dishes d WHERE {d_sql}", d_params)
    matching_diet = cur.fetchone()["n"]
    cur.execute("SELECT COUNT(*) AS n FROM dishes")
    total = cur.fetchone()["n"]
    if limit:  # recount without LIMIT
        cur.execute(f"SELECT COUNT(*) AS n FROM dishes d WHERE {d_sql} AND {a_sql}", d_params + a_params)
        shown = cur.fetchone()["n"]
    else:
        shown = len(dishes)
    return dishes, {"total_in_database": total, "matching_diet": matching_diet,
                    "shown": shown, "hidden_by_allergen": matching_diet - shown}


def allergen_check(cur, dish_id, allergen):
    """Per-dish allergen status computed from DISH_INGREDIENTS -> INGREDIENTS.

    status: 'not_applicable' (filter None) | 'conflict' | 'unverified' | 'safe'
    """
    if allergen in (None, "", "None"):
        return {"allergen": "None", "status": "not_applicable", "conflicts": [], "unknown": []}
    conflict, unknown, kparams = ingredient_flags_sql()
    cur.execute(
        f"SELECT i.ingredient_name, i.allergen_info, {conflict} AS is_conflict, {unknown} AS is_unknown "
        "FROM dish_ingredients di JOIN ingredients i ON i.ingredient_id = di.ingredient_id "
        "WHERE di.dish_id = %s ORDER BY i.ingredient_id",
        [allergen.lower()] + kparams + [dish_id])
    rows = cur.fetchall()
    conflicts = [r["ingredient_name"] for r in rows if r["is_conflict"]]
    unknown_ing = [{"ingredient_name": r["ingredient_name"], "allergen_info": r["allergen_info"]}
                   for r in rows if r["is_unknown"] and not r["is_conflict"]]
    status = "conflict" if conflicts else ("unverified" if unknown_ing else "safe")
    return {"allergen": allergen, "status": status, "conflicts": conflicts, "unknown": unknown_ing}
