import { createContext, useContext, useEffect, useState } from 'react';
import { api, AUTH_EXPIRED_EVENT } from './api.js';
import { nameFromPrincipal, SWA_LOGOUT_URL } from './swaAuth.js';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(undefined);
  const [authMode, setAuthMode] = useState('local');

  useEffect(() => {
    async function start() {
      const { auth_mode: mode } = await api.authConfig();
      setAuthMode(mode);
      if (mode !== 'swa') await api.csrf();
      const current = await api.me();
      setUser(current);
      if (mode === 'swa') await syncName(current);
    }

    async function syncName(current) {
      const name = nameFromPrincipal(await (await fetch('/.auth/me')).json());
      if (name && name !== current.display_name) setUser(await api.updateProfile(name));
    }

    start().catch(() => setUser(current => current ?? null));
    const expire = () => setUser(null);
    window.addEventListener(AUTH_EXPIRED_EVENT, expire);
    return () => window.removeEventListener(AUTH_EXPIRED_EVENT, expire);
  }, []);

  const value = {
    user,
    authMode,
    login: async (username, password) => setUser(await api.login(username, password)),
    logout: async () => {
      if (authMode === 'swa') {
        window.location.assign(SWA_LOGOUT_URL);
        return;
      }
      await api.logout();
      setUser(null);
    },
    savePreferences: async changes => {
      const preferences = await api.updatePreferences(changes);
      setUser(current => ({ ...current, preferences }));
    },
    refreshUser: async () => setUser(await api.me()),
  };
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);
