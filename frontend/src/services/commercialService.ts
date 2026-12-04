import { apiRequest } from "./http";
import type {
  CommercialCalculatePayload,
  CommercialCalculationOut,
  SimulationOut,
} from "../types/api";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "";

export const commercialService = {
  calculate(
    token: string,
    payload: CommercialCalculatePayload,
  ): Promise<CommercialCalculationOut> {
    return apiRequest<CommercialCalculationOut>("/api/v1/commercial/calculate", {
      method: "POST",
      token,
      body: JSON.stringify(payload),
    });
  },

  createSimulation(
    token: string,
    payload: CommercialCalculatePayload,
  ): Promise<SimulationOut> {
    return apiRequest<SimulationOut>("/api/v1/commercial/simulations", {
      method: "POST",
      token,
      body: JSON.stringify(payload),
    });
  },

  listSimulations(token: string): Promise<SimulationOut[]> {
    return apiRequest<SimulationOut[]>("/api/v1/commercial/simulations", { token });
  },

  async downloadCsv(token: string): Promise<Blob> {
    const resp = await fetch(`${API_BASE_URL}/api/v1/commercial/simulations/export.csv`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!resp.ok) {
      throw new Error(`Error exportando CSV (${resp.status})`);
    }
    return resp.blob();
  },
};
