import { lazy, Suspense } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { AuthProvider } from "./context/AuthContext";
import { TenantProvider } from "./context/TenantContext";
import { ThemeProvider } from "./context/ThemeContext";
import { DashboardPage } from "./pages/DashboardPage";
import { LoginPage } from "./pages/LoginPage";

const AccountPage = lazy(() =>
  import("./pages/AccountPage").then((m) => ({ default: m.AccountPage })),
);
const AdminTenantsPage = lazy(() =>
  import("./pages/AdminTenantsPage").then((m) => ({ default: m.AdminTenantsPage })),
);
const AlertsPage = lazy(() =>
  import("./pages/AlertsPage").then((m) => ({ default: m.AlertsPage })),
);
const CommercialPage = lazy(() =>
  import("./pages/CommercialPage").then((m) => ({ default: m.CommercialPage })),
);
const ExchangeRatesPage = lazy(() =>
  import("./pages/ExchangeRatesPage").then((m) => ({ default: m.ExchangeRatesPage })),
);
const HistoryPage = lazy(() =>
  import("./pages/HistoryPage").then((m) => ({ default: m.HistoryPage })),
);
const PlatformPage = lazy(() =>
  import("./pages/PlatformPage").then((m) => ({ default: m.PlatformPage })),
);
const SelectTenantPage = lazy(() =>
  import("./pages/SelectTenantPage").then((m) => ({ default: m.SelectTenantPage })),
);

function RouteFallback() {
  return (
    <div
      className="flex min-h-screen items-center justify-center px-4 text-sm font-medium"
      style={{
        backgroundColor: "var(--apolo-bg-canvas)",
        color: "var(--apolo-text-muted)",
      }}
    >
      Cargando vista...
    </div>
  );
}

export function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <TenantProvider>
          <BrowserRouter>
          <Suspense fallback={<RouteFallback />}>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route
                path="/select-tenant"
                element={
                  <ProtectedRoute requireTenant={false}>
                    <SelectTenantPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/"
                element={
                  <ProtectedRoute>
                    <DashboardPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/simulate"
                element={
                  <ProtectedRoute>
                    <CommercialPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/history"
                element={
                  <ProtectedRoute>
                    <HistoryPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/account"
                element={
                  <ProtectedRoute>
                    <AccountPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/admin/tenants"
                element={
                  <ProtectedRoute>
                    <AdminTenantsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/platform"
                element={
                  <ProtectedRoute requireTenant={false}>
                    <PlatformPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/exchange-rates"
                element={
                  <ProtectedRoute>
                    <ExchangeRatesPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/alerts"
                element={
                  <ProtectedRoute>
                    <AlertsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/commercial"
                element={
                  <ProtectedRoute>
                    <CommercialPage />
                  </ProtectedRoute>
                }
              />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Suspense>
        </BrowserRouter>
        </TenantProvider>
      </AuthProvider>
    </ThemeProvider>
  );
}
