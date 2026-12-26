import type { BivacchiFilterParams, Bivacco } from "@/types/bivacco";

const LOCAL_DEV_API_BASE_URL = "http://127.0.0.1:8000";
const REQUEST_TIMEOUT_MS = 60000;

function isLocalApiUrl(url: string): boolean {
  try {
    const { hostname } = new URL(url);
    return hostname === "localhost" || hostname === "127.0.0.1";
  } catch {
    return false;
  }
}

export function getApiBaseUrl(): string {
  const configured = process.env.NEXT_PUBLIC_API_BASE_URL?.trim();
  if (!configured) {
    return process.env.NODE_ENV === "production" ? "" : LOCAL_DEV_API_BASE_URL;
  }
  return configured.replace(/\/+$/, "");
}

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

interface FastApiValidationItem {
  loc?: Array<string | number>;
  msg?: string;
}

function formatErrorDetail(detail: unknown, fallback: string): string {
  if (typeof detail === "string" && detail.trim() !== "") {
    return detail;
  }
  if (Array.isArray(detail) && detail.length > 0) {
    const messages = detail
      .map((item) => {
        const entry = item as FastApiValidationItem;
        const field = Array.isArray(entry.loc)
          ? entry.loc.filter((part) => part !== "body").join(".")
          : "";
        if (field && entry.msg) {
          return `${field}: ${entry.msg}`;
        }
        return entry.msg ?? "";
      })
      .filter(Boolean);
    if (messages.length > 0) {
      return messages.join(" · ");
    }
  }
  return fallback;
}

function buildConnectionErrorMessage(apiBaseUrl: string): string {
  if (!apiBaseUrl) {
    return "Configurazione API mancante: imposta NEXT_PUBLIC_API_BASE_URL con l'URL del backend.";
  }
  if (process.env.NODE_ENV !== "production" && isLocalApiUrl(apiBaseUrl)) {
    return `Impossibile contattare il backend FastAPI locale su ${apiBaseUrl}. Verifica che sia avviato.`;
  }
  return "Impossibile contattare il server delle API. Potrebbe essere in fase di avvio: riprova tra qualche secondo.";
}

async function fetchJson<T>(
  path: string,
  options: RequestInit = {},
  signal?: AbortSignal,
): Promise<T> {
  const apiBaseUrl = getApiBaseUrl();
  if (!apiBaseUrl) {
    throw new ApiError(buildConnectionErrorMessage(""), 0);
  }

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  const onExternalAbort = () => controller.abort();
  signal?.addEventListener("abort", onExternalAbort, { once: true });

  try {
    const headers = new Headers(options.headers);
    if (!headers.has("Accept")) {
      headers.set("Accept", "application/json");
    }

    const response = await fetch(`${apiBaseUrl}${path}`, {
      ...options,
      headers,
      signal: controller.signal,
      cache: "no-store",
    });

    if (!response.ok) {
      let detail = `Errore API (${response.status})`;
      if (response.status === 405 || response.status === 404) {
        detail = `Endpoint non disponibile (${response.status}). Verifica che il backend supporti questa operazione.`;
      }
      try {
        const body = (await response.json()) as { detail?: unknown };
        if (body?.detail !== undefined) {
          detail = formatErrorDetail(body.detail, detail);
        }
      } catch {
        // Ignora errori di parsing JSON sul payload di errore
      }
      throw new ApiError(detail, response.status);
    }

    return (await response.json()) as T;
  } catch (err) {
    if (err instanceof ApiError) {
      throw err;
    }
    if (err instanceof DOMException && err.name === "AbortError") {
      if (signal?.aborted) {
        throw err;
      }
      throw new ApiError(
        "Il server sta impiegando più tempo del previsto a rispondere (possibile avvio a freddo). Riprova tra qualche secondo.",
        408,
      );
    }
    throw new ApiError(buildConnectionErrorMessage(apiBaseUrl), 0);
  } finally {
    clearTimeout(timeoutId);
    signal?.removeEventListener("abort", onExternalAbort);
  }
}

export async function fetchHealth(signal?: AbortSignal): Promise<{ status: string }> {
  return fetchJson<{ status: string }>("/health", { method: "GET" }, signal);
}

export async function fetchBivacchi(
  filters: BivacchiFilterParams = {},
  signal?: AbortSignal,
): Promise<Bivacco[]> {
  const searchParams = new URLSearchParams();

  if (filters.provincia && filters.provincia.trim() !== "") {
    searchParams.set("provincia", filters.provincia.trim().toUpperCase());
  }
  if (typeof filters.quota_min === "number" && !Number.isNaN(filters.quota_min)) {
    searchParams.set("quota_min", String(Math.round(filters.quota_min)));
  }
  if (typeof filters.quota_max === "number" && !Number.isNaN(filters.quota_max)) {
    searchParams.set("quota_max", String(Math.round(filters.quota_max)));
  }
  if (
    typeof filters.posti_letto_min === "number" &&
    !Number.isNaN(filters.posti_letto_min) &&
    filters.posti_letto_min > 0
  ) {
    searchParams.set("posti_letto_min", String(Math.round(filters.posti_letto_min)));
  }

  const query = searchParams.toString();
  const path = query ? `/bivacchi?${query}` : "/bivacchi";
  return fetchJson<Bivacco[]>(path, { method: "GET" }, signal);
}

export async function fetchBivaccoById(
  bivaccoId: string,
  signal?: AbortSignal,
): Promise<Bivacco> {
  return fetchJson<Bivacco>(
    `/bivacchi/${encodeURIComponent(bivaccoId)}`,
    { method: "GET" },
    signal,
  );
}

export async function createBivacco(
  payload: Bivacco,
  signal?: AbortSignal,
): Promise<Bivacco> {
  return fetchJson<Bivacco>(
    "/bivacchi",
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
    },
    signal,
  );
}

export async function updateBivacco(
  bivaccoId: string,
  payload: Bivacco,
  signal?: AbortSignal,
): Promise<Bivacco> {
  return fetchJson<Bivacco>(
    `/bivacchi/${encodeURIComponent(bivaccoId)}`,
    {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
    },
    signal,
  );
}
