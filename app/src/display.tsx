import { createContext, useContext, useEffect, useMemo, useState } from 'react';
import type { PropsWithChildren } from 'react';
import { useColorScheme } from 'react-native';

import { preferences } from '@/storage';
import { isWeb, lookOf, pickPalette } from '@/theme';
import type { Palette } from '@/theme';

export type Mode = 'auto' | 'light' | 'dark';
type Saved = { mode: Mode; clear: boolean };

type Display = Saved & {
  color: Palette;
  isDark: boolean;
  scale: number; // how much bigger to draw reading text
  look: (category: string) => ReturnType<typeof lookOf>;
  save: (next: Partial<Saved>) => void;
};

const DisplayContext = createContext<Display | null>(null);

function parse(text: string | null): Saved {
  try {
    const { mode, clear } = JSON.parse(text ?? '{}');
    return { mode: mode === 'light' || mode === 'dark' ? mode : 'auto', clear: clear === true };
  } catch {
    return { mode: 'auto', clear: false };
  }
}

/** Light, dark and easier to read. Kept on the device, not in the account. */
export function DisplayProvider({ children }: PropsWithChildren) {
  const device = useColorScheme();
  const [saved, setSaved] = useState<Saved | null>(null);

  useEffect(() => {
    preferences
      .get()
      .catch(() => null)
      .then((text) => setSaved(parse(text)));
  }, []);

  const isDark = saved?.mode === 'dark' || (saved?.mode !== 'light' && device === 'dark');
  const value = useMemo<Display | null>(() => {
    if (!saved) return null;
    return {
      ...saved,
      isDark,
      color: pickPalette(isDark, saved.clear),
      scale: saved.clear ? 1.15 : 1,
      look: (category) => lookOf(category, isDark),
      save: (change) => {
        const next = { ...saved, ...change };
        setSaved(next);
        preferences.set(JSON.stringify(next)).catch(() => {}); // still works until the app closes
      },
    };
  }, [saved, isDark]);

  useEffect(() => {
    if (!isWeb || !value) return;
    // So the browser's own scrollbars and form parts match.
    document.documentElement.style.colorScheme = value.isDark ? 'dark' : 'light';
    document.body.style.backgroundColor = value.color.page;
  }, [value]);

  if (!value) return null;
  return <DisplayContext.Provider value={value}>{children}</DisplayContext.Provider>;
}

export function useDisplay(): Display {
  const display = useContext(DisplayContext);
  if (!display) throw new Error('useDisplay needs a DisplayProvider');
  return display;
}
