import { ReactNode, useEffect } from "react";
import { HashRouter, Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { AuthProvider, useAuth } from "./auth/AuthContext";
import AppShell from "./layout/AppShell";
import LoginPage from "./pages/LoginPage";
import HomePage from "./pages/HomePage";
import DashboardPage from "./pages/DashboardPage";
import DigiproyConnectionPage from "./pages/DigiproyConnectionPage";
import FormatosMenuPage from "./pages/formatos/FormatosMenuPage";
import CalibracionPage from "./pages/formatos/CalibracionPage";
import ModuloPlaceholderPage from "./pages/formatos/ModuloPlaceholderPage";

function RequireAuth({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth();
  const loc = useLocation();
  if (loading) {
    return (
      <div style={{ padding: "2rem", textAlign: "center", fontFamily: "sans-serif" }}>
        Cargando sesión…
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace state={{ from: loc.pathname }} />;
  return <>{children}</>;
}

function LoginGate() {
  const { user, loading } = useAuth();
  const nav = useNavigate();
  useEffect(() => {
    if (!loading && user) nav("/", { replace: true });
  }, [user, loading, nav]);
  if (loading) {
    return (
      <div style={{ padding: "2rem", textAlign: "center", fontFamily: "DM Sans, sans-serif" }}>
        Cargando…
      </div>
    );
  }
  if (user) return null;
  return <LoginPage />;
}

export default function App() {
  return (
    <HashRouter>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<LoginGate />} />
          <Route
            path="/"
            element={
              <RequireAuth>
                <AppShell>
                  <HomePage />
                </AppShell>
              </RequireAuth>
            }
          />
          <Route
            path="/dashboard"
            element={
              <RequireAuth>
                <AppShell>
                  <DashboardPage />
                </AppShell>
              </RequireAuth>
            }
          />
          <Route
            path="/config/digiproy"
            element={
              <RequireAuth>
                <AppShell>
                  <DigiproyConnectionPage />
                </AppShell>
              </RequireAuth>
            }
          />
          <Route
            path="/formatos"
            element={
              <RequireAuth>
                <AppShell>
                  <FormatosMenuPage />
                </AppShell>
              </RequireAuth>
            }
          />
          <Route
            path="/formatos/calibracion"
            element={
              <RequireAuth>
                <AppShell>
                  <CalibracionPage />
                </AppShell>
              </RequireAuth>
            }
          />
          <Route
            path="/formatos/:modulo"
            element={
              <RequireAuth>
                <AppShell>
                  <ModuloPlaceholderPage />
                </AppShell>
              </RequireAuth>
            }
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AuthProvider>
    </HashRouter>
  );
}
