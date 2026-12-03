import { ALLERGEN_OPTIONS, DIET_OPTIONS } from "../services/api.js";

export function Field({ label, error, children, help }) {
  return (
    <label className="field">
      <span className="field-label">{label}</span>
      {children}
      {help && !error && <span className="field-help">{help}</span>}
      {error && <span className="field-error">{error}</span>}
    </label>
  );
}

export default function PrefFields({ diet, allergen, onDiet, onAllergen, errors = {} }) {
  return (
    <>
      <Field label="Dietary preference" error={errors.diet_pref}
             help="Uses each dish's food type exactly as recorded in the database.">
        <select value={diet} onChange={(e) => onDiet(e.target.value)}>
          {DIET_OPTIONS.map((o) => <option key={o}>{o}</option>)}
        </select>
      </Field>
      <Field label="Allergen to avoid" error={errors.avoid_allergen}
             help="Dishes with this allergen, or with unclear allergen information, are removed from your results.">
        <select value={allergen} onChange={(e) => onAllergen(e.target.value)}>
          {ALLERGEN_OPTIONS.map((o) => <option key={o}>{o}</option>)}
        </select>
      </Field>
    </>
  );
}
