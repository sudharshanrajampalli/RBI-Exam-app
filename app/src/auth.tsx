import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, clearTokens, saveTokens, setLogoutHandler, tryRefresh } from "./api";

export type Me = { id: number; username: string; role: "admin" | "user"; exam_date: string | null; exams: string[]; must_change_password: boolean };
type Ctx = {
  me: Me | null; ready: boolean;
  login: (u: string, p: string) => Promise<void>;
  signup: (u: string, p: string, email: string | null) => Promise<void>;
  logout: () => Promise<void>;
  reload: () => Promise<void>;
};
const AuthCtx = createContext<Ctx>(null as any);
export const useAuth = () => useContext(AuthCtx);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [ready, setReady] = useState(false);

  const reload = useCallback(async () => setMe(await api<Me>("/me")), []);
  const logout = useCallback(async () => { await clearTokens(); setMe(null); }, []);

  useEffect(() => {
    setLogoutHandler(() => setMe(null));
    (async () => {
      try { if (await tryRefresh()) await reload(); } catch { /* stay logged out */ }
      setReady(true);
    })();
  }, [reload]);

  const login = async (username: string, password: string) => {
    await saveTokens(await api("/auth/login", { body: { username, password } }));
    await reload();
  };
  const signup = async (username: string, password: string, email: string | null) => {
    await saveTokens(await api("/auth/signup", { body: { username, password, email: email || null, accept_terms: true } }));
    await reload();
  };
  return <AuthCtx.Provider value={{ me, ready, login, signup, logout, reload }}>{children}</AuthCtx.Provider>;
}
