import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";

import api, { setAuthFailureHandler, tokens } from "./api.js";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  // Without a stored refresh token there is nothing to restore.
  const [loading, setLoading] = useState(() => Boolean(tokens.getRefresh()));

  useEffect(() => {
    setAuthFailureHandler(() => setUser(null));

    if (!tokens.getRefresh()) return undefined;

    // The access token is not kept across reloads: the first request gets a
    // 401 and the api interceptor refreshes it transparently.
    let cancelled = false;
    api
      .get("/auth/me/")
      .then(({ data }) => {
        if (!cancelled) setUser(data);
      })
      .catch(() => {
        if (!cancelled) setUser(null);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const login = useCallback(async (username, password) => {
    const { data } = await api.post(
      "/auth/login/",
      { username, password },
      { skipAuth: true },
    );
    tokens.set(data);
    const me = await api.get("/auth/me/");
    setUser(me.data);
    return me.data;
  }, []);

  const register = useCallback(
    async (payload) => {
      await api.post("/auth/register/", payload, { skipAuth: true });
      return login(payload.username, payload.password);
    },
    [login],
  );

  const logout = useCallback(async () => {
    const refresh = tokens.getRefresh();
    try {
      if (refresh) await api.post("/auth/logout/", { refresh });
    } catch {
      // Logging out locally must work even if the server call fails.
    } finally {
      tokens.clear();
      setUser(null);
    }
  }, []);

  const value = useMemo(
    () => ({ user, loading, login, register, logout }),
    [user, loading, login, register, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used inside <AuthProvider>");
  }
  return context;
}
