import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Filter, ShieldAlert } from "lucide-react";
import { useAuth } from "../context/AuthContext.jsx";
import { api, DIET_OPTIONS } from "../services/api.js";
import DishDropdown from "../components/DishDropdown.jsx";

export default function Discover() {
  const { user } = useAuth();
  const nav = useNavigate();
  const [diet, setDiet] = useState(user.diet_pref);
  const [dishes, setDishes] = useState([]);
  const [counts, setCounts] = useState(null);
  const [selected, setSelected] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const dietLocked = user.diet_pref !== "Any";

  useEffect(() => {
    if (dietLocked) setDiet(user.diet_pref);
  }, [dietLocked, user.diet_pref]);

  useEffect(() => {
    let live = true;
    const effectiveDiet = dietLocked ? user.diet_pref : diet;
    setLoading(true);
    api.dishes(effectiveDiet)
      .then((d) => {
        if (!live) return;
        setDishes(d.dishes);
        setCounts(d.counts);
        setSelected((s) => (d.dishes.some((x) => x.dish_id === s) ? s : null));
        setError("");
      })
      .catch((e) => live && setError(e.message))
      .finally(() => live && setLoading(false));
    return () => { live = false; };
  }, [diet, dietLocked, user.diet_pref, user.avoid_allergen]);

  const allergenActive = user.avoid_allergen !== "None";

  return (
    <div className="container narrow">
      <section className="page-head center">
        <p className="eyebrow">Discover</p>
        <h1>Discover India's Culinary Heritage</h1>
        <p className="lead">Choose a dish from the list. Every detail shown comes straight from our database.</p>
      </section>

      <section className="card pad">
        {error && <div className="alert alert-error">{error}</div>}

        <div className="filter-row">
          <label className="field">
            <span className="field-label"><Filter size={14} /> Dietary filter</span>
            <select value={dietLocked ? user.diet_pref : diet} disabled={dietLocked} onChange={(e) => setDiet(e.target.value)}>
              {DIET_OPTIONS.map((o) => <option key={o}>{o}</option>)}
            </select>
            {dietLocked && <span className="field-help">Enforced from your profile. Update in Preferences.</span>}
          </label>
          <div className={"allergen-indicator" + (allergenActive ? " on" : "")}>
            <ShieldAlert size={18} />
            <div>
              <strong>Allergen to avoid: {user.avoid_allergen}</strong>
              <span>{allergenActive ? "Dishes containing it, or with unclear allergen information, are hidden." : "No allergen filter is active."}</span>
            </div>
          </div>
        </div>

        <label className="field-label" htmlFor="discover-dish">Dish</label>
        {loading ? <p className="muted">Loading dishes…</p> : dishes.length === 0 ? (
          <div className="alert alert-info">
            No dish in the database matches {diet !== "Any" ? <>the “{diet}” filter</> : "your filters"}
            {allergenActive ? <> together with your “{user.avoid_allergen}” restriction</> : null}.
          </div>
        ) : (
          <DishDropdown dishes={dishes} value={selected} onChange={setSelected} id="discover-dish" />
        )}

        {counts && !loading && (
          <p className="muted small">
            Showing {counts.shown} of {counts.total_in_database} dishes
            {counts.hidden_by_allergen > 0 && <> · {counts.hidden_by_allergen} hidden because of your allergen setting</>}.
          </p>
        )}

        <button className="btn btn-primary btn-lg" disabled={!selected} onClick={() => nav(`/dishes/${selected}`)}>View Dish</button>
        <p className="muted small">This application does not guarantee medical safety. Always check labels and consult a professional for serious allergies.</p>
      </section>
    </div>
  );
}
