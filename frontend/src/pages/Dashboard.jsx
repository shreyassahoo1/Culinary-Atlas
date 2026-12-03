import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, Leaf, ShieldAlert } from "lucide-react";
import { useAuth } from "../context/AuthContext.jsx";
import { api } from "../services/api.js";
import DishDropdown from "../components/DishDropdown.jsx";

export default function Dashboard() {
  const { user } = useAuth();
  const nav = useNavigate();
  const [dishes, setDishes] = useState([]);
  const [featured, setFeatured] = useState([]);
  const [selected, setSelected] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let live = true;
    (async () => {
      try {
        const [all, rec] = await Promise.all([api.dishes(), api.recommended()]);
        if (!live) return;
        setDishes(all.dishes);
        setFeatured(rec.dishes);
      } catch (e) { if (live) setError(e.message); }
      finally { if (live) setLoading(false); }
    })();
    return () => { live = false; };
  }, [user.diet_pref, user.avoid_allergen]);

  return (
    <div className="container">
      <section className="page-head">
        <p className="eyebrow">Dashboard</p>
        <h1>Welcome back, {user.display_name}</h1>
        <p className="lead">
          Culinary Atlas is a relational database of Indian regional cuisines, recipes and heritage.
          Pick a dish to see its state, cuisine, ingredients with quantities, recipe timings and the traditions around it.
        </p>
        <div className="chips">
          <span className="chip"><Leaf size={15} /> Diet: <strong>{user.diet_pref}</strong></span>
          <span className="chip"><ShieldAlert size={15} /> Avoiding: <strong>{user.avoid_allergen}</strong></span>
          <Link to="/profile/preferences" className="chip chip-link">Update preferences</Link>
        </div>
        <Link to="/discover" className="btn btn-primary btn-lg">Explore Dishes <ArrowRight size={18} /></Link>
      </section>

      {error && <div className="alert alert-error">{error}</div>}

      <section className="card pad">
        <h2>Find a dish</h2>
        {loading ? <p className="muted">Loading dishes from the database…</p> : dishes.length === 0 ? (
          <p className="muted">No dishes match your saved preferences. You can change them in <Link to="/profile/preferences">your preferences</Link>.</p>
        ) : (
          <div className="inline-form">
            <DishDropdown dishes={dishes} value={selected} onChange={setSelected} id="dash-dish" />
            <button className="btn btn-primary" disabled={!selected} onClick={() => nav(`/dishes/${selected}`)}>View Dish</button>
          </div>
        )}
      </section>

      <section>
        <h2 className="section-title">Suggested for you</h2>
        {!loading && featured.length === 0 && <p className="muted">No suggestions: no dish in the database matches your preferences.</p>}
        <div className="dish-grid">
          {featured.map((d) => (
            <Link key={d.dish_id} to={`/dishes/${d.dish_id}`} className="dish-card">
              <span className="pill pill-olive">{d.food_type}</span>
              <h3>{d.dish_name}</h3>
              <p className="muted">{d.cuisine_name} · {d.state_name}</p>
              <span className="card-cta">View dish <ArrowRight size={15} /></span>
            </Link>
          ))}
        </div>
      </section>
    </div>
  );
}
