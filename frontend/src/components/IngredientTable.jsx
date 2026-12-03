import { MISSING } from "../services/api.js";

const val = (v) => (v === null || v === undefined || v === "" ? <span className="missing">{MISSING}</span> : v);

export default function IngredientTable({ ingredients }) {
  if (!ingredients || ingredients.length === 0) return <p className="missing">{MISSING}</p>;
  return (
    <div className="table-wrap">
      <table className="table">
        <thead>
          <tr><th>Ingredient</th><th>Category</th><th>Quantity</th><th>Unit</th><th>Preparation</th><th>Optional</th><th>Allergen</th></tr>
        </thead>
        <tbody>
          {ingredients.map((i) => (
            <tr key={i.ingredient_id}>
              <td data-label="Ingredient"><strong>{i.ingredient_name}</strong></td>
              <td data-label="Category">{val(i.ingredient_category)}</td>
              <td data-label="Quantity">{val(i.quantity)}</td>
              <td data-label="Unit">{val(i.unit)}</td>
              <td data-label="Preparation">{val(i.preparation_form)}</td>
              <td data-label="Optional">{i.is_optional ? <span className="pill pill-olive">Optional</span> : "No"}</td>
              <td data-label="Allergen">{val(i.allergen_info)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
