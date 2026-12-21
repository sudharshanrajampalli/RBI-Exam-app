import { Platform } from "react-native";
import * as SecureStore from "expo-secure-store";

export const API_URL = (process.env.EXPO_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");

// Tokens: encrypted SecureStore on phones; sessionStorage on the web (cleared when the tab closes).
const store = {
  async get(k: string): Promise<string | null> {
    if (Platform.OS === "web") return globalThis.sessionStorage?.getItem(k) ?? null;
    return SecureStore.getItemAsync(k);
  },
  async set(k: string, v: string | null) {
    if (Platform.OS === "web") {
      if (v === null) globalThis.sessionStorage?.removeItem(k);
      else globalThis.sessionStorage?.setItem(k, v);
      return;
    }
    if (v === null) await SecureStore.deleteItemAsync(k);
    else await SecureStore.setItemAsync(k, v);
  },
};

let access: string | null = null;
let onLoggedOut: () => void = () => {};
export const setLogoutHandler = (fn: () => void) => (onLoggedOut = fn);

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

export async function saveTokens(t: { access_token: string; refresh_token: string }) {
  access = t.access_token;
  await store.set("refresh", t.refresh_token);
}

export async function clearTokens() {
  const r = await store.get("refresh");
  access = null;
  await store.set("refresh", null);
  if (r) fetch(`${API_URL}/auth/logout`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ refresh_token: r }) }).catch(() => {});
}

let refreshing: Promise<boolean> | null = null;
export async function tryRefresh(): Promise<boolean> {
  if (!refreshing) {
    refreshing = (async () => {
      const r = await store.get("refresh");
      if (!r) return false;
      const res = await fetch(`${API_URL}/auth/refresh`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ refresh_token: r }),
      });
      if (!res.ok) { await store.set("refresh", null); return false; }
      await saveTokens(await res.json());
      return true;
    })().finally(() => setTimeout(() => (refreshing = null), 0));
  }
  return refreshing;
}

export async function api<T = any>(path: string, opts: { method?: string; body?: any; form?: FormData } = {}, retry = true): Promise<T> {
  const headers: Record<string, string> = {};
  if (access) headers.Authorization = `Bearer ${access}`;
  if (opts.body !== undefined) headers["Content-Type"] = "application/json";
  const res = await fetch(`${API_URL}${path}`, {
    method: opts.method || (opts.body || opts.form ? "POST" : "GET"),
    headers,
    body: opts.form ?? (opts.body !== undefined ? JSON.stringify(opts.body) : undefined),
  });
  if (res.status === 401 && retry && !path.startsWith("/auth/")) {
    if (await tryRefresh()) return api<T>(path, opts, false);
    onLoggedOut();
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(res.status, typeof data.detail === "string" ? data.detail : "Something went wrong.");
  return data as T;
}
