import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

const STORAGE_KEY = "apolo_sunlight_mode";

interface ThemeContextValue {
  sunlight: boolean;
  toggleSunlight: () => void;
  setSunlight: (enabled: boolean) => void;
}

const ThemeContext = createContext<ThemeContextValue | undefined>(undefined);

function readInitialSunlight(): boolean {
  try {
    return localStorage.getItem(STORAGE_KEY) === "1";
  } catch {
    return false;
  }
}

/** Proveedor de tema dual: Estándar ApoloDigital (#0a1628) y Modo Exterior bajo luz solar. */
export function ThemeProvider({ children }: { children: ReactNode }) {
  const [sunlight, setSunlight] = useState<boolean>(readInitialSunlight);

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, sunlight ? "1" : "0");
    } catch {
      // Ignorar si el navegador bloquea storage local
    }
    document.documentElement.dataset.theme = sunlight ? "sunlight" : "apolo";
  }, [sunlight]);

  const toggleSunlight = () => setSunlight((prev) => !prev);

  return (
    <ThemeContext.Provider value={{ sunlight, toggleSunlight, setSunlight }}>
      {children}
    </ThemeContext.Provider>
  );
}

/** Hook seguro para leer y alternar el Modo Exterior desde cualquier pantalla. */
export function useSunlightMode(): ThemeContextValue {
  const ctx = useContext(ThemeContext);
  if (!ctx) {
    return {
      sunlight: false,
      toggleSunlight: () => undefined,
      setSunlight: () => undefined,
    };
  }
  return ctx;
}
