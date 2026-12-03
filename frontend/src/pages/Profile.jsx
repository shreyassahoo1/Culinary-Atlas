import { Link } from "react-router-dom";
import { Mail, Settings2, User } from "lucide-react";
import { useAuth } from "../context/AuthContext.jsx";

export default function Profile() {
  const { user } = useAuth();
  const joined = user.created_at ? new Date(user.created_at).toLocaleDateString(undefined, { year: "numeric", month: "long", day: "numeric" }) : null;
  return (
    <div className="container narrow">
      <section className="page-head">
        <p className="eyebrow">My Profile</p>
        <h1>{user.display_name}</h1>
      </section>
      <section className="card pad">
        <dl className="kv-grid single">
          <div className="kv"><dt><User size={14} /> Name</dt><dd>{user.display_name}</dd></div>
          <div className="kv"><dt><Mail size={14} /> E-mail</dt><dd>{user.email}</dd></div>
          <div className="kv"><dt>Dietary preference</dt><dd>{user.diet_pref}</dd></div>
          <div className="kv"><dt>Allergen to avoid</dt><dd>{user.avoid_allergen}</dd></div>
          {joined && <div className="kv"><dt>Member since</dt><dd>{joined}</dd></div>}
        </dl>
        <Link to="/profile/preferences" className="btn btn-primary"><Settings2 size={16} /> Update Preferences</Link>
      </section>
    </div>
  );
}
