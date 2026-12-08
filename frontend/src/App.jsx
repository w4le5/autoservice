import { Navigate, Route, Routes } from "react-router-dom";

import { useAuth } from "./AuthContext.jsx";
import GuestRoute from "./components/GuestRoute.jsx";
import Header from "./components/Header.jsx";
import ProtectedRoute from "./components/ProtectedRoute.jsx";
import StateView from "./components/StateView.jsx";
import LoginPage from "./pages/LoginPage.jsx";
import RegisterPage from "./pages/RegisterPage.jsx";
import RoleHome from "./pages/RoleHome.jsx";
import { homeFor } from "./roles.js";

function RootRedirect() {
  const { user, loading } = useAuth();
  if (loading) return <StateView loading />;
  return <Navigate to={user ? homeFor(user) : "/login"} replace />;
}

export default function App() {
  return (
    <>
      <Header />
      <main className="container">
        <Routes>
          <Route path="/" element={<RootRedirect />} />

          <Route element={<GuestRoute />}>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
          </Route>

          <Route element={<ProtectedRoute roles={["client"]} />}>
            <Route path="/client" element={<RoleHome title="Client" />} />
          </Route>
          <Route element={<ProtectedRoute roles={["mechanic"]} />}>
            <Route path="/mechanic" element={<RoleHome title="Mechanic" />} />
          </Route>
          <Route element={<ProtectedRoute roles={["admin"]} />}>
            <Route path="/admin" element={<RoleHome title="Admin" />} />
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </>
  );
}
