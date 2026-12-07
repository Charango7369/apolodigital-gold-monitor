export type TenantRole = "OWNER" | "ADMIN" | "ANALYST" | "VIEWER";
export type ExchangeRateMode =
  | "OFFICIAL_BCB"
  | "MANUAL_TENANT"
  | "CUSTOM_COMPANY"
  | "REFERENTIAL";
export type FreshnessStatus = "FRESH" | "MARKET_CLOSED" | "STALE";
export type MarketStatus = "OPEN" | "WEEKEND_CLOSED";

export interface TenantMembership {
  tenant_id: string;
  tenant_slug: string;
  commercial_name: string;
  city_focus: string;
  role: TenantRole;
}

export interface TokenResponse {
  access_token: string;
  refresh_token?: string | null;
  token_type: string;
  active_tenant_id: string | null;
  active_role: TenantRole | null;
  memberships: TenantMembership[];
}

export interface CurrentUser {
  user_id: string;
  email: string;
  full_name: string;
  is_platform_admin: boolean;
  active_tenant_id: string | null;
  active_role: TenantRole | null;
  memberships: TenantMembership[];
}

export interface KaratPrice {
  code: string;
  purity_factor: string;
  is_measured: boolean;
  price_bob_per_gram: string;
  price_bob_per_gram_exact: string;
}

export interface ExchangeRateApplied {
  rate_type: ExchangeRateMode;
  rate_bob_per_usd: string;
  source_label: string;
  official_exchange_rate_id: string | null;
  tenant_exchange_rate_id: string | null;
}

export interface CurrentPricingResponse {
  quote_id: string;
  symbol: string;
  price_oz_usd: string;
  bid_oz_usd: string | null;
  ask_oz_usd: string | null;
  gram_usd: string;
  gram_usd_exact: string;
  gram_bob_24k: string;
  gram_bob_24k_exact: string;
  exchange_rate: ExchangeRateApplied;
  karat_breakdown: KaratPrice[];
  age_seconds: number;
  is_stale: boolean;
  market_status: MarketStatus;
  freshness_status: FreshnessStatus;
  captured_at_utc: string;
}

export interface ConvertedHistoryPoint {
  quote_id: string;
  captured_at_utc: string;
  price_oz_usd: string;
  gram_usd: string;
  gram_bob_24k: string;
  change_abs_usd: string | null;
  change_pct: string | null;
}

export interface PeriodStatistics {
  sample_count: number;
  min_oz_usd: string;
  max_oz_usd: string;
  avg_oz_usd: string;
  min_gram_bob_24k: string;
  max_gram_bob_24k: string;
  avg_gram_bob_24k: string;
  period_change_abs_usd: string;
  period_change_pct: string;
}

export interface PricingHistoryResponse {
  exchange_rate: ExchangeRateApplied;
  statistics: PeriodStatistics;
  points: ConvertedHistoryPoint[];
}

export interface TenantExchangeRate {
  id: string;
  rate_type: "REFERENTIAL" | "MANUAL_TENANT" | "CUSTOM_COMPANY";
  label: string;
  rate_bob_per_usd: string;
  spread_pct: string | null;
  effective_from_utc: string;
  effective_to_utc: string | null;
  is_active: boolean;
  created_at: string;
}

export interface TenantExchangeRatesOverview {
  default_exchange_rate_mode: ExchangeRateMode;
  active_tenant_exchange_rate_id: string | null;
  default_margin_buy_pct: string;
  default_margin_sell_pct: string;
  display_decimals_bob: number;
  rates: TenantExchangeRate[];
}

export interface OfficialExchangeRate {
  id: string;
  source_code: string;
  currency_pair: string;
  effective_date: string;
  official_rate: string;
  buy_rate: string | null;
  sell_rate: string | null;
  table_number: string | null;
  ingestion_method: string;
  captured_at_utc: string;
}

export type AlertRuleType =
  | "TARGET_PRICE"
  | "PERCENT_CHANGE"
  | "ABSOLUTE_CHANGE"
  | "UPPER_THRESHOLD"
  | "LOWER_THRESHOLD"
  | "STALE_DATA"
  | "FETCH_FAILURE";

export interface AlertRule {
  id: string;
  name: string;
  rule_type: AlertRuleType;
  metric_unit: "USD_OZ" | "BOB_GRAM" | "PCT" | "COUNT";
  purity_factor: string | null;
  threshold_value: string;
  hysteresis_value: string;
  cooldown_minutes: number;
  trigger_state: "ARMED" | "TRIGGERED";
  is_enabled: boolean;
  last_triggered_at_utc: string | null;
  created_at: string;
}

export interface AlertEvent {
  id: string;
  rule_id: string;
  market_quote_id: string | null;
  triggered_value: string;
  message: string;
  triggered_at_utc: string;
  is_read: boolean;
  read_at_utc: string | null;
  read_by_user_id: string | null;
}

export type OperationSide = "BUY" | "SELL";
export type CityFocus = "La Paz" | "Apolo" | "Mapiri" | "Guanay" | "Teoponte" | "Otro";
export type CityContext = "LA_PAZ" | "APOLO" | "MAPIRI" | "GUANAY" | "TEOPONTE" | "OTHER";
export type KaratCode = "24K" | "22K" | "18K" | "14K" | "10K";

export interface CommercialCalculatePayload {
  operation_side: OperationSide;
  city_context: CityContext;
  weight_grams: string;
  karat_code?: KaratCode | null;
  measured_purity?: string | null;
  margin_pct?: string | null;
  exchange_rate_mode?: ExchangeRateMode | null;
  notes?: string | null;
}

export interface CommercialCalculationOut {
  quote_id: string;
  spot_oz_usd: string;
  operation_side: OperationSide;
  city_context: CityContext;
  weight_grams: string;
  karat_code: string | null;
  purity_factor_used: string;
  purity_source: "THEORETICAL" | "MEASURED";
  pure_equivalent_grams: string;
  theoretical_gram_bob: string;
  theoretical_gram_bob_exact: string;
  base_total_bob: string;
  margin_pct: string;
  total_bob: string;
  exchange_rate: ExchangeRateApplied;
  is_stale: boolean;
  freshness_status: FreshnessStatus;
  captured_at_utc: string;
}

export interface SimulationOut {
  id: string;
  created_by_user_id: string;
  operation_side: OperationSide;
  city_context: CityContext;
  weight_grams: string;
  karat_code: string | null;
  purity_factor_used: string;
  purity_source: "THEORETICAL" | "MEASURED";
  market_quote_id: string;
  spot_oz_usd: string;
  exchange_rate_type: ExchangeRateMode;
  exchange_rate_used: string;
  theoretical_gram_bob: string;
  pure_equivalent_grams: string;
  margin_pct: string;
  total_bob: string;
  notes: string | null;
  created_at_utc: string;
}

export type PlanCode = "FREE" | "BASIC" | "PRO" | "ENTERPRISE";

export interface PlanCatalog {
  code: PlanCode;
  name: string;
  max_users: number | null;
  max_alerts: number | null;
  history_days: number | null;
  excel_export_enabled: boolean;
  api_access_enabled: boolean;
  whatsapp_enabled: boolean;
  advanced_api_enabled: boolean;
  custom_integrations_enabled: boolean;
  priority_support: boolean;
}

export interface CurrentSubscriptionResponse {
  tenant_id: string;
  plan: PlanCatalog;
  status: string;
  expires_at: string | null;
  users_used: number;
  alerts_used: number;
}

export interface TenantDetail {
  id: string;
  slug: string;
  legal_name: string;
  commercial_name: string;
  city_focus: string;
  status: string;
  plan_code: PlanCode;
  logo_url: string | null;
  expires_at: string | null;
  is_active: boolean;
}

export interface AdminTenantSummary {
  id: string;
  slug: string;
  legal_name: string;
  commercial_name: string;
  city_focus: string;
  status: string;
  plan_code: PlanCode;
  logo_url: string | null;
  expires_at: string | null;
  is_active: boolean;
  created_at: string;
}
