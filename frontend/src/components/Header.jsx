import { useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";

import { useAuth } from "../AuthContext.jsx";
import { NAV_BY_ROLE } from "../roles.js";

export default function Header() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);

  async function handleLogout() {
    setBusy(true);
    await logout();
    setBusy(false);
    navigate("/login", { replace: true });
  }

  const links = user ? (NAV_BY_ROLE[user.role] ?? []) : [];

  return (
    <header className="container">
      <nav>
        <ul>
          <li>
            <Link to="/" className="contrast">
              <strong>Car Service</strong>
            </Link>
          </li>
          {links.map((link) => (
            <li key={link.to}>
              <NavLink to={link.to}>{link.label}</NavLink>
            </li>
          ))}
        </ul>
        <ul>
          {user ? (
            <>
              <li>
                {user.username} ({user.role})
              </li>
              <li>
                <button
                  type="button"
                  className="secondary outline"
                  onClick={handleLogout}
                  disabled={busy}
                >
                  Log out
                </button>
              </li>
            </>
          ) : (
            <>
              <li>
                <NavLink to="/login">Log in</NavLink>
              </li>
              <li>
                <NavLink to="/register">Register</NavLink>
              </li>
            </>
          )}
        </ul>
      </nav>
    </header>
  );
}
