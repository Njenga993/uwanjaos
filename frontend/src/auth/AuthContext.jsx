import { createContext, useCallback, useEffect, useMemo, useState } from "react";

import * as authApi from "../api/auth";

export const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  // status: "loading" | "authenticated" | "anonymous" | "error"
  const [state, setState] = useState({ status: "loading", user: null });

  const refresh = useCallback(async () => {
    try {
      await authApi.ensureCsrf(); // makes sure the csrftoken cookie exists
      const session = await authApi.getSession();
      if (session.status === 200) {
        const user = await authApi.getMe();
        setState({ status: "authenticated", user });
      } else {
        setState({ status: "anonymous", user: null });
      }
    } catch {
      setState({ status: "error", user: null });
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const login = useCallback(
    async (email, password) => {
      try {
        const res = await authApi.login(email, password);
        if (res.status === 200) {
          await refresh();
          return { ok: true };
        }
        if (authApi.isPendingVerification(res)) {
          return { ok: false, needsVerification: true, all: [] };
        }
        return { ok: false, ...authApi.readErrors(res) };
      } catch {
        return authApi.NETWORK_ERROR;
      }
    },
    [refresh]
  );

  const signup = useCallback(
    async (email, password) => {
      try {
        const res = await authApi.signup(email, password);
        if (authApi.isPendingVerification(res)) {
          return { ok: true, needsVerification: true };
        }
        if (res.status === 200) {
          await refresh();
          return { ok: true };
        }
        return { ok: false, ...authApi.readErrors(res) };
      } catch {
        return authApi.NETWORK_ERROR;
      }
    },
    [refresh]
  );

  const logout = useCallback(async () => {
    try {
      await authApi.logout();
      await authApi.ensureCsrf();
    } catch {
      // even if the request failed, drop the local session state
    }
    setState({ status: "anonymous", user: null });
  }, []);

  const value = useMemo(
    () => ({ ...state, refresh, login, signup, logout }),
    [state, refresh, login, signup, logout]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}