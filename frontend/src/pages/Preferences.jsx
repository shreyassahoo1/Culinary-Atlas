import { useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";
import PrefFields, { Field } from "../components/PrefFields.jsx";

export default function Preferences() {
  const { user, saveProfile } = useAuth();
  const [name, setName] = useState(user.display_name);
  const [diet, setDiet] = useState(user.diet_pref);
  const [allergen, setAllergen] = useState(user.avoid_allergen);
  const [errors, setErrors] = useState({});
  const [msg, setMsg] = useState({ type: "", text: "" });
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true); setMsg({ type: "", text: "" }); setErrors({});
    try {
      await saveProfile({ display_name: name.trim(), diet_pref: diet, avoid_allergen: allergen });
      setMsg({ type: "ok", text: "Your preferences have been saved to your account." });
    } catch (err) {
      setErrors(err.fields || {});
      setMsg({ type: "error", text: err.message });
    } finally { setBusy(false); }
  };

  return (
    <div className="container narrow">
      <section className="page-head">
        <p className="eyebrow">My Profile</p>
        <h1>Update Dietary Preferences</h1>
      </section>
      <form className="card pad" onSubmit={submit} noValidate>
        {msg.text && <div className={"alert " + (msg.type === "ok" ? "alert-ok" : "alert-error")} role="status">{msg.text}</div>}
        <div className="form-grid">
          <Field label="Full name" error={errors.display_name}>
            <input maxLength={40} value={name} onChange={(e) => setName(e.target.value)} />
          </Field>
          <PrefFields diet={diet} allergen={allergen} onDiet={setDiet} onAllergen={setAllergen} errors={errors} />
        </div>
        <div className="detail-nav">
          <button className="btn btn-primary" disabled={busy}>{busy ? "Saving…" : "Save Preferences"}</button>
          <Link to="/profile" className="btn btn-outline">Back to My Profile</Link>
        </div>
      </form>
    </div>
  );
}
