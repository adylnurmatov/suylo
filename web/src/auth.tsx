import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import i18n from "./i18n";
import { api, getToken, setToken, setUnauthorizedHandler } from "./api/client";
import type { Lang, TokenResponse, User } from "./api/types";

interface AuthState {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (data: { email: string; password: string; ui_language: Lang; consent_voice: boolean; consent_research: boolean }) => Promise<void>;
  logout: () => void;
  setUser: (u: User) => void;
}

const Ctx = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUserState] = useState<User | null>(null);
  const [loading, setLoading] = useState<boolean>(!!getToken());
  const qc = useQueryClient();

  const setUser = useCallback((u: User) => {
    setUserState(u);
    if (u.ui_language && i18n.language !== u.ui_language) void i18n.changeLanguage(u.ui_language);
  }, []);

  const logout = useCallback(() => {
    setToken(null);
    setUserState(null);
    qc.clear();
  }, [qc]);

  useEffect(() => {
    setUnauthorizedHandler(logout);
    if (!getToken()) return;
    api<User>("/users/me")
      .then(setUser)
      .catch(() => setToken(null))
      .finally(() => setLoading(false));
  }, [logout, setUser]);

  const handleToken = useCallback(
    (t: TokenResponse) => {
      setToken(t.access_token);
      setUser(t.user);
    },
    [setUser],
  );

  const value = useMemo<AuthState>(
    () => ({
      user,
      loading,
      logout,
      setUser,
      login: async (email, password) => handleToken(await api<TokenResponse>("/auth/login", { body: { email, password } })),
      register: async (data) => handleToken(await api<TokenResponse>("/auth/register", { body: { ...data } })),
    }),
    [user, loading, logout, setUser, handleToken],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth(): AuthState {
  const v = useContext(Ctx);
  if (!v) throw new Error("useAuth outside AuthProvider");
  return v;
}
