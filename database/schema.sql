-- Culinary Atlas schema (MySQL 8.0.16+, InnoDB, utf8mb4).
-- NON-DESTRUCTIVE: every statement is CREATE ... IF NOT EXISTS, so running it
-- (or starting the app) never drops, truncates or overwrites existing data.
-- Definitions follow the Mid-Term Report (Culinary_Atlas_MySQL.sql + security.sql).
-- Do not put semicolons inside comments: db_tools.py splits this file on semicolons.

CREATE TABLE IF NOT EXISTS states (
  state_id INT UNSIGNED NOT NULL,
  state_name VARCHAR(80) NOT NULL,
  capital VARCHAR(80) NULL,
  primary_language VARCHAR(120) NULL,
  geographic_region VARCHAR(30) NOT NULL,
  climate_profile VARCHAR(120) NULL,
  PRIMARY KEY (state_id),
  UNIQUE KEY uq_states_state_name (state_name)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS cuisines (
  cuisine_id INT UNSIGNED NOT NULL,
  cuisine_name VARCHAR(100) NOT NULL,
  state_id INT UNSIGNED NOT NULL,
  description VARCHAR(500) NULL,
  staple_grain VARCHAR(80) NULL,
  cooking_style VARCHAR(180) NULL,
  PRIMARY KEY (cuisine_id),
  UNIQUE KEY uq_cuisines_name (cuisine_name),
  CONSTRAINT fk_cuisines_state FOREIGN KEY (state_id) REFERENCES states(state_id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS dishes (
  dish_id INT UNSIGNED NOT NULL,
  cuisine_id INT UNSIGNED NOT NULL,
  dish_name VARCHAR(120) NOT NULL,
  dish_category VARCHAR(60) NOT NULL,
  food_type VARCHAR(30) NOT NULL,
  traditional_occasion VARCHAR(180) NULL,
  PRIMARY KEY (dish_id),
  UNIQUE KEY uq_dishes_name_per_cuisine (cuisine_id, dish_name),
  KEY idx_dishes_food_type (food_type),
  KEY idx_dishes_category (dish_category),
  CONSTRAINT chk_dishes_food_type CHECK (food_type IN ('Vegetarian', 'Non-vegetarian', 'Vegan', 'Eggetarian')),
  CONSTRAINT fk_dishes_cuisine FOREIGN KEY (cuisine_id) REFERENCES cuisines(cuisine_id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS ingredients (
  ingredient_id INT UNSIGNED NOT NULL,
  ingredient_name VARCHAR(100) NOT NULL,
  ingredient_category VARCHAR(80) NOT NULL,
  common_unit VARCHAR(20) NOT NULL,
  seasonality VARCHAR(80) NULL,
  allergen_info VARCHAR(160) NULL,
  PRIMARY KEY (ingredient_id),
  UNIQUE KEY uq_ingredients_name (ingredient_name),
  KEY idx_ingredients_category (ingredient_category)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS dish_ingredients (
  dish_id INT UNSIGNED NOT NULL,
  ingredient_id INT UNSIGNED NOT NULL,
  quantity DECIMAL(10,2) NULL,
  unit VARCHAR(20) NULL,
  preparation_form VARCHAR(120) NULL,
  is_optional BOOLEAN NOT NULL DEFAULT FALSE,
  PRIMARY KEY (dish_id, ingredient_id),
  CONSTRAINT chk_dish_ingredients_quantity CHECK (quantity IS NULL OR quantity >= 0),
  CONSTRAINT fk_di_dish FOREIGN KEY (dish_id) REFERENCES dishes(dish_id) ON UPDATE CASCADE ON DELETE CASCADE,
  CONSTRAINT fk_di_ingredient FOREIGN KEY (ingredient_id) REFERENCES ingredients(ingredient_id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS recipes (
  recipe_id INT UNSIGNED NOT NULL,
  dish_id INT UNSIGNED NOT NULL,
  preparation_time SMALLINT UNSIGNED NULL,
  cooking_time SMALLINT UNSIGNED NULL,
  servings SMALLINT UNSIGNED NULL,
  cooking_method VARCHAR(220) NULL,
  PRIMARY KEY (recipe_id),
  UNIQUE KEY uq_recipes_dish (dish_id),
  CONSTRAINT fk_recipes_dish FOREIGN KEY (dish_id) REFERENCES dishes(dish_id) ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS heritage_notes (
  heritage_id INT UNSIGNED NOT NULL,
  dish_id INT UNSIGNED NOT NULL,
  festival_or_occasion VARCHAR(180) NULL,
  cultural_significance TEXT NULL,
  traditional_serving VARCHAR(220) NULL,
  source_name VARCHAR(220) NULL,
  PRIMARY KEY (heritage_id),
  UNIQUE KEY uq_heritage_dish (dish_id),
  KEY idx_heritage_occasion (festival_or_occasion),
  CONSTRAINT fk_heritage_dish FOREIGN KEY (dish_id) REFERENCES dishes(dish_id) ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS user_account (
  user_id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  email VARCHAR(60) NOT NULL,
  password_hash VARCHAR(100) NOT NULL,
  display_name VARCHAR(40) NOT NULL,
  role VARCHAR(10) NOT NULL DEFAULT 'member',
  diet_pref VARCHAR(20) NOT NULL DEFAULT 'Any',
  avoid_allergen VARCHAR(30) NOT NULL DEFAULT 'None',
  failed_logins SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  locked_until DATETIME NULL,
  last_login_at DATETIME NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (user_id),
  UNIQUE KEY uq_user_email (email),
  CONSTRAINT chk_user_email CHECK (email = LOWER(email) AND email REGEXP '^[a-z0-9._%+-]+@[a-z0-9.-]+[.][a-z]{2,}$'),
  CONSTRAINT chk_user_hash CHECK (password_hash LIKE '$2_$%'),
  CONSTRAINT chk_user_role CHECK (role IN ('member', 'editor', 'admin')),
  CONSTRAINT chk_user_diet CHECK (diet_pref IN ('Any', 'Vegetarian', 'Vegan', 'Eggetarian', 'Non-vegetarian'))
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS audit_log (
  log_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  table_name VARCHAR(30) NOT NULL,
  operation VARCHAR(6) NOT NULL,
  row_key VARCHAR(40) NOT NULL,
  changed_by VARCHAR(60) NOT NULL,
  db_role VARCHAR(30) NOT NULL,
  changed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  old_data JSON NULL,
  new_data JSON NULL,
  PRIMARY KEY (log_id),
  KEY idx_audit_time (changed_at),
  CONSTRAINT chk_audit_op CHECK (operation IN ('INSERT', 'UPDATE', 'DELETE'))
) ENGINE=InnoDB;
