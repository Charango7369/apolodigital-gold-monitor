import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { AuthProvider } from "./context/AuthContext";
import { AlertsPage } from "./pages/AlertsPage";
import { CommercialPage } from "./pages/CommercialPage";
import { DashboardPage } from "./pages/DashboardPage";
import { ExchangeRatesPage } from "./pages/ExchangeRatesPage";
import { LoginPage } from "./pages/LoginPage";
import { SelectTenantPage } from "./pages/SelectTenantPage";

export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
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
      </BrowserRouter>
    </AuthProvider>
  );
}
