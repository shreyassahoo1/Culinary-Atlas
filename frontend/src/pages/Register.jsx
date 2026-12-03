import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";
import PrefFields, { Field } from "../components/PrefFields.jsx";

const EMAIL_RE = /^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$/i;

export default function Register() {
  const { register } = useAuth();
  const nav = useNavigate();
  const [f, setF] = useState({ display_name: "", email: "", password: "", confirm_password: "", diet_pref: "Any", avoid_allergen: "None", consent: false });
  const [errors, setErrors] = useState({});
  const [banner, setBanner] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (v) => setF((s) => ({ ...s, [k]: v }));

  const validate = () => {
    const e = {};
    if (!/^[A-Za-z][A-Za-z .'\-]{1,39}$/.test(f.display_name.trim())) e.display_name = "Name must be 2-40 characters: letters, spaces and . ' - only.";
    if (f.email.length > 60 || !EMAIL_RE.test(f.email.trim())) e.email = "Enter a valid e-mail address.";
    if (f.password.length < 8 || !/[A-Za-z]/.test(f.password) || !/\d/.test(f.password)) e.password = "At least 8 characters, with letters and digits.";
    if (f.password !== f.confirm_password) e.confirm_password = "Passwords do not match.";
    if (!f.consent) e.consent = "Please accept the privacy consent to continue.";
    return e;
  };

  const submit = async (ev) => {
    ev.preventDefault();
    setBanner("");
    const local = validate();
    setErrors(local);
    if (Object.keys(local).length) { setBanner("Please correct the highlighted fields."); return; }
    setBusy(true);
    try {
      await register({ ...f, display_name: f.display_name.trim(), email: f.email.trim() });
      nav("/dashboard", { replace: true });
    } catch (err) {
      setErrors(err.fields || {});
      setBanner(err.message);
    } finally { setBusy(false); }
  };

  return (
    <section className="auth-wrap">
      <form className="card auth-card wide" onSubmit={submit} noValidate>
        <h2>Create your account</h2>
        <p className="muted">Your account is stored permanently, so you can sign back in any time.</p>
        {banner && <div className="alert alert-error" role="alert">{banner}</div>}
        <div className="form-grid">
          <Field label="Full name" error={errors.display_name}>
            <input maxLength={40} autoComplete="name" value={f.display_name} onChange={(e) => set("display_name")(e.target.value)} />
          </Field>
          <Field label="E-mail address" error={errors.email}>
            <input type="email" maxLength={60} autoComplete="email" value={f.email} onChange={(e) => set("email")(e.target.value)} />
          </Field>
          <Field label="Password" error={errors.password} help="At least 8 characters, including letters and digits.">
            <input type="password" autoComplete="new-password" value={f.password} onChange={(e) => set("password")(e.target.value)} />
          </Field>
          <Field label="Confirm password" error={errors.confirm_password}>
            <input type="password" autoComplete="new-password" value={f.confirm_password} onChange={(e) => set("confirm_password")(e.target.value)} />
          </Field>
          <PrefFields diet={f.diet_pref} allergen={f.avoid_allergen} onDiet={set("diet_pref")} onAllergen={set("avoid_allergen")} errors={errors} />
        </div>
        <label className="check">
          <input type="checkbox" checked={f.consent} onChange={(e) => set("consent")(e.target.checked)} />
          <span>I consent to Culinary Atlas storing my name, e-mail and food preferences to personalise my results.</span>
        </label>
        {errors.consent && <span className="field-error">{errors.consent}</span>}
        <button className="btn btn-primary btn-block" disabled={busy}>{busy ? "Creating account…" : "Create Account"}</button>
        <p className="muted center">Already registered? <Link to="/login">Login</Link></p>
      </form>
    </section>
  );
}
