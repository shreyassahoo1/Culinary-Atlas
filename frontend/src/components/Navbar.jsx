import { NavLink, Link, useNavigate } from "react-router-dom";
import { Compass, LogOut, Menu, X } from "lucide-react";
import { useState } from "react";
import { useAuth } from "../context/AuthContext.jsx";

export default function Navbar() {
  const { user, logout } = useAuth();
  const nav = useNavigate();
  const [open, setOpen] = useState(false);

  const doLogout = async () => { setOpen(false); await logout(); nav("/"); };
  const cls = ({ isActive }) => "nav-link" + (isActive ? " active" : "");

  return (
    <header className="navbar">
      <div className="navbar-inner">
        <Link to={user ? "/dashboard" : "/"} className="brand" onClick={() => setOpen(false)}>
          <Compass size={22} /> <span>Culinary Atlas</span>
        </Link>
        {user && (
          <>
            <button className="nav-toggle" aria-label="Menu" onClick={() => setOpen(!open)}>{open ? <X size={22} /> : <Menu size={22} />}</button>
            <nav className={"nav-links" + (open ? " open" : "")}>
              <NavLink to="/dashboard" className={cls} onClick={() => setOpen(false)}>Dashboard</NavLink>
              <NavLink to="/discover" className={cls} onClick={() => setOpen(false)}>Discover Dishes</NavLink>
              <NavLink to="/profile" className={cls} onClick={() => setOpen(false)}>My Profile</NavLink>
              <button className="nav-link nav-logout" onClick={doLogout}><LogOut size={16} /> Logout</button>
            </nav>
          </>
        )}
      </div>
    </header>
  );
}
