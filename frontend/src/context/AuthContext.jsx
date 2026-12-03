import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "../services/api.js";

const AuthContext = createContext(null);
export const useAuth = () => useContext(AuthContext);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    try {
      const d = await api.me();
      setUser(d.user);
      setError("");
    } catch (e) {
      setUser(null);
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  const login = async (email, password) => { const d = await api.login({ email, password }); setUser(d.user); return d.user; };
  const register = async (payload) => { const d = await api.register(payload); setUser(d.user); return d.user; };
  const logout = async () => { try { await api.logout(); } finally { setUser(null); } };
  const saveProfile = async (payload) => { const d = await api.updateProfile(payload); setUser(d.user); return d.user; };

  return (
    <AuthContext.Provider value={{ user, loading, error, login, register, logout, saveProfile, refresh }}>
      {children}
    </AuthContext.Provider>
  );
}
