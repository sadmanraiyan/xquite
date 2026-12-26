import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import type { PropsWithChildren } from 'react';

import { ApiError, request } from '@/api';
import { storage } from '@/storage';

type Options = Parameters<typeof request>[2];

type Session = {
  token: string | null;
  ready: boolean;
  version: number; // goes up after every change, so screens know to reload
  signIn: (token: string) => Promise<void>;
  signOut: () => Promise<void>;
  call: <T>(path: string, options?: Options) => Promise<T>;
  change: <T>(path: string, options: Options) => Promise<T>;
};

const SessionContext = createContext<Session | null>(null);

export function SessionProvider({ children }: PropsWithChildren) {
  const [token, setToken] = useState<string | null>(null);
  const [ready, setReady] = useState(false);
  const [version, setVersion] = useState(0);

  useEffect(() => {
    storage
      .get()
      .then(setToken)
      .catch(() => setToken(null))
      .finally(() => setReady(true));
  }, []);

  const signIn = useCallback(async (next: string) => {
    await storage.set(next);
    setToken(next);
  }, []);
  const signOut = useCallback(async () => {
    setToken(null);
    await storage.clear();
  }, []);
  const call = useCallback(
    async <T,>(path: string, options?: Options) => {
      try {
        return await request<T>(path, token, options);
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) await signOut();
        throw error;
      }
    },
    [token, signOut],
  );
  const change = useCallback(
    async <T,>(path: string, options: Options) => {
      const result = await call<T>(path, options);
      setVersion((value) => value + 1);
      return result;
    },
    [call],
  );

  const value = useMemo(
    () => ({ token, ready, version, signIn, signOut, call, change }),
    [token, ready, version, signIn, signOut, call, change],
  );
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): Session {
  const session = useContext(SessionContext);
  if (!session) throw new Error('useSession needs a SessionProvider');
  return session;
}

/** Loads something, and loads it again after any change. Old data stays up meanwhile. */
export function useLoad<T>(path: string) {
  const { call, version } = useSession();
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const latest = useRef(0);

  useEffect(() => {
    const mine = ++latest.current;
    call<T>(path)
      .then((result) => {
        if (mine !== latest.current) return; // a newer request is on its way
        setData(result);
        setError(null);
      })
      .catch((problem: Error) => {
        if (mine === latest.current) setError(problem.message);
      });
  }, [call, path, version, attempt]);

  const retry = useCallback(() => setAttempt((value) => value + 1), []);
  return { data, error, retry };
}
