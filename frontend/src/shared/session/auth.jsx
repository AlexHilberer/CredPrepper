import { createContext, useContext, useEffect, useState } from 'react';
import { api, AUTH_EXPIRED_EVENT } from '../lib/api.js';
import { currentUserOrNull } from '../lib/authStart.js';
import { pause, pollUntil } from '../lib/polling.js';
import { nameFromPrincipal, SWA_LOGOUT_URL } from '../lib/swaAuth.js';

const WAKE_TIMEOUT_MS = 60_000;
const WAKE_RETRY_MS = 3000;

const AuthContext = createContext(null);

async function fetchPrincipalName() {
  try {
    return nameFromPrincipal(await (await fetch('/.auth/me')).json());
  } catch (failure) {
    console.warn('The display name could not be read from the sign-in service', failure);
    return '';
  }
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(undefined);
  const [badges, setBadges] = useState(null);
  const [authMode, setAuthMode] = useState(undefined);
  const [attempt, setAttempt] = useState(0);
  const userId = user?.id;

  useEffect(() => {
    let isCancelled = false;

    async function start() {
      setUser(undefined);
      // A server that was asleep needs a moment: keep asking, and never guess the sign-in method.
      const config = await pollUntil(() => api.authConfig(), {
        sleep: pause,
        isCancelled: () => isCancelled,
        timeoutMs: WAKE_TIMEOUT_MS,
        retryMs: WAKE_RETRY_MS,
      });
      if (isCancelled) return;
      if (!config) throw new Error('The server did not answer.');
      const mode = config.auth_mode;
      setAuthMode(mode);
      if (mode !== 'swa') await api.csrf();
      const current = await api.me().catch(currentUserOrNull);
      if (isCancelled) return;
      setUser(current);
      if (current && mode === 'swa') {
        const name = await fetchPrincipalName();
        if (name && name !== current.display_name && !isCancelled)
          setUser(await api.updateProfile(name).catch(() => current));
      }
    }

    start().catch(() => {
      if (isCancelled) return;
      setAuthMode(null);
      setUser(null);
    });
    const expire = () => setUser(null);
    window.addEventListener(AUTH_EXPIRED_EVENT, expire);
    return () => {
      isCancelled = true;
      window.removeEventListener(AUTH_EXPIRED_EVENT, expire);
    };
  }, [attempt]);

  useEffect(() => {
    setBadges(null);
    if (userId === undefined) return undefined;
    let isCurrent = true;
    api
      .badges()
      .then(next => isCurrent && setBadges(next))
      .catch(failure => console.warn('The counts could not be loaded', failure));
    return () => {
      isCurrent = false;
    };
  }, [userId]);

  const value = {
    user,
    badges,
    authMode,
    retry: () => setAttempt(current => current + 1),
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
    refreshUser: async () => {
      try {
        const [nextUser, nextBadges] = await Promise.all([api.me(), api.badges().catch(() => null)]);
        setUser(nextUser);
        if (nextBadges) setBadges(nextBadges);
      } catch (failure) {
        console.warn('The account counts could not be refreshed', failure);
      }
    },
  };
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);
