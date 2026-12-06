import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { FreshnessBadge } from "../components/FreshnessBadge";
import { KaratTable } from "../components/KaratTable";
import { Layout } from "../components/Layout";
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
    expect(screen.getByText("24K")).toBeInTheDocument();
    expect(screen.getByText("Bs 1440.68")).toBeInTheDocument();
    expect(screen.getByText("Pureza Medida")).toBeInTheDocument();
    expect(screen.getByText("Bs 1289.40")).toBeInTheDocument();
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
});
