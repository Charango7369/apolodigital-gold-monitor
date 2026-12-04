import { apiRequest } from "./http";
import type {
  CurrentPricingResponse,
  ExchangeRateMode,
  OfficialExchangeRate,
  PricingHistoryResponse,
  TenantExchangeRate,
  TenantExchangeRatesOverview,
} from "../types/api";

export const pricingService = {
  getCurrentPricing(
    token: string,
    params?: { mode?: ExchangeRateMode; measuredPurity?: string },
  ): Promise<CurrentPricingResponse> {
    const query = new URLSearchParams();
    if (params?.mode) query.set("mode", params.mode);
    if (params?.measuredPurity) query.set("measured_purity", params.measuredPurity);
    const qs = query.toString();
    return apiRequest<CurrentPricingResponse>(
      `/api/v1/pricing/current${qs ? `?${qs}` : ""}`,
      { token },
    );
  },

  getHistory(
    token: string,
    params?: { limit?: number; mode?: ExchangeRateMode },
  ): Promise<PricingHistoryResponse> {
    const query = new URLSearchParams();
    if (params?.limit) query.set("limit", String(params.limit));
    if (params?.mode) query.set("mode", params.mode);
    const qs = query.toString();
    return apiRequest<PricingHistoryResponse>(
      `/api/v1/pricing/history${qs ? `?${qs}` : ""}`,
      { token },
    );
  },

  getExchangeRatesOverview(token: string): Promise<TenantExchangeRatesOverview> {
    return apiRequest<TenantExchangeRatesOverview>("/api/v1/pricing/exchange-rates", { token });
  },

  getOfficialExchangeRate(token: string): Promise<OfficialExchangeRate> {
    return apiRequest<OfficialExchangeRate>("/api/v1/exchange-rates/official/latest", { token });
  },

  createTenantExchangeRate(
    token: string,
    payload: {
      rate_type: "REFERENTIAL" | "MANUAL_TENANT" | "CUSTOM_COMPANY";
      label: string;
      rate_bob_per_usd: string;
      spread_pct?: string | null;
      activate: boolean;
    },
  ): Promise<TenantExchangeRate> {
    return apiRequest<TenantExchangeRate>("/api/v1/pricing/exchange-rates", {
      method: "POST",
      token,
      body: JSON.stringify(payload),
    });
  },

  updatePricingSettings(
    token: string,
    payload: {
      default_exchange_rate_mode: ExchangeRateMode;
      active_tenant_exchange_rate_id: string | null;
      default_margin_buy_pct: string;
      default_margin_sell_pct: string;
      display_decimals_bob: number;
    },
  ): Promise<TenantExchangeRatesOverview> {
    return apiRequest<TenantExchangeRatesOverview>("/api/v1/pricing/settings", {
      method: "PUT",
      token,
      body: JSON.stringify(payload),
    });
  },
};
