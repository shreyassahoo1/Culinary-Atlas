import { Link } from "react-router-dom";
import { LogIn, UserPlus, Wheat } from "lucide-react";

export default function Welcome() {
  return (
    <section className="hero">
      <div className="hero-text">
        <p className="eyebrow">A relational database of Indian regional cuisines</p>
        <h1>Welcome to Culinary Atlas</h1>
        <p className="lead">
          Explore fifteen celebrated dishes from across India: their states, cuisines, ingredients,
          recipes and the festivals and traditions behind them. Set your dietary preference and the
          allergen you avoid, and we will only show dishes that fit.
        </p>
        <div className="choice-grid">
          <Link to="/login" className="choice-card">
            <LogIn size={26} />
            <h3>Existing User?</h3>
            <p>Sign in with your registered e-mail and password. Your saved preferences come right back.</p>
            <span className="btn btn-primary">Login</span>
          </Link>
          <Link to="/register" className="choice-card">
            <UserPlus size={26} />
            <h3>New to Culinary Atlas?</h3>
            <p>Create a permanent account and choose your dietary and allergen preferences.</p>
            <span className="btn btn-outline">Create Account</span>
          </Link>
        </div>
      </div>
      <div className="hero-art" aria-hidden="true"><Wheat size={120} strokeWidth={1} /></div>
    </section>
  );
}
