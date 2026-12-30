import re
import uuid

import pytest

from conftest import rows

# All 30 dishes from Culinary_Atlas_Dataset_Updated_9_Tables.xlsx (201..230).
ALLOWED = [
    "Pulihora", "Pika Pila with rice", "Masor Tenga", "Litti Chokha", "Goan Fish Curry",
    "Dhokla", "Himachali Dham", "Bisi Bele Bath", "Puttu and Kadala Curry", "Indori Poha",
    "Puran Poli", "Eromba", "Sarson da Saag with Makki di Roti", "Dal Baati Churma", "Ven Pongal",
    "Chila", "Kadhi Pakora", "Dhuska", "Jadoh", "Bai",
    "Smoked Pork with Bamboo Shoot", "Dalma", "Sel Roti", "Sarva Pindi", "Mui Borok",
    "Banarasi Kachori", "Aloo ke Gutke", "Bhetki Paturi", "Rogan Josh", "Chole Bhature",
]
PW = "Spice1234"


def csrf(client):
    return {"X-CSRF-Token": client.get("/api/auth/csrf").get_json()["csrf_token"]}


def new_email():
    return f"t{uuid.uuid4().hex[:10]}@example.com"


def register(client, email=None, diet="Any", allergen="None", name="Asha Rao", pw=PW):
    email = email or new_email()
    r = client.post("/api/auth/register", headers=csrf(client), json=dict(
        display_name=name, email=email, password=pw, confirm_password=pw, diet_pref=diet,
        avoid_allergen=allergen, consent=True))
    return r, email


def login(client, email, pw=PW):
    return client.post("/api/auth/login", headers=csrf(client), json=dict(email=email, password=pw))


def set_prefs(client, diet, allergen):
    r = client.put("/api/profile", headers=csrf(client), json=dict(diet_pref=diet, avoid_allergen=allergen))
    assert r.status_code == 200, r.get_json()


def ids(client, **params):
    r = client.get("/api/dishes", query_string=params)
    assert r.status_code == 200
    return {d["dish_id"] for d in r.get_json()["dishes"]}


# ---------------------------------------------------------------- independent expectations from the DB
def expected_safe(admin, diet, allergen):
    dishes = rows(admin, "SELECT dish_id, food_type FROM dishes")
    out = set()
    for d in dishes:
        if diet != "Any" and d["food_type"] != diet:
            continue
        if allergen != "None":
            ings = rows(admin, "SELECT i.allergen_info FROM dish_ingredients di JOIN ingredients i USING (ingredient_id) "
                               "WHERE di.dish_id = %s", (d["dish_id"],))
            bad = False
            for i in ings:
                toks = [t.strip().lower() for t in re.split(r"[;,]", i["allergen_info"] or "") if t.strip()]
                known = toks == ["no major allergen"] or any(t in ("milk", "fish", "legume", "wheat / gluten") for t in toks)
                if allergen.lower() in toks or not known:
                    bad = True
            if bad:
                continue
        out.add(d["dish_id"])
    return out


# ================================================================ authentication
def test_register_persists_in_mysql_with_bcrypt_hash(client, admin):
    r, email = register(client, diet="Vegetarian", allergen="Milk", name="Meera Nair")
    assert r.status_code == 201
    body = r.get_json()
    assert body["user"]["display_name"] == "Meera Nair"
    assert "password_hash" not in str(body)
    row = rows(admin, "SELECT * FROM user_account WHERE email=%s", (email,))[0]
    assert row["password_hash"].startswith("$2") and PW not in row["password_hash"]
    assert (row["diet_pref"], row["avoid_allergen"], row["role"], row["failed_logins"]) == ("Vegetarian", "Milk", "member", 0)
    assert row["created_at"] is not None and row["last_login_at"] is not None


def test_duplicate_email_rejected_case_insensitive(client, admin):
    _, email = register(client)
    r, _ = register(client, email=email.upper())
    assert r.status_code == 409
    assert rows(admin, "SELECT COUNT(*) n FROM user_account WHERE email=%s", (email,))[0]["n"] == 1


@pytest.mark.parametrize("patch,field", [
    (dict(password="short1", confirm_password="short1"), "password"),
    (dict(password="onlyletters", confirm_password="onlyletters"), "password"),
    (dict(password="12345678", confirm_password="12345678"), "password"),
    (dict(confirm_password="Different1"), "confirm_password"),
    (dict(email="not-an-email"), "email"),
    (dict(display_name="X"), "display_name"),
    (dict(diet_pref="Carnivore"), "diet_pref"),
    (dict(avoid_allergen="Peanut"), "avoid_allergen"),
    (dict(consent=False), "consent"),
])
def test_registration_validation(client, patch, field):
    payload = dict(display_name="Asha Rao", email=new_email(), password=PW, confirm_password=PW,
                   diet_pref="Any", avoid_allergen="None", consent=True)
    payload.update(patch)
    r = client.post("/api/auth/register", headers=csrf(client), json=payload)
    assert r.status_code == 400 and field in r.get_json()["fields"]


def test_login_logout_and_protected_routes(client):
    assert client.get("/api/dishes").status_code == 401
    _, email = register(client)
    client.post("/api/auth/logout", headers=csrf(client))
    assert client.get("/api/dishes").status_code == 401
    assert login(client, email, "Wrong1234").status_code == 401
    assert login(client, "nobody@example.com").status_code == 401
    assert login(client, email).status_code == 200
    assert client.get("/api/dishes").status_code == 200
    assert client.get("/api/auth/me").get_json()["user"]["email"] == email


def test_same_error_for_unknown_email_and_wrong_password(client):
    _, email = register(client)
    a = login(client, email, "Wrong1234").get_json()["error"]
    b = login(client, "ghost@example.com", "Wrong1234").get_json()["error"]
    assert a == b


def test_csrf_required(client):
    r = client.post("/api/auth/login", json=dict(email="a@b.co", password="x"))
    assert r.status_code == 400
    r = client.post("/api/auth/login", headers={"X-CSRF-Token": "forged"}, json={})
    assert r.status_code == 400


def test_sql_injection_text_is_just_data(client):
    r = login(client, "' OR '1'='1' -- ", "x")
    assert r.status_code == 401


def test_lockout_after_exactly_five_failures_then_expiry(client, admin):
    _, email = register(client)
    client.post("/api/auth/logout", headers=csrf(client))
    for i in range(4):
        assert login(client, email, "Wrong1234").status_code == 401, f"attempt {i + 1} must not lock"
    row = rows(admin, "SELECT failed_logins, locked_until FROM user_account WHERE email=%s", (email,))[0]
    assert row["failed_logins"] == 4 and row["locked_until"] is None
    assert login(client, email, "Wrong1234").status_code == 423           # 5th failure locks
    assert login(client, email, PW).status_code == 423                    # correct password refused while locked
    row = rows(admin, "SELECT locked_until > NOW() AS locked, TIMESTAMPDIFF(MINUTE, NOW(), locked_until) m "
                      "FROM user_account WHERE email=%s", (email,))[0]
    assert row["locked"] == 1 and 13 <= row["m"] <= 15
    audit = rows(admin, "SELECT operation FROM audit_log WHERE table_name='user_account' AND changed_by=%s", (email,))
    assert audit, "lock should be written to audit_log by the trigger"
    admin.cursor().execute("UPDATE user_account SET locked_until = NOW() - INTERVAL 1 MINUTE WHERE email=%s", (email,))
    assert login(client, email, PW).status_code == 200                    # lock expired
    assert rows(admin, "SELECT failed_logins, locked_until FROM user_account WHERE email=%s", (email,))[0] == \
        {"failed_logins": 0, "locked_until": None}


def test_accounts_survive_app_restart_and_preferences_restored(app, admin):
    from app import create_app
    import database
    c1 = app.test_client()
    _, email = register(c1, diet="Vegetarian", allergen="Fish", name="Ravi Kumar")
    c1.post("/api/auth/logout", headers=csrf(c1))
    database.reset_pool()                          # simulate Flask restart
    c2 = create_app().test_client()                # brand-new app, brand-new browser
    r = login(c2, email)
    assert r.status_code == 200
    u = r.get_json()["user"]
    assert (u["display_name"], u["diet_pref"], u["avoid_allergen"]) == ("Ravi Kumar", "Vegetarian", "Fish")


def test_profile_update_changes_same_row(client, admin):
    _, email = register(client)
    before = rows(admin, "SELECT user_id FROM user_account WHERE email=%s", (email,))[0]["user_id"]
    n_before = rows(admin, "SELECT COUNT(*) n FROM user_account")[0]["n"]
    r = client.put("/api/profile", headers=csrf(client),
                   json=dict(display_name="New Name", diet_pref="Non-vegetarian", avoid_allergen="Legume"))
    assert r.status_code == 200
    row = rows(admin, "SELECT * FROM user_account WHERE email=%s", (email,))[0]
    assert row["user_id"] == before and (row["display_name"], row["diet_pref"], row["avoid_allergen"]) == \
        ("New Name", "Non-vegetarian", "Legume")
    assert rows(admin, "SELECT COUNT(*) n FROM user_account")[0]["n"] == n_before
    assert client.put("/api/profile", headers=csrf(client), json=dict(diet_pref="Bogus")).status_code == 400
    assert "password_hash" not in client.get("/api/profile").get_data(as_text=True)


def test_app_account_has_no_delete_or_dish_write_rights(app):
    from database import db_cursor
    import mysql.connector
    for sql in ("DELETE FROM user_account", "UPDATE dishes SET dish_name='x'", "DELETE FROM dishes",
                "INSERT INTO audit_log (table_name, operation, row_key, changed_by, db_role) VALUES ('x','INSERT','1','a','b')",
                "UPDATE user_account SET role='admin'"):
        with pytest.raises(mysql.connector.errors.ProgrammingError):
            with db_cursor(commit=True) as cur:
                cur.execute(sql)


# ================================================================ dishes
def test_database_and_dropdown_list_exactly_30(client, admin):
    assert [r["dish_name"] for r in rows(admin, "SELECT dish_name FROM dishes ORDER BY dish_id")] == ALLOWED
    register(client)
    d = client.get("/api/dishes").get_json()
    assert [x["dish_name"] for x in d["dishes"]] == ALLOWED
    assert d["counts"]["shown"] == 30


def test_invalid_dish_ids_rejected(client):
    register(client)
    assert client.get("/api/dishes/99999").status_code == 404
    assert client.get("/api/dishes/Dhokla").status_code == 404
    assert client.get("/api/dishes/1%20OR%201=1").status_code == 404
    assert client.get("/api/dishes", query_string={"diet": "x'; DROP TABLE dishes;--"}).status_code == 400


def test_every_dish_detail_matches_database(client, admin):
    register(client)  # Any + None
    for d in rows(admin, "SELECT dish_id FROM dishes ORDER BY dish_id"):
        r = client.get(f"/api/dishes/{d['dish_id']}")
        assert r.status_code == 200, d
        j = r.get_json()
        exp = rows(admin, "SELECT d.dish_name, d.dish_category, d.food_type, d.traditional_occasion, c.cuisine_name, "
                          "c.description cdesc, c.staple_grain, c.cooking_style, s.state_name, s.capital, "
                          "s.primary_language, s.geographic_region FROM dishes d JOIN cuisines c USING (cuisine_id) "
                          "JOIN states s USING (state_id) WHERE d.dish_id=%s", (d["dish_id"],))[0]
        assert (j["dish"]["dish_name"], j["dish"]["dish_category"], j["dish"]["food_type"],
                j["dish"]["traditional_occasion"], j["cuisine"]["cuisine_name"], j["cuisine"]["description"],
                j["cuisine"]["staple_grain"], j["cuisine"]["cooking_style"], j["state"]["state_name"],
                j["state"]["capital"], j["state"]["primary_language"], j["state"]["geographic_region"]) == tuple(exp.values())
        ing = rows(admin, "SELECT i.ingredient_name, di.quantity, di.unit, di.preparation_form, di.is_optional, "
                          "i.allergen_info, i.ingredient_category FROM dish_ingredients di JOIN ingredients i USING "
                          "(ingredient_id) WHERE di.dish_id=%s ORDER BY i.ingredient_id", (d["dish_id"],))
        assert len(j["ingredients"]) == len(ing) > 0
        for got, e in zip(j["ingredients"], ing):
            assert got["ingredient_name"] == e["ingredient_name"] and float(got["quantity"]) == float(e["quantity"])
            assert (got["unit"], got["preparation_form"], got["allergen_info"], got["ingredient_category"]) == \
                (e["unit"], e["preparation_form"], e["allergen_info"], e["ingredient_category"])
            assert got["is_optional"] == bool(e["is_optional"])
        rec = rows(admin, "SELECT * FROM recipes WHERE dish_id=%s", (d["dish_id"],))[0]
        assert j["recipe"]["total_time"] == rec["preparation_time"] + rec["cooking_time"]
        assert (j["recipe"]["servings"], j["recipe"]["cooking_method"]) == (rec["servings"], rec["cooking_method"])
        her = rows(admin, "SELECT * FROM heritage_notes WHERE dish_id=%s", (d["dish_id"],))[0]
        assert (j["heritage"]["cultural_significance"], j["heritage"]["source_name"],
                j["heritage"]["traditional_serving"], j["heritage"]["festival_or_occasion"]) == \
            (her["cultural_significance"], her["source_name"], her["traditional_serving"], her["festival_or_occasion"])


# ================================================================ strict allergen + dietary exclusion
SCENARIOS = [("Any", "None"), ("Vegetarian", "None"), ("Any", "Milk"), ("Any", "Fish"), ("Any", "Legume"),
             ("Any", "Wheat / gluten"), ("Vegetarian", "Milk"), ("Non-vegetarian", "None"), ("Vegan", "None"),
             ("Eggetarian", "None"), ("Non-vegetarian", "Fish"), ("Vegetarian", "Wheat / gluten")]


@pytest.mark.parametrize("diet,allergen", SCENARIOS)
def test_filter_scenarios_match_independent_calculation(client, admin, diet, allergen):
    register(client)
    set_prefs(client, diet, allergen)
    expected = expected_safe(admin, diet, allergen)
    assert ids(client) == expected
    assert ids(client) == ids_via_filtered(client)
    rec = client.get("/api/dishes/recommended").get_json()["dishes"]
    assert {d["dish_id"] for d in rec} <= expected and len(rec) == min(4, len(expected))


def ids_via_filtered(client):
    return {d["dish_id"] for d in client.get("/api/dishes/filtered").get_json()["dishes"]}


def test_any_none_is_all_30_and_vegetarian_none_is_the_vegetarian_dishes(client, admin):
    register(client)
    assert len(ids(client)) == 30
    set_prefs(client, "Vegetarian", "None")
    veg = {r["dish_id"] for r in rows(admin, "SELECT dish_id FROM dishes WHERE food_type='Vegetarian'")}
    assert ids(client) == veg


def test_allergen_comes_from_account_not_from_request(client, admin):
    register(client, allergen="Milk")
    assert ids(client, allergen="None") == expected_safe(admin, "Any", "Milk")  # query param ignored


@pytest.mark.parametrize("allergen", ["Milk", "Fish", "Legume", "Wheat / gluten"])
def test_excluded_dishes_blocked_on_direct_access_without_leaking_details(client, admin, allergen):
    register(client)
    set_prefs(client, "Any", allergen)
    safe = expected_safe(admin, "Any", allergen)
    for d in rows(admin, "SELECT dish_id FROM dishes"):
        r = client.get(f"/api/dishes/{d['dish_id']}")
        if d["dish_id"] in safe:
            assert r.status_code == 200 and r.get_json()["allergen_check"]["status"] == "safe"
        else:
            j = r.get_json()
            assert r.status_code == 403 and j["restricted"] is True and j["reason"] in ("conflict", "unverified")
            assert "ingredients" not in j and "recipe" not in j and "heritage" not in j


def test_unknown_allergen_info_is_never_treated_as_safe(client, admin):
    # The dataset has one ingredient flagged "Check local allergen labelling" (Coconut).
    unk = rows(admin, "SELECT di.dish_id FROM dish_ingredients di JOIN ingredients i USING (ingredient_id) "
                      "WHERE i.allergen_info LIKE 'Check local%%'")
    assert unk
    register(client)
    set_prefs(client, "Any", "Fish")
    shown = ids(client)
    for u in unk:
        assert u["dish_id"] not in shown
        j = client.get(f"/api/dishes/{u['dish_id']}").get_json()
        assert j.get("reason") in ("unverified", "conflict")
    set_prefs(client, "Any", "None")      # with no allergen filter they are visible again
    assert {u["dish_id"] for u in unk} <= ids(client)


def test_counts_report_hidden_dishes_without_names(client, admin):
    register(client)
    set_prefs(client, "Any", "Milk")
    j = client.get("/api/dishes").get_json()
    assert j["counts"]["hidden_by_allergen"] == 30 - len(expected_safe(admin, "Any", "Milk"))
    assert j["counts"]["hidden_by_allergen"] > 0


@pytest.mark.parametrize("diet", ["Vegetarian", "Vegan", "Eggetarian", "Non-vegetarian"])
def test_dietary_preference_cannot_be_bypassed_by_query_or_direct_dish_id(client, admin, diet):
    register(client, diet=diet, allergen="None")
    expected = expected_safe(admin, diet, "None")
    assert ids(client, diet="Any") == expected
    assert ids(client, diet="Non-vegetarian") == expected
    for d in rows(admin, "SELECT dish_id, food_type FROM dishes"):
        r = client.get(f"/api/dishes/{d['dish_id']}")
        if d["dish_id"] in expected:
            assert r.status_code == 200 and r.get_json()["dish"]["food_type"] == diet
        else:
            j = r.get_json()
            assert r.status_code == 403 and j["restricted"] is True and j["reason"] == "diet"
            assert "ingredients" not in j and "recipe" not in j and "heritage" not in j


def test_profile_update_cannot_escalate_role_or_touch_other_user(client, admin):
    _, email_a = register(client, name="User One")
    client.post("/api/auth/logout", headers=csrf(client))
    _, email_b = register(client, name="User Two")
    row_a = rows(admin, "SELECT user_id, display_name FROM user_account WHERE email=%s", (email_a,))[0]
    r = client.put("/api/profile", headers=csrf(client), json=dict(
        user_id=row_a["user_id"], role="admin", display_name="User Two Edited"))
    assert r.status_code == 200
    assert r.get_json()["user"]["role"] == "member"
    assert rows(admin, "SELECT display_name FROM user_account WHERE email=%s", (email_a,))[0]["display_name"] == "User One"
    assert rows(admin, "SELECT role FROM user_account WHERE email=%s", (email_b,))[0]["role"] == "member"
