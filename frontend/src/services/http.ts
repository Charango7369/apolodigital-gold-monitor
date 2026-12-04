export class ApiError extends Error {
  status: number;
  code?: string;

  constructor(message: string, status: number, code?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "";

export async function apiRequest<T>(
  path: string,
  options: RequestInit & { token?: string | null } = {},
): Promise<T> {
  const { token, headers, ...rest } = options;
  const mergedHeaders = new Headers(headers);
  if (!mergedHeaders.has("Content-Type") && rest.body) {
    mergedHeaders.set("Content-Type", "application/json");
  }
  if (token) {
    mergedHeaders.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...rest,
    headers: mergedHeaders,
  });

  if (!response.ok) {
    let message = `Error HTTP ${response.status}`;
    let code: string | undefined;
    try {
      const errBody = (await response.json()) as { detail?: string; code?: string };
      if (errBody.detail) message = errBody.detail;
      if (errBody.code) code = errBody.code;
    } catch {
      // Ignorar cuerpo no JSON
    }
    throw new ApiError(message, response.status, code);
  }

  return (await response.json()) as T;
}
