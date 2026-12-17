const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1";

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string
  ) {
    super(message);
    this.name = "ApiError";
  }
}

const TOKEN_KEY = "sc_auth_token";
const USER_KEY = "sc_auth_user";

export interface AuthUser {
  id: number;
  email: string;
  full_name: string;
  phone: string;
  role: "CANDIDATE" | "RESPONSIBLE" | "INTERVIEWER" | "DIRECTION" | "ADMIN";
  institution_code: string | null;
}

export const auth = {
  token(): string | null {
    return localStorage.getItem(TOKEN_KEY);
  },
  user(): AuthUser | null {
    const raw = localStorage.getItem(USER_KEY);
    return raw ? (JSON.parse(raw) as AuthUser) : null;
  },
  save(token: string, user?: AuthUser) {
    localStorage.setItem(TOKEN_KEY, token);
    if (user) localStorage.setItem(USER_KEY, JSON.stringify(user));
    window.dispatchEvent(new Event("sc-auth"));
  },
  clear() {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
    window.dispatchEvent(new Event("sc-auth"));
  },
};

async function handle<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let code = "HTTP_ERROR";
    let detail = response.statusText;
    try {
      const body = await response.json();
      code = body.code ?? code;
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail ?? detail);
    } catch {
      // Fallback to statusText if response body is not JSON
    }
    if (response.status === 401 && auth.token()) auth.clear();
    throw new ApiError(response.status, code, detail);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

function authHeaders(extra: Record<string, string> = {}): Record<string, string> {
  const token = auth.token();
  return { ...(token ? { Authorization: `Bearer ${token}` } : {}), ...extra };
}

export async function apiRequest<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...authHeaders(),
      ...((options.headers as Record<string, string>) ?? {}),
    },
  });
  return handle<T>(response);
}

export async function apiForm<T>(path: string, form: FormData, headers: Record<string, string> = {}): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: "POST",
    body: form,
    headers: authHeaders(headers),
  });
  return handle<T>(response);
}

export const json = (body: unknown): RequestInit => ({ method: "POST", body: JSON.stringify(body) });
export const patch = (body: unknown): RequestInit => ({ method: "PATCH", body: JSON.stringify(body) });

export async function login(email: string, password: string): Promise<AuthUser> {
  const res = await apiRequest<{ access_token: string; user: AuthUser }>("/auth/login", json({ email, password }));
  auth.save(res.access_token, res.user);
  return res.user;
}

export async function register(full_name: string, email: string, password: string, phone = ""): Promise<AuthUser> {
  const res = await apiRequest<{ access_token: string; user: AuthUser }>(
    "/auth/register",
    json({ full_name, email, password, phone })
  );
  auth.save(res.access_token, res.user);
  return res.user;
}

export async function refreshMe(): Promise<AuthUser | null> {
  if (!auth.token()) return null;
  try {
    const me = await apiRequest<AuthUser>("/auth/me");
    localStorage.setItem(USER_KEY, JSON.stringify(me));
    return me;
  } catch {
    return null;
  }
}

export function fmtDate(value: string | null | undefined): string {
  if (!value) return "—";
  return new Date(value).toLocaleString("fr-FR", { dateStyle: "medium", timeStyle: "short" });
}
