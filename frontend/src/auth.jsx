import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

import { post, refreshSession, setAccessToken, setSessionEndHandler } from "./api";

const AuthContext = createContext(null);

export const useAuth = () => useContext(AuthContext);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [state, setState] = useState("loading"); // loading | ready | offline

  const restore = useCallback(async () => {
    setState("loading");
    try {
      setUser(await refreshSession());
      setState("ready");
    } catch (error) {
      setState(error.status === 401 ? "ready" : "offline");
    }
  }, []);

  useEffect(() => {
    setSessionEndHandler(() => {
      setAccessToken(null);
      setUser(null);
    });
    restore();
  }, [restore]);

  const value = useMemo(() => {
    const start = async (path, body) => {
      const session = await post(path, body);
      setAccessToken(session.access_token);
      setUser(session.user);
    };
    return {
      user,
      state,
      restore,
      login: (body) => start("/auth/login", body),
      register: (body) => start("/auth/register", body),
      logout: async () => {
        await post("/auth/logout");
        setAccessToken(null);
        setUser(null);
      },
    };
  }, [user, state, restore]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
