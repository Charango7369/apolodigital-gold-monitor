import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { FreshnessBadge } from "../components/FreshnessBadge";
import { KaratTable } from "../components/KaratTable";
import { Layout } from "../components/Layout";
import { CommercialPage } from "../pages/CommercialPage";
import { HistoryPage } from "../pages/HistoryPage";
import { LoginPage } from "../pages/LoginPage";
import { AuthProvider } from "../context/AuthContext";
import { ThemeProvider } from "../context/ThemeContext";

describe("Gold Monitor Frontend Components", () => {
  it("renders explicit freshness states including STALE warning", () => {
    const { rerender } = render(<FreshnessBadge status="FRESH" ageSeconds={300} />);
    expect(screen.getByTestId("freshness-badge")).toHaveTextContent("Vigente (5 min)");

    rerender(<FreshnessBadge status="MARKET_CLOSED" ageSeconds={3600} />);
    expect(screen.getByTestId("freshness-badge")).toHaveTextContent("Mercado cerrado");

    rerender(<FreshnessBadge status="STALE" ageSeconds={2400} />);
    expect(screen.getByTestId("freshness-badge")).toHaveTextContent("Dato obsoleto (40 min");
  });

  it("renders karat breakdown table and measured purity", () => {
    render(
      <KaratTable
        items={[
          {
            code: "24K",
            purity_factor: "1.0000",
            is_measured: false,
            price_bob_per_gram: "1440.68",
            price_bob_per_gram_exact: "1440.6751",
          },
          {
            code: "MEASURED",
            purity_factor: "0.8950",
            is_measured: true,
            price_bob_per_gram: "1289.40",
            price_bob_per_gram_exact: "1289.4042",
          },
        ]}
      />,
    );
    expect(screen.getAllByText("24K").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("Bs 1440.68").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("Pureza Medida").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("Bs 1289.40").length).toBeGreaterThanOrEqual(1);
  });

  it("renders login form cleanly", () => {
    vi.stubGlobal("fetch", vi.fn());
    render(
      <AuthProvider>
        <MemoryRouter>
          <LoginPage />
        </MemoryRouter>
      </AuthProvider>,
    );
    expect(screen.getByLabelText("Correo electrónico")).toBeInTheDocument();
    expect(screen.getByLabelText("Contraseña")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Iniciar Sesión" })).toBeInTheDocument();
  });

  it("renders mobile bottom navigation and toggles sunlight mode", () => {
    vi.stubGlobal("fetch", vi.fn());
    render(
      <ThemeProvider>
        <AuthProvider>
          <MemoryRouter>
            <Layout>
              <div>Contenido de prueba</div>
            </Layout>
          </MemoryRouter>
        </AuthProvider>
      </ThemeProvider>,
    );

    const mobileNav = screen.getByRole("navigation", { name: "Navegación móvil" });
    expect(mobileNav).toHaveTextContent("Inicio");
    expect(mobileNav).toHaveTextContent("Simular");
    expect(mobileNav).toHaveTextContent("Alertas");
    expect(mobileNav).toHaveTextContent("Historial");
    expect(mobileNav).toHaveTextContent("Cuenta");

    const toggleBtn = screen.getByRole("button", { name: "Activar modo exterior bajo sol" });
    fireEvent.click(toggleBtn);
    expect(document.documentElement.dataset.theme).toBe("sunlight");
  });

  it("renders mobile-first simulator controls with decimal keyboard and calculates result", async () => {
    const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes("/auth/me")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              id: "u1",
              email: "op@apolo.bo",
              full_name: "Operador",
              is_platform_admin: false,
              active_tenant_id: "t1",
              memberships: [
                {
                  tenant_id: "t1",
                  tenant_slug: "apolo",
                  commercial_name: "Apolo",
                  city_focus: "La Paz",
                  role: "OWNER",
                },
              ],
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      if (url.includes("/commercial/simulations")) {
        return Promise.resolve(
          new Response(JSON.stringify([]), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      if (url.includes("/commercial/calculate")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              operation_side: "BUY",
              city_context: "LA_PAZ",
              weight_grams: "10.0000",
              karat_code: "18K",
              purity_factor_used: "0.7500",
              pure_equivalent_grams: "7.5000",
              spot_oz_usd: "3795.15",
              exchange_rate: {
                mode: "OFFICIAL_BCB",
                rate_bob_per_usd: "12.090000",
                source_label: "BCB Oficial",
              },
              theoretical_gram_bob: "1106.42",
              margin_pct: "2.00",
              total_bob: "10842.92",
              total_bob_exact: "10842.9160",
              quote_captured_at_utc: "2026-12-05T12:00:00Z",
              is_stale: false,
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      return Promise.resolve(new Response("{}", { status: 200 }));
    });
    vi.stubGlobal("fetch", fetchMock);
    localStorage.setItem("goldmonitor_access_token", "test-token");

    render(
      <ThemeProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={["/simulate?side=BUY"]}>
            <CommercialPage />
          </MemoryRouter>
        </AuthProvider>
      </ThemeProvider>,
    );

    const weightInput = screen.getByLabelText("Peso bruto (gramos)");
    expect(weightInput).toHaveAttribute("inputmode", "decimal");
    expect(screen.getByRole("button", { name: "COMPRA" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "La Paz" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "18K" })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "CALCULAR PRECIO" }));

    await waitFor(() => {
      expect(screen.getByTestId("simulation-result")).toHaveTextContent("Bs 10842.92");
    });

    localStorage.removeItem("goldmonitor_access_token");
  });

  it("renders HistoryPage mobile cards with search and filters", async () => {
    const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes("/auth/me")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              id: "u1",
              email: "op@apolo.bo",
              full_name: "Operador",
              is_platform_admin: false,
              active_tenant_id: "t1",
              memberships: [
                {
                  tenant_id: "t1",
                  tenant_slug: "apolo",
                  commercial_name: "Apolo",
                  city_focus: "La Paz",
                  role: "OWNER",
                },
              ],
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      if (url.includes("/commercial/simulations")) {
        return Promise.resolve(
          new Response(
            JSON.stringify([
              {
                id: "s1",
                operation_side: "BUY",
                city_context: "LA_PAZ",
                weight_grams: "10.0000",
                karat_code: "18K",
                purity_factor_used: "0.7500",
                pure_equivalent_grams: "7.5000",
                spot_oz_usd_used: "3795.15",
                exchange_rate_mode_used: "OFFICIAL_BCB",
                exchange_rate_used: "12.090000",
                theoretical_gram_bob: "1106.42",
                margin_pct: "2.00",
                total_bob: "10842.92",
                notes: "Lote Don Carlos",
                created_at_utc: "2026-12-05T12:00:00Z",
              },
            ]),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      return Promise.resolve(new Response("{}", { status: 200 }));
    });
    vi.stubGlobal("fetch", fetchMock);
    localStorage.setItem("goldmonitor_access_token", "test-token");

    render(
      <ThemeProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={["/history"]}>
            <HistoryPage />
          </MemoryRouter>
        </AuthProvider>
      </ThemeProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("Bs 10842.92")).toBeInTheDocument();
    });
    expect(screen.getByLabelText("Buscar simulaciones")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Compra" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Re-cotizar con precios actuales" })).toBeInTheDocument();

    localStorage.removeItem("goldmonitor_access_token");
  });
});
