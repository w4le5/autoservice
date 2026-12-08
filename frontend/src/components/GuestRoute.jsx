import { Navigate, Outlet, useLocation } from "react-router-dom";

import { useAuth } from "../AuthContext.jsx";
import { homeFor } from "../roles.js";
import StateView from "./StateView.jsx";

/** Layout route for login/register: logged-in users are sent onwards. */
export default function GuestRoute() {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) return <StateView loading />;

  if (user) {
    const target = location.state?.from?.pathname ?? homeFor(user);
    return <Navigate to={target} replace />;
  }

  return <Outlet />;
}
