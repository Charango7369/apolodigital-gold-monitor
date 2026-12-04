import { apiRequest } from "./http";
import type { AlertEvent, AlertRule, AlertRuleType } from "../types/api";

export const alertService = {
  listRules(token: string): Promise<AlertRule[]> {
    return apiRequest<AlertRule[]>("/api/v1/alerts/rules", { token });
  },

  createRule(
    token: string,
    payload: {
      name: string;
      rule_type: AlertRuleType;
      metric_unit: "USD_OZ" | "BOB_GRAM" | "PCT" | "COUNT";
      threshold_value: string;
      hysteresis_value: string;
      cooldown_minutes: number;
    },
  ): Promise<AlertRule> {
    return apiRequest<AlertRule>("/api/v1/alerts/rules", {
      method: "POST",
      token,
      body: JSON.stringify(payload),
    });
  },

  toggleRule(token: string, ruleId: string, isEnabled: boolean): Promise<AlertRule> {
    return apiRequest<AlertRule>(`/api/v1/alerts/rules/${ruleId}`, {
      method: "PATCH",
      token,
      body: JSON.stringify({ is_enabled: isEnabled }),
    });
  },

  listEvents(token: string, unreadOnly = false): Promise<AlertEvent[]> {
    return apiRequest<AlertEvent[]>(
      `/api/v1/alerts/events?unread_only=${unreadOnly ? "true" : "false"}`,
      { token },
    );
  },

  markEventRead(token: string, eventId: string): Promise<AlertEvent> {
    return apiRequest<AlertEvent>(`/api/v1/alerts/events/${eventId}/read`, {
      method: "POST",
      token,
    });
  },
};
