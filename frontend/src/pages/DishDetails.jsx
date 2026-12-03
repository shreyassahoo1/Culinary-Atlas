import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { AlertTriangle, ArrowLeft, CheckCircle2, ChefHat, Clock, Landmark, MapPin, Settings2, ShieldCheck, Users, UtensilsCrossed } from "lucide-react";
import { api, MISSING } from "../services/api.js";
import { useAuth } from "../context/AuthContext.jsx";
import IngredientTable from "../components/IngredientTable.jsx";

const V = ({ v, unit }) => (v === null || v === undefined || v === "" ? <span className="missing">{MISSING}</span> : <>{v}{unit ? ` ${unit}` : ""}</>);
const Row = ({ label, children }) => <div className="kv"><dt>{label}</dt><dd>{children}</dd></div>;

export default function DishDetails() {
  const { dishId } = useParams();
  const { user } = useAuth();
  const [data, setData] = useState(null);
  const [restricted, setRestricted] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let live = true;
    setLoading(true); setData(null); setRestricted(null); setError("");
    api.dish(dishId)
      .then((d) => live && setData(d))
      .catch((e) => {
        if (!live) return;
        if (e.status === 403 && e.data?.restricted) setRestricted(e.data);
        else setError(e.status === 404 ? "This dish is not in the database." : e.message);
      })
      .finally(() => live && setLoading(false));
    return () => { live = false; };
  }, [dishId, user.avoid_allergen]);

  const nav = (
    <div className="detail-nav">
      <Link to="/discover" className="btn btn-outline"><ArrowLeft size={16} /> Back to Discover Dishes</Link>
      <Link to="/profile/preferences" className="btn btn-outline"><Settings2 size={16} /> Update Preferences</Link>
    </div>
  );

  if (loading) return <div className="container"><p className="muted">Loading dish from the database…</p></div>;
  if (restricted) return (
    <div className="container narrow">
      <div className="card pad restricted">
        <AlertTriangle size={34} />
        <h1>Restricted result</h1>
        <p>{restricted.message}</p>
        <p className="muted small">
          {restricted.reason === "diet"
            ? <>This is because your account's dietary preference is <strong>{restricted.diet_pref}</strong>. You can change this in your preferences.</>
            : <>This is because your account avoids <strong>{restricted.avoid_allergen}</strong>. You can change this in your preferences.</>}
        </p>
        {nav}
      </div>
    </div>
  );
  if (error) return <div className="container narrow"><div className="alert alert-error">{error}</div>{nav}</div>;

  const { dish, cuisine, state, ingredients, recipe, heritage, allergen_check: ac, diet_check: dc } = data;

  return (
    <div className="container">
      <header className="dish-header">
        <p className="eyebrow">{cuisine.cuisine_name} <span className="sep">|</span> {state.state_name}</p>
        <h1>{dish.dish_name}</h1>
        <div className="chips">
          <span className="pill pill-terracotta">{dish.food_type}</span>
          <span className="pill pill-olive">{dish.dish_category}</span>
        </div>
      </header>

      <section className="card pad">
        <h2><UtensilsCrossed size={20} /> Dish overview</h2>
        <dl className="kv-grid">
          <Row label="Dish name"><V v={dish.dish_name} /></Row>
          <Row label="Dish category"><V v={dish.dish_category} /></Row>
          <Row label="Food type"><V v={dish.food_type} /></Row>
          <Row label="Traditional occasion"><V v={dish.traditional_occasion} /></Row>
        </dl>
      </section>

      <section className="card pad">
        <h2><MapPin size={20} /> State and cuisine</h2>
        <dl className="kv-grid">
          <Row label="State name"><V v={state.state_name} /></Row>
          <Row label="Capital"><V v={state.capital} /></Row>
          <Row label="Primary language"><V v={state.primary_language} /></Row>
          <Row label="Geographic region"><V v={state.geographic_region} /></Row>
          <Row label="Cuisine name"><V v={cuisine.cuisine_name} /></Row>
          <Row label="Staple grain"><V v={cuisine.staple_grain} /></Row>
          <Row label="Cooking style"><V v={cuisine.cooking_style} /></Row>
        </dl>
        <p className="quote"><strong>Cuisine description: </strong><V v={cuisine.description} /></p>
      </section>

      <section className="card pad">
        <h2><ChefHat size={20} /> Ingredients</h2>
        <IngredientTable ingredients={ingredients} />
      </section>

      <section className="card pad">
        <h2><Clock size={20} /> Recipe</h2>
        {!recipe ? <p className="missing">{MISSING}</p> : (
          <div className="stat-grid">
            <div className="stat"><span>Preparation</span><strong><V v={recipe.preparation_time} unit="min" /></strong></div>
            <div className="stat"><span>Cooking</span><strong><V v={recipe.cooking_time} unit="min" /></strong></div>
            <div className="stat"><span>Total time</span><strong><V v={recipe.total_time} unit="min" /></strong></div>
            <div className="stat"><span><Users size={13} /> Servings</span><strong><V v={recipe.servings} /></strong></div>
            <div className="stat wide"><span>Cooking method</span><strong><V v={recipe.cooking_method} /></strong></div>
          </div>
        )}
      </section>

      <section className="card pad">
        <h2><Landmark size={20} /> Cultural heritage</h2>
        {!heritage ? <p className="missing">{MISSING}</p> : (
          <dl className="kv-grid single">
            <Row label="Festival or occasion"><V v={heritage.festival_or_occasion} /></Row>
            <Row label="Cultural significance"><V v={heritage.cultural_significance} /></Row>
            <Row label="Traditional serving"><V v={heritage.traditional_serving} /></Row>
            <Row label="Source / reference"><V v={heritage.source_name} /></Row>
          </dl>
        )}
      </section>

      <section className="card pad">
        <h2><ShieldCheck size={20} /> Your dietary alert</h2>
        <div className={"alert " + (dc.matches ? "alert-ok" : "alert-warn")}>
          {dc.matches ? <CheckCircle2 size={18} /> : <AlertTriangle size={18} />}
          <span>
            Database food type: <strong>{dc.food_type}</strong>. Your dietary preference: <strong>{dc.diet_pref}</strong>.{" "}
            {dc.matches ? "They match." : "This dish does not match your saved preference."}
          </span>
        </div>
        <div className={"alert " + (ac.status === "safe" ? "alert-ok" : "alert-info")}>
          {ac.status === "safe" ? <CheckCircle2 size={18} /> : <ShieldCheck size={18} />}
          <span>
            {ac.status === "not_applicable" && "You have not chosen an allergen to avoid, so no allergen filter was applied."}
            {ac.status === "safe" && <>No ingredient is listed with <strong>{ac.allergen}</strong>, and every ingredient has clear allergen information.</>}
          </span>
        </div>
        <p className="muted small">The ‘Allergen’ column above shows what the database records for each ingredient. This application does not guarantee medical safety.</p>
      </section>

      {nav}
    </div>
  );
}
