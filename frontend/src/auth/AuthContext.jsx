import { createContext, useCallback, useEffect, useMemo, useState } from "react";

import * as authApi from "../api/auth";

export const AuthContext = createContext(null);

// The last signed-in user is kept so the match-day screen can open with no
// signal. This only decides what the page shows; the server still checks every
// request, and logging out (or the server saying "not signed in") clears it.
const USER_KEY = "uwanjaos-last-user";
function rememberUser(user) {
  try {
    localStorage.setItem(USER_KEY, JSON.stringify(user));
  } catch {
    // ignore
  }
}
function recallUser() {
  try {
    return JSON.parse(localStorage.getItem(USER_KEY));
  } catch {
    return null;
  }
}
function forgetUser() {
  try {
    localStorage.removeItem(USER_KEY);
  } catch {
    // ignore
  }
}

export function AuthProvider({ children }) {
  // status: "loading" | "authenticated" | "anonymous" | "error"
  const [state, setState] = useState({ status: "loading", user: null });

  const refresh = useCallback(async () => {
    try {
      await authApi.ensureCsrf(); // makes sure the csrftoken cookie exists
      const session = await authApi.getSession();
      if (session.status === 200) {
        const user = await authApi.getMe();
        rememberUser(user);
        setState({ status: "authenticated", user });
      } else {
        forgetUser();
        setState({ status: "anonymous", user: null });
      }
    } catch {
      // No signal, or the host is waking up: carry on as the last signed-in user.
      const remembered = recallUser();
      if (remembered) setState({ status: "authenticated", user: remembered, offline: true });
      else setState({ status: "error", user: null });
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  // Back online: check the session is still valid.
  useEffect(() => {
    window.addEventListener("online", refresh);
    return () => window.removeEventListener("online", refresh);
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
    forgetUser();
    setState({ status: "anonymous", user: null });
  }, []);

  // Remember a finished or skipped tour: update what is on screen straight away,
  // then save it to the account. If saving fails the tour still will not nag in
  // this browser (storage.js keeps its own note) and is saved on the next try.
  const markTour = useCallback((tour, outcome) => {
    setState((current) => {
      if (!current.user) return current;
      const user = { ...current.user, tours_seen: { ...current.user.tours_seen, [tour]: outcome } };
      rememberUser(user);
      return { ...current, user };
    });
    authApi.markTourSeen(tour, outcome).catch(() => {});
  }, []);

  const value = useMemo(
    () => ({ ...state, refresh, login, signup, logout, markTour }),
    [state, refresh, login, signup, logout, markTour]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}