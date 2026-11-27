"use client";
/** Small API client: adds the sign-in token, turns errors into readable messages. */
export class ApiError extends Error {
  status: number;
  data: any;
  constructor(status: number, message: string, data?: any) {
    super(message);
    this.status = status;
    this.data = data;
  }
}

const TOKEN_KEY = "zynet.token";
const ROLE_KEY = "zynet.role";
const PORTALS_KEY = "zynet.portals";

export const session = {
  token: () => (typeof window === "undefined" ? null : window.localStorage.getItem(TOKEN_KEY)),
  role: () => (typeof window === "undefined" ? null : window.localStorage.getItem(ROLE_KEY)),
  /** Portals this account may open: admin, technician, agent, customer. */
  portals: (): string[] => {
    if (typeof window === "undefined") return [];
    try { return JSON.parse(window.localStorage.getItem(PORTALS_KEY) || "[]"); } catch { return []; }
  },
  set(token: string, role: string, portals?: string[]) {
    window.localStorage.setItem(TOKEN_KEY, token);
    window.localStorage.setItem(ROLE_KEY, role);
    window.localStorage.setItem(PORTALS_KEY, JSON.stringify(portals || defaultPortals(role)));
  },
  clear() {
    window.localStorage.removeItem(TOKEN_KEY);
    window.localStorage.removeItem(ROLE_KEY);
    window.localStorage.removeItem(PORTALS_KEY);
  },
};

export function defaultPortals(role: string): string[] {
  if (role === "owner") return ["admin", "technician"];
  if (role === "admin") return ["admin", "technician"];
  if (role === "support" || role === "finance") return ["admin"];
  return [role];
}

export const portalHome: Record<string, string> = { admin: "/admin", technician: "/technician", agent: "/agent", customer: "/customer" };

function messageFrom(data: any, status: number): string {
  if (!data) return status >= 500 ? "Zynet is having trouble right now. Try again in a minute." : "Something went wrong.";
  if (typeof data === "string") return data;
  if (data.detail) return String(data.detail);
  const first = Object.entries(data)[0];
  if (first) {
    const [field, val] = first;
    const text = Array.isArray(val) ? val[0] : String(val);
    return field === "non_field_errors" ? String(text) : `${field.replace(/_/g, " ")}: ${text}`;
  }
  return "Something went wrong.";
}

export async function api<T = any>(path: string, opts: { method?: string; body?: any; form?: FormData; raw?: boolean } = {}): Promise<T> {
  const headers: Record<string, string> = {};
  const token = session.token();
  if (token) headers["Authorization"] = `Token ${token}`;
  let body: BodyInit | undefined;
  if (opts.form) body = opts.form;
  else if (opts.body !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(opts.body);
  }
  const res = await fetch(`/api/${path.replace(/^\/+/, "")}`, { method: opts.method || (body ? "POST" : "GET"), headers, body });
  if (opts.raw && res.ok) return res as any;
  const text = await res.text();
  let data: any = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = text;
  }
  if (res.status === 401 && token) {
    session.clear();
    if (typeof window !== "undefined") window.location.href = "/login";
  }
  if (!res.ok) throw new ApiError(res.status, messageFrom(data, res.status), data);
  return data as T;
}
