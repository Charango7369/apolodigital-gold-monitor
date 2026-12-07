import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { Coins, Eye, EyeOff, Moon, Sun } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useSunlightMode } from "../context/ThemeContext";
import { ApiError } from "../services/http";

export function LoginPage() {
  const { login } = useAuth();
  const { sunlight, toggleSunlight } = useSunlightMode();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(email, password);
      navigate("/");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo iniciar sesión");
    } finally {
      setSubmitting(false);
    }
  };

  const cardClass = sunlight
    ? "w-full max-w-md rounded-2xl border-2 border-slate-300 bg-white p-6 shadow-xl sm:p-8"
    : "w-full max-w-md rounded-2xl border border-blue-500/25 bg-[#0d2347] p-6 shadow-2xl sm:p-8";

  const inputClass = sunlight
    ? "min-h-[52px] w-full rounded-xl border-2 border-slate-400 bg-white px-4 text-base text-[#0a1628] focus:border-[#1d4ed8] focus:outline-none"
    : "min-h-[52px] w-full rounded-xl border border-blue-400/30 bg-[#0a1628] px-4 text-base text-white focus:border-[#f0b429] focus:outline-none";

  return (
    <div
      className="flex min-h-screen flex-col items-center justify-center px-4 py-6"
      style={{
        backgroundColor: "var(--apolo-bg-canvas)",
        color: "var(--apolo-text-primary)",
      }}
    >
      <div className="mb-4 flex w-full max-w-md justify-end">
        <button
          type="button"
          onClick={toggleSunlight}
          aria-label={sunlight ? "Cambiar a modo estándar" : "Activar modo exterior bajo sol"}
          className={`inline-flex min-h-[44px] items-center gap-1.5 rounded-xl px-3.5 text-xs font-bold transition ${
            sunlight
              ? "border-2 border-[#0a1628] bg-amber-100 text-[#0a1628]"
              : "border border-blue-400/30 bg-[#0d2347] text-[#f0f6ff]"
          }`}
        >
          {sunlight ? <Moon className="h-4 w-4" /> : <Sun className="h-4 w-4 text-[#f0b429]" />}
          <span>{sunlight ? "Modo Normal" : "Modo Sol"}</span>
        </button>
      </div>

      <div className={cardClass}>
        <div className="mb-6 flex items-center gap-3">
          <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-[#f0b429] text-[#0a1628]">
            <Coins className="h-6 w-6" />
          </div>
          <div>
            <h1 className="font-display text-xl font-extrabold tracking-tight">
              ApoloDigital Gold Monitor
            </h1>
            <p className="text-xs font-medium" style={{ color: "var(--apolo-text-muted)" }}>
              Plataforma SaaS · Mercado Bolivia
            </p>
          </div>
        </div>

        <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
          <div>
            <label
              htmlFor="email"
              className="mb-1.5 block text-sm font-semibold"
              style={{ color: "var(--apolo-text-secondary)" }}
            >
              Correo electrónico
            </label>
            <input
              id="email"
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className={inputClass}
              placeholder="usuario@empresa.bo"
            />
          </div>

          <div>
            <label
              htmlFor="password"
              className="mb-1.5 block text-sm font-semibold"
              style={{ color: "var(--apolo-text-secondary)" }}
            >
              Contraseña
            </label>
            <div className="relative">
              <input
                id="password"
                type={showPassword ? "text" : "password"}
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className={`${inputClass} pr-12`}
              />
              <button
                type="button"
                onClick={() => setShowPassword((v) => !v)}
                aria-label={showPassword ? "Ocultar contraseña" : "Mostrar contraseña"}
                className={`absolute right-1.5 top-1/2 flex h-11 w-11 -translate-y-1/2 items-center justify-center rounded-xl transition ${
                  sunlight
                    ? "text-slate-700 hover:bg-slate-100"
                    : "text-[#c8deff] hover:bg-blue-500/20 hover:text-white"
                }`}
              >
                {showPassword ? <EyeOff className="h-5 w-5" /> : <Eye className="h-5 w-5" />}
              </button>
            </div>
          </div>

          {error && (
            <div
              role="alert"
              className="rounded-xl border-2 border-rose-500/60 bg-rose-500/15 px-4 py-3 text-sm font-semibold text-rose-400"
            >
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="min-h-[52px] w-full rounded-xl bg-[#1a4fd6] px-4 text-base font-bold text-white shadow-lg transition hover:bg-[#3b82f6] active:scale-[0.99] disabled:opacity-60"
          >
            {submitting ? "Ingresando..." : "Iniciar Sesión"}
          </button>
        </form>
      </div>
    </div>
  );
}
