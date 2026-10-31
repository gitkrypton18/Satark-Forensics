"use client";

/**
 * Session state. The session itself is an HTTP-only cookie managed by the server; this provider only
 * mirrors "who is signed in" for the UI by asking the server (GET /auth/me). Nothing secret is kept
 * in JavaScript or localStorage.
 */

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import { useRouter } from "next/navigation";
import { api, ApiError, type AuthUser } from "@/lib/api";

export type { AuthUser };

interface AuthState {
  user: AuthUser | null;
  /** False until the first /auth/me answer arrives, so pages never flash a wrong signed-in state. */
  ready: boolean;
  login: (username: string, password: string) => Promise<AuthUser>;
  register: (username: string, password: string) => Promise<AuthUser>;
  logout: () => void;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [ready, setReady] = useState(false);
  const router = useRouter();

  useEffect(() => {
    let alive = true;
    api
      .me()
      .then((me) => alive && setUser(me.user))
      .catch(() => undefined) // 401 simply means "not signed in"
      .finally(() => alive && setReady(true));

    // Any later 401 means the session ended (expired, revoked, or the account was disabled).
    const handle401 = () => {
      setUser(null);
      router.replace("/login");
    };
    window.addEventListener("api:401", handle401);
    return () => {
      alive = false;
      window.removeEventListener("api:401", handle401);
    };
  }, [router]);

  const login = useCallback(async (username: string, password: string) => {
    const res = await api.login(username, password);
    setUser(res.user);
    return res.user;
  }, []);

  const register = useCallback(async (username: string, password: string) => {
    const res = await api.register(username, password);
    setUser(res.user);
    return res.user;
  }, []);

  const logout = useCallback(() => {
    // The server clears the cookie; even if it is unreachable the UI signs out locally.
    api.logout().catch(() => undefined).finally(() => {
      setUser(null);
      router.replace("/login");
    });
  }, [router]);

  const value = useMemo(() => ({ user, ready, login, register, logout }), [user, ready, login, register, logout]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}

export function isUnauthorized(err: unknown): boolean {
  return err instanceof ApiError && err.status === 401;
}
