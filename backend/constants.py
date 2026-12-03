"""Interface option lists taken from the project's database documentation (Forms report, Table 2)."""
DIET_OPTIONS = ["Any", "Vegetarian", "Vegan", "Eggetarian", "Non-vegetarian"]
ALLERGEN_OPTIONS = ["None", "Milk", "Fish", "Legume", "Wheat / gluten"]
# Every allergen label that the dataset's allergen_info column can state explicitly.
KNOWN_ALLERGEN_TOKENS = [a.lower() for a in ALLERGEN_OPTIONS if a != "None"]
NO_ALLERGEN_TEXT = "no major allergen"
MISSING = "Information not available in the database."
