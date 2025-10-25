import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { AuthResponse, loginRequest, refreshTokens, setAccessToken } from './authService';
import { AuthUser } from '../types/auth';

type AuthContextValue = {
  user: AuthUser | null;
  isAuthenticated: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
};

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

const STORAGE_KEY = 'conta-auth';

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [refreshToken, setRefreshToken] = useState<string | null>(null);

  useEffect(() => {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored) {
      const parsed = JSON.parse(stored) as AuthResponse;
      setUser(parsed.user);
      setRefreshToken(parsed.tokens.refreshToken);
      setAccessToken(parsed.tokens.accessToken);
    }
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const response = await loginRequest(email, password);
    setUser(response.user);
    setRefreshToken(response.tokens.refreshToken);
    setAccessToken(response.tokens.accessToken);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(response));
  }, []);

  const logout = useCallback(() => {
    setUser(null);
    setRefreshToken(null);
    localStorage.removeItem(STORAGE_KEY);
  }, []);

  useEffect(() => {
    if (!refreshToken || !user) return;
    const interval = setInterval(async () => {
      try {
        const tokens = await refreshTokens(refreshToken);
        setRefreshToken(tokens.refreshToken);
        setAccessToken(tokens.accessToken);
        localStorage.setItem(STORAGE_KEY, JSON.stringify({ tokens, user }));
      } catch (error) {
        console.error('No fue posible refrescar el token', error);
        logout();
      }
    }, 10 * 60 * 1000);
    return () => clearInterval(interval);
  }, [refreshToken, user, logout]);

  const value = useMemo(
    () => ({
      user,
      isAuthenticated: Boolean(user),
      login,
      logout
    }),
    [user, login, logout]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth debe utilizarse dentro de AuthProvider');
  }
  return context;
};
