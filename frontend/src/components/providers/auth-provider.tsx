'use client';

import { createContext, useContext, useState, useEffect, useCallback, ReactNode } from 'react';

interface User {
  id: string;
  email: string;
  name: string;
  avatar?: string;
  roles: string[];
  permissions: string[];
  orgId: string;
}

interface Session {
  user: User;
  accessToken: string;
  refreshToken: string;
  expiresAt: number;
}

interface AuthContextType {
  session: Session | null;
  user: User | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshSession: () => Promise<void>;
  hasPermission: (permission: string) => boolean;
  hasRole: (role: string) => boolean;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

const API_URL = '/api/backend';

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    const initAuth = async () => {
      const stored = localStorage.getItem('regis_session');
      if (stored) {
        try {
          const parsed = JSON.parse(stored) as Session;
          if (parsed.expiresAt > Date.now()) {
            setSession(parsed);
            // Try to refresh if close to expiry
            if (parsed.expiresAt - Date.now() < 5 * 60 * 1000) {
              await refreshSession();
            }
          } else {
            localStorage.removeItem('regis_session');
          }
        } catch {
          localStorage.removeItem('regis_session');
        }
      }
      setIsLoading(false);
    };
    initAuth();
  }, []);

  const refreshSession = useCallback(async () => {
    const currentSession = session;
    if (!currentSession?.refreshToken) return;

    try {
      const response = await fetch(`${API_URL}/auth/refresh`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: currentSession.refreshToken }),
      });

      if (response.ok) {
        const data = await response.json();
        
        // Fetch user info using the new access token
        const meResponse = await fetch(`${API_URL}/auth/me`, {
          headers: { Authorization: `Bearer ${data.access_token}` },
        });
        
        let userData = currentSession.user;
        if (meResponse.ok) {
          userData = await meResponse.json();
        }

        const newSession: Session = {
          ...currentSession,
          user: userData,
          accessToken: data.access_token,
          refreshToken: data.refresh_token,
          expiresAt: Date.now() + data.expires_in * 1000,
        };
        setSession(newSession);
        localStorage.setItem('regis_session', JSON.stringify(newSession));
      } else {
        throw new Error('Refresh failed');
      }
    } catch {
      await logout();
    }
  }, [session]);

  const login = useCallback(async (email: string, password: string) => {
    const response = await fetch(`${API_URL}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.detail || error.message || 'Login failed');
    }

    const data = await response.json();
    
    // Fetch user info using the access token
    const meResponse = await fetch(`${API_URL}/auth/me`, {
      headers: { Authorization: `Bearer ${data.access_token}` },
    });
    
    let userData = null;
    if (meResponse.ok) {
      userData = await meResponse.json();
    }

    const newSession: Session = {
      user: userData ?? { id: '', email, name: '', roles: [], permissions: [], orgId: '' },
      accessToken: data.access_token,
      refreshToken: data.refresh_token,
      expiresAt: Date.now() + data.expires_in * 1000,
    };
    setSession(newSession);
    localStorage.setItem('regis_session', JSON.stringify(newSession));
  }, []);

  const logout = useCallback(async () => {
    // Backend doesn't have a logout endpoint; just clear local session
    setSession(null);
    localStorage.removeItem('regis_session');
  }, [session]);

  const hasPermission = useCallback(
    (permission: string) => {
      return session?.user.permissions.includes(permission) ?? false;
    },
    [session]
  );

  const hasRole = useCallback(
    (role: string) => {
      return session?.user.roles.includes(role) ?? false;
    },
    [session]
  );

  return (
    <AuthContext.Provider
      value={{
        session,
        user: session?.user ?? null,
        isLoading,
        isAuthenticated: !!session,
        login,
        logout,
        refreshSession,
        hasPermission,
        hasRole,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}

export function useUser() {
  const { user } = useAuth();
  return user;
}

export function useSession() {
  const { session } = useAuth();
  return session;
}

export function usePermissions() {
  const { hasPermission, hasRole } = useAuth();
  return { hasPermission, hasRole };
}