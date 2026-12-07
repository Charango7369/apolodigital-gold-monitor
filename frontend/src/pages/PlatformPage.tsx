import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Navigate } from "react-router-dom";
import {
  Building2,
  Crown,
  Eye,
  EyeOff,
  FileText,
  KeyRound,
  LayoutDashboard,
  Plus,
  Shield,
  Users,
  X,
} from "lucide-react";
import { Layout } from "../components/Layout";
import { useAuth } from "../context/AuthContext";
import { useTenant } from "../context/TenantContext";
import { useSunlightMode } from "../context/ThemeContext";
import { ApiError } from "../services/http";
import { planService } from "../services/planService";
import {
  platformService,
  type PlatformAuditLog,
  type PlatformMetrics,
  type PlatformTenantCreateResponse,
  type PlatformTenantSummary,
  type PlatformUser,
} from "../services/platformService";
import type { CityFocus, PlanCatalog, PlanCode } from "../types/api";

type TabId = "dashboard" | "tenants" | "users" | "plans" | "audit";

export function PlatformPage() {
  const { token, user } = useAuth();
  const { isPlatformAdmin } = useTenant();
  const { sunlight } = useSunlightMode();

  const [tab, setTab] = useState<TabId>("dashboard");
  const [metrics, setMetrics] = useState<PlatformMetrics | null>(null);
  const [tenants, setTenants] = useState<PlatformTenantSummary[]>([]);
  const [users, setUsers] = useState<PlatformUser[]>([]);
  const [plans, setPlans] = useState<PlanCatalog[]>([]);
  const [logs, setLogs] = useState<PlatformAuditLog[]>([]);
  const [search, setSearch] = useState("");
  const [error, setError] = useState<string | null>(null);

  const [showCreate, setShowCreate] = useState(false);
  const [slug, setSlug] = useState("");
  const [slugTouched, setSlugTouched] = useState(false);
  const [commercialName, setCommercialName] = useState("");

  const toSlug = (text: string) =>
    text
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "");
  const [legalName, setLegalName] = useState("");
  const [cityFocus, setCityFocus] = useState<CityFocus>("La Paz");
  const [planCode, setPlanCode] = useState<PlanCode>("PRO");
  const [ownerName, setOwnerName] = useState("");
  const [ownerEmail, setOwnerEmail] = useState("");
  const [createdResult, setCreatedResult] = useState<PlatformTenantCreateResponse | null>(null);

  const [userTenantFilter, setUserTenantFilter] = useState("");
  const [resetTarget, setResetTarget] = useState<PlatformUser | null>(null);
  const [resetMode, setResetMode] = useState<"auto" | "manual">("auto");
  const [manualPassword, setManualPassword] = useState("");
  const [showManualPassword, setShowManualPassword] = useState(false);
  const [resetBusy, setResetBusy] = useState(false);
  const [resetError, setResetError] = useState<string | null>(null);
  const [resetSuccess, setResetSuccess] = useState<{
    email: string;
    message: string;
    temporary_password?: string | null;
  } | null>(null);

  const loadAll = useCallback(async () => {
    if (!token || !user?.is_platform_admin) return;
    setError(null);
    try {
      const [m, t, u, p, l] = await Promise.all([
        platformService.getMetrics(token),
        platformService.listTenants(token, search.trim() || undefined),
        platformService.listUsers(token, userTenantFilter || undefined),
        planService.listPlans(),
        platformService.listAuditLogs(token),
      ]);
      setMetrics(m);
      setTenants(t);
      setUsers(u);
      setPlans(p);
      setLogs(l);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Error cargando módulo /platform");
    }
  }, [token, user?.is_platform_admin, search, userTenantFilter]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  if (!user?.is_platform_admin && !isPlatformAdmin) {
    return <Navigate to="/" replace />;
  }

  const handleCreateTenant = async (e: FormEvent) => {
    e.preventDefault();
    if (!token) return;
    setError(null);
    setCreatedResult(null);
    try {
      const normalizedSlug = toSlug(slug || commercialName);
      const res = await platformService.createTenant(token, {
        slug: normalizedSlug,
        commercial_name: commercialName,
        legal_name: legalName || commercialName,
        city_focus: cityFocus,
        plan_code: planCode,
        owner_full_name: ownerName,
        owner_email: ownerEmail,
      });
      setCreatedResult(res);
      setSlug("");
      setSlugTouched(false);
      setCommercialName("");
      setLegalName("");
      setOwnerName("");
      setOwnerEmail("");
      setShowCreate(false);
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "No se pudo crear la empresa");
    }
  };

  const handleSuspendOrReactivate = async (t: PlatformTenantSummary) => {
    if (!token) return;
    const isSuspended = t.status === "SUSPENDED" || !t.is_active;
    const reason = window.prompt(
      isSuspended
        ? `Motivo para reactivar ${t.commercial_name} (mín. 5 caracteres):`
        : `Motivo para suspender ${t.commercial_name} (mín. 5 caracteres):`,
      isSuspended ? "Pago regularizado" : "Falta de pago / revisión administrativa",
    );
    if (!reason || reason.trim().length < 5) return;
    setError(null);
    try {
      if (isSuspended) {
        await platformService.reactivateTenant(token, t.id, reason.trim());
      } else {
        await platformService.suspendTenant(token, t.id, reason.trim());
      }
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Operación fallida");
    }
  };

  const cardClass = sunlight
    ? "rounded-2xl border-2 border-slate-300 bg-white p-4 shadow-sm"
    : "rounded-2xl border border-blue-500/25 bg-[#0d2347] p-4";

  const inputClass = sunlight
    ? "min-h-[48px] w-full rounded-xl border-2 border-slate-400 bg-white px-3 text-sm text-[#0a1628]"
    : "min-h-[48px] w-full rounded-xl border border-blue-400/30 bg-[#0a1628] px-3 text-sm text-white";

  const tabs: { id: TabId; label: string; icon: typeof Shield }[] = [
    { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
    { id: "tenants", label: "Tenants", icon: Building2 },
    { id: "users", label: "Usuarios", icon: Users },
    { id: "plans", label: "Planes", icon: Crown },
    { id: "audit", label: "Auditoría", icon: FileText },
  ];

  return (
    <Layout>
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <Shield className="h-6 w-6 text-[#f0b429]" />
            <div>
              <h1 className="font-display text-xl font-extrabold md:text-2xl">
                SuperAdmin de Plataforma
              </h1>
              <p className="text-xs" style={{ color: "var(--apolo-text-muted)" }}>
                Gobierno multi-tenant protegido por RLS
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => {
              setTab("tenants");
              setShowCreate((v) => !v);
            }}
            className="inline-flex min-h-[48px] items-center gap-1.5 rounded-xl bg-[#1a4fd6] px-4 text-xs font-bold text-white"
          >
            <Plus className="h-4 w-4" />
            Nueva Empresa
          </button>
        </div>

        {/* Sub-navegación del módulo /platform */}
        <div className="flex gap-2 overflow-x-auto pb-1">
          {tabs.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              onClick={() => setTab(id)}
              className={`inline-flex min-h-[44px] shrink-0 items-center gap-1.5 rounded-xl px-3.5 text-xs font-bold transition ${
                tab === id
                  ? "bg-[#f0b429] text-[#0a1628]"
                  : sunlight
                    ? "border border-slate-300 bg-white text-slate-700"
                    : "border border-blue-500/20 bg-[#0d2347] text-[#c8deff]"
              }`}
            >
              <Icon className="h-4 w-4" />
              {label}
            </button>
          ))}
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-2xl border-2 border-rose-500/60 bg-rose-500/15 p-3.5 text-sm font-semibold text-rose-400"
          >
            {error}
          </div>
        )}

        {createdResult && (
          <div className="rounded-2xl border-2 border-emerald-500 bg-emerald-500/15 p-4 text-sm">
            <p className="font-bold text-emerald-400">
              Empresa "{createdResult.tenant.commercial_name}" creada con OWNER inicial
            </p>
            <p className="mt-1 font-mono text-xs">
              Email: {createdResult.owner_email}
              {createdResult.temporary_password
                ? ` · Contraseña temporal: ${createdResult.temporary_password}`
                : ""}
            </p>
          </div>
        )}

        {tab === "dashboard" && metrics && (
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <div className={cardClass}>
                <span className="text-xs opacity-70">Total Empresas</span>
                <p className="mt-1 font-mono text-2xl font-extrabold">{metrics.total_tenants}</p>
              </div>
              <div className={cardClass}>
                <span className="text-xs opacity-70">Activas</span>
                <p className="mt-1 font-mono text-2xl font-extrabold text-emerald-400">
                  {metrics.active_tenants}
                </p>
              </div>
              <div className={cardClass}>
                <span className="text-xs opacity-70">Suspendidas</span>
                <p className="mt-1 font-mono text-2xl font-extrabold text-rose-400">
                  {metrics.suspended_tenants}
                </p>
              </div>
              <div className={cardClass}>
                <span className="text-xs opacity-70">Usuarios Globales</span>
                <p className="mt-1 font-mono text-2xl font-extrabold text-[#f0b429]">
                  {metrics.total_users}
                </p>
              </div>
            </div>

            <div className={cardClass}>
              <h2 className="font-display mb-2 text-sm font-bold uppercase">
                Distribución por Planes
              </h2>
              <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                {Object.entries(metrics.plan_distribution).map(([code, count]) => (
                  <div key={code} className="rounded-xl bg-black/15 p-3 text-center">
                    <span className="block text-xs font-bold">{code}</span>
                    <strong className="font-mono text-lg">{count}</strong>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {tab === "tenants" && (
          <div className="space-y-4">
            {showCreate && (
              <form onSubmit={(e) => void handleCreateTenant(e)} className={`${cardClass} space-y-3`}>
                <h2 className="font-display text-sm font-bold uppercase">
                  Alta Atómica de Empresa + OWNER
                </h2>
                <div className="grid gap-3 md:grid-cols-3">
                  <input
                    required
                    placeholder="Nombre comercial (ej. Giros Mapiri)"
                    value={commercialName}
                    onChange={(e) => {
                      const val = e.target.value;
                      setCommercialName(val);
                      if (!slugTouched) setSlug(toSlug(val));
                    }}
                    className={inputClass}
                  />
                  <input
                    required
                    placeholder="Slug URL (ej. giros-mapiri)"
                    value={slug}
                    onChange={(e) => {
                      setSlugTouched(true);
                      setSlug(toSlug(e.target.value));
                    }}
                    className={inputClass}
                  />
                  <input
                    placeholder="Razón social"
                    value={legalName}
                    onChange={(e) => setLegalName(e.target.value)}
                    className={inputClass}
                  />
                  <select
                    value={cityFocus}
                    onChange={(e) => setCityFocus(e.target.value as CityFocus)}
                    className={inputClass}
                  >
                    <option value="La Paz">La Paz</option>
                    <option value="Apolo">Apolo</option>
                    <option value="Mapiri">Mapiri</option>
                    <option value="Guanay">Guanay</option>
                    <option value="Teoponte">Teoponte</option>
                    <option value="Otro">Otro</option>
                  </select>
                  <select
                    value={planCode}
                    onChange={(e) => setPlanCode(e.target.value as PlanCode)}
                    className={inputClass}
                  >
                    <option value="FREE">FREE</option>
                    <option value="BASIC">BASIC</option>
                    <option value="PRO">PRO</option>
                    <option value="ENTERPRISE">ENTERPRISE</option>
                  </select>
                  <input
                    required
                    placeholder="Nombre completo OWNER"
                    value={ownerName}
                    onChange={(e) => setOwnerName(e.target.value)}
                    className={inputClass}
                  />
                  <input
                    required
                    type="email"
                    placeholder="Email OWNER"
                    value={ownerEmail}
                    onChange={(e) => setOwnerEmail(e.target.value)}
                    className={`${inputClass} md:col-span-2`}
                  />
                  <button
                    type="submit"
                    className="min-h-[48px] rounded-xl bg-[#f0b429] px-4 text-sm font-extrabold text-[#0a1628]"
                  >
                    Crear Empresa
                  </button>
                </div>
              </form>
            )}

            <input
              type="search"
              placeholder="Buscar empresa por nombre o slug..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className={inputClass}
            />

            <div className="grid gap-3 md:grid-cols-2">
              {tenants.map((t) => (
                <article key={t.id} className={`${cardClass} space-y-3`}>
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="font-display text-base font-bold">{t.commercial_name}</p>
                      <p className="text-xs" style={{ color: "var(--apolo-text-muted)" }}>
                        {t.slug} · {t.city_focus} · {t.users_count} usr · {t.alerts_count} alertas
                      </p>
                    </div>
                    <span
                      className={`rounded-lg px-2.5 py-1 text-xs font-extrabold ${
                        t.status === "ACTIVE"
                          ? "bg-emerald-500/20 text-emerald-400"
                          : "bg-rose-500/20 text-rose-400"
                      }`}
                    >
                      {t.status}
                    </span>
                  </div>

                  <div className="grid grid-cols-3 gap-2">
                    <select
                      aria-label={`Plan ${t.commercial_name}`}
                      value={t.plan_code}
                      onChange={(e) =>
                        token &&
                        void platformService
                          .updateTenantPlan(token, t.id, e.target.value as PlanCode)
                          .then(loadAll)
                      }
                      className={inputClass}
                    >
                      <option value="FREE">FREE</option>
                      <option value="BASIC">BASIC</option>
                      <option value="PRO">PRO</option>
                      <option value="ENTERPRISE">ENTERPRISE</option>
                    </select>

                    <button
                      type="button"
                      disabled={t.status === "DELETED"}
                      onClick={() => void handleSuspendOrReactivate(t)}
                      className={`min-h-[48px] rounded-xl text-xs font-extrabold ${
                        t.status === "ACTIVE"
                          ? "border border-rose-500/50 bg-rose-500/15 text-rose-400"
                          : "bg-[#1a4fd6] text-white"
                      }`}
                    >
                      {t.status === "ACTIVE" ? "Suspender" : "Reactivar"}
                    </button>

                    <button
                      type="button"
                      disabled={t.status === "DELETED"}
                      onClick={() => {
                        if (
                          token &&
                          window.confirm(`¿Eliminar lógicamente "${t.commercial_name}"?`)
                        ) {
                          void platformService.softDeleteTenant(token, t.id).then(loadAll);
                        }
                      }}
                      className="min-h-[48px] rounded-xl border border-slate-500/40 text-xs font-bold opacity-80"
                    >
                      Eliminar
                    </button>
                  </div>
                </article>
              ))}
            </div>
          </div>
        )}

        {tab === "users" && (
          <div className="space-y-3">
            <div className="flex flex-wrap items-center gap-3">
              <select
                aria-label="Filtrar usuarios por tenant"
                value={userTenantFilter}
                onChange={(e) => setUserTenantFilter(e.target.value)}
                className={`${inputClass} max-w-sm`}
              >
                <option value="">Todos los tenants ({tenants.length})</option>
                {tenants.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.commercial_name} ({t.slug})
                  </option>
                ))}
              </select>
            </div>

            {resetSuccess && (
              <div className="rounded-2xl border-2 border-emerald-500 bg-emerald-500/15 p-4 text-sm">
                <p className="font-bold text-emerald-400">
                  {resetSuccess.message} ({resetSuccess.email})
                </p>
                {resetSuccess.temporary_password && (
                  <p className="mt-1 font-mono text-xs">
                    Nueva contraseña temporal:{" "}
                    <strong>{resetSuccess.temporary_password}</strong>
                  </p>
                )}
              </div>
            )}

            <div className="grid gap-3 md:grid-cols-2">
              {users.map((u) => (
                <article key={u.id} className={`${cardClass} flex flex-col justify-between gap-3`}>
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <div>
                        <p className="font-bold">{u.full_name}</p>
                        <p className="text-xs opacity-75">{u.email}</p>
                      </div>
                      {u.is_platform_admin && (
                        <span className="rounded bg-[#f0b429] px-2 py-0.5 text-[10px] font-extrabold text-[#0a1628]">
                          SUPERADMIN
                        </span>
                      )}
                    </div>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {u.memberships.map((m) => (
                        <span key={m.tenant_id} className="rounded bg-black/20 px-2 py-1 text-[11px]">
                          {m.commercial_name} ({m.role})
                        </span>
                      ))}
                    </div>
                  </div>

                  <button
                    type="button"
                    onClick={() => {
                      setResetTarget(u);
                      setResetMode("auto");
                      setManualPassword("");
                      setShowManualPassword(false);
                      setResetError(null);
                      setError(null);
                    }}
                    className="inline-flex min-h-[44px] w-full items-center justify-center gap-2 rounded-xl border border-amber-500/40 bg-amber-500/10 px-3 text-xs font-bold text-[#f0b429] transition hover:bg-amber-500/20"
                  >
                    <KeyRound className="h-4 w-4" />
                    Restablecer contraseña
                  </button>
                </article>
              ))}
            </div>
          </div>
        )}

        {resetTarget && (
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Restablecer contraseña"
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 px-4"
          >
            <div className={`${cardClass} w-full max-w-md space-y-4`}>
              <div className="flex items-center justify-between">
                <h2 className="font-display text-base font-extrabold">
                  Restablecer contraseña
                </h2>
                <button
                  type="button"
                  aria-label="Cerrar modal"
                  onClick={() => setResetTarget(null)}
                  className="rounded-lg p-1.5 opacity-75 hover:opacity-100"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>

              <p className="text-xs opacity-80">
                Usuario afectado: <strong>{resetTarget.full_name}</strong> ({resetTarget.email}).
                Se cerrarán todas sus sesiones activas.
              </p>

              {resetError && (
                <div
                  role="alert"
                  className="rounded-xl border border-rose-500/60 bg-rose-500/15 p-2.5 text-xs font-semibold text-rose-400"
                >
                  {resetError}
                </div>
              )}

              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => setResetMode("auto")}
                  className={`min-h-[44px] rounded-xl text-xs font-bold ${
                    resetMode === "auto"
                      ? "bg-[#1a4fd6] text-white"
                      : "border border-blue-400/30 opacity-80"
                  }`}
                >
                  Generar automática
                </button>
                <button
                  type="button"
                  onClick={() => setResetMode("manual")}
                  className={`min-h-[44px] rounded-xl text-xs font-bold ${
                    resetMode === "manual"
                      ? "bg-[#1a4fd6] text-white"
                      : "border border-blue-400/30 opacity-80"
                  }`}
                >
                  Ingresar manual
                </button>
              </div>

              {resetMode === "manual" && (
                <div className="space-y-2">
                  <div className="relative">
                    <input
                      type={showManualPassword ? "text" : "password"}
                      placeholder="Nueva contraseña segura"
                      value={manualPassword}
                      onChange={(e) => setManualPassword(e.target.value)}
                      className={`${inputClass} pr-12`}
                    />
                    <button
                      type="button"
                      onClick={() => setShowManualPassword((v) => !v)}
                      aria-label={showManualPassword ? "Ocultar contraseña" : "Mostrar contraseña"}
                      className={`absolute right-2 top-1/2 flex h-9 w-9 -translate-y-1/2 items-center justify-center rounded-lg transition ${
                        sunlight
                          ? "text-slate-700 hover:bg-slate-100"
                          : "text-[#c8deff] hover:bg-blue-500/20 hover:text-white"
                      }`}
                    >
                      {showManualPassword ? (
                        <EyeOff className="h-4 w-4" />
                      ) : (
                        <Eye className="h-4 w-4" />
                      )}
                    </button>
                  </div>
                  <ul className="space-y-0.5 text-[11px] opacity-80">
                    <li className={manualPassword.length >= 8 ? "text-emerald-400" : ""}>
                      • Mínimo 8 caracteres
                    </li>
                    <li className={/[A-Z]/.test(manualPassword) ? "text-emerald-400" : ""}>
                      • Al menos una mayúscula
                    </li>
                    <li className={/[a-z]/.test(manualPassword) ? "text-emerald-400" : ""}>
                      • Al menos una minúscula
                    </li>
                    <li className={/\d/.test(manualPassword) ? "text-emerald-400" : ""}>
                      • Al menos un número
                    </li>
                    <li className={/[^A-Za-z0-9]/.test(manualPassword) ? "text-emerald-400" : ""}>
                      • Al menos un carácter especial
                    </li>
                  </ul>
                </div>
              )}

              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => setResetTarget(null)}
                  className="min-h-[48px] flex-1 rounded-xl border border-slate-500/40 text-xs font-bold"
                >
                  Cancelar
                </button>
                <button
                  type="button"
                  disabled={
                    resetBusy ||
                    (resetMode === "manual" &&
                      !(
                        manualPassword.length >= 8 &&
                        /[A-Z]/.test(manualPassword) &&
                        /[a-z]/.test(manualPassword) &&
                        /\d/.test(manualPassword) &&
                        /[^A-Za-z0-9]/.test(manualPassword)
                      ))
                  }
                  onClick={async () => {
                    if (!token) return;
                    setResetBusy(true);
                    setResetError(null);
                    setError(null);
                    try {
                      const res = await platformService.resetUserPassword(token, resetTarget.id, {
                        new_password: resetMode === "manual" ? manualPassword : null,
                        tenant_id: userTenantFilter || null,
                      });
                      setResetSuccess({
                        email: resetTarget.email,
                        message: res.message,
                        temporary_password: res.temporary_password,
                      });
                      setResetTarget(null);
                      await loadAll();
                    } catch (err) {
                      setResetError(
                        err instanceof ApiError
                          ? err.message
                          : "No se pudo restablecer la contraseña",
                      );
                    } finally {
                      setResetBusy(false);
                    }
                  }}
                  className="min-h-[48px] flex-1 rounded-xl bg-[#f0b429] text-xs font-extrabold text-[#0a1628] disabled:opacity-50"
                >
                  {resetBusy ? "Aplicando..." : "Confirmar Reset"}
                </button>
              </div>
            </div>
          </div>
        )}

        {tab === "plans" && (
          <div className="grid gap-3 md:grid-cols-2">
            {plans.map((p) => (
              <article key={p.code} className={cardClass}>
                <p className="font-display text-base font-extrabold">{p.name}</p>
                <p className="mt-1 font-mono text-xs opacity-80">
                  Usuarios: {p.max_users ?? "∞"} · Alertas: {p.max_alerts ?? "∞"} · Historial:{" "}
                  {p.history_days ? `${p.history_days}d` : "∞"}
                </p>
              </article>
            ))}
          </div>
        )}

        {tab === "audit" && (
          <div className="space-y-2">
            {logs.map((l) => (
              <article key={l.id} className={cardClass}>
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs font-extrabold text-[#f0b429]">{l.action}</span>
                  <span className="text-[11px] opacity-70">
                    {new Date(l.created_at_utc).toLocaleString("es-BO")}
                  </span>
                </div>
                {l.details_json && (
                  <p className="mt-1 font-mono text-[11px] opacity-80">
                    {JSON.stringify(l.details_json)}
                  </p>
                )}
              </article>
            ))}
          </div>
        )}
      </div>
    </Layout>
  );
}
