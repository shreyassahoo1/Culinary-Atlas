import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";
import { Field } from "../components/PrefFields.jsx";

export default function Login() {
  const { login } = useAuth();
  const nav = useNavigate();
  const loc = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    if (!email.trim() || !password) { setError("Enter your e-mail and password."); return; }
    setBusy(true);
    try {
      await login(email.trim(), password);
      nav(loc.state?.from || "/dashboard", { replace: true });
    } catch (err) {
      setError(err.message);
    } finally { setBusy(false); }
  };

  return (
    <section className="auth-wrap">
      <form className="card auth-card" onSubmit={submit} noValidate>
        <h2>Welcome back</h2>
        <p className="muted">Sign in to your Culinary Atlas account.</p>
        {error && <div className="alert alert-error" role="alert">{error}</div>}
        <Field label="E-mail address">
          <input type="email" autoComplete="email" maxLength={60} value={email} onChange={(e) => setEmail(e.target.value)} />
        </Field>
        <Field label="Password">
          <input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
        <button className="btn btn-primary btn-block" disabled={busy}>{busy ? "Signing in…" : "Login"}</button>
        <p className="muted center">New here? <Link to="/register">Create an account</Link></p>
      </form>
    </section>
  );
}
