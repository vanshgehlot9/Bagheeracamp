export interface AuthUser {
  id: number;
  username: string;
  full_name: string;
  email?: string;
  mobile: string;
  designation?: string;
  role: string;
  role_display: string;
  department_id?: number;
  department_name?: string;
  permissions: string[];
}

export function hasPermission(user: AuthUser | null, ...codes: string[]): boolean {
  if (!user) return false;
  if (user.permissions.includes("*")) return true;
  return codes.some((c) => user.permissions.includes(c));
}

export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL ||
  (process.env.NODE_ENV === "production" ? "https://bagheeracamp.onrender.com" : "");

export function apiUrl(path: string): string {
  if (path.startsWith("http")) return path;
  return `${API_BASE}${path}`;
}

export async function apiFetch<T = any>(url: string, options: RequestInit = {}): Promise<T> {
  const token = typeof window !== "undefined" ? localStorage.getItem("bagheera_token") : null;
  const headers: Record<string, string> = {
    ...(options.headers as Record<string, string> || {}),
  };
  if (token && !headers["Authorization"]) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  if (!(options.body instanceof FormData) && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  const res = await fetch(apiUrl(url), {
    ...options,
    headers,
    credentials: "same-origin",
  });

  if (res.status === 401 && typeof window !== "undefined") {
    localStorage.removeItem("bagheera_token");
  }

  const contentType = res.headers.get("content-type") || "";
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    if (contentType.includes("application/json")) {
      const err = await res.json().catch(() => ({}));
      detail = err.detail || detail;
    }
    throw new Error(detail);
  }

  if (contentType.includes("application/json")) {
    return res.json();
  }
  return res as unknown as T;
}
