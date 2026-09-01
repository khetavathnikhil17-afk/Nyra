'use client';

import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { apiClient } from '@/lib/utils';

interface User {
  id: string;
  username: string;
  email: string;
  is_admin: boolean;
}

interface AuthContextType {
  user: User | null;
  isLoading: boolean;
  login: (email: string, password: string, remember?: boolean) => Promise<void>;
  register: (username: string, email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshSession: () => Promise<boolean>;
}

const AuthContext = createContext<AuthContextType | null>(null);

function setCookie(name: string, value: string, maxAgeSeconds?: number) {
  const isSecure = typeof window !== 'undefined' && window.location.protocol === 'https:';
  let cookie = `${name}=${value}; path=/; samesite=lax`;
  if (isSecure) cookie += '; secure';
  if (maxAgeSeconds !== undefined) cookie += `; max-age=${maxAgeSeconds}`;
  document.cookie = cookie;
}

function clearCookie(name: string) {
  document.cookie = `${name}=; path=/; max-age=0; samesite=lax`;
}

function getCookieValue(name: string): string | null {
  if (typeof document === 'undefined') return null;
  return (
    document.cookie
      .split('; ')
      .find((row) => row.startsWith(`${name}=`))
      ?.split('=')[1] ?? null
  );
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const refreshTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const clearRefreshTimer = useCallback(() => {
    if (refreshTimerRef.current !== null) {
      clearTimeout(refreshTimerRef.current);
      refreshTimerRef.current = null;
    }
  }, []);

  const scheduleTokenRefresh = useCallback(
    (expiresInMs: number) => {
      clearRefreshTimer();
      // Refresh 60 seconds before expiry
      const refreshIn = Math.max(expiresInMs - 60_000, 10_000);
      refreshTimerRef.current = setTimeout(async () => {
        const success = await refreshSession();
        if (!success) {
          setUser(null);
          clearCookie('access_token');
          clearCookie('refresh_token');
        }
      }, refreshIn);
    },
    [clearRefreshTimer]
  );

  const fetchUser = useCallback(async () => {
    try {
      const me = await apiClient.get<User>('/auth/me');
      setUser(me);
      return true;
    } catch {
      setUser(null);
      return false;
    } finally {
      setIsLoading(false);
    }
  }, []);

  const refreshSession = useCallback(async (): Promise<boolean> => {
    const refreshToken = getCookieValue('refresh_token');
    if (!refreshToken) return false;

    try {
      const res = await apiClient.post<{
        access_token: string;
        refresh_token: string;
        expires_in: number;
      }>('/auth/refresh', { refresh_token: refreshToken });

      setCookie('access_token', res.access_token, res.expires_in);
      setCookie('refresh_token', res.refresh_token, res.expires_in);
      scheduleTokenRefresh(res.expires_in * 1000);

      await fetchUser();
      return true;
    } catch {
      clearCookie('access_token');
      clearCookie('refresh_token');
      clearRefreshTimer();
      return false;
    }
  }, [fetchUser, scheduleTokenRefresh, clearRefreshTimer]);

  // Initial auth check on mount
  useEffect(() => {
    const initAuth = async () => {
      const accessToken = getCookieValue('access_token');
      const refreshToken = getCookieValue('refresh_token');

      if (!accessToken && !refreshToken) {
        setIsLoading(false);
        return;
      }

      if (accessToken) {
        const success = await fetchUser();
        if (success) {
          // Try to refresh to extend session
          refreshSession();
          return;
        }
      }

      // No valid access token, try refresh
      if (refreshToken) {
        const success = await refreshSession();
        if (!success) {
          setIsLoading(false);
        }
      } else {
        setIsLoading(false);
      }
    };

    initAuth();

    return () => clearRefreshTimer();
  }, [fetchUser, refreshSession, clearRefreshTimer]);

  const login = useCallback(
    async (email: string, password: string, remember?: boolean) => {
      const res = await apiClient.post<{
        access_token: string;
        refresh_token: string;
        expires_in: number;
      }>('/auth/login', { email, password });

      setCookie('access_token', res.access_token, res.expires_in);
      if (remember) {
        const refreshMaxAge = 30 * 24 * 60 * 60;
        setCookie('refresh_token', res.refresh_token, refreshMaxAge);
      } else {
        setCookie('refresh_token', res.refresh_token, res.expires_in);
      }
      scheduleTokenRefresh(res.expires_in * 1000);
      await fetchUser();
    },
    [fetchUser, scheduleTokenRefresh]
  );

  const register = useCallback(
    async (username: string, email: string, password: string) => {
      const res = await apiClient.post<{
        access_token: string;
        refresh_token: string;
        expires_in: number;
      }>('/auth/register', { username, email, password });

      setCookie('access_token', res.access_token, res.expires_in);
      setCookie('refresh_token', res.refresh_token, res.expires_in);
      scheduleTokenRefresh(res.expires_in * 1000);
      await fetchUser();
    },
    [fetchUser, scheduleTokenRefresh]
  );

  const logout = useCallback(async () => {
    clearRefreshTimer();
    try {
      await apiClient.post('/auth/logout');
    } catch {
      // ignore - clear tokens regardless
    }
    clearCookie('access_token');
    clearCookie('refresh_token');
    setUser(null);
  }, [clearRefreshTimer]);

  return (
    <AuthContext.Provider value={{ user, isLoading, login, register, logout, refreshSession }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
