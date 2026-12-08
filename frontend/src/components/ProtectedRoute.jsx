import { Navigate, Outlet, useLocation } from "react-router-dom";

import { useAuth } from "../AuthContext.jsx";
import { homeFor } from "../roles.js";
import StateView from "./StateView.jsx";

/**
 * Layout route that requires a logged-in user.
 * If `roles` is given and the user's role is not in it, the user is sent to
 * the home page of their own role.
 */
export default function ProtectedRoute({ roles }) {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) return <StateView loading />;

  if (!user) {
    return <Navigate to="/login" replace state={{ from: location }} />;
  }

  if (roles && !roles.includes(user.role)) {
    return <Navigate to={homeFor(user)} replace />;
  }

  return <Outlet />;
}
