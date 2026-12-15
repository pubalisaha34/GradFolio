"use client";

/**
 * Login state for the whole app.
 *
 * `AuthProvider` wraps every page (see app/layout.tsx). Any component can call
 * `useAuth()` to get the logged-in user, plus `login` and `logout` functions.
 *
 * The JWT is kept in localStorage. Note: hiding pages in the frontend is only
 * for convenience; the backend checks the token and role on every request.
 */

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

import { api, tokenStore, type Role, type User } from "@/lib/api";

/** The home page of each role after logging in. */
export const DASHBOARD_PATH: Record<Role, string> = {
  student: "/student",
  recruiter: "/recruiter",
  placement_cell: "/placement-cell",
  admin: "/admin",
};

export const ROLE_LABEL: Record<Role, string> = {
  student: "Student",
  recruiter: "Recruiter",
  placement_cell: "Placement cell",
  admin: "Administrator",
};

interface AuthContextValue {
  user: User | null;
  /** True until we know whether a saved token is still valid. */
  loading: boolean;
  login: (email: string, password: string) => Promise<User>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  // On first load, check whether a token saved earlier still works.
  useEffect(() => {
    const check = tokenStore.get()
      ? api<User>("/auth/me")
          .then(setUser)
          .catch(() => tokenStore.clear()) // expired or invalid: forget it
      : Promise.resolve();
    check.finally(() => setLoading(false));
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    // The login endpoint expects form fields named "username" and "password".
    const form = new URLSearchParams({ username: email, password });
    const { access_token } = await api<{ access_token: string }>("/auth/login", {
      method: "POST",
      body: form,
    });
    tokenStore.set(access_token);
    const me = await api<User>("/auth/me");
    setUser(me);
    return me;
  }, []);

  const logout = useCallback(() => {
    tokenStore.clear();
    setUser(null);
  }, []);

  const value = useMemo(() => ({ user, loading, login, logout }), [user, loading, login, logout]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside <AuthProvider>");
  return context;
}
